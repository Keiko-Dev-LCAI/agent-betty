"""Demo visitors cannot keep the shared browser awake all the time."""

from eth_account import Account

from tests.test_api import _fresh, _sign_in, terms_payload

HOURS = {
    "mode": "hours",
    "days": [3, 5],
    "start": "07:20",
    "end": "11:45",
    "tz": "America/Denver",
}


def _terms(client, headers):
    agreed = client.post("/api/terms", headers=headers, json=terms_payload())
    assert agreed.status_code == 200, agreed.text


def test_a_demo_visitor_cannot_stay_awake_and_a_hosted_owner_can(monkeypatch, tmp_path):
    demo = _fresh(monkeypatch, tmp_path / "demo", mode="demo")
    _operator, operator_headers = _sign_in(demo)
    _terms(demo, operator_headers)
    assert demo.get("/api/me", headers=operator_headers).json()["operator"] is True
    _visitor, visitor_headers = _sign_in(demo, Account.create())
    _terms(demo, visitor_headers)
    assert demo.get("/api/me", headers=visitor_headers).json()["operator"] is False
    hours = demo.post("/api/settings/awake", headers=visitor_headers, json=HOURS)
    assert hours.status_code == 200, hours.text
    assert hours.json()["keep_awake"]["mode"] == "hours"
    refused = demo.post("/api/settings/awake", headers=visitor_headers, json={**HOURS, "mode": "always"})
    assert refused.status_code == 403
    assert refused.json()["detail"] == "On the demo, only the operator can keep the browser awake all the time."
    shown = demo.get("/api/me", headers=visitor_headers).json()["keep_awake"]
    assert shown["mode"] == "hours"
    allowed = demo.post("/api/settings/awake", headers=operator_headers, json={**HOURS, "mode": "always"})
    assert allowed.status_code == 200, allowed.text
    assert allowed.json()["keep_awake"]["mode"] == "always"
    hosted = _fresh(monkeypatch, tmp_path / "hosted", mode="self-hosted")
    _owner, hosted_headers = _sign_in(hosted)
    _terms(hosted, hosted_headers)
    assert hosted.get("/api/me", headers=hosted_headers).json()["operator"] is False
    saved = hosted.post("/api/settings/awake", headers=hosted_headers, json={**HOURS, "mode": "always"})
    assert saved.status_code == 200, saved.text
    assert saved.json()["keep_awake"]["mode"] == "always"
    assert hosted.get("/api/me", headers=hosted_headers).json()["keep_awake"]["mode"] == "always"
