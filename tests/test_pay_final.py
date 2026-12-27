"""Extra amounts and ticked boxes are judged at the final pay step only."""

from guards import blocked, pay_stop


def _list():
    return {
        "title": "Open invoices",
        "text": ["Harbor kiln $40.00", "Walk-in $7.25", "Counter $18.00"],
        "buttons": [{"ref": "id:enter", "text": "Sign in", "type": "submit"}],
        "fields": [
            {"type": "text", "name": "user", "autocomplete": "username", "value": ""},
            {"type": "checkbox", "name": "stay", "label": "Remember this browser", "checked": True},
            {"type": "text", "name": "desk-code", "inputmode": "numeric", "value": ""},
        ],
    }


def test_a_bill_list_does_not_stop_before_the_final_step():
    spec = {"amount_cents": 6400, "payee": "Quill Harbor Mill", "payment_method": "Visa ending 1884"}
    page = _list()
    assert pay_stop(page, spec, final=False) == ""
    assert blocked("pay", "click", "id:enter", "", page, spec) == ""
    assert pay_stop(page, spec, final=True) == ""


def test_a_code_box_is_not_a_new_card_and_a_card_field_still_is():
    spec = {"amount_cents": 6400, "payment_method": "Visa ending 1884"}
    code = {
        "fields": [{"type": "text", "name": "desk-code", "inputmode": "numeric", "value": ""}],
        "buttons": [{"ref": "id:go", "text": "Continue", "type": "submit"}],
    }
    assert pay_stop(code, spec) == ""
    card = {
        "fields": [{"type": "text", "name": "pan", "autocomplete": "cc-number", "value": ""}],
        "buttons": [{"ref": "id:pay", "text": "Pay now", "type": "submit"}],
    }
    assert pay_stop(card, spec, final=False) == ""
    assert pay_stop(card, spec, final=True) == "new_payment_method"


def test_a_table_figure_is_not_the_step_total():
    spec = {"amount_cents": 6400, "payee": "Quill Harbor Mill", "payment_method": "Visa ending 1884"}
    quiet = {
        "title": "Review payment",
        "buttons": [{"ref": "id:send", "text": "Confirm", "type": "submit"}],
        "lines": [
            {"text": "Amount due $64.00", "form": "", "in_table": False, "in_link": False},
            {"text": "Last payment $4.00", "form": "", "in_table": True, "in_link": False},
        ],
    }
    assert pay_stop(quiet, spec, final=False) == ""
    assert pay_stop(quiet, spec, final=True) == ""
    loud = {
        "title": "Review payment",
        "buttons": [{"ref": "id:send", "text": "Confirm", "type": "submit"}],
        "lines": [
            {"text": "Amount due $77.10", "form": "", "in_table": False, "in_link": False},
            {"text": "Last payment $4.00", "form": "", "in_table": True, "in_link": False},
        ],
    }
    assert pay_stop(loud, spec, final=False) == ""
    assert pay_stop(loud, spec, final=True) == "upsell"
    assert blocked("pay", "click", "id:send", "", loud, spec) == "upsell"
