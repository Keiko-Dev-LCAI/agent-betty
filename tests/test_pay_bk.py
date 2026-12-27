"""Payment PIN checks are counted once, capped, and hidden on screen."""

import resource
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import HTTPException

from tests.test_api import _agree_and_pin, _fresh, _sign_in

PIN = "482913"
ROOT = Path(__file__).resolve().parents[1]


def _member(client, headers):
    import server
    business_id = client.get("/api/me", headers=headers).json()["business_id"]
    return server, server.app.state.box, server.app.state.box.db.members(business_id)[0]


def _call(server, box, member, pin):
    server._PIN_SCOPE.set({"client": ("198.51.100.77", 9), "headers": []})
    server._check_pin(box, member, pin)


def test_parallel_correct_pins_stay_within_a_memory_bound(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _who, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    server, box, member = _member(client, headers)
    before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss

    def once(_n):
        _call(server, box, member, PIN)

    with ThreadPoolExecutor(max_workers=60) as pool:
        list(pool.map(once, range(60)))
    after = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    assert after - before < 250_000
    fresh = box.db.member_by_id(member["id"])
    assert int(fresh["pay_fails"]) == 0
    assert not fresh["pay_locked_until"]


def test_parallel_wrong_pins_lock_at_the_configured_count(monkeypatch, tmp_path):
    monkeypatch.setenv("PAYMENT_PIN_MAX_TRIES", "4")
    monkeypatch.setenv("PAYMENT_PIN_HARD_LOCK", "9")
    client = _fresh(monkeypatch, tmp_path)
    _who, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    server, box, member = _member(client, headers)
    details = []

    def once(_n):
        try:
            _call(server, box, member, "1357")
        except HTTPException as exc:
            details.append(exc.detail)

    with ThreadPoolExecutor(max_workers=25) as pool:
        list(pool.map(once, range(25)))
    assert details.count("Wrong payment PIN.") == 4
    assert details.count("Payments are locked for 15 minutes.") == 21
    fresh = box.db.member_by_id(member["id"])
    assert int(fresh["pay_fails"]) == 4
    assert fresh["pay_locked_until"]


def test_locked_demo_reset_keeps_pin_alerts_without_a_signature(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="demo")
    _who, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    for _turn in range(5):
        wrong = client.post("/api/pin/check", headers=headers, json={"pin": "1357"})
        assert wrong.status_code == 403, wrong.text
        assert wrong.json()["detail"] == "Wrong payment PIN."
    before = client.get("/api/alerts/security", headers=headers).json()["alerts"]
    pin_alerts = [row["message"] for row in before if row["rule"] == "pin_fail"]
    assert pin_alerts
    locked = client.get("/api/me", headers=headers).json()
    assert locked["pay_fails"] == 5
    for _turn in range(3):
        guess = client.post("/api/demo/reset", headers=headers, json={"payment_pin": PIN})
        assert guess.status_code == 403, guess.text
        assert guess.json()["detail"] == "Sign with your wallet to reset while the payment PIN is locked."
    after = client.get("/api/me", headers=headers).json()
    assert after["pay_fails"] == 5
    assert after["pay_locked_until"]
    kept = client.get("/api/alerts/security", headers=headers).json()["alerts"]
    assert [row["message"] for row in kept if row["rule"] == "pin_fail"] == pin_alerts


def test_every_pin_box_is_a_hidden_field():
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    css = (ROOT / "static/css/app.css").read_text(encoding="utf-8")
    helper = view[view.index("function maskSupported"):view.index("function pinBox")]
    assert 'const type = masked ? "text" : "password"' in helper
    assert 'data-secret="1"' in helper
    assert 'autocomplete="off"' in helper
    assert "webkitTextSecurity" in helper
    pin = view[view.index("function pinBox"):view.index("function pinFields")]
    assert '"numeric"' in pin
    assert "-webkit-text-security: disc" in css
    assert 'type="password"' not in view
    assert 'autocomplete="one-time-code"' not in view
    assert 'secretField("password"' in view
    assert 'secretField("code"' in view
    assert 'name="login_pin"' not in view
    assert 'name="pay_pin"' not in view
    assert 'name="payment_pin"' not in view
    assert 'name="pin"' not in view
    assert view.count("pinBox(") >= 8
    assert 'input[name="login_pin"]' in app
    assert 'input[name="pay_pin"]' in app
    rule = (ROOT / "static/js/pinhold.js").read_text(encoding="utf-8")
    assert "typed.length < 4" in rule
    assert "pinSendHeld(" in app


def test_a_masked_field_is_still_a_secret():
    from betty_browser.drivers import HtmlSession

    session = HtmlSession("biller.test")
    session.html = (
        "<form><label>PIN<input name=\"pin\" type=\"text\" data-secret=\"1\" class=\"secret\" value=\"hidden-sample\"></label>"
        "<label>Note<input name=\"note\" type=\"text\" value=\"visible\"></label></form>"
    )
    session.url = "https://biller.test/desk"
    fields = {row["name"]: row for row in session.outline()["fields"]}
    assert fields["pin"]["type"] == "password"
    assert fields["pin"]["value"] == "••••"
    assert fields["note"]["type"] == "text"
    assert fields["note"]["value"] == "visible"
