"""Hand over this company keeps its place, then the old line is emptied."""

import uuid
from pathlib import Path

from eth_account import Account

import handover
from tests.test_api import _accept, _agree_and_pin, _fresh, _invite_approver, _share_vault, _sign_in
from tests.test_s1 import PIN, _keys, _pack, _wrap

ROOT = Path(__file__).resolve().parents[1]
SECRET = "vault-secret-991"
HOST = "pay.harbor.example"


def _desk(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    account, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    _keys(client, headers, "A" * 48)
    me = client.get("/api/me", headers=headers)
    assert me.status_code == 200, me.text
    return client, headers, me.json(), account


def _buyer(client, headers, business_id):
    account = Account.create()
    started = client.post("/api/handover", headers=headers, json={
        "payment_pin": PIN, "wallet": account.address,
    })
    assert started.status_code == 200, started.text
    assert started.json()["step"] == "join"
    buyer_id = started.json()["buyer_id"]
    _accept(client, account, business_id)
    _user, buyer_headers = _sign_in(client, account, business_id)
    _agree_and_pin(client, buyer_headers)
    key = (account.address + "OWNERKEY")[:60]
    _keys(client, buyer_headers, key)
    _share_vault(client, headers, buyer_id)
    return account, buyer_headers, buyer_id, key


def _detail(response) -> str:
    body = response.json().get("detail")
    if isinstance(body, dict):
        return str(body.get("message") or "")
    return str(body or "")


def test_the_list_names_the_host_and_not_a_password():
    items = handover.outside_items([{"login_id": "login-harbor", "host": HOST, "password": SECRET}])
    text = " ".join(item["sentence"] for item in items)
    assert HOST in text
    assert SECRET not in text
    assert "Set a new password" in text
    assert handover.place(True, True, [], [item["id"] for item in items], False, False) == "outside"
    assert handover.proof_sentence("bill", "login", "note", "owner", "BUYER", "BUYER", "SELLER") == ""
    assert handover.proof_sentence("bill", "login", "note", "owner", "SELLER", "BUYER", "SELLER") == handover.SELLER_SEAL


def test_the_page_keeps_its_place_until_the_old_line_is_cleared(monkeypatch, tmp_path):
    client, headers, me, _account = _desk(monkeypatch, tmp_path)
    business_id = me["business_id"]
    people = client.get("/api/team", headers=headers).json()["members"]
    seller_id = next(person["id"] for person in people if person["wallet"] == me["wallet"])
    _buyer_account, buyer_headers, buyer_id, buyer_key = _buyer(client, headers, business_id)
    database = client.app.state.box.db
    with database.lock:
        database.conn.execute(
            "INSERT INTO login_policy(business_id, login_id, host) VALUES(?,?,?)",
            (business_id, "login-harbor", HOST),
        )
        database.conn.commit()
    listed = client.get("/api/handover", headers=buyer_headers)
    assert listed.status_code == 200, listed.text
    body = listed.json()
    assert body["step"] == "outside"
    assert SECRET not in listed.text
    assert HOST in listed.text
    assert all(set(item) == {"id", "sentence"} for item in body["items"])
    for item in body["items"]:
        ticked = client.post("/api/handover/tick", headers=buyer_headers, json={"item": item["id"]})
        assert ticked.status_code == 200, ticked.text
    kept = client.get("/api/handover", headers=buyer_headers).json()
    assert kept["step"] == "proof"
    assert set(kept["ticks"]) == {item["id"] for item in body["items"]}
    early = client.post("/api/rekey", headers=buyer_headers, json={
        "payment_pin": PIN,
        "records": [],
        "messages": [],
        "activity": [],
        "wraps": [_wrap(buyer_id, buyer_key, odk="O" * 20)],
        "remove_member_id": seller_id,
    })
    assert early.status_code == 403, early.text
    assert _detail(early) == handover.NOT_READY
    assert any(person["id"] == seller_id and person["status"] != "Removed" for person in client.get("/api/team", headers=headers).json()["members"])
    stamp = "2026-01-02T00:00:00Z"
    with database.lock:
        for rec_id, kind, audience in (("rec-bill", "bill", ""), ("rec-login", "login", ""), ("rec-note", "note", "owner")):
            secret_iv = "secivseciv" if kind == "login" else ""
            secret_ct = "c2VjcmV0Y2k" if kind == "login" else ""
            database.conn.execute(
                """INSERT INTO records(
                     business_id, id, kind, iv, ciphertext, created_at, updated_at, audience,
                     secret_iv, secret_ciphertext
                   ) VALUES(?,?,?,?,?,?,?,?,?,?)""",
                (business_id, rec_id, kind, "iviviviviviviviv", "Y2lwaGVy", stamp, stamp, audience, secret_iv, secret_ct),
            )
        database.conn.commit()
    seller_seal = client.post("/api/handover/proof", headers=buyer_headers, json={
        "record_id": "rec-bill", "login_id": "rec-login", "note_id": "rec-note", "sealer": "A" * 48,
    })
    assert seller_seal.status_code == 403, seller_seal.text
    assert _detail(seller_seal) == handover.SELLER_SEAL
    opened = client.post("/api/handover/proof", headers=buyer_headers, json={
        "record_id": "rec-bill", "login_id": "rec-login", "note_id": "rec-note", "sealer": buyer_key,
    })
    assert opened.status_code == 200, opened.text
    assert opened.json()["step"] == "finish"
    next_id = uuid.uuid4().hex
    with database.lock:
        database.conn.execute(
            """INSERT INTO next_people(
                 id, business_id, wallet, label, place, status, public_key, asked_at, finished_at
               ) VALUES(?,?,?,?,1,'finished',?,?,?)""",
            (next_id, business_id, "0x" + "ab" * 20, "Next", "B" * 40, stamp, stamp),
        )
        database.conn.commit()
    records, messages, activity = _pack(client, buyer_headers)
    finished = client.post("/api/rekey", headers=buyer_headers, json={
        "payment_pin": PIN,
        "records": records,
        "messages": messages,
        "activity": activity,
        "wraps": [_wrap(buyer_id, buyer_key, odk="O" * 20)],
        "remove_member_id": seller_id,
        "next_wraps": [{
            "next_id": next_id,
            "wrapped_bdk": "N" * 20,
            "wrapped_odk": "N" * 20,
            "bdk_sealer": buyer_key,
            "odk_sealer": buyer_key,
        }],
    })
    assert finished.status_code == 200, finished.text
    assert database.next_people(business_id) == []
    seller = database.member_by_id(seller_id)
    assert str(seller["status"] or "") == "removed"
    done = client.get("/api/handover", headers=buyer_headers)
    assert done.status_code == 200, done.text
    assert done.json()["step"] == "done"
    assert handover.DONE_BACKUPS in done.text
    assert handover.DONE_PASSWORDS in done.text
    assert handover.ASK_NEXT in done.text


def test_an_approver_cannot_open_the_page(monkeypatch, tmp_path):
    client, headers, me, _account = _desk(monkeypatch, tmp_path)
    approver = Account.create()
    invited = _invite_approver(client, headers, approver.address)
    _accept(client, approver, me["business_id"])
    _share_vault(client, headers, invited["id"])
    _user, approver_headers = _sign_in(client, approver, me["business_id"])
    _agree_and_pin(client, approver_headers)
    opened = client.get("/api/handover", headers=approver_headers)
    assert opened.status_code == 403
    assert opened.json()["detail"] == "Owner only"


def test_the_page_and_the_readme_say_the_same_list():
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    words = (ROOT / "static/js/words.js").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    page = view.split("function handPage", 1)[1].split("function nextPage", 1)[0]
    nxt = view.split("function nextPage", 1)[1].split("function team", 1)[0]
    assert "Hand over this company" in page
    assert 'href="#/handover"' in nxt
    assert "Things outside Betty." in nxt
    assert "30" not in nxt and "14" not in nxt
    assert 'type="password"' not in page
    assert "Finish: remove the previous owner" in page
    assert "handover-proof" in app
    assert "Someone who has only the hosting account can't open the records." in readme
    assert "Changing `OWNER_WALLET` after setup lets nobody in." in readme
    for key in ("handover_start", "handover_tick", "handover_proof", "handover_done"):
        assert key in words
