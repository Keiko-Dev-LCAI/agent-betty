"""The quiet-owner clock. A refresh is not a sign-in, and a jumped clock cannot skip the warning."""

from pathlib import Path

from eth_account import Account
from eth_account.messages import encode_defunct

import scheduler
import succession
from tests.test_api import _accept, _agree_and_pin, _fresh, _invite_approver, _share_vault, _sign_in
from tests.test_s1 import PIN

ROOT = Path(__file__).resolve().parents[1]
NOW = 1_800_000_000.0
DAY = 86400
CANCEL = "Owner: sign in once to cancel this."
PROOF = "harbor-seal-36-open"
DEVICE = "harbor-desk-s3"


def _ready(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    me = client.get("/api/me", headers=headers)
    assert me.status_code == 200, me.text
    client.app.state.box.db.update_business(me.json()["business_id"], display_name="Harbor Desk")
    return client, headers, me.json()


def _hold(client, headers):
    saved = client.post("/api/keys", headers=headers, json={
        "public_key": "K" * 48,
        "wrapped_private": "P" * 24,
        "wrapped_bdk": "B" * 24,
    })
    assert saved.status_code == 200, saved.text


def _state(client, business_id):
    return client.app.state.box.db.clock_state(business_id)


def _put(client, business_id, **fields):
    state = _state(client, business_id)
    state.update(fields)
    client.app.state.box.db.write_clock(business_id, state)


def _tick(client, now):
    import server
    server._worker_once(client.app.state.box, 1, "", now_stamp=now)


def _add(client, headers, wallet, label):
    return client.post("/api/next", headers=headers, json={
        "payment_pin": PIN, "wallet": wallet, "label": label,
    })


def _sign_next(client, account, purpose, business_id="", row_id="", **extra):
    nonce = client.post("/api/next/nonce", json={
        "wallet": account.address,
        "purpose": purpose,
        "business_id": business_id,
        "next_id": row_id,
    })
    assert nonce.status_code == 200, nonce.text
    message = nonce.json()["message"]
    signed = Account.sign_message(encode_defunct(text=message), account.key)
    path = "/api/next/see" if purpose == "next-see" else "/api/next/answer"
    body = {"wallet": account.address, "message": message, "signature": signed.signature.hex()}
    body.update(extra)
    return client.post(path, json=body)


def _alerts(client, headers):
    listed = client.get("/api/alerts/security", headers=headers)
    assert listed.status_code == 200, listed.text
    return [row for row in listed.json()["alerts"] if row.get("rule") == "clock_warn"]


def test_the_running_warning_never_skips_ahead():
    assert succession.QUIET_DAYS == 30
    assert succession.WARN_DAYS == 14
    start = {"phase": "warning", "seen_at": NOW, "last_tick": None, "run_seconds": 0, "told": [], "taken": False}
    first = succession.advance(start, NOW, scheduler.INTERVAL, True)
    assert first["run_seconds"] == 0
    assert first["notices"] == [1]
    jumped = succession.advance(first, NOW + 60 * DAY, scheduler.INTERVAL, True)
    assert jumped["run_seconds"] == scheduler.INTERVAL
    assert jumped["phase"] == "warning"
    back = succession.advance(jumped, NOW, scheduler.INTERVAL, True)
    assert back["run_seconds"] == scheduler.INTERVAL
    ready = dict(jumped)
    ready["run_seconds"] = succession.WARN_DAYS * DAY
    ready["last_tick"] = NOW
    assert succession.advance(ready, NOW, scheduler.INTERVAL, False)["phase"] == "warning"
    opened = succession.advance(ready, NOW, scheduler.INTERVAL, True)
    assert opened["phase"] == "open"
    quiet = {"phase": "normal", "seen_at": NOW - 29 * DAY, "last_tick": NOW - 60 * DAY, "run_seconds": 0, "told": [], "taken": False}
    assert succession.advance(quiet, NOW, scheduler.INTERVAL, True)["phase"] == "normal"
    due = dict(quiet)
    due["seen_at"] = NOW - 60 * DAY
    warned = succession.advance(due, NOW, scheduler.INTERVAL, False)
    assert warned["phase"] == "warning"
    assert warned["run_seconds"] == 0
    assert warned["notices"] == [1]
    assert "warn" in warned["events"]
    week = dict(warned)
    week["told"] = [1]
    week["run_seconds"] = 6 * DAY
    week["last_tick"] = NOW
    assert succession.advance(week, NOW, scheduler.INTERVAL, True)["notices"] == [7]
    held, cancelled = succession.see(
        {"phase": "open", "seen_at": NOW, "last_tick": NOW, "run_seconds": 10, "told": [1], "taken": True},
        NOW + 5,
    )
    assert cancelled is False
    assert held["phase"] == "open"
    reset, cancelled = succession.see(held, NOW + 6)
    assert cancelled is False
    plain = dict(held)
    plain["taken"] = False
    reset, cancelled = succession.see(plain, NOW + 6)
    assert cancelled is True
    assert reset["phase"] == "normal"
    assert succession.notice_text([], "") == f"Nobody is named. Nothing opens. {CANCEL}"
    named = succession.notice_text(["Alex"], "2027-01-08")
    assert named == f"Alex is next. This can open on 2027-01-08. {CANCEL}"


def test_only_a_real_owner_with_the_key_is_here(monkeypatch, tmp_path):
    client, headers, me = _ready(monkeypatch, tmp_path)
    business_id = me["business_id"]
    assert _state(client, business_id)["seen_at"] is None
    _hold(client, headers)
    assert client.get("/api/me", headers=headers).status_code == 200
    assert _state(client, business_id)["seen_at"] is None
    _account, headers = _sign_in(client)
    seen = _state(client, business_id)["seen_at"]
    assert seen is not None
    for _ in range(5):
        assert client.get("/api/me", headers=headers).status_code == 200
    assert _state(client, business_id)["seen_at"] == seen
    wrong = client.post("/api/pin/check", headers=headers, json={"pin": "0000"})
    assert wrong.status_code == 403
    assert _state(client, business_id)["seen_at"] == seen
    approver = Account.create()
    invited = _invite_approver(client, headers, approver.address)
    _accept(client, approver, business_id)
    _share_vault(client, headers, invited["id"])
    _user, approver_headers = _sign_in(client, approver, business_id)
    _agree_and_pin(client, approver_headers)
    after_owner_pin = _state(client, business_id)["seen_at"]
    assert after_owner_pin > seen
    checked = client.post("/api/pin/check", headers=approver_headers, json={"pin": PIN})
    assert checked.status_code == 200, checked.text
    assert _state(client, business_id)["seen_at"] == after_owner_pin
    paid = client.post("/api/pin/check", headers=headers, json={"pin": PIN})
    assert paid.status_code == 200, paid.text
    after_pay = _state(client, business_id)["seen_at"]
    assert after_pay > after_owner_pin
    enrolled = client.post("/api/devices/secret", headers=headers, json={
        "device_id": DEVICE, "verifier": PROOF, "reset": True,
    })
    assert enrolled.status_code == 200, enrolled.text
    assert _state(client, business_id)["seen_at"] == after_pay
    missed = client.post("/api/devices/secret", headers=headers, json={
        "device_id": DEVICE, "proof": "not-the-login-pin",
    })
    assert missed.status_code == 403
    assert _state(client, business_id)["seen_at"] == after_pay
    unlocked = client.post("/api/devices/secret", headers=headers, json={
        "device_id": DEVICE, "proof": PROOF,
    })
    assert unlocked.status_code == 200, unlocked.text
    after_login = _state(client, business_id)["seen_at"]
    assert after_login > after_pay
    guest = Account.create()
    invited_owner = client.post("/api/members/invite", headers=headers, json={
        "wallet": guest.address, "payment_pin": PIN, "role": "owner",
    })
    assert invited_owner.status_code == 200, invited_owner.text
    marked = _state(client, business_id)["seen_at"]
    assert marked > after_login
    _accept(client, guest, business_id)
    _user, guest_headers = _sign_in(client, guest, business_id)
    _agree_and_pin(client, guest_headers)
    assert client.post("/api/pin/check", headers=guest_headers, json={"pin": PIN}).status_code == 200
    assert _state(client, business_id)["seen_at"] == marked
    assert _state(client, business_id)["phase"] == "normal"


def test_a_quiet_owner_starts_a_warning_that_a_refresh_cannot_stop(monkeypatch, tmp_path):
    client, headers, me = _ready(monkeypatch, tmp_path)
    business_id = me["business_id"]
    _hold(client, headers)
    _account, headers = _sign_in(client)
    guest = Account.create()
    added = _add(client, headers, guest.address, "Alex")
    assert added.status_code == 200, added.text
    row_id = added.json()["id"]
    approver = Account.create()
    invited = _invite_approver(client, headers, approver.address)
    _accept(client, approver, business_id)
    _share_vault(client, headers, invited["id"])
    _user, approver_headers = _sign_in(client, approver, business_id)
    _agree_and_pin(client, approver_headers)
    pushed = []

    def capture(_box, _business_id, _wallet, body, _kind):
        pushed.append(body)
        return None

    monkeypatch.setattr("server._push", capture)
    _put(client, business_id, phase="normal", seen_at=NOW - 29 * DAY, last_tick=NOW, run_seconds=0, told=[], taken=False)
    _tick(client, NOW)
    assert _state(client, business_id)["phase"] == "normal"
    _put(client, business_id, seen_at=NOW - 45 * DAY, last_tick=NOW - 45 * DAY)
    for _ in range(5):
        refreshed = client.get("/api/me", headers=headers)
        assert refreshed.status_code == 200
        assert refreshed.json()["clock_banner"] == ""
    assert _state(client, business_id)["seen_at"] == NOW - 45 * DAY
    _tick(client, NOW)
    state = _state(client, business_id)
    assert state["phase"] == "warning"
    assert state["run_seconds"] == 0
    assert any("Nobody is named." in body and "Nothing opens." in body and CANCEL in body for body in pushed)
    assert len(_alerts(client, headers)) == 1
    log = client.get("/api/activity", headers=headers).text
    assert log.count("clock_warn") == 1
    _tick(client, NOW)
    assert len(_alerts(client, headers)) == 1
    assert client.get("/api/activity", headers=headers).text.count("clock_warn") == 1
    seen = _sign_next(client, guest, "next-see")
    assert seen.status_code == 200, seen.text
    body = seen.json()
    assert "token" not in body
    assert "Nobody is named." in body["lines"][0]["banner"]
    assert client.get("/api/records").status_code == 401
    _put(client, business_id, run_seconds=succession.WARN_DAYS * DAY, last_tick=NOW, told=[1, 7, 12, 13])
    _tick(client, NOW)
    assert _state(client, business_id)["phase"] == "warning"
    assert "clock_open" not in client.get("/api/activity", headers=headers).text
    accepted = _sign_next(
        client, guest, "next-accept", business_id, row_id,
        public_key="K" * 48, wrapped_private="P" * 24,
    )
    assert accepted.status_code == 200, accepted.text
    banner = client.get("/api/me", headers=headers).json()["clock_banner"]
    assert "Alex is next." in banner
    assert "Nothing opens." not in banner
    assert CANCEL in banner
    for day, told in ((7, [1]), (12, [1, 7]), (13, [1, 7, 12])):
        _put(
            client, business_id,
            phase="warning", run_seconds=(day - 1) * DAY, last_tick=NOW, told=told, taken=False,
        )
        before = {row["message"] for row in _alerts(client, headers)}
        _tick(client, NOW)
        fresh = [row for row in _alerts(client, headers) if row["message"] not in before]
        assert len(fresh) == 1
        assert "Alex is next." in fresh[0]["message"]
        assert succession.open_date(NOW, (day - 1) * DAY) in fresh[0]["message"]
        assert CANCEL in fresh[0]["message"]
    _put(client, business_id, phase="warning", run_seconds=0, last_tick=NOW - 60 * DAY, told=[1, 7, 12, 13])
    _tick(client, NOW)
    assert _state(client, business_id)["run_seconds"] == scheduler.INTERVAL
    assert _state(client, business_id)["phase"] == "warning"
    running = _state(client, business_id)["run_seconds"]
    _put(client, business_id, last_tick=NOW + 10 * DAY)
    _tick(client, NOW)
    assert _state(client, business_id)["run_seconds"] == running
    _put(client, business_id, phase="warning", run_seconds=succession.WARN_DAYS * DAY, last_tick=NOW)
    _tick(client, NOW)
    assert _state(client, business_id)["phase"] == "open"
    assert client.get("/api/activity", headers=headers).text.count("clock_open") == 1
    _put(client, business_id, phase="open", taken=False)
    assert client.post("/api/pin/check", headers=approver_headers, json={"pin": PIN}).status_code == 200
    assert _state(client, business_id)["phase"] == "open"
    assert CANCEL in client.get("/api/me", headers=approver_headers).json()["clock_banner"]
    _put(client, business_id, phase="open", taken=True)
    assert client.post("/api/pin/check", headers=headers, json={"pin": PIN}).status_code == 200
    assert _state(client, business_id)["phase"] == "open"
    _put(client, business_id, phase="open", taken=False)
    assert client.post("/api/pin/check", headers=headers, json={"pin": PIN}).status_code == 200
    assert _state(client, business_id)["phase"] == "normal"
    assert client.get("/api/me", headers=headers).json()["clock_banner"] == ""
    text = client.get("/api/activity", headers=headers).text
    assert text.count("clock_cancel") == 1


def test_the_page_shows_the_two_numbers_and_the_owner_cannot_shorten_them(monkeypatch, tmp_path):
    client, headers, _me = _ready(monkeypatch, tmp_path)
    listed = client.get("/api/next", headers=headers)
    assert listed.status_code == 200, listed.text
    assert listed.json()["quiet_days"] == 30
    assert listed.json()["warn_days"] == 14
    again = client.get("/api/next?quiet_days=1", headers=headers)
    assert again.json()["quiet_days"] == 30
    refused = client.post("/api/next", headers=headers, json={
        "payment_pin": PIN, "wallet": Account.create().address, "label": "Alex", "quiet_days": 1,
    })
    assert refused.status_code == 422
    assert client.get("/api/next", headers=headers).json()["people"] == []
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    page = view.split("function nextPage", 1)[1].split("function team", 1)[0]
    assert "s.quietDays" in page
    assert "s.warnDays" in page
    assert "30" not in page
    assert "14" not in page
    assert "data-clock-banner" in view
    assert "row.banner" in view
    assert "clock_banner" in app
    assert "quiet_days" in app
    assert "warn_days" in app
