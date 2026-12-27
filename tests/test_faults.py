"""The five faults found on this branch before the next part."""

import asyncio
import socket
import threading
import time

import httpx
import uvicorn

import a2a_budget
import agents_parse
import ai_jobs
from a2a_budget import BodyStopped, read_http_body, replay_http
from agents_parse import PAYS_DOLLARS, parse_invoice
from db import DB
from tests.test_api import _fresh


def _port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _serve(app, port: int) -> uvicorn.Server:
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", access_log=False)
    server = uvicorn.Server(config)
    server.install_signal_handlers = lambda: None
    threading.Thread(target=server.run, name=f"ab-fault-{port}", daemon=True).start()
    return server


def _wait_up(port: int) -> None:
    last = ""
    for _ in range(80):
        try:
            response = httpx.get(f"http://127.0.0.1:{port}/api/health", timeout=0.4)
            if response.status_code == 200:
                return
            last = str(response.status_code)
        except httpx.HTTPError as exc:
            last = type(exc).__name__
        time.sleep(0.05)
    raise RuntimeError(f"not up {last}")


def test_a_disconnect_ends_and_the_replay_hands_on():
    calls = {"n": 0}

    async def receive():
        calls["n"] += 1
        return {"type": "http.disconnect"}

    async def run():
        try:
            await read_http_body(receive, 1000)
        except BodyStopped as exc:
            kind = exc.kind
        else:
            kind = ""
        replay = replay_http(receive, b"{}")
        first = await replay()
        second = await replay()
        return kind, first, second

    kind, first, second = asyncio.run(run())
    assert kind == "gone"
    assert calls["n"] == 2
    assert first["body"] == b"{}"
    assert second["type"] == "http.disconnect"


def test_an_endless_empty_body_stops(monkeypatch):
    monkeypatch.setattr(a2a_budget, "BODY_IDLE_S", 2.0)

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": True}

    async def run():
        try:
            await read_http_body(receive, 1000)
        except BodyStopped as exc:
            return exc.kind
        return ""

    started = time.monotonic()
    assert asyncio.run(run()) == "slow"
    assert time.monotonic() - started < 1


def test_a_dropped_caller_does_not_freeze_the_next_one(monkeypatch, tmp_path):
    monkeypatch.setattr(a2a_budget, "BODY_IDLE_S", 0.4)
    client = _fresh(monkeypatch, tmp_path, mode="demo", DEMO_PUBLIC="1")
    port = _port()
    server = _serve(client.app, port)
    try:
        _wait_up(port)
        dropped = socket.create_connection(("127.0.0.1", port), timeout=2)
        dropped.sendall(b"POST /a2a HTTP/1.1\r\nHost: betty\r\nContent-Length: 1000\r\n\r\npart")
        dropped.close()
        started = time.perf_counter()
        health = httpx.get(f"http://127.0.0.1:{port}/api/health", timeout=2)
        assert health.status_code == 200, health.text
        assert time.perf_counter() - started < 1
        held = socket.create_connection(("127.0.0.1", port), timeout=2)
        held.sendall(b"POST /api/auth/nonce HTTP/1.1\r\nHost: betty\r\nContent-Length: 400\r\n\r\n")
        held.settimeout(2)
        data = b""
        while b"took too long" not in data and len(data) < 4000:
            piece = held.recv(1024)
            if not piece:
                break
            data += piece
        held.close()
        assert b"took too long" in data
        again = httpx.get(f"http://127.0.0.1:{port}/api/health", timeout=2)
        assert again.status_code == 200, again.text
    finally:
        server.should_exit = True
        client.close()


def test_euro_amounts_are_not_filed_as_dollars():
    small = parse_invoice("Gesamt 45,00 €\nRechnung 15")
    assert small["amount_cents"] == 0
    assert small["ask_amount"] is True
    assert "45,00" in small["money_text"] and "€" in small["money_text"]
    grouped = parse_invoice("Gesamtbetrag 1.245,00 €\nRechnung 16")
    assert grouped["amount_cents"] == 0
    assert grouped["amount_cents"] != 24500
    assert "1.245,00" in grouped["money_text"]
    dollars = parse_invoice("Invoice INV-10\nTotal $45.00\n")
    assert dollars["amount_cents"] == 4500
    assert dollars["ask_amount"] is False
    assert PAYS_DOLLARS.startswith("Betty pays in dollars")


def test_finished_and_abandoned_ids_are_dropped(tmp_path):
    database = DB(tmp_path / "forget.db")
    business = database.create_business("hosted", 10000, "{}", {})

    def stub():
        return {"ok": True, "text": "ran"}

    done = [ai_jobs.start(database, business, "ask", stub) for _ in range(20)]
    for job in done:
        ai_jobs.wait(database, business, job, timeout=5)
    assert ai_jobs._FINISHED.isdisjoint(done)
    assert ai_jobs._GONE.isdisjoint(done)
    gate = threading.Event()
    started = threading.Event()

    def slow():
        started.set()
        gate.wait(5)
        return {"ok": True, "text": "ran"}

    held = ai_jobs.start(database, business, "ask", slow)
    assert started.wait(2)
    ai_jobs.abandon(held)
    gate.set()
    ai_jobs.wait(database, business, held, timeout=5)
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline and (held in ai_jobs._FINISHED or held in ai_jobs._GONE):
        time.sleep(0.05)
    assert held not in ai_jobs._FINISHED
    assert held not in ai_jobs._GONE


def _pause(seconds, conn):
    time.sleep(float(seconds))
    conn.send(("paused",))
    conn.close()


def test_a_moving_body_outlasts_the_idle_gap(monkeypatch):
    monkeypatch.setattr(a2a_budget, "BODY_IDLE_S", 0.35)
    left = [b"x" * 50] * 6

    async def receive():
        await asyncio.sleep(0.2)
        piece = left.pop(0) if left else b""
        return {"type": "http.request", "body": piece, "more_body": bool(left)}

    async def run():
        return await read_http_body(receive, a2a_budget.BODY_MAX)

    started = time.monotonic()
    body = asyncio.run(run())
    elapsed = time.monotonic() - started
    assert body == b"x" * 300
    assert elapsed > 1.0


def test_silence_ends_a_body_that_stops(monkeypatch):
    monkeypatch.setattr(a2a_budget, "BODY_IDLE_S", 0.3)
    sent = {"n": 0}

    async def receive():
        sent["n"] += 1
        if sent["n"] == 1:
            return {"type": "http.request", "body": b"hi", "more_body": True}
        await asyncio.sleep(5)
        return {"type": "http.request", "body": b"late", "more_body": False}

    async def run():
        try:
            await read_http_body(receive, a2a_budget.BODY_MAX)
        except BodyStopped as exc:
            return exc.kind
        return ""

    started = time.monotonic()
    assert asyncio.run(run()) == "slow"
    elapsed = time.monotonic() - started
    assert 0.2 < elapsed < 1.5


def test_a_drip_stops_at_the_upper_end(monkeypatch):
    monkeypatch.setattr(a2a_budget, "BODY_IDLE_S", 2.0)
    monkeypatch.setattr(a2a_budget, "BODY_TOTAL_MAX_S", 0.35)
    monkeypatch.setattr(a2a_budget, "BODY_SLOW_BPS", 1)

    async def receive():
        await asyncio.sleep(0.05)
        return {"type": "http.request", "body": b"z", "more_body": True}

    async def run():
        try:
            await read_http_body(receive, a2a_budget.BODY_MAX)
        except BodyStopped as exc:
            return exc.kind
        return ""

    started = time.monotonic()
    assert asyncio.run(run()) == "slow"
    elapsed = time.monotonic() - started
    assert 0.2 < elapsed < 1.2


def test_capital_dollar_invoices_are_read_and_foreign_money_is_not():
    caps = parse_invoice("SUBTOTAL 100.00\nTAX 8.10\nTOTAL 108.10\nInvoice INV-21")
    assert caps["amount_cents"] == 10810
    assert caps["ask_amount"] is False
    assert "needs review" not in caps["flags"]
    small = parse_invoice("subtotal 100.00\ntax 8.10\ntotal 108.10\nInvoice INV-22")
    assert small["amount_cents"] == 10810
    assert small["ask_amount"] is False
    assert parse_invoice("TAX 8.10\nInvoice INV-23")["amount_cents"] == 810
    assert parse_invoice("AMT 60.00\nInvoice INV-24")["amount_cents"] == 6000
    assert parse_invoice("45.00 DUE\nInvoice INV-25")["amount_cents"] == 4500
    neighbour = parse_invoice("SUBTOTAL 100.00\nTRY 8.10\nTOTAL 108.10\nInvoice INV-26")
    assert neighbour["amount_cents"] == 0
    assert neighbour["ask_amount"] is True
    assert neighbour["payable"] is False
    for text in (
        "Total GBP 45.00\nInvoice INV-27",
        "Total £45.00\nInvoice INV-28",
        "Total EUR 45.00\nInvoice INV-29",
        "Gesamt 45,00 €\nRechnung 30",
        "Total JPY 4,500\nInvoice INV-31",
        "Total ¥4,500\nInvoice INV-32",
        "Total MXN 45.00\nInvoice INV-33",
        "Total 45.00 MXN\nInvoice INV-34",
    ):
        parsed = parse_invoice(text)
        assert parsed["amount_cents"] == 0, text
        assert parsed["ask_amount"] is True, text


def test_a_named_currency_is_never_filed_as_dollars():
    """Own invoices. A code or sign anywhere blocks a dollar filing. A word-code asks."""
    beside = parse_invoice("Design EUR 640.00\nTotal 640.00\nInvoice BX-18")
    assert beside["amount_cents"] == 0
    assert beside["amount_cents"] != 64000
    assert beside["ask_amount"] is True
    assert beside["payable"] is False
    assert "EUR" in beside["money_text"]
    later = parse_invoice("Total 220.00\nSend 220.00 GBP before August\nInvoice BX-19")
    assert later["amount_cents"] == 0
    assert later["ask_amount"] is True
    assert later["payable"] is False
    away = parse_invoice("Every figure is in EUR\nWork 80.00\nTotal 80.00\nInvoice BX-20")
    assert away["amount_cents"] == 0
    assert away["ask_amount"] is True
    assert away["payable"] is False
    assert "EUR" in away["money_text"]
    word = parse_invoice("PRICE FOR ALL 60.00\nInvoice BX-21")
    assert word["amount_cents"] == 0
    assert word["ask_amount"] is True
    assert word["payable"] is False
    both = parse_invoice("Total $40.00\nAlso GBP 10.00\nInvoice BX-22")
    assert both["amount_cents"] == 0
    assert both["ask_amount"] is True
    assert both["payable"] is False
    mark = parse_invoice("Prices are in €\nTotal 15.00\nInvoice BX-23")
    assert mark["amount_cents"] == 0
    assert mark["ask_amount"] is True
    assert "€" in mark["money_text"]
    plain = parse_invoice("SUBTOTAL 100.00\nTAX 8.10\nTOTAL 108.10\nInvoice BX-24")
    assert plain["amount_cents"] == 10810
    assert plain["ask_amount"] is False
    dollars = parse_invoice("Parts 40.00\nTotal $40.00\nInvoice BX-25")
    assert dollars["amount_cents"] == 4000
    assert dollars["ask_amount"] is False


def test_letters_on_a_dollar_sign_are_not_us_dollars():
    """A letter glued to $ names another dollar. US$ is still dollars."""
    for text in (
        "Total C$ 75.00\nInvoice BX-30",
        "Total CA$75.00\nInvoice BX-31",
        "Total A$80.00\nInvoice BX-32",
        "Total HK$ 18.00\nInvoice BX-33",
    ):
        parsed = parse_invoice(text)
        assert parsed["amount_cents"] == 0, text
        assert parsed["ask_amount"] is True, text
        assert parsed["payable"] is False, text
        assert "$" in parsed["money_text"], text
    us = parse_invoice("Total US$ 90.00\nInvoice BX-34")
    assert us["amount_cents"] == 9000
    assert us["ask_amount"] is False
    plain = parse_invoice("Total $90.00\nInvoice BX-35")
    assert plain["amount_cents"] == 9000
    assert plain["ask_amount"] is False


def test_a_pdf_page_that_never_ends_is_stopped():
    started = time.monotonic()
    msg = agents_parse._run_bounded(_pause, (30,), 0.4)
    assert msg is None
    assert time.monotonic() - started < 2
