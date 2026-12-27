"""Backup records are read one at a time. These inputs are not in the other tests."""

import hashlib
import io
import json
import struct
import zipfile
import zlib

import pytest
from eth_account import Account

import backup
import server
from db import DB
from tests.test_api import _agree_and_pin, _fresh, _sign_in

PIN = "610437"
MARKER = "larch-note-41"
UNCOMPRESSED = 96 * 1024 * 1024
FAT = 18 * 1024 * 1024
MANY = 1500


def _rss() -> int:
    with open("/proc/self/status", encoding="ascii") as handle:
        for line in handle:
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) * 1024
    return 0


def _headers(parts: list) -> bytes:
    files = []
    central = b""
    offset = 0
    for part in parts:
        name = part["name"].encode("ascii")
        data = part["data"]
        local = struct.pack(
            "<IHHHHHIIIHH",
            0x04034B50, 20, 0, part["method"], 0, 0,
            part["crc"], len(data), part["uncomp"], len(name), 0,
        ) + name + data
        central += struct.pack(
            "<IHHHHHHIIIHHHHHII",
            0x02014B50, 20, 20, 0, part["method"], 0, 0,
            part["crc"], len(data), part["uncomp"],
            len(name), 0, 0, 0, 0, 0, offset,
        ) + name
        files.append(local)
        offset += len(local)
    blob = b"".join(files)
    end = struct.pack("<IHHHHIIH", 0x06054B50, 0, 0, len(parts), len(parts), len(central), len(blob), 0)
    return blob + central + end


def _plain(name: str, raw: bytes) -> dict:
    return {
        "name": name,
        "data": raw,
        "method": 0,
        "crc": zlib.crc32(raw) & 0xFFFFFFFF,
        "uncomp": len(raw),
    }


def _expanding_zip() -> bytes:
    """A small zip whose records.json is 96 MB of the same five bytes."""
    piece = b"null,"
    repeats = (UNCOMPRESSED + len(piece) - 1) // len(piece)
    comp = zlib.compressobj(level=9, wbits=-15)
    packed = bytearray()
    crc = 0
    left = repeats
    step = 4096
    while left:
        n = min(step, left)
        block = piece * n
        crc = zlib.crc32(block, crc) & 0xFFFFFFFF
        packed.extend(comp.compress(block))
        left -= n
    packed.extend(comp.flush())
    records = {
        "name": "records.json",
        "data": bytes(packed),
        "method": 8,
        "crc": crc,
        "uncomp": repeats * len(piece),
    }
    others = [
        _plain("manifest.json", b"{}"),
        _plain("members.json", b"[]"),
        _plain("activity.json", b"[]"),
        _plain("rules.json", b"{}"),
    ]
    return _headers([records, *others])


def _stored_zip(parts: dict, build: str) -> bytes:
    manifest = {
        "build": build,
        "exported_at": "2026-12-24T04:10:00Z",
        "counts": {"records": 0, "members": 0, "activity": 0, "auto_rules": 0, "schedules": 0},
        "sha256": {name: hashlib.sha256(body).hexdigest() for name, body in parts.items()},
        "chain_head": "",
        "mode": "demo",
    }
    blob = io.BytesIO()
    with zipfile.ZipFile(blob, "w", compression=zipfile.ZIP_STORED) as archive:
        archive.writestr("manifest.json", json.dumps(manifest, separators=(",", ":"), sort_keys=True).encode())
        for name, body in parts.items():
            archive.writestr(name, body)
    return blob.getvalue()


def _fat_record() -> bytes:
    prefix = b'[{"id":"b-larch-18","kind":"note","iv":"iviviviviviviviv","ciphertext":"'
    suffix = b'"}]'
    fill = FAT - len(prefix) - len(suffix)
    return prefix + (b"A" * fill) + suffix


def _desk(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="demo", owner="")
    _owner, headers = _sign_in(client, Account.create())
    _agree_and_pin(client, headers, PIN)
    return client, headers


def test_a_small_zip_that_expands_is_refused_under_the_memory_cap(monkeypatch, tmp_path):
    raw = _expanding_zip()
    assert len(raw) <= 160 * 1024
    info = zipfile.ZipFile(io.BytesIO(raw)).getinfo("records.json")
    assert info.file_size >= UNCOMPRESSED
    assert info.compress_size > 0
    assert info.file_size > 64 * info.compress_size
    client, headers = _desk(monkeypatch, tmp_path)
    before = _rss()
    with pytest.raises(backup.BackupError) as caught:
        backup.read_zip(raw, stored=2048)
    preview = client.post(
        "/api/backup/preview",
        headers={**headers, "content-type": "application/zip"},
        content=raw,
    )
    after = _rss()
    assert "too large" in caught.value.message
    assert preview.status_code == 400
    assert "too large" in preview.text
    assert after - before < 300 * 1024 * 1024


def test_one_oversized_record_is_refused_while_it_is_read():
    body = _fat_record()
    assert len(body) == FAT
    assert FAT > backup.PER_RECORD
    raw = _stored_zip({
        "records.json": body,
        "members.json": b"[]",
        "activity.json": b"[]",
        "rules.json": b"{}",
    }, "larch-18")
    assert len(raw) < 20 * 1024 * 1024
    info = zipfile.ZipFile(io.BytesIO(raw)).getinfo("records.json")
    assert backup.PER_RECORD < info.file_size < backup.DEFAULT_CAP
    before = _rss()
    with pytest.raises(backup.BackupError) as caught:
        backup.read_zip(raw)
    after = _rss()
    assert "too large" in caught.value.message
    assert after - before < 300 * 1024 * 1024


def test_many_generated_records_restore(monkeypatch, tmp_path):
    client, headers = _desk(monkeypatch, tmp_path)
    me = client.get("/api/me", headers=headers).json()
    records = []
    for number in range(1, MANY + 1):
        records.append({
            "id": f"b-spruce-{number:04d}",
            "kind": "note",
            "iv": "iviviviviviviviv",
            "ciphertext": f"spruce-{number:04d}",
            "created_at": "2026-12-24T04:10:00Z",
            "updated_at": "2026-12-24T04:10:00Z",
        })
    raw = backup.build_zip(
        {"records": records, "members": [], "activity": [], "rules": {}},
        "spruce-1500",
        mode="demo",
    )
    restored = client.post(
        "/api/backup/restore",
        headers=headers,
        files={"file": ("company.betty-backup", raw, "application/zip")},
        data={"payment_pin": PIN},
    )
    assert restored.status_code == 200, restored.text
    assert restored.json()["records"] == MANY
    live = client.get("/api/records?kind=note", headers=headers).json()["records"]
    found = {row["ciphertext"] for row in live}
    assert "spruce-0001" in found
    assert f"spruce-{MANY:04d}" in found
    assert len(found) == MANY
    shown = client.get("/api/activity", headers=headers).json()
    assert any(str(row["target"]).startswith("restored from backup ") for row in shown["entries"])
    assert shown["entries"]
    assert me["business_id"]


def test_a_cut_off_records_file_changes_nothing(monkeypatch, tmp_path):
    client, headers = _desk(monkeypatch, tmp_path)
    made = client.post("/api/records", headers=headers, json={
        "kind": "note", "iv": "iviviviviviviviv", "ciphertext": MARKER,
    })
    assert made.status_code == 200, made.text
    whole = []
    for number in range(1, 9):
        whole.append({
            "id": f"b-larch-{number}",
            "kind": "note",
            "iv": "iviviviviviviviv",
            "ciphertext": f"cut-{number}",
        })
    full = json.dumps(whole, separators=(",", ":"), sort_keys=True).encode()
    cut = full[: int(len(full) * 0.41)]
    assert not cut.endswith(b"]")
    raw = _stored_zip({
        "records.json": cut,
        "members.json": b"[]",
        "activity.json": b"[]",
        "rules.json": b"{}",
    }, "larch-cut")
    before = client.get("/api/records?kind=note", headers=headers).json()["records"]
    refused = client.post(
        "/api/backup/restore",
        headers=headers,
        files={"file": ("company.betty-backup", raw, "application/zip")},
        data={"payment_pin": PIN},
    )
    after = client.get("/api/records?kind=note", headers=headers).json()["records"]
    actions = [row["action"] for row in client.get("/api/activity", headers=headers).json()["entries"]]
    assert refused.status_code == 400
    assert "not readable" in refused.text
    assert [row["ciphertext"] for row in after] == [row["ciphertext"] for row in before]
    assert MARKER in [row["ciphertext"] for row in after]
    assert "backup_restored" not in actions


def test_a_failed_restore_rolls_the_write_back(tmp_path):
    database = DB(tmp_path / "stream.sqlite")
    business = database.create_business("self-hosted", 10000, "{}", {})
    database.put_record(business, "note-rowan-41", "note", "iviviviviviviviv", "rowan-kept-41")
    database.conn.execute(
        """CREATE TRIGGER abort_second_record BEFORE INSERT ON records
           WHEN (SELECT COUNT(*) FROM records) >= 1
           BEGIN
             SELECT RAISE(ABORT, 'stop');
           END"""
    )
    database.conn.commit()
    payload = {
        "manifest": {"export_id": "larch41export", "mode": "self-hosted"},
        "records": [
            {"id": "b-larch-41a", "kind": "note", "iv": "iviviviviviviviv", "ciphertext": "one"},
            {"id": "b-larch-41b", "kind": "note", "iv": "iviviviviviviviv", "ciphertext": "two"},
        ],
        "members": [],
        "activity": [],
        "rules": {},
    }
    with pytest.raises(Exception, match="stop"):
        database.restore_company(business, "0x" + "44" * 20, payload, kinds=frozenset({"note"}))
    kept = database.record(business, "note-rowan-41")
    assert kept["ciphertext"] == "rowan-kept-41"
    assert database.record(business, "b-larch-41a") is None
    assert database.count_kind(business, "note") == 1
