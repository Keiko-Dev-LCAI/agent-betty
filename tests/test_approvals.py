"""An approval stores the pay terms, and a pay run has to match them."""

from eth_account import Account

from chainlog import verify_chain
from db import DB
from payrun import PayError, _check, current_promise, promise_text, seal_terms
from tests.test_api import (
    _accept,
    _act,
    _agree_and_pin,
    _approver_limit,
    _bill,
    _fresh,
    _invite_approver,
    _share_vault,
    _sign_in,
)
from tests.test_s5 import mark_finished, mark_finished_db

SITE = "https://pay.example.test/bill"
PAYEE = "Sample Vendor"
INVOICE = "INV-100"


def _sealed(cents=1200, payee=PAYEE, invoice=INVOICE, site=SITE):
    from tests.termseal import digest

    return promise_text(seal_terms(cents, digest(payee, invoice, site)))


def _pay(business_id, bill_id, **over):
    spec = {
        "role": "owner",
        "bill_status": "Approved, waiting for Betty",
        "amount_cents": 1200,
        "limit_cents": 100000,
        "approver_limit_cents": -1,
        "two_approval_cents": -1,
        "business_id": business_id,
        "bill_id": bill_id,
        "vendor_site": SITE,
        "invoice_number": INVOICE,
        "payee": PAYEE,
        "mode": "self-hosted",
        "intent": "pay",
        "username": "user",
        "password": "secret",
        "browser_url": "http://127.0.0.1:9",
        "browser_token": "browser-test-token",
    }
    spec.update(over)
    if "terms_digest" not in over:
        from tests.termseal import digest

        spec["terms_digest"] = digest(
            spec.get("payee") or "",
            spec.get("invoice_number") or "",
            spec.get("vendor_site") or spec.get("pay_site") or "",
            spec.get("account_number") or "",
        )
    return spec


def _refused(database, spec):
    try:
        _check(database, spec)
    except PayError as exc:
        assert exc.status == 400
        assert exc.message == "This is not what was approved."
        return
    raise AssertionError("a different pay run was allowed")


def _team(monkeypatch, tmp_path, share=True):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    _approver_limit(client, headers, 1000)
    approver = Account.from_key("0x" + "55" * 32)
    invited = _invite_approver(client, headers, approver.address)
    _accept(client, "0x" + "55" * 32, invited["business_id"])
    if share:
        _share_vault(client, headers, invited["id"])
    _person, approver_headers = _sign_in(client, "0x" + "55" * 32)
    _agree_and_pin(client, approver_headers)
    return client, headers, approver_headers, invited


def _promises(client, headers, bill_id):
    listed = client.get("/api/activity", headers=headers)
    assert listed.status_code == 200, listed.text
    return [
        row["promise"]
        for row in listed.json()["entries"]
        if row["action"] == "bill_approve" and row["target"] == bill_id
    ]


def test_one_cent_without_a_vault_key_is_refused(monkeypatch, tmp_path):
    client, headers, approver_headers, _invited = _team(monkeypatch, tmp_path, share=False)
    made = _bill(client, headers, "b-cent")
    denied = _act(client, approver_headers, "b-cent", rev=made["rev"], amount_cents=1)
    assert denied.status_code == 403
    assert denied.json()["detail"] == "Not allowed"
    assert _promises(client, headers, "b-cent") == []
    asked = _act(client, approver_headers, "b-cent", rev=made["rev"], action="request", amount_cents=1)
    assert asked.status_code == 403
    assert asked.json()["detail"] == "Not allowed"


def test_waiting_member_cannot_approve(monkeypatch, tmp_path):
    client, headers, approver_headers, invited = _team(monkeypatch, tmp_path)
    import server
    server.app.state.box.db.conn.execute(
        "UPDATE members SET status='waiting' WHERE id=?",
        (invited["id"],),
    )
    server.app.state.box.db.conn.commit()
    made = _bill(client, headers, "b-wait")
    denied = _act(client, approver_headers, "b-wait", rev=made["rev"], amount_cents=1)
    assert denied.status_code == 403
    assert denied.json()["detail"] == "Not allowed"
    assert _promises(client, headers, "b-wait") == []


def test_understated_amount_cannot_be_paid(monkeypatch, tmp_path):
    client, headers, approver_headers, _invited = _team(monkeypatch, tmp_path)
    mark_finished(client, headers)
    made = _bill(
        client, headers, "b-under",
        amount_cents=1, payee="Sample Vendor", invoice_number="INV-100",
        vendor_site="https://pay.example.test/bill",
    )
    over = _act(
        client, approver_headers, "b-under", rev=made["rev"],
        amount_cents=500000, payee="", invoice_number="", vendor_site="",
    )
    assert over.status_code == 400
    assert over.json()["detail"] == "This is not what was approved."
    approved = _act(client, approver_headers, "b-under", rev=made["rev"], amount_cents=1)
    assert approved.status_code == 200, approved.text
    assert _promises(client, headers, "b-under") == [_sealed(1)]
    import server
    business_id = client.get("/api/me", headers=headers).json()["business_id"]
    database = server.app.state.box.db
    _refused(database, _pay(business_id, "b-under", amount_cents=1200, rev=approved.json()["rev"]))
    _check(database, _pay(business_id, "b-under", amount_cents=1, rev=approved.json()["rev"]))


def test_later_approver_cannot_change_the_promise(monkeypatch, tmp_path):
    client, headers, approver_headers, _invited = _team(monkeypatch, tmp_path)
    mark_finished(client, headers)
    made = _bill(
        client, headers, "b-seal",
        amount_cents=500, payee="Sample Vendor", invoice_number="INV-100",
        vendor_site="https://pay.example.test/bill",
    )
    owner = _act(client, headers, "b-seal", rev=made["rev"], amount_cents=500)
    assert owner.status_code == 200, owner.text
    changed = _act(client, approver_headers, "b-seal", rev=owner.json()["rev"], amount_cents=500, payee="Other Vendor")
    assert changed.status_code == 400
    assert changed.json()["detail"] == "This is not what was approved."
    renamed = _act(client, approver_headers, "b-seal", rev=owner.json()["rev"], amount_cents=500, invoice_number="INV-200")
    assert renamed.status_code == 400
    assert _promises(client, headers, "b-seal") == [_sealed(500)]
    second = _act(client, approver_headers, "b-seal", rev=owner.json()["rev"], amount_cents=500)
    assert second.status_code == 200, second.text
    assert _promises(client, headers, "b-seal") == [_sealed(500), _sealed(500)]
    import server
    business_id = client.get("/api/me", headers=headers).json()["business_id"]
    database = server.app.state.box.db
    same = _pay(business_id, "b-seal", amount_cents=500, rev=second.json()["rev"])
    _check(database, same)
    _refused(database, _pay(business_id, "b-seal", amount_cents=50, rev=second.json()["rev"]))
    _refused(database, _pay(business_id, "b-seal", amount_cents=500, rev=second.json()["rev"], payee="Other Vendor"))
    _refused(database, _pay(business_id, "b-seal", amount_cents=500, rev=second.json()["rev"], invoice_number="INV-200"))
    _refused(database, _pay(
        business_id, "b-seal", amount_cents=500, rev=second.json()["rev"],
        vendor_site="https://other.example.test/pay",
    ))


def test_owner_request_stores_no_pay_terms(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    made = _bill(client, headers, "b-ask")
    asked = _act(client, headers, "b-ask", rev=made["rev"], action="request")
    assert asked.status_code == 200, asked.text
    listed = client.get("/api/activity", headers=headers).json()["entries"]
    rows = [row for row in listed if row["action"] == "bill_request"]
    assert len(rows) == 1
    assert rows[0]["promise"] == ""
    assert verify_chain(listed)


def test_legacy_and_cleared_promises(tmp_path):
    database = DB(tmp_path / "approvals.db")
    business_id = database.create_business("self-hosted", 100000, "{}", {})
    mark_finished_db(database, business_id)
    database.append_activity(business_id, "0xaaa", "bill_approve", "b-old", "", "", "1")
    assert current_promise(database, business_id, "b-old") is None
    _refused(database, _pay(business_id, "b-old", amount_cents=50, payee="Someone Else"))
    text = _sealed()
    other = _sealed(50, "Someone Else", "INV-9", "https://other.example.test/pay")
    database.append_activity(business_id, "0xaaa", "bill_approve", "b-mix", "", "", "1", text)
    database.append_activity(business_id, "0xbbb", "bill_approve", "b-mix", "", "", "1", other)
    assert current_promise(database, business_id, "b-mix") is None
    _refused(database, _pay(business_id, "b-mix"))
    database.append_activity(business_id, "0xaaa", "bill_approve", "b-edit", "", "", "1", text)
    database.append_activity(business_id, "0xaaa", "bill_edit", "b-edit", "", "")
    assert current_promise(database, business_id, "b-edit") == text
    _refused(database, _pay(business_id, "b-edit", amount_cents=50))
    database.append_activity(business_id, "0xaaa", "bill_approve", "b-agent", "", "", "1", text)
    _refused(database, _pay(business_id, "b-agent", amount_cents=50, agent_bill=True))
    _check(database, _pay(business_id, "b-agent", agent_bill=True, rev=1))
    try:
        _check(database, _pay(business_id, "b-agent", agent_bill=True, rev=9))
    except PayError as exc:
        assert exc.message == "This bill is not approved."
    else:
        raise AssertionError("an old approval rev was allowed")
    assert verify_chain([dict(row) for row in database.activity(business_id)])
    database.close()
