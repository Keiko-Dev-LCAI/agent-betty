"""When a saved report is due. The server never sees the report body.

The push is one fixed sentence. The browser builds the rows after unlock.
"""

from __future__ import annotations

from datetime import datetime

import clock

REPORT_TEXT = "Agent Betty: your report is ready."


def due_stamp(now: datetime, tz_name: str, kind: str, hhmm: str, weekday, month_day, last_sent: str):
    """Local occurrence key YYYY-MM-DDTHH:MM, or None when nothing should be sent."""
    kind = str(kind or "off")
    if kind not in ("daily", "weekly", "monthly"):
        return None
    local = clock.local_now(now, tz_name, strict=True)
    if local is None:
        return None
    try:
        text = clock.require_hhmm(hhmm or "")
    except ValueError:
        return None
    hour, minute = int(text[:2]), int(text[3:])
    if (local.hour, local.minute) < (hour, minute):
        return None
    if kind == "weekly":
        try:
            want = int(weekday)
        except (TypeError, ValueError):
            return None
        if isinstance(weekday, bool) or want < 0 or want > 6 or local.weekday() != want:
            return None
    if kind == "monthly":
        try:
            want = int(month_day)
        except (TypeError, ValueError):
            return None
        if isinstance(month_day, bool) or want < 1 or want > 31:
            return None
        if local.day != clock.month_day(local.year, local.month, want).day:
            return None
    key = f"{local.date().isoformat()}T{hour:02d}:{minute:02d}"
    if (last_sent or "") == key:
        return None
    return key
