"""Outbound calls connect to the checked address and do not block a sign-in."""

import base64
import json
import os
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import http_ece
import httpcore
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from eth_account import Account
from eth_account.messages import encode_defunct
from py_vapid import Vapid

import db
import outbound
import server
from tests.test_api import _fresh

PUBLIC = "9.9.9.9"
NAME = "moss-7721.example"
REMINDER = "Moss 7721 reminder is ready."


class _Stream(httpcore.NetworkStream):
    def __init__(self):
        self.sni = None
        self.written = b""

    def start_tls(self, ssl_context, server_hostname=None, timeout=None):
        self.sni = server_hostname
        return self

    def write(self, buffer, timeout=None):
        self.written += bytes(buffer)

    def close(self):
        return None

    def get_extra_info(self, info):
        return None


class _Answer(_Stream):
    def __init__(self):
        super().__init__()
        self._sent = False

    def read(self, max_bytes, timeout=None):
        if self._sent:
            return b""
        self._sent = True
        body = b'{"ok":true}'
        return (
            b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: "
            + str(len(body)).encode()
            + b"\r\n\r\n"
            + body
        )


class _Huge(_Stream):
    def __init__(self):
        super().__init__()
        self.phase = 0
        self.given = 0

    def read(self, max_bytes, timeout=None):
        if self.phase == 0:
            self.phase = 1
            return b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\r\n"
        if self.given >= 50 * 1024 * 1024:
            return b""
        chunk = b"x" * min(int(max_bytes), 64 * 1024)
        self.given += len(chunk)
        return chunk


class _Announced(_Stream):
    def __init__(self):
        super().__init__()
        self.phase = 0
        self.body_reads = 0

    def read(self, max_bytes, timeout=None):
        if self.phase == 0:
            self.phase = 1
            return (
                b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
                b"Content-Length: 52428800\r\n\r\n"
            )
        self.body_reads += 1
        return b"x" * min(int(max_bytes), 64 * 1024)


class _Drip(_Stream):
    def __init__(self):
        super().__init__()
        self.phase = 0
        self.timeouts = []

    def read(self, max_bytes, timeout=None):
        self.timeouts.append(timeout)
        if self.phase == 0:
            self.phase = 1
            return (
                b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
                b"Transfer-Encoding: chunked\r\n\r\n"
            )
        if timeout is None or float(timeout) >= 9:
            time.sleep(10)
            return b"1\r\nx\r\n"
        raise socket.timeout("slow")


def _flip(answers):
    def resolve(host, *_args, **_kwargs):
        ip = answers.pop(0)
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 0))]
    return resolve


def _keys():
    recv = ec.generate_private_key(ec.SECP256R1(), default_backend())
    p256dh = base64.urlsafe_b64encode(
        recv.public_key().public_bytes(
            encoding=serialization.Encoding.X962,
            format=serialization.PublicFormat.UncompressedPoint,
        )
    ).decode().strip("=")
    auth = base64.urlsafe_b64encode(os.urandom(16)).decode().strip("=")
    return recv, p256dh, auth


def _verify(client, account, device):
    nonce = client.post("/api/auth/nonce", json={"wallet": account.address})
    assert nonce.status_code == 200, nonce.text
    message = nonce.json()["message"]
    signed = Account.sign_message(encode_defunct(text=message), account.key)
    return client.post("/api/auth/verify", json={
        "wallet": account.address,
        "message": message,
        "signature": signed.signature.hex(),
        "device_id": device,
    })


def test_rebind_connects_only_to_the_first_address():
    answers = [PUBLIC, "127.0.0.1"]
    stream = _Answer()
    connected = []

    def connect(ip, port, timeout):
        connected.append(ip)
        return stream

    response = outbound.send(
        "GET",
        f"https://{NAME}/card.json",
        resolve=_flip(answers),
        connect=connect,
    )
    assert response.json()["ok"] is True
    assert connected == [PUBLIC]
    assert answers == ["127.0.0.1"]
    assert stream.sni == NAME
    assert NAME.encode() in stream.written.lower()
    assert b"127.0.0.1" not in stream.written


def test_card_body_stops_at_the_cap_and_the_deadline():
    huge = _Huge()

    def connect_huge(ip, port, timeout):
        return huge

    started = time.monotonic()
    try:
        outbound.send(
            "GET",
            f"https://{NAME}/huge.json",
            resolve=_flip([PUBLIC]),
            connect=connect_huge,
        )
    except outbound.OutboundError as exc:
        assert NAME not in str(exc)
        assert "127.0.0.1" not in str(exc)
    else:
        raise AssertionError("a 50 MB card was accepted")
    assert huge.given < 1024 * 1024
    assert time.monotonic() - started < 2

    announced = _Announced()

    def connect_announced(ip, port, timeout):
        return announced

    try:
        outbound.send(
            "GET",
            f"https://{NAME}/announced.json",
            resolve=_flip([PUBLIC]),
            connect=connect_announced,
        )
    except outbound.OutboundError:
        pass
    else:
        raise AssertionError("a declared 50 MB card was accepted")
    assert announced.body_reads == 0

    drip = _Drip()

    def connect_drip(ip, port, timeout):
        return drip

    started = time.monotonic()
    try:
        outbound.send(
            "GET",
            f"https://{NAME}/drip.json",
            resolve=_flip([PUBLIC]),
            connect=connect_drip,
        )
    except outbound.OutboundError as exc:
        assert "x" not in str(exc)
    else:
        raise AssertionError("a slow card was accepted")
    elapsed = time.monotonic() - started
    assert elapsed < 8
    assert any(item is not None and float(item) < 9 for item in drip.timeouts[1:])


def test_a_wallet_keeps_five_subscriptions_and_drops_a_dead_endpoint(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    import server as appmod
    box = appmod.app.state.box
    wallet = Account.from_key("0x" + "33" * 32).address.lower()
    bid = box.db.create_business(
        box.mode, box.limit_cents, "{}",
        {"pay": "auto", "read": "auto", "review": "auto", "chat": "auto"},
    )
    kept = []
    for n in range(6):
        kept.append(box.db.save_push(bid, wallet, f"https://{NAME}/sub-{n}", "p256", "auth"))
    rows = box.db.push_subs(bid, wallet)
    assert len(rows) == db.PUSH_CAP
    assert kept[0] not in {row["id"] for row in rows}
    live = kept[-1]
    box.db.mark_push_result(live, False)
    box.db.mark_push_result(live, False)
    assert any(row["id"] == live for row in box.db.push_subs(bid, wallet))
    box.db.mark_push_result(live, False)
    assert all(row["id"] != live for row in box.db.push_subs(bid, wallet))
    client.close()


def test_hanging_push_does_not_block_sign_in_and_a_real_push_arrives(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    import server as appmod
    box = appmod.app.state.box
    account = Account.from_key("0x" + "11" * 32)
    wallet = account.address.lower()
    bid = box.db.create_business(
        box.mode, box.limit_cents, json.dumps(server.DEFAULT_RULES),
        {"pay": "auto", "read": "auto", "review": "auto", "chat": "auto"},
    )
    box.db.add_member(bid, wallet, "owner", "active", wallet)

    class _Catch(BaseHTTPRequestHandler):
        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(n)
            self.server.hits.append(body)
            self.send_response(201)
            self.end_headers()

        def log_message(self, fmt, *args):
            return

    catch = ThreadingHTTPServer(("127.0.0.1", 0), _Catch)
    catch.hits = []
    threading.Thread(target=catch.serve_forever, daemon=True).start()
    hang_sock = socket.socket()
    hang_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    hang_sock.bind(("127.0.0.1", 0))
    hang_sock.listen(40)
    hang_sock.settimeout(0.2)
    accepted = []
    stop = threading.Event()

    def accept_loop():
        while not stop.is_set():
            try:
                conn, _addr = hang_sock.accept()
            except socket.timeout:
                continue
            accepted.append(conn)

    threading.Thread(target=accept_loop, daemon=True).start()
    recv, p256dh, auth = _keys()
    _hang_key, hang_p256, hang_auth = _keys()
    fast = f"http://127.0.0.1:{catch.server_address[1]}/moss-7721"
    hang = f"http://127.0.0.1:{hang_sock.getsockname()[1]}/moss-7721-hang"
    box.db.save_push(bid, wallet, hang, hang_p256, hang_auth)
    box.db.save_push(bid, wallet, fast, p256dh, auth)
    appmod._ensure_vapid(box)
    assert isinstance(box.vapid, Vapid)

    started = time.monotonic()
    for n in range(20):
        verified = _verify(client, account, f"moss-7721-{n}")
        assert verified.status_code == 200, verified.text
    assert time.monotonic() - started < 3.5

    appmod._push(box, bid, wallet, REMINDER, "reminder")
    assert outbound.drain(2)
    assert catch.hits == []
    assert accepted == []
    stop.set()
    time.sleep(0.25)
    for conn in accepted:
        conn.close()
    hang_sock.close()
    assert outbound.drain(6)
    catch.shutdown()
    client.close()
