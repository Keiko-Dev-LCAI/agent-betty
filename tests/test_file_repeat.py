"""An imported repeat follows the file rule. Betty's own monthly rule is separate."""

import json
import random
from datetime import datetime, timedelta

import calendarfetch
from dateutil.rrule import rrulestr
from tests.bzutil import call_js, js_dir

WINDOW = 366 * 2
NOTE = "This repeat was not taken over."
ZONE = "America/New_York"


def _ics(rule, start, exdate=""):
    lines = [
        "BEGIN:VCALENDAR",
        "BEGIN:VEVENT",
        "UID:file-rule-1",
        "SUMMARY:Shift",
        f"DTSTART;VALUE=DATE:{start}",
        f"RRULE:{rule}",
    ]
    if exdate:
        lines.append(f"EXDATE;VALUE=DATE:{exdate}")
    lines.extend(["END:VEVENT", "END:VCALENDAR"])
    return "\r\n".join(lines)


def _start(day):
    return datetime(int(day[0:4]), int(day[4:6]), int(day[6:8]))


def _expect(rule, day):
    start = _start(day)
    end = start + timedelta(days=WINDOW)
    found = []
    for item in rrulestr(rule, dtstart=start).between(start, end, inc=True):
        iso = item.date().isoformat()
        if iso not in found:
            found.append(iso)
    return found


def _shown(event, day):
    end = (_start(day) + timedelta(days=WINDOW)).date().isoformat()
    return [item for item in event.get("repeat_dates") or [] if item <= end]


def _page(tmp_path, events, day):
    folder = js_dir(tmp_path)
    path = tmp_path / "events.json"
    path.write_text(json.dumps({"events": events, "start": _start(day).date().isoformat()}), encoding="utf-8")
    script = r"""
import { readFileSync } from "fs";
import { eventDays } from "./clock.js";
const body = JSON.parse(readFileSync(process.env.EVENTS, "utf8"));
const end = body.start;
const limit = new Date(body.start + "T00:00:00Z");
limit.setUTCDate(limit.getUTCDate() + %d);
const until = limit.toISOString().slice(0, 10);
const out = body.events.map((event) => eventDays(event, body.start, until));
process.stdout.write(JSON.stringify(out));
""" % WINDOW
    ran = call_js(folder, script, {"EVENTS": str(path)}, timeout=60)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    return json.loads(ran.stdout)


def test_the_proven_rules_match_the_file_and_the_page(tmp_path):
    cases = [
        ("FREQ=WEEKLY;INTERVAL=2;BYDAY=MO,WE", "20260107", ["2026-01-07", "2026-01-19", "2026-01-21", "2026-02-02"]),
        ("FREQ=MONTHLY;BYDAY=1MO", "20260105", ["2026-01-05", "2026-02-02", "2026-03-02"]),
        ("FREQ=MONTHLY;BYDAY=-1FR", "20260130", ["2026-01-30", "2026-02-27", "2026-03-27"]),
        ("FREQ=MONTHLY;BYMONTHDAY=1,15", "20260101", ["2026-01-01", "2026-01-15", "2026-02-01"]),
        ("FREQ=MONTHLY;BYMONTHDAY=31", "20260131", ["2026-01-31", "2026-03-31", "2026-05-31"]),
        ("FREQ=DAILY;BYDAY=MO,TU,WE,TH,FR", "20260105", ["2026-01-05", "2026-01-06", "2026-01-07", "2026-01-08", "2026-01-09"]),
    ]
    loaded = []
    for rule, day, head in cases:
        event = calendarfetch.feed_events(_ics(rule, day), ZONE)[0]
        shown = _shown(event, day)
        assert shown == _expect(rule, day)
        assert shown[:len(head)] == head
        if "INTERVAL=2" in rule:
            assert "2026-01-12" not in shown
            assert "2026-01-26" not in shown
        if "BYMONTHDAY=31" in rule:
            assert "2026-02-28" not in shown
            assert "2026-04-30" not in shown
        if "BYDAY=MO,TU,WE,TH,FR" in rule:
            assert "2026-01-10" not in shown
            assert "2026-01-11" not in shown
        loaded.append(event)
    page = _page(tmp_path, loaded, "20260101")
    for event, days in zip(loaded, page):
        assert days == _shown(event, "20260101") or days == event["repeat_dates"]


def test_an_excluded_day_stays_out_and_the_file_round_trips():
    rule = "FREQ=WEEKLY;INTERVAL=2;BYDAY=MO,WE"
    event = calendarfetch.feed_events(_ics(rule, "20260107", "20260121"), ZONE)[0]
    assert "2026-01-21" not in event["repeat_dates"]
    assert "2026-01-19" in event["repeat_dates"]
    written = calendarfetch.events_ics([event], ZONE)
    again = calendarfetch.feed_events(written, ZONE)[0]
    assert _shown(again, "20260107") == _shown(event, "20260107")
    assert "RRULE" in written
    assert "INTERVAL=2" in written


def test_a_rule_that_cannot_be_read_is_shown_once():
    text = _ics("FREQ=WEEKLY;BYDAY=NOTADAY", "20260107")
    try:
        events = calendarfetch.feed_events(text, ZONE)
    except calendarfetch.CalendarFetchError:
        return
    assert len(events) == 1
    row = events[0]
    assert row["repeat_note"] == NOTE
    assert row.get("repeat_dates") == ["2026-01-07"]
    assert row["repeat"] == "none"


def test_two_hundred_rules_match_dateutil_on_the_page_and_round_trip(tmp_path):
    rng = random.Random(20261224)
    names = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
    events = []
    rules = []
    days = []
    for index in range(200):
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
        if rng.random() < 0.4:
            parts.append(f"COUNT={rng.randint(1, 6)}")
        else:
            parts.append("UNTIL=20271231")
        rule = ";".join(parts)
        day = f"2026{rng.randint(1, 6):02d}{rng.randint(1, 28):02d}"
        try:
            expect = _expect(rule, day)
        except (ValueError, TypeError, OverflowError):
            expect = None
        event = calendarfetch.feed_events(_ics(rule, day), ZONE)[0]
        if expect is None:
            assert event["repeat_note"] == NOTE
            assert event["repeat"] == "none"
            assert len(event.get("repeat_dates") or []) <= 1
        else:
            assert event.get("repeat_note") in (None, "")
            if expect:
                assert _shown(event, day) == expect
            else:
                # A readable rule with no date in the window keeps its own first day.
                shown = _shown(event, day)
                assert shown == [] or shown == [_start(day).date().isoformat()]
        events.append(event)
        rules.append(rule)
        days.append(day)
        written = calendarfetch.events_ics([event], ZONE)
        again = calendarfetch.feed_events(written, ZONE)[0]
        assert _shown(again, day) == _shown(event, day)
    page = _page(tmp_path, events, "20260101")
    assert len(page) == 200
    for event, shown in zip(events, page):
        if event.get("repeat_note"):
            assert shown == event["repeat_dates"]
        else:
            assert shown == [day for day in event["repeat_dates"] if day <= "2028-01-01"]


def test_bettys_own_monthly_31st_still_uses_the_last_day(tmp_path):
    folder = js_dir(tmp_path)
    script = r"""
import { expandRepeat } from "./clock.js";
const days = expandRepeat("2026-01-31", "monthly", "2026-04-30", 20, 1, "2026-01-31");
if (!days.includes("2026-02-28") || !days.includes("2026-03-31") || !days.includes("2026-04-30")) {
  throw new Error(days.join(","));
}
process.stdout.write("ok");
"""
    ran = call_js(folder, script, timeout=30)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout == "ok"
