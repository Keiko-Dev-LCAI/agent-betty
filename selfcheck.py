"""The nightly self-check. It stores one line and no bill text.

Calendar sync stays off until that setting exists. A desktop calendar keeps
using an .ics file or the shared link.
"""

from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HOSTS = ("https://cloudflare.com/", "https://www.google.com/")
SKEW_LIMIT = 60


def _connect(path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path), timeout=5, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


def _ensure(conn: sqlite3.Connection) -> None:
    conn.execute(
        """CREATE TABLE IF NOT EXISTS self_checks (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            at TEXT NOT NULL,
            ok INTEGER NOT NULL,
            note TEXT NOT NULL
        )"""
    )


def clock_gap(now: datetime, headers: list[str]) -> int | None:
    """Seconds between this clock and the further HTTP Date. None when a header is missing."""
    if now.tzinfo is None or len(headers) < 2:
        return None
    gaps = []
    for header in headers[:2]:
        try:
            parsed = parsedate_to_datetime(str(header or ""))
        except (TypeError, ValueError, IndexError):
            return None
        if parsed is None:
            return None
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        gaps.append(abs((parsed - now).total_seconds()))
    return int(max(gaps))


def dst_changes(zone_name: str, start: date, days: int = 14) -> list[str]:
    """Civil dates in this window whose noon offset differs from the day before."""
    try:
        place = ZoneInfo(str(zone_name or ""))
    except Exception:
        return []
    found = []
    for offset in range(max(0, int(days))):
        day = start + timedelta(days=offset)
        nxt = day + timedelta(days=1)
        before = datetime(day.year, day.month, day.day, 12, tzinfo=place).utcoffset()
        after = datetime(nxt.year, nxt.month, nxt.day, 12, tzinfo=place).utcoffset()
        if before != after:
            found.append(nxt.isoformat())
    return found


def judge(now: datetime, headers: list[str]) -> dict:
    """The clock result. Sync stays off in this part."""
    gap = clock_gap(now, headers)
    ok = gap is not None and gap <= SKEW_LIMIT
    note = "ok sync off" if ok else "clock sync off"
    return {"ok": ok, "skew": gap if gap is not None else -1, "note": note}


def save_result(path, at: str, ok: bool, note: str) -> None:
    conn = _connect(path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        _ensure(conn)
        conn.execute(
            """INSERT INTO self_checks(id, at, ok, note) VALUES(1, ?, ?, ?)
               ON CONFLICT(id) DO UPDATE SET at=excluded.at, ok=excluded.ok, note=excluded.note""",
            (str(at)[:40], 1 if ok else 0, str(note or "")[:80]),
        )
        conn.execute("COMMIT")
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        raise
    finally:
        conn.close()


def last_public(path) -> dict:
    """The line admin health shows. No host names and no bill text."""
    conn = _connect(path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        _ensure(conn)
        row = conn.execute("SELECT at, ok, note FROM self_checks WHERE id=1").fetchone()
        conn.execute("COMMIT")
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        raise
    finally:
        conn.close()
    if row is None:
        return {"ran": False, "ok": False, "at": "", "note": ""}
    return {"ran": True, "ok": bool(row["ok"]), "at": str(row["at"]), "note": str(row["note"])}


def fetch_dates(mode: str) -> list[str]:
    """Date headers from two public hosts. A refusal becomes a blank header."""
    import outbound

    found = []
    for url in HOSTS:
        try:
            response = outbound.send("HEAD", url, timeout=5, max_bytes=2048, mode=mode or "hosted")
            found.append(str(response.headers.get("date") or ""))
        except Exception:
            found.append("")
    return found
