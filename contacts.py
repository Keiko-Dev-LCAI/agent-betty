"""Contact entries the browser may send with one run. The server never stores them."""

from __future__ import annotations

from shapes import secret_shape

_FIELDS = ("name", "phone", "email", "site")


def notes_blocked(text: str) -> bool:
    return secret_shape(text)


def clean_contact(raw) -> dict:
    """One contact card: name, phone, email, and site. Notes and secrets stay out."""
    if not isinstance(raw, dict):
        return {}
    out = {}
    for key in _FIELDS:
        value = str(raw.get(key) or "").replace("\n", " ").strip()
        if value:
            out[key] = value[:200]
    return out
