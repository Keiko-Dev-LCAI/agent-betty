"""A finished pay updates the bill. A second Pay now is refused."""

import pytest

import payrun
from db import DB
from payrun import PayError

WALLET = "0x" + "ab" * 20


def _spec(business, bill):
    return {
        "intent": "",
        "role": "owner",
        "mode": "self-hosted",
        "business_id": business,
        "bill_id": bill,
        "bill_status": "Approved, waiting for Betty",
        "amount_cents": 2500,
        "limit_cents": 100000,
        "vendor_site": "https://pay.example/bills/QX-77",
        "invoice_number": "QX-77",
        "payee": "Any Vendor",
        "username": "user",
        "password": "secret",
        "browser_url": "http://127.0.0.1:9",
        "browser_token": "browser-test-token",
    }


def test_a_paid_run_refuses_a_second_pay_on_a_different_bill_id(tmp_path):
    database = DB(tmp_path / "pay.db")
    business = "biz-fresh"
    paid_bill = "b-fresh-77"
    run_id = database.create_run(business, paid_bill, WALLET, 5, False)
    assert run_id
    database.update_run(run_id, status="paid")
    with pytest.raises(PayError) as caught:
        payrun._check(database, _spec(business, paid_bill))
    assert caught.value.status == 400
    assert "already paid" in caught.value.message
    with pytest.raises(PayError) as other:
        payrun._check(database, _spec(business, "b-other-88"))
    assert "already paid" not in other.value.message
