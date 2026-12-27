"""Biller autopay. The push text never names a vendor or an amount.

Betty can turn a saved payment method on or off. She never types a new card or bank account.
The monthly check only reads the charge page. Matching is done here, not by the model.
"""

from __future__ import annotations

import re
import clock

from markpaid import mark_paid_check, parse_amount_cents, parse_date
from paygate import autopay_state
from termsdigest import invoice_key

AUTOPAY_TEXT = "Agent Betty: autopay bills to check"
ON_TEXT = "Turn on autopay on {host} using the payment method already saved there"
OFF_TEXT = "Turn off autopay on {host}."


def confirm_text(host: str, turning_on: bool) -> str:
    clean = str(host or "").strip() or "this site"
    return (ON_TEXT if turning_on else OFF_TEXT).format(host=clean)


def reached(intent: str, outline: dict) -> bool:
    """The saved-method control already shows the state this run asked for."""
    wanted = {"autopay_on": "on", "autopay_off": "off"}.get(str(intent or ""))
    return bool(wanted) and autopay_state(outline) == wanted


def _blob(outline: dict) -> str:
    parts = [str(outline.get("title") or "")]
    parts.extend(str(line) for line in (outline.get("text") or []))
    parts.extend(str(row.get("text") or "") for row in (outline.get("headings") or []))
    return "\n".join(parts)


_CHARGE_BLOCK = re.compile(
    r"Invoice\s+([A-Za-z0-9-]+)\s+Confirmation number\s+([A-Za-z0-9-]+)\s+"
    r"Amount paid\s+(\$[\d,.]+)"
    r"(?:\s+Payment date\s+([A-Za-z]+\s+\d{1,2},\s+\d{4}))?",
    re.IGNORECASE,
)


def parse_charges(outline: dict) -> list[dict]:
    """Every charge block on the page. One block stays the old single-charge shape."""
    blob = _blob(outline or {})
    host = (outline or {}).get("host") or ""
    found = []
    for match in _CHARGE_BLOCK.finditer(blob):
        found.append({
            "conf_number": match.group(2),
            "amount_text": match.group(3),
            "date_text": match.group(4) or "",
            "invoice": match.group(1),
            "page_host": host,
        })
    if found:
        return found
    conf = re.search(r"Confirmation number\s+([A-Za-z0-9-]+)", blob)
    amount = re.search(r"Amount paid\s+(\$[\d,.]+)", blob)
    if not conf or not amount:
        return []
    paid = re.search(r"Payment date\s+([A-Za-z]+\s+\d{1,2},\s+\d{4})", blob)
    invoice = re.search(r"Invoice\s+([A-Za-z0-9-]+)", blob)
    return [{
        "conf_number": conf.group(1),
        "amount_text": amount.group(1),
        "date_text": paid.group(1) if paid else "",
        "invoice": invoice.group(1) if invoice else "",
        "page_host": host,
    }]


def parse_charge(outline: dict) -> dict | None:
    """The first charge block. A history page can have more; use parse_charges."""
    found = parse_charges(outline)
    return found[0] if found else None


def _near(due: str, paid: str, today: str = "") -> bool:
    """A charge close to the due date. A day still ahead is not a payment."""
    left = clock.parse_civil(due)
    right = clock.parse_civil(paid)
    if left is None or right is None:
        return False
    if abs((right - left).days) > 7:
        return False
    if today:
        now = clock.parse_civil(today)
        if now is None:
            return False
        if (right - now).days > 1:
            return False
    return True


def _limit(bill: dict, spec_cap: int) -> int:
    """A bill can carry its own max. A missing or negative max uses the run max."""
    if not isinstance(bill, dict) or "max_cents" not in bill or bill.get("max_cents") is None:
        return spec_cap
    raw = bill.get("max_cents")
    if isinstance(raw, bool):
        return spec_cap
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return spec_cap
    if value < 0:
        return spec_cap
    return value


def _late(due: str, today: str) -> bool:
    start = clock.parse_civil(due)
    now = clock.parse_civil(today)
    if start is None or now is None:
        return False
    return now >= clock.add_days(start, 3)


def _bill_cents(bill: dict):
    raw = bill.get("amount_cents")
    if isinstance(raw, bool):
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def _distance(due: str, paid: str) -> int:
    left = clock.parse_civil(due)
    right = clock.parse_civil(paid)
    if left is None or right is None:
        return 10**6
    return abs((right - left).days)


def _decorate(charges: list[dict]) -> list[dict]:
    rows = []
    for charge in charges:
        rows.append({
            **charge,
            "key": invoice_key(charge.get("invoice")),
            "cents": parse_amount_cents(charge.get("amount_text")),
            "paid": parse_date(charge.get("date_text")) or "",
            "used": False,
        })
    return rows


def _outcome(spec: dict, bill: dict, charge: dict, today: str, cap: int, vendor_id: str):
    """Scheduled is decided before a near-date check and is not a paid match."""
    checked = mark_paid_check(
        {
            "amount_cents": bill.get("amount_cents"),
            "vendor_site": spec.get("vendor_site") or "",
            "today": today,
            "zone": spec.get("zone") or "",
        },
        charge,
    )
    if checked["status"] == "scheduled":
        return "scheduled", " ".join(checked.get("reasons") or []), None, None
    paid = str(checked.get("paid_date") or "")
    if checked["status"] != "Paid" or not _near(str(bill.get("due_date") or ""), paid, today):
        return "mismatch", "", None, None
    match = {
        "bill_id": str(bill.get("id") or ""),
        "vendor_id": str(bill.get("vendor_id") or vendor_id),
        "conf_number": charge["conf_number"],
        "paid_date": checked["paid_date"],
        "amount_cents": int(bill.get("amount_cents")),
        "page_host": charge["page_host"],
    }
    cents = _bill_cents(bill) or 0
    limit = _limit(bill, cap)
    alert = None
    if bill.get("amount_off") is True or (limit >= 0 and cents > limit):
        alert = {
            "severity": "warning",
            "rule": "autopay_high",
            "message": "An autopay charge needs a look.",
            "vendor_id": str(bill.get("vendor_id") or vendor_id),
            "bill_ids": str(bill.get("id") or ""),
        }
    return "paid", "", match, alert


def _assign_nearest(bills: list[dict], charges: list[dict]) -> list[tuple[dict, dict]]:
    """One charge each. The nearest due date wins when the counts match."""
    remaining = list(charges)
    pairs = []
    ordered = sorted(bills, key=lambda item: str(item.get("due_date") or ""))
    for bill in ordered:
        if not remaining:
            break
        due = str(bill.get("due_date") or "")
        pick = min(remaining, key=lambda charge: _distance(due, charge.get("paid") or ""))
        remaining.remove(pick)
        pairs.append((bill, pick))
    return pairs


def judge_check(spec: dict, outline: dict) -> dict:
    """Match each charge to at most one bill. A bill with no charge does not wipe the others."""
    blob = _blob(outline or {}).lower()
    vendor_id = str(spec.get("vendor_id") or "")
    alerts = []
    if "autopay is off" in blob:
        alerts.append({
            "severity": "critical",
            "rule": "autopay_off",
            "message": "Autopay is off for this vendor.",
            "vendor_id": vendor_id,
            "bill_ids": "",
        })
        return {
            "status": "needs_review",
            "message": "Autopay is off on this site.",
            "matches": [],
            "alerts": alerts,
            "review": [],
        }
    charges = _decorate(parse_charges(outline or {}))
    bills = [bill for bill in (spec.get("bills") or []) if isinstance(bill, dict)]
    today = str(spec.get("today") or "")
    try:
        cap = int(spec.get("max_cents"))
    except (TypeError, ValueError):
        cap = -1
    matches = []
    review: list[str] = []
    scheduled = ""
    mismatched = False
    handled: set[int] = set()

    def hold(bill: dict) -> None:
        handled.add(id(bill))

    def needs_review(bill: dict) -> None:
        hold(bill)
        bill_id = str(bill.get("id") or "")
        if bill_id and bill_id not in review:
            review.append(bill_id)

    def take(bill: dict, charge: dict) -> None:
        nonlocal scheduled, mismatched
        charge["used"] = True
        hold(bill)
        kind, sentence, match, alert = _outcome(spec, bill, charge, today, cap, vendor_id)
        if kind == "scheduled":
            scheduled = scheduled or sentence
        elif kind == "mismatch":
            mismatched = True
        else:
            matches.append(match)
            if alert:
                alerts.append(alert)

    by_bill = {}
    for bill in bills:
        key = invoice_key(bill.get("invoice_number"))
        if key:
            by_bill.setdefault(key, []).append(bill)
    by_charge = {}
    for charge in charges:
        if charge["key"]:
            by_charge.setdefault(charge["key"], []).append(charge)
    for key, group in by_bill.items():
        pool = by_charge.get(key) or []
        if not pool:
            continue
        if len(group) > 1:
            for bill in group:
                needs_review(bill)
            for charge in pool:
                charge["used"] = True
            continue
        take(group[0], pool[0])

    open_bills = [bill for bill in bills if id(bill) not in handled]
    open_charges = [charge for charge in charges if not charge["used"]]
    groups: dict[int, dict] = {}
    for bill in open_bills:
        cents = _bill_cents(bill)
        bill_key = invoice_key(bill.get("invoice_number"))
        if cents is None:
            continue
        for charge in open_charges:
            if charge["cents"] != cents:
                continue
            if bill_key and charge["key"] and bill_key != charge["key"]:
                continue
            bucket = groups.setdefault(cents, {"bills": [], "charges": []})
            if bill not in bucket["bills"]:
                bucket["bills"].append(bill)
            if charge not in bucket["charges"]:
                bucket["charges"].append(charge)
    for bucket in groups.values():
        group_bills = bucket["bills"]
        group_charges = bucket["charges"]
        if len(group_bills) > len(group_charges):
            for bill in group_bills:
                needs_review(bill)
            for charge in group_charges:
                charge["used"] = True
            continue
        for bill, charge in _assign_nearest(group_bills, group_charges):
            take(bill, charge)

    for bill in bills:
        if id(bill) in handled:
            continue
        cents = _bill_cents(bill)
        twin = cents is not None and any(charge["cents"] == cents for charge in charges)
        if twin:
            needs_review(bill)
            continue
        if _late(str(bill.get("due_date") or ""), today):
            alerts.append({
                "severity": "critical",
                "rule": "autopay_missing",
                "message": "No autopay charge found for this vendor.",
                "vendor_id": str(bill.get("vendor_id") or vendor_id),
                "bill_ids": str(bill.get("id") or ""),
            })
    if matches:
        return {"status": "paid", "message": "Paid.", "matches": matches, "alerts": alerts, "review": review}
    if scheduled and not mismatched and not review:
        return {"status": "scheduled", "message": scheduled, "matches": [], "alerts": alerts, "review": review}
    if mismatched or review:
        return {
            "status": "needs_review",
            "message": "The charge did not match the bill. Nothing was marked paid.",
            "matches": [],
            "alerts": alerts,
            "review": review,
        }
    if alerts:
        return {
            "status": "needs_review",
            "message": alerts[0]["message"],
            "matches": [],
            "alerts": alerts,
            "review": review,
        }
    return {
        "status": "needs_review",
        "message": "No matching autopay charge was on the page.",
        "matches": [],
        "alerts": [],
        "review": [],
    }
