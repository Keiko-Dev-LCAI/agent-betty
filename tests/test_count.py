"""An Ask counts when a job id came back or LCAI was spent, whatever the answer was."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from zoneinfo import ZoneInfo

from ask import fail_text
from lightchain import LightchainError
from tests.aiwait import finish
from tests.test_api import _agree_and_pin, _fresh, _sign_in

import server


def _day() -> str:
    return datetime.now(ZoneInfo("America/New_York")).date().isoformat()


def _counts(db, day, wallet):
    return db.ask_total(day, wallet), db.job_total(day)


def test_cap_refusal_takes_nothing(monkeypatch, tmp_path):
    client = _fresh(
        monkeypatch, tmp_path, mode="demo", owner="", key="test-key", DEMO_PUBLIC="1",
        DEMO_DAILY_JOB_CAP="1", DEMO_ASK_PER_WALLET_PER_DAY="10",
    )

    class Stub:
        def chat(self, job, messages, max_tokens=256, require_json=True):
            return {
                "content": '{"answer":"Noted.","kind":"question","event":null,"bills_used":[],"total_cents":null}',
                "job_id": "chatcmpl-cap",
                "cost_milli": 1,
                "delivered": True,
            }

    monkeypatch.setattr(server, "_client", lambda *args, **kwargs: Stub())
    _one, headers_a = _sign_in(client, "0x" + "22" * 32)
    _agree_and_pin(client, headers_a)
    _two, headers_b = _sign_in(client, "0x" + "33" * 32)
    _agree_and_pin(client, headers_b)
    day = _day()
    db = client.app.state.box.db
    first = finish(client, client.post("/api/ask", headers=headers_a, json={"mode": "data", "question": "Hello", "excerpts": ""}), headers_a)
    assert first.status_code == 200, first.text
    blocked = client.post("/api/ask", headers=headers_b, json={"mode": "data", "question": "Hello again", "excerpts": ""})
    assert blocked.status_code == 429
    body = blocked.json()["detail"]
    assert body["message"].startswith("This free demo has reached its number of tries for today.")
    assert body["cap"]["again"].startswith("It works again on")
    assert "It works again on" not in body["cap"]["reason"]
    assert _counts(db, day, _one.address.lower()) == (1, 1)
    assert db.ask_total(day, _two.address.lower()) == 0
    assert db.job_total(day) == 1


def test_practice_ask_takes_no_live_slot(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="demo", owner="")
    owner, headers = _sign_in(client, "0x" + "22" * 32)
    _agree_and_pin(client, headers)
    done = finish(client, client.post("/api/ask", headers=headers, json={"mode": "data", "question": "Hello", "excerpts": ""}), headers)
    assert done.status_code == 200, done.text
    assert done.json()["text"].startswith("Practice AI.")
    assert client.app.state.box.ai_mode == "mock"
    assert _counts(client.app.state.box.db, _day(), owner.address.lower()) == (0, 0)


def test_a_drop_before_a_job_gives_both_back(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="demo", owner="", key="test-key", DEMO_PUBLIC="1")
    owner, headers = _sign_in(client, "0x" + "22" * 32)
    _agree_and_pin(client, headers)

    class Boom:
        def chat(self, job, messages, max_tokens=256, require_json=True):
            raise LightchainError("The model dropped the request.", dropped=True)

    monkeypatch.setattr(server, "_client", lambda *args, **kwargs: Boom())
    done = finish(client, client.post("/api/ask", headers=headers, json={"mode": "data", "question": "Hello", "excerpts": "rows"}), headers)
    assert done.status_code == 200, done.text
    assert done.json()["ok"] is False
    assert _counts(client.app.state.box.db, _day(), owner.address.lower()) == (0, 0)


def test_a_job_id_counts_for_a_miss_plain_text_and_a_charged_refusal(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="demo", owner="", key="test-key", DEMO_PUBLIC="1")
    owner, headers = _sign_in(client, "0x" + "22" * 32)
    _agree_and_pin(client, headers)
    wallet = owner.address.lower()
    answers = iter([
        {"content": '{"answer": "I paid the dairy bill.", "kind": "question"}', "job_id": "chatcmpl-miss", "cost_milli": 50},
        {"content": "not json at all", "job_id": "chatcmpl-raw", "cost_milli": 50},
    ])

    class Stub:
        def chat(self, job, messages, max_tokens=256, require_json=True):
            return next(answers)

    monkeypatch.setattr(server, "_client", lambda *args, **kwargs: Stub())
    missed = finish(client, client.post("/api/ask", headers=headers, json={"mode": "data", "question": "Hello", "excerpts": "rows"}), headers)
    assert missed.json()["text"] == "I paid the dairy bill."
    assert _counts(client.app.state.box.db, _day(), wallet) == (1, 1)
    raw = finish(client, client.post("/api/ask", headers=headers, json={"mode": "data", "question": "Hello", "excerpts": "rows"}), headers)
    assert raw.json()["text"] == fail_text("answer not readable")
    assert _counts(client.app.state.box.db, _day(), wallet) == (2, 2)

    class Charged:
        def chat(self, job, messages, max_tokens=256, require_json=True):
            raise LightchainError("Lightchain could not run that job.", job_id="chatcmpl-charged", cost_milli=50)

    monkeypatch.setattr(server, "_client", lambda *args, **kwargs: Charged())
    refused = finish(client, client.post("/api/ask", headers=headers, json={"mode": "data", "question": "Hello", "excerpts": "rows"}), headers)
    assert refused.json()["ok"] is False
    assert _counts(client.app.state.box.db, _day(), wallet) == (3, 3)


def test_eleven_plain_answers_stop_on_the_ask_cap(monkeypatch, tmp_path):
    client = _fresh(
        monkeypatch, tmp_path, mode="demo", owner="", key="test-key", DEMO_PUBLIC="1",
        DEMO_ASK_PER_WALLET_PER_DAY="10", DEMO_DAILY_JOB_CAP="60",
    )
    owner, headers = _sign_in(client, "0x" + "44" * 32)
    _agree_and_pin(client, headers)
    wallet = owner.address.lower()
    day = _day()

    class Prose:
        def __init__(self):
            self.n = 0

        def chat(self, job, messages, max_tokens=256, require_json=True):
            self.n += 1
            return {"content": "The bakery is open.", "job_id": f"chatcmpl-{self.n}", "cost_milli": 50}

    monkeypatch.setattr(server, "_client", lambda *args, **kwargs: Prose())
    for _turn in range(10):
        got = finish(client, client.post("/api/ask", headers=headers, json={"mode": "data", "question": "Hello", "excerpts": "rows"}), headers)
        assert got.status_code == 200, got.text
        assert got.json()["text"] == fail_text("answer not readable")
    assert _counts(client.app.state.box.db, day, wallet) == (10, 10)
    blocked = client.post("/api/ask", headers=headers, json={"mode": "data", "question": "Hello", "excerpts": "rows"})
    assert blocked.status_code == 429
    body = blocked.json()["detail"]
    assert body["message"].startswith("This wallet has used its number of questions to Betty for today.")
    assert body["cap"]["again"].startswith("It works again on")
    assert "It works again on" not in body["cap"]["reason"]
    assert _counts(client.app.state.box.db, day, wallet) == (10, 10)


def test_a_summary_answer_carries_the_cap_field(monkeypatch, tmp_path):
    client = _fresh(
        monkeypatch, tmp_path, mode="demo", owner="", key="test-key", DEMO_PUBLIC="1",
        DEMO_SUMMARIES_PER_WALLET_PER_DAY="0",
    )
    _who, headers = _sign_in(client, "0x" + "55" * 32)
    pin = _agree_and_pin.__defaults__[0]
    _agree_and_pin(client, headers)
    turned = client.post("/api/settings/briefing", headers=headers, json={
        "payment_pin": pin,
        "on": True,
        "time": "08:00",
        "days": "weekdays",
        "tz": "America/New_York",
        "summary": True,
    })
    assert turned.status_code == 200, turned.text
    sent = client.post("/api/briefing/summary", headers=headers, json={
        "items": [{"vendor": "Northpier", "amount": "$1", "due": "2026-12-16", "title": "Due"}],
    })
    assert sent.status_code == 200, sent.text
    body = sent.json()
    assert body["ok"] is False
    assert body["called"] is False
    assert body["cap"]["reason"]
    assert body["cap"]["again"].startswith("It works again on")
    assert "It works again on" not in body["cap"]["reason"]
    assert body["text"] == f"{body['cap']['reason']} {body['cap']['again']} {body['cap']['still']}"


def test_parallel_reserves_never_pass_the_cap(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="demo", owner="")
    db = client.app.state.box.db
    day = "2026-12-19"
    wallet = "0x" + "ab" * 20
    caps = {"tester_job": 200, "public_ask": 10, "public_job": 4, "summary": 2, "form": 3, "pay": 3, "runs": 3}
    with ThreadPoolExecutor(max_workers=8) as pool:
        reasons = list(pool.map(lambda _n: db.reserve_counted(day, wallet, "ask", "public", caps), range(12)))
    assert reasons.count("") == 4
    assert db.ask_total(day, wallet) == 4
    assert db.job_total(day) == 4


def test_restart_releases_a_queued_job(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="demo", owner="")
    db = client.app.state.box.db
    day = "2026-12-19"
    wallet = "0x" + "cd" * 20
    caps = {"tester_job": 200, "public_ask": 10, "public_job": 4, "summary": 2, "form": 3, "pay": 3, "runs": 3}
    assert db.reserve_counted(day, wallet, "ask", "public", caps) == ""
    db.create_ai_job("biz", "ask", quota={"day": day, "wallet": wallet, "kind": "ask", "budget": "public"})
    assert _counts(db, day, wallet) == (1, 1)
    db.release_open_ai_jobs()
    assert _counts(db, day, wallet) == (0, 0)
    row = db._one("SELECT status, quota_open FROM ai_jobs")
    assert row["status"] == "failed"
    assert int(row["quota_open"]) == 0


def test_other_routes_use_the_same_release(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="demo", owner="")
    db = client.app.state.box.db
    day = "2026-12-19"
    wallet = "0x" + "ef" * 20
    caps = {"tester_job": 200, "public_ask": 10, "public_job": 4, "summary": 2, "form": 3, "pay": 3, "runs": 3}
    assert db.reserve_counted(day, wallet, "office", "public", caps) == ""
    assert db.reserve_counted(day, wallet, "summary", "public", caps) == ""
    assert db.reserve_counted(day, wallet, "form", "public", caps) == ""
    db.release_counted(day, wallet, "office", "public")
    db.release_counted(day, wallet, "summary", "public")
    db.release_counted(day, wallet, "form", "public")
    assert db.job_total(day) == 0
    assert db._one("SELECT n FROM demo_summary_runs WHERE day=? AND wallet=?", (day, wallet))["n"] == 0
    assert db._one("SELECT n FROM demo_form_runs WHERE day=? AND wallet=?", (day, wallet))["n"] == 0
