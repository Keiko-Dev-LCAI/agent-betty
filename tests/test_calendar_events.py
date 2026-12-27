"""A calendar link returns events, and one network cannot keep fetching pages."""

import calendarfetch
from fastapi.testclient import TestClient

from tests.test_api import _agree_and_pin, _fresh, _sign_in

FEED = "\r\n".join([
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "BEGIN:VEVENT",
    "UID:kiln-door-4418",
    "SUMMARY:Kiln door\r\n  check",
    "DTSTART:20261222T140000Z",
    "DTEND:20261222T153000Z",
    "LOCATION:Pier 4 kiln",
    "RRULE:FREQ=WEEKLY;BYDAY=TU;UNTIL=20270105",
    "END:VEVENT",
    "END:VCALENDAR",
])
PAGE = "Leave the side gate latched.\n" + FEED + "\nThe spare reel stays on the north rack.\n"
LINK = "https://calendar.example/kiln-door-4418.ics"
ZONE = "America/New_York"


def test_words_outside_a_calendar_are_dropped():
    events = calendarfetch.feed_events(PAGE, ZONE)
    assert len(events) == 1
    row = events[0]
    assert row["title"] == "Kiln door check"
    assert row["date"] == "2026-12-22"
    assert row["start"] == "09:00"
    assert row["end"] == "10:30"
    assert row["where"] == "Pier 4 kiln"
    assert row["repeat"] == "weekly"
    assert row["repeat_byday"] == ["TU"]
    assert row["repeat_until"] == "2027-01-05"
    dumped = str(events)
    assert "side gate" not in dumped
    assert "spare reel" not in dumped
    try:
        calendarfetch.feed_events("North kiln notes stay on this page.\nNo calendar here.\n", ZONE)
    except calendarfetch.CalendarFetchError as exc:
        assert "kiln notes" not in str(exc)
    else:
        raise AssertionError("a text page was accepted")
    try:
        calendarfetch.feed_events("BEGIN:VCALENDAR\nBEGIN:VEVENT\nSUMMARY:Nope\nEND:VEVENT\n", ZONE)
    except calendarfetch.CalendarFetchError:
        pass
    else:
        raise AssertionError("an unclosed calendar was accepted")


def _real_fetch(monkeypatch):
    """These checks follow the self-hosted fetch. A demo returns the sample calendar."""
    import demopolicy
    monkeypatch.setattr(demopolicy, "is_demo", lambda mode=None: False)


def test_the_route_returns_events_and_not_the_page(monkeypatch, tmp_path):
    _real_fetch(monkeypatch)
    monkeypatch.setattr(calendarfetch, "fetch_calendar", lambda *_args, **_kwargs: PAGE)
    client = _fresh(monkeypatch, tmp_path, mode="demo", owner="")
    _owner, headers = _sign_in(client, "0x" + "6d" * 32)
    _agree_and_pin(client, headers)
    got = client.post("/api/calendar/fetch", headers=headers, json={"url": LINK, "zone": ZONE})
    assert got.status_code == 200, got.text
    body = got.json()
    assert "text" not in body
    assert body["events"][0]["title"] == "Kiln door check"
    assert "side gate" not in got.text
    assert "spare reel" not in got.text
    assert "BEGIN" not in got.text
    monkeypatch.setattr(
        calendarfetch,
        "fetch_calendar",
        lambda *_args, **_kwargs: "North kiln notes stay on this page.\n",
    )
    refused = client.post("/api/calendar/fetch", headers=headers, json={"url": LINK, "zone": ZONE})
    assert refused.status_code == 400
    assert "kiln notes" not in refused.text
    assert refused.json()["detail"] == "That page is not a calendar."


def _fetch(client, headers, url=LINK):
    return client.post("/api/calendar/fetch", headers=headers, json={"url": url, "zone": ZONE})


def _open(app, host, key):
    client = TestClient(app, client=(host, 443))
    client.__enter__()
    _owner, headers = _sign_in(client, key)
    _agree_and_pin(client, headers)
    return client, headers


def test_one_sign_in_cannot_keep_fetching(monkeypatch, tmp_path):
    _real_fetch(monkeypatch)
    monkeypatch.setattr(calendarfetch, "fetch_calendar", lambda *_args, **_kwargs: FEED)
    app = _fresh(monkeypatch, tmp_path, mode="demo", owner="").app
    one, headers = _open(app, "203.0.113.61", "0x" + "6d" * 32)
    try:
        for _ in range(calendarfetch.FETCH_WALLET):
            got = _fetch(one, headers)
            assert got.status_code == 200, got.text
        blocked = _fetch(one, headers)
        assert blocked.status_code == 429
        assert blocked.json()["detail"] == "Calendar fetches for this sign-in are used up for now."
    finally:
        one.__exit__(None, None, None)
    other, other_headers = _open(app, "203.0.113.62", "0x" + "2e" * 32)
    try:
        assert _fetch(other, other_headers).status_code == 200
    finally:
        other.__exit__(None, None, None)


def test_one_network_cannot_keep_fetching_with_new_sign_ins(monkeypatch, tmp_path):
    _real_fetch(monkeypatch)
    monkeypatch.setattr(calendarfetch, "fetch_calendar", lambda *_args, **_kwargs: FEED)
    app = _fresh(monkeypatch, tmp_path, mode="demo", owner="").app
    left, left_headers = _open(app, "203.0.113.71", "0x" + "6d" * 32)
    right, right_headers = _open(app, "203.0.113.71", "0x" + "2e" * 32)
    third, third_headers = _open(app, "203.0.113.72", "0x" + "4b" * 32)
    try:
        half = calendarfetch.FETCH_IP // 2
        for _ in range(half):
            assert _fetch(left, left_headers).status_code == 200
            assert _fetch(right, right_headers).status_code == 200
        forged = right.post(
            "/api/calendar/fetch",
            headers={**right_headers, "x-forwarded-for": "198.51.100.20", "cf-connecting-ip": "198.51.100.21"},
            json={"url": LINK, "zone": ZONE},
        )
        assert forged.status_code == 429
        assert forged.json()["detail"] == "Calendar fetches from this network are used up for now."
        assert "Kiln door" not in forged.text
        assert _fetch(third, third_headers).status_code == 200
    finally:
        for client in (left, right, third):
            client.__exit__(None, None, None)
