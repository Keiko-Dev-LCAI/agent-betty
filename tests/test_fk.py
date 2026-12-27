"""Every control is on the outline, and a huge page is cut before the gate reads it."""

import time
from pathlib import Path

from betty_browser.drivers import HtmlSession
from guards import pay_stop
from outlinecap import BUTTONS, CELLS
from paygate import sole_confirm_ref
from tests.bzutil import call_js

ROOT = Path(__file__).resolve().parents[1]


def _outline(html: str) -> dict:
    session = HtmlSession("pay.example")
    session.url = "https://pay.example/review"
    session.html = html
    return session.outline()


def test_a_select_that_shows_another_account_stops():
    outline = _outline(
        "<h1>Review</h1>"
        "<form method=\"post\">"
        "<p>Invoice FR-9</p><p>Northpier Salt Co</p><p>Amount due $12.00</p>"
        "<label>Pay from <select name=\"fund\">"
        "<option>Card ****1884</option>"
        "<option selected>Savings ****0912</option>"
        "</select></label>"
        "<input type=\"checkbox\" name=\"paper\" checked>"
        "<button type=\"submit\">Pay now</button>"
        "</form>"
    )
    fields = {row["name"]: row for row in outline["fields"]}
    assert fields["fund"]["type"] == "select"
    assert fields["fund"]["value"] == "Savings ****0912"
    assert fields["fund"]["options"] == ["Card ****1884", "Savings ****0912"]
    assert fields["paper"]["type"] == "checkbox"
    assert fields["paper"]["checked"] is True
    assert pay_stop(outline, {
        "payment_method": "Visa ending 1884",
        "amount_cents": 1200,
        "payee": "Northpier Salt Co",
    }) == "different_account"


def test_a_textarea_is_listed():
    outline = _outline(
        "<form><label>Memo <textarea name=\"memo\">memo: rush</textarea></label>"
        "<button type=\"submit\">Pay now</button></form>"
    )
    memo = [row for row in outline["fields"] if row["type"] == "textarea"]
    assert len(memo) == 1
    assert memo[0]["value"] == "memo: rush"
    assert memo[0]["name"] == "memo"


def test_a_huge_page_is_trimmed_and_the_gate_is_fast():
    links = "".join(f'<a href="/r/{i}">Row {i}</a>' for i in range(25000))
    cells = "".join(f"<td>{i}</td>" for i in range(25000))
    outline = _outline(
        f"<h1>Statement</h1><table><tr>{cells}</tr></table><p>Northpier Salt Co</p>"
        f"{links}<button type=\"submit\">Pay now</button>"
    )
    assert outline.get("trimmed") is True
    assert len(outline["buttons"]) <= BUTTONS
    assert len(outline["buttons"]) < 25000
    assert len(outline["cells"]) <= CELLS
    assert len(outline["cells"]) < 25000
    started = time.perf_counter()
    sole_confirm_ref(outline, {"intent": "pay", "payee": "Northpier Salt Co", "amount_cents": 1200})
    assert time.perf_counter() - started < 1


def test_the_addon_picks_a_select_option():
    done = call_js(ROOT / "extension", """
import { actInPage } from "./page.js";
const savings = { value: "savings", text: "Savings ****0912" };
const card = { value: "card", text: "Card ****1884" };
const select = {
  tagName: "SELECT",
  attrs: { "data-ab-ref": "fund-1" },
  value: "",
  options: [card, savings],
  changed: false,
  getAttribute(name) { return this.attrs[name] || null; },
  setAttribute(name, value) { this.attrs[name] = value; },
  dispatchEvent() { this.changed = true; },
};
globalThis.document = {
  querySelectorAll(sel) {
    return sel === "[data-ab-ref]" ? [select] : [];
  },
};
const picked = actInPage("select", "fund-1", "Savings ****0912", "");
if (!picked.ok || select.value !== "savings" || !select.changed) {
  process.stderr.write(JSON.stringify({ picked, value: select.value, changed: select.changed }));
  process.exit(2);
}
const missed = actInPage("select", "fund-1", "Wire", "");
if (missed.ok) process.exit(3);
process.stdout.write("ok");
""")
    assert done.returncode == 0, done.stderr or done.stdout
