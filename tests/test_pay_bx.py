"""A removed company takes every company table with it, and nonces stay bounded."""

import time

from eth_account import Account

import db
import outside_agent
from agents_a2a import create_partner, partner_by_secret
from tests.test_api import _agree_and_pin, _fresh, _sign_in

PIN = "482913"
WALLET = "0x" + "a9" * 20
NONCE_WALLET = Account.from_key("0x" + "3e" * 32).address.lower()


def _iso(when: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(when))


def _counts(database, business_id: str) -> dict:
    names = {row[0] for row in database.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    found = {}
    for table in db.BUSINESS_TABLES:
        if table not in names:
            continue
        found[table] = database.conn.execute(
            f'SELECT COUNT(*) AS n FROM "{table}" WHERE business_id=?',  # noqa: S608  the name is a fixed identifier or an allowlist; values are bound
            (business_id,),
        ).fetchone()["n"]
    return found


def test_a_new_business_table_is_outside_the_list(tmp_path):
    database = db.DB(tmp_path / "schema-hearth.db")
    outside_agent.ensure(database)
    assert database.business_id_tables() == set(db.BUSINESS_TABLES)
    database.conn.execute(
        "CREATE TABLE hearthglass_notes (business_id TEXT NOT NULL, body TEXT NOT NULL)"
    )
    database.conn.commit()
    extra = database.business_id_tables() - set(db.BUSINESS_TABLES)
    assert extra == {"hearthglass_notes"}


def test_partner_key_needs_the_company_row(tmp_path):
    database = db.DB(tmp_path / "key-hearth.db")
    business_id = database.create_business("demo", 0, "{}", {})
    row, secret = create_partner(
        database, business_id, "Hearthglass Pottery", "v-hearth",
        "Hearthglass Pottery", "HG-220", "", "kiln-door",
    )
    assert partner_by_secret(database, secret)["id"] == row["id"]
    database.conn.execute("DELETE FROM businesses WHERE id=?", (business_id,))
    database.conn.commit()
    assert partner_by_secret(database, secret) is None


def test_reset_keeps_the_sign_in_and_a_pin_lock(tmp_path):
    database = db.DB(tmp_path / "reset-hearth.db")
    business_id = database.create_business("demo", 0, "{}", {})
    member_id = database.add_member(business_id, WALLET, "owner", "active", WALLET)
    database.update_member(member_id, pay_fails=4, pay_pin_hash="hearth-pin-hash")
    database.create_session("tok-hearth-session", WALLET, business_id, time.time() + 3600, "desk-hearth", 1)
    database.device_seen("desk-hearth", member_id)
    database.add_anchor(business_id, "bill-hearth-7741", "0x" + "ab" * 32)
    database.add_message(
        business_id, "team", member_id, "", "iviviviviviviviv", "aGVhcnRo", "", "", "", "", "",
    )
    database.save_login_policy(business_id, "kiln-door", "pay.hearthglass.example", "vendor")
    database.add_security_alert(business_id, "high", "pin_fail", "Too many tries.", WALLET)
    database.add_security_alert(business_id, "low", "note", "A desk note.", WALLET)
    database.conn.execute(
        "INSERT INTO reminders(id, business_id, wallet, fire_at, kind) VALUES(?,?,?,?,?)",
        ("rem-hearth", business_id, WALLET, time.time() + 3600, "bill"),
    )
    database.conn.commit()
    database.reset_demo_business(business_id)
    assert database.business(business_id) is not None
    people = database.members(business_id)
    assert len(people) == 1
    assert people[0]["pay_pin_hash"] == "hearth-pin-hash"
    assert people[0]["pay_fails"] == 0
    assert database.session_by_hash("tok-hearth-session") is not None
    assert database.conn.execute(
        "SELECT device_id FROM devices WHERE member_id=?", (member_id,)
    ).fetchone()
    assert list(database.anchors(business_id)) == []
    assert list(database.messages(business_id)) == []
    assert database.login_policies(business_id) == []
    assert list(database.security_alerts(business_id)) == []
    assert database.conn.execute(
        "SELECT id FROM reminders WHERE business_id=?", (business_id,)
    ).fetchone() is None

    locked = database.create_business("demo", 0, "{}", {})
    locked_member = database.add_member(locked, WALLET, "owner", "active", WALLET)
    database.update_member(locked_member, pay_fails=5, pay_hard_lock=1)
    database.add_security_alert(locked, "high", "pin_fail", "Still locked.", WALLET)
    database.add_security_alert(locked, "low", "note", "Clear this.", WALLET)
    database.reset_demo_business(locked, keep_pin_lock=True)
    person = database.members(locked)[0]
    assert person["pay_fails"] == 5
    assert person["pay_hard_lock"] == 1
    assert [row["rule"] for row in database.security_alerts(locked)] == ["pin_fail"]


def test_old_agent_tasks_drop_and_a_new_one_stays(tmp_path):
    database = db.DB(tmp_path / "tasks-hearth.db")
    business_id = database.create_business("demo", 0, "{}", {})
    partner, _secret = create_partner(
        database, business_id, "Hearthglass Pottery", "v-hearth",
        "Hearthglass Pottery", "HG-220", "", "kiln-door",
    )
    other, _other_secret = create_partner(
        database, business_id, "Kiln Goods", "v-kiln",
        "Kiln Goods", "KG-18", "", "kiln-shelf",
    )
    old = _iso(time.time() - 8 * 86400)
    database.conn.execute(
        "INSERT INTO agent_tasks(id, business_id, partner_id, body, updated_at) VALUES(?,?,?,?,?)",
        ("task-old-hearth", business_id, partner["id"], "old slip", old),
    )
    base = time.time()
    for number in range(60):
        database.conn.execute(
            "INSERT INTO agent_tasks(id, business_id, partner_id, body, updated_at) VALUES(?,?,?,?,?)",
            (f"task-h-{number:02d}", business_id, partner["id"], f"slip {number}", _iso(base + number)),
        )
    database.conn.execute(
        "INSERT INTO agent_tasks(id, business_id, partner_id, body, updated_at) VALUES(?,?,?,?,?)",
        ("task-kiln-only", business_id, other["id"], "one shelf slip", _iso(base + 5)),
    )
    database.conn.commit()
    assert database.sweep_demo(7) == 0
    ids = {row["id"] for row in database.conn.execute("SELECT id FROM agent_tasks")}
    assert "task-old-hearth" not in ids
    assert "task-h-59" in ids
    assert "task-kiln-only" in ids
    assert sum(1 for task_id in ids if task_id.startswith("task-h-")) == db.TASK_KEEP
    assert database.business(business_id) is not None


def test_ten_thousand_nonces_then_one_sweep_is_near_zero(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    for _ in range(15):
        posted = client.post("/api/auth/nonce", json={"wallet": NONCE_WALLET})
        assert posted.status_code == 200, posted.text
    import server
    database = server.app.state.box.db
    database.conn.execute(
        "INSERT INTO nonces(nonce, wallet, message, expires_at, used) VALUES(?,?,?,?,1)",
        ("hearth-used", NONCE_WALLET, "used", time.time() + 86400),
    )
    later = time.time() + 600
    database.conn.executemany(
        "INSERT INTO nonces(nonce, wallet, message, expires_at, used) VALUES(?,?,?,?,?)",
        [(f"hearth-nonce-{number}", NONCE_WALLET, "sign-in", later, 0) for number in range(10000)],
    )
    database.conn.commit()
    piled = database.conn.execute("SELECT COUNT(*) AS n FROM nonces").fetchone()["n"]
    assert piled >= 10000
    database.sweep_demo(7)
    left = database.conn.execute("SELECT COUNT(*) AS n FROM nonces").fetchone()["n"]
    assert left <= db.NONCE_CAP
    assert left < 500
    assert database.conn.execute(
        "SELECT nonce FROM nonces WHERE nonce=?", ("hearth-used",)
    ).fetchone() is None
    fresh = client.post("/api/auth/nonce", json={"wallet": NONCE_WALLET})
    assert fresh.status_code == 200, fresh.text
    assert database.take_nonce(fresh.json()["nonce"], NONCE_WALLET) is not None


def test_sweep_drops_the_stale_demo_company_and_its_key(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="demo")
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    me = client.get("/api/me", headers=headers).json()
    business_id = me["business_id"]
    member_id = me["member_id"]
    made = client.post("/api/agents/partners", headers=headers, json={
        "name": "Hearthglass Pottery",
        "vendor_id": "v-hearth",
        "vendor_name": "Hearthglass Pottery",
        "saved_account": "HG-220",
        "login_id": "kiln-door",
    })
    assert made.status_code == 200, made.text
    secret = made.json()["key"]
    partner_id = made.json()["partner"]["id"]
    paired = client.post("/api/extension/pair", headers=headers, json={"pin": PIN})
    assert paired.status_code == 200, paired.text
    token = paired.json()["token"]
    import server
    database = server.app.state.box.db
    outside_agent.ensure(database)
    database.add_anchor(business_id, "bill-hearth-7741", "0x" + "ab" * 32)
    database.conn.execute(
        """INSERT INTO agent_bills(
             id, business_id, partner_id, vendor_id, invoice_number, amount_cents, kind, status, created_at, payable)
           VALUES(?,?,?,?,?,?,?,?,?,0)""",
        ("ab-hearth-7741", business_id, partner_id, "v-hearth", "HG-7741", 8750, "site", "filed", db.now_iso()),
    )
    database.conn.execute(
        "INSERT INTO agent_tasks(id, business_id, partner_id, body, updated_at) VALUES(?,?,?,?,?)",
        ("task-hearth-live", business_id, partner_id, "slip 7741", db.now_iso()),
    )
    database.conn.execute(
        "INSERT INTO partner_reads(day, partner_id, n) VALUES(?,?,?)",
        ("2026-12-11", partner_id, 2),
    )
    database.conn.execute(
        """INSERT INTO outside_agents(
             id, business_id, card_url, name, skill_id, skill_name, call_cap_cents, created_at)
           VALUES(?,?,?,?,?,?,?,?)""",
        ("oa-hearth", business_id, "https://agents.hearthglass.example/card",
         "Hearthglass", "slip", "Slip", 5, db.now_iso()),
    )
    database.conn.execute("INSERT INTO outside_seed(business_id) VALUES(?)", (business_id,))
    database.add_message(
        business_id, "team", member_id, "", "iviviviviviviviv", "aGVhcnRo", "", "", "", "", "",
    )
    database.save_login_policy(business_id, "kiln-door", "pay.hearthglass.example", "vendor")
    database.device_seen("desk-hearth", member_id)
    keep_id = database.create_business("demo", 0, "{}", {})
    database.add_anchor(keep_id, "bill-keep-hearth", "0x" + "cd" * 32)
    database.conn.execute(
        "INSERT INTO agent_tasks(id, business_id, partner_id, body, updated_at) VALUES(?,?,?,?,?)",
        ("task-keep-hearth", keep_id, "partner-keep", "keep slip", db.now_iso()),
    )
    database.conn.execute(
        "INSERT INTO partner_reads(day, partner_id, n) VALUES(?,?,?)",
        ("2026-12-11", "partner-keep", 1),
    )
    stay_id = database.create_business("self-hosted", 0, "{}", {})
    keep_member = database.add_member(keep_id, "0x" + "b4" * 20, "owner", "active", "0x" + "b4" * 20)
    database.device_seen("desk-keep", keep_member)
    old = _iso(time.time() - 8 * 86400)
    database.conn.execute("UPDATE businesses SET last_use=? WHERE id=?", (old, business_id))
    database.conn.execute("UPDATE businesses SET last_use=? WHERE id=?", (old, stay_id))
    database.conn.commit()
    assert database.sweep_demo(7) == 1
    assert database.business(business_id) is None
    assert database.business(keep_id) is not None
    assert database.business(stay_id) is not None
    counts = _counts(database, business_id)
    assert set(counts) == set(db.BUSINESS_TABLES)
    assert all(value == 0 for value in counts.values())
    assert database.conn.execute(
        "SELECT device_id FROM devices WHERE member_id=?", (member_id,)
    ).fetchone() is None
    assert database.conn.execute(
        "SELECT device_id FROM devices WHERE member_id=?", (keep_member,)
    ).fetchone()
    assert database.conn.execute(
        "SELECT n FROM partner_reads WHERE partner_id=?", (partner_id,)
    ).fetchone() is None
    assert database.conn.execute(
        "SELECT n FROM partner_reads WHERE partner_id=?", ("partner-keep",)
    ).fetchone()["n"] == 1
    assert database.conn.execute(
        "SELECT id FROM agent_tasks WHERE id=?", ("task-keep-hearth",)
    ).fetchone()
    assert list(database.anchors(keep_id))
    assert partner_by_secret(database, secret) is None
    filed = client.post("/a2a", json={
        "jsonrpc": "2.0",
        "id": "hearth-1",
        "method": "SendMessage",
        "params": {"message": {
            "messageId": "hearth-msg-1",
            "role": "ROLE_USER",
            "parts": [{"text": "Invoice HG-7741 from Hearthglass Pottery. Amount due 87.50."}],
        }},
    }, headers={"X-Agent-Key": secret, "A2A-Version": "1.0"})
    assert filed.status_code == 200, filed.text
    assert "does not accept that agent key" in filed.text
    assert database.conn.execute(
        "SELECT id FROM agent_bills WHERE invoice_number=?", ("HG-7741",)
    ).fetchone() is None
    nxt = client.get("/api/extension/next", headers={"Authorization": "Bearer " + token})
    assert nxt.status_code == 401
    assert "disconnected" in nxt.text
