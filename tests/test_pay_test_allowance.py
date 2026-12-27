"""A pay test has its own three runs. It does not spend the visitor's pay runs.

The three runs are taken together. A short day, a short network, or a used
allowance writes nothing and says when the allowance returns. The shared job,
network, and LCAI caps still stop a run.
"""

import inspect
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

import gateway
import payrun
import quota
from budget import BUDGET_MESSAGE, DemoBudget
from db import DB
from lightchain import FEE_MILLI, LightchainError
from payrun import PayError, _finish_pay_test

ROOT = Path(__file__).resolve().parents[1]
WALLET = "0x" + "cd" * 20
OTHER = "0x" + "ab" * 20
NET = "203.0.113.44"


class Box:
    def __init__(self, database, **over):
        self.db = database
        self.mode = "demo"
        self.ai_mode = "live"
        self.owner_wallet = ""
        self.demo_admins = set()
        self.demo_job_cap = 60
        self.demo_ask_cap = 10
        self.demo_lcai_cap = 8
        self.tester_job_cap = 200
        self.tester_lcai_cap = 20
        self.demo_summary_cap = 2
        self.demo_form_cap = 3
        self.demo_pay_cap = 3
        self.demo_runs_cap = 3
        self.demo_ip_cap = 8
        self.demo_reserved = 0
        for key, value in over.items():
            setattr(self, key, value)


def _box(tmp_path, **over):
    database = DB(tmp_path / "allowance.db")
    return Box(database, **over), database


def _n(database, table, day, wallet):
    row = database._one(f"SELECT n FROM {table} WHERE day=? AND wallet=?", (day, wallet))  # noqa: S608  the name is a fixed identifier or an allowlist; values are bound
    return int(row["n"]) if row else 0


def _ip(database, day):
    row = database._one("SELECT n FROM demo_ip_jobs WHERE day=? AND ip=?", (day, NET))
    return int(row["n"]) if row else 0


def _runs(database):
    return int(database._one("SELECT COUNT(*) AS n FROM runs")["n"])


def _spec(database, box):
    business = database.create_business("demo", 50000, "{}", {})
    spec = {
        "ai_mode": "live",
        "browser_url": "http://127.0.0.1:9",
        "sample_host": "127.0.0.1",
        "sample_origin": "http://127.0.0.1:9",
        "business_id": business,
        "wallet": WALLET,
        "mode": "demo",
        "timeout": 5,
        "model": "mistral-small:24b",
        "max_runs": 1,
        "browser_cap": 0,
        "username": "",
        "password": "",
        "reserve_pay": lambda: (_ for _ in ()).throw(AssertionError("a pay test used a visitor pay slot")),
        "reserve_pay_test": lambda: gateway.take_many(box, WALLET, "pay_test", quota.PAY_TEST_RUNS),
    }
    return spec


def _paid_drive(db, run_id, _spec):
    db.update_run(run_id, status="paid", ended_at="2026-12-22T12:00:00Z", last_message="Paid.")


def test_the_default_totals_fit_one_pay_test():
    src = inspect.getsource(gateway.caps)
    server = (ROOT / "server.py").read_text(encoding="utf-8")
    assert '_env_int("DEMO_DAILY_JOB_CAP", 60)' in server
    assert '_env_int("DEMO_RESERVED_JOBS", 12)' in server
    assert '_env_int("DEMO_IP_JOBS_PER_DAY", 8)' in server
    assert '_env_int("DEMO_DAILY_LCAI_CAP", 8)' in server
    assert '_env_int("TESTER_DAILY_JOB_CAP", 200)' in server
    assert '_env_int("TESTER_DAILY_LCAI_CAP", 20)' in server
    assert "pay_test" in src
    runs = quota.PAY_TEST_RUNS
    assert quota.public_ceiling(60, 12) >= runs
    assert 8 >= runs
    assert 200 >= runs
    worst = max(FEE_MILLI.values()) * payrun.STEP_CAP * runs
    assert worst <= 8 * 1000
    assert worst <= 20 * 1000


def test_the_refusal_names_the_next_eastern_day():
    zone = ZoneInfo("America/New_York")
    afternoon = datetime(2026, 12, 22, 15, 0, tzinfo=zone)
    late = datetime(2026, 12, 22, 23, 30, tzinfo=zone)
    early = datetime(2026, 12, 23, 0, 30, tzinfo=zone)
    assert quota.works_again(afternoon) == "It works again on December 23, 2026, Eastern Time."
    assert quota.works_again(late) == "It works again on December 23, 2026, Eastern Time."
    assert quota.works_again(early) == "It works again on December 24, 2026, Eastern Time."
    told = quota.pay_test_message("pay_test", afternoon)
    assert told.startswith("This wallet has used its pay test for today.")
    assert told.count("It works again on") == 1
    assert "December 23, 2026, Eastern Time." in told


def test_a_sample_pay_then_a_pay_test_starts_all_three(tmp_path, monkeypatch):
    monkeypatch.setattr(payrun, "_check", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(payrun, "_drive", _paid_drive)
    box, database = _box(tmp_path)
    day = quota.pay_day()
    assert gateway.take(box, WALLET, "pay")[0] == ""
    spec = _spec(database, box)
    body = _finish_pay_test(database, spec)
    assert body["passed"] == 3
    assert body["message"] == "3 of 3 passed. This model can pay."
    assert _runs(database) == 3
    assert _n(database, "demo_pay_runs", day, WALLET) == 1
    assert _n(database, "demo_pay_tests", day, WALLET) == 3
    assert database.job_total(day) == 4
    with pytest.raises(PayError) as caught:
        _finish_pay_test(database, spec)
    assert caught.value.status == 429
    assert caught.value.message == quota.pay_test_message("pay_test")
    assert _runs(database) == 3
    assert _n(database, "demo_pay_runs", day, WALLET) == 1
    assert _n(database, "demo_pay_tests", day, WALLET) == 3
    assert database.job_total(day) == 4


def test_a_used_pay_allowance_still_allows_one_test(tmp_path):
    box, database = _box(tmp_path, demo_job_cap=60)
    day = quota.pay_day()
    for _turn in range(3):
        assert gateway.take(box, WALLET, "pay")[0] == ""
    assert gateway.take(box, WALLET, "pay")[0] == "wallet"
    reason, holds = gateway.take_many(box, WALLET, "pay_test", quota.PAY_TEST_RUNS)
    assert reason == ""
    assert len(holds) == 3
    assert _n(database, "demo_pay_runs", day, WALLET) == 3
    assert _n(database, "demo_pay_tests", day, WALLET) == 3


def test_a_short_day_uses_nothing_and_names_when(tmp_path, monkeypatch):
    monkeypatch.setattr(payrun, "_check", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(payrun, "launch", lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("a run started")))
    box, database = _box(tmp_path, demo_job_cap=2)
    day = quota.pay_day()
    assert gateway.take(box, WALLET, "pay")[0] == ""
    spec = _spec(database, box)
    with pytest.raises(PayError) as caught:
        _finish_pay_test(database, spec)
    assert caught.value.status == 429
    assert caught.value.message == quota.pay_test_message("daily")
    assert "This free demo has reached its number of tries for today." in caught.value.message
    assert caught.value.message.count("It works again on") == 1
    assert _runs(database) == 0
    assert _n(database, "demo_pay_runs", day, WALLET) == 1
    assert _n(database, "demo_pay_tests", day, WALLET) == 0
    assert database.job_total(day) == 1


def test_a_short_network_uses_nothing(tmp_path):
    box, database = _box(tmp_path, demo_ip_cap=2)
    day = quota.pay_day()
    reason, holds = gateway.take_many(box, WALLET, "pay_test", quota.PAY_TEST_RUNS, NET)
    assert reason == "ip"
    assert holds == []
    assert _ip(database, day) == 0
    assert _n(database, "demo_pay_tests", day, WALLET) == 0
    assert database.job_total(day) == 0
    assert quota.pay_test_message(reason).startswith("This free demo allows a set number of tries a day for each internet connection.")


def test_a_tester_gets_one_pay_test_on_the_tester_total(tmp_path):
    box, database = _box(tmp_path, tester_job_cap=200)
    database.add_tester(WALLET)
    day = quota.pay_day()
    reason, holds = gateway.take_many(box, WALLET, "pay_test", quota.PAY_TEST_RUNS)
    assert reason == ""
    assert len(holds) == 3
    assert database.job_total(day) == 0
    assert database.job_total(day, "tester_jobs") == 3
    assert _n(database, "demo_pay_tests", day, WALLET) == 3
    assert _n(database, "demo_pay_runs", day, WALLET) == 0
    blocked, empty = gateway.take_many(box, WALLET, "pay_test", quota.PAY_TEST_RUNS)
    assert blocked == "pay_test"
    assert empty == []
    assert database.job_total(day, "tester_jobs") == 3
    other_reason, other_holds = gateway.take_many(box, OTHER, "pay_test", quota.PAY_TEST_RUNS)
    assert other_reason == ""
    assert len(other_holds) == 3
    assert database.job_total(day) == 3


def test_a_full_tester_total_refuses_before_anything_is_written(tmp_path):
    box, database = _box(tmp_path, tester_job_cap=2)
    database.add_tester(WALLET)
    day = quota.pay_day()
    reason, holds = gateway.take_many(box, WALLET, "pay_test", quota.PAY_TEST_RUNS)
    assert reason == "tester"
    assert holds == []
    assert database.job_total(day, "tester_jobs") == 0
    assert _n(database, "demo_pay_tests", day, WALLET) == 0


def test_a_full_lcai_cap_still_stops_the_model_call(tmp_path):
    box, database = _box(tmp_path)
    day = quota.pay_day()
    reason, holds = gateway.take_many(box, WALLET, "pay_test", quota.PAY_TEST_RUNS)
    assert reason == ""
    assert len(holds) == 3
    milli, jobs = database.lcai_snapshot(day)
    assert milli == 0
    assert jobs == 0

    class Inner:
        def model_for(self, _kind):
            return "mistral-small:24b"

        def chat(self, *_args, **_kwargs):
            raise AssertionError("the model ran")

    assert database.reserve_lcai(day, 8000, 8000)
    with pytest.raises(LightchainError) as caught:
        DemoBudget(Inner(), database, cap_lcai=8).chat("pay", [{"role": "user", "content": "hi"}])
    assert str(caught.value) == BUDGET_MESSAGE


def test_practice_asks_and_takes_nothing(tmp_path, monkeypatch):
    box, database = _box(tmp_path)
    box.ai_mode = "mock"
    day = quota.pay_day()
    spec = _spec(database, box)
    spec["ai_mode"] = "mock"
    started = {"n": 0}

    def launch(_db, _spec):
        started["n"] += 1
        return {"id": "run-paid"}

    monkeypatch.setattr(payrun, "launch", launch)
    monkeypatch.setattr(payrun, "_wait", lambda *_args, **_kwargs: {"status": "paid", "last_message": "Paid."})
    body = _finish_pay_test(database, spec)
    assert started["n"] == 3
    assert body["passed"] == 3
    assert body["practice"] is True
    assert body["message"] == "Practice mode: this doesn't unlock real models"
    assert database.job_total(day) == 0
    assert _n(database, "demo_pay_tests", day, WALLET) == 0
