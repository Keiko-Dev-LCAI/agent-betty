"""Reminder rows the server may store. Epoch and kind only."""

import time

PLAN_KINDS = ("bill", "event", "bill_payby", "bill_due", "bill_overdue", "paper")
PUSH = {
    "event": "Agent Betty: you have a reminder.",
    "bill_payby": "Agent Betty: a bill needs paying today.",
    "bill_due": "Agent Betty: a bill is due today.",
    "bill_overdue": "Agent Betty: a bill is overdue.",
    "refresh": "Agent Betty: open the app to refresh your reminders.",
    "bill": "Agent Betty: you have bills to check",
    "paper": "A paper needs your attention.",
}
PUSH_SET = frozenset(PUSH.values())
FORBIDDEN = frozenset({
    "title", "vendor", "vendor_name", "amount", "amount_cents", "name",
    "notes", "where", "record_id", "id", "invoice", "invoice_number",
})
ITEM_KEYS = frozenset({"epoch", "kind"})
CAP = 500
YEAR = 365 * 86400
QUIET = 60 * 86400
WEEK = 7 * 86400


def clock() -> float:
    return time.time()


def push_text(kind: str) -> str:
    return PUSH.get(str(kind or ""), PUSH["bill"])


def _epoch(value):
    if isinstance(value, bool):
        return None
    try:
        stamp = float(value)
    except (TypeError, ValueError):
        return None
    if stamp != stamp:  # NaN
        return None
    return stamp


def clean_items(raw, now: float, cap: int = CAP) -> list[dict]:
    """Keep future epochs under one year. Drop any row that carries plaintext."""
    if not isinstance(raw, list):
        return []
    moment = float(now)
    kept = []
    seen = set()
    for item in raw:
        if isinstance(item, dict):
            if FORBIDDEN.intersection(item.keys()):
                continue
            if set(item.keys()) - ITEM_KEYS:
                continue
            kind = str(item.get("kind") or "")
            if kind not in PLAN_KINDS:
                continue
            stamp = _epoch(item.get("epoch"))
        else:
            kind = "bill"
            stamp = _epoch(item)
        if stamp is None or not (moment < stamp < moment + YEAR):
            continue
        key = (int(stamp), kind)
        if key in seen:
            continue
        seen.add(key)
        kept.append({"epoch": stamp, "kind": kind})
    kept.sort(key=lambda row: row["epoch"])
    return kept[:cap]


def refresh_due(last_open, now: float, last_fire) -> bool:
    """Once a week after the app has stayed closed for 60 days."""
    if last_open is None:
        return False
    try:
        opened = float(last_open)
        moment = float(now)
    except (TypeError, ValueError):
        return False
    if moment - opened < QUIET:
        return False
    if last_fire is None:
        return True
    try:
        return moment - float(last_fire) >= WEEK
    except (TypeError, ValueError):
        return True
