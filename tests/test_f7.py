"""Each person has their own switches. An old Approver keeps today's path."""

from pathlib import Path

import pytest
from eth_account import Account
from fastapi import HTTPException

import machines
import permits
import rolegate
from tests.test_api import _accept, _agree_and_pin, _fresh, _share_vault, _sign_in
from tests.test_f1 import _open
from tests.test_f2 import _approver
from tests.test_request_walk import walk

ROOT = Path(__file__).resolve().parents[1]
IV = "iviviviviviviviv"
CARD = "Y2lwaGVydGV4dA=="


def _pin():
    return _agree_and_pin.__defaults__[0]


def _bad_pin():
    pin = _pin()
    flip = "0" if pin[:1] != "0" else "1"
    return flip + pin[1:]


def _person(client, headers, biz, *, fresh=False):
    other = Account.create()
    body = {"wallet": other.address, "payment_pin": _pin()}
    if fresh:
        body["fresh"] = True
    invited = client.post("/api/members/invite", headers=headers, json=body)
    assert invited.status_code == 200, invited.text
    member_id = invited.json()["id"]
    _accept(client, other, biz)
    _share_vault(client, headers, member_id)
    _who, aheaders = _sign_in(client, other, biz)
    _agree_and_pin(client, aheaders)
    return member_id, aheaders, other


def _row(client, headers, wallet):
    people = client.get("/api/team", headers=headers).json()["members"]
    return next(person for person in people if person["wallet"] == wallet.lower())


def _switches(client, headers, member_id, **extra):
    body = {"payment_pin": _pin()}
    body.update(extra)
    return client.post(f"/api/members/{member_id}/switches", headers=headers, json=body)


def _record(client, headers, kind, rec_id, **extra):
    body = {"kind": kind, "id": rec_id, "iv": IV, "ciphertext": CARD}
    body.update(extra)
    return client.post("/api/records", headers=headers, json=body)


def _alerts(client, headers, rule):
    rows = client.get("/api/alerts/security", headers=headers).json()["alerts"]
    return [row for row in rows if row.get("rule") == rule]


def test_unknown_kind_is_closed():
    assert rolegate.listed_for("approver", "vendor", "") is True
    assert rolegate.listed_for("approver", "login", "") is True
    assert rolegate.listed_for("approver", "event", "") is True
    assert rolegate.listed_for("approver", "note", "") is False
    assert rolegate.listed_for("owner", "note", "") is True
    assert rolegate.listed_for("approver", "helper", "") is False
    assert rolegate.listed_for("approver", "connection", "") is False
    assert rolegate.listed_for("approver", "helper_job", "") is False
    assert rolegate.listed_for("approver", "meeting", "") is False
    assert rolegate.listed_for("owner", "made-up", "") is False
    assert rolegate.listed_for("approver", "made-up", "") is False
    owner = {"role": "owner", "switch_mode": 0, "switches": {}}
    closed = {"role": "approver", "switch_mode": 1, "switches": {}}
    assert permits.see_kind(owner, "helper") is True
    assert permits.see_kind(closed, "helper") is False
    assert permits.see_kind(closed, "made-up") is False
    assert permits.route_of("GET", "/api/not-a-route") == "closed"
    assert "permits.js" not in (ROOT / "static" / "sw.js").read_text(encoding="utf-8")


def test_draft_is_a_state_only_the_owner_confirms():
    assert machines.move_bill("Draft", "Unpaid", role="owner") == "Unpaid"
    with pytest.raises(machines.MachineRefuse):
        machines.move_bill("Draft", "Approved, waiting for Betty", role="owner")
    with pytest.raises(machines.MachineRefuse):
        machines.move_bill("Draft", "Unpaid", role="approver")
    assert machines.move_bill("Draft", "Cancelled", role="owner") == "Cancelled"
    with pytest.raises(machines.MachineRefuse):
        machines.move_bill("Draft", "Cancelled", role="approver", may_throw=False)
    assert machines.move_bill("Draft", "Cancelled", role="approver", may_throw=True) == "Cancelled"


def test_old_approver_keeps_today(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    hidden = client.post("/api/settings/customize", headers=headers, json={
        "payment_pin": _pin(),
        "approver_limit_cents": "",
        "two_approval_cents": "",
        "menu": {"logins": False, "team": False},
    })
    assert hidden.status_code == 200, hidden.text
    made = _record(client, headers, "login", "f7-old-login", payment_pin=_pin())
    assert made.status_code == 200, made.text
    member_id, aheaders = _approver(client, headers, biz)
    me = client.get("/api/me", headers=aheaders)
    assert me.status_code == 200, me.text
    assert int(me.json().get("switch_mode") or 0) == 0
    assert me.json()["menu"]["logins"] is False
    assert me.json()["menu"]["team"] is False
    assert me.json()["approver_contacts"] is False
    assert client.get("/api/records", headers=aheaders).status_code == 200
    assert client.get("/api/team", headers=aheaders).status_code == 200
    assert client.get("/api/desk", headers=aheaders).status_code == 200
    assert client.get("/api/drawers", headers=aheaders).status_code == 200
    logins = client.get("/api/records?kind=login", headers=aheaders)
    assert logins.status_code == 200, logins.text
    assert logins.json()["records"][0]["id"] == "f7-old-login"
    customize = client.post("/api/settings/customize", headers=aheaders, json={
        "payment_pin": _pin(),
        "approver_limit_cents": "",
        "two_approval_cents": "",
        "menu": {},
    })
    assert customize.status_code == 403
    invite = client.post("/api/members/invite", headers=aheaders, json={
        "wallet": Account.create().address, "payment_pin": _pin(),
    })
    assert invite.status_code == 403
    assert invite.json()["detail"] == "Not allowed"
    contact = _record(client, aheaders, "contact", "f7-old-contact")
    assert contact.status_code == 403
    assert contact.json()["detail"] == "Owner only"
    opened = client.post("/api/settings/contacts", headers=headers, json={"on": True})
    assert opened.status_code == 200, opened.text
    edited = _record(client, aheaders, "contact", "f7-old-contact")
    assert edited.status_code == 200, edited.text
    assert client.get("/api/me", headers=aheaders).json()["approver_contacts"] is True
    assert member_id


def test_a_new_person_starts_with_every_switch_off(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    made = _record(client, headers, "login", "f7-new-login", payment_pin=_pin())
    assert made.status_code == 200, made.text
    member_id, aheaders, person = _person(client, headers, biz, fresh=True)
    me = client.get("/api/me", headers=aheaders).json()
    assert int(me["switch_mode"]) == 1
    assert all(not permits.may(me, key) for key in permits.SWITCHES)
    listed = client.get("/api/records?kind=login", headers=aheaders)
    assert listed.status_code == 200, listed.text
    assert listed.json()["records"] == []
    blocked = _record(client, aheaders, "bill", "f7-new-bill", draft=True, file_name="scan.pdf")
    assert blocked.status_code == 403
    assert blocked.json()["detail"] == "Owner only"
    saved = _switches(client, headers, member_id, switches={"drafts": 1})
    assert saved.status_code == 200, saved.text
    draft = _record(client, aheaders, "bill", "f7-new-bill", draft=True, file_name="scan.pdf")
    assert draft.status_code == 200, draft.text
    rows = client.get("/api/records?kind=bill", headers=aheaders).json()["records"]
    assert rows[0]["id"] == "f7-new-bill"
    assert rows[0]["draft"] is True
    assert rows[0]["file_name"] == "scan.pdf"
    assert rows[0]["added_by"] == person.address.lower()
    note = _alerts(client, headers, "team_change")
    assert any(row["message"] == "What a person can do was changed." for row in note)
    log = client.get("/api/activity", headers=headers).json()["entries"]
    assert any(row["action"] == "switch_change" and row["target"] == member_id for row in log)


def test_pay_rules_and_the_lowest_limit(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    limited = client.post("/api/settings/customize", headers=headers, json={
        "payment_pin": _pin(),
        "approver_limit_cents": 5000,
        "two_approval_cents": "",
        "menu": {},
    })
    assert limited.status_code == 200, limited.text
    member_id, aheaders, _person_account = _person(client, headers, biz, fresh=True)
    pay_only = _switches(client, headers, member_id, switches={"pay": 1})
    assert pay_only.status_code == 400
    assert pay_only.json()["detail"] == "Pay needs approval and seeing bills."
    above = _switches(client, headers, member_id, starting="approver", limit_cents=8000)
    assert above.status_code == 400
    assert above.json()["detail"] == "That limit is above the company limit."
    saved = _switches(client, headers, member_id, starting="approver", limit_cents=2000)
    assert saved.status_code == 200, saved.text
    me = client.get("/api/me", headers=aheaders).json()
    assert me["switches"]["pay"] == 1
    assert me["switches"]["approve"] == 1
    assert me["switches"]["bills"] == 1
    assert me["switches"]["drafts"] == 0
    assert me["limit_cents"] == 2000
    assert "taxes" not in me["switches"]
    import server
    viewed = {
        "id": member_id,
        "role": "approver",
        "business_id": biz,
        "wallet": me["wallet"],
        "preview_member": "",
        "switch_mode": 1,
    }
    with pytest.raises(HTTPException) as caught:
        server._guard_approver_limit(client.app.state.box, viewed, 3000)
    assert caught.value.status_code == 403
    assert caught.value.detail == "That bill is over your approval limit."
    server._guard_approver_limit(client.app.state.box, viewed, 2000)
    assert permits.lowest_cap(5000, 2000) == 2000
    assert permits.lowest_cap(5000, None) == 5000


def test_hr_waits_for_the_owner_and_cannot_widen_itself(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    owner_id = client.get("/api/me", headers=headers).json()["member_id"]
    hr_id, hr_headers, _hr = _person(client, headers, biz, fresh=True)
    other_hr, _other_headers, _other = _person(client, headers, biz, fresh=True)
    helper_id, helper_headers, helper = _person(client, headers, biz, fresh=True)
    given = _switches(client, headers, hr_id, switches={"hr": 1, "contacts": 1, "calendar": 1}, hr_may=[
        "contacts", "calendar", "bills", "approve", "drafts", "hr",
    ])
    assert given.status_code == 200, given.text
    second = _switches(client, headers, other_hr, switches={"hr": 1}, hr_may=["contacts"])
    assert second.status_code == 200, second.text
    self_edit = _switches(client, hr_headers, hr_id, switches={"bills": 1})
    assert self_edit.status_code == 400
    assert self_edit.json()["detail"] == "You can't change your own switches."
    other_edit = _switches(client, hr_headers, other_hr, switches={"contacts": 1})
    assert other_edit.status_code == 400
    assert other_edit.json()["detail"] == "You can't change that person."
    owner_edit = _switches(client, hr_headers, owner_id, switches={"hr": 0})
    assert owner_edit.status_code == 400
    assert owner_edit.json()["detail"] == "An Owner is changed only by an Owner."
    give_hr = _switches(client, hr_headers, helper_id, switches={"hr": 1})
    assert give_hr.status_code == 400
    assert give_hr.json()["detail"] == "Only an Owner can turn on managing people."
    off_list = _switches(client, hr_headers, helper_id, switches={"bank": 1})
    assert off_list.status_code == 400
    assert off_list.json()["detail"] == "That is not on your list."
    big_set = _switches(client, hr_headers, helper_id, starting="bookkeeper")
    assert big_set.status_code == 400
    assert big_set.json()["detail"] == "That starting set is more than you can give."
    waiting = _switches(client, hr_headers, helper_id, switches={"bills": 1, "approve": 1})
    assert waiting.status_code == 200, waiting.text
    row = _row(client, headers, helper.address)
    assert row["switches"]["bills"] == 1
    assert row["switches"]["approve"] == 2
    assert "approve" in row["waiting"]
    looked = client.get("/api/autoapprove", headers=helper_headers)
    assert looked.status_code == 403
    yes = client.post(f"/api/members/{helper_id}/switches/yes", headers=headers, json={"payment_pin": _pin()})
    assert yes.status_code == 200, yes.text
    opened = client.get("/api/autoapprove", headers=helper_headers)
    assert opened.status_code == 200, opened.text
    assert "approve" not in _row(client, headers, helper.address)["waiting"]
    raised = _switches(client, hr_headers, helper_id, limit_cents=100)
    assert raised.status_code == 400
    assert raised.json()["detail"] == "You can't raise a limit."
    guest = Account.create()
    invited = client.post("/api/members/invite", headers=hr_headers, json={
        "wallet": guest.address, "payment_pin": _pin(),
    })
    assert invited.status_code == 200, invited.text
    assert _row(client, headers, guest.address)["switch_mode"] == 1
    as_owner = client.post("/api/members/invite", headers=hr_headers, json={
        "wallet": Account.create().address, "role": "owner", "payment_pin": _pin(),
    })
    assert as_owner.status_code == 403
    assert as_owner.json()["detail"] == "Not allowed"
    lost = _switches(client, headers, hr_id, switches={"hr": 0})
    assert lost.status_code == 200, lost.text
    assert _row(client, headers, guest.address)["status"] == "Declined"
    owner_lock = client.post(f"/api/members/{helper_id}/lockout", headers=headers, json={})
    assert owner_lock.status_code == 403
    assert owner_lock.json()["detail"] == "Not allowed"
    self_lock = client.post(f"/api/members/{other_hr}/lockout", headers=_other_headers, json={"payment_pin": _pin()})
    assert self_lock.status_code == 400
    assert self_lock.json()["detail"] == "You can't change your own switches."
    blocked_owner = client.post(f"/api/members/{owner_id}/lockout", headers=_other_headers, json={"payment_pin": _pin()})
    assert blocked_owner.status_code == 403
    assert blocked_owner.json()["detail"] == "You can't change that person."
    removed = client.post(f"/api/members/{helper_id}/lockout", headers=_other_headers, json={"payment_pin": _pin()})
    assert removed.status_code == 200, removed.text
    assert _row(client, headers, helper.address)["status"] == "Removed"
    assert client.get("/api/team", headers=headers).json()["rekey_due"] == helper_id
    locked = client.get("/api/me", headers=helper_headers)
    assert locked.status_code == 403
    assert locked.json()["detail"] == "removed"
    log = client.get("/api/activity", headers=headers).json()["entries"]
    assert any(row["action"] == "lockout" and row["target"] == helper_id for row in log)


def test_a_draft_stays_out_until_the_owner_confirms(monkeypatch, tmp_path):
    from tests.termseal import digest

    client, headers, biz = _open(monkeypatch, tmp_path)
    member_id, aheaders, person = _person(client, headers, biz, fresh=True)
    stranger_id, stranger_headers, _stranger = _person(client, headers, biz, fresh=True)
    saved = _switches(client, headers, member_id, switches={"drafts": 1})
    assert saved.status_code == 200, saved.text
    _switches(client, headers, stranger_id, switches={"drafts": 1})
    first = _record(
        client, headers, "bill", "f7-real-bill",
        amount_cents=1200, vendor_id="vendor-1",
        terms_digest=digest("Sample Vendor", "INV-9", "https://pay.example.test/bill"),
    )
    assert first.status_code == 200, first.text
    before = _alerts(client, headers, "duplicate")
    draft = _record(client, aheaders, "bill", "f7-draft-bill", draft=True, file_name="scan.pdf")
    assert draft.status_code == 200, draft.text
    assert _alerts(client, headers, "duplicate") == before
    own = client.get("/api/records?kind=bill", headers=aheaders).json()["records"]
    assert [row["id"] for row in own] == ["f7-draft-bill"]
    other = client.get("/api/records?kind=bill", headers=stranger_headers).json()["records"]
    assert other == []
    acted = client.post("/api/bills/f7-draft-bill/act", headers=headers, json={
        "action": "approve", "payment_pin": _pin(), "base_rev": 1, "amount_cents": 1200,
    })
    assert acted.status_code == 400
    assert acted.json()["detail"] == "Confirm this draft first."
    auto = client.post("/api/bills/f7-draft-bill/auto", headers=headers, json={"payment_pin": _pin()})
    assert auto.status_code == 400
    assert auto.json()["detail"] == "Confirm this draft first."
    started = client.post("/api/runs", headers=headers, json={"bill_id": "f7-draft-bill"})
    assert started.status_code == 400
    assert started.json()["detail"] == "Confirm this draft first."
    refused = client.post("/api/bills/f7-draft-bill/throw", headers=stranger_headers, json={})
    assert refused.status_code == 403
    missing = client.post("/api/bills/f7-draft-bill/confirm", headers=aheaders, json={
        "payment_pin": _pin(), "amount_cents": 1200, "vendor_id": "vendor-1", "invoice_number": "INV-9",
    })
    assert missing.status_code == 403
    confirmed = client.post("/api/bills/f7-draft-bill/confirm", headers=headers, json={
        "payment_pin": _pin(),
        "amount_cents": 1200,
        "vendor_id": "vendor-1",
        "invoice_number": "INV-9",
        "due_date": "2026-12-20",
        "terms_digest": digest("Sample Vendor", "INV-9", "https://pay.example.test/bill"),
    })
    assert confirmed.status_code == 200, confirmed.text
    listed = client.get("/api/records?kind=bill", headers=headers).json()["records"]
    row = next(item for item in listed if item["id"] == "f7-draft-bill")
    assert row.get("draft") is not True
    assert _alerts(client, headers, "duplicate")
    again = _record(client, aheaders, "bill", "f7-throw-bill", draft=True, file_name="other.pdf")
    assert again.status_code == 200, again.text
    thrown = client.post("/api/bills/f7-throw-bill/throw", headers=aheaders, json={})
    assert thrown.status_code == 200, thrown.text
    left = client.get("/api/records?kind=bill", headers=headers).json()["records"]
    assert all(item["id"] != "f7-throw-bill" for item in left)
    assert person


def test_see_as_and_undo_put_the_old_path_back(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    legacy_id, legacy_headers = _approver(client, headers, biz)
    fresh_id, fresh_headers, _fresh_account = _person(client, headers, biz, fresh=True)
    made = _record(client, headers, "login", "f7-see-login", payment_pin=_pin())
    assert made.status_code == 200, made.text
    seen = client.post("/api/members/see", headers=headers, json={"member_id": fresh_id})
    assert seen.status_code == 200, seen.text
    me = client.get("/api/me", headers=headers).json()
    assert me["effective_role"] == "reader"
    assert me["preview_as"] == fresh_id
    hidden = client.get("/api/records?kind=login", headers=headers)
    assert hidden.json()["records"] == []
    classic = client.post("/api/members/see", headers=headers, json={"member_id": legacy_id})
    assert classic.status_code == 200, classic.text
    assert client.get("/api/me", headers=headers).json()["effective_role"] == "approver"
    shown = client.get("/api/records?kind=login", headers=headers)
    assert shown.json()["records"][0]["id"] == "f7-see-login"
    cleared = client.post("/api/members/see", headers=headers, json={"member_id": ""})
    assert cleared.status_code == 200, cleared.text
    assert client.get("/api/me", headers=headers).json()["preview_as"] == ""
    wrong = _switches(client, headers, legacy_id, switches={"contacts": 1}, payment_pin=_bad_pin())
    assert wrong.status_code == 403
    assert wrong.json()["detail"] == "Wrong payment PIN."
    blank = client.post(f"/api/members/{legacy_id}/switches", headers=headers, json={"switches": {"contacts": 1}})
    assert blank.status_code == 400
    assert blank.json()["detail"] == "Enter your payment PIN."
    turned = _switches(client, headers, legacy_id, switches={"contacts": 1})
    assert turned.status_code == 200, turned.text
    assert int(client.get("/api/me", headers=legacy_headers).json()["switch_mode"]) == 1
    undo = client.post(f"/api/members/{legacy_id}/switches/undo", headers=headers, json={"payment_pin": _pin()})
    assert undo.status_code == 200, undo.text
    assert int(client.get("/api/me", headers=legacy_headers).json()["switch_mode"]) == 0
    contact = _record(client, legacy_headers, "contact", "f7-undo-contact")
    assert contact.status_code == 403
    fresh_on = _switches(client, headers, fresh_id, switches={"drafts": 1})
    assert fresh_on.status_code == 200, fresh_on.text
    fresh_undo = client.post(f"/api/members/{fresh_id}/switches/undo", headers=headers, json={"payment_pin": _pin()})
    assert fresh_undo.status_code == 200, fresh_undo.text
    back = client.get("/api/me", headers=fresh_headers).json()
    assert int(back["switch_mode"]) == 1
    assert int(back["switches"].get("drafts") or 0) == 0
    nothing = client.post(f"/api/members/{fresh_id}/switches/undo", headers=headers, json={"payment_pin": _pin()})
    assert nothing.status_code == 400
    assert nothing.json()["detail"] == "Nothing to undo."


def test_every_route_is_named(monkeypatch, tmp_path):
    _fresh(monkeypatch, tmp_path)
    import server
    assert walk(server.app.routes) == []
