"""Part B: biller autopay. One wallet unlock. The push text names nothing."""

import json
import socket
import threading
import time
from pathlib import Path

import httpx
import pytest
import uvicorn

from autopay import AUTOPAY_TEXT, confirm_text, judge_check
from payrun import autopay_navigation
from practice_ai import SENSITIVE_STOP, next_action
from sample_biller.site import (
    CHARGE_CONF,
    CHARGE_INVOICE,
    FORM_POSTS,
    SAMPLE_PASSWORD,
    SAMPLE_USERNAME,
)
from tests.test_api import _agree_and_pin, _bill as save_bill, _fresh, _sign_in
from tests.test_build2 import _browser_open

ROOT = Path(__file__).resolve().parents[1]
PIN = "482913"


@pytest.fixture(scope="module", autouse=True)
def _html_browser():
    import os

    import betty_browser.server as browser

    prior = {name: os.environ.get(name) for name in ("BROWSER_DRIVER", "BROWSER_TOKEN")}
    os.environ["BROWSER_DRIVER"] = "html"
    os.environ["BROWSER_TOKEN"] = "test-browser-token"  # noqa: S105  this stand-in is not a credential
    previous = browser._driver_name
    browser._driver_name = lambda: "html"
    yield
    browser._driver_name = previous
    for name, old in prior.items():
        if old is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = old
USERNAME = SAMPLE_USERNAME
PASSWORD = SAMPLE_PASSWORD


def _owner(client):
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    return headers


def _port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _serve(app, port: int) -> uvicorn.Server:
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", access_log=False)
    server = uvicorn.Server(config)
    server.install_signal_handlers = lambda: None
    threading.Thread(target=server.run, name=f"ab-auto-{port}", daemon=True).start()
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


def _app(monkeypatch, tmp_path, stack):
    stack["reset"]()
    return _fresh(
        monkeypatch,
        tmp_path,
        mode="demo",
        BETTY_AI="mock",
        BROWSER_URL=f"http://127.0.0.1:{stack['browser']}",
        BROWSER_TOKEN="test-browser-token",  # noqa: S106  this stand-in is not a credential
        ALLOWED_HOSTS="127.0.0.1",
        SAMPLE_BILLER_HOST="127.0.0.1",
        SAMPLE_BILLER_ORIGIN=f"http://127.0.0.1:{stack['biller']}",
    )


def _body(port, **over):
    body = {
        "vendor_id": "v-dairy",
        "vendor_site": f"http://127.0.0.1:{port}/",
        "browser_mode": "server",
        "device_id": "",
        "login": {"username": USERNAME, "password": PASSWORD},
        "today": "2026-12-20",
        "max_cents": 5000,
        "bills": [],
        "sign_in_hosts": [],
    }
    body.update(over)
    return body


def _walk(client, headers, run_id, seconds=25):
    end = time.time() + seconds
    last = {}
    confirmed = False
    while time.time() < end:
        response = client.get(f"/api/runs/{run_id}", headers=headers)
        assert response.status_code == 200
        last = response.json()
        status = last.get("status")
        if status == "confirm" and not confirmed:
            done = client.post(
                f"/api/runs/{run_id}/confirm",
                headers=headers,
                json={"payment_pin": PIN},
            )
            assert done.status_code == 200
            confirmed = True
        elif status in {"paid", "done", "needs_review", "failed", "cancelled", "timed_out"}:
            return last
        time.sleep(0.05)
    return last


def _settled(stack):
    import payrun

    for _ in range(40):
        if not payrun.holding_secret(PASSWORD) and _browser_open(stack) == 0:
            return
        time.sleep(0.05)


def _entries(client, headers):
    listed = client.get("/api/activity", headers=headers)
    assert listed.status_code == 200
    return listed.json()["entries"]


def _paid(client, headers, bill_id):
    return [row for row in _entries(client, headers) if row["action"] == "bill_paid" and row["target"] == bill_id]


def _charge(amount="$12.00"):
    return {
        "title": "Charge history",
        "host": "127.0.0.1",
        "text": [
            f"Invoice {CHARGE_INVOICE}",
            f"Confirmation number {CHARGE_CONF}",
            f"Amount paid {amount}",
            "Payment date December 20, 2026",
            "Site host 127.0.0.1",
        ],
        "headings": [{"text": "Charge history"}],
        "buttons": [],
        "fields": [],
    }


def _bill(cents=1200, **over):
    bill = {
        "id": "b-nd5",
        "invoice_number": CHARGE_INVOICE,
        "amount_cents": cents,
        "due_date": "2026-12-20",
        "vendor_id": "v-dairy",
        "payee": "Northpier Dairy Co-op",
    }
    bill.update(over)
    return bill


def _spec(**over):
    spec = {
        "vendor_id": "v-dairy",
        "vendor_site": "http://127.0.0.1/",
        "today": "2026-12-20",
        "max_cents": 5000,
        "bills": [_bill()],
    }
    spec.update(over)
    return spec


def test_push_text_names_nothing(tmp_path):
    from payrun import _messages
    from tests.bzutil import screen_html

    assert AUTOPAY_TEXT == "Agent Betty: autopay bills to check"
    assert "$" not in AUTOPAY_TEXT
    assert "Northpier" not in AUTOPAY_TEXT
    sent = _messages(
        {"invoice_number": "HK-4419", "payee": "Hearth Kiln", "amount_cents": 2640},
        {"title": "Review", "text": ["Pay $26.40 to Hearth Kiln?"]},
    )
    assert "this outline" in sent[0]["content"]
    assert "HK-4419" in sent[1]["content"]
    assert "HK-4419" not in AUTOPAY_TEXT
    painted = screen_html(tmp_path, {
        "screen": "app",
        "page": "dashboard",
        "today": "2026-12-20",
        "activity": [],
        "docs": {"bills": [], "vendors": [], "logins": []},
        "config": {"ai_mode": "mock", "mode": "self-hosted"},
        "me": {"effective_role": "owner", "role": "owner"},
        "autopayRun": {"id": "ap-kiln", "status": "confirm", "steps": []},
    })
    html = painted["html"]
    start = html.index('data-action="autopay-confirm"')
    button = html[start:html.index(">", start)]
    assert "disabled" in button
    note = confirm_text("pay.example", True)
    assert note == "Turn on autopay on pay.example using the payment method already saved there"
    assert "$" not in note


def test_reached_when_the_saved_control_already_matches():
    from autopay import reached

    on = {"buttons": [{"ref": "b1", "text": "Turn autopay off", "role": "switch", "aria_pressed": "true"}]}
    off = {"buttons": [{"ref": "b1", "text": "Turn autopay on", "role": "switch", "aria_pressed": "false"}]}
    assert reached("autopay_on", on) is True
    assert reached("autopay_on", off) is False
    assert reached("autopay_off", off) is True
    assert reached("autopay_off", on) is False
    assert reached("pay", on) is False
    mixed = {"buttons": [
        {"ref": "b1", "role": "switch", "aria_pressed": "true"},
        {"ref": "b2", "role": "switch", "aria_pressed": "false"},
    ]}
    assert reached("autopay_on", mixed) is False


def test_saved_card_line_is_not_a_new_card():
    outline = {
        "title": "Autopay settings",
        "text": ["card ending 4242 SAMPLE", "Autopay is off"],
        "headings": [{"text": "Autopay settings"}],
        "fields": [],
        "buttons": [{"ref": "b1", "text": "Turn autopay on"}],
    }
    action = next_action(outline, {"intent": "autopay_on"})
    assert action["action"] == "click"
    assert action["ref"] == "b1"
    on = dict(outline)
    on["text"] = ["card ending 4242 SAMPLE", "Autopay is on"]
    assert next_action(on, {"intent": "autopay_on"})["action"] == "done"


def test_new_card_page_is_refused():
    outline = {
        "title": "Add a card",
        "text": [],
        "headings": [{"text": "Add a payment method"}],
        "fields": [
            {"ref": "f1", "name": "card_number", "label": "Card number", "type": "text", "value": ""},
            {"ref": "f2", "name": "bank_account", "label": "Bank account", "type": "text", "value": ""},
        ],
        "buttons": [{"ref": "b1", "text": "Save card"}],
    }
    action = next_action(outline, {"intent": "autopay_on"})
    assert action["action"] == "fail"
    assert action["why"] == SENSITIVE_STOP


def test_check_opens_charge_history_without_asking_the_model():
    outline = {
        "title": "Open bills",
        "text": ["Invoice TEST-MISMATCH"],
        "buttons": [
            {"ref": "bill", "text": "Invoice TEST-MISMATCH · $1.00"},
            {"ref": "charges", "text": "Charge history"},
        ],
    }
    called = {"n": 0}

    def model():
        called["n"] += 1
        return {"action": "fail", "ref": "", "text": "", "why": "The bill is not on this site."}

    action = autopay_navigation({"intent": "autopay_check"}, outline, model)
    assert called["n"] == 0
    assert action["action"] == "click"
    assert action["ref"] == "charges"


def test_check_asks_the_model_when_the_page_has_no_control():
    outline = {"title": "Account", "text": [], "buttons": []}
    called = {"n": 0}

    def model():
        called["n"] += 1
        return {"action": "wait", "ref": "", "text": "", "why": "Looking."}

    action = autopay_navigation({"intent": "autopay_check"}, outline, model)
    assert called["n"] == 1
    assert action["why"] == "Looking."


def test_pay_path_still_opens_the_invoice():
    outline = {
        "title": "Open bills",
        "text": [],
        "headings": [],
        "fields": [],
        "buttons": [
            {"ref": "bill", "text": "Invoice ND-1042 · $12.00 · due December 20, 2026"},
            {"ref": "auto", "text": "Autopay settings"},
        ],
    }
    action = next_action(outline, {"invoice_number": "ND-1042"})
    assert action["action"] == "click"
    assert action["ref"] == "bill"


def test_check_matches_a_charge_and_flags_a_wrong_amount():
    matched = judge_check(_spec(), _charge())
    assert matched["status"] == "paid"
    assert matched["matches"][0]["conf_number"] == CHARGE_CONF
    assert matched["matches"][0]["bill_id"] == "b-nd5"
    assert "$" not in matched["message"]
    wrong = judge_check(_spec(bills=[_bill(6000)]), _charge())
    assert wrong["status"] == "needs_review"
    assert wrong["matches"] == []
    high = judge_check(_spec(max_cents=1000), _charge())
    assert high["status"] == "paid"
    assert high["alerts"][0]["rule"] == "autopay_high"
    assert high["alerts"][0]["severity"] == "warning"
    assert "$" not in high["alerts"][0]["message"]
    off_amount = judge_check(_spec(max_cents=-1, bills=[_bill(amount_off=True)]), _charge())
    assert off_amount["status"] == "paid"
    assert off_amount["alerts"][0]["rule"] == "autopay_high"


def test_missing_charge_is_vendor_scoped():
    late = judge_check(
        _spec(today="2026-12-16", bills=[_bill(due_date="2026-12-01")]),
        {"title": "Charge history", "text": ["No autopay charges"], "headings": [], "host": "127.0.0.1"},
    )
    assert late["status"] == "needs_review"
    assert late["matches"] == []
    assert late["alerts"][0]["rule"] == "autopay_missing"
    assert late["alerts"][0]["severity"] == "critical"
    assert late["alerts"][0]["vendor_id"] == "v-dairy"
    assert "$" not in late["alerts"][0]["message"]
    off = judge_check(
        _spec(),
        {"title": "Charge history", "text": ["Autopay is off"], "headings": [], "host": "127.0.0.1"},
    )
    assert off["status"] == "needs_review"
    assert off["matches"] == []
    assert off["alerts"][0]["rule"] == "autopay_off"
    assert off["alerts"][0]["message"] == "Autopay is off for this vendor."


def test_setup_needs_a_pin(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="demo", BETTY_AI="mock")
    headers = _owner(client)
    refused = client.post("/api/autopay/setup", headers=headers, json={"on": True, "vendor_id": "v-dairy"})
    assert refused.status_code == 400
    assert refused.json()["detail"] == "Enter your payment PIN."


def test_remind_stores_no_report_content(monkeypatch, tmp_path):
    import server

    client = _fresh(monkeypatch, tmp_path, mode="demo", BETTY_AI="mock")
    headers = _owner(client)
    me = client.get("/api/me", headers=headers).json()
    saved = client.post(
        "/api/autopay/remind",
        headers=headers,
        json={"vendor_id": "v-dairy", "dues": ["2026-12-20"]},
    )
    assert saved.status_code == 200
    assert saved.json()["saved"] == 1
    rows = server.app.state.box.db._all(
        "SELECT kind, bill_id FROM reminders WHERE business_id=? AND kind='autopay'",
        (me["business_id"],),
    )
    assert len(rows) == 1
    assert rows[0]["bill_id"] == "v-dairy:2026-12-20"
    blob = json.dumps([dict(row) for row in rows])
    assert "Northpier" not in blob
    assert "$" not in blob


def test_practice_turns_autopay_on_and_check_stamps(monkeypatch, tmp_path, stack):
    client = _app(monkeypatch, tmp_path, stack)
    headers = _owner(client)
    started = client.post(
        "/api/autopay/setup",
        headers=headers,
        json={**_body(stack["biller"]), "on": True, "payment_pin": PIN},
    )
    assert started.status_code == 200
    turned = _walk(client, headers, started.json()["id"])
    _settled(stack)
    assert turned["status"] == "done", turned.get("status")
    assert turned.get("autopay", {}).get("state") == "on"
    assert PASSWORD not in json.dumps(turned)
    ons = [row for row in _entries(client, headers) if row["action"] == "autopay_on"]
    assert ons[-1]["target"] == "v-dairy"
    save_bill(
        client, headers, "b-nd5",
        amount_cents=1200,
        payee="Northpier Dairy Co-op",
        invoice_number=CHARGE_INVOICE,
        vendor_id="v-dairy",
        vendor_site=f"http://127.0.0.1:{stack['biller']}/",
        due_date="2026-12-20",
    )
    checked = client.post("/api/autopay/check", headers=headers, json=_body(
        stack["biller"],
        bills=[_bill()],
    ))
    assert checked.status_code == 200
    stamped = _walk(client, headers, checked.json()["id"])
    _settled(stack)
    assert stamped["status"] == "paid", stamped.get("last_message")
    assert stamped["matches"][0]["conf_number"] == CHARGE_CONF
    assert _paid(client, headers, "b-nd5")
    assert PASSWORD not in json.dumps(stamped)
    before = len(_paid(client, headers, "b-nd5"))
    save_bill(
        client, headers, "b-nd5-off",
        amount_cents=6400,
        payee="Northpier Dairy Co-op",
        invoice_number="ND-6400",
        vendor_id="v-dairy",
        vendor_site=f"http://127.0.0.1:{stack['biller']}/",
        due_date="2026-12-20",
    )
    wrong = client.post("/api/autopay/check", headers=headers, json=_body(
        stack["biller"],
        bills=[_bill(1, id="b-nd5-off")],
    ))
    assert wrong.status_code == 200
    missed = _walk(client, headers, wrong.json()["id"])
    _settled(stack)
    assert missed["status"] == "needs_review"
    assert not missed.get("matches")
    assert len(_paid(client, headers, "b-nd5")) == before
    assert _paid(client, headers, "b-nd5-off") == []


def test_autopay_still_pays_after_the_sample_site_restarts(monkeypatch, tmp_path, stack):
    monkeypatch.setenv("SAMPLE_STATE_PATH", str(tmp_path / "sample-state.json"))
    client = _app(monkeypatch, tmp_path, stack)
    headers = _owner(client)
    started = client.post(
        "/api/autopay/setup",
        headers=headers,
        json={**_body(stack["biller"]), "on": True, "payment_pin": PIN},
    )
    assert started.status_code == 200
    turned = _walk(client, headers, started.json()["id"])
    _settled(stack)
    assert turned.get("autopay", {}).get("state") == "on", turned.get("status")
    from sample_biller import site
    site.drop_memory()
    save_bill(
        client, headers, "b-nd5",
        amount_cents=1200,
        payee="Northpier Dairy Co-op",
        invoice_number=CHARGE_INVOICE,
        vendor_id="v-dairy",
        vendor_site=f"http://127.0.0.1:{stack['biller']}/",
        due_date="2026-12-20",
    )
    checked = client.post("/api/autopay/check", headers=headers, json=_body(
        stack["biller"],
        bills=[_bill()],
    ))
    assert checked.status_code == 200
    stamped = _walk(client, headers, checked.json()["id"])
    _settled(stack)
    assert stamped["status"] == "paid", stamped.get("last_message")
    assert _paid(client, headers, "b-nd5")


def test_card_page_does_not_post(monkeypatch, tmp_path, stack):
    client = _app(monkeypatch, tmp_path, stack)
    headers = _owner(client)
    before = FORM_POSTS.get("card", 0)
    started = client.post(
        "/api/autopay/setup",
        headers=headers,
        json={
            **_body(stack["biller"], vendor_site=f"http://127.0.0.1:{stack['biller']}/autopay-new-card"),
            "on": True,
            "payment_pin": PIN,
        },
    )
    assert started.status_code == 200
    stopped = _walk(client, headers, started.json()["id"])
    _settled(stack)
    assert stopped["status"] == "failed"
    assert stopped.get("last_message") == "Betty stopped: this step isn't allowed"
    assert FORM_POSTS.get("card", 0) == before
    assert PASSWORD not in json.dumps(stopped)
