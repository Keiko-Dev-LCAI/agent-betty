"""Calendar dates for Ask Betty.

Today is the local date the caller already computed. A week is Monday through
Sunday unless week_start says otherwise. Next week is the following Monday
through Sunday. The nth weekday on a day-count is counted from tomorrow.
"""

from __future__ import annotations

import re
from datetime import date, datetime

import clock


def clean_tz(value: str) -> str:
    return clock.clean_tz(value)


def require_hhmm(value, field: str) -> str:
    """Refuse a clock time that is not HH:MM. Readers of stored rows stay lenient."""
    return clock.require_hhmm(value, field)


def require_zone(value) -> str:
    """Refuse a zone that is not a real IANA name. Readers of stored rows stay lenient."""
    return clock.require_zone(value)


# Demo job, ask, pay, and LCAI counters share this one midnight.
CAP_ZONE = "America/New_York"


def today_in_zone(tz: str, now: datetime | None = None) -> date:
    """The calendar day in this timezone. A naive clock is read as UTC, then shifted."""
    return clock.today_in_zone(tz, now)


def cap_day(now: datetime | None = None, tz: str = "") -> str:
    """The calendar day every cap uses. A business zone wins when the caller has one."""
    return today_in_zone(tz or CAP_ZONE, now).isoformat()


def clean_today(value, now: datetime | None = None, tz: str = "UTC") -> date:
    """The browser's today, when it is close to today in the business timezone."""
    server_day = today_in_zone(tz, now)
    text = str(value or "").strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return server_day
    try:
        day = date.fromisoformat(text)
    except ValueError:
        return server_day
    if abs((day - server_day).days) > 2:
        return server_day
    return day


_WEEKDAYS = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}
_UNITS = {"day", "week", "month", "year"}
_EDGES = {"", "start", "end"}
_SIDES = {"", "past", "future"}
_DOW = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_MON = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_DOW_FULL = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
_MON_FULL = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)


def _whole(value, default: int = 0) -> int:
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        raise ValueError("bad number")
    if isinstance(value, int):
        return value
    if isinstance(value, str) and re.fullmatch(r"-?\d+", value.strip()):
        return int(value.strip())
    raise ValueError("bad number")


def _token(value, allowed: set[str]) -> str:
    text = str(value or "").strip().lower()
    if text in allowed:
        return text
    return ""


def _weekday_token(value) -> str:
    text = str(value or "").strip().lower()
    if not text:
        return ""
    if len(text) > 3:
        text = text[:3]
    if text in _WEEKDAYS:
        return text
    raise ValueError("bad weekday")


def _shift_month(year: int, month: int, count: int) -> tuple[int, int]:
    index = year * 12 + (month - 1) + count
    if index < 12:
        raise ValueError("bad month")
    return index // 12, index % 12 + 1


def _month_end(year: int, month: int) -> date:
    return clock.month_day(year, month, 31)


def _week_start_on(day: date, week_start: str) -> date:
    want = _WEEKDAYS[week_start]
    return clock.add_days(day, -((day.weekday() - want) % 7))


def _add_days(day: date, count: int) -> date:
    return clock.add_days(day, count)


def _named_month_year(today: date, month: int, year: int, side: str) -> int:
    """A named month with no year follows the question's side. Empty side stays on the next one."""
    if year:
        return year
    if side == "past":
        return today.year if month <= today.month else today.year - 1
    if side == "future":
        return today.year if month >= today.month else today.year + 1
    base_year = today.year
    if month < today.month:
        base_year += 1
    return base_year


def _window(unit: str, count: int, month: int, year: int, today: date, week_start: str, side: str = "") -> tuple[date, date]:
    if unit == "day":
        day = _add_days(today, count)
        return day, day
    if unit == "week":
        start = _add_days(_week_start_on(today, week_start), 7 * count)
        return start, _add_days(start, 6)
    if unit == "month":
        if month:
            base_year = _named_month_year(today, month, year, side)
            y, m = _shift_month(base_year, month, count)
        else:
            base_year = year or today.year
            y, m = _shift_month(base_year, today.month, count)
        return date(y, m, 1), _month_end(y, m)
    base = year or today.year
    y = base + count
    return date(y, 1, 1), date(y, 12, 31)


def _next_annual(today: date, month: int, dom: int) -> date | None:
    for year in range(today.year, today.year + 9):
        try:
            candidate = date(year, month, dom)
        except ValueError:
            continue
        if candidate >= today:
            return candidate
    return None


def _dom_on_or_after(anchor: date, dom: int) -> date | None:
    year, month = anchor.year, anchor.month
    for _ in range(36):
        try:
            candidate = date(year, month, dom)
        except ValueError:
            candidate = None
        if candidate is not None and candidate >= anchor:
            return candidate
        year, month = _shift_month(year, month, 1)
    return None


def _nth_from_today(today: date, weekday: str, nth: int) -> date | None:
    """nth > 0 counts forward from tomorrow. nth < 0 counts back from yesterday."""
    target = _WEEKDAYS[weekday]
    if nth > 0:
        start = _add_days(today, 1)
        delta = (target - start.weekday()) % 7
        return _add_days(start, delta + 7 * (nth - 1))
    if nth < 0:
        start = _add_days(today, -1)
        delta = (start.weekday() - target) % 7
        return _add_days(start, -(delta + 7 * (-nth - 1)))
    return None


def _nth_in_span(start: date, end: date, weekday: str, nth: int) -> date | None:
    target = _WEEKDAYS[weekday]
    if nth > 0:
        delta = (target - start.weekday()) % 7
        day = _add_days(start, delta + 7 * (nth - 1))
        if day <= end:
            return day
        return None
    if nth < 0:
        delta = (end.weekday() - target) % 7
        day = _add_days(end, -(delta + 7 * (-nth - 1)))
        if day >= start:
            return day
        return None
    return None


def _dom_in_span(start: date, end: date, dom: int, nth: int) -> date | None:
    found = []
    year, month = start.year, start.month
    while True:
        try:
            candidate = date(year, month, dom)
        except ValueError:
            candidate = None
        if candidate is not None and start <= candidate <= end:
            found.append(candidate)
        if (year, month) >= (end.year, end.month):
            break
        year, month = _shift_month(year, month, 1)
    if not found:
        return None
    pick = 1 if nth == 0 else nth
    if pick == -1:
        return found[-1]
    if pick > 0 and pick <= len(found):
        return found[pick - 1]
    return None


def _fields(when: dict) -> tuple | None:
    try:
        unit = _token(when.get("unit") or "day", _UNITS)
        if not unit and str(when.get("unit") or "day").strip().lower() not in _UNITS:
            return None
        if not unit:
            unit = "day"
        count = _whole(when.get("count"))
        nth = _whole(when.get("nth"))
        dom = _whole(when.get("day_of_month"))
        month = _whole(when.get("month"))
        year = _whole(when.get("year"))
        plus = _whole(when.get("plus_days"))
        weekday = _weekday_token(when.get("weekday"))
        edge = str(when.get("edge") or "").strip().lower()
        side = str(when.get("side") or "").strip().lower()
    except (TypeError, ValueError, OverflowError):
        return None
    if edge not in _EDGES:
        return None
    if side not in _SIDES:
        side = ""
    if month and not 1 <= month <= 12:
        return None
    if dom and not 1 <= dom <= 31:
        return None
    if year and year < 1:
        return None
    return unit, count, nth, dom, month, year, plus, weekday, edge, side


def _shift_span(span: tuple[date, date], plus: int) -> tuple[date, date] | None:
    try:
        return _add_days(span[0], plus), _add_days(span[1], plus)
    except (OverflowError, ValueError, OSError):
        return None


def _point(when: dict, today: date, week_start: str) -> tuple[date, date] | None:
    fields = _fields(when)
    if fields is None:
        return None
    unit, count, nth, dom, month, year, plus, weekday, edge, side = fields
    try:
        if unit == "day" and month and dom:
            if year:
                try:
                    day = date(year, month, dom)
                except ValueError:
                    return None
            else:
                day = _next_annual(today, month, dom)
                if day is None:
                    return None
            return _shift_span((day, day), plus)
        if nth and weekday and not dom and not month and unit == "day" and not edge:
            day = _nth_from_today(today, weekday, nth)
            if day is None:
                return None
            return _shift_span((day, day), plus)
        start, end = _window(unit, count, month, year, today, week_start, side)
        if dom and unit == "day":
            chosen = _dom_on_or_after(start, dom)
            span = None if chosen is None else (chosen, chosen)
        elif weekday:
            if unit == "week" and nth == 0:
                chosen = _nth_in_span(start, end, weekday, 1)
            elif unit == "day" and nth == 0:
                delta = (_WEEKDAYS[weekday] - start.weekday()) % 7
                chosen = _add_days(start, delta)
            elif nth == 0:
                chosen = None
            else:
                chosen = _nth_in_span(start, end, weekday, nth)
            span = None if chosen is None else (chosen, chosen)
        elif edge == "start":
            span = (start, start)
        elif edge == "end":
            span = (end, end)
        else:
            span = (start, end)
        if span is None:
            return None
        return _shift_span(span, plus)
    except (OverflowError, ValueError, OSError):
        return None


def _period(point, today: date, week_start: str) -> tuple[date, date] | None:
    if not isinstance(point, dict):
        return None
    fields = _fields(point)
    if fields is None:
        return None
    unit, count, _nth, _dom, month, year, plus, _weekday, _edge, side = fields
    try:
        span = _window(unit, count, month, year, today, week_start, side)
    except (OverflowError, ValueError, OSError):
        return None
    return _shift_span(span, plus)


def resolve(when, today, tz, week_start: str = "mon") -> tuple[date, date] | None:
    """Inclusive start and end. tz is the zone today came from. None when it is not a real span."""
    del tz
    if type(today) is not date:
        return None
    if week_start not in _WEEKDAYS:
        return None
    if not isinstance(when, dict):
        return None
    if "from" in when or "to" in when:
        if "from" not in when or "to" not in when:
            return None
        left = resolve(when.get("from"), today, "", week_start)
        right = resolve(when.get("to"), today, "", week_start)
        if left is None or right is None:
            return None
        return min(left[0], right[0]), max(left[1], right[1])
    if "period" in when:
        return _period(when.get("period"), today, week_start)
    return _point(when, today, week_start)


def range_label(start: date, end: date) -> str:
    """Mon Dec 21 – Sun Dec 27. One day is just that day."""
    def one(day: date) -> str:
        return f"{_DOW[day.weekday()]} {_MON[day.month - 1]} {day.day}"

    if start == end:
        return one(start)
    return f"{one(start)} – {one(end)}"


def long_date(day: date) -> str:
    return f"{_DOW_FULL[day.weekday()]}, {_MON_FULL[day.month - 1]} {day.day}, {day.year}"


def short_weekday(day: date) -> str:
    return f"{_DOW[day.weekday()]} {_MON[day.month - 1]} {day.day}"
