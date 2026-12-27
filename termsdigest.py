"""Keyed digest of a bill's pay terms. The server stores the digest, not the words.

The browser derives the HMAC key from the business vault key. This module is the
same bytes the browser uses, so a test can stand in for that browser. The server
never calls it: it does not hold the vault key.
"""

from __future__ import annotations

import hashlib
import hmac
import re
import unicodedata

from hosts import page_host

_SALT = b"AgentBetty.hkdf.v1"
_INFO = b"betty-bill-terms-v1"


def invoice_key(value) -> str:
    """Letters and digits, upper case. The same rule as the browser."""
    return re.sub(r"[^A-Za-z0-9]", "", str(value or "")).upper()


def collapse(value) -> str:
    return " ".join(unicodedata.normalize("NFC", str(value or "")).split())


def account_fingerprint(account) -> str:
    raw = "".join(str(account or "").split())
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def canonical(payee, invoice, site, account) -> str:
    return "\n".join([
        "v1",
        collapse(payee),
        invoice_key(invoice),
        page_host(site),
        account_fingerprint(account),
    ])


def hkdf_sha256(ikm: bytes, salt: bytes, info: bytes, length: int = 32) -> bytes:
    """RFC 5869. Matches WebCrypto HKDF with SHA-256."""
    if not isinstance(ikm, (bytes, bytearray)):
        raise TypeError("vault key")
    if not salt:
        salt = b"\x00" * 32
    prk = hmac.new(salt, bytes(ikm), hashlib.sha256).digest()
    out = b""
    block = b""
    counter = 1
    while len(out) < length:
        block = hmac.new(prk, block + info + bytes([counter]), hashlib.sha256).digest()
        out += block
        counter += 1
    return out[:length]


def terms_key(vault_raw: bytes) -> bytes:
    return hkdf_sha256(vault_raw, _SALT, _INFO, 32)


def terms_digest(vault_raw: bytes, payee, invoice, site, account) -> str:
    key = terms_key(vault_raw)
    material = canonical(payee, invoice, site, account).encode("utf-8")
    return hmac.new(key, material, hashlib.sha256).hexdigest()


def paid_terms_key(vendor_id, invoice, amount_cents) -> str:
    """One payment identity: vendor, normalized invoice, and amount.

    The invoice spelling is not stored. Case and separators already collapse
    in invoice_key, so two bills that differ only there share this key.
    """
    vendor = " ".join(str(vendor_id or "").split())
    key = invoice_key(invoice)
    if isinstance(amount_cents, bool):
        return ""
    try:
        cents = int(amount_cents)
    except (TypeError, ValueError):
        return ""
    if not vendor or not key or cents < 0:
        return ""
    raw = "\n".join(["v1", vendor, key, str(cents)]).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()
