"""Mark facts in a post the owner did not give Betty.

The practice feed lives inside the app. This file does not connect to X,
Facebook, or Instagram, and it does not follow instructions in the post.
"""

from __future__ import annotations

import hashlib
import re

CHECK = "Check this: it isn't in what you told Betty."
READY = "Practice. Nothing is posted yet."
COPY = "Copy this text. Nothing was posted."
FEED = "It's on the practice feed. Nothing was posted to X."
SAID = "You said you posted it. Betty did not post it."
AGAIN = "That post was already sent. Nothing was posted again."
STARTED = "That post was already started. Nothing was posted again."
REFUSED = "Nothing was posted."
CHANGED = "That draft changed. Nothing was posted."
NEED = "Type the post."
PLACES = ("x", "facebook", "instagram")

_MONTH = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
)
_PRICE = re.compile(r"\$\d+(?:,\d{3})*(?:\.\d{2})?")
_DATE = re.compile(
    rf"\b(?:\d{{4}}-\d{{2}}-\d{{2}}|\d{{1,2}}/\d{{1,2}}/\d{{2,4}}|{_MONTH}\s+\d{{1,2}})\b",
    re.I,
)
_AT = re.compile(r"(?<![\w.])@[A-Za-z0-9_]{1,30}")
_LINK = re.compile(r"(?:https?://|www\.)[^\s<>\"]+", re.I)
_NUMBER = re.compile(r"(?<![\d.])\d+(?:\.\d+)?(?!\d)")
_PATTERNS = (
    ("price", _PRICE),
    ("date", _DATE),
    ("at", _AT),
    ("link", _LINK),
    ("number", _NUMBER),
)


def draft_key(place: str, text: str) -> str:
    raw = f"{place}\n{text}".encode()
    return hashlib.sha256(raw).hexdigest()


def unknown(text: str, given: str) -> list[str]:
    """Tokens in the post that are not in what the owner gave Betty."""
    source = str(text or "")
    have = str(given or "")
    found = []
    seen = set()
    covered = []
    for kind, pattern in _PATTERNS:
        known = {item.rstrip(".,);") for item in pattern.findall(have)}
        for match in pattern.finditer(source):
            if any(start < match.end() and match.start() < end for start, end in covered):
                continue
            covered.append((match.start(), match.end()))
            token = match.group(0).rstrip(".,);")
            if not token or token in seen or token in known:
                continue
            seen.add(token)
            found.append(token)
            if len(found) >= 20:
                return found
    return found
