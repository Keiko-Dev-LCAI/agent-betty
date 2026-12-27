"""Live demo budget. The key must never show up in a log line."""

import importlib
import logging
import sys
from pathlib import Path

import httpx
import pytest
from eth_account import Account
from eth_account.messages import encode_defunct
from fastapi.testclient import TestClient

from budget import BUDGET_MESSAGE, DemoBudget
from tests.test_api import terms_payload
from db import DB
from lightchain import Lightchain, LightchainError, job_milli

ROOT = Path(__file__).resolve().parents[1]
KEY = "lcai_test_key_do_not_log"


def test_receipt_cost_beats_the_price_table():
    assert job_milli("mistral-small:24b", None) == 50
    assert job_milli("qwen3.6:27b", None) == 60
    with pytest.raises(LightchainError):
        job_milli("unknown-model", None)
    assert job_milli("mistral-small:24b", {"usage": {"cost": 0.05}}) == 50
    assert job_milli("mistral-small:24b", {"usage": {"cost": 0}}) == 0


def test_lcai_cap_stops_the_next_job(tmp_path):
    calls = {"n": 0}

    def handler(_request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(200, json={
            "id": "job-1",
            "usage": {"cost": 0.05},
            "choices": [{"message": {"content": "{\"ok\": true}"}}],
        })

    inner = Lightchain(
        "https://chat.example/v1",
        KEY,
        {"pay": "mistral-small:24b"},
        transport=httpx.MockTransport(handler),
        sleeper=lambda _seconds: None,
    )
    budget = DemoBudget(inner, DB(tmp_path / "betty.db"), cap_lcai=0)
    with pytest.raises(LightchainError) as caught:
        budget.chat("pay", [{"role": "user", "content": "hi"}])
    assert caught.value.message == BUDGET_MESSAGE
    assert calls["n"] == 0

    room = DemoBudget(inner, DB(tmp_path / "room.db"), cap_lcai=1)
    first = room.chat("pay", [{"role": "user", "content": "hi"}])
    assert first["job_id"] == "job-1"
    for _turn in range(19):
        room.chat("pay", [{"role": "user", "content": "hi"}])
    with pytest.raises(LightchainError) as blocked:
        room.chat("pay", [{"role": "user", "content": "hi"}])
    assert blocked.value.message == BUDGET_MESSAGE
    assert calls["n"] == 20


def test_a_failed_call_is_not_counted(tmp_path):
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "nope"})

    inner = Lightchain(
        "https://chat.example/v1",
        "test-key",
        {"pay": "mistral-small:24b"},
        transport=httpx.MockTransport(handler),
        sleeper=lambda _seconds: None,
    )
    database = DB(tmp_path / "betty.db")
    budget = DemoBudget(inner, database, cap_lcai=1)
    with pytest.raises(LightchainError):
        budget.chat("pay", [{"role": "user", "content": "hi"}])
    from budget import utc_day
    assert database.lcai_snapshot(utc_day()) == (0, 0)


def test_key_never_appears_in_logs(tmp_path, capsys, caplog):
    caplog.set_level(logging.DEBUG)

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={
            "id": "job-9",
            "choices": [{"message": {"content": "{\"ok\": true}"}}],
        })

    inner = Lightchain(
        "https://chat.example/v1",
        KEY,
        {"pay": "mistral-small:24b"},
        transport=httpx.MockTransport(handler),
        sleeper=lambda _seconds: None,
    )
    DemoBudget(inner, DB(tmp_path / "betty.db"), cap_lcai=8).chat("pay", [{"role": "user", "content": "hi"}])
    got = capsys.readouterr()
    captured = caplog.text + got.out + got.err
    assert "lcai_" not in captured
    assert KEY not in captured


def _chat_error(tmp_path, handler, capsys, caplog):
    caplog.set_level(logging.DEBUG)
    inner = Lightchain(
        "https://chat.example/v1",
        KEY,
        {"pay": "mistral-small:24b"},
        transport=httpx.MockTransport(handler),
        sleeper=lambda _seconds: None,
    )
    with pytest.raises(LightchainError):
        DemoBudget(inner, DB(tmp_path / "betty.db"), cap_lcai=8).chat(
            "pay", [{"role": "user", "content": "hi"}],
        )
    got = capsys.readouterr()
    captured = caplog.text + got.out + got.err
    assert "lcai_" not in captured
    assert KEY not in captured


def test_a_rejected_key_is_not_logged(tmp_path, capsys, caplog):
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "nope"})

    _chat_error(tmp_path, handler, capsys, caplog)


def test_an_unfunded_key_is_not_logged(tmp_path, capsys, caplog):
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(402, json={"error": "insufficient"})

    _chat_error(tmp_path, handler, capsys, caplog)


def test_a_slow_call_is_not_logged(tmp_path, capsys, caplog):
    def handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow")

    _chat_error(tmp_path, handler, capsys, caplog)


def test_a_key_printed_on_stderr_fails_the_check(capsys):
    print("lcai_pond_sample", file=sys.stderr)
    got = capsys.readouterr()
    captured = got.out + got.err
    with pytest.raises(AssertionError):
        assert "lcai_" not in captured


def _app(monkeypatch, tmp_path, **env):
    for name in ("BETTY_AI", "LIGHTCHAIN_API_KEY", "DEMO_PAY_RUNS_PER_WALLET_PER_DAY", "DEMO_DAILY_LCAI_CAP"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BETTY_MODE", "demo")
    monkeypatch.setenv("AB_NO_THREADS", "1")
    monkeypatch.setenv("SESSION_SECRET", "test-session-secret")
    monkeypatch.setenv("OWNER_WALLET", Account.from_key("0x" + "11" * 32).address)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    import server
    return TestClient(importlib.reload(server).app)


def _session(client, key):
    account = Account.from_key(key)
    nonce = client.post("/api/auth/nonce", json={"wallet": account.address})
    message = nonce.json()["message"]
    signed = Account.sign_message(encode_defunct(text=message), account.key)
    verified = client.post("/api/auth/verify", json={
        "wallet": account.address,
        "message": message,
        "signature": signed.signature.hex(),
        "device_id": "device-1",
    })
    token = verified.json()["token"]
    headers = {"Authorization": "Bearer " + token}
    agreed = client.post("/api/terms", headers=headers, json=terms_payload())
    assert agreed.status_code == 200, agreed.text
    return headers


def test_config_shows_live_mode_and_pay_cap(monkeypatch, tmp_path):
    client = _app(monkeypatch, tmp_path, BETTY_AI="live", LIGHTCHAIN_API_KEY="test-key")
    config = client.get("/api/config").json()
    assert config["ai_mode"] == "live"
    assert config["demo_pay_runs_per_wallet_per_day"] == 3
    assert config["demo_lcai_cap"] == 8
    assert config["demo_daily_job_cap"] == 60


def test_admin_usage_is_owner_only(monkeypatch, tmp_path):
    from tests.test_api import _accept

    client = _app(monkeypatch, tmp_path, BETTY_AI="live", LIGHTCHAIN_API_KEY="test-key")
    owner_headers = _session(client, "0x" + "11" * 32)
    pinned = client.post("/api/pin", headers=owner_headers, json={"pin": "2468"})
    assert pinned.status_code == 200, pinned.text
    stranger_account = Account.from_key("0x" + "22" * 32)
    invited = client.post("/api/members/invite", headers=owner_headers, json={
        "wallet": stranger_account.address, "payment_pin": "2468",
    })
    assert invited.status_code == 200, invited.text
    _accept(client, "0x" + "22" * 32, invited.json()["business_id"])
    stranger = _session(client, "0x" + "22" * 32)
    denied = client.get("/api/admin/usage", headers=stranger)
    assert denied.status_code == 403
    from budget import utc_day
    client.app.state.box.db.reserve_lcai(utc_day(), 50, 8000)
    usage = client.get("/api/admin/usage", headers=owner_headers)
    assert usage.status_code == 200
    assert usage.json() == {"jobs": 1, "lcai": 0.05, "cap": 8}


def test_badge_switches_with_ai_mode(tmp_path):
    from tests.bzutil import screen_html

    base = {
        "screen": "landing",
        "config": {"mode": "demo"},
    }
    practice = screen_html(tmp_path, {**base, "config": {"mode": "demo", "ai_mode": "mock"}})
    live = screen_html(tmp_path / "live", {**base, "config": {"mode": "demo", "ai_mode": "live"}})
    assert "Practice mode. No real AI jobs." in practice["html"]
    # "This copy uses a real AI" did not say what Betty does, or that the AI can be wrong.
    assert "This copy uses a real AI." not in live["html"]
    assert "Betty's answers come from a real AI, and it can be wrong." in live["html"]
    assert "Job pending" in practice["pending"]
    assert "Job pending" in practice["bare"]
    assert "https://lightscan.app/ai/jobs/218889" in practice["numeric"]
    assert "https://lightscan.app/ai/jobs/218889" in practice["prefixed"]
    assert "lightscan.app/ai/jobs/" not in practice["html"]
