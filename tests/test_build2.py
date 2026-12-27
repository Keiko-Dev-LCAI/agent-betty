"""Build 2 pay runs. Offline: practice AI, HTML browser driver, local sample biller."""

import base64
import json
import os
import re
import socket
import subprocess
import threading
import time
from pathlib import Path

import httpx
import pytest
import uvicorn
from fastapi.testclient import TestClient

from actions import decide
from lightchain import Lightchain
from practice_ai import next_action
from sample_biller.site import BANNER, SAMPLE_PASSWORD, SAMPLE_USERNAME
from tests.buildnum import build_number
from tests.test_api import _agree_and_pin, _fresh, _sign_in, remember_desk_bills

ROOT = Path(__file__).resolve().parents[1]
PASSWORD = SAMPLE_PASSWORD
USERNAME = SAMPLE_USERNAME


@pytest.fixture(autouse=True)
def _html_browser(monkeypatch):
    monkeypatch.setenv("BROWSER_DRIVER", "html")
    monkeypatch.setenv("BROWSER_TOKEN", "test-browser-token")
    import betty_browser.server as browser
    monkeypatch.setattr(browser, "_driver_name", lambda: "html")


def _port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _serve(app, port: int) -> uvicorn.Server:
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", access_log=False)
    server = uvicorn.Server(config)
    server.install_signal_handlers = lambda: None
    threading.Thread(target=server.run, name=f"ab-{port}", daemon=True).start()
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


@pytest.fixture(scope="module")
def stack():
    from betty_browser.server import app as browser_app
    from sample_biller.site import app as biller_app
    from sample_biller.site import reset_bills

    browser_port = _port()
    biller_port = _port()
    servers = [_serve(browser_app, browser_port), _serve(biller_app, biller_port)]
    _wait_url(f"http://127.0.0.1:{browser_port}/health")
    _wait_url(f"http://127.0.0.1:{biller_port}/health")
    yield {"browser": browser_port, "biller": biller_port, "reset": reset_bills}
    for server in servers:
        server.should_exit = True
    from betty_browser import server as browser_server
    for sid in list(browser_server._SESSIONS):
        browser_server._drop(sid)


def _owner(client):
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers, "482913")
    return headers


def _card(port, **over):
    """The same fields startPay posts to /api/runs. payment_pin stays for older checks."""
    body = {
        "payment_pin": "482913",
        "bill_id": "b-nd5",
        "vendor_id": "",
        "payment_fingerprint": "",
        "invoice_number": "ND-1042",
        "amount_cents": 1200,
        "payee": "Northpier Dairy Co-op",
        "payment_method": "",
        "vendor_site": f"http://127.0.0.1:{port}/",
        "status": "Approved, waiting for Betty",
        "seed_day": "",
        "login_id": "login-sample",
        "browser_mode": "server",
        "device_id": "",
        "login": {"username": USERNAME, "password": PASSWORD},
        "contact": {},
        "policy": "",
        "sign_in_hosts": [],
    }
    body.update(over)
    body.pop("rev", None)
    from tests.termseal import digest

    body["terms_digest"] = digest(
        body.get("payee") or "",
        body.get("invoice_number") or "",
        body.get("vendor_site") or "",
        body.get("account_number") or "",
    )
    return body


def _approve(client, headers, bill_id, rev, port, **over):
    import server
    from payrun import promise_text, seal_terms
    from tests.termseal import digest
    from tests.test_api import _ensure_bill

    _ensure_bill(client, headers, bill_id)
    me = client.get("/api/me", headers=headers).json()
    site = over.get("vendor_site") or f"http://127.0.0.1:{port}/"
    payee = over.get("payee", "Northpier Dairy Co-op")
    invoice = over.get("invoice_number", "ND-1042")
    promise = promise_text(seal_terms(
        over.get("amount_cents", 1200),
        digest(payee, invoice, site),
    ))
    server.app.state.box.db.append_activity(
        me["business_id"], me["wallet"], "bill_approve", bill_id, "", "", str(rev), promise,
    )


def _release_run(client, headers, run_id, stack):
    import payrun

    end = time.time() + 20
    last = {}
    while time.time() < end:
        row = client.get(f"/api/runs/{run_id}", headers=headers)
        assert row.status_code == 200, row.text
        last = row.json()
        status = last.get("status")
        if status == "confirm":
            done = client.post(f"/api/runs/{run_id}/confirm", headers=headers, json={"payment_pin": "482913"})
            assert done.status_code == 200, done.text
        elif status in {"running", "starting", "needs_you"}:
            client.post(f"/api/runs/{run_id}/cancel", headers=headers)
        elif status in {"paid", "cancelled", "failed", "needs_review", "timed_out"}:
            break
        time.sleep(0.05)
    for _ in range(40):
        if not payrun.holding_secret(PASSWORD) and _browser_open(stack) == 0:
            return last
        time.sleep(0.05)
    return last


def _app(monkeypatch, tmp_path, stack, mode="demo", **extra):
    stack["reset"]()
    env = {
        "BETTY_AI": "mock",
        "BROWSER_URL": f"http://127.0.0.1:{stack['browser']}",
        "BROWSER_TOKEN": "test-browser-token",
        "SAMPLE_BILLER_HOST": "127.0.0.1",
        "SAMPLE_BILLER_ORIGIN": f"http://127.0.0.1:{stack['biller']}",
    }
    env.update(extra)
    if mode == "demo" and "ALLOWED_HOSTS" not in env:
        env["ALLOWED_HOSTS"] = "127.0.0.1"
    return remember_desk_bills(_fresh(monkeypatch, tmp_path, mode=mode, **env))


def _poll(client, headers, run_id, wanted, seconds=20):
    end = time.time() + seconds
    last = {}
    while time.time() < end:
        response = client.get(f"/api/runs/{run_id}", headers=headers)
        assert response.status_code == 200, response.text
        last = response.json()
        if last.get("status") in wanted:
            return last
        time.sleep(0.05)
    return last


def _rows(db, sql):
    return [dict(row) for row in db._all(sql)]


def _secret_free(blob: str):
    assert USERNAME not in blob
    assert PASSWORD not in blob


def _browser_open(stack) -> int:
    response = httpx.get(
        f"http://127.0.0.1:{stack['browser']}/sessions",
        headers={"Authorization": "Bearer test-browser-token"},
        timeout=2,
    )
    assert response.status_code == 200, response.text
    return int(response.json()["open"])


def _dump_server(client):
    import server

    box = server.app.state.box.db
    return json.dumps({
        "runs": _rows(box, "SELECT * FROM runs"),
        "activity": _rows(box, "SELECT * FROM activity"),
    })


def test_practice_ask_and_fail():
    ask = next_action({
        "title": "Check your code",
        "text": ["Enter the 6-digit code we sent"],
        "fields": [{"name": "code", "ref": "id:code", "type": "text", "value": ""}],
        "buttons": [],
    }, {})
    assert ask["action"] == "ask_user"
    failed = next_action({"title": "Error", "text": ["Something went wrong."], "buttons": []}, {})
    assert failed["action"] == "fail"


def _lightchain(content: str) -> Lightchain:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"id": "job-pay", "choices": [{"message": {"content": content}}]})

    return Lightchain(
        "https://chat.example/v1",
        "test-key",
        {"pay": "mistral-small:24b"},
        transport=httpx.MockTransport(handler),
        sleeper=lambda _seconds: None,
    )


def test_decide_good_double_and_junk():
    messages = [{"role": "user", "content": "{}"}]
    good = decide(_lightchain('{"action":"click","ref":"id:pay","text":"","why":"Opening the payment"}'), messages)
    assert good["action"] == "click"
    assert good["ai_job"] is True
    doubled = '{"action":"wait","ref":"","text":"","why":"first"}{"action":"click","ref":"id:pay","text":"","why":"second"}'
    first = decide(_lightchain(doubled), messages)
    assert first["action"] == "wait"
    assert first["why"] == "first"
    junk = decide(_lightchain("not json"), messages)
    assert junk["action"] == "fail"
    assert junk["why"] == "The AI worker's reply was not a clear answer. Nothing was clicked. Job job-pay."
    other = decide(_lightchain('{"ok":true}'), messages)
    assert other["action"] == "fail"
    assert other["why"] == "The AI worker's reply was not a clear answer. Nothing was clicked. Job job-pay."


def test_sample_js_login_and_phones():
    text = (ROOT / "static" / "js" / "sample.js").read_text(encoding="utf-8")
    assert USERNAME in text
    assert PASSWORD in text
    assert "(217) 555-0101" in text
    assert '"555-0101"' not in text


def test_sample_biller_banner_and_wrong_password():
    from sample_biller.site import app as biller_app

    client = TestClient(biller_app)
    page = client.get("/sign-in")
    assert page.status_code == 200
    assert BANNER in page.text
    bad = client.post(
        "/sign-in",
        content=b"username=demo-bakery&password=not-the-sample",
        headers={"content-type": "application/x-www-form-urlencoded"},
    )
    assert "That username or password is wrong." in bad.text
    assert "not-the-sample" not in bad.text


def _page_pay_fields() -> list[str]:
    source = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    start = source.split("async function startPay", 1)[1]
    posted = start.split('call("/api/runs"', 1)[1]
    body = posted.split("body:", 1)[1]
    body = body.split("\n  });", 1)[0]
    return re.findall(r"^\s{6}([A-Za-z_][A-Za-z0-9_]*)\s*:", body, re.M)


def test_pay_helper_sends_every_field_the_page_posts():
    fields = _page_pay_fields()
    assert fields, "the pay start body was not found"
    card = _card(9)
    missing = [name for name in fields if name not in card]
    assert not missing, missing
    assert "login_id" in fields
    assert "sign_in_hosts" not in fields


def test_sample_host_and_closed(monkeypatch, tmp_path):
    shown = _fresh(monkeypatch, tmp_path / "shown", mode="demo", SAMPLE_BILLER_HOST="testserver")
    page = shown.get("/sign-in")
    assert page.status_code == 200, page.text
    assert BANNER in page.text
    health = shown.get("/api/health")
    assert health.status_code == 404
    assert health.json()["detail"] == "Not found"
    posted = shown.post(
        "/sign-in",
        content=f"username={USERNAME}&password={PASSWORD}".encode(),
        headers={"content-type": "application/x-www-form-urlencoded"},
        follow_redirects=False,
    )
    assert posted.status_code == 303, posted.text
    cookies = posted.headers.get_list("set-cookie")
    assert any(item.startswith("sb=") for item in cookies)
    hidden = _fresh(monkeypatch, tmp_path / "hidden", SAMPLE_BILLER_HOST="biller.example")
    assert hidden.get("/sign-in").status_code == 404
    assert BANNER not in hidden.get("/").text
    closed = _fresh(monkeypatch, tmp_path / "closed", DEMO_CLOSED="1", SAMPLE_BILLER_HOST="testserver")
    home = closed.get("/")
    assert home.status_code == 200
    assert "The Agent Betty demo has ended." in home.text
    assert "github.com" not in home.text.lower()
    assert "<a " not in home.text
    custom = _fresh(
        monkeypatch, tmp_path / "repo", DEMO_CLOSED="1", SAMPLE_BILLER_HOST="testserver",
        PUBLIC_REPO_URL="https://example.com/betty",
    )
    assert "https://example.com/betty" in custom.get("/").text
    junk = _fresh(
        monkeypatch, tmp_path / "junk", DEMO_CLOSED="1", SAMPLE_BILLER_HOST="testserver",
        PUBLIC_REPO_URL="javascript:alert(1)",
    )
    assert "javascript:" not in junk.get("/").text
    assert BANNER not in home.text
    assert closed.get("/api/health").status_code == 200
    assert closed.get("/api/health").json()["build"] == build_number()
    assert closed.get("/api/config").status_code == 410
    assert closed.get("/api/me").status_code == 410
    same_host = closed.get("/sign-in")
    assert same_host.status_code == 404
    assert BANNER not in same_host.text
    off = _fresh(monkeypatch, tmp_path / "off", DEMO_CLOSED="1", SAMPLE_BILLER_HOST="biller.example")
    assert off.get("/sign-in").status_code == 404


def test_pay_refusals(monkeypatch, tmp_path, stack):
    client = _app(monkeypatch, tmp_path, stack, mode="demo")
    headers = _owner(client)
    over = client.post("/api/runs", headers=headers, json=_card(stack["biller"], invoice_number="ND-1004", amount_cents=40000))
    assert over.status_code == 403
    assert "spending limit" in over.text
    plain = client.post("/api/runs", headers=headers, json=_card(stack["biller"], status="Unpaid"))
    assert plain.status_code == 400
    assert "not approved" in plain.text
    other = client.post("/api/runs", headers=headers, json=_card(stack["biller"], vendor_site="https://evil.example/pay"))
    assert other.status_code == 403
    assert "sample biller" in other.text
    import server

    me = client.get("/api/me", headers=headers).json()
    server.app.state.box.db.add_security_alert(me["business_id"], "critical", "pin_fail", "Too many wrong payment PINs.", me["wallet"])
    blocked = client.post("/api/runs", headers=headers, json=_card(stack["biller"]))
    assert blocked.status_code == 403
    assert "Too many wrong payment PINs" in blocked.text
    assert "check it first" in blocked.text
    _secret_free(over.text + plain.text + other.text + blocked.text)
    assert not any(PASSWORD in json.dumps(row) for row in _rows(server.app.state.box.db, "SELECT * FROM runs"))


def test_payment_block_scope():
    from payrun import _block_text, _payment_blocks

    paper = {"id": "a", "rule": "vendor_changed", "name": "Paperbox Packaging", "vendor_id": "v-paper", "bill_ids": ["b-p1", "b-p2"]}
    dup = {"id": "d", "rule": "duplicate", "name": "Paperbox Packaging", "vendor_id": "v-paper", "bill_ids": ["b-p1", "b-p2"]}
    off = {"id": "o", "rule": "amount_off", "name": "Northpier Dairy Co-op", "vendor_id": "v-dairy", "bill_ids": ["b-nd5"]}
    other = {"id": "u", "rule": "paid_unconfirmed", "name": "Northpier Dairy Co-op", "vendor_id": "v-dairy", "bill_ids": ["b-other"]}
    browser = {
        "bill_id": "b-p1", "vendor_id": "v-paper",
        "bill_alerts": [paper, dup, off, other], "server_alerts": [], "critical_open": True,
    }
    assert _payment_blocks(browser) == []
    server = {"bill_id": "b-p1", "vendor_id": "v-paper", "server_alerts": [paper]}
    assert _block_text(_payment_blocks(server)) == "Paperbox Packaging alert: check it first"
    named = {"bill_id": "b-other", "vendor_id": "v-dairy", "server_alerts": [other]}
    assert _block_text(_payment_blocks(named)) == "Northpier Dairy Co-op alert: check it first"
    wide = {"bill_id": "b-nd5", "vendor_id": "v-dairy", "server_alerts": [{"id": "s", "rule": "pin_fail", "name": "Too many wrong payment PINs."}]}
    text = _block_text(_payment_blocks(wide))
    assert "Too many wrong payment PINs" in text
    assert "check it first" in text


def test_scoped_critical_leaves_nd1042_payable(monkeypatch, tmp_path, stack):
    client = _app(monkeypatch, tmp_path, stack, mode="demo")
    headers = _owner(client)
    import server

    me = client.get("/api/me", headers=headers).json()
    server.app.state.box.db.add_security_alert(
        me["business_id"], "critical", "vendor_bank", "Paperbox Packaging bank changed.", me["wallet"], vendor_id="v-paper",
    )
    paper = {"id": "a-paper", "rule": "vendor_changed", "name": "Paperbox Packaging", "vendor_id": "v-paper", "bill_ids": ["b-p1", "b-p2"]}
    dup = {"id": "a-dup", "rule": "duplicate", "name": "Paperbox Packaging", "vendor_id": "v-paper", "bill_ids": ["b-p1", "b-p2"]}
    off = {"id": "a-off", "rule": "amount_off", "name": "Northpier Dairy Co-op", "vendor_id": "v-dairy", "bill_ids": ["b-nd5"]}
    unpaid = {"id": "a-paid", "rule": "paid_unconfirmed", "name": "Northpier Dairy Co-op", "vendor_id": "v-dairy", "bill_ids": ["b-other"]}
    alerts = [paper, dup, off, unpaid]
    server.app.state.box.db.add_security_alert(
        me["business_id"], "warning", "paid_unconfirmed", "Northpier Dairy Co-op", me["wallet"], "", "b-other",
    )
    from tests.termseal import digest

    server.app.state.box.db.put_bill_terms(me["business_id"], "b-p1", 1, {
        "amount_cents": 100,
        "terms_digest": digest("Paperbox Packaging", "PB-1", "https://paper.example/pay"),
        "vendor_id": "v-paper",
        "due_date": "",
    })
    blocked = client.post("/api/runs", headers=headers, json=_card(
        stack["biller"], bill_id="b-p1", vendor_id="v-paper", invoice_number="PB-1", payee="Paperbox Packaging",
    ))
    assert blocked.status_code == 403
    assert "Paperbox Packaging bank changed" in blocked.text
    assert "check it first" in blocked.text
    other = client.post("/api/runs", headers=headers, json=_card(
        stack["biller"], bill_id="b-other", vendor_id="v-dairy", invoice_number="ND-9",
    ))
    assert other.status_code == 403
    assert "Northpier Dairy Co-op alert: check it first" in other.text
    legacy = client.post("/api/runs", headers=headers, json=_card(stack["biller"], critical_open=True, bill_alerts=[]))
    assert legacy.status_code == 422, legacy.text
    assert legacy.json()["detail"] == "That request was not valid: critical_open"
    plain = client.post("/api/runs", headers=headers, json=_card(stack["biller"]))
    assert plain.status_code == 400, plain.text
    assert "not approved" in plain.text
    _approve(client, headers, "b-nd5", 1, stack["biller"])
    forged = client.post("/api/runs", headers=headers, json=_card(stack["biller"], vendor_id="v-dairy", bill_alerts=alerts, critical_open=True))
    assert forged.status_code == 422, forged.text
    assert forged.json()["detail"] == "That request was not valid: bill_alerts"
    started = client.post("/api/runs", headers=headers, json=_card(stack["biller"], vendor_id="v-dairy"))
    assert started.status_code == 200, started.text
    _release_run(client, headers, started.json()["id"], stack)


def test_wake_retries_connect_and_refuses_http():
    import httpx
    from browser_client import BrowserClient, BrowserError

    client = BrowserClient("http://127.0.0.1:9", "token")
    calls = {"n": 0}

    def fail_then_ok():
        calls["n"] += 1
        if calls["n"] < 3:
            raise httpx.ConnectError("no")

        class Ok:
            status_code = 200

        return Ok()

    pauses = []
    client.wake(pause=lambda seconds: pauses.append(seconds), limit=45, opener=fail_then_ok)
    assert calls["n"] == 3
    assert pauses == [1.0, 2.0]

    def down():
        raise httpx.ConnectError("no")

    with pytest.raises(BrowserError, match="still waking up"):
        client.wake(pause=lambda _seconds: None, limit=0, opener=down)

    cold = {"n": 0}
    codes = [502, 503, 504]

    def cold_then_ok():
        cold["n"] += 1

        class Resp:
            status_code = 200 if cold["n"] > len(codes) else codes[cold["n"] - 1]

        return Resp()

    cold_pauses = []
    client.wake(pause=lambda seconds: cold_pauses.append(seconds), limit=45, opener=cold_then_ok)
    assert cold["n"] == 4
    assert cold_pauses == [1.0, 2.0, 4.0]

    refused = {"n": 0}

    def http_down():
        refused["n"] += 1

        class Down:
            status_code = 401

        return Down()

    with pytest.raises(BrowserError, match="signed in"):
        client.wake(pause=lambda _seconds: None, limit=45, opener=http_down)
    assert refused["n"] == 1
    bare = BrowserClient("", "")
    with pytest.raises(BrowserError, match="not set"):
        bare.wake()


def test_blocks_for_bill_js():
    src = (ROOT / "static/js/alerts.js").read_text(encoding="utf-8")
    src = re.sub(r'from "\./format\.js\?v=[^"]+"', 'from "./static/js/format.js"', src)
    bill = {"id": "b-nd5", "vendor_id": "v-dairy"}
    rows = [
        {"id": "paper", "rule": "vendor_changed", "severity": "critical", "status": "open", "kind": "bill", "vendor_id": "v-paper", "bill_ids": ["b-p1", "b-p2"], "name": "Paperbox Packaging"},
        {"id": "snoozed", "rule": "duplicate", "severity": "critical", "status": "snoozed", "kind": "bill", "vendor_id": "v-paper", "bill_ids": ["b-p1"], "name": "Paperbox Packaging"},
        {"id": "off", "rule": "amount_off", "severity": "warning", "status": "open", "kind": "bill", "vendor_id": "v-dairy", "bill_ids": ["b-nd5"]},
        {"id": "info", "rule": "team_change", "severity": "info", "status": "open", "kind": "security", "vendor_id": "", "bill_ids": "", "message": "Role changed."},
        {"id": "bank", "rule": "vendor_bank", "severity": "critical", "status": "open", "kind": "security", "vendor_id": "v-paper", "bill_ids": "", "message": "Paperbox Packaging bank changed."},
    ]
    paper = {"id": "b-p1", "vendor_id": "v-paper"}
    runner = (
        src
        + "\nconst bill = " + json.dumps(bill)
        + ";\nconst paper = " + json.dumps(paper)
        + ";\nconst rows = " + json.dumps(rows)
        + ";\nconst vendors = [{id:'v-paper', legal_name:'Paperbox Packaging'}];"
        + "\nconsole.log(JSON.stringify({dairy: blocksForBill(bill, rows).map((row) => row.id), paper: blocksForBill(paper, rows).map((row) => row.id), text: blockText(rows[0], vendors), pin: blockText({kind:'security', message:'Too many wrong payment PINs.'}), line: alertLineText(rows, vendors, '2026-12-18'), one: alertLineText([rows[0]], vendors, '2026-12-18')}));\n"
    )
    result = subprocess.run(["node", "--input-type=module", "-e", runner], cwd=ROOT, check=True, capture_output=True, text=True)  # noqa: S603, S607  argument list is written here; the shell is not used; the program name is a fixed tool, not a request value
    body = json.loads(result.stdout)
    assert body["dairy"] == []
    assert body["paper"] == ["paper", "snoozed", "bank"]
    assert body["text"] == "Paperbox Packaging alert: check it first"
    assert body["pin"] == "Too many wrong payment PINs alert: check it first"
    assert body["line"] == "3 critical alerts: Paperbox Packaging. Open alerts"
    assert body["one"] == "1 critical alert: Paperbox Packaging. Open alerts"


def test_save_paid_renders_the_stamp():
    src = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    body = src.split("async function savePaid", 1)[1].split("\nasync function ", 1)[0]
    assert "await loadDesk();\n  render();" in body


def test_rest_panel_uses_a_small_last_paid_line():
    src = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    rest = src.split("function rest(", 1)[1].split("function zoneOptions", 1)[0]
    assert "paidStampSVG" not in rest
    assert "Last paid" in src.split("function lastPaidLine", 1)[1].split("function rest", 1)[0]
    assert "s.page !== \"dashboard\"" in src
    detail = src.split("function billDetail", 1)[1].split("function markForm", 1)[0]
    assert "paidStampSVG" in detail


def test_five_wrong_pins_then_reset_lets_nd1042_pay(monkeypatch, tmp_path, stack):
    from eth_account import Account
    from eth_account.messages import encode_defunct

    client = _app(monkeypatch, tmp_path, stack, mode="demo")
    account, headers = _sign_in(client)
    _agree_and_pin(client, headers, "482913")
    _approve(client, headers, "b-nd5", 1, stack["biller"])
    started = client.post("/api/runs", headers=headers, json=_card(stack["biller"]))
    assert started.status_code == 200, started.text
    run_id = started.json()["id"]
    waiting = _poll(client, headers, run_id, {"confirm", "needs_review", "failed", "paid"}, 25)
    assert waiting.get("status") == "confirm", waiting
    for _ in range(5):
        wrong = client.post(f"/api/runs/{run_id}/confirm", headers=headers, json={"payment_pin": "9999"})
        assert wrong.status_code == 403
        assert "Wrong payment PIN." in wrong.text
    import payrun
    import server

    with payrun._LOCK:
        control = payrun._CONTROLS.get(run_id)
    if control:
        control.cancel.set()
    _poll(client, headers, run_id, {"cancelled", "failed", "needs_review", "interrupted", "paid"}, 20)
    me = client.get("/api/me", headers=headers).json()
    before = server.app.state.box.db.security_alerts(me["business_id"])
    pin_alerts = [row["message"] for row in before if row["rule"] == "pin_fail"]
    assert pin_alerts
    stamp = int(time.time())
    message = f"AgentBetty|demo-reset|{account.address.lower()}|{me['business_id']}|{stamp}"
    signed = Account.sign_message(encode_defunct(text=message), account.key)
    reset = client.post("/api/demo/reset", headers=headers, json={
        "payment_pin": "482913",
        "message": message,
        "signature": signed.signature.hex(),
    })
    assert reset.status_code == 200, reset.text
    kept = server.app.state.box.db.security_alerts(me["business_id"])
    assert [row["message"] for row in kept if row["rule"] == "pin_fail"] == pin_alerts
    person = server.app.state.box.db.member_by_id(me["member_id"])
    assert person["pay_fails"] == 5
    assert not person["pay_hard_lock"]
    assert person["pay_locked_until"]
    for _ in range(40):
        if not payrun.holding_secret(PASSWORD) and _browser_open(stack) == 0:
            break
        time.sleep(0.05)
    assert not payrun.holding_secret(PASSWORD)
    assert _browser_open(stack) == 0
    refused = client.post("/api/runs", headers=headers, json=_card(stack["biller"]))
    assert refused.status_code == 403, refused.text
    assert "Payments are locked for 15 minutes." in refused.text


def test_snoozed_critical_still_blocks_and_dismiss_is_refused(monkeypatch, tmp_path, stack):
    client = _app(monkeypatch, tmp_path, stack, mode="demo")
    headers = _owner(client)
    import server
    me = client.get("/api/me", headers=headers).json()
    aid = server.app.state.box.db.add_security_alert(
        me["business_id"], "critical", "pin_fail", "Too many wrong payment PINs.", me["wallet"],
    )
    refused = client.post(f"/api/alerts/security/{aid}", headers=headers, json={"action": "dismiss"})
    assert refused.status_code == 403
    assert "Check this alert" in refused.text
    snoozed = client.post(f"/api/alerts/security/{aid}", headers=headers, json={"action": "snooze", "for": "day", "payment_pin": "482913"})
    assert snoozed.status_code == 200, snoozed.text
    blocked = client.post("/api/runs", headers=headers, json=_card(stack["biller"]))
    assert blocked.status_code == 403
    assert "Too many wrong payment PINs" in blocked.text
    checked = client.post(f"/api/alerts/bill/duplicate:b-p1", headers=headers, json={"action": "checked"})
    assert checked.status_code == 400
    assert checked.json()["detail"] == "Enter your payment PIN."
    done = client.post(f"/api/alerts/bill/duplicate:b-p1", headers=headers, json={"action": "checked", "payment_pin": "482913"})
    assert done.status_code == 200, done.text
    actions = [row["action"] for row in server.app.state.box.db.activity(me["business_id"])]
    assert "alert_checked" in actions


def test_full_pay_run(monkeypatch, tmp_path, stack, caplog):
    caplog.set_level("INFO")
    client = _app(monkeypatch, tmp_path, stack, mode="demo")
    headers = _owner(client)
    _approve(client, headers, "b-nd5", 1, stack["biller"])
    started = client.post("/api/runs", headers=headers, json=_card(stack["biller"]))
    assert started.status_code == 200, started.text
    run_id = started.json()["id"]
    confirm = _poll(client, headers, run_id, {"confirm", "needs_review", "failed", "paid"}, 25)
    assert confirm.get("status") == "confirm", confirm
    assert confirm.get("screenshot", "").startswith("iVBORw0KGgo")
    assert confirm["review"]["host"] == "127.0.0.1"
    # Pay, then the review Confirm. One approval covers both.
    posted_for = ""
    posts = 0
    confirm_text = ""
    paid = dict(confirm)
    end = time.time() + 25
    while time.time() < end:
        status = paid.get("status")
        message = paid.get("last_message") or ""
        if status == "confirm" and message != posted_for:
            posts += 1
            assert posts == 1, paid
            again = client.post(
                f"/api/runs/{run_id}/confirm", headers=headers, json={"payment_pin": "482913"},
            )
            assert again.status_code == 200, again.text
            confirm_text += again.text
            posted_for = message
        elif status in {"paid", "needs_review", "failed"}:
            break
        time.sleep(0.05)
        response = client.get(f"/api/runs/{run_id}", headers=headers)
        assert response.status_code == 200, response.text
        paid = response.json()
    assert posts == 1, paid
    assert "stops once" in (posted_for or "").lower()
    assert paid.get("status") == "paid", paid
    assert paid.get("approvals_asked") == 1, paid
    assert paid.get("pins_checked") == 1, paid
    receipt = paid["receipt"]
    assert len(receipt["conf_number"]) >= 4
    assert receipt["paid_date"].count("-") == 2
    assert receipt["page_host"] == "127.0.0.1"
    raw = base64.b64decode(receipt["screenshot"])
    assert raw.startswith(b"\x89PNG")
    assert paid.get("ai_jobs", 0) >= 1
    import server

    db = server.app.state.box.db
    activity = _rows(db, "SELECT * FROM activity")
    paid_rows = [row for row in activity if row["action"] == "bill_paid" and row["target"] == "b-nd5"]
    assert len(paid_rows) == 1
    assert paid_rows[0]["details_ct"] == ""
    blob = started.text + confirm_text + json.dumps(confirm) + json.dumps(paid) + _dump_server(client) + caplog.text
    _secret_free(blob)
    for _ in range(40):
        if not __import__("payrun").holding_secret(PASSWORD) and _browser_open(stack) == 0:
            break
        time.sleep(0.05)
    assert not __import__("payrun").holding_secret(PASSWORD)
    assert _browser_open(stack) == 0


def test_amount_mismatch(monkeypatch, tmp_path, stack):
    client = _app(monkeypatch, tmp_path, stack, mode="demo")
    headers = _owner(client)
    _approve(
        client, headers, "b-mis", 1, stack["biller"],
        amount_cents=200, invoice_number="TEST-MISMATCH",
    )
    started = client.post("/api/runs", headers=headers, json=_card(
        stack["biller"], bill_id="b-mis", invoice_number="TEST-MISMATCH", amount_cents=200,
    ))
    assert started.status_code == 200, started.text
    done = _poll(client, headers, started.json()["id"], {"needs_review", "paid", "failed", "confirm"}, 25)
    assert done.get("status") == "needs_review", done
    assert "amount" in (done.get("last_message") or "").lower()
    import server

    activity = _rows(server.app.state.box.db, "SELECT action, target FROM activity")
    assert not any(row["action"] == "bill_paid" for row in activity)


def test_cancel_and_timeout_wipe(monkeypatch, tmp_path, stack):
    import payrun

    client = _app(monkeypatch, tmp_path, stack, mode="demo")
    headers = _owner(client)
    _approve(client, headers, "b-nd5", 1, stack["biller"])
    started = client.post("/api/runs", headers=headers, json=_card(
        stack["biller"], login={"username": "demo-2fa", "password": PASSWORD},
    ))
    assert started.status_code == 200, started.text
    run_id = started.json()["id"]
    paused = _poll(client, headers, run_id, {"needs_you", "failed", "needs_review", "timed_out"}, 20)
    assert paused.get("status") == "needs_you", paused
    assert payrun.holding_secret(PASSWORD)
    cancelled = client.post(f"/api/runs/{run_id}/cancel", headers=headers)
    assert cancelled.status_code == 200, cancelled.text
    finished = _poll(client, headers, run_id, {"cancelled", "failed", "timed_out"}, 15)
    assert finished.get("status") == "cancelled", finished
    for _ in range(40):
        if not payrun.holding_secret(PASSWORD) and _browser_open(stack) == 0:
            break
        time.sleep(0.05)
    assert not payrun.holding_secret(PASSWORD)
    assert _browser_open(stack) == 0

    timed = _app(
        monkeypatch, tmp_path / "timed", stack, mode="demo", BROWSER_RUN_TIMEOUT_SECONDS="1",
    )
    headers = _owner(timed)
    _approve(timed, headers, "b-2fa", 1, stack["biller"])
    started = timed.post("/api/runs", headers=headers, json=_card(
        stack["biller"], bill_id="b-2fa", login={"username": "demo-2fa", "password": PASSWORD},
    ))
    assert started.status_code == 200, started.text
    run_id = started.json()["id"]
    saw_you = False
    end = time.time() + 8
    last = {}
    while time.time() < end:
        response = timed.get(f"/api/runs/{run_id}", headers=headers)
        last = response.json()
        if last.get("status") == "needs_you":
            saw_you = True
            assert payrun.holding_secret(PASSWORD)
        if last.get("status") in {"timed_out", "failed", "cancelled", "needs_review"}:
            break
        time.sleep(0.02)
    assert saw_you, last
    assert last.get("status") == "timed_out", last
    for _ in range(40):
        if not payrun.holding_secret(PASSWORD) and _browser_open(stack) == 0:
            break
        time.sleep(0.05)
    assert not payrun.holding_secret(PASSWORD)
    assert _browser_open(stack) == 0


def _biller_sign_in(client):
    return client.post(
        "/sign-in",
        content=f"username={USERNAME}&password={PASSWORD}".encode(),
        headers={"content-type": "application/x-www-form-urlencoded"},
    )


def _pay_nd1042(client) -> str:
    signed = _biller_sign_in(client)
    assert signed.status_code == 200, signed.text
    assert "bill-ND-1042" in signed.text
    review = client.post("/bills/ND-1042/review")
    assert review.status_code == 200, review.text
    assert "$12.00" in review.text
    done = client.post("/bills/ND-1042/confirm")
    assert done.status_code == 200, done.text
    assert "Confirmation number" in done.text
    assert "Amount paid $12.00" in done.text
    return done.text


def test_practice_pay_test_does_not_unlock(monkeypatch, tmp_path, stack):
    from sample_biller.site import app as biller_app

    client = _app(monkeypatch, tmp_path, stack, mode="demo")
    headers = _owner(client)
    visitor = TestClient(biller_app)
    signed = _biller_sign_in(visitor)
    assert "ND-1042" in signed.text
    result = client.post("/api/settings/pay-test", headers=headers, json={"payment_pin": "482913", "model": "mistral-small:24b"})
    assert result.status_code == 200, result.text
    body = result.json()
    assert body["message"] == "Practice mode: this doesn't unlock real models"
    assert body["passed"] == 3
    import server

    me = client.get("/api/me", headers=headers).json()
    assert "mistral-small:24b" in me["pay_tested"]
    biz = server.app.state.box.db.business(me["business_id"])
    assert json.loads(biz["unlocked_json"]) == []
    actions = [row["action"] for row in _rows(server.app.state.box.db, "SELECT action FROM activity")]
    assert "model_unlock" not in actions
    assert "pay_test_approve" in actions
    assert not any(row["action"] == "bill_approve" and row["target"] == "pay-test" for row in _rows(server.app.state.box.db, "SELECT action, target FROM activity"))
    still = visitor.get("/bills/ND-1042")
    assert "Pay with saved card" in still.text
    stack["reset"]()
    still = visitor.get("/bills/ND-1042")
    assert "Pay with saved card" in still.text
    reviewed = visitor.post("/bills/ND-1042/review")
    assert "$12.00" in reviewed.text
    done = visitor.post("/bills/ND-1042/confirm")
    assert "Confirmation number" in done.text


def test_two_sample_sessions_each_pay_nd1042():
    from sample_biller.site import app as biller_app

    first = TestClient(biller_app)
    second = TestClient(biller_app)
    paid_first = _pay_nd1042(first)
    paid_second = _pay_nd1042(second)
    assert paid_first != paid_second
    closed = first.get("/account")
    assert "bill-ND-1042" not in closed.text
    other = second.get("/account")
    assert "bill-ND-1042" not in other.text


def test_expired_sample_session_is_dropped():
    from sample_biller import site

    client = TestClient(site.app)
    signed = _biller_sign_in(client)
    assert "bill-ND-1042" in signed.text
    sid = client.cookies.get("sb")
    assert sid in site.SESSIONS
    site.SESSIONS[sid]["seen"] = time.time() - site.SESSION_IDLE_SECONDS - 5
    site.reset_bills()
    page = client.get("/account")
    assert "Sign in" in page.text
    assert "bill-ND-1042" not in page.text


def test_sample_session_cap_drops_oldest():
    from sample_biller import site

    saved = dict(site.SESSIONS)
    try:
        site.SESSIONS.clear()
        now = time.time()
        for index in range(site.SESSION_CAP):
            site.SESSIONS[f"old-{index}"] = {
                "user": USERNAME,
                "twofa": True,
                "seen": now + index,
                "bills": {},
                "ip": "testclient",
                "space": "public",
            }
        client = TestClient(site.app)
        signed = _biller_sign_in(client)
        assert "bill-ND-1042" in signed.text
        assert len(site.SESSIONS) == site.SESSION_CAP
        assert "old-0" not in site.SESSIONS
        assert client.cookies.get("sb") in site.SESSIONS
    finally:
        site.SESSIONS.clear()
        site.SESSIONS.update(saved)


def test_approval_rev_gate(monkeypatch, tmp_path, stack):
    from chainlog import verify_chain

    client = _app(monkeypatch, tmp_path, stack, mode="demo")
    headers = _owner(client)
    forged = client.post("/api/runs", headers=headers, json=_card(stack["biller"], rev=1))
    assert forged.status_code == 400, forged.text
    assert forged.json()["detail"] == "This bill is not approved."
    import server as server_mod

    me_now = client.get("/api/me", headers=headers).json()
    server_mod.app.state.box.db.append_activity(
        me_now["business_id"], me_now["wallet"], "pay_test_approve", "b-nd5", "", "", "1",
    )
    borrowed = client.post("/api/runs", headers=headers, json=_card(stack["biller"], rev=1))
    assert borrowed.status_code == 400, borrowed.text
    assert borrowed.json()["detail"] == "This bill is not approved."
    import server

    me = client.get("/api/me", headers=headers).json()
    db = server.app.state.box.db
    from payrun import promise_text, seal_terms

    from tests.termseal import digest

    sealed = promise_text(seal_terms(
        1200, digest("Northpier Dairy Co-op", "ND-1042", f"http://127.0.0.1:{stack['biller']}/"),
    ))
    db.append_activity(me["business_id"], me["wallet"], "bill_approve", "b-edit", "", "", "4", sealed)
    db.append_activity(me["business_id"], me["wallet"], "bill_edit", "b-edit", "", "", "")
    edited = client.post("/api/runs", headers=headers, json=_card(stack["biller"], bill_id="b-edit", rev=4))
    assert edited.status_code == 400, edited.text
    assert edited.json()["detail"] == "This bill is not approved."
    from tests.test_api import _bill

    _bill(client, headers, "b-ok")
    db.append_activity(me["business_id"], me["wallet"], "bill_approve", "b-ok", "", "", "1", sealed)
    started = client.post("/api/runs", headers=headers, json=_card(stack["biller"], bill_id="b-ok", rev=1))
    assert started.status_code == 200, started.text
    rows = [dict(row) for row in db.activity(me["business_id"])]
    assert verify_chain(rows)
    released = _release_run(client, headers, started.json()["id"], stack)
    assert released.get("status") in {"paid", "cancelled", "failed", "needs_review", "timed_out"}
    assert _browser_open(stack) == 0


def test_seed_version_ignores_a_build_bump():
    import shutil
    import subprocess

    node = shutil.which("node")
    assert node, "node is required to check the seed banner"
    script = """
import { SEED_VERSION, seedIsStale } from "./static/js/sample.js";
if (SEED_VERSION !== "8") process.exit(2);
if (seedIsStale("8")) process.exit(3);
if (!seedIsStale("6")) process.exit(6);
if (!seedIsStale("")) process.exit(4);
if (!seedIsStale("5")) process.exit(5);
console.log("ok");
"""
    ran = subprocess.run([node, "--input-type=module", "--eval", script], cwd=ROOT, capture_output=True, text=True, check=False)  # noqa: S603  argument list is written here; the shell is not used
    assert ran.returncode == 0, ran.stderr
    assert ran.stdout.strip() == "ok"


def test_demo_seed_sources():
    server_text = (ROOT / "server.py").read_text(encoding="utf-8")
    view = (ROOT / "static" / "js" / "view.js").read_text(encoding="utf-8")
    app = (ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")
    sample = (ROOT / "static" / "js" / "sample.js").read_text(encoding="utf-8")
    security = (ROOT / "SECURITY.md").read_text(encoding="utf-8")
    pay = (ROOT / "payrun.py").read_text(encoding="utf-8")
    build = server_text.split('BUILD = "', 1)[1].split('"', 1)[0]
    assert f'export const BUILD = "{build}"' in view
    assert "company.profile.seed_version = SEED_VERSION" in app
    assert 'export const SEED_VERSION = "8"' in (ROOT / "static" / "js" / "sample.js").read_text(encoding="utf-8")
    assert "seed_version: prev.seed_version || \"\"" in app
    assert "sample_biller_url" in app
    assert 'putBill(bill, "approve", payPin)' in app
    assert "rev: bill.rev" not in app
    dairy = sample.split('id: "v-dairy"', 1)[1].split("});", 1)[0]
    assert "Northpier Dairy Co-op" in dairy
    assert "sample_site: true" in dairy
    bill = next(line for line in sample.splitlines() if "ND-1042" in line)
    assert "1200" in bill
    assert "Approved, waiting for Betty" in bill
    sentence = "Puts the sample bills, vendors and logins back to the latest build. Your team and PINs stay."
    assert sentence in view
    settings = view.split("function settings", 1)[1]
    assert settings.index("if (!owner)") < settings.index("demo-tools")
    assert 's.config.ai_mode === "mock"' in view
    assert "reset_bills" not in pay
    assert "the amount the signed-in person's browser decrypted" in security
    assert "human confirm screen" in security
