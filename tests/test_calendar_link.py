"""Company calendar links stay encrypted, and the fetch route does not keep the address."""

import socket
import sqlite3
from pathlib import Path

import httpx

import calendarfetch
from tests.test_api import _accept, _agree_and_pin, _fresh, _sign_in

ROOT = Path(__file__).resolve().parents[1]
IV = "iv-iv-iv-iv"
CT = "cipher-text-ok"
PUBLIC = "93.184.216.34"
MARKER = "https://calendar.example/feed-marker-9f3c.ics"


def _resolve(host, *_args, **_kwargs):
    if host == "calendar.example":
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (PUBLIC, 0))]
    raise socket.gaierror(host)


def _client(handler):
    return httpx.MockTransport(handler)


def test_fetch_limits_and_private_addresses():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        path = request.url.path
        if path == "/big":
            return httpx.Response(200, headers={"content-type": "text/calendar"}, content=b"A" * (calendarfetch.MAX_BYTES + 1))
        if path == "/html":
            return httpx.Response(200, headers={"content-type": "text/html"}, content=b"BEGIN:VCALENDAR")
        if path == "/ok":
            return httpx.Response(200, headers={"content-type": "text/calendar; charset=utf-8"}, content=b"BEGIN:VCALENDAR")
        if path == "/plain":
            return httpx.Response(200, headers={"content-type": "text/plain"}, content=b"BEGIN:VCALENDAR")
        if path == "/hop0":
            return httpx.Response(302, headers={"location": "https://calendar.example/hop1"})
        if path == "/hop1":
            return httpx.Response(302, headers={"location": "https://calendar.example/hop2"})
        if path == "/hop2":
            return httpx.Response(302, headers={"location": "https://calendar.example/hop3"})
        if path == "/hop3":
            return httpx.Response(200, headers={"content-type": "text/calendar"}, content=b"BEGIN:VCALENDAR")
        if path == "/many0":
            return httpx.Response(302, headers={"location": "https://calendar.example/many1"})
        if path == "/many1":
            return httpx.Response(302, headers={"location": "https://calendar.example/many2"})
        if path == "/many2":
            return httpx.Response(302, headers={"location": "https://calendar.example/many3"})
        if path == "/many3":
            return httpx.Response(302, headers={"location": "https://calendar.example/many4"})
        if path == "/to-private":
            return httpx.Response(302, headers={"location": "https://127.0.0.1/hidden-marker"})
        return httpx.Response(404)

    transport = _client(handler)
    text = calendarfetch.fetch_calendar(
        "webcal://calendar.example/ok", allow_private=False, transport=transport, resolve=_resolve,
    )
    assert text.startswith("BEGIN:VCALENDAR")
    assert seen[-1] == "https://calendar.example/ok"
    plain = calendarfetch.fetch_calendar(
        "https://calendar.example/plain", allow_private=False, transport=transport, resolve=_resolve,
    )
    assert "BEGIN" in plain
    hopped = calendarfetch.fetch_calendar(
        "https://calendar.example/hop0", allow_private=False, transport=transport, resolve=_resolve,
    )
    assert hopped.startswith("BEGIN")
    assert "https://calendar.example/hop3" in seen
    try:
        calendarfetch.fetch_calendar(
            "https://calendar.example/many0", allow_private=False, transport=transport, resolve=_resolve,
        )
    except calendarfetch.CalendarFetchError as exc:
        assert "calendar.example" not in str(exc)
    else:
        raise AssertionError("a fourth redirect was followed")
    assert "https://calendar.example/many4" not in seen
    before = len(seen)
    try:
        calendarfetch.fetch_calendar(
            "https://calendar.example/to-private", allow_private=False, transport=transport, resolve=_resolve,
        )
    except calendarfetch.CalendarFetchError as exc:
        assert "127.0.0.1" not in str(exc)
    else:
        raise AssertionError("a private redirect was fetched")
    assert not any("127.0.0.1" in item for item in seen[before:])
    for raw in (
        "http://127.0.0.1/x",
        "http://10.2.3.4/x",
        "http://192.168.4.5/x",
        "https://10.2.3.4/x",
        "https://192.168.4.5/x",
        "https://127.0.0.1/x",
        "https://169.254.169.254/x",
        "https://user:secret-token-zz@calendar.example/ok",
    ):
        try:
            calendarfetch.fetch_calendar(raw, allow_private=False, transport=transport, resolve=_resolve)
        except calendarfetch.CalendarFetchError as exc:
            assert "secret-token-zz" not in str(exc)
            assert "127.0.0.1" not in str(exc)
            assert "10.2.3.4" not in str(exc)
        else:
            raise AssertionError(raw)
    try:
        calendarfetch.fetch_calendar(
            "https://calendar.example/html", allow_private=False, transport=transport, resolve=_resolve,
        )
    except calendarfetch.CalendarFetchError:
        pass
    else:
        raise AssertionError("html was accepted")
    try:
        calendarfetch.fetch_calendar(
            "https://calendar.example/big", allow_private=False, transport=transport, resolve=_resolve,
        )
    except calendarfetch.CalendarFetchError as exc:
        assert "calendar.example" not in str(exc)
    else:
        raise AssertionError("an oversize feed was accepted")
    allowed = calendarfetch.fetch_calendar(
        "https://10.9.8.7/ok", allow_private=True, transport=transport, resolve=_resolve,
    )
    assert allowed.startswith("BEGIN")
    try:
        calendarfetch.fetch_calendar(
            "https://127.0.0.1/ok", allow_private=True, transport=transport, resolve=_resolve,
        )
    except calendarfetch.CalendarFetchError as exc:
        assert "127.0.0.1" not in str(exc)
    else:
        raise AssertionError("loopback was allowed")
    source = (ROOT / "calendarfetch.py").read_text(encoding="utf-8").lower()
    for word in ("google", "outlook", "icloud", "office365"):
        assert word not in source


def test_demo_ignores_a_private_link_and_does_not_store_it(monkeypatch, tmp_path, caplog):
    monkeypatch.setenv("CALENDAR_ALLOW_PRIVATE", "1")
    client = _fresh(monkeypatch, tmp_path, mode="demo", owner="")
    _owner, headers = _sign_in(client, "0x" + "11" * 32)
    _agree_and_pin(client, headers)
    calls = []

    def never(*_args, **_kwargs):
        calls.append("fetch")
        raise AssertionError("a demo fetched the pasted link")

    monkeypatch.setattr(calendarfetch, "fetch_calendar", never)
    before = client.get("/api/activity", headers=headers).json()["entries"]
    for raw in ("http://127.0.0.1/hidden", "http://10.4.4.4/hidden", "http://192.168.9.9/hidden", "https://10.4.4.4/hidden"):
        got = client.post("/api/calendar/fetch", headers=headers, json={"url": raw})
        assert got.status_code == 200, got.text
        body = got.json()
        assert body["practice"] is True
        assert body["events"][0]["title"].startswith("Practice")
        assert "127.0.0.1" not in got.text
        assert "10.4.4.4" not in got.text
        assert "192.168.9.9" not in got.text
    assert calls == []
    after = client.get("/api/activity", headers=headers).json()["entries"]
    assert len(after) == len(before) + 4
    stored = " ".join(str(row.get("target") or "") for row in after)
    assert "127.0.0.1" not in stored
    assert "10.4.4.4" not in stored
    assert "192.168.9.9" not in stored
    blob = (tmp_path / "agentbetty.db").read_bytes()
    assert b"10.4.4.4" not in blob
    assert b"192.168.9.9" not in blob
    assert b"127.0.0.1/hidden" not in blob
    assert "10.4.4.4" not in caplog.text
    made = client.post("/api/records", headers=headers, json={
        "kind": "calendar_link", "id": "cl-1", "iv": IV, "ciphertext": CT,
        "activity": {"action": "vault_add", "target": MARKER},
    })
    assert made.status_code == 200, made.text
    removed = client.delete("/api/records/cl-1", headers=headers)
    assert removed.status_code == 200, removed.text
    con = sqlite3.connect(tmp_path / "agentbetty.db")
    activity = " ".join(str(cell) for row in con.execute("SELECT action, target, details_ct FROM activity") for cell in row)
    con.close()
    assert MARKER not in activity
    approver_key = "0x" + "22" * 32
    from eth_account import Account
    invited = client.post("/api/members/invite", headers=headers, json={
        "wallet": Account.from_key(approver_key).address, "payment_pin": "482913",
    })
    assert invited.status_code == 200, invited.text
    _accept(client, approver_key, invited.json()["business_id"])
    _person, other = _sign_in(client, approver_key)
    _agree_and_pin(client, other, "135790")
    blocked = client.post("/api/records", headers=other, json={
        "kind": "calendar_link", "id": "cl-2", "iv": IV, "ciphertext": CT,
    })
    assert blocked.status_code == 403


def test_self_hosted_private_flag_is_off_unless_set(monkeypatch, tmp_path):
    monkeypatch.delenv("CALENDAR_ALLOW_PRIVATE", raising=False)
    calls = []

    def fake(url, *, allow_private=False, transport=None, resolve=None, mode=None):
        calls.append(allow_private)
        assert url == MARKER
        return "\r\n".join([
            "BEGIN:VCALENDAR",
            "BEGIN:VEVENT",
            "SUMMARY:Kiln door check",
            "DTSTART:20261222T140000Z",
            "END:VEVENT",
            "END:VCALENDAR",
        ])

    monkeypatch.setattr(calendarfetch, "fetch_calendar", fake)
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    got = client.post("/api/calendar/fetch", headers=headers, json={"url": MARKER, "zone": "America/New_York"})
    assert got.status_code == 200, got.text
    body = got.json()
    assert "text" not in body
    assert body["events"][0]["title"] == "Kiln door check"
    assert body["events"][0]["date"] == "2026-12-22"
    assert body["events"][0]["start"] == "09:00"
    assert "BEGIN" not in got.text
    assert calls == [False]
    import server
    from tests.bzutil import stored_bytes

    blob = stored_bytes(tmp_path / "agentbetty.db", server.app.state.box.db.conn)
    assert b"feed-marker-9f3c" not in blob


def test_browser_shows_linked_events_without_the_address(tmp_path):
    import subprocess

    from tests.bzutil import js_dir, node

    folder = js_dir(tmp_path)
    script = r"""
import { askBlock } from "./ask.js";
import { buildBriefing } from "./briefing.js";
import { calendarPage, cleanLink, updatedLabel, LINK_HELP } from "./calendar.js";
const secret = "https://calendar.example/feed-marker-9f3c.ics";
const cleaned = cleanLink({ name: "  Shop floor  ", url: secret, color: "#2A6FDB" });
if (!cleaned || cleaned.name !== "Shop floor" || cleaned.color !== "#2A6FDB") process.exit(2);
if (cleanLink({ name: "", url: secret })) process.exit(3);
const now = Date.UTC(2026, 11, 19, 18, 0, 0);
if (updatedLabel(now - 3 * 60000, now) !== "Updated 3 min ago") process.exit(4);
const state = {
  today: "2026-12-19",
  now,
  me: { effective_role: "owner" },
  docs: {
    profile: { timezone: "America/New_York" },
    bills: [],
    events: [],
    contacts: [],
    calendar_links: [{ id: "cl-1", name: "Shop floor", color: "#2A6FDB", url: secret }],
  },
  calFeeds: {
    "cl-1": {
      at: now - 3 * 60000,
      events: [{ title: "North dock", date: "2026-12-22", start: "14:00", end: "15:00", all_day: false, repeat: "none" }],
      error: "Couldn't read the Shop floor calendar. Check the link.",
    },
  },
  calView: "day",
  calDay: "2026-12-22",
  calLinkOpen: true,
};
const day = calendarPage(state);
if (!day.includes(LINK_HELP)) process.exit(5);
if (!day.includes("From Shop floor")) process.exit(6);
if (!day.includes("North dock · 14:00")) process.exit(7);
if (!day.includes("Updated 3 min ago")) process.exit(8);
if (!day.includes("Couldn&#39;t read the Shop floor calendar. Check the link.")) process.exit(9);
if (day.includes(secret) || day.includes("feed-marker")) process.exit(10);
if (day.includes("cal-delete")) process.exit(11);
if (!day.includes('data-view="week"') || !day.includes('data-view="month"') || !day.includes('data-view="agenda"')) process.exit(12);
for (const view of ["week", "month", "agenda"]) {
  const html = calendarPage({ ...state, calView: view, calCursor: "2026-12-22", calLinkOpen: false });
  if (!html.includes("North dock · 14:00") || !html.includes("From Shop floor")) process.exit(13);
  if (html.includes(secret)) process.exit(14);
}
const block = askBlock("what's on the company calendar next week?", {
  bills: [], events: [], link_events: [{ title: "North dock", date: "2026-12-22", start: "14:00", all_day: false, repeat: "none", from: "Shop floor" }],
}, "", "2026-12-19");
if (!block.includes("2026-12-22 14:00 North dock from Shop floor")) process.exit(15);
const brief = buildBriefing({
  role: "owner", today: "2026-12-19", bills: [], events: [], vendors: [],
  linkEvents: [
    { title: "North dock", date: "2026-12-22", start: "14:00", all_day: false, repeat: "none", from: "Shop floor" },
    { title: "Morning count", date: "2026-12-19", start: "09:00", all_day: false, repeat: "none", from: "Shop floor" },
  ],
});
const facts = JSON.stringify(brief.facts);
if (!facts.includes("North dock from Shop floor") || !facts.includes("2026-12-22")) process.exit(16);
if (!facts.includes("Morning count from Shop floor")) process.exit(17);
const today = brief.sections.find((section) => section.id === "today");
if (!today.items.some((row) => row.title.includes("Morning count from Shop floor"))) process.exit(18);
const company = brief.sections.find((section) => section.id === "company");
if (!company || !company.items.some((row) => row.due === "2026-12-22")) process.exit(19);
if (JSON.stringify(brief).includes(secret)) process.exit(20);
console.log("ok");
"""
    ran = subprocess.run([node(), "--input-type=module", "--eval", script], cwd=folder, capture_output=True, text=True, check=False)  # noqa: S603  argument list is written here; the shell is not used
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"
