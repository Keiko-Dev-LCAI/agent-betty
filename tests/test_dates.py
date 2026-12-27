"""The date engine, checked against a day-by-day walk. The walk does not use month arithmetic."""

from datetime import date, timedelta

from ask import checked, period_payload, system_prompt
from dates import resolve


def _monday(day: date) -> date:
    cursor = day
    while cursor.weekday() != 0:
        cursor -= timedelta(days=1)
    return cursor


def _add_months_walk(year: int, month: int, count: int) -> tuple[int, int]:
    cursor = date(year, month, 1)
    step = 1 if count >= 0 else -1
    left = abs(count)
    for _ in range(left):
        if step > 0:
            cursor += timedelta(days=1)
            while cursor.day != 1:
                cursor += timedelta(days=1)
        else:
            cursor -= timedelta(days=1)
            while cursor.day != 1:
                cursor -= timedelta(days=1)
    return cursor.year, cursor.month


def _month_end_walk(year: int, month: int) -> date:
    cursor = date(year, month, 1)
    end = cursor
    while True:
        nxt = end + timedelta(days=1)
        if nxt.month != month:
            return end
        end = nxt


def _window_walk(unit, count, month, year, today):
    if unit == "day":
        day = today + timedelta(days=count)
        return day, day
    if unit == "week":
        start = _monday(today) + timedelta(days=7 * count)
        return start, start + timedelta(days=6)
    if unit == "month":
        if month:
            base_year = year or today.year
            if not year and month < today.month:
                base_year += 1
            y, m = _add_months_walk(base_year, month, count)
        else:
            y, m = _add_months_walk(year or today.year, today.month, count)
        return date(y, m, 1), _month_end_walk(y, m)
    base = year or today.year
    y = base + count
    return date(y, 1, 1), date(y, 12, 31)


def _nth_walk(today, weekday, nth):
    target = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}[weekday]
    if nth > 0:
        cursor = today + timedelta(days=1)
        seen = 0
        for _ in range(4000):
            if cursor.weekday() == target:
                seen += 1
                if seen == nth:
                    return cursor
            cursor += timedelta(days=1)
        return None
    cursor = today - timedelta(days=1)
    seen = 0
    need = -nth
    for _ in range(4000):
        if cursor.weekday() == target:
            seen += 1
            if seen == need:
                return cursor
        cursor -= timedelta(days=1)
    return None


def _nth_span_walk(start, end, weekday, nth):
    target = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}[weekday]
    found = []
    cursor = start
    while cursor <= end:
        if cursor.weekday() == target:
            found.append(cursor)
        cursor += timedelta(days=1)
    if not found:
        return None
    if nth > 0 and nth <= len(found):
        return found[nth - 1]
    if nth < 0 and -nth <= len(found):
        return found[nth]
    return None


def _dom_forward_walk(anchor, dom):
    cursor = anchor
    for _ in range(1200):
        if cursor.day == dom:
            return cursor
        cursor += timedelta(days=1)
    return None


def _annual_walk(today, month, dom):
    limit = today + timedelta(days=366 * 8 + 5)
    cursor = today
    while cursor <= limit:
        if cursor.month == month and cursor.day == dom:
            return cursor
        cursor += timedelta(days=1)
    return None


def _shift(span, plus):
    if span is None:
        return None
    return span[0] + timedelta(days=plus), span[1] + timedelta(days=plus)


def oracle(when, today):
    """One walk of the same rules. It never calls resolve and never uses monthrange."""
    if not isinstance(when, dict):
        return None
    if "from" in when or "to" in when:
        if "from" not in when or "to" not in when:
            return None
        left = oracle(when.get("from"), today)
        right = oracle(when.get("to"), today)
        if left is None or right is None:
            return None
        return min(left[0], right[0]), max(left[1], right[1])
    point = when.get("period") if "period" in when else when
    period = "period" in when
    if not isinstance(point, dict):
        return None
    unit = str(point.get("unit") or "day").strip().lower()
    if unit not in {"day", "week", "month", "year"}:
        return None
    count = int(point.get("count") or 0)
    nth = int(point.get("nth") or 0)
    dom = int(point.get("day_of_month") or 0)
    month = int(point.get("month") or 0)
    year = int(point.get("year") or 0)
    plus = int(point.get("plus_days") or 0)
    weekday = str(point.get("weekday") or "").strip().lower()
    if len(weekday) > 3:
        weekday = weekday[:3]
    edge = str(point.get("edge") or "").strip().lower()
    if period:
        return _shift(_window_walk(unit, count, month, year, today), plus)
    if unit == "day" and month and dom:
        if year:
            try:
                day = date(year, month, dom)
            except ValueError:
                return None
        else:
            day = _annual_walk(today, month, dom)
            if day is None:
                return None
        return _shift((day, day), plus)
    if nth and weekday and not dom and not month and unit == "day" and not edge:
        day = _nth_walk(today, weekday, nth)
        if day is None:
            return None
        return _shift((day, day), plus)
    start, end = _window_walk(unit, count, month, year, today)
    if dom and unit == "day":
        if unit == "day":
            chosen = _dom_forward_walk(start, dom)
        else:
            found = []
            cursor = start
            while cursor <= end:
                if cursor.day == dom:
                    found.append(cursor)
                cursor += timedelta(days=1)
            pick = 1 if nth == 0 else nth
            if not found:
                chosen = None
            elif pick == -1:
                chosen = found[-1]
            elif pick > 0 and pick <= len(found):
                chosen = found[pick - 1]
            else:
                chosen = None
        span = None if chosen is None else (chosen, chosen)
    elif weekday:
        if (unit == "week" and nth == 0) or (unit == "day" and nth == 0):
            use = 1 if unit == "week" else 0
            if unit == "week":
                chosen = _nth_span_walk(start, end, weekday, 1)
            else:
                chosen = start
                while chosen.weekday() != {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}[weekday]:
                    chosen += timedelta(days=1)
                del use
        elif nth == 0:
            chosen = None
        else:
            chosen = _nth_span_walk(start, end, weekday, nth)
        span = None if chosen is None else (chosen, chosen)
    elif edge == "start":
        span = (start, start)
    elif edge == "end":
        span = (end, end)
    else:
        span = (start, end)
    return _shift(span, plus)


CASES = [
    {"unit": "day", "count": 0},
    {"unit": "day", "count": 1},
    {"unit": "day", "count": -1},
    {"unit": "day", "count": 10},
    {"unit": "day", "count": 40},
    {"unit": "week", "count": 0},
    {"unit": "week", "count": 1},
    {"unit": "week", "count": -1},
    {"unit": "week", "count": 1, "weekday": "thu", "nth": 0},
    {"unit": "week", "count": 3, "weekday": "mon", "nth": 0},
    {"unit": "month", "count": 0, "edge": "end"},
    {"unit": "month", "count": 1, "edge": "start"},
    {"unit": "month", "count": 1, "edge": "end"},
    {"unit": "month", "count": -1, "edge": "start"},
    {"unit": "year", "count": 0, "edge": "end"},
    {"unit": "year", "count": 1, "edge": "start"},
    {"unit": "day", "weekday": "thu", "nth": 2},
    {"unit": "day", "weekday": "sun", "nth": 1},
    {"unit": "day", "day_of_month": 31},
    {"unit": "day", "day_of_month": 1},
    {"month": 2, "day_of_month": 29},
    {"month": 2, "day_of_month": 29, "year": 2028},
    {"month": 2, "day_of_month": 31, "year": 2028},
    {"month": 1, "day_of_month": 1, "year": 2027, "plus_days": -1},
    {"unit": "month", "count": 1, "weekday": "fri", "nth": -1},
    {"unit": "year", "count": 0, "weekday": "mon", "nth": 1},
    {"period": {"unit": "week", "count": 1}},
    {"from": {"unit": "day", "count": 0}, "to": {"unit": "day", "count": 2}},
]


def test_a_named_period_keeps_the_whole_span():
    today = date(2026, 12, 21)
    december = resolve(
        {"unit": "month", "month": 12, "day_of_month": 21, "side": "past"},
        today,
        "America/New_York",
    )
    assert december == (date(2026, 12, 1), date(2026, 12, 31))
    week = resolve({"unit": "week", "count": 0, "day_of_month": 21}, today, "America/New_York")
    assert week == (date(2026, 12, 21), date(2026, 12, 27))
    year = resolve(
        {"unit": "year", "year": 2026, "month": 12, "day_of_month": 21},
        today,
        "America/New_York",
    )
    assert year == (date(2026, 1, 1), date(2026, 12, 31))
    one_day = resolve({"month": 12, "day_of_month": 21, "year": 2026}, today, "America/New_York")
    assert one_day == (date(2026, 12, 21), date(2026, 12, 21))


def test_thursday_after_the_coming_one_and_the_month_edge():
    today = date(2026, 12, 19)
    assert resolve({"unit": "day", "weekday": "thu", "nth": 2}, today, "America/New_York") == (
        date(2026, 12, 31), date(2026, 12, 31),
    )
    assert resolve({"unit": "month", "count": 0, "edge": "end"}, today, "America/New_York") == (
        date(2026, 12, 31), date(2026, 12, 31),
    )


def test_resolve_matches_a_day_walk_for_2026_through_2028():
    today = date(2026, 1, 1)
    last = date(2028, 12, 31)
    seen_leap = False
    seen_december = False
    while today <= last:
        if today == date(2028, 2, 29):
            seen_leap = True
        if today.month == 12 and today.day == 31:
            seen_december = True
        for when in CASES:
            got = resolve(when, today, "America/New_York", "mon")
            want = oracle(when, today)
            assert got == want, (today.isoformat(), when, got, want)
        today += timedelta(days=1)
    assert seen_leap
    assert seen_december


def test_prompt_names_today_and_drops_the_date_list():
    text = system_prompt(date(2026, 12, 19), "America/New_York")
    assert "Today is Saturday 2026-12-19 in timezone America/New_York." in text
    assert "after next" not in text.lower()
    assert "Upcoming" not in text
    assert "Monday through Sunday" in text
    assert "day_of_month is 0" in text
    assert "whole period" in text
    assert "one calendar year" in text
    assert "plus_days is 0" in text


def test_draft_sentence_and_card_share_the_resolved_day():
    text, card, _used = checked({
        "answer": "It is scheduled for January 7.",
        "kind": "add_event",
        "when": {"unit": "day", "weekday": "thu", "nth": 2},
        "event": {"title": "Call", "start": "15:30", "with": "Ada"},
    }, "", today=date(2026, 12, 19), tz="America/New_York")
    assert card["date"] == "2026-12-31"
    assert card["weekday"] == "Thu Dec 31"
    assert "January" not in text
    assert "scheduled" not in text.lower()
    assert text.startswith("Call is drafted for Thursday, December 31, 2026 at 15:30.")
    assert "Draft, not saved. Tap Save to add it." in text


def test_add_event_without_a_day_still_has_a_card():
    text, card, _used = checked({
        "answer": "No card here.",
        "kind": "add_event",
        "when": {"unit": "month", "count": 1},
        "event": {"title": "Inspection", "start": ""},
    }, "", today=date(2026, 12, 19), tz="UTC")
    assert text == "Which day?"
    assert card["date"] == ""
    assert card["ask"] == "Which day?"
    assert card["title"] == "Inspection"


def test_next_week_span_is_monday_through_sunday():
    payload = period_payload({
        "kind": "period_list",
        "when": {"period": {"unit": "week", "count": 1}},
        "sources": ["calendar", "linked"],
    }, date(2026, 12, 19), "America/New_York")
    assert payload["start"] == "2026-12-21"
    assert payload["end"] == "2026-12-27"
    assert payload["label"] == "Mon Dec 21 – Sun Dec 27"
    assert payload["sources"] == ["calendar", "linked"]
    text, card, _used = checked({
        "kind": "period_list",
        "answer": "I left Saturday out.",
        "when": {"period": {"unit": "week", "count": 1}},
    }, "", today=date(2026, 12, 19), tz="America/New_York")
    assert text == "Mon Dec 21 – Sun Dec 27"
    assert card is None
    assert "Saturday" not in text


def test_help_states_the_week_once():
    from pathlib import Path
    help_text = Path(__file__).resolve().parents[1].joinpath("static/help/help.md").read_text(encoding="utf-8")
    assert "Monday through Sunday" in help_text
    assert help_text.lower().count("monday through sunday") == 2
