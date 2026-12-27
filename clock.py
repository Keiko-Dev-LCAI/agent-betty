"""One clock. A moment is UTC. A due date stays a calendar date. Repeats run in the business zone."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from dateutil.rrule import DAILY, MONTHLY, WEEKLY, YEARLY, rrule

PAY_BY_DEFAULT = 3
PAY_BY_MIN = 0
PAY_BY_MAX = 10
_FREQ = {"daily": DAILY, "weekly": WEEKLY, "monthly": MONTHLY, "yearly": YEARLY}
_WALK_CAP = 20000


def zone(name: str) -> ZoneInfo:
    """A real IANA name. A blank or unknown name is refused."""
    text = str(name or "")
    if not text or text != text.strip() or any(ch.isspace() for ch in text) or len(text) > 64:
        raise ValueError("tz")
    try:
        return ZoneInfo(text)
    except Exception as exc:
        raise ValueError("tz") from exc


def require_zone(value) -> str:
    """Refuse a zone that is not a real IANA name."""
    if not isinstance(value, str):
        raise ValueError("tz")
    zone(value)
    return value


def clean_tz(value: str) -> str:
    """A stored or borrowed zone. A blank or unknown name is UTC."""
    name = str(value or "").strip()
    if not name or len(name) > 64 or any(ch.isspace() for ch in name):
        return "UTC"
    try:
        ZoneInfo(name)
    except Exception:
        return "UTC"
    return name


def lenient_zone(value: str) -> ZoneInfo:
    return ZoneInfo(clean_tz(value))


def zone_or_none(value: str) -> ZoneInfo | None:
    """Blank becomes UTC. An unknown name is refused with None."""
    name = str(value or "UTC")
    if name != name.strip() or any(ch.isspace() for ch in name) or len(name) > 64:
        return None
    try:
        return ZoneInfo(name)
    except Exception:
        return None


def require_hhmm(value, field: str = "time") -> str:
    """Refuse a clock time that is not HH:MM."""
    if not isinstance(value, str) or value != value.strip() or any(ch.isspace() for ch in value):
        raise ValueError(field)
    if len(value) != 5 or value[2] != ":":
        raise ValueError(field)
    hour, minute = value.split(":", 1)
    if len(hour) != 2 or len(minute) != 2 or not hour.isdigit() or not minute.isdigit():
        raise ValueError(field)
    if not (0 <= int(hour) <= 23 and 0 <= int(minute) <= 59):
        raise ValueError(field)
    return value


def moment_utc(when: datetime) -> str:
    """ISO 8601 with Z. A naive value is read as UTC."""
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    utc = when.astimezone(timezone.utc).replace(microsecond=0)
    return utc.strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_moment(value: str) -> datetime:
    """Read a stored moment. Only Z or an explicit offset is accepted."""
    text = str(value or "").strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        raise ValueError("moment")
    return parsed.astimezone(timezone.utc)


def local_now(now: datetime, tz_name: str, *, strict: bool = False) -> datetime | None:
    """The same moment in the business zone. A bad zone is UTC, or None when strict."""
    place = zone_or_none(tz_name)
    if place is None:
        if strict:
            return None
        place = ZoneInfo("UTC")
    moment = now if now.tzinfo else now.replace(tzinfo=timezone.utc)
    return moment.astimezone(place)


def local_parts(moment: datetime, tz_name: str) -> tuple[date, int, int]:
    """Calendar date and clock time in the business zone. No fixed offset is stored."""
    local = parse_moment(moment_utc(moment)).astimezone(zone(tz_name))
    return local.date(), local.hour, local.minute


def today_in_zone(tz: str, now: datetime | None = None) -> date:
    """The calendar day in this timezone. A naive clock is read as UTC, then shifted."""
    place = lenient_zone(tz)
    moment = now or datetime.now(place)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(place).date()


def local_epoch(day: date, hour: int, minute: int, tz_name: str) -> float:
    """Seconds for a clock time on that civil date in the business time zone.

    A time that comes twice uses the earlier instant. A time that does not
    exist keeps the offset from before the jump, so 02:30 in a one-hour gap
    is the same moment as 03:30. The page clock uses this same choice.
    """
    place = lenient_zone(tz_name)
    hour = min(23, max(0, int(hour)))
    minute = min(59, max(0, int(minute)))
    moment = datetime(day.year, day.month, day.day, hour, minute, tzinfo=place)
    return moment.timestamp()


def parse_civil(value) -> date | None:
    text = str(value or "")[:10]
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def add_days(day: date, count: int) -> date:
    return day + timedelta(days=int(count))


def month_day(year: int, month: int, day: int) -> date:
    """Day 31 in a short month is that month's last day. It does not walk into the next month."""
    if month < 1 or month > 12 or day < 1 or day > 31:
        raise ValueError("day")
    if month == 12:
        following = date(year + 1, 1, 1)
    else:
        following = date(year, month + 1, 1)
    last = following - timedelta(days=1)
    return date(year, month, min(day, last.day))


def add_months(day: date, months: int) -> date:
    """The same day-of-month, clipped to the last day. The clip uses the original day."""
    index = day.month - 1 + int(months)
    year = day.year + index // 12
    month = index % 12 + 1
    return month_day(year, month, day.day)


def clamp_lead(days) -> int:
    if isinstance(days, bool) or isinstance(days, float):
        return PAY_BY_DEFAULT
    try:
        number = int(days)
    except (TypeError, ValueError):
        return PAY_BY_DEFAULT
    return max(PAY_BY_MIN, min(PAY_BY_MAX, number))


def pay_by(due: date, lead_days) -> date:
    """Due date minus N days. A Saturday or Sunday moves to the Friday before."""
    day = due - timedelta(days=clamp_lead(lead_days))
    while day.weekday() >= 5:
        day -= timedelta(days=1)
    return day


def _repeat_cap(until: date | None, window_from: date | None, limit) -> int:
    if window_from is not None:
        return 4000
    if until is not None:
        return _WALK_CAP
    if isinstance(limit, int) and not isinstance(limit, bool) and limit > 0:
        return min(_WALK_CAP, limit)
    return 20


def expand_repeat(start: date, repeat: str, until: date | None = None, limit: int = 20, interval: int = 1, window_from: date | None = None) -> list[date]:
    """Occurrences from the original start. A window lists every hit inside it.

    An until date ends the list. There is no 20-occurrence ceiling on that span.
    A caller who passes no until still gets the limit they asked for, or 20.
    """
    kind = str(repeat or "none").lower()
    if kind not in _FREQ:
        return [start]
    step = max(1, min(99, int(interval) if isinstance(interval, int) and not isinstance(interval, bool) else 1))
    cap = _repeat_cap(until, window_from, limit)
    anchor = date(start.year, start.month, 1) if kind in {"monthly", "yearly"} else start
    rule = rrule(_FREQ[kind], dtstart=anchor, interval=step)
    out = []
    walked = 0
    for stamp in rule:
        walked += 1
        if walked > _WALK_CAP:
            break
        cursor = stamp.date() if isinstance(stamp, datetime) else stamp
        if kind in {"monthly", "yearly"}:
            cursor = month_day(cursor.year, cursor.month, start.day)
            if cursor < start:
                continue
        if until is not None and cursor > until:
            break
        if window_from is not None and cursor < window_from:
            continue
        out.append(cursor)
        if len(out) >= cap:
            break
    return out


def monthly_at(start: date, day: int, hhmm: str, tz_name: str, count: int) -> list[str]:
    """count moments of 'day at hhmm' in the business zone, as UTC. Short months use the last day."""
    if count < 1:
        return []
    text = require_hhmm(hhmm)
    hour, minute = int(text[:2]), int(text[3:])
    place = zone(tz_name)
    anchor = datetime(start.year, start.month, 1, hour, minute, tzinfo=place)
    found = []
    for stamp in rrule(MONTHLY, dtstart=anchor, count=count):
        local_day = month_day(stamp.year, stamp.month, day)
        local = datetime(local_day.year, local_day.month, local_day.day, hour, minute, tzinfo=place)
        found.append(moment_utc(local))
    return found
