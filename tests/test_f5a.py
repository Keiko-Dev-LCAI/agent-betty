"""In a hurry points at records. A code stays locked until the PIN."""

import base64
from pathlib import Path

import limits
import server
from tests.test_api import _agree_and_pin
from tests.test_f1 import CARD, CARD_IV, IV, WRAP, _card, _open
from tests.test_f2 import NAME_CT as DRAWER_CT, NAME_IV, _approver, _drawer
from tests.test_request_walk import walk

ROOT = Path(__file__).resolve().parents[1]
PHONE = "call-this-plumber"
CODE = "gate-code-9944"


def _pin():
    return _agree_and_pin.__defaults__[0]


def _bad_pin():
    pin = _pin()
    flip = "0" if pin[:1] != "0" else "1"
    return flip + pin[1:]


def _group(client, headers, group_id="repairs"):
    return client.post("/api/hurry/groups", headers=headers, json={
        "id": group_id,
        "name_iv": NAME_IV,
        "name_ct": DRAWER_CT,
    })


def _ready(client, headers, paper_id, drawer_id):
    from tests.test_f1 import _start
    started = _start(client, headers, paper_id, drawer_id=drawer_id, size=4)
    assert started.status_code == 200, started.text
    assert _card(client, headers, paper_id).status_code == 200
    piece = client.put(
        f"/api/papers/{paper_id}/pieces/content/0",
        headers=headers,
        json={"iv": CARD_IV, "ciphertext": base64.b64encode(b"x" * 20).decode()},
    )
    assert piece.status_code == 200, piece.text
    done = client.post(f"/api/papers/{paper_id}/finish", headers=headers, json={})
    assert done.status_code == 200, done.text


def _code_body(code_id, people=None, wraps=None):
    body = {
        "id": code_id,
        "group_id": "repairs",
        "label_iv": NAME_IV,
        "label_ct": DRAWER_CT,
        "phone_iv": NAME_IV,
        "phone_ct": DRAWER_CT,
        "lock_iv": NAME_IV,
        "lock_ct": WRAP,
        "everyone": False,
        "people": list(people or []),
        "wraps": list(wraps or [{"holder": "owner", "iv": IV, "wrapped": WRAP}]),
    }
    return body


def test_a_pinned_paper_opens_without_the_drawer(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    assert walk(client.app.routes) == []
    assert limits.route_class("GET", "/api/hurry") == "read"
    assert limits.route_class("GET", "/api/codes") == "read"
    assert limits.route_class("POST", "/api/hurry/cards") == "write"
    assert limits.route_class("POST", "/api/codes/code00001/show") == "write"
    assert limits.route_class("DELETE", "/api/hurry/cards/card00001") == "write"
    member, aheaders = _approver(client, headers, biz)
    assert _drawer(client, headers, "taxes").status_code == 200
    _ready(client, headers, "paper00h1", "taxes")
    _ready(client, headers, "paper00h2", "taxes")
    assert _group(client, headers).status_code == 200, client.get("/api/hurry", headers=headers).text
    refused = client.post("/api/hurry/groups", headers=aheaders, json={
        "id": "otherhurry", "name_iv": NAME_IV, "name_ct": DRAWER_CT,
    })
    assert refused.status_code == 403, refused.text
    hidden = client.get("/api/hurry", headers=aheaders)
    assert hidden.status_code == 200, hidden.text
    assert hidden.json()["cards"] == []
    assert PHONE not in hidden.text
    saved = client.post("/api/hurry/cards", headers=headers, json={
        "id": "card000h1",
        "group_id": "repairs",
        "target_kind": "paper",
        "target_id": "paper00h1",
        "everyone": False,
        "people": [member],
    })
    assert saved.status_code == 200, saved.text
    shared = client.get("/api/hurry", headers=aheaders).json()
    assert [row["id"] for row in shared["cards"]] == ["card000h1"]
    assert shared["cards"][0]["target_id"] == "paper00h1"
    assert "Emergency repairs" not in client.get("/api/hurry", headers=aheaders).text
    before = client.get("/api/papers", headers=aheaders).json()["papers"]
    assert before == []
    closed = client.get("/api/papers/paper00h1/content?piece=content&n=0", headers=aheaders)
    assert closed.status_code == 404
    empty = client.post("/api/hurry/cards/card000h1/pin", headers=headers, json={"wraps": []})
    assert empty.status_code == 400
    assert empty.json()["detail"] == "Seal this paper for each person."
    pinned = client.post("/api/hurry/cards/card000h1/pin", headers=headers, json={"wraps": [
        {"holder": member, "iv": IV, "wrapped": WRAP},
    ]})
    assert pinned.status_code == 200, pinned.text
    opened = client.get("/api/papers", headers=aheaders).json()["papers"]
    assert [row["id"] for row in opened] == ["paper00h1"]
    body = client.get("/api/papers/paper00h1/content?piece=content&n=0", headers=aheaders)
    assert body.status_code == 200, body.text
    other = client.get("/api/papers/paper00h2/content?piece=content&n=0", headers=aheaders)
    assert other.status_code == 404
    drawers = client.get("/api/drawers", headers=aheaders).json()["drawers"]
    assert drawers == []
    desk = client.get("/api/desk", headers=aheaders).text
    assert CARD not in desk
    assert PHONE not in desk
    cleared = client.post("/api/hurry/cards/card000h1/pin", headers=headers, json={
        "unpin": True, "wraps": [],
    })
    assert cleared.status_code == 200, cleared.text
    db = client.app.state.box.db
    holders = [
        row["holder"] for row in db.conn.execute(
            "SELECT holder FROM paper_wraps WHERE business_id=? AND paper_id=? ORDER BY holder",
            (biz, "paper00h1"),
        ).fetchall()
    ]
    assert holders == ["owner"]
    gone = client.get("/api/papers/paper00h1/content?piece=content&n=0", headers=aheaders)
    assert gone.status_code == 404
    raw = db.conn.execute("SELECT name_ct FROM hurry_groups WHERE business_id=?", (biz,)).fetchone()
    assert PHONE.encode() not in bytes(raw["name_ct"])


def test_a_code_is_shown_only_after_the_pin(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    member, aheaders = _approver(client, headers, biz)
    assert _group(client, headers).status_code == 200
    made = client.post("/api/codes", headers=headers, json=_code_body("code000h1", [member], [
        {"holder": "owner", "iv": IV, "wrapped": WRAP},
        {"holder": member, "iv": IV, "wrapped": WRAP},
    ]))
    assert made.status_code == 200, made.text
    listed = client.get("/api/codes", headers=headers).json()["codes"]
    assert listed[0]["id"] == "code000h1"
    assert "lock_ct" not in listed[0]
    assert "lock_iv" not in listed[0]
    assert CODE not in client.get("/api/codes", headers=headers).text
    missing = client.post("/api/codes/code000h1/show", headers=headers, json={})
    assert missing.status_code == 400
    assert missing.json()["detail"] == "Enter your payment PIN."
    wrong = client.post("/api/codes/code000h1/show", headers=headers, json={"payment_pin": _bad_pin()})
    assert wrong.status_code == 403
    assert wrong.json()["detail"] == "Wrong payment PIN."
    shown = client.post("/api/codes/code000h1/show", headers=headers, json={"payment_pin": _pin()})
    assert shown.status_code == 200, shown.text
    assert shown.json()["lock_ct"] == WRAP
    assert CODE not in shown.text
    rows = client.get("/api/activity", headers=headers).json()["entries"]
    looks = [row for row in rows if row.get("action") == "code shown"]
    assert len(looks) == 1
    assert looks[0]["target"] == "code000h1"
    assert CODE not in str(looks[0])
    theirs = client.get("/api/activity", headers=aheaders).json()["entries"]
    assert [row for row in theirs if row.get("action") == "code shown"] == []
    stranger = client.post("/api/codes/code00999/show", headers=aheaders, json={"payment_pin": _pin()})
    assert stranger.status_code == 404
    assert stranger.json()["detail"] == "That code is not in this company."
    for _n in range(7):
        again = client.post("/api/codes/code000h1/show", headers=headers, json={"payment_pin": _pin()})
        assert again.status_code == 200, again.text
    limited = client.post("/api/codes/code000h1/show", headers=headers, json={"payment_pin": _pin()})
    assert limited.status_code == 429
    assert limited.json()["detail"] == "Too many code views. Wait and try again."
    db = client.app.state.box.db
    db.conn.execute("UPDATE members SET status='removed' WHERE business_id=? AND id=?", (biz, member))
    db.conn.commit()
    stale = client.get("/api/codes", headers=headers).json()["codes"][0]["stale"]
    assert member in stale
    stored = open(tmp_path / "agentbetty.db", "rb").read()
    assert PHONE.encode() not in stored
    assert CODE.encode() not in stored


def test_a_backup_without_these_cards_leaves_them_in_place(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    me = client.get("/api/me", headers=headers).json()
    assert _group(client, headers).status_code == 200
    assert client.post("/api/codes", headers=headers, json=_code_body("code000h2")).status_code == 200
    box = client.app.state.box
    snap = server._backup_snapshot(box, biz)
    assert snap["hurry"]["groups"][0]["id"] == "repairs"
    assert snap["codes"][0]["id"] == "code000h2"
    assert PHONE not in str(snap["hurry"])
    assert CODE not in str(snap["codes"])
    import backup
    raw = backup.build_zip(snap, "20261225-5", box.secret, company_id=biz, mode=box.mode)
    parsed = backup.read_zip(raw, secret=box.secret, kinds=server.KINDS, company_id=biz)
    assert parsed["hurry"]["groups"][0]["id"] == "repairs"
    assert parsed["codes"][0]["id"] == "code000h2"
    box.db.conn.execute("DELETE FROM hurry_codes WHERE business_id=?", (biz,))
    box.db.conn.execute("DELETE FROM hurry_code_wraps WHERE business_id=?", (biz,))
    box.db.conn.execute("DELETE FROM hurry_groups WHERE business_id=?", (biz,))
    box.db.conn.commit()
    box.db.restore_company(biz, me["wallet"], parsed, kinds=server.KINDS)
    back = client.get("/api/hurry", headers=headers).json()["groups"]
    assert [row["id"] for row in back] == ["repairs"]
    assert client.get("/api/codes", headers=headers).json()["codes"][0]["id"] == "code000h2"
    bare = dict(snap)
    del bare["hurry"]
    del bare["codes"]
    old = backup.build_zip(bare, "20261225-5", box.secret, company_id=biz, mode=box.mode)
    parsed_old = backup.read_zip(old, secret=box.secret, kinds=server.KINDS, company_id=biz)
    assert "hurry" not in parsed_old
    assert "codes" not in parsed_old
    box.db.restore_company(biz, me["wallet"], parsed_old, kinds=server.KINDS)
    still = client.get("/api/hurry", headers=headers).json()["groups"]
    assert [row["id"] for row in still] == ["repairs"]
    box.db.restore_company(biz, me["wallet"], {"papers": []}, kinds=server.KINDS)
    left = client.get("/api/codes", headers=headers).json()["codes"]
    assert [row["id"] for row in left] == ["code000h2"]


def test_the_demo_refuses_a_new_code(monkeypatch, tmp_path):
    client, headers, _biz = _open(monkeypatch, tmp_path)
    assert _group(client, headers).status_code == 200
    client.app.state.box.mode = "demo"
    sample = client.post("/api/codes", headers=headers, json=_code_body("codedemoalarm"))
    assert sample.status_code == 200, sample.text
    refused = client.post("/api/codes", headers=headers, json=_code_body("codeother1"))
    assert refused.status_code == 403
    assert refused.json()["detail"] == "The demo already has sample codes."


def test_the_page_keeps_codes_off_the_search_and_the_shell():
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    hurry = (ROOT / "static/js/hurry.js").read_text(encoding="utf-8")
    search = (ROOT / "static/js/papersearch.js").read_text(encoding="utf-8")
    shell = (ROOT / "static/sw.js").read_text(encoding="utf-8")
    assert "In a hurry" in view
    assert "PIN_LINE" in view
    assert "Pinning lets these people open this one paper." in hurry
    assert "Change these codes" in view
    assert "Who looked at this code" in view
    assert "This page needs a sign-in and the internet." in hurry
    assert "no network" not in hurry.lower()
    assert "policy_no" not in search
    assert "hurry.js" not in shell
    assert "openPinnedPaperKey" in app
    assert "hideShownCode" in app
