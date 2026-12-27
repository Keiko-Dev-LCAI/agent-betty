"""Backup restore stays within the company's own bytes, names another company, and keeps the log."""

import io
import struct
import zipfile
import zlib

import pytest
from eth_account import Account

import backup
import server
from chainlog import verify_chain
from tests.test_api import _agree_and_pin, _fresh, _sign_in

PIN = "174263"
MARKER = "bWVsb24tZGVza3M="
UNCOMPRESSED = 40 * 1024 * 1024


def _rss() -> int:
    with open("/proc/self/status", encoding="ascii") as handle:
        for line in handle:
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) * 1024
    return 0


def _part(name: str, raw: bytes, method: int = 0) -> dict:
    return {
        "name": name,
        "data": raw,
        "method": method,
        "crc": zlib.crc32(raw) & 0xFFFFFFFF,
        "uncomp": len(raw),
    }


def _store_zip(parts: dict) -> bytes:
    blob = io.BytesIO()
    with zipfile.ZipFile(blob, "w", compression=zipfile.ZIP_STORED) as archive:
        for name, body in parts.items():
            archive.writestr(name, body)
    return blob.getvalue()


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


def _expanding_zip() -> bytes:
    """A small zip whose records.json is at least 40 MB of the same three bytes."""
    piece = b"[],"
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
        _part("manifest.json", b"{}"),
        _part("members.json", b"[]"),
        _part("activity.json", b"[]"),
        _part("rules.json", b"{}"),
    ]
    return _headers([records, *others])


def test_expanded_records_are_refused_before_rss_grows(monkeypatch, tmp_path):
    raw = _expanding_zip()
    # Zip headers add a few hundred bytes on top of the deflate stream, so the
    # file sits just over 40 KB. The records part is still 40 MB of the same bytes.
    assert len(raw) <= 42 * 1024
    info = zipfile.ZipFile(io.BytesIO(raw)).getinfo("records.json")
    assert info.file_size >= UNCOMPRESSED
    assert info.compress_size > 0
    assert info.file_size > 64 * info.compress_size
    client = _fresh(monkeypatch, tmp_path, mode="demo", owner="")
    _owner, headers = _sign_in(client, Account.create())
    _agree_and_pin(client, headers, PIN)
    before = _rss()
    with pytest.raises(backup.BackupError) as caught:
        backup.read_zip(raw, stored=1024)
    preview = client.post(
        "/api/backup/preview",
        headers={**headers, "content-type": "application/zip"},
        content=raw,
    )
    after = _rss()
    assert "too large" in caught.value.message
    assert preview.status_code == 400
    assert "too large" in preview.text
    assert after - before < 50 * 1024 * 1024


def test_three_hundred_thousand_records_stop_before_objects(monkeypatch):
    body = b"[" + b"{}" + (b",{}" * 299_999) + b"]"
    assert body.count(b"{") == 300_000
    raw = _store_zip({
        "manifest.json": b"{}",
        "records.json": body,
        "members.json": b"[]",
        "activity.json": b"[]",
        "rules.json": b"{}",
    })
    calls = {"n": 0}
    real = backup.loads

    def wrapped(payload):
        calls["n"] += 1
        return real(payload)

    monkeypatch.setattr(backup, "loads", wrapped)
    with pytest.raises(backup.BackupError) as caught:
        backup.read_zip(raw, stored=8 * 1024 * 1024)
    assert "too large" in caught.value.message
    assert calls["n"] == 0


def test_other_company_needs_the_pin_and_the_log_stays(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="demo", owner="")
    _desk, headers_c = _sign_in(client, Account.create())
    _agree_and_pin(client, headers_c, PIN)
    _other, headers_d = _sign_in(client, Account.create())
    _agree_and_pin(client, headers_d, PIN)
    me_c = client.get("/api/me", headers=headers_c).json()
    me_d = client.get("/api/me", headers=headers_d).json()
    rule_id = server.app.state.box.db.save_auto_rule(
        me_d["business_id"], "v-melon-desk", 640, 2, "melon-mark", me_d["wallet"],
    )
    downloaded = client.post("/api/backup", headers=headers_d, json={"payment_pin": PIN})
    assert downloaded.status_code == 200, downloaded.text
    raw = downloaded.content
    made = client.post("/api/records", headers=headers_c, json={
        "kind": "note", "iv": "iviviviviviviviv", "ciphertext": MARKER,
    })
    assert made.status_code == 200, made.text
    database = server.app.state.box.db
    for number in range(1, 21):
        database.append_activity(me_c["business_id"], me_c["wallet"], "kept_row", f"kept-{number:02d}", "", "")
    preview = client.post(
        "/api/backup/preview",
        headers={**headers_c, "content-type": "application/zip"},
        content=raw,
    )
    assert preview.status_code == 200, preview.text
    assert "from another company" in preview.json()["summary"]
    assert "log signed by this server" not in preview.json()["summary"]
    assert preview.json()["other_company"] is True
    refused = client.post(
        "/api/backup/restore",
        headers=headers_c,
        files={"file": ("company.betty-backup", raw, "application/zip")},
    )
    assert refused.status_code == 400
    restored = client.post(
        "/api/backup/restore",
        headers=headers_c,
        files={"file": ("company.betty-backup", raw, "application/zip")},
        data={"payment_pin": PIN},
    )
    assert restored.status_code == 200, restored.text
    shown = client.get("/api/activity", headers=headers_c).json()
    kept = [row["target"] for row in shown["entries"] if str(row["target"]).startswith("kept-")]
    assert kept == [f"kept-{number:02d}" for number in range(1, 21)]
    assert any(str(row["target"]).startswith("restored from backup ") for row in shown["entries"])
    assert verify_chain(shown["entries"])
    rules = list(database.auto_rules(me_c["business_id"]))
    assert len(rules) == 1
    assert rules[0]["id"] != rule_id
    assert rules[0]["vendor_id"] == "v-melon-desk"
    still = database.conn.execute("SELECT id FROM auto_rules WHERE id=?", (rule_id,)).fetchone()
    assert still["id"] == rule_id
    archive = client.get("/api/records", headers=headers_c).json()["archive"]
    assert any(row["ciphertext"] == MARKER for row in archive)
    live = client.get("/api/records?kind=note", headers=headers_c).json()["records"]
    assert all(row["ciphertext"] != MARKER for row in live)
