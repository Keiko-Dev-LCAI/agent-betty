"""Deterministic chain identifiers for tests.

These are not accounts and not transactions. No test reads a real chain.
"""

from __future__ import annotations

import hashlib

from eth_hash.auto import keccak


def fake_address(seed: str) -> str:
    """A checksummed address. The same seed always returns the same address."""
    raw = hashlib.sha256(b"agentbetty-address\0" + str(seed).encode()).digest()[:20]
    body = raw.hex()
    hashed = keccak(body.encode()).hex()
    chars = []
    for char, nibble in zip(body, hashed):
        chars.append(char.upper() if char.isalpha() and int(nibble, 16) >= 8 else char)
    return "0x" + "".join(chars)


def fake_tx(seed: str) -> str:
    """A 32-byte hex id. The same seed always returns the same id."""
    return "0x" + hashlib.sha256(b"agentbetty-tx\0" + str(seed).encode()).hexdigest()
