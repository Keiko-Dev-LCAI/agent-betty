"""Calendar files and the shared link use one reader and one writer."""

import calendarfetch
from tests.test_api import _agree_and_pin, _fresh, _sign_in

ZONE = "Pacific/Auckland"
SAMPLE = "\r\n".join([
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//Salt Room//EN",
    "BEGIN:VEVENT",
    "UID:salt-room-8801",
    "SUMMARY:Salt room\\, east",
    "DTSTART;TZID=\"Pacific/Auckland\":20260812T093000",
    "DTEND;TZID=\"Pacific/Auckland\":20260812T101500",
    "RRULE:FREQ=MONTHLY;BYMONTHDAY=12;COUNT=4",
    "EXDATE;TZID=\"Pacific/Auckland\":20260912T093000",
    "END:VEVENT",
    "BEGIN:VEVENT",
    "UID:salt-room-8801",
    "RECURRENCE-ID;TZID=\"Pacific/Auckland\":20261012T093000",
    "DTSTART;TZID=\"Pacific/Auckland\":20261012T140000",
    "DTEND;TZID=\"Pacific/Auckland\":20261012T150000",
    "SUMMARY:Salt room moved",
    "END:VEVENT",
    "BEGIN:VEVENT",
    "UID:salt-room-8801",
    "RECURRENCE-ID;TZID=\"Pacific/Auckland\":20261112T093000",
    "DTSTART;TZID=\"Pacific/Auckland\":20261112T093000",
    "STATUS:CANCELLED",
    "SUMMARY:Salt room",
    "END:VEVENT",
    "BEGIN:VEVENT",
    "UID:float-7710",
    "SUMMARY:Float the dock line",
    "DTSTART:20260803T081500",
    "DTEND:20260803T084500",
    "END:VEVENT",
    "BEGIN:VEVENT",
    "UID:crane-7711",
    "SUMMARY:Crane at dawn",
    "DTSTART:20260803T010000Z",
    "DTEND:20260803T013000Z",
    "END:VEVENT",
    "BEGIN:VEVENT",
    "UID:walk-7712",
    "SUMMARY:Cancelled walk",
    "DTSTART:20260804T120000",
    "STATUS:CANCELLED",
    "END:VEVENT",
    "BEGIN:VEVENT",
    "UID:mars-7713",
    "SUMMARY:Unknown pad",
    "DTSTART;TZID=\"Mars/Base\":20260818T071500",
    "END:VEVENT",
    "BEGIN:VEVENT",
    "UID:tokyo-7714",
    "SUMMARY:Tokyo Standard Time crate 🧂",
    "DTSTART;TZID=\"Tokyo Standard Time\":20260820T163000",
    "DTEND;TZID=\"Tokyo Standard Time\":20260820T171500",
    "END:VEVENT",
    "END:VCALENDAR",
    "",
])
GLAZE = "\r\n".join([
    "BEGIN:VCALENDAR",
    "BEGIN:VEVENT",
    "UID:glaze-5520",
    "SUMMARY:Glaze check",
    "DTSTART;TZID=\"America/Phoenix\":20260805T090000",
    "RRULE:FREQ=WEEKLY;COUNT=6",
    "END:VEVENT",
    "BEGIN:VEVENT",
    "UID:glaze-5520",
    "RECURRENCE-ID;TZID=\"America/Phoenix\";RANGE=THISANDFUTURE:20260819T090000",
    "DTSTART;TZID=\"America/Phoenix\":20260819T160000",
    "RRULE:FREQ=WEEKLY",
    "SUMMARY:Glaze check later",
    "END:VEVENT",
    "END:VCALENDAR",
    "",
])


def test_quoted_zones_moves_and_cancellations():
    wrapped = "Leave the north rack alone.\n" + SAMPLE + "\nSpare rope stays coiled.\n"
    events = calendarfetch.feed_events(wrapped, ZONE)
    dumped = str(events)
    assert "north rack" not in dumped
    assert "Spare rope" not in dumped
    by_title = {row["title"]: row for row in events}
    assert "Cancelled walk" not in by_title
    master = by_title["Salt room, east"]
    assert master["date"] == "2026-08-12"
    assert master["start"] == "09:30"
    assert master["end"] == "10:15"
    assert master["repeat"] == "monthly"
    assert master["repeat_until"] == "2026-11-12"
    assert master["exdates"] == ["2026-09-12", "2026-10-12", "2026-11-12"]
    assert "zone_note" not in master
    moved = by_title["Salt room moved"]
    assert moved["date"] == "2026-10-12"
    assert moved["start"] == "14:00"
    assert moved["end"] == "15:00"
    assert moved["repeat"] == "none"
    floating = by_title["Float the dock line"]
    assert floating["date"] == "2026-08-03"
    assert floating["start"] == "08:15"
    assert floating["end"] == "08:45"
    crane = by_title["Crane at dawn"]
    assert crane["date"] == "2026-08-03"
    assert crane["start"] == "13:00"
    assert crane["end"] == "13:30"
    unknown = by_title["Unknown pad"]
    assert unknown["date"] == "2026-08-18"
    assert unknown["start"] == "07:15"
    assert unknown["zone_note"] == "Dropped time zone Mars/Base"
    tokyo = by_title["Tokyo Standard Time crate 🧂"]
    assert tokyo["date"] == "2026-08-20"
    assert tokyo["start"] == "19:30"
    assert tokyo["end"] == "20:15"
    assert "zone_note" not in tokyo


def test_a_moved_series_stops_the_day_before():
    events = calendarfetch.feed_events(GLAZE, "America/Phoenix")
    assert len(events) == 2
    master, later = events
    assert master["title"] == "Glaze check"
    assert master["date"] == "2026-08-05"
    assert master["start"] == "09:00"
    assert master["repeat"] == "weekly"
    assert master["repeat_until"] == "2026-08-18"
    assert master["exdates"] == ["2026-08-19"]
    assert later["title"] == "Glaze check later"
    assert later["date"] == "2026-08-19"
    assert later["start"] == "16:00"
    assert later["repeat"] == "weekly"


def test_the_written_file_round_trips():
    written = calendarfetch.events_ics([{
        "id": "ev-salt",
        "title": "Salt, east; bin 🧂",
        "date": "2026-08-19",
        "start": "09:30",
        "end": "10:00",
        "where": "Pier, 2",
        "notes": "line\nnext",
        "repeat": "weekly",
        "repeat_byday": ["WE", "FR"],
        "repeat_until": "2026-09-30",
        "exdates": ["2026-08-26"],
    }], "Europe/Berlin")
    assert "BEGIN:VTIMEZONE" in written
    assert "TZID:Europe/Berlin" in written
    assert "BEGIN:STANDARD" in written or "BEGIN:DAYLIGHT" in written
    assert "only works from" not in written
    assert "Salt\\, east\\; bin 🧂" in written
    assert "DESCRIPTION:line\\nnext" in written
    assert "RRULE:FREQ=WEEKLY" in written
    assert "BYDAY=WE,FR" in written
    assert "DTSTART;TZID=Europe/Berlin:20260819T093000" in written
    assert "🧂".encode() in written.encode("utf-8")
    again = calendarfetch.feed_events(written, "Europe/Berlin")
    assert len(again) == 1
    row = again[0]
    assert row["title"] == "Salt, east; bin 🧂"
    assert row["date"] == "2026-08-19"
    assert row["start"] == "09:30"
    assert row["end"] == "10:00"
    assert row["where"] == "Pier, 2"
    assert row["notes"] == "line\nnext"
    assert row["repeat"] == "weekly"
    assert row["repeat_byday"] == ["WE", "FR"]
    assert row["repeat_until"] == "2026-09-30"
    assert row["exdates"] == ["2026-08-26"]


def test_the_file_and_the_link_return_the_same_events(monkeypatch, tmp_path):
    import demopolicy
    monkeypatch.setattr(demopolicy, "is_demo", lambda mode=None: False)
    monkeypatch.setattr(calendarfetch, "fetch_calendar", lambda *_args, **_kwargs: SAMPLE)
    client = _fresh(monkeypatch, tmp_path, mode="demo", owner="")
    _owner, headers = _sign_in(client, "0x" + "6d" * 32)
    _agree_and_pin(client, headers)
    via_link = client.post(
        "/api/calendar/fetch",
        headers=headers,
        json={"url": "https://calendar.example/salt-room-8801.ics", "zone": ZONE},
    )
    via_file = client.post(
        "/api/calendar/read",
        headers=headers,
        json={"text": SAMPLE, "zone": ZONE},
    )
    assert via_link.status_code == 200, via_link.text
    assert via_file.status_code == 200, via_file.text
    assert via_link.json()["events"] == via_file.json()["events"]
    assert via_file.json()["events"][0]["title"] == "Salt room, east"
    blank = client.post("/api/calendar/read", headers=headers, json={"text": "   ", "zone": ZONE})
    assert blank.status_code == 400
    assert blank.json()["detail"] == "That file is not a calendar."
    refused = client.post(
        "/api/calendar/ics",
        headers=headers,
        json={"events": [], "zone": "Europe/Berlin", "extra": "nope"},
    )
    assert refused.status_code == 422
    written = client.post(
        "/api/calendar/ics",
        headers=headers,
        json={
            "zone": "Europe/Berlin",
            "events": [{
                "id": "ev-salt",
                "title": "Salt, east; bin 🧂",
                "date": "2026-08-19",
                "start": "09:30",
                "end": "10:00",
                "repeat": "weekly",
                "repeat_byday": ["WE", "FR"],
                "remind": "1h",
                "shared": True,
            }],
        },
    )
    assert written.status_code == 200, written.text
    body = written.json()["ics"]
    assert "BEGIN:VTIMEZONE" in body
    assert "Salt\\, east\\; bin 🧂" in body
