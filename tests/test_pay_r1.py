"""Sign-in clicks are not pay controls. The wordings here are not the task examples."""

import pytest

from guards import StepBlocked
from paygate import click_rule, pay_gate
from payrun import Control, _act


class Quiet:
    def __init__(self):
        self.acts = []

    def act(self, sid, action, ref, text):
        self.acts.append((action, ref, text))


def _control(outline):
    control = Control()
    control.session_id = "sid"
    control.outline = outline
    return control


def _spec(intent="pay", **over):
    spec = {
        "intent": intent,
        "amount_cents": 7340,
        "payee": "Harbor Lantern",
        "invoice_number": "HL-7340",
        "vendor_host": "lantern.example",
        "business_id": "biz",
        "wallet": "0xabc",
    }
    spec.update(over)
    return spec


def _page(fields, buttons, text=None):
    return {
        "title": "Portti",
        "host": "lantern.example",
        "text": text or ["Tervetuloa"],
        "cells": [],
        "headings": [],
        "fields": fields,
        "buttons": buttons,
    }


def _password():
    return {"ref": "pw", "type": "password", "label": "Salasana", "autocomplete": "current-password"}


def _go(text="", aria="", value=""):
    return {"ref": "go", "type": "submit", "text": text, "aria": aria, "value": value}


_INTENTS = ("pay", "autopay_on", "check_payment", "autopay_check")


def _allowed(page, intent):
    browser = Quiet()
    _act(browser, _control(page), _spec(intent), "click", "go", "")
    assert browser.acts == [("click", "go", "")]
    gate = pay_gate(page, _spec(intent), "go", {"submitted": 0})
    assert gate["kind"] == "pass"
    assert gate.get("signin") is True
    assert click_rule(page, _spec(intent), "go") == ""


def test_sign_in_words_outside_the_lists_are_allowed_for_every_intent():
    pages = [
        _page([_password()], [_go("Kirjaudu")]),
        _page([_password()], [_go("Zaloguj się")]),
        _page([_password()], [_go("ログイン")]),
        _page([_password()], [_go(aria="Войти")]),
        _page([_password()], [_go()]),
        _page(
            [{"ref": "who", "type": "text", "label": "Tunnus", "autocomplete": "section-blue username"}],
            [_go("Zaloguj się")],
        ),
        _page(
            [{"ref": "mail", "type": "email", "label": "Posti", "autocomplete": ""}],
            [_go("Jatka")],
        ),
        _page(
            [{"ref": "otp", "type": "text", "label": "Kertakoodi", "autocomplete": "one-time-code"}],
            [_go("Vahvista")],
        ),
    ]
    for page in pages:
        for intent in _INTENTS:
            _allowed(page, intent)


def test_a_password_box_beside_a_charge_still_stops_for_confirm():
    page = _page(
        [_password()],
        [_go("Authorise")],
        ["Harbor Lantern", "Amount due $73.40"],
    )
    gate = pay_gate(page, _spec("pay"), "go", {"submitted": 0})
    assert gate["kind"] == "confirm"
    assert gate.get("signin") is not True
    assert click_rule(page, _spec("pay"), "go") == "not_allowed"
    assert click_rule(page, _spec("pay"), "go", confirmed_ref="go") == ""


def test_a_login_field_on_a_priced_page_still_goes_through_the_gate():
    page = _page(
        [_password()],
        [_go("Kirjaudu")],
        ["Harbor Lantern", "Amount due $73.40"],
    )
    gate = pay_gate(page, _spec("autopay_on"), "go", {"submitted": 0})
    assert gate["kind"] == "confirm"
    assert gate.get("signin") is not True


def test_a_new_card_box_keeps_the_login_button_in_the_gate():
    page = _page(
        [_password(), {"ref": "pan", "type": "text", "label": "Korttinumero", "autocomplete": "cc-number", "value": ""}],
        [_go("Kirjaudu")],
    )
    gate = pay_gate(page, _spec("pay"), "go", {"submitted": 0})
    assert gate["kind"] == "stop"
    assert gate.get("signin") is not True
    assert gate.get("rule") == "new_payment_method"
    assert click_rule(page, _spec("pay"), "go") == "new_payment_method"


def test_a_deny_word_on_a_sign_in_button_keeps_its_rule():
    page = _page([_password()], [_go("Kirjaudu wire")])
    browser = Quiet()
    with pytest.raises(StepBlocked) as raised:
        _act(browser, _control(page), _spec("check_payment"), "click", "go", "")
    assert raised.value.rule == "wire"
    assert browser.acts == []
    assert click_rule(page, _spec("pay"), "go") == "wire"


def test_a_submit_label_on_a_login_page_stops_without_paying():
    page = _page([_password()], [_go("Submit")])
    gate = pay_gate(page, _spec("pay"), "go", {"submitted": 0})
    assert gate["kind"] == "stop"
    assert gate.get("signin") is not True
    browser = Quiet()
    with pytest.raises(StepBlocked) as raised:
        _act(browser, _control(page), _spec("pay"), "click", "go", "")
    assert raised.value.rule == "amount"
    assert browser.acts == []


def test_a_submit_with_no_login_field_is_still_a_pay_control():
    page = _page([], [_go("Kirjaudu")])
    gate = pay_gate(page, _spec("pay"), "go", {"submitted": 0})
    assert gate["kind"] == "stop"
    assert gate.get("signin") is not True
