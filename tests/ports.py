"""A local port nobody else takes between choosing it and using it.

The system hands out its own range to every browser connection. A port from
that range can be gone a moment later, so choose below it.
"""

import random
import socket


def free_port() -> int:
    for _ in range(200):
        port = random.SystemRandom().randrange(12000, 32000)
        with socket.socket() as sock:
            try:
                sock.bind(("127.0.0.1", port))
            except OSError:
                continue
            return port
    raise RuntimeError("no free port")
