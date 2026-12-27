"""Receipt hashes and the Lightchain anchor payload. No amounts leave this module for the chain except inside the hash."""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
import threading
import time

PREFIX = b"AGENTBETTY1"
CHAIN_ID = 9200
TX_URL = "https://lightscan.app/tx/"


def receipt_body(fields: dict, salt: bytes) -> dict:
    if not isinstance(salt, (bytes, bytearray)) or len(salt) != 32:
        raise ValueError("A receipt hash needs a 32-byte salt.")
    jobs = fields.get("jobs")
    if jobs in (None, "", "practice"):
        jobs = ["practice"]
    elif isinstance(jobs, str):
        jobs = [jobs]
    return {
        "amount_cents": int(fields["amount_cents"]),
        "bill_id": str(fields["bill_id"]),
        "conf": str(fields["conf"]),
        "date": str(fields["date"]),
        "host": str(fields["host"]),
        "jobs": [str(item) for item in jobs],
        "note": str(fields.get("note") or ""),
        "screenshot_sha256": str(fields.get("screenshot_sha256") or ""),
        "salt": bytes(salt).hex(),
    }


def canonical_bytes(fields: dict, salt: bytes) -> bytes:
    return json.dumps(receipt_body(fields, salt), sort_keys=True, separators=(",", ":")).encode("utf-8")


def receipt_hash(fields: dict, salt: bytes) -> bytes:
    return hashlib.sha256(canonical_bytes(fields, salt)).digest()


def build_tx_data(digest: bytes, job_id: str) -> bytes:
    if len(digest) != 32:
        raise ValueError("The anchor hash must be 32 bytes.")
    job = (job_id or "practice").encode("utf-8")
    if not job or len(job) > 64:
        raise ValueError("The job id does not fit in the anchor.")
    return PREFIX + digest + job


def parse_tx_data(raw: bytes | str) -> tuple[bytes, str]:
    if isinstance(raw, str):
        text = raw[2:] if raw.startswith("0x") else raw
        raw = bytes.fromhex(text)
    if not raw.startswith(PREFIX) or len(raw) < len(PREFIX) + 32:
        raise ValueError("That transaction is not an Agent Betty anchor.")
    digest = raw[len(PREFIX):len(PREFIX) + 32]
    job = raw[len(PREFIX) + 32:].decode("utf-8")
    return digest, job


class AnchorMismatch(ValueError):
    """The two chain sources do not show this receipt."""


def _chain_hash(value) -> str:
    text = str(value or "").strip().lower()
    if text.startswith("0x"):
        text = text[2:]
    return text


def _addr(value) -> str:
    return str(value or "").strip().lower()


def salt_bytes(value) -> bytes:
    raw = str(value or "").strip().lower()
    if raw.startswith("0x"):
        raw = raw[2:]
    try:
        salt = bytes.fromhex(raw)
    except ValueError as exc:
        raise AnchorMismatch("That receipt hash is not valid.") from exc
    if len(salt) != 32:
        raise AnchorMismatch("That receipt hash is not valid.")
    return salt


def fields_for_bill(body: dict, bill_id: str) -> dict:
    """The receipt the chain must commit to. The bill id is the one being saved."""
    if not isinstance(body, dict):
        raise AnchorMismatch("That receipt hash is not valid.")
    amount = body.get("amount_cents")
    if isinstance(amount, bool) or not isinstance(amount, (int, str)):
        raise AnchorMismatch("That receipt hash is not valid.")
    jobs = body.get("jobs")
    if jobs in (None, "", "practice"):
        jobs = ["practice"]
    elif isinstance(jobs, str):
        jobs = [jobs]
    elif isinstance(jobs, list):
        jobs = [str(item) for item in jobs]
    else:
        raise AnchorMismatch("That receipt hash is not valid.")

    def text(key: str) -> str:
        value = body.get(key)
        return "" if value is None else str(value)

    return {
        "amount_cents": amount,
        "bill_id": str(bill_id or ""),
        "conf": text("conf"),
        "date": text("date"),
        "host": text("host"),
        "jobs": jobs,
        "note": text("note"),
        "screenshot_sha256": text("screenshot_sha256"),
    }


def receipt_for_bill(fields: dict, salt: bytes, bill_id: str) -> bytes:
    if str((fields or {}).get("bill_id") or "") != str(bill_id or ""):
        raise AnchorMismatch("That anchor is for a different receipt.")
    try:
        return receipt_hash(fields, salt)
    except (ValueError, TypeError, KeyError) as exc:
        raise AnchorMismatch("That receipt hash is not valid.") from exc


def payment_note(mode: str, ai_mode: str) -> str:
    """The note the paid run already knows. A desk phrase is not copied from the request."""
    if str(mode or "") != "demo":
        return ""
    if str(ai_mode or "") == "live":
        return "Sample payment"
    return "Sample payment, practice AI"


def _shot_hash(shot: str) -> str:
    text = str(shot or "")
    if not text.startswith("iVBOR"):
        return ""
    try:
        raw = base64.b64decode(text, validate=True)
    except (ValueError, TypeError):
        return ""
    return hashlib.sha256(raw).hexdigest()


def seal_receipt(fields: dict, salt: bytes | None = None) -> dict:
    """Hash the receipt the server stored. The caller does not choose the hash."""
    if salt is None:
        salt = secrets.token_bytes(32)
    if not isinstance(salt, (bytes, bytearray)) or len(salt) != 32:
        raise AnchorMismatch("That receipt hash is not valid.")
    bill_id = str((fields or {}).get("bill_id") or "")
    cleaned = fields_for_bill(fields, bill_id)
    digest = receipt_for_bill(cleaned, bytes(salt), bill_id)
    salt_hex = bytes(salt).hex()
    return {
        "fields": cleaned,
        "salt": salt_hex,
        "hash": digest.hex(),
        "inner": {**cleaned, "salt": salt_hex},
        "public": {
            "anchor_salt": salt_hex,
            "anchor_hash": digest.hex(),
            "jobs": list(cleaned["jobs"]),
            "note": cleaned["note"],
            "screenshot_sha256": cleaned["screenshot_sha256"],
        },
    }


def seal_from_payment(bill_id: str, receipt: dict, job: str = "practice", note: str = "") -> dict | None:
    if not isinstance(receipt, dict):
        return None
    try:
        return seal_receipt({
            "amount_cents": receipt.get("amount_cents"),
            "bill_id": bill_id,
            "conf": receipt.get("conf_number") or receipt.get("conf") or "",
            "date": receipt.get("paid_date") or receipt.get("date") or "",
            "host": receipt.get("page_host") or receipt.get("host") or "",
            "jobs": [job or "practice"],
            "note": note,
            "screenshot_sha256": _shot_hash(str(receipt.get("screenshot") or "")),
        })
    except (AnchorMismatch, ValueError, TypeError, KeyError):
        return None


def open_seal(raw: dict, bill_id: str) -> tuple[dict, bytes]:
    if not isinstance(raw, dict):
        raise AnchorMismatch("That bill is not paid.")
    fields = fields_for_bill(raw, bill_id)
    return fields, salt_bytes(raw.get("salt"))


_PROOF_LOCK = threading.Lock()
_PROOFS: dict[str, dict] = {}
PROOF_SECONDS = 1800


def _proof_digest(token: str) -> str:
    return hashlib.sha256(str(token or "").encode()).hexdigest()


def mint_proof(business_id: str, bill_id: str, wallet: str, run_id: str = "") -> str:
    """One confirm PIN. The anchor reuses this proof instead of asking again."""
    token = secrets.token_urlsafe(32)
    with _PROOF_LOCK:
        _PROOFS[_proof_digest(token)] = {
            "business_id": str(business_id or ""),
            "bill_id": str(bill_id or ""),
            "wallet": _addr(wallet),
            "run_id": str(run_id or ""),
            "exp": time.time() + PROOF_SECONDS,
        }
    return token


def peek_proof(token: str, business_id: str, bill_id: str, wallet: str) -> bool:
    with _PROOF_LOCK:
        row = _PROOFS.get(_proof_digest(token))
    if not row or float(row.get("exp") or 0) < time.time():
        return False
    return (
        row.get("business_id") == str(business_id or "")
        and row.get("bill_id") == str(bill_id or "")
        and row.get("wallet") == _addr(wallet)
    )


def consume_proof(token: str) -> None:
    with _PROOF_LOCK:
        _PROOFS.pop(_proof_digest(token), None)


def judge_anchor(tx, receipt, scan, tx_hash: str, receipt_hash: str, sender: str = "") -> bytes:
    """Both sources must show one successful Agent Betty anchor from this wallet."""
    wanted = _chain_hash(tx_hash)
    digest_wanted = _chain_hash(receipt_hash)
    if (
        not isinstance(tx, dict)
        or not isinstance(scan, dict)
        or not isinstance(receipt, dict)
        or len(wanted) != 64
        or _chain_hash(tx.get("hash")) != wanted
        or _chain_hash(scan.get("hash")) != wanted
    ):
        raise AnchorMismatch("That transaction was not found.")
    data = str(tx.get("input") or tx.get("data") or "").strip().lower()
    scan_input = str(scan.get("raw_input") or scan.get("input") or "").strip().lower()
    if not data or data != scan_input:
        raise AnchorMismatch("That transaction was not found.")
    try:
        digest, _job = parse_tx_data(data)
    except (ValueError, UnicodeDecodeError) as exc:
        raise AnchorMismatch("That transaction is not an Agent Betty anchor.") from exc
    if len(digest_wanted) != 64 or digest.hex() != digest_wanted:
        raise AnchorMismatch("That anchor is for a different receipt.")
    if str(receipt.get("status") or "") not in {"0x1", "1"}:
        raise AnchorMismatch("The transaction did not succeed.")
    sender_addr = _addr(sender)
    tx_from = _addr(tx.get("from"))
    scan_from = _addr(scan.get("from"))
    if not sender_addr or not tx_from or tx_from != sender_addr or scan_from != tx_from:
        raise AnchorMismatch("That anchor did not come from your wallet.")
    return digest


def _leaf(data: bytes) -> bytes:
    return hashlib.sha256(b"\x00" + data).digest()


def _node(left: bytes, right: bytes) -> bytes:
    return hashlib.sha256(b"\x01" + left + right).digest()


def merkle_root(leaves: list[bytes]) -> bytes:
    if not leaves:
        raise ValueError("A batch needs at least one receipt.")
    level = [_leaf(leaf) for leaf in leaves]
    while len(level) > 1:
        if len(level) % 2 == 1:
            level.append(level[-1])
        level = [_node(level[i], level[i + 1]) for i in range(0, len(level), 2)]
    return level[0]


def merkle_proof(leaves: list[bytes], index: int) -> list[dict]:
    if index < 0 or index >= len(leaves):
        raise ValueError("That receipt is not in the batch.")
    level = [_leaf(leaf) for leaf in leaves]
    proof = []
    cursor = index
    while len(level) > 1:
        if len(level) % 2 == 1:
            level.append(level[-1])
        side = "left" if cursor % 2 == 1 else "right"
        proof.append({"side": side, "hash": level[cursor ^ 1].hex()})
        cursor //= 2
        level = [_node(level[i], level[i + 1]) for i in range(0, len(level), 2)]
    return proof


def verify_proof(leaf: bytes, proof: list[dict], root: bytes) -> bool:
    acc = _leaf(leaf)
    for step in proof:
        other = bytes.fromhex(step["hash"])
        if step.get("side") == "left":
            acc = _node(other, acc)
        else:
            acc = _node(acc, other)
    return acc == root


def tx_url(tx_hash: str) -> str:
    return TX_URL + tx_hash
