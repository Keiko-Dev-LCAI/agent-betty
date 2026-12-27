"""The person who takes over can really open the company, with real keys and a real wallet signature."""

import json
import shutil
import subprocess
from pathlib import Path

from eth_account import Account
from eth_account.messages import encode_defunct

import succession
from backup import build_zip
from tests.test_api import (
    _accept, _agree_and_pin, _fresh, _invite_approver, _share_vault, _sign_in, terms_payload,
)
from tests.test_s1 import PIN, _rekey
from tests.test_s4 import DAY, NOW, _add, _answer, _finish, _open, _ready, _take

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node") or "/usr/bin/node"


def _js(**ask):
    done = subprocess.run(
        [NODE, "tests/takeover-keys.mjs"], cwd=ROOT, input=json.dumps(ask),
        capture_output=True, text=True, timeout=60,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _vault_sign(account, domain, salt):
    text = _js(step="message", domain=domain, wallet=account.address.lower(), salt=salt)["message"]
    signed = Account.sign_message(encode_defunct(text=text), account.key)
    return "0x" + signed.signature.hex().removeprefix("0x")


def _line(client, account, headers=None):
    if headers:
        lines = client.get("/api/members/invites", headers=headers).json()["lines"]
    else:
        lines = _answer(client, account, "next-see").json()["lines"]
    assert len(lines) == 1
    return lines[0]


def _accept_for_real(client, owner, account, line):
    keys = _js(step="accept", signature=_vault_sign(account, line["domain"], line["salt"]))
    accepted = _answer(client, account, "next-accept", line["business_id"], line["id"], **keys)
    assert accepted.status_code == 200, accepted.text
    sealed = _js(step="seal", public_key=keys["public_key"])
    stored = client.post("/api/next/copies", headers=owner, json={
        "payment_pin": PIN, "copies": [{"id": line["id"], **sealed["copy"]}],
    })
    assert stored.status_code == 200, stored.text
    return sealed


def _opens(client, account, business_id, sealed):
    _user, headers = _sign_in(client, account, business_id)
    me = client.get("/api/me", headers=headers).json()
    assert me["role"] == "owner"
    assert me["vault_scheme"] == "v2"
    opened = _js(
        step="open", me=me, bill=sealed["bill"], note=sealed["note"],
        signature=_vault_sign(account, me["vault_domain"], me["vault_salt"]),
    )
    assert opened == {"bill": {"vendor": "Harbor Ice"}, "note": {"text": "safe code"}}
    return headers


def test_a_brand_new_person_opens_the_company(monkeypatch, tmp_path):
    client, headers, me = _ready(monkeypatch, tmp_path)
    alex = Account.create()
    row_id = _add(client, headers, alex.address, "Alex")
    sealed = _accept_for_real(client, headers, alex, _line(client, alex))
    _open(client, me["business_id"])
    taken = _take(client, alex, me["business_id"], row_id)
    assert taken.status_code == 200, taken.text
    _opens(client, alex, me["business_id"], sealed)


def test_a_person_who_was_removed_and_later_named_opens_the_company(monkeypatch, tmp_path):
    client, headers, me = _ready(monkeypatch, tmp_path)
    alex = Account.create()
    invited = _invite_approver(client, headers, alex.address)
    _accept(client, alex, me["business_id"])
    _share_vault(client, headers, invited["id"])
    _user, old = _sign_in(client, alex, me["business_id"])
    _agree_and_pin(client, old)
    saved = client.post("/api/keys", headers=old, json={"public_key": "Q" * 48, "wrapped_private": "R" * 24})
    assert saved.status_code == 200, saved.text
    gone = _rekey(client, headers, [], remove_id=invited["id"])
    assert gone.status_code == 200, gone.text
    row_id = _add(client, headers, alex.address, "Alex")
    sealed = _accept_for_real(client, headers, alex, _line(client, alex))
    _open(client, me["business_id"])
    taken = _take(client, alex, me["business_id"], row_id)
    assert taken.status_code == 200, taken.text
    _opens(client, alex, me["business_id"], sealed)


def test_joining_the_team_after_accepting_keeps_the_same_key(monkeypatch, tmp_path):
    client, headers, me = _ready(monkeypatch, tmp_path)
    alex = Account.create()
    row_id = _add(client, headers, alex.address, "Alex")
    line = _line(client, alex)
    sealed = _accept_for_real(client, headers, alex, line)
    invited = _invite_approver(client, headers, alex.address)
    _accept(client, alex, me["business_id"])
    _share_vault(client, headers, invited["id"])
    _user, team = _sign_in(client, alex, me["business_id"])
    seat = client.get("/api/me", headers=team).json()
    row = client.app.state.box.db.next_by_id(row_id)
    assert seat["public_key"] == row["public_key"]
    assert (seat["vault_salt"], seat["vault_domain"]) == (line["salt"], line["domain"])
    _open(client, me["business_id"])
    taken = _take(client, alex, me["business_id"], row_id)
    assert taken.status_code == 200, taken.text
    _opens(client, alex, me["business_id"], sealed)


def test_a_person_with_their_own_company_can_accept_and_take_over(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="demo")
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    me = client.get("/api/me", headers=headers).json()
    client.app.state.box.db.update_business(me["business_id"], display_name="Harbor Desk")
    alex, own = _sign_in(client, Account.create())
    desk = {"device_id": "alex-desk", "verifier": "alex-login-proof-1", "reset": True}
    assert client.post("/api/devices/secret", headers=own, json=desk).status_code == 200
    own_business = client.get("/api/me", headers=own).json()["business_id"]
    assert own_business != me["business_id"]
    row_id = _add(client, headers, alex.address, "Alex")
    line = _line(client, alex, own)
    assert (line["id"], line["status"], line["name"]) == (row_id, "asked", "Harbor Desk")
    sealed = _accept_for_real(client, headers, alex, line)
    _open(client, me["business_id"])
    assert _line(client, alex, own)["can_take"] is True
    taken = _take(client, alex, me["business_id"], row_id)
    assert taken.status_code == 200, taken.text
    _opens(client, alex, me["business_id"], sealed)
    still = client.post("/api/devices/secret", headers=own, json={"device_id": "alex-desk", "proof": "alex-login-proof-1"})
    assert still.status_code == 200, still.text


def test_a_held_owner_cannot_bring_in_an_owner_to_get_around_the_hold(monkeypatch, tmp_path):
    client, headers, me = _ready(monkeypatch, tmp_path)
    alex = Account.create()
    business_id, row_id = _finish(client, headers, alex, "Alex")
    seat = _invite_approver(client, headers, Account.create().address)
    _open(client, business_id)
    taken = _take(client, alex, business_id, row_id)
    assert taken.status_code == 200, taken.text
    _user, held = _sign_in(client, alex, business_id)
    assert client.post("/api/terms", headers=held, json=terms_payload()).status_code == 200
    sentence = client.get("/api/me", headers=held).json()["hold_sentence"]
    tries = [
        ("/api/members/invite", {"payment_pin": PIN, "wallet": Account.create().address, "role": "owner"}),
        (f"/api/members/{seat['id']}/role", {"payment_pin": PIN, "role": "owner"}),
    ]
    for path, body in tries:
        refused = client.post(path, headers=held, json=body)
        assert (refused.status_code, refused.json()["detail"]) == (403, sentence)
    helper = client.post("/api/members/invite", headers=held, json={
        "payment_pin": PIN, "wallet": Account.create().address, "role": "approver",
    })
    assert helper.status_code == 200, helper.text


def _days(state, start, days, named=True):
    events = []
    for day in range(1, days + 1):
        state = succession.advance(state, start + day * DAY, DAY, named)
        events += state["events"]
    return state, events


def test_the_company_can_be_taken_over_a_second_time():
    state = {
        "phase": "open", "seen_at": NOW, "last_tick": NOW, "run_seconds": succession.WARN_DAYS * DAY,
        "open_seconds": 0, "hold_seconds": 0, "told": [1, 7, 12, 13], "taken": True, "taken_wallet": "0xalex",
    }
    state, events = _days(state, NOW, succession.WARN_DAYS - 1)
    assert (state["phase"], state["taken"], events) == ("open", True, [])
    state, events = _days(state, state["last_tick"], 1)
    assert (state["phase"], state["taken"], state["taken_wallet"], events) == ("normal", True, "0xalex", [])
    assert not succession.hold_on(state["hold_seconds"])
    state, events = _days(state, state["last_tick"], succession.QUIET_DAYS - succession.WARN_DAYS)
    assert (state["phase"], events) == ("warning", ["warn"])
    back, cancelled = succession.see(state, state["last_tick"])
    assert (cancelled, back["phase"], back["taken"], back["taken_wallet"]) == (True, "normal", True, "0xalex")
    assert not succession.hold_on(back["hold_seconds"])
    state, events = _days(state, state["last_tick"], succession.WARN_DAYS)
    assert (state["phase"], state["taken"], state["taken_wallet"], events) == ("open", False, "", ["open"])
    assert state["hold_seconds"] == 0


def test_a_restored_backup_asks_the_owner_to_seal_the_line_again(monkeypatch, tmp_path):
    client, headers, me = _ready(monkeypatch, tmp_path)
    _business, row_id = _finish(client, headers, Account.create(), "Alex")
    raw = build_zip({
        "records": [], "activity": [], "rules": {},
        "members": [{
            "wallet": me["wallet"], "role": "owner", "status": "active", "public_key": "A" * 48,
            "wrapped_private": "W" * 24, "wrapped_bdk": "B" * 20, "wrapped_odk": "O" * 20,
        }],
    }, "test")
    restored = client.post(
        "/api/backup/restore", headers=headers, data={"payment_pin": PIN},
        files={"file": ("company.betty-backup", raw, "application/zip")},
    )
    assert restored.status_code == 200, restored.text
    row = client.app.state.box.db.next_by_id(row_id)
    assert (row["status"], row["wrapped_bdk"], row["wrapped_odk"]) == ("accepted", "", "")
    assert row["public_key"] and row["wrapped_private"]


def test_the_offer_at_sign_in_closes_its_own_pin_window():
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    offer = app[app.index("async function offerNextSeal"):]
    offer = offer[:offer.index("\n}\n")]
    assert "guard(finishNext)()" in offer
    assert "S.pinAsk" in offer
