"""The sample-biller host serves the sample pages and not the app."""

from fastapi.testclient import TestClient

from sample_biller.site import BANNER
from tests.test_api import _fresh

DOOR = "mill-4401.example"
DESK = "desk-4401.example"


def test_the_sample_host_does_not_serve_the_app(monkeypatch, tmp_path):
    loaded = _fresh(
        monkeypatch, tmp_path, mode="demo", SAMPLE_BILLER_HOST=DOOR,
    )
    door = TestClient(loaded.app, base_url="http://" + DOOR + ":8443")
    desk = TestClient(loaded.app, base_url="http://" + DESK)
    for path in ("/api/health", "/api/auth/nonce", "/a2a", "/.well-known/agent-card.json"):
        refused = door.get(path)
        assert refused.status_code == 404, path
        assert refused.json()["detail"] == "Not found"
    posted = door.post("/api/auth/nonce", json={"wallet": "0x" + "44" * 20})
    assert posted.status_code == 404
    page = door.get("/sign-in")
    assert page.status_code == 200
    assert BANNER in page.text
    sample_health = door.get("/health")
    assert sample_health.status_code == 200
    assert sample_health.json()["service"] == "sample-biller"
    health = desk.get("/api/health")
    assert health.status_code == 200
    assert health.json()["service"] == "agentbetty"
    assert desk.get("/sign-in").status_code == 404
