"""Taking over. The first finished person gets the company, and the first days are held."""

import subprocess
import threading
import time
from pathlib import Path

from eth_account import Account
from eth_account.messages import encode_defunct

import scheduler
import signmsg
import succession
from tests.test_api import (
    _accept, _agree_and_pin, _fresh, _invite_approver, _share_vault, _sign_in, terms_payload,
)
from tests.test_s1 import PIN, _rekey, _wrap

ROOT = Path(__file__).resolve().parents[1]
NOW = 1_800_000_000.0
DAY = 86400
MARK = "N" * 24
KEY = "K" * 48
PRIVATE = "P" * 24
CANCEL = "Owner: sign in once to cancel this."


def _ready(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    me = client.get("/api/me", headers=headers)
    assert me.status_code == 200, me.text
    body = me.json()
    client.app.state.box.db.update_business(body["business_id"], display_name="Harbor Desk")
    return client, headers, body


def _add(client, headers, wallet, label):
    added = client.post("/api/next", headers=headers, json={
        "payment_pin": PIN, "wallet": wallet, "label": label,
    })
    assert added.status_code == 200, added.text
    return added.json()["id"]


def _nonce(client, account, purpose, business_id="", row_id=""):
    return client.post("/api/next/nonce", json={
        "wallet": account.address,
        "purpose": purpose,
        "business_id": business_id,
        "next_id": row_id,
    })


def _signed(client, account, purpose, business_id="", row_id=""):
    nonce = _nonce(client, account, purpose, business_id, row_id)
    if nonce.status_code != 200:
        return None, nonce
    message = nonce.json()["message"]
    signed = Account.sign_message(encode_defunct(text=message), account.key)
    return {"wallet": account.address, "message": message, "signature": signed.signature.hex()}, None


def _answer(client, account, purpose, business_id="", row_id="", **extra):
    body, failed = _signed(client, account, purpose, business_id, row_id)
    if failed is not None:
        return failed
    body.update(extra)
    path = "/api/next/see" if purpose == "next-see" else "/api/next/answer"
    return client.post(path, json=body)


def _take_body(client, account, business_id, row_id, **extra):
    body, failed = _signed(client, account, "next-take", business_id, row_id)
    if failed is not None:
        return None, failed
    body.update({
        "allowed": True,
        "payment_pin": PIN,
    })
    body.update(extra)
    return body, None


def _take(client, account, business_id, row_id, **extra):
    body, failed = _take_body(client, account, business_id, row_id, **extra)
    if failed is not None:
        return failed
    return client.post("/api/next/take", json=body)


def _seal(client, headers, row_id):
    sealed = client.post("/api/next/copies", headers=headers, json={
        "payment_pin": PIN,
        "copies": [{
            "id": row_id,
            "wrapped_bdk": MARK,
            "wrapped_odk": "O" * 24,
            "bdk_sealer": "A" * 40,
            "odk_sealer": "A" * 40,
        }],
    })
    assert sealed.status_code == 200, sealed.text


def _finish(client, headers, account, label):
    me = client.get("/api/me", headers=headers).json()
    row_id = _add(client, headers, account.address, label)
    accepted = _answer(
        client, account, "next-accept", me["business_id"], row_id,
        public_key=KEY, wrapped_private=PRIVATE,
    )
    assert accepted.status_code == 200, accepted.text
    _seal(client, headers, row_id)
    return me["business_id"], row_id


def _open(client, business_id, open_seconds=0):
    state = client.app.state.box.db.clock_state(business_id)
    state.update({
        "phase": "open",
        "seen_at": NOW - 60 * DAY,
        "last_tick": NOW,
        "run_seconds": succession.WARN_DAYS * DAY,
        "open_seconds": open_seconds,
        "hold_seconds": 0,
        "told": [1, 7, 12, 13],
        "taken": False,
        "taken_wallet": "",
    })
    client.app.state.box.db.write_clock(business_id, state)


def _approver(client, headers, business_id):
    account = Account.create()
    invited = _invite_approver(client, headers, account.address)
    _accept(client, account, business_id)
    _share_vault(client, headers, invited["id"])
    _user, aheaders = _sign_in(client, account, business_id)
    _agree_and_pin(client, aheaders)
    return account, aheaders, invited["id"]


def _seat(client, business_id, wallet):
    return next(
        person for person in client.app.state.box.db.members(business_id)
        if str(person["wallet"] or "").lower() == wallet.lower() and str(person["status"] or "") != "removed"
    )


def test_a_jumped_clock_cannot_skip_a_person_or_shrink_the_hold():
    opened = {
        "phase": "open", "seen_at": NOW, "last_tick": NOW - 60 * DAY, "run_seconds": 0,
        "open_seconds": 0, "hold_seconds": 0, "told": [], "taken": False, "taken_wallet": "",
    }
    moved = succession.advance(opened, NOW, scheduler.INTERVAL, True)
    assert moved["open_seconds"] == scheduler.INTERVAL
    assert moved["phase"] == "open"
    back = succession.advance(moved, NOW - 10 * DAY, scheduler.INTERVAL, True)
    assert back["open_seconds"] == scheduler.INTERVAL
    held = dict(moved)
    held.update({"taken": True, "taken_wallet": "0xabc", "last_tick": NOW - 60 * DAY, "hold_seconds": 0, "open_seconds": 5})
    after = succession.advance(held, NOW, scheduler.INTERVAL, True)
    assert after["hold_seconds"] == scheduler.INTERVAL
    assert after["open_seconds"] == 5
    assert after["notices"] == []
    assert succession.slot_open(0, 0) is True
    assert succession.slot_open(1, 0) is False
    assert succession.slot_open(1, succession.WARN_DAYS * DAY) is True
    assert succession.rose(100, 101) is True
    assert succession.rose(100, 100) is False
    assert succession.rose(100, 50) is False
    assert succession.rose(100, -1) is True
    assert succession.rose(-1, 100) is False
    assert succession.rose(-1, -1) is False
    assert succession.hold_sentence(NOW, 0).startswith("You can do this on ")
    assert succession.take_line("Harbor Desk") == "You can now take over Harbor Desk."
    assert succession.took_line("Alex") == "Alex took over."


def test_the_page_names_the_hold_the_button_and_the_statement():
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    page = view.split("function nextPage", 1)[1].split("function team", 1)[0]
    assert "30" not in page
    assert "14" not in page
    assert "data-hold" in page
    assert "data-after-hold" in page
    assert "Name your own next people." in page
    assert "Remove the earlier Owner." in page
    assert "Things outside Betty." in page
    assert "I'm back" in view
    assert "You can now take over" in view
    assert signmsg.NEXT_TAKE in view
    assert 'data-action="come-back"' in view
    assert 'data-action="next-take"' in view
    assert "You are the Owner now. Sign in with your wallet." in app
    for name in ("app.js", "view.js", "words.js"):
        ran = subprocess.run(
            ["node", "--check", str(ROOT / "static/js" / name)],
            check=False, capture_output=True, text=True,
        )
        assert ran.returncode == 0, ran.stderr


def test_the_first_person_takes_over_and_a_second_try_does_not(monkeypatch, tmp_path):
    client, headers, me = _ready(monkeypatch, tmp_path)
    alex = Account.create()
    business_id, row_id = _finish(client, headers, alex, "Alex")
    _open(client, business_id)
    seen = _answer(client, alex, "next-see")
    assert seen.status_code == 200, seen.text
    line = seen.json()["lines"][0]
    assert line["can_take"] is True
    assert line["offer"] == "You can now take over Harbor Desk."
    assert MARK not in seen.text
    body, failed = _take_body(client, alex, business_id, row_id)
    assert failed is None
    taken = client.post("/api/next/take", json=body)
    assert taken.status_code == 200, taken.text
    assert taken.json() == {"ok": True}
    assert MARK not in taken.text
    assert "device_secret" not in taken.text
    replayed = client.post("/api/next/take", json=body)
    assert replayed.status_code == 400
    assert replayed.json()["detail"] == "That reply was already used."
    database = client.app.state.box.db
    stored = database.next_by_id(row_id)
    assert stored["status"] == "stepped_in"
    assert stored["wrapped_bdk"] == ""
    assert stored["wrapped_odk"] == ""
    seat = _seat(client, business_id, alex.address)
    assert seat["role"] == "owner"
    assert seat["status"] == "active"
    assert seat["wrapped_bdk"] == MARK
    assert seat["wrapped_odk"] == "O" * 24
    assert seat["public_key"] == KEY
    clock = database.clock_state(business_id)
    assert clock["taken"] is True
    assert clock["taken_wallet"] == alex.address.lower()
    assert clock["phase"] == "open"
    listed = client.get("/api/next", headers=headers)
    assert listed.status_code == 200, listed.text
    assert row_id not in [person["id"] for person in listed.json()["people"]]
    assert MARK not in listed.text
    again = _take(client, alex, business_id, row_id)
    assert again.status_code == 409
    assert again.json()["detail"] == "You can't take over yet."
    founder = client.get("/api/me", headers=headers).json()
    assert founder["clock_banner"] == "Alex took over."
    assert CANCEL not in founder["clock_banner"]
    assert founder["can_come_back"] is True
    assert founder["come_back_id"] == seat["id"]
    assert founder["took_over"] == "Alex"
    assert founder["hold_on"] is False
    alerts = client.get("/api/alerts/security", headers=headers).json()["alerts"]
    assert any(row["rule"] == "clock_take" and row["message"] == "Alex took over." for row in alerts)
    assert client.get("/api/activity", headers=headers).text.count("clock_take") == 1
    assert client.post("/api/pin/check", headers=headers, json={"pin": PIN}).status_code == 200
    assert database.clock_state(business_id)["phase"] == "open"
    assert database.clock_state(business_id)["taken"] is True


def test_place_two_waits_then_either_person_can_win(monkeypatch, tmp_path):
    client, headers, _me = _ready(monkeypatch, tmp_path)
    alex = Account.create()
    blair = Account.create()
    business_id, first = _finish(client, headers, alex, "Alex")
    _same, second = _finish(client, headers, blair, "Blair")
    _open(client, business_id, 0)
    early = _take(client, blair, business_id, second)
    assert early.status_code == 403, early.text
    assert early.json()["detail"] == f"You can take over on {succession.slot_date(time.time(), 0, 1)}."
    database = client.app.state.box.db
    state = database.clock_state(business_id)
    state["last_tick"] = NOW - 60 * DAY
    database.write_clock(business_id, state)
    import server
    server._worker_once(client.app.state.box, 1, "", now_stamp=NOW)
    assert database.clock_state(business_id)["open_seconds"] == scheduler.INTERVAL
    state = database.clock_state(business_id)
    state["open_seconds"] = succession.WARN_DAYS * DAY
    state["phase"] = "open"
    state["taken"] = False
    database.write_clock(business_id, state)
    won = _take(client, blair, business_id, second)
    assert won.status_code == 200, won.text
    late = _take(client, alex, business_id, first)
    assert late.status_code == 409
    assert late.json()["detail"] == "You can't take over yet."
    assert database.clock_state(business_id)["taken_wallet"] == blair.address.lower()


def test_an_asked_person_does_not_block_the_next_finished_person(monkeypatch, tmp_path):
    client, headers, _me = _ready(monkeypatch, tmp_path)
    casey = Account.create()
    alex = Account.create()
    _add(client, headers, casey.address, "Casey")
    business_id, row_id = _finish(client, headers, alex, "Alex")
    _open(client, business_id)
    seen = _answer(client, alex, "next-see")
    assert seen.status_code == 200, seen.text
    assert seen.json()["lines"][0]["can_take"] is True
    taken = _take(client, alex, business_id, row_id)
    assert taken.status_code == 200, taken.text
    asked = _take(client, casey, business_id, client.app.state.box.db.next_people(business_id)[0]["id"])
    assert asked.status_code in {403, 404, 409}


def test_a_takeover_is_refused_until_it_is_really_open(monkeypatch, tmp_path):
    client, headers, me = _ready(monkeypatch, tmp_path)
    business_id = me["business_id"]
    _approver_account, _ahead, _aid = _approver(client, headers, business_id)
    alex = Account.create()
    _business, row_id = _finish(client, headers, alex, "Alex")
    blair = Account.create()
    waiting = _add(client, headers, blair.address, "Blair")
    accepted = _answer(
        client, blair, "next-accept", business_id, waiting,
        public_key=KEY, wrapped_private=PRIVATE,
    )
    assert accepted.status_code == 200, accepted.text
    casey = Account.create()
    declined_id = _add(client, headers, casey.address, "Casey")
    declined = _answer(client, casey, "next-decline", business_id, declined_id)
    assert declined.status_code == 200, declined.text
    drew = Account.create()
    removed_id = _add(client, headers, drew.address, "Drew")
    removed = client.post(f"/api/next/{removed_id}/remove", headers=headers, json={"payment_pin": PIN})
    assert removed.status_code == 200, removed.text
    box = client.app.state.box
    other_id = box.db.create_business(
        box.mode, box.limit_cents, "{}",
        {"pay": "auto", "read": "auto", "review": "auto", "chat": "auto"},
    )
    pat = Account.create()
    box.db.add_next(other_id, pat.address.lower(), "Pat")
    _open(client, business_id)
    missing = _take(client, alex, business_id, row_id, allowed=False)
    assert missing.status_code == 400
    assert missing.json()["detail"] == "Tick the box that says you are allowed to act for this company."
    weak = _take(client, alex, business_id, row_id, payment_pin="1111")
    assert weak.status_code == 400
    assert weak.json()["detail"] == "That PIN is too easy to guess."
    assert client.app.state.box.db.clock_state(business_id)["taken"] is False
    assert client.app.state.box.db.next_by_id(row_id)["status"] == "finished"
    body, failed = _take_body(client, alex, business_id, row_id)
    assert failed is None
    answered = client.post("/api/next/answer", json={
        "wallet": body["wallet"], "message": body["message"], "signature": body["signature"],
    })
    assert answered.status_code == 400
    assert answered.json()["detail"] == "That choice is not open."
    assert client.app.state.box.db.clock_state(business_id)["taken"] is False
    not_ready = _take(client, blair, business_id, waiting)
    assert not_ready.status_code == 403
    assert not_ready.json()["detail"] == "Your copy is not ready yet."
    assert _take(client, casey, business_id, declined_id).status_code == 404
    assert _take(client, drew, business_id, removed_id).status_code == 404
    assert _take(client, Account.create(), business_id, row_id).status_code == 404
    assert _take(client, _approver_account, business_id, row_id).status_code == 404
    assert _take(client, pat, business_id, row_id).status_code == 404
    saved = client.post("/api/keys", headers=headers, json={
        "public_key": KEY, "wrapped_private": PRIVATE, "wrapped_bdk": MARK,
    })
    assert saved.status_code == 200, saved.text
    assert client.post("/api/pin/check", headers=headers, json={"pin": PIN}).status_code == 200
    assert client.app.state.box.db.clock_state(business_id)["phase"] == "normal"
    refused = _take(client, alex, business_id, row_id)
    assert refused.status_code == 409
    assert refused.json()["detail"] == "You can't take over yet."
    assert client.app.state.box.db.next_by_id(row_id)["wrapped_bdk"] == MARK


def test_an_approver_already_on_the_team_is_promoted(monkeypatch, tmp_path):
    client, headers, me = _ready(monkeypatch, tmp_path)
    alex, ahead, member_id = _approver(client, headers, me["business_id"])
    business_id, row_id = _finish(client, headers, alex, "Alex")
    _open(client, business_id)
    mine = client.get("/api/me", headers=ahead).json()
    assert mine["can_take"] is True
    assert mine["offer"] == "You can now take over Harbor Desk."
    taken = _take(client, alex, business_id, row_id)
    assert taken.status_code == 200, taken.text
    seat = client.app.state.box.db.member_by_id(member_id)
    assert seat["role"] == "owner"
    assert seat["status"] == "active"
    assert seat["wrapped_bdk"] == MARK
    assert str(seat["public_key"] or "") == KEY
    refreshed = client.get("/api/me", headers=ahead)
    assert refreshed.status_code == 200, refreshed.text
    assert refreshed.json()["role"] == "owner"
    assert refreshed.json()["hold_on"] is True
    assert refreshed.json()["hold_sentence"].startswith("You can do this on ")


def test_two_takes_at_once_leave_one_owner(monkeypatch, tmp_path):
    client, headers, _me = _ready(monkeypatch, tmp_path)
    alex = Account.create()
    business_id, row_id = _finish(client, headers, alex, "Alex")
    _open(client, business_id)
    database = client.app.state.box.db
    wallet = database.next_by_id(row_id)["wallet"]
    wins = []
    codes = []
    gate = threading.Lock()

    def run():
        try:
            member_id = database.take_over(
                business_id, row_id, wallet, "hashed-pin", time.time(),
            )
        except succession.LineError as exc:
            with gate:
                codes.append(exc.status)
            return
        with gate:
            wins.append(member_id)

    threads = [threading.Thread(target=run) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(wins) == 1
    assert codes == [409]
    assert database.clock_state(business_id)["taken"] is True


def test_the_new_owner_is_held_and_an_earlier_owner_can_come_back(monkeypatch, tmp_path):
    client, headers, me = _ready(monkeypatch, tmp_path)
    business_id = me["business_id"]
    founder_id = me["member_id"]
    _blair, blair_headers, blair_id = _approver(client, headers, business_id)
    alex = Account.create()
    _business, row_id = _finish(client, headers, alex, "Alex")
    limited = client.post("/api/settings/customize", headers=headers, json={
        "payment_pin": PIN,
        "approver_limit_cents": 1000,
        "two_approval_cents": 2000,
        "menu": {},
    })
    assert limited.status_code == 200, limited.text
    _open(client, business_id)
    taken = _take(client, alex, business_id, row_id)
    assert taken.status_code == 200, taken.text
    _user, new_headers = _sign_in(client, alex, business_id)
    agreed = client.post("/api/terms", headers=new_headers, json=terms_payload())
    assert agreed.status_code == 200, agreed.text
    fresh = client.get("/api/me", headers=new_headers).json()
    assert fresh["hold_on"] is True
    sentence = fresh["hold_sentence"]
    assert sentence.startswith("You can do this on ")
    blocked = [
        ("/api/rekey", {"payment_pin": PIN, "remove_member_id": founder_id, "records": [], "messages": [], "activity": [], "wraps": []}),
        ("/api/rekey", {"payment_pin": PIN, "demote_member_id": founder_id, "records": [], "messages": [], "activity": [], "wraps": []}),
        (f"/api/members/{founder_id}/role", {"payment_pin": PIN, "role": "approver"}),
        ("/api/logins/not-a-real-login/allow-pay", {"payment_pin": PIN}),
        ("/api/next", {"payment_pin": PIN, "wallet": Account.create().address, "label": "Pat"}),
        ("/api/next/order", {"payment_pin": PIN, "ids": [row_id]}),
        ("/api/next/copies", {"payment_pin": PIN, "copies": []}),
        (f"/api/next/{row_id}/remove", {"payment_pin": PIN}),
    ]
    for path, payload in blocked:
        refused = client.post(path, headers=new_headers, json=payload)
        assert refused.status_code == 403, refused.text
        assert refused.json()["detail"] == sentence
    current = int(fresh["spending_limit_cents"])
    assert current > 0
    lowered = client.post("/api/settings/limit", headers=new_headers, json={"payment_pin": PIN, "cents": current - 1})
    assert lowered.status_code == 200, lowered.text
    raised = client.post("/api/settings/limit", headers=new_headers, json={"payment_pin": PIN, "cents": current})
    assert raised.status_code == 403
    assert raised.json()["detail"].startswith("You can do this on ")
    same = client.post("/api/settings/customize", headers=new_headers, json={
        "payment_pin": PIN, "approver_limit_cents": 1000, "two_approval_cents": 2000, "menu": {"sheet": False},
    })
    assert same.status_code == 200, same.text
    higher = client.post("/api/settings/customize", headers=new_headers, json={
        "payment_pin": PIN, "approver_limit_cents": 1001, "two_approval_cents": 2000, "menu": {},
    })
    assert higher.status_code == 403
    higher_two = client.post("/api/settings/customize", headers=new_headers, json={
        "payment_pin": PIN, "approver_limit_cents": 1000, "two_approval_cents": 2001, "menu": {},
    })
    assert higher_two.status_code == 403
    assert client.get("/api/records", headers=blair_headers).status_code == 200
    assert client.get("/api/me", headers=blair_headers).status_code == 200
    new_id = client.get("/api/me", headers=new_headers).json()["member_id"]
    cleared = _rekey(client, new_headers, [_wrap(new_id, "A" * 40)], remove_id=blair_id)
    assert cleared.status_code == 200, cleared.text
    database = client.app.state.box.db
    state = database.clock_state(business_id)
    state["hold_seconds"] = succession.WARN_DAYS * DAY
    database.write_clock(business_id, state)
    later = client.get("/api/me", headers=new_headers).json()
    assert later["show_next_steps"] is True
    assert later["hold_on"] is False
    back_id = client.get("/api/me", headers=headers).json()["come_back_id"]
    assert back_id == new_id
    backed = _rekey(client, headers, [], remove_id=back_id)
    assert backed.status_code == 200, backed.text
    done = database.clock_state(business_id)
    assert done["phase"] == "normal"
    assert done["taken"] is False
    assert done["taken_wallet"] == ""
    log = client.get("/api/activity", headers=headers).text
    assert "clock_back" in log
    gone = database.member_by_id(new_id)
    assert gone["status"] == "removed"
