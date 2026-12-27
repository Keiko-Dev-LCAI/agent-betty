"""An empty payment PIN is a missing PIN. It does not count as a wrong try."""

from tests.test_api import _agree_and_pin, _fresh, _sign_in


def test_six_empty_confirms_do_not_lock_and_five_wrong_pins_do(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    import server
    me = client.get("/api/me", headers=headers).json()
    run_id = server.app.state.box.db.create_run(me["business_id"], "b-empty", me["wallet"], 3, False)
    assert run_id
    for _turn in range(3):
        missing = client.post(f"/api/runs/{run_id}/confirm", headers=headers, json={})
        assert missing.status_code == 400, missing.text
        assert missing.json()["detail"] == "Enter your payment PIN."
        blank = client.post(f"/api/runs/{run_id}/confirm", headers=headers, json={"payment_pin": ""})
        assert blank.status_code == 400, blank.text
        assert blank.json()["detail"] == "Enter your payment PIN."
    me = client.get("/api/me", headers=headers).json()
    assert me["pay_fails"] == 0
    assert not me["pay_locked_until"]
    for _turn in range(5):
        wrong = client.post(f"/api/runs/{run_id}/confirm", headers=headers, json={"payment_pin": "9999"})
        assert wrong.status_code == 403, wrong.text
        assert wrong.json()["detail"] == "Wrong payment PIN."
    locked = client.get("/api/me", headers=headers).json()
    assert locked["pay_fails"] == 5
    assert locked["pay_locked_until"]
    again = client.post(f"/api/runs/{run_id}/confirm", headers=headers, json={"payment_pin": "9999"})
    assert again.status_code == 403
    assert again.json()["detail"] == "Payments are locked for 15 minutes."


def test_confirm_and_save_wait_for_four_digits():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    app = (root / "static/js/app.js").read_text(encoding="utf-8")
    hold = (root / "static/js/pinhold.js").read_text(encoding="utf-8")
    confirm = (root / "static/js/payconfirm.js").read_text(encoding="utf-8")
    assert "function armPaymentPins" in app
    assert "armPaymentPins(app)" in app
    assert "pinSendHeld(" in app
    assert "paymentConfirmState(" in app
    assert "typed.length < 4" in hold
    assert "pin.length >= 4" in confirm
