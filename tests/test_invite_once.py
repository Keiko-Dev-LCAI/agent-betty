"""An invite reply is used once. Choosing a company does not sign again."""

from pathlib import Path

from eth_account import Account
from eth_account.messages import encode_defunct

from tests.test_api import _accept, _agree_and_pin, _fresh, _invite_approver, _sign_in, _verify

ROOT = Path(__file__).resolve().parents[1]
GUEST = "0x" + "46" * 32
OWNER = "0x" + "71" * 32


def _company(client, headers):
    me = client.get("/api/me", headers=headers)
    assert me.status_code == 200, me.text
    return me.json()


def _reply_body(client, key, business_id, verb="join"):
    account = key if hasattr(key, "address") else Account.from_key(key)
    nonce = client.post("/api/members/invites/nonce", json={
        "wallet": account.address, "business_id": business_id, "verb": verb,
    })
    assert nonce.status_code == 200, nonce.text
    message = nonce.json()["message"]
    signed = Account.sign_message(encode_defunct(text=message), account.key)
    return {
        "wallet": account.address,
        "message": message,
        "signature": signed.signature.hex(),
    }


def _post_reply(client, body, verb="join"):
    path = "/api/members/invites/accept" if verb == "join" else "/api/members/invites/decline"
    return client.post(path, json=body)


def _function_body(source, signature):
    start = source.find(signature)
    assert start != -1, signature
    brace = source.find("{", start)
    depth = 0
    for index in range(brace, len(source)):
        char = source[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return source[brace:index + 1]
    raise AssertionError(signature)


def test_a_used_accept_cannot_open_a_later_invite(monkeypatch, tmp_path):
    demo = _fresh(monkeypatch, tmp_path, mode="demo")
    _owner, headers = _sign_in(demo, OWNER)
    company = _company(demo, headers)["business_id"]
    _agree_and_pin(demo, headers)
    guest = Account.from_key(GUEST)
    invited = _invite_approver(demo, headers, guest.address)
    body = _reply_body(demo, guest, company)
    opened = _post_reply(demo, body)
    assert opened.status_code == 200, opened.text
    replay = _post_reply(demo, body)
    assert replay.status_code == 400
    assert replay.json()["detail"] == "That invite reply was already used."
    demo.app.state.box.db.update_member(invited["id"], status="removed")
    again = demo.post("/api/members/invite", headers=headers, json={
        "wallet": guest.address, "role": "owner", "payment_pin": "482913",
    })
    assert again.status_code == 200, again.text
    stolen = _post_reply(demo, body)
    assert stolen.status_code == 400
    assert stolen.json()["detail"] == "That invite reply was already used."
    waiting = demo.app.state.box.db.waiting_invite(guest.address.lower(), company)
    assert waiting["status"] == "waiting"
    assert waiting["role"] == "owner"
    assert waiting["id"] != invited["id"]


def test_a_held_accept_does_not_join_the_new_invite(monkeypatch, tmp_path):
    demo = _fresh(monkeypatch, tmp_path, mode="demo")
    _owner, headers = _sign_in(demo, OWNER)
    company = _company(demo, headers)["business_id"]
    _agree_and_pin(demo, headers)
    guest = Account.from_key(GUEST)
    invited = _invite_approver(demo, headers, guest.address)
    held = _reply_body(demo, guest, company)
    demo.app.state.box.db.update_member(invited["id"], status="removed")
    again = demo.post("/api/members/invite", headers=headers, json={
        "wallet": guest.address, "role": "owner", "payment_pin": "482913",
    })
    assert again.status_code == 200, again.text
    stolen = _post_reply(demo, held)
    assert stolen.status_code == 404
    assert stolen.json()["detail"] == "That invite is not open."
    waiting = demo.app.state.box.db.waiting_invite(guest.address.lower(), company)
    assert waiting["id"] == again.json()["id"]
    assert waiting["status"] == "waiting"
    assert waiting["role"] == "owner"


def test_company_pick_opens_one_session_without_a_signature(monkeypatch, tmp_path):
    demo = _fresh(monkeypatch, tmp_path, mode="demo")
    _owner, headers = _sign_in(demo, OWNER)
    company = _company(demo, headers)["business_id"]
    _agree_and_pin(demo, headers)
    guest = Account.from_key(GUEST)
    _own, own_headers = _sign_in(demo, guest)
    own_company = _company(demo, own_headers)["business_id"]
    _invite_approver(demo, headers, guest.address)
    _accept(demo, guest, company)
    _account, choice = _verify(demo, guest)
    assert choice.status_code == 200, choice.text
    picked = choice.json()
    assert picked["choose"] is True
    assert "token" not in picked
    assert "signature" not in picked
    body = {
        "wallet": guest.address,
        "pick": picked["pick"],
        "business_id": company,
        "device_id": "desk-pick-7731",
        "stay": False,
    }
    assert "signature" not in body
    opened = demo.post("/api/auth/verify", json=body)
    assert opened.status_code == 200, opened.text
    session = opened.json()
    assert session["business_id"] == company
    assert session["role"] == "approver"
    assert session["token"]
    me = demo.get("/api/me", headers={"Authorization": "Bearer " + session["token"]})
    assert me.status_code == 200, me.text
    assert me.json()["business_id"] == company
    again = demo.post("/api/auth/verify", json=body)
    assert again.status_code == 400
    assert again.json()["detail"] == "That company choice was already used."
    _account, fresh = _verify(demo, guest)
    assert fresh.status_code == 200, fresh.text
    other = {
        "wallet": guest.address,
        "pick": fresh.json()["pick"],
        "business_id": "ab" * 16,
        "device_id": "desk-pick-8801",
    }
    refused = demo.post("/api/auth/verify", json=other)
    assert refused.status_code == 403
    assert refused.json()["detail"] == "That company is not one you have accepted."
    stayed = demo.get("/api/me", headers=own_headers)
    assert stayed.status_code == 200, stayed.text
    assert stayed.json()["business_id"] == own_company


def test_the_open_company_lists_the_other_invite_until_accept(monkeypatch, tmp_path):
    demo = _fresh(monkeypatch, tmp_path, mode="demo")
    _owner, headers = _sign_in(demo, OWNER)
    company = _company(demo, headers)["business_id"]
    _agree_and_pin(demo, headers)
    guest = Account.from_key(GUEST)
    _guest, guest_headers = _sign_in(demo, guest)
    home = _company(demo, guest_headers)
    assert home["business_id"] != company
    _invite_approver(demo, headers, guest.address)
    missing = demo.get("/api/members/invites")
    assert missing.status_code == 401
    listed = demo.get("/api/members/invites", headers=guest_headers)
    assert listed.status_code == 200, listed.text
    invites = listed.json()["invites"]
    assert [row["business_id"] for row in invites] == [company]
    assert invites[0]["role"] == "approver"
    _accept(demo, guest, company)
    empty = demo.get("/api/members/invites", headers=guest_headers)
    assert empty.status_code == 200, empty.text
    assert empty.json()["invites"] == []
    still = _company(demo, guest_headers)
    assert still["business_id"] == home["business_id"]
    assert still["role"] == "owner"


def test_the_screen_accepts_once_and_the_chooser_does_not_sign():
    app = (ROOT / "static/js/app.js").read_text()
    view = (ROOT / "static/js/view.js").read_text()
    assert '"pick-company": guard(chooseCompany)' in app
    assert '"pick-company": guard(signIn)' not in app
    choose = _function_body(app, "async function chooseCompany(")
    assert "personalSign" not in choose
    assert "/api/auth/verify" in choose
    assert "pick" in choose
    sign = _function_body(app, "async function signIn(")
    assert sign.count("personalSign") == 1
    assert "companyPick" in sign
    assert "pendingWallet" in sign
    assert "business_id" not in sign
    reply = _function_body(app, "async function replyInvite(")
    assert reply.count("personalSign") == 1
    assert "/api/members/invites/nonce" in reply
    assert "/api/members/invites/accept" in reply
    assert "/api/members/invites/decline" in reply
    desk = _function_body(app, "async function loadDesk(")
    assert "/api/desk" in desk
    applied = _function_body(app, "async function applyDesk(")
    assert "S.invites = invites.invites" in applied
    offers = _function_body(view, "function inviteOffers(")
    assert 'data-action="accept-invite"' in offers
    assert 'data-action="decline-invite"' in offers
    assert "personalSign" not in offers
    team = _function_body(view, "function team(s)")
    assert "inviteOffers" in team
