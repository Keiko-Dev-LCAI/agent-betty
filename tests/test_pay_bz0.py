"""BZ0 pay repairs. Inputs here are not the task's examples."""

import importlib.util
import json
from pathlib import Path

from eth_account import Account

import agents_a2a
import outside_agent
from agents_a2a import INTENT_BLOCKS, INTENT_RELEASED, SENT_CHAIN, settle_lcai_intents
from betty_browser.drivers import HtmlSession
from browser_client import BrowserError
from chrome_browser import ChromeBrowser
from extension_hub import Hub
from guards import StepBlocked
from paygate import click_rule, control_state, pay_gate
from payrun import Control, _CONTROLS, _LOCK, _drive, _end_chrome, _pay_click

_spec = importlib.util.spec_from_file_location("betty_bz0_a2a", Path(__file__).with_name("test_agents_a2a.py"))
_a2a = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_a2a)

_spec2 = importlib.util.spec_from_file_location("betty_bz0_out", Path(__file__).with_name("test_outside_agents.py"))
_out = importlib.util.module_from_spec(_spec2)
_spec2.loader.exec_module(_out)

PIN = _a2a._api._agree_and_pin.__defaults__[0]


def _page(text, buttons):
    return {
        "title": "Kvitto",
        "host": "kiln.example",
        "text": text,
        "cells": [],
        "fields": [],
        "buttons": buttons,
    }


def _spec(**over):
    spec = {
        "intent": "pay",
        "amount_cents": 8840,
        "payee": "Hearth Kiln",
        "invoice_number": "HK-2208",
        "vendor_host": "kiln.example",
        "vendor_site": "https://kiln.example/due",
        "business_id": "biz",
        "wallet": "0x" + "44" * 20,
        "bill_id": "b-wick-2208",
    }
    spec.update(over)
    return spec


def test_a_check_of_a_manual_payment_ends_paid():
    page = _page(
        ["Hearth Kiln", "Payment reference number HK4419", "Amount paid $264.18", "Date 2026-12-20"],
        [{"ref": "pay-1", "text": "Pagar ahora", "type": "submit"}],
    )

    class Mem:
        def __init__(self):
            self.row = {
                "id": "run-wick",
                "business_id": "biz",
                "bill_id": "b-wick-2208",
                "started_at": "2026-12-20T00:00:00Z",
                "ended_at": "",
                "status": "starting",
                "step_count": 0,
                "ai_jobs": 0,
                "submitted": 0,
                "last_message": "",
            }
            self.events = []

        def get_run(self, business_id, run_id):
            return dict(self.row)

        def update_run(self, run_id, **fields):
            self.row.update(fields)

        def append_activity(self, *args):
            self.events.append(args)

        def note_paid(self, business_id, wallet, bill_id, action="bill_paid", **_extra):
            self.append_activity(business_id, wallet, action, bill_id, "", "")

    class Browser:
        def __init__(self):
            self.acts = []

        def wake(self):
            return None

        def open(self, host, hosts=None):
            return "sid"

        def goto(self, sid, url):
            return None

        def outline(self, sid):
            return page

        def act(self, sid, action, ref, text):
            self.acts.append((action, ref))

        def close(self, sid):
            return None

        def screenshot(self, sid):
            return b"png"

    class Stub:
        def chat(self, job_type, messages, max_tokens=256, require_json=True):
            return {"parsed": {"action": "done", "ref": "", "text": "", "why": "seen"}, "job_id": "chatcmpl-wick"}

    browser = Browser()
    database = Mem()
    spec = _spec(
        intent="check_payment",
        amount_cents=26418,
        invoice_number="HK-4419",
        timeout=4,
        browser_url="http://browser",
        browser_token="browser-test-token",  # noqa: S106  this stand-in is not a credential
        client_factory=lambda: Stub(),
        push=lambda: None,
        username="",
        password="",
    )
    spec["browser_factory"] = lambda: browser
    control = Control()
    with _LOCK:
        _CONTROLS["run-wick"] = control
    real_open = __import__("payrun")._open_browser

    def opened(spec_in, run_id):
        return browser

    __import__("payrun")._open_browser = opened
    try:
        _drive(database, "run-wick", spec)
    finally:
        __import__("payrun")._open_browser = real_open
    assert database.row["status"] == "paid"
    assert database.row["submitted"] == 0
    assert browser.acts == []
    assert any(item[2] == "bill_paid" for item in database.events)


def test_pagar_confirm_is_allowed_and_a_refused_click_is_not_submitted():
    page = _page(
        ["Hearth Kiln", "Total $88.40"],
        [{"ref": "pay-1", "text": "Pagar ahora", "type": "submit"}],
    )
    spec = _spec()
    gate = pay_gate(page, spec, "pay-1", {"submitted": 0})
    assert gate["kind"] == "confirm"
    assert click_rule(page, spec, "pay-1", confirmed_ref="pay-1") == ""
    assert click_rule(page, spec, "pay-1", confirmed_ref="other") == "not_allowed"

    class DB:
        def __init__(self):
            self.fields = {}
            self.row = {"id": "run-wick", "status": "confirmed", "submitted": 0}

        def get_run(self, business_id, run_id):
            return dict(self.row)

        def update_run(self, run_id, **fields):
            self.fields.update(fields)
            self.row.update(fields)

    class Refuse:
        def __init__(self):
            self.decision = None

        def outline(self, sid):
            return page

        def set_decision(self, decision):
            self.decision = decision

        def act(self, sid, action, ref, text):
            raise BrowserError("The click was not sent.")

    control = Control()
    control.session_id = "sid"
    control.pending_ref = "pay-1"
    control.review_facts = {
        "page_amount_cents": gate["page_amount_cents"],
        "page_payee": gate["page_payee"],
        "page_amounts": list(gate["page_amounts"] or []),
    }
    browser = Refuse()
    database = DB()
    try:
        _pay_click(database, "run-wick", spec, browser, control)
        raised = False
    except BrowserError:
        raised = True
    assert raised
    assert browser.decision["kind"] == "pass"
    assert database.fields.get("submitted") != 1
    assert control.submitted_now == 0


def test_autopay_confirms_the_enroll_control_and_passes_only_the_link():
    page = _page(
        ["Hearth Kiln", "Total $88.40"],
        [
            {"ref": "enroll-1", "text": "Anslut", "type": "submit"},
            {"ref": "nav-1", "text": "Arkiv", "type": ""},
        ],
    )
    spec = _spec(intent="autopay")
    assert pay_gate(page, spec, "enroll-1", {"submitted": 0})["kind"] == "confirm"
    assert pay_gate(page, spec, "nav-1", {"submitted": 0})["kind"] == "pass"
    assert click_rule(page, spec, "nav-1") == ""
    assert click_rule(page, spec, "not-on-page") == "missing"
    assert control_state({"role": "switch", "aria_checked": "true", "text": "Anslut"}) == "on"


def test_stop_queues_close_and_wipe_before_the_run_is_dropped():
    hub = Hub()
    device = "d" * 16
    run_id = "run-wick-2208"
    _end_chrome(hub, device, run_id)
    first = hub.poll(device, timeout=0)
    second = hub.poll(device, timeout=0)
    assert first["op"] == "close"
    assert second["op"] == "wipe"
    assert first["payload"]["decision"]["kind"] == "pass"
    assert second["payload"]["decision"]["kind"] == "pass"
    assert first["ttl_s"] > 0
    late = hub.push(device, "act", {"decision": {"kind": "pass"}}, run_id=run_id, ttl=30)
    result = hub.wait_result(late, timeout=1)
    assert result["ok"] is False
    assert result["rule"] == "run"
    wiped = hub.push(device, "wipe", {"decision": {"kind": "pass"}}, run_id=run_id, ttl=30)
    assert hub.poll(device, timeout=0)["id"] == wiped


class _Rec:
    def __init__(self):
        self.payload = None
        self.op = ""

    def online(self, device_id):
        return True

    def push(self, device_id, op, payload, run_id="", ttl=120.0):
        self.op = op
        self.payload = payload
        return "cmd-wick"

    def wait_result(self, command_id, timeout):
        return {"ok": True}


def test_the_click_decision_is_the_gate_decision():
    hub = _Rec()
    browser = ChromeBrowser(hub, "device-wick", {}, "run-wick")
    browser.goto("sid", "https://kiln.example/due")
    assert hub.op == "goto"
    assert hub.payload["decision"]["kind"] == "pass"
    try:
        browser.act("sid", "click", "pay-1", "")
        refused = False
    except StepBlocked as exc:
        refused = str(exc) == "decision" or getattr(exc, "args", None)
    assert refused
    browser.set_decision({"kind": "pass"})
    browser.act("sid", "click", "pay-1", "")
    assert hub.op == "act"
    assert hub.payload["decision"]["kind"] == "pass"


def test_a_hidden_value_and_a_copied_secret_stay_out_of_the_outline():
    session = HtmlSession("kiln.example")
    session.url = "https://kiln.example/in"
    session.html = (
        "<form><label>Pass <input type=\"password\" name=\"p\" value=\"wick-path-2208\"></label>"
        "<label>Copy <input type=\"text\" name=\"c\" value=\"wick-path-2208\"></label>"
        "<input type=\"hidden\" name=\"t\" value=\"shelf-tag-4419\">"
        "<button type=\"button\" role=\"switch\" aria-checked=\"true\">Anslut</button></form>"
    )
    data = session.outline()
    raw = json.dumps(data)
    assert "wick-path-2208" not in raw
    assert "shelf-tag-4419" not in raw
    switch = [button for button in data["buttons"] if button["text"] == "Anslut"][0]
    assert switch["aria_checked"] == "true"
    assert control_state(switch) == "on"


def test_a_dropped_lcai_record_settles_once(monkeypatch, tmp_path):
    client, headers = _a2a._owner(monkeypatch, tmp_path)
    address = Account.create().address
    key, _pid = _a2a._partner(client, headers, lcai_address=address)
    note = (
        f"INVOICE NO: WICK-2208\nFROM: Northpier Dairy Co-op\nPay to: {address}\n"
        "Amount due 3 LCAI"
    )
    reply = _a2a._reply(_a2a._send(client, key, note))
    assert "filed" in reply.lower(), reply
    bill = client.get("/api/agents/inbox", headers=headers).json()["bills"][0]
    assert bill["status"] == "Waiting approval"
    approved = _a2a._approve_agent(client, headers, bill)
    assert approved.status_code == 200, approved.text
    body = {"bill_id": bill["id"], "payment_pin": PIN}
    from tests.test_s5 import mark_finished
    mark_finished(client, headers)
    prepared = client.post("/api/agents/lcai/prepare", headers=headers, json=body)
    assert prepared.status_code == 200, prepared.text
    assert "intent" not in prepared.json()
    again = client.post("/api/agents/lcai/prepare", headers=headers, json=body)
    assert again.status_code == 400
    import server

    database = server.app.state.box.db
    row = database._one("SELECT * FROM agent_bills WHERE id=?", (bill["id"],))
    missed = "0x" + "a1" * 32
    replacement = "0x" + "b2" * 32
    other = "0x" + "c4" * 32
    assert settle_lcai_intents(database, transfers=[
        {"hash": missed, "from": row["intent_payer"], "to": row["pay_to"], "value": row["intent_value"], "nonce": "0x99"},
        {"hash": replacement, "from": row["intent_payer"], "to": row["pay_to"], "value": int(row["intent_value"]), "nonce": row["intent_nonce"]},
    ]) == 1
    stored = database._one("SELECT tx_hash, status FROM agent_bills WHERE id=?", (bill["id"],))
    assert stored["tx_hash"] == replacement
    assert stored["status"] == SENT_CHAIN
    assert settle_lcai_intents(database, transfers=[
        {"hash": other, "from": row["intent_payer"], "to": row["pay_to"], "value": int(row["intent_value"]), "nonce": row["intent_nonce"]},
    ]) == 0
    assert database._one("SELECT tx_hash FROM agent_bills WHERE id=?", (bill["id"],))["tx_hash"] == replacement


def test_an_unused_lcai_intent_is_released_after_the_window(monkeypatch, tmp_path):
    client, headers = _a2a._owner(monkeypatch, tmp_path)
    address = Account.create().address
    key, _pid = _a2a._partner(client, headers, lcai_address=address)
    note = f"INVOICE NO: WICK-2209\nFROM: Northpier Dairy Co-op\nPay to: {address}\nAmount due 4 LCAI"
    assert "filed" in _a2a._reply(_a2a._send(client, key, note)).lower()
    bill = client.get("/api/agents/inbox", headers=headers).json()["bills"][0]
    assert bill["status"] == "Waiting approval"
    approved = _a2a._approve_agent(client, headers, bill)
    assert approved.status_code == 200, approved.text
    from tests.test_s5 import mark_finished
    mark_finished(client, headers)
    prepared = client.post("/api/agents/lcai/prepare", headers=headers, json={"bill_id": bill["id"], "payment_pin": PIN})
    assert prepared.status_code == 200, prepared.text
    import server

    database = server.app.state.box.db
    assert settle_lcai_intents(database, transfers=[], block=INTENT_BLOCKS - 1) == 0
    assert database._one("SELECT intent_nonce FROM agent_bills WHERE id=?", (bill["id"],))["intent_nonce"]
    assert settle_lcai_intents(database, transfers=[], block=INTENT_BLOCKS) == 0
    released = database._one("SELECT status, intent_nonce, payable FROM agent_bills WHERE id=?", (bill["id"],))
    assert released["status"] == INTENT_RELEASED
    assert released["intent_nonce"] == ""
    assert released["payable"] == 1
    business = client.get("/api/me", headers=headers).json()["business_id"]
    told = database.activity(business)
    assert any(row["target"] == INTENT_RELEASED for row in told)
    retry = client.post("/api/agents/lcai/prepare", headers=headers, json={"bill_id": bill["id"], "payment_pin": PIN})
    assert retry.status_code == 200, retry.text


def test_a_502_after_the_authorization_stays_unknown(monkeypatch, tmp_path):
    world = _out.World()
    world.settle = {"status": 502, "headers": {}, "body": {"error": "down"}}
    client, headers, _world, agent = _out._ready(monkeypatch, tmp_path, world)
    quoted = _out._quote(client, headers, agent["id"]).json()
    settled = _out._settle(client, headers, quoted["quote_id"], quoted["accept"])
    assert settled.status_code == 400
    assert outside_agent.MAYBE_ON_BASE in settled.text
    assert "could not check" not in settled.text
    pays = _out._pays(client, headers)
    assert len(pays) == 1
    assert pays[0]["status"] == "unknown"
    import server

    business = client.get("/api/me", headers=headers).json()["business_id"]
    assert outside_agent.spent_atomic(server.app.state.box.db, business) > 0
