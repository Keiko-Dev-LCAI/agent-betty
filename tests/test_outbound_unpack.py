"""A packed answer is unpacked once, and the size cap counts those bytes."""

import gzip
import threading
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpcore
import pytest

import outbound

PLAIN = b"rye flour stays on the shelf"
BOMB = b"A" * 120
PACKED_BOMB = gzip.compress(BOMB)


class _Desk(BaseHTTPRequestHandler):
    seen = []

    def log_message(self, fmt, *args):
        return

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        self.seen.append(path)
        if path == "/hop":
            self.send_response(302)
            self.send_header("Location", "/gzip")
            self.end_headers()
            return
        if path == "/gzip":
            self._send(gzip.compress(PLAIN), "gzip")
            return
        if path == "/deflate":
            self._send(zlib.compress(PLAIN), "deflate")
            return
        if path == "/plain":
            self._send(PLAIN, "")
            return
        if path == "/bomb":
            self._send(PACKED_BOMB, "gzip")
            return
        self.send_response(404)
        self.end_headers()

    def _send(self, body, encoding):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        if encoding:
            self.send_header("Content-Encoding", encoding)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture(scope="module")
def desk():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Desk)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield port
    finally:
        server.shutdown()
        server.server_close()


def _connect(port):
    def connect(ip, remote_port, timeout):
        return httpcore.SyncBackend().connect_tcp("127.0.0.1", int(port), timeout)

    return connect


def _send(port, path, max_bytes=8000):
    return outbound.send(
        "GET",
        f"http://10.1.2.3:{port}{path}",
        allow_private=True,
        mode="self-hosted",
        connect=_connect(port),
        max_bytes=max_bytes,
    )


def test_a_plain_answer_stays_readable(desk):
    got = _send(desk, "/plain")
    assert got.status_code == 200
    assert got.headers.get("content-encoding") is None
    assert got.text == PLAIN.decode()


def test_a_gzip_answer_stays_readable(desk):
    got = _send(desk, "/gzip")
    assert got.headers.get("content-encoding") is None
    assert int(got.headers["content-length"]) == len(PLAIN)
    assert got.text == PLAIN.decode()
    assert str(got.url).endswith("/gzip")


def test_a_deflate_answer_stays_readable(desk):
    got = _send(desk, "/deflate")
    assert got.headers.get("content-encoding") is None
    assert got.text == PLAIN.decode()


def test_a_redirect_then_a_gzip_answer_stays_readable(desk):
    _Desk.seen = []
    got = _send(desk, "/hop")
    assert got.text == PLAIN.decode()
    assert _Desk.seen == ["/hop", "/gzip"]


def test_a_small_packed_body_cannot_grow_past_the_cap(desk):
    assert len(PACKED_BOMB) < 80
    assert len(BOMB) > 80
    with pytest.raises(outbound.OutboundError):
        _send(desk, "/bomb", max_bytes=80)
