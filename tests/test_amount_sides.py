"""One list of amounts. The page, the server, the pay gate, and the extension agree."""

import json
import tempfile
from pathlib import Path

from agents_parse import _amounts_in, _read_total
from markpaid import parse_amount_cents
from paygate import cents_in
from tests.bzutil import call_js, js_dir

ROOT = Path(__file__).resolve().parents[1]

# The same texts and results. None means the text is not an amount.
AMOUNTS = [
    ("$1,000", 100000),
    ("1,234", 123400),
    ("12,500", 1250000),
    ("1.234", None),
    ("1,234,567", 123456700),
    ("1,23,456", None),
    (",50", None),
    ("12.", None),
    ("1 234,50", 123450),
    ("(45.00)", -4500),
    ("45.00-", None),
    ("USD 12", 1200),
    ("-45.0000", -4500),
    ("12.5000", 1250),
    ("12.5001", None),
    ("1.234,50", 123450),
    ("12,50", 1250),
    ("12.5", 1250),
    ("1,234.50", 123450),
    ("$12.00", 1200),
]

# A paper reads a comma and three digits as thousands, and still refuses a dot and three.
PAPER = {"$1,000", "1,234", "12,500", "1,234,567", "1.234", "1,23,456"}


def _paper_cents(text: str):
    dollars = [item.get("cents") for item in _amounts_in(text) if item.get("unit") == "usd"]
    if len(dollars) != 1:
        return None
    return dollars[0]


def test_one_list_on_the_server_and_the_pay_gate():
    for text, cents in AMOUNTS:
        assert parse_amount_cents(text) == cents, text
        assert cents_in(text) == ([] if cents is None else [cents]), text


def test_one_list_on_the_page_the_extension_and_the_bank_file():
    folder = js_dir(Path(tempfile.mkdtemp(prefix="ab-amt-")))
    guard = (ROOT / "extension" / "guard.js").resolve().as_uri()
    script = """
import { parseCents as pageCents } from "./format.js";
import { parseCents as bankCents } from "./reconcile-match.js";
import { parseCents as guardCents } from %s;
const rows = %s;
const out = [];
for (const [text, cents] of rows) {
  const page = pageCents(text);
  const bank = bankCents(text);
  const ext = guardCents(text);
  if (page !== cents || bank !== cents || ext !== cents) {
    out.push({ text, cents, page, bank, ext });
  }
}
process.stdout.write(JSON.stringify(out));
""" % (json.dumps(guard), json.dumps(AMOUNTS))
    done = call_js(folder, script)
    assert done.returncode == 0, done.stderr or done.stdout
    bad = json.loads(done.stdout or "null")
    assert bad == [], bad


def test_a_paper_reads_a_comma_and_three_digits_as_thousands():
    for text, cents in AMOUNTS:
        if text not in PAPER:
            continue
        assert _paper_cents(text) == cents, text
    total = _read_total("Total $1,000")
    assert total["ok"] is True
    assert total["amount"]["cents"] == 100000
