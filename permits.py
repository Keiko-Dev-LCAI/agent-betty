"""What one person may do. A starting set is only a shortcut.

Each saved row is a person, a switch, a limit, and where it applies.
In this row, where is always the whole company. The record argument is
accepted so a later check can narrow that without a new call.
"""

from __future__ import annotations

SCOPE = "company"

SWITCHES = (
    "bills",
    "drafts",
    "approve",
    "pay",
    "logins",
    "reports",
    "bank",
    "contacts",
    "sheets",
    "calendar",
    "hr",
)

WORDS = {
    "bills": "See bills and vendors",
    "drafts": "Add draft bills",
    "approve": "Approve bills",
    "pay": "Pay approved bills",
    "logins": "See the saved logins list",
    "reports": "See and export reports",
    "bank": "Match the bank file",
    "contacts": "Add and edit contacts and websites",
    "sheets": "Stock and office spreadsheets",
    "calendar": "Shared calendar, Rules & Policies",
    "hr": "Manage people and permissions",
}

# HR may tick these, and they still wait for the Owner.
OWNER_YES = frozenset({"approve", "pay", "logins"})

SETS = {
    "helper": {"contacts": 1, "calendar": 1},
    "bookkeeper": {"bills": 1, "drafts": 1, "reports": 1, "bank": 1},
    "approver": {"bills": 1, "approve": 1, "pay": 1, "logins": 1, "reports": 1, "calendar": 1},
}

# What an Approver can do today when no switch row has been saved.
LEGACY_ON = frozenset({"bills", "approve", "pay", "logins", "reports", "calendar"})

MONEY_ACTIONS = frozenset({
    "bill_add", "bill_edit", "bill_approve", "bill_request", "bill_separate",
    "bill_needs_review", "pay", "payment",
})


def blank() -> dict:
    return {key: 0 for key in SWITCHES}


def _cap_number(value, personal: bool):
    """A usable cap. A negative company value is no company cap.

    A negative personal value is not "no limit". It counts as zero.
    """
    if value is None or value == "" or isinstance(value, bool) or isinstance(value, float):
        return None
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    if number >= 0:
        return number
    if personal:
        return 0
    return None


def lowest_cap(company, person) -> int:
    """The lowest limit that applies. A blank limit does not raise the other one."""
    caps = []
    company_number = _cap_number(company, personal=False)
    if company_number is not None:
        caps.append(company_number)
    person_number = _cap_number(person, personal=True)
    if person_number is not None:
        caps.append(person_number)
    if not caps:
        return -1
    return min(caps)


def limit_ok(company, person) -> bool:
    """A person's own limit cannot go above the company's."""
    if person is None or person == "":
        return True
    if isinstance(person, bool) or isinstance(person, float) or not isinstance(person, int):
        return False
    if person < 0:
        return False
    cap = _cap_number(company, personal=False)
    if cap is not None and person > cap:
        return False
    return True


def may(person: dict, switch: str, record=None) -> bool:
    """May this person use this switch for this record.

    record is unused while every row applies to the whole company.
    """
    if record is not None:
        pass
    if str(person.get("role") or "") == "owner":
        return True
    if not person.get("switch_mode"):
        return _legacy(person, switch)
    try:
        state = int((person.get("switches") or {}).get(switch) or 0)
    except (TypeError, ValueError):
        state = 0
    if switch == "sheets":
        return state >= 1
    return state == 1


def may_change_sheets(person: dict) -> bool:
    if str(person.get("role") or "") == "owner":
        return True
    if not person.get("switch_mode"):
        return False
    try:
        return int((person.get("switches") or {}).get("sheets") or 0) >= 2
    except (TypeError, ValueError):
        return False


def _legacy(person: dict, switch: str) -> bool:
    role = str(person.get("role") or "")
    if role == "owner":
        return True
    if role != "approver":
        return False
    if switch == "contacts":
        return person.get("contacts") is True
    if switch in {"drafts", "bank", "hr", "sheets"}:
        return False
    return switch in LEGACY_ON


def _state(value) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ValueError("That switch is not valid.") from None
    if number not in {0, 1, 2}:
        raise ValueError("That switch is not valid.")
    return number


def _old_states(target: dict) -> dict:
    states = blank()
    if target.get("switch_mode"):
        for key in SWITCHES:
            try:
                states[key] = int((target.get("switches") or {}).get(key) or 0)
            except (TypeError, ValueError):
                states[key] = 0
        return states
    if str(target.get("role") or "") == "approver":
        for key in LEGACY_ON:
            states[key] = 1
        if target.get("contacts") is True:
            states["contacts"] = 1
    return states


def _own_limit(person_limit):
    """A whole number of cents, or None when the person has no own limit."""
    if person_limit is None or person_limit == "":
        return None
    if isinstance(person_limit, bool) or isinstance(person_limit, float) or not isinstance(person_limit, int):
        raise ValueError("That limit is not valid.")
    if person_limit < 0:
        raise ValueError("That limit is not valid.")
    return person_limit


def _rose(key: str, before: int, after: int) -> bool:
    """True when this switch ends with more than the person had."""
    if after == before or after == 0:
        return False
    if key in OWNER_YES:
        return before != 1 and after in {1, 2}
    if key == "sheets":
        return after > before
    return after == 1 and before != 1


def prepare(actor: dict, target: dict, requested: dict, *, company_limit, person_limit, starting: str, hr_items) -> dict:
    """The switches to store. The set name is not kept.

    The end result is old switches, then the set, then the ticks.
    HR rules look at that result once.
    """
    if starting and starting not in SETS:
        raise ValueError("That starting set is not valid.")
    if str(target.get("role") or "") == "owner" and str(actor.get("role") or "") != "owner":
        raise ValueError("An Owner is changed only by an Owner.")
    owner = str(actor.get("role") or "") == "owner"
    if not owner and not may(actor, "hr"):
        raise ValueError("Not allowed")
    if not owner and str(actor.get("id") or "") == str(target.get("id") or ""):
        raise ValueError("You can't change your own switches.")
    if not owner and (str(target.get("role") or "") == "owner" or _is_hr(target)):
        raise ValueError("You can't change that person.")
    old = _old_states(target)
    states = dict(old)
    if starting:
        states = blank()
        for key, value in SETS[starting].items():
            states[key] = int(value)
    asked = requested or {}
    for key, value in asked.items():
        if key not in SWITCHES:
            raise ValueError("That switch is not valid.")
        number = _state(value)
        if number == 2 and key != "sheets" and key not in OWNER_YES:
            number = 1
        states[key] = number
    if owner:
        for key in OWNER_YES:
            if old.get(key) == 2 and states.get(key) != 0:
                states[key] = 2
    else:
        allowed = set(hr_items or [])
        for key in SWITCHES:
            before = int(old.get(key) or 0)
            after = int(states.get(key) or 0)
            if not _rose(key, before, after):
                continue
            if key == "hr":
                raise ValueError("Only an Owner can turn on managing people.")
            if key not in allowed:
                if starting and key not in asked:
                    raise ValueError("That starting set is more than you can give.")
                raise ValueError("That is not on your list.")
            if key in OWNER_YES:
                states[key] = 2
    if states["pay"] and not (states["approve"] and states["bills"]):
        raise ValueError("Pay needs approval and seeing bills.")
    if states["approve"] and not states["bills"]:
        raise ValueError("Approval needs seeing bills.")
    own = _own_limit(person_limit)
    if not limit_ok(company_limit, "" if own is None else own):
        raise ValueError("That limit is above the company limit.")
    if not owner:
        previous = target.get("pay_limit")
        if own is None:
            if previous not in (None, ""):
                raise ValueError("You can't raise a limit.")
        elif previous in (None, ""):
            raise ValueError("You can't raise a limit.")
        else:
            try:
                if isinstance(previous, bool):
                    raise ValueError("You can't raise a limit.")
                old_limit = int(previous)
            except (TypeError, ValueError):
                raise ValueError("You can't raise a limit.") from None
            if old_limit < 0:
                if own > 0:
                    raise ValueError("You can't raise a limit.")
            elif own > old_limit:
                raise ValueError("You can't raise a limit.")
    if not owner and states["hr"]:
        raise ValueError("Only an Owner can turn on managing people.")
    return states


def _is_hr(person: dict) -> bool:
    if str(person.get("role") or "") == "owner":
        return False
    try:
        return int((person.get("switches") or {}).get("hr") or 0) == 1
    except (TypeError, ValueError):
        return False


def see_kind(person: dict, kind: str, audience: str = "") -> bool:
    """A kind that is not named here is closed."""
    import rolegate

    if rolegate.owner_kept(kind, audience):
        return str(person.get("role") or "") == "owner"
    mapped = KIND_SWITCH.get(kind)
    if mapped is None:
        return False
    if mapped == "owner":
        return str(person.get("role") or "") == "owner"
    if mapped == "look":
        return True
    if mapped == "sheets":
        return may(person, "sheets")
    return may(person, mapped)


# Record kinds the desk already stores. Anything else is closed.
KIND_SWITCH = {
    "bill": "bills",
    "vendor": "bills",
    "receipt": "bills",
    "history": "bills",
    "file": "bills",
    "alert": "bills",
    "login": "logins",
    "report": "reports",
    "office": "sheets",
    "reconcile": "bank",
    "event": "calendar",
    "calendar_link": "calendar",
    "policy": "calendar",
    "contact": "look",
    "site": "look",
    "form": "look",
    "profile": "owner",
    "customize": "owner",
    "note": "owner",
    "po_draft": "drafts",
    "helper": "owner",
    "connection": "owner",
    "helper_job": "owner",
    "meeting": "owner",
}


def route_of(method: str, path: str) -> str:
    """One switch, owner, everyone, or closed. A route that is not named is closed."""
    import rolegate

    key = (str(method or "").upper(), path)
    kind = rolegate.TABLE.get(key)
    if kind is None:
        return "closed"
    if kind in {rolegate.PUBLIC, rolegate.ONBOARD, rolegate.DEVICE, rolegate.PARTNER}:
        return "everyone"
    if kind in {rolegate.OWNER, rolegate.OFFICE, rolegate.CAP, rolegate.ADMIN, rolegate.PREVIEW}:
        return "owner"
    if kind == rolegate.CONTACT:
        return "contacts"
    if kind == rolegate.REPORT:
        return "reports"
    if kind == rolegate.DESK:
        return DESK_SWITCH.get(key, "closed")
    return "closed"


# Every desk route is named. A missing one is closed for a person on switches.
DESK_SWITCH = {
    ("GET", "/api/desk"): "everyone",
    ("GET", "/api/desk/changes"): "everyone",
    ("GET", "/api/records"): "everyone",
    ("POST", "/api/records"): "everyone",
    ("PUT", "/api/records/{rec_id}"): "everyone",
    ("DELETE", "/api/records/{rec_id}"): "everyone",
    ("GET", "/api/messages"): "everyone",
    ("POST", "/api/messages"): "everyone",
    ("PUT", "/api/messages/{mid}"): "everyone",
    ("DELETE", "/api/messages/{mid}"): "everyone",
    ("POST", "/api/settings/notifications"): "everyone",
    ("POST", "/api/bills/{rec_id}/act"): "everyone",
    ("POST", "/api/bills/{rec_id}/throw"): "drafts",
    ("POST", "/api/bills/seen"): "drafts",
    ("GET", "/api/team"): "everyone",
    ("GET", "/api/activity"): "everyone",
    ("POST", "/api/activity"): "everyone",
    ("GET", "/api/alerts/security"): "everyone",
    ("POST", "/api/alerts/security/{alert_id}"): "everyone",
    ("POST", "/api/settings/briefing-mute"): "everyone",
    ("GET", "/api/reports/schedules"): "reports",
    ("POST", "/api/ask"): "everyone",
    ("POST", "/api/read"): "drafts",
    ("GET", "/api/ai-jobs/open"): "everyone",
    ("GET", "/api/ai-jobs/{job_id}"): "everyone",
    ("POST", "/api/ai-jobs/{job_id}/saved"): "everyone",
    ("POST", "/api/briefing/summary"): "everyone",
    ("GET", "/api/anchors"): "everyone",
    ("POST", "/api/anchors"): "owner",
    ("POST", "/api/calendar/fetch"): "calendar",
    ("POST", "/api/calendar/read"): "calendar",
    ("POST", "/api/calendar/ics"): "calendar",
    ("POST", "/api/when/read"): "calendar",
    ("POST", "/api/settings/lock"): "everyone",
    ("GET", "/api/browser"): "everyone",
    ("GET", "/api/autoapprove"): "approve",
    ("POST", "/api/bills/{rec_id}/auto"): "approve",
    ("POST", "/api/autopay/check"): "pay",
    ("POST", "/api/autopay/remind"): "pay",
    ("GET", "/api/ai/budget"): "everyone",
    ("POST", "/api/push/subscribe"): "everyone",
    ("POST", "/api/reminders"): "everyone",
    ("POST", "/api/forms/start"): "everyone",
    ("GET", "/api/forms/open"): "everyone",
    ("GET", "/api/forms/{form_id}"): "everyone",
    ("POST", "/api/forms/{form_id}/answers"): "everyone",
    ("POST", "/api/forms/{form_id}/submit"): "everyone",
    ("POST", "/api/forms/{form_id}/cancel"): "everyone",
    ("GET", "/api/logins/policy"): "logins",
    ("POST", "/api/logins/{login_id}/show"): "logins",
    ("GET", "/api/runs"): "bills",
    ("POST", "/api/runs"): "pay",
    ("POST", "/api/runs/check"): "pay",
    ("GET", "/api/runs/{run_id}"): "bills",
    ("POST", "/api/runs/{run_id}/code"): "pay",
    ("POST", "/api/runs/{run_id}/confirm"): "pay",
    ("POST", "/api/runs/{run_id}/cancel"): "pay",
    ("POST", "/api/runs/{run_id}/stop"): "pay",
    ("GET", "/api/agents/inbox"): "bills",
    ("POST", "/api/agents/bills/{bill_id}/source"): "bills",
    ("GET", "/api/drawers"): "everyone",
    ("GET", "/api/papers/text"): "everyone",
    ("GET", "/api/papers"): "everyone",
    ("POST", "/api/papers"): "everyone",
    ("PUT", "/api/papers/{paper_id}/pieces/{part}/{n}"): "everyone",
    ("GET", "/api/papers/{paper_id}/progress"): "everyone",
    ("GET", "/api/papers/{paper_id}/content"): "everyone",
    ("POST", "/api/papers/{paper_id}/finish"): "everyone",
    ("PUT", "/api/papers/{paper_id}/text"): "everyone",
    ("GET", "/api/hurry"): "everyone",
    ("GET", "/api/codes"): "everyone",
    ("POST", "/api/codes/{code_id}/show"): "everyone",
    ("POST", "/api/members/invite"): "hr",
    ("POST", "/api/members/{member_id}/switches"): "hr",
    ("POST", "/api/members/{member_id}/lockout"): "hr",
}


def money_hidden(action: str, *, bills: bool, logins: bool) -> bool:
    text = str(action or "")
    if not bills and (text in MONEY_ACTIONS or text.startswith("bill_")):
        return True
    if not logins and text in {"password shown", "login_policy", "code shown"}:
        return True
    return False
