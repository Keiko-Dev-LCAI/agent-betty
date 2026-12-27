"""A stopped open closes the session the app already named.

The app chooses the id before it asks. Closing that id while the browser is
still opening drops the session, twice, and the next open starts.
"""

import json
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import pytest

from browser_client import BrowserClient


class _Driver:
    def __init__(self):
        self.gone = False

    def close(self):
        self.gone = True

    def closed(self):
        return self.gone


def _port() -> int:
    import socket

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _serve_app(app, port: int):
    import uvicorn

    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", access_log=False)
    server = uvicorn.Server(config)
    server.install_signal_handlers = lambda: None
    threading.Thread(target=server.run, name=f"ab-browser-{port}", daemon=True).start()
    return server


def _wait(url: str, headers: dict):
    last = ""
    for _ in range(80):
        try:
            response = httpx.get(url, headers=headers, timeout=0.4)
            if response.status_code == 200:
                return
            last = str(response.status_code)
        except httpx.HTTPError as exc:
            last = type(exc).__name__
        import time

        time.sleep(0.05)
    raise RuntimeError(last or "down")


def test_a_close_during_open_drops_the_session_twice(monkeypatch):
    monkeypatch.setenv("ALLOWED_HOSTS", "vendor.example")
    monkeypatch.setenv("BROWSER_TOKEN", "browser-test-token")
    monkeypatch.setenv("BROWSER_DRIVER", "html")
    monkeypatch.setenv("BETTY_MODE", "test")
    import betty_browser.server as browser

    entered = threading.Event()
    release = threading.Event()
    made = []
    original = browser._start_driver

    def slow(allow_host, pinned, company_id="", seed_day=""):
        driver = _Driver()
        made.append(driver)
        entered.set()
        assert release.wait(8)
        return driver

    monkeypatch.setattr(browser, "_start_driver", slow)
    port = _port()
    origin = f"http://127.0.0.1:{port}"
    headers = {"Authorization": "Bearer browser-test-token"}
    running = _serve_app(browser.app, port)
    try:
        _wait(origin + "/health", {})

        def aborted():
            entered.clear()
            release.clear()
            outcome = {}
            sid = secrets.token_urlsafe(18)

            def go():
                try:
                    response = httpx.post(
                        origin + "/sessions",
                        headers=headers,
                        json={"allow_host": "vendor.example", "id": sid},
                        timeout=15,
                    )
                    outcome["status"] = response.status_code
                    outcome["body"] = response.json()
                except Exception as exc:
                    outcome["error"] = type(exc).__name__

            thread = threading.Thread(target=go)
            thread.start()
            assert entered.wait(8)
            deleted = httpx.delete(origin + "/sessions/" + sid, headers=headers, timeout=10)
            assert deleted.status_code == 200
            release.set()
            thread.join(15)
            assert outcome.get("error") is None
            assert outcome.get("status") == 200
            assert outcome["body"].get("closed") is True
            assert made[-1].gone is True
            listed = httpx.get(origin + "/sessions", headers=headers, timeout=10)
            assert listed.json()["open"] == 0

        aborted()
        aborted()
        monkeypatch.setattr(browser, "_start_driver", original)
        opened = httpx.post(
            origin + "/sessions",
            headers=headers,
            json={"allow_host": "vendor.example"},
            timeout=15,
        )
        assert opened.status_code == 200
        opened_id = str(opened.json().get("id") or "")
        assert opened_id
        listed = httpx.get(origin + "/sessions", headers=headers, timeout=10)
        assert listed.json()["open"] == 1
        httpx.delete(origin + "/sessions/" + opened_id, headers=headers, timeout=10)
        chosen = secrets.token_urlsafe(18)
        named = httpx.post(
            origin + "/sessions",
            headers=headers,
            json={"allow_host": "vendor.example", "id": chosen},
            timeout=15,
        )
        assert named.status_code == 200
        assert named.json().get("id") == chosen
        httpx.delete(origin + "/sessions/" + chosen, headers=headers, timeout=10)
        missing = httpx.delete(origin + "/sessions/nope", headers=headers, timeout=10)
        assert missing.status_code == 404
        listed = httpx.get(origin + "/sessions", headers=headers, timeout=10)
        assert listed.json()["open"] == 0
    finally:
        for sid in list(browser._SESSIONS):
            browser._drop(sid)
        running.should_exit = True


def test_open_closes_the_id_it_sent_when_the_answer_never_arrives(monkeypatch):
    monkeypatch.setenv("ALLOWED_HOSTS", "vendor.example")
    monkeypatch.setenv("BROWSER_TOKEN", "browser-test-token")
    monkeypatch.setenv("BROWSER_DRIVER", "html")
    monkeypatch.setenv("BETTY_MODE", "test")
    import betty_browser.server as browser

    port = _port()
    origin = f"http://127.0.0.1:{port}"
    headers = {"Authorization": "Bearer browser-test-token"}
    running = _serve_app(browser.app, port)
    try:
        _wait(origin + "/health", {})
        before = set(browser._CLOSED)
        client = BrowserClient(origin, "browser-test-token")

        def fail(method, path, payload, timeout=None, step=""):
            raise httpx.ConnectError("down")

        client._send = fail
        with pytest.raises(httpx.ConnectError):
            client.open("vendor.example")
        added = set(browser._CLOSED) - before
        assert len(added) == 1
        assert browser._SESSIONS == {}
        listed = httpx.get(origin + "/sessions", headers=headers, timeout=10)
        assert listed.json()["open"] == 0
    finally:
        for sid in list(browser._SESSIONS):
            browser._drop(sid)
        running.should_exit = True


class _OldService(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        body = json.loads(raw.decode() or "{}")
        self.server.sent = str(body.get("id") or "")
        data = json.dumps({"id": self.server.returned}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_DELETE(self):
        self.server.deleted.append(self.path.rsplit("/", 1)[-1])
        data = b'{"ok":true}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        return


def test_open_closes_an_id_the_old_service_did_not_use():
    returned = secrets.token_urlsafe(18)
    server = ThreadingHTTPServer(("127.0.0.1", 0), _OldService)
    server.returned = returned
    server.sent = ""
    server.deleted = []
    threading.Thread(target=server.serve_forever, name="ab-old-browser", daemon=True).start()
    try:
        port = server.server_address[1]
        client = BrowserClient(f"http://127.0.0.1:{port}", "browser-test-token")
        got = client.open("vendor.example")
        assert got == returned
        assert server.sent
        assert server.sent != returned
        assert server.deleted == [server.sent]
    finally:
        server.shutdown()
