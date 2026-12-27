"""Signing out and back in, without loading the page again, leaves every page the same."""

import importlib.util
import re
import shutil
import time
from pathlib import Path

import pytest

HARNESS = Path(__file__).with_name("test_duplicate_page.py")
PLAYWRIGHT = Path("/tmp/ab-venv/lib/python3.14/site-packages/playwright/__init__.py")  # noqa: S108  this path is the named scratch file for this check


def _load():
    spec = importlib.util.spec_from_file_location("ab_pages_harness", HARNESS)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _steady(text: str) -> str:
    lines = []
    for line in (text or "").splitlines():
        if "Signed in until" in line or "Saving the business" in line:
            continue
        if re.match(r"Used .+ of .+", line):
            continue
        line = re.sub(r"\b\d{1,2}:\d{2}(?::\d{2})?\s*(?:AM|PM)?\b", "", line, flags=re.I)
        line = re.sub(r"\s+", " ", line).strip()
        if line:
            lines.append(line)
    return "\n".join(lines)


def _ready(page):
    page.wait_for_function(
        """() => {
          const text = document.body ? document.body.innerText : "";
          if (text.includes("Saving the business")) return false;
          const heading = document.querySelector("#app h1");
          return !!(heading && heading.textContent.trim());
        }""",
        timeout=60000,
    )


def _pages(page) -> list:
    page.locator("aside.side a[data-nav]").first.wait_for(timeout=30000)
    if page.locator(".account-pop").count():
        page.locator('[data-action="toggle-account"]').click()
    side = page.eval_on_selector_all(
        "aside.side a[href^='#/']",
        """nodes => nodes.map((node) => (node.getAttribute("href") || "").split("?")[0])""",
    )
    more = []
    button = page.locator('[data-action="toggle-more"]')
    if button.count() and button.is_visible():
        button.click()
        page.locator(".more-pop a[href^='#/']").first.wait_for(timeout=10000)
        more = page.eval_on_selector_all(
            ".more-pop a[href^='#/']",
            """nodes => nodes.map((node) => (node.getAttribute("href") || "").split("?")[0])""",
        )
        button.click()
    found = []
    for href in list(side) + list(more):
        if href.count("/") != 1:
            continue
        if href not in found:
            found.append(href)
    return sorted(found)


def _show(page, href: str) -> str:
    page.evaluate("(href) => { location.hash = href; }", href)
    page.wait_for_function(
        """(href) => {
          const here = (location.hash || "").split("?")[0];
          const heading = document.querySelector("#app h1");
          const text = heading ? heading.textContent.trim() : "";
          const root = document.querySelector("#app");
          const body = root ? root.innerText : "";
          if (body.includes("Still loading") || body.includes("Saving the business")) return false;
          const morning = document.querySelector("[data-morning-ready]");
          if (morning && morning.getAttribute("data-morning-ready") !== "1") return false;
          return text.length > 0 && (here === href || here.startsWith(href + "/"));
        }""",
        arg=href,
        timeout=20000,
    )
    previous = ""
    same = 0
    deadline = time.time() + 8
    while time.time() < deadline:
        current = _steady(page.locator("#app").inner_text(timeout=5000))
        if current and current == previous:
            same += 1
            if same >= 2:
                return current
        else:
            same = 0
            previous = current
        time.sleep(0.3)
    return previous


def _lost(href: str, before: str, after: str) -> str:
    have = {}
    for line in after.splitlines():
        have[line] = have.get(line, 0) + 1
    missing = []
    for line in before.splitlines():
        count = have.get(line, 0)
        if count:
            have[line] = count - 1
            continue
        missing.append(line)
        if len(missing) >= 3:
            break
    if not missing:
        return ""
    return href + " lost " + " / ".join(missing)


def _bills_named(page) -> bool:
    page.evaluate("() => { location.hash = '#/bills'; }")
    try:
        page.wait_for_function(
            """() => {
              const heads = [...document.querySelectorAll("#app th")].map((node) => node.textContent.trim());
              const filled = [...document.querySelectorAll("#app table.cards tbody td")].some((node) => node.textContent.trim());
              return heads.includes("Vendor") && heads.includes("Amount") && filled;
            }""",
            timeout=20000,
        )
    except Exception:
        return False
    return True


def _again(page, person, harness) -> None:
    deadline = time.time() + 180
    last = ""
    while time.time() < deadline:
        kind = harness._screen(page)
        last = kind
        if kind in {"morning", "desk"}:
            return
        if kind == "offline":
            raise AssertionError("offline")
        if kind == "paypin":
            harness._type_pin(page, person["pay"], '[data-action="submit-pin"]', '.modal input[name="pin"]')
            continue
        if kind == "terms":
            count = page.locator('[data-action="terms-tick"]').count()
            for index in range(count):
                page.locator(f'[data-action="terms-tick"][data-i="{index}"]').click()
            page.locator('[data-action="terms-continue"]').click()
            harness._leave(page, "terms", 30)
            continue
        if kind == "vault":
            page.locator('[data-action="vault-sign"]').click()
            harness._leave(page, "vault", 40)
            continue
        if kind == "pins":
            harness._save_pins(page, person)
            harness._leave(page, "pins", 90)
            continue
        if kind == "lock":
            harness._type_pin(page, person["login"], '[data-action="unlock"]', 'input[name="login_pin"]')
            harness._leave(page, "lock", 90)
            continue
        if kind == "wizard":
            page.locator('[data-action="setup-look"]').click()
            harness._leave(page, "wizard", 30)
            continue
        if kind == "signin":
            if "Too many requests" in harness._snap(page):
                time.sleep(12)
                continue
            page.locator('[data-action="sign-in"]').click()
            harness._leave(page, "signin", 30)
            continue
        if kind == "wait":
            time.sleep(0.4)
            continue
        if "Too many requests" in harness._snap(page):
            time.sleep(12)
            continue
        time.sleep(0.3)
    raise AssertionError("stuck " + last)


def test_pages_match_after_signing_out_and_in(monkeypatch, tmp_path):
    if not shutil.which("google-chrome") and not PLAYWRIGHT.is_file():
        pytest.skip("not run: no browser in the test env")
    harness = _load()
    person = harness._person()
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
            try:
                browser = play.chromium.launch(
                    channel="chrome",
                    headless=True,
                    args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
                )
            except Exception:
                browser = play.chromium.launch(
                    headless=True,
                    args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
                )
            loads = []
            try:
                context = browser.new_context(viewport={"width": 1280, "height": 900}, service_workers="block")
                page = context.new_page()
                page.on("load", lambda: loads.append(1))
                harness._settle(page, person["account"])
                harness._open(page, origin, person)
                _ready(page)
                assert _bills_named(page), harness._snap(page)
                pages = _pages(page)
                assert len(pages) >= 10
                first = {href: _show(page, href) for href in pages}
                assert "Vendor" in first["#/bills"]
                loads.clear()
                page.evaluate("() => { location.hash = '#/bills'; }")
                page.locator('[data-action="toggle-account"]').click()
                page.locator('[data-action="log-off"]').click()
                page.locator('[data-action="sign-in"]').wait_for(timeout=30000)
                _again(page, person, harness)
                assert not loads, "the page loaded again"
                _ready(page)
                assert _bills_named(page), harness._snap(page)
                second = {href: _show(page, href) for href in pages}
                lost = [row for row in (_lost(href, first[href], second[href]) for href in pages) if row]
                if lost:
                    raise AssertionError(harness._redact(" | ".join(lost)))
            finally:
                browser.close()
    finally:
        running.should_exit = True
