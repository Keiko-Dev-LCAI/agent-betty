"""The page reader and the shared reader name the same dollar amount."""

import json
import subprocess
from pathlib import Path

from agents_parse import _labeled_amounts, _line_items, _read_total

ROOT = Path(__file__).resolve().parents[1]
BILLS = [
    "Total $48.20",
    "Total $1,240.50",
    "Total EUR 500.00",
    "Total CA$75.00",
    "Subtotal 100.00\nTax 8.10\nTotal 108.10",
    "Subtotal 100.00\nTax 8.10\nTotal 100.00",
    "Subtotal 100.00\nTax 8.10\nTotal 200.00",
    "Amount $48",
    "USD 15.00\nEUR 12,00",
    "Amount 12,00",
    "$18.40",
    "Total $10.00\nTotal $12.00",
    "SUBTOTAL 100.00\nTAX 8.10\nTOTAL 108.10",
    "Amount $33.00",
    "",
    "Consulting 40.00\nTotal $40.00",
    "Total 500.00\nPlease pay 500.00 EUR by June 3",
    "All amounts in EUR\nConsulting 500.00\nTotal 500.00",
    "A$80.00",
    "Total GBP 12.50",
    "Amount due $12.50",
    "Balance due 9.99",
    "Subtotal 50.00\nShipping 5.00\nTotal 55.00",
    "Subtotal 80.00\nDiscount 5.00\nTotal 75.00",
    "Nails 10.00\nTotal $10.00",
    "Total $2.00",
    "Please pay $18.40",
    "Total $18.40\nTax $1.00",
    "Invoice HS-1\nDate 2026-03-02\nAmount $21.00",
    "Paper 4.00\nInk 2.50\nTotal $6.50",
]


def shared_cents(text):
    total = _read_total(text)
    amount = total.get("amount") or {}
    if not total.get("ok") or total.get("ask") or total.get("mixed") or amount.get("unit") != "usd":
        return None
    cents = amount.get("cents")
    if not isinstance(cents, int):
        return None
    labels = _labeled_amounts(text)
    items = [item["amount_cents"] for item in _line_items(text)]
    tax = labels.get("tax", 0)
    shipping = labels.get("shipping", 0)
    discount = labels.get("discount", 0)
    subtotal = labels.get("subtotal")
    if subtotal is not None:
        expected = subtotal + tax + shipping - discount
    elif items:
        expected = sum(items) + tax + shipping - discount
    else:
        expected = cents
    if expected != cents:
        return None
    if subtotal is not None and items and sum(items) != subtotal:
        return None
    return cents


def test_thirty_bills_use_one_amount(tmp_path):
    assert len(BILLS) == 30
    blob = tmp_path / "bills.json"
    blob.write_text(json.dumps(BILLS), encoding="utf-8")
    script = tmp_path / "read.mjs"
    script.write_text(
        "import { readFileSync } from 'node:fs';\n"
        "import { pathToFileURL } from 'node:url';\n"
        "const mod = await import(pathToFileURL(process.argv[2]).href);\n"
        "const texts = JSON.parse(readFileSync(process.argv[3], 'utf8'));\n"
        "process.stdout.write(JSON.stringify(texts.map((text) => mod.payableCents(text))));\n",
        encoding="utf-8",
    )
    done = subprocess.run(
        ["node", str(script), str(ROOT / "static" / "js" / "intake.js"), str(blob)],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    page = json.loads(done.stdout)
    assert len(page) == 30
    for text, got in zip(BILLS, page):
        assert got == shared_cents(text), text
