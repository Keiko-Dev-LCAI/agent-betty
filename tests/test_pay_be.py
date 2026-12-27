"""Owner-kept rows stay with the owner. A vault signature from another site cannot open it."""

import json
import subprocess
from pathlib import Path

from eth_account import Account
from eth_account.messages import encode_defunct

import rolegate

_spec_path = Path(__file__).with_name("test_api.py")
import importlib.util
_spec = importlib.util.spec_from_file_location("betty_test_api_be", _spec_path)
_api = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_api)
_fresh = _api._fresh
_sign_in = _api._sign_in
_agree_and_pin = _api._agree_and_pin
_accept = _api._accept
_share_vault = _api._share_vault

_PIN = _agree_and_pin.__defaults__[0]
_ROOT = Path(__file__).resolve().parents[1]
_NOTE = "note-kelp-4419"
_PRIVATE = "ev-moss-4419"
_SHARED = "ev-fern-4419"
_HISTORY = "hist-moss-4419"
_NOTE_BODY = "a2VscC1sb2NrZXItNDQxOQ=="
_PRIVATE_BODY = "bW9zcy1ldmVudC00NDE5"
_SHARED_BODY = "ZmVybi1ldmVudC00NDE5"


def _owner(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _person, headers = _sign_in(client)
    _agree_and_pin(client, headers, _PIN)
    return client, headers


def _post(client, headers, kind, rec_id, cipher, audience=""):
    body = {"kind": kind, "id": rec_id, "iv": "iviviviviviviviv", "ciphertext": cipher}
    if audience:
        body["audience"] = audience
    made = client.post("/api/records", headers=headers, json=body)
    assert made.status_code == 200, made.text
    return made


def test_approver_list_omits_notes_and_private_events(monkeypatch, tmp_path):
    assert rolegate.OWNER_KEPT == frozenset({"note", "helper", "connection", "helper_job", "meeting"})
    assert rolegate.listed_for("approver", "note", "") is False
    for kind in ("helper", "connection", "helper_job", "meeting"):
        assert rolegate.listed_for("approver", kind, "") is False
        assert rolegate.listed_for("owner", kind, "") is True
    assert rolegate.listed_for("approver", "event", "owner") is False
    assert rolegate.listed_for("approver", "event", "") is True
    assert rolegate.listed_for("owner", "note", "owner") is True

    client, headers = _owner(monkeypatch, tmp_path)
    _post(client, headers, "note", _NOTE, _NOTE_BODY)
    _post(client, headers, "event", _PRIVATE, _PRIVATE_BODY, "owner")
    _post(client, headers, "event", _SHARED, _SHARED_BODY, "team")

    owner_rows = client.get("/api/records", headers=headers).json()["records"]
    by_id = {row["id"]: row for row in owner_rows}
    assert by_id[_NOTE]["audience"] == "owner"
    assert by_id[_PRIVATE]["audience"] == "owner"
    assert by_id[_SHARED]["audience"] == ""
    assert _NOTE_BODY not in json.dumps({k: v for k, v in by_id.items() if k == _SHARED})

    approver = Account.create()
    invited = client.post("/api/members/invite", headers=headers, json={
        "wallet": approver.address, "payment_pin": _PIN,
    })
    assert invited.status_code == 200, invited.text
    _accept(client, approver.key, invited.json()["business_id"])
    _share_vault(client, headers, invited.json()["id"])
    _person, approver_headers = _sign_in(client, approver)
    _agree_and_pin(client, approver_headers, "24681357")
    listed = client.get("/api/records", headers=approver_headers)
    assert listed.status_code == 200, listed.text
    ids = {row["id"] for row in listed.json()["records"]}
    assert _SHARED in ids
    assert _NOTE not in ids
    assert _PRIVATE not in ids
    assert _NOTE_BODY not in listed.text
    assert _PRIVATE_BODY not in listed.text
    notes = client.get("/api/records?kind=note", headers=approver_headers)
    assert notes.status_code == 200
    assert notes.json()["records"] == []
    refused = client.post("/api/records", headers=approver_headers, json={
        "kind": "event", "id": "ev-tide-4419", "iv": "iviviviviviviviv",
        "ciphertext": "dGlkZS1ldmVudC00NDE5", "audience": "owner",
    })
    assert refused.status_code == 403


def test_vault_salt_stays_server_chosen(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    first = client.get("/api/me", headers=headers).json()
    assert len(first["vault_salt"]) == 64
    assert int(first["vault_salt"], 16) >= 0
    assert first["vault_domain"] == "testserver"
    assert first["vault_scheme"] == "v2"
    again = client.get("/api/me", headers=headers).json()
    assert again["vault_salt"] == first["vault_salt"]
    assert again["vault_domain"] == first["vault_domain"]

    other, other_headers = _owner(monkeypatch, tmp_path / "other-company")
    second = other.get("/api/me", headers=other_headers).json()
    assert second["vault_salt"] != first["vault_salt"]

    _post(client, headers, "history", _HISTORY, "aGlzdC1tb3NzLTQ0MTk=")
    forged = client.post("/api/keys", headers=headers, json={
        "public_key": "B" * 50,
        "wrapped_private": "wrapped-private-key-material!!",
        "vault_salt": "ab" * 32,
        "vault_domain": "other-harbor.example",
    })
    assert forged.status_code == 422, forged.text
    assert forged.json()["detail"] == "That request was not valid: vault_salt"
    kept = client.get("/api/me", headers=headers).json()
    assert kept["vault_salt"] == first["vault_salt"]
    assert kept["vault_domain"] == "testserver"
    assert kept["vault_scheme"] == "v2"
    assert _HISTORY in {row["id"] for row in client.get("/api/records", headers=headers).json()["records"]}


def test_legacy_vault_moves_without_dropping_records(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    _post(client, headers, "history", _HISTORY, "aGlzdC1tb3NzLTQ0MTk=")
    me = client.get("/api/me", headers=headers).json()
    box = client.app.state.box
    box.db.update_member(
        me["member_id"],
        public_key="C" * 50,
        wrapped_private="legacy-wrap-not-a-real-key!!",
        vault_scheme="",
    )
    legacy = client.get("/api/me", headers=headers).json()
    assert legacy["vault_scheme"] == "v1"
    assert legacy["vault_salt"] == me["vault_salt"]
    moved = client.post("/api/keys", headers=headers, json={
        "public_key": "D" * 50,
        "wrapped_private": "moved-wrap-for-this-site!!",
    })
    assert moved.status_code == 200, moved.text
    now = client.get("/api/me", headers=headers).json()
    assert now["vault_scheme"] == "v2"
    assert now["vault_salt"] == me["vault_salt"]
    ids = {row["id"] for row in client.get("/api/records", headers=headers).json()["records"]}
    assert _HISTORY in ids


def test_other_site_signature_cannot_open_the_vault():
    account = Account.create()
    salt = "c4e1" + ("9a" * 30)
    domain = "harbor-bell.example"
    other = "other-harbor.example"
    wallet = account.address
    script = _ROOT / "tests" / "vault-be-check.mjs"
    listed = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        ["node", str(script), "messages", domain, other, wallet, salt],  # noqa: S607  the program name is a fixed tool, not a request value
        check=True, capture_output=True, text=True,
    )
    legacy, home, away = listed.stdout.split("\n---\n")
    assert legacy.startswith("AgentBetty vault key v1 |")
    assert domain in home and salt in home
    assert other in away and domain not in away.split("\n", 1)[0]

    def sign(text):
        signed = Account.sign_message(encode_defunct(text=text), account.key)
        return signed.signature.hex()

    proved = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        ["node", str(script)],  # noqa: S607  the program name is a fixed tool, not a request value
        check=True, capture_output=True, text=True,
        input=json.dumps({
            "legacy": sign(legacy),
            "home": sign(home),
            "other": sign(away),
            "domain": domain,
            "otherDomain": other,
            "wallet": wallet,
            "salt": salt,
            "record": "kelp locker 4419",
            "note": "moss note 4419",
            "event": "fern appointment 4419",
        }),
    )
    assert proved.stdout.strip() == "PASS vault"
