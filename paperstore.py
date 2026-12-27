"""Locked papers, stored in small pieces. The server never reads them.

A paper is a card, a text, and a content. Each piece is ciphertext the
browser made. Sign-in does not send the text or the content. A paper that
is still uploading is not listed.
"""

from __future__ import annotations

import base64
import os
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import HTTPException, Request

import demopolicy

PIECE_MAX = 32 * 1024
PAPER_MAX = 25 * 1024 * 1024
PAPER_SLACK = 64 * 1024
RESERVE_FLOOR = 512 * 1024 * 1024
TIGHT_LEAVE = 64 * 1024 * 1024
OPEN_HOURS = 24
KEEP_DAYS = 30
OLDER_KEEP = 5
_TAG = 16
PARTS = ("card", "text", "content", "note")
ADOPT_KINDS = frozenset({"file", "receipt", "policy"})
_ID = re.compile(r"^[A-Za-z0-9_-]{8,80}$")
_DRAWER = re.compile(r"^[A-Za-z0-9_-]{0,80}$")
_DRAWER_ID = re.compile(r"^[A-Za-z0-9_-]{2,80}$")
_KIND = re.compile(r"^[a-z0-9]{0,12}$")
_HOLDER = re.compile(r"^[A-Za-z0-9_-]{1,80}$")
_OWNER = "owner"
_MODES = ("look", "add")


class PaperError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def cap_from_volume(total: int, free: int) -> int:
    """Bytes this copy may use for papers, leaving room for the database.

    On a tight disk the reserve shrinks so a nearly full volume can still
    store a paper, and it never uses the last of the free space.
    """
    total = max(0, int(total))
    free = max(0, int(free))
    reserve = max(RESERVE_FLOOR, total // 5)
    if free <= reserve:
        reserve = min(TIGHT_LEAVE, free // 2)
    return max(0, free - reserve)


def volume_bytes(path) -> tuple[int, int]:
    folder = Path(path)
    if not folder.exists():
        folder = folder.parent
    st = os.statvfs(folder)
    return st.f_blocks * st.f_frsize, st.f_bavail * st.f_frsize


def ensure(db) -> None:
    db.conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS papers (
          business_id TEXT NOT NULL,
          id TEXT NOT NULL,
          drawer_id TEXT NOT NULL DEFAULT '',
          status TEXT NOT NULL DEFAULT 'open',
          size INTEGER NOT NULL DEFAULT 0,
          kind TEXT NOT NULL DEFAULT '',
          w9 INTEGER NOT NULL DEFAULT 0,
          vendor_id TEXT NOT NULL DEFAULT '',
          adopted_id TEXT NOT NULL DEFAULT '',
          created_at TEXT NOT NULL,
          updated_at TEXT NOT NULL,
          PRIMARY KEY (business_id, id)
        );
        CREATE TABLE IF NOT EXISTS paper_pieces (
          business_id TEXT NOT NULL,
          paper_id TEXT NOT NULL,
          part TEXT NOT NULL,
          n INTEGER NOT NULL,
          iv BLOB NOT NULL,
          ciphertext BLOB NOT NULL,
          PRIMARY KEY (business_id, paper_id, part, n)
        );
        CREATE TABLE IF NOT EXISTS paper_wraps (
          business_id TEXT NOT NULL,
          paper_id TEXT NOT NULL,
          holder TEXT NOT NULL,
          iv BLOB NOT NULL,
          wrapped BLOB NOT NULL,
          PRIMARY KEY (business_id, paper_id, holder)
        );
        CREATE TABLE IF NOT EXISTS drawers (
          business_id TEXT NOT NULL,
          id TEXT NOT NULL,
          position INTEGER NOT NULL DEFAULT 0,
          mode TEXT NOT NULL DEFAULT 'look',
          everyone INTEGER NOT NULL DEFAULT 0,
          name_iv BLOB NOT NULL,
          name_ct BLOB NOT NULL,
          created_at TEXT NOT NULL,
          updated_at TEXT NOT NULL,
          ask INTEGER,
          PRIMARY KEY (business_id, id)
        );
        CREATE TABLE IF NOT EXISTS drawer_wraps (
          business_id TEXT NOT NULL,
          drawer_id TEXT NOT NULL,
          holder TEXT NOT NULL,
          iv BLOB NOT NULL,
          wrapped BLOB NOT NULL,
          PRIMARY KEY (business_id, drawer_id, holder)
        );
        CREATE TABLE IF NOT EXISTS drawer_people (
          business_id TEXT NOT NULL,
          drawer_id TEXT NOT NULL,
          member_id TEXT NOT NULL,
          PRIMARY KEY (business_id, drawer_id, member_id)
        );
        """
    )
    have = {row[1] for row in db.conn.execute("PRAGMA table_info(papers)")}
    if "deleted_at" not in have:
        db.conn.execute("ALTER TABLE papers ADD COLUMN deleted_at TEXT NOT NULL DEFAULT ''")
    if "family" not in have:
        db.conn.execute("ALTER TABLE papers ADD COLUMN family TEXT NOT NULL DEFAULT ''")
    if "version" not in have:
        db.conn.execute("ALTER TABLE papers ADD COLUMN version INTEGER NOT NULL DEFAULT 1")
    if "replaces" not in have:
        db.conn.execute("ALTER TABLE papers ADD COLUMN replaces TEXT NOT NULL DEFAULT ''")
    drawers = {row[1] for row in db.conn.execute("PRAGMA table_info(drawers)")}
    if "ask" not in drawers:
        db.conn.execute("ALTER TABLE drawers ADD COLUMN ask INTEGER")


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _cutoff() -> str:
    moment = datetime.now(timezone.utc) - timedelta(hours=OPEN_HOURS)
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def _b64(value, limit: int) -> bytes:
    if not isinstance(value, str) or len(value) > (limit * 2) + 16:
        raise PaperError(400, "That paper piece is not valid.")
    try:
        raw = base64.b64decode(value, validate=True)
    except Exception as exc:
        raise PaperError(400, "That paper piece is not valid.") from exc
    if not raw or len(raw) > limit:
        raise PaperError(400, "That paper piece is not valid.")
    return raw


def _paper_id(value) -> str:
    text = str(value or "")
    if _ID.fullmatch(text) is None:
        raise PaperError(400, "That paper id is not valid.")
    return text


def _used(db, business_id: str) -> int:
    row = db.conn.execute(
        "SELECT COALESCE(SUM(LENGTH(ciphertext)), 0) AS n FROM paper_pieces WHERE business_id=?",
        (business_id,),
    ).fetchone()
    return int(row["n"] or 0)


def _paper_used(db, business_id: str, paper_id: str) -> int:
    row = db.conn.execute(
        """SELECT COALESCE(SUM(LENGTH(ciphertext)), 0) AS n
           FROM paper_pieces WHERE business_id=? AND paper_id=?""",
        (business_id, paper_id),
    ).fetchone()
    return int(row["n"] or 0)


def drop_stale(db, business_id: str) -> None:
    """Half-finished uploads older than a day are removed. Does not commit.

    A paper the owner deleted is kept for 30 days, then removed here too.
    """
    stale = db.conn.execute(
        "SELECT id FROM papers WHERE business_id=? AND status='open' AND updated_at<?",
        (business_id, _cutoff()),
    ).fetchall()
    for row in stale:
        _wipe(db, business_id, row["id"])
    kept = (datetime.now(timezone.utc) - timedelta(days=KEEP_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    expired = db.conn.execute(
        """SELECT id FROM papers
           WHERE business_id=? AND status='deleted' AND deleted_at!='' AND deleted_at<?""",
        (business_id, kept),
    ).fetchall()
    for row in expired:
        _wipe(db, business_id, row["id"])


def _wipe(db, business_id: str, paper_id: str) -> None:
    db.conn.execute(
        "DELETE FROM paper_pieces WHERE business_id=? AND paper_id=?",
        (business_id, paper_id),
    )
    db.conn.execute(
        "DELETE FROM paper_wraps WHERE business_id=? AND paper_id=?",
        (business_id, paper_id),
    )
    db.conn.execute(
        "DELETE FROM papers WHERE business_id=? AND id=?",
        (business_id, paper_id),
    )


def company_cap(data_dir) -> int:
    total, free = volume_bytes(data_dir)
    return cap_from_volume(total, free)


def usage(db, business_id: str, data_dir) -> dict:
    with db.lock:
        drop_stale(db, business_id)
        db.conn.commit()
        used = _used(db, business_id)
        cap = company_cap(data_dir)
    warn = bool(cap > 0 and used * 5 >= cap * 4) or cap == 0
    return {"used": used, "cap": cap, "warn": warn}


def _check_room(db, business_id: str, data_dir, extra: int) -> None:
    cap = company_cap(data_dir)
    if _used(db, business_id) + extra > cap:
        raise PaperError(413, "This company is nearly out of room for papers.")


def start(db, business_id: str, body: dict, data_dir, *, member_id: str = "", owner: bool = True) -> dict:
    paper_id = _paper_id(body.get("id"))
    drawer = str(body.get("drawer_id") or "")
    if _DRAWER.fullmatch(drawer) is None:
        raise PaperError(400, "That drawer is not valid.")
    kind = str(body.get("kind") or "")
    if _KIND.fullmatch(kind) is None:
        raise PaperError(400, "That file type is not valid.")
    size = body.get("size", 0)
    if isinstance(size, bool) or not isinstance(size, int) or size < 0 or size > PAPER_MAX:
        raise PaperError(400, "That paper is over 25 MB.")
    vendor = str(body.get("vendor_id") or "")
    if vendor and _ID.fullmatch(vendor) is None and _DRAWER.fullmatch(vendor) is None:
        raise PaperError(400, "That vendor is not valid.")
    if vendor and len(vendor) > 80:
        raise PaperError(400, "That vendor is not valid.")
    wraps = body.get("wraps") or []
    if not isinstance(wraps, list) or not wraps or len(wraps) > 40:
        raise PaperError(400, "That paper key is not valid.")
    parsed = [_wrap_item(item) for item in wraps]
    holders = [item[0] for item in parsed]
    if len(set(holders)) != len(holders):
        raise PaperError(400, "That paper key is not valid.")
    replaces = str(body.get("replaces") or "")
    if replaces:
        replaces = _paper_id(replaces)
    ts = _now()
    with db.lock:
        try:
            drop_stale(db, business_id)
            if not owner:
                _require_drawer(db, business_id, drawer, member_id, True)
            if db.conn.execute(
                "SELECT id FROM papers WHERE business_id=? AND id=?",
                (business_id, paper_id),
            ).fetchone():
                raise PaperError(409, "That paper already exists.")
            family = paper_id
            version = 1
            if replaces:
                if not owner:
                    raise PaperError(404, "That paper is not in this company.")
                old = db.conn.execute(
                    "SELECT id, status, family, version FROM papers WHERE business_id=? AND id=?",
                    (business_id, replaces),
                ).fetchone()
                if old is None or str(old["status"] or "") != "ready":
                    raise PaperError(404, "That paper is not in this company.")
                family = str(old["family"] or "") or str(old["id"])
                version = int(old["version"] or 1) + 1
            _check_room(db, business_id, data_dir, 0)
            db.conn.execute(
                """INSERT INTO papers(
                     business_id, id, drawer_id, status, size, kind, w9, vendor_id, adopted_id,
                     created_at, updated_at, family, version, replaces
                   ) VALUES(?,?,?,'open',?,?,?,?, '', ?,?, ?,?,?)""",
                (
                    business_id, paper_id, drawer, int(size), kind,
                    1 if body.get("w9") is True else 0, vendor, ts, ts,
                    family, version, replaces,
                ),
            )
            for holder, iv, wrapped in parsed:
                db.conn.execute(
                    """INSERT INTO paper_wraps(business_id, paper_id, holder, iv, wrapped)
                       VALUES(?,?,?,?,?)""",
                    (business_id, paper_id, holder, iv, wrapped),
                )
            db.conn.commit()
        except Exception:
            db.conn.rollback()
            raise
    return {"ok": True, "id": paper_id, "status": "open"}


def _wrap_item(item) -> tuple[str, bytes, bytes]:
    if not isinstance(item, dict):
        raise PaperError(400, "That paper key is not valid.")
    holder = str(item.get("holder") or "")
    if _HOLDER.fullmatch(holder) is None:
        raise PaperError(400, "That paper key is not valid.")
    iv = _b64(item.get("iv"), 64)
    wrapped = _b64(item.get("wrapped"), 20000)
    if len(iv) < 8:
        raise PaperError(400, "That paper key is not valid.")
    return holder, iv, wrapped


def put_piece(db, business_id: str, paper_id: str, part: str, n: int, body: dict, data_dir, *, member_id: str = "", owner: bool = True) -> dict:
    paper_id = _paper_id(paper_id)
    if part not in PARTS:
        raise PaperError(400, "That paper piece is not valid.")
    if isinstance(n, bool) or not isinstance(n, int) or n < 0 or n > (PAPER_MAX // PIECE_MAX) - 1:
        raise PaperError(400, "That paper piece is not valid.")
    iv = _b64((body or {}).get("iv"), 64)
    blob = _b64((body or {}).get("ciphertext"), PIECE_MAX)
    if len(iv) < 8:
        raise PaperError(400, "That paper piece is not valid.")
    with db.lock:
        try:
            row = db.conn.execute(
                "SELECT status, drawer_id FROM papers WHERE business_id=? AND id=?",
                (business_id, paper_id),
            ).fetchone()
            if row is None:
                raise PaperError(404, "That paper is not in this company.")
            if not owner:
                _require_drawer(db, business_id, str(row["drawer_id"] or ""), member_id, True)
            if row["status"] != "open":
                raise PaperError(409, "That paper is already saved.")
            old = db.conn.execute(
                """SELECT LENGTH(ciphertext) AS n FROM paper_pieces
                   WHERE business_id=? AND paper_id=? AND part=? AND n=?""",
                (business_id, paper_id, part, n),
            ).fetchone()
            old_n = int(old["n"] or 0) if old else 0
            if _paper_used(db, business_id, paper_id) - old_n + len(blob) > PAPER_MAX + PAPER_SLACK:
                raise PaperError(413, "That paper is over 25 MB.")
            _check_room(db, business_id, data_dir, len(blob) - old_n)
            db.conn.execute(
                """INSERT INTO paper_pieces(business_id, paper_id, part, n, iv, ciphertext)
                   VALUES(?,?,?,?,?,?)
                   ON CONFLICT(business_id, paper_id, part, n)
                   DO UPDATE SET iv=excluded.iv, ciphertext=excluded.ciphertext""",
                (business_id, paper_id, part, n, iv, blob),
            )
            db.conn.execute(
                "UPDATE papers SET updated_at=? WHERE business_id=? AND id=?",
                (_now(), business_id, paper_id),
            )
            db.conn.commit()
        except Exception:
            db.conn.rollback()
            raise
    return {"ok": True, "n": n}


def _piece_rows(db, business_id: str, paper_id: str, part: str | None = None):
    if part:
        return db.conn.execute(
            """SELECT part, n, iv, ciphertext FROM paper_pieces
               WHERE business_id=? AND paper_id=? AND part=? ORDER BY n""",
            (business_id, paper_id, part),
        ).fetchall()
    return db.conn.execute(
        """SELECT part, n, iv, ciphertext FROM paper_pieces
           WHERE business_id=? AND paper_id=? ORDER BY part, n""",
        (business_id, paper_id),
    ).fetchall()


def _content_matches(db, business_id: str, paper_id: str, declared: int) -> bool:
    """Content pieces start at 0, with no gap. Each sealed piece is 16 bytes over the file."""
    rows = db.conn.execute(
        """SELECT n, LENGTH(ciphertext) AS nlen FROM paper_pieces
           WHERE business_id=? AND paper_id=? AND part='content'
           ORDER BY n""",
        (business_id, paper_id),
    ).fetchall()
    if not rows:
        return declared == 0
    total = 0
    for index, item in enumerate(rows):
        if int(item["n"]) != index:
            return False
        length = int(item["nlen"] or 0)
        if length < _TAG:
            return False
        total += length - _TAG
    return total == declared


def finish(db, business_id: str, paper_id: str, body: dict, *, member_id: str = "", owner: bool = True) -> dict:
    paper_id = _paper_id(paper_id)
    body = body or {}
    adopt = str(body.get("adopt_id") or "")
    with db.lock:
        try:
            row = db.conn.execute(
                "SELECT * FROM papers WHERE business_id=? AND id=?",
                (business_id, paper_id),
            ).fetchone()
            if row is None:
                raise PaperError(404, "That paper is not in this company.")
            if not owner:
                _require_drawer(db, business_id, str(row["drawer_id"] or ""), member_id, True)
            if row["status"] != "open":
                raise PaperError(409, "That paper is already saved.")
            cards = _piece_rows(db, business_id, paper_id, "card")
            if not cards:
                raise PaperError(400, "That paper has no card yet.")
            if not _content_matches(db, business_id, paper_id, int(row["size"] or 0)):
                raise PaperError(400, "not complete yet")
            rev = None
            if adopt:
                if _DRAWER.fullmatch(adopt) is None or len(adopt) < 1:
                    raise PaperError(400, "That file is not valid.")
                if _piece_rows(db, business_id, paper_id, "content"):
                    raise PaperError(400, "This paper already has its content.")
                rev = _adopt(db, business_id, paper_id, adopt, body)
            db.conn.execute(
                "UPDATE papers SET status='ready', adopted_id=?, updated_at=? WHERE business_id=? AND id=?",
                (adopt, _now(), business_id, paper_id),
            )
            replaced = str(row["replaces"] or "") if "replaces" in row.keys() else ""
            family = str(row["family"] or "") if "family" in row.keys() else ""
            family = family or paper_id
            if replaced:
                db.conn.execute(
                    """UPDATE papers SET status='older', updated_at=?
                       WHERE business_id=? AND id=? AND status='ready'""",
                    (_now(), business_id, replaced),
                )
                older = db.conn.execute(
                    """SELECT id FROM papers
                       WHERE business_id=? AND family=? AND status='older'
                       ORDER BY version, id""",
                    (business_id, family),
                ).fetchall()
                if len(older) > OLDER_KEEP:
                    for item in older[:-OLDER_KEEP]:
                        _wipe(db, business_id, str(item["id"]))
                db.conn.execute(
                    """UPDATE papers SET drawer_id=?, updated_at=?
                       WHERE business_id=? AND family=? AND id!=?
                         AND status IN ('older', 'deleted')""",
                    (str(row["drawer_id"] or ""), _now(), business_id, family, paper_id),
                )
            db.conn.commit()
        except Exception:
            db.conn.rollback()
            raise
    out = {"ok": True, "id": paper_id, "status": "ready"}
    if rev is not None:
        out["rev"] = rev
    return out


def _adopt(db, business_id: str, paper_id: str, adopt: str, body: dict) -> int:
    record = db.conn.execute(
        "SELECT * FROM records WHERE business_id=? AND id=?",
        (business_id, adopt),
    ).fetchone()
    if record is None or str(record["kind"] or "") not in ADOPT_KINDS:
        raise PaperError(404, "That file is not in this company.")
    record_iv = str(body.get("record_iv") or "")
    record_cipher = str(body.get("record_cipher") or "")
    if len(record_iv) < 8 or len(record_iv) > 80 or len(record_cipher) < 8 or len(record_cipher) > 4000:
        raise PaperError(400, "The small card for that file is not valid.")
    chunks = []
    for field in ("ciphertext", "secret_ciphertext"):
        text = str(record[field] or "") if field in record.keys() else ""
        raw = text.encode("utf-8")
        for start in range(0, len(raw), PIECE_MAX):
            block = raw[start:start + PIECE_MAX]
            if block:
                chunks.append(block)
    revs = db.conn.execute(
        "SELECT rev, ciphertext, secret_ciphertext FROM record_revs WHERE business_id=? AND id=? ORDER BY rev",
        (business_id, adopt),
    ).fetchall()
    for rev in revs:
        for field in ("ciphertext", "secret_ciphertext"):
            raw = str(rev[field] or "").encode("utf-8")
            for start in range(0, len(raw), PIECE_MAX):
                block = raw[start:start + PIECE_MAX]
                if block:
                    chunks.append(block)
    iv = _b64(record_iv if _looks_b64(record_iv) else base64.b64encode(record_iv.encode()).decode(), 64)
    n = 0
    for block in chunks:
        db.conn.execute(
            """INSERT INTO paper_pieces(business_id, paper_id, part, n, iv, ciphertext)
               VALUES(?,?,?,?,?,?)""",
            (business_id, paper_id, "content", n, iv, block),
        )
        n += 1
        if n > (PAPER_MAX // PIECE_MAX):
            raise PaperError(413, "That paper is over 25 MB.")
    freed = len(str(record["ciphertext"] or ""))
    if "secret_ciphertext" in record.keys():
        freed += len(str(record["secret_ciphertext"] or ""))
    for rev in revs:
        freed += len(str(rev["ciphertext"] or "")) + len(str(rev["secret_ciphertext"] or ""))
    new_rev = int(record["rev"] or 1) + 1
    db.conn.execute(
        "DELETE FROM record_revs WHERE business_id=? AND id=?",
        (business_id, adopt),
    )
    db.conn.execute(
        """UPDATE records SET iv=?, ciphertext=?, secret_iv='', secret_ciphertext='',
           updated_at=?, rev=? WHERE business_id=? AND id=?""",
        (record_iv, record_cipher, _now(), new_rev, business_id, adopt),
    )
    db.conn.execute(
        "UPDATE businesses SET blob_bytes = MAX(0, blob_bytes + ?) WHERE id=?",
        (len(record_cipher) - freed, business_id),
    )
    return new_rev


def _looks_b64(value: str) -> bool:
    try:
        raw = base64.b64decode(value, validate=True)
    except Exception:
        return False
    return len(raw) >= 8


def paper_status(db, business_id: str, paper_id: str) -> str:
    paper_id = _paper_id(paper_id)
    with db.lock:
        row = db.conn.execute(
            "SELECT status FROM papers WHERE business_id=? AND id=?",
            (business_id, paper_id),
        ).fetchone()
    if row is None:
        raise PaperError(404, "That paper is not in this company.")
    return str(row["status"] or "")


def remove(db, business_id: str, paper_id: str) -> dict:
    """Hide a saved paper for 30 days. A half-finished upload is removed at once."""
    paper_id = _paper_id(paper_id)
    with db.lock:
        try:
            row = db.conn.execute(
                "SELECT id, status, family FROM papers WHERE business_id=? AND id=?",
                (business_id, paper_id),
            ).fetchone()
            if row is None or str(row["status"] or "") == "deleted":
                raise PaperError(404, "That paper is not in this company.")
            status = str(row["status"] or "")
            if status == "open":
                _wipe(db, business_id, paper_id)
                db.conn.commit()
                return {"ok": True}
            if status not in {"ready", "older"}:
                raise PaperError(404, "That paper is not in this company.")
            now = _now()
            db.conn.execute(
                """UPDATE papers SET status='deleted', deleted_at=?, updated_at=?
                   WHERE business_id=? AND id=?""",
                (now, now, business_id, paper_id),
            )
            if status == "ready":
                family = str(row["family"] or "") or paper_id
                db.conn.execute(
                    """UPDATE papers SET status='deleted', deleted_at=?, updated_at=?
                       WHERE business_id=? AND family=? AND status='older'""",
                    (now, now, business_id, family),
                )
            db.conn.commit()
        except Exception:
            db.conn.rollback()
            raise
    return {"ok": True}


def _move_wraps(body) -> list:
    """The same key check a move uses. An empty list leaves the stored keys."""
    wraps = (body or {}).get("wraps") or []
    if not wraps:
        return []
    if not isinstance(wraps, list) or len(wraps) > 40:
        raise PaperError(400, "That paper key is not valid.")
    parsed = [_wrap_item(item) for item in wraps]
    holders = [item[0] for item in parsed]
    if len(set(holders)) != len(holders) or _OWNER not in holders:
        raise PaperError(400, "That paper key is not valid.")
    return parsed


def _seal_for_drawer(drawer: str, parsed) -> None:
    """A paper that sits in a drawer needs a key copy for that drawer."""
    if drawer and not any(holder == "drawer" for holder, _iv, _wrapped in parsed):
        raise PaperError(400, "Seal this paper for its drawer.")


def _replace_holders(db, business_id: str, paper_id: str, parsed) -> None:
    """Replace the named key copies on one paper. Other holders stay."""
    for holder, iv, wrapped in parsed:
        db.conn.execute(
            "DELETE FROM paper_wraps WHERE business_id=? AND paper_id=? AND holder=?",
            (business_id, paper_id, holder),
        )
        db.conn.execute(
            """INSERT INTO paper_wraps(business_id, paper_id, holder, iv, wrapped)
               VALUES(?,?,?,?,?)""",
            (business_id, paper_id, holder, iv, wrapped),
        )


def put_back(db, business_id: str, paper_id: str, body: dict) -> dict:
    """Put a deleted paper back. A missing drawer needs another one. Seal its drawer."""
    paper_id = _paper_id(paper_id)
    asked = str((body or {}).get("drawer_id") or "")
    with db.lock:
        try:
            row = db.conn.execute(
                """SELECT status, drawer_id, family, version FROM papers
                   WHERE business_id=? AND id=?""",
                (business_id, paper_id),
            ).fetchone()
            if row is None or str(row["status"] or "") != "deleted":
                raise PaperError(404, "That paper is not in this company.")
            current = str(row["drawer_id"] or "")
            drawer = current
            if current:
                found = db.conn.execute(
                    "SELECT id FROM drawers WHERE business_id=? AND id=?",
                    (business_id, current),
                ).fetchone()
                if found is None:
                    if _DRAWER_ID.fullmatch(asked) is None:
                        raise PaperError(400, "That drawer is gone. Pick another.")
                    other = db.conn.execute(
                        "SELECT id FROM drawers WHERE business_id=? AND id=?",
                        (business_id, asked),
                    ).fetchone()
                    if other is None:
                        raise PaperError(404, "That drawer is not in this company.")
                    drawer = asked
            parsed = _move_wraps(body)
            _seal_for_drawer(drawer, parsed)
            family = str(row["family"] or "") or paper_id
            version = int(row["version"] or 1)
            peers = db.conn.execute(
                """SELECT version FROM papers
                   WHERE business_id=? AND family=? AND id!=?
                     AND status IN ('ready', 'older')""",
                (business_id, family, paper_id),
            ).fetchall()
            best = max((int(item["version"] or 1) for item in peers), default=0)
            now = _now()
            if drawer != current:
                db.conn.execute(
                    """UPDATE papers SET drawer_id=?, updated_at=?
                       WHERE business_id=? AND family=?
                         AND status IN ('ready', 'older', 'deleted')""",
                    (drawer, now, business_id, family),
                )
            if version > best:
                db.conn.execute(
                    """UPDATE papers SET status='older', updated_at=?
                       WHERE business_id=? AND family=? AND status='ready'""",
                    (now, business_id, family),
                )
                status = "ready"
            else:
                status = "older"
            db.conn.execute(
                """UPDATE papers SET status=?, drawer_id=?, deleted_at='', updated_at=?
                   WHERE business_id=? AND id=?""",
                (status, drawer, now, business_id, paper_id),
            )
            _replace_holders(db, business_id, paper_id, parsed)
            db.conn.commit()
        except Exception:
            db.conn.rollback()
            raise
    return {"ok": True}


def make_current(db, business_id: str, paper_id: str, body: dict) -> dict:
    """An older copy becomes the one people open. Seal it for the drawer it is in."""
    paper_id = _paper_id(paper_id)
    with db.lock:
        try:
            row = db.conn.execute(
                "SELECT status, family, drawer_id FROM papers WHERE business_id=? AND id=?",
                (business_id, paper_id),
            ).fetchone()
            if row is None or str(row["status"] or "") != "older":
                raise PaperError(404, "That paper is not in this company.")
            drawer = str(row["drawer_id"] or "")
            parsed = _move_wraps(body)
            _seal_for_drawer(drawer, parsed)
            family = str(row["family"] or "") or paper_id
            top = db.conn.execute(
                "SELECT MAX(version) AS n FROM papers WHERE business_id=? AND family=?",
                (business_id, family),
            ).fetchone()
            version = int(top["n"] or 1) + 1
            now = _now()
            db.conn.execute(
                """UPDATE papers SET status='older', updated_at=?
                   WHERE business_id=? AND family=? AND status='ready'""",
                (now, business_id, family),
            )
            db.conn.execute(
                """UPDATE papers SET status='ready', version=?, updated_at=?
                   WHERE business_id=? AND id=?""",
                (version, now, business_id, paper_id),
            )
            _replace_holders(db, business_id, paper_id, parsed)
            db.conn.commit()
        except Exception:
            db.conn.rollback()
            raise
    return {"ok": True}


def move_paper(db, business_id: str, paper_id: str, body: dict) -> dict:
    """Move a saved paper. The owner and drawer keys are replaced. A pin stays."""
    paper_id = _paper_id(paper_id)
    drawer = _drawer_id((body or {}).get("drawer_id"))
    parsed = _move_wraps(body)
    with db.lock:
        try:
            row = db.conn.execute(
                "SELECT status, family FROM papers WHERE business_id=? AND id=?",
                (business_id, paper_id),
            ).fetchone()
            if row is None or str(row["status"] or "") != "ready":
                raise PaperError(404, "That paper is not in this company.")
            found = db.conn.execute(
                "SELECT id FROM drawers WHERE business_id=? AND id=?",
                (business_id, drawer),
            ).fetchone()
            if found is None:
                raise PaperError(404, "That drawer is not in this company.")
            family = str(row["family"] or "") or paper_id
            now = _now()
            db.conn.execute(
                """UPDATE papers SET drawer_id=?, updated_at=?
                   WHERE business_id=? AND (id=? OR family=?)
                     AND status IN ('ready', 'older', 'deleted')""",
                (drawer, now, business_id, paper_id, family),
            )
            _replace_holders(db, business_id, paper_id, parsed)
            db.conn.commit()
        except Exception:
            db.conn.rollback()
            raise
    return {"ok": True}


def replace_card(db, business_id: str, paper_id: str, body: dict) -> dict:
    """Replace the card of a saved paper. The file itself stays."""
    paper_id = _paper_id(paper_id)
    iv = _b64((body or {}).get("iv"), 64)
    blob = _b64((body or {}).get("ciphertext"), PIECE_MAX)
    if len(iv) < 8:
        raise PaperError(400, "That paper piece is not valid.")
    with db.lock:
        try:
            row = db.conn.execute(
                "SELECT status FROM papers WHERE business_id=? AND id=?",
                (business_id, paper_id),
            ).fetchone()
            if row is None or str(row["status"] or "") != "ready":
                raise PaperError(404, "That paper is not in this company.")
            db.conn.execute(
                """INSERT INTO paper_pieces(business_id, paper_id, part, n, iv, ciphertext)
                   VALUES(?,?,?,?,?,?)
                   ON CONFLICT(business_id, paper_id, part, n)
                   DO UPDATE SET iv=excluded.iv, ciphertext=excluded.ciphertext""",
                (business_id, paper_id, "card", 0, iv, blob),
            )
            db.conn.execute(
                "UPDATE papers SET updated_at=? WHERE business_id=? AND id=?",
                (_now(), business_id, paper_id),
            )
            db.conn.commit()
        except Exception:
            db.conn.rollback()
            raise
    return {"ok": True}


def _piece_blob(item) -> tuple[bytes, bytes]:
    if not isinstance(item, dict):
        raise PaperError(400, "That paper piece is not valid.")
    iv = _b64(item.get("iv"), 64)
    blob = _b64(item.get("ciphertext"), PIECE_MAX)
    if len(iv) < 8:
        raise PaperError(400, "That paper piece is not valid.")
    return iv, blob


def replace_text(db, business_id: str, paper_id: str, body: dict, *, member_id: str = "", owner: bool = True) -> dict:
    """Added words sit beside the paper. A real text change replaces every text piece."""
    paper_id = _paper_id(paper_id)
    body = body or {}
    beside = body.get("beside") is True
    raw = body.get("pieces") if isinstance(body.get("pieces"), list) else None
    if beside:
        parsed = [_piece_blob(body)]
    elif raw:
        if not raw or len(raw) > (PAPER_MAX // PIECE_MAX):
            raise PaperError(400, "That paper piece is not valid.")
        parsed = [_piece_blob(item) for item in raw]
    else:
        parsed = [_piece_blob(body)]
    with db.lock:
        try:
            row = db.conn.execute(
                "SELECT status, drawer_id FROM papers WHERE business_id=? AND id=?",
                (business_id, paper_id),
            ).fetchone()
            if row is None or str(row["status"] or "") != "ready":
                raise PaperError(404, "That paper is not in this company.")
            if not owner:
                _require_drawer(
                    db, business_id, str(row["drawer_id"] or ""), member_id, not beside,
                )
            if beside:
                iv, blob = parsed[0]
                db.conn.execute(
                    """INSERT INTO paper_pieces(business_id, paper_id, part, n, iv, ciphertext)
                       VALUES(?,?,?,?,?,?)
                       ON CONFLICT(business_id, paper_id, part, n)
                       DO UPDATE SET iv=excluded.iv, ciphertext=excluded.ciphertext""",
                    (business_id, paper_id, "note", 0, iv, blob),
                )
            else:
                db.conn.execute(
                    "DELETE FROM paper_pieces WHERE business_id=? AND paper_id=? AND part='text'",
                    (business_id, paper_id),
                )
                for n, (iv, blob) in enumerate(parsed):
                    db.conn.execute(
                        """INSERT INTO paper_pieces(business_id, paper_id, part, n, iv, ciphertext)
                           VALUES(?,?,?,?,?,?)""",
                        (business_id, paper_id, "text", n, iv, blob),
                    )
            db.conn.execute(
                "UPDATE papers SET updated_at=? WHERE business_id=? AND id=?",
                (_now(), business_id, paper_id),
            )
            db.conn.commit()
        except Exception:
            db.conn.rollback()
            raise
    return {"ok": True}


def progress(db, business_id: str, paper_id: str, *, member_id: str = "", owner: bool = True) -> dict:
    paper_id = _paper_id(paper_id)
    with db.lock:
        row = db.conn.execute(
            "SELECT status, drawer_id FROM papers WHERE business_id=? AND id=?",
            (business_id, paper_id),
        ).fetchone()
        if row is None:
            raise PaperError(404, "That paper is not in this company.")
        if str(row["status"] or "") == "deleted" and not owner:
            raise PaperError(404, "That paper is not in this company.")
        if not owner and not _may_look_locked(
            db, business_id, paper_id, str(row["drawer_id"] or ""), member_id, str(row["status"] or ""),
        ):
            raise PaperError(404, "That paper is not in this company.")
        pieces = {part: [] for part in PARTS}
        for item in _piece_rows(db, business_id, paper_id):
            pieces[item["part"]].append(int(item["n"]))
        status = str(row["status"])
    return {"id": paper_id, "status": status, "pieces": pieces}


def _public_piece(row) -> dict:
    return {
        "n": int(row["n"]),
        "iv": base64.b64encode(row["iv"]).decode("ascii"),
        "ciphertext": base64.b64encode(row["ciphertext"]).decode("ascii"),
    }


def _wraps_out(db, business_id: str, paper_id: str) -> list:
    rows = db.conn.execute(
        "SELECT holder, iv, wrapped FROM paper_wraps WHERE business_id=? AND paper_id=? ORDER BY holder",
        (business_id, paper_id),
    ).fetchall()
    return [{
        "holder": row["holder"],
        "iv": base64.b64encode(row["iv"]).decode("ascii"),
        "wrapped": base64.b64encode(row["wrapped"]).decode("ascii"),
    } for row in rows]


def list_ready(db, business_id: str, part: str, *, member_id: str = "", owner: bool = True) -> dict:
    if part not in ("card", "text"):
        raise PaperError(400, "That paper piece is not valid.")
    papers = []
    with db.lock:
        rows = db.conn.execute(
            """SELECT id, drawer_id, size, kind, w9, vendor_id, created_at, family, version
               FROM papers WHERE business_id=? AND status='ready' ORDER BY created_at, id""",
            (business_id,),
        ).fetchall()
        if not owner:
            allowed = _open_ids_locked(db, business_id, member_id)
            pinned = _pinned_ids_locked(db, business_id, member_id)
            rows = [
                row for row in rows
                if str(row["drawer_id"] or "") in allowed or str(row["id"]) in pinned
            ]
        for row in rows:
            item = {
                "id": row["id"],
                "pieces": [_public_piece(piece) for piece in _piece_rows(db, business_id, row["id"], part)],
            }
            if part == "text":
                notes = _piece_rows(db, business_id, row["id"], "note")
                if notes:
                    item["note"] = _public_piece(notes[0])
            if part == "card":
                family = str(row["family"] or "") or str(row["id"])
                older = db.conn.execute(
                    """SELECT id, drawer_id, size, kind, w9, vendor_id, created_at, version
                       FROM papers
                       WHERE business_id=? AND family=? AND status='older'
                       ORDER BY version, id""",
                    (business_id, family),
                ).fetchall()
                item.update({
                    "drawer_id": row["drawer_id"],
                    "size": int(row["size"] or 0),
                    "kind": row["kind"],
                    "w9": bool(row["w9"]),
                    "vendor_id": row["vendor_id"],
                    "created_at": row["created_at"],
                    "version": int(row["version"] or 1),
                    "older": len(older),
                    "wraps": _wraps_out(db, business_id, row["id"]),
                })
                if owner:
                    item["copies"] = [{
                        "id": old["id"],
                        "drawer_id": old["drawer_id"],
                        "size": int(old["size"] or 0),
                        "kind": old["kind"],
                        "w9": bool(old["w9"]),
                        "vendor_id": old["vendor_id"],
                        "created_at": old["created_at"],
                        "version": int(old["version"] or 1),
                        "pieces": [
                            _public_piece(piece)
                            for piece in _piece_rows(db, business_id, old["id"], "card")
                        ],
                        "wraps": _wraps_out(db, business_id, old["id"]),
                    } for old in older]
            papers.append(item)
    return {"papers": papers}


def list_deleted(db, business_id: str) -> dict:
    """Deleted papers for the owner, still locked. Names stay inside the card."""
    papers = []
    with db.lock:
        drop_stale(db, business_id)
        db.conn.commit()
        rows = db.conn.execute(
            """SELECT id, drawer_id, size, kind, w9, vendor_id, created_at, deleted_at, version
               FROM papers WHERE business_id=? AND status='deleted' ORDER BY deleted_at, id""",
            (business_id,),
        ).fetchall()
        for row in rows:
            papers.append({
                "id": row["id"],
                "drawer_id": row["drawer_id"],
                "size": int(row["size"] or 0),
                "kind": row["kind"],
                "w9": bool(row["w9"]),
                "vendor_id": row["vendor_id"],
                "created_at": row["created_at"],
                "deleted_at": row["deleted_at"],
                "version": int(row["version"] or 1),
                "pieces": [_public_piece(piece) for piece in _piece_rows(db, business_id, row["id"], "card")],
                "wraps": _wraps_out(db, business_id, row["id"]),
            })
    return {"papers": papers}


def one_content(db, business_id: str, paper_id: str, part: str, n: int, *, member_id: str = "", owner: bool = True) -> dict:
    paper_id = _paper_id(paper_id)
    if part not in PARTS:
        raise PaperError(400, "That paper piece is not valid.")
    if isinstance(n, bool) or not isinstance(n, int) or n < 0:
        raise PaperError(400, "That paper piece is not valid.")
    with db.lock:
        row = db.conn.execute(
            "SELECT status, drawer_id FROM papers WHERE business_id=? AND id=?",
            (business_id, paper_id),
        ).fetchone()
        if row is None:
            raise PaperError(404, "That paper is not in this company.")
        status = str(row["status"] or "")
        if status not in {"ready", "older"} and not (owner and status == "deleted"):
            raise PaperError(404, "That paper is not in this company.")
        if not owner and not _may_look_locked(
            db, business_id, paper_id, str(row["drawer_id"] or ""), member_id, status,
        ):
            raise PaperError(404, "That paper is not in this company.")
        piece = db.conn.execute(
            """SELECT n, iv, ciphertext FROM paper_pieces
               WHERE business_id=? AND paper_id=? AND part=? AND n=?""",
            (business_id, paper_id, part, n),
        ).fetchone()
        if piece is None:
            raise PaperError(404, "That paper piece is not in this company.")
        return _public_piece(piece)


def w9_vendor_ids(db, business_id: str) -> set[str]:
    try:
        rows = db._all(
            """SELECT vendor_id FROM papers
               WHERE business_id=? AND status='ready' AND w9=1 AND vendor_id!=''""",
            (business_id,),
        )
    except sqlite3.OperationalError:
        return set()
    return {str(row["vendor_id"]) for row in rows}


def replace_wraps(db, business_id: str, rows) -> int:
    """Replace wraps for the papers named here. Caller holds the lock and commits.

    An empty list changes nothing, so a rekey that does not send paper keys
    leaves the ones already stored.
    """
    if not rows:
        return 0
    if not isinstance(rows, list):
        raise PaperError(400, "That paper key is not valid.")
    grouped: dict[str, list] = {}
    for item in rows:
        if not isinstance(item, dict):
            raise PaperError(400, "That paper key is not valid.")
        paper_id = _paper_id(item.get("paper_id"))
        grouped.setdefault(paper_id, []).append(_wrap_item(item))
    applied = 0
    for paper_id, wraps in grouped.items():
        found = db.conn.execute(
            "SELECT id FROM papers WHERE business_id=? AND id=?",
            (business_id, paper_id),
        ).fetchone()
        if found is None:
            raise PaperError(400, "That paper is not in this company.")
        holders = [item[0] for item in wraps]
        if len(set(holders)) != len(holders):
            raise PaperError(400, "That paper key is not valid.")
        db.conn.execute(
            "DELETE FROM paper_wraps WHERE business_id=? AND paper_id=?",
            (business_id, paper_id),
        )
        for holder, iv, wrapped in wraps:
            db.conn.execute(
                """INSERT INTO paper_wraps(business_id, paper_id, holder, iv, wrapped)
                   VALUES(?,?,?,?,?)""",
                (business_id, paper_id, holder, iv, wrapped),
            )
            applied += 1
    return applied


def backup_meta(db, business_id: str) -> list:
    """Paper rows for a backup, without the locked bytes."""
    papers = []
    with db.lock:
        rows = db.conn.execute(
            """SELECT id, drawer_id, status, size, kind, w9, vendor_id, adopted_id,
                      created_at, updated_at, family, version, replaces, deleted_at
               FROM papers WHERE business_id=? AND status IN ('ready', 'older', 'deleted')
               ORDER BY id""",
            (business_id,),
        ).fetchall()
        for row in rows:
            pieces = []
            for piece in _piece_rows(db, business_id, row["id"]):
                pieces.append({
                    "part": piece["part"],
                    "n": int(piece["n"]),
                    "iv": base64.b64encode(piece["iv"]).decode("ascii"),
                    "size": len(piece["ciphertext"] or b""),
                })
            papers.append({
                "id": row["id"],
                "drawer_id": row["drawer_id"],
                "status": row["status"],
                "size": int(row["size"] or 0),
                "kind": row["kind"],
                "w9": int(row["w9"] or 0),
                "vendor_id": row["vendor_id"],
                "adopted_id": row["adopted_id"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
                "family": row["family"] or "",
                "version": int(row["version"] or 1),
                "replaces": row["replaces"] or "",
                "deleted_at": row["deleted_at"] or "",
                "wraps": _wraps_out(db, business_id, row["id"]),
                "pieces": pieces,
            })
    return papers


_STAMP = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")


def _kept_status(value) -> str:
    text = str(value or "")
    if text in {"ready", "older", "deleted"}:
        return text
    return "ready"


def _restore_columns(row: dict) -> tuple:
    """Older backups have no family. A deleted paper with no time starts its 30 days now."""
    status = _kept_status(row.get("status"))
    family = str(row.get("family") or "")
    if family and _ID.fullmatch(family) is None:
        family = ""
    version = row.get("version", 1)
    if isinstance(version, bool) or not isinstance(version, int) or version < 1 or version > 10000:
        version = 1
    replaces = str(row.get("replaces") or "")
    if replaces and _ID.fullmatch(replaces) is None:
        replaces = ""
    deleted_at = str(row.get("deleted_at") or "")
    if _STAMP.fullmatch(deleted_at) is None:
        deleted_at = ""
    if status == "deleted" and not deleted_at:
        deleted_at = _now()
    return status, family, version, replaces, deleted_at


def _insert_restored(db, business_id: str, row: dict, adopted: str) -> str:
    paper_id = _paper_id(row.get("id"))
    status, family, version, replaces, deleted_at = _restore_columns(row)
    size = row.get("size") or 0
    if isinstance(size, bool) or not isinstance(size, int) or size < 0:
        size = 0
    db.conn.execute(
        """INSERT INTO papers(
             business_id, id, drawer_id, status, size, kind, w9, vendor_id, adopted_id,
             created_at, updated_at, family, version, replaces, deleted_at
           ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            business_id, paper_id, str(row.get("drawer_id") or "")[:80],
            status, size, str(row.get("kind") or "")[:12],
            1 if row.get("w9") else 0, str(row.get("vendor_id") or "")[:80], adopted,
            str(row.get("created_at") or _now()), str(row.get("updated_at") or _now()),
            family, version, replaces, deleted_at,
        ),
    )
    return paper_id


def piece_bytes(db, business_id: str, paper_id: str, part: str, n: int) -> bytes:
    with db.lock:
        row = db.conn.execute(
            """SELECT ciphertext FROM paper_pieces
               WHERE business_id=? AND paper_id=? AND part=? AND n=?""",
            (business_id, paper_id, part, int(n)),
        ).fetchone()
    if row is None:
        return b""
    return bytes(row["ciphertext"] or b"")


def clear_company(db, business_id: str) -> None:
    """Caller holds the lock. Does not commit."""
    db.conn.execute("DELETE FROM paper_pieces WHERE business_id=?", (business_id,))
    db.conn.execute("DELETE FROM paper_wraps WHERE business_id=?", (business_id,))
    db.conn.execute("DELETE FROM papers WHERE business_id=?", (business_id,))


def restore_inline(db, business_id: str, papers, id_map=None) -> int:
    """Caller holds the lock and the open transaction. Does not commit."""
    if not isinstance(papers, list):
        return 0
    mapping = id_map or {}
    count = 0
    for row in papers:
        if not isinstance(row, dict):
            continue
        adopted = str(row.get("adopted_id") or "")
        if adopted in mapping:
            adopted = mapping[adopted]
        paper_id = _insert_restored(db, business_id, row, adopted)
        for wrap in row.get("wraps") or []:
            if not isinstance(wrap, dict):
                continue
            holder, iv, wrapped = _wrap_item(wrap)
            db.conn.execute(
                "INSERT INTO paper_wraps(business_id, paper_id, holder, iv, wrapped) VALUES(?,?,?,?,?)",
                (business_id, paper_id, holder, iv, wrapped),
            )
        for piece in row.get("pieces") or []:
            if not isinstance(piece, dict):
                continue
            part = str(piece.get("part") or "")
            if part not in PARTS:
                continue
            n = piece.get("n")
            if isinstance(n, bool) or not isinstance(n, int):
                continue
            cipher = piece.get("ciphertext")
            if not cipher:
                continue
            blob = _b64(cipher, PIECE_MAX)
            iv = _b64(piece.get("iv"), 64)
            db.conn.execute(
                """INSERT INTO paper_pieces(business_id, paper_id, part, n, iv, ciphertext)
                   VALUES(?,?,?,?,?,?)""",
                (business_id, paper_id, part, n, iv, blob),
            )
        count += 1
    return count


def restore_stream(db, business_id: str, path) -> dict:
    """Put papers back from a backup file, one piece at a time. Does not use read_zip."""
    import hashlib
    import json
    import zipfile

    path = Path(path)
    with zipfile.ZipFile(path) as archive:
        names = set(archive.namelist())
        if "papers.json" not in names:
            return {"papers": 0, "pieces": 0}
        loaded = json.loads(archive.read("papers.json"))
        if not isinstance(loaded, dict):
            raise PaperError(400, "That backup is not readable.")
        papers = loaded.get("papers") or []
        if not isinstance(papers, list):
            raise PaperError(400, "That backup is not readable.")
        wanted = str(loaded.get("pieces_sha256") or "")
        digest = hashlib.sha256()
        pieces = 0
        with db.lock:
            try:
                clear_company(db, business_id)
                for row in papers:
                    if not isinstance(row, dict):
                        raise PaperError(400, "That backup is not readable.")
                    paper_id = _insert_restored(
                        db, business_id, row, str(row.get("adopted_id") or "")[:80],
                    )
                    for wrap in row.get("wraps") or []:
                        holder, iv, wrapped = _wrap_item(wrap)
                        db.conn.execute(
                            "INSERT INTO paper_wraps(business_id, paper_id, holder, iv, wrapped) VALUES(?,?,?,?,?)",
                            (business_id, paper_id, holder, iv, wrapped),
                        )
                    for piece in row.get("pieces") or []:
                        if not isinstance(piece, dict):
                            raise PaperError(400, "That backup is not readable.")
                        part = str(piece.get("part") or "")
                        n = piece.get("n")
                        if part not in PARTS or isinstance(n, bool) or not isinstance(n, int):
                            raise PaperError(400, "That backup is not readable.")
                        name = f"paper/{paper_id}/{part}/{n}.bin"
                        if name not in names:
                            raise PaperError(400, "That backup is missing a part.")
                        raw = archive.read(name)
                        if len(raw) > PIECE_MAX:
                            raise PaperError(400, "That paper piece is not valid.")
                        digest.update(raw)
                        iv = _b64(piece.get("iv"), 64)
                        db.conn.execute(
                            """INSERT INTO paper_pieces(business_id, paper_id, part, n, iv, ciphertext)
                               VALUES(?,?,?,?,?,?)""",
                            (business_id, paper_id, part, n, iv, raw),
                        )
                        pieces += 1
                if wanted and wanted != digest.hexdigest():
                    raise PaperError(400, "That backup's manifest does not match its contents.")
                if "drawers" in loaded:
                    clear_drawers(db, business_id)
                    restore_drawers(db, business_id, loaded.get("drawers") or [])
                if "hurry" in loaded or "codes" in loaded:
                    import hurrystore
                    if "hurry" in loaded:
                        hurrystore.clear_hurry(db, business_id)
                        hurrystore.restore_hurry(db, business_id, loaded.get("hurry") or {})
                    if "codes" in loaded:
                        hurrystore.clear_codes(db, business_id)
                        hurrystore.restore_codes(db, business_id, loaded.get("codes") or [])
                db.conn.commit()
            except Exception:
                db.conn.rollback()
                raise
    return {"papers": len(papers), "pieces": pieces}


def _drawer_id(value) -> str:
    text = str(value or "")
    if _DRAWER_ID.fullmatch(text) is None:
        raise PaperError(400, "That drawer is not valid.")
    return text


def _name_bytes(body: dict) -> tuple[bytes, bytes]:
    if not isinstance(body, dict):
        raise PaperError(400, "That drawer is not valid.")
    iv = _b64(body.get("name_iv"), 64)
    blob = _b64(body.get("name_ct"), 4000)
    if len(iv) < 8:
        raise PaperError(400, "That drawer is not valid.")
    return iv, blob


def _require_drawer(db, business_id: str, drawer: str, member_id: str, adding: bool) -> None:
    """Caller holds the lock. A person who cannot open the drawer learns nothing."""
    if not _drawer_open_locked(db, business_id, drawer, member_id, adding):
        raise PaperError(404, "That paper is not in this company.")


def _drawer_open_locked(db, business_id: str, drawer: str, member_id: str, adding: bool) -> bool:
    if not drawer or not member_id:
        return False
    row = db.conn.execute(
        "SELECT mode, everyone FROM drawers WHERE business_id=? AND id=?",
        (business_id, drawer),
    ).fetchone()
    if row is None:
        return False
    wrap = db.conn.execute(
        "SELECT 1 FROM drawer_wraps WHERE business_id=? AND drawer_id=? AND holder=?",
        (business_id, drawer, member_id),
    ).fetchone()
    if wrap is None:
        return False
    if int(row["everyone"] or 0) != 1:
        person = db.conn.execute(
            "SELECT 1 FROM drawer_people WHERE business_id=? AND drawer_id=? AND member_id=?",
            (business_id, drawer, member_id),
        ).fetchone()
        if person is None:
            return False
    if adding and str(row["mode"] or "") != "add":
        return False
    return True


def _pinned_locked(db, business_id: str, paper_id: str, member_id: str) -> bool:
    """A pin is one paper wrap for this person. It does not open the drawer."""
    if not member_id or _HOLDER.fullmatch(member_id) is None:
        return False
    row = db.conn.execute(
        "SELECT 1 FROM paper_wraps WHERE business_id=? AND paper_id=? AND holder=?",
        (business_id, paper_id, member_id),
    ).fetchone()
    return row is not None


def _pinned_ids_locked(db, business_id: str, member_id: str) -> set[str]:
    if not member_id or _HOLDER.fullmatch(member_id) is None:
        return set()
    rows = db.conn.execute(
        "SELECT paper_id FROM paper_wraps WHERE business_id=? AND holder=?",
        (business_id, member_id),
    ).fetchall()
    return {str(row["paper_id"]) for row in rows}


def _may_look_locked(db, business_id: str, paper_id: str, drawer: str, member_id: str, status: str) -> bool:
    if _drawer_open_locked(db, business_id, drawer, member_id, False):
        return True
    return status == "ready" and _pinned_locked(db, business_id, paper_id, member_id)


def _open_ids_locked(db, business_id: str, member_id: str) -> set[str]:
    if not member_id:
        return set()
    rows = db.conn.execute(
        "SELECT id FROM drawers WHERE business_id=? ORDER BY position, id",
        (business_id,),
    ).fetchall()
    return {
        str(row["id"])
        for row in rows
        if _drawer_open_locked(db, business_id, str(row["id"]), member_id, False)
    }


def open_ids(db, business_id: str, member_id: str) -> set[str]:
    try:
        with db.lock:
            return _open_ids_locked(db, business_id, member_id)
    except sqlite3.OperationalError:
        return set()


def _wraps_for(db, business_id: str, drawer_id: str, member_id: str, owner: bool) -> list:
    rows = db.conn.execute(
        "SELECT holder, iv, wrapped FROM drawer_wraps WHERE business_id=? AND drawer_id=? ORDER BY holder",
        (business_id, drawer_id),
    ).fetchall()
    kept = []
    for row in rows:
        holder = str(row["holder"])
        if holder == _OWNER and owner:
            kept.append(row)
        elif holder == member_id:
            kept.append(row)
    return [{
        "holder": str(row["holder"]),
        "iv": base64.b64encode(row["iv"]).decode("ascii"),
        "wrapped": base64.b64encode(row["wrapped"]).decode("ascii"),
    } for row in kept]


def _people_for(db, business_id: str, drawer_id: str) -> list[str]:
    rows = db.conn.execute(
        "SELECT member_id FROM drawer_people WHERE business_id=? AND drawer_id=? ORDER BY member_id",
        (business_id, drawer_id),
    ).fetchall()
    return [str(row["member_id"]) for row in rows]


def list_drawers(db, business_id: str, member_id: str, owner: bool, hr: bool = False) -> dict:
    drawers = []
    with db.lock:
        rows = db.conn.execute(
            """SELECT id, position, mode, everyone, name_iv, name_ct, ask
               FROM drawers WHERE business_id=? ORDER BY position, id""",
            (business_id,),
        ).fetchall()
        for row in rows:
            drawer_id = str(row["id"])
            if not owner and not _drawer_open_locked(db, business_id, drawer_id, member_id, False):
                continue
            drawers.append({
                "id": drawer_id,
                "position": int(row["position"] or 0),
                "mode": str(row["mode"] or "look"),
                "everyone": bool(row["everyone"]),
                "name_iv": base64.b64encode(row["name_iv"]).decode("ascii"),
                "name_ct": base64.b64encode(row["name_ct"]).decode("ascii"),
                "people": _people_for(db, business_id, drawer_id) if (owner or hr) else [],
                "wraps": _wraps_for(db, business_id, drawer_id, member_id, owner),
                "ask": None if row["ask"] is None else (1 if int(row["ask"]) == 1 else 0),
            })
    return {"drawers": drawers}


def _parsed_wraps(items, message: str) -> list:
    if not isinstance(items, list) or not items or len(items) > 80:
        raise PaperError(400, message)
    parsed = [_wrap_item(item) for item in items]
    holders = [item[0] for item in parsed]
    if len(set(holders)) != len(holders) or _OWNER not in holders:
        raise PaperError(400, message)
    return parsed


def create_drawer(db, business_id: str, body: dict) -> dict:
    drawer_id = _drawer_id((body or {}).get("id"))
    name_iv, name_ct = _name_bytes(body)
    parsed = _parsed_wraps((body or {}).get("wraps"), "That drawer key is not valid.")
    ts = _now()
    with db.lock:
        try:
            if db.conn.execute(
                "SELECT id FROM drawers WHERE business_id=? AND id=?",
                (business_id, drawer_id),
            ).fetchone():
                raise PaperError(409, "That drawer already exists.")
            top = db.conn.execute(
                "SELECT COALESCE(MAX(position), -1) AS n FROM drawers WHERE business_id=?",
                (business_id,),
            ).fetchone()
            db.conn.execute(
                """INSERT INTO drawers(
                     business_id, id, position, mode, everyone, name_iv, name_ct, created_at, updated_at
                   ) VALUES(?,?,?, 'look', 0, ?, ?, ?, ?)""",
                (business_id, drawer_id, int(top["n"]) + 1, name_iv, name_ct, ts, ts),
            )
            for holder, iv, wrapped in parsed:
                db.conn.execute(
                    """INSERT INTO drawer_wraps(business_id, drawer_id, holder, iv, wrapped)
                       VALUES(?,?,?,?,?)""",
                    (business_id, drawer_id, holder, iv, wrapped),
                )
            db.conn.commit()
        except Exception:
            db.conn.rollback()
            raise
    return {"ok": True, "id": drawer_id}


def set_drawer_ask(db, business_id: str, drawer_id: str, on: bool) -> dict:
    """The owner chooses which drawer Ask Betty may use. The paper text stays on the device."""
    drawer_id = _drawer_id(drawer_id)
    flag = 1 if on else 0
    with db.lock:
        try:
            row = db.conn.execute(
                "SELECT id FROM drawers WHERE business_id=? AND id=?",
                (business_id, drawer_id),
            ).fetchone()
            if row is None:
                raise PaperError(404, "That drawer is not in this company.")
            db.conn.execute(
                "UPDATE drawers SET ask=?, updated_at=? WHERE business_id=? AND id=?",
                (flag, _now(), business_id, drawer_id),
            )
            db.conn.commit()
        except Exception:
            db.conn.rollback()
            raise
    return {"ok": True, "id": drawer_id, "ask": flag}


def rename_drawer(db, business_id: str, drawer_id: str, body: dict) -> dict:
    drawer_id = _drawer_id(drawer_id)
    name_iv, name_ct = _name_bytes(body)
    with db.lock:
        try:
            row = db.conn.execute(
                "SELECT id FROM drawers WHERE business_id=? AND id=?",
                (business_id, drawer_id),
            ).fetchone()
            if row is None:
                raise PaperError(404, "That drawer is not in this company.")
            db.conn.execute(
                "UPDATE drawers SET name_iv=?, name_ct=?, updated_at=? WHERE business_id=? AND id=?",
                (name_iv, name_ct, _now(), business_id, drawer_id),
            )
            db.conn.commit()
        except Exception:
            db.conn.rollback()
            raise
    return {"ok": True, "id": drawer_id}


def order_drawers(db, business_id: str, ids) -> dict:
    if not isinstance(ids, list) or not ids or len(ids) > 80:
        raise PaperError(400, "Put the drawers in order.")
    cleaned = []
    for item in ids:
        cleaned.append(_drawer_id(item))
    if len(set(cleaned)) != len(cleaned):
        raise PaperError(400, "Put the drawers in order.")
    with db.lock:
        try:
            rows = db.conn.execute(
                "SELECT id FROM drawers WHERE business_id=?",
                (business_id,),
            ).fetchall()
            have = {str(row["id"]) for row in rows}
            if set(cleaned) != have:
                raise PaperError(400, "Put the drawers in order.")
            for position, drawer_id in enumerate(cleaned):
                db.conn.execute(
                    "UPDATE drawers SET position=?, updated_at=? WHERE business_id=? AND id=?",
                    (position, _now(), business_id, drawer_id),
                )
            db.conn.commit()
        except Exception:
            db.conn.rollback()
            raise
    return {"ok": True}


def remove_drawer(db, business_id: str, drawer_id: str) -> dict:
    drawer_id = _drawer_id(drawer_id)
    with db.lock:
        try:
            row = db.conn.execute(
                "SELECT id FROM drawers WHERE business_id=? AND id=?",
                (business_id, drawer_id),
            ).fetchone()
            if row is None:
                raise PaperError(404, "That drawer is not in this company.")
            paper = db.conn.execute(
                """SELECT id FROM papers
                   WHERE business_id=? AND drawer_id=? AND status IN ('open', 'ready') LIMIT 1""",
                (business_id, drawer_id),
            ).fetchone()
            if paper is not None:
                raise PaperError(400, "Move the papers out of this drawer first.")
            db.conn.execute(
                "DELETE FROM drawer_people WHERE business_id=? AND drawer_id=?",
                (business_id, drawer_id),
            )
            db.conn.execute(
                "DELETE FROM drawer_wraps WHERE business_id=? AND drawer_id=?",
                (business_id, drawer_id),
            )
            db.conn.execute(
                "DELETE FROM drawers WHERE business_id=? AND id=?",
                (business_id, drawer_id),
            )
            db.conn.commit()
        except Exception:
            db.conn.rollback()
            raise
    return {"ok": True}


def _active_people(db, business_id: str) -> list:
    return db.conn.execute(
        """SELECT id, role, public_key, status FROM members
           WHERE business_id=? AND status='active'""",
        (business_id,),
    ).fetchall()


def _access_shrinks(db, business_id: str, drawer_id: str, mode: str, everyone: bool, people: list) -> bool:
    row = db.conn.execute(
        "SELECT mode, everyone FROM drawers WHERE business_id=? AND id=?",
        (business_id, drawer_id),
    ).fetchone()
    if row is None:
        return False
    old_mode = str(row["mode"] or "look")
    old_everyone = int(row["everyone"] or 0) == 1
    old_people = set(_people_for(db, business_id, drawer_id))
    if old_mode == "add" and mode != "add":
        return True
    if old_everyone and not everyone:
        return True
    if not old_everyone and not everyone and not old_people <= set(people):
        return True
    if old_everyone and everyone:
        return False
    return False


def drawer_keys(db, business_id: str, drawer_id: str) -> dict:
    drawer_id = _drawer_id(drawer_id)
    with db.lock:
        row = db.conn.execute(
            "SELECT id FROM drawers WHERE business_id=? AND id=?",
            (business_id, drawer_id),
        ).fetchone()
        if row is None:
            raise PaperError(404, "That drawer is not in this company.")
        papers = []
        for paper in db.conn.execute(
            "SELECT id, status FROM papers WHERE business_id=? AND drawer_id=? ORDER BY id",
            (business_id, drawer_id),
        ).fetchall():
            papers.append({
                "id": str(paper["id"]),
                "status": str(paper["status"] or ""),
                "wraps": _wraps_out(db, business_id, str(paper["id"])),
            })
    return {"papers": papers}


def grant_access(db, business_id: str, drawer_id: str, body: dict, wallet: str) -> dict:
    """Add people to a drawer. The owner wrap and the papers stay as they are.

    HR seals the drawer key they already hold. This does not make a new key.
    """
    drawer_id = _drawer_id(drawer_id)
    body = body or {}
    mode = str(body.get("mode") or "")
    if mode not in _MODES:
        raise PaperError(400, "That drawer is not valid.")
    if body.get("everyone") is True:
        raise PaperError(400, "Only an Owner can change this drawer.")
    people = body.get("people") or []
    if not isinstance(people, list) or len(people) > 40:
        raise PaperError(400, "That person is not on the team.")
    cleaned = []
    for person in people:
        member_id = str(person or "")
        if _HOLDER.fullmatch(member_id) is None:
            raise PaperError(400, "That person is not on the team.")
        cleaned.append(member_id)
    if len(set(cleaned)) != len(cleaned):
        raise PaperError(400, "That person is not on the team.")
    posted = body.get("wraps") or []
    if not isinstance(posted, list):
        raise PaperError(400, "That drawer key is not valid.")
    parsed = []
    for item in posted:
        holder, iv, wrapped = _wrap_item(item)
        if holder == _OWNER:
            raise PaperError(400, "That drawer key is not valid.")
        parsed.append((holder, iv, wrapped))
    holders = [item[0] for item in parsed]
    if len(set(holders)) != len(holders):
        raise PaperError(400, "That drawer key is not valid.")
    with db.lock:
        try:
            row = db.conn.execute(
                "SELECT mode, everyone FROM drawers WHERE business_id=? AND id=?",
                (business_id, drawer_id),
            ).fetchone()
            if row is None:
                raise PaperError(404, "That drawer is not in this company.")
            if int(row["everyone"] or 0) == 1 or str(row["mode"] or "look") != mode:
                raise PaperError(400, "Only an Owner can change this drawer.")
            active = {str(person["id"]) for person in _active_people(db, business_id)}
            for member_id in cleaned:
                if member_id not in active:
                    raise PaperError(400, "That person is not on the team.")
            have = set(_people_for(db, business_id, drawer_id))
            if not have <= set(cleaned):
                raise PaperError(400, "Only an Owner can change this drawer.")
            stored = {}
            for item in db.conn.execute(
                "SELECT holder, iv, wrapped FROM drawer_wraps WHERE business_id=? AND drawer_id=?",
                (business_id, drawer_id),
            ).fetchall():
                stored[str(item["holder"])] = item
            if _OWNER not in stored:
                raise PaperError(400, "That drawer key is not valid.")
            posted_for = {item[0] for item in parsed}
            for member_id in cleaned:
                if member_id not in stored and member_id not in posted_for:
                    raise PaperError(400, "That drawer key is not valid.")
            for holder, _iv, _wrapped in parsed:
                if holder not in set(cleaned):
                    raise PaperError(400, "That drawer key is not valid.")
            for member_id in cleaned:
                if member_id in have:
                    continue
                db.conn.execute(
                    "INSERT INTO drawer_people(business_id, drawer_id, member_id) VALUES(?,?,?)",
                    (business_id, drawer_id, member_id),
                )
            for holder, iv, wrapped in parsed:
                if holder in stored:
                    continue
                db.conn.execute(
                    """INSERT INTO drawer_wraps(business_id, drawer_id, holder, iv, wrapped)
                       VALUES(?,?,?,?,?)""",
                    (business_id, drawer_id, holder, iv, wrapped),
                )
            db._insert_activity(business_id, wallet or "", "drawer_access", drawer_id, "", "")
            db.conn.commit()
        except Exception:
            db.conn.rollback()
            raise
    return {"ok": True, "id": drawer_id}


def set_access(db, business_id: str, drawer_id: str, body: dict, wallet: str, on_shrink=None) -> dict:
    """Replace who can open this drawer, and the paper keys, in one transaction.

    An empty paper list is refused while the drawer still has papers, so a
    short request cannot wipe the keys that are already stored.
    """
    drawer_id = _drawer_id(drawer_id)
    body = body or {}
    mode = str(body.get("mode") or "")
    if mode not in _MODES:
        raise PaperError(400, "That drawer is not valid.")
    everyone = body.get("everyone") is True
    people = body.get("people") or []
    if not isinstance(people, list) or len(people) > 40:
        raise PaperError(400, "That person is not on the team.")
    cleaned = []
    for person in people:
        member_id = str(person or "")
        if _HOLDER.fullmatch(member_id) is None:
            raise PaperError(400, "That person is not on the team.")
        cleaned.append(member_id)
    if len(set(cleaned)) != len(cleaned):
        raise PaperError(400, "That person is not on the team.")
    parsed = _parsed_wraps(body.get("wraps"), "That drawer key is not valid.")
    holders = {item[0] for item in parsed}
    paper_rows = body.get("paper_wraps") or []
    if not isinstance(paper_rows, list):
        raise PaperError(400, "That paper key is not valid.")
    with db.lock:
        try:
            row = db.conn.execute(
                "SELECT id FROM drawers WHERE business_id=? AND id=?",
                (business_id, drawer_id),
            ).fetchone()
            if row is None:
                raise PaperError(404, "That drawer is not in this company.")
            active = {str(person["id"]) for person in _active_people(db, business_id)}
            for member_id in cleaned:
                if member_id not in active:
                    raise PaperError(400, "That person is not on the team.")
            if everyone:
                needed = []
                for person in _active_people(db, business_id):
                    if str(person["role"] or "") == "owner":
                        continue
                    if str(person["public_key"] or "").strip():
                        needed.append(str(person["id"]))
                if any(member_id not in holders for member_id in needed):
                    raise PaperError(400, "Seal this drawer for everyone on the team.")
            else:
                if any(member_id not in holders for member_id in cleaned):
                    raise PaperError(400, "That drawer key is not valid.")
                extra = holders - {_OWNER, *cleaned}
                if extra:
                    raise PaperError(400, "That drawer key is not valid.")
            papers = db.conn.execute(
                "SELECT id FROM papers WHERE business_id=? AND drawer_id=? ORDER BY id",
                (business_id, drawer_id),
            ).fetchall()
            wanted = {str(paper["id"]) for paper in papers}
            grouped: dict[str, list] = {}
            for item in paper_rows:
                if not isinstance(item, dict):
                    raise PaperError(400, "That paper key is not valid.")
                paper_id = _paper_id(item.get("paper_id"))
                if paper_id not in wanted:
                    raise PaperError(400, "That paper is not in this drawer.")
                grouped.setdefault(paper_id, []).append(_wrap_item(item))
            if wanted and wanted - set(grouped):
                raise PaperError(400, "Seal every paper in this drawer.")
            if _access_shrinks(db, business_id, drawer_id, mode, everyone, cleaned) and on_shrink:
                on_shrink()
            db.conn.execute(
                "UPDATE drawers SET mode=?, everyone=?, updated_at=? WHERE business_id=? AND id=?",
                (mode, 1 if everyone else 0, _now(), business_id, drawer_id),
            )
            db.conn.execute(
                "DELETE FROM drawer_people WHERE business_id=? AND drawer_id=?",
                (business_id, drawer_id),
            )
            if not everyone:
                for member_id in cleaned:
                    db.conn.execute(
                        "INSERT INTO drawer_people(business_id, drawer_id, member_id) VALUES(?,?,?)",
                        (business_id, drawer_id, member_id),
                    )
            db.conn.execute(
                "DELETE FROM drawer_wraps WHERE business_id=? AND drawer_id=?",
                (business_id, drawer_id),
            )
            for holder, iv, wrapped in parsed:
                db.conn.execute(
                    """INSERT INTO drawer_wraps(business_id, drawer_id, holder, iv, wrapped)
                       VALUES(?,?,?,?,?)""",
                    (business_id, drawer_id, holder, iv, wrapped),
                )
            for paper_id, wraps in grouped.items():
                seen = [item[0] for item in wraps]
                if len(set(seen)) != len(seen):
                    raise PaperError(400, "That paper key is not valid.")
                db.conn.execute(
                    "DELETE FROM paper_wraps WHERE business_id=? AND paper_id=?",
                    (business_id, paper_id),
                )
                for holder, iv, wrapped in wraps:
                    db.conn.execute(
                        """INSERT INTO paper_wraps(business_id, paper_id, holder, iv, wrapped)
                           VALUES(?,?,?,?,?)""",
                        (business_id, paper_id, holder, iv, wrapped),
                    )
            db._insert_activity(business_id, wallet or "", "drawer_access", drawer_id, "", "")
            db.conn.commit()
        except Exception:
            db.conn.rollback()
            raise
    return {"ok": True, "id": drawer_id}


def replace_drawer_wraps(db, business_id: str, rows) -> int:
    """Replace wraps for the drawers named here. Caller holds the lock and commits.

    An empty list changes nothing.
    """
    if not rows:
        return 0
    if not isinstance(rows, list):
        raise PaperError(400, "That drawer key is not valid.")
    grouped: dict[str, list] = {}
    for item in rows:
        if not isinstance(item, dict):
            raise PaperError(400, "That drawer key is not valid.")
        drawer_id = _drawer_id(item.get("drawer_id"))
        grouped.setdefault(drawer_id, []).append(_wrap_item(item))
    applied = 0
    for drawer_id, wraps in grouped.items():
        found = db.conn.execute(
            "SELECT id FROM drawers WHERE business_id=? AND id=?",
            (business_id, drawer_id),
        ).fetchone()
        if found is None:
            raise PaperError(400, "That drawer is not in this company.")
        holders = [item[0] for item in wraps]
        if len(set(holders)) != len(holders) or _OWNER not in holders:
            raise PaperError(400, "That drawer key is not valid.")
        db.conn.execute(
            "DELETE FROM drawer_wraps WHERE business_id=? AND drawer_id=?",
            (business_id, drawer_id),
        )
        for holder, iv, wrapped in wraps:
            db.conn.execute(
                """INSERT INTO drawer_wraps(business_id, drawer_id, holder, iv, wrapped)
                   VALUES(?,?,?,?,?)""",
                (business_id, drawer_id, holder, iv, wrapped),
            )
            applied += 1
    return applied


def backup_drawers(db, business_id: str) -> list:
    drawers = []
    with db.lock:
        rows = db.conn.execute(
            """SELECT id, position, mode, everyone, name_iv, name_ct, created_at, updated_at, ask
               FROM drawers WHERE business_id=? ORDER BY position, id""",
            (business_id,),
        ).fetchall()
        for row in rows:
            drawer_id = str(row["id"])
            wraps = db.conn.execute(
                "SELECT holder, iv, wrapped FROM drawer_wraps WHERE business_id=? AND drawer_id=? ORDER BY holder",
                (business_id, drawer_id),
            ).fetchall()
            drawers.append({
                "id": drawer_id,
                "position": int(row["position"] or 0),
                "mode": str(row["mode"] or "look"),
                "everyone": int(row["everyone"] or 0),
                "name_iv": base64.b64encode(row["name_iv"]).decode("ascii"),
                "name_ct": base64.b64encode(row["name_ct"]).decode("ascii"),
                "people": _people_for(db, business_id, drawer_id),
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
                "wraps": [{
                    "holder": str(item["holder"]),
                    "iv": base64.b64encode(item["iv"]).decode("ascii"),
                    "wrapped": base64.b64encode(item["wrapped"]).decode("ascii"),
                } for item in wraps],
            })
            if row["ask"] is not None:
                drawers[-1]["ask"] = 1 if int(row["ask"]) == 1 else 0
    return drawers


def clear_drawers(db, business_id: str) -> None:
    """Caller holds the lock. Does not commit."""
    db.conn.execute("DELETE FROM drawer_people WHERE business_id=?", (business_id,))
    db.conn.execute("DELETE FROM drawer_wraps WHERE business_id=?", (business_id,))
    db.conn.execute("DELETE FROM drawers WHERE business_id=?", (business_id,))


def restore_drawers(db, business_id: str, drawers) -> int:
    """Caller holds the lock and the open transaction. Does not commit."""
    if not isinstance(drawers, list):
        raise PaperError(400, "That backup is not readable.")
    count = 0
    for row in drawers:
        if not isinstance(row, dict):
            raise PaperError(400, "That backup is not readable.")
        drawer_id = _drawer_id(row.get("id"))
        mode = str(row.get("mode") or "look")
        if mode not in _MODES:
            raise PaperError(400, "That backup is not readable.")
        name_iv = _b64(row.get("name_iv"), 64)
        name_ct = _b64(row.get("name_ct"), 4000)
        if len(name_iv) < 8:
            raise PaperError(400, "That backup is not readable.")
        wraps = row.get("wraps") or []
        parsed = _parsed_wraps(wraps, "That drawer key is not valid.")
        people = row.get("people") or []
        if not isinstance(people, list):
            raise PaperError(400, "That backup is not readable.")
        everyone = 1 if row.get("everyone") else 0
        ask = None
        if "ask" in row:
            raw_ask = row.get("ask")
            if raw_ask in (1, True):
                ask = 1
            elif raw_ask in (0, False):
                ask = 0
            else:
                raise PaperError(400, "That backup is not readable.")
        db.conn.execute(
            """INSERT INTO drawers(
                 business_id, id, position, mode, everyone, name_iv, name_ct, created_at, updated_at, ask
               ) VALUES(?,?,?,?,?,?,?,?,?,?)""",
            (
                business_id, drawer_id, int(row.get("position") or 0), mode, everyone,
                name_iv, name_ct, str(row.get("created_at") or _now()), str(row.get("updated_at") or _now()),
                ask,
            ),
        )
        for holder, iv, wrapped in parsed:
            db.conn.execute(
                "INSERT INTO drawer_wraps(business_id, drawer_id, holder, iv, wrapped) VALUES(?,?,?,?,?)",
                (business_id, drawer_id, holder, iv, wrapped),
            )
        if not everyone:
            for person in people:
                member_id = str(person or "")
                if _HOLDER.fullmatch(member_id) is None:
                    raise PaperError(400, "That backup is not readable.")
                db.conn.execute(
                    "INSERT INTO drawer_people(business_id, drawer_id, member_id) VALUES(?,?,?)",
                    (business_id, drawer_id, member_id),
                )
        count += 1
    return count


def mount(app, box, current, require_terms, require_owner, read_json, check_pin, refuse_hold, is_owner, hr_drawer=None, is_hr=None):
    """Cards and text stay off the sign-in desk. A closed drawer is not sent."""

    def _owner(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        return member

    def _desk(request: Request):
        member = current(request)
        require_terms(member)
        return member

    def _fail(exc: PaperError):
        raise HTTPException(exc.status, exc.message) from None

    def _who(member) -> dict:
        return {"member_id": str(member["id"] or ""), "owner": bool(is_owner(member))}

    def _samples_only() -> None:
        if demopolicy.is_demo(box.mode):
            raise HTTPException(403, "The demo only keeps its sample papers.")

    @app.get("/api/papers/usage")
    def paper_usage(request: Request):
        member = _owner(request)
        return usage(box.db, member["business_id"], box.data_dir)

    @app.get("/api/papers/deleted")
    def paper_deleted(request: Request):
        member = _owner(request)
        return list_deleted(box.db, member["business_id"])

    @app.get("/api/papers/text")
    def paper_text(request: Request):
        member = _desk(request)
        who = _who(member)
        return list_ready(box.db, member["business_id"], "text", **who)

    @app.get("/api/papers")
    def paper_cards(request: Request):
        member = _desk(request)
        who = _who(member)
        return list_ready(box.db, member["business_id"], "card", **who)

    @app.post("/api/papers")
    def paper_start(request: Request):
        _samples_only()
        member = _desk(request)
        who = _who(member)
        try:
            return start(box.db, member["business_id"], read_json(request), box.data_dir, **who)
        except PaperError as exc:
            _fail(exc)

    @app.put("/api/papers/{paper_id}/pieces/{part}/{n}")
    def paper_piece(request: Request, paper_id: str, part: str, n: int):
        _samples_only()
        member = _desk(request)
        who = _who(member)
        try:
            return put_piece(
                box.db, member["business_id"], paper_id, part, n, read_json(request), box.data_dir, **who,
            )
        except PaperError as exc:
            _fail(exc)

    @app.get("/api/papers/{paper_id}/progress")
    def paper_progress(request: Request, paper_id: str):
        member = _desk(request)
        who = _who(member)
        try:
            return progress(box.db, member["business_id"], paper_id, **who)
        except PaperError as exc:
            _fail(exc)

    @app.get("/api/papers/{paper_id}/content")
    def paper_content(request: Request, paper_id: str):
        member = _desk(request)
        who = _who(member)
        part = str(request.query_params.get("piece") or "content")
        raw_n = str(request.query_params.get("n") or "0")
        if not raw_n.isdigit():
            raise HTTPException(400, "That paper piece is not valid.")
        try:
            return one_content(box.db, member["business_id"], paper_id, part, int(raw_n), **who)
        except PaperError as exc:
            _fail(exc)

    @app.post("/api/papers/{paper_id}/finish")
    def paper_finish(request: Request, paper_id: str):
        _samples_only()
        member = _desk(request)
        who = _who(member)
        try:
            return finish(box.db, member["business_id"], paper_id, read_json(request), **who)
        except PaperError as exc:
            _fail(exc)

    @app.post("/api/papers/{paper_id}/move")
    def paper_move(request: Request, paper_id: str):
        _samples_only()
        member = _owner(request)
        try:
            return move_paper(box.db, member["business_id"], paper_id, read_json(request))
        except PaperError as exc:
            _fail(exc)

    @app.put("/api/papers/{paper_id}/card")
    def paper_card(request: Request, paper_id: str):
        _samples_only()
        member = _owner(request)
        try:
            return replace_card(box.db, member["business_id"], paper_id, read_json(request))
        except PaperError as exc:
            _fail(exc)

    @app.put("/api/papers/{paper_id}/text")
    def paper_text_save(request: Request, paper_id: str):
        _samples_only()
        member = _desk(request)
        who = _who(member)
        try:
            return replace_text(box.db, member["business_id"], paper_id, read_json(request), **who)
        except PaperError as exc:
            _fail(exc)

    @app.delete("/api/papers/{paper_id}")
    def paper_delete(request: Request, paper_id: str):
        _samples_only()
        member = _owner(request)
        refuse_hold(member)
        body = read_json(request)
        try:
            status = paper_status(box.db, member["business_id"], paper_id)
            if status == "deleted":
                raise PaperError(404, "That paper is not in this company.")
            if status != "open":
                check_pin(box, member, (body or {}).get("payment_pin"))
            return remove(box.db, member["business_id"], paper_id)
        except PaperError as exc:
            _fail(exc)

    @app.post("/api/papers/{paper_id}/putback")
    def paper_put_back(request: Request, paper_id: str):
        _samples_only()
        member = _owner(request)
        try:
            return put_back(box.db, member["business_id"], paper_id, read_json(request))
        except PaperError as exc:
            _fail(exc)

    @app.post("/api/papers/{paper_id}/current")
    def paper_current(request: Request, paper_id: str):
        _samples_only()
        member = _owner(request)
        try:
            return make_current(box.db, member["business_id"], paper_id, read_json(request))
        except PaperError as exc:
            _fail(exc)

    @app.get("/api/drawers")
    def drawer_list(request: Request):
        member = _desk(request)
        who = _who(member)
        hr = bool(is_hr(member)) if is_hr is not None and not who["owner"] else False
        return list_drawers(box.db, member["business_id"], who["member_id"], who["owner"], hr)

    @app.post("/api/drawers")
    def drawer_create(request: Request):
        member = _owner(request)
        try:
            return create_drawer(box.db, member["business_id"], read_json(request))
        except PaperError as exc:
            _fail(exc)

    @app.post("/api/drawers/order")
    def drawer_order(request: Request):
        member = _owner(request)
        try:
            body = read_json(request)
            return order_drawers(box.db, member["business_id"], (body or {}).get("ids"))
        except PaperError as exc:
            _fail(exc)

    @app.put("/api/drawers/{drawer_id}")
    def drawer_rename(request: Request, drawer_id: str):
        member = _owner(request)
        try:
            return rename_drawer(box.db, member["business_id"], drawer_id, read_json(request))
        except PaperError as exc:
            _fail(exc)

    @app.delete("/api/drawers/{drawer_id}")
    def drawer_remove(request: Request, drawer_id: str):
        member = _owner(request)
        refuse_hold(member)
        try:
            return remove_drawer(box.db, member["business_id"], drawer_id)
        except PaperError as exc:
            _fail(exc)

    @app.get("/api/drawers/{drawer_id}/keys")
    def drawer_key_list(request: Request, drawer_id: str):
        member = _owner(request)
        try:
            return drawer_keys(box.db, member["business_id"], drawer_id)
        except PaperError as exc:
            _fail(exc)

    @app.post("/api/drawers/{drawer_id}/ask")
    def drawer_ask(request: Request, drawer_id: str):
        member = _owner(request)
        body = read_json(request)
        check_pin(box, member, (body or {}).get("payment_pin"))
        try:
            return set_drawer_ask(
                box.db, member["business_id"], drawer_id, (body or {}).get("on") is True,
            )
        except PaperError as exc:
            _fail(exc)

    @app.post("/api/drawers/{drawer_id}/access")
    def drawer_access(request: Request, drawer_id: str):
        member = current(request)
        require_terms(member)
        body = read_json(request)
        if not is_owner(member):
            allowed = hr_drawer(member, drawer_id, body) if hr_drawer is not None else False
            if allowed is not True:
                raise HTTPException(403, "Owner only")
            check_pin(box, member, (body or {}).get("payment_pin"))
            try:
                return grant_access(
                    box.db, member["business_id"], drawer_id, body, str(member["wallet"] or ""),
                )
            except PaperError as exc:
                _fail(exc)
        check_pin(box, member, (body or {}).get("payment_pin"))
        try:
            return set_access(
                box.db, member["business_id"], drawer_id, body, str(member["wallet"] or ""),
                lambda: refuse_hold(member),
            )
        except PaperError as exc:
            _fail(exc)
