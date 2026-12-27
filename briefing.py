"""Morning briefing schedule and the written-summary prompt.

The server cannot read bills. Push text is one fixed sentence.
A written summary is built only from vendor, amount, due, and title.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime

import clock

BODY = "Your Betty Briefing is ready"
log = logging.getLogger("agentbetty")


def safe_video_url(raw: str) -> str:
    text = (raw or "").strip()
    if not text:
        return ""
    lower = text.lower()
    if lower.startswith(("javascript:", "data:", "http://", "file:")):
        log.warning("BETTY_VIDEO_URL ignored")
        return ""
    if text.startswith("/") and not text.startswith("//") and ".." not in text and lower.endswith(".mp4"):
        return text
    if lower.startswith("https://") and " " not in text and "\\" not in text:
        return text
    log.warning("BETTY_VIDEO_URL ignored")
    return ""


def briefing_due(now: datetime, tz_name: str, hhmm: str, days: str, last_sent: str) -> str | None:
    """Local date when a morning push should go out, or None."""
    local = clock.local_now(now, tz_name)
    if local is None:
        return None
    if (days or "weekdays") != "every" and local.weekday() >= 5:
        return None
    try:
        text = clock.require_hhmm(hhmm or "")
    except ValueError:
        return None
    hour, minute = int(text[:2]), int(text[3:])
    if (local.hour, local.minute) < (hour, minute):
        return None
    stamp = local.date().isoformat()
    if (last_sent or "") == stamp:
        return None
    return stamp


def briefing_plan(biz: dict, members: list, subs: list, now: datetime) -> dict | None:
    if not int(biz.get("briefing_on") or 0):
        return None
    due = briefing_due(
        now,
        str(biz.get("briefing_tz") or "UTC"),
        str(biz.get("briefing_time") or "08:00"),
        str(biz.get("briefing_days") or "weekdays"),
        str(biz.get("briefing_last") or ""),
    )
    if not due:
        return None
    skipped = set()
    for member in members or []:
        wallet = str(member.get("wallet") or "").lower()
        if not wallet:
            continue
        if int(member.get("briefing_mute") or 0):
            skipped.add(wallet)
        if "status" in member and str(member.get("status") or "") != "active":
            skipped.add(wallet)
    wallets = []
    for sub in subs or []:
        wallet = str(sub.get("wallet") or "").lower()
        if wallet and wallet not in skipped and wallet not in wallets:
            wallets.append(wallet)
    return {"date": due, "body": BODY, "wallets": wallets}


def _plain(value) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()[:120]


def summary_messages(items) -> list[dict]:
    """One user message. Only vendor, amount, due, and title are copied."""
    lines = []
    for item in items or []:
        if not isinstance(item, dict):
            continue
        lines.append(" | ".join([
            _plain(item.get("vendor")),
            _plain(item.get("amount")),
            _plain(item.get("due")),
            _plain(item.get("title")),
        ]))
    import automodel
    import promptbudget
    lead = "Write one short sentence for a bill desk briefing. Use only these lines. Not financial or tax advice."
    models = automodel.order("chat", "auto")[:2]
    budget = promptbudget.input_budget(models, 120)
    body = promptbudget.fit_lines([lead, *lines[:40]], budget)
    return [{"role": "user", "content": body}]
