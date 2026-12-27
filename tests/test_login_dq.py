"""A locked device PIN ends at a real wallet sign-in, and device rows are capped."""

from pathlib import Path

from limits import DEVICE_CAP
from tests.test_api import _fresh, _sign_in

ROOT = Path(__file__).resolve().parents[1]
DEVICE = "pine-desk-07"
FIRST = "pine-seal-07-open"
RENEWED = "pine-seal-07-next"


def _secret(client, headers, body):
    return client.post("/api/devices/secret", headers=headers, json=body)


def test_six_wrong_pins_then_sign_in_saves_a_new_pin(monkeypatch, tmp_path):
    app = (ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")
    offered = app[app.index("async function leaveForWalletSignIn"):app.index("async function saveLoginWrap")]
    assert 'setToken("")' in offered
    assert 'S.screen = "landing"' in offered
    assert "vault" not in offered
    finish = app[app.index("async function finishSignIn"):app.index("async function signIn")]
    assert "fails: 0" in finish
    sign = app[app.index("async function signIn"):app.index("async function answerInvite")]
    assert '"/api/auth/verify"' in sign
    unlock = app[app.index("async function unlock"):app.index("async function openDesk")]
    counted = app[app.index("async function keepPinFailure"):app.index("async function unlock")]
    assert "leaveForWalletSignIn" in unlock
    assert "leaveForWalletSignIn" in counted
    view = (ROOT / "static" / "js" / "view.js").read_text(encoding="utf-8")
    landing = view[view.index("function landing"):view.index("function terms")]
    assert 'data-action="sign-in"' in landing

    client = _fresh(monkeypatch, tmp_path)
    _account, headers = _sign_in(client)
    enrolled = _secret(client, headers, {"device_id": DEVICE, "verifier": FIRST, "reset": True})
    assert enrolled.status_code == 200
    for index in range(1, 5):
        bad = _secret(client, headers, {"device_id": DEVICE, "proof": f"pine-miss-07-{index}"})
        assert bad.status_code == 403
        assert "didn't match" in bad.text
    for index in range(5, 7):
        locked = _secret(client, headers, {"device_id": DEVICE, "proof": f"pine-miss-07-{index}"})
        assert locked.status_code == 403
        assert "Five wrong login PINs" in locked.text
    still = _secret(client, headers, {"device_id": DEVICE, "proof": FIRST})
    assert still.status_code == 403
    assert "Five wrong login PINs" in still.text

    _account, headers = _sign_in(client)
    renewed = _secret(client, headers, {"device_id": DEVICE, "verifier": RENEWED, "reset": True})
    assert renewed.status_code == 200
    marked = client.post(
        "/api/devices/pin",
        headers=headers,
        json={"device_id": DEVICE, "has_pin": True},
    )
    assert marked.status_code == 200
    assert marked.json()["devices"] >= 1
    opened = _secret(client, headers, {"device_id": DEVICE, "proof": RENEWED})
    assert opened.status_code == 200
    assert opened.json().get("secret")
    me = client.get("/api/me", headers=headers)
    assert me.status_code == 200


def test_thirty_device_ids_name_the_older_ones(monkeypatch, tmp_path):
    assert DEVICE_CAP < 30
    client = _fresh(monkeypatch, tmp_path)
    _account, headers = _sign_in(client)
    stored = []
    for index in range(1, 31):
        device = f"pine-row-07-{index:02d}"
        response = _secret(
            client,
            headers,
            {"device_id": device, "verifier": "pine-seal-07-rows", "reset": True},
        )
        if response.status_code == 200:
            stored.append(device)
            continue
        assert response.status_code == 403, response.status_code
        detail = response.json()["detail"]
        assert "older" in detail.lower()
        assert device not in detail
        assert "secret" not in response.json()
        for prior in stored:
            assert prior in detail
    assert stored
    assert len(stored) == DEVICE_CAP
    assert len(stored) < 30
