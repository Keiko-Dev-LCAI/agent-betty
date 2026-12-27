"""Live model check and the AI budget warning. No real Lightchain call."""

import importlib.util
import json
from pathlib import Path

from eth_account import Account

from tests.aiwait import finish
from budget import LocalSpend, utc_day
from db import DB
from lightchain import account_from_body
from modelcheck import (
    DEMO_WARNING,
    OWNER_WARNING,
    SELF_HOST_WARNING,
    budget_message,
    check_status,
    near_spend,
)

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("betty_test_api", Path(__file__).with_name("test_api.py"))
_api = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_api)
_fresh = _api._fresh
_sign_in = _api._sign_in
_agree_and_pin = _api._agree_and_pin


def test_check_and_budget_rules():
    assert check_status({"ok": True}) == "works"
    assert check_status({"ok": False}) == "failed"
    assert check_status(None) == "failed"
    assert near_spend(6399, 8000) is False
    assert near_spend(6400, 8000) is True
    assert near_spend(1, 0) is False
    assert budget_message("demo", 6400, 8, 0, {"prepaid_milli": 10}) == DEMO_WARNING
    assert budget_message("self-hosted", 0, 8, 0, {"prepaid_milli": 10}) == SELF_HOST_WARNING
    assert budget_message("self-hosted", 0, 8, 0, {"cap_milli": 1000, "spend_milli": 800}) == SELF_HOST_WARNING
    assert budget_message("self-hosted", 800, 8, 1000, {}) == OWNER_WARNING
    assert budget_message("self-hosted", 0, 8, 0, {}) == ""
    assert account_from_body({"data": [{"fee": 0.05}], "balance": 10 ** 20}) == {}
    found = account_from_body({"usage": {"spend_cap": 8, "spent_today": 7}})
    assert found == {"cap_milli": 8000, "spend_milli": 7000}


def test_local_spend_records_without_a_cap(tmp_path):
    class Inner:
        def chat(self, job, messages, max_tokens=256, require_json=True):
            return {"cost_milli": 40, "job_id": "j"}

    database = DB(tmp_path / "a.db")
    LocalSpend(Inner(), database).chat("chat", [])
    assert database.lcai_snapshot(utc_day()) == (40, 1)


def test_settings_copy_lists_every_model_and_the_banner():
    view = (ROOT / "static" / "js" / "view.js").read_text(encoding="utf-8")
    app = (ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")
    assert "checked:" in view
    assert 'data-action="model-check"' in view
    assert "const tested = s.me.pay_tested" in view
    assert "budgetWarning" in view
    assert "Take the 2-minute tour" in view
    assert "Skip tour" in view
    assert "/api/lightchain/model-check" in app
    assert "/api/ai/budget" in app
    assert "start-tour" in app
    # The old check required the tour title "ND-1042" in view.js and the hash
    # "#/bill/b-nd5" in app.js. That hash only changed once someone was signed in,
    # so the front page never showed the bill. The sample bill now lives in tour.js.
    tour = (ROOT / "static" / "js" / "tour.js").read_text(encoding="utf-8")
    assert 'pageId: "b-nd5"' in tour


def _models(self):
    self.last_account = {}
    return [{"id": "tiny-test", "fee": 0.02}, {"id": "mistral-small:24b", "fee": 0.05}]


def test_one_job_check_does_not_unlock_pay(monkeypatch, tmp_path):
    calls = []

    def chat(self, job, messages, max_tokens=64, require_json=True):
        calls.append(self.model_for(job))
        return {
            "model": self.model_for(job),
            "seconds": 0.1,
            "job_id": "job-77",
            "parsed": {"ok": True},
            "content": "{\"ok\":true}",
            "cost_milli": 20,
        }

    client = _fresh(monkeypatch, tmp_path, mode="demo", key="demo-test-key")
    import lightchain
    import server
    monkeypatch.setattr(lightchain.Lightchain, "chat", chat)
    monkeypatch.setattr(lightchain.Lightchain, "models_list", _models)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    checked = finish(client, client.post("/api/lightchain/model-check", headers=headers, json={"model": "tiny-test"}), headers)
    assert checked.status_code == 200, checked.text
    assert checked.json()["status"] == "works"
    assert checked.json()["job_id"] == "job-77"
    assert calls == ["tiny-test"]
    assert "demo-test-key" not in checked.text
    listed = client.get("/api/lightchain/models", headers=headers)
    assert listed.json()["checks"]["tiny-test"] == "works"
    assert listed.json()["models"][1]["id"] == "mistral-small:24b"
    biz = server.app.state.box.db.business(client.get("/api/me", headers=headers).json()["business_id"])
    assert json.loads(biz["unlocked_json"]) == []
    refused = client.post("/api/settings/models", headers=headers, json={
        "payment_pin": "482913",
        "models": {
            "pay": "tiny-test",
            "read": "mistral-small:24b",
            "review": "mistral-small:24b",
            "chat": "mistral-small:24b",
        },
    })
    assert refused.status_code == 400
    assert refused.json()["detail"] == "Not tested for paying yet"

    def fail_chat(self, job, messages, max_tokens=64, require_json=True):
        calls.append("fail")
        return {"model": "tiny-test", "seconds": 0.1, "job_id": "job-78", "parsed": {"nope": 1}, "content": "no", "cost_milli": 20}

    monkeypatch.setattr(lightchain.Lightchain, "chat", fail_chat)
    failed = finish(client, client.post("/api/lightchain/model-check", headers=headers, json={"model": "tiny-test"}), headers)
    assert failed.status_code == 200, failed.text
    assert failed.json()["status"] == "failed"
    again = client.get("/api/lightchain/models", headers=headers)
    assert again.json()["checks"]["tiny-test"] == "failed"


def test_model_check_is_owner_wallet_only_on_the_demo(monkeypatch, tmp_path):
    calls = []

    def chat(self, job, messages, max_tokens=64, require_json=True):
        calls.append(job)
        return {"parsed": {"ok": True}, "job_id": "job-1", "cost_milli": 20}

    other = Account.from_key("0x" + "22" * 32).address
    client = _fresh(monkeypatch, tmp_path / "other", mode="demo", owner=other, key="demo-test-key", DEMO_PUBLIC="1")
    import lightchain
    import server
    monkeypatch.setattr(lightchain.Lightchain, "chat", chat)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    refused = client.post("/api/lightchain/model-check", headers=headers, json={"model": "tiny-test"})
    assert refused.status_code == 403
    assert calls == []

    preview_app = _fresh(monkeypatch, tmp_path / "preview", mode="demo", key="demo-test-key")
    monkeypatch.setattr(lightchain.Lightchain, "chat", chat)
    _owner, owner_headers = _sign_in(preview_app)
    _agree_and_pin(preview_app, owner_headers)
    role = preview_app.post("/api/demo/preview", headers=owner_headers, json={"role": "approver"})
    assert role.status_code == 200, role.text
    blocked = preview_app.post("/api/lightchain/model-check", headers=owner_headers, json={"model": "tiny-test"})
    assert blocked.status_code == 403
    assert calls == []

    practice = _fresh(monkeypatch, tmp_path / "practice", key="demo-test-key", BETTY_AI="mock")
    monkeypatch.setattr(lightchain.Lightchain, "chat", chat)
    _owner, practice_headers = _sign_in(practice)
    _agree_and_pin(practice, practice_headers)
    quiet = practice.post("/api/lightchain/model-check", headers=practice_headers, json={"model": "tiny-test"})
    assert quiet.status_code == 200, quiet.text
    assert quiet.json()["status"] == "not checked"
    assert "Practice mode" in quiet.json()["message"]
    assert calls == []


def test_budget_banner_and_one_alert(monkeypatch, tmp_path):
    demo = _fresh(monkeypatch, tmp_path / "demo", mode="demo", key="")
    import server
    _owner, headers = _sign_in(demo)
    _agree_and_pin(demo, headers)
    server.app.state.box.db.add_lcai(utc_day(), 6399)
    quiet = demo.get("/api/ai/budget", headers=headers)
    assert quiet.status_code == 200, quiet.text
    assert quiet.json()["message"] == ""
    assert quiet.json()["near"] is False
    server.app.state.box.db.add_lcai(utc_day(), 1)
    near = demo.get("/api/ai/budget", headers=headers)
    assert near.json()["message"] == DEMO_WARNING
    business_id = demo.get("/api/me", headers=headers).json()["business_id"]
    alerts = [row for row in server.app.state.box.db.security_alerts(business_id) if row["rule"] == "ai_budget"]
    assert len(alerts) == 1
    assert alerts[0]["message"] == DEMO_WARNING
    demo.get("/api/ai/budget", headers=headers)
    alerts = [row for row in server.app.state.box.db.security_alerts(business_id) if row["rule"] == "ai_budget"]
    assert len(alerts) == 1

    hosted = _fresh(monkeypatch, tmp_path / "hosted", key="")
    _owner, hosted_headers = _sign_in(hosted)
    _agree_and_pin(hosted, hosted_headers)
    missing = hosted.post("/api/settings/ai-budget", headers=hosted_headers, json={"budget": "1.5"})
    assert missing.status_code == 400
    assert missing.json()["detail"] == "Enter your payment PIN."
    saved = hosted.post("/api/settings/ai-budget", headers=hosted_headers, json={"budget": "1.5", "payment_pin": "482913"})
    assert saved.status_code == 200, saved.text
    assert saved.json()["budget_lcai"] == 1.5
    assert hosted.get("/api/me", headers=hosted_headers).json()["ai_budget_lcai"] == 1.5
    server.app.state.box.db.add_lcai(utc_day(), 1200)
    owned = hosted.get("/api/ai/budget", headers=hosted_headers)
    assert owned.json()["message"] == OWNER_WARNING
    off = hosted.post("/api/settings/ai-budget", headers=hosted_headers, json={"budget": "0", "payment_pin": "482913"})
    assert off.status_code == 200, off.text
    cleared = hosted.get("/api/ai/budget", headers=hosted_headers)
    assert cleared.json()["message"] == ""

    copy = _fresh(monkeypatch, tmp_path / "copy", key="demo-test-key")
    _owner, copy_headers = _sign_in(copy)
    _agree_and_pin(copy, copy_headers)
    server.app.state.box.account_cache = {"prepaid_milli": 10}
    low = copy.get("/api/ai/budget", headers=copy_headers)
    assert low.json()["message"] == SELF_HOST_WARNING
    assert "demo-test-key" not in low.text


def test_budget_alert_uses_the_cap_day(monkeypatch, tmp_path):
    """A UTC stamp from the next calendar day still counts as this cap day."""
    from datetime import datetime
    from zoneinfo import ZoneInfo

    import db as dbmod
    from dates import cap_day

    moment = datetime(2026, 12, 22, 3, 30, tzinfo=ZoneInfo("UTC"))
    day = cap_day(moment)
    assert day == "2026-12-21"
    assert moment.date().isoformat() == "2026-12-22"
    demo = _fresh(monkeypatch, tmp_path / "cap-day", mode="demo", key="")
    import server
    monkeypatch.setattr(server, "utc_day", lambda: day)
    monkeypatch.setattr(dbmod, "now_iso", lambda: "2026-12-22T03:30:00Z")
    _owner, headers = _sign_in(demo)
    _agree_and_pin(demo, headers)
    server.app.state.box.db.add_lcai(day, 6400)
    first = demo.get("/api/ai/budget", headers=headers)
    assert first.status_code == 200, first.text
    assert first.json()["message"] == DEMO_WARNING
    business_id = demo.get("/api/me", headers=headers).json()["business_id"]
    demo.get("/api/ai/budget", headers=headers)
    alerts = [row for row in server.app.state.box.db.security_alerts(business_id) if row["rule"] == "ai_budget"]
    assert len(alerts) == 1
    assert str(alerts[0]["ts"]).startswith("2026-12-22")
