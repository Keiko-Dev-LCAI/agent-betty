"""The pay thread's in-flight HTTP call. Cancel closes its socket so the wait ends."""

from __future__ import annotations

import contextvars
import socket
import time

_CURRENT: contextvars.ContextVar = contextvars.ContextVar("betty_pay_abort", default=None)


def use(holder):
    return _CURRENT.set(holder)


def done(token) -> None:
    if token is not None:
        _CURRENT.reset(token)


def current():
    return _CURRENT.get()


def _pool(client):
    transport = getattr(client, "_transport", None)
    if type(transport).__name__ == "MockTransport":
        return None
    return getattr(transport, "_pool", None)


def _sockets(pool) -> list:
    found = []
    for conn in list(getattr(pool, "_connections", []) or []):
        http = getattr(conn, "_connection", None)
        stream = getattr(http, "_network_stream", None)
        sock = getattr(stream, "_sock", None)
        if sock is not None:
            found.append(sock)
    return found


def cut(client) -> None:
    """Close the live socket. Client.close() alone does not wake a blocked read."""
    pool = _pool(client)
    if pool is not None:
        deadline = time.monotonic() + 0.5
        while True:
            socks = _sockets(pool)
            for sock in socks:
                try:
                    sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
                try:
                    sock.close()
                except OSError:
                    pass
            if socks or time.monotonic() >= deadline:
                break
            time.sleep(0.01)
    try:
        client.close()
    except Exception:
        return
