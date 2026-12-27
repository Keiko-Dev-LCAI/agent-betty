"""Backup model rules. Stub answers only. No live Lightchain call."""

import json
import threading
import time

import httpx
import pytest
from pydantic import BaseModel

import automodel
import checkedchat
import lightchain
from budget import DemoBudget, utc_day
from db import DB
from lightchain import FEE_MILLI, PAY_TRIES, Lightchain, LightchainError


class _Note(BaseModel):
    note: str


def _auto(handler, sleeper=None, models=None):
    return Lightchain(
        "https://chat.example/v1",
        "test-key",
        models or {"chat": "auto", "pay": "auto"},
        transport=httpx.MockTransport(handler),
        sleeper=sleeper or (lambda _seconds: None),
    )


def _body(model_id: str, content: str, job: str) -> httpx.Response:
    return httpx.Response(200, json={
        "id": job,
        "choices": [{"message": {"content": content}}],
    })


def test_a_server_error_uses_the_backup_and_keeps_both_job_ids():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        model = json.loads(request.content)["model"]
        calls.append(model)
        if model == "gemma4:26b":
            return httpx.Response(500, json={"id": "job-gemma"})
        return _body(model, "{\"ok\": true}", "job-mistral")

    result = _auto(handler).chat("chat", [{"role": "user", "content": "hi"}])
    assert calls == ["gemma4:26b", "mistral-small:24b"]
    assert result["model"] == "mistral-small:24b"
    assert result["parsed"] == {"ok": True}
    assert result["job_id"] == "job-mistral"
    assert result["job_ids"] == ["job-gemma", "job-mistral"]
    assert result["cost_milli"] == FEE_MILLI["gemma4:26b"] + FEE_MILLI["mistral-small:24b"]


def test_a_slow_first_model_stops_at_150_seconds(monkeypatch):
    clock = {"now": 1000.0}
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        model = json.loads(request.content)["model"]
        calls.append(model)
        if model == "gemma4:26b":
            clock["now"] = 1000.0 + 151
            raise httpx.TimeoutException("slow")
        assert clock["now"] - 1000.0 < 300
        return _body(model, "{\"ok\": true}", "job-mistral")

    client = _auto(handler)
    client.now = lambda: clock["now"]
    result = client.chat("chat", [{"role": "user", "content": "hi"}])
    assert calls == ["gemma4:26b", "mistral-small:24b"]
    assert result["model"] == "mistral-small:24b"
    assert result["job_id"] == "job-mistral"


def test_a_blank_first_answer_uses_the_backup():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        model = json.loads(request.content)["model"]
        calls.append(model)
        if model == "gemma4:26b":
            return _body(model, "", "job-blank")
        return _body(model, "{\"ok\": true}", "job-mistral")

    result = _auto(handler).chat("chat", [{"role": "user", "content": "hi"}])
    assert calls == ["gemma4:26b", "mistral-small:24b"]
    assert result["model"] == "mistral-small:24b"
    assert result["job_ids"] == ["job-blank", "job-mistral"]
    assert result["cost_milli"] == FEE_MILLI["gemma4:26b"] + FEE_MILLI["mistral-small:24b"]


def test_prose_is_asked_once_more_then_the_backup_answers():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        model = json.loads(request.content)["model"]
        calls.append(model)
        if model == "gemma4:26b":
            return _body(model, "not json", f"job-prose-{len(calls)}")
        return _body(model, "{\"ok\": true}", "job-mistral")

    result = _auto(handler).chat("chat", [{"role": "user", "content": "hi"}])
    assert calls == ["gemma4:26b", "gemma4:26b", "mistral-small:24b"]
    assert result["model"] == "mistral-small:24b"
    assert result["parsed"] == {"ok": True}
    assert result["job_ids"] == ["job-prose-1", "job-prose-2", "job-mistral"]


def test_a_schema_miss_uses_the_backup_after_one_retry():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        model = json.loads(request.content)["model"]
        calls.append(model)
        if model == "gemma4:26b":
            return _body(model, "no object here", f"job-schema-{len(calls)}")
        return _body(model, "{\"note\": \"kept\"}", "job-mistral")

    client = _auto(handler)
    result = checkedchat.complete(
        client,
        "chat",
        [{"role": "user", "content": "hi"}],
        response_model=_Note,
    )
    assert calls == ["gemma4:26b", "gemma4:26b", "mistral-small:24b"]
    assert result["validated"] is True
    assert result["parsed"] == {"note": "kept"}
    assert result["model"] == "mistral-small:24b"
    assert result["job_ids"] == ["job-schema-1", "job-schema-2", "job-mistral"]


def test_a_funding_error_does_not_try_the_backup():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(json.loads(request.content)["model"])
        return httpx.Response(402, text="insufficient balance")

    with pytest.raises(LightchainError) as caught:
        _auto(handler).chat("chat", [{"role": "user", "content": "hi"}])
    assert calls == ["gemma4:26b"]
    assert caught.value.message == "Fund your key"


def test_a_busy_key_stays_on_the_same_model():
    calls = []
    slept = []

    def handler(request: httpx.Request) -> httpx.Response:
        model = json.loads(request.content)["model"]
        calls.append(model)
        if len(calls) <= 3:
            return httpx.Response(429, headers={"retry-after": "1"})
        return _body(model, "{\"ok\": true}", "job-same")

    result = _auto(handler, sleeper=lambda seconds: slept.append(seconds)).chat(
        "chat", [{"role": "user", "content": "hi"}],
    )
    assert calls == ["gemma4:26b", "gemma4:26b", "gemma4:26b", "gemma4:26b"]
    assert slept == [1, 1, 1]
    assert result["model"] == "gemma4:26b"
    assert result["job_id"] == "job-same"


def test_the_backup_stops_when_the_lcai_cap_would_be_passed(tmp_path):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        model = json.loads(request.content)["model"]
        calls.append(model)
        return httpx.Response(500, json={"id": "job-gemma"})

    inner = _auto(handler)
    budget = DemoBudget(inner, DB(tmp_path / "cap.db"), cap_lcai=1)
    budget.cap_milli = FEE_MILLI["gemma4:26b"]
    with pytest.raises(LightchainError) as caught:
        budget.chat("chat", [{"role": "user", "content": "hi"}])
    assert calls == ["gemma4:26b"]
    assert caught.value.message == automodel.BUSY
    assert caught.value.job_id == "job-gemma"
    milli, jobs = budget.db.lcai_snapshot(utc_day())
    assert jobs == 1
    assert milli == FEE_MILLI["gemma4:26b"]


def test_the_backup_stops_when_the_job_slot_is_refused(tmp_path):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(json.loads(request.content)["model"])
        return httpx.Response(500, json={"id": "job-gemma"})

    inner = _auto(handler)
    budget = DemoBudget(inner, DB(tmp_path / "slot.db"), cap_lcai=12)
    budget.take_slot = lambda: False
    with pytest.raises(LightchainError) as caught:
        budget.chat("chat", [{"role": "user", "content": "hi"}])
    assert calls == ["gemma4:26b"]
    assert caught.value.message == automodel.BUSY
    milli, jobs = budget.db.lcai_snapshot(utc_day())
    assert jobs == 1
    assert milli == FEE_MILLI["gemma4:26b"]


def test_a_pay_step_does_not_switch_when_gemma_fails():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(json.loads(request.content)["model"])
        return httpx.Response(500, json={"id": "job-pay"})

    client = _auto(handler)
    client.pay_tested = ["gemma4:26b", "mistral-small:24b"]
    with pytest.raises(LightchainError) as caught:
        client.chat("pay", [{"role": "user", "content": "hi"}])
    assert calls == ["gemma4:26b"] * PAY_TRIES
    assert caught.value.job_id == "job-pay"
    assert "gemma4:26b" not in automodel.PAY_TESTED


def test_a_fifth_job_is_not_sent_while_four_are_in_flight():
    release = threading.Event()
    entered = threading.Semaphore(0)
    sent = {"n": 0}
    errors = []

    def handler(_request: httpx.Request) -> httpx.Response:
        sent["n"] += 1
        entered.release()
        assert release.wait(timeout=5)
        return _body("mistral-small:24b", "{\"ok\": true}", "job-held")

    client = _auto(handler, models={"chat": "mistral-small:24b"})
    client.timeout = 8
    client.company = "one"
    fifth = {}

    def run():
        try:
            client.chat("chat", [{"role": "user", "content": "hi"}])
        except Exception as exc:
            errors.append(exc)

    def run_fifth():
        try:
            fifth["result"] = client.chat("chat", [{"role": "user", "content": "hi"}])
        except Exception as exc:
            fifth["error"] = exc

    threads = [threading.Thread(target=run) for _ in range(4)]
    extra = threading.Thread(target=run_fifth)
    try:
        for thread in threads:
            thread.start()
        for _ in range(4):
            assert entered.acquire(timeout=5)
        extra.start()
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            with lightchain._FLIGHT._cv:
                waiting = len(lightchain._FLIGHT._line)
            if waiting >= 1:
                break
            time.sleep(0.01)
        else:
            raise AssertionError("the fifth job did not wait")
        assert sent["n"] == 4
        assert lightchain._FLIGHT._cv.acquire(timeout=1)
        lightchain._FLIGHT._cv.release()
        release.set()
        extra.join(timeout=5)
        assert "error" not in fifth
        assert fifth["result"]["parsed"] == {"ok": True}
    finally:
        release.set()
        extra.join(timeout=5)
        for thread in threads:
            thread.join(timeout=5)
    assert errors == []
    assert not extra.is_alive()
    assert not any(thread.is_alive() for thread in threads)
    assert lightchain._FLIGHT._held == 0
