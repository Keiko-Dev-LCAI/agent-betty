"""Shared keys still open after the person who sealed them is gone."""

import subprocess
from pathlib import Path

from eth_account import Account

from backup import build_zip
from tests.test_api import _accept, _agree_and_pin, _fresh, _sign_in

ROOT = Path(__file__).resolve().parents[1]
PIN = "482913"
PRIV = "W" * 24
BLOB = "B" * 20
ODK = "O" * 20


def _me(client, headers):
    me = client.get("/api/me", headers=headers)
    assert me.status_code == 200, me.text
    return me.json()


def _pack(client, headers):
    records = client.get("/api/records", headers=headers).json()["records"]
    messages = client.get("/api/messages", headers=headers).json()["messages"]
    activity = client.get("/api/activity", headers=headers).json()["entries"]
    recs = [{
        "id": row["id"], "iv": row["iv"], "ciphertext": row["ciphertext"], "base_rev": int(row["rev"]),
    } for row in records]
    msgs = [{
        "id": row["id"],
        "iv": row.get("iv") or "",
        "ciphertext": row.get("ciphertext") or "",
        "copy_iv": row.get("copy_iv") or "",
        "copy_cipher": row.get("copy_cipher") or "",
        "base_rev": int(row.get("rev") or 1),
    } for row in messages]
    acts = [{
        "id": row["id"], "details_iv": row.get("details_iv") or "", "details_ct": row.get("details_ct") or "",
    } for row in activity]
    return recs, msgs, acts


def _rekey(client, headers, wraps, remove_id="", demote_id=""):
    records, messages, activity = _pack(client, headers)
    body = {
        "payment_pin": PIN,
        "records": records,
        "messages": messages,
        "activity": activity,
        "wraps": wraps,
    }
    if remove_id:
        body["remove_member_id"] = remove_id
    if demote_id:
        body["demote_member_id"] = demote_id
    return client.post("/api/rekey", headers=headers, json=body)


def _keys(client, headers, public_key):
    saved = client.post("/api/keys", headers=headers, json={
        "public_key": public_key, "wrapped_private": PRIV,
    })
    assert saved.status_code == 200, saved.text


def _wrap(member_id, sealer, odk=""):
    item = {"member_id": member_id, "wrapped_bdk": BLOB + member_id[:4], "bdk_sealer": sealer}
    if odk:
        item["wrapped_odk"] = odk
        item["odk_sealer"] = sealer
    return item


def _owner(client, headers, business_id):
    account = Account.create()
    invited = client.post("/api/members/invite", headers=headers, json={
        "wallet": account.address, "payment_pin": PIN, "role": "owner",
    })
    assert invited.status_code == 200, invited.text
    _accept(client, account, business_id)
    _user, user_headers = _sign_in(client, account, business_id)
    _agree_and_pin(client, user_headers)
    _keys(client, user_headers, (account.address + "OWNERKEY")[:60])
    return account, user_headers, invited.json()["id"]


def _row(database, business_id, member_id):
    return database.member_by_id(member_id)


def test_real_crypto_opens_only_with_the_sealer():
    run = subprocess.run(
        ["/usr/bin/node", "tests/s1-open.mjs"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
        env={"PATH": "/usr/bin:/bin"},
    )
    assert run.returncode == 0, run.stderr
    assert "PASS" in run.stdout


def test_removing_an_owner_without_the_new_owner_key_writes_nothing(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    _keys(client, headers, "A" * 48)
    me = _me(client, headers)
    second, _second_headers, second_id = _owner(client, headers, me["business_id"])
    import server
    database = server.app.state.box.db
    before = _row(database, me["business_id"], second_id)
    people = client.get("/api/team", headers=headers).json()["members"]
    mine = next(person["id"] for person in people if person["wallet"] == me["wallet"])
    refused = _rekey(client, headers, [_wrap(mine, "A" * 48)], second_id)
    assert refused.status_code == 409, refused.text
    after = _row(database, me["business_id"], second_id)
    assert after["status"] != "removed"
    assert after["role"] == "owner"
    assert after["public_key"] == before["public_key"]
    assert second.address.startswith("0x")


def test_three_owners_leave_and_removal_ends_their_own_setup(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    sealer = "A" * 48
    _keys(client, headers, sealer)
    me = _me(client, headers)
    business_id = me["business_id"]
    second, _second_headers, second_id = _owner(client, headers, business_id)
    third, _third_headers, third_id = _owner(client, headers, business_id)
    import server
    database = server.app.state.box.db
    database.conn.execute(
        """INSERT INTO sessions(id, token_hash, wallet, business_id, expires_at, device_id, stay, signed_at)
           VALUES(?,?,?,?,?,?,?,?)""",
        ("sess-left", "hash-left", second.address.lower(), business_id, 9_999_999_999, "dev-left", 0, 1),
    )
    database.conn.execute(
        """INSERT INTO devices(device_id, member_id, has_pin, first_seen, last_seen)
           VALUES(?,?,?,?,?)""",
        ("dev-left", second_id, 1, "2026-12-01T00:00:00Z", "2026-12-01T00:00:00Z"),
    )
    database.conn.execute(
        """INSERT INTO device_login(device_id, wallet, secret, verifier, fails)
           VALUES(?,?,?,?,?)""",
        ("dev-left", second.address.lower(), "secret-left", "verifier-left", 0),
    )
    database.conn.execute(
        """INSERT INTO push_subs(id, business_id, wallet, endpoint, p256dh, auth)
           VALUES(?,?,?,?,?,?)""",
        ("push-left", business_id, second.address.lower(), "https://push.example/left", "p256", "auth"),
    )
    database.conn.execute(
        """INSERT INTO reminders(id, business_id, wallet, fire_at, sent)
           VALUES(?,?,?,?,?)""",
        ("rem-left", business_id, second.address.lower(), 1, 0),
    )
    database.conn.execute(
        """INSERT INTO report_schedules(id, business_id, wallet, kind, hhmm, tz)
           VALUES(?,?,?,?,?,?)""",
        ("sched-left", business_id, second.address.lower(), "morning", "08:00", "UTC"),
    )
    database.conn.execute(
        """INSERT INTO extension_devices(id, business_id, wallet, token_hash, created, expires, revoked, seen)
           VALUES(?,?,?,?,?,?,?,?)""",
        ("ext-left", business_id, second.address.lower(), "hash-ext-left", 1, 9_999_999_999, 0, 0),
    )
    database.conn.execute(
        """INSERT INTO auto_rules(id, business_id, vendor_id, max_cents, lead_days, fingerprint, set_by, set_at, active, applied)
           VALUES(?,?,?,?,?,?,?,?,?,?)""",
        ("rule-left", business_id, "v-left", 100, 1, "fp-left", second.address.lower(), "2026-12-01T00:00:00Z", 1, 0),
    )
    database.conn.execute(
        """INSERT INTO auto_rules(id, business_id, vendor_id, max_cents, lead_days, fingerprint, set_by, set_at, active, applied)
           VALUES(?,?,?,?,?,?,?,?,?,?)""",
        ("rule-keep", business_id, "v-keep", 100, 1, "fp-keep", me["wallet"].lower(), "2026-12-01T00:00:00Z", 1, 0),
    )
    database.conn.commit()
    people = {person["wallet"]: person["id"] for person in client.get("/api/team", headers=headers).json()["members"]}
    mine = people[me["wallet"]]
    first = _rekey(client, headers, [
        _wrap(mine, sealer, ODK),
        _wrap(third_id, sealer, ODK + "3"),
    ], second_id)
    assert first.status_code == 200, first.text
    gone = _row(database, business_id, second_id)
    assert gone["status"] == "removed"
    assert gone["public_key"]
    assert gone["wrapped_bdk"] in (None, "")
    assert database.conn.execute(
        "SELECT COUNT(*) FROM sessions WHERE lower(wallet)=lower(?)", (second.address,),
    ).fetchone()[0] == 0
    assert database.conn.execute(
        "SELECT COUNT(*) FROM devices WHERE member_id=?", (second_id,),
    ).fetchone()[0] == 0
    assert database.conn.execute(
        "SELECT COUNT(*) FROM device_login WHERE lower(wallet)=lower(?)", (second.address,),
    ).fetchone()[0] == 0
    assert database.conn.execute(
        "SELECT COUNT(*) FROM push_subs WHERE id=?", ("push-left",),
    ).fetchone()[0] == 0
    assert database.conn.execute(
        "SELECT COUNT(*) FROM reminders WHERE id=?", ("rem-left",),
    ).fetchone()[0] == 0
    assert database.conn.execute(
        "SELECT COUNT(*) FROM report_schedules WHERE id=?", ("sched-left",),
    ).fetchone()[0] == 0
    assert database.conn.execute(
        "SELECT revoked FROM extension_devices WHERE id=?", ("ext-left",),
    ).fetchone()[0] == 1
    assert database.conn.execute(
        "SELECT active FROM auto_rules WHERE id=?", ("rule-left",),
    ).fetchone()[0] == 0
    assert database.conn.execute(
        "SELECT active FROM auto_rules WHERE id=?", ("rule-keep",),
    ).fetchone()[0] == 1
    kept = _row(database, business_id, third_id)
    assert kept["wrapped_odk"] == ODK + "3"
    assert kept["odk_sealer"] == sealer
    assert kept["bdk_sealer"] == sealer
    second_leave = _rekey(client, headers, [_wrap(mine, sealer, ODK + "A")], third_id)
    assert second_leave.status_code == 200, second_leave.text
    last = _row(database, business_id, third_id)
    assert last["status"] == "removed"
    assert last["public_key"]
    still = _row(database, business_id, mine)
    assert still["role"] == "owner"
    assert still["status"] == "active"
    assert still["wrapped_odk"] == ODK + "A"
    assert still["odk_sealer"] == sealer


def test_stepping_down_without_a_new_owner_key_is_refused(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    me = _me(client, headers)
    _second, _second_headers, second_id = _owner(client, headers, me["business_id"])
    refused = client.post(
        f"/api/members/{second_id}/role",
        headers=headers,
        json={"payment_pin": PIN, "role": "approver"},
    )
    assert refused.status_code == 400, refused.text
    assert "owner key" in refused.json()["detail"]


def test_an_old_backup_keeps_public_keys_and_names_the_wallet(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    account, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    _keys(client, headers, "A" * 48)
    stranger = "0x" + "22" * 20
    raw = build_zip({
        "records": [],
        "members": [
            {
                "wallet": account.address,
                "role": "owner",
                "status": "active",
                "public_key": "A" * 48,
                "wrapped_private": PRIV,
                "wrapped_bdk": BLOB,
                "wrapped_odk": ODK,
            },
            {
                "wallet": stranger,
                "role": "owner",
                "status": "removed",
                "public_key": "S" * 48,
            },
        ],
        "activity": [],
        "rules": {},
    }, "test")
    saved = client.post(
        "/api/backup/restore",
        headers=headers,
        files={"file": ("company.betty-backup", raw, "application/zip")},
        data={"payment_pin": PIN},
    )
    assert saved.status_code == 200, saved.text
    body = saved.json()
    wallets = {row["wallet"].lower(): row["public_key"] for row in body["key_holders"]}
    assert wallets[stranger.lower()] == "S" * 48
    me = _me(client, headers)
    assert me["wrapped_bdk"] == BLOB
    assert me["bdk_sealer"] == ""
    assert me["wrapped_odk"] == ODK
    assert me["odk_sealer"] == ""
