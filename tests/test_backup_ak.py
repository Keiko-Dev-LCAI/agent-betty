"""A backup cannot expand into a crash, and a restored log cannot approve a payment."""

import hashlib
import hmac
import io
import json
import struct
import time
import tracemalloc
import zipfile
import zlib

import pytest

import backup
import payrun
import server
from chainlog import GENESIS, entry_hash
from limits import MAX_NODES
from tests.test_api import _agree_and_pin, _fresh, _sign_in

KINDS = server.KINDS


def _chain(rows):
    prev = GENESIS
    out = []
    for row in rows:
        digest = entry_hash(
            prev, row["ts"], row["wallet"], row["action"], row["target"],
            row.get("details_ct") or "", str(row.get("rev") or ""),
        )
        out.append({
            **row,
            "prev_hash": prev,
            "entry_hash": digest,
            "details_iv": row.get("details_iv") or "",
            "details_ct": row.get("details_ct") or "",
            "promise": row.get("promise") or "",
        })
        prev = digest
    return out


def _local(name: str, comp: bytes, claimed: int, crc: int) -> bytes:
    name_b = name.encode("ascii")
    header = struct.pack(
        "<IHHHHHIIIHH",
        0x04034B50, 20, 0, 8, 0, 0, crc, len(comp), claimed, len(name_b), 0,
    )
    return header + name_b + comp


def _bomb() -> bytes:
    """One compressed part claims two billion uncompressed bytes and stays near 1 MB."""
    files = []
    offset = 0
    central = b""
    for name, body in (
        ("manifest.json", b"{}"),
        ("members.json", b"[]"),
        ("activity.json", b"[]"),
        ("rules.json", b"{}"),
        ("records.json", b"[]"),
    ):
        comp = zlib.compress(body)[2:-4]
        claimed = len(body)
        if name == "records.json":
            claimed = 2_000_000_000
            comp = comp + (b"\x00" * (1024 * 1024))
        crc = zlib.crc32(body) & 0xFFFFFFFF
        local = _local(name, comp, claimed, crc)
        name_b = name.encode("ascii")
        central += struct.pack(
            "<IHHHHHHIIIHHHHHII",
            0x02014B50, 20, 20, 0, 8, 0, 0, crc, len(comp), claimed,
            len(name_b), 0, 0, 0, 0, 0, offset,
        ) + name_b
        files.append(local)
        offset += len(local)
    blob = b"".join(files)
    end = struct.pack("<IHHHHIIH", 0x06054B50, 0, 0, 5, 5, len(central), len(blob), 0)
    return blob + central + end


def test_zip_bomb_is_refused_before_it_expands():
    raw = _bomb()
    assert 1_000_000 <= len(raw) < 1_200_000
    import zipfile
    import io
    info = zipfile.ZipFile(io.BytesIO(raw)).getinfo("records.json")
    assert info.file_size == 2_000_000_000
    tracemalloc.start()
    started = time.perf_counter()
    with pytest.raises(backup.BackupError) as caught:
        backup.read_zip(raw, limit=64 * 1024 * 1024)
    elapsed = time.perf_counter() - started
    _current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert "too large" in caught.value.message
    assert elapsed < 1
    assert peak < 8 * 1024 * 1024


def test_small_limit_refuses_a_real_part():
    fat = "A" * (2 * 1024 * 1024)
    raw = backup.build_zip({
        "records": [{
            "id": "b-fat", "kind": "bill", "iv": "iviviviviviviviv", "ciphertext": fat,
        }],
        "members": [], "activity": [], "rules": {},
    }, "test")
    with pytest.raises(backup.BackupError) as caught:
        backup.read_zip(raw, limit=64 * 1024, kinds=KINDS)
    assert "too large" in caught.value.message


def test_forged_log_cannot_pay_and_a_rule_comes_back_off(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers, "482913")
    me = client.get("/api/me", headers=headers).json()
    first, second = "0x" + "ab" * 20, "0x" + "cd" * 20
    activity = _chain([
        {"ts": "2026-12-19T00:00:00Z", "wallet": first, "action": "bill_approve", "target": "b-forged"},
        {"ts": "2026-12-19T00:01:00Z", "wallet": second, "action": "bill_approve", "target": "b-forged"},
    ])
    snapshot = {
        "records": [{
            "id": "b-forged", "kind": "bill", "iv": "iviviviviviviviv", "ciphertext": "Y2lwaGVydGV4dA==",
            "created_at": "2026-12-19T00:00:00Z", "updated_at": "2026-12-19T00:00:00Z",
        }],
        "members": [],
        "activity": activity,
        "rules": {"auto_rules": [{
            "id": "ruleforged0001", "vendor_id": "v-forged", "max_cents": 500000,
            "lead_days": 0, "fingerprint": "abc", "set_by": first,
            "set_at": "2026-12-19T00:00:00Z", "active": 1, "applied": 3,
        }], "schedules": []},
    }
    raw = backup.build_zip(snapshot, "forged")
    preview = client.post(
        "/api/backup/preview",
        headers={**headers, "content-type": "application/zip"},
        content=raw,
    )
    assert preview.status_code == 200, preview.text
    assert "log copied from the file" in preview.json()["summary"]
    assert "log signed by this server" not in preview.json()["summary"]
    restored = client.post(
        "/api/backup/restore",
        headers=headers,
        files={"file": ("company.betty-backup", raw, "application/zip")},
        data={"payment_pin": "482913"},
    )
    assert restored.status_code == 200, restored.text
    db = server.app.state.box.db
    live = [row["action"] for row in db.activity(me["business_id"])]
    assert "bill_approve" not in live
    imported = list(db.imported_activity(me["business_id"]))
    assert [row["action"] for row in imported] == ["bill_approve", "bill_approve"]
    rules = list(db.auto_rules(me["business_id"]))
    assert len(rules) == 1
    assert int(rules[0]["active"]) == 0
    assert db.auto_rule(me["business_id"], "v-forged") is None
    try:
        payrun._approved(db, {
            "business_id": me["business_id"],
            "bill_id": "b-forged",
            "two_approval_cents": 1,
            "amount_cents": 1200,
        })
    except payrun.PayError as exc:
        assert exc.message == "This bill is not approved."
    else:
        raise AssertionError("a forged approval was allowed to pay")
    shown = client.get("/api/activity", headers=headers).json()
    assert all(row["action"] != "bill_approve" for row in shown["entries"])
    assert len(shown["imported"]) == 2


def test_bad_record_kind_and_id_are_refused(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers, "482913")
    kind = backup.build_zip({
        "records": [{
            "id": "b-bad", "kind": "nope", "iv": "iviviviviviviviv", "ciphertext": "Y2lwaGVydGV4dA==",
        }],
        "members": [], "activity": [], "rules": {},
    }, "test")
    preview = client.post(
        "/api/backup/preview", headers={**headers, "content-type": "application/zip"}, content=kind,
    )
    assert preview.status_code == 400
    assert "record type" in preview.text
    bad_id = backup.build_zip({
        "records": [{
            "id": "../b-bad", "kind": "bill", "iv": "iviviviviviviviv", "ciphertext": "Y2lwaGVydGV4dA==",
        }],
        "members": [], "activity": [], "rules": {},
    }, "test")
    refused = client.post(
        "/api/backup/preview", headers={**headers, "content-type": "application/zip"}, content=bad_id,
    )
    assert refused.status_code == 400
    assert "record id" in refused.text


def test_anchor_head_is_the_only_other_way_to_call_a_log_checked():
    activity = _chain([{
        "ts": "2026-12-19T00:00:00Z", "wallet": "0x" + "11" * 20,
        "action": "bill_add", "target": "b-one",
    }])
    snapshot = {"records": [], "members": [], "activity": activity, "rules": {}}
    raw = backup.build_zip(snapshot, "test")
    copied = backup.read_zip(raw, secret="server-secret", kinds=KINDS)  # noqa: S106  this stand-in is not a credential
    assert "log copied from the file" in copied["summary"]
    head = activity[-1]["entry_hash"]
    anchored = backup.read_zip(raw, secret="server-secret", kinds=KINDS, anchor_heads={head})  # noqa: S106  this stand-in is not a credential
    assert "log anchored on Lightchain" in anchored["summary"]
    signed = backup.build_zip(snapshot, "test", secret="server-secret", company_id="co-same")  # noqa: S106  this stand-in is not a credential
    checked = backup.read_zip(signed, secret="server-secret", kinds=KINDS, company_id="co-same")  # noqa: S106  this stand-in is not a credential
    assert "log signed by this server" in checked["summary"]


def _parts_zip(parts: dict, build: str) -> bytes:
    manifest = {
        "build": build,
        "exported_at": "2026-12-21T16:40:00Z",
        "counts": {"records": 0, "members": 0, "activity": 0, "auto_rules": 0, "schedules": 0},
        "sha256": {name: hashlib.sha256(body).hexdigest() for name, body in parts.items()},
        "chain_head": "",
    }
    blob = io.BytesIO()
    with zipfile.ZipFile(blob, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("manifest.json", json.dumps(manifest, separators=(",", ":"), sort_keys=True).encode())
        for name, body in parts.items():
            archive.writestr(name, body)
    return blob.getvalue()


def test_dense_json_under_the_byte_cap_is_refused_before_parse():
    """Repeated containers stay under the byte cap and are refused before they become objects."""
    body = b"[" + b"{}" + (b",{}" * MAX_NODES) + b"]"
    assert len(body) < 2 * 1024 * 1024
    assert body.count(b"{") > MAX_NODES
    raw = _parts_zip({
        "records.json": body,
        "members.json": b"[]",
        "activity.json": b"[]",
        "rules.json": b"{}",
    }, "harbor-6621")
    assert len(raw) < 64 * 1024
    tracemalloc.start()
    started = time.perf_counter()
    with pytest.raises(backup.BackupError) as caught:
        backup.read_zip(raw, limit=64 * 1024 * 1024, kinds=KINDS)
    elapsed = time.perf_counter() - started
    _current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert "too large" in caught.value.message
    assert elapsed < 1
    assert peak < 8 * 1024 * 1024


def test_another_companys_signature_is_copied_not_signed():
    activity = _chain([{
        "ts": "2026-12-21T16:40:00Z", "wallet": "0x" + "19" * 20,
        "action": "bill_add", "target": "b-harbor-6621",
    }])
    snapshot = {"records": [], "members": [], "activity": activity, "rules": {}}
    secret = "harbor-secret"  # noqa: S105  this stand-in is not a credential
    own = backup.build_zip(snapshot, "harbor-6621", secret=secret, company_id="co-harbor-6621")
    same = backup.read_zip(own, secret=secret, kinds=KINDS, company_id="co-harbor-6621")
    assert "log signed by this server" in same["summary"]
    other = backup.read_zip(own, secret=secret, kinds=KINDS, company_id="co-harbor-7730")
    assert "from another company" in other["summary"]
    assert "log signed by this server" not in other["summary"]
    # A mac of the head alone, the old shape, is not a signature for this company.
    src = zipfile.ZipFile(io.BytesIO(own))
    manifest = json.loads(src.read("manifest.json"))
    head = activity[-1]["entry_hash"]
    manifest["chain_sig"] = hmac.new(secret.encode(), head.encode(), hashlib.sha256).hexdigest()
    blob = io.BytesIO()
    with zipfile.ZipFile(blob, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in src.namelist():
            body = json.dumps(manifest, separators=(",", ":"), sort_keys=True).encode() if name == "manifest.json" else src.read(name)
            archive.writestr(name, body)
    old = backup.read_zip(blob.getvalue(), secret=secret, kinds=KINDS, company_id="co-harbor-6621")
    assert "log copied from the file" in old["summary"]
    assert "log signed by this server" not in old["summary"]


def test_restore_keeps_the_live_log_and_a_bad_row_is_400(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers, "519374")
    me = client.get("/api/me", headers=headers).json()
    db = server.app.state.box.db
    db.append_activity(me["business_id"], me["wallet"], "record_opened", "harbor-6621", "", "")
    assert "record_opened" in [row["action"] for row in db.activity(me["business_id"])]
    activity = _chain([{
        "ts": "2026-12-21T16:41:00Z", "wallet": "0x" + "28" * 20,
        "action": "bill_add", "target": "b-harbor-7730",
    }])
    raw = backup.build_zip({
        "records": [{
            "id": "b-harbor-7730", "kind": "bill", "iv": "iviviviviviviviv", "ciphertext": "Y2lwaGVydGV4dA==",
            "created_at": "2026-12-21T16:41:00Z", "updated_at": "2026-12-21T16:41:00Z",
        }],
        "members": [],
        "activity": activity,
        "rules": {},
    }, "harbor-7730", secret="not-this-company", company_id="co-other-7730")  # noqa: S106  this stand-in is not a credential
    preview = client.post(
        "/api/backup/preview",
        headers={**headers, "content-type": "application/zip"},
        content=raw,
    )
    assert preview.status_code == 200, preview.text
    assert "log copied from the file" in preview.json()["summary"]
    restored = client.post(
        "/api/backup/restore",
        headers=headers,
        files={"file": ("company.betty-backup", raw, "application/zip")},
        data={"payment_pin": "519374"},
    )
    assert restored.status_code == 200, restored.text
    live = [row["action"] for row in db.activity(me["business_id"])]
    assert "record_opened" in live
    assert "backup_restored" in live
    assert "bill_add" not in live
    imported = [row["action"] for row in db.imported_activity(me["business_id"])]
    assert imported == ["bill_add"]
    bad = backup.build_zip({
        "records": [], "members": [], "activity": [1], "rules": {},
    }, "harbor-8804")
    refused = client.post(
        "/api/backup/preview",
        headers={**headers, "content-type": "application/zip"},
        content=bad,
    )
    assert refused.status_code == 400
    assert "not readable" in refused.text
