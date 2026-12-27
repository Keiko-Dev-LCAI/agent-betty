"""Pay clicks confirm or stop. Inputs here are not the audit's sample pages."""

from db import DB
from guards import blocked
from paygate import DID_NOT_PRESS, MAYBE_PAID, pay_gate
from payrun import PageChanged, _finish_from_page, _same_review, cancel


def _spec(**over):
    spec = {
        "intent": "pay",
        "amount_cents": 25075,
        "payee": "Åkerman Fisk",
        "invoice_number": "AF-90931",
        "vendor_host": "pay.example",
        "business_id": "biz",
        "wallet": "0x" + "ab" * 20,
        "bill_id": "bill-af",
        "vendor_site": "https://pay.example/due",
    }
    spec.update(over)
    return spec


def _page(text, buttons, cells=None, fields=None):
    return {
        "title": "Granskning",
        "host": "pay.example",
        "text": text,
        "cells": cells or [],
        "fields": fields or [],
        "buttons": buttons,
    }


def test_one_cent_off_stops_and_does_not_pass():
    outline = _page(
        ["Faktura AF-90931", "Åkerman Fisk", "Total $250.76"],
        [{"ref": "id:go", "text": "Authorize", "type": "submit"}],
    )
    gate = pay_gate(outline, _spec(), "id:go", {"submitted": 0})
    assert gate["kind"] == "stop"
    assert gate["kind"] != "pass"


def test_euro_grouping_with_a_non_english_pay_button_confirms():
    outline = _page(
        ["Faktura NW-44190", "Nordlicht Werft", "Gesamt 2.468,15 €"],
        [{"ref": "id:go", "text": "Bezahlen", "type": "button"}],
    )
    gate = pay_gate(outline, _spec(amount_cents=246815, payee="Nordlicht Werft", invoice_number="NW-44190"), "id:go", {"submitted": 0})
    assert gate["kind"] == "confirm"
    assert gate["page_amount_cents"] == 246815
    assert "Nordlicht Werft" in gate["page_payee"]


def test_a_total_that_exists_only_in_a_table_cell_is_read():
    outline = _page(
        ["Faktura ZX-17"],
        [{"ref": "id:go", "text": "Zahlen", "type": "button"}],
        cells=["Åkerman Fisk", "Summe", "640,20 €"],
    )
    gate = pay_gate(outline, _spec(amount_cents=64020, invoice_number="ZX-17"), "id:go", {"submitted": 0})
    assert gate["kind"] == "confirm"
    assert gate["page_amount_cents"] == 64020


def test_authorize_with_no_amount_stops():
    outline = _page(
        ["Faktura AF-90931", "Åkerman Fisk"],
        [{"ref": "id:go", "text": "Authorize", "type": "button"}],
    )
    gate = pay_gate(outline, _spec(), "id:go", {"submitted": 0})
    assert gate["kind"] == "stop"


def test_done_without_a_click_is_not_paid():
    calls = []

    class DB:
        def get_run(self, _business, _run):
            return {"submitted": 0}

        def append_activity(self, *args):
            calls.append(args)

    def finish(*args):
        calls.append(args)

    _finish_from_page(DB(), "run", _spec(), {"title": "Receipt", "text": ["Reference number ZX-55", "$250.75"]}, None, finish)
    assert calls == [("needs_review", DID_NOT_PRESS)]


def test_cancel_after_the_click_holds_the_bill(tmp_path):
    database = DB(tmp_path / "hold.db")
    run_id = database.create_run("biz", "bill-af", "0x" + "ab" * 20, 1, True, 3)
    database.update_run(run_id, status="running", submitted=1, last_message="Sending the payment…")
    body = cancel(database, "biz", run_id)
    assert body["status"] == "interrupted"
    assert body["last_message"] == MAYBE_PAID
    assert database.blocking_interrupt("biz", "bill-af")
    assert "Nothing was paid" not in body["last_message"]


def test_a_fee_added_before_the_click_is_a_change():
    first = _page(
        ["Faktura AF-90931", "Åkerman Fisk", "Total $250.75"],
        [{"ref": "id:go", "text": "Authorize", "type": "submit"}],
    )
    opened = pay_gate(first, _spec(), "id:go", {"submitted": 0})
    assert opened["kind"] == "confirm"
    later = _page(
        ["Faktura AF-90931", "Åkerman Fisk", "Total $250.75", "Service $0.20"],
        [{"ref": "id:go", "text": "Authorize", "type": "submit"}],
    )
    again = pay_gate(later, _spec(), "id:go", {"submitted": 0})
    assert again["kind"] == "stop"
    remembered = {
        "page_amount_cents": opened["page_amount_cents"],
        "page_payee": opened["page_payee"],
        "page_amounts": opened["page_amounts"],
    }
    assert _same_review(remembered, again) is False


def test_an_enrolled_switch_is_a_final_target():
    outline = _page(
        [],
        [{"ref": "id:sw", "text": "Enrolled", "type": "button", "role": "switch", "aria_pressed": "true"}],
    )
    gate = pay_gate(outline, _spec(intent="autopay_on", amount_cents=0, payee=""), "id:sw", {"submitted": 0})
    assert gate["kind"] == "confirm"
    assert gate["control"] == "on"


def test_a_one_character_invoice_does_not_allow_a_click():
    outline = _page(["Desk"], [{"ref": "id:x", "text": "Open 3", "type": ""}])
    assert blocked("pay", "click", "id:x", "", outline, _spec(invoice_number="3")) == "not_allowed"


def test_page_changed_is_an_error():
    assert PageChanged("changed")
