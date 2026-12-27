"""Append-only hash chain for the activity log. Details stay ciphertext.

v1 is the original join. It stays so rows already stored still verify.
v2 is canonical JSON of every stored column except id and entry_hash.
"""

from __future__ import annotations

import hashlib
import json

GENESIS = "GENESIS"


def entry_hash(prev: str, ts: str, wallet: str, action: str, target: str, details_ct: str, rev: str = "") -> str:
    """v1. A newline in a field can collide, and promise is not covered."""
    parts = [
        prev or GENESIS,
        ts or "",
        (wallet or "").lower(),
        action or "",
        target or "",
        details_ct or "",
    ]
    if rev:
        parts.append(str(rev))
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()


def entry_hash_v2(
    business_id: str,
    ts: str,
    wallet: str,
    action: str,
    target: str,
    prev: str,
    details_iv: str = "",
    details_ct: str = "",
    rev: str = "",
    promise: str = "",
) -> str:
    """v2. One object, sorted keys, promise and details_iv included."""
    body = {
        "v": 2,
        "business_id": str(business_id or ""),
        "ts": str(ts or ""),
        "wallet": str(wallet or "").lower(),
        "action": str(action or ""),
        "target": str(target or ""),
        "prev_hash": prev or GENESIS,
        "details_iv": str(details_iv or ""),
        "details_ct": str(details_ct or ""),
        "rev": str(rev or ""),
        "promise": str(promise or ""),
    }
    raw = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _row_v2(row: dict, prev: str) -> str:
    return entry_hash_v2(
        row.get("business_id") or "",
        row.get("ts") or "",
        row.get("wallet") or "",
        row.get("action") or "",
        row.get("target") or "",
        prev,
        row.get("details_iv") or "",
        row.get("details_ct") or "",
        str(row.get("rev") or ""),
        row.get("promise") or "",
    )


def _row_v1(row: dict, prev: str) -> str:
    return entry_hash(
        prev,
        row.get("ts") or "",
        row.get("wallet") or "",
        row.get("action") or "",
        row.get("target") or "",
        row.get("details_ct") or "",
        str(row.get("rev") or ""),
    )


def verify_chain(rows: list[dict]) -> bool:
    """Accept a stored v2 hash, or a stored v1 hash. A changed promise on a v2 row matches neither."""
    prev = GENESIS
    for row in rows:
        stored_prev = row.get("prev_hash") or ""
        if stored_prev != prev:
            return False
        stored = row.get("entry_hash") or ""
        if stored == _row_v2(row, prev) or stored == _row_v1(row, prev):
            prev = stored
            continue
        return False
    return True
