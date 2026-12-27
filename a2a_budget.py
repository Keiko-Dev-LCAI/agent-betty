"""Refuse an oversized agent message before the A2A library reads it."""

from __future__ import annotations

import asyncio
import json
import time

import cpuwork

# A 1.9 MB invoice still fits. A 40 MB body and sixty 1.5 MB parts do not.
BODY_MAX = 6 * 1024 * 1024
PART_MAX = 16
# Silence ends the read. A body that keeps arriving may use time in
# proportion to the allowed size, and never longer than the upper end,
# so a drip cannot hold a place for ever. Empty pieces still stop here.
BODY_IDLE_S = 12.0
BODY_SLOW_BPS = 8 * 1024
BODY_TOTAL_MAX_S = 180.0


def body_total_s(cap: int) -> float:
    pace = BODY_SLOW_BPS if BODY_SLOW_BPS > 0 else 1
    paced = max(int(cap), 1) / pace
    if paced > BODY_TOTAL_MAX_S:
        return float(BODY_TOTAL_MAX_S)
    return float(paced)


class BodyStopped(Exception):
    def __init__(self, kind: str):
        self.kind = kind


def _content_length(scope) -> int | None:
    for name, value in scope.get("headers") or []:
        if name.lower() == b"content-length":
            try:
                return int(value)
            except ValueError:
                return None
    return None


def _part_count(body: bytes) -> int:
    try:
        data = json.loads(body)
    except (UnicodeError, json.JSONDecodeError, ValueError):
        return 0
    if not isinstance(data, dict):
        return 0
    params = data.get("params") or {}
    if not isinstance(params, dict):
        return 0
    message = params.get("message") or {}
    if not isinstance(message, dict):
        return 0
    parts = message.get("parts") or []
    if not isinstance(parts, list):
        return 0
    return len(parts)


async def _tell(send, status: int, detail: str) -> None:
    payload = json.dumps({"detail": detail}).encode()
    await send({
        "type": "http.response.start",
        "status": status,
        "headers": [
            (b"content-type", b"application/json"),
            (b"content-length", str(len(payload)).encode()),
        ],
    })
    await send({"type": "http.response.body", "body": payload, "more_body": False})


async def _reject(send) -> None:
    await _tell(send, 413, "That message is too big.")


async def read_http_body(receive, cap: int) -> bytes | None:
    """Read one request body. None means it is over the cap.

    A disconnect ends the read. Any other message that is not the body
    ends it too, so a message that comes back at once cannot spin the loop.
    """
    parts = []
    total = 0
    empty_run = 0
    started = time.monotonic()
    allowed = body_total_s(cap)
    while True:
        if time.monotonic() - started > allowed:
            raise BodyStopped("slow")
        try:
            message = await asyncio.wait_for(receive(), BODY_IDLE_S)
        except TimeoutError:
            raise BodyStopped("slow")
        if message.get("type") != "http.request":
            raise BodyStopped("gone")
        piece = message.get("body") or b""
        if piece:
            empty_run = 0
        elif message.get("more_body", False):
            empty_run += 1
            if empty_run > 5:
                raise BodyStopped("slow")
        total += len(piece)
        if total > cap:
            return None
        if piece:
            parts.append(piece)
        if not message.get("more_body", False):
            return b"".join(parts)


def replay_http(receive, body: bytes):
    """Hand the body over once, then the real receive, including disconnect."""
    sent = False

    async def replay():
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}
        return await receive()

    return replay


class BodyBudget:
    """ASGI gate for /a2a only. Other paths are untouched."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http" or not str(scope.get("path") or "").startswith("/a2a"):
            await self.app(scope, receive, send)
            return
        length = _content_length(scope)
        if length is not None and length > BODY_MAX:
            await _reject(send)
            return
        try:
            body = await read_http_body(receive, BODY_MAX)
        except BodyStopped as exc:
            if exc.kind == "slow":
                await _tell(send, 408, "That message took too long.")
            return
        if body is None:
            await _reject(send)
            return
        if body and await cpuwork.call_async(_part_count, body) > PART_MAX:
            await _reject(send)
            return
        await self.app(scope, replay_http(receive, body), send)
