"""Who takes over. Sealed copies stay off the backup, the log, and every read."""

import json
from pathlib import Path

from eth_account import Account
from eth_account.messages import encode_defunct

from tests.test_api import _accept, _agree_and_pin, _fresh, _invite_approver, _share_vault, _sign_in, _verify
from tests.test_s1 import PIN, _keys, _me, _pack, _wrap

ROOT = Path(__file__).resolve().parents[1]
MARK = "N" * 24
FRESH = "M" * 24
KEY = "K" * 48
PRIVATE = "P" * 24
QUIET = "Ask Alex to sign in. They have not signed in for 90 days."


def _ready(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    me = _me(client, headers)
    client.app.state.box.db.update_business(me["business_id"], display_name="Harbor Desk")
    return client, headers, me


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
    if nonce.status_code != 200:
        return nonce
    message = nonce.json()["message"]
    signed = Account.sign_message(encode_defunct(text=message), account.key)
    path = "/api/next/see" if purpose == "next-see" else "/api/next/answer"
    body = {
        "wallet": account.address,
        "message": message,
        "signature": signed.signature.hex(),
    }
    body.update(extra)
    return client.post(path, json=body)


def _seal(client, headers, row_id, blob=MARK):
    return client.post("/api/next/copies", headers=headers, json={
        "payment_pin": PIN,
        "copies": [{
            "id": row_id,
            "wrapped_bdk": blob,
            "wrapped_odk": "O" * 24,
            "bdk_sealer": "A" * 40,
            "odk_sealer": "A" * 40,
        }],
    })


def _rekey(client, headers, wraps, next_wraps):
    records, messages, activity = _pack(client, headers)
    return client.post("/api/rekey", headers=headers, json={
        "payment_pin": PIN,
        "records": records,
        "messages": messages,
        "activity": activity,
        "wraps": wraps,
        "next_wraps": next_wraps,
    })


def _person(client, headers, row_id):
    listed = client.get("/api/next", headers=headers)
    assert listed.status_code == 200, listed.text
    return next(row for row in listed.json()["people"] if row["id"] == row_id)


def test_a_fourth_person_the_owner_and_a_missing_pin_are_refused(monkeypatch, tmp_path):
    client, headers, me = _ready(monkeypatch, tmp_path)
    bare = client.post("/api/next", headers=headers, json={
        "wallet": Account.create().address, "label": "Alex",
    })
    assert bare.status_code == 400
    assert bare.json()["detail"] == "Enter your payment PIN."
    own = _add(client, headers, me["wallet"], "Me")
    assert own.status_code == 400
    assert own.json()["detail"] == "Pick someone else."
    for label in ("Alex", "Blair", "Casey"):
        added = _add(client, headers, Account.create().address, label)
        assert added.status_code == 200, added.text
    fourth = _add(client, headers, Account.create().address, "Drew")
    assert fourth.status_code == 400
    assert fourth.json()["detail"] == "Name up to three people."


def test_an_asked_person_can_see_and_accept_without_a_copy_leaking(monkeypatch, tmp_path):
    client, headers, me = _ready(monkeypatch, tmp_path)
    stranger = _sign_next(client, Account.create(), "next-see")
    assert stranger.status_code == 404
    assert stranger.json()["detail"] == "You are not next in line."
    guest = Account.create()
    added = _add(client, headers, guest.address, "Alex")
    assert added.status_code == 200, added.text
    row_id = added.json()["id"]
    seen = _sign_next(client, guest, "next-see")
    assert seen.status_code == 200, seen.text
    body = seen.json()
    assert "token" not in body
    assert "wrapped_bdk" not in seen.text
    assert body["lines"][0]["name"] == "Harbor Desk"
    assert body["lines"][0]["place"] == 1
    assert body["lines"][0]["status"] == "asked"
    accepted = _sign_next(
        client, guest, "next-accept", me["business_id"], row_id,
        public_key=KEY, wrapped_private=PRIVATE,
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json() == {"ok": True}
    person = _person(client, headers, row_id)
    assert person["words"] == "Accepted, not finished yet"
    assert person["counts"] is False
    sealed = _seal(client, headers, row_id)
    assert sealed.status_code == 200, sealed.text
    assert MARK not in sealed.text
    person = _person(client, headers, row_id)
    assert person["status"] == "finished"
    assert person["words"] == "Ready"
    assert person["counts"] is True
    listed = client.get("/api/next", headers=headers)
    assert MARK not in listed.text
    assert "wrapped_bdk" not in listed.text
    assert "wrapped_private" not in listed.text
    assert "vault_salt" not in listed.text
    assert MARK not in client.get("/api/activity", headers=headers).text
    import server
    snap = server._backup_snapshot(client.app.state.box, me["business_id"])
    text = json.dumps({
        "records": snap["records"],
        "members": snap["members"],
        "activity": list(snap["activity"]),
        "rules": snap["rules"],
    })
    assert "next_people" not in text
    assert MARK not in text


def test_rekey_keeps_the_finished_copy_until_a_fresh_one_arrives(monkeypatch, tmp_path):
    client, headers, me = _ready(monkeypatch, tmp_path)
    _keys(client, headers, "A" * 48)
    me = _me(client, headers)
    guest = Account.create()
    row_id = _add(client, headers, guest.address, "Alex").json()["id"]
    accepted = _sign_next(
        client, guest, "next-accept", me["business_id"], row_id,
        public_key=KEY, wrapped_private=PRIVATE,
    )
    assert accepted.status_code == 200, accepted.text
    assert _seal(client, headers, row_id).status_code == 200
    database = client.app.state.box.db
    assert database.next_by_id(row_id)["wrapped_bdk"] == MARK
    wraps = [_wrap(me["member_id"], "A" * 48)]
    refused = _rekey(client, headers, wraps, [])
    assert refused.status_code == 409, refused.text
    assert database.next_by_id(row_id)["wrapped_bdk"] == MARK
    ok = _rekey(client, headers, wraps, [{
        "next_id": row_id,
        "wrapped_bdk": FRESH,
        "wrapped_odk": "O" * 24,
        "bdk_sealer": "A" * 48,
        "odk_sealer": "A" * 48,
    }])
    assert ok.status_code == 200, ok.text
    assert database.next_by_id(row_id)["wrapped_bdk"] == FRESH
    assert FRESH not in client.get("/api/next", headers=headers).text
    assert FRESH not in client.get("/api/activity", headers=headers).text


def test_reorder_and_remove_are_logged_and_told_once(monkeypatch, tmp_path):
    client, headers, _me_row = _ready(monkeypatch, tmp_path)
    first = Account.create()
    second = Account.create()
    id_a = _add(client, headers, first.address, "Alex").json()["id"]
    id_b = _add(client, headers, second.address, "Blair").json()["id"]
    ordered = client.post("/api/next/order", headers=headers, json={
        "payment_pin": PIN, "ids": [id_b, id_a],
    })
    assert ordered.status_code == 200, ordered.text
    people = client.get("/api/next", headers=headers).json()["people"]
    assert [row["id"] for row in people] == [id_b, id_a]
    assert [row["place"] for row in people] == [1, 2]
    removed = client.post(f"/api/next/{id_b}/remove", headers=headers, json={"payment_pin": PIN})
    assert removed.status_code == 200, removed.text
    left = client.get("/api/next", headers=headers).json()["people"]
    assert [row["id"] for row in left] == [id_a]
    log = client.get("/api/activity", headers=headers).text
    assert "next_order" in log
    assert "next_remove" in log
    alerts = client.get("/api/alerts/security", headers=headers).text
    assert "Who takes over changed." in alerts
    assert _sign_next(
        client, first, "next-accept", _me_row["business_id"], id_a,
        public_key=KEY, wrapped_private=PRIVATE,
    ).status_code == 200
    database = client.app.state.box.db
    with database.lock:
        database.conn.execute(
            "UPDATE next_people SET last_checkin=? WHERE id=?",
            ("2020-01-01T00:00:00Z", id_a),
        )
        database.conn.commit()
    told = client.get("/api/next", headers=headers)
    assert told.status_code == 200, told.text
    assert told.json()["notices"] == [QUIET]
    again = client.get("/api/next", headers=headers)
    assert again.json()["notices"] == []
    rows = client.get("/api/alerts/security", headers=headers).json()["alerts"]
    assert sum(1 for row in rows if row.get("message") == QUIET) == 1


def test_decline_and_step_down_clear_the_copies(monkeypatch, tmp_path):
    client, headers, me = _ready(monkeypatch, tmp_path)
    declining = Account.create()
    declined_id = _add(client, headers, declining.address, "Blair").json()["id"]
    declined = _sign_next(client, declining, "next-decline", me["business_id"], declined_id)
    assert declined.status_code == 200, declined.text
    database = client.app.state.box.db
    row = database.next_by_id(declined_id)
    assert row["status"] == "declined"
    assert row["wrapped_bdk"] == ""
    assert row["wrapped_private"] == ""
    guest = Account.create()
    row_id = _add(client, headers, guest.address, "Alex").json()["id"]
    assert _sign_next(
        client, guest, "next-accept", me["business_id"], row_id,
        public_key=KEY, wrapped_private=PRIVATE,
    ).status_code == 200
    assert _seal(client, headers, row_id).status_code == 200
    assert database.next_by_id(row_id)["wrapped_bdk"] == MARK
    stepped = _sign_next(client, guest, "next-down", me["business_id"], row_id)
    assert stepped.status_code == 200, stepped.text
    row = database.next_by_id(row_id)
    assert row["status"] == "stepped_down"
    assert row["wrapped_bdk"] == ""
    assert row["wrapped_odk"] == ""
    assert MARK not in client.get("/api/activity", headers=headers).text
    assert MARK not in client.get("/api/next", headers=headers).text


def test_an_approver_cannot_list_and_a_next_person_opens_no_company(monkeypatch, tmp_path):
    client, headers, me = _ready(monkeypatch, tmp_path)
    approver = Account.create()
    invited = _invite_approver(client, headers, approver.address)
    _accept(client, approver, me["business_id"])
    _share_vault(client, headers, invited["id"])
    _user, approver_headers = _sign_in(client, approver, me["business_id"])
    _agree_and_pin(client, approver_headers)
    listed = client.get("/api/next", headers=approver_headers)
    assert listed.status_code == 403
    assert listed.json()["detail"] == "Owner only"
    guest = Account.create()
    assert _add(client, headers, guest.address, "Alex").status_code == 200
    database = client.app.state.box.db
    before = database.business_count()
    _account, verified = _verify(client, guest)
    assert verified.status_code == 200, verified.text
    body = verified.json()
    assert body["next_line"] is True
    assert "token" not in body
    assert body["lines"][0]["name"] == "Harbor Desk"
    assert "wrapped_bdk" not in verified.text
    assert database.business_count() == before
    denied = client.get("/api/records")
    assert denied.status_code == 401


def test_the_page_says_what_this_is_and_leaves_the_list_out_of_the_file():
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    words = (ROOT / "static/js/words.js").read_text(encoding="utf-8")
    assert "This passes on control of Betty, not legal ownership of the company." in view
    assert "Don't pick a person who also controls the hosting account. That person could get around the wait." in view
    assert "The list of who takes over is not in the file." in view
    assert "Betty has no email." in view
    assert "You are asked to be next in line for " in view
    assert "s.nextDays" in view
    assert view.count('href="#/next"') >= 3
    start = app.index("async function removeMember")
    end = app.index("async function putBill")
    body = app[start:end]
    assert "for (let attempt" in body
    assert 'call("/api/next")' in body
    assert "next_wraps" in body
    assert '"next"' in app.split("const KNOWN", 1)[1].split(");", 1)[0]
    for key in ("next_add", "next_remove", "next_order", "next_accept", "next_decline", "next_down", "next_finish"):
        assert f"{key}:" in words
