"""Navigation controls do not compete with the one pay button."""

from paygate import pay_gate
from tests.test_pay_r1 import _page, _spec


def test_log_out_help_and_cancel_leave_one_pay_button():
    page = _page(
        [],
        [
            {"ref": "out", "type": "button", "text": "Log out"},
            {"ref": "help", "type": "button", "text": "Help"},
            {"ref": "back", "type": "button", "text": "Cancel"},
            {"ref": "go", "type": "button", "text": "Authorise"},
        ],
        ["Laituri Glass", "Amount due $27.80"],
    )
    spec = _spec("pay", amount_cents=2780, payee="Laituri Glass")
    gate = pay_gate(page, spec, "go", {"submitted": 0})
    assert gate["kind"] == "confirm"
    assert gate.get("rule") is None


def test_one_control_on_a_priced_page_confirms_without_an_english_pay_word():
    alone = _page(
        [],
        [{"ref": "go", "type": "button", "text": "Maksa"}],
        ["Laituri Glass", "Amount due $27.80"],
    )
    spec = _spec("pay", amount_cents=2780, payee="Laituri Glass")
    gate = pay_gate(alone, spec, "go", {"submitted": 0})
    assert gate["kind"] == "confirm"
    crowded = _page(
        [],
        [
            {"ref": "out", "type": "button", "text": "Kirjaudu ulos"},
            {"ref": "go", "type": "button", "text": "Maksa"},
        ],
        ["Laituri Glass", "Amount due $27.80"],
    )
    unclear = pay_gate(crowded, spec, "go", {"submitted": 0})
    assert unclear["kind"] == "stop"
    assert unclear.get("rule") == "ambiguous"


def test_two_pay_buttons_still_stop():
    page = _page(
        [],
        [
            {"ref": "a", "type": "submit", "text": "Authorise"},
            {"ref": "b", "type": "button", "text": "Schedule payment"},
        ],
        ["Laituri Glass", "Amount due $27.80"],
    )
    spec = _spec("pay", amount_cents=2780, payee="Laituri Glass")
    gate = pay_gate(page, spec, "a", {"submitted": 0})
    assert gate["kind"] == "stop"
    assert gate.get("rule") == "ambiguous"
    assert "could not tell" in gate["message"]
