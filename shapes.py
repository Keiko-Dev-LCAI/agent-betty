"""Secret shapes. A word such as password is not a secret. A number shape is."""

from __future__ import annotations

import re

_IBAN = re.compile(r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}")
_IBAN_SPACED = re.compile(r"[A-Za-z]{2}\d{2}(?:[ \-][A-Za-z0-9]{1,4}){3,10}")
_IBAN_TOKEN = re.compile(r"[A-Za-z0-9]{15,34}")
_SSN = re.compile(r"\d{3}-\d{2}-\d{4}")
_EIN = re.compile(r"\d{2}-\d{7}")
_RUN = re.compile(r"\d(?:[ \-]?\d){12,}")


def _iban(raw: str) -> bool:
    for match in _IBAN_SPACED.finditer(raw):
        compact = re.sub(r"[^A-Za-z0-9]", "", match.group(0)).upper()
        if _IBAN.fullmatch(compact):
            return True
    for token in _IBAN_TOKEN.findall(raw):
        if _IBAN.fullmatch(token.upper()):
            return True
    return False


def secret_shape(text: str) -> bool:
    """True for an IBAN, a dashed tax id, or a run of 13 or more digits."""
    raw = str(text or "")
    if _iban(raw) or _SSN.search(raw) or _EIN.search(raw):
        return True
    for run in _RUN.findall(raw):
        if len(re.sub(r"\D", "", run)) >= 13:
            return True
    return False
