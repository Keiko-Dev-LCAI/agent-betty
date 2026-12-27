"""When the shared browser should stay awake. This module does not call the network."""

from datetime import datetime
from zoneinfo import ZoneInfo

from dates import require_hhmm, require_zone

IDLE_CHOICES = (5, 15, 30, 60, 120, 240, 480)
WEEKDAYS = (1, 2, 3, 4, 5)


def choice(value, default=5) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    if isinstance(value, bool) or number not in IDLE_CHOICES:
        return default
    return number


def clamp_choice(value, maximum, default=5) -> int:
    allowed = [item for item in IDLE_CHOICES if item <= maximum]
    if not allowed:
        allowed = [default if default in IDLE_CHOICES else 5]
    picked = choice(value, allowed[0])
    if picked in allowed:
        return picked
    return allowed[-1]


def _hhmm(value: str) -> bool:
    if len(value) != 5 or value[2] != ":":
        return False
    hour, minute = value.split(":", 1)
    if not (hour.isdigit() and minute.isdigit()):
        return False
    return 0 <= int(hour) <= 23 and 0 <= int(minute) <= 59


def _minutes(value: str) -> int:
    hour, minute = value.split(":", 1)
    return int(hour) * 60 + int(minute)


def parse_keep(raw) -> dict:
    raw = raw if isinstance(raw, dict) else {}
    mode = str(raw.get("mode") or "off")
    if mode not in {"off", "hours", "always"}:
        mode = "off"
    days = []
    incoming = raw.get("days")
    if isinstance(incoming, list):
        for item in incoming:
            try:
                number = int(item)
            except (TypeError, ValueError):
                continue
            if 1 <= number <= 7 and number not in days:
                days.append(number)
    if not days:
        days = list(WEEKDAYS)
    start = str(raw.get("start") or "09:00")
    end = str(raw.get("end") or "17:00")
    if not _hhmm(start):
        start = "09:00"
    if not _hhmm(end):
        end = "17:00"
    zone = str(raw.get("tz") or "UTC")
    try:
        ZoneInfo(zone)
    except Exception:
        zone = "UTC"
    return {"mode": mode, "days": days, "start": start, "end": end, "tz": zone}


def validate_keep(raw) -> dict:
    """The save path. A bad start, end, or zone names that field. Reading stays lenient."""
    raw = raw if isinstance(raw, dict) else {}
    start = require_hhmm(raw.get("start"), "start")
    end = require_hhmm(raw.get("end"), "end")
    zone = require_zone(raw.get("tz"))
    cleaned = parse_keep(raw)
    cleaned["start"] = start
    cleaned["end"] = end
    cleaned["tz"] = zone
    return cleaned


def in_window(settings: dict, now: datetime) -> bool:
    mode = settings.get("mode") or "off"
    if mode == "off":
        return False
    if mode == "always":
        return True
    zone = settings.get("tz") or "UTC"
    try:
        local = now.astimezone(ZoneInfo(zone))
    except Exception:
        local = now.astimezone(ZoneInfo("UTC"))
    if local.isoweekday() not in set(settings.get("days") or []):
        return False
    minutes = local.hour * 60 + local.minute
    start = _minutes(settings.get("start") or "09:00")
    end = _minutes(settings.get("end") or "17:00")
    if start == end:
        return False
    if start < end:
        return start <= minutes < end
    return minutes >= start or minutes < end


def any_awake(rows, now: datetime) -> bool:
    for raw in rows:
        if in_window(parse_keep(raw), now):
            return True
    return False
