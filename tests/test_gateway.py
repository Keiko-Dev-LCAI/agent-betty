"""Every live model call goes through the budget gateway. A2A reads count."""

from pathlib import Path

import gateway
import quota
from agents_a2a import LIMIT_TEXT, BettyHandler, create_partner
from db import DB

ROOT = Path(__file__).resolve().parents[1]
SKIP = {"tests", "tests_live", "__pycache__"}
WALLET = "0x" + "ab" * 20


class FakeClient:
    def __init__(self):
        self.calls = 0

    def chat(self, _job, _messages, max_tokens=256, require_json=True):
        self.calls += 1
        return {
            "ok": True,
            "content": '{"skill":"send-invoice"}',
            "job_id": "local-read",
            "delivered": True,
            "cost_milli": 0,
            "model": "mistral-small:24b",
        }


class Box:
    def __init__(self, database, **over):
        self.db = database
        self.mode = "demo"
        self.ai_mode = "live"
        self.api_key = "test-key"
        self.owner_wallet = ""
        self.demo_job_cap = 60
        self.demo_ask_cap = 10
        self.demo_lcai_cap = 8
        self.tester_job_cap = 200
        self.tester_lcai_cap = 20
        self.demo_summary_cap = 2
        self.demo_form_cap = 3
        self.demo_pay_cap = 3
        self.demo_runs_cap = 1
        self.partner_read_cap = 10
        self.base_url = "https://chat.example/v1"
        self.models = {"read": "mistral-small:24b"}
        self.pay_tested = []
        for key, value in over.items():
            setattr(self, key, value)


def _handler(tmp_path, monkeypatch, **over):
    database = DB(tmp_path / "gateway.db")
    box = Box(database, **over)
    database.create_business("demo", 10000, "{}", {"pay": "auto", "read": "auto", "review": "auto", "chat": "auto"})
    business_id = database.businesses()[0]["id"]
    database.add_member(business_id, WALLET, "owner", "active", WALLET)
    partner, _secret = create_partner(database, business_id, "Sample Supplier", "v-dairy", "Northpier Dairy Co-op", "ND-300", "", "")
    fake = FakeClient()
    monkeypatch.setattr(gateway, "open_client", lambda *_args, **_kwargs: fake)
    return BettyHandler(box), partner, fake, database


def _invoice(number: str) -> str:
    return f"INVOICE NO: {number}\nFROM: NORTHPIER DAIRY\nCREAM 12.00\nTOTAL 12.00"


def _bills(database, business_id: str) -> int:
    row = database._one("SELECT COUNT(*) AS n FROM agent_bills WHERE business_id=?", (business_id,))
    return int(row["n"])


def test_lightchain_is_only_built_in_the_gateway():
    hits = []
    for path in ROOT.rglob("*.py"):
        if any(part in SKIP for part in path.parts):
            continue
        if path.name == "gateway.py":
            continue
        if "Lightchain(" in path.read_text(encoding="utf-8"):
            hits.append(str(path.relative_to(ROOT)))
    assert hits == []
    assert "Lightchain(" in (ROOT / "gateway.py").read_text(encoding="utf-8")


def _partner_reads(database, day: str, partner_id: str) -> int:
    row = database._one(
        "SELECT n FROM partner_reads WHERE day=? AND partner_id=?",
        (day, partner_id),
    )
    return int(row["n"]) if row else 0


def test_a2a_read_counts_and_stops_at_the_partner_budget(tmp_path, monkeypatch):
    handler, partner, fake, database = _handler(tmp_path, monkeypatch, partner_read_cap=1)
    day = quota.pay_day()
    first = handler._file(partner, _invoice("H-01"), "")
    assert "filed" in first.lower()
    assert fake.calls == 1
    assert database.job_total(day) == 0
    assert database.job_total(day, "tester_jobs") == 0
    assert _partner_reads(database, day, partner["id"]) == 1
    assert _bills(database, partner["business_id"]) == 1
    second = handler._file(partner, _invoice("H-02"), "")
    assert second == LIMIT_TEXT
    assert fake.calls == 1
    assert database.job_total(day) == 0
    assert _bills(database, partner["business_id"]) == 1


def test_a2a_read_does_not_use_the_tester_allowance(tmp_path, monkeypatch):
    handler, partner, fake, database = _handler(tmp_path, monkeypatch, tester_job_cap=1, demo_runs_cap=10)
    database.add_tester(WALLET)
    day = quota.pay_day()
    first = handler._file(partner, _invoice("T-01"), "")
    assert "filed" in first.lower()
    assert database.job_total(day) == 0
    assert database.job_total(day, "tester_jobs") == 0
    assert _partner_reads(database, day, partner["id"]) == 1
    assert gateway.take(handler.box, WALLET, "ask")[0] == ""
    assert database.job_total(day, "tester_jobs") == 1
    assert fake.calls == 1
    assert _bills(database, partner["business_id"]) == 1


def test_a_partner_read_does_not_open_on_the_owner_allowance(tmp_path, monkeypatch):
    handler, partner, fake, database = _handler(tmp_path, monkeypatch)
    handler.box.owner_wallet = WALLET
    database.add_tester(WALLET)
    seen = {}

    def spy(box, models=None, wallet=""):
        seen["wallet"] = wallet
        seen["budget"] = gateway.budget_kind(box, wallet)
        return fake

    monkeypatch.setattr(gateway, "open_client", spy)
    filed = handler._file(partner, _invoice("KILN-5520"), "")
    assert "filed" in filed.lower()
    assert seen["wallet"] == ""
    assert seen["budget"] == "public"
    assert gateway.budget_kind(handler.box, WALLET) == "tester"
    day = quota.pay_day()
    assert database.job_total(day) == 0
    assert database.job_total(day, "tester_jobs") == 0
    assert database.lcai_snapshot(day, "tester_lcai") == (0, 0)


def test_a_missed_read_gives_the_slot_back(tmp_path, monkeypatch):
    handler, partner, fake, database = _handler(tmp_path, monkeypatch)

    def missed(*_args, **_kwargs):
        fake.calls += 1
        return {"ok": True, "content": "not json", "job_id": "", "delivered": False, "cost_milli": 0}

    fake.chat = missed
    day = quota.pay_day()
    handler._file(partner, _invoice("M-01"), "")
    assert database.job_total(day) == 0
    assert _partner_reads(database, day, partner["id"]) == 0
