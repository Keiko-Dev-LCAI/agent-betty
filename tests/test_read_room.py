"""The server decides whether a read has room. A budget of 0 is no limit."""

import json
from pathlib import Path

from budget import utc_day
from modelcheck import DEMO_WARNING, OWNER_WARNING
from tests.aiwait import finish
from tests.test_api import _agree_and_pin, _fresh, _sign_in

ROOT = Path(__file__).resolve().parents[1]
PAPER = "Invoice ND-1\nAmount 12.00\n"


def _post(client, headers):
    return client.post("/api/read", headers=headers, json={"task": "bill", "data": PAPER})


def test_the_page_no_longer_counts_room_itself():
    text = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    intake = text.split("async function readIntakeGuess", 1)[1].split("async function saveIntakeDraft", 1)[0]
    assert "jobsThatFit" not in intake
    assert "modelFee" not in intake
    assert "liveModels" not in intake
    assert "/api/ai/budget" not in intake
    assert "reason" in intake
    kept = text.split("async function finishIntakeRead", 1)[1].split("async function sendIntakeLetter", 1)[0]
    assert "asked.reason" in kept


def _stub(seen):
    class Stub:
        def chat(self, job, messages, max_tokens=256, require_json=True):
            seen["n"] += 1
            assert job == "read"
            return {"content": json.dumps({}), "job_id": "chatcmpl-room", "model": "stub-read"}

    return Stub()


def test_zero_budget_allows_a_read_and_a_near_budget_refuses_with_its_sentence(monkeypatch, tmp_path):
    import server

    seen = {"n": 0}
    home = _fresh(monkeypatch, tmp_path / "home", key="test-key")
    monkeypatch.setattr(server, "_client", lambda *args, **kwargs: _stub(seen))
    _owner, headers = _sign_in(home)
    _agree_and_pin(home, headers)
    db = home.app.state.box.db
    db.add_lcai(utc_day(), 50_000)
    opened = finish(home, _post(home, headers), headers)
    assert opened.status_code == 200, opened.text
    assert opened.json()["called"] is True
    assert seen["n"] == 1
    me = home.get("/api/me", headers=headers).json()
    db.update_business(me["business_id"], ai_budget_milli=1000)
    refused = _post(home, headers)
    assert refused.status_code == 429, refused.text
    assert refused.json()["detail"]["message"] == OWNER_WARNING
    assert seen["n"] == 1
    assert "ND-1" not in refused.text

    demo_seen = {"n": 0}
    demo = _fresh(
        monkeypatch, tmp_path / "demo", mode="demo", owner="", key="test-key",
        DEMO_PUBLIC="1", DEMO_DAILY_LCAI_CAP="8",
    )
    monkeypatch.setattr(server, "_client", lambda *args, **kwargs: _stub(demo_seen))
    _person, dheaders = _sign_in(demo, "0x" + "48" * 32)
    _agree_and_pin(demo, dheaders)
    quiet = finish(demo, _post(demo, dheaders), dheaders)
    assert quiet.status_code == 200, quiet.text
    assert demo_seen["n"] == 1
    demo.app.state.box.db.add_lcai(utc_day(), 6400)
    near = _post(demo, dheaders)
    assert near.status_code == 429, near.text
    assert near.json()["detail"]["message"] == DEMO_WARNING
    assert demo_seen["n"] == 1
    assert "ND-1" not in near.text
