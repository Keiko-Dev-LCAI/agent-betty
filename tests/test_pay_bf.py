"""Two approvals stay on one bill, and a bank login follows its site."""

import pytest
from eth_account import Account

from guards import StepBlocked
from payrun import Control, PayError, _check, _goto
from tests.test_s5 import mark_finished
from tests.test_api import (
    _accept,
    _agree_and_pin,
    _fresh,
    _invite_approver,
    _share_vault,
    _sign_in,
)

BILL = "b-kelp-73015"
CENTS = 73015
GATE = 50000
PAYEE = "Cedar Ledger Supply"
INVOICE = "CL-73015"
SITE = "https://pay.cedar-ledger.example/bill"
HOST = "https://books.north-pier.example/pay"
LOGIN = "login-north-pier-73015"
KIND_LOGIN = "login-shelf-73015"
KIND_HOST = "https://shelf.kind-change.example"
CIPHER = "a2VscC03MzAxNQ=="


def _team(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    approver = Account.create()
    invited = _invite_approver(client, headers, approver.address)
    _accept(client, approver.key, invited["business_id"])
    _share_vault(client, headers, invited["id"])
    _person, approver_headers = _sign_in(client, approver)
    _agree_and_pin(client, approver_headers, "24681357")
    return client, headers, approver_headers, invited


def _gate(client, headers):
    saved = client.post("/api/settings/customize", headers=headers, json={
        "payment_pin": "482913",
        "approver_limit_cents": "",
        "two_approval_cents": GATE,
        "menu": {},
    })
    assert saved.status_code == 200, saved.text


def _bill(client, headers):
    from tests.termseal import attach

    made = client.post("/api/records", headers=headers, json=attach({
        "kind": "bill", "id": BILL, "iv": "iviviviviviviviv", "ciphertext": CIPHER,
        "activity": {"action": "bill_add", "target": BILL},
        "amount_cents": CENTS, "payee": PAYEE, "invoice_number": INVOICE, "vendor_site": SITE,
    }))
    assert made.status_code == 200, made.text
    return made.json()


def _approve(client, headers, rev, pin):
    from tests.termseal import attach

    return client.post(f"/api/bills/{BILL}/act", headers=headers, json=attach({
        "action": "approve",
        "iv": "iviviviviviv2222",
        "ciphertext": "bmV3Y2lwaGVy",
        "payment_pin": pin,
        "amount_cents": CENTS,
        "payee": PAYEE,
        "invoice_number": INVOICE,
        "vendor_site": SITE,
        "base_rev": int(rev),
    }))


def _spec(business_id, rev):
    from tests.termseal import digest

    return {
        "role": "owner",
        "bill_status": "Approved, waiting for Betty",
        "amount_cents": CENTS,
        "limit_cents": 10000000,
        "approver_limit_cents": -1,
        "two_approval_cents": GATE,
        "business_id": business_id,
        "bill_id": BILL,
        "vendor_site": SITE,
        "invoice_number": INVOICE,
        "payee": PAYEE,
        "mode": "self-hosted",
        "intent": "pay",
        "username": "bookkeeper",
        "password": "local-only",
        "browser_url": "http://127.0.0.1:9",
        "browser_token": "browser-test-token",
        "terms_digest": digest(PAYEE, INVOICE, SITE),
    }


def test_approver_then_owner_starts_and_a_removed_approver_does_not(monkeypatch, tmp_path):
    client, headers, approver_headers, invited = _team(monkeypatch, tmp_path)
    mark_finished(client, headers)
    _gate(client, headers)
    made = _bill(client, headers)
    first = _approve(client, approver_headers, made["rev"], "24681357")
    assert first.status_code == 200, first.text
    assert first.json()["rev"] == made["rev"]
    second = _approve(client, headers, made["rev"], "482913")
    assert second.status_code == 200, second.text
    assert second.json()["rev"] == made["rev"]
    import server
    business_id = client.get("/api/me", headers=headers).json()["business_id"]
    database = server.app.state.box.db
    row = database.record(business_id, BILL)
    assert int(row["rev"]) == made["rev"]
    assert row["ciphertext"] == CIPHER
    _check(database, _spec(business_id, made["rev"]))
    database.update_member(invited["id"], status="removed")
    try:
        _check(database, _spec(business_id, made["rev"]))
    except PayError as exc:
        assert exc.status == 400
        assert exc.message == "This bill needs a second approval."
    else:
        raise AssertionError("a removed approver still counted")


def test_bank_site_without_a_login_id_is_read_only(monkeypatch, tmp_path):
    client, headers, _approver_headers, _invited = _team(monkeypatch, tmp_path)
    saved = client.post(f"/api/logins/{LOGIN}/policy", headers=headers, json={
        "host": "https://books.north-pier.example", "kind": "bank",
    })
    assert saved.status_code == 200, saved.text
    assert "bank" not in "books.north-pier.example"
    body = {
        "bill_id": "b-pier-73015",
        "vendor_site": HOST,
        "amount_cents": 1200,
        "payee": "North Pier Books",
        "invoice_number": "NP-73015",
        "status": "Approved, waiting for Betty",
        "browser_mode": "chrome",
        "device_id": "ab" * 8,
        "login": {"username": "bookkeeper", "password": "local-only"},
    }
    refused = client.post("/api/runs", headers=headers, json=body)
    assert refused.status_code == 403, refused.text
    assert "read-only" in refused.json()["detail"]
    misleading = {**body, "login_id": "login-counter-73015"}
    client.post("/api/logins/login-counter-73015/policy", headers=headers, json={
        "host": "https://other-counter.example", "kind": "vendor",
    })
    still = client.post("/api/runs", headers=headers, json=misleading)
    assert still.status_code == 403, still.text
    assert "read-only" in still.json()["detail"]


def test_kind_change_without_a_pin_is_refused(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    made = client.post(f"/api/logins/{KIND_LOGIN}/policy", headers=headers, json={
        "host": KIND_HOST, "kind": "bank",
    })
    assert made.status_code == 200, made.text
    changed = client.post(f"/api/logins/{KIND_LOGIN}/policy", headers=headers, json={
        "host": KIND_HOST, "kind": "vendor",
    })
    assert changed.status_code == 400
    assert changed.json()["detail"] == "Enter your payment PIN."
    kept = client.get("/api/logins/policy", headers=headers).json()["policies"]
    assert kept[0]["kind"] == "bank"
    allowed = client.post(f"/api/logins/{KIND_LOGIN}/policy", headers=headers, json={
        "host": KIND_HOST, "kind": "vendor", "payment_pin": "482913",
    })
    assert allowed.status_code == 200, allowed.text
    assert allowed.json()["kind"] == "vendor"


def test_a_later_bank_host_is_not_opened():
    class Quiet:
        def goto(self, sid, url):
            raise AssertionError(url)

    spec = {
        "intent": "pay",
        "policy_for_host": lambda raw: (
            {"login_kind": "bank", "bank_pay_allowed": False}
            if "moss-pay.example" in str(raw)
            else {"login_kind": "vendor", "bank_pay_allowed": False}
        ),
    }
    control = Control()
    control.session_id = "sid"
    with pytest.raises(StepBlocked) as caught:
        _goto(Quiet(), control, spec, "https://pay.moss-pay.example/move")
    assert caught.value.rule == "bank_readonly"
