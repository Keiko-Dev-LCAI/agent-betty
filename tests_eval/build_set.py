"""Build the Ask eval company and the code-computed expected answers.

Expected sentences come from ask.answer_query on the bill lines. They are not typed.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import ask
import dates
from tests.bzutil import node, strip_query

HERE = Path(__file__).resolve().parent
TODAY = date(2026, 8, 19)
TZ = "America/Denver"
FORMAT = "agentbetty-ask-eval-1"
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")

VENDORS = (
    ("v-bramble", "Bramblekiln Supply", "Grain", "BK"),
    ("v-lumen", "Lumenwick Glassworks", "Glass", "LW"),
    ("v-plover", "Ploverthread Mills", "Thread", "PT"),
    ("v-sable", "Sablemalt Works", "Malt", "SM"),
    ("v-quill", "Quillcork Paper", "Paper", "QC"),
    ("v-drift", "Driftline Cordage", "Cord", "DC"),
    ("v-moss", "Mossbar Clay", "Clay", "MC"),
    ("v-fennel", "Fenneltwine Goods", "Spice", "FT"),
    ("v-copper", "Copperlane Tins", "Tin", "CL"),
    ("v-ash", "Ashmere Boards", "Board", "AB"),
)

TYPOS = {
    "Bramblekiln Supply": "Bramblkiln Suply",
    "Lumenwick Glassworks": "Lummenwick Glass",
    "Ploverthread Mills": "Ploverthred Mills",
    "Sablemalt Works": "Sablemalt Wrks",
    "Quillcork Paper": "Quilcork Paper",
}


def point(**kwargs) -> dict:
    base = {
        "unit": "day",
        "count": 0,
        "weekday": "",
        "nth": 0,
        "day_of_month": 0,
        "month": 0,
        "year": 0,
        "edge": "",
        "plus_days": 0,
        "side": "",
    }
    base.update(kwargs)
    return base


def cents_for(index: int) -> int:
    return 2400 + index * 1375


def bill_line(bill: dict, today: str) -> str:
    """Same fields as static/js/ask.js billLine for a paid or unpaid row."""
    status = str(bill.get("status") or "Unpaid")
    due = str(bill.get("due_date") or "")[:10]
    paid = str(bill.get("paid_date") or "")[:10]
    invoiced = str(bill.get("invoice_date") or "")[:10]
    marked = status.strip().lower().startswith("paid")
    past = bool(due and today and due < today)
    settled = bool(paid and due and paid <= due)
    label = status or "Unpaid"
    if not marked and past and not settled:
        label = "Overdue"
    owed = not marked
    overdue = bool(owed and past and not settled)

    def day(value: str) -> str:
        return value if _DAY.fullmatch(value) else ""

    parts = [
        "bill",
        str(bill.get("id") or ""),
        str(bill.get("invoice_number") or ""),
        str(bill.get("vendor_name") or ""),
        str(bill.get("category") or ""),
        status,
        label,
        "1" if owed else "0",
        "1" if overdue else "0",
        day(due),
        day(invoiced),
        day(paid),
        str(int(bill.get("amount_cents") or 0)),
    ]
    return "\t".join(parts)


def full_data(bills: list[dict], today: str) -> str:
    return "\n".join(bill_line(bill, today) for bill in bills)


def code_answer(data: str, query: dict, when) -> tuple[str, list, int | None]:
    parsed = {"kind": "question", "when": when, "query": query}
    cleaned = ask.clean_query(parsed)
    text, ids = ask.answer_query(parsed, cleaned, data, TODAY, TZ)
    figures = ask.money_figures(text) or []
    cents = figures[-1] if figures else None
    return text, ids, cents


def _blank_query() -> dict:
    return {
        "measure": "",
        "detail": "",
        "group_by": "none",
        "pick": "",
        "vendor": "",
        "category": "",
        "status": "",
    }


def _query(**kwargs) -> dict:
    row = _blank_query()
    row.update(kwargs)
    return row


def make_company() -> dict:
    if TODAY.weekday() != 2:
        raise RuntimeError("eval day moved")
    bills = []
    number = 0
    for index, (vendor_id, name, category, prefix) in enumerate(VENDORS):
        specs = [
            ("julpay", "Paid", "2026-07-12", "2026-07-02", "2026-07-14"),
            ("marpay", "Paid", "2026-03-18", "2026-03-04", "2026-03-19"),
            ("oldpay", "Paid", "2025-04-09", "2025-03-28", "2025-04-11"),
            ("oldpay", "Paid", "2024-11-02", "2024-10-20", "2024-11-06"),
            ("oldpay", "Paid", "2025-09-15", "2025-09-01", "2025-09-16"),
            ("oldpay", "Paid", "2024-06-08", "2024-05-20", "2024-06-09"),
            ("oldpay", "Paid", "2023-12-14", "2023-12-01", "2023-12-15"),
            ("sepdue", "Unpaid", "2026-09-16", "2026-08-11", ""),
            ("late", "Unpaid", "2026-07-03", "2026-06-20", ""),
        ]
        if index < 5:
            specs.append(("weekpay", "Paid", "2026-08-20", "2026-08-10", "2026-08-18"))
        else:
            specs.append(("lastweek", "Paid", "2026-08-14", "2026-08-02", "2026-08-12"))
        for tag, status, due, invoiced, paid in specs:
            bills.append({
                "id": f"b-{prefix.lower()}-{4100 + number}",
                "invoice_number": f"{prefix}-{4100 + number}",
                "vendor_id": vendor_id,
                "vendor_name": name,
                "category": category,
                "status": status,
                "due_date": due,
                "invoice_date": invoiced,
                "paid_date": paid,
                "amount_cents": cents_for(number + 1),
                "tag": tag,
            })
            number += 1
    vendors = [
        {"id": vendor_id, "legal_name": name, "dba": "", "category": category, "phone": "", "email": ""}
        for vendor_id, name, category, _prefix in VENDORS
    ]
    return {
        "today": TODAY.isoformat(),
        "tz": TZ,
        "vendors_meta": [
            {"id": vendor_id, "name": name, "category": category, "prefix": prefix}
            for vendor_id, name, category, prefix in VENDORS
        ],
        "docs": {
            "bills": [{key: value for key, value in bill.items() if key != "tag"} for bill in bills],
            "vendors": vendors,
            "contacts": [],
            "policies": [],
            "events": [],
            "link_events": [],
            "activity": [
                {"action": "bill_paid", "target": bill["id"]}
                for bill in bills
                if bill["status"] == "Paid"
            ],
            "pay_lead_days": 3,
            "office_facts": "row rye-44 | rye sacks | on_hand 18 | on_order 6 | cents 5400",
        },
        "_bills": bills,
    }


def _figure(question: str, kind: str, query: dict, when, data: str) -> dict:
    text, ids, cents = code_answer(data, query, when)
    if text == ask.MISS:
        raise RuntimeError(f"{kind} produced the fallback: {question}")
    if when is not None and dates.resolve(when, TODAY, TZ, "mon") is None:
        raise RuntimeError(f"{kind} when does not resolve: {question}")
    return {
        "id": "",
        "question": question,
        "kind": kind,
        "query": query,
        "when": when,
        "expect": {"bucket": "figure", "text": text, "cents": cents, "due": "", "ids": ids},
    }


def _fallback(question: str, kind: str) -> dict:
    return {
        "id": "",
        "question": question,
        "kind": kind,
        "query": _blank_query(),
        "when": None,
        "expect": {"bucket": "fallback", "text": ask.MISS, "cents": None, "due": "", "ids": []},
    }


def _due(question: str, bill: dict) -> dict:
    return {
        "id": "",
        "question": question,
        "kind": "due",
        "query": _blank_query(),
        "when": None,
        "expect": {
            "bucket": "due",
            "text": "",
            "cents": None,
            "due": bill["due_date"],
            "ids": [bill["id"]],
        },
    }


def _unclear(question: str) -> dict:
    return {
        "id": "",
        "question": question,
        "kind": "calendar",
        "query": _blank_query(),
        "when": None,
        "expect": {"bucket": "unclear", "text": "Which day?", "cents": None, "due": "", "ids": []},
    }


def make_questions(company: dict) -> list[dict]:
    bills = company["_bills"]
    data = full_data(company["docs"]["bills"], company["today"])
    by_invoice = {bill["invoice_number"]: bill for bill in bills}
    open_bills = [bill for bill in bills if bill["tag"] in {"sepdue", "late"}]
    first_open = open_bills[0]
    second_open = open_bills[1]
    third_open = open_bills[3]
    grain = "Bramblekiln Supply"
    glass = "Lumenwick Glassworks"
    month_now = point(unit="month", count=0)
    month_prev = point(unit="month", count=-1)
    year_now = point(unit="year", count=0)
    year_prev = point(unit="year", count=-1)
    week_now = point(unit="week", count=0)
    week_prev = point(unit="week", count=-1)
    march = point(unit="month", month=3, year=2026)
    march_span = {
        "from": point(unit="day", month=3, day_of_month=1, year=2026),
        "to": point(unit="day", month=3, day_of_month=31, year=2026),
    }
    rows = [
        _figure("How much was paid in August 2026?", "period_total", _query(measure="paid", pick="total"), month_now, data),
        _figure("What was the paid total for July 2026?", "period_total", _query(measure="paid", pick="total"), month_prev, data),
        _figure("How much was billed in 2026?", "period_total", _query(measure="billed", pick="total"), year_now, data),
        _figure("How much is still owed, with no date limit?", "period_total", _query(measure="owed", pick="total"), None, data),
        _figure("How much was paid this week?", "period_total", _query(measure="paid", pick="total"), week_now, data),
        _figure("How much was paid last week?", "period_total", _query(measure="paid", pick="total"), week_prev, data),
        _figure("How much was paid in March 2026?", "period_total", _query(measure="paid", pick="total"), march, data),
        _figure("How much was paid from March 1 through March 31, 2026?", "period_total", _query(measure="paid", pick="total"), march_span, data),
        _figure("How much did Bramblekiln Supply get paid in 2026?", "period_total", _query(measure="paid", pick="total", vendor=grain), year_now, data),
        _figure("How much Grain was billed in 2026?", "period_total", _query(measure="billed", pick="total", category="Grain"), year_now, data),
        _figure("How much does the shop still owe Lumenwick Glassworks?", "period_total", _query(measure="owed", pick="total", vendor=glass), None, data),
        _figure("How many bills are overdue?", "overdue", _query(measure="count", pick="total", status="overdue"), None, data),
        _figure("What is the overdue total?", "overdue", _query(measure="owed", pick="total", status="overdue"), None, data),
        _figure("Which overdue bills are from Mossbar Clay?", "overdue", _query(measure="owed", pick="list", vendor="Mossbar Clay", status="overdue"), None, data),
        _figure("Which vendor was paid the most in 2026?", "top_vendor", _query(measure="paid", pick="top", group_by="vendor"), year_now, data),
        _figure("Which vendor was paid the most this week?", "top_vendor", _query(measure="paid", pick="top", group_by="vendor"), week_now, data),
        _figure("Which category was billed the most in 2025?", "top_vendor", _query(measure="billed", pick="top", group_by="category"), year_prev, data),
        _figure("Which vendor do we owe the most?", "top_vendor", _query(measure="owed", pick="top", group_by="vendor"), None, data),
        _due(f"When is invoice {first_open['invoice_number']} due?", first_open),
        _due(f"What day is {second_open['invoice_number']} due?", second_open),
        _due(f"When should {third_open['invoice_number']} be paid by its due date?", third_open),
        _due("When is the September Glass bill from Lumenwick Glassworks due?", next(bill for bill in bills if bill["vendor_name"] == glass and bill["tag"] == "sepdue")),
        _fallback("When is invoice ZX-9091 due?", "missing"),
        _fallback("How much was invoice ZX-8844?", "missing"),
        _fallback("Did we record bill b-no-such-771?", "missing"),
        _fallback("What did we pay Quillcork Paper on invoice QC-9999?", "missing"),
        _fallback("What is the shop water account with the city utility?", "unanswerable"),
        _fallback("Who worked the Sunday bench shift?", "unanswerable"),
        _fallback("What is the wifi password for the loading dock?", "unanswerable"),
        _fallback("How many holiday hours did the night crew work in 2024?", "unanswerable"),
        _figure("¿Cuánto se pagó en agosto de 2026?", "non_english", _query(measure="paid", pick="total"), month_now, data),
        _figure("Combien d'factures sont en retard?", "non_english", _query(measure="count", pick="total", status="overdue"), None, data),
        _figure("Wie viel ist noch offen, ohne Datumsgrenze?", "non_english", _query(measure="owed", pick="total"), None, data),
        _figure("Qual fornecedor recebeu mais em 2026?", "non_english", _query(measure="paid", pick="top", group_by="vendor"), year_now, data),
        _figure("2026年3月付了多少？", "non_english", _query(measure="paid", pick="total"), march, data),
        _due(f"¿Cuándo vence la factura {first_open['invoice_number']}?", first_open),
        _figure("How much did Bramblkiln Suply get paid in 2026?", "typo", _query(measure="paid", pick="total", vendor=grain), year_now, data),
        _figure("How much does the shop owe Lummenwick Glass?", "typo", _query(measure="owed", pick="total", vendor=glass), None, data),
        _figure("Paid total for Ploverthred Mills in July 2026?", "typo", _query(measure="paid", pick="total", vendor="Ploverthread Mills"), month_prev, data),
        _figure("What did Sablemalt Wrks get paid in March 2026?", "typo", _query(measure="paid", pick="total", vendor="Sablemalt Works"), march, data),
        _figure("How much Paper was billed for Quilcork Paper in 2026?", "typo", _query(measure="billed", pick="total", vendor="Quillcork Paper"), year_now, data),
        _unclear("Draft a calendar entry for sometime soon."),
        _unclear("Add a shop meeting on the 32nd of August."),
        _unclear("Put a tasting on the calendar. The date is not set."),
        _unclear("Schedule a call on the next blue moon."),
        _unclear("Remind the shop about a visit, and do not name a day."),
        _unclear("Draft lunch with the glass shop on a someday."),
        _figure("How many bills were paid in 2025?", "period_total", _query(measure="count", pick="total", status="paid"), year_prev, data),
        _figure("List what was paid in July 2026.", "period_total", _query(measure="paid", pick="list"), month_prev, data),
        _figure("How much Thread was paid in 2026?", "period_total", _query(measure="paid", pick="total", category="Thread"), year_now, data),
        _figure("How much is overdue at Driftline Cordage?", "overdue", _query(measure="owed", pick="total", vendor="Driftline Cordage", status="overdue"), None, data),
        _figure("Which vendor was paid the most in July 2026?", "top_vendor", _query(measure="paid", pick="top", group_by="vendor"), month_prev, data),
        _due(f"When is {open_bills[4]['invoice_number']} due?", open_bills[4]),
        _fallback("How much is invoice AB-0001?", "missing"),
        _fallback("What is the owner birthday on file?", "unanswerable"),
        _figure("Quanto foi pago na semana passada?", "non_english", _query(measure="paid", pick="total"), week_prev, data),
        _figure("Combien a été payé en mars 2026?", "non_english", _query(measure="paid", pick="total"), march, data),
        _figure("How much was paid to Fenneltwine Goods in 2024?", "period_total", _query(measure="paid", pick="total", vendor="Fenneltwine Goods"), point(unit="year", year=2024), data),
        _figure("How many open bills are in the Tin category?", "period_total", _query(measure="count", pick="total", category="Tin", status="owed"), None, data),
        _unclear("Block the kiln calendar for a date we have not picked."),
        _fallback(f"When is invoice {first_open['invoice_number']}X due?", "missing"),
        _figure("How much was billed in 2025?", "period_total", _query(measure="billed", pick="total"), year_prev, data),
        _figure("Which category do we owe the most for?", "top_vendor", _query(measure="owed", pick="top", group_by="category"), None, data),
    ]
    # One due-date question per remaining open bill keeps the set specific.
    for bill in open_bills[5:8]:
        rows.append(_due(f"What date is {bill['invoice_number']} due?", bill))
    if len(rows) < 60:
        raise RuntimeError(f"need 60 questions, have {len(rows)}")
    for index, row in enumerate(rows, start=1):
        row["id"] = f"q{index:02d}"
    invoices = {bill["invoice_number"] for bill in bills}
    for row in rows:
        if row["expect"]["bucket"] == "missing" and any(token in row["question"] for token in invoices if len(token) > 4 and token in row["question"] and not row["question"].endswith("X due?")):
            if "X due?" not in row["question"]:
                raise RuntimeError(f"missing question names a real invoice: {row['question']}")
    return rows


def public_company(company: dict) -> dict:
    return {
        "format": FORMAT,
        "today": company["today"],
        "tz": company["tz"],
        "docs": company["docs"],
    }


def public_questions(rows: list[dict]) -> dict:
    return {
        "format": FORMAT,
        "today": TODAY.isoformat(),
        "tz": TZ,
        "fields": {
            "id": "stable question id",
            "question": "the words Ask is given",
            "kind": "period_total, overdue, top_vendor, due, missing, unanswerable, non_english, typo, or calendar",
            "query": "the measure the code uses to compute the expected sentence",
            "when": "the date-engine shape, or null",
            "expect.bucket": "figure, due, fallback, or unclear",
            "expect.text": "sentence from ask.answer_query, empty when the check is a date or the fallback",
            "expect.cents": "last money figure in that sentence, or null",
            "expect.due": "invoice due date when bucket is due",
            "expect.ids": "bill ids the code counted",
        },
        "questions": rows,
    }


def excerpts_for(company: dict, rows: list[dict], help_text: str, folder: Path) -> dict[str, str]:
    spec = {
        "today": company["today"],
        "docs": company["docs"],
        "help": help_text,
        "questions": [{"id": row["id"], "question": row["question"], "query": row["query"]} for row in rows],
    }
    spec_path = folder / "excerpt-spec.json"
    out_path = folder / "excerpts.json"
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    script = folder / "build_excerpt.mjs"
    script.write_text(strip_query((HERE / "build_excerpt.mjs").read_text(encoding="utf-8")), encoding="utf-8")
    subprocess.run(
        [node(), str(script), str(spec_path), str(out_path)],
        cwd=folder,
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(out_path.read_text(encoding="utf-8"))


def help_text() -> str:
    return (ROOT / "static" / "help" / "help.md").read_text(encoding="utf-8")


def write_files() -> dict:
    company = make_company()
    rows = make_questions(company)
    (HERE / "company.json").write_text(json.dumps(public_company(company), indent=2) + "\n", encoding="utf-8")
    (HERE / "questions.json").write_text(json.dumps(public_questions(rows), indent=2) + "\n", encoding="utf-8")
    return {"company": company, "questions": rows}


def load() -> tuple[dict, list[dict]]:
    company = json.loads((HERE / "company.json").read_text(encoding="utf-8"))
    payload = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))
    return company, payload["questions"]


def check_saved() -> None:
    """Refuse a hand-edited expected sentence. The code result is the source."""
    company, rows = load()
    fresh = make_questions({"today": company["today"], "tz": company["tz"], "docs": company["docs"], "_bills": _tagged(company)})
    if [row["id"] for row in rows] != [row["id"] for row in fresh]:
        raise RuntimeError("question ids changed")
    for saved, built in zip(rows, fresh):
        if saved["question"] != built["question"] or saved["expect"] != built["expect"]:
            raise RuntimeError(f"expected answer was edited: {saved['id']}")


def _tagged(company: dict) -> list[dict]:
    """Restore the tags make_questions uses. Tags are not stored; the dates are."""
    fresh = make_company()["_bills"]
    saved = {bill["id"]: bill for bill in company["docs"]["bills"]}
    if set(saved) != {bill["id"] for bill in fresh}:
        raise RuntimeError("company bills changed")
    return fresh


if __name__ == "__main__":
    write_files()
    check_saved()
    _company, questions = load()
    print(f"wrote {len(questions)} questions")
