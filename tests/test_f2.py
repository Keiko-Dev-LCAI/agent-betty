"""Drawers hide their names. A person who cannot open one learns nothing about it."""

import base64

from eth_account import Account

import backup
import server
import succession
from tests.test_api import _accept, _agree_and_pin, _invite_approver, _share_vault, _sign_in
from tests.test_f1 import IV, OTHER, WRAP, _card, _open, _rekey, _start, _wrap
from tests.test_request_walk import walk

NAME_IV = base64.b64encode(b"iviviviviviv").decode()
NAME_CT = base64.b64encode(b"name-cipher-one!!").decode()
NAME_CT_2 = base64.b64encode(b"name-cipher-two!!").decode()


def _bad_pin():
    pin = _agree_and_pin.__defaults__[0]
    flip = "0" if pin[:1] != "0" else "1"
    return flip + pin[1:]


def _drawer(client, headers, drawer_id, name_ct=NAME_CT):
    return client.post("/api/drawers", headers=headers, json={
        "id": drawer_id,
        "name_iv": NAME_IV,
        "name_ct": name_ct,
        "wraps": [_wrap()],
    })


def _paper(client, headers, paper_id, drawer_id):
    started = _start(client, headers, paper_id, drawer_id=drawer_id)
    assert started.status_code == 200, started.text
    assert _card(client, headers, paper_id).status_code == 200
    done = client.post(f"/api/papers/{paper_id}/finish", headers=headers, json={})
    assert done.status_code == 200, done.text


def _approver(client, headers, biz):
    other = Account.create()
    invited = _invite_approver(client, headers, other.address)
    _accept(client, other, biz)
    _share_vault(client, headers, invited["id"])
    _person, aheaders = _sign_in(client, other, biz)
    _agree_and_pin(client, aheaders)
    saved = client.post("/api/keys", headers=aheaders, json={
        "public_key": "A" * 48,
        "wrapped_private": "W" * 24,
    })
    assert saved.status_code == 200, saved.text
    return invited["id"], aheaders


def _access(client, headers, drawer_id, **extra):
    body = {
        "payment_pin": _agree_and_pin.__defaults__[0],
        "mode": "look",
        "everyone": False,
        "people": [],
        "wraps": [_wrap()],
        "paper_wraps": [],
    }
    body.update(extra)
    return client.post(f"/api/drawers/{drawer_id}/access", headers=headers, json=body)


def _grant(client, headers, drawer_id, people, mode, paper_id, everyone=False):
    wraps = [_wrap()]
    for person in people:
        wraps.append({"holder": person, "iv": IV, "wrapped": OTHER})
    paper_wraps = []
    if paper_id:
        paper_wraps.append({"paper_id": paper_id, "holder": "owner", "iv": IV, "wrapped": WRAP})
    return _access(
        client, headers, drawer_id,
        mode=mode, everyone=everyone, people=[] if everyone else list(people),
        wraps=wraps, paper_wraps=paper_wraps,
    )


def _stored(client, biz, drawer_id):
    db = client.app.state.box.db
    rows = db.conn.execute(
        "SELECT holder, wrapped FROM drawer_wraps WHERE business_id=? AND drawer_id=? ORDER BY holder",
        (biz, drawer_id),
    ).fetchall()
    return [(row["holder"], bytes(row["wrapped"])) for row in rows]


def _hold(client, biz, wallet, seconds):
    client.app.state.box.db.write_clock(biz, {
        "phase": "normal",
        "seen_at": "",
        "last_tick": "",
        "run_seconds": 0,
        "open_seconds": 0,
        "hold_seconds": seconds,
        "told": [],
        "taken": True,
        "taken_wallet": wallet,
    })


def _drawer_rows(client, headers, action, target):
    listed = client.get("/api/activity", headers=headers)
    assert listed.status_code == 200, listed.text
    return [
        row for row in listed.json()["entries"]
        if row.get("action") == action and row.get("target") == target
    ]


def test_drawers_stay_hidden_until_the_owner_opens_one(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    assert walk(client.app.routes) == []
    empty = client.get("/api/drawers", headers=headers)
    assert empty.status_code == 200, empty.text
    assert empty.json()["drawers"] == []
    made = _drawer(client, headers, "taxes")
    assert made.status_code == 200, made.text
    listed = client.get("/api/drawers", headers=headers).json()["drawers"]
    assert [row["id"] for row in listed] == ["taxes"]
    assert listed[0]["name_ct"] == NAME_CT
    assert listed[0]["mode"] == "look"
    assert listed[0]["everyone"] is False
    assert "Taxes" not in client.get("/api/drawers", headers=headers).text
    member_id, aheaders = _approver(client, headers, biz)
    hidden = client.get("/api/drawers", headers=aheaders)
    assert hidden.status_code == 200, hidden.text
    assert hidden.json()["drawers"] == []
    _paper(client, headers, "paper00f2", "taxes")
    assert client.get("/api/papers", headers=aheaders).json()["papers"] == []
    closed = client.get("/api/papers/paper00f2/content?piece=content&n=0", headers=aheaders)
    assert closed.status_code == 404
    assert closed.json()["detail"] == "That paper is not in this company."
    blocked = client.post("/api/papers", headers=aheaders, json={
        "id": "paper00f3", "drawer_id": "taxes", "size": 0, "kind": "file", "wraps": [_wrap()],
    })
    assert blocked.status_code == 404
    assert client.get("/api/papers/usage", headers=aheaders).status_code == 403
    assert client.get("/api/drawers/taxes/keys", headers=aheaders).status_code == 403
    owner_papers = client.get("/api/papers", headers=headers).json()["papers"]
    assert [row["id"] for row in owner_papers] == ["paper00f2"]
    refused = client.post("/api/drawers", headers=aheaders, json={
        "id": "leases", "name_iv": NAME_IV, "name_ct": NAME_CT, "wraps": [_wrap()],
    })
    assert refused.status_code == 403
    assert member_id


def test_access_needs_the_pin_and_every_paper(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    assert _drawer(client, headers, "taxes").status_code == 200
    _paper(client, headers, "paper00f2", "taxes")
    member_id, aheaders = _approver(client, headers, biz)
    before = _stored(client, biz, "taxes")
    missing = _access(client, headers, "taxes", payment_pin="", paper_wraps=[
        {"paper_id": "paper00f2", "holder": "owner", "iv": IV, "wrapped": WRAP},
    ])
    assert missing.status_code == 400
    assert missing.json()["detail"] == "Enter your payment PIN."
    wrong = _access(client, headers, "taxes", payment_pin=_bad_pin(), paper_wraps=[
        {"paper_id": "paper00f2", "holder": "owner", "iv": IV, "wrapped": WRAP},
    ])
    assert wrong.status_code == 403
    short = _access(client, headers, "taxes", paper_wraps=[])
    assert short.status_code == 400
    assert short.json()["detail"] == "Seal every paper in this drawer."
    assert _stored(client, biz, "taxes") == before
    extra = _access(client, headers, "taxes", paper_wraps=[
        {"paper_id": "paper00f2", "holder": "owner", "iv": IV, "wrapped": WRAP},
        {"paper_id": "paper00zz", "holder": "owner", "iv": IV, "wrapped": WRAP},
    ])
    assert extra.status_code == 400
    assert extra.json()["detail"] == "That paper is not in this drawer."
    assert _stored(client, biz, "taxes") == before
    assert _drawer_rows(client, aheaders, "drawer_access", "taxes") == []
    opened = _grant(client, headers, "taxes", [member_id], "look", "paper00f2")
    assert opened.status_code == 200, opened.text
    assert _drawer_rows(client, headers, "drawer_access", "taxes")
    seen = client.get("/api/drawers", headers=aheaders).json()["drawers"]
    assert [row["id"] for row in seen] == ["taxes"]
    assert seen[0]["name_ct"] == NAME_CT
    assert "Taxes" not in client.get("/api/drawers", headers=aheaders).text
    assert [row["id"] for row in client.get("/api/papers", headers=aheaders).json()["papers"]] == ["paper00f2"]
    assert _drawer_rows(client, aheaders, "drawer_access", "taxes")
    look_add = client.post("/api/papers", headers=aheaders, json={
        "id": "paper00f3", "drawer_id": "taxes", "size": 0, "kind": "file", "wraps": [_wrap()],
    })
    assert look_add.status_code == 404
    widened = _grant(client, headers, "taxes", [member_id], "add", "paper00f2")
    assert widened.status_code == 200, widened.text
    added = client.post("/api/papers", headers=aheaders, json={
        "id": "paper00f3", "drawer_id": "taxes", "size": 0, "kind": "file", "wraps": [_wrap()],
    })
    assert added.status_code == 200, added.text
    # paper00f3 is open, so the next access must seal it too.
    only_owner = _access(client, headers, "taxes", everyone=True, people=[], wraps=[_wrap()], paper_wraps=[
        {"paper_id": "paper00f2", "holder": "owner", "iv": IV, "wrapped": WRAP},
        {"paper_id": "paper00f3", "holder": "owner", "iv": IV, "wrapped": WRAP},
    ])
    assert only_owner.status_code == 400
    assert only_owner.json()["detail"] == "Seal this drawer for everyone on the team."
    shared = _grant(client, headers, "taxes", [member_id], "look", "")
    # _grant with empty paper_id sends no paper wraps. Both papers must be named.
    assert shared.status_code == 400
    both = _access(
        client, headers, "taxes", everyone=True, people=[], mode="look",
        wraps=[_wrap(), {"holder": member_id, "iv": IV, "wrapped": OTHER}],
        paper_wraps=[
            {"paper_id": "paper00f2", "holder": "drawer", "iv": IV, "wrapped": WRAP},
            {"paper_id": "paper00f3", "holder": "drawer", "iv": IV, "wrapped": OTHER},
        ],
    )
    assert both.status_code == 200, both.text


def test_rekey_does_not_wipe_drawer_keys(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    assert _drawer(client, headers, "taxes").status_code == 200
    assert _drawer(client, headers, "leases", NAME_CT_2).status_code == 200
    taxes = _stored(client, biz, "taxes")
    leases = _stored(client, biz, "leases")
    skipped = _rekey(client, headers, biz)
    assert skipped.status_code == 200, skipped.text
    assert _stored(client, biz, "taxes") == taxes
    assert _stored(client, biz, "leases") == leases
    empty = _rekey(client, headers, biz, drawer_wraps=[])
    assert empty.status_code == 200, empty.text
    assert _stored(client, biz, "taxes") == taxes
    replaced = _rekey(client, headers, biz, drawer_wraps=[{
        "drawer_id": "taxes", "holder": "owner", "iv": IV, "wrapped": OTHER,
    }])
    assert replaced.status_code == 200, replaced.text
    assert _stored(client, biz, "taxes") != taxes
    assert _stored(client, biz, "leases") == leases


def test_a_new_owner_cannot_take_a_drawer_away_during_the_hold(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    me = client.get("/api/me", headers=headers).json()
    assert _drawer(client, headers, "taxes").status_code == 200
    _paper(client, headers, "paper00f2", "taxes")
    member_id, _aheaders = _approver(client, headers, biz)
    assert _grant(client, headers, "taxes", [member_id], "look", "paper00f2").status_code == 200
    _hold(client, biz, me["wallet"], 0)
    held_paper = client.request(
        "DELETE", "/api/papers/paper00f2", headers=headers,
        json={"payment_pin": _agree_and_pin.__defaults__[0]},
    )
    assert held_paper.status_code == 403
    assert held_paper.json()["detail"].startswith("You can do this on ")
    held_drawer = client.delete("/api/drawers/taxes", headers=headers)
    assert held_drawer.status_code == 403
    held_shrink = _access(client, headers, "taxes", mode="look", people=[], wraps=[_wrap()], paper_wraps=[
        {"paper_id": "paper00f2", "holder": "owner", "iv": IV, "wrapped": WRAP},
    ])
    assert held_shrink.status_code == 403
    wider = _grant(client, headers, "taxes", [member_id], "add", "paper00f2")
    assert wider.status_code == 200, wider.text
    _hold(client, biz, me["wallet"], succession.WARN_DAYS * 86400)
    shrunk = _access(client, headers, "taxes", mode="look", people=[], wraps=[_wrap()], paper_wraps=[
        {"paper_id": "paper00f2", "holder": "owner", "iv": IV, "wrapped": WRAP},
    ])
    assert shrunk.status_code == 200, shrunk.text
    gone = client.request(
        "DELETE", "/api/papers/paper00f2", headers=headers,
        json={"payment_pin": _agree_and_pin.__defaults__[0]},
    )
    assert gone.status_code == 200, gone.text
    removed = client.delete("/api/drawers/taxes", headers=headers)
    assert removed.status_code == 200, removed.text


def test_a_drawer_with_a_paper_stays(monkeypatch, tmp_path):
    client, headers, _biz = _open(monkeypatch, tmp_path)
    assert _drawer(client, headers, "taxes").status_code == 200
    _paper(client, headers, "paper00f2", "taxes")
    refused = client.delete("/api/drawers/taxes", headers=headers)
    assert refused.status_code == 400
    assert refused.json()["detail"] == "Move the papers out of this drawer first."
    assert [row["id"] for row in client.get("/api/papers", headers=headers).json()["papers"]] == ["paper00f2"]


def test_rename_and_order_do_not_ask_for_a_pin(monkeypatch, tmp_path):
    client, headers, _biz = _open(monkeypatch, tmp_path)
    assert _drawer(client, headers, "leases", NAME_CT).status_code == 200
    assert _drawer(client, headers, "taxes", NAME_CT_2).status_code == 200
    renamed = client.put("/api/drawers/taxes", headers=headers, json={
        "name_iv": NAME_IV, "name_ct": NAME_CT,
    })
    assert renamed.status_code == 200, renamed.text
    ordered = client.post("/api/drawers/order", headers=headers, json={"ids": ["taxes", "leases"]})
    assert ordered.status_code == 200, ordered.text
    listed = client.get("/api/drawers", headers=headers).json()["drawers"]
    assert [row["id"] for row in listed] == ["taxes", "leases"]
    assert listed[0]["name_ct"] == NAME_CT
    added = _drawer(client, headers, "otherbox")
    assert added.status_code == 200, added.text
    empty = client.delete("/api/drawers/otherbox", headers=headers)
    assert empty.status_code == 200, empty.text


def test_a_backup_without_drawers_leaves_them_in_place(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    me = client.get("/api/me", headers=headers).json()
    assert _drawer(client, headers, "taxes").status_code == 200
    box = client.app.state.box
    snap = server._backup_snapshot(box, biz)
    assert snap["drawers"][0]["name_ct"] == NAME_CT
    assert "Taxes" not in snap["drawers"][0]["name_ct"]
    raw = backup.build_zip(snap, "20261225-5", box.secret, company_id=biz, mode=box.mode)
    parsed = backup.read_zip(raw, secret=box.secret, kinds=server.KINDS, company_id=biz)
    assert parsed["drawers"][0]["id"] == "taxes"
    assert parsed["drawers"][0]["name_ct"] == NAME_CT
    bare = dict(snap)
    del bare["drawers"]
    raw_old = backup.build_zip(bare, "20261225-5", box.secret, company_id=biz, mode=box.mode)
    parsed_old = backup.read_zip(raw_old, secret=box.secret, kinds=server.KINDS, company_id=biz)
    assert "drawers" not in parsed_old
    box.db.restore_company(biz, me["wallet"], parsed_old, kinds=server.KINDS)
    kept = client.get("/api/drawers", headers=headers).json()["drawers"]
    assert [row["id"] for row in kept] == ["taxes"]
    assert kept[0]["name_ct"] == NAME_CT
    box.db.restore_company(biz, me["wallet"], {"papers": []}, kinds=server.KINDS)
    still = client.get("/api/drawers", headers=headers).json()["drawers"]
    assert [row["id"] for row in still] == ["taxes"]
