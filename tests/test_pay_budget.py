"""A demo pay run takes a slot from the same daily job total as Ask."""

import pytest

import gateway
import payrun
import quota
from db import DB
from payrun import PayError

WALLET = "0x" + "cd" * 20


class Box:
    def __init__(self, database, **over):
        self.db = database
        self.mode = "demo"
        self.ai_mode = "live"
        self.owner_wallet = ""
        self.demo_job_cap = 1
        self.demo_ask_cap = 10
        self.demo_lcai_cap = 8
        self.tester_job_cap = 1
        self.tester_lcai_cap = 20
        self.demo_summary_cap = 2
        self.demo_form_cap = 3
        self.demo_pay_cap = 3
        self.demo_runs_cap = 3
        for key, value in over.items():
            setattr(self, key, value)


def _box(tmp_path, **over):
    database = DB(tmp_path / "pay.db")
    return Box(database, **over), database


def test_a_full_day_refuses_the_pay_run(tmp_path):
    box, database = _box(tmp_path)
    day = quota.pay_day()
    reason, hold = gateway.take(box, WALLET, "pay")
    assert reason == ""
    assert hold["kind"] == "pay"
    assert database.job_total(day) == 1
    assert database._one("SELECT n FROM demo_pay_runs WHERE day=? AND wallet=?", (day, WALLET))["n"] == 1
    blocked, empty = gateway.take(box, WALLET, "pay")
    assert blocked == "daily"
    assert empty is None
    assert database.job_total(day) == 1
    assert quota.cap_message("pay", blocked).startswith("This free demo has reached its number of tries for today.")
    assert "It works again on" in quota.cap_message("pay", blocked)
    assert quota.STILL_CAN in quota.cap_message("pay", blocked)
    database.release_counted(hold["day"], hold["wallet"], hold["kind"], hold["budget"])
    assert database.job_total(day) == 0
    assert database._one("SELECT n FROM demo_pay_runs WHERE day=? AND wallet=?", (day, WALLET))["n"] == 0


def test_office_map_stops_one_wallet_before_the_shared_day(tmp_path):
    box, database = _box(tmp_path, demo_job_cap=60, demo_runs_cap=2)
    day = quota.pay_day()
    assert gateway.take(box, WALLET, "office")[0] == ""
    assert gateway.take(box, WALLET, "office")[0] == ""
    blocked, hold = gateway.take(box, WALLET, "office")
    assert blocked == "wallet"
    assert hold is None
    assert database.job_total(day) == 2
    other = "0x" + "ab" * 20
    assert gateway.take(box, other, "office")[0] == ""
    assert database.job_total(day) == 3


def test_the_pay_run_cap_still_stops_one_wallet(tmp_path):
    box, database = _box(tmp_path, demo_job_cap=60, demo_pay_cap=1)
    day = quota.pay_day()
    assert gateway.take(box, WALLET, "pay")[0] == ""
    blocked, _hold = gateway.take(box, WALLET, "pay")
    assert blocked == "wallet"
    assert database.job_total(day) == 1
    assert quota.cap_message("pay", blocked).startswith("This wallet has used its number of practice payments for today.")


def test_a_tester_pay_run_uses_the_tester_total(tmp_path):
    box, database = _box(tmp_path, demo_job_cap=1, tester_job_cap=1)
    database.add_tester(WALLET)
    day = quota.pay_day()
    assert gateway.take(box, WALLET, "pay")[0] == ""
    assert database.job_total(day) == 0
    assert database.job_total(day, "tester_jobs") == 1
    blocked, _hold = gateway.take(box, WALLET, "pay")
    assert blocked == "tester"
    assert database.job_total(day) == 0


def test_launch_refuses_before_a_run_starts(monkeypatch):
    monkeypatch.setattr(payrun, "_check", lambda *_args, **_kwargs: None)

    class Quiet:
        def create_run(self, *_args):
            raise AssertionError("the run started")

    spec = {"mode": "demo", "intent": "pay", "reserve_pay": lambda: ("daily", None)}
    with pytest.raises(PayError) as exc:
        payrun.launch(Quiet(), spec)
    assert exc.value.status == 429
    assert exc.value.message == quota.cap_message("pay", "daily")
    assert "This free demo has reached its number of tries for today." in exc.value.message
    assert exc.value.cap["again"] == quota.works_again()
    assert exc.value.cap["reason"] in exc.value.message
    assert exc.value.http_detail()["cap"] == exc.value.cap
    assert exc.value.http_detail()["message"] == exc.value.message


def test_a_changed_again_sentence_stays_on_the_field(monkeypatch):
    monkeypatch.setattr(quota, "works_again", lambda now=None: "The date moved.")
    detail = quota.cap_detail("ask", "ask")
    assert detail["cap"]["again"] == "The date moved."
    assert "It works again on" not in detail["message"]
    assert detail["message"].startswith(detail["cap"]["reason"])
    assert detail["message"].endswith(detail["cap"]["still"])
    plain = PayError(429, "A pay run is already going.")
    assert plain.cap is None
    assert plain.http_detail() == "A pay run is already going."
