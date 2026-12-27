"""Outlook and Google stay off until a company connects them.

A desktop calendar stays on an .ics file or the shared link. Tokens use the
same server seal as an invoice, with a different label, so the two never open
each other. The live clients are imported and then not called.
"""

from __future__ import annotations

import base64
import hashlib
import os
import re
import sqlite3

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

PROVIDERS = ("outlook", "google")
ENV_IDS = {
    "outlook": "BETTY_OUTLOOK_CLIENT_ID",
    "google": "BETTY_GOOGLE_CLIENT_ID",
}
OFF = "That calendar stays off until this company connects it."
CONNECT = "Connect this calendar in Settings."
NOTE_REMOTE = "A newer calendar change replaced this item."
NOTE_LOCAL = "This change is newer. The calendar copy was not kept."
NOTE_TIE = "Both copies changed together. This one was kept."
DESKTOP_LIMIT = (
    "A desktop calendar stays on an .ics file or the shared link. "
    "Outlook and Google stay off until this company connects them."
)
_SEAL = b"agentbetty-calendar-token-v1"
_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._@#-]{0,119}$")
_TOKEN = re.compile(r"^[A-Za-z0-9._~+/-]+=*$")
_FIELDS = ("title", "date", "start")


class SyncOff(Exception):
    """The live calendar call is not available. Nothing was sent."""

    def __init__(self) -> None:
        super().__init__(OFF)


def client_id(provider: str) -> str:
    name = ENV_IDS.get(provider, "")
    if not name:
        return ""
    return os.environ.get(name, "").strip()


def enable_refusal(provider: str) -> str:
    """Empty when this company may turn the provider on."""
    if provider not in PROVIDERS:
        return "That calendar is not available."
    if not client_id(provider):
        return OFF
    return ""


def library_versions() -> tuple[str, str]:
    """Import both pinned clients. This does not call Outlook or Google."""
    import importlib.metadata as meta
    from msgraph import GraphServiceClient
    from googleapiclient.discovery import build

    if GraphServiceClient is None or not callable(build):
        raise SyncOff()
    return meta.version("msgraph-sdk"), meta.version("google-api-python-client")


def exchange(provider: str, code: str) -> str:
    """Turn an OAuth code into a token. The live exchange stays off."""
    _ = (provider, code)
    raise SyncOff()


def pull_remote(provider: str, token: str, picked: list) -> dict:
    """Read the remote calendars. Tests replace this. The default sends nothing."""
    _ = (provider, token, picked)
    library_versions()
    raise SyncOff()


def _key(secret: str, business_id: str) -> bytes:
    return hashlib.sha256(
        _SEAL + b"\0" + str(secret or "").encode() + b"\0" + str(business_id or "").encode()
    ).digest()


def seal_token(secret: str, business_id: str, token: str) -> tuple[str, str]:
    iv = os.urandom(12)
    ct = AESGCM(_key(secret, business_id)).encrypt(
        iv, token.encode("utf-8"), str(business_id or "").encode()
    )
    return base64.b64encode(iv).decode(), base64.b64encode(ct).decode()


def open_token(secret: str, business_id: str, iv_b64: str, ct_b64: str) -> str:
    try:
        plain = AESGCM(_key(secret, business_id)).decrypt(
            base64.b64decode(iv_b64),
            base64.b64decode(ct_b64),
            str(business_id or "").encode(),
        )
        text = plain.decode("utf-8")
    except (InvalidTag, ValueError, UnicodeError, TypeError):
        return ""
    return text if token_ok(text) else ""


def token_ok(token: str) -> bool:
    text = str(token or "")
    return 8 <= len(text) <= 4000 and bool(_TOKEN.fullmatch(text))


def clean_ids(value) -> list[str]:
    if not isinstance(value, list):
        return []
    out = []
    for item in value:
        text = str(item or "").strip()
        if _ID.fullmatch(text) and text not in out:
            out.append(text)
        if len(out) == 20:
            break
    return out


def _connect(path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path), timeout=5, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


def _ensure(conn: sqlite3.Connection) -> None:
    conn.execute(
        """CREATE TABLE IF NOT EXISTS calendar_tokens (
            business_id TEXT NOT NULL,
            provider TEXT NOT NULL,
            iv TEXT NOT NULL,
            ct TEXT NOT NULL,
            PRIMARY KEY (business_id, provider)
        )"""
    )


def _finish(conn: sqlite3.Connection, work) -> object:
    try:
        conn.execute("BEGIN IMMEDIATE")
        _ensure(conn)
        result = work(conn)
        conn.execute("COMMIT")
        return result
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        raise
    finally:
        conn.close()


def save_token(path, secret: str, business_id: str, provider: str, token: str) -> None:
    if provider not in PROVIDERS or not token_ok(token):
        raise ValueError(OFF)
    iv, ct = seal_token(secret, business_id, token)

    def work(conn):
        conn.execute(
            """INSERT INTO calendar_tokens(business_id, provider, iv, ct)
               VALUES(?, ?, ?, ?)
               ON CONFLICT(business_id, provider) DO UPDATE SET iv=excluded.iv, ct=excluded.ct""",
            (str(business_id), provider, iv, ct),
        )

    _finish(_connect(path), work)


def revoke_token(path, business_id: str, provider: str) -> None:
    if provider not in PROVIDERS:
        return

    def work(conn):
        conn.execute(
            "DELETE FROM calendar_tokens WHERE business_id=? AND provider=?",
            (str(business_id), provider),
        )

    _finish(_connect(path), work)


def has_token(path, business_id: str, provider: str) -> bool:
    if provider not in PROVIDERS:
        return False

    def work(conn):
        row = conn.execute(
            "SELECT 1 AS n FROM calendar_tokens WHERE business_id=? AND provider=?",
            (str(business_id), provider),
        ).fetchone()
        return row is not None

    return bool(_finish(_connect(path), work))


def open_token_row(path, secret: str, business_id: str, provider: str) -> str:
    if provider not in PROVIDERS:
        return ""

    def work(conn):
        return conn.execute(
            "SELECT iv, ct FROM calendar_tokens WHERE business_id=? AND provider=?",
            (str(business_id), provider),
        ).fetchone()

    row = _finish(_connect(path), work)
    if row is None:
        return ""
    text = open_token(secret, business_id, row["iv"], row["ct"])
    if not text:
        revoke_token(path, business_id, provider)
    return text


def public_state(raw: dict, path, business_id: str) -> dict:
    """What the desk may show. No token."""
    state = {}
    for provider in PROVIDERS:
        allowed = enable_refusal(provider) == ""
        state[provider] = raw.get(f"sync_{provider}") is True and allowed
        state[f"{provider}_connected"] = has_token(path, business_id, provider)
        state[f"picked_{provider}"] = clean_ids(raw.get(f"picked_{provider}"))
    return state


def _stamp(row: dict) -> int:
    try:
        value = int(row.get("updated") or 0)
    except (TypeError, ValueError):
        return 0
    if value < 0:
        return 0
    return value


def _item(row: dict) -> dict:
    made = str(row.get("made_by") or "")
    if made != "betty":
        made = ""
    return {
        "id": str(row.get("id") or "")[:80],
        "remote_id": str(row.get("remote_id") or "")[:120],
        "calendar_id": str(row.get("calendar_id") or "")[:120],
        "title": str(row.get("title") or "")[:80],
        "date": str(row.get("date") or "")[:10],
        "start": str(row.get("start") or "")[:8],
        "updated": _stamp(row),
        "made_by": made,
        "marked": row.get("marked") is True,
        "sync_note": str(row.get("sync_note") or "")[:120],
    }


def _changed(left: dict, right: dict) -> bool:
    return any(str(left.get(key) or "") != str(right.get(key) or "") for key in _FIELDS)


def may_write(row: dict) -> bool:
    return row.get("made_by") == "betty" or row.get("marked") is True


def merge_pair(local: dict, remote: dict) -> dict:
    """Newest change wins. The shown item carries a note when a field differs."""
    out = dict(local)
    if not _changed(local, remote):
        out["updated"] = max(_stamp(local), _stamp(remote))
        out["sync_note"] = ""
        return out
    if _stamp(remote) > _stamp(local):
        for key in _FIELDS:
            out[key] = remote.get(key) or ""
        if remote.get("calendar_id"):
            out["calendar_id"] = remote["calendar_id"]
        out["updated"] = _stamp(remote)
        out["sync_note"] = NOTE_REMOTE
        return out
    if _stamp(local) > _stamp(remote):
        out["sync_note"] = NOTE_LOCAL
        return out
    out["sync_note"] = NOTE_TIE
    return out


def apply(local, remote, picked) -> dict:
    """Read picked calendars. Write back only Betty's events and marked events."""
    want = set(clean_ids(picked if isinstance(picked, list) else []))
    rows = [_item(row) for row in (local or []) if isinstance(row, dict)][:400]
    if not want:
        return {"events": rows, "write_back": []}
    by_id = {}
    for row in rows:
        if row["remote_id"] and row["remote_id"] not in by_id:
            by_id[row["remote_id"]] = row
    seen = set()
    incoming = []
    for raw in (remote or [])[:400]:
        if not isinstance(raw, dict):
            continue
        item = _item(raw)
        if not item["remote_id"] or item["calendar_id"] not in want or item["remote_id"] in seen:
            continue
        seen.add(item["remote_id"])
        held = by_id.get(item["remote_id"])
        if held is not None:
            merged = merge_pair(dict(held), item)
            held.clear()
            held.update(merged)
            continue
        item["made_by"] = ""
        item["marked"] = False
        item["sync_note"] = ""
        incoming.append(item)
    events = rows + incoming
    write = [dict(row) for row in events if may_write(row) and row["calendar_id"] in want]
    return {"events": events, "write_back": write}


def calendar_choices(reply: dict) -> list[dict]:
    """Id and name only. Events stay out of this list."""
    rows = reply.get("calendars") if isinstance(reply, dict) else None
    if not isinstance(rows, list):
        return []
    out = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        cid = str(row.get("id") or "").strip()
        if not _ID.fullmatch(cid):
            continue
        name = " ".join(str(row.get("name") or cid).split())[:80]
        out.append({"id": cid, "name": name or cid})
        if len(out) == 20:
            break
    return out
