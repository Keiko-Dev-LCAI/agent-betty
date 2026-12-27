"""The only place that constructs a Lightchain client.

Every live model call takes its demo job slot and its LCAI budget here.
Ask, office, summaries, forms, pay steps, model checks, and A2A reads
all use take() and open_client(). Tests may construct Lightchain themselves.
"""

from __future__ import annotations

import contextvars
import time
from contextlib import contextmanager

import quota

_backup_kind: contextvars.ContextVar[str] = contextvars.ContextVar("ab_backup_kind", default="")
_backup_ip: contextvars.ContextVar[str] = contextvars.ContextVar("ab_backup_ip", default="")


@contextmanager
def backup_slot(kind: str, ip: str = ""):
    """The model call inside this block may take one more job slot for its backup."""
    kind_token = _backup_kind.set(str(kind or ""))
    ip_token = _backup_ip.set(str(ip or ""))
    try:
        yield
    finally:
        _backup_kind.reset(kind_token)
        _backup_ip.reset(ip_token)


def current_backup() -> tuple[str, str]:
    return _backup_kind.get(), _backup_ip.get()


def caps(box) -> dict:
    """The demo caps, including a number the owner saved on the caps page."""

    def stored(key: str, default: int) -> int:
        value = box.db.get_setting(key)
        if value is not None and str(value).isdigit():
            return int(value)
        return int(default)

    return {
        "public_job": stored("public_job_cap", box.demo_job_cap),
        "public_ask": stored("public_ask_cap", box.demo_ask_cap),
        "public_lcai": stored("public_lcai_cap", box.demo_lcai_cap),
        "tester_job": stored("tester_job_cap", box.tester_job_cap),
        "tester_lcai": stored("tester_lcai_cap", box.tester_lcai_cap),
        "summary": int(box.demo_summary_cap),
        "form": int(box.demo_form_cap),
        "pay": int(box.demo_pay_cap),
        "pay_test": int(quota.PAY_TEST_RUNS),
        "runs": int(box.demo_runs_cap),
        "partner_read": int(getattr(box, "partner_read_cap", getattr(box, "demo_job_cap", 60))),
        "reserved": int(getattr(box, "demo_reserved", 12)),
        "ip_job": int(getattr(box, "demo_ip_cap", 8)),
    }


def budget_kind(box, wallet: str) -> str:
    lowered = (wallet or "").strip().lower()
    admins = {str(item or "").strip().lower() for item in (getattr(box, "demo_admins", ()) or ())}
    listed = bool(lowered) and (box.db.is_tester(lowered) or lowered in admins)
    return quota.budget_for(box.owner_wallet, listed, lowered)


# These kinds spend the shared live job allowance. A practice run does not.
_LIVE_KINDS = {"ask", "office", "pay", "pay_test", "model", "key"}


def take(box, wallet: str, kind: str, ip: str = "") -> tuple[str, dict | None]:
    """Reserve one counted use. An empty reason means the slot was taken.

    Practice mode never takes a live job slot. A partner read is not one of
    those slots: it uses that partner's own daily budget. A public visitor
    also takes one slot for their network. The owner, a tester, and a demo
    admin do not use the public slice.
    """
    if kind in _LIVE_KINDS and getattr(box, "ai_mode", "") == "mock":
        return "", None
    return quota.reserve(
        box.db, box.mode, box.owner_wallet, wallet, kind, caps(box), ip,
        getattr(box, "demo_admins", ()) or (),
    )


def take_many(box, wallet: str, kind: str, count: int, ip: str = "") -> tuple[str, list]:
    """Reserve several uses of one kind, or nothing. An empty reason means all of them were taken."""
    if kind in _LIVE_KINDS and getattr(box, "ai_mode", "") == "mock":
        return "", []
    return quota.reserve_many(
        box.db, box.mode, box.owner_wallet, wallet, kind, caps(box), count, ip,
        getattr(box, "demo_admins", ()) or (),
    )


def fresh_live_ids(box):
    """Model ids from the list cached in the last hour. None means it was not checked."""
    rows = getattr(box, "model_cache", None)
    at = float(getattr(box, "model_cache_at", 0) or 0)
    if not rows or time.time() - at >= 3600:
        return None
    found = []
    for row in rows:
        if isinstance(row, dict):
            name = str(row.get("id") or "").strip()
        else:
            name = str(row or "").strip()
        if name:
            found.append(name)
    return found


def fresh_live_fees(box):
    """Fees from the list cached in the last hour. None means it was not checked."""
    rows = getattr(box, "model_cache", None)
    at = float(getattr(box, "model_cache_at", 0) or 0)
    if not rows or time.time() - at >= 3600:
        return None
    fees = {}
    for row in rows:
        if isinstance(row, dict):
            name = str(row.get("id") or "").strip()
            if name:
                fees[name] = row.get("fee")
        else:
            name = str(row or "").strip()
            if name:
                fees[name] = None
    return fees


def open_client(box, models: dict | None = None, wallet: str = "", company: str = ""):
    """Pay steps and A2A reads. Mock never calls Lightchain, even when a key is set."""
    if getattr(box, "ai_mode", "") == "mock":
        from practice_ai import PracticeAI
        return PracticeAI()
    from budget import DemoBudget, LocalSpend
    from lightchain import CALL_TIMEOUT, Lightchain

    inner = Lightchain(box.base_url, box.api_key, models or box.models, timeout=CALL_TIMEOUT)
    inner.company = str(company or "")
    inner.pay_tested = list(getattr(box, "pay_tested", None) or [])
    inner.live_ids = fresh_live_ids(box)
    inner.live_fees = fresh_live_fees(box)
    if box.mode == "demo":
        chosen = caps(box)
        if budget_kind(box, wallet) == "tester":
            budget = DemoBudget(inner, box.db, chosen["tester_lcai"], table="tester_lcai")
        else:
            budget = DemoBudget(inner, box.db, chosen["public_lcai"])

        def take_slot() -> bool:
            kind, ip = current_backup()
            if not kind:
                return True
            reason, _hold = take(box, wallet, kind, ip)
            return reason == ""

        budget.take_slot = take_slot
        return budget
    return LocalSpend(inner, box.db)
