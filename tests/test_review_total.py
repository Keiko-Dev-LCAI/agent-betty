"""A labelled total beside the pay button is the bill amount when the step has no other."""

from betty_browser.page_model import model_from_html
from page_present import present
from paygate import pay_gate

HOST = "pay.northpier.example"
MISMATCH = "The amount on the review page does not match the bill."
SPEC = {"amount_cents": 1200, "payee": "Northpier Dairy"}

ASIDE = """<!doctype html><html><body><main>
<h1>Northpier Dairy</h1>
<aside><dl><dt>Total</dt><dd>$12.00</dd></dl></aside>
<button type="submit">Pay now</button>
</main></body></html>"""

SECTION = """<!doctype html><html><body><main>
<h1>Northpier Dairy</h1>
<section aria-label="summary"><dl><dt>Total</dt><dd>$12.00</dd></dl></section>
<button type="submit">Pay now</button>
</main></body></html>"""

NESTED = """<!doctype html><html><body><main>
<h1>Northpier Dairy</h1>
<section aria-label="order">
<section aria-label="summary"><dl><dt>Total</dt><dd>$12.00</dd></dl></section>
<section aria-label="pay"><button type="submit">Pay now</button></section>
</section>
</main></body></html>"""

WRONG = """<!doctype html><html><body><main>
<h1>Northpier Dairy</h1>
<aside><dl><dt>Total</dt><dd>$15.00</dd></dl></aside>
<button type="submit">Pay now</button>
</main></body></html>"""

TWICE = """<!doctype html><html><body><main>
<h1>Northpier Dairy</h1>
<aside><dl><dt>Total</dt><dd>$12.00</dd></dl></aside>
<section aria-label="summary"><dl><dt>Amount</dt><dd>$12.00</dd></dl></section>
<button type="submit">Pay now</button>
</main></body></html>"""


def _page(html: str) -> dict:
    page = model_from_html(html).as_dict()
    page["host"] = HOST
    return page


def _parts(page: dict) -> tuple[str, str]:
    shown = present(page)
    line = next(row for row in shown["lines"] if "Total" in row["text"] or "Amount" in row["text"])
    button = next(row for row in shown["buttons"] if row["text"] == "Pay now")
    return str(line["region"]), str(button["ref"])


def _gate(html: str) -> dict:
    page = _page(html)
    _region, ref = _parts(page)
    return pay_gate(page, SPEC, ref)


def test_one_labelled_total_beside_the_button_confirms():
    for html in (ASIDE, SECTION, NESTED):
        page = _page(html)
        shown = present(page)
        line = next(row for row in shown["lines"] if "$12.00" in row["text"])
        button = next(row for row in shown["buttons"] if row["text"] == "Pay now")
        assert line["region"] != button["region"]
        gate = pay_gate(page, SPEC, button["ref"])
        assert gate["kind"] == "confirm"
        assert gate["page_amount_cents"] == 1200
        assert gate["page_payee"] == "Northpier Dairy"


def test_a_wrong_total_or_a_second_total_stops():
    wrong = _gate(WRONG)
    assert wrong["kind"] == "stop"
    assert wrong["message"] == MISMATCH
    twice = _gate(TWICE)
    assert twice["kind"] == "stop"
    assert twice["message"] == MISMATCH
