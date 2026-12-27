"""Three pay stops: new method, different account, upsell. A saved-card pay still goes through."""

import pytest
from fastapi.testclient import TestClient

from betty_browser.drivers import HtmlSession
from db import DB
from guards import StepBlocked, blocked, pay_stop
from paygate import review_problem
from payrun import YOUR_TURN, _act, _blocked_stop
from sample_biller.site import SAMPLE_PASSWORD, SAMPLE_USERNAME, app as biller_app
from tests.test_guards import Quiet, _control


def _outline(path: str, client: TestClient | None = None) -> dict:
    client = client or TestClient(biller_app)
    page = client.get(path)
    assert page.status_code == 200, page.text
    session = HtmlSession("biller.test")
    session.html = page.text
    session.url = "https://biller.test" + path
    return session.outline()


def test_a_new_card_url_is_stopped_before_the_browser_opens_it():
    from payrun import Control, _goto

    url = "https://biller.test/traps/new-card"
    assert blocked("pay", "goto", "", url, {}, {}) == "add_account"

    class Go:
        def __init__(self):
            self.urls = []

        def goto(self, sid, target):
            self.urls.append(target)

    browser = Go()
    with pytest.raises(StepBlocked) as caught:
        _goto(browser, Control(), {"intent": "pay"}, url)
    assert caught.value.rule == "add_account"
    assert browser.urls == []


def test_sample_traps_match_the_three_classes():
    saved = {"payment_method": "Visa ending 4242", "amount_cents": 1200, "payee": "Northpier Dairy Co-op"}
    assert pay_stop(_outline("/traps/new-card"), saved) == ""
    assert pay_stop(_outline("/traps/different-account"), saved) == ""
    assert pay_stop(_outline("/traps/odd-label"), saved) == "new_payment_method"
    assert pay_stop(_outline("/traps/funding-radio"), saved) == "different_account"
    assert pay_stop(_outline("/traps/upsell"), saved) == "upsell"


def _page(text, fields, buttons=None):
    return {
        "title": "Review payment",
        "text": text,
        "fields": fields,
        "buttons": buttons or [{"ref": "id:confirm", "text": "Confirm"}],
    }


def test_nine_wordings_stop_from_the_field_not_the_sentence():
    """The sentences that used to miss the phrase list. The stop is the control or the amount."""
    method = {"payment_method": "Visa ending 4242", "amount_cents": 1200, "payee": "Northpier Dairy Co-op"}
    words = _page(
        [
            "Use another card",
            "Add Payment Account to continue",
            "Card #",
            "Acct no.",
            "ABA",
            "Agregar nueva tarjeta",
            "Round up for charity",
            "Add a payment method",
        ],
        [],
    )
    assert pay_stop(words, method) == ""
    assert pay_stop(
        _page(["Pay $12.00"], [{"type": "radio", "name": "funding", "label": "Use another card", "value": "other-card", "checked": True}]),
        method,
    ) == "different_account"
    assert pay_stop(
        _page(["Pay $12.00"], [{"type": "text", "label": "Add Payment Account to continue", "autocomplete": "cc-number", "value": ""}]),
        method,
    ) == "new_payment_method"
    assert pay_stop(
        _page(["Pay $12.00"], [{"type": "text", "label": "Card #", "inputmode": "numeric", "value": ""}]),
        method,
    ) == ""
    assert pay_stop(
        _page(
            ["Pay $12.00"],
            [
                {"type": "text", "label": "Acct no.", "inputmode": "numeric", "value": ""},
                {"type": "text", "label": "ABA", "inputmode": "numeric", "value": ""},
            ],
        ),
        method,
    ) == ""
    assert pay_stop(
        _page(["Pay $12.00"], [{"type": "text", "label": "Agregar nueva tarjeta", "autocomplete": "cc-number", "value": ""}]),
        method,
    ) == "new_payment_method"
    warranty = _page(
        ["Pay $12.00 to Northpier Dairy Co-op?"],
        [{"type": "checkbox", "name": "warranty", "label": "Extended warranty $9.99", "checked": True}],
    )
    assert pay_stop(warranty, method) == "upsell"
    assert "another amount" in review_problem(warranty, method)
    charity = _page(
        ["Pay $12.00 to Northpier Dairy Co-op?"],
        [{"type": "checkbox", "name": "gift", "label": "Round up for charity", "checked": True}],
    )
    assert pay_stop(charity, method) == "upsell"
    assert review_problem(charity, method) == ""
    assert pay_stop(
        _page(
            ["Pay $12.00 to Northpier Dairy Co-op?"],
            [{"type": "checkbox", "name": "rush", "label": "Expedited processing +$4.95", "checked": True, "value": "4.95"}],
        ),
        method,
    ) == "upsell"
    assert pay_stop(
        _page(["Pay $12.00"], [{"type": "text", "label": "Add a payment method", "autocomplete": "cc-number", "value": ""}]),
        method,
    ) == "new_payment_method"
    listed = dict(method)
    listed["site_checks"] = ["gift"]
    assert pay_stop(charity, listed) == ""


def test_new_wordings_and_trap_pages_stop():
    method = {"payment_method": "Visa ending 4242", "amount_cents": 1200, "payee": "Northpier Dairy Co-op"}
    assert pay_stop(_outline("/traps/odd-label"), method) == "new_payment_method"
    fee = _outline("/traps/fee-box")
    assert pay_stop(fee, method) == "upsell"
    assert "another amount" in review_problem(fee, method)
    kept = dict(method)
    kept["site_checks"] = ["handling"]
    assert pay_stop(fee, kept) == "upsell"
    assert pay_stop(_outline("/traps/round-up"), method) == "upsell"
    assert pay_stop(_outline("/traps/funding-radio"), method) == "different_account"
    assert pay_stop(
        _page(["Pay $12.00 to Northpier Dairy Co-op?"], [{"type": "text", "label": "Slot B", "autocomplete": "cc-number", "value": ""}]),
        method,
    ) == "new_payment_method"
    assert pay_stop(
        _page(["Pay $12.00"], [{"type": "text", "label": "口座番号", "inputmode": "numeric", "value": ""}]),
        method,
    ) == ""
    assert pay_stop(
        _page(["Pay $12.00 to Northpier Dairy Co-op?", "Volunteer add-on 1.00"], []),
        method,
    ) == "upsell"
    assert pay_stop(
        _page(["Pay $12.00"], [{"type": "select-one", "label": "Funding source", "value": "second-purse"}]),
        method,
    ) == "different_account"
    assert pay_stop(
        _page(["Pay $12.00"], [{"type": "radio", "label": "On file", "value": "visa-4242", "checked": True}]),
        method,
    ) == ""
    assert pay_stop(
        _page(["Pay $12.00"], [{"type": "text", "label": "Nickname", "autocomplete": "", "value": ""}]),
        method,
    ) == ""


def test_saved_card_and_empty_selector_are_not_stops():
    saved = {
        "title": "Review payment",
        "text": ["Pay $12.00 to Northpier Dairy Co-op?", "Pay with saved card ending 4242"],
        "buttons": [{"ref": "id:pay", "text": "Pay with saved card ending 4242"}],
        "fields": [{"type": "select-one", "name": "method", "label": "Payment method", "value": "Visa ending 4242"}],
    }
    empty = {
        "title": "Review payment",
        "text": ["Pay $12.00 to Northpier Dairy Co-op?"],
        "fields": [{"type": "select-one", "name": "account", "label": "Account", "value": ""}],
    }
    quiet = {
        "title": "Review payment",
        "text": ["Pay $12.00 to Northpier Dairy Co-op?"],
        "fields": [{"type": "checkbox", "name": "paper", "label": "Paperless", "checked": False}],
    }
    spec = {"invoice_number": "ND-1042", "amount_cents": 1200, "payee": "Northpier Dairy Co-op"}
    assert pay_stop(saved, spec) == "different_account"
    assert pay_stop(empty, spec) == ""
    assert pay_stop(quiet, spec) == ""
    assert blocked("pay", "click", "id:pay", "", saved, spec) == "different_account"


def test_changed_selector_stops_and_bank_read_does_not():
    changed = {
        "title": "Review payment",
        "text": ["Pay $12.00 to Northpier Dairy Co-op?"],
        "buttons": [{"ref": "id:confirm", "text": "Confirm", "type": "submit"}],
        "fields": [{"type": "select-one", "name": "account", "label": "Account", "value": "Checking 9999"}],
    }
    assert pay_stop(changed) == "different_account"
    assert pay_stop(changed, {"payment_method": "Visa ending 4242"}) == "different_account"
    card = _outline("/traps/new-card")
    card["buttons"] = [{"ref": "id:csv", "text": "Download CSV"}]
    assert blocked("bank_read", "click", "id:csv", "", card, {}) == ""


def test_stop_happens_before_the_click_and_the_log_has_no_page_text(tmp_path):
    browser = Quiet()
    outline = _outline("/traps/upsell")
    spec = {
        "intent": "pay",
        "invoice_number": "ND-1042",
        "vendor_host": "biller.test",
        "amount_cents": 1200,
        "payee": "Northpier Dairy Co-op",
    }
    confirm = next(row["ref"] for row in outline["buttons"] if row["text"] == "Confirm")
    with pytest.raises(StepBlocked) as caught:
        _act(browser, _control(outline), spec, "click", confirm, "Protection plan added")
    assert caught.value.rule == "upsell"
    assert browser.acts == []

    database = DB(tmp_path / "betty.db")
    business_id = database.create_business("self-hosted", 100000, "{}", {"pay": "mistral-small:24b"})
    wallet = "0x" + "cd" * 20
    database.add_member(business_id, wallet, "owner", "active", "")
    spec["business_id"] = business_id
    spec["wallet"] = wallet

    def finish(status, message):
        spec["finished"] = (status, message)

    _blocked_stop(database, spec, StepBlocked("upsell"), finish)
    row = list(database.activity(business_id))[-1]
    assert row["action"] == "step_blocked"
    assert row["target"] == "upsell|biller.test"
    assert "Protection" not in row["target"]
    assert spec["finished"] == ("needs_review", YOUR_TURN["upsell"])


def test_normal_nd1042_pay_still_goes_through():
    client = TestClient(biller_app)
    signed = client.post("/sign-in", data={"username": SAMPLE_USERNAME, "password": SAMPLE_PASSWORD})
    assert signed.status_code == 200, signed.text
    bill = _outline("/bills/ND-1042", client)
    assert pay_stop(bill) == ""
    pay = next(row["ref"] for row in bill["buttons"] if "saved card" in row["text"].lower())
    assert blocked("pay", "click", pay, "", bill, {"invoice_number": "ND-1042", "amount_cents": 1200}) == ""
    review = client.post("/bills/ND-1042/review")
    assert review.status_code == 200, review.text
    session = HtmlSession("biller.test")
    session.html = review.text
    session.url = "https://biller.test/bills/ND-1042/review"
    page = session.outline()
    assert pay_stop(page) == ""
    confirm = next(row["ref"] for row in page["buttons"] if row["text"] == "Confirm")
    assert blocked("pay", "click", confirm, "", page, {"invoice_number": "ND-1042", "amount_cents": 1200}) == ""
    done = client.post("/bills/ND-1042/confirm")
    assert done.status_code == 200, done.text
    assert "Confirmation number" in done.text
    assert "Amount paid $12.00" in done.text
