"""One calendar file has one time budget and one work budget. A broken event is left out."""

import time

import calendarfetch
from tests.test_api import _agree_and_pin, _fresh, _sign_in

TOO_LONG = "That calendar took too long to read."
SLOW = "RRULE:FREQ=DAILY;BYMONTH=2;BYMONTHDAY=30;COUNT=5"


def _file(blocks):
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0"]
    for block in blocks:
        lines.append("BEGIN:VEVENT")
        lines.extend(block)
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "\n".join(lines) + "\n"


def _good():
    return [
        "UID:good-day",
        "DTSTART;VALUE=DATE:20260106",
        "SUMMARY:Good day",
    ]


def _bad(number=1):
    return [
        f"UID:bad-{number}",
        "DTSTART:not-a-date",
        "SUMMARY:Bad day",
    ]


def _slow(number):
    return [
        f"UID:slow-{number}",
        "DTSTART;VALUE=DATE:20260105",
        "SUMMARY:Slow day",
        SLOW,
    ]


def test_one_broken_event_is_left_out_and_the_other_shows():
    found = calendarfetch.read_calendar(_file([_bad(), _good()]), "UTC")
    assert [row["title"] for row in found.events] == ["Good day"]
    assert found.note == "1 event was left out."
    assert calendarfetch.feed_events(_file([_bad(), _good()]), "UTC")[0]["title"] == "Good day"


def test_two_broken_events_are_counted():
    found = calendarfetch.read_calendar(_file([_bad(1), _bad(2)]), "UTC")
    assert found.events == []
    assert found.note == "2 events were left out."


def test_a_past_deadline_stops_before_the_slow_rules():
    text = _file([_slow(i) for i in range(5)])
    started = time.perf_counter()
    found = calendarfetch.read_calendar(text, "UTC", deadline=time.monotonic())
    elapsed = time.perf_counter() - started
    assert elapsed < 0.5
    assert found.events == []
    assert found.note == TOO_LONG


def test_a_normal_file_still_comes_back_from_the_request_reader():
    found = calendarfetch.read_for_request(_file([_good()]), "UTC")
    assert [row["title"] for row in found.events] == ["Good day"]
    assert found.note == ""


def test_the_request_returns_when_the_file_runs_long(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _person, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    started = time.perf_counter()
    got = client.post("/api/calendar/read", headers=headers, json={
        "text": _file([_slow(i) for i in range(3)]),
        "zone": "UTC",
    })
    elapsed = time.perf_counter() - started
    assert got.status_code == 200, got.text
    assert elapsed < 4
    assert got.json()["note"] == TOO_LONG
    assert got.json()["events"] == []
