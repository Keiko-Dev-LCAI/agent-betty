"""Part A: monthly auto-approve. The push text never names a vendor or an amount."""

import json
import re
import time
from datetime import date, datetime, timezone
from pathlib import Path

import pytest
from eth_account import Account

from autoapprove import READY_TEXT, expired, ready_epoch
from db import now_iso
from tests.test_api import _accept, _agree_and_pin, _ensure_bill, _fresh, _share_vault, _sign_in, terms_payload

ROOT = Path(__file__).resolve().parents[1]
PIN = "482913"
SITE = "https://pay.harborline.example/pay"
ACCOUNT = "ACCT-9"
PAYEE = "Harborline Flour"
VENDOR = "v-wifi"


@pytest.fixture()
def client(monkeypatch, tmp_path):
    return _fresh(monkeypatch, tmp_path)


def test_ready_text_names_nothing():
    assert READY_TEXT == "Agent Betty: a bill is ready to pay."
    assert "$" not in READY_TEXT
    source = (ROOT / "server.py").read_text(encoding="utf-8")
    assert 'READY_TEXT if kind == "ready"' in source
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    assert "ready, tap to pay" in view
    assert "pill auto" in view
    assert 'data-action="save-auto"' in view
    assert 'data-action="auto-off"' in view
    assert 'name="repeats"' in view
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    assert "async function tryAutoApprove" in app
    start = app.index("async function tryAutoApprove")
    end = app.index("\nasync function saveAuto")
    body = app[start:end]
    assert "body: { payment_pin: paymentPin }" in body
    assert "vendor_id: bill.vendor_id" not in body
    assert "due_date: bill.due_date" not in body
    assert "await askPin(" in body
    assert "sayRule(" in body
    assert "S.ruleNote" in app
    assert "catch {\n    return" not in body
    assert "tryAutoApprove(bill)" in app
    assert 'data-rule-note' in view
    shell = (ROOT / "static/sw.js").read_text(encoding="utf-8")
    assert 'data.kind === "reminder"' in shell


def test_rule_expiry_and_ready_clock():
    assert expired("2025-11-16T12:00:00Z", date(2026, 12, 16)) is False
    assert expired("2025-11-16T12:00:00Z", date(2026, 12, 17)) is True
    assert expired("not-a-date", date(2026, 12, 16)) is True
    stamp = ready_epoch("2026-12-20", 1)
    moment = datetime.fromtimestamp(stamp, timezone.utc)
    assert moment.isoformat() == "2026-12-19T13:00:00+00:00"
    assert ready_epoch("2026-12-20", 9) == stamp
    assert ready_epoch("nope", 1) is None


def _setup(client):
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    me = client.get("/api/me", headers=headers)
    assert me.status_code == 200, me.text
    return headers, me.json()


def _rule(client, headers, **over):
    body = {
        "vendor_id": VENDOR,
        "max_cents": 5000,
        "lead_days": 1,
        "pay_site": SITE,
        "account_number": ACCOUNT,
        "payee": PAYEE,
        "payment_pin": PIN,
        "on": True,
    }
    body.update(over)
    sent = client.post("/api/autoapprove", headers=headers, json=body)
    if sent.status_code == 200 and sent.json().get("on") is not False:
        import server
        from autoapprove import fingerprint

        raw = str(body.get("payment_fingerprint") or "").strip().lower()
        if re.fullmatch(r"[0-9a-f]{64}", raw):
            token = raw
        else:
            token = fingerprint(body.get("pay_site"), body.get("account_number"), body.get("payee"))
        me = client.get("/api/me", headers=headers).json()
        server.app.state.box.db.save_vendor_pay(me["business_id"], str(body.get("vendor_id") or ""), token, "")
    return sent


def _terms(**over):
    body = {
        "amount_cents": 1200,
        "payee": PAYEE,
        "invoice_number": "INV-100",
        "pay_site": SITE,
        "vendor_site": SITE,
        "account_number": ACCOUNT,
        "vendor_id": VENDOR,
        "due_date": "2026-12-20",
    }
    body.update(over)
    return body


def _bill(client, headers, bill_id, **terms):
    from tests.termseal import attach

    return client.post("/api/records", headers=headers, json=attach({
        "kind": "bill",
        "id": bill_id,
        "iv": "iviviviviviviviv",
        "ciphertext": "Y2lwaGVydGV4dA==",
        "activity": {"action": "bill_add", "target": bill_id},
        "terms": _terms(**terms),
    }))


def _apply(client, headers, bill_id, rev, **over):
    return client.post(
        f"/api/bills/{bill_id}/auto",
        headers=headers,
        json={"payment_pin": over.get("payment_pin", PIN)},
    )


def _entries(client, headers):
    listed = client.get("/api/activity", headers=headers)
    assert listed.status_code == 200, listed.text
    return listed.json()["entries"]


def _approvals(client, headers, bill_id):
    return [row for row in _entries(client, headers) if row["action"] == "bill_approve" and row["target"] == bill_id]


def _saved(client, headers, bill_id):
    listed = client.get("/api/records?kind=bill", headers=headers)
    assert listed.status_code == 200, listed.text
    return next(row for row in listed.json()["records"] if row["id"] == bill_id)


def test_under_max_is_approved_by_the_rule(client):
    headers, me = _setup(client)
    made = _bill(client, headers, "b-under")
    assert made.status_code == 200, made.text
    turned = _rule(client, headers)
    assert turned.status_code == 200, turned.text
    rule_id = turned.json()["id"]
    applied = _apply(client, headers, "b-under", made.json()["rev"])
    assert applied.status_code == 200, applied.text
    body = applied.json()
    assert body["applied"] is True
    assert body["rule_id"] == rule_id
    approvals = _approvals(client, headers, "b-under")
    assert len(approvals) == 1
    assert approvals[0]["wallet"].startswith("approved by rule ")
    assert rule_id in approvals[0]["wallet"]
    assert me["wallet"].lower() in approvals[0]["wallet"]
    assert "run by" in approvals[0]["wallet"]
    assert approvals[0]["rev"] == str(made.json()["rev"])
    assert body["rev"] == made.json()["rev"]
    import payrun
    import server
    payrun._approved(server.app.state.box.db, {
        "business_id": me["business_id"],
        "bill_id": "b-under",
        "amount_cents": 1200,
        "two_approval_cents": -1,
    })
    saved = _saved(client, headers, "b-under")
    assert saved["ciphertext"] == "Y2lwaGVydGV4dA=="
    assert saved["rev"] == made.json()["rev"]
    sets = [row for row in _entries(client, headers) if row["action"] == "autoapprove_set"]
    assert sets[-1]["target"] == VENDOR
    assert sets[-1]["rev"] == "5000"
    rules = client.get("/api/autoapprove", headers=headers).json()["rules"]
    assert rules[0]["set_by"] == me["wallet"].lower()
    blob = json.dumps(rules)
    assert ACCOUNT not in blob
    assert PAYEE not in blob
    box = server.app.state.box
    ready = box.db._all(
        "SELECT kind, bill_id, sent FROM reminders WHERE business_id=? AND kind='ready'",
        (me["business_id"],),
    )
    assert len(ready) == 1
    assert ready[0]["bill_id"] == "b-under"
    replaced = client.post("/api/reminders", headers=headers, json={"epochs": [time.time() + 3600]})
    assert replaced.status_code == 200, replaced.text
    still = box.db._all(
        "SELECT kind, bill_id, sent FROM reminders WHERE business_id=? AND kind='ready'",
        (me["business_id"],),
    )
    assert len(still) == 1
    assert still[0]["sent"] == 0


def test_over_max_stays_on_normal_approval(client):
    headers, _me = _setup(client)
    made = _bill(client, headers, "b-over", amount_cents=6000)
    assert made.status_code == 200, made.text
    assert _rule(client, headers).status_code == 200
    applied = _apply(client, headers, "b-over", made.json()["rev"], amount_cents=100)
    assert applied.status_code == 200, applied.text
    assert applied.json() == {"applied": False, "reason": "over"}
    assert _approvals(client, headers, "b-over") == []
    assert _saved(client, headers, "b-over")["ciphertext"] == "Y2lwaGVydGV4dA=="


def test_vendor_change_stays_on_normal_approval(client):
    headers, me = _setup(client)
    made = _bill(client, headers, "b-changed")
    assert made.status_code == 200, made.text
    assert _rule(client, headers).status_code == 200
    import server
    server.app.state.box.db.save_vendor_pay(me["business_id"], VENDOR, "ab" * 32, "")
    applied = _apply(client, headers, "b-changed", made.json()["rev"])
    assert applied.status_code == 200, applied.text
    assert applied.json()["applied"] is False
    assert applied.json()["reason"] == "changed"
    assert _approvals(client, headers, "b-changed") == []


def test_rule_without_a_pin_is_refused(client):
    headers, _me = _setup(client)
    refused = _rule(client, headers, payment_pin="")
    assert refused.status_code == 400
    assert refused.json()["detail"] == "Enter your payment PIN."
    listed = client.get("/api/autoapprove", headers=headers)
    assert listed.json()["rules"] == []


def test_non_owner_cannot_set_a_rule(client):
    headers, _me = _setup(client)
    approver = Account.from_key("0x" + "33" * 32)
    invited = client.post("/api/members/invite", headers=headers, json={
        "wallet": approver.address, "payment_pin": PIN,
    })
    assert invited.status_code == 200, invited.text
    _accept(client, "0x" + "33" * 32, invited.json()["business_id"])
    shared = client.post("/api/members/wrap", headers=headers, json={
        "payment_pin": PIN,
        "wraps": [{"member_id": invited.json()["id"], "wrapped_bdk": "wrapped-key-blob!!"}],
    })
    assert shared.status_code == 200, shared.text
    _who, approver_headers = _sign_in(client, "0x" + "33" * 32)
    _agree_and_pin(client, approver_headers, "1357")
    refused = client.post("/api/autoapprove", headers=approver_headers, json={
        "vendor_id": VENDOR,
        "max_cents": 5000,
        "lead_days": 1,
        "pay_site": SITE,
        "account_number": ACCOUNT,
        "payee": PAYEE,
        "payment_pin": "1357",
        "on": True,
    })
    assert refused.status_code == 403
    assert refused.json()["detail"] == "Owner only"


def test_duplicate_first_amount_off_and_later_amount_off(client):
    headers, me = _setup(client)
    made = _bill(client, headers, "b-flags")
    assert made.status_code == 200, made.text
    assert _rule(client, headers).status_code == 200
    import server
    database = server.app.state.box.db
    database.add_security_alert(me["business_id"], "warning", "duplicate", "Duplicate bill.", me["wallet"], VENDOR, "b-flags")
    rev = made.json()["rev"]
    duplicate = _apply(client, headers, "b-flags", rev, duplicate=False)
    assert duplicate.json()["reason"] == "duplicate"
    assert _approvals(client, headers, "b-flags") == []
    database.conn.execute(
        "UPDATE security_alerts SET status='checked' WHERE business_id=? AND rule='duplicate'",
        (me["business_id"],),
    )
    database.conn.commit()
    database.add_security_alert(me["business_id"], "warning", "amount_off", "Amount is off.", me["wallet"], VENDOR, "b-flags")
    odd = _apply(client, headers, "b-flags", rev, amount_off=False)
    assert odd.json()["reason"] == "amount_off"
    assert _approvals(client, headers, "b-flags") == []
    database.conn.execute(
        "UPDATE security_alerts SET status='checked' WHERE business_id=? AND rule='amount_off'",
        (me["business_id"],),
    )
    database.conn.commit()
    applied = _apply(client, headers, "b-flags", rev, duplicate=True, amount_cents=1, pay_site="https://evil.example/pay")
    assert applied.json()["applied"] is True
    assert _saved(client, headers, "b-flags")["ciphertext"] == "Y2lwaGVydGV4dA=="
    later = _bill(client, headers, "b-later", invoice_number="INV-LATER-77")
    assert later.status_code == 200, later.text
    database.add_security_alert(me["business_id"], "warning", "amount_off", "Amount is off.", me["wallet"], VENDOR, "b-later")
    again = _apply(client, headers, "b-later", later.json()["rev"], amount_off=True, vendor_id="v-other-rule")
    assert again.json()["applied"] is False
    assert again.json()["reason"] == "amount_off"


def test_old_rule_two_approval_and_spending_limit(client):
    headers, me = _setup(client)
    made = _bill(client, headers, "b-gate", amount_cents=5000)
    assert made.status_code == 200, made.text
    turned = _rule(client, headers, max_cents=8000)
    assert turned.status_code == 200, turned.text
    import server
    box = server.app.state.box
    box.db.conn.execute(
        "UPDATE auto_rules SET set_at=? WHERE id=?",
        ("2024-01-01T00:00:00Z", turned.json()["id"]),
    )
    box.db.conn.commit()
    old = _apply(client, headers, "b-gate", made.json()["rev"], amount_cents=5000)
    assert old.json()["reason"] == "old"
    box.db.conn.execute(
        "UPDATE auto_rules SET set_at=? WHERE id=?",
        (now_iso(), turned.json()["id"]),
    )
    box.db.conn.commit()
    custom = client.post("/api/settings/customize", headers=headers, json={
        "two_approval_cents": 1000, "payment_pin": PIN,
    })
    assert custom.status_code == 200, custom.text
    second = _apply(client, headers, "b-gate", made.json()["rev"], amount_cents=5000)
    assert second.json()["reason"] == "second"
    cleared = client.post("/api/settings/customize", headers=headers, json={
        "two_approval_cents": "", "payment_pin": PIN,
    })
    assert cleared.status_code == 200, cleared.text
    limited = client.post("/api/settings/limit", headers=headers, json={"cents": 1000, "payment_pin": PIN})
    assert limited.status_code == 200, limited.text
    blocked = _apply(client, headers, "b-gate", made.json()["rev"], amount_cents=1200)
    assert blocked.json()["reason"] == "limit"
    assert _approvals(client, headers, "b-gate") == []
    assert me["business_id"]


def test_approver_over_cap_does_not_auto_approve(client):
    headers, _me = _setup(client)
    made = _bill(
        client, headers, "b-cap",
        amount_cents=5000, payee=PAYEE, invoice_number="INV-100",
        vendor_site=SITE, pay_site=SITE, account_number=ACCOUNT, vendor_id=VENDOR,
    )
    assert made.status_code == 200, made.text
    assert _rule(client, headers, max_cents=8000).status_code == 200
    custom = client.post("/api/settings/customize", headers=headers, json={
        "approver_limit_cents": 1000, "payment_pin": PIN,
    })
    assert custom.status_code == 200, custom.text
    approver = Account.from_key("0x" + "44" * 32)
    invited = client.post("/api/members/invite", headers=headers, json={
        "wallet": approver.address, "payment_pin": PIN,
    })
    assert invited.status_code == 200, invited.text
    _share_vault(client, headers, invited.json()["id"])
    _accept(client, "0x" + "44" * 32, invited.json()["business_id"])
    _who, approver_headers = _sign_in(client, "0x" + "44" * 32)
    agreed = client.post("/api/terms", headers=approver_headers, json=terms_payload())
    assert agreed.status_code == 200, agreed.text
    _agree_and_pin(client, approver_headers, PIN)
    applied = _apply(client, approver_headers, "b-cap", made.json()["rev"], amount_cents=5000)
    assert applied.status_code == 200, applied.text
    assert applied.json()["reason"] == "approver"
    assert _approvals(client, headers, "b-cap") == []


def test_turn_off_logs_the_vendor_and_the_limit(client):
    headers, _me = _setup(client)
    assert _rule(client, headers).status_code == 200
    off = _rule(client, headers, on=False)
    assert off.status_code == 200, off.text
    assert off.json()["on"] is False
    rows = [row for row in _entries(client, headers) if row["action"] == "autoapprove_off"]
    assert rows[-1]["target"] == VENDOR
    assert rows[-1]["rev"] == "5000"
    rules = client.get("/api/autoapprove", headers=headers).json()["rules"]
    assert rules
    assert all(row["active"] is False for row in rules)


def test_understated_amount_uses_the_stored_terms(client):
    headers, _me = _setup(client)
    made = _bill(client, headers, "b-low", amount_cents=5000)
    assert made.status_code == 200, made.text
    assert _rule(client, headers, max_cents=500).status_code == 200
    applied = _apply(client, headers, "b-low", made.json()["rev"], amount_cents=400)
    assert applied.status_code == 200, applied.text
    assert applied.json() == {"applied": False, "reason": "over"}
    assert _approvals(client, headers, "b-low") == []
    assert _saved(client, headers, "b-low")["ciphertext"] == "Y2lwaGVydGV4dA=="
    assert _saved(client, headers, "b-low")["rev"] == made.json()["rev"]


def test_waiting_approver_cannot_rewrite_through_auto(client):
    headers, _me = _setup(client)
    made = _bill(client, headers, "b-wait")
    assert made.status_code == 200, made.text
    assert _rule(client, headers).status_code == 200
    approver = Account.from_key("0x" + "66" * 32)
    invited = client.post("/api/members/invite", headers=headers, json={
        "wallet": approver.address, "payment_pin": PIN,
    })
    assert invited.status_code == 200, invited.text
    _accept(client, "0x" + "66" * 32, invited.json()["business_id"])
    _who, approver_headers = _sign_in(client, "0x" + "66" * 32)
    agreed = client.post("/api/terms", headers=approver_headers, json=terms_payload())
    assert agreed.status_code == 200, agreed.text
    attacked = _apply(
        client, approver_headers, "b-wait", made.json()["rev"],
        amount_cents=400, ciphertext="YXBwcm92ZWQ=",
    )
    assert attacked.status_code == 403
    assert attacked.json()["detail"] == "Not allowed"
    assert _approvals(client, headers, "b-wait") == []
    assert _saved(client, headers, "b-wait")["ciphertext"] == "Y2lwaGVydGV4dA=="
    assert _saved(client, headers, "b-wait")["rev"] == made.json()["rev"]


def test_rule_plus_one_person_still_needs_a_second(client):
    headers, me = _setup(client)
    made = _bill(client, headers, "b-two", amount_cents=4000)
    assert made.status_code == 200, made.text
    assert _rule(client, headers, max_cents=8000).status_code == 200
    applied = _apply(client, headers, "b-two", made.json()["rev"])
    assert applied.json()["applied"] is True
    record_rev = made.json()["rev"]
    assert applied.json()["rev"] == record_rev
    from tests.termseal import attach
    human = client.post("/api/bills/b-two/act", headers=headers, json=attach({
        "action": "approve",
        "iv": "iviviviviviv2222",
        "ciphertext": "bmV3Y2lwaGVy",
        "payment_pin": PIN,
        "amount_cents": 4000,
        "payee": PAYEE,
        "invoice_number": "INV-100",
        "vendor_site": SITE,
        "account_number": ACCOUNT,
        "base_rev": record_rev,
    }))
    assert human.status_code == 200, human.text
    assert human.json()["rev"] == record_rev
    assert _saved(client, headers, "b-two")["rev"] == record_rev
    approvals = _approvals(client, headers, "b-two")
    assert len(approvals) == 2
    assert {row["rev"] for row in approvals} == {str(record_rev)}
    import payrun
    import server
    spec = {
        "business_id": me["business_id"],
        "bill_id": "b-two",
        "amount_cents": 4000,
        "two_approval_cents": 1000,
    }
    try:
        payrun._approved(server.app.state.box.db, spec)
    except payrun.PayError as exc:
        assert exc.message == "This bill needs a second approval."
    else:
        raise AssertionError("a rule counted as the second approver")
    approver = Account.from_key("0x" + "77" * 32)
    invited = client.post("/api/members/invite", headers=headers, json={
        "wallet": approver.address, "payment_pin": PIN,
    })
    assert invited.status_code == 200, invited.text
    _accept(client, "0x" + "77" * 32, invited.json()["business_id"])
    _share_vault(client, headers, invited.json()["id"])
    _who, approver_headers = _sign_in(client, "0x" + "77" * 32)
    _agree_and_pin(client, approver_headers, "1357")
    from tests.termseal import attach
    second = client.post("/api/bills/b-two/act", headers=approver_headers, json=attach({
        "action": "approve",
        "iv": "iviviviviviv4444",
        "ciphertext": "c2Vjb25k",
        "payment_pin": "1357",
        "amount_cents": 4000,
        "payee": PAYEE,
        "invoice_number": "INV-100",
        "vendor_site": SITE,
        "account_number": ACCOUNT,
        "base_rev": record_rev,
    }))
    assert second.status_code == 200, second.text
    assert second.json()["rev"] == record_rev
    payrun._approved(server.app.state.box.db, spec)


def test_request_note_does_not_rewrite_the_bill(client):
    headers, me = _setup(client)
    made = _bill(client, headers, "b-rewrite")
    assert made.status_code == 200, made.text
    assert _rule(client, headers).status_code == 200
    applied = _apply(client, headers, "b-rewrite", made.json()["rev"])
    assert applied.json()["applied"] is True
    old_rev = applied.json()["rev"]
    before = _saved(client, headers, "b-rewrite")
    asked = client.post("/api/bills/b-rewrite/act", headers=headers, json={
        "action": "request",
        "iv": "iviviviviviv3333",
        "ciphertext": "cmVxdWVzdGVk",
        "amount_cents": 1200,
        "payee": PAYEE,
        "invoice_number": "INV-100",
        "vendor_site": SITE,
        "base_rev": old_rev,
    })
    assert asked.status_code == 200, asked.text
    assert asked.json()["rev"] == old_rev
    saved = _saved(client, headers, "b-rewrite")
    assert saved["rev"] == old_rev
    assert saved["ciphertext"] == before["ciphertext"]
    import payrun
    import server
    payrun._approved(server.app.state.box.db, {
        "business_id": me["business_id"],
        "bill_id": "b-rewrite",
        "amount_cents": 1200,
        "two_approval_cents": -1,
    })


def test_run_omitting_bill_alerts_still_stops_for_a_server_duplicate(client):
    headers, me = _setup(client)
    import server
    server.app.state.box.db.add_security_alert(
        me["business_id"], "warning", "duplicate", "Harborline Flour", me["wallet"], "", "b-omit",
    )
    _ensure_bill(client, headers, "b-omit")
    started = client.post("/api/runs", headers=headers, json={
        "bill_id": "b-omit",
        "invoice_number": "INV-100",
        "amount_cents": 1200,
        "payee": PAYEE,
        "vendor_site": SITE,
        "status": "Approved, waiting for Betty",
        "browser_mode": "chrome",
        "device_id": "abcdef0123456789",
        "login": {"username": "user", "password": "secret"},
    })
    assert started.status_code == 403, started.text
    assert "Harborline Flour" in started.text
    assert "check it first" in started.text
