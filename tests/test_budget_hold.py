"""Summary and form uses share the day slot. A job id keeps the LCAI estimate."""

from budget import DemoBudget, utc_day
from db import DB
from lightchain import LightchainError, job_milli


class Inner:
    def __init__(self, error: LightchainError):
        self.error = error

    def model_for(self, _job_type: str) -> str:
        return "mistral-small:24b"

    def chat(self, _job_type, _messages, max_tokens=256, require_json=True):
        raise self.error


def _caps():
    return {
        "tester_job": 40,
        "public_ask": 6,
        "public_job": 2,
        "summary": 5,
        "form": 4,
        "pay": 2,
        "runs": 2,
        "partner_read": 3,
    }


def test_summary_and_form_take_a_day_slot_and_give_it_back(tmp_path):
    database = DB(tmp_path / "hold.db")
    day = "2026-11-03"
    wallet = "0x" + "c3" * 20
    caps = _caps()
    assert database.reserve_counted(day, wallet, "summary", "public", caps) == ""
    assert database.job_total(day) == 1
    assert database._one("SELECT n FROM demo_summary_runs WHERE day=? AND wallet=?", (day, wallet))["n"] == 1
    assert database.reserve_counted(day, wallet, "summary", "public", caps) == ""
    assert database.job_total(day) == 2
    assert database.reserve_counted(day, wallet, "form", "public", caps) == "daily"
    assert database.job_total(day) == 2
    assert database._one("SELECT n FROM demo_form_runs WHERE day=? AND wallet=?", (day, wallet)) is None
    database.release_counted(day, wallet, "summary", "public")
    assert database.job_total(day) == 1
    assert database._one("SELECT n FROM demo_summary_runs WHERE day=? AND wallet=?", (day, wallet))["n"] == 1
    assert database.reserve_counted(day, wallet, "form", "public", caps) == ""
    assert database.job_total(day) == 2
    assert database._one("SELECT n FROM demo_form_runs WHERE day=? AND wallet=?", (day, wallet))["n"] == 1
    database.release_counted(day, wallet, "form", "public")
    database.release_counted(day, wallet, "summary", "public")
    assert database.job_total(day) == 0
    assert database._one("SELECT n FROM demo_summary_runs WHERE day=? AND wallet=?", (day, wallet))["n"] == 0
    assert database._one("SELECT n FROM demo_form_runs WHERE day=? AND wallet=?", (day, wallet))["n"] == 0


def test_the_summary_cap_still_stops_before_the_day_cap(tmp_path):
    database = DB(tmp_path / "cap.db")
    day = "2026-11-04"
    wallet = "0x" + "d4" * 20
    caps = _caps()
    caps["summary"] = 1
    caps["public_job"] = 9
    assert database.reserve_counted(day, wallet, "summary", "public", caps) == ""
    assert database.reserve_counted(day, wallet, "summary", "public", caps) == "summary"
    assert database.job_total(day) == 1


def test_a_job_id_keeps_the_estimate_and_a_miss_gives_it_back(tmp_path):
    day = utc_day()
    estimate = job_milli("mistral-small:24b", None)
    held = DB(tmp_path / "held.db")
    budget = DemoBudget(Inner(LightchainError("slow", job_id="job-hold-8841", cost_milli=0)), held, cap_lcai=3)
    try:
        budget.chat("review", [{"role": "user", "content": "Kiln week"}])
    except LightchainError as exc:
        assert exc.job_id == "job-hold-8841"
    else:
        raise AssertionError("the held job should raise")
    assert held.lcai_snapshot(day) == (estimate, 1)

    priced = DB(tmp_path / "priced.db")
    cheaper = DemoBudget(
        Inner(LightchainError("slow", job_id="job-hold-8842", cost_milli=20)),
        priced,
        cap_lcai=3,
    )
    try:
        cheaper.chat("review", [{"role": "user", "content": "Harbor week"}])
    except LightchainError:
        pass
    assert priced.lcai_snapshot(day) == (20, 1)

    missed = DB(tmp_path / "missed.db")
    gone = DemoBudget(Inner(LightchainError("never sent")), missed, cap_lcai=3)
    try:
        gone.chat("review", [{"role": "user", "content": "No job"}])
    except LightchainError as exc:
        assert exc.job_id == ""
    assert missed.lcai_snapshot(day) == (0, 0)
