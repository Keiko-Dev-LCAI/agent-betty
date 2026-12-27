"""Imported repeats stay inside the days the pages can show, including years later."""

import json
import random
from datetime import date, datetime, timedelta, timezone

import calendarfetch
from dateutil.rrule import rrulestr
from tests.bzutil import call_js, js_dir
from tests.test_api import _agree_and_pin, _fresh, _sign_in

TODAY = date(2026, 12, 25)
LATER = date(2028, 12, 25)
ZONE = "America/New_York"


def _ics(rule, start, exdate=""):
    lines = [
        "BEGIN:VCALENDAR",
        "BEGIN:VEVENT",
        "UID:file-window-1",
        "SUMMARY:Shift",
        f"DTSTART;VALUE=DATE:{start}",
        f"RRULE:{rule}",
    ]
    if exdate:
        lines.append(f"EXDATE;VALUE=DATE:{exdate}")
    lines.extend(["END:VEVENT", "END:VCALENDAR"])
    return "\r\n".join(lines)


def _start(day):
    text = day if isinstance(day, str) and "-" in day else (
        f"{day[0:4]}-{day[4:6]}-{day[6:8]}" if isinstance(day, str) else day.isoformat()
    )
    return date.fromisoformat(text[:10])


def _bounds(today):
    return today - timedelta(days=calendarfetch._LOOKBACK_DAYS), today + timedelta(days=calendarfetch._WINDOW_DAYS)


def _expect(rule, day, today):
    start = datetime(_start(day).year, _start(day).month, _start(day).day)
    low, high = _bounds(today)
    begin = datetime(low.year, low.month, low.day)
    end = datetime(high.year, high.month, high.day, 23, 59, 59)
    if begin < start:
        begin = start
    if begin > end:
        return []
    found = []
    for item in rrulestr(rule, dtstart=start).between(begin, end, inc=True):
        iso = item.date().isoformat()
        if iso not in found:
            found.append(iso)
    return found


def _before(rule, day, today):
    """One date from the event start up to, but not inside, the stretch."""
    start = datetime(_start(day).year, _start(day).month, _start(day).day)
    low, _high = _bounds(today)
    end = datetime(low.year, low.month, low.day)
    if end <= start:
        return []
    found = []
    for item in rrulestr(rule, dtstart=start).between(start, end, inc=False):
        found.append(item.date().isoformat())
        break
    return found


def _load(rule, day, today):
    stamp = _start(day).strftime("%Y%m%d")
    return calendarfetch.feed_events(_ics(rule, stamp), ZONE, today=today)[0]


def _page(tmp_path, events, low, high):
    folder = js_dir(tmp_path)
    path = tmp_path / "events.json"
    path.write_text(json.dumps({"events": events, "low": low, "high": high}), encoding="utf-8")
    script = r"""
import { readFileSync } from "fs";
import { eventDays } from "./clock.js";
import { ruleFile } from "./calendar.js";
const body = JSON.parse(readFileSync(process.env.EVENTS, "utf8"));
const shown = body.events.map((event) => eventDays(event, body.low, body.high));
process.stdout.write(JSON.stringify({ shown, file: ruleFile(body.events, "America/New_York") }));
"""
    ran = call_js(folder, script, {"EVENTS": str(path)}, timeout=60)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    return json.loads(ran.stdout)


def test_an_old_daily_weekday_and_weekly_rule_cover_the_stretch_not_the_old_cap():
    cases = [
        ("FREQ=DAILY", "20220103", "2024-03-12"),
        ("FREQ=DAILY;BYDAY=MO,TU,WE,TH,FR", "20210104", "2024-01-26"),
        ("FREQ=WEEKLY", "20100101", "2010-01-08"),
    ]
    low, high = _bounds(TODAY)
    for rule, day, gone in cases:
        event = _load(rule, day, TODAY)
        expect = _expect(rule, day, TODAY)
        assert event["repeat_dates"] == expect
        assert expect[0] >= low.isoformat()
        assert expect[-1] <= high.isoformat()
        assert gone not in event["repeat_dates"]
        assert TODAY.isoformat() in event["repeat_dates"]
        assert event.get("repeat_note") in (None, "")


def test_a_daily_event_fits_the_whole_stretch():
    event = _load("FREQ=DAILY", "20100101", TODAY)
    low, high = _bounds(TODAY)
    assert event["repeat_dates"][0] == low.isoformat()
    assert event["repeat_dates"][-1] == high.isoformat()
    assert len(event["repeat_dates"]) == calendarfetch._DATE_CAP
    assert "2024-03-12" not in event["repeat_dates"]


def test_a_rule_that_never_matches_keeps_its_first_day():
    event = _load("FREQ=DAILY;BYMONTH=2;BYMONTHDAY=30", "20200103", TODAY)
    assert event["repeat_dates"] == ["2020-01-03"]
    assert event.get("repeat_note") in (None, "")


def test_a_finished_old_series_is_not_kept():
    event = _load("FREQ=DAILY;COUNT=3", "20100101", TODAY)
    assert event["repeat_dates"] == []


def test_a_saved_event_is_filled_again_when_the_clock_moves_two_years(tmp_path):
    rule = "FREQ=DAILY"
    first = _load(rule, "20220103", TODAY)
    saved = {
        "date": first["date"],
        "rrule": first["rrule"],
        "start": first.get("start") or "",
        "all_day": True,
        "exdates": list(first.get("exdates") or []),
        "repeat_dates": ["2024-03-12"],
    }
    calendarfetch.refresh_saved(saved, LATER)
    again = _load(rule, "20220103", LATER)
    assert saved["repeat_dates"] == again["repeat_dates"]
    assert LATER.isoformat() in saved["repeat_dates"]
    assert TODAY.isoformat() not in saved["repeat_dates"]
    assert "2024-03-12" not in saved["repeat_dates"]
    low, high = _bounds(LATER)
    page = _page(tmp_path, [saved], low.isoformat(), high.isoformat())
    assert page["shown"][0] == saved["repeat_dates"]
    assert LATER.isoformat() in page["shown"][0]


def test_random_old_rules_match_dateutil_on_the_server_and_the_page(tmp_path):
    rng = random.Random(20261225)
    names = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
    events = []
    expects = []
    low, high = _bounds(TODAY)
    for _index in range(48):
        freq = rng.choice(["DAILY", "WEEKLY", "MONTHLY", "YEARLY"])
        parts = [f"FREQ={freq}", f"INTERVAL={rng.randint(1, 3)}"]
        if freq == "WEEKLY":
            parts.append("BYDAY=" + ",".join(rng.sample(names, rng.randint(1, 3))))
        elif freq == "MONTHLY":
            if rng.random() < 0.5:
                parts.append("BYMONTHDAY=" + ",".join(str(n) for n in sorted(rng.sample([1, 15, 28, 31], rng.randint(1, 2)))))
            else:
                parts.append(f"BYDAY={rng.choice(['1', '-1'])}{rng.choice(names)}")
        elif freq == "YEARLY":
            parts.append(f"BYMONTH={rng.randint(1, 12)}")
            parts.append(f"BYMONTHDAY={rng.choice([1, 15, 31])}")
        if rng.random() < 0.3:
            parts.append(f"COUNT={rng.randint(1, 8)}")
        rule = ";".join(parts)
        start = TODAY - timedelta(days=rng.randint(0, 20 * 365))
        try:
            expect = _expect(rule, start, TODAY)
        except (ValueError, TypeError, OverflowError):
            expect = None
        event = _load(rule, start, TODAY)
        if expect is None:
            assert event["repeat_note"] == "This repeat was not taken over."
            assert len(event.get("repeat_dates") or []) <= 1
            shown = [day for day in (event.get("repeat_dates") or []) if low.isoformat() <= day <= high.isoformat()]
        elif expect:
            assert event.get("repeat_note") in (None, "")
            assert event["repeat_dates"] == expect
            shown = expect
        else:
            assert event.get("repeat_note") in (None, "")
            earlier = _before(rule, start, TODAY)
            if earlier:
                assert event["repeat_dates"] == []
            else:
                assert event["repeat_dates"] == [event["date"]]
            shown = [day for day in event["repeat_dates"] if low.isoformat() <= day <= high.isoformat()]
        events.append(event)
        expects.append(shown)
    page = _page(tmp_path, events, low.isoformat(), high.isoformat())
    assert page["shown"] == expects
    written = page["file"]
    assert "RRULE:" in written
    read_back = calendarfetch.feed_events(written, ZONE, today=TODAY)
    assert len(read_back) == len(events)
    for got, event in zip(read_back, events):
        assert got["repeat_dates"] == event["repeat_dates"]


def test_the_read_path_keeps_today_for_an_old_daily_file(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _person, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    got = client.post(
        "/api/calendar/read",
        headers=headers,
        json={"text": _ics("FREQ=DAILY", "20220103"), "zone": "UTC"},
    )
    assert got.status_code == 200, got.text
    days = got.json()["events"][0]["repeat_dates"]
    today = datetime.now(timezone.utc).date().isoformat()
    assert today in days
    assert "2024-03-12" not in days
