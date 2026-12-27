"""O3-C. Pay stops, the confirm box, and form fill read the page model.

The eight O3-B pages are read as models. The other pages use new copy.
"""

from betty_browser.page_model import model_from_html
from guards import pay_detail, pay_stop
from page_present import present
from paygate import pay_gate
from practice_ai import SENSITIVE_STOP, plan_form
from tests.test_page_model import AGAIN, DUES, FEE, FRAME, IMAGE, SETS, SPANISH, TWINS

HOST = "desk.lark.example"


def _model(html: str, host: str = HOST) -> dict:
    page = model_from_html(html).as_dict()
    page["host"] = host
    return page


def _ref(page: dict, name: str) -> str:
    shown = present(page)
    for button in shown.get("buttons") or []:
        if button.get("text") == name and button.get("type") != "":
            return str(button.get("ref") or "")
    return ""


def test_eight_model_pages_keep_their_regions_and_fees():
    fee = _model(FEE)
    fee_ref = _ref(fee, "Settle")
    fee_spec = {"amount_cents": 1840, "payee": "Marrow Lane Co", "payment_method": "Visa ending 1884"}
    fee_gate = pay_gate(fee, fee_spec, fee_ref)
    assert fee_gate["kind"] == "stop"
    assert fee_gate["rule"] == "upsell"
    assert "Wharf fee" in fee_gate["message"]
    assert "$2.15" in fee_gate["message"]

    image = _model(IMAGE)
    assert pay_stop(image, fee_spec, final=True, ref=_ref(image, "Send the payment")) == ""

    filled = plan_form(_model(SETS), {"purpose": "File the berth slip", "profile": {"name": "Lark Spool Works"}})
    assert filled["action"] == "fill"
    assert filled["why"] != SENSITIVE_STOP

    spanish = _model(SPANISH)
    spanish_spec = {"amount_cents": 2750, "payee": "Cuenta", "payment_method": "Visa ending 1884"}
    spanish_gate = pay_gate(spanish, spanish_spec, _ref(spanish, "Confirmar pago"))
    assert spanish_gate["kind"] == "confirm"
    assert spanish_gate["page_amount_cents"] == 2750
    assert spanish_gate["page_payee"] == "Cuenta"

    dues = _model(DUES)
    dues_gate = pay_gate(dues, {"amount_cents": 625, "payee": "Marrow Lane Co"}, _ref(dues, "Settle up"))
    assert dues_gate["kind"] == "stop"
    assert "Pilot fee" in dues_gate["message"]
    assert "$1.10" in dues_gate["message"]

    framed = _model(FRAME)
    shown = present(framed)
    assert shown["frames"][0]["host"] == "pay.cedar-wharf.test"
    box = next(row for row in shown["fields"] if row["label"] == "PAN")
    assert box["region"] == "pay.cedar-wharf.test"
    assert pay_stop(framed, fee_spec) == ""

    twins = _model(TWINS)
    assert pay_stop(twins, fee_spec, final=True, ref=_ref(twins, "Go on")) == ""
    again = _model(AGAIN)
    assert _ref(again, "Post the dues")
    assert pay_stop(again, fee_spec) == ""


ACCOUNT = """<!doctype html><html><body><main>
<h1>Lark Spool Works</h1>
<ul>
<li><a href="/reed">Reed bin $11.05</a></li>
<li><a href="/coil">Coil rack $7.70</a></li>
</ul>
<table><tr><th scope="row">Sum to settle</th><td>$48.20</td></tr></table>
<button type="submit">Pay now</button>
</main></body></html>"""

REVIEW = """<!doctype html><html><body><main>
<h1>Lark Spool Works</h1>
<dl><dt>One figure</dt><dd>$48.20</dd></dl>
<button type="submit">Pay now</button>
</main></body></html>"""

LEVY = """<!doctype html><html><body><main>
<h1>Lark Spool Works</h1>
<table>
<tr><th scope="row">Berth hire</th><td>$51.00</td></tr>
<tr><th scope="row">Night levy</th><td>$6.40</td></tr>
</table>
<button type="submit">Pay now</button>
</main></body></html>"""

REMEMBER = """<!doctype html><html><body>
<nav><label>Keep this desk remembered <input type="checkbox" name="remember-desk" checked></label></nav>
<main>
<h1>Lark Spool Works</h1>
<dl><dt>Sum to settle</dt><dd>$48.20</dd></dl>
<button type="submit">Pay now</button>
</main></body></html>"""

STORM = """<!doctype html><html><body><main>
<h1>Lark Spool Works</h1>
<form id="settle">
<dl><dt>Sum to settle</dt><dd>$48.20</dd></dl>
<label>Storm cover +$2.30 <input type="checkbox" name="storm-cover" checked></label>
<button type="submit">Pay now</button>
</form>
</main></body></html>"""

KEYPAD = """<!doctype html><html><body><main>
<h1>Lark Spool Works</h1>
<form id="settle">
<dl><dt>Sum to settle</dt><dd>$48.20</dd></dl>
<label>Desk token <input name="desk-token" inputmode="numeric" autocomplete="one-time-code"></label>
<button type="submit">Pay now</button>
</form>
</main></body></html>"""

PROVIDER = """<!doctype html><html><body><main>
<h1>Lark Spool Works</h1>
<dl><dt>Sum to settle</dt><dd>$48.20</dd></dl>
<iframe title="pay.lark-spool.test" srcdoc="<form id=&quot;pan&quot;><label>PAN <input name=&quot;pan&quot;></label></form>"></iframe>
<button type="submit">Pay now</button>
</main></body></html>"""

INSURANCE = """<!doctype html><html><body><main>
<form id="join">
<label>Social insurance number <input name="person"></label>
<label>Berth note <input name="berth-note"></label>
<button type="submit">File it</button>
</form>
</main></body></html>"""


def test_other_bills_then_one_review_amount_ask_once():
    spec = {"amount_cents": 4820, "payee": "Lark Spool Works", "payment_method": "Visa ending 1884"}
    account = _model(ACCOUNT)
    ref = _ref(account, "Pay now")
    assert pay_stop(account, spec, final=False) == ""
    gate = pay_gate(account, spec, ref)
    assert gate["kind"] == "confirm"
    assert gate["page_amount_cents"] == 4820
    assert 1105 not in (gate.get("page_amounts") or [])
    assert 770 not in (gate.get("page_amounts") or [])
    review = pay_gate(_model(REVIEW), spec, _ref(_model(REVIEW), "Pay now"))
    assert review["kind"] == "confirm"
    assert review["page_amount_cents"] == 4820
    assert review["page_payee"] == "Lark Spool Works"


def test_a_levy_inside_the_summary_names_the_label():
    page = _model(LEVY)
    gate = pay_gate(page, {"amount_cents": 5100, "payee": "Marrow Lane Co"}, _ref(page, "Pay now"))
    assert gate["kind"] == "stop"
    assert gate["rule"] == "upsell"
    assert "Night levy" in gate["message"]
    assert "$6.40" in gate["message"]


def test_a_remembered_desk_box_off_the_pay_step_does_not_stop():
    page = _model(REMEMBER)
    spec = {"amount_cents": 4820, "payee": "Lark Spool Works", "payment_method": "Visa ending 1884"}
    ref = _ref(page, "Pay now")
    assert pay_stop(page, spec, final=True, ref=ref) == ""
    gate = pay_gate(page, spec, ref)
    assert gate["kind"] == "confirm"
    assert "ticked" not in gate.get("message", "")


def test_a_pre_ticked_cover_on_the_pay_step_names_the_box():
    page = _model(STORM)
    spec = {"amount_cents": 4820, "payee": "Lark Spool Works", "payment_method": "Visa ending 1884"}
    detail = pay_detail(page, spec, final=True, ref=_ref(page, "Pay now"))
    assert detail["rule"] == "upsell"
    assert detail["message"].startswith("a box is ticked:")
    assert "Storm cover" in detail["message"]


def test_a_desk_token_keypad_is_not_a_new_card():
    page = _model(KEYPAD)
    spec = {"amount_cents": 4820, "payee": "Lark Spool Works", "payment_method": "Visa ending 1884"}
    gate = pay_gate(page, spec, _ref(page, "Pay now"))
    assert gate["kind"] == "confirm"
    assert "new card" not in gate.get("message", "")
    assert gate.get("rule") != "new_payment_method"


def test_a_provider_frame_on_the_pay_step_stops():
    page = _model(PROVIDER)
    gate = pay_gate(page, {"amount_cents": 4820, "payee": "Lark Spool Works"}, _ref(page, "Pay now"))
    assert gate["kind"] == "stop"
    assert gate["message"] == "the page asks for a new card"


def test_a_social_insurance_field_stops_the_fill():
    plan = plan_form(_model(INSURANCE), {"purpose": "Join the spool list", "profile": {"name": "Lark Spool Works"}})
    assert plan["action"] == "stop"
    assert plan["why"] == SENSITIVE_STOP
    assert plan["fields"] == []
    assert plan["needs"] == []
