"""One model order. Auto starts with gemma. A model the live list omits is skipped."""

from pathlib import Path

import httpx
import pytest

import automodel
import server
from lightchain import Lightchain, LightchainError

ROOT = Path(__file__).resolve().parents[1]
ALLOWED = {ROOT / "automodel.py", ROOT / "lightchain.py", ROOT / "promptbudget.py"}


def test_unset_order_puts_gemma_first_and_pay_stays_on_a_tested_model(monkeypatch):
    monkeypatch.delenv("AI_MODEL_ORDER", raising=False)
    assert automodel.model_order() == ["gemma4:26b", "mistral-small:24b"]
    assert automodel.order("chat", "auto") == ["gemma4:26b", "mistral-small:24b"]
    assert automodel.order("read", "auto")[0] == "gemma4:26b"
    assert automodel.order("form", "auto")[0] == "gemma4:26b"
    assert automodel.order("review", "auto")[0] == "gemma4:26b"
    assert automodel.order("briefing", "auto")[0] == "gemma4:26b"
    assert automodel.order("pay", "auto") == ["mistral-small:24b", "qwen3.6:27b"]
    assert server._models_from_env() == {"pay": "auto", "read": "auto", "review": "auto", "chat": "auto"}


def test_a_set_order_is_that_list_only(monkeypatch):
    monkeypatch.setenv("AI_MODEL_ORDER", "mistral-small:24b")
    assert automodel.order("chat", "auto") == ["mistral-small:24b"]
    assert automodel.order("pay", "auto") == ["mistral-small:24b"]
    assert automodel.order("chat", "gemma4:26b") == ["gemma4:26b"]


def test_a_model_missing_from_the_live_list_is_skipped(monkeypatch):
    monkeypatch.setenv("AI_MODEL_ORDER", "nosuch:1b,mistral-small:24b")
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.content)
        return httpx.Response(200, json={"id": "job-live", "choices": [{"message": {"content": "{\"ok\": true}"}}]})

    client = Lightchain(
        "https://chat.example/v1",
        "test-key",
        {"chat": "auto"},
        transport=httpx.MockTransport(handler),
    )
    client.live_ids = ["mistral-small:24b"]
    result = client.chat("chat", [{"role": "user", "content": "hi"}])
    assert result["model"] == "mistral-small:24b"
    assert len(calls) == 1


def test_nothing_live_sends_no_job(monkeypatch):
    monkeypatch.setenv("AI_MODEL_ORDER", "gemma4:26b,mistral-small:24b")
    calls = []

    def handler(_request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(200, json={"id": "job-no", "choices": [{"message": {"content": "{\"ok\": true}"}}]})

    client = Lightchain(
        "https://chat.example/v1",
        "test-key",
        {"chat": "auto"},
        transport=httpx.MockTransport(handler),
    )
    client.live_ids = ["other:1b"]
    with pytest.raises(LightchainError) as caught:
        client.chat("chat", [{"role": "user", "content": "hi"}])
    assert calls == []
    assert caught.value.message == automodel.BUSY


def test_model_names_stay_in_the_order_and_the_fee_table():
    hits = []
    for path in ROOT.rglob("*"):
        if path.suffix not in {".py", ".js", ".html"}:
            continue
        if "tests" in path.parts or path in ALLOWED:
            continue
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if "mistral-small:24b" in text or "gemma4:26b" in text:
            hits.append(str(path.relative_to(ROOT)))
    assert hits == []
