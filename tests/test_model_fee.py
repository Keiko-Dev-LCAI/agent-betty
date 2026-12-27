"""One fee table. A live price wins. A model with no price is not called."""

import json

import httpx
import pytest

import server
from budget import DemoBudget, utc_day
from db import DB
from lightchain import Lightchain, LightchainError, job_milli, price_milli


def _client(handler, fees=None):
    client = Lightchain(
        "https://chat.example/v1",
        "test-key",
        {"chat": "auto"},
        transport=httpx.MockTransport(handler),
    )
    client.live_fees = fees
    return client


def test_the_table_fee_is_used_when_the_list_has_no_number(monkeypatch):
    monkeypatch.delenv("AI_MODEL_ORDER", raising=False)
    assert price_milli("gemma4:26b", {"gemma4:26b": None}) == 40
    assert server._auto_fee(None) == "0.04"
    assert server._auto_fee({"gemma4:26b": None}) == "0.04"


def test_a_live_fee_is_reserved_and_shown(monkeypatch, tmp_path):
    monkeypatch.delenv("AI_MODEL_ORDER", raising=False)
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(json.loads(request.content)["model"])
        return httpx.Response(200, json={
            "id": "job-fee",
            "choices": [{"message": {"content": "{\"ok\": true}"}}],
        })

    client = _client(handler, {"gemma4:26b": 0.041})
    database = DB(tmp_path / "fee.db")
    result = DemoBudget(client, database, cap_lcai=3).chat("chat", [{"role": "user", "content": "hi"}])
    assert calls == ["gemma4:26b"]
    assert result["cost_milli"] == 41
    milli, jobs = database.lcai_snapshot(utc_day())
    assert jobs == 1
    assert milli == 41
    assert server._auto_fee({"gemma4:26b": 0.041}) == "0.041"


def test_a_receipt_replaces_the_live_fee(monkeypatch, tmp_path):
    monkeypatch.delenv("AI_MODEL_ORDER", raising=False)

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={
            "id": "job-receipt",
            "usage": {"cost": 0.039},
            "choices": [{"message": {"content": "{\"ok\": true}"}}],
        })

    client = _client(handler, {"gemma4:26b": 0.041})
    database = DB(tmp_path / "receipt.db")
    result = DemoBudget(client, database, cap_lcai=3).chat("chat", [{"role": "user", "content": "hi"}])
    assert result["cost_milli"] == 39
    assert job_milli("gemma4:26b", {"usage": {"cost": 0.039}}) == 39
    milli, jobs = database.lcai_snapshot(utc_day())
    assert jobs == 1
    assert milli == 39


def test_an_unpriced_model_sends_no_job(monkeypatch, tmp_path):
    monkeypatch.setenv("AI_MODEL_ORDER", "nosuch:1b")
    calls = []

    def handler(_request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(200, json={"id": "job-no", "choices": [{"message": {"content": "{\"ok\": true}"}}]})

    client = _client(handler, {})
    database = DB(tmp_path / "none.db")
    with pytest.raises(LightchainError) as caught:
        DemoBudget(client, database, cap_lcai=3).chat("chat", [{"role": "user", "content": "hi"}])
    assert calls == []
    assert "no published fee" in caught.value.message
    milli, jobs = database.lcai_snapshot(utc_day())
    assert milli == 0
    assert jobs == 0
