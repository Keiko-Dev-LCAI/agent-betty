"""Final-pay gate on wording the sample biller does not use."""

from fastapi.testclient import TestClient

from betty_browser.drivers import HtmlSession
from hosts import same_site
from markpaid import parse_amount_cents
from guards import blocked
from paygate import decision, pay_recovery_ref, read_confirmation
from payrun import _code_field, _foreign_sign_in, _site_allowed
from sample_biller.site import app as biller_app

SPEC = {
    "amount_cents": 123456,
    "payee": "Lakeside Power Co-op",
    "invoice_number": "LP-2044",
    "vendor_host": "biller.test",
}


def _page(path: str) -> dict:
    client = TestClient(biller_app)
    body = client.get(path)
    assert body.status_code == 200
    session = HtmlSession("biller.test")
    session.html = body.text
    session.url = "https://biller.test" + path
    outline = session.outline()
    outline["host"] = "biller.test"
    return outline


def test_final_words_hold_for_confirm_and_do_not_click():
    labels = [
        "Submit Payment",
        "Pay Now",
        "Make a Payment",
        "Authorize",
        "Place order",
        "Complete",
        "Pay $1,234.56 now",
    ]
    for label in labels:
        outline = {
            "title": "Review",
            "text": ["Invoice LP-2044", "Lakeside Power Co-op", "Total $1,234.56"],
            "buttons": [{"ref": "id:go", "text": label, "type": "button"}],
            "host": "biller.test",
        }
        if label.startswith("Pay $"):
            outline["text"] = ["Invoice LP-2044", "Lakeside Power Co-op"]
        gate = decision(outline, SPEC, "id:go", 0)
        assert gate["kind"] == "confirm", label
        assert "confirm" in gate["message"].lower()
    again = decision(
        {
            "title": "Review",
            "host": "biller.test",
            "text": ["Invoice LP-2044", "Lakeside Power Co-op", "Total $1,234.56"],
            "buttons": [{"ref": "id:go", "text": "Submit Payment"}],
        },
        SPEC,
        "id:go",
        1,
    )
    assert again["kind"] == "stop"
    assert "Check the vendor site" in again["message"]


def _approved_page(**over) -> dict:
    outline = {
        "title": "Review",
        "host": "biller.test",
        "text": ["Invoice LP-2044", "Lakeside Power Co-op", "Total $1,234.56"],
        "buttons": [{"ref": "id:go", "text": "Submit Payment"}],
    }
    outline.update(over)
    return outline


def test_after_approval_the_same_page_is_not_clicked_again():
    gate = decision(_approved_page(), SPEC, "id:go", 1, 0)
    assert gate["kind"] == "stop"
    assert "Check the vendor site" in gate["message"]
    assert decision(_approved_page(), SPEC, "id:go", 1, 2)["kind"] == "stop"


def test_a_changed_amount_after_approval_does_not_click():
    gate = decision(
        _approved_page(text=["Invoice LP-2044", "Lakeside Power Co-op", "Total $99.99"]),
        SPEC,
        "id:go",
        1,
        0,
    )
    assert gate["kind"] == "stop"
    assert "another amount" in gate["message"]


def test_a_new_card_after_approval_stops():
    gate = decision(
        _approved_page(
            title="Add a payment method",
            fields=[{"type": "text", "name": "card_number", "label": "Card number", "autocomplete": "cc-number"}],
        ),
        SPEC,
        "id:go",
        1,
        0,
    )
    assert gate["kind"] == "stop"
    assert "new card" in gate["message"]


def test_another_host_after_approval_stops():
    gate = decision(_approved_page(host="other.test"), SPEC, "id:go", 1, 0)
    assert gate["kind"] == "stop"
    assert "vendor site" in gate["message"]


def test_a_repeat_on_the_same_page_stops():
    gate = decision(_approved_page(), SPEC, "id:go", 1, 3)
    assert gate["kind"] == "stop"
    assert "Check the vendor site" in gate["message"]


def test_a_real_submit_input_holds():
    session = HtmlSession("biller.test")
    session.html = (
        "<html><title>Review</title><body>"
        "<p>Invoice LP-2044</p><p>Lakeside Power Co-op</p><p>Amount $1,234.56</p>"
        "<form><input type=\"submit\" id=\"go\" value=\"Continue\"></form>"
        "</body></html>"
    )
    session.url = "https://biller.test/review"
    outline = session.outline()
    button = next(row for row in outline["buttons"] if row["value"] == "Continue")
    assert button["type"] == "submit"
    assert not button["ref"].startswith("id:")
    gate = decision(outline, SPEC, button["ref"])
    assert gate["kind"] == "confirm"


def test_continue_submit_on_a_review_page_holds():
    outline = {
        "title": "Review",
        "text": ["Invoice LP-2044", "Lakeside Power Co-op", "Amount $1,234.56"],
        "buttons": [{"ref": "id:go", "text": "Continue", "type": "submit", "value": "Continue"}],
    }
    assert decision(outline, SPEC, "id:go")["kind"] == "confirm"


def test_a_different_amount_does_not_click():
    outline = {
        "title": "Review",
        "text": ["Invoice LP-2044"],
        "buttons": [{"ref": "id:go", "text": "Pay $99.99 now"}],
    }
    gate = decision(outline, SPEC, "id:go")
    assert gate["kind"] == "stop"
    assert "another amount" in gate["message"]


def test_lakeside_sign_in_is_filled_without_a_model():
    from payrun import Control, _app_page
    from sample_biller.site import SAMPLE_PASSWORD, SAMPLE_USERNAME

    class DB:
        def __init__(self):
            self.row = {"status": "running"}

        def update_run(self, _run_id, **kwargs):
            self.row.update(kwargs)

        def get_run(self, _business_id, _run_id):
            return self.row

    spec = {
        "username": SAMPLE_USERNAME,
        "password": SAMPLE_PASSWORD,
        "vendor_host": "biller.test",
        "business_id": "biz",
        "browser_mode": "server",
    }

    def walk(outline):
        done = []
        control = Control()
        db = DB()
        again = _app_page(
            db, "run-1", spec, control, outline,
            lambda action, ref, text: done.append((action, ref, text)),
        )
        return again, done, db.row

    home = walk(_page("/lakeside/home"))
    assert home[0] is False
    assert home[1] == []
    login = _page("/lakeside")
    email = walk(login)
    user = next(field for field in login["fields"] if field.get("name") == "username")
    assert email[0] is True
    assert ("type", user["ref"], SAMPLE_USERNAME) in email[1]
    assert any(action == "click" for action, _ref, _text in email[1])
    client = TestClient(biller_app)
    posted = client.post("/lakeside/next", data={"username": SAMPLE_USERNAME})
    assert posted.status_code == 200
    session = HtmlSession("biller.test")
    session.html = posted.text
    session.url = "https://biller.test/lakeside/next"
    secret = session.outline()
    secret["host"] = "biller.test"
    password = walk(secret)
    pw = next(field for field in secret["fields"] if field.get("type") == "password")
    sign_in = next(row for row in secret["buttons"] if "sign in" in row["text"].lower())
    assert password[0] is True
    assert ("type", pw["ref"], SAMPLE_PASSWORD) in password[1]
    assert ("click", sign_in["ref"], "") in password[1]
    code = walk(_page("/lakeside/code"))
    assert code[0] is True
    assert code[1] == []
    assert code[2]["status"] == "needs_you"
    bill = walk(_page("/lakeside/bill"))
    assert bill[0] is False
    assert bill[1] == []


def test_lakeside_home_reaches_the_code_then_the_bill():
    client = TestClient(biller_app)
    home = client.get("/lakeside/home")
    assert home.status_code == 200
    assert "Sign in" in home.text
    assert "Submit Payment" not in home.text
    posted = client.post("/lakeside/home", data={"password": "x"}, follow_redirects=False)
    assert posted.status_code == 303
    assert posted.headers["location"].endswith("/lakeside/code")
    wrong = client.post("/lakeside/code", data={"otp": "000000"}, follow_redirects=False)
    assert wrong.status_code == 200
    assert "wrong" in wrong.text.lower()
    from sample_biller.site import SAMPLE_CODE
    good = client.post("/lakeside/code", data={"otp": SAMPLE_CODE}, follow_redirects=False)
    assert good.status_code == 303
    assert good.headers["location"].endswith("/lakeside/bill")
    paid = client.post("/lakeside/pay", data={"zip": "00000"}, follow_redirects=False)
    assert paid.status_code == 303
    assert paid.headers["location"].endswith("/lakeside/receipt")


def test_a_postal_field_can_be_typed_and_a_stray_step_uses_the_one_pay_button():
    """Address autocomplete is a pay detail. A card, a statement, or two pay buttons are not guessed."""
    outline = {
        "title": "Review",
        "text": ["Invoice INV-77", "Amount due $12.00", "Northpier Dairy"],
        "headings": [{"ref": "n:1", "text": "Billing desk"}],
        "fields": [
            {"ref": "id:dest", "label": "Drop spot", "name": "dest", "type": "text", "autocomplete": "shipping postal-code"},
            {"ref": "id:nick", "label": "Nickname", "name": "nick", "type": "text", "autocomplete": ""},
        ],
        "buttons": [{"ref": "id:go", "text": "Submit Payment", "type": "submit"}],
    }
    spec = {"intent": "pay", "invoice_number": "INV-77", "amount_cents": 1200, "payee": "Northpier Dairy"}
    assert blocked("pay", "type", "id:dest", "", outline, spec) == ""
    assert _code_field(outline) is None
    assert blocked("pay", "type", "id:nick", "", outline, spec) == "not_allowed"
    assert blocked("pay", "click", "n:1", "", outline, spec) == "not_allowed"
    assert pay_recovery_ref("click", "n:1", "", outline, spec) == "id:go"
    assert pay_recovery_ref("type", "id:nick", "", outline, spec) == "id:go"
    card = {
        "title": "Review",
        "text": ["Invoice INV-77", "Amount due $12.00", "Northpier Dairy"],
        "fields": [{"ref": "id:pan", "label": "Card number", "name": "pan", "type": "text", "autocomplete": "cc-number"}],
        "buttons": [{"ref": "id:go", "text": "Submit Payment", "type": "submit"}],
    }
    assert blocked("pay", "type", "id:pan", "", card, spec) == "sensitive"
    assert pay_recovery_ref("type", "id:pan", "", card, spec) == ""
    assert pay_recovery_ref("click", "n:9", "Open statements", outline, spec) == ""
    two = dict(outline)
    two["buttons"] = outline["buttons"] + [{"ref": "id:other", "text": "Pay now", "type": "submit"}]
    assert pay_recovery_ref("click", "n:1", "", two, spec) == ""
    wrong = dict(spec)
    wrong["amount_cents"] = 9900
    assert pay_recovery_ref("click", "n:1", "", outline, wrong) == ""
    assert pay_recovery_ref("click", "n:1", "", outline, spec, 1) == ""


def test_lakeside_bill_holds_and_zip_is_not_a_code():
    outline = _page("/lakeside/bill")
    assert _code_field(outline) is None
    send = next(row["ref"] for row in outline["buttons"] if row["text"] == "Submit Payment")
    matched = dict(SPEC)
    matched["payment_method"] = "Checking ****5678"
    gate = decision(outline, matched, send)
    assert gate["kind"] == "confirm"
    receipt = read_confirmation(_page("/lakeside/receipt"))
    assert receipt["conf_number"] == "LP88421"
    assert "1,234.56" in receipt["amount_text"]
    assert parse_amount_cents(receipt["amount_text"]) == 123456
    assert parse_amount_cents("1.234,56") == 123456
    assert parse_amount_cents("$1,234.56") == 123456
    assert receipt["date_text"] == "12/18/2026"


def test_sso_host_stops_before_a_click():
    outline = _page("/lakeside/sso")
    outline["host"] = "login.other.test"
    message = _foreign_sign_in(outline, {"vendor_host": "lakeside.example"})
    assert "login.other.test" in message
    assert "sign-in hosts" in message
    assert _foreign_sign_in(outline, {
        "vendor_host": "lakeside.example",
        "sign_in_hosts": ["login.other.test"],
    }) == ""
    assert same_site("www.lakeside.example", "pay.lakeside.example")


def test_http_vendor_sites_are_refused_except_a_local_sample():
    assert _site_allowed("https://pay.example/bill", "pay.example", {}) is True
    assert _site_allowed("http://pay.example/bill", "pay.example", {"sample_host": "app"}) is False
    assert _site_allowed("http://127.0.0.1:9/bill", "127.0.0.1", {"sample_host": "127.0.0.1"}) is True
