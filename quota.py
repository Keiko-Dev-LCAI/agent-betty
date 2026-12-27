"""Which daily budget a wallet uses.

Owner and tester wallets share one allowance. A public visitor always uses the
public counters. Nothing in the request body can switch a wallet onto the
tester allowance.
"""

from __future__ import annotations

from datetime import date, timedelta

from dates import cap_day


# One pay test is this many pay runs. The allowance is one test per wallet per day.
PAY_TEST_RUNS = 3

# One member, one day. 3,000 messages of 15 KB stay under the saved-file cap,
# so the count is what stops that flood. Activity stays under the 8,000-row case.
MESSAGES_PER_MEMBER = 2000
ACTIVITY_PER_MEMBER = 4000
MESSAGE_STOP = "Too many messages today. Try again tomorrow."
ACTIVITY_STOP = "Too many log rows today. Try again tomorrow."


class WriteBudget(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message

_MONTHS = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)


def pay_day() -> str:
    """Job, Ask, pay, and LCAI counters share one calendar day."""
    return cap_day()


def budget_for(owner_wallet: str, is_tester: bool, wallet: str) -> str:
    lowered = (wallet or "").strip().lower()
    if not lowered:
        return "public"
    if owner_wallet and lowered == owner_wallet:
        return "tester"
    if is_tester:
        return "tester"
    return "public"


def public_ceiling(daily_cap: int, reserved: int) -> int:
    """Jobs the public may take. The held slice stays inside the same cap.

    A cap of one is left as written. A larger cap holds back at most a fifth,
    and never more than the reserved number.
    """
    daily = int(daily_cap)
    held = int(reserved or 0)
    if daily <= 1 or held <= 0:
        return daily
    held = min(held, daily // 5)
    if held < 1:
        return daily
    return daily - held


def _place(db, owner_wallet: str, wallet: str, kind: str, caps: dict, ip: str, admins):
    """The day, budget, and network bucket one reserve uses. The caps dict is a copy."""
    from limits import count_key

    lowered = (wallet or "").strip().lower()
    day = pay_day()
    if kind == "read":
        return day, lowered, "partner", dict(caps), "", False
    allowed = {str(item or "").strip().lower() for item in (admins or ())}
    listed = bool(lowered) and (db.is_tester(lowered) or lowered in allowed)
    tester = budget_for(owner_wallet, listed, lowered) == "tester"
    budget = "tester" if tester else "public"
    use = dict(caps)
    ip_key = ""
    if budget == "public":
        use["public_job"] = public_ceiling(int(caps["public_job"]), int(caps.get("reserved") or 0))
        ip_key = count_key(ip)
    return day, lowered, budget, use, ip_key, tester


def _hold(day: str, wallet: str, kind: str, budget: str, ip_key: str) -> dict:
    hold = {"day": day, "wallet": wallet, "kind": kind, "budget": budget}
    if ip_key:
        hold["ip"] = ip_key
    return hold


def _reason(tester: bool, reason: str) -> str:
    """A tester's shared total has its own sentence. The pay-test allowance does not."""
    if tester and reason and reason != "pay_test":
        return "tester"
    return reason


def reserve(db, mode: str, owner_wallet: str, wallet: str, kind: str, caps: dict, ip: str = "", admins=()) -> tuple[str, dict | None]:
    """Take one demo-counted use. Return (reason, hold). Empty reason means the slots were taken together."""
    if mode != "demo":
        return "", None
    day, lowered, budget, use, ip_key, tester = _place(db, owner_wallet, wallet, kind, caps, ip, admins)
    reason = _reason(tester, db.reserve_counted(day, lowered, kind, budget, use, ip_key))
    if reason:
        return reason, None
    return "", _hold(day, lowered, kind, budget, ip_key)


def reserve_many(db, mode: str, owner_wallet: str, wallet: str, kind: str, caps: dict, count: int, ip: str = "", admins=()) -> tuple[str, list]:
    """Take several uses of one kind in one lock, or write nothing."""
    if mode != "demo":
        return "", []
    count = int(count)
    if count < 1:
        return "pay_test", []
    day, lowered, budget, use, ip_key, tester = _place(db, owner_wallet, wallet, kind, caps, ip, admins)
    reason = _reason(tester, db.reserve_span(day, lowered, kind, budget, use, ip_key, count))
    if reason:
        return reason, []
    one = _hold(day, lowered, kind, budget, ip_key)
    return "", [dict(one) for _ in range(count)]


STILL_CAN = "You can still open a paid bill, its receipt and its check, or run your own copy."


def _cap_fact(kind: str, reason: str) -> str:
    """One plain reason. The numbers stay in the counters, not in this sentence."""
    if reason == "ip" and kind == "pay":
        return (
            "This free demo allows a set number of practice payments a day for each internet connection. "
            "People who share a connection share that number."
        )
    if reason == "ip":
        return (
            "This free demo allows a set number of tries a day for each internet connection. "
            "People who share a connection share that number."
        )
    if reason == "partner":
        return "This free demo has reached its shared number of tries for today."
    if reason == "tester":
        return "This tester wallet has used its number of tries for today."
    if reason == "ask":
        return "This wallet has used its number of questions to Betty for today."
    if reason == "summary":
        return "This wallet has used its number of written summaries for today."
    if reason == "form":
        return "This wallet has used its number of form fills for today."
    if reason == "pay" or (kind == "pay" and reason == "wallet"):
        return "This wallet has used its number of practice payments for today."
    if reason == "pay_test":
        return "This wallet has used its pay test for today."
    if reason == "wallet":
        return "This wallet has used its number of tries for today."
    return "This free demo has reached its number of tries for today."


def cap_field(kind: str, reason: str, now=None) -> dict:
    """The parts a page reads. A change to the sentence does not move these."""
    return {"reason": _cap_fact(kind, reason), "again": works_again(now), "still": STILL_CAN}


def cap_detail(kind: str, reason: str, now=None) -> dict:
    """A refusal: the sentence people read, and the field the page reads."""
    field = cap_field(kind, reason, now)
    return {"message": f"{field['reason']} {field['again']} {field['still']}", "cap": field}


def cap_message(kind: str, reason: str, now=None) -> str:
    """The same three parts for every cap: why, when it works again, and what still works."""
    return cap_detail(kind, reason, now)["message"]


def works_again(now=None) -> str:
    """The next cap day, in the same zone the counters use."""
    day = date.fromisoformat(cap_day(now)) + timedelta(days=1)
    return f"It works again on {_MONTHS[day.month - 1]} {day.day}, {day.year}, Eastern Time."


def pay_test_message(reason: str, now=None) -> str:
    """The refusal for a pay test that cannot cover every run, plus when the allowance returns."""
    return cap_message("pay_test", reason, now)
