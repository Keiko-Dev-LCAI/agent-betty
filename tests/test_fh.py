"""List routes return one page. Writes stop at one daily budget. The full list stays available until the desk poll uses the cursor."""

import json
import time

import pytest

import payrun
import quota
from tests.bzutil import call_js, js_dir
from tests.test_api import _agree_and_pin, _fresh, _sign_in

_PIN = "482913"
_IV = "iviviviviviv"
_SHORT = "abcdefgh"


def _owner(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _who, headers = _sign_in(client)
    _agree_and_pin(client, headers, _PIN)
    me = client.get("/api/me", headers=headers).json()
    return client, headers, me


def test_message_page_is_newest_first_and_the_cursor_continues(monkeypatch, tmp_path):
    client, headers, me = _owner(monkeypatch, tmp_path)
    database = client.app.state.box.db
    business = me["business_id"]
    sender = me["member_id"]
    for index in range(250):
        database.conn.execute(
            """INSERT INTO messages(business_id, id, channel, sender_id, recipient_id, created_at)
               VALUES(?,?, 'team', ?, '', ?)""",
            (business, f"m{index:04d}", sender, f"2026-12-25T12:{index // 60:02d}:{index % 60:02d}Z"),
        )
    database.conn.commit()
    first = client.get("/api/messages?limit=200", headers=headers)
    assert first.status_code == 200, first.text
    body = first.json()
    assert len(body["messages"]) == 200
    assert body["messages"][0]["id"] == "m0249"
    assert body["next"]
    second = client.get("/api/messages?limit=200&after=" + body["next"], headers=headers)
    assert second.status_code == 200, second.text
    rest = second.json()
    assert len(rest["messages"]) == 50
    assert rest["next"] == ""
    assert rest["messages"][-1]["id"] == "m0000"
    whole = client.get("/api/messages", headers=headers)
    assert len(whole.json()["messages"]) == 250
    client.close()


def test_activity_page_is_newest_first(monkeypatch, tmp_path):
    client, headers, me = _owner(monkeypatch, tmp_path)
    database = client.app.state.box.db
    business = me["business_id"]
    wallet = str(me["wallet"]).lower()
    for index in range(250):
        database.conn.execute(
            """INSERT INTO activity(business_id, ts, wallet, action, target, prev_hash, entry_hash)
               VALUES(?,?,?,?,?,?,?)""",
            (business, "2026-12-25T12:00:00Z", wallet, "note", f"n{index}", "0", f"h{index}"),
        )
    database.conn.commit()
    total = int(database._one(
        "SELECT COUNT(*) AS n FROM activity WHERE business_id=?",
        (business,),
    )["n"])
    first = client.get("/api/activity?limit=200", headers=headers)
    assert first.status_code == 200, first.text
    body = first.json()
    assert len(body["entries"]) == 200
    assert body["entries"][0]["id"] > body["entries"][-1]["id"]
    assert body["next"]
    second = client.get("/api/activity?limit=200&after=" + body["next"], headers=headers)
    assert second.status_code == 200, second.text
    rest = second.json()
    assert len(rest["entries"]) == total - 200
    assert rest["next"] == ""
    assert rest["entries"][0]["id"] < body["entries"][-1]["id"]
    client.close()


def _count(database, sql, args):
    return int(database._one(sql, args)["n"])


def _set_count(database, day, business, member_key, kind, n):
    database.conn.execute(
        """INSERT INTO write_counts(day, business_id, member_key, kind, n)
           VALUES(?,?,?,?,?)
           ON CONFLICT(day, business_id, member_key, kind) DO UPDATE SET n=excluded.n""",
        (day, business, member_key, kind, int(n)),
    )
    database.conn.commit()


def _post_team(client, headers, ciphertext):
    return client.post("/api/messages", headers=headers, json={
        "channel": "team", "iv": _IV, "ciphertext": ciphertext,
    })


def test_message_count_stops_before_three_thousand(monkeypatch, tmp_path):
    client, headers, me = _owner(monkeypatch, tmp_path)
    box = client.app.state.box
    assert quota.MESSAGES_PER_MEMBER < 3000
    assert 3000 * 15000 < box.blob_cap
    database = box.db
    business = me["business_id"]
    posted = _post_team(client, headers, "x" * 15000)
    assert posted.status_code == 200, posted.status_code
    before = _count(database, "SELECT COUNT(*) AS n FROM messages WHERE business_id=?", (business,))
    _set_count(database, quota.pay_day(), business, me["member_id"], "message", quota.MESSAGES_PER_MEMBER)
    stopped = _post_team(client, headers, "x" * 15000)
    assert stopped.status_code == 429
    assert stopped.json()["detail"] == quota.MESSAGE_STOP
    assert _count(database, "SELECT COUNT(*) AS n FROM messages WHERE business_id=?", (business,)) == before
    client.close()


def test_message_bytes_share_the_saved_file_cap(monkeypatch, tmp_path):
    client, headers, me = _owner(monkeypatch, tmp_path)
    box = client.app.state.box
    database = box.db
    business = me["business_id"]
    database.conn.execute(
        "UPDATE businesses SET blob_bytes=? WHERE id=?",
        (box.blob_cap - 10, business),
    )
    database.conn.commit()
    before = _count(database, "SELECT COUNT(*) AS n FROM messages WHERE business_id=?", (business,))
    stopped = _post_team(client, headers, "x" * 15000)
    assert stopped.status_code == 413
    assert stopped.json()["detail"] == "This business is over its saved-file cap."
    assert _count(database, "SELECT COUNT(*) AS n FROM messages WHERE business_id=?", (business,)) == before
    client.close()


def test_activity_rows_stop_at_the_daily_budget(monkeypatch, tmp_path):
    client, _headers, me = _owner(monkeypatch, tmp_path)
    database = client.app.state.box.db
    business = me["business_id"]
    _set_count(
        database, quota.pay_day(), business, str(me["wallet"]).lower(), "activity", quota.ACTIVITY_PER_MEMBER,
    )
    with pytest.raises(quota.WriteBudget) as caught:
        database.append_activity(business, me["wallet"], "note", "t", "", "")
    assert caught.value.message == quota.ACTIVITY_STOP
    client.close()


def _insert_messages(database, business, sender, count):
    sql = """INSERT INTO messages(
               business_id, id, channel, sender_id, recipient_id, iv, ciphertext, created_at)
             VALUES(?,?, 'team', ?, '', ?, ?, ?)"""
    for start in range(0, count, 5000):
        rows = []
        for index in range(start, min(start + 5000, count)):
            rows.append((
                business, f"m{index:06d}", sender, _IV, _SHORT,
                f"2026-06-01T00:00:00.{index:06d}Z",
            ))
        database.conn.executemany(sql, rows)
    database.conn.commit()


def test_sixty_thousand_messages_page_and_the_desk_stays_small(monkeypatch, tmp_path):
    client, headers, me = _owner(monkeypatch, tmp_path)
    database = client.app.state.box.db
    business = me["business_id"]
    _insert_messages(database, business, me["member_id"], 60000)
    first = client.get("/api/messages?limit=200", headers=headers)
    assert first.status_code == 200
    body = first.json()
    assert len(body["messages"]) == 200
    assert body["messages"][0]["id"] == "m059999"
    assert body["next"]
    changed = client.get("/api/desk/changes?since=1970-01-01T00:00:00Z", headers=headers)
    assert changed.status_code == 200
    assert len(changed.content) < 300_000, len(changed.content)
    assert len(changed.json()["messages"]["messages"]) == 200
    client.close()


def test_approve_and_pay_start_skip_the_rest_of_the_log(monkeypatch, tmp_path):
    client, _headers, me = _owner(monkeypatch, tmp_path)
    database = client.app.state.box.db
    business = me["business_id"]
    sql = """INSERT INTO activity(
               business_id, ts, wallet, action, target, prev_hash, entry_hash, rev, promise)
             VALUES(?,?,?,?,?,?,?,?,?)"""
    for _start in range(0, 150000, 5000):
        database.conn.executemany(sql, [
            (business, "2026-01-01T00:00:00Z", "m", "note", "other", "0", "h", "", "")
            for _index in range(5000)
        ])
    database.conn.execute(sql, (
        business, "2026-01-01T00:00:01Z", "m", "bill_approve", "b-fh-bill", "0", "hb", "1",
        '{"amount_cents":100}',
    ))
    database.conn.commit()
    started = time.perf_counter()
    promise = payrun.current_promise(database, business, "b-fh-bill")
    approve_ms = (time.perf_counter() - started) * 1000
    spec = {"business_id": business, "bill_id": "b-fh-bill"}
    started = time.perf_counter()
    payrun._approved(database, spec)
    start_ms = (time.perf_counter() - started) * 1000
    assert promise == '{"amount_cents":100}'
    assert approve_ms < 200, round(approve_ms, 1)
    assert start_ms < 200, round(start_ms, 1)
    client.close()


def test_records_and_security_alerts_page_newest_first(monkeypatch, tmp_path):
    client, headers, me = _owner(monkeypatch, tmp_path)
    database = client.app.state.box.db
    business = me["business_id"]
    record_sql = """INSERT INTO records(
                      business_id, id, kind, iv, ciphertext, created_at, updated_at, rev, writer, audience, seq)
                    VALUES(?,?, 'vendor', ?, ?, ?, ?, 1, '', '', ?)"""
    stamp = "2026-07-01T00:00:00Z"
    database.conn.executemany(record_sql, [
        (business, f"v{index:04d}", _IV, _SHORT, stamp, stamp, 100000 + index)
        for index in range(250)
    ])
    alert_sql = """INSERT INTO security_alerts(
                     id, business_id, ts, severity, rule, message, status, wallet)
                   VALUES(?,?,?,?, 'note', 'm', 'open', 'm')"""
    database.conn.executemany(alert_sql, [
        (f"afh{index:04d}", business, f"2026-08-01T00:00:00.{index:06d}Z", "info")
        for index in range(250)
    ])
    database.conn.commit()
    record_total = _count(database, "SELECT COUNT(*) AS n FROM records WHERE business_id=?", (business,))
    first = client.get("/api/records?limit=200", headers=headers)
    assert first.status_code == 200
    body = first.json()
    assert len(body["records"]) == 200
    assert body["records"][0]["id"] == "v0249"
    assert body["next"]
    second = client.get("/api/records?limit=200&after=" + body["next"], headers=headers)
    assert second.status_code == 200
    rest = second.json()
    assert len(rest["records"]) == min(200, record_total - 200)
    alerts = client.get("/api/alerts/security?limit=200", headers=headers)
    assert alerts.status_code == 200
    page = alerts.json()
    assert len(page["alerts"]) == 200
    assert page["alerts"][0]["id"] == "afh0249"
    assert page["next"]
    whole = client.get("/api/alerts/security", headers=headers)
    assert len(whole.json()["alerts"]) == 250
    client.close()


def test_backup_streams_the_activity_array():
    import hashlib
    import io
    import zipfile

    from backup import build_zip

    rows = [
        {
            "ts": "2026-01-01T00:00:00Z", "wallet": "m", "action": "note", "target": "",
            "prev_hash": "a", "entry_hash": "b", "details_iv": "", "details_ct": "", "rev": "", "promise": "",
        },
        {
            "ts": "2026-01-01T00:00:01Z", "wallet": "m", "action": "note", "target": "",
            "prev_hash": "b", "entry_hash": "c", "details_iv": "", "details_ct": "", "rev": "", "promise": "",
        },
    ]

    def rows_of():
        yield from rows

    blob = build_zip({"records": [], "members": [], "activity": rows_of(), "rules": {}}, "test")
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        raw = archive.read("activity.json")
        manifest = json.loads(archive.read("manifest.json"))
    assert raw == json.dumps(rows, separators=(",", ":"), sort_keys=True).encode()
    assert manifest["sha256"]["activity.json"] == hashlib.sha256(raw).hexdigest()
    assert manifest["counts"]["activity"] == 2
    assert manifest["chain_head"] == "c"


def test_paid_facts_and_alert_state_stay_small(tmp_path):
    folder = js_dir(tmp_path)
    script = """
import { billFacts } from "./owed.js";
import { pruneAlertState } from "./alerts.js";
const activity = [];
for (let i = 0; i < 25000; i++) {
  activity.push({ action: i < 2500 ? "bill_paid" : "note", target: i < 2500 ? "b" + i : "x" + i });
}
const bills = [];
for (let i = 0; i < 2500; i++) {
  bills.push({
    id: "b" + i, status: "Paid", rev: 1, due_date: "2026-01-01", paid_date: "2026-01-02", amount_cents: 100,
  });
}
const started = performance.now();
let paid = 0;
for (let pass = 0; pass < 2; pass++) {
  for (const bill of bills) {
    if (billFacts(bill, "2026-12-25", activity).state === "paid") paid += 1;
  }
}
const ms = performance.now() - started;
paid = paid / 2;
const live = [];
for (let month = 1; month <= 12; month++) {
  for (let n = 0; n < 40; n++) live.push("m" + month + "-" + n);
}
const entries = {};
for (let n = 0; n < 400; n++) entries["gone-" + n] = { status: "snoozed", snooze_until: "2026-06-01" };
for (let n = 0; n < 30; n++) entries[live[n]] = { status: "checked", snooze_until: "" };
entries[live[30]] = { status: "open", snooze_until: "" };
const kept = Object.keys(pruneAlertState({ id: "alert-state", entries }, live).entries).length;
process.stdout.write(JSON.stringify({ ms, paid, kept }));
"""
    done = call_js(folder, script, timeout=60)
    assert done.returncode == 0, (done.stderr or "")[-400:]
    body = json.loads(done.stdout)
    assert body["paid"] == 2500
    assert body["ms"] < 300, round(body["ms"], 1)
    assert body["kept"] < 50
    assert body["kept"] == 30
