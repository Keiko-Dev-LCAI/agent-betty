"""The clock keeps a wall time across a zone change and does not walk the 31st forward."""

import subprocess
from datetime import date, datetime, timezone
from pathlib import Path

import remindplan
from clock import expand_repeat, local_parts, moment_utc, monthly_at, parse_moment, zone

ROOT = Path(__file__).resolve().parents[1]


def test_nine_am_stays_nine_across_the_march_change():
    before = parse_moment("2026-03-07T14:00:00Z")
    after = parse_moment("2026-03-09T13:00:00Z")
    assert local_parts(before, "America/New_York") == (before.astimezone(zone("America/New_York")).date(), 9, 0)
    assert local_parts(after, "America/New_York")[1:] == (9, 0)
    phoenix = parse_moment("2026-03-09T16:00:00Z")
    assert local_parts(phoenix, "America/Phoenix")[1:] == (9, 0)


def test_the_31st_lands_on_the_last_day_of_a_short_month():
    stamps = monthly_at(datetime(2026, 1, 1, tzinfo=timezone.utc).date(), 31, "09:00", "Asia/Kolkata", 3)
    days = [local_parts(parse_moment(stamp), "Asia/Kolkata")[0].isoformat() for stamp in stamps]
    assert days == ["2026-01-31", "2026-02-28", "2026-03-31"]
    assert [local_parts(parse_moment(stamp), "Asia/Kolkata")[1:] for stamp in stamps] == [(9, 0), (9, 0), (9, 0)]


def test_a_long_monthly_span_keeps_the_31st_and_does_not_stop_at_twenty():
    start = date(2024, 5, 31)
    days = expand_repeat(start, "monthly", date(2027, 4, 30), 20)
    assert len(days) == 36
    assert days[1] == date(2024, 6, 30)
    assert days[2] == date(2024, 7, 31)
    assert date(2024, 7, 30) not in days
    assert len(expand_repeat(date(2028, 8, 1), "daily", date(2028, 8, 25), 20)) == 25


def test_nine_am_holds_across_the_lord_howe_half_hour():
    place = zone("Australia/Lord_Howe")
    before = datetime(2026, 4, 4, 9, 0, tzinfo=place)
    after = datetime(2026, 4, 6, 9, 0, tzinfo=place)
    assert local_parts(before, "Australia/Lord_Howe")[1:] == (9, 0)
    assert local_parts(after, "Australia/Lord_Howe")[1:] == (9, 0)
    assert before.astimezone(timezone.utc).minute != after.astimezone(timezone.utc).minute


def test_the_soonest_reminders_stay_when_the_list_is_long():
    now = 1_800_000_000.0
    raw = [{"epoch": now + 5000 - index, "kind": "event"} for index in range(600)]
    cleaned = remindplan.clean_items(raw, now, cap=500)
    assert len(cleaned) == 500
    assert cleaned[0]["epoch"] == now + 4401
    assert cleaned[-1]["epoch"] == now + 4900
    assert now + 5000 not in {row["epoch"] for row in cleaned}


def test_a_stored_moment_is_utc_with_z():
    raw = datetime(2026, 12, 24, 14, 30, tzinfo=zone("Europe/London"))
    stored = moment_utc(raw)
    assert stored.endswith("Z")
    assert parse_moment(stored).hour == 14
    assert parse_moment(stored).minute == 30


def test_the_browser_clock_lists_a_long_month_and_a_twelve_hour_time():
    script = r"""
import { expandRepeat, formatListed, setClock24 } from "./static/js/clock.js";
const days = expandRepeat("2024-05-31", "monthly", "2027-04-30", 20);
if (days.length !== 36) throw new Error("count " + days.length);
if (days[1] !== "2024-06-30" || days[2] !== "2024-07-31") throw new Error(days.slice(0, 3).join(","));
setClock24(false);
const morning = formatListed("2028-11-12", "09:00", "America/Phoenix");
if (!morning.includes("9:00") || !morning.includes("AM") || !morning.includes("Nov")) throw new Error(morning);
setClock24(true);
const digits = formatListed("2028-11-12", "09:00", "America/Phoenix");
if (digits.includes("AM") || digits.includes("PM")) throw new Error(digits);
if (!digits.includes("09")) throw new Error(digits);
console.log("ok");
"""
    ran = subprocess.run(
        ["node", "--input-type=module", "--eval", script],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert ran.returncode == 0, ran.stderr + ran.stdout
    assert ran.stdout.strip() == "ok"
