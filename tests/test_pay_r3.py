"""A stopped click keeps its rule name. The pages here are not the trap fixtures."""

import pytest

from db import DB
from guards import StepBlocked
from paygate import click_rule
from payrun import YOUR_TURN, _act, _blocked_stop
from tests.test_pay_r1 import Quiet, _control, _page, _spec


def test_a_named_stop_is_logged_and_an_upsell_asks_for_review(tmp_path):
    deny = _page([], [{"ref": "go", "type": "button", "text": "Close account"}])
    browser = Quiet()
    with pytest.raises(StepBlocked) as stopped:
        _act(browser, _control(deny), _spec("pay"), "click", "go", "")
    assert stopped.value.rule == "close_account"
    assert browser.acts == []

    upsell = _page(
        [{"type": "checkbox", "name": "lahja", "label": "Lahjapakkaus", "checked": True}],
        [{"ref": "go", "type": "submit", "text": "Vahvista"}],
        ["Satama Kioski", "Summa $19.40"],
    )
    spec = _spec("pay", amount_cents=1940, payee="Satama Kioski", vendor_host="kioski.example")
    browser = Quiet()
    with pytest.raises(StepBlocked) as held:
        _act(browser, _control(upsell), spec, "click", "go", "Lahjapakkaus")
    assert held.value.rule == "upsell"
    assert browser.acts == []
    assert click_rule(upsell, spec, "go") == "upsell"

    plain = _page([], [{"ref": "go", "type": "button", "text": "Asetukset"}])
    assert click_rule(plain, _spec("pay"), "go") == "not_allowed"

    database = DB(tmp_path / "betty.db")
    business_id = database.create_business("self-hosted", 100000, "{}", {"pay": "mistral-small:24b"})
    wallet = "0x" + "ab" * 20
    database.add_member(business_id, wallet, "owner", "active", "")
    spec = dict(spec)
    spec["business_id"] = business_id
    spec["wallet"] = wallet

    def finish(status, message):
        spec["finished"] = (status, message)

    _blocked_stop(database, spec, StepBlocked("close_account"), finish)
    _blocked_stop(database, spec, StepBlocked("upsell"), finish)
    rows = list(database.activity(business_id))
    assert rows[-2]["action"] == "step_blocked"
    assert rows[-2]["target"] == "close_account|kioski.example"
    assert "Close account" not in rows[-2]["target"]
    assert rows[-1]["target"] == "upsell|kioski.example"
    assert "Lahjapakkaus" not in rows[-1]["target"]
    assert spec["finished"] == ("needs_review", YOUR_TURN["upsell"])
