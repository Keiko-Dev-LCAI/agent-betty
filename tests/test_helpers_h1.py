"""Helper records, connection secrets, and the one skill registry."""

import pytest
from eth_account import Account

import helpers
import rolegate
from tests.test_api import _accept, _agree_and_pin, _fresh, _share_vault, _sign_in

PIN = "482913"
IV = "iviviviviviviviv"
META = "Y29ubmVjdGlvbi1tZXRh"
HOLD = "Y29ubmVjdGlvbi1ob2xk"
HOLD_NEXT = "Y29ubmVjdGlvbi1uZXh0"


@pytest.fixture()
def client(monkeypatch, tmp_path):
    return _fresh(monkeypatch, tmp_path)


def _approver(client, headers):
    person = Account.create()
    invited = client.post("/api/members/invite", headers=headers, json={
        "wallet": person.address, "payment_pin": PIN,
    })
    assert invited.status_code == 200, invited.text
    _accept(client, person, invited.json()["business_id"])
    people = client.get("/api/team", headers=headers).json()["members"]
    member_id = next(row["id"] for row in people if row["wallet"] == person.address.lower())
    _share_vault(client, headers, member_id)
    _who, approver_headers = _sign_in(client, person)
    _agree_and_pin(client, approver_headers, "1357")
    return approver_headers


def _helper(name, skills, rec_id):
    return {
        "kind": "helper",
        "id": rec_id,
        "iv": IV,
        "ciphertext": "aGVscGVyLWJvZHk=",
        "name": name,
        "skills": skills,
    }


def _entries(client, headers):
    listed = client.get("/api/activity", headers=headers)
    assert listed.status_code == 200, listed.text
    return listed.json()["entries"]


def _rekey_activity(rows):
    return [
        {"id": row["id"], "details_iv": row["details_iv"], "details_ct": row["details_ct"]}
        for row in rows
    ]


def _rekey_records(rows, secret_for):
    body = []
    for row in rows:
        item = {
            "id": row["id"],
            "iv": row["iv"],
            "ciphertext": row["ciphertext"] or "a2VwdC1ib2R5",
            "base_rev": int(row["rev"]),
        }
        if row["id"] in secret_for:
            iv, ciphertext = secret_for[row["id"]]
            item["secret_iv"] = iv
            item["secret_ciphertext"] = ciphertext
        body.append(item)
    return body


def test_owner_kinds_are_listed_to_the_owner_only():
    for kind in ("helper", "connection", "helper_job"):
        assert rolegate.listed_for("owner", kind) is True
        assert rolegate.listed_for("approver", kind) is False
        assert rolegate.listed_for("reader", kind) is False


def test_registry_is_the_only_way_a_new_skill_is_seen():
    def note_watch(data):
        notes = [row for row in data["records"] if row.get("kind") == "note"]
        return {"draft": f"Notes on file: {len(notes)}", "reminder": "Look at the notes tomorrow."}

    try:
        helpers.register({
            "id": "note_watch",
            "name": "Note watch",
            "sentence": "Counts notes and leaves a reminder.",
            "needs": "nothing",
            "reads": ["note"],
            "asks": "nothing else",
            "makes": "draft",
            "after_yes": "You tap once before the reminder is set.",
            "fn": note_watch,
        })
        person = {
            "role": "owner",
            "may_read": ["note", "bill"],
            "helper_name": "notes",
            "records": [
                {"kind": "note", "id": "n1", "text": "hello"},
                {"kind": "login", "id": "secret-row", "password": "nope"},
                {"kind": "bill", "id": "b1", "amount": 10},
            ],
        }
        ids = [row["id"] for row in helpers.menu()]
        assert ids[-1] == "note_watch"
        assert "site_check" in ids and "desk_question" in ids
        handed = helpers.skill_data(person, helpers.entry("note_watch"))
        assert [row["kind"] for row in handed["records"]] == ["note"]
        assert "nope" not in str(handed)
        for surface in (
            helpers.ask_betty, helpers.helper_page, helpers.review_page,
            helpers.this_morning, helpers.staff_meeting,
        ):
            shown = surface(person, "note_watch")
            assert shown["draft"] == "Notes on file: 1"
            assert shown["reminder"] == "Look at the notes tomorrow."
            assert shown["shown"] == "notes.betty"
            assert "nope" not in str(shown)
        with pytest.raises(helpers.SkillRefused):
            helpers.register({
                "id": "door_code",
                "name": "Door code",
                "sentence": "Reads a code.",
                "needs": "nothing",
                "reads": ["login"],
                "asks": "the login",
                "makes": "answer",
                "after_yes": "Nothing.",
                "fn": note_watch,
            })
        with pytest.raises(helpers.SkillRefused):
            helpers.register({
                "id": "pin_peek",
                "name": "Pin peek",
                "sentence": "Asks for a code.",
                "needs": "code",
                "reads": ["note"],
                "asks": "code",
                "makes": "answer",
                "after_yes": "Nothing.",
                "fn": note_watch,
                "allow_secret": True,
            })
        assert helpers.known("door_code") is False
        assert helpers.known("pin_peek") is False
    finally:
        helpers.reset_registered()


def test_helpers_connections_and_jobs_follow_the_owner_rules(client):
    import server

    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    approver_headers = _approver(client, headers)
    before = client.get("/api/records", headers=headers).json()["seq"]
    made = client.post("/api/records", headers=headers, json=_helper("social", ["social_post"], "helper-social"))
    assert made.status_code == 200, made.text
    connected = client.post("/api/records", headers=headers, json={
        "kind": "connection",
        "id": "connection-site",
        "iv": IV,
        "ciphertext": META,
        "secret_iv": IV,
        "secret_ciphertext": HOLD,
        "payment_pin": PIN,
    })
    assert connected.status_code == 200, connected.text
    job = client.post("/api/records", headers=headers, json={
        "kind": "helper_job",
        "id": "job-social-1",
        "iv": IV,
        "ciphertext": "aGVscGVyLWpvYg==",
    })
    assert job.status_code == 200, job.text
    listed = client.get("/api/records", headers=headers)
    assert listed.status_code == 200, listed.text
    assert listed.json()["seq"] > before
    kinds = {row["id"]: row for row in listed.json()["records"]}
    assert kinds["helper-social"]["kind"] == "helper"
    assert kinds["connection-site"]["ciphertext"] == META
    assert kinds["job-social-1"]["kind"] == "helper_job"
    assert HOLD not in listed.text
    assert "secret_ciphertext" not in kinds["connection-site"]
    stored = server.app.state.box.db.record(
        client.get("/api/me", headers=headers).json()["business_id"], "helper-social",
    )
    name, skills = helpers.unpack_helper(stored["writer"])
    assert name == "social"
    assert skills == ["social_post"]
    assert helpers.display_name(name) == "social.betty"
    hidden = client.get("/api/records?kind=helper", headers=approver_headers)
    assert hidden.json()["records"] == []
    assert client.get("/api/records?kind=connection", headers=approver_headers).json()["records"] == []
    refused = client.post("/api/records", headers=approver_headers, json=_helper("other", ["site_check"], "helper-other"))
    assert refused.status_code == 403
    no_pin = client.post("/api/records", headers=headers, json={
        "kind": "connection", "id": "connection-open", "iv": IV, "ciphertext": META,
    })
    assert no_pin.status_code == 400
    bad_name = client.post("/api/records", headers=headers, json=_helper("Social", ["site_check"], "helper-bad"))
    assert bad_name.status_code == 400
    duplicate = client.post("/api/records", headers=headers, json=_helper("social", ["site_check"], "helper-dup"))
    assert duplicate.status_code == 400
    assert "already in use" in duplicate.json()["detail"]
    unknown = client.post("/api/records", headers=headers, json=_helper("stock", ["not_a_skill"], "helper-unknown"))
    assert unknown.status_code == 400
    opened = client.post("/api/connections/connection-site/show", headers=headers, json={"payment_pin": PIN})
    assert opened.status_code == 200, opened.text
    assert opened.json()["ciphertext"] == HOLD
    blocked = client.post("/api/connections/connection-site/show", headers=approver_headers, json={"payment_pin": "1357"})
    assert blocked.status_code == 403
    assert HOLD not in blocked.text
    business_id = client.get("/api/me", headers=headers).json()["business_id"]
    records = client.get("/api/records", headers=headers).json()["records"]
    messages = client.get("/api/messages", headers=headers).json()["messages"]
    activity = _entries(client, headers)
    saved = client.post("/api/rekey", headers=headers, json={
        "payment_pin": PIN,
        "records": _rekey_records(records, {"connection-site": (IV, HOLD_NEXT)}),
        "messages": [
            {
                "id": row["id"], "iv": row["iv"], "ciphertext": row["ciphertext"],
                "copy_iv": row.get("copy_iv") or "", "copy_cipher": row.get("copy_cipher") or "",
                "base_rev": int(row["rev"]),
            }
            for row in messages
        ],
        "activity": _rekey_activity(activity),
        "wraps": [],
    })
    assert saved.status_code == 200, saved.text
    helper_row = server.app.state.box.db.record(business_id, "helper-social")
    connection_row = server.app.state.box.db.record(business_id, "connection-site")
    job_row = server.app.state.box.db.record(business_id, "job-social-1")
    assert helpers.unpack_helper(helper_row["writer"])[0] == "social"
    assert connection_row["secret_ciphertext"] == HOLD_NEXT
    assert job_row["ciphertext"] == "aGVscGVyLWpvYg=="
    assert helper_row["audience"] == "owner"
    again = client.post("/api/connections/connection-site/show", headers=headers, json={"payment_pin": PIN})
    assert again.status_code == 200, again.text
    assert again.json()["ciphertext"] == HOLD_NEXT
    seq = client.get("/api/records", headers=headers).json()["seq"]
    removed = client.delete("/api/records/helper-social", headers=headers)
    assert removed.status_code == 200, removed.text
    gone = client.request("DELETE", "/api/records/connection-site", headers=headers, json={"payment_pin": PIN})
    assert gone.status_code == 200, gone.text
    job_gone = client.delete("/api/records/job-social-1", headers=headers)
    assert job_gone.status_code == 200, job_gone.text
    tomb = client.get(f"/api/records?after_seq={seq}", headers=headers)
    assert tomb.status_code == 200, tomb.text
    found = {row["id"]: row["kind"] for row in tomb.json()["tombstones"]}
    assert found["helper-social"] == "helper"
    assert found["connection-site"] == "connection"
    assert found["job-social-1"] == "helper_job"


def test_a_company_stops_at_twelve_helpers(client):
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    for number in range(1, 13):
        made = client.post("/api/records", headers=headers, json=_helper(
            f"h{number}", ["desk_question"], f"helper-{number}",
        ))
        assert made.status_code == 200, (number, made.text)
    extra = client.post("/api/records", headers=headers, json=_helper("h13", ["desk_question"], "helper-13"))
    assert extra.status_code == 400
    assert extra.json()["detail"] == "This company already has 12 helpers."


def test_demo_cannot_save_a_connection(monkeypatch, tmp_path):
    demo = _fresh(monkeypatch, tmp_path, mode="demo", owner="")
    _owner, headers = _sign_in(demo)
    _agree_and_pin(demo, headers)
    made = demo.post("/api/records", headers=headers, json={
        "kind": "connection", "id": "connection-demo", "iv": IV, "ciphertext": META,
        "secret_iv": IV, "secret_ciphertext": HOLD, "payment_pin": PIN,
    })
    assert made.status_code == 403
    assert made.json()["detail"] == helpers.DEMO_CONNECTION
    note = demo.post("/api/records", headers=headers, json={
        "kind": "note", "id": "note-demo", "iv": IV, "ciphertext": "bm90ZS1kZW1v",
    })
    assert note.status_code == 200, note.text


def test_the_desk_saves_helpers_through_the_same_record_helper():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    app = (root / "static/js/app.js").read_text(encoding="utf-8")
    lists = app.split("const DOC_LISTS = {", 1)[1].split("};", 1)[0]
    assert 'helper: "helpers"' in lists
    assert 'connection: "connections"' in lists
    assert 'helper_job: "helperJobs"' in lists
    save = app.split("async function saveNew(kind, obj, pin, activity, fields, sections, extra) {", 1)[1]
    save = save.split("\nasync function ", 1)[0]
    assert 'kind === "connection"' in save
    assert "sealConnection" in save
    assert 'kind === "helper"' in save
    kinds = (root / "static/js/recordkind.js").read_text(encoding="utf-8")
    assert 'helper: "helper"' in kinds
    assert 'connection: "connection"' in kinds
    assert 'helper_job: "job"' in kinds
