"""300 papers and 1 GB, streamed. Skipped unless AB_F1_VOLUME=1."""

import os
import resource
from pathlib import Path

import pytest

import backup
import paperstore
from db import DB

pytestmark = pytest.mark.skipif(os.environ.get("AB_F1_VOLUME") != "1", reason="set AB_F1_VOLUME=1")

PIECE = 32 * 1024
COUNT = 300
EACH = 110


def _hwm() -> int:
    raw = Path("/proc/self/status").read_text(encoding="utf-8")
    for line in raw.splitlines():
        if line.startswith("VmHWM:"):
            return int(line.split()[1])
    return 0


def test_a_gigabyte_of_papers_streams(tmp_path, monkeypatch):
    monkeypatch.setattr(paperstore, "volume_bytes", lambda _path: (8 * 1024**3, 6 * 1024**3))
    blob = b"\x00" * PIECE
    iv = b"iviviviv"
    folder = tmp_path / "data"
    folder.mkdir()
    db = DB(folder / "cabinet.db")
    db.conn.execute("PRAGMA cache_size=-2000")
    before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    base = _hwm()
    with db.lock:
        for i in range(COUNT):
            paper_id = f"paper{i:04d}xx"
            db.conn.execute(
                """INSERT INTO papers(
                     business_id, id, drawer_id, status, size, kind, w9, vendor_id, adopted_id, created_at, updated_at
                   ) VALUES('co', ?, '', 'ready', ?, 'file', 0, '', '', '2026-12-26T00:00:00Z', '2026-12-26T00:00:00Z')""",
                (paper_id, PIECE * EACH),
            )
            db.conn.execute(
                "INSERT INTO paper_wraps(business_id, paper_id, holder, iv, wrapped) VALUES('co', ?, 'owner', ?, ?)",
                (paper_id, iv, b"wrapped-key-bytes"),
            )
            db.conn.executemany(
                """INSERT INTO paper_pieces(business_id, paper_id, part, n, iv, ciphertext)
                   VALUES('co', ?, 'content', ?, ?, ?)""",
                [(paper_id, n, iv, blob) for n in range(EACH)],
            )
        db.conn.commit()
    snap = {
        "records": [],
        "members": [],
        "activity": [],
        "rules": {},
        "papers": paperstore.backup_meta(db, "co"),
        "paper_piece": lambda paper_id, part, n: paperstore.piece_bytes(db, "co", paper_id, part, n),
    }
    zip_path = folder / "cabinet.betty-backup"
    backup.write_zip(snap, zip_path, "20261225-5")
    other = DB(folder / "restored.db")
    other.conn.execute("PRAGMA cache_size=-2000")
    restored = paperstore.restore_stream(other, "co", zip_path)
    assert restored["papers"] == COUNT
    assert restored["pieces"] == COUNT * EACH
    one = other.conn.execute(
        "SELECT length(ciphertext) AS n FROM paper_pieces WHERE paper_id=? AND n=0",
        ("paper0000xx",),
    ).fetchone()
    assert int(one["n"]) == PIECE
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    hwm = _hwm()
    note = folder / "peak.txt"
    note.write_text(f"rss_kb {peak}\nrss_before_kb {before}\nhwm_kb {hwm}\nhwm_before_kb {base}\n", encoding="utf-8")
    assert peak - before < 512 * 1024
