"""BUILD4 fixes: weak PINs, demo locks, browser allow-list, stop, and keep-awake."""

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
import pytest
from fastapi.testclient import TestClient

from betty_browser.drivers import DriverError, HtmlSession
from tests.test_api import _agree_and_pin, _fresh, _sign_in, terms_payload

ROOT = Path(__file__).resolve().parents[1]
PIN = "482913"


def test_weak_pins_are_refused_and_a_mixed_pin_is_not(client):
    _owner, headers = _sign_in(client)
    agreed = client.post("/api/terms", headers=headers, json=terms_payload())
    assert agreed.status_code == 200, agreed.text
    for pin in ("1234", "4321", "0000", "9999", "1111", "2024", "1999", "123456", "0123", "9876"):
        refused = client.post("/api/pin", headers=headers, json={"pin": pin})
        assert refused.status_code == 400, pin
        assert refused.json()["detail"] == "That PIN is too easy to guess."
    accepted = client.post("/api/pin", headers=headers, json={"pin": PIN})
    assert accepted.status_code == 200, accepted.text
    for pin in ("1357", "2468"):
        changed = client.post("/api/pin", headers=headers, json={"pin": pin, "current_pin": PIN})
        assert changed.status_code == 200, changed.text
        # Put the suite PIN back so this client is not left on 1357.
        back = client.post("/api/pin", headers=headers, json={"pin": PIN, "current_pin": pin})
        assert back.status_code == 200, back.text


def test_client_pin_rule_matches_the_server():
    import shutil
    import subprocess

    node = shutil.which("node")
    assert node
    script = """
import { pinIsWeak } from "./static/js/format.js";
const weak = ["1234", "4321", "0000", "9999", "2024", "1999", "123456", "0123", "9876"];
const ok = ["482913", "1357", "2468"];
if (weak.some((pin) => !pinIsWeak(pin))) process.exit(2);
if (ok.some((pin) => pinIsWeak(pin))) process.exit(3);
console.log("ok");
"""
    ran = subprocess.run([node, "--input-type=module", "--eval", script], cwd=ROOT, capture_output=True, text=True, check=False)  # noqa: S603  argument list is written here; the shell is not used
    assert ran.returncode == 0, ran.stderr
    assert ran.stdout.strip() == "ok"


def test_demo_refuses_a_login_and_a_foreign_pay_site(monkeypatch, tmp_path):
    demo = _fresh(monkeypatch, tmp_path, mode="demo", owner="", SAMPLE_BILLER_HOST="biller.agentbetty.test")
    _owner, headers = _sign_in(demo)
    _agree_and_pin(demo, headers)
    login = demo.post("/api/records", headers=headers, json={
        "kind": "login", "iv": "sampleloginivvv", "ciphertext": "c2FtcGxlLWxvZ2lu", "payment_pin": PIN,
    })
    assert login.status_code == 403
    assert login.json()["detail"] == "Demo mode can't save real logins."
    missing = demo.post("/api/records", headers=headers, json={
        "kind": "vendor", "iv": "iviviviviviviviv", "ciphertext": "Y2lwaGVydGV4dA==",
    })
    assert missing.status_code == 400
    foreign = demo.post("/api/records", headers=headers, json={
        "kind": "vendor", "iv": "iviviviviviviviv", "ciphertext": "Y2lwaGVydGV4dA==",
        "pay_site": "https://evil.test/pay",
    })
    assert foreign.status_code == 403
    assert "sample biller" in foreign.json()["detail"]
    for site in ("", "https://pay.harborline.example", "https://biller.agentbetty.test/onboarding"):
        saved = demo.post("/api/records", headers=headers, json={
            "kind": "vendor", "iv": "iviviviviviviviv", "ciphertext": "Y2lwaGVydGV4dA==", "pay_site": site,
        })
        assert saved.status_code == 200, (site, saved.text)


def test_demo_mock_ignores_a_set_api_key(monkeypatch, tmp_path):
    _fresh(monkeypatch, tmp_path, mode="demo", key="sk-present", BETTY_AI="mock")
    import server
    box = server.app.state.box
    assert box.mode == "demo"
    assert box.ai_mode == "mock"
    assert box.api_key == ""


def test_browser_refuses_a_host_outside_the_list(monkeypatch):
    monkeypatch.setenv("ALLOWED_HOSTS", "pay.sample.test")
    monkeypatch.setenv("BROWSER_TOKEN", "browser-test-token")
    monkeypatch.setenv("BROWSER_DRIVER", "html")
    monkeypatch.setenv("BETTY_MODE", "test")
    import betty_browser.server as browser
    client = TestClient(browser.app)
    headers = {"Authorization": "Bearer browser-test-token"}
    refused = client.post("/sessions", headers=headers, json={"allow_host": "evil.test"})
    assert refused.status_code == 403
    assert refused.json()["detail"] == "That site is not allowed on this copy."
    opened = client.post("/sessions", headers=headers, json={"allow_host": "pay.sample.test"})
    assert opened.status_code == 200, opened.text
    sid = opened.json()["id"]
    try:
        closed = client.delete(f"/sessions/{sid}", headers=headers)
        assert closed.status_code == 200, closed.text
    finally:
        browser._SESSIONS.pop(sid, None)


def test_off_host_redirect_is_refused():
    session = HtmlSession("vendor.example")
    original = session.client

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"location": "https://evil.example/steal"})

    session.client = httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=False)
    try:
        with pytest.raises(DriverError, match="outside this run"):
            session.goto("https://vendor.example/pay")
    finally:
        session.close()
        original.close()


def test_lock_during_a_run_stops_with_nothing_paid(client):
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    import server
    me = client.get("/api/me", headers=headers).json()
    db = server.app.state.box.db
    run_id = db.create_run(me["business_id"], "b-1", me["wallet"], 2, False)
    assert run_id
    db.update_run(run_id, status="running", last_message="Opening the vendor page.")
    stopped = client.post(f"/api/runs/{run_id}/stop", headers=headers, json={"reason": "the screen locked"})
    assert stopped.status_code == 200, stopped.text
    body = stopped.json()
    assert body["status"] == "failed"
    assert body["last_message"] == "Betty stopped: the screen locked. Nothing was paid."
    again = db.create_run(me["business_id"], "b-2", me["wallet"], 2, False)
    assert again


def test_stop_after_a_confirmation_needs_review(client):
    import payrun
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    import server
    me = client.get("/api/me", headers=headers).json()
    db = server.app.state.box.db
    run_id = db.create_run(me["business_id"], "b-3", me["wallet"], 2, False)
    db.update_run(run_id, status="confirm", last_message="Ready to confirm.")
    control = payrun.Control()
    control.outline = {"title": "Paid", "text": ["Confirmation number AB-9912"]}
    payrun._CONTROLS[run_id] = control
    try:
        stopped = client.post(f"/api/runs/{run_id}/stop", headers=headers, json={"reason": "the screen locked"})
    finally:
        payrun._CONTROLS.pop(run_id, None)
    assert stopped.status_code == 200, stopped.text
    body = stopped.json()
    assert body["status"] == "needs_review"
    assert "already showed a confirmation" in body["last_message"]
    plain = payrun.stop_result("the screen locked", {"text": ["Amount paid $12.00"]}, clicking=False)
    assert plain[0] == "failed"


def test_keep_awake_pings_only_inside_the_hours(client):
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    moment = datetime(2026, 12, 16, 15, 0, tzinfo=ZoneInfo("UTC"))
    saved = client.post("/api/settings/awake", headers=headers, json={
        "mode": "hours",
        "days": [moment.isoweekday()],
        "start": "14:00",
        "end": "16:00",
        "tz": "UTC",
    })
    assert saved.status_code == 200, saved.text
    import server
    box = server.app.state.box
    calls = []
    assert server.tick_browser(box, now=moment, probe=lambda: calls.append("in")) is True
    later = moment.replace(hour=16, minute=30)
    assert server.tick_browser(box, now=later, probe=lambda: calls.append("out")) is False
    assert calls == ["in"]


def test_two_demo_businesses_cannot_read_each_others_profile(monkeypatch, tmp_path):
    demo = _fresh(monkeypatch, tmp_path, mode="demo", owner="")
    _a, headers_a = _sign_in(demo, "0x" + "11" * 32)
    _agree_and_pin(demo, headers_a)
    _b, headers_b = _sign_in(demo, "0x" + "22" * 32)
    _agree_and_pin(demo, headers_b)
    fields = ["legal_name"]
    saved_a = demo.post("/api/records", headers=headers_a, json={
        "kind": "profile", "id": "profile", "iv": "a" * 16, "ciphertext": "cHJvZmlsZS1h", "fields": fields,
    })
    assert saved_a.status_code == 200, saved_a.text
    saved_b = demo.post("/api/records", headers=headers_b, json={
        "kind": "profile", "id": "profile", "iv": "b" * 16, "ciphertext": "cHJvZmlsZS1i", "fields": fields,
    })
    assert saved_b.status_code == 200, saved_b.text
    listed_a = [row for row in demo.get("/api/records", headers=headers_a).json()["records"] if row["id"] == "profile"]
    listed_b = [row for row in demo.get("/api/records", headers=headers_b).json()["records"] if row["id"] == "profile"]
    assert [row["ciphertext"] for row in listed_a] == ["cHJvZmlsZS1h"]
    assert [row["ciphertext"] for row in listed_b] == ["cHJvZmlsZS1i"]
    overwrite = demo.put("/api/records/profile", headers=headers_a, json={
        "iv": "c" * 16, "ciphertext": "cHJvZmlsZS1hMg==", "fields": fields,
        "base_rev": saved_a.json()["rev"],
    })
    assert overwrite.status_code == 200, overwrite.text
    still_b = [row for row in demo.get("/api/records", headers=headers_b).json()["records"] if row["id"] == "profile"]
    assert [row["ciphertext"] for row in still_b] == ["cHJvZmlsZS1i"]
    import server
    rows = server.app.state.box.db.conn.execute(
        "SELECT business_id, ciphertext FROM records WHERE id='profile'"
    ).fetchall()
    assert len(rows) == 2
    assert len({row[0] for row in rows}) == 2


def test_client_has_the_build4_controls(client, tmp_path):
    from tests.bzutil import screen_html

    served = client.get("/sw.js")
    assert served.status_code == 200, served.text
    shell = served.text.split("const SHELL", 1)[1].split(";", 1)[0]
    assert '"/"' not in shell
    painted = screen_html(tmp_path, {
        "screen": "app",
        "page": "dashboard",
        "today": "2026-12-20",
        "activity": [],
        "updateReady": True,
        "docs": {"bills": [], "vendors": [], "logins": []},
        "config": {"ai_mode": "mock", "mode": "demo"},
        "me": {"effective_role": "owner", "role": "owner"},
        "autopayRun": {"id": "ap-kiln", "status": "confirm", "steps": []},
    })
    assert "New version of Agent Betty ready." in painted["html"]
    assert 'data-action="reload-build"' in painted["html"]
    assert 'data-action="autopay-confirm"' in painted["html"]


def test_sample_login_is_attached_before_pay_now(tmp_path):
    """Demo logins stay in memory. A paint or a Pay now click during desk load must already have them."""
    from tests.bzutil import sample_login_attached

    painted = sample_login_attached(tmp_path)
    assert painted["wrote"] is True
    assert painted["attached"] is True
    assert painted["stillAttached"] is True
    assert painted["payError"] != "This bill has no saved login."
    assert "browser is down" in painted["payError"]


@pytest.fixture()
def client(monkeypatch, tmp_path):
    return _fresh(monkeypatch, tmp_path)
