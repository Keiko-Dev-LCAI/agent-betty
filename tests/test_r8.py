"""HR cannot turn power on alone, and the permission card tells the truth."""

from pathlib import Path

import pytest

import permits
from tests.test_f1 import _open
from tests.test_f7 import _person, _pin, _row, _switches

ROOT = Path(__file__).resolve().parents[1]
YES = set(permits.OWNER_YES)


def _limit(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    saved = client.post("/api/settings/customize", headers=headers, json={
        "payment_pin": _pin(),
        "approver_limit_cents": 5000,
        "two_approval_cents": "",
        "menu": {},
    })
    assert saved.status_code == 200, saved.text
    return client, headers, biz


def _zero(client, headers, member_id):
    saved = _switches(
        client, headers, member_id,
        switches={key: 0 for key in permits.SWITCHES},
        limit_cents=None,
    )
    assert saved.status_code == 200, saved.text


def test_a_negative_limit_is_not_no_limit():
    assert permits.lowest_cap(5000, None) == 5000
    assert permits.lowest_cap(-1, None) == -1
    assert permits.lowest_cap(5000, 2000) == 2000
    assert permits.lowest_cap(5000, -1) == 0
    actor = {"id": "owner-1", "role": "owner", "switch_mode": 1, "switches": {}}
    target = {
        "id": "person-1", "role": "approver", "switch_mode": 1,
        "switches": {"approve": 2, "bills": 1}, "pay_limit": 5000,
    }
    for bad in (-1, 1.5, True, "50"):
        with pytest.raises(ValueError, match="That limit is not valid."):
            permits.prepare(
                actor, target, {}, company_limit=5000, person_limit=bad,
                starting="", hr_items=[],
            )
    kept = permits.prepare(
        actor, target, {"sheets": 2, "approve": 1, "bills": 1},
        company_limit=-1, person_limit=None, starting="", hr_items=[],
    )
    assert kept["sheets"] == 2
    assert kept["approve"] == 2
    off = permits.prepare(
        actor, target, {"approve": 0, "bills": 1},
        company_limit=-1, person_limit=None, starting="", hr_items=[],
    )
    assert off["approve"] == 0


def test_hr_cannot_turn_on_pay_or_raise_a_limit(monkeypatch, tmp_path):
    client, headers, biz = _limit(monkeypatch, tmp_path)
    hr_id, hr_headers, _hr = _person(client, headers, biz, fresh=True)
    helper_id, _helper_headers, helper = _person(client, headers, biz, fresh=True)
    given = _switches(client, headers, hr_id, switches={"hr": 1}, hr_may=[
        *permits.SWITCHES, "drawer:taxes",
    ])
    assert given.status_code == 200, given.text
    for name, wanted in permits.SETS.items():
        _zero(client, headers, helper_id)
        saved = _switches(client, hr_headers, helper_id, starting=name)
        assert saved.status_code == 200, saved.text
        row = _row(client, headers, helper.address)
        for key in permits.SWITCHES:
            state = int(row["switches"].get(key) or 0)
            if key in YES and wanted.get(key):
                assert state == 2, (name, key, state)
            elif wanted.get(key):
                assert state == 1, (name, key, state)
            else:
                assert state == 0, (name, key, state)
            assert state != 1 or key not in YES
    for key in permits.SWITCHES:
        _zero(client, headers, helper_id)
        body = {key: 1}
        if key == "approve":
            body = {"bills": 1, "approve": 1}
        elif key == "pay":
            body = {"bills": 1, "approve": 1, "pay": 1}
        elif key == "sheets":
            body = {"sheets": 2}
        saved = _switches(client, hr_headers, helper_id, switches=body)
        if key == "hr":
            assert saved.status_code == 400
            assert saved.json()["detail"] == "Only an Owner can turn on managing people."
            continue
        assert saved.status_code == 200, saved.text
        state = int(_row(client, headers, helper.address)["switches"].get(key) or 0)
        if key in YES or key == "sheets":
            assert state == 2, (key, state)
        else:
            assert state == 1, (key, state)
    _zero(client, headers, helper_id)
    missing = _switches(client, hr_headers, helper_id, limit_cents=100)
    assert missing.status_code == 400
    assert missing.json()["detail"] == "You can't raise a limit."
    owned = _switches(client, headers, helper_id, limit_cents=5000)
    assert owned.status_code == 200, owned.text
    negative = _switches(client, hr_headers, helper_id, limit_cents=-1)
    assert negative.status_code == 400
    assert negative.json()["detail"] == "That limit is not valid."
    assert _row(client, headers, helper.address)["limit_cents"] == 5000
    cleared = _switches(client, hr_headers, helper_id, limit_cents=None)
    assert cleared.status_code == 400
    assert cleared.json()["detail"] == "You can't raise a limit."
    above = _switches(client, hr_headers, helper_id, limit_cents=6000)
    assert above.status_code == 400
    assert above.json()["detail"] == "That limit is above the company limit."
    lower = _switches(client, hr_headers, helper_id, limit_cents=4500)
    assert lower.status_code == 200, lower.text
    assert _row(client, headers, helper.address)["limit_cents"] == 4500
    same = _switches(client, hr_headers, helper_id, limit_cents=4500)
    assert same.status_code == 200, same.text
    higher = _switches(client, hr_headers, helper_id, limit_cents=5000)
    assert higher.status_code == 400
    assert higher.json()["detail"] == "You can't raise a limit."
    _zero(client, headers, helper_id)
    owner_set = _switches(client, headers, helper_id, starting="approver", limit_cents=2000)
    assert owner_set.status_code == 200, owner_set.text
    owner_row = _row(client, headers, helper.address)
    assert owner_row["switches"]["pay"] == 1
    assert owner_row["switches"]["approve"] == 1
    assert owner_row["switches"]["bills"] == 1
    assert owner_row["switches"]["drafts"] == 0
    assert owner_row["limit_cents"] == 2000
    sheets = _switches(client, headers, helper_id, switches={"sheets": 2})
    assert sheets.status_code == 200, sheets.text
    assert _row(client, headers, helper.address)["switches"]["sheets"] == 2
    _zero(client, headers, helper_id)
    waiting = _switches(client, hr_headers, helper_id, switches={"bills": 1, "approve": 1})
    assert waiting.status_code == 200, waiting.text
    assert _row(client, headers, helper.address)["switches"]["approve"] == 2
    kept = _switches(client, headers, helper_id, switches={"bills": 1, "approve": 1})
    assert kept.status_code == 200, kept.text
    assert _row(client, headers, helper.address)["switches"]["approve"] == 2
    unticked = _switches(client, headers, helper_id, switches={"bills": 1, "approve": 0})
    assert unticked.status_code == 200, unticked.text
    assert _row(client, headers, helper.address)["switches"]["approve"] == 0
    narrowed = _switches(client, headers, hr_id, switches={"hr": 1}, hr_may=["contacts"])
    assert narrowed.status_code == 200, narrowed.text
    _zero(client, headers, helper_id)
    too_big = _switches(client, hr_headers, helper_id, starting="helper")
    assert too_big.status_code == 400
    assert too_big.json()["detail"] == "That starting set is more than you can give."
    trimmed = _switches(
        client, hr_headers, helper_id, starting="helper",
        switches={"contacts": 1, "calendar": 0},
    )
    assert trimmed.status_code == 200, trimmed.text
    trimmed_row = _row(client, headers, helper.address)
    assert trimmed_row["switches"]["contacts"] == 1
    assert trimmed_row["switches"]["calendar"] == 0


def test_see_as_clears_and_comes_back(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    member_id, _headers, _account = _person(client, headers, biz, fresh=True)
    off = _switches(client, headers, member_id, switches={key: 0 for key in permits.SWITCHES})
    assert off.status_code == 200, off.text
    seen = client.post("/api/members/see", headers=headers, json={"member_id": member_id})
    assert seen.status_code == 200, seen.text
    me = client.get("/api/me", headers=headers).json()
    assert me.get("preview_as") == member_id
    assert int((me.get("switches") or {}).get("bills") or 0) == 0
    back = client.post("/api/members/see", headers=headers, json={"member_id": ""})
    assert back.status_code == 200, back.text
    again = client.get("/api/me", headers=headers).json()
    assert again.get("preview_as") == ""


def _pack_rekey(client, headers, biz, remove_id):
    db = client.app.state.box.db
    records = []
    for row in db.records(biz):
        records.append({
            "id": row["id"],
            "base_rev": int(row["rev"]),
            "iv": row["iv"],
            "ciphertext": row["ciphertext"],
            "secret_iv": row["secret_iv"] if "secret_iv" in row.keys() else "",
            "secret_ciphertext": row["secret_ciphertext"] if "secret_ciphertext" in row.keys() else "",
        })
    messages = []
    for row in db.messages(biz):
        messages.append({
            "id": row["id"],
            "iv": row["iv"] or "",
            "ciphertext": row["ciphertext"] or "",
            "copy_iv": row["copy_iv"] if "copy_iv" in row.keys() else "",
            "copy_cipher": row["copy_cipher"] if "copy_cipher" in row.keys() else "",
            "base_rev": int(row["rev"] or 1),
        })
    activity = []
    for row in db.iter_activity(biz):
        activity.append({
            "id": int(row["id"]),
            "details_iv": row["details_iv"] or "",
            "details_ct": row["details_ct"] or "",
        })
    wraps = []
    for person in client.get("/api/team", headers=headers).json()["members"]:
        if person.get("status") in {"Removed", "Declined"}:
            continue
        if remove_id and person.get("id") == remove_id:
            continue
        if not str(person.get("public_key") or "").strip():
            continue
        wraps.append({
            "member_id": person["id"],
            "wrapped_bdk": "B" * 24,
            "bdk_sealer": str(person.get("public_key") or ""),
        })
    body = {
        "payment_pin": _pin(),
        "records": records,
        "messages": messages,
        "activity": activity,
        "wraps": wraps,
    }
    if remove_id:
        body["remove_member_id"] = remove_id
    return client.post("/api/rekey", headers=headers, json=body)


def test_two_removals_stay_until_each_rekey(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    hr_id, hr_headers, _hr = _person(client, headers, biz, fresh=True)
    one_id, _one_headers, _one = _person(client, headers, biz, fresh=True)
    two_id, _two_headers, _two = _person(client, headers, biz, fresh=True)
    given = _switches(client, headers, hr_id, switches={"hr": 1}, hr_may=["contacts"])
    assert given.status_code == 200, given.text
    first = client.post(
        f"/api/members/{one_id}/lockout", headers=hr_headers, json={"payment_pin": _pin()},
    )
    assert first.status_code == 200, first.text
    second = client.post(
        f"/api/members/{two_id}/lockout", headers=hr_headers, json={"payment_pin": _pin()},
    )
    assert second.status_code == 200, second.text
    due = client.get("/api/team", headers=headers).json()["rekey_due"]
    assert due.split(",") == [one_id, two_id]
    bad = client.post("/api/rekey", headers=headers, json={
        "payment_pin": _pin(),
        "remove_member_id": one_id,
        "records": [],
        "messages": [],
        "activity": [],
        "wraps": [1],
    })
    assert bad.status_code != 200
    assert client.get("/api/team", headers=headers).json()["rekey_due"] == due
    done = _pack_rekey(client, headers, biz, one_id)
    assert done.status_code == 200, done.text
    assert client.get("/api/team", headers=headers).json()["rekey_due"] == two_id
    left = _pack_rekey(client, headers, biz, "")
    assert left.status_code == 200, left.text
    assert client.get("/api/team", headers=headers).json()["rekey_due"] == two_id


def test_the_page_asks_for_the_key_and_the_way_back():
    app = (ROOT / "static/js/app.js").read_text()
    view = (ROOT / "static/js/view.js").read_text()
    page = (ROOT / "static/js/permits.js").read_text()
    start = app.index("async function finishDueRekey")
    assert start > 0
    nxt = app.index("\nasync function ", start + 10)
    assert "turnKeys(" in app[start:nxt]
    desk = app.index("async function openDesk")
    desk_end = app.index("\nasync function ", desk + 10)
    assert "finishDueRekey()" in app[desk:desk_end]
    save = app.index("async function saveSwitches")
    save_end = app.index("\nasync function ", save + 10)
    chunk = app[save:save_end]
    assert "switchPayload(" in chunk
    assert "starting" not in chunk
    assert "shareOneDrawer(" in chunk
    line = page.index("export function seeAsLine")
    line_end = page.index("\nfunction ", line + 10)
    body = page[line:line_end]
    assert 'data-action="see-as"' in body
    assert "data-id" not in body
    assert "seeAsLine(s.me, s.team)" in view
    assert "permits.js" not in (ROOT / "static/sw.js").read_text()
