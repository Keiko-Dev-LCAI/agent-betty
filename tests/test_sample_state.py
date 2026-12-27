"""A company's sample autopay and payments survive a restart, and a start does not clear them."""

import secrets
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from sample_biller.site import SAMPLE_PASSWORD, SAMPLE_USERNAME

COMPANY = "a" * 32
OTHER = "b" * 32
TOKEN = secrets.token_hex(8)


def _sign(client, headers=None):
    response = client.post(
        "/sign-in",
        data={"username": SAMPLE_USERNAME, "password": SAMPLE_PASSWORD},
        headers=headers or {},
    )
    assert response.status_code == 200
    return response


def _prepare(monkeypatch, tmp_path):
    from sample_biller import site

    monkeypatch.setenv("BROWSER_TOKEN", TOKEN)
    monkeypatch.setenv("SAMPLE_BILLER_HOST", "biller.test")
    monkeypatch.setenv("SAMPLE_STATE_PATH", str(tmp_path / "state.json"))
    site.drop_memory()
    return site


def test_autopay_and_a_payment_survive_a_restart_and_a_start(monkeypatch, tmp_path):
    site = _prepare(monkeypatch, tmp_path)
    headers = {"X-Betty-Browser": TOKEN, "X-Betty-Company": COMPANY}
    first = TestClient(site.app)
    _sign(first, headers)
    assert "Autopay is on" in first.post("/autopay/on").text
    paid = first.post("/bills/ND-1042/confirm")
    assert "Confirmation number" in paid.text
    site.drop_memory()
    later = TestClient(site.app)
    opened = _sign(later, headers)
    assert "Autopay is on" in later.get("/autopay").text
    assert "bill-ND-1042" not in opened.text
    other = TestClient(site.app)
    other_page = _sign(other, {"X-Betty-Browser": TOKEN, "X-Betty-Company": OTHER})
    assert "Autopay is off" in other.get("/autopay").text
    assert "bill-ND-1042" in other_page.text
    public = TestClient(site.app)
    _sign(public)
    assert "Autopay is on" in public.post("/autopay/on").text
    bare = TestClient(site.app)
    _sign(bare, {"X-Betty-Browser": "not-the-token", "X-Betty-Company": COMPANY})
    assert "Autopay is off" in bare.get("/autopay").text
    site.drop_memory()
    again = TestClient(site.app)
    _sign(again, headers)
    assert "Autopay is on" in again.get("/autopay").text
    import server
    from db import DB

    box = type("Box", (), {"db": DB(tmp_path / "desk.db"), "confirm_wait": 300, "sample_host": "biller.test", "mode": "demo", "sample_reset": False, "browser_awake": False})()
    kept = server._worker_once(box, 1, "")
    assert site.AUTOPAY.get(COMPANY) is True
    assert kept
    site.reset_bills(COMPANY)
    site.drop_memory()
    cleared = TestClient(site.app)
    cleared_page = _sign(cleared, headers)
    assert "Autopay is off" in cleared.get("/autopay").text
    assert "bill-ND-1042" in cleared_page.text


def test_a_day_change_clears_the_store_and_a_start_does_not(monkeypatch, tmp_path):
    site = _prepare(monkeypatch, tmp_path)
    site.AUTOPAY[COMPANY] = True
    site._STATE_LOADED = True
    import server
    from db import DB

    box = type("Box", (), {"db": DB(tmp_path / "day.db"), "confirm_wait": 300, "sample_host": "biller.test", "mode": "demo", "sample_reset": False, "browser_awake": False})()
    today = server._worker_once(box, 1, "")
    assert site.AUTOPAY.get(COMPANY) is True
    day = datetime.now(ZoneInfo("America/New_York")).date().isoformat()
    assert today == day
    server._worker_once(box, 2, "2000-01-01")
    assert COMPANY not in site.AUTOPAY


def test_health_names_a_missing_sample_setting(monkeypatch, tmp_path):
    site = _prepare(monkeypatch, tmp_path)
    assert site.sample_settings_line() == "The sample site can remember settings."
    monkeypatch.delenv("SAMPLE_BILLER_HOST", raising=False)
    text = site.sample_settings_line()
    assert text.startswith("The sample site cannot remember a company's settings.")
    assert "sample host" in text
    assert "biller.test" not in text
    assert TOKEN not in text
