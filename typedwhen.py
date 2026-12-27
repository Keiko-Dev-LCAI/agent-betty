"""Resolve one typed moment. dateparser reads a written date.

One rules layer covers the relative forms dateparser does not settle:
the weekday after next, the end of a month or quarter, and a count of weeks.
A second reading is only the other meaning of an ambiguous phrase.
"""

from __future__ import annotations

import re
from datetime import date, datetime

import clock
import dates

_WEEKDAYS = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}
_WHICH = {"next", "after_next", "this"}
_MARKS = {"which", "offset_days", "offset_weeks", "month_end", "quarter_end", "date", "time"}
_KEYS = _MARKS | {"weekday"}
_DAY = (
    r"mon(?:day)?|tue(?:s|sday)?|wed(?:nesday)?|thu(?:r|rs|rsday)?"
    r"|fri(?:day)?|sat(?:urday)?|sun(?:day)?"
)
_WEEK_PHRASE = re.compile(
    rf"^(?:(?P<lead>next|this)\s+)?(?P<day>{_DAY})(?:\s+after\s+next)?$",
    re.I,
)
_END_PHRASE = re.compile(
    r"^(?:the\s+)?(?:end|last\s+day)\s+of\s+(?:the\s+)?(?:(?P<which>this|next)\s+)?(?P<unit>month|quarter)$",
    re.I,
)
_WEEK_COUNT = re.compile(r"^(?:in|en)\s+(?P<n>[1-9]\d{0,2})\s+(?:weeks?|semanas?)$", re.I)
_WEEK_WORD = re.compile(r"^(?:in|en)\s+(?P<w>two|dos)\s+(?:weeks?|semanas?)$", re.I)
_WORD_N = {"two": 2, "dos": 2}
_LEAD_CLOCK = re.compile(
    r"(?i)^(?:(?P<word>noon|midnight)|(?P<h>\d{1,2})(?::(?P<m>\d{2}))?\s*(?P<ap>am|pm))\s+(?:on\s+)?(?P<rest>.+)$"
)
_ES_DAY = {
    "lunes": 0, "martes": 1, "miercoles": 2, "jueves": 3,
    "viernes": 4, "sabado": 5, "domingo": 6,
}
_EN_DAY = {
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
    "friday": 4, "saturday": 5, "sunday": 6,
}
_MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6,
    "julio": 7, "agosto": 8, "septiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
}
_ACCENT = str.maketrans("áéíóúüñ", "aeiouun")
_PAIR = re.compile(r"^(?P<a>\d{1,2})[/-](?P<b>\d{1,2})(?:[/-](?P<y>\d{2,4}))?$")
_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_CLOCK = re.compile(
    r"(?i)(?:\s+(?:at|a\s+las))?\s+(?:(?P<h>\d{1,2})(?::(?P<m>\d{2}))?\s*(?P<ap>am|pm)"
    r"|(?P<word>noon|midnight))\s*$"
)


def is_typed(when) -> bool:
    """True when this object is the typed shape, not the older period shape."""
    return isinstance(when, dict) and bool(set(when) & _MARKS) and set(when) <= _KEYS


def typed_ok(when) -> None:
    """Refuse a typed when the resolver cannot read. An ISO date in date is refused."""
    if not is_typed(when):
        raise ValueError("when is not a date the engine accepts")
    forms = [name for name in ("which", "offset_days", "offset_weeks", "month_end", "quarter_end", "date") if name in when]
    if "weekday" in when and (set(when) - {"weekday", "which", "time"} or "which" not in when):
        raise ValueError("when is not a date the engine accepts")
    if "which" in when and "weekday" not in when and "month_end" not in when and "quarter_end" not in when:
        raise ValueError("when is not a date the engine accepts")
    if len([name for name in forms if name != "which"]) > 1:
        raise ValueError("when is not a date the engine accepts")
    if not forms and "time" not in when:
        raise ValueError("when is not a date the engine accepts")
    if "weekday" in when and _day_index(when.get("weekday")) is None:
        raise ValueError("when is not a date the engine accepts")
    if "which" in when and str(when.get("which") or "") not in _WHICH:
        raise ValueError("when is not a date the engine accepts")
    if "offset_days" in when and _count(when.get("offset_days"), 3660) is None:
        raise ValueError("when is not a date the engine accepts")
    if "offset_weeks" in when and _count(when.get("offset_weeks"), 520) is None:
        raise ValueError("when is not a date the engine accepts")
    if "month_end" in when and when.get("month_end") is not True:
        raise ValueError("when is not a date the engine accepts")
    if "quarter_end" in when and when.get("quarter_end") is not True:
        raise ValueError("when is not a date the engine accepts")
    if "date" in when:
        text = when.get("date")
        if not isinstance(text, str) or not text.strip() or len(text) > 40 or _ISO.fullmatch(text.strip()):
            raise ValueError("when is not a date the engine accepts")
    if "time" in when:
        try:
            clock.require_hhmm(when.get("time"), "time")
        except ValueError as exc:
            raise ValueError("when is not a date the engine accepts") from exc


def resolve_when(when, today: date, tz: str = "UTC") -> list[dict]:
    """The nearer reading first. tz selects the business day only when today is that day."""
    del tz
    if type(today) is not date or not is_typed(when):
        return []
    try:
        typed_ok(when)
    except ValueError:
        return []
    clock_text = str(when.get("time") or "")
    if "weekday" in when and "which" in when:
        days = _weekday_days(today, _day_index(when.get("weekday")), str(when.get("which")))
    elif when.get("month_end") is True:
        days = [_month_end(today, str(when.get("which") or ""))]
    elif when.get("quarter_end") is True:
        days = [_quarter_end(today, str(when.get("which") or ""))]
    elif "offset_days" in when:
        days = [clock.add_days(today, _count(when.get("offset_days"), 3660) or 0)]
    elif "offset_weeks" in when:
        days = [clock.add_days(today, 7 * (_count(when.get("offset_weeks"), 520) or 0))]
    elif "date" in when:
        days = _phrase_days(str(when.get("date")), today)
    else:
        days = [today]
    return [_pack(day, clock_text) for day in days[:2]]


def resolve_phrase(phrase: str, today: date, tz: str = "UTC") -> list[dict]:
    """Rules first. dateparser only when the phrase is a written date."""
    del tz
    if type(today) is not date:
        return []
    text = " ".join(str(phrase or "").split())
    if not text or len(text) > 80:
        return []
    clock_text, rest = _split_clock(text)
    if not clock_text:
        lead = _LEAD_CLOCK.match(text)
        if lead:
            clock_text, rest = _clock_from(lead)
    rest = rest.strip(" ,")
    if not rest:
        return [_pack(today, clock_text)] if clock_text else []
    if _ISO.fullmatch(rest):
        try:
            day = date.fromisoformat(rest)
        except ValueError:
            return []
        return [_pack(day, clock_text)] if day.isoformat() == rest else []
    ruled = _rule_days(rest, today)
    if ruled is None:
        ruled = _suffix_rule(rest, today)
    if ruled is None:
        ruled = _extra_days(rest, today)
    if ruled is not None:
        return [_pack(day, clock_text) for day in ruled[:2]]
    numbered = _pair_days(rest, today)
    if numbered is not None:
        return [_pack(day, clock_text) for day in numbered[:2]]
    written = _written(rest, today)
    if written is None:
        return []
    day, parsed_clock = written
    return [_pack(day, clock_text or parsed_clock)]


def _pack(day: date, hhmm: str) -> dict:
    clock_text = hhmm if _clock_ok(hhmm) else ""
    return {"date": day.isoformat(), "time": clock_text, "label": _label(day, clock_text)}


def _label(day: date, hhmm: str) -> str:
    base = dates.long_date(day)
    if not hhmm:
        return base
    hour = int(hhmm[:2])
    minute = hhmm[3:]
    suffix = "AM" if hour < 12 else "PM"
    hour12 = hour % 12 or 12
    return f"{base}, {hour12}:{minute} {suffix}"


def _clock_ok(value: str) -> bool:
    try:
        clock.require_hhmm(value, "time")
    except ValueError:
        return False
    return True


def _count(value, cap: int) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    if value < 0 or value > cap:
        return None
    return value


def _day_index(value) -> int | None:
    token = str(value or "").strip().lower()[:3]
    if token not in _WEEKDAYS:
        return None
    return _WEEKDAYS[token]


def _weekday_days(today: date, index: int, which: str) -> list[date]:
    if which == "this":
        monday = clock.add_days(today, -today.weekday())
        return [clock.add_days(monday, index)]
    delta = (index - today.weekday()) % 7
    if delta == 0:
        delta = 7
    nearer = clock.add_days(today, delta)
    if which == "after_next":
        return [clock.add_days(nearer, 7)]
    return [nearer, clock.add_days(nearer, 7)]


def _month_end(today: date, which: str) -> date:
    year, month = today.year, today.month
    if which == "next":
        month += 1
        if month == 13:
            month = 1
            year += 1
    return clock.month_day(year, month, 31)


def _quarter_end(today: date, which: str) -> date:
    quarter = (today.month - 1) // 3
    if which == "next":
        quarter += 1
    year = today.year + quarter // 4
    quarter = quarter % 4
    return clock.month_day(year, (quarter + 1) * 3, 31)


def _phrase_days(text: str, today: date) -> list[date]:
    cleaned = " ".join(text.split())
    ruled = _rule_days(cleaned, today)
    if ruled is not None:
        return ruled
    numbered = _pair_days(cleaned, today)
    if numbered is not None:
        return numbered
    written = _written(cleaned, today)
    if written is None:
        return []
    return [written[0]]


def _rule_days(text: str, today: date) -> list[date] | None:
    week = _WEEK_PHRASE.fullmatch(text)
    if week and (week.group("lead") or text.lower().endswith("after next")):
        index = _day_index(week.group("day"))
        if index is None:
            return None
        which = "after_next" if text.lower().endswith("after next") else ("this" if (week.group("lead") or "").lower() == "this" else "next")
        return _weekday_days(today, index, which)
    end = _END_PHRASE.fullmatch(text)
    if end:
        which = (end.group("which") or "").lower()
        if (end.group("unit") or "").lower() == "quarter":
            return [_quarter_end(today, which)]
        return [_month_end(today, which)]
    count = _WEEK_COUNT.fullmatch(text)
    if count:
        return [clock.add_days(today, 7 * int(count.group("n")))]
    words = _WEEK_WORD.fullmatch(text)
    if words:
        return [clock.add_days(today, 7 * _WORD_N[words.group("w").lower()])]
    return None


def _clock_from(match: re.Match) -> tuple[str, str]:
    if match.group("word"):
        word = match.group("word").lower()
        hhmm = "12:00" if word == "noon" else "00:00"
    else:
        hour = int(match.group("h"))
        minute = int(match.group("m") or 0)
        ap = (match.group("ap") or "").lower()
        if ap == "pm" and hour < 12:
            hour += 12
        if ap == "am" and hour == 12:
            hour = 0
        if hour > 23 or minute > 59:
            return "", match.group(0)
        hhmm = f"{hour:02d}:{minute:02d}"
    return hhmm, str(match.group("rest") or "")


def _plain(text: str) -> str:
    return " ".join(text.lower().translate(_ACCENT).split())


def _suffix_rule(text: str, today: date) -> list[date] | None:
    parts = text.split()
    for size in range(len(parts) - 1, 1, -1):
        ruled = _rule_days(" ".join(parts[-size:]), today)
        if ruled is not None:
            return ruled
    return None


def _next_dom(today: date, dom: int) -> date:
    import calendar as cal

    year, month = today.year, today.month
    for _step in range(14):
        if dom <= cal.monthrange(year, month)[1]:
            found = date(year, month, dom)
            if found >= today:
                return found
        month += 1
        if month == 13:
            month = 1
            year += 1
    return today


def _first_weekday(year: int, month: int, index: int) -> date:
    first = date(year, month, 1)
    delta = (index - first.weekday()) % 7
    return clock.add_days(first, delta)


def _last_business_day(today: date) -> date:
    year, month = today.year, today.month
    for _step in range(14):
        last = clock.month_day(year, month, 31)
        while last.weekday() >= 5:
            last = clock.add_days(last, -1)
        if last >= today:
            return last
        month += 1
        if month == 13:
            month = 1
            year += 1
    return today


def _extra_days(text: str, today: date) -> list[date] | None:
    low = _plain(text)
    if low in {"fin de mes", "fin del mes"}:
        return [_month_end(today, "")]
    if low in {"fin del mes que viene", "fin de mes que viene"}:
        return [_month_end(today, "next")]
    if low == "pasado manana":
        return [clock.add_days(today, 2)]
    if low in {"the 31st every month", "the 31st of every month"}:
        return [_next_dom(today, 31)]
    if low == "every other friday":
        return _weekday_days(today, 4, "after_next")
    if low in {"the last business day", "last business day"}:
        return [_last_business_day(today)]
    named = re.fullmatch(r"(?:el\s+)?(?P<day>lunes|martes|miercoles|jueves|viernes|sabado|domingo)(?:\s+que\s+viene)?", low)
    if named:
        return _weekday_days(today, _ES_DAY[named.group("day")], "next")
    first = re.fullmatch(
        r"first (?P<day>monday|tuesday|wednesday|thursday|friday|saturday|sunday) of next month",
        low,
    )
    if first:
        month = today.month + 1
        year = today.year
        if month == 13:
            month = 1
            year += 1
        return [_first_weekday(year, month, _EN_DAY[first.group("day")])]
    primer = re.fullmatch(
        r"primer (?P<day>lunes|martes|miercoles|jueves|viernes|sabado|domingo) de (?P<month>[a-z]+)",
        low,
    )
    if primer and primer.group("month") in _MONTHS:
        month = _MONTHS[primer.group("month")]
        year = today.year if (month, 1) >= (today.month, 1) else today.year + 1
        found = _first_weekday(year, month, _ES_DAY[primer.group("day")])
        if found < today:
            found = _first_weekday(year + 1, month, _ES_DAY[primer.group("day")])
        return [found]
    return None


def _pair_days(text: str, today: date) -> list[date] | None:
    match = _PAIR.fullmatch(text)
    if not match:
        return None
    first = int(match.group("a"))
    second = int(match.group("b"))
    year = _year(match.group("y"))
    if year is False:
        return None
    days = []
    for month, day in ((first, second), (second, first)):
        found = _on_calendar(today, month, day, year)
        if found and found not in days:
            days.append(found)
    if not days:
        return None
    days.sort(key=lambda day: ((day - today).days < 0, abs((day - today).days)))
    return days


def _year(text: str | None):
    if not text:
        return None
    number = int(text)
    if len(text) == 2:
        number += 2000
    if number < 2000 or number > 2100:
        return False
    return number


def _on_calendar(today: date, month: int, day: int, year: int | None):
    if month < 1 or month > 12 or day < 1 or day > 31:
        return None
    if year:
        try:
            return date(year, month, day)
        except ValueError:
            return None
    for shift in (0, 1):
        try:
            found = date(today.year + shift, month, day)
        except ValueError:
            continue
        if found >= today:
            return found
    return None


def _split_clock(text: str) -> tuple[str, str]:
    match = _CLOCK.search(text)
    if not match:
        return "", text
    if match.group("word"):
        word = match.group("word").lower()
        hhmm = "12:00" if word == "noon" else "00:00"
    else:
        hour = int(match.group("h"))
        minute = int(match.group("m") or 0)
        ap = (match.group("ap") or "").lower()
        if ap == "pm" and hour < 12:
            hour += 12
        if ap == "am" and hour == 12:
            hour = 0
        if hour > 23 or minute > 59:
            return "", text
        hhmm = f"{hour:02d}:{minute:02d}"
    return hhmm, text[:match.start()].strip()


def _written(text: str, today: date):
    import dateparser

    found = dateparser.parse(
        text,
        languages=["en", "es"],
        settings={
            "PREFER_DATES_FROM": "future",
            "RELATIVE_BASE": datetime(today.year, today.month, today.day, 12, 0, 0),
            "RETURN_AS_TIMEZONE_AWARE": False,
            "PARSERS": ["relative-time", "absolute-time", "custom-formats"],
        },
    )
    if not isinstance(found, datetime) or found.year < 2000 or found.year > 2100:
        return None
    try:
        day = date(found.year, found.month, found.day)
    except ValueError:
        return None
    hhmm = ""
    if found.hour or found.minute:
        hhmm = f"{found.hour:02d}:{found.minute:02d}"
    return day, hhmm
