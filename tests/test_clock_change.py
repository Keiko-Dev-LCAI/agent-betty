"""A wall time on a clock-change day reads back as the same time on the page and the server."""

import json
import subprocess
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import clock

ROOT = Path(__file__).resolve().parents[1]

# Both change days in 2026. Lord Howe moves by half an hour.
# Sydney and Auckland are south of the equator.
ZONES = {
    "America/New_York": ("2026-03-08", "2026-11-01"),
    "America/Chicago": ("2026-03-08", "2026-11-01"),
    "Europe/London": ("2026-03-29", "2026-10-25"),
    "Australia/Lord_Howe": ("2026-04-05", "2026-10-04"),
    "Australia/Sydney": ("2026-04-05", "2026-10-04"),
    "Pacific/Auckland": ("2026-04-05", "2026-09-27"),
}


def _day(text: str) -> date:
    year, month, dom = (int(part) for part in text.split("-"))
    return date(year, month, dom)


def _page(cases: list[list[str]]) -> list[dict]:
    script = (
        'import { wallEpoch, wallInZone } from "./static/js/clock.js";\n'
        f"const cases = {json.dumps(cases)};\n"
        "const out = [];\n"
        "for (const [zone, day, hhmm] of cases) {\n"
        "  const epoch = wallEpoch(day, hhmm, zone);\n"
        "  const wall = wallInZone(epoch, zone);\n"
        "  out.push({ zone, day, hhmm, epoch, date: wall.date, start: wall.start });\n"
        "}\n"
        "console.log(JSON.stringify(out));\n"
    )
    ran = subprocess.run(
        ["node", "--input-type=module", "--eval", script],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert ran.returncode == 0, ran.stderr + ran.stdout
    return json.loads(ran.stdout)


def test_every_hour_of_both_change_days_matches_on_the_page_and_the_server():
    cases = []
    for zone, days in ZONES.items():
        for day in days:
            for hour in range(24):
                for minute in (0, 30):
                    cases.append([zone, day, f"{hour:02d}:{minute:02d}"])
    page = _page(cases)
    assert len(page) == len(cases)
    for row, (zone, day_text, hhmm) in zip(page, cases):
        hour, minute = (int(part) for part in hhmm.split(":"))
        day = _day(day_text)
        server = clock.local_epoch(day, hour, minute, zone)
        assert int(row["epoch"]) == int(server), (zone, day_text, hhmm, row["epoch"], server)
        back = datetime.fromtimestamp(server, timezone.utc)
        got_day, got_hour, got_minute = clock.local_parts(back, zone)
        assert row["date"] == got_day.isoformat()
        assert row["start"] == f"{got_hour:02d}:{got_minute:02d}"


def test_new_york_spring_morning_reads_back_as_the_same_wall_time():
    zone = "America/New_York"
    day = date(2026, 3, 8)
    three = clock.local_epoch(day, 3, 30, zone)
    six = clock.local_epoch(day, 6, 0, zone)
    assert clock.local_parts(datetime.fromtimestamp(three, timezone.utc), zone) == (day, 3, 30)
    assert clock.local_parts(datetime.fromtimestamp(six, timezone.utc), zone) == (day, 6, 0)
    page = _page([[zone, "2026-03-08", "03:30"], [zone, "2026-03-08", "06:00"]])
    assert int(page[0]["epoch"]) == int(three)
    assert page[0]["start"] == "03:30"
    assert int(page[1]["epoch"]) == int(six)
    assert page[1]["start"] == "06:00"


def test_a_missing_time_keeps_the_offset_from_before_the_jump():
    zone = "America/New_York"
    day = date(2026, 3, 8)
    missing = clock.local_epoch(day, 2, 30, zone)
    landed = clock.local_epoch(day, 3, 30, zone)
    assert missing == landed
    assert clock.local_parts(datetime.fromtimestamp(missing, timezone.utc), zone) == (day, 3, 30)
    page = _page([[zone, "2026-03-08", "02:30"]])
    assert int(page[0]["epoch"]) == int(missing)
    assert page[0]["start"] == "03:30"


def test_a_repeated_hour_uses_the_earlier_instant():
    zone = "America/New_York"
    day = date(2026, 11, 1)
    earlier = clock.local_epoch(day, 1, 30, zone)
    later = datetime(2026, 11, 1, 1, 30, tzinfo=ZoneInfo(zone), fold=1).timestamp()
    assert later == earlier + 3600
    assert clock.local_parts(datetime.fromtimestamp(earlier, timezone.utc), zone) == (day, 1, 30)
    page = _page([[zone, "2026-11-01", "01:30"]])
    assert int(page[0]["epoch"]) == int(earlier)
    assert page[0]["start"] == "01:30"


def test_lord_howe_half_hour_uses_the_same_choice():
    zone = "Australia/Lord_Howe"
    gap = date(2026, 10, 4)
    missing = clock.local_epoch(gap, 2, 0, zone)
    landed = clock.local_epoch(gap, 2, 30, zone)
    assert missing == landed
    assert clock.local_parts(datetime.fromtimestamp(missing, timezone.utc), zone) == (gap, 2, 30)
    overlap = date(2026, 4, 5)
    earlier = clock.local_epoch(overlap, 1, 30, zone)
    later = datetime(2026, 4, 5, 1, 30, tzinfo=ZoneInfo(zone), fold=1).timestamp()
    assert later == earlier + 1800
    page = _page([
        [zone, "2026-10-04", "02:00"],
        [zone, "2026-04-05", "01:30"],
    ])
    assert int(page[0]["epoch"]) == int(missing)
    assert page[0]["start"] == "02:30"
    assert int(page[1]["epoch"]) == int(earlier)
    assert page[1]["start"] == "01:30"


def test_sydney_south_of_the_equator_uses_the_same_choice():
    zone = "Australia/Sydney"
    gap = date(2026, 10, 4)
    missing = clock.local_epoch(gap, 2, 30, zone)
    landed = clock.local_epoch(gap, 3, 30, zone)
    assert missing == landed
    overlap = date(2026, 4, 5)
    earlier = clock.local_epoch(overlap, 2, 30, zone)
    later = datetime(2026, 4, 5, 2, 30, tzinfo=ZoneInfo(zone), fold=1).timestamp()
    assert later == earlier + 3600
    page = _page([
        [zone, "2026-10-04", "02:30"],
        [zone, "2026-04-05", "02:30"],
    ])
    assert int(page[0]["epoch"]) == int(missing)
    assert page[0]["start"] == "03:30"
    assert int(page[1]["epoch"]) == int(earlier)
    assert page[1]["start"] == "02:30"
