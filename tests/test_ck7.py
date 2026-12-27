"""A stopped clock still shows the date before anyone saves it."""

from __future__ import annotations

import subprocess
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from importlib.metadata import version
from pathlib import Path
from zoneinfo import ZoneInfo

import time_machine

import clock
import scheduler
import typedwhen

ROOT = Path(__file__).resolve().parents[1]
ANCHOR = datetime(2026, 8, 19, 16, 0, tzinfo=timezone.utc)
KEY = "0x" + "4c" * 32
VENDOR = "v-cedar-0831"

# Today is Wednesday, August 19, 2026 in New York. Two dates means the nearer day and the week after.
PHRASES = (
    ("pay bill next Thursday", ("2026-08-20", "2026-08-27"), ""),
    ("Thursday after next", ("2026-08-27",), ""),
    ("end of month", ("2026-08-31",), ""),
    ("in two weeks", ("2026-09-02",), ""),
    ("January 3rd", ("2027-01-03",), ""),
    ("the 31st every month", ("2026-08-31",), ""),
    ("every other Friday", ("2026-08-28",), ""),
    ("first Monday of next month", ("2026-09-07",), ""),
    ("tomorrow 9pm", ("2026-08-20",), "21:00"),
    ("noon on the last business day", ("2026-08-31",), "12:00"),
    ("el jueves que viene", ("2026-08-20", "2026-08-27"), ""),
    ("fin de mes", ("2026-08-31",), ""),
    ("en dos semanas", ("2026-09-02",), ""),
    ("pasado mañana", ("2026-08-21",), ""),
    ("el viernes", ("2026-08-21", "2026-08-28"), ""),
    ("primer lunes de septiembre", ("2026-09-07",), ""),
    ("fin del mes que viene", ("2026-09-30",), ""),
    ("3 de enero", ("2027-01-03",), ""),
    ("mañana a las 9pm", ("2026-08-20",), "21:00"),
    ("en 2 semanas", ("2026-09-02",), ""),
)

ZONES = (
    "America/New_York",
    "America/Phoenix",
    "Asia/Kolkata",
    "Australia/Lord_Howe",
    "Europe/London",
)


def _changes(zone: str, year: int) -> list[date]:
    place = ZoneInfo(zone)
    found = []
    previous = None
    day = date(year, 1, 1)
    while day.year == year:
        offset = datetime(day.year, day.month, day.day, 12, tzinfo=place).utcoffset()
        if previous is not None and offset != previous:
            found.append(day)
        previous = offset
        day = clock.add_days(day, 1)
    return found


def test_time_machine_stays_a_test_pin():
    assert version("time-machine") == "3.6.0"
    runtime = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    tools = (ROOT / "requirements-dev.txt").read_text(encoding="utf-8")
    assert "time-machine" not in runtime
    assert "time-machine==3.6.0" in tools


def test_phrases_resolve_on_a_stopped_clock():
    today = date(2026, 8, 19)
    with time_machine.travel(ANCHOR, tick=False):
        assert clock.today_in_zone("America/New_York") == today
        for phrase, days, hhmm in PHRASES:
            got = typedwhen.resolve_phrase(phrase, today, "America/New_York")
            assert [row["date"] for row in got] == list(days), phrase
            assert [row["time"] for row in got] == [hhmm] * len(days), phrase
            assert all(row["label"] for row in got)
        noon = typedwhen.resolve_phrase("noon on the last business day", today)[0]
        assert noon["label"] == "Monday, August 31, 2026, 12:00 PM"
        evening = typedwhen.resolve_phrase("tomorrow 9pm", today)[0]
        assert evening["label"] == "Thursday, August 20, 2026, 9:00 PM"


def test_the_desk_shows_the_date_and_saves_nothing(monkeypatch, tmp_path):
    from eth_account import Account

    from tests.test_api import _agree_and_pin, _fresh, _sign_in

    owner = Account.from_key(KEY).address
    with time_machine.travel(ANCHOR, tick=False):
        client = _fresh(monkeypatch, tmp_path, owner=owner)
        _account, headers = _sign_in(client, KEY)
        _agree_and_pin(client, headers)
        before = client.get("/api/records", headers=headers)
        assert before.status_code == 200
        assert before.json()["records"] == []

        for phrase, days, hhmm in PHRASES:
            read = client.post(
                "/api/when/read",
                headers=headers,
                json={"phrase": phrase, "zone": "America/New_York"},
            )
            assert read.status_code == 200, phrase
            body = read.json()
            assert set(body) == {"readings", "zone"}
            assert body["zone"] == "America/New_York"
            assert [row["date"] for row in body["readings"]] == list(days), phrase
            assert [row["time"] for row in body["readings"]] == [hhmm] * len(days), phrase

        # The same instant is already Thursday on Lord Howe, so two weeks lands a day later.
        assert clock.today_in_zone("Australia/Lord_Howe") == date(2026, 8, 20)
        later = client.post(
            "/api/when/read",
            headers=headers,
            json={"phrase": "in two weeks", "zone": "Australia/Lord_Howe"},
        )
        assert later.status_code == 200
        assert later.json()["readings"][0]["date"] == "2026-09-03"
        assert later.json()["readings"][0]["time"] == ""

        after = client.get("/api/records", headers=headers)
        assert after.status_code == 200
        assert after.json()["records"] == []
        assert after.json().get("archive") == []


def test_a_phrase_cannot_set_a_money_date(monkeypatch, tmp_path):
    from eth_account import Account

    from tests.test_api import _agree_and_pin, _fresh, _sign_in

    phrase = "pay bill next Thursday"
    reading = typedwhen.resolve_phrase(phrase, date(2026, 8, 19))[0]
    owner = Account.from_key(KEY).address
    with time_machine.travel(ANCHOR, tick=False):
        client = _fresh(monkeypatch, tmp_path, owner=owner)
        _account, headers = _sign_in(client, KEY)
        _agree_and_pin(client, headers)

        remind = client.post(
            "/api/autopay/remind",
            headers=headers,
            json={"vendor_id": VENDOR, "dues": [phrase]},
        )
        assert remind.status_code == 422
        assert remind.json()["field"] == "dues"

        setup = client.post(
            "/api/autopay/setup",
            headers=headers,
            json={"when": phrase, "vendor_id": VENDOR},
        )
        assert setup.status_code == 422
        assert setup.json()["field"] == "when"

        runs = client.post("/api/runs", headers=headers, json={"today": phrase, "vendor_id": VENDOR})
        assert runs.status_code == 422
        assert runs.json()["field"] == "today"

        record = client.post("/api/records", headers=headers, json={"due_date": phrase})
        assert record.status_code == 422
        assert record.json()["field"] == "due_date"

        parsed = client.post("/api/records", headers=headers, json={"due_date": reading})
        assert parsed.status_code == 422
        assert parsed.json()["field"] == "due_date"

        listed = client.get("/api/records", headers=headers)
        assert listed.json()["records"] == []

    for name in ("autopay.py", "payrun.py", "markpaid.py", "autoapprove.py"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert "dateparser" not in text
        assert "typedwhen" not in text
        assert "resolve_phrase" not in text


def test_nine_stays_nine_across_each_change():
    expected = {
        "America/New_York": [date(2026, 3, 8), date(2026, 11, 1)],
        "America/Phoenix": [],
        "Asia/Kolkata": [],
        "Australia/Lord_Howe": [date(2026, 4, 5), date(2026, 10, 4)],
        "Europe/London": [date(2026, 3, 29), date(2026, 10, 25)],
    }
    for zone in ZONES:
        changes = _changes(zone, 2026)
        assert changes == expected[zone], zone
        days = [clock.add_days(day, shift) for day in changes for shift in (-1, 1)]
        if not days:
            days = [date(2026, 1, 15), date(2026, 7, 15)]
        epochs = []
        for day in days:
            epoch = clock.local_epoch(day, 9, 0, zone)
            epochs.append(epoch)
            moment = datetime.fromtimestamp(epoch, timezone.utc)
            with time_machine.travel(moment, tick=False):
                got = clock.local_parts(datetime.now(timezone.utc), zone)
            assert got == (day, 9, 0), zone
        if not changes:
            gap = epochs[1] - epochs[0]
            civil = (days[1] - days[0]).days * 86400
            assert gap == civil
        else:
            for change in changes:
                before = clock.local_epoch(clock.add_days(change, -1), 9, 0, zone)
                after = clock.local_epoch(clock.add_days(change, 1), 9, 0, zone)
                assert (after - before) != 2 * 86400, zone

    winter = clock.local_epoch(date(2026, 1, 15), 9, 0, "America/Phoenix")
    summer = clock.local_epoch(date(2026, 1, 15), 9, 0, "Asia/Kolkata")
    assert summer != winter
    assert winter - summer == int(12.5 * 3600)


def test_leap_day_month_end_and_new_year():
    assert clock.month_day(2028, 2, 29) == date(2028, 2, 29)
    assert clock.month_day(2026, 2, 29) == date(2026, 2, 28)
    assert clock.month_day(2026, 2, 31) == date(2026, 2, 28)
    assert clock.month_day(2026, 1, 31) == date(2026, 1, 31)
    assert clock.month_day(2026, 4, 31) == date(2026, 4, 30)
    assert clock.month_day(2026, 12, 31) == date(2026, 12, 31)
    assert clock.add_days(date(2026, 12, 31), 1) == date(2027, 1, 1)

    leap = datetime(2028, 2, 29, 16, 0, tzinfo=timezone.utc)
    with time_machine.travel(leap, tick=False):
        assert clock.today_in_zone("America/Phoenix") == date(2028, 2, 29)
        assert clock.local_parts(datetime.now(timezone.utc), "America/Phoenix")[1:] == (9, 0)

    short = datetime(2026, 3, 1, 6, 30, tzinfo=timezone.utc)
    with time_machine.travel(short, tick=False):
        assert clock.today_in_zone("America/Phoenix") == date(2026, 2, 28)

    rolled = clock.local_epoch(date(2026, 12, 31), 23, 0, "America/Phoenix") + 3600
    moment = datetime.fromtimestamp(rolled, timezone.utc)
    with time_machine.travel(moment, tick=False):
        assert clock.local_parts(datetime.now(timezone.utc), "America/Phoenix") == (date(2027, 1, 1), 0, 0)


def test_a_stopped_scheduler_fires_each_missed_key_once(tmp_path):
    assert scheduler.GRACE >= 3 * 24 * 3600
    path = tmp_path / "cedar-clock.db"
    fired = []
    sched = scheduler.build(path, lambda: fired.append("tick"))
    try:
        assert sched.running is False
        job = sched.get_job("betty-tick")
        assert job.coalesce is True
        assert job.misfire_grace_time == scheduler.GRACE
        assert fired == []
    finally:
        if sched.running:
            sched.shutdown(wait=False)

    start = datetime(2026, 3, 7, 14, 0, tzinfo=timezone.utc)
    with time_machine.travel(start, tick=False) as traveler:
        now = datetime.now(timezone.utc).timestamp()
        assert clock.local_parts(datetime.now(timezone.utc), "America/New_York") == (date(2026, 3, 7), 9, 0)
        assert scheduler.claim_leader(path, "cedar-a", now) is True
        assert scheduler.claim_leader(path, "cedar-b", now + 10) is False
        child = subprocess.run(
            [
                sys.executable,
                "-c",
                "import scheduler,sys; path,now=sys.argv[1],float(sys.argv[2]);"
                "raise SystemExit(0 if scheduler.claim_leader(path, 'cedar-b', now) is False else 1)",
                str(path),
                str(now + 20),
            ],
            cwd=ROOT,
            env={"PYTHONPATH": str(ROOT), "TMPDIR": tempfile.gettempdir()},
            capture_output=True,
            text=True,
            check=False,
        )
        assert child.returncode == 0, child.stderr
        assert scheduler.claim_money(path, "biz-cedar", "bill-cedar-0831", "2026-08-31", "autopay", now) is True
        assert scheduler.claim_money(path, "biz-cedar", "bill-cedar-0831", "2026-08-31", "autopay", now + 5) is False
        traveler.shift(timedelta(days=3))
        later = datetime.now(timezone.utc).timestamp()
        assert later - now == 3 * 86400
        # The UTC instant moved three days. Civil 9:00 is still 9:00 after the spring change.
        assert clock.local_parts(datetime.now(timezone.utc), "America/New_York") == (date(2026, 3, 10), 10, 0)
        nine = clock.local_epoch(date(2026, 3, 10), 9, 0, "America/New_York")
        assert clock.local_parts(datetime.fromtimestamp(nine, timezone.utc), "America/New_York") == (date(2026, 3, 10), 9, 0)
        assert scheduler.claim_money(path, "biz-cedar", "bill-cedar-0831", "2026-08-31", "autopay", later) is False
        assert scheduler.leader_public(path, later)["one"] is False
