"""An invite is an offer. Sign-in uses companies the wallet has accepted."""

from eth_account import Account

from tests.test_api import (
    _accept,
    _agree_and_pin,
    _fresh,
    _invite_approver,
    _invite_reply,
    _share_vault,
    _sign_in,
    _verify,
)


def _company(client, headers):
    me = client.get("/api/me", headers=headers)
    assert me.status_code == 200, me.text
    return me.json()


def test_invite_does_not_move_an_existing_company(monkeypatch, tmp_path):
    demo = _fresh(monkeypatch, tmp_path, mode="demo")
    owner_a, headers_a = _sign_in(demo, "0x" + "11" * 32)
    company_a = _company(demo, headers_a)["business_id"]
    _owner_b, headers_b = _sign_in(demo, "0x" + "22" * 32)
    company_b = _company(demo, headers_b)["business_id"]
    assert company_a != company_b
    _agree_and_pin(demo, headers_b)
    invited = _invite_approver(demo, headers_b, owner_a.address)
    assert invited["business_id"] == company_b
    _stayed, headers_back = _sign_in(demo, "0x" + "11" * 32)
    me = _company(demo, headers_back)
    assert me["business_id"] == company_a
    assert me["role"] == "owner"
    signers = [
        row["wallet"] for row in demo.app.state.box.db.activity(company_b)
        if row["action"] == "sign_in"
    ]
    assert owner_a.address.lower() not in signers
    _refused_account, refused = _verify(demo, "0x" + "11" * 32, company_b)
    assert refused.status_code == 403
    assert refused.json()["detail"] == "That company is not one you have accepted."
    waiting = demo.app.state.box.db.waiting_invite(owner_a.address.lower(), company_b)
    assert waiting["status"] == "waiting"
    _accept(demo, owner_a, company_b)
    _choice_account, choice = _verify(demo, "0x" + "11" * 32)
    assert choice.status_code == 200, choice.text
    body = choice.json()
    assert body["choose"] is True
    assert "token" not in body
    assert {row["business_id"] for row in body["companies"]} == {company_a, company_b}
    _own, headers_own = _sign_in(demo, "0x" + "11" * 32, company_a)
    own = _company(demo, headers_own)
    assert own["business_id"] == company_a
    assert own["role"] == "owner"
    _there, headers_there = _sign_in(demo, "0x" + "11" * 32, company_b)
    there = _company(demo, headers_there)
    assert there["business_id"] == company_b
    assert there["role"] == "approver"


def test_invite_of_the_owner_wallet_stays_put(monkeypatch, tmp_path):
    owner = Account.from_key("0x" + "11" * 32)
    demo = _fresh(monkeypatch, tmp_path, mode="demo", owner=owner.address)
    _first, headers = _sign_in(demo, owner)
    company = _company(demo, headers)["business_id"]
    _agree_and_pin(demo, headers)
    _other, other_headers = _sign_in(demo, "0x" + "22" * 32)
    _agree_and_pin(demo, other_headers)
    _invite_approver(demo, other_headers, owner.address)
    _again, headers_again = _sign_in(demo, owner)
    me = _company(demo, headers_again)
    assert me["business_id"] == company
    assert me["role"] == "owner"
    preview = demo.post("/api/demo/preview", headers=headers_again, json={"role": "approver"})
    assert preview.status_code == 200, preview.text
    restore = demo.post("/api/demo/preview", headers=headers_again, json={"role": "owner"})
    assert restore.status_code == 200, restore.text
    assert _company(demo, headers_again)["business_id"] == company


def test_wallet_with_no_company_joins_only_after_accept(monkeypatch, tmp_path):
    hosted = _fresh(monkeypatch, tmp_path / "hosted")
    _owner, headers = _sign_in(hosted)
    company = _company(hosted, headers)["business_id"]
    _agree_and_pin(hosted, headers)
    guest = Account.from_key("0x" + "33" * 32)
    invited = _invite_approver(hosted, headers, guest.address)
    _offered, offer = _verify(hosted, guest)
    assert offer.status_code == 200, offer.text
    offer_body = offer.json()
    assert "token" not in offer_body
    assert offer_body["invites"][0]["business_id"] == company
    assert offer_body["invites"][0]["role"] == "approver"
    assert offer_body["invites"][0]["member_id"] == invited["id"]
    shared = _share_vault(hosted, headers, invited["id"])
    assert shared["shared"] == 1
    assert hosted.app.state.box.db.member_by_id(invited["id"])["status"] == "waiting"
    _still, still = _verify(hosted, guest)
    assert still.status_code == 200, still.text
    assert "token" not in still.json()
    _accept(hosted, guest, company)
    _guest, verified = _verify(hosted, guest)
    assert verified.status_code == 200, verified.text
    body = verified.json()
    assert body["created_business"] is False
    assert body["business_id"] == company
    assert body["role"] == "approver"

    demo = _fresh(monkeypatch, tmp_path / "demo", mode="demo")
    _demo_owner, demo_headers = _sign_in(demo, "0x" + "11" * 32)
    demo_company = _company(demo, demo_headers)["business_id"]
    _agree_and_pin(demo, demo_headers)
    new_wallet = Account.from_key("0x" + "44" * 32)
    _invite_approver(demo, demo_headers, new_wallet.address)
    _new, opened = _verify(demo, new_wallet)
    assert opened.status_code == 200, opened.text
    opened_body = opened.json()
    assert "token" not in opened_body
    assert opened_body["invites"][0]["business_id"] == demo_company
    assert opened_body["invites"][0]["role"] == "approver"
    assert demo.app.state.box.db.accepted_members(new_wallet.address.lower()) == []
    assert demo.app.state.box.db.waiting_invite(new_wallet.address.lower(), demo_company)["status"] == "waiting"
    _accept(demo, new_wallet, demo_company)
    _pick, choice = _verify(demo, new_wallet)
    assert choice.status_code == 200, choice.text
    picked = choice.json()
    assert picked.get("choose") is not True
    assert picked["token"]
    assert picked["created_business"] is False
    assert picked["business_id"] == demo_company
    assert picked["role"] == "approver"


def test_declined_invite_does_not_join(monkeypatch, tmp_path):
    hosted = _fresh(monkeypatch, tmp_path / "hosted")
    _owner, headers = _sign_in(hosted)
    company = _company(hosted, headers)["business_id"]
    _agree_and_pin(hosted, headers)
    guest = Account.from_key("0x" + "55" * 32)
    _invite_approver(hosted, headers, guest.address)
    declined = _invite_reply(hosted, guest, company, "decline")
    assert declined.status_code == 200, declined.text
    closed = _invite_reply(hosted, guest, company, "join")
    assert closed.status_code == 404
    assert closed.json()["detail"] == "That invite is not open."
    _guest, refused = _verify(hosted, guest)
    assert refused.status_code == 403
    assert refused.json()["detail"] == "This wallet is not on the team."
    statuses = [
        row["status"] for row in hosted.app.state.box.db.members(company)
        if row["wallet"] == guest.address.lower()
    ]
    assert statuses == ["declined"]

    demo = _fresh(monkeypatch, tmp_path / "demo", mode="demo")
    _demo_owner, demo_headers = _sign_in(demo, "0x" + "11" * 32)
    demo_company = _company(demo, demo_headers)["business_id"]
    _agree_and_pin(demo, demo_headers)
    other = Account.from_key("0x" + "66" * 32)
    _invite_approver(demo, demo_headers, other.address)
    assert _invite_reply(demo, other, demo_company, "decline").status_code == 200
    _other, opened = _verify(demo, other)
    assert opened.status_code == 200, opened.text
    opened_body = opened.json()
    assert opened_body["created_business"] is True
    assert opened_body["business_id"] != demo_company
    assert opened_body["role"] == "owner"
    left = [
        row["status"] for row in demo.app.state.box.db.members(demo_company)
        if row["wallet"] == other.address.lower()
    ]
    assert left == ["declined"]
