"""An approval is the stored terms. A client log row cannot change them."""

from eth_account import Account

from db import DB
from payrun import PayError, _check
from tests.test_api import (
    _accept,
    _act,
    _agree_and_pin,
    _approver_limit,
    _fresh,
    _share_vault,
    _sign_in,
)

PAYEE = "Lumen Glassworks"
INVOICE = "LG-4815"
SITE = "https://lumen-pay.example/settle"
OTHER_SITE = "https://other-lumen.example/pay"
CENTS = 4815
BILL = "b-lumen-4815"
GUEST = "0x" + "8d" * 32


def _company(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    return client, headers


def _save(client, headers, bill_id, cents, payee=PAYEE):
    from tests.termseal import attach

    made = client.post("/api/records", headers=headers, json=attach({
        "kind": "bill",
        "id": bill_id,
        "iv": "iviviviviviviviv",
        "ciphertext": "Y2lwaGVydGV4dA==",
        "amount_cents": cents,
        "payee": payee,
        "invoice_number": INVOICE,
        "vendor_site": SITE,
        "vendor_id": "v-lumen",
        "pay_site": SITE,
    }))
    assert made.status_code == 200, made.text
    return made.json()


def _stored(client, headers, bill_id):
    import server

    me = client.get("/api/me", headers=headers).json()
    return server.app.state.box.db.bill_terms(me["business_id"], bill_id)


def _spec(business_id, bill_id, rev, **over):
    spec = {
        "role": "owner",
        "bill_status": "Approved, waiting for Betty",
        "amount_cents": CENTS,
        "limit_cents": 1_000_000,
        "approver_limit_cents": -1,
        "two_approval_cents": -1,
        "business_id": business_id,
        "bill_id": bill_id,
        "vendor_site": SITE,
        "invoice_number": INVOICE,
        "payee": PAYEE,
        "mode": "self-hosted",
        "intent": "pay",
        "username": "lumen-clerk",
        "password": "local-only",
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
        return exc.message
    raise AssertionError("a pay run was allowed")


def test_client_log_rows_cannot_retarget_a_pay(monkeypatch, tmp_path):
    client, headers = _company(monkeypatch, tmp_path)
    made = _save(client, headers, BILL, CENTS)
    approver = Account.from_key(GUEST)
    invited = client.post("/api/members/invite", headers=headers, json={
        "wallet": approver.address, "payment_pin": "482913",
    })
    assert invited.status_code == 200, invited.text
    _accept(client, GUEST, invited.json()["business_id"])
    _share_vault(client, headers, invited.json()["id"])
    _person, approver_headers = _sign_in(client, GUEST)
    _agree_and_pin(client, approver_headers)
    for action in ("bill_add", "bill_edit"):
        forged = client.post("/api/activity", headers=approver_headers, json={"action": action, "target": BILL})
        assert forged.status_code == 400
        assert forged.json()["detail"] == "Unknown activity."
    approved = _act(
        client, approver_headers, BILL, rev=made["rev"],
        amount_cents=CENTS, payee=PAYEE, invoice_number=INVOICE, vendor_site=SITE,
    )
    assert approved.status_code == 200, approved.text
    import server

    me = client.get("/api/me", headers=headers).json()
    database = server.app.state.box.db
    message = _refused(database, _spec(
        me["business_id"], BILL, approved.json()["rev"],
        amount_cents=481500, vendor_site=OTHER_SITE, payee="Other Lumen",
    ))
    assert message == "This is not what was approved."


def test_needs_review_keeps_terms_and_auto_does_not_apply(monkeypatch, tmp_path):
    client, headers = _company(monkeypatch, tmp_path)
    made = _save(client, headers, BILL, CENTS)
    rule = client.post("/api/autoapprove", headers=headers, json={
        "vendor_id": "v-lumen",
        "max_cents": 5000,
        "lead_days": 1,
        "pay_site": "https://request-kiln.example/pay",
        "account_number": "RK-350",
        "payee": "Request Kiln",
        "payment_pin": "482913",
        "on": True,
    })
    assert rule.status_code == 200, rule.text
    marked = _act(
        client, headers, BILL, rev=made["rev"], action="needs_review",
        amount_cents=350, payee="Request Kiln", invoice_number="RK-350",
        vendor_site="https://request-kiln.example/pay",
    )
    assert marked.status_code == 200, marked.text
    stored = _stored(client, headers, BILL)
    assert int(stored["amount_cents"]) == CENTS
    from tests.termseal import digest
    assert stored["terms_digest"] == digest(PAYEE, INVOICE, SITE)
    assert "payee" not in stored.keys()
    auto = client.post(f"/api/bills/{BILL}/auto", headers=headers, json={
        "payment_pin": "482913",
        "vendor_id": "v-lumen",
        "amount_cents": 350,
        "payee": "Request Kiln",
        "invoice_number": "RK-350",
        "pay_site": "https://request-kiln.example/pay",
        "account_number": "RK-350",
    })
    assert auto.status_code == 422, auto.text
    assert auto.json()["detail"] == "That request was not valid: vendor_id"
    clean = client.post(f"/api/bills/{BILL}/auto", headers=headers, json={"payment_pin": "482913"})
    assert clean.status_code == 200, clean.text
    assert clean.json()["applied"] is False
    again = _stored(client, headers, BILL)
    assert int(again["amount_cents"]) == CENTS
    from tests.termseal import digest
    assert again["terms_digest"] == digest(PAYEE, INVOICE, SITE)
    assert "payee" not in again.keys()


def test_approver_limit_uses_the_stored_amount(monkeypatch, tmp_path):
    client, headers = _company(monkeypatch, tmp_path)
    _approver_limit(client, headers, 800)
    made = _save(client, headers, "b-lumen-7240", 7240)
    approver = Account.from_key(GUEST)
    invited = client.post("/api/members/invite", headers=headers, json={
        "wallet": approver.address, "payment_pin": "482913",
    })
    assert invited.status_code == 200, invited.text
    _accept(client, GUEST, invited.json()["business_id"])
    _share_vault(client, headers, invited.json()["id"])
    _person, approver_headers = _sign_in(client, GUEST)
    _agree_and_pin(client, approver_headers)
    small = _act(
        client, approver_headers, "b-lumen-7240", rev=made["rev"],
        amount_cents=724, payee=PAYEE, invoice_number=INVOICE, vendor_site=SITE,
    )
    assert small.status_code == 400
    assert small.json()["detail"] == "This is not what was approved."
    full = _act(
        client, approver_headers, "b-lumen-7240", rev=made["rev"],
        amount_cents=7240, payee=PAYEE, invoice_number=INVOICE, vendor_site=SITE,
    )
    assert full.status_code == 403
    assert full.json()["detail"] == "That bill is over your approval limit."


def test_an_old_approval_with_no_promise_cannot_pay_a_different_payee(tmp_path):
    database = DB(tmp_path / "old.db")
    business_id = database.create_business("self-hosted", 100000, "{}", {})
    database.append_activity(business_id, "0xaaa", "bill_approve", "b-old-lumen", "", "", "1", "")
    message = _refused(database, _spec(business_id, "b-old-lumen", 1, payee="Other Lumen", amount_cents=900))
    assert message == "This is not what was approved."


def test_an_owner_edit_voids_both_approvals(monkeypatch, tmp_path):
    client, headers = _company(monkeypatch, tmp_path)
    made = _save(client, headers, BILL, CENTS)
    approver = Account.from_key(GUEST)
    invited = client.post("/api/members/invite", headers=headers, json={
        "wallet": approver.address, "payment_pin": "482913",
    })
    assert invited.status_code == 200, invited.text
    _accept(client, GUEST, invited.json()["business_id"])
    _share_vault(client, headers, invited.json()["id"])
    _person, approver_headers = _sign_in(client, GUEST)
    _agree_and_pin(client, approver_headers)
    first = _act(
        client, headers, BILL, rev=made["rev"],
        amount_cents=CENTS, payee=PAYEE, invoice_number=INVOICE, vendor_site=SITE,
    )
    assert first.status_code == 200, first.text
    second = _act(
        client, approver_headers, BILL, rev=made["rev"],
        amount_cents=CENTS, payee=PAYEE, invoice_number=INVOICE, vendor_site=SITE,
    )
    assert second.status_code == 200, second.text
    from tests.termseal import attach
    edited = client.put(f"/api/records/{BILL}", headers=headers, json=attach({
        "iv": "iviviviviviv3333",
        "ciphertext": "ZWRpdGVk",
        "amount_cents": CENTS,
        "payee": PAYEE,
        "invoice_number": INVOICE,
        "vendor_site": SITE,
        "vendor_id": "v-lumen",
        "pay_site": SITE,
        "base_rev": made["rev"],
    }))
    assert edited.status_code == 200, edited.text
    assert edited.json()["rev"] != made["rev"]
    import server

    me = client.get("/api/me", headers=headers).json()
    message = _refused(server.app.state.box.db, _spec(me["business_id"], BILL, edited.json()["rev"]))
    assert message == "This bill is not approved."
