"""A paired browser can pay a sample biller in Chrome. Pay now on the demo sample stays on the server."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_bill_page_offers_chrome_for_a_sample_vendor():
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    offer = view.split("function chromePayOffer", 1)[1].split("function runWhere", 1)[0]
    assert "sampleVendor(s, vendor)" in offer
    assert "chromePaired(s)" in offer
    assert "ND-1042" not in offer
    assert "b-nd5" not in offer
    detail = view.split("function billDetail", 1)[1].split("function chromePanel", 1)[0]
    assert "Pay in my Chrome" in detail
    assert 'data-action="pay-chrome"' in detail
    assert 'data-action="pay-now"' in detail
    assert "ND-1042" not in detail
    panel = view.split("function payPanel", 1)[1].split("function autopayCheckButton", 1)[0]
    assert 'run.browser_mode === "chrome" ? "pay-chrome" : "pay-now"' in panel


def test_chrome_pay_uses_the_same_start_and_an_empty_login():
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    assert '"pay-chrome": guard(payInChrome)' in app
    start = app.split("async function startPay(", 1)[1].split("async function payNow(", 1)[0]
    assert 'browser === "chrome"' in start
    assert 'prepareLogin(login, vendor, forceChrome ? "chrome" : "")' in start
    assert "Demo mode can only use the sample login." in start
    pay = app.split("async function payInChrome", 1)[1].split("async function payCode", 1)[0]
    assert 'startPay(el.dataset.id, "chrome")' in pay
    chunk = app.split("async function prepareLogin", 1)[1].split("async function pingChrome", 1)[0]
    assert 'browser === "chrome" ? "chrome" : runTarget(vendor)' in chunk
    assert 'return { browser_mode: "chrome", device_id: S.chromeDevice || "", login: {} };' in chunk


def test_chrome_open_carries_the_saved_method_and_checks():
    from chrome_browser import ChromeBrowser

    seen = {}

    class Hub:
        def online(self, _device_id):
            return True

        def push(self, _device_id, op, payload, run_id="", ttl=120.0):
            seen["op"] = op
            seen["run_id"] = run_id
            seen["payload"] = payload
            return "cmd-harbor"

        def wait_result(self, _command_id, _timeout):
            return {"ok": True}

    ChromeBrowser(Hub(), "abcdef0123456789", {
        "mode": "demo",
        "sample_host": "glass.example",
        "payee": "Harbor Glass",
        "amount_cents": 6400,
        "invoice_number": "HG-6621",
        "intent": "pay",
        "payment_method": "card saved on site",
        "site_checks": ["delivery-note", ""],
        "betty_checks": ["terms-box"],
    }, "run-harbor-6621").open("glass.example")
    assert seen["op"] == "open"
    assert seen["run_id"] == "run-harbor-6621"
    payload = seen["payload"]
    assert payload["payment_method"] == "card saved on site"
    assert payload["site_checks"] == ["delivery-note"]
    assert payload["betty_checks"] == ["terms-box"]
    assert payload["payee"] == "Harbor Glass"
    assert payload["amount_cents"] == 6400


def test_a_paired_chrome_choice_stays_on_chrome_for_the_sample_host(monkeypatch, tmp_path):
    from tests.test_api import _fresh
    import server

    client = _fresh(monkeypatch, tmp_path, mode="demo", SAMPLE_BILLER_HOST="biller.test")
    box = client.app.state.box
    chosen = server._browser_choice(box, {
        "browser_mode": "chrome",
        "device_id": "abcdef0123456789",
        "vendor_site": "https://biller.test/pay",
    })
    assert chosen["browser_mode"] == "chrome"
    assert chosen["device_id"] == "abcdef0123456789"
    missing = server._browser_choice(box, {
        "browser_mode": "chrome",
        "device_id": "not-a-device",
        "vendor_site": "https://biller.test/pay",
    })
    assert missing["browser_mode"] == "server"
    assert missing["device_id"] == ""
    plain = server._browser_choice(box, {"vendor_site": "https://biller.test/pay"})
    assert plain["browser_mode"] == "server"
