"""A saved password leaves the server only through the show route."""

from pathlib import Path

import pytest
from eth_account import Account

import rolegate
from tests.test_api import _accept, _agree_and_pin, _fresh, _share_vault, _show_login, _sign_in

META = "bWV0YS1sb2dpbi1yb3c="
HOLD = "aG9sZC1jaXBoZXItdjE="
LEGACY = "bGVnYWN5LWxvZ2luLTE="
IV = "iviviviviviviviv"
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def client(monkeypatch, tmp_path):
    return _fresh(monkeypatch, tmp_path)


def test_login_rows_are_for_owner_and_approver_only():
    assert rolegate.listed_for("owner", "login", "") is True
    assert rolegate.listed_for("approver", "login", "") is True
    assert rolegate.listed_for("reader", "login", "") is False
    assert rolegate.listed_for("member", "login", "") is False
    assert rolegate.listed_for("approver", "vendor", "") is True


def _add_approver(client, headers):
    approver = Account.create()
    invited = client.post("/api/members/invite", headers=headers, json={
        "wallet": approver.address, "payment_pin": "482913",
    })
    assert invited.status_code == 200, invited.text
    _accept(client, approver, invited.json()["business_id"])
    people = client.get("/api/team", headers=headers).json()["members"]
    member_id = next(person["id"] for person in people if person["wallet"] == approver.address.lower())
    _share_vault(client, headers, member_id)
    _person, approver_headers = _sign_in(client, approver)
    _agree_and_pin(client, approver_headers, "1357")
    return member_id, approver_headers


def test_split_password_is_absent_from_the_list_and_returned_by_show(client):
    import server

    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    made = client.post("/api/records", headers=headers, json={
        "kind": "login",
        "id": "login-gate-1",
        "iv": IV,
        "ciphertext": META,
        "secret_iv": IV,
        "secret_ciphertext": HOLD,
        "payment_pin": "482913",
    })
    assert made.status_code == 200, made.text
    listed = client.get("/api/records?kind=login", headers=headers)
    assert listed.status_code == 200, listed.text
    row = listed.json()["records"][0]
    assert row["id"] == "login-gate-1"
    assert row["ciphertext"] == META
    assert "secret_ciphertext" not in row
    assert HOLD not in listed.text

    member_id, approver_headers = _add_approver(client, headers)
    approver_list = client.get("/api/records?kind=login", headers=approver_headers)
    assert approver_list.status_code == 200, approver_list.text
    assert approver_list.json()["records"][0]["ciphertext"] == META
    assert HOLD not in approver_list.text
    opened = _show_login(client, approver_headers, "login-gate-1", payment_pin="1357")
    assert opened.status_code == 200, opened.text
    assert opened.json()["part"] == "secret"
    assert opened.json()["ciphertext"] == HOLD

    server.app.state.box.db.update_member(member_id, role="reader")
    hidden = client.get("/api/records?kind=login", headers=approver_headers)
    assert hidden.json()["records"] == []
    assert HOLD not in hidden.text
    assert META not in hidden.text
    refused = _show_login(client, approver_headers, "login-gate-1", payment_pin="1357")
    assert refused.status_code == 403
    assert HOLD not in refused.text


def test_legacy_login_ciphertext_is_withheld_until_show(client):
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    made = client.post("/api/records", headers=headers, json={
        "kind": "login",
        "id": "login-legacy-1",
        "iv": IV,
        "ciphertext": LEGACY,
        "payment_pin": "482913",
    })
    assert made.status_code == 200, made.text
    listed = client.get("/api/records", headers=headers)
    rows = [row for row in listed.json()["records"] if row["kind"] == "login"]
    assert len(rows) == 1
    assert rows[0]["ciphertext"] == ""
    assert LEGACY not in listed.text
    wrong = _show_login(client, headers, "login-legacy-1", payment_pin="0000")
    assert wrong.status_code == 403
    assert LEGACY not in wrong.text
    opened = _show_login(client, headers, "login-legacy-1")
    assert opened.status_code == 200, opened.text
    assert opened.json()["part"] == "record"
    assert opened.json()["ciphertext"] == LEGACY


def test_client_saves_the_password_apart_from_the_listed_login():
    src = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    seal = src.split("async function sealLogin(obj) {", 1)[1].split("\nasync function ", 1)[0]
    assert "delete listed.password" in seal
    save = src.split("async function saveNew(kind, obj, pin, activity, fields, sections, extra) {", 1)[1].split("\nasync function ", 1)[0]
    assert 'kind === "login"' in save
    assert "secret_ciphertext" in save
    assert save.index('kind === "login"') < save.index("secret_ciphertext")
