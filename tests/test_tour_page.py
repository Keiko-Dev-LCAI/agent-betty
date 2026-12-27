"""The live page tour, signed out and signed in, at both window sizes.

Headless only. A write request, a covered mark, or a changed signed-in desk fails.
"""

import importlib
import importlib.util
import re
import shutil
from pathlib import Path

import pytest

HARNESS = Path(__file__).with_name("test_duplicate_page.py")
CHROME = shutil.which("google-chrome")
PLAYWRIGHT = Path("/tmp/ab-venv/lib/python3.14/site-packages/playwright/__init__.py")  # noqa: S108  this path is the named scratch file for this check
WIDTHS = ((1821, 885), (390, 844))


def _load():
    spec = importlib.util.spec_from_file_location("ab_tour_harness", HARNESS)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _launch(play):
    args = ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
    try:
        return play.chromium.launch(channel="chrome", headless=True, args=args)
    except Exception:
        return play.chromium.launch(headless=True, args=args)


def _quiet(exc: Exception):
    text = re.sub(r"https?://\S+", "[local]", str(exc))
    text = re.sub(r"0x[a-fA-F0-9]{4,}", "[wallet]", text)
    text = re.sub(r"\b\d{6}\b", "[pin]", text)
    raise AssertionError(text[:500]) from None


def _watch(page):
    seen = []

    def note(request):
        if request.method != "GET":
            seen.append(request.method)

    page.on("request", note)
    return seen


def _measure(page):
    return page.evaluate(
        """() => {
          const rect = (node) => {
            if (!node) return null;
            const box = node.getBoundingClientRect();
            return { top: box.top, left: box.left, right: box.right, bottom: box.bottom, width: box.width, height: box.height };
          };
          const mark = rect(document.querySelector(".tour-mark"));
          const next = rect(document.querySelector("[data-action=tour-next]"));
          const tip = rect(document.querySelector(".tour-tip"));
          const hit = (a, b) => !!(a && b && a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top);
          const view = { width: window.innerWidth, height: window.innerHeight };
          const on = (box) => !!(box && box.width > 1 && box.height > 1 && box.bottom > 0 && box.right > 0 && box.top < view.height && box.left < view.width);
          return { mark: on(mark), next: on(next), covered: hit(mark, tip), step: (document.querySelector(".tour-tip") || {}).getAttribute ? document.querySelector(".tour-tip").getAttribute("data-tour-step") : "" };
        }"""
    )


def _walk(page, width, height, start):
    page.set_viewport_size({"width": width, "height": height})
    start()
    page.locator(".tour-tip").wait_for(timeout=10000)
    for index in range(7):
        page.locator(f'.tour-tip[data-tour-step="{index}"]').wait_for(timeout=10000)
        measured = _measure(page)
        if measured["step"] != str(index) or not measured["mark"] or not measured["next"] or measured["covered"]:
            raise AssertionError(f"step {index + 1} at {width}")
        page.locator("[data-action=tour-next]").click()


def _content(page):
    return page.evaluate(
        """() => {
          const mark = document.querySelector(".tour-mark");
          if (!mark) return { ok: false, why: "no mark" };
          const height = Math.round(mark.getBoundingClientRect().height);
          const content = mark.scrollHeight;
          const ask = document.querySelector("[data-tour-spot=ask]");
          const askHeight = ask ? Math.round(ask.getBoundingClientRect().height) : 0;
          const askText = ask ? ask.innerText : "";
          return {
            ok: height > 1 && content - height <= 2,
            height,
            content,
            askHeight,
            askText,
            step: (document.querySelector(".tour-tip") || {}).getAttribute
              ? document.querySelector(".tour-tip").getAttribute("data-tour-step")
              : "",
          };
        }"""
    )


def test_tour_marks_keep_their_content_height(monkeypatch, tmp_path):
    if not CHROME and not PLAYWRIGHT.is_file():
        pytest.skip("not run: no browser in the test env")
    harness = _load()
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BETTY_MODE", "demo")
    monkeypatch.setenv("BETTY_AI", "mock")
    monkeypatch.setenv("AB_NO_THREADS", "1")
    monkeypatch.setenv("SESSION_SECRET", __import__("secrets").token_hex(16))
    monkeypatch.setenv("LIGHTCHAIN_API_KEY", "")
    monkeypatch.delenv("OWNER_WALLET", raising=False)
    import server
    from playwright.sync_api import sync_playwright

    app = importlib.reload(server).app
    port = harness._port()
    origin = f"http://127.0.0.1:{port}"
    running = harness._serve(app, port)
    try:
        harness._wait_url(origin + "/api/health")
        with sync_playwright() as play:
            browser = _launch(play)
            try:
                for width, height in ((1821, 885), (1440, 900), (390, 844)):
                    context = browser.new_context(
                        viewport={"width": width, "height": height},
                        service_workers="block",
                    )
                    page = context.new_page()
                    page.goto(origin + "/", wait_until="domcontentloaded")
                    page.locator("[data-action=start-tour]").wait_for(timeout=20000)
                    page.locator("[data-action=start-tour]").click()
                    for index in range(7):
                        page.locator(f'.tour-tip[data-tour-step="{index}"]').wait_for(timeout=10000)
                        measured = _content(page)
                        if not measured["ok"]:
                            raise AssertionError(f"step {index + 1} at {width} {measured['height']} {measured['content']}")
                        if index == 4:
                            if measured["askHeight"] < 60 or "What is waiting today?" not in measured["askText"]:
                                raise AssertionError(f"ask at {width} {measured['askHeight']}")
                        page.locator("[data-action=tour-next]").click()
                    context.close()
            except AssertionError:
                raise
            except Exception as exc:
                _quiet(exc)
            finally:
                browser.close()
    finally:
        running.should_exit = True


def test_tour_page_keeps_the_desk_and_blocks_writes(monkeypatch, tmp_path):
    if not CHROME and not PLAYWRIGHT.is_file():
        pytest.skip("not run: no browser in the test env")
    harness = _load()
    owner = harness._person()
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BETTY_MODE", "demo")
    monkeypatch.setenv("BETTY_AI", "mock")
    monkeypatch.setenv("AB_NO_THREADS", "1")
    monkeypatch.setenv("SESSION_SECRET", __import__("secrets").token_hex(16))
    monkeypatch.setenv("LIGHTCHAIN_API_KEY", "")
    monkeypatch.delenv("OWNER_WALLET", raising=False)
    import server
    from playwright.sync_api import sync_playwright

    app = importlib.reload(server).app
    port = harness._port()
    origin = f"http://127.0.0.1:{port}"
    running = harness._serve(app, port)
    try:
        harness._wait_url(origin + "/api/health")
        with sync_playwright() as play:
            browser = _launch(play)
            try:
                context = browser.new_context(viewport={"width": 1821, "height": 885}, service_workers="block")
                page = context.new_page()
                page.goto(origin + "/", wait_until="domcontentloaded")
                page.locator("[data-action=start-tour]").wait_for(timeout=20000)
                writes = _watch(page)
                _walk(page, 1821, 885, lambda: page.locator("[data-action=start-tour]").click())
                page.locator("text=Sign in to use your own company").wait_for(timeout=10000)
                if writes:
                    raise AssertionError("signed-out write")
                page.locator("[data-action=start-tour]").click()
                page.locator(".tour-tip").wait_for(timeout=10000)
                page.keyboard.press("Escape")
                page.locator(".tour-tip").wait_for(state="hidden", timeout=10000)
                if page.locator("text=Sign in to use your own company").count():
                    raise AssertionError("skip offered sign-in")
                _walk(page, 390, 844, lambda: page.locator("[data-action=start-tour]").click())
                if writes:
                    raise AssertionError("phone write")
                context.close()

                signed = browser.new_context(viewport={"width": 1821, "height": 885}, service_workers="block")
                desk = signed.new_page()
                harness._settle(desk, owner["account"])
                harness._open(desk, origin, owner)
                title = desk.locator(".topbar h1").inner_text()
                signed_writes = _watch(desk)

                def _start_signed():
                    desk.locator("[data-action=toggle-account]").click()
                    desk.locator(".account-pop [data-action=start-tour]").click()

                for width, height in WIDTHS:
                    _walk(desk, width, height, _start_signed)
                if desk.locator(".topbar h1").inner_text() != title:
                    raise AssertionError("signed-in desk changed")
                if signed_writes:
                    raise AssertionError("signed-in write")
                signed.close()
            except AssertionError:
                raise
            except Exception as exc:
                _quiet(exc)
            finally:
                browser.close()
    finally:
        running.should_exit = True
