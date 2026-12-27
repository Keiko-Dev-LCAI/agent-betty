"""Partner reads, supplier sends, waiting runs, and carrier checks stay off the owner's live allowance."""

import importlib.util
import time
from pathlib import Path

import gateway
import quota
from agents_a2a import LIMIT_TEXT, USDOT_DAY_CAP, BettyHandler, create_partner, lookup_usdot
from db import DB
from tests.test_gateway import Box, _bills

ROOT = Path(__file__).resolve().parents[1]
WALLET = "0x" + "c4" * 20


def _handler(tmp_path, monkeypatch, **over):
    database = DB(tmp_path / "bn.db")
    box = Box(database, demo_job_cap=1, demo_runs_cap=10, partner_read_cap=10, **over)
    database.create_business("demo", 10000, "{}", {"pay": "auto", "read": "auto", "review": "auto", "chat": "auto"})
    business_id = database.businesses()[0]["id"]
    database.add_member(business_id, WALLET, "owner", "active", WALLET)
    partner, _secret = create_partner(
        database, business_id, "Moss Ferry", "v-moss", "Moss Ferry Goods", "MF-4418", "", "",
    )
    calls = {"n": 0}

    class Fake:
        def chat(self, _job, _messages, max_tokens=256, require_json=True):
            calls["n"] += 1
            return {
                "ok": True,
                "content": '{"skill":"send-invoice"}',
                "job_id": "local-moss",
                "delivered": True,
                "cost_milli": 0,
                "model": "mistral-small:24b",
            }

    monkeypatch.setattr(gateway, "open_client", lambda *_args, **_kwargs: Fake())
    return BettyHandler(box), partner, calls, database


def _invoice(number: str) -> str:
    return f"INVOICE NO: {number}\nFROM: MOSS FERRY\nCRATE 18.00\nTOTAL 18.00"


def _reads(database, day: str, partner_id: str) -> int:
    row = database._one(
        "SELECT n FROM partner_reads WHERE day=? AND partner_id=?",
        (day, partner_id),
    )
    return int(row["n"]) if row else 0


def test_twelve_partner_invoices_leave_the_owner_ask(tmp_path, monkeypatch):
    handler, partner, calls, database = _handler(tmp_path, monkeypatch)
    day = quota.pay_day()
    for turn in range(1, 11):
        reply = handler._file(partner, _invoice(f"MF-4418-{turn:02d}"), "")
        assert "filed" in reply.lower(), reply
    assert calls["n"] == 10
    assert _bills(database, partner["business_id"]) == 10
    assert _reads(database, day, partner["id"]) == 10
    assert database.job_total(day) == 0
    assert database.job_total(day, "tester_jobs") == 0
    for turn in (11, 12):
        reply = handler._file(partner, _invoice(f"MF-4418-{turn:02d}"), "")
        assert reply == LIMIT_TEXT
    assert calls["n"] == 10
    assert _bills(database, partner["business_id"]) == 10
    assert gateway.take(handler.box, WALLET, "ask")[0] == ""
    assert database.job_total(day) == 1
    assert database.ask_total(day, WALLET) == 1


def test_practice_runs_do_not_take_live_slots(tmp_path):
    database = DB(tmp_path / "practice.db")
    box = Box(database, ai_mode="mock", demo_job_cap=1)
    day = quota.pay_day()
    assert gateway.take(box, WALLET, "ask") == ("", None)
    assert gateway.take(box, WALLET, "office") == ("", None)
    assert gateway.take(box, WALLET, "pay") == ("", None)
    assert database.job_total(day) == 0
    assert database._one("SELECT n FROM demo_pay_runs WHERE day=? AND wallet=?", (day, WALLET)) is None
    box.ai_mode = "live"
    assert gateway.take(box, WALLET, "ask")[0] == ""
    assert database.job_total(day) == 1


def test_confirm_waits_do_not_hold_a_browser_slot(tmp_path):
    database = DB(tmp_path / "wait.db")
    parked = []
    for turn, mark in enumerate((0x41, 0x42, 0x43, 0x44), start=1):
        wallet = "0x" + format(mark, "02x") * 20
        run_id = database.create_run(f"biz-moss-{turn}", f"bill-moss-{turn}", wallet, 1, True, 3)
        assert run_id
        database.update_run(run_id, status="confirm", last_message="Ready.")
        parked.append(run_id)
    fifth = database.create_run("biz-moss-5", "bill-moss-5", "0x" + format(0x45, "02x") * 20, 1, True, 3)
    assert fifth
    assert database.get_run("biz-moss-5", fifth)["status"] == "starting"
    assert database.create_run("biz-moss-1", "bill-moss-again", "0x" + format(0x41, "02x") * 20, 1, True, 3) is None
    assert len(parked) == 4


def _carrier(number: str) -> dict:
    return {
        "result": {
            "task": {
                "artifacts": [{
                    "parts": [{
                        "data": {
                            "tool": "lookup_fmcsa_carrier",
                            "found": True,
                            "carrier": {"name": "MOSS FREIGHT", "operatingStatus": "ACTIVE"},
                        }
                    }]
                }]
            }
        }
    }


def test_usdot_lookups_reset_on_the_next_day_and_a_miss_is_not_cached(tmp_path, monkeypatch):
    monkeypatch.setenv("BETTY_MODE", "self-hosted")
    database = DB(tmp_path / "usdot.db")
    database.create_business("demo", 10000, "{}", {"pay": "auto", "read": "auto", "review": "auto", "chat": "auto"})
    business_id = database.businesses()[0]["id"]
    database.conn.execute(
        "INSERT INTO agent_settings(business_id, truck_check, sanctions_check) VALUES(?,1,0)",
        (business_id,),
    )
    database.conn.commit()
    seen = []

    def transport(payload):
        text = payload["params"]["message"]["parts"][0]["text"]
        seen.append(text)
        number = text.rsplit(" ", 1)[-1]
        return _carrier(number)

    numbers = [f"88012{turn:02d}" for turn in range(1, 8)]
    assert USDOT_DAY_CAP == 5
    for number in numbers[:5]:
        got = lookup_usdot(number, transport=transport, db=database, day="2026-11-02")
        assert got["display"].startswith("Found:"), got
    blocked = lookup_usdot("8801299", transport=transport, db=database, day="2026-11-02")
    assert blocked["display"] == "couldn't check right now"
    assert blocked.get("failed") is True
    assert len(seen) == 5
    for number in numbers[5:]:
        got = lookup_usdot(number, transport=transport, db=database, day="2026-11-03")
        assert got["display"].startswith("Found:"), got
    assert len(seen) == 7
    assert database._one("SELECT n FROM usdot_days WHERE day=?", ("2026-11-02",))["n"] == 5
    assert database._one("SELECT n FROM usdot_days WHERE day=?", ("2026-11-03",))["n"] == 2

    handler = BettyHandler(Box(database, ai_mode="mock", api_key="", mode="self-hosted"))
    partner = {"business_id": business_id, "id": "moss-partner"}
    calls = {"n": 0}

    def missed(number, transport=None, db=None, day=None, mode=None):
        calls["n"] += 1
        return {"display": "couldn't check right now", "raw": "", "failed": True}

    monkeypatch.setattr("agents_a2a.lookup_usdot", missed)
    first = handler._maybe_truck(partner, "8801308")
    assert first["answer"] == "couldn't check right now"
    assert database._one("SELECT usdot FROM usdot_cache WHERE usdot=?", ("8801308",)) is None
    handler._maybe_truck(partner, "8801308")
    assert calls["n"] == 2

    def found(number, transport=None, db=None, day=None, mode=None):
        calls["n"] += 1
        return {
            "display": "Found: yes. Operating status: ACTIVE. Carrier: MOSS FREIGHT.",
            "raw": '{"carrier":"MOSS FREIGHT"}',
        }

    monkeypatch.setattr("agents_a2a.lookup_usdot", found)
    cached = handler._maybe_truck(partner, "8801309")
    assert cached["answer"].startswith("Found:")
    again = handler._maybe_truck(partner, "8801309")
    assert again["answer"] == cached["answer"]
    assert calls["n"] == 3


def test_a_demo_practice_answer_is_not_saved_as_a_real_carrier(tmp_path, monkeypatch):
    database = DB(tmp_path / "usdot-demo.db")
    database.create_business("demo", 10000, "{}", {"pay": "auto", "read": "auto", "review": "auto", "chat": "auto"})
    business_id = database.businesses()[0]["id"]
    database.conn.execute(
        "INSERT INTO agent_settings(business_id, truck_check, sanctions_check) VALUES(?,1,0)",
        (business_id,),
    )
    database.conn.commit()
    saved = "9" * 7
    fresh = "8" * 7
    real = "Found: yes. Operating status: ACTIVE. Carrier: MOSS FREIGHT."
    database.conn.execute(
        "INSERT INTO usdot_cache(usdot, answer, sha, fetched_at) VALUES(?,?,?,?)",
        (saved, real, "saved", time.time()),
    )
    database.conn.commit()
    partner = {"business_id": business_id, "id": "moss-partner"}
    calls = {"n": 0}

    def practice(_number, transport=None, db=None, day=None, mode=None):
        calls["n"] += 1
        return {"display": "Found: practice carrier.", "raw": "practice", "practice": True}

    monkeypatch.setattr("agents_a2a.lookup_usdot", practice)
    demo = BettyHandler(Box(database, ai_mode="mock", api_key="", mode="demo"))
    shown = demo._maybe_truck(partner, saved)
    assert shown["answer"].startswith("Found: practice")
    assert database._one("SELECT answer FROM usdot_cache WHERE usdot=?", (saved,))["answer"] == real
    demo._maybe_truck(partner, fresh)
    assert database._one("SELECT usdot FROM usdot_cache WHERE usdot=?", (fresh,)) is None
    hosted = BettyHandler(Box(database, ai_mode="mock", api_key="", mode="self-hosted"))
    again = hosted._maybe_truck(partner, saved)
    assert again["answer"] == real
    assert calls["n"] == 2

    def found(_number, transport=None, db=None, day=None, mode=None):
        calls["n"] += 1
        return {"display": real, "raw": real}

    monkeypatch.setattr("agents_a2a.lookup_usdot", found)
    looked = hosted._maybe_truck(partner, fresh)
    assert looked["answer"] == real
    assert database._one("SELECT answer FROM usdot_cache WHERE usdot=?", (fresh,))["answer"] == real
    assert calls["n"] == 3


def _supplier(monkeypatch, name: str):
    folder = ROOT / "sample_supplier"
    import sys
    sys.path.insert(0, str(folder))
    spec = importlib.util.spec_from_file_location(name, folder / "app.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_fifty_supplier_sends_without_a_token_are_refused(monkeypatch):
    monkeypatch.setenv("SUPPLIER_SEND_TOKEN", "moss-send-4418")
    supplier = _supplier(monkeypatch, "betty_supplier_bn_open")
    called = {"n": 0}

    def post(*_args, **_kwargs):
        called["n"] += 1
        raise AssertionError("a public send reached Betty")

    monkeypatch.setattr(supplier.httpx, "post", post)
    from fastapi.testclient import TestClient
    client = TestClient(supplier.app, raise_server_exceptions=False)
    page = client.get("/")
    assert page.status_code == 200
    assert "Send sample invoice" not in page.text
    assert "moss-send-4418" not in page.text
    for _turn in range(50):
        response = client.post("/send", data={"kind": "dairy"})
        assert response.status_code == 403, response.text
        assert "refused" in response.text.lower()
        assert "Send sample invoice" not in response.text
    assert called["n"] == 0


def test_supplier_sends_stop_on_the_supplier_budget(monkeypatch):
    monkeypatch.setenv("SUPPLIER_SEND_TOKEN", "moss-send-4418")
    monkeypatch.setenv("SUPPLIER_DAILY_SENDS", "2")
    monkeypatch.setenv("BETTY_AGENT_KEY", "abk_moss_only")
    supplier = _supplier(monkeypatch, "betty_supplier_bn_budget")
    monkeypatch.setattr(supplier, "_key", lambda: "abk_moss_only")
    called = {"n": 0}

    class Fake:
        def json(self):
            return {"result": {"task": {"status": {"message": {"parts": [{"text": "filed MF-4418"}]}}}}}

    def post(*_args, **_kwargs):
        called["n"] += 1
        return Fake()

    monkeypatch.setattr(supplier.httpx, "post", post)
    from fastapi.testclient import TestClient
    client = TestClient(supplier.app, raise_server_exceptions=False)
    for _turn in range(2):
        sent = client.post("/send", data={"kind": "dairy", "token": "moss-send-4418"})
        assert sent.status_code == 200, sent.text
        assert "filed MF-4418" in sent.text
    blocked = client.post("/send", data={"kind": "dairy", "token": "moss-send-4418"})
    assert blocked.status_code == 403, blocked.text
    assert "daily limit" in blocked.text.lower()
    assert called["n"] == 2
