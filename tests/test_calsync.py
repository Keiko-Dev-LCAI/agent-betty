"""Outlook and Google stay off. Replies are recorded. Nothing is sent."""

from pathlib import Path

import calsync
import rolegate
from agents_a2a import open_server_invoice
from tests.test_api import _agree_and_pin, _fresh, _sign_in

DESK = "A desktop calendar stays on an .ics file or the shared link. Outlook and Google stay off until this company connects them."
DOCK = "cal-dock-4418"
YARD = "cal-yard-4419"
GLASS = "cal-glass-5520"
TOKEN = "tok-dock-4418"
GLASS_TOKEN = "tok-glass-5520"


def _by_remote(rows, remote_id):
    found = [row for row in rows if row.get("remote_id") == remote_id]
    assert len(found) == 1
    return found[0]


def test_the_screen_names_the_desktop_limit():
    text = Path("static/js/calendar.js").read_text()
    assert DESK == calsync.DESKTOP_LIMIT
    assert DESK in text
    assert 'id="cal-desktop-limit"' in text
    assert "cal-sync" in Path("static/js/app.js").read_text()


def test_sync_routes_stay_with_the_owner():
    assert rolegate.TABLE[("POST", "/api/calendar/sync")] == rolegate.OWNER
    assert rolegate.TABLE[("POST", "/api/calendar/sync/connect")] == rolegate.OWNER
    assert rolegate.TABLE[("POST", "/api/calendar/sync/list")] == rolegate.OWNER


def test_a_token_does_not_open_as_an_invoice(tmp_path):
    secret = "desk-seal-4418"
    biz = "biz-dock-4418"
    other = "biz-yard-4419"
    iv, ct = calsync.seal_token(secret, biz, TOKEN)
    again_iv, again_ct = calsync.seal_token(secret, biz, TOKEN)
    assert iv != again_iv
    assert calsync.open_token(secret, biz, iv, ct) == TOKEN
    assert calsync.open_token(secret, other, iv, ct) == ""
    failed = False
    try:
        open_server_invoice(secret, biz, iv, ct)
    except Exception:
        failed = True
    assert failed is True
    path = tmp_path / "tokens.db"
    calsync.save_token(path, secret, biz, "outlook", TOKEN)
    assert calsync.has_token(path, biz, "outlook") is True
    assert TOKEN not in path.read_bytes().decode("utf-8", "ignore")
    assert calsync.open_token_row(path, secret, biz, "outlook") == TOKEN
    calsync.revoke_token(path, biz, "outlook")
    assert calsync.has_token(path, biz, "outlook") is False
    assert calsync.open_token_row(path, secret, biz, "outlook") == ""


def test_newest_change_wins_and_unpicked_calendars_stay_out():
    local = [
        {"id": "e-dock", "remote_id": "rem-dock-4418", "calendar_id": DOCK, "title": "Coil the spare line", "date": "2026-09-14", "start": "07:40", "updated": 100, "made_by": "betty"},
        {"id": "e-yard", "remote_id": "rem-yard-4419", "calendar_id": YARD, "title": "Count the bins", "date": "2026-09-15", "start": "11:05", "updated": 80, "made_by": "betty"},
        {"id": "e-pier", "remote_id": "", "calendar_id": "", "title": "Walk the pier", "date": "2026-09-16", "start": "16:20", "updated": 50, "made_by": "betty"},
        {"id": "e-mark", "remote_id": "rem-mark-4422", "calendar_id": DOCK, "title": "Mark the tide board", "date": "2026-09-18", "start": "06:00", "updated": 40, "marked": True},
    ]
    remote = [
        {"remote_id": "rem-dock-4418", "calendar_id": DOCK, "title": "Coil the north line", "date": "2026-09-14", "start": "08:10", "updated": 250},
        {"remote_id": "rem-yard-4419", "calendar_id": YARD, "title": "Count the crates", "date": "2026-09-15", "start": "11:05", "updated": 80},
        {"remote_id": "rem-shed-4421", "calendar_id": "cal-shed-4421", "title": "Leave the shed locked", "date": "2026-09-20", "start": "09:00", "updated": 20},
        {"remote_id": "rem-guest-4423", "calendar_id": DOCK, "title": "Guest walk on the dock", "date": "2026-09-19", "start": "13:15", "updated": 20, "made_by": "betty"},
        {"remote_id": "rem-mark-4422", "calendar_id": DOCK, "title": "Mark the tide post", "date": "2026-09-18", "start": "06:30", "updated": 90},
    ]
    merged = calsync.apply(local, remote, [DOCK, YARD])
    titles = [row["title"] for row in merged["events"]]
    assert "Leave the shed locked" not in titles
    dock = _by_remote(merged["events"], "rem-dock-4418")
    assert dock["title"] == "Coil the north line"
    assert dock["sync_note"] == calsync.NOTE_REMOTE
    assert dock["made_by"] == "betty"
    yard = _by_remote(merged["events"], "rem-yard-4419")
    assert yard["title"] == "Count the bins"
    assert yard["sync_note"] == calsync.NOTE_TIE
    guest = _by_remote(merged["events"], "rem-guest-4423")
    assert guest["made_by"] == ""
    assert guest["marked"] is False
    mark = _by_remote(merged["events"], "rem-mark-4422")
    assert mark["title"] == "Mark the tide post"
    assert mark["marked"] is True
    assert mark["sync_note"] == calsync.NOTE_REMOTE
    written = {row["remote_id"] for row in merged["write_back"]}
    assert written == {"rem-dock-4418", "rem-yard-4419", "rem-mark-4422"}
    assert "Walk the pier" in titles
    quiet = calsync.apply(local, remote, [])
    assert quiet["write_back"] == []
    assert len(quiet["events"]) == len(local)


def test_a_newer_local_change_is_kept():
    local = [{"id": "e-glass", "remote_id": "rem-glass-5520", "calendar_id": GLASS, "title": "Glaze the north rack", "date": "2026-10-02", "start": "15:45", "updated": 500, "made_by": "betty"}]
    remote = [{"remote_id": "rem-glass-5520", "calendar_id": GLASS, "title": "Glaze the south rack", "date": "2026-10-02", "start": "15:45", "updated": 120}]
    merged = calsync.apply(local, remote, [GLASS])
    row = merged["events"][0]
    assert row["title"] == "Glaze the north rack"
    assert row["sync_note"] == calsync.NOTE_LOCAL
    assert merged["write_back"][0]["title"] == "Glaze the north rack"


def test_the_live_call_does_not_send(monkeypatch):
    monkeypatch.setattr(calsync, "library_versions", lambda: ("1.68.0", "2.204.1"))
    try:
        calsync.pull_remote("outlook", TOKEN, [DOCK])
        sent = True
    except calsync.SyncOff:
        sent = False
    assert sent is False
    try:
        calsync.exchange("google", "code-glass-5520")
        sent = True
    except calsync.SyncOff:
        sent = False
    assert sent is False
    assert calsync.enable_refusal("outlook") == calsync.OFF
    assert calsync.clean_ids(["cal dock", DOCK, DOCK]) == [DOCK]


def test_the_pinned_clients_import():
    assert calsync.library_versions() == ("1.68.0", "2.204.1")


def test_the_setting_stays_off_until_a_company_connects(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="demo", owner="")
    _account, headers = _sign_in(client, "0x" + "4c" * 32)
    _agree_and_pin(client, headers)
    blocked = client.post("/api/settings/calendar", headers=headers, json={"outlook": True})
    assert blocked.status_code == 400
    assert blocked.json()["detail"] == calsync.OFF
    google = client.post("/api/settings/calendar", headers=headers, json={"google": True})
    assert google.status_code == 400
    me = client.get("/api/me", headers=headers).json()["sync"]
    assert me["outlook"] is False
    assert me["google"] is False
    assert me["outlook_connected"] is False

    monkeypatch.setenv("BETTY_OUTLOOK_CLIENT_ID", "dock-app-4418")
    bad_pick = client.post("/api/settings/calendar", headers=headers, json={"picked_outlook": ["cal dock"]})
    assert bad_pick.status_code == 422
    turned = client.post("/api/settings/calendar", headers=headers, json={"outlook": True, "picked_outlook": [DOCK, YARD]})
    assert turned.status_code == 200, turned.text
    assert turned.json()["sync"]["outlook"] is True
    assert turned.json()["sync"]["picked_outlook"] == [DOCK, YARD]
    kept = client.post("/api/settings/calendar", headers=headers, json={"pay_lead_days": 4})
    assert kept.status_code == 200
    assert kept.json()["pay_lead_days"] == 4
    assert kept.json()["sync"]["outlook"] is True

    early = client.post("/api/calendar/sync", headers=headers, json={"provider": "outlook", "events": []})
    assert early.status_code == 400
    assert early.json()["detail"] == calsync.CONNECT
    refused = client.post("/api/calendar/sync/connect", headers=headers, json={"provider": "outlook", "code": "code-dock-4418"})
    assert refused.status_code == 400
    assert refused.json()["detail"] == calsync.OFF

    def _exchange(provider, code):
        assert provider == "outlook"
        assert code == "code-dock-4418"
        return TOKEN

    monkeypatch.setattr(calsync, "exchange", _exchange)
    connected = client.post("/api/calendar/sync/connect", headers=headers, json={"provider": "outlook", "code": "code-dock-4418"})
    assert connected.status_code == 200
    assert sorted(connected.json()) == ["connected", "ok"]
    assert TOKEN not in connected.text
    box = client.app.state.box
    stored = box.db.conn.execute("SELECT iv, ct FROM calendar_tokens").fetchone()
    assert TOKEN not in stored["iv"] and TOKEN not in stored["ct"]
    bid = client.get("/api/me", headers=headers).json()["business_id"]
    assert calsync.open_token_row(box.db.path, box.secret, bid, "outlook") == TOKEN

    reply = {
        "calendars": [{"id": DOCK, "name": "Dock board"}, {"id": YARD, "name": "Yard count"}, {"id": "cal-shed-4421", "name": "Shed"}],
        "events": [
            {"remote_id": "rem-dock-4418", "calendar_id": DOCK, "title": "Coil the north line", "date": "2026-09-14", "start": "08:10", "updated": 250},
            {"remote_id": "rem-yard-4419", "calendar_id": YARD, "title": "Count the bins", "date": "2026-09-15", "start": "11:05", "updated": 100},
            {"remote_id": "rem-shed-4421", "calendar_id": "cal-shed-4421", "title": "Leave the shed locked", "date": "2026-09-20", "start": "09:00", "updated": 20},
            {"remote_id": "rem-guest-4423", "calendar_id": DOCK, "title": "Guest walk on the dock", "date": "2026-09-19", "start": "13:15", "updated": 20, "made_by": "betty"},
        ],
    }

    def _pull(provider, token, picked):
        assert provider == "outlook"
        assert token == TOKEN
        assert picked == [DOCK, YARD]
        return reply

    monkeypatch.setattr(calsync, "pull_remote", _pull)
    listed = client.post("/api/calendar/sync/list", headers=headers, json={"provider": "outlook"})
    assert listed.status_code == 200, listed.text
    assert listed.json()["calendars"] == [
        {"id": DOCK, "name": "Dock board"},
        {"id": YARD, "name": "Yard count"},
        {"id": "cal-shed-4421", "name": "Shed"},
    ]
    assert "Coil the north line" not in listed.text
    spare = client.post("/api/calendar/sync", headers=headers, json={"provider": "outlook", "events": [], "spare": "nope"})
    assert spare.status_code == 422
    synced = client.post("/api/calendar/sync", headers=headers, json={
        "provider": "outlook",
        "events": [
            {"id": "e-dock", "remote_id": "rem-dock-4418", "calendar_id": DOCK, "title": "Coil the spare line", "date": "2026-09-14", "start": "07:40", "updated": 100, "made_by": "betty", "marked": False},
            {"id": "e-yard", "remote_id": "rem-yard-4419", "calendar_id": YARD, "title": "Count the bins", "date": "2026-09-15", "start": "11:05", "updated": 300, "made_by": "betty", "marked": False},
        ],
    })
    assert synced.status_code == 200, synced.text
    body = synced.json()
    dock = _by_remote(body["events"], "rem-dock-4418")
    assert dock["title"] == "Coil the north line"
    assert dock["sync_note"] == calsync.NOTE_REMOTE
    yard = _by_remote(body["events"], "rem-yard-4419")
    assert yard["title"] == "Count the bins"
    assert yard["sync_note"] == ""
    assert "Leave the shed locked" not in synced.text
    guest = _by_remote(body["events"], "rem-guest-4423")
    assert guest["made_by"] == ""
    written = {row["remote_id"] for row in body["write_back"]}
    assert "rem-dock-4418" in written
    assert "rem-yard-4419" in written
    assert "rem-guest-4423" not in written
    acts = [(row["action"], row["target"]) for row in client.get("/api/activity", headers=headers).json()["entries"]]
    assert ("calendar_connect", "outlook") in acts
    assert ("calendar_sync", "outlook") in acts

    dropped = client.post("/api/settings/calendar", headers=headers, json={"revoke": "outlook"})
    assert dropped.status_code == 200
    assert dropped.json()["sync"]["outlook"] is False
    assert dropped.json()["sync"]["outlook_connected"] is False
    again = client.post("/api/calendar/sync", headers=headers, json={"provider": "outlook", "events": []})
    assert again.status_code == 400
    assert again.json()["detail"] == calsync.OFF

    monkeypatch.setenv("BETTY_GOOGLE_CLIENT_ID", "yard-app-4419")
    on = client.post("/api/settings/calendar", headers=headers, json={"google": True, "picked_google": [GLASS]})
    assert on.status_code == 200, on.text

    def _google_exchange(provider, code):
        assert provider == "google"
        assert code == "code-glass-5520"
        return GLASS_TOKEN

    monkeypatch.setattr(calsync, "exchange", _google_exchange)

    def _google_pull(provider, token, picked):
        assert provider == "google"
        assert token == GLASS_TOKEN
        assert picked == [GLASS]
        return {"events": [{"remote_id": "rem-glass-5520", "calendar_id": GLASS, "title": "Glaze the south rack", "date": "2026-10-02", "start": "15:45", "updated": 120}]}

    monkeypatch.setattr(calsync, "pull_remote", _google_pull)
    linked = client.post("/api/calendar/sync/connect", headers=headers, json={"provider": "google", "code": "code-glass-5520"})
    assert linked.status_code == 200
    assert GLASS_TOKEN not in linked.text
    glazed = client.post("/api/calendar/sync", headers=headers, json={
        "provider": "google",
        "events": [{"id": "e-glass", "remote_id": "rem-glass-5520", "calendar_id": GLASS, "title": "Glaze the north rack", "date": "2026-10-02", "start": "15:45", "updated": 500, "made_by": "betty", "marked": False}],
    })
    assert glazed.status_code == 200, glazed.text
    row = glazed.json()["events"][0]
    assert row["title"] == "Glaze the north rack"
    assert row["sync_note"] == calsync.NOTE_LOCAL
    assert glazed.json()["write_back"][0]["calendar_id"] == GLASS
