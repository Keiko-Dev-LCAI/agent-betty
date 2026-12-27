"""Monthly auto-approve. The push text never includes a vendor or an amount."""

import hashlib
from datetime import date

from clock import add_days, add_months, local_epoch

READY_TEXT = "Agent Betty: a bill is ready to pay."


def fingerprint(pay_site: str, account: str, payee: str) -> str:
    raw = "\n".join([
        str(pay_site or "").strip().lower(),
        str(account or "").strip(),
        " ".join(str(payee or "").split()).lower(),
    ])
    return hashlib.sha256(raw.encode()).hexdigest()


def expired(set_at: str, today: date) -> bool:
    """A rule older than 13 months has to be renewed."""
    try:
        start = date.fromisoformat(str(set_at)[:10])
    except ValueError:
        return True
    return today > add_months(start, 13)


def ready_epoch(due: str, lead_days: int, tz: str = "") -> float | None:
    """08:00 on the ready day in the business zone. An empty zone uses the shared cap zone."""
    try:
        day = date.fromisoformat(str(due)[:10])
    except ValueError:
        return None
    lead = lead_days if isinstance(lead_days, int) and not isinstance(lead_days, bool) and 0 <= lead_days <= 5 else 1
    fire = add_days(day, -lead)
    return local_epoch(fire, 8, 0, tz or "America/New_York")
