"""Who takes over. The 90-day check, the 30 quiet days, and the 14-day warning live here.

The server never returns a sealed copy. A copy's Owner cannot make the two waits shorter.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone

CHECK_DAYS = 90
ACTIVE = frozenset({"asked", "accepted", "finished"})
_WORDS = {
    "asked": "Asked, not accepted yet",
    "accepted": "Accepted, not finished yet",
    "finished": "Ready",
    "declined": "Declined",
    "stepped_down": "Stepped down",
    "stepped_in": "Took over",
    "removed": "Removed",
}


class LineError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message = message
        self.status = int(status)


def plain_status(status: str) -> str:
    return _WORDS.get(str(status or ""), "Asked, not accepted yet")


def counts_for_pay(status: str) -> bool:
    """S5 counts a person only after the owner has finished sealing their copies."""
    return str(status or "") == "finished"


PAY_WAIT = "Before Betty pays a real bill, name who takes over if you can't."


def pay_block(self_hosted: bool, finished: bool, already_real: bool, sample: bool = False, checking: bool = False) -> str:
    """The sentence that stops a first real payment. Empty means the payment may start."""
    if checking or sample or not self_hosted or finished or already_real:
        return ""
    return PAY_WAIT


def pay_notice(self_hosted: bool, finished: bool) -> str:
    """The sentence on the page until a next person is finished. A demo stays quiet."""
    if not self_hosted or finished:
        return ""
    return PAY_WAIT


def _epoch(text: str) -> float:
    raw = str(text or "").strip()
    if not raw:
        return 0.0
    try:
        stamp = datetime.strptime(raw, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return 0.0
    return stamp.timestamp()


def should_tell(last_checkin: str, accepted_at: str, told: str, now: float) -> bool:
    """True once, when this person has been quiet for CHECK_DAYS since they last signed in."""
    start = _epoch(last_checkin) or _epoch(accepted_at)
    if not start:
        return False
    if float(now) - start < CHECK_DAYS * 86400:
        return False
    told_at = _epoch(told)
    if told_at and told_at >= start + CHECK_DAYS * 86400:
        return False
    return True


def tell(db, now: float, alert) -> list[str]:
    """Tell the owner about each quiet person. A second call does not tell them again."""
    moment = float(now)
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(moment))
    notes = []
    for row in db.next_quiet_rows():
        if str(row["status"] or "") not in {"accepted", "finished"}:
            continue
        if not should_tell(row["last_checkin"], row["accepted_at"], row["checkin_told"], moment):
            continue
        label = str(row["label"] or "").strip() or "Someone"
        message = f"Ask {label} to sign in. They have not signed in for {CHECK_DAYS} days."
        alert(row, message)
        db.mark_checkin_told(row["id"], stamp)
        notes.append(message)
    return notes


# Quiet days are wall-clock since an Owner was last here. The warning that follows
# grows only while this process is ticking, and never by more than one gap.
QUIET_DAYS = 30
WARN_DAYS = 14
NOTICE_DAYS = (1, 7, 12, 13)
CANCEL_LINE = "Owner: sign in once to cancel this."
NAMED = frozenset({"accepted", "finished"})


def counts_as_named(status: str) -> bool:
    """An asked person has not accepted, so the wait never opens for them."""
    return str(status or "") in NAMED


def owner_here(member) -> bool:
    """An active Owner who holds the company key. A waiting invite and an Approver do not."""
    try:
        status = str(member["status"] or "")
        role = str(member["role"] or "")
        wrapped = str(member["wrapped_bdk"] or "")
    except (KeyError, IndexError, TypeError):
        return False
    return status == "active" and role == "owner" and bool(wrapped.strip())


def clock_from_row(row) -> dict:
    if not row:
        return {
            "phase": "normal",
            "seen_at": None,
            "last_tick": None,
            "run_seconds": 0,
            "open_seconds": 0,
            "hold_seconds": 0,
            "told": [],
            "taken": False,
            "taken_wallet": "",
        }
    def num(key):
        raw = str(row[key] or "").strip()
        if not raw:
            return None
        try:
            return float(raw)
        except ValueError:
            return None
    told = []
    for part in str(row["told"] or "").split(","):
        part = part.strip()
        if part.isdigit():
            told.append(int(part))
    phase = str(row["phase"] or "normal")
    if phase not in {"normal", "warning", "open"}:
        phase = "normal"
    run = int(row["run_seconds"] or 0)

    def whole(key):
        try:
            if key not in row.keys():
                return 0
        except (AttributeError, TypeError):
            return 0
        try:
            return max(int(row[key] or 0), 0)
        except (TypeError, ValueError):
            return 0

    try:
        wallet = "" if "taken_wallet" not in row.keys() else str(row["taken_wallet"] or "")
    except (AttributeError, TypeError):
        wallet = ""
    return {
        "phase": phase,
        "seen_at": num("seen_at"),
        "last_tick": num("last_tick"),
        "run_seconds": run if run > 0 else 0,
        "open_seconds": whole("open_seconds"),
        "hold_seconds": whole("hold_seconds"),
        "told": told,
        "taken": bool(int(row["taken"] or 0)),
        "taken_wallet": wallet.lower(),
    }


def advance(state: dict, now: float, gap: float, has_named: bool) -> dict:
    """Move one company. The first tick adds nothing. Later ticks add at most one gap.

    A clock that jumps backward does not shrink the warning. Silence of QUIET_DAYS
    starts the warning. The warning opens only after WARN_DAYS of running time,
    and only when someone accepted. Once open, the same cap moves the line along,
    and after a takeover it moves the hold. An outage cannot skip a person.
    When the hold is over the company is on the normal clock again, with the new
    Owner as the one who is watched for, so it can be taken over again later.
    """
    moment = float(now)
    step = float(gap)
    if step < 0:
        step = 0.0
    phase = state.get("phase") or "normal"
    if phase not in {"normal", "warning", "open"}:
        phase = "normal"
    seen = state.get("seen_at")
    last = state.get("last_tick")
    run = int(state.get("run_seconds") or 0)
    if run < 0:
        run = 0
    open_run = int(state.get("open_seconds") or 0)
    hold_run = int(state.get("hold_seconds") or 0)
    if open_run < 0:
        open_run = 0
    if hold_run < 0:
        hold_run = 0
    taken = bool(state.get("taken"))
    taken_wallet = str(state.get("taken_wallet") or "").lower()
    held = taken and phase == "open"
    told = set()
    for day in state.get("told") or []:
        try:
            told.add(int(day))
        except (TypeError, ValueError):
            continue
    if last is not None:
        delta = moment - float(last)
        if delta > 0:
            gained = int(min(delta, step))
            if phase == "warning":
                run += gained
            elif held:
                hold_run += gained
            elif phase == "open":
                open_run += gained
    events = []
    if held and not hold_on(hold_run):
        phase = "normal"
        held = False
        run = 0
        open_run = 0
        told = set()
    elif phase == "normal" and seen is not None and moment - float(seen) >= QUIET_DAYS * 86400:
        phase = "warning"
        run = 0
        told = set()
        events.append("warn")
    if phase == "warning" and run >= WARN_DAYS * 86400 and has_named:
        phase = "open"
        open_run = 0
        hold_run = 0
        taken = False
        taken_wallet = ""
        events.append("open")
    notices = []
    if phase in {"warning", "open"} and not held:
        for day in NOTICE_DAYS:
            if day in told:
                continue
            if run >= (day - 1) * 86400:
                notices.append(day)
                told.add(day)
    return {
        "phase": phase,
        "seen_at": seen,
        "last_tick": moment,
        "run_seconds": run,
        "open_seconds": open_run,
        "hold_seconds": hold_run,
        "told": sorted(told),
        "taken": taken,
        "taken_wallet": taken_wallet,
        "events": events,
        "notices": notices,
    }


def pretend(state: dict, now: float, has_named: bool) -> dict:
    """Demo only. Age this company by the quiet wait, using the same rules as advance.

    last_tick stays at `now`, so a later real tick is not stuck in the future.
    """
    moment = float(now)
    step = QUIET_DAYS * 86400
    staged = {
        "phase": state.get("phase") or "normal",
        "seen_at": state.get("seen_at"),
        "last_tick": state.get("last_tick"),
        "run_seconds": int(state.get("run_seconds") or 0),
        "open_seconds": int(state.get("open_seconds") or 0),
        "hold_seconds": int(state.get("hold_seconds") or 0),
        "told": list(state.get("told") or []),
        "taken": bool(state.get("taken")),
        "taken_wallet": str(state.get("taken_wallet") or ""),
    }
    if staged["last_tick"] is None:
        staged["last_tick"] = moment - step
    else:
        staged["last_tick"] = float(staged["last_tick"]) - step
    if staged["seen_at"] is None:
        staged["seen_at"] = moment - step
    else:
        staged["seen_at"] = float(staged["seen_at"]) - step
    return advance(staged, moment, float(step), bool(has_named))


def see(state: dict, now: float) -> tuple[dict, bool]:
    """An Owner was here. Returns the next state and whether a warning was cancelled.

    While someone who took over is held, this still records the time and leaves the phase.
    """
    nxt = {
        "phase": state.get("phase") or "normal",
        "seen_at": float(now),
        "last_tick": state.get("last_tick"),
        "run_seconds": int(state.get("run_seconds") or 0),
        "open_seconds": int(state.get("open_seconds") or 0),
        "hold_seconds": int(state.get("hold_seconds") or 0),
        "told": list(state.get("told") or []),
        "taken": bool(state.get("taken")),
        "taken_wallet": str(state.get("taken_wallet") or "").lower(),
    }
    if nxt["taken"] and nxt["phase"] == "open":
        return nxt, False
    if nxt["phase"] in {"warning", "open"}:
        nxt["phase"] = "normal"
        nxt["run_seconds"] = 0
        nxt["open_seconds"] = 0
        nxt["told"] = []
        if not nxt["taken"]:
            nxt["hold_seconds"] = 0
            nxt["taken_wallet"] = ""
        return nxt, True
    return nxt, False


def open_date(now: float, run_seconds: int) -> str:
    remain = WARN_DAYS * 86400 - max(int(run_seconds), 0)
    if remain < 0:
        remain = 0
    return time.strftime("%Y-%m-%d", time.gmtime(float(now) + remain))


def notice_text(labels: list[str], open_on: str) -> str:
    names = [str(label).strip() for label in labels if str(label).strip()]
    if not names:
        return f"Nobody is named. Nothing opens. {CANCEL_LINE}"
    if len(names) == 1:
        who = f"{names[0]} is next."
    elif len(names) == 2:
        who = f"{names[0]} is next, then {names[1]}."
    else:
        who = f"{names[0]} is next, then {', '.join(names[1:-1])}, then {names[-1]}."
    if open_on:
        return f"{who} This can open on {open_on}. {CANCEL_LINE}"
    return f"{who} {CANCEL_LINE}"


def slot_open(index: int, open_seconds: int) -> bool:
    """Place 1 may act when it opens. Each later place waits another WARN_DAYS of running time."""
    return max(int(open_seconds or 0), 0) >= max(int(index or 0), 0) * WARN_DAYS * 86400


def slot_date(now: float, open_seconds: int, index: int) -> str:
    remain = max(int(index or 0), 0) * WARN_DAYS * 86400 - max(int(open_seconds or 0), 0)
    if remain < 0:
        remain = 0
    return time.strftime("%Y-%m-%d", time.gmtime(float(now) + remain))


def hold_on(hold_seconds: int) -> bool:
    """True while the new Owner is still inside the first WARN_DAYS of running time."""
    return max(int(hold_seconds or 0), 0) < WARN_DAYS * 86400


def hold_date(now: float, hold_seconds: int) -> str:
    remain = WARN_DAYS * 86400 - max(int(hold_seconds or 0), 0)
    if remain < 0:
        remain = 0
    return time.strftime("%Y-%m-%d", time.gmtime(float(now) + remain))


def hold_sentence(now: float, hold_seconds: int) -> str:
    return f"You can do this on {hold_date(now, hold_seconds)}."


def take_line(name: str) -> str:
    label = str(name or "").strip() or "this company"
    return f"You can now take over {label}."


def took_line(label: str) -> str:
    who = str(label or "").strip() or "Someone"
    return f"{who} took over."


def rose(old: int, new: int) -> bool:
    """A higher cap, or dropping a cap entirely. A lower cap is not a raise."""
    old_n = int(old)
    new_n = int(new)
    if old_n < 0 and new_n < 0:
        return False
    if new_n < 0:
        return old_n >= 0
    if old_n < 0:
        return False
    return new_n > old_n
