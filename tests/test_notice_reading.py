"""The full notice starts in plain words. A section link names its part.

Not now signs out and returns to the front page. The legal sentences stay,
so the terms version is unchanged. This file is not a lawyer's check.
"""

import importlib
import re
import shutil

import pytest
from eth_account import Account
from playwright.sync_api import sync_playwright

from plainseen import render_plaintext
from tests.test_duplicate_page import _port, _serve, _settle, _wait_url

ROOT = __import__("pathlib").Path(__file__).resolve().parents[1]
SUMMARY = (
    "Agent Betty is a program. You run your own copy, or you use a copy someone else runs. "
    "It can pay a bill on a website only after you approve it and confirm the amount. "
    "It is not a bank, and the people who wrote it do not hold your money. "
    "A payment you confirm is yours, even if it is wrong. "
    "Read the sections below. The last section is the technical list of what is stored."
)
PLAIN = (
    "Saved bills, vendors, logins, and notes are locked in your browser before they are saved. "
    "The server can still see who is signed in, their role, spending limits, and an invoice another program sent. "
    "The last section lists what the server stores in the clear."
)
HEADING = "Technical details of what is stored"


def _function(text, name):
    marker = f"function {name}("
    start = text.index(marker)
    return text[start:text.index("\nfunction ", start + 1)]


def _part(text, start, end):
    return text[text.index(start):text.index(end)]


def test_the_full_notice_leads_with_a_summary_and_keeps_the_field_list():
    notice = (ROOT / "static/notice.html").read_text(encoding="utf-8")
    kept = (ROOT / "NOTICE.md").read_text(encoding="utf-8")
    paragraph = render_plaintext()
    for text in (notice, kept):
        assert SUMMARY in text
        assert PLAIN in text
        assert text.index("In short") < text.index("1. What Agent Betty is")
        assert text.index(HEADING) < text.index(paragraph)
        opening = _part(text, "1. What Agent Betty is", "2. You run your copy")
        assert "HMAC" not in opening
        assert "wrapped keys" not in opening
        assert "business_id" not in opening
        assert PLAIN in opening
    assert notice.lstrip().startswith("<article>")
    assert 'id="stored"' in notice
    assert "Version 2026-12-26-a." in kept
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    demo = _function(view, "demoTerms")
    hosted = _function(view, "terms")
    assert ">Not now<" in demo
    assert 'data-action="log-off"' in demo
    assert "Read:" not in demo
    assert ">Section<" not in hosted
    assert "readNotice(box[1])" in hosted
    assert 's3: "Betty acts on your instructions"' in view
    assert 's1: "What Agent Betty is"' in view
    assert ">Not now<" in hosted
    server = (ROOT / "server.py").read_text(encoding="utf-8")
    assert 'TERMS_VERSION = "2026-12-26-a"' in server


def _chrome(play):
    args = ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
    try:
        return play.chromium.launch(channel="chrome", headless=True, args=args)
    except Exception:
        return play.chromium.launch(headless=True, args=args)


def _fail(page, why):
    try:
        text = page.locator("body").inner_text(timeout=2000)
    except Exception as exc:
        text = type(exc).__name__
    text = re.sub(r"0x[a-fA-F0-9]{4,}", "[wallet]", text or "")
    raise AssertionError(why + " " + " ".join(text.split())[:240])


def test_each_read_link_opens_its_part_and_not_now_leaves(monkeypatch, tmp_path):
    if shutil.which("google-chrome") is None and shutil.which("google-chrome-stable") is None:
        pytest.importorskip("playwright")
    account = Account.create()
    for name in (
        "SAMPLE_BILLER_HOST", "DEMO_CLOSED", "DEMO_PUBLIC", "BROWSER_URL", "BROWSER_TOKEN",
        "DEMO_ENDS_ON", "SAMPLE_BILLER_RESET_TOKEN", "SAMPLE_BILLER_ORIGIN",
        "BROWSER_RUN_TIMEOUT_SECONDS", "BETTY_VIDEO_URL", "PUBLIC_REPO_URL",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BETTY_MODE", "self-hosted")
    monkeypatch.setenv("BETTY_AI", "mock")
    monkeypatch.setenv("AB_NO_THREADS", "1")
    monkeypatch.setenv("SESSION_SECRET", __import__("secrets").token_hex(16))
    monkeypatch.setenv("LIGHTCHAIN_API_KEY", "")
    monkeypatch.setenv("OWNER_WALLET", account.address)
    import server

    app = importlib.reload(server).app
    port = _port()
    origin = f"http://127.0.0.1:{port}"
    running = _serve(app, port)
    try:
        _wait_url(origin + "/api/health")
        with sync_playwright() as play:
            browser = _chrome(play)
            try:
                for width, height in ((1821, 885), (390, 844)):
                    context = browser.new_context(
                        viewport={"width": width, "height": height},
                        service_workers="block",
                    )
                    page = context.new_page()
                    _settle(page, account)
                    page.goto(origin + "/", wait_until="domcontentloaded")
                    page.locator('[data-action="sign-in"]').click()
                    reads = page.locator('button.linkish[data-action="open-notice"]')
                    try:
                        reads.first.wait_for(timeout=15000)
                    except Exception:
                        _fail(page, "terms")
                    assert reads.count() == 8, reads.count()
                    for index in range(8):
                        button = reads.nth(index)
                        section = button.get_attribute("data-section") or ""
                        name = button.inner_text().replace("Read:", "", 1).strip()
                        box = button.locator("xpath=preceding-sibling::label[1]//input")
                        assert box.is_checked() is False
                        button.click()
                        heading = page.locator(f'.notice-body [id="{section}"]')
                        try:
                            heading.wait_for(timeout=10000)
                        except Exception:
                            _fail(page, "open " + section)
                        text = heading.inner_text()
                        assert name in text, text
                        spot = heading.bounding_box()
                        assert spot is not None
                        assert spot["y"] >= -1
                        assert spot["y"] < height
                        modal = page.locator(".modal").bounding_box()
                        assert modal is not None
                        assert modal["x"] >= -1 and modal["y"] >= -1
                        assert modal["x"] + modal["width"] <= width + 1
                        assert modal["y"] + modal["height"] <= height + 1
                        assert box.is_checked() is False
                        page.locator('[data-action="close-notice"]').click()
                        page.locator(".notice-body").wait_for(state="hidden")
                    page.locator('[data-action="log-off"]').click()
                    try:
                        page.locator('[data-action="sign-in"]').wait_for(timeout=15000)
                    except Exception:
                        _fail(page, "left")
                    assert page.locator('[data-action="terms-tick"]').count() == 0
                    context.close()
            finally:
                browser.close()
    finally:
        running.should_exit = True
