"""The browser token shared by the app and Betty's browser.

An empty token is written once into the data volume. The next start reads that file.
"""

from __future__ import annotations

import os
import secrets
from pathlib import Path


def ensure_browser_token(env: dict | None = None, path: str | None = None) -> str:
    source = os.environ if env is None else env
    current = str(source.get("BROWSER_TOKEN") or "").strip()
    if current:
        return current
    file = Path(path or source.get("BROWSER_TOKEN_FILE") or "/data/browser.token")
    if file.is_file():
        saved = file.read_text(encoding="utf-8").strip()
        if saved:
            return saved
    token = secrets.token_urlsafe(32)
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(token, encoding="utf-8")
    file.chmod(0o600)
    return token
