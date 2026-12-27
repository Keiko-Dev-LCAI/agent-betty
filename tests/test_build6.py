"""BUILD6 part A: a member can change only their own PIN."""

import importlib
from pathlib import Path

from eth_account import Account

from tests.test_api import _accept, terms_payload

ROOT = Path(__file__).resolve().parents[1]
from fastapi.testclient import TestClient


def _fresh(monkeypatch, tmp_path):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BETTY_MODE", "self-hosted")
    monkeypatch.setenv("AB_NO_THREADS", "1")
    monkeypatch.setenv("SESSION_SECRET", "test-session-secret")
    monkeypatch.setenv("OWNER_WALLET", Account.from_key("0x" + "11" * 32).address)
    import server
    return TestClient(importlib.reload(server).app)


def _sign_in(client, key):
    account = Account.from_key(key)
    nonce = client.post("/api/auth/nonce", json={"wallet": account.address})
    assert nonce.status_code == 200, nonce.text
    message = nonce.json()["message"]
    signed = account.sign_message(
        __import__("eth_account.messages", fromlist=["encode_defunct"]).encode_defunct(text=message)
    )
    verified = client.post("/api/auth/verify", json={
        "wallet": account.address,
        "message": message,
        "signature": signed.signature.hex(),
        "device_id": "device-1",
    })
    assert verified.status_code == 200, verified.text
    return account, {"Authorization": "Bearer " + verified.json()["token"]}


def _agree(client, headers):
    agreed = client.post("/api/terms", headers=headers, json=terms_payload())
    assert agreed.status_code == 200, agreed.text


def test_approver_changes_only_their_own_pin(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    owner, owner_headers = _sign_in(client, "0x" + "11" * 32)
    _agree(client, owner_headers)
    assert client.post("/api/pin", headers=owner_headers, json={"pin": "2468"}).status_code == 200
    approver = Account.from_key("0x" + "22" * 32)
    invited = client.post("/api/members/invite", headers=owner_headers, json={
        "wallet": approver.address, "payment_pin": "2468",
    })
    assert invited.status_code == 200, invited.text
    _accept(client, "0x" + "22" * 32, invited.json()["business_id"])
    _person, approver_headers = _sign_in(client, "0x" + "22" * 32)
    _agree(client, approver_headers)
    forged = client.post("/api/pin", headers=approver_headers, json={
        "pin": "1357",
        "member_id": owner.address,
        "wallet": owner.address,
        "current_pin": "2468",
    })
    assert forged.status_code == 422, forged.text
    assert forged.json()["detail"] == "That request was not valid: member_id"
    owner_still = client.post("/api/pin/check", headers=owner_headers, json={"pin": "2468"})
    assert owner_still.status_code == 200, owner_still.text
    owner_not_theirs = client.post("/api/pin/check", headers=owner_headers, json={"pin": "1357"})
    assert owner_not_theirs.status_code == 403
    approver_not = client.post("/api/pin/check", headers=approver_headers, json={"pin": "1357"})
    assert approver_not.status_code == 400, approver_not.text
    assert approver_not.json()["detail"] == "Set a payment PIN first."
    clean = client.post("/api/pin", headers=approver_headers, json={"pin": "1357", "current_pin": "2468"})
    assert clean.status_code == 200, clean.text
    approver_ok = client.post("/api/pin/check", headers=approver_headers, json={"pin": "1357"})
    assert approver_ok.status_code == 200
    limit = client.post("/api/settings/limit", headers=approver_headers, json={"cents": 5000, "payment_pin": "1357"})
    assert limit.status_code == 403
    owner_pin_on = client.post(
        "/api/devices/pin", headers=owner_headers, json={"device_id": "device-1", "has_pin": True},
    )
    assert owner_pin_on.status_code == 200
    assert owner_pin_on.json()["devices"] == 1
    marked = client.post("/api/devices/pin", headers=approver_headers, json={
        "device_id": "device-1", "has_pin": False, "member_id": owner.address,
    })
    assert marked.status_code == 422, marked.text
    assert marked.json()["detail"] == "That request was not valid: member_id"
    own = client.post("/api/devices/pin", headers=approver_headers, json={
        "device_id": "device-1", "has_pin": False,
    })
    assert own.status_code == 200, own.text
    assert own.json()["devices"] == 0
    team = client.get("/api/team", headers=owner_headers)
    assert team.status_code == 200, team.text
    by_wallet = {row["wallet"].lower(): row for row in team.json()["members"]}
    assert by_wallet[owner.address.lower()]["devices"] == 1
    assert by_wallet[approver.address.lower()]["devices"] == 0


def _sample_spec(username, password="sample-bakery-door-1847"):  # noqa: S107  this stand-in is not a credential
    return {
        "intent": "check_payment",
        "role": "owner",
        "mode": "demo",
        "sample_host": "biller.test",
        "vendor_site": "https://biller.test/bills/2FA-100",
        "username": username,
        "password": password,
        "browser_url": "http://127.0.0.1:9",
        "browser_token": "browser-test-token",
        "bill_id": "b-2fa",
        "invoice_number": "2FA-100",
        "payee": "Northpier Dairy Co-op",
        "amount_cents": 1200,
        "limit_cents": 10000,
        "bill_status": "Approved, waiting for Betty",
    }


def test_demo_accepts_only_the_two_sample_logins():
    import payrun
    from forms import FormError, _reject_before_open

    payrun._check(None, _sample_spec("demo-bakery"))
    payrun._check(None, _sample_spec("demo-2fa"))
    autopay = _sample_spec("demo-2fa")
    autopay["intent"] = "autopay_check"
    payrun._check(None, autopay)
    try:
        payrun._check(None, _sample_spec("other-user"))
    except payrun.PayError as exc:
        assert exc.status == 403
        assert "sample login" in exc.message
    else:
        raise AssertionError("a third username was accepted")
    try:
        payrun._check(None, _sample_spec("demo-2fa", "not-the-sample"))
    except payrun.PayError as exc:
        assert "sample login" in exc.message
    else:
        raise AssertionError("a wrong password was accepted")
    _reject_before_open({
        "url": "https://biller.test/form",
        "mode": "demo",
        "sample_host": "biller.test",
        "username": "demo-2fa",
        "password": "sample-bakery-door-1847",
        "purpose": "sample",
        "browser_url": "http://127.0.0.1:9",
        "browser_token": "browser-test-token",
    })
    try:
        _reject_before_open({
            "url": "https://biller.test/form",
            "mode": "demo",
            "sample_host": "biller.test",
            "username": "real-person",
            "password": "sample-bakery-door-1847",
            "purpose": "sample",
            "browser_url": "http://127.0.0.1:9",
            "browser_token": "browser-test-token",
        })
    except FormError as exc:
        assert exc.status == 403
    else:
        raise AssertionError("a real username was accepted")
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    sample = (ROOT / "static/js/sample.js").read_text(encoding="utf-8")
    site = (ROOT / "sample_biller/site.py").read_text(encoding="utf-8")
    assert "function demoSampleUser" in app
    assert "login-2fa" in sample
    assert "2FA-100" in sample
    assert '("2FA-100"' in site


def test_a_busy_demo_gives_the_pay_slot_back():
    import payrun

    class DB:
        def __init__(self):
            self.n = 0

        def activity(self, _business_id):
            from payrun import promise_text, seal_terms
            from tests.termseal import digest

            sealed = promise_text(seal_terms(
                1200, digest("Northpier Dairy Co-op", "2FA-100", "https://biller.test/bills/2FA-100"),
            ))
            return [{
                "id": 1, "target": "b-2fa", "action": "bill_approve",
                "wallet": "0x" + "ab" * 20, "rev": "1", "promise": sealed,
            }]

        def blocking_interrupt(self, *_args):
            return None

        def release_counted(self, *_args):
            self.n -= 1

        def create_run(self, *_args):
            return None

    spec = _sample_spec("demo-bakery")
    spec["intent"] = "pay"
    from tests.termseal import digest
    spec["terms_digest"] = digest("Northpier Dairy Co-op", "2FA-100", "https://biller.test/bills/2FA-100")
    spec["business_id"] = "biz"
    spec["rev"] = 1
    spec["day"] = "2026-12-17"
    spec["wallet"] = "0x" + "cd" * 20
    spec["demo_pay_cap"] = 3
    spec["max_runs"] = 1
    spec["two_approval_cents"] = -1
    box = DB()

    def take():
        box.n += 1
        return "", {"day": spec["day"], "wallet": spec["wallet"], "kind": "pay", "budget": "public"}

    spec["reserve_pay"] = take
    try:
        payrun.launch(box, spec)
    except payrun.PayError as exc:
        assert exc.status == 429
        assert "already going" in exc.message
    else:
        raise AssertionError("a busy room started a run")
    assert box.n == 0
