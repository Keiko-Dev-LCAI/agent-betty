import json

import httpx
import pytest

from lightchain import Lightchain, LightchainError


def _client(handler, sleeper=None):
    transport = httpx.MockTransport(handler)
    return Lightchain(
        "https://chat.example/v1",
        "test-key",
        {"chat": "mistral-small:24b", "pay": "mistral-small:24b"},
        transport=transport,
        sleeper=sleeper or (lambda _s: None),
    )


def test_200_and_job_id():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == "Bearer test-key"
        assert json.loads(request.content)["model"] == "mistral-small:24b"
        return httpx.Response(200, json={
            "id": "job-206014",
            "choices": [{"message": {"content": "{\"ok\": true}"}}],
        })

    result = _client(handler).chat("chat", [{"role": "user", "content": "hi"}])
    assert result["ok"] is True
    assert result["job_id"] == "job-206014"
    assert result["parsed"] == {"ok": True}
    assert result["model"] == "mistral-small:24b"


def test_prose_answer_is_kept_for_ask():
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={
            "id": "chatcmpl-88",
            "choices": [{"message": {"content": "Northpier owes ND-1042, 1200 cents."}}],
        })

    result = _client(handler).chat("chat", [{"role": "user", "content": "hi"}], require_json=False)
    assert result["content"] == "Northpier owes ND-1042, 1200 cents."
    assert result["parsed"] is None
    assert result["job_id"] == "chatcmpl-88"
    with pytest.raises(LightchainError) as caught:
        _client(handler).chat("chat", [{"role": "user", "content": "hi"}])
    assert caught.value.message == "The model did not return JSON."
    assert caught.value.job_id == "chatcmpl-88"


def test_double_send_keeps_first_object():
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={
            "id": "job-2",
            "choices": [{"message": {"content": "{\"a\": 1}{\"a\": 2}"}}],
        })

    result = _client(handler).chat("chat", [{"role": "user", "content": "hi"}])
    assert result["parsed"] == {"a": 1}


def test_401():
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "nope"})

    with pytest.raises(LightchainError) as caught:
        _client(handler).chat("chat", [{"role": "user", "content": "hi"}])
    assert caught.value.message == "Your Lightchain key is missing or wrong"


def test_402_and_insufficient():
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(402, text="insufficient balance")

    with pytest.raises(LightchainError) as caught:
        _client(handler).chat("chat", [{"role": "user", "content": "hi"}])
    assert caught.value.message == "Fund your key"


def test_a_saved_model_waits_three_times_on_a_busy_reply():
    calls = {"n": 0}

    def handler(_request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(429, headers={"retry-after": "1"})

    slept = []
    with pytest.raises(LightchainError) as caught:
        _client(handler, sleeper=lambda seconds: slept.append(seconds)).chat("chat", [{"role": "user", "content": "hi"}])
    assert calls["n"] == 4
    assert slept == [1, 1, 1]
    assert caught.value.refused is True
    assert caught.value.status == 429
    assert caught.value.message == "Lightchain is busy. Wait a moment and try again."
    assert caught.value.job_id == ""


def test_auto_tries_the_next_model_after_a_server_error():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        model = json.loads(request.content)["model"]
        calls.append(model)
        if len(calls) == 1:
            return httpx.Response(500, json={"id": "job-down"})
        return httpx.Response(200, json={"id": "job-3", "choices": [{"message": {"content": "{\"ok\": true}"}}]})

    client = Lightchain(
        "https://chat.example/v1",
        "test-key",
        {"chat": "auto"},
        transport=httpx.MockTransport(handler),
    )
    result = client.chat("chat", [{"role": "user", "content": "hi"}])
    assert calls == ["gemma4:26b", "mistral-small:24b"]
    assert result["job_id"] == "job-3"


def test_auto_keeps_one_model_after_a_timeout_or_a_job_id():
    calls = []

    def slow(request: httpx.Request) -> httpx.Response:
        calls.append(json.loads(request.content)["model"])
        raise httpx.TimeoutException("slow")

    client = Lightchain(
        "https://chat.example/v1",
        "test-key",
        {"chat": "auto"},
        transport=httpx.MockTransport(slow),
    )
    with pytest.raises(LightchainError) as timed:
        client.chat("chat", [{"role": "user", "content": "hi"}])
    assert calls == ["gemma4:26b", "mistral-small:24b"]
    assert timed.value.dropped is True

    def charged(request: httpx.Request) -> httpx.Response:
        calls.append(json.loads(request.content)["model"])
        return httpx.Response(400, json={"id": "job-keep", "error": {"message": "no"}})

    calls.clear()
    charged_client = Lightchain(
        "https://chat.example/v1",
        "test-key",
        {"chat": "auto"},
        transport=httpx.MockTransport(charged),
    )
    with pytest.raises(LightchainError) as kept:
        charged_client.chat("chat", [{"role": "user", "content": "hi"}])
    assert calls == ["gemma4:26b"]
    assert kept.value.job_id == "job-keep"
    assert kept.value.refused is True


def test_timeout():
    def handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.TimeoutException("slow")

    with pytest.raises(LightchainError) as caught:
        _client(handler).chat("chat", [{"role": "user", "content": "hi"}])
    assert caught.value.message == "Lightchain is slow right now"


def test_missing_key_makes_no_call():
    called = {"n": 0}

    def handler(_request: httpx.Request) -> httpx.Response:
        called["n"] += 1
        return httpx.Response(200, json={})

    client = Lightchain("https://chat.example/v1", "", {"chat": "mistral-small:24b"}, transport=httpx.MockTransport(handler))
    with pytest.raises(LightchainError) as caught:
        client.chat("chat", [{"role": "user", "content": "hi"}])
    assert "No Lightchain key set yet" in caught.value.message
    assert called["n"] == 0


def test_a_client_error_is_not_sent_again():
    calls = {"n": 0}

    def handler(_request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(400, json={"error": {"message": "no"}})

    with pytest.raises(LightchainError) as caught:
        _client(handler).chat("chat", [{"role": "user", "content": "hi"}])
    assert calls["n"] == 1
    assert caught.value.status == 400
    assert caught.value.message == "Lightchain could not run that job."


def test_a_server_error_is_tried_once_then_kept():
    calls = {"n": 0}

    def handler(_request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(503, json={"error": {"message": "down"}})
        return httpx.Response(200, json={
            "id": "job-back",
            "choices": [{"message": {"content": "{\"ok\": true}"}}],
        })

    result = _client(handler).chat("chat", [{"role": "user", "content": "hi"}])
    assert calls["n"] == 2
    assert result["job_id"] == "job-back"


def test_a_dropped_pay_step_asks_the_same_model_again():
    from lightchain import PAY_TRIES, PAY_WAIT

    calls = {"n": 0, "models": []}
    slept = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        calls["models"].append(json.loads(request.content)["model"])
        raise httpx.TimeoutException("slow")

    client = Lightchain(
        "https://chat.example/v1",
        "test-key",
        {"pay": "mistral-small:24b"},
        transport=httpx.MockTransport(handler),
        sleeper=lambda seconds: slept.append(seconds),
    )
    with pytest.raises(LightchainError) as caught:
        client.chat("pay", [{"role": "user", "content": "hi"}])
    assert calls["n"] == PAY_TRIES
    assert calls["models"] == ["mistral-small:24b"] * PAY_TRIES
    assert slept == [PAY_WAIT] * (PAY_TRIES - 1)
    assert caught.value.dropped is True


def test_a_pay_step_does_not_try_a_second_model_or_a_client_error():
    calls = {"n": 0, "models": []}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        calls["models"].append(json.loads(request.content)["model"])
        return httpx.Response(400, json={"id": "job-no", "error": {"message": "no"}})

    client = Lightchain(
        "https://chat.example/v1",
        "test-key",
        {"pay": "auto"},
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(LightchainError) as caught:
        client.chat("pay", [{"role": "user", "content": "hi"}])
    assert calls["n"] == 1
    assert calls["models"] == ["mistral-small:24b"]
    assert caught.value.status == 400


def test_a_busy_chat_uses_one_budget_charge(tmp_path):
    from budget import DemoBudget, utc_day
    from db import DB
    from lightchain import job_milli

    calls = {"n": 0}

    def handler(_request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(429)
        return httpx.Response(200, json={
            "id": "job-once",
            "choices": [{"message": {"content": "{\"ok\": true}"}}],
        })

    inner = _client(handler)
    database = DB(tmp_path / "once.db")
    budget = DemoBudget(inner, database, cap_lcai=3)
    result = budget.chat("chat", [{"role": "user", "content": "hi"}])
    assert calls["n"] == 2
    assert result["job_id"] == "job-once"
    milli, jobs = database.lcai_snapshot(utc_day())
    assert jobs == 1
    assert milli == job_milli("mistral-small:24b", None)
