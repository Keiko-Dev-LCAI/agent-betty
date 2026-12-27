"""Confirm uses the page read. A missing payee or amount is refused."""

import pytest

from db import DB
from payrun import Control, PayError, _LOCK, _CONTROLS, _PUBLIC, submit_confirm


def _waiting(tmp_path, review):
    database = DB(tmp_path / "df.db")
    business = database.create_business("self-hosted", 50000, "{}", {})
    run_id = database.create_run(business, "bill-moth", "desk-wallet", 4, False)
    database.update_run(run_id, status="confirm")
    control = Control()
    with _LOCK:
        _CONTROLS[run_id] = control
        _PUBLIC[run_id] = {"steps": [], "review": review, "browser_mode": "server"}
    return database, business, run_id, control


def _clear(run_id):
    with _LOCK:
        _CONTROLS.pop(run_id, None)
        _PUBLIC.pop(run_id, None)


def test_a_page_that_was_not_read_cannot_be_confirmed(tmp_path):
    database, business, run_id, control = _waiting(tmp_path, {
        "payee": "Moth Glass Atelier",
        "amount_cents": 4480,
        "invoice_number": "MG-7714",
        "host": "settle.moth-glass.example",
    })
    try:
        with pytest.raises(PayError) as raised:
            submit_confirm(database, business, run_id)
        assert raised.value.status == 400
        assert control.confirmed.is_set() is False
    finally:
        _clear(run_id)


def test_an_amount_without_a_payee_cannot_be_confirmed(tmp_path):
    database, business, run_id, control = _waiting(tmp_path, {
        "page_amount_cents": 4480,
        "page_amount_text": "$44.80",
    })
    try:
        with pytest.raises(PayError) as raised:
            submit_confirm(database, business, run_id)
        assert raised.value.status == 400
        assert control.confirmed.is_set() is False
    finally:
        _clear(run_id)


def test_an_autopay_switch_confirms_without_a_bill_amount(tmp_path):
    database, business, run_id, control = _waiting(tmp_path, {"confirm": "autopay", "host": "127.0.0.1"})
    try:
        body = submit_confirm(database, business, run_id)
        assert body["status"] == "confirmed"
        assert control.confirmed.is_set() is True
    finally:
        _clear(run_id)


def test_a_full_page_read_can_be_confirmed(tmp_path):
    database, business, run_id, control = _waiting(tmp_path, {
        "payee": "Moth Glass Atelier",
        "amount_cents": 4480,
        "page_payee": "Moth Glass Atelier",
        "page_amount_cents": 4480,
        "host": "settle.moth-glass.example",
    })
    try:
        body = submit_confirm(database, business, run_id)
        assert body["status"] == "confirmed"
        assert control.confirmed.is_set() is True
    finally:
        _clear(run_id)
