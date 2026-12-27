"""Blocking route work stays off the event loop."""

import ast
import asyncio
import inspect
import socket
import textwrap
import threading
import time
from pathlib import Path

import httpx
import pytest
from eth_account import Account
from eth_account.messages import encode_defunct

import payrun
import server
from tests.test_api import _agree_and_pin, _fresh, _sign_in

ROOT = Path(__file__).resolve().parents[1]
_PIN = "7391"
_OFFLOAD = {"to_thread", "run_in_threadpool", "run_sync"}
_SQL_ATTRS = {"execute", "executemany", "executescript"}


def _project(obj) -> bool:
    try:
        path = Path(inspect.getfile(obj)).resolve()
    except (OSError, TypeError):
        return False
    return ROOT in path.parents or path == ROOT


def _source_fn(fn):
    try:
        text = textwrap.dedent(inspect.getsource(fn))
        tree = ast.parse(text)
    except (OSError, TypeError, SyntaxError):
        return None
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == fn.__name__:
            return node
    return None


def _db_blocking() -> set[str]:
    import db

    methods = {}
    for name, member in inspect.getmembers(db.DB, inspect.isfunction):
        node = _source_fn(member)
        if node is not None:
            methods[name] = node
    blocking = set()

    def primitive(node) -> bool:
        for child in ast.walk(node):
            if isinstance(child, ast.Call) and _primitive(child):
                return True
        return False

    changed = True
    while changed:
        changed = False
        for name, node in methods.items():
            if name in blocking:
                continue
            if primitive(node):
                blocking.add(name)
                changed = True
                continue
            for child in ast.walk(node):
                if not isinstance(child, ast.Call) or not isinstance(child.func, ast.Attribute):
                    continue
                if child.func.attr in blocking:
                    blocking.add(name)
                    changed = True
                    break
    return blocking


_CPU_NAMES = {"PdfReader", "ZipFile", "fromstring", "XMLParser"}
_CPU_ATTRS = {("HASHER", "verify"), ("HASHER", "hash"), ("ET", "fromstring"), ("ElementTree", "fromstring")}


def _primitive(call: ast.Call) -> bool:
    """Sqlite, webpush, and CPU parsers. Ruff's ASYNC rules cover http, sleep, open, and subprocess."""
    func = call.func
    if isinstance(func, ast.Name) and (func.id == "webpush" or func.id in _CPU_NAMES):
        return True
    if not isinstance(func, ast.Attribute):
        return False
    if func.attr in _SQL_ATTRS or func.attr == "webpush":
        return True
    owner = func.value.id if isinstance(func.value, ast.Name) else ""
    if (owner, func.attr) in _CPU_ATTRS:
        return True
    # A body-sized JSON parse. Tiny literal parses are not this.
    if owner == "json" and func.attr == "loads" and call.args:
        arg = call.args[0]
        if isinstance(arg, ast.Name) and arg.id in {"raw", "body", "payload", "blob"}:
            return True
    return False


def _browser_call(call: ast.Call) -> bool:
    func = call.func
    if not isinstance(func, ast.Attribute) or not isinstance(func.value, ast.Call):
        return False
    made = func.value.func
    if isinstance(made, ast.Name) and made.id == "BrowserClient":
        return True
    return isinstance(made, ast.Attribute) and made.attr == "BrowserClient"


def _offload(call: ast.Call) -> bool:
    func = call.func
    if isinstance(func, ast.Attribute):
        return func.attr in _OFFLOAD
    if isinstance(func, ast.Name):
        return func.id in _OFFLOAD
    return False


def _resolve(fn, name):
    if name in getattr(fn, "__globals__", {}):
        return fn.__globals__[name]
    free = getattr(getattr(fn, "__code__", None), "co_freevars", ())
    closure = getattr(fn, "__closure__", None) or ()
    if name in free and len(closure) == len(free):
        return closure[free.index(name)].cell_contents
    return None


class _Graph:
    def __init__(self, db_names: set[str]):
        self.db_names = db_names
        self.seen = set()

    def function(self, fn) -> str:
        key = id(fn)
        if key in self.seen:
            return ""
        self.seen.add(key)
        if not _project(fn):
            return ""
        node = _source_fn(fn)
        if node is None:
            return ""
        return self._body(node, fn)

    def _body(self, node, fn) -> str:
        nested = {
            child.name: child
            for child in node.body
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
        offloaded = set()
        for child in ast.walk(node):
            if isinstance(child, ast.Call) and _offload(child) and child.args:
                target = child.args[0]
                if isinstance(target, ast.Name):
                    offloaded.add(target.id)
        return self._stmts(node.body, fn, nested, offloaded)

    def _stmts(self, stmts, fn, nested, offloaded) -> str:
        for stmt in stmts:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            hit = self._node(stmt, fn, nested, offloaded)
            if hit:
                return hit
        return ""

    def _node(self, node, fn, nested, offloaded) -> str:
        if isinstance(node, ast.Await) and isinstance(node.value, ast.Call) and _offload(node.value):
            for arg in list(node.value.args[1:]) + [item.value for item in node.value.keywords]:
                hit = self._node(arg, fn, nested, offloaded)
                if hit:
                    return hit
            return ""
        if isinstance(node, ast.Call):
            hit = self._call(node, fn, nested, offloaded)
            if hit:
                return hit
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            hit = self._node(child, fn, nested, offloaded)
            if hit:
                return hit
        return ""

    def _call(self, call, fn, nested, offloaded) -> str:
        if _browser_call(call):
            return "browser client"
        if _primitive(call):
            return _call_text(call)
        func = call.func
        if isinstance(func, ast.Attribute) and func.attr in self.db_names:
            return func.attr
        if isinstance(func, ast.Name):
            if func.id in offloaded:
                return ""
            if func.id in nested:
                return self._stmts(nested[func.id].body, fn, nested, offloaded)
            found = _resolve(fn, func.id)
            if inspect.isfunction(found) or inspect.ismethod(found):
                hit = self.function(found)
                if hit:
                    return f"{func.id} -> {hit}"
            return ""
        if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
            owner = _resolve(fn, func.value.id)
            found = getattr(owner, func.attr, None) if owner is not None else None
            if inspect.isfunction(found) or inspect.ismethod(found):
                hit = self.function(found)
                if hit:
                    return f"{func.value.id}.{func.attr} -> {hit}"
        return ""


def _call_text(call: ast.Call) -> str:
    func = call.func
    if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
        return f"{func.value.id}.{func.attr}"
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return "blocking call"


def _async_fn(fn) -> bool:
    return inspect.iscoroutinefunction(fn) or inspect.isasyncgenfunction(fn)


def blocking_async_routes(app=None) -> list[str]:
    app = app or server.app
    db_names = _db_blocking()
    hits = []
    seen = set()
    for route in app.routes:
        endpoint = getattr(route, "endpoint", None)
        if endpoint is None:
            continue
        targets = []
        if _project(endpoint) and _async_fn(endpoint):
            targets.append(endpoint)
        owner = getattr(endpoint, "__self__", None)
        handler = getattr(owner, "request_handler", None)
        if handler is not None and _project(handler.__class__):
            for name in dir(handler):
                member = getattr(handler, name, None)
                if _async_fn(member) and _project(member):
                    targets.append(member)
        for target in targets:
            key = (getattr(route, "path", ""), getattr(target, "__qualname__", ""))
            if key in seen:
                continue
            seen.add(key)
            reason = _Graph(db_names).function(target)
            if not reason:
                continue
            methods = ",".join(sorted(getattr(route, "methods", None) or []))
            hits.append(f"{methods} {getattr(route, 'path', '')} {target.__qualname__} -> {reason}")
    return hits


def test_async_routes_do_not_reach_blocking_calls():
    hits = blocking_async_routes()
    assert hits == []


def test_wait_refuses_the_running_loop():
    async def inner():
        payrun._wait(None, "moss", "run", 1)

    with pytest.raises(RuntimeError):
        asyncio.run(inner())


def _other(client):
    account = Account.create()
    _account, headers = _sign_in(client, key=account)
    _agree_and_pin(client, headers, _PIN)
    return headers


def _demo(monkeypatch, tmp_path, **env):
    client = _fresh(monkeypatch, tmp_path, mode="demo", DEMO_PUBLIC="1", **env)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers, _PIN)
    other = _other(client)
    return client, headers, other


async def _seconds(coro) -> tuple[float, object]:
    started = time.perf_counter()
    result = await coro
    return time.perf_counter() - started, result


async def _sample(http, other) -> tuple[float, float]:
    health_s, health = await _seconds(http.get("/api/health"))
    me_s, me = await _seconds(http.get("/api/me", headers=other))
    assert health.status_code == 200
    assert me.status_code == 200
    return health_s, me_s


def test_pay_test_does_not_stall_health(monkeypatch, tmp_path):
    hold = threading.Event()

    def parked(db, run_id, spec):
        hold.wait(3)
        db.update_run(run_id, status="failed", ended_at="2026-12-22T03:00:00Z", last_message="stopped")

    monkeypatch.setattr(payrun, "_drive", parked)
    client, headers, other = _demo(
        monkeypatch, tmp_path,
        SAMPLE_BILLER_HOST="moss-sample.test",
        BROWSER_URL="http://127.0.0.1:9",
        BROWSER_TOKEN="moss-browser-token",  # noqa: S106  this stand-in is not a credential
    )

    async def run():
        transport = httpx.ASGITransport(app=client.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://betty") as http:
            first = asyncio.create_task(http.post(
                "/api/settings/pay-test", headers=headers,
                json={"payment_pin": _PIN, "model": "moss-glass"}, timeout=30,
            ))
            await asyncio.sleep(0.2)
            assert not first.done()
            health_s, me_s = await _sample(http, other)
            second_s, second = await _seconds(http.post(
                "/api/settings/pay-test", headers=headers,
                json={"payment_pin": _PIN, "model": "moss-glass"}, timeout=5,
            ))
            hold.set()
            first_s = time.perf_counter()
            body = await first
            first_s = time.perf_counter() - first_s
            return health_s, me_s, second_s, second.status_code, body.status_code, first_s

    health_s, me_s, second_s, second_status, first_status, _first_s = asyncio.run(run())
    assert health_s < 1
    assert me_s < 1
    assert second_s < 1
    assert second_status == 429
    assert first_status == 200
    client.close()


def _drip(port_box, release: threading.Event):
    sock = socket.socket()
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("127.0.0.1", 0))
    sock.listen(1)
    sock.settimeout(5)
    port_box.append(sock.getsockname()[1])
    try:
        conn, _addr = sock.accept()
    except socket.timeout:
        sock.close()
        return
    conn.settimeout(0.5)
    try:
        conn.recv(4096)
    except OSError:
        pass
    try:
        conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: text/calendar\r\nConnection: close\r\n\r\n")
    except OSError:
        conn.close()
        sock.close()
        return
    for byte in b"BEGIN:VCALENDAR\nEND:VCALENDAR\n":
        if release.is_set():
            break
        try:
            conn.sendall(bytes([byte]))
        except OSError:
            break
        release.wait(1)
    conn.close()
    sock.close()


def test_calendar_fetch_does_not_stall_health(monkeypatch, tmp_path):
    import outbound

    port_box = []
    release = threading.Event()
    threading.Thread(target=_drip, args=(port_box, release), daemon=True).start()
    deadline = time.time() + 2
    while not port_box and time.time() < deadline:
        time.sleep(0.01)
    assert port_box
    port = port_box[0]

    def slow_send(method, url, **kwargs):
        return httpx.request("GET", f"http://127.0.0.1:{port}/feed.ics", timeout=8)

    monkeypatch.setattr(outbound, "send", slow_send)
    client = _fresh(monkeypatch, tmp_path, mode="self-hosted")
    _signed, headers = _sign_in(client)
    _agree_and_pin(client, headers, _PIN)
    other = headers

    async def run():
        transport = httpx.ASGITransport(app=client.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://betty") as http:
            task = asyncio.create_task(http.post(
                "/api/calendar/fetch", headers=headers,
                json={"url": "https://feeds.moss-glass.example/desk.ics", "zone": "America/Chicago"},
                timeout=10,
            ))
            await asyncio.sleep(0.2)
            assert not task.done()
            health_s, me_s = await _sample(http, other)
            release.set()
            await task
            return health_s, me_s

    health_s, me_s = asyncio.run(run())
    assert health_s < 1
    assert me_s < 1
    client.close()


def _hold_open(port_box, release: threading.Event, conns: list):
    sock = socket.socket()
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("127.0.0.1", 0))
    sock.listen(4)
    sock.settimeout(0.2)
    port_box.append(sock.getsockname()[1])
    while not release.is_set():
        try:
            conn, _addr = sock.accept()
        except socket.timeout:
            continue
        conns.append(conn)
        try:
            conn.recv(65536)
        except OSError:
            pass
    for conn in conns:
        try:
            conn.close()
        except OSError:
            pass
    sock.close()


def test_anchor_save_does_not_stall_health(monkeypatch, tmp_path):
    import outbound

    port_box = []
    release = threading.Event()
    conns = []
    threading.Thread(target=_hold_open, args=(port_box, release, conns), daemon=True).start()
    deadline = time.time() + 2
    while not port_box and time.time() < deadline:
        time.sleep(0.01)
    assert port_box
    port = port_box[0]
    state = {"stop": False}

    def slow_send(method, url, **kwargs):
        if state["stop"]:
            raise outbound.OutboundError("stopped")
        return httpx.request(method, f"http://127.0.0.1:{port}/rpc", timeout=8)

    monkeypatch.setattr(outbound, "send", slow_send)
    client = _fresh(monkeypatch, tmp_path, mode="self-hosted")
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers, _PIN)
    other = headers
    tx = "0x" + "ab" * 32
    receipt = "cd" * 32

    async def run():
        transport = httpx.ASGITransport(app=client.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://betty") as http:
            task = asyncio.create_task(http.post(
                "/api/anchors", headers=headers,
                json={
                    "bill_id": "bill-moss",
                    "tx_hash": tx,
                    "receipt_hash": receipt,
                    "payment_pin": _PIN,
                },
                timeout=15,
            ))
            await asyncio.sleep(0.2)
            assert not task.done()
            health_s, me_s = await _sample(http, other)
            state["stop"] = True
            release.set()
            await task
            return health_s, me_s

    health_s, me_s = asyncio.run(run())
    assert health_s < 1
    assert me_s < 1
    client.close()


def test_slow_reply_host_does_not_stall_health(monkeypatch, tmp_path):
    real = socket.getaddrinfo

    def slow(host, *args, **kwargs):
        if host == "brine-reply.example":
            time.sleep(1.5)
            raise socket.gaierror("slow")
        return real(host, *args, **kwargs)

    monkeypatch.setattr(socket, "getaddrinfo", slow)
    client, headers, other = _demo(monkeypatch, tmp_path)
    made = client.post("/api/agents/partners", headers=headers, json={
        "name": "Brine Glass",
        "vendor_id": "v-brine",
        "vendor_name": "Brine Glass",
    })
    assert made.status_code == 200, made.text
    key = made.json()["key"]

    async def run():
        transport = httpx.ASGITransport(app=client.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://betty") as http:
            task = asyncio.create_task(http.post(
                "/a2a",
                headers={"X-Agent-Key": key, "A2A-Version": "1.0"},
                json={
                    "jsonrpc": "2.0",
                    "id": "brine-1",
                    "method": "SendMessage",
                    "params": {"message": {
                        "messageId": "brine-msg-1",
                        "role": "ROLE_USER",
                        "parts": [{"text": "Invoice BR-4419 from Brine Glass. Amount due 63.40."}],
                        "metadata": {"replyTo": "https://brine-reply.example/desk"},
                    }},
                },
                timeout=10,
            ))
            await asyncio.sleep(0.2)
            assert not task.done()
            health_s, me_s = await _sample(http, other)
            await task
            return health_s, me_s

    health_s, me_s = asyncio.run(run())
    assert health_s < 1
    assert me_s < 1
    client.close()


def test_push_then_new_device_does_not_stall_health(monkeypatch, tmp_path):
    import outbound
    from tests.test_push_host import _keys

    started = threading.Event()
    release = threading.Event()

    def hang_send(method, url, **kwargs):
        started.set()
        release.wait(3)
        raise outbound.OutboundError("stopped")

    monkeypatch.setattr(outbound, "send", hang_send)
    client, headers, _other = _demo(monkeypatch, tmp_path)
    box = client.app.state.box
    box.request_origin = "https://desk.example"
    server._ensure_vapid(box)
    p256dh, auth = _keys()
    sub = client.post("/api/push/subscribe", headers=headers, json={
        "endpoint": "https://updates.push.services.mozilla.com/wpush/v2/moss-desk",
        "keys": {"p256dh": p256dh, "auth": auth},
    })
    assert sub.status_code == 200, sub.text
    account = Account.from_key("0x" + "11" * 32)

    async def run():
        transport = httpx.ASGITransport(app=client.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as http:
            nonce = await http.post("/api/auth/nonce", json={"wallet": account.address})
            assert nonce.status_code == 200, nonce.text
            message = nonce.json()["message"]
            signed = Account.sign_message(encode_defunct(text=message), account.key)
            task = asyncio.create_task(http.post("/api/auth/verify", json={
                "wallet": account.address,
                "message": message,
                "signature": signed.signature.hex(),
                "device_id": "moss-desk-b",
            }))
            # Sign-in returns as soon as the push is queued. Wait for the
            # worker to enter the hang, then time health while it is held.
            try:
                await asyncio.wait_for(asyncio.to_thread(started.wait, 2), 2.5)
            except TimeoutError:
                pass
            health_s, health = await _seconds(http.get("/api/health"))
            release.set()
            verify = await task
            return health_s, health.status_code, verify.status_code, started.is_set()

    health_s, health_status, verify_status, pushed = asyncio.run(run())
    assert pushed
    assert health_s < 1
    assert health_status == 200
    assert verify_status == 200
    client.close()


def test_walker_flags_sqlite_browser_and_webpush():
    """Ruff does not know these three. New inputs, not the samples in the task file."""
    from fastapi import FastAPI

    from browser_client import BrowserClient

    app = FastAPI()

    @app.post("/moss-ledger")
    async def moss_ledger():
        import sqlite3
        sqlite3.connect(":memory:").execute("select 1")

    @app.post("/moss-desk")
    async def moss_desk():
        BrowserClient("http://127.0.0.1:9", "moss-not-a-token").outline("moss-sid")

    @app.post("/moss-push")
    async def moss_push():
        from pywebpush import webpush
        webpush(
            subscription_info={"endpoint": "https://updates.push.services.mozilla.com/wpush/v2/moss"},
            data="moss-note",
            vapid_private_key="moss-not-a-key",
            vapid_claims={"sub": "mailto:moss@example.com"},
        )

    def moss_query():
        import sqlite3
        sqlite3.connect(":memory:").execute("select 1")

    @app.post("/moss-off")
    async def moss_off():
        await asyncio.to_thread(moss_query)

    hits = blocking_async_routes(app)
    joined = "\n".join(hits)
    assert "/moss-ledger" in joined
    assert "browser client" in joined and "/moss-desk" in joined
    assert "webpush" in joined and "/moss-push" in joined
    assert "/moss-off" not in joined
