"""A first real payment waits until someone next is finished. A demo does not."""

import uuid
from pathlib import Path

import payrun
import succession
from agents_a2a import SENT_CHAIN
from tests.test_api import _agree_and_pin, _bill, _fresh, _sign_in
from tests.test_s1 import PIN

ROOT = Path(__file__).resolve().parents[1]
SENT = "Before Betty pays a real bill, name who takes over if you can't."


def mark_finished_db(db, business_id: str) -> None:
    """One finished next person, so an older test can do the payment it is about."""
    if db.next_finished(business_id):
        return
    stamp = "2026-01-01T00:00:00Z"
    with db.lock:
        db.conn.execute(
            """INSERT INTO next_people(
                 id, business_id, wallet, label, place, status, asked_at, accepted_at, finished_at
               ) VALUES(?,?,?,?,1,'finished',?,?,?)""",
            (uuid.uuid4().hex, business_id, "0x" + "cd" * 20, "Next", stamp, stamp, stamp),
        )
        db.conn.commit()


def mark_finished(client, headers) -> None:
    """One finished next person, so an older test can do the payment it is about."""
    me = client.get("/api/me", headers=headers)
    assert me.status_code == 200, me.text
    mark_finished_db(client.app.state.box.db, me.json()["business_id"])


def _desk(monkeypatch, tmp_path, mode="self-hosted"):
    client = _fresh(monkeypatch, tmp_path, mode=mode)
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    me = client.get("/api/me", headers=headers)
    assert me.status_code == 200, me.text
    return client, headers, me.json()


def _detail(response) -> str:
    body = response.json().get("detail")
    if isinstance(body, dict):
        return str(body.get("message") or "")
    return str(body or "")


def _not_the_sentence(response) -> None:
    assert SENT not in response.text


def _quiet_pay(monkeypatch) -> None:
    monkeypatch.setattr(payrun, "_chrome_ready", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(payrun, "_browser_ready", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(payrun, "match_promise", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(payrun, "_approved", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(payrun, "_payment_blocks", lambda *_args, **_kwargs: [])
    monkeypatch.setattr(payrun, "_drive", lambda *_args, **_kwargs: None)


def _pay_bill(client, headers, bill_id="b-harbor-s5"):
    made = _bill(
        client, headers, bill_id,
        amount_cents=1200,
        payee="Harbor Supply",
        invoice_number="HS-55",
        vendor_site="https://pay.harbor.example/bill",
    )
    assert made["id"] == bill_id
    return {
        "bill_id": bill_id,
        "vendor_site": "https://pay.harbor.example/bill",
        "amount_cents": 1200,
        "payee": "Harbor Supply",
        "invoice_number": "HS-55",
        "status": "Approved, waiting for Betty",
        "browser_mode": "chrome",
        "device_id": "ab" * 8,
    }


def _lcai_bill(client, business_id, bill_id="ag-s5-lcai"):
    db = client.app.state.box.db
    with db.lock:
        db.conn.execute(
            """INSERT INTO agent_bills(
                 id, business_id, partner_id, vendor_id, invoice_number, amount_cents,
                 kind, status, reply_to, created_at, payable
               ) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
            (bill_id, business_id, "p-s5", "v-s5", "LCAI-5", 50, "lcai", "Approved, waiting for Betty", "", "2026-01-01T00:00:00Z", 1),
        )
        db.conn.commit()
    return bill_id


def test_the_rule_is_one_sentence():
    assert succession.PAY_WAIT == SENT
    assert SENT_CHAIN == "Sent, waiting for the chain"
    assert succession.pay_block(False, False, False) == ""
    assert succession.pay_block(True, True, False) == ""
    assert succession.pay_block(True, False, True) == ""
    assert succession.pay_block(True, False, False, sample=True) == ""
    assert succession.pay_block(True, False, False, checking=True) == ""
    assert succession.pay_block(True, False, False) == SENT
    assert succession.pay_notice(False, False) == ""
    assert succession.pay_notice(True, True) == ""
    assert succession.pay_notice(True, False) == SENT
    view = (ROOT / "static/js/view.js").read_text()
    app = (ROOT / "static/js/app.js").read_text()
    setup = (ROOT / "static/js/setup.js").read_text()
    assert SENT not in view and SENT not in app and SENT not in setup
    page = view.split("function nextPage", 1)[1].split("function team", 1)[0]
    assert "30" not in page and "14" not in page
    assert 'data-pay-wait' in view and 'href="#/next"' in view
    lock = view.split("function lock(", 1)[1].split("function wait(", 1)[0]
    assert "payWaitBanner" not in lock and "data-pay-wait" not in lock
    assert "if (step === 6) return;" in app
    assert "6: \"Who takes over\"" in setup


def test_the_page_names_what_is_missing_until_someone_is_finished(monkeypatch, tmp_path):
    client, headers, me = _desk(monkeypatch, tmp_path)
    assert me["pay_wait"] == SENT
    assert me["next_ready"] is False
    business_id = me["business_id"]
    db = client.app.state.box.db
    assert db.real_paid(business_id, "sample.example") is False
    with db.lock:
        db.conn.execute(
            """INSERT INTO bill_payments(
                 business_id, bill_id, run_id, conf_number, paid_date, amount_cents, page_host
               ) VALUES(?,?,?,?,?,?,?)""",
            (business_id, "b-sample", "run-sample", "", "2026-01-02", 100, "sample.example."),
        )
        db.conn.commit()
    assert db.real_paid(business_id, "sample.example") is False
    assert db.succession_pay(business_id, "self-hosted", "sample.example") == SENT
    db.append_activity(business_id, me["wallet"], "lcai_check", "Practice answer", "", "")
    assert db.real_paid(business_id, "sample.example") is False
    with db.lock:
        db.conn.execute(
            "UPDATE bill_payments SET page_host=? WHERE business_id=? AND bill_id=?",
            ("pay.harbor.example", business_id, "b-sample"),
        )
        db.conn.commit()
    assert db.real_paid(business_id, "sample.example") is True
    assert db.succession_pay(business_id, "self-hosted", "sample.example") == ""
    reminded = client.get("/api/me", headers=headers).json()
    assert reminded["pay_wait"] == SENT
    assert reminded["next_ready"] is False
    mark_finished(client, headers)
    ready = client.get("/api/me", headers=headers).json()
    assert ready["pay_wait"] == ""
    assert ready["next_ready"] is True


def test_bank_pay_waits_and_a_missing_login_stays_missing(monkeypatch, tmp_path):
    client, headers, me = _desk(monkeypatch, tmp_path)
    saved = client.post("/api/logins/login-bank/policy", headers=headers, json={
        "host": "https://first-bank.example", "kind": "bank",
    })
    assert saved.status_code == 200, saved.text
    waited = client.post("/api/logins/login-bank/allow-pay", headers=headers, json={"payment_pin": PIN})
    assert waited.status_code == 403, waited.text
    assert _detail(waited) == SENT
    missing = client.post("/api/logins/not-a-real-login/allow-pay", headers=headers, json={"payment_pin": PIN})
    assert missing.status_code == 404, missing.text
    client.app.state.box.db.write_clock(me["business_id"], {
        "phase": "normal",
        "seen_at": "",
        "last_tick": "",
        "run_seconds": 0,
        "open_seconds": 0,
        "hold_seconds": 0,
        "told": [],
        "taken": True,
        "taken_wallet": me["wallet"],
    })
    held = client.post("/api/logins/not-a-real-login/allow-pay", headers=headers, json={"payment_pin": PIN})
    assert held.status_code == 403, held.text
    assert _detail(held).startswith("You can do this on ")
    assert _detail(held) != SENT
    client.app.state.box.db.write_clock(me["business_id"], {
        "phase": "normal",
        "seen_at": "",
        "last_tick": "",
        "run_seconds": 0,
        "open_seconds": 0,
        "hold_seconds": 0,
        "told": [],
        "taken": False,
        "taken_wallet": "",
    })
    mark_finished(client, headers)
    opened = client.post("/api/logins/login-bank/allow-pay", headers=headers, json={"payment_pin": PIN})
    assert opened.status_code == 200, opened.text


def test_vendor_pay_and_autopay_ask_the_same_rule(monkeypatch, tmp_path):
    _quiet_pay(monkeypatch)
    client, headers, me = _desk(monkeypatch, tmp_path)
    client.app.state.box.db.update_business(me["business_id"], spending_limit_cents=500000)
    body = _pay_bill(client, headers)
    waited = client.post("/api/runs", headers=headers, json=body)
    assert waited.status_code == 403, waited.text
    assert _detail(waited) == SENT
    checked = client.post("/api/runs/check", headers=headers, json={**body, "payment_pin": PIN})
    _not_the_sentence(checked)
    assert checked.status_code != 403 or _detail(checked) != SENT
    trial = client.post("/api/runs", headers=headers, json={**body, "bill_id": "pay-test-s5"})
    _not_the_sentence(trial)
    chrome = {"browser_mode": "chrome", "device_id": "ab" * 8}
    setup = client.post("/api/autopay/setup", headers=headers, json={
        "payment_pin": PIN,
        "on": True,
        "vendor_id": "v-harbor",
        "vendor_site": "https://pay.harbor.example/bill",
        **chrome,
    })
    assert setup.status_code == 403, setup.text
    assert _detail(setup) == SENT
    off = client.post("/api/autopay/setup", headers=headers, json={
        "payment_pin": PIN,
        "on": False,
        "vendor_id": "v-harbor",
        "vendor_site": "https://pay.harbor.example/bill",
        **chrome,
    })
    assert off.status_code == 403, off.text
    assert _detail(off) == SENT
    look = client.post("/api/autopay/check", headers=headers, json={
        "vendor_id": "v-harbor",
        "vendor_site": "https://pay.harbor.example/bill",
        **chrome,
    })
    _not_the_sentence(look)
    remind = client.post("/api/autopay/remind", headers=headers, json={"vendor_id": "v-harbor", "dues": []})
    _not_the_sentence(remind)
    added = _bill(client, headers, "b-hand-s5", amount_cents=500, payee="Harbor Supply", invoice_number="HS-56", vendor_site="https://pay.harbor.example/bill")
    assert added["id"] == "b-hand-s5"
    hand = client.post("/api/bills/b-hand-s5/act", headers=headers, json={"action": "mark_hand", "payment_pin": PIN})
    _not_the_sentence(hand)
    model = client.post("/api/settings/pay-test", headers=headers, json={"payment_pin": PIN})
    _not_the_sentence(model)


def test_lcai_and_outside_payments_wait_on_a_real_copy(monkeypatch, tmp_path):
    client, headers, me = _desk(monkeypatch, tmp_path)
    bill_id = _lcai_bill(client, me["business_id"])
    missing = client.post("/api/agents/lcai/prepare", headers=headers, json={"bill_id": "ag-missing", "payment_pin": PIN})
    assert missing.status_code == 404, missing.text
    prepared = client.post("/api/agents/lcai/prepare", headers=headers, json={"bill_id": bill_id, "payment_pin": PIN})
    assert prepared.status_code == 403, prepared.text
    assert _detail(prepared) == SENT
    bad = client.post("/api/agents/lcai/record", headers=headers, json={"bill_id": bill_id, "payment_pin": PIN, "tx_hash": "nope"})
    assert bad.status_code == 400, bad.text
    recorded = client.post("/api/agents/lcai/record", headers=headers, json={
        "bill_id": bill_id, "payment_pin": PIN, "tx_hash": "0x" + "ab" * 32,
    })
    assert recorded.status_code == 403, recorded.text
    assert _detail(recorded) == SENT
    quoted = client.post("/api/agents/outside/quote", headers=headers, json={
        "payment_pin": PIN, "agent_id": "missing", "bill_id": "b-s5", "text": "What is this bill?",
    })
    assert quoted.status_code == 403, quoted.text
    assert _detail(quoted) == SENT
    short = client.post("/api/agents/outside/settle", headers=headers, json={"payment_pin": PIN, "payment": "too-short"})
    assert short.status_code == 400, short.text
    settled = client.post("/api/agents/outside/settle", headers=headers, json={
        "payment_pin": PIN, "payment": "x" * 40, "quote_id": "missing",
    })
    assert settled.status_code == 403, settled.text
    assert _detail(settled) == SENT
    mark_finished(client, headers)
    opened = client.post("/api/agents/outside/quote", headers=headers, json={
        "payment_pin": PIN, "agent_id": "missing", "bill_id": "b-s5", "text": "What is this bill?",
    })
    _not_the_sentence(opened)
    assert opened.status_code != 403 or _detail(opened) != SENT


def test_a_demo_is_not_stopped(monkeypatch, tmp_path):
    client, headers, me = _desk(monkeypatch, tmp_path, mode="demo")
    assert me["pay_wait"] == ""
    assert me["next_ready"] is False
    bill_id = _lcai_bill(client, me["business_id"])
    prepared = client.post("/api/agents/lcai/prepare", headers=headers, json={"bill_id": bill_id, "payment_pin": PIN})
    _not_the_sentence(prepared)
    assert prepared.status_code != 403 or _detail(prepared) != SENT
    quoted = client.post("/api/agents/outside/quote", headers=headers, json={
        "payment_pin": PIN, "agent_id": "missing", "bill_id": "b-demo", "text": "hello",
    })
    _not_the_sentence(quoted)
    settled = client.post("/api/agents/outside/settle", headers=headers, json={
        "payment_pin": PIN, "payment": "x" * 40, "quote_id": "missing",
    })
    _not_the_sentence(settled)
