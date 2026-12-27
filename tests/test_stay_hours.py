"""The stay-signed-in box lasts longer than the ordinary session and says so."""

import time
from pathlib import Path

from eth_account.messages import encode_defunct
from eth_account import Account

from tests.test_api import _agree_and_pin, _fresh, _sign_in, _verify

ROOT = Path(__file__).resolve().parents[1]


def _span(exp):
    return exp - time.time()


PROOF = "harbor-seal-36-open"
DEVICE = "harbor-desk-36"


def _stay(client, account):
    nonce = client.post("/api/auth/nonce", json={"wallet": account.address})
    assert nonce.status_code == 200, nonce.text
    message = nonce.json()["message"]
    signed = Account.sign_message(encode_defunct(text=message), account.key)
    stayed = client.post("/api/auth/verify", json={
        "wallet": account.address,
        "message": message,
        "signature": signed.signature.hex(),
        "device_id": DEVICE,
        "stay": True,
    })
    assert stayed.status_code == 200, stayed.text
    return stayed.json()


def _row(client, business_id):
    import server
    return server.app.state.box.db._one(
        "SELECT expires_at, signed_at, stay FROM sessions WHERE business_id=? ORDER BY signed_at DESC LIMIT 1",
        (business_id,),
    )


def _set_clock(client, business_id, signed_at, expires_at):
    import server
    server.app.state.box.db.conn.execute(
        "UPDATE sessions SET signed_at=?, expires_at=? WHERE business_id=?",
        (signed_at, expires_at, business_id),
    )
    server.app.state.box.db.conn.commit()


def test_stay_follows_the_last_pin_and_stops_at_a_week(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, SESSION_HOURS="3", STAY_HOURS="36", STAY_CAP_DAYS="7")
    cfg = client.get("/api/config").json()
    assert cfg["session_hours"] == 3
    assert cfg["stay_hours"] == 36
    assert cfg["stay_cap_days"] == 7
    account, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    me = client.get("/api/me", headers=headers)
    assert me.status_code == 200, me.text
    assert 3 * 3600 - 30 < _span(me.json()["session_exp"]) < 3 * 3600 + 30
    stayed = _stay(client, account)
    assert stayed["stay"] is True
    assert 36 * 3600 - 30 < _span(stayed["expires_at"]) < 36 * 3600 + 30
    stay_headers = {"Authorization": "Bearer " + stayed["token"]}
    business_id = client.get("/api/me", headers=stay_headers).json()["business_id"]
    enrolled = client.post("/api/devices/secret", headers=stay_headers, json={
        "device_id": DEVICE, "verifier": PROOF, "reset": True,
    })
    assert enrolled.status_code == 200, enrolled.text
    assert "token" not in enrolled.json()

    short = time.time() + 1800
    _set_clock(client, business_id, time.time(), short)
    locked = client.post("/api/settings/lock", headers=stay_headers, json={"idle_minutes": 5, "stay": True})
    assert locked.status_code == 200, locked.text
    assert 1700 < _span(locked.json()["session_exp"]) < 1900

    _set_clock(client, business_id, time.time(), time.time() + 900)
    touched = client.get("/api/me", headers=stay_headers)
    assert touched.status_code == 200, touched.text
    assert 800 < _span(touched.json()["session_exp"]) < 1000

    renewed = client.post("/api/devices/secret", headers=stay_headers, json={
        "device_id": DEVICE, "proof": PROOF,
    })
    assert renewed.status_code == 200, renewed.text
    assert 36 * 3600 - 60 < _span(renewed.json()["expires_at"]) < 36 * 3600 + 30
    old = client.get("/api/me", headers=stay_headers)
    assert old.status_code == 401
    fresh_headers = {"Authorization": "Bearer " + renewed.json()["token"]}
    assert client.get("/api/me", headers=fresh_headers).status_code == 200

    signed_at = time.time() - 6 * 86400
    _set_clock(client, business_id, signed_at, time.time() + 120)
    capped = client.post("/api/devices/secret", headers=fresh_headers, json={
        "device_id": DEVICE, "proof": PROOF,
    })
    assert capped.status_code == 200, capped.text
    left = _span(capped.json()["expires_at"])
    assert 0.9 * 86400 < left < 1.1 * 86400

    cap_headers = {"Authorization": "Bearer " + capped.json()["token"]}
    _set_clock(client, business_id, signed_at, time.time() + 500)
    missed = client.post("/api/devices/secret", headers=cap_headers, json={
        "device_id": DEVICE, "proof": "harbor-seal-36-miss",
    })
    assert missed.status_code == 403
    assert "token" not in missed.json()
    assert 400 < _span(_row(client, business_id)["expires_at"]) < 600

    gone = client.post("/api/auth/logout", headers=cap_headers)
    assert gone.status_code == 200, gone.text
    assert client.get("/api/me", headers=cap_headers).status_code == 401

    page = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    assert "for 8 hours" not in page
    assert "Stay signed in 8 h" not in page
    assert "8-hour" not in app
    assert "Sign-in ends at ${formatUntil(S.sessionExp)}" in app
    assert "stayHours(s)" in page
    assert "Tomorrow morning you'll only need your PIN." in page
    assert "ab.place" in app
    assert "Save your work. Unsaved changes will be lost." in app
    client.close()
