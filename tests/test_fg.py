"""One company cannot stall the server for everyone."""

import asyncio
import threading
import time

import httpx
from eth_account import Account

import a2a_budget
import ai_jobs
import browser_status
from db import DB
from tests.test_agents_a2a import _partner, _reply
from tests.test_api import _agree_and_pin, _fresh, _sign_in

_PIN = "482913"
_WRONG = "111111"


def _desk(monkeypatch, tmp_path, **env):
    client = _fresh(monkeypatch, tmp_path, mode="demo", DEMO_PUBLIC="1", **env)
    wallets = []
    for _ in range(5):
        account = Account.create()
        _who, headers = _sign_in(client, key=account)
        _agree_and_pin(client, headers, _PIN)
        me = client.get("/api/me", headers=headers)
        assert me.status_code == 200, me.text
        body = me.json()
        run_id = client.app.state.box.db.create_run(
            body["business_id"], "b-fg", body["wallet"], 3, False,
        )
        assert run_id
        wallets.append((headers, run_id))
    return client, wallets


def test_wrong_pins_do_not_stall_health(monkeypatch, tmp_path):
    client, wallets = _desk(monkeypatch, tmp_path)

    async def run():
        transport = httpx.ASGITransport(app=client.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://betty") as http:
            tasks = []
            for headers, run_id in wallets:
                for _ in range(3):
                    tasks.append(asyncio.create_task(http.post(
                        f"/api/runs/{run_id}/confirm",
                        headers=headers,
                        json={"payment_pin": _WRONG},
                        timeout=60,
                    )))
                for _ in range(2):
                    tasks.append(asyncio.create_task(http.post(
                        "/api/settings/limit",
                        headers=headers,
                        json={"payment_pin": _WRONG, "cents": 100},
                        timeout=60,
                    )))
            samples = []
            while not all(task.done() for task in tasks):
                if len(samples) < 15:
                    started = time.perf_counter()
                    health = await http.get("/api/health", timeout=5)
                    samples.append(time.perf_counter() - started)
                    assert health.status_code == 200, health.text
                else:
                    await asyncio.sleep(0.05)
            done = await asyncio.gather(*tasks)
            return samples, [item.status_code for item in done], [item.text for item in done]

    samples, codes, texts = asyncio.run(run())
    assert samples
    assert max(samples) < 0.2, max(samples)
    assert codes == [403] * 25
    assert any("Wrong payment PIN." in text for text in texts)
    client.close()


def test_huge_agent_body_is_refused_before_it_is_read(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    sent = []

    async def receive():
        raise AssertionError("the 40 MB body was read")

    async def send(message):
        sent.append(message)

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/a2a",
        "raw_path": b"/a2a",
        "query_string": b"",
        "headers": [
            (b"host", b"betty"),
            (b"content-type", b"application/json"),
            (b"content-length", str(40 * 1024 * 1024).encode()),
        ],
        "client": ("127.0.0.1", 9),
        "server": ("betty", 80),
    }

    async def hit():
        import tracemalloc
        tracemalloc.start()
        before = tracemalloc.get_traced_memory()[0]
        await client.app(scope, receive, send)
        grew = tracemalloc.get_traced_memory()[0] - before
        tracemalloc.stop()
        return grew

    grew = asyncio.run(hit())
    assert grew < 20 * 1024 * 1024
    assert sent[0]["status"] == 413
    pulled = {"n": 0}

    async def stream():
        pulled["n"] += 1
        if pulled["n"] > 12:
            return {"type": "http.request", "body": b"", "more_body": False}
        return {"type": "http.request", "body": b"x" * (1024 * 1024), "more_body": True}

    wide = {
        **scope,
        "headers": [(b"host", b"betty"), (b"content-type", b"application/json")],
    }
    sent.clear()
    asyncio.run(client.app(wide, stream, send))
    assert pulled["n"] <= 8
    assert sent[0]["status"] == 413
    parts = [{"text": "a"} for _ in range(60)]
    many = client.post("/a2a", json={
        "jsonrpc": "2.0", "id": "fg-parts", "method": "SendMessage",
        "params": {"message": {"messageId": "fg-parts", "role": "ROLE_USER", "parts": parts}},
    })
    assert many.status_code == 413, many.text
    assert "too big" in many.text.lower()
    declared = {
        **scope,
        "headers": [
            (b"host", b"betty"),
            (b"content-type", b"application/json"),
            (b"content-length", str(60 * 1_572_864).encode()),
        ],
    }
    sent.clear()

    async def unread():
        raise AssertionError("sixty parts were read")

    asyncio.run(client.app(declared, unread, send))
    assert sent[0]["status"] == 413
    assert a2a_budget.PART_MAX == 16
    client.close()


def test_many_pages_stop_off_the_loop(monkeypatch, tmp_path):
    import io

    import pypdf

    writer = pypdf.PdfWriter()
    for _ in range(41):
        writer.add_blank_page(width=72, height=72)
    buf = io.BytesIO()
    writer.write(buf)
    raw = buf.getvalue()
    client = _fresh(monkeypatch, tmp_path, mode="demo", DEMO_PUBLIC="1", AGENT_RATE_PER_MIN="200")
    _who, headers = _sign_in(client)
    _agree_and_pin(client, headers, _PIN)
    key, _pid = _partner(client, headers)

    async def run():
        transport = httpx.ASGITransport(app=client.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://betty") as http:
            import base64
            body = {
                "jsonrpc": "2.0",
                "id": "fg-pdf",
                "method": "SendMessage",
                "params": {"message": {
                    "messageId": "fg-pdf",
                    "role": "ROLE_USER",
                    "parts": [{
                        "raw": base64.b64encode(raw).decode(),
                        "mediaType": "application/pdf",
                        "filename": "invoice.pdf",
                    }],
                }},
            }
            task = asyncio.create_task(http.post(
                "/a2a",
                headers={"X-Agent-Key": key, "A2A-Version": "1.0"},
                json=body,
                timeout=30,
            ))
            await asyncio.sleep(0.05)
            assert not task.done()
            started = time.perf_counter()
            health = await http.get("/api/health", timeout=5)
            elapsed = time.perf_counter() - started
            filed = await task
            return elapsed, health.status_code, filed

    elapsed, health_code, filed = asyncio.run(run())
    assert health_code == 200
    assert elapsed < 0.2, elapsed
    assert filed.status_code == 200, filed.text
    assert "too many pages" in _reply(filed.json())
    assert "took too long" not in _reply(filed.json()).lower()
    client.close()


def test_pay_lane_runs_while_asks_wait(tmp_path):
    database = DB(tmp_path / "lane.db")
    asks_for = database.create_business("hosted", 10000, "{}", {})
    pays_for = database.create_business("hosted", 10000, "{}", {})
    gate = threading.Event()

    def slow():
        gate.wait(250)
        return {"ok": True, "text": "ask"}

    def pay():
        return {"ok": True, "text": "paid"}

    jobs = [ai_jobs.start(database, asks_for, "ask", slow) for _ in range(9)]
    time.sleep(0.2)
    try:
        started = time.monotonic()
        result = ai_jobs.call(database, pays_for, "pay", pay)
        elapsed = time.monotonic() - started
    finally:
        gate.set()
        for job in jobs:
            ai_jobs.wait(database, asks_for, job, timeout=3)
    assert elapsed < 2, elapsed
    assert result["status"] == "done"
    assert result["result"]["text"] == "paid"


def test_abandoned_job_never_calls_the_model_and_returns_quota(tmp_path):
    database = DB(tmp_path / "gone.db")
    business = database.create_business("hosted", 10000, "{}", {})
    day = "2026-12-25"
    wallet = "0x" + "ab" * 20
    database.conn.execute(
        "INSERT INTO demo_jobs(day, wallet, n) VALUES(?,?,1)",
        (day, wallet),
    )
    database.conn.commit()
    gate = threading.Event()
    called = []

    def block():
        gate.wait(30)
        return {"ok": True, "text": "held"}

    def stub():
        called.append(1)
        return {"ok": True, "text": "ran"}

    quota = {"day": day, "wallet": wallet, "kind": "ask", "budget": "public", "ip": ""}
    try:
        for _ in range(4):
            ai_jobs.start(database, business, "ask", block)
        time.sleep(0.5)
        job = ai_jobs.start(database, business, "ask", stub, quota=quota)
        ai_jobs.abandon(job)
        time.sleep(0.5)
        assert called == []
        row = database.conn.execute(
            "SELECT n FROM demo_jobs WHERE day=? AND wallet=?",
            (day, wallet),
        ).fetchone()
        assert int(row["n"]) == 0
    finally:
        gate.set()


def test_expired_job_is_dropped(tmp_path):
    database = DB(tmp_path / "late.db")
    business = database.create_business("hosted", 10000, "{}", {})
    called = []

    def stub():
        called.append(1)
        return {"ok": True, "text": "ran"}

    job = ai_jobs.start(database, business, "ask", stub, deadline_s=-1)
    time.sleep(0.5)
    row = database.get_ai_job(business, job)
    assert called == []
    assert row["status"] == "failed"


def test_health_does_not_call_the_browser(monkeypatch, tmp_path):
    calls = []

    def boom(*_args, **_kwargs):
        calls.append(1)
        raise AssertionError("browser health was called")

    monkeypatch.setattr(browser_status, "browser_state", boom)
    client = _fresh(
        monkeypatch, tmp_path,
        BROWSER_URL="http://127.0.0.1:9",
        BROWSER_TOKEN="browser-test-token",
    )
    # The read burst is 100. The rest wait out the refill instead of a two-minute clock.
    for index in range(120):
        health = client.get("/api/health")
        if health.status_code == 429:
            time.sleep(0.6)
            health = client.get("/api/health")
        assert health.status_code == 200, health.text
        assert health.json()["browser"] == "asleep"
        if index == 0:
            assert calls == []
    assert calls == []
    client.close()
