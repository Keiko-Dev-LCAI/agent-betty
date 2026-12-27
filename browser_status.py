"""Browser health for /api/health. No secrets in the result."""

from __future__ import annotations

import httpx


def browser_state(url: str, token: str, awake: bool, opener=None) -> str:
    """up, asleep, or down. A missing URL is down. Connection errors while idle are asleep."""
    if not (url or "").strip() or not (token or "").strip():
        return "down"

    def default_open():
        with httpx.Client(timeout=3) as client:
            return client.get(
                url.rstrip("/") + "/health",
                headers={"Authorization": "Bearer " + token},
            )

    try:
        response = (opener or default_open)()
    except Exception:
        return "down" if awake else "asleep"
    code = getattr(response, "status_code", 0)
    if code == 200:
        return "up"
    return "down" if awake else "asleep"
