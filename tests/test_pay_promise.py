"""An approval is the saved bill. A log row cannot replace those terms."""

from eth_account import Account

from payrun import PayError, _check
from tests.test_s5 import mark_finished
from tests.test_api import (
    _accept,
    _act,
    _agree_and_pin,
    _approver_limit,
    _fresh,
    _share_vault,
    _sign_in,
)

OWNER = "0x" + "27" * 32
GUEST = "0x" + "93" * 32
SECOND = "0x" + "4c" * 32
PAYEE = "Quill Harbor Mill"
INVOICE = "QUILL-6400"
SITE = "https://mill.example/pay"
CENTS = 6400
BILL = "b-quill-6400"
OTHER = "b-kiln-2208"


def _company(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, owner=Account.from_key(OWNER).address)
    _owner, headers = _sign_in(client, OWNER)
    _agree_and_pin(client, headers)
    return client, headers


def _save(client, headers, bill_id, target):
    from tests.termseal import attach

    made = client.post("/api/records", headers=headers, json=attach({
        "kind": "bill",
        "id": bill_id,
        "iv": "iviviviviviviviv",
        "ciphertext": "Y2lwaGVydGV4dA==",
        "amount_cents": CENTS,
        "payee": PAYEE,
        "invoice_number": INVOICE,
        "vendor_site": SITE,
        "activity": {"action": "bill_add", "target": target},
    }))
    assert made.status_code == 200, made.text
    return made.json()


def _terms(client, headers, bill_id):
    import server

    me = client.get("/api/me", headers=headers).json()
    return server.app.state.box.db.bill_terms(me["business_id"], bill_id)


def _targets(client, headers, action):
    listed = client.get("/api/activity", headers=headers)
    assert listed.status_code == 200, listed.text
    return [row["target"] for row in listed.json()["entries"] if row["action"] == action]


def _pay(client, headers, **over):
    import server

    me = client.get("/api/me", headers=headers).json()
    spec = {
        "role": "owner",
        "bill_status": "Approved, waiting for Betty",
        "amount_cents": CENTS,
        "limit_cents": 100000,
        "approver_limit_cents": -1,
        "two_approval_cents": -1,
        "business_id": me["business_id"],
        "bill_id": BILL,
        "vendor_site": SITE,
        "invoice_number": INVOICE,
        "payee": PAYEE,
        "mode": "self-hosted",
        "intent": "pay",
        "username": "mill-clerk",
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
    return server.app.state.box.db, spec


def test_saved_terms_are_the_approval_and_a_log_row_cannot_clear_them(monkeypatch, tmp_path):
    client, headers = _company(monkeypatch, tmp_path)
    mark_finished(client, headers)
    made = _save(client, headers, BILL, OTHER)
    assert _targets(client, headers, "bill_add") == [BILL]
    other = client.post("/api/records", headers=headers, json={
        "kind": "bill",
        "id": OTHER,
        "iv": "iviviviviviviviv",
        "ciphertext": "Y2lwaGVydGV4dA==",
        "activity": {"action": "bill_add", "target": BILL},
    })
    assert other.status_code == 200, other.text
    edited = client.put(f"/api/records/{OTHER}", headers=headers, json={
        "iv": "iviviviviviv2222",
        "ciphertext": "bmV3Y2lwaGVy",
        "activity": {"action": "bill_edit", "target": BILL},
        "base_rev": other.json()["rev"],
    })
    assert edited.status_code == 200, edited.text
    assert BILL not in _targets(client, headers, "bill_edit")
    assert _targets(client, headers, "bill_edit") == [OTHER]
    forged = client.post("/api/activity", headers=headers, json={"action": "bill_edit", "target": BILL})
    assert forged.status_code == 400
    assert forged.json()["detail"] == "Unknown activity."
    asked = _act(
        client, headers, BILL, rev=made["rev"], action="request",
        amount_cents=100, payee="Other Mill", invoice_number="OTHER-100",
    )
    assert asked.status_code == 200, asked.text
    stored = _terms(client, headers, BILL)
    assert int(stored["amount_cents"]) == CENTS
    from tests.termseal import digest
    assert stored["terms_digest"] == digest(PAYEE, INVOICE, SITE)
    assert "payee" not in stored.keys()
    marked = _act(
        client, headers, BILL, rev=made["rev"], action="needs_review",
        amount_cents=100, payee="Other Mill", invoice_number="OTHER-100", vendor_site="https://other.example/pay",
    )
    assert marked.status_code == 200, marked.text
    carried = _terms(client, headers, BILL)
    assert int(carried["amount_cents"]) == CENTS
    from tests.termseal import digest
    assert carried["terms_digest"] == digest(PAYEE, INVOICE, SITE)
    assert "payee" not in carried.keys()
    assert "invoice_number" not in carried.keys()
    assert int(carried["rev"]) == marked.json()["rev"]

    _approver_limit(client, headers, 1000)
    approver = Account.from_key(GUEST)
    invited = client.post("/api/members/invite", headers=headers, json={
        "wallet": approver.address, "payment_pin": "482913",
    })
    assert invited.status_code == 200, invited.text
    _accept(client, GUEST, invited.json()["business_id"])
    _share_vault(client, headers, invited.json()["id"])
    _person, approver_headers = _sign_in(client, GUEST)
    _agree_and_pin(client, approver_headers)
    low = _act(
        client, approver_headers, BILL, rev=marked.json()["rev"],
        amount_cents=900, payee=PAYEE, invoice_number=INVOICE, vendor_site=SITE,
    )
    assert low.status_code == 400
    assert low.json()["detail"] == "This is not what was approved."
    honest = _act(
        client, approver_headers, BILL, rev=marked.json()["rev"],
        amount_cents=CENTS, payee=PAYEE, invoice_number=INVOICE, vendor_site=SITE,
    )
    assert honest.status_code == 403
    assert honest.json()["detail"] == "That bill is over your approval limit."
    assert int(_terms(client, headers, BILL)["amount_cents"]) == CENTS

    approved = _act(
        client, headers, BILL, rev=marked.json()["rev"],
        amount_cents=CENTS, payee=PAYEE, invoice_number=INVOICE, vendor_site=SITE,
    )
    assert approved.status_code == 200, approved.text
    assert int(_terms(client, headers, BILL)["amount_cents"]) == CENTS
    database, spec = _pay(client, headers, rev=approved.json()["rev"])
    try:
        from tests.termseal import digest
        _check(database, {
            **spec,
            "payee": "Other Mill",
            "terms_digest": digest("Other Mill", INVOICE, SITE),
        })
    except PayError as exc:
        assert exc.status == 400
        assert exc.message == "This is not what was approved."
    else:
        raise AssertionError("a different payee was allowed")
    try:
        _check(database, {**spec, "two_approval_cents": 2000})
    except PayError as exc:
        assert exc.message == "This bill needs a second approval."
    else:
        raise AssertionError("one approval paid a two-approval bill")

    second = Account.from_key(SECOND)
    invited_owner = client.post("/api/members/invite", headers=headers, json={
        "wallet": second.address, "role": "owner", "payment_pin": "482913",
    })
    assert invited_owner.status_code == 200, invited_owner.text
    _accept(client, SECOND, invited_owner.json()["business_id"])
    _share_vault(client, headers, invited_owner.json()["id"])
    _person, second_headers = _sign_in(client, SECOND)
    _agree_and_pin(client, second_headers)
    again = _act(
        client, second_headers, BILL, rev=approved.json()["rev"],
        amount_cents=CENTS, payee=PAYEE, invoice_number=INVOICE, vendor_site=SITE,
    )
    assert again.status_code == 200, again.text
    _check(database, {**spec, "two_approval_cents": 2000})
    assert int(_terms(client, headers, BILL)["amount_cents"]) == CENTS


def test_an_invited_owner_without_the_key_cannot_approve_or_pay(monkeypatch, tmp_path):
    client, headers = _company(monkeypatch, tmp_path)
    made = _save(client, headers, BILL, OTHER)
    guest = Account.from_key(GUEST)
    invited = client.post("/api/members/invite", headers=headers, json={
        "wallet": guest.address, "role": "owner", "payment_pin": "482913",
    })
    assert invited.status_code == 200, invited.text
    _accept(client, GUEST, invited.json()["business_id"])
    _person, guest_headers = _sign_in(client, GUEST)
    _agree_and_pin(client, guest_headers)
    denied = _act(
        client, guest_headers, BILL, rev=made["rev"],
        amount_cents=CENTS, payee=PAYEE, invoice_number=INVOICE, vendor_site=SITE,
    )
    assert denied.status_code == 403
    assert denied.json()["detail"] == "Not allowed"
    started = client.post("/api/runs", headers=guest_headers, json={"bill_id": BILL})
    assert started.status_code == 403
    assert started.json()["detail"] == "Not allowed"
    asked = client.post("/api/members/invite", headers=guest_headers, json={
        "wallet": Account.from_key(SECOND).address, "payment_pin": "482913",
    })
    assert asked.status_code == 403
    assert asked.json()["detail"] == "Not allowed"

    _share_vault(client, headers, invited.json()["id"])
    _person, guest_headers = _sign_in(client, GUEST)
    allowed = _act(
        client, guest_headers, BILL, rev=made["rev"],
        amount_cents=CENTS, payee=PAYEE, invoice_number=INVOICE, vendor_site=SITE,
    )
    assert allowed.status_code == 200, allowed.text
    assert int(_terms(client, headers, BILL)["amount_cents"]) == CENTS
