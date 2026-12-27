"""Sign-in with no wallet explains itself next to the button.

The old line only said to open a wallet browser, and on a phone it sat
far below the button. One thrown error is used everywhere a wallet is
missing. The how-to page names MetaMask, the one wallet checked with Betty
in a computer browser, and one link to that company's own download.
"""

import importlib
import secrets
import shutil
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

from tests.test_api import _fresh
from tests.test_duplicate_page import _port, _serve, _wait_url

ROOT_MARKS = ("viewport", "public-home", "Back to Agent Betty", "/js/public-page.js")
WALLET_NEED = "To sign in you need a wallet."
WALLET_IS = "A wallet is a free app or browser add-on that proves it is you, like a key."
DEMO_NO_COINS = "This demo needs no coins in it."
SIGNIN_NO_COINS = "Signing in does not spend coins."
RECOVERY = "Never type your recovery phrase into any website."
NAMED = "MetaMask is one that works with Betty in a computer browser."
WALLET_LINK = "https://metamask.com/download"
OTHERS = ("Rabby", "Coinbase", "Ledger", "Trezor", "Rainbow", "Trust Wallet", "Brave")


def test_missing_wallet_is_one_function():
    root = Path(__file__).resolve().parents[1]
    api = (root / "static/js/api.js").read_text(encoding="utf-8")
    view = (root / "static/js/view.js").read_text(encoding="utf-8")
    assert api.count("function missingWallet") == 1
    assert api.count("throw missingWallet()") == 4
    assert "wallet browser" not in api
    for line in (WALLET_NEED, WALLET_IS, DEMO_NO_COINS, SIGNIN_NO_COINS):
        assert line in api
        assert line in view
    assert "Take the tour, no wallet needed" in view
    assert 'href="/wallet"' in view


def test_wallet_page_names_metamask_and_one_link(monkeypatch, tmp_path):
    demo = _fresh(monkeypatch, tmp_path / "demo", mode="demo", owner="")
    page = demo.get("/wallet")
    assert page.status_code == 200
    for mark in ROOT_MARKS:
        assert mark in page.text
    assert "<title>How to get a wallet | Agent Betty</title>" in page.text
    assert WALLET_NEED in page.text
    assert WALLET_IS in page.text
    assert DEMO_NO_COINS in page.text
    assert RECOVERY in page.text
    assert "Then come back and press Sign in." in page.text
    assert "Open that company's own site yourself." not in page.text
    assert NAMED in page.text
    assert "Use this link. Copies of this page exist that steal wallets." in page.text
    main = page.text.split('<main class="public-text">', 1)[1].split("</main>", 1)[0]
    assert main.count("href=") == 1
    assert f'href="{WALLET_LINK}" target="_blank" rel="noopener"' in main
    assert "metamask.io" not in page.text.lower()
    assert "phone" not in main.lower()
    for name in OTHERS:
        assert name not in page.text
    hosted = _fresh(monkeypatch, tmp_path / "hosted", mode="self-hosted", owner="")
    own = hosted.get("/wallet")
    assert own.status_code == 200
    assert SIGNIN_NO_COINS in own.text
    assert "This demo needs no coins" not in own.text
    assert NAMED in own.text
    assert f'href="{WALLET_LINK}"' in own.text
    for name in OTHERS:
        assert name not in own.text


def _chrome(play):
    args = ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
    try:
        return play.chromium.launch(channel="chrome", headless=True, args=args)
    except Exception:
        return play.chromium.launch(headless=True, args=args)


def test_sign_in_help_sits_by_the_button(monkeypatch, tmp_path):
    if shutil.which("google-chrome") is None and shutil.which("google-chrome-stable") is None:
        pytest.importorskip("playwright")
    monkeypatch.setenv("BETTY_MODE", "demo")
    monkeypatch.setenv("BETTY_AI", "mock")
    monkeypatch.setenv("AB_NO_THREADS", "1")
    monkeypatch.setenv("SESSION_SECRET", secrets.token_hex(16))
    monkeypatch.setenv("LIGHTCHAIN_API_KEY", "")
    monkeypatch.delenv("OWNER_WALLET", raising=False)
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
                    page.goto(origin + "/", wait_until="domcontentloaded")
                    page.locator("[data-action=sign-in]").click(timeout=15000)
                    page.wait_for_function(
                        """() => {
                          const help = document.getElementById("wallet-help");
                          const button = document.querySelector("[data-action=sign-in]");
                          if (!help || !button) return false;
                          const box = help.getBoundingClientRect();
                          const pressed = button.getBoundingClientRect();
                          return box.top >= pressed.bottom - 8
                            && box.top >= -4
                            && box.top < window.innerHeight
                            && box.bottom > 0
                            && box.left >= -1
                            && box.right <= window.innerWidth + 1;
                        }""",
                        timeout=15000,
                    )
                    text = page.locator("#wallet-help").inner_text()
                    assert WALLET_NEED in text
                    assert WALLET_IS in text
                    assert DEMO_NO_COINS in text
                    assert "Take the tour, no wallet needed" in text
                    assert "How to get a wallet" in text
                    assert "wallet browser" not in text
                    assert page.locator("#wallet-help a").get_attribute("href") == "/wallet"
                    wide = page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth + 1")
                    assert not wide
                    context.close()
            finally:
                browser.close()
    finally:
        running.should_exit = True
