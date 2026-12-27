"""One visitor path through the real page, then a second company pays the same sample bill."""

import importlib
import re
import shutil
import threading
import time
from pathlib import Path

import httpx
import pytest
import uvicorn
from eth_account import Account
from eth_account.messages import encode_defunct
from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright

from tests.ports import free_port

LOGIN_PIN = "826491"
PAY_PIN = "735184"
BILL_HREF = 'a[href="#/bill/b-nd5"]'
DESK_NAV = 'a[data-nav="bills"]'
PAY_CLICKS = ("Opening the payment", "Ready to confirm the payment")


def _port() -> int:
    return free_port()


def _serve(app, port: int) -> uvicorn.Server:
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", access_log=False)
    server = uvicorn.Server(config)
    server.install_signal_handlers = lambda: None
    threading.Thread(target=server.run, name=f"ab-page-{port}", daemon=True).start()
    return server


def _wait_url(url: str):
    last = ""
    for _ in range(80):
        try:
            response = httpx.get(url, timeout=0.4)
            if response.status_code == 200:
                return
            last = str(response.status_code)
        except httpx.HTTPError as exc:
            last = type(exc).__name__
        time.sleep(0.05)
    raise RuntimeError(f"not up: {url} {last}")


def _sign_hex(account, payload: str) -> str:
    message = payload
    if payload.startswith("0x"):
        message = bytes.fromhex(payload[2:]).decode("utf-8")
    signed = Account.sign_message(encode_defunct(text=message), account.key)
    hex_sig = signed.signature.hex()
    return hex_sig if hex_sig.startswith("0x") else "0x" + hex_sig


def _snap(page) -> str:
    try:
        text = page.locator("body").inner_text(timeout=2000)
    except Exception as exc:
        return type(exc).__name__
    return " ".join(text.split())[:1200]


def _click(page, selector: str, timeout: int = 20000):
    page.locator(selector).first.wait_for(state="visible", timeout=timeout)
    page.locator(selector).first.click()


def _enabled(page, selector: str):
    page.wait_for_function(
        "(sel) => { const node = document.querySelector(sel); return node && !node.disabled; }",
        arg=selector,
        timeout=15000,
    )


def _pin_click(page, button_selector: str, pin_selector: str, presses: int = 1):
    """Type the PIN and press the button in one turn, so a redraw cannot clear it."""
    page.locator(button_selector).first.wait_for(state="visible", timeout=90000)
    deadline = time.time() + 40
    last = ""
    while time.time() < deadline:
        last = page.evaluate(
            """([pin, buttonSel, pinSel, presses]) => {
              const input = document.querySelector(pinSel);
              const button = document.querySelector(buttonSel);
              if (!input || !button) return "missing";
              input.value = pin;
              input.dispatchEvent(new Event("input", { bubbles: true }));
              if (button.disabled) return "held";
              const times = presses || 1;
              for (let n = 0; n < times; n += 1) button.click();
              return "clicked";
            }""",
            [PAY_PIN, button_selector, pin_selector, presses],
        )
        if last == "clicked":
            return
        page.wait_for_timeout(300)
    raise AssertionError(f"{last} {_snap(page)}")


def _settle(page, account):
    bad = []

    def note(response):
        if "/api/records" in response.url and response.status == 400:
            bad.append(response.status)

    page.on("response", note)
    page.expose_function("bettySign", lambda payload: _sign_hex(account, str(payload)))
    page.add_init_script(
        """
        window.ethereum = {
          async request(args) {
            const method = args && args.method;
            const params = (args && args.params) || [];
            if (method === "eth_requestAccounts" || method === "eth_accounts") return [%r];
            if (method === "eth_chainId") return "0x23f0";
            if (method === "personal_sign") return await window.bettySign(String(params[0] || ""));
            const error = new Error("unsupported");
            error.code = 4001;
            throw error;
          }
        };
        """
        % account.address
    )
    return bad


def _fill_pins(page):
    page.locator('input[name="login_pin"]').fill(LOGIN_PIN)
    if page.locator('input[name="pay_pin"]').count():
        page.locator('input[name="pay_pin"]').fill(PAY_PIN)


def _reach_desk(page):
    """A cold load spends the shared read allowance on files. Wait, then save."""
    last = ""
    for attempt in range(4):
        page.locator('input[name="login_pin"]').wait_for(state="visible", timeout=20000)
        _fill_pins(page)
        _enabled(page, '[data-action="save-pins"]')
        page.wait_for_timeout(15000)
        _fill_pins(page)
        _enabled(page, '[data-action="save-pins"]')
        _click(page, '[data-action="save-pins"]')
        try:
            page.locator(DESK_NAV).first.wait_for(state="visible", timeout=120000)
            return
        except PlaywrightTimeout:
            last = _snap(page)
            if "Too many requests" not in last and "Set both PINs" not in last:
                raise AssertionError(last)
    raise AssertionError(last)


def _open_bill(page):
    _click(page, DESK_NAV)
    page.locator(BILL_HREF).first.wait_for(state="visible", timeout=20000)
    page.locator(BILL_HREF).first.click()


def _reload_to(page, selector: str):
    last = ""
    for _attempt in range(3):
        page.reload(wait_until="domcontentloaded")
        try:
            page.locator(selector).first.wait_for(state="visible", timeout=20000)
            return
        except PlaywrightTimeout:
            last = _snap(page)
            page.wait_for_timeout(20000)
    raise AssertionError(last)


def _open_desk(page, origin: str):
    last = ""
    for attempt in range(3):
        page.goto(origin + "/", wait_until="domcontentloaded")
        try:
            _click(page, '[data-action="sign-in"]', timeout=15000)
            page.locator('[data-action="terms-tick"]').first.wait_for(timeout=15000)
            break
        except PlaywrightTimeout:
            last = _snap(page)
            if attempt == 2:
                raise AssertionError(last)
            page.wait_for_timeout(25000)
    count = page.locator('[data-action="terms-tick"]').count()
    assert count == 4, _snap(page)
    for index in range(count):
        _click(page, f'[data-action="terms-tick"][data-i="{index}"]')
    _enabled(page, '[data-action="terms-continue"]')
    _click(page, '[data-action="terms-continue"]')
    _click(page, '[data-action="setup-look"]')
    _click(page, '[data-action="vault-sign"]')
    _reach_desk(page)


def _unlock(page):
    page.locator('input[name="login_pin"]').wait_for(state="visible", timeout=20000)
    page.locator('input[name="login_pin"]').fill(LOGIN_PIN)
    _enabled(page, '[data-action="unlock"]')
    _click(page, '[data-action="unlock"]')
    page.locator(DESK_NAV).first.wait_for(state="visible", timeout=60000)


def _pay_sample(page) -> tuple[str, str, str]:
    _open_bill(page)
    pay = page.locator('[data-action="pay-now"]')
    pay.wait_for(state="visible", timeout=20000)
    assert pay.is_enabled(), _snap(page)
    pay.click()
    _pin_click(page, '[data-action="pay-confirm"]', 'form.stack input[name="pin"]')
    page.locator(".motion-paid").wait_for(state="visible", timeout=90000)
    run_id = page.locator(".motion-paid").get_attribute("data-run") or ""
    assert run_id, _snap(page)
    panel = page.locator(".pay-panel").inner_text()
    _click(page, 'a[data-nav="history"]')
    page.locator("text=PAID IN FULL").first.wait_for(timeout=20000)
    history = page.locator("body").inner_text()
    found = re.search(r"SB-[A-F0-9]{8}", history)
    assert found, _snap(page)
    _click(page, 'a[data-nav="log"]')
    page.locator("#log-action").wait_for(state="visible", timeout=20000)
    labels = page.locator("#log-action option").all_inner_texts()
    for phrase in ("Pay started", "Paid", "Pay finished", "Stamped paid"):
        assert phrase in labels, labels
    return run_id, found.group(0), panel


def _browser_clear(port: int):
    headers = {"Authorization": "Bearer test-browser-token"}
    for _ in range(40):
        try:
            response = httpx.get(f"http://127.0.0.1:{port}/sessions", headers=headers, timeout=0.5)
            if response.status_code == 200 and int(response.json().get("open") or 0) == 0:
                return
        except httpx.HTTPError:
            return
        time.sleep(0.1)


def test_two_visitors_pay_the_sample_bill_from_the_page(monkeypatch, tmp_path):
    if not (shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")):
        pytest.skip("not run: no browser in the test env")
    if not Path("/tmp/ab-venv/lib/python3.14/site-packages/playwright/__init__.py").is_file() and shutil.which("playwright") is None:  # noqa: S108  this path is the named scratch file for this check
        try:
            import playwright  # noqa: F401
        except ImportError:
            pytest.skip("not run: no browser in the test env")
    from betty_browser.server import app as browser_app
    from sample_biller.site import app as biller_app
    from sample_biller.site import reset_bills

    reset_bills()
    browser_port = _port()
    biller_port = _port()
    betty_port = _port()
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BETTY_MODE", "demo")
    monkeypatch.setenv("BETTY_AI", "mock")
    monkeypatch.setenv("BROWSER_URL", f"http://127.0.0.1:{browser_port}")
    monkeypatch.setenv("BROWSER_TOKEN", "test-browser-token")
    monkeypatch.setenv("BROWSER_DRIVER", "playwright")
    monkeypatch.setenv("ALLOWED_HOSTS", "127.0.0.1")
    monkeypatch.setenv("SAMPLE_BILLER_HOST", "127.0.0.1")
    monkeypatch.setenv("SAMPLE_BILLER_ORIGIN", f"http://127.0.0.1:{biller_port}")
    monkeypatch.setenv("AB_NO_THREADS", "1")
    monkeypatch.setenv("SESSION_SECRET", "test-session-secret")
    monkeypatch.setenv("LIGHTCHAIN_API_KEY", "")
    monkeypatch.delenv("OWNER_WALLET", raising=False)
    import server

    app = importlib.reload(server).app
    servers = [
        _serve(browser_app, browser_port),
        _serve(biller_app, biller_port),
        _serve(app, betty_port),
    ]
    # The page host must not be the sample host. Betty forwards that host to the biller.
    origin = f"http://localhost:{betty_port}"
    try:
        _wait_url(f"http://127.0.0.1:{browser_port}/health")
        _wait_url(f"http://127.0.0.1:{biller_port}/health")
        _wait_url(origin + "/api/health")
        first = Account.create()
        second = Account.create()
        with sync_playwright() as play:
            try:
                browser = play.chromium.launch(channel="chrome", headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
            except Exception:
                browser = play.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
            try:
                context = browser.new_context(viewport={"width": 1280, "height": 900})
                page = context.new_page()
                refused = _settle(page, first)
                _open_desk(page, origin)
                run_id, conf, _panel = _pay_sample(page)
                assert not refused, refused
                _reload_to(page, 'input[name="login_pin"]')
                _unlock(page)
                _open_bill(page)
                assert "PAID IN FULL" in page.locator("body").inner_text()
                assert conf in page.locator("body").inner_text()
                # A paid run cannot be moved to interrupted. Plant the stored maybe-paid row.
                database = server.app.state.box.db
                with database.lock:
                    database.conn.execute(
                        "UPDATE runs SET status=?, submitted=1 WHERE id=?",
                        ("interrupted", run_id),
                    )
                    database.conn.commit()
                _reload_to(page, 'input[name="login_pin"]')
                _unlock(page)
                _open_bill(page)
                _click(page, '[data-action="check-payment"]', timeout=20000)
                _pin_click(page, '[data-action="submit-pin"]', ".modal input[name='pin']")
                page.locator(".motion-paid").wait_for(state="visible", timeout=90000)
                panel = page.locator(".pay-panel").inner_text()
                assert conf in page.locator("body").inner_text()
                assert "Opening payment history" in panel
                for phrase in PAY_CLICKS:
                    assert phrase not in panel, panel
                assert not refused, refused
                context.close()
                _browser_clear(browser_port)
                time.sleep(55)
                other = browser.new_context(viewport={"width": 1280, "height": 900})
                page2 = other.new_page()
                refused2 = _settle(page2, second)
                _open_desk(page2, origin)
                _open_bill(page2)
                page2.locator('[data-action="pay-now"]').wait_for(state="visible", timeout=20000)
                _second_run, second_conf, steps = _pay_sample(page2)
                assert second_conf != conf
                assert "Opening the payment" in steps, steps
                assert not refused2, refused2
                other.close()
            finally:
                browser.close()
    finally:
        for item in servers:
            item.should_exit = True
        from betty_browser import server as browser_server

        for sid in list(getattr(browser_server, "_SESSIONS", {})):
            browser_server._drop(sid)
