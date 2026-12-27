"""A long calendar file is stopped, and it cannot crowd out the rest of the app."""

import multiprocessing
import pickle
import threading
import time

import calendarfetch
from eth_account import Account

from tests.test_api import _agree_and_pin, _fresh, _sign_in
from tests.test_calendar_budget import TOO_LONG, _file, _good

BUSY = "Betty is busy. Try again."


def _long(number):
    return [
        f"UID:long-{number}",
        "DTSTART;VALUE=DATE:20260105",
        "SUMMARY:Long day",
        "RRULE:FREQ=SECONDLY",
    ]


def test_twenty_long_files_stop_and_a_normal_file_is_still_read(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, "demo", owner="")
    companies = []
    for _company in range(4):
        _who, headers = _sign_in(client, Account.create())
        _agree_and_pin(client, headers)
        companies.append(headers)
    slow_text = _file([_long(1)])
    outcomes = []
    health = []

    def slow(index):
        headers = companies[index % len(companies)]
        got = client.post("/api/calendar/read", headers=headers, json={"text": slow_text, "zone": "UTC"})
        body = got.json() if got.status_code == 200 else {}
        outcomes.append((got.status_code, body.get("note") or "", body.get("events") or []))

    def watch_health():
        end = time.perf_counter() + 1.2
        while time.perf_counter() < end:
            started = time.perf_counter()
            got = client.get("/api/health")
            health.append((got.status_code, time.perf_counter() - started))
            time.sleep(0.05)

    first = threading.Thread(target=slow, args=(0,))
    first.start()
    deadline = time.perf_counter() + 5
    while calendarfetch.reader_load()[0] < 1:
        assert time.perf_counter() < deadline
        time.sleep(0.02)
    time.sleep(0.4)
    ordinary = client.post(
        "/api/calendar/read",
        headers=companies[1],
        json={"text": _file([_good()]), "zone": "UTC"},
    )
    rest = [threading.Thread(target=slow, args=(index,)) for index in range(1, 20)]
    watcher = threading.Thread(target=watch_health)
    watcher.start()
    for thread in rest:
        thread.start()
    first.join(15)
    for thread in rest:
        thread.join(15)
    watcher.join(5)

    assert ordinary.status_code == 200, ordinary.text
    assert [row["title"] for row in ordinary.json()["events"]] == ["Good day"]
    assert len(outcomes) == 20
    assert all(code == 200 and events == [] for code, _note, events in outcomes)
    notes = [note for _code, note, _events in outcomes]
    # Only a file that actually started can run out of time. The rest waited
    # and were never read, so they are busy rather than too long.
    assert 1 <= notes.count(TOO_LONG) <= 4
    assert notes.count(BUSY) >= 14
    assert set(notes) <= {TOO_LONG, BUSY}
    assert health
    assert all(code == 200 and waited < 1 for code, waited in health)
    assert calendarfetch.reader_load()[0] == 0
    assert calendarfetch.reader_load()[1] <= calendarfetch._READERS
    assert multiprocessing.get_context("spawn").active_children() == []


def _daily(number):
    return [
        f"UID:daily-{number}",
        "DTSTART;VALUE=DATE:20260105",
        "SUMMARY:Daily meeting",
        "RRULE:FREQ=DAILY",
    ]


def _no_readers_left():
    assert calendarfetch.reader_load()[0] == 0
    assert multiprocessing.get_context("spawn").active_children() == []


def test_a_big_answer_comes_back_before_the_time_limit():
    text = _file([_daily(number) for number in range(10)])
    started = time.perf_counter()
    found = calendarfetch.read_for_request(text, "UTC")
    elapsed = time.perf_counter() - started
    assert len(found.events) == 10
    assert [row["title"] for row in found.events] == ["Daily meeting"] * 10
    assert found.note == ""
    assert elapsed < 1.8
    assert len(pickle.dumps(("ok", found.events, found.note))) > 64 * 1024
    _no_readers_left()


def test_four_ordinary_files_are_all_read():
    text = _file([_good()])
    found = []

    def read():
        got = calendarfetch.read_for_request(text, "UTC")
        title = got.events[0]["title"] if got.events else ""
        found.append((title, got.note))

    threads = [threading.Thread(target=read) for _number in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(10)
    assert len(found) == 4
    assert found == [("Good day", "")] * 4
    _no_readers_left()


def test_one_long_file_is_stopped_and_no_reader_is_left():
    started = time.perf_counter()
    found = calendarfetch.read_for_request(_file([_long(1)]), "UTC")
    elapsed = time.perf_counter() - started
    assert found.events == []
    assert found.note == TOO_LONG
    assert elapsed < 4
    _no_readers_left()
