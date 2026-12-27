"""A save names the version it was made from. An older copy does not replace a newer one."""

import pytest

from payrun import PayError, _approved
from tests.test_api import _agree_and_pin, _fresh, _sign_in


@pytest.fixture()
def client(monkeypatch, tmp_path):
    return _fresh(monkeypatch, tmp_path)

IV = "larkivhold"
FIRST = "larkhold1"
SECOND = "larkhold2"
THIRD = "larkhold3"
NOTE_IV = "larknote1"
NOTE_CT = "larknote2"


def _contact(client, headers, rec_id, ciphertext):
    made = client.post("/api/records", headers=headers, json={
        "kind": "contact", "id": rec_id, "iv": IV, "ciphertext": ciphertext,
    })
    assert made.status_code == 200, made.text
    return made.json()


def _stored(client, headers, rec_id):
    listed = client.get("/api/records", headers=headers)
    assert listed.status_code == 200, listed.text
    for row in listed.json()["records"]:
        if row["id"] == rec_id:
            return row
    raise AssertionError(rec_id)


def test_two_saves_use_the_returned_version_and_an_old_copy_stops(client):
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    made = _contact(client, headers, "c-lark-hold", FIRST)
    first = client.put("/api/records/c-lark-hold", headers=headers, json={
        "iv": IV, "ciphertext": SECOND, "base_rev": made["rev"],
    })
    assert first.status_code == 200, first.text
    stale = client.put("/api/records/c-lark-hold", headers=headers, json={
        "iv": IV, "ciphertext": "larkstale", "base_rev": made["rev"],
    })
    assert stale.status_code == 409, stale.text
    assert stale.json()["detail"].startswith("Someone else changed this contact.")
    assert _stored(client, headers, "c-lark-hold")["ciphertext"] == SECOND
    second = client.put("/api/records/c-lark-hold", headers=headers, json={
        "iv": IV, "ciphertext": THIRD, "base_rev": first.json()["rev"],
    })
    assert second.status_code == 200, second.text
    assert second.json()["rev"] == first.json()["rev"] + 1
    assert _stored(client, headers, "c-lark-hold")["ciphertext"] == THIRD


def test_an_old_bill_request_writes_nothing(client):
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    made = client.post("/api/records", headers=headers, json={
        "kind": "bill", "id": "b-lark-hold", "iv": IV, "ciphertext": FIRST,
    })
    assert made.status_code == 200, made.text
    asked = client.post("/api/bills/b-lark-hold/act", headers=headers, json={
        "action": "request", "details_iv": NOTE_IV, "details_ct": NOTE_CT, "base_rev": made.json()["rev"],
    })
    assert asked.status_code == 200, asked.text
    edited = client.put("/api/records/b-lark-hold", headers=headers, json={
        "iv": IV, "ciphertext": SECOND, "base_rev": made.json()["rev"],
    })
    assert edited.status_code == 200, edited.text
    stale = client.post("/api/bills/b-lark-hold/act", headers=headers, json={
        "action": "request", "details_iv": NOTE_IV, "details_ct": "larkstale", "base_rev": made.json()["rev"],
    })
    assert stale.status_code == 409, stale.text
    import server
    business_id = client.get("/api/me", headers=headers).json()["business_id"]
    notes = [
        row for row in server.app.state.box.db.activity(business_id)
        if row["action"] == "bill_request" and row["target"] == "b-lark-hold"
    ]
    assert len(notes) == 1
    assert notes[0]["details_ct"] == NOTE_CT
    assert _stored(client, headers, "b-lark-hold")["ciphertext"] == SECOND


def test_an_old_message_edit_leaves_the_saved_text(client):
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    posted = client.post("/api/messages", headers=headers, json={
        "channel": "team", "iv": IV, "ciphertext": FIRST,
    })
    assert posted.status_code == 200, posted.text
    mid = posted.json()["id"]
    edited = client.put(f"/api/messages/{mid}", headers=headers, json={
        "iv": IV, "ciphertext": SECOND, "base_rev": posted.json()["rev"],
    })
    assert edited.status_code == 200, edited.text
    assert edited.json()["rev"] == posted.json()["rev"] + 1
    stale = client.put(f"/api/messages/{mid}", headers=headers, json={
        "iv": IV, "ciphertext": "larkstale", "base_rev": posted.json()["rev"],
    })
    assert stale.status_code == 409, stale.text
    listed = client.get("/api/messages", headers=headers)
    row = next(item for item in listed.json()["messages"] if item["id"] == mid)
    assert row["ciphertext"] == SECOND
    assert row["rev"] == edited.json()["rev"]


def test_a_rekey_with_one_old_record_writes_nothing(client):
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    first = _contact(client, headers, "c-lark-one", FIRST)
    second = _contact(client, headers, "c-lark-two", SECOND)
    changed = client.put("/api/records/c-lark-two", headers=headers, json={
        "iv": IV, "ciphertext": THIRD, "base_rev": second["rev"],
    })
    assert changed.status_code == 200, changed.text
    listed = client.get("/api/records", headers=headers).json()["records"]
    rows = []
    for row in listed:
        base = first["rev"] if row["id"] == "c-lark-one" else second["rev"]
        rows.append({
            "id": row["id"], "iv": IV, "ciphertext": "larkrekey", "base_rev": base,
        })
    refused = client.post("/api/rekey", headers=headers, json={
        "payment_pin": _agree_and_pin.__defaults__[0],
        "records": rows,
        "messages": [],
        "activity": [],
    })
    assert refused.status_code == 409, refused.text
    assert _stored(client, headers, "c-lark-one")["ciphertext"] == FIRST
    assert _stored(client, headers, "c-lark-two")["ciphertext"] == THIRD


def test_an_older_approval_cannot_start_a_payment():
    """No saved row and no version on the spec. The approval's own version is used."""

    class Log:
        def __init__(self, rows):
            self.rows = rows

        def record(self, _business_id, _bill_id):
            return None

        def activity(self, _business_id):
            return self.rows

    approval = {
        "id": 4, "target": "b-lark-older", "action": "bill_approve", "rev": "1",
        "wallet": "0x" + "ab" * 20, "promise": '{"amount_cents":900}',
    }
    later = {
        "id": 9, "target": "b-lark-older", "action": "bill_edit", "rev": "2",
        "wallet": "0x" + "ab" * 20, "promise": "",
    }
    spec = {"business_id": "biz-lark-hold", "bill_id": "b-lark-older"}
    _approved(Log([approval]), spec)
    with pytest.raises(PayError) as caught:
        _approved(Log([approval, later]), spec)
    assert caught.value.message == "This bill is not approved."


def test_two_people_keep_the_newer_copy_of_every_kind(client):
    from eth_account import Account

    import server
    from tests.test_api import _accept, _share_vault

    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    other_key = "0x" + "7c" * 32
    other = Account.from_key(other_key)
    pin = _agree_and_pin.__defaults__[0]
    invited = client.post("/api/members/invite", headers=headers, json={
        "wallet": other.address, "role": "owner", "payment_pin": pin,
    })
    assert invited.status_code == 200, invited.text
    _accept(client, other_key, invited.json()["business_id"])
    _share_vault(client, headers, invited.json()["id"])
    _person, other_headers = _sign_in(client, other_key, invited.json()["business_id"])
    _agree_and_pin(client, other_headers)
    business_id = invited.json()["business_id"]
    for kind in sorted(server.KINDS):
        rec_id = "r-bram-" + kind.replace("_", "-")
        created = {"kind": kind, "id": rec_id, "iv": "bramivhold", "ciphertext": "bramhold1"}
        newer = {"iv": "bramivhold", "ciphertext": "bramhold2"}
        stale = {"iv": "bramivhold", "ciphertext": "bramolder"}
        if kind == "profile":
            created["fields"] = ["legal_name"]
            newer["fields"] = ["legal_name"]
            stale["fields"] = ["legal_name"]
        if kind in {"login", "customize", "connection"}:
            created["payment_pin"] = pin
            newer["payment_pin"] = pin
            stale["payment_pin"] = pin
        if kind == "helper":
            created["name"] = "h-bram"
            newer["name"] = "h-bram"
            stale["name"] = "h-bram"
            created["skills"] = ["desk_question"]
            newer["skills"] = ["desk_question"]
            stale["skills"] = ["desk_question"]
        if kind == "customize":
            created["sections"] = ["categories"]
            newer["sections"] = ["categories"]
            stale["sections"] = ["categories"]
        made = client.post("/api/records", headers=headers, json=created)
        assert made.status_code == 200, (kind, made.text)
        saved = client.put(f"/api/records/{rec_id}", headers=headers, json={
            **newer, "base_rev": made.json()["rev"],
        })
        assert saved.status_code == 200, (kind, saved.text)
        refused = client.put(f"/api/records/{rec_id}", headers=other_headers, json={
            **stale, "base_rev": made.json()["rev"],
        })
        assert refused.status_code == 409, (kind, refused.text)
        assert refused.json()["detail"].startswith("Someone else changed this")
        stored = server.app.state.box.db.record(business_id, rec_id)
        assert stored["ciphertext"] == "bramhold2", kind
        assert int(stored["rev"]) == saved.json()["rev"], kind


def test_mark_hand_from_an_old_page_writes_nothing(client):
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    made = client.post("/api/records", headers=headers, json={
        "kind": "bill", "id": "b-bram-hand", "iv": "bramivhold", "ciphertext": "bramhand1",
    })
    assert made.status_code == 200, made.text
    saved = client.put("/api/records/b-bram-hand", headers=headers, json={
        "iv": "bramivhold", "ciphertext": "bramhand2", "base_rev": made.json()["rev"],
    })
    assert saved.status_code == 200, saved.text
    stale = client.post("/api/bills/b-bram-hand/act", headers=headers, json={
        "action": "mark_hand",
        "iv": "bramivhold",
        "ciphertext": "bramhand9",
        "payment_pin": _agree_and_pin.__defaults__[0],
        "base_rev": made.json()["rev"],
    })
    assert stale.status_code == 409, stale.text
    assert _stored(client, headers, "b-bram-hand")["ciphertext"] == "bramhand2"
    import server
    business_id = client.get("/api/me", headers=headers).json()["business_id"]
    marks = [
        row for row in server.app.state.box.db.activity(business_id)
        if row["action"] == "bill_mark_hand"
    ]
    assert marks == []


def test_a_rekey_with_one_old_message_writes_nothing(client):
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    first = client.post("/api/messages", headers=headers, json={
        "channel": "team", "iv": "bramivhold", "ciphertext": "bramnote1",
    })
    second = client.post("/api/messages", headers=headers, json={
        "channel": "team", "iv": "bramivhold", "ciphertext": "bramnote2",
    })
    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    edited = client.put(f"/api/messages/{second.json()['id']}", headers=headers, json={
        "iv": "bramivhold", "ciphertext": "bramnote3", "base_rev": second.json()["rev"],
    })
    assert edited.status_code == 200, edited.text
    records = client.get("/api/records", headers=headers).json()["records"]
    messages = client.get("/api/messages", headers=headers).json()["messages"]
    entries = client.get("/api/activity", headers=headers).json()["entries"]
    packed_records = [
        {"id": row["id"], "iv": row["iv"], "ciphertext": row["ciphertext"], "base_rev": row["rev"]}
        for row in records
    ]
    packed_messages = []
    for row in messages:
        base = second.json()["rev"] if row["id"] == second.json()["id"] else row["rev"]
        packed_messages.append({
            "id": row["id"],
            "iv": "bramivhold",
            "ciphertext": "bramrekey",
            "copy_iv": row.get("copy_iv") or "",
            "copy_cipher": row.get("copy_cipher") or "",
            "base_rev": base,
        })
    packed_activity = [
        {"id": row["id"], "details_iv": row.get("details_iv") or "", "details_ct": row.get("details_ct") or ""}
        for row in entries
    ]
    refused = client.post("/api/rekey", headers=headers, json={
        "payment_pin": _agree_and_pin.__defaults__[0],
        "records": packed_records,
        "messages": packed_messages,
        "activity": packed_activity,
    })
    assert refused.status_code == 409, refused.text
    listed = client.get("/api/messages", headers=headers).json()["messages"]
    by_id = {row["id"]: row for row in listed}
    assert by_id[first.json()["id"]]["ciphertext"] == "bramnote1"
    assert by_id[second.json()["id"]]["ciphertext"] == "bramnote3"
