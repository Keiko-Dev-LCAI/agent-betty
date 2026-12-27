"""One share reaches a new approver. The owner is not reloaded to make it happen."""

import importlib.util
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HARNESS = Path(__file__).with_name("test_duplicate_page.py")
CHROME = shutil.which("google-chrome")
PLAYWRIGHT = Path("/tmp/ab-venv/lib/python3.14/site-packages/playwright/__init__.py")  # noqa: S108  this path is the named scratch file for this check


def _load():
    spec = importlib.util.spec_from_file_location("ab_share_harness", HARNESS)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _launch(play):
    args = ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
    try:
        return play.chromium.launch(channel="chrome", headless=True, args=args)
    except Exception:
        return play.chromium.launch(headless=True, args=args)


def _invite(page, harness, owner, address: str):
    page.evaluate("location.hash = '#/team'")
    page.locator('input[name="wallet"]').first.wait_for(timeout=30000)
    form = page.locator("form").filter(has=page.locator('[data-action="invite"]'))
    form.locator('input[name="wallet"]').fill(address)
    form.locator('[data-action="invite"]').click()
    harness._type_pin(page, owner["pay"], '[data-action="submit-pin"]', '.modal input[name="pin"]')
    page.locator(".modal-back").wait_for(state="hidden", timeout=30000)
    form.locator('input[name="wallet"]').fill("")


def _finish_share(page, harness, owner, cancel: bool):
    title = page.locator("h2", has_text="Share access with the new approver.")
    title.wait_for(timeout=45000)
    if cancel:
        page.locator('[data-action="cancel-pin"]').click()
        note = page.locator("[data-share-note]")
        note.wait_for(timeout=15000)
        text = note.inner_text()
        assert "The company key was not shared." in text
        assert page.locator('[data-action="share-now"]').count() == 1
        page.locator('[data-action="share-now"]').click()
        title.wait_for(timeout=15000)
    harness._type_pin(page, owner["pay"], '[data-action="submit-pin"]', '.modal input[name="pin"]')
    page.locator("h2", has_text="Share access with the new approver.").wait_for(state="hidden", timeout=30000)


def _to_desk(page, harness, person):
    if page.locator('[data-action="reload-me"]').count():
        page.locator('[data-action="reload-me"]').click()
    landed = harness._until(page, person, allow_join=True, want="desk", wait_cap=25)
    assert landed in {"desk", "morning"}, harness._snap(page)


def test_one_share_arrives_with_the_approver_page_open_or_closed(monkeypatch, tmp_path):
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

    app = importlib_reload(server)
    port = harness._port()
    origin = f"http://127.0.0.1:{port}"
    running = harness._serve(app, port)
    try:
        harness._wait_url(origin + "/api/health")
        with sync_playwright() as play:
            browser = _launch(play)
            try:
                _round(browser, harness, origin, open_page=True, cancel=True)
                _round(browser, harness, origin, open_page=True, cancel=False)
                _round(browser, harness, origin, open_page=False, cancel=False)
                _round(browser, harness, origin, open_page=False, cancel=False)
            finally:
                browser.close()
    finally:
        running.should_exit = True


def importlib_reload(server):
    import importlib

    return importlib.reload(server).app


def _round(browser, harness, origin: str, open_page: bool, cancel: bool):
    owner = harness._person()
    approver = harness._person()
    wraps = []
    context = browser.new_context(viewport={"width": 1280, "height": 900}, service_workers="block")
    page = context.new_page()
    page.on(
        "request",
        lambda req: wraps.append(req.url) if req.method == "POST" and req.url.endswith("/api/members/wrap") else None,
    )
    harness._settle(page, owner["account"])
    harness._open(page, origin, owner)
    _invite(page, harness, owner, approver["account"].address)
    other = browser.new_context(viewport={"width": 1280, "height": 900}, service_workers="block")
    approver_page = other.new_page()
    harness._settle(approver_page, approver["account"])
    harness._open(approver_page, origin, approver, allow_join=True, want="wait")
    if not open_page:
        other.close()
        other = None
    before = len(wraps)
    _finish_share(page, harness, owner, cancel)
    assert len(wraps) == before + 1, "the share did not go out on that attempt"
    if other is not None:
        _to_desk(approver_page, harness, approver)
        other.close()
    else:
        again = browser.new_context(viewport={"width": 1280, "height": 900}, service_workers="block")
        try:
            fresh = again.new_page()
            harness._settle(fresh, approver["account"])
            fresh.goto(origin + "/", wait_until="domcontentloaded")
            _to_desk(fresh, harness, approver)
        finally:
            again.close()
    context.close()
