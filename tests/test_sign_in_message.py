"""EIP-4361 sign-in. A replay, a foreign domain, an old message, and a changed word are refused."""

from pathlib import Path

from datetime import timedelta

import time_machine
from eth_account import Account
from eth_account.messages import encode_defunct

from signmsg import LOGIN, host_refused
from tests.test_api import _agree_and_pin, _fresh, _invite_approver, _sign_in

ROOT = Path(__file__).resolve().parents[1]
FOREIGN = "birch-desk.example"


def _signed(account, message):
    signed = Account.sign_message(encode_defunct(text=message), account.key)
    return signed.signature.hex()


def _nonce(client, account):
    opened = client.post("/api/auth/nonce", json={"wallet": account.address})
    assert opened.status_code == 200, opened.text
    body = opened.json()
    assert "wants you to sign in with your Ethereum account:" in body["message"]
    assert "Version: 1\n" in body["message"]
    assert "Chain ID: 9200\n" in body["message"]
    assert LOGIN in body["message"]
    return body["message"]


def test_a_fresh_sign_in_works_and_the_same_message_does_not(monkeypatch, tmp_path):
    account = Account.create()
    client = _fresh(monkeypatch, tmp_path, mode="demo", owner=account.address)
    message = _nonce(client, account)
    body = {
        "wallet": account.address,
        "message": message,
        "signature": _signed(account, message),
        "device_id": "birch-desk-41",
    }
    opened = client.post("/api/auth/verify", json=body)
    assert opened.status_code == 200, opened.text
    assert opened.json()["token"]
    again = client.post("/api/auth/verify", json=body)
    assert again.status_code == 400
    assert again.json()["detail"] == "That sign-in was already used."


def test_a_foreign_domain_an_old_message_and_one_changed_letter_are_refused(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, owner="")
    account = Account.create()
    message = _nonce(client, account)
    foreign = message.replace("testserver wants you", f"{FOREIGN} wants you", 1)
    foreign = foreign.replace("URI: http://testserver/", f"URI: http://{FOREIGN}/", 1)
    refused = client.post("/api/auth/verify", json={
        "wallet": account.address,
        "message": foreign,
        "signature": _signed(account, foreign),
    })
    assert refused.status_code == 400
    assert refused.json()["detail"] == host_refused("", "", "self-hosted")
    assert refused.json()["detail"] != "Sign-in message is not valid."
    changed = message.replace(LOGIN, "Sign in to Agent Cetty.", 1)
    altered = client.post("/api/auth/verify", json={
        "wallet": account.address,
        "message": changed,
        "signature": _signed(account, changed),
    })
    assert altered.status_code == 400
    assert altered.json()["detail"] == "Sign-in message is not valid."
    with time_machine.travel(timedelta(seconds=630), tick=False):
        stale = client.post("/api/auth/verify", json={
            "wallet": account.address,
            "message": message,
            "signature": _signed(account, message),
        })
    assert stale.status_code == 400
    assert stale.json()["detail"] == "That sign-in expired. Request a new one."


def test_an_accepted_invite_is_refused_when_sent_again(monkeypatch, tmp_path):
    owner = Account.create()
    client = _fresh(monkeypatch, tmp_path, mode="demo", owner=owner.address)
    _signed_in, headers = _sign_in(client, owner)
    company = client.get("/api/me", headers=headers).json()["business_id"]
    _agree_and_pin(client, headers)
    guest = Account.create()
    invited = _invite_approver(client, headers, guest.address)
    nonce = client.post("/api/members/invites/nonce", json={
        "wallet": guest.address, "business_id": company, "verb": "join",
    })
    assert nonce.status_code == 200, nonce.text
    message = nonce.json()["message"]
    assert f"/companies/{company}/invites/{invited['id']}" in message
    assert "Join this Agent Betty company." in message
    body = {
        "wallet": guest.address,
        "message": message,
        "signature": _signed(guest, message),
    }
    opened = client.post("/api/members/invites/accept", json=body)
    assert opened.status_code == 200, opened.text
    client.app.state.box.db.update_member(invited["id"], status="removed")
    replay = client.post("/api/members/invites/accept", json=body)
    assert replay.status_code == 400
    assert replay.json()["detail"] == "That invite reply was already used."
    assert client.app.state.box.db.waiting_invite(guest.address.lower(), company) is None


def test_the_page_shows_the_message_it_asks_the_wallet_to_sign():
    app = (ROOT / "static/js/app.js").read_text()
    view = (ROOT / "static/js/view.js").read_text()
    sign = app.split("async function signIn(", 1)[1].split("async function answerInvite(", 1)[0]
    reply = app.split("async function replyInvite(", 1)[1].split("function termsTick(", 1)[0]
    assert sign.count("personalSign(nonce.message") == 1
    assert "S.signMessage = nonce.message" in sign
    assert reply.count("personalSign(nonce.message") == 1
    assert "S.signMessage = nonce.message" in reply
    assert "data-sign-message" in view
    assert "function signNote(" in view
