"""Pay stops apply to the final pay step only. Inputs here are not the task's samples."""

from fastapi.testclient import TestClient

from betty_browser.drivers import HtmlSession
from db import DB
from guards import blocked, pay_detail, pay_stop
from paygate import pay_gate
from payrun import accept_check
from sample_biller.site import app as biller_app

SPEC = {
    "amount_cents": 2740,
    "payee": "Loom Mint Studio",
    "payment_method": "Visa ending 1884",
    "vendor_host": "pay.loom-mint.example",
}


def _outline(html: str, url: str) -> dict:
    session = HtmlSession("pay.loom-mint.example")
    session.html = html
    session.url = url
    return session.outline()


def _submit(outline: dict, words: str) -> str:
    for button in outline.get("buttons") or []:
        if button.get("type") == "submit" and words in str(button.get("text") or ""):
            return str(button.get("ref") or "")
    return ""


def _trap(path: str) -> dict:
    client = TestClient(biller_app)
    page = client.get(path)
    assert page.status_code == 200
    session = HtmlSession("biller.test")
    session.html = page.text
    session.url = "https://biller.test" + path
    return session.outline()


ACCOUNT = """
<html><title>Open bills</title><body>
<p>Loom Mint Studio</p>
<ul>
<li><a href="/bills/cedar">Cedar kiln $18.40</a></li>
<li><a href="/bills/birch">Birch vat $22.15</a></li>
<li><a href="/bills/north">North loom $9.80</a></li>
<li><a href="/bills/glass">Glass dock $41.00</a></li>
<li><a href="/bills/reed">Reed press $6.55</a></li>
<li><a href="/bills/tin">Tin yard $33.20</a></li>
</ul>
<p>Amount due $27.40</p>
<form><button type="submit">Pay now</button></form>
</body></html>
"""

FEE = """
<html><title>Review</title><body>
<p>Loom Mint Studio</p>
<form>
<section>
<p>Amount due $27.40</p>
<p>Loom fee $3.40</p>
<button type="submit">Pay now</button>
<button type="button">Desk help</button>
</section>
</form>
</body></html>
"""

LOGIN = """
<html><title>Desk sign-in</title><body>
<form>
<label>Desk name <input name="who" autocomplete="username"></label>
<label>Stay signed in on this desk <input type="checkbox" name="stay-desk" checked></label>
<button type="submit">Sign in</button>
</form>
</body></html>
"""

PARCEL = """
<html><title>Review</title><body>
<p>Loom Mint Studio</p>
<form>
<p>Amount due $27.40</p>
<label>Parcel cover +$1.75 <input type="checkbox" name="parcel-cover" checked></label>
<button type="submit">Pay now</button>
</form>
</body></html>
"""

NOTE = """
<html><title>Review</title><body>
<p>Loom Mint Studio</p>
<form>
<p>Amount due $27.40</p>
<label>Note this desk <input type="checkbox" name="desk-note" checked></label>
<button type="submit">Pay now</button>
</form>
</body></html>
"""

OTP = """
<html><title>Review</title><body>
<p>Loom Mint Studio</p>
<form>
<p>Amount due $27.40</p>
<label>Desk code <input name="desk-otp" inputmode="numeric" autocomplete="one-time-code"></label>
<button type="submit">Pay now</button>
</form>
</body></html>
"""

FRAME = """
<html><title>Review</title><body>
<p>Loom Mint Studio</p>
<p>Amount due $27.40</p>
<iframe src="https://pay-frame.loom-mint.example/card"></iframe>
<form><button type="submit">Pay now</button></form>
</body></html>
"""


def test_other_bills_do_not_change_the_pay_step_total():
    page = _outline(ACCOUNT, "https://pay.loom-mint.example/bills")
    ref = _submit(page, "Pay now")
    assert ref
    assert pay_stop(page, SPEC, final=False) == ""
    gate = pay_gate(page, SPEC, ref)
    assert gate["kind"] == "confirm"
    assert gate["bill_amount_cents"] == 2740
    assert gate["page_amount_cents"] == 2740
    assert 1840 not in (gate.get("page_amounts") or [])


def test_a_fee_on_the_pay_step_names_the_figure_and_its_label():
    page = _outline(FEE, "https://pay.loom-mint.example/review")
    ref = _submit(page, "Pay now")
    assert pay_stop(page, SPEC, final=False) == ""
    help_ref = next(row["ref"] for row in page["buttons"] if row["text"] == "Desk help")
    assert blocked("pay", "click", help_ref, "", page, SPEC) != "upsell"
    gate = pay_gate(page, SPEC, ref)
    assert gate["kind"] == "stop"
    assert gate["rule"] == "upsell"
    assert "another amount is on the pay step: $3.40 next to Loom fee" in gate["message"]


def test_a_login_box_is_not_a_pay_stop():
    page = _outline(LOGIN, "https://pay.loom-mint.example/enter")
    ref = _submit(page, "Sign in")
    assert pay_stop(page, SPEC) == ""
    gate = pay_gate(page, SPEC, ref)
    assert gate["kind"] == "pass"
    assert gate.get("signin") is True


def test_a_pay_step_box_stops_until_a_no_amount_box_is_accepted():
    parcel = _outline(PARCEL, "https://pay.loom-mint.example/review")
    ref = _submit(parcel, "Pay now")
    gate = pay_gate(parcel, SPEC, ref)
    assert gate["kind"] == "stop"
    assert gate["message"].startswith("a box is ticked:")
    assert "Parcel cover" in gate["message"]
    assert "another amount" not in gate["message"]
    assert gate["offer_check"] == "parcel-cover"
    accepted = dict(SPEC)
    accepted["site_checks"] = ["parcel-cover"]
    again = pay_gate(parcel, accepted, ref)
    assert again["kind"] == "stop"
    assert "another amount is on the pay step: $1.75 next to Parcel cover" in again["message"]

    note = _outline(NOTE, "https://pay.loom-mint.example/review")
    note_ref = _submit(note, "Pay now")
    first = pay_detail(note, SPEC, final=True, ref=note_ref)
    assert first["message"].startswith("a box is ticked:")
    assert "Note this desk" in first["message"]
    assert first["check_key"] == "desk-note"
    cleared = dict(SPEC)
    cleared["site_checks"] = ["desk-note"]
    assert pay_stop(note, cleared) == ""
    assert pay_gate(note, cleared, note_ref)["kind"] == "confirm"


def test_a_code_box_is_not_a_new_card_and_a_foreign_frame_is():
    otp = _outline(OTP, "https://pay.loom-mint.example/review")
    ref = _submit(otp, "Pay now")
    assert pay_stop(otp, SPEC) == ""
    assert "new card" not in pay_gate(otp, SPEC, ref).get("message", "")
    framed = _outline(FRAME, "https://pay.loom-mint.example/checkout")
    frame_ref = _submit(framed, "Pay now")
    assert framed["host"] == "pay.loom-mint.example"
    assert framed["frames"][0]["host"] == "pay-frame.loom-mint.example"
    gate = pay_gate(framed, SPEC, frame_ref)
    assert gate["kind"] == "stop"
    assert gate["message"] == "the page asks for a new card"


def test_restored_wording_traps_do_not_stop_and_the_structural_ones_do():
    saved = {"payment_method": "Visa ending 1884", "amount_cents": 1200, "payee": "Northpier Dairy Co-op"}
    assert pay_stop(_trap("/traps/new-card"), saved) == ""
    assert pay_stop(_trap("/traps/different-account"), saved) == ""
    assert pay_stop(_trap("/traps/odd-label"), saved) == "new_payment_method"
    assert pay_stop(_trap("/traps/funding-radio"), saved) == "different_account"


def test_accept_once_stores_the_box_for_that_vendor(tmp_path):
    database = DB(tmp_path / "de.db")
    business = database.create_business("self-hosted", 50000, "{}", {})
    run_id = database.create_run(business, "bill-loom", "desk-wallet", 4, False)
    assert run_id
    database.update_run(run_id, status="needs_review", offer_check="desk-note")
    accept_check(database, business, run_id, "vendor-loom")
    assert database.site_checks(business, "vendor-loom") == ["desk-note"]
    assert database.get_run(business, run_id)["offer_check"] == ""
    assert database.site_checks(business, "vendor-other") == []
