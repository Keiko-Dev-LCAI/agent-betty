"""A request is a note, history can be restored, and rekey locks every row it rewrites."""

from chainlog import verify_chain
from limits import TEXT_CAP
from tests.test_api import _agree_and_pin, _fresh, _sign_in
from tests.test_approvals import _team

PIN = "482913"


def _add(client, headers, rec_id, iv, ciphertext):
    made = client.post("/api/records", headers=headers, json={
        "kind": "bill", "id": rec_id, "iv": iv, "ciphertext": ciphertext,
    })
    assert made.status_code == 200, made.text
    return made.json()


def _put(client, headers, rec_id, rev, iv, ciphertext):
    saved = client.put(f"/api/records/{rec_id}", headers=headers, json={
        "iv": iv, "ciphertext": ciphertext, "base_rev": int(rev),
    })
    assert saved.status_code == 200, saved.text
    return saved.json()


def _record(client, headers, rec_id):
    listed = client.get("/api/records", headers=headers)
    assert listed.status_code == 200, listed.text
    for row in listed.json()["records"]:
        if row["id"] == rec_id:
            return row
    raise AssertionError(rec_id)


def _entries(client, headers):
    listed = client.get("/api/activity", headers=headers)
    assert listed.status_code == 200, listed.text
    return listed.json()["entries"]


def _messages(client, headers):
    listed = client.get("/api/messages", headers=headers)
    assert listed.status_code == 200, listed.text
    return listed.json()["messages"]


def _business(client, headers):
    me = client.get("/api/me", headers=headers)
    assert me.status_code == 200, me.text
    return me.json()["business_id"]


def _rev_count(business_id):
    import server
    row = server.app.state.box.db.conn.execute(
        "SELECT COUNT(*) FROM record_revs WHERE business_id=?",
        (business_id,),
    ).fetchone()
    return int(row[0])


def _record_body(rows, changed):
    body = []
    for row in rows:
        iv, ciphertext = changed.get(row["id"], (row["iv"], row["ciphertext"]))
        body.append({
            "id": row["id"], "iv": iv, "ciphertext": ciphertext, "base_rev": int(row.get("rev") or 1),
        })
    return body


def _message_body(rows, changed):
    body = []
    for row in rows:
        item = {
            "id": row["id"],
            "iv": row["iv"],
            "ciphertext": row["ciphertext"],
            "copy_iv": row["copy_iv"],
            "copy_cipher": row["copy_cipher"],
        }
        if row["id"] in changed:
            iv, ciphertext = changed[row["id"]]
            item["iv"] = iv
            item["ciphertext"] = ciphertext
        item["base_rev"] = int(row.get("rev") or 1)
        body.append(item)
    return body


def _activity_body(rows, changed):
    body = []
    for row in rows:
        iv = row["details_iv"]
        ciphertext = row["details_ct"]
        if row["id"] in changed:
            iv, ciphertext = changed[row["id"]]
        body.append({"id": row["id"], "details_iv": iv, "details_ct": ciphertext})
    return body


def _rekey(client, headers, records, messages, activity, remove_id=""):
    body = {
        "payment_pin": PIN,
        "records": records,
        "messages": messages,
        "activity": activity,
        "wraps": [],
    }
    if remove_id:
        body["remove_member_id"] = remove_id
    return client.post("/api/rekey", headers=headers, json=body)


def test_request_junk_is_a_note_and_the_owner_restores_three_bills(monkeypatch, tmp_path):
    client, headers, approver_headers, _invited = _team(monkeypatch, tmp_path)
    business_id = _business(client, headers)
    bills = []
    for number in (1, 2, 3):
        rec_id = f"b-mallow-{number}"
        original = f"orig-mallow-{number}"
        edited = f"edit-mallow-{number}"
        made = _add(client, headers, rec_id, f"aXZvcmln{number}xxxx", original)
        changed = _put(client, headers, rec_id, made["rev"], f"aXZlZGl0{number}xxxx", edited)
        stale = client.post(f"/api/bills/{rec_id}/act", headers=approver_headers, json={
            "action": "request",
            "rev": made["rev"],
            "base_rev": changed["rev"],
            "details_iv": f"c3RhbGUte{number}xxxx",
            "details_ct": f"stale-note-mallow-{number}",
        })
        assert stale.status_code == 422, stale.text
        assert stale.json()["detail"] == "That request was not valid: rev"
        conflict = client.post(f"/api/bills/{rec_id}/act", headers=approver_headers, json={
            "action": "request",
            "base_rev": made["rev"],
            "details_iv": f"c3RhbGUte{number}xxxx",
            "details_ct": f"stale-note-mallow-{number}",
        })
        assert conflict.status_code == 409, conflict.text
        assert _record(client, headers, rec_id)["ciphertext"] == edited
        assert [row for row in _entries(client, headers) if row["action"] == "bill_request" and row["target"] == rec_id] == []
        huge = client.post(f"/api/bills/{rec_id}/act", headers=approver_headers, json={
            "action": "request",
            "details_iv": "aHVnZS1pdjAx",
            "details_ct": "n" * (TEXT_CAP + 1),
        })
        assert huge.status_code == 413, huge.text
        assert _record(client, headers, rec_id)["ciphertext"] == edited
        assert [row for row in _entries(client, headers) if row["action"] == "bill_request" and row["target"] == rec_id] == []
        poison = f"poison-mallow-{number}"
        junk = f"junk-note-mallow-{number}"
        asked = client.post(f"/api/bills/{rec_id}/act", headers=approver_headers, json={
            "action": "request",
            "iv": f"cG9pc29u{number}xxxx",
            "ciphertext": poison,
            "details_iv": f"anVuay1pdj{number}xx",
            "details_ct": junk,
            "amount_cents": 6400,
            "payee": "Mallow Hours",
            "invoice_number": f"HL-20{number}",
            "base_rev": changed["rev"],
        })
        assert asked.status_code == 200, asked.text
        assert asked.json()["rev"] == changed["rev"]
        stored = _record(client, headers, rec_id)
        assert stored["ciphertext"] == edited
        assert stored["ciphertext"] != poison
        assert stored["rev"] == changed["rev"]
        denied = client.post(f"/api/records/{rec_id}/restore", headers=approver_headers, json={
            "snapshot": made["rev"], "payment_pin": PIN, "base_rev": changed["rev"],
        })
        assert denied.status_code == 403, denied.text
        assert denied.json()["detail"] == "Owner only"
        restored = client.post(f"/api/records/{rec_id}/restore", headers=headers, json={
            "snapshot": made["rev"], "payment_pin": PIN, "base_rev": changed["rev"],
        })
        assert restored.status_code == 200, restored.text
        back = _record(client, headers, rec_id)
        assert back["ciphertext"] == original
        assert back["rev"] != changed["rev"]
        bills.append((rec_id, junk))
    listed = _entries(client, headers)
    for rec_id, junk in bills:
        notes = [row for row in listed if row["action"] == "bill_request" and row["target"] == rec_id]
        assert len(notes) == 1
        assert notes[0]["details_ct"] == junk
        assert notes[0]["promise"] == ""
    assert verify_chain(listed)
    assert _rev_count(business_id) >= 3
    import server
    server.app.state.box.db.reset_demo_business(business_id)
    assert _rev_count(business_id) == 0


def test_remove_keeps_five_team_messages_and_two_office_undos(monkeypatch, tmp_path):
    client, headers, _approver_headers, invited = _team(monkeypatch, tmp_path)
    desk = _add(client, headers, "b-mallow-desk", "aXZkZXNrMDAx", "desk-mallow-orig")
    team_ids = []
    next_team = {}
    for number in range(1, 6):
        iv = f"team-iv-{number:02d}xxxx"
        ciphertext = f"team-ct-{number:02d}xxxx"
        posted = client.post("/api/messages", headers=headers, json={
            "channel": "team", "iv": iv, "ciphertext": ciphertext,
        })
        assert posted.status_code == 200, posted.text
        team_ids.append(posted.json()["id"])
        next_team[posted.json()["id"]] = (f"next-iv-{number:02d}xxxx", f"next-ct-{number:02d}xxxx")
    direct = client.post("/api/messages", headers=headers, json={
        "channel": "direct",
        "recipient_id": invited["id"],
        "iv": "direct-iv-mallow",
        "ciphertext": "direct-ct-mallow",
        "copy_iv": "direct-copyiv-mal",
        "copy_cipher": "direct-copyct-mal",
    })
    assert direct.status_code == 200, direct.text
    direct_id = direct.json()["id"]
    office = {}
    for name, action in (
        ("write-1", "office_write"),
        ("write-2", "office_write"),
        ("undo-1", "office_undo"),
        ("undo-2", "office_undo"),
    ):
        details_iv = f"iv-{name}-mallow"
        details_ct = f"ct-{name}-mallow"
        posted = client.post("/api/activity", headers=headers, json={
            "action": action, "target": "cell", "details_iv": details_iv, "details_ct": details_ct,
        })
        assert posted.status_code == 200, posted.text
        office[details_ct] = (f"iv-next-{name}", f"ct-next-{name}")
    before = _entries(client, headers)
    empty_ids = [row["id"] for row in before if row["details_ct"] == ""]
    assert empty_ids
    changed_activity = {}
    undo_next = set()
    for row in before:
        if row["details_ct"] in office:
            changed_activity[row["id"]] = office[row["details_ct"]]
            if row["action"] == "office_undo":
                undo_next.add(office[row["details_ct"]][1])
    assert len(undo_next) == 2
    records = client.get("/api/records", headers=headers).json()["records"]
    saved = _rekey(
        client, headers,
        _record_body(records, {"b-mallow-desk": ("aXZkZXNrbmV4", "desk-mallow-next")}),
        _message_body(_messages(client, headers), next_team),
        _activity_body(before, changed_activity),
        invited["id"],
    )
    assert saved.status_code == 200, saved.text
    stored_messages = {row["id"]: row for row in _messages(client, headers)}
    for mid in team_ids:
        assert stored_messages[mid]["ciphertext"] == next_team[mid][1]
        assert stored_messages[mid]["ciphertext"] != ""
    assert stored_messages[direct_id]["ciphertext"] == "direct-ct-mallow"
    assert stored_messages[direct_id]["copy_cipher"] == "direct-copyct-mal"
    after = _entries(client, headers)
    assert verify_chain(after)
    undos = {row["details_ct"] for row in after if row["action"] == "office_undo"}
    assert undos == undo_next
    for row in after:
        if row["id"] in empty_ids:
            assert row["details_ct"] == ""
            assert row["details_iv"] == ""
    desk_row = _record(client, headers, "b-mallow-desk")
    assert desk_row["ciphertext"] == "desk-mallow-next"
    assert desk_row["rev"] == desk["rev"]
    team = client.get("/api/team", headers=headers).json()["members"]
    removed = [person for person in team if person["id"] == invited["id"]]
    assert removed[0]["status"] == "Removed"
    missing = client.post("/api/records/b-mallow-desk/restore", headers=headers, json={
        "snapshot": int(desk["rev"]) + 1, "payment_pin": PIN, "base_rev": desk_row["rev"],
    })
    assert missing.status_code == 404, missing.text
    assert _record(client, headers, "b-mallow-desk")["ciphertext"] == "desk-mallow-next"


def test_edit_during_rekey_of_300_records_is_kept(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    business_id = _business(client, headers)
    import server
    database = server.app.state.box.db
    target_rev = 1
    for number in range(300):
        _old, _new, rev, _ts = database.put_record(
            business_id, f"b-mallow-{number:03d}", "bill", "aXZtYWxsb3cx", f"mallow-orig-{number:03d}",
        )
        if number == 17:
            target_rev = rev
    snap_records = client.get("/api/records", headers=headers).json()["records"]
    snap_messages = _messages(client, headers)
    snap_activity = _entries(client, headers)
    stale_records = []
    for row in snap_records:
        stale_records.append({
            "id": row["id"],
            "iv": "aXZzdGFsZTAx",
            "ciphertext": f"mallow-stale-{row['id'][-3:]}",
            "rev": row.get("rev") or 1,
            "base_rev": int(row.get("rev") or 1),
        })
    target = "b-mallow-017"
    edited = _put(client, headers, target, target_rev, "aXZlZGl0MDE=", "mallow-edit-017")
    refused = _rekey(
        client, headers, stale_records,
        _message_body(snap_messages, {}),
        _activity_body(snap_activity, {}),
    )
    assert refused.status_code == 422, refused.text
    assert refused.json()["detail"] == "That request was not valid: rev"
    clean = [{key: value for key, value in item.items() if key != "rev"} for item in stale_records]
    conflict = _rekey(
        client, headers, clean,
        _message_body(snap_messages, {}),
        _activity_body(snap_activity, {}),
    )
    assert conflict.status_code == 409, conflict.text
    assert _record(client, headers, target)["ciphertext"] == "mallow-edit-017"
    assert _record(client, headers, "b-mallow-004")["ciphertext"] == "mallow-orig-004"
    assert _rev_count(business_id) >= 1
    assert verify_chain(_entries(client, headers))
    current = client.get("/api/records", headers=headers).json()["records"]
    kept = {}
    for row in current:
        if row["id"] == target:
            continue
        kept[row["id"]] = ("aXZrZXB0MDE=", f"mallow-kept-{row['id'][-3:]}")
    fresh_activity = _entries(client, headers)
    accepted = _rekey(
        client, headers,
        _record_body(current, kept),
        _message_body(_messages(client, headers), {}),
        _activity_body(fresh_activity, {}),
    )
    assert accepted.status_code == 200, accepted.text
    assert _record(client, headers, target)["ciphertext"] == "mallow-edit-017"
    assert _record(client, headers, target)["rev"] == edited["rev"]
    assert _record(client, headers, "b-mallow-004")["ciphertext"] == "mallow-kept-004"
    assert _record(client, headers, "b-mallow-004")["ciphertext"] != "mallow-stale-004"
    assert _rev_count(business_id) == 0
    assert verify_chain(_entries(client, headers))
    gone = client.post("/api/records/b-mallow-017/restore", headers=headers, json={
        "snapshot": 1, "payment_pin": PIN, "base_rev": 1,
    })
    assert gone.status_code == 404, gone.text
