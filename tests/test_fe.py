"""One write path keeps the stored rev, and the poll cursor is a sequence."""

import json
import subprocess
from pathlib import Path

import pytest

from tests.termseal import attach
from tests.test_api import _agree_and_pin, _fresh, _sign_in

IV = "iviviviviviviviv"
PHONE = "(555) 014-2290"
ZONE = "Pacific/Chatham"
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def client(monkeypatch, tmp_path):
    return _fresh(monkeypatch, tmp_path)


def _headers(client):
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    return headers


def _post(client, headers, kind, rec_id, ciphertext, **extra):
    made = client.post("/api/records", headers=headers, json={
        "kind": kind, "id": rec_id, "iv": IV, "ciphertext": ciphertext, **extra,
    })
    assert made.status_code == 200
    return made.json()


def _put(client, headers, rec_id, ciphertext, rev, **extra):
    saved = client.put(f"/api/records/{rec_id}", headers=headers, json={
        "iv": IV, "ciphertext": ciphertext, "base_rev": rev, **extra,
    })
    assert saved.status_code == 200
    return saved.json()


def _one(client, headers, rec_id):
    listed = client.get("/api/records", headers=headers, params={"id": rec_id})
    assert listed.status_code == 200
    rows = listed.json()["records"]
    assert [row["id"] for row in rows] == [rec_id]
    return listed.json(), rows[0]


def test_profile_phone_and_logo_save_with_the_stored_rev(client):
    headers = _headers(client)
    logo_a = "A" * (120 * 1024)
    logo_b = "B" * (120 * 1024)
    first_logo = _post(client, headers, "file", "logo-pebble-a", logo_a)
    assert first_logo["rev"] == 1
    marker = f"phone={PHONE};zone={ZONE};logo=logo-pebble-a"
    saved = _post(client, headers, "profile", "profile", marker, fields=["phone", "timezone", "logo"])
    _pack, row = _one(client, headers, "profile")
    assert row["ciphertext"] == marker
    assert row["rev"] == saved["rev"]
    rev = saved["rev"]
    for _step in range(2):
        again = _put(client, headers, "profile", marker, rev, fields=["phone", "timezone", "logo"])
        assert again["rev"] == rev + 1
        rev = again["rev"]
    _pack, row = _one(client, headers, "profile")
    assert row["ciphertext"] == marker
    assert row["rev"] == rev
    missing = client.put("/api/records/profile", headers=headers, json={
        "iv": IV, "ciphertext": marker, "fields": ["phone"],
    })
    assert missing.status_code == 422
    assert missing.json()["detail"] == "That request was not valid: base_rev"
    second = _post(client, headers, "file", "logo-pebble-b", logo_b)
    assert second["rev"] == 1
    replaced = f"phone={PHONE};zone={ZONE};logo=logo-pebble-b"
    kept = _put(client, headers, "profile", replaced, rev, fields=["phone", "timezone", "logo"])
    assert kept["rev"] == rev + 1
    _pack, row = _one(client, headers, "profile")
    assert row["ciphertext"] == replaced
    _pack, old_logo = _one(client, headers, "logo-pebble-a")
    _pack, new_logo = _one(client, headers, "logo-pebble-b")
    assert len(old_logo["ciphertext"]) == 120 * 1024
    assert len(new_logo["ciphertext"]) == 120 * 1024
    stale = client.put("/api/records/profile", headers=headers, json={
        "iv": IV, "ciphertext": replaced, "base_rev": saved["rev"], "fields": ["phone"],
    })
    assert stale.status_code == 409
    assert stale.json()["detail"] == "Someone else changed this profile. Here's the latest version."


def test_a_second_invoice_and_w9_keep_the_old_file(client):
    headers = _headers(client)
    _post(client, headers, "file", "file-pebble-a", "pdf-pebble-a-scan")
    duplicate = client.post("/api/records", headers=headers, json={
        "kind": "file", "id": "file-pebble-a", "iv": IV, "ciphertext": "pdf-pebble-again",
    })
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"] == "That record already exists."
    _post(client, headers, "file", "file-pebble-b", "pdf-pebble-b-scan")
    made = client.post("/api/records", headers=headers, json=attach({
        "kind": "bill", "id": "b-pt-7784", "iv": IV, "ciphertext": "file=file-pebble-a;cents=8815",
        "amount_cents": 8815,
        "payee": "Pebble Thread Co",
        "invoice_number": "PT-7784",
        "vendor_site": "https://pay.pebble-thread.example/bill",
    }))
    assert made.status_code == 200
    changed = client.put("/api/records/b-pt-7784", headers=headers, json=attach({
        "iv": IV,
        "ciphertext": "file=file-pebble-b;history=file-pebble-a;cents=9140",
        "base_rev": made.json()["rev"],
        "amount_cents": 9140,
        "payee": "Pebble Thread Co",
        "invoice_number": "PT-7784",
        "vendor_site": "https://pay.pebble-thread.example/bill",
    }))
    assert changed.status_code == 200
    import server
    business_id = client.get("/api/me", headers=headers).json()["business_id"]
    terms = server.app.state.box.db.bill_terms(business_id, "b-pt-7784")
    assert int(terms["amount_cents"]) == 9140
    _pack, bill = _one(client, headers, "b-pt-7784")
    assert "file-pebble-a" in bill["ciphertext"]
    assert "9140" in bill["ciphertext"]
    _one(client, headers, "file-pebble-a")
    _one(client, headers, "file-pebble-b")
    _post(client, headers, "file", "w9-pebble-a", "w9-pebble-old")
    _post(client, headers, "vendor", "v-pebble", "w9=w9-pebble-a")
    _post(client, headers, "file", "w9-pebble-b", "w9-pebble-new")
    vendor = _one(client, headers, "v-pebble")[1]
    updated = _put(
        client, headers, "v-pebble", "w9=w9-pebble-b;history=w9-pebble-a", vendor["rev"],
    )
    assert updated["rev"] == vendor["rev"] + 1
    stored = _one(client, headers, "v-pebble")[1]
    assert "w9-pebble-a" in stored["ciphertext"]
    assert "w9-pebble-b" in stored["ciphertext"]
    _one(client, headers, "w9-pebble-a")
    _one(client, headers, "w9-pebble-b")


def test_same_second_writes_and_a_deleted_event_are_on_the_sequence(client):
    headers = _headers(client)
    opened = client.get("/api/records", headers=headers, params={"after_seq": 0})
    assert opened.status_code == 200
    cursor = opened.json()["seq"]
    assert "tombstones" in opened.json()
    assert "tombstones" not in client.get("/api/records", headers=headers).json()
    bill = _post(client, headers, "bill", "b-pebble-tab", "bill-from-the-other-tab")
    contact = _post(client, headers, "contact", "c-pebble-tab", "contact-saved-with-the-bill")
    import server
    business_id = client.get("/api/me", headers=headers).json()["business_id"]
    stamp = "2026-04-02T15:08:01Z"
    server.app.state.box.db.conn.execute(
        "UPDATE records SET updated_at=? WHERE business_id=? AND id IN (?, ?)",
        (stamp, business_id, "b-pebble-tab", "c-pebble-tab"),
    )
    server.app.state.box.db.conn.commit()
    missed = client.get("/api/records", headers=headers, params={"since": stamp})
    assert missed.status_code == 200
    missed_ids = {row["id"] for row in missed.json()["records"]}
    assert "b-pebble-tab" not in missed_ids
    assert "c-pebble-tab" not in missed_ids
    seen = client.get("/api/records", headers=headers, params={"after_seq": cursor})
    assert seen.status_code == 200
    rows = {row["id"]: row for row in seen.json()["records"]}
    assert "b-pebble-tab" in rows
    assert "c-pebble-tab" in rows
    assert rows["b-pebble-tab"]["seq"] > cursor
    assert rows["c-pebble-tab"]["seq"] > cursor
    assert rows["b-pebble-tab"]["seq"] != rows["c-pebble-tab"]["seq"]
    assert seen.json()["seq"] >= max(rows["b-pebble-tab"]["seq"], rows["c-pebble-tab"]["seq"])
    assert bill["updated_at"]
    assert contact["updated_at"]
    event = _post(client, headers, "event", "ev-pebble-1", "thread-calendar-row")
    before_delete = client.get("/api/records", headers=headers).json()["seq"]
    removed = client.delete("/api/records/ev-pebble-1", headers=headers)
    assert removed.status_code == 200
    poll = client.get("/api/records", headers=headers, params={"after_seq": before_delete})
    assert poll.status_code == 200
    assert "ev-pebble-1" not in {row["id"] for row in poll.json()["records"]}
    stones = poll.json()["tombstones"]
    assert any(item["id"] == "ev-pebble-1" and item["kind"] == "event" for item in stones)
    assert event["rev"] == 1
    server.app.state.box.db.conn.execute(
        "UPDATE record_tombstones SET deleted_at=? WHERE business_id=? AND id=?",
        ("2020-01-01T00:00:00Z", business_id, "ev-pebble-1"),
    )
    server.app.state.box.db.conn.commit()
    later = client.get("/api/records", headers=headers, params={"after_seq": 0})
    assert all(item["id"] != "ev-pebble-1" for item in later.json()["tombstones"])


def test_write_helper_uses_the_stored_rev_and_keeps_file_history():
    script = r"""
import { cursorFromPoll, freshUploadId, planWrite, storedRev, withFileHistory } from "./static/js/recordwrite.js";
const planned = planWrite({ id: "profile", phone: "(555) 014-2290" }, { id: "profile", rev: 4 }, null);
const created = planWrite({ id: "b-pt-7784" }, null, null);
const fromServer = planWrite({ id: "v-pebble" }, null, { id: "v-pebble", rev: "2" });
const blank = storedRev("");
const zero = storedRev(0);
const flag = storedRev(false);
const word = storedRev("4");
const cursor = cursorFromPoll(3);
const badCursor = cursorFromPoll(-1);
const first = freshUploadId("file");
const second = freshUploadId("w9");
const kept = withFileHistory({ w9_file_id: "w9-pebble-a", history: ["w9-pebble-older"] }, "w9_file_id", second);
const app = await import("node:fs/promises").then((fs) => fs.readFile("./static/js/app.js", "utf8"));
const saveBill = app.split("async function saveBill(el) {")[1].split("\nasync function ")[0];
const saveVendor = app.split("async function saveVendor(el) {")[1].split("\nasync function ")[0];
const saveProfile = app.split("async function saveProfile(el) {")[1].split("async function removeLogo")[0];
const noteSync = app.split("function noteSync(stamp) {")[1].split("\nfunction ")[0];
const saveNew = app.split("async function saveNew(")[1].split("\nasync function ")[0];
const remember = app.split("function rememberSaved(")[1].split("\nfunction ")[0];
if (planned.method !== "PUT" || planned.rev !== 4) throw new Error("stored rev");
if (created.method !== "POST" || created.rev !== null) throw new Error("new id");
if (fromServer.method !== "PUT" || fromServer.rev !== 2) throw new Error("server rev");
if (blank !== null || zero !== null || flag !== null || word !== 4) throw new Error("rev parse");
if (cursor !== 3 || badCursor !== null) throw new Error("cursor");
if (first === second || first.includes("f-") || !/^[A-Za-z0-9_-]{1,80}$/.test(first)) throw new Error("file id");
if (!kept.history.includes("w9-pebble-a") || kept.w9_file_id !== second) throw new Error("history");
if (saveBill.includes("f-${") || saveVendor.includes("w9-${")) throw new Error("reused file id");
if (!saveProfile.includes("writeRecord(\"profile\"") || saveProfile.includes("logo-${Date.now()}")) throw new Error("profile");
if (saveProfile.indexOf("fillEmptyProfile") > saveProfile.indexOf("Legal name is required.")) throw new Error("order");
if (noteSync.includes("recordSeq") || saveNew.includes("recordSeq") || remember.includes("recordSeq")) throw new Error("cursor moved");
if (!app.includes("from \"./recordwrite.js?v=")) throw new Error("cache");
if (!app.includes("after_seq=")) throw new Error("poll");
console.log(JSON.stringify({ ok: true }));
"""
    result = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["ok"] is True
