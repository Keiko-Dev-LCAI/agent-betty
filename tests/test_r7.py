"""A copy that becomes the one people open is sealed for the drawer it is in."""

import base64
from pathlib import Path

from tests.test_f1 import IV, WRAP, _open
from tests.test_f2 import _approver, _drawer, _grant
from tests.test_f3 import _drop, _finish, _status

ROOT = Path(__file__).resolve().parents[1]
NEW = base64.b64encode(b"drawer-wrap-open").decode()
MOVED = base64.b64encode(b"drawer-wrap-move").decode()
SEAL = "Seal this paper for its drawer."


def _keys(blob):
    return [
        {"holder": "owner", "iv": IV, "wrapped": WRAP},
        {"holder": "drawer", "iv": IV, "wrapped": blob},
    ]


def _drawer_wrap(client, biz, paper_id):
    row = client.app.state.box.db.conn.execute(
        """SELECT iv, wrapped FROM paper_wraps
           WHERE business_id=? AND paper_id=? AND holder='drawer'""",
        (biz, paper_id),
    ).fetchone()
    if row is None:
        return None
    return bytes(row["iv"]), bytes(row["wrapped"])


def _opened(client, headers, paper_id):
    return client.get(f"/api/papers/{paper_id}/content?piece=content&n=0", headers=headers)


def test_an_older_copy_made_current_opens_in_the_new_drawer(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    member, aheaders = _approver(client, headers, biz)
    assert _drawer(client, headers, "taxes").status_code == 200
    assert _drawer(client, headers, "leases").status_code == 200
    assert _grant(client, headers, "leases", [member], "look", "").status_code == 200
    _finish(client, headers, "paper00w1", "taxes")
    _finish(client, headers, "paper00w2", "taxes", replaces="paper00w1")
    hidden = _opened(client, aheaders, "paper00w1")
    assert hidden.status_code == 404
    moved = client.post("/api/papers/paper00w2/move", headers=headers, json={
        "drawer_id": "leases",
        "wraps": _keys(MOVED),
    })
    assert moved.status_code == 200, moved.text
    assert _drawer_wrap(client, biz, "paper00w1") is None
    assert _drawer_wrap(client, biz, "paper00w2") == (base64.b64decode(IV), base64.b64decode(MOVED))
    bare = client.post("/api/papers/paper00w1/current", headers=headers, json={})
    assert bare.status_code == 400
    assert bare.json()["detail"] == SEAL
    owner_only = client.post("/api/papers/paper00w1/current", headers=headers, json={"wraps": [
        {"holder": "owner", "iv": IV, "wrapped": WRAP},
    ]})
    assert owner_only.status_code == 400
    assert owner_only.json()["detail"] == SEAL
    assert _status(client, "paper00w1")[0] == "older"
    made = client.post("/api/papers/paper00w1/current", headers=headers, json={"wraps": _keys(NEW)})
    assert made.status_code == 200, made.text
    assert _status(client, "paper00w1")[0] == "ready"
    assert _drawer_wrap(client, biz, "paper00w1") == (base64.b64decode(IV), base64.b64decode(NEW))
    assert _drawer_wrap(client, biz, "paper00w2") == (base64.b64decode(IV), base64.b64decode(MOVED))
    opened = _opened(client, aheaders, "paper00w1")
    assert opened.status_code == 200, opened.text
    listed = client.get("/api/papers", headers=aheaders).json()["papers"]
    assert [row["id"] for row in listed] == ["paper00w1"]
    sealed = [item for item in listed[0]["wraps"] if item["holder"] == "drawer"]
    assert sealed == [{"holder": "drawer", "iv": IV, "wrapped": NEW}]


def test_a_paper_put_back_into_another_drawer_opens_there(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    member, aheaders = _approver(client, headers, biz)
    assert _drawer(client, headers, "taxes").status_code == 200
    assert _drawer(client, headers, "leases").status_code == 200
    assert _grant(client, headers, "leases", [member], "look", "").status_code == 200
    _finish(client, headers, "paper00w3", "taxes")
    assert _opened(client, aheaders, "paper00w3").status_code == 404
    assert _drop(client, headers, "paper00w3").status_code == 200
    assert _opened(client, aheaders, "paper00w3").status_code == 404
    removed = client.delete("/api/drawers/taxes", headers=headers)
    assert removed.status_code == 200, removed.text
    bare = client.post(
        "/api/papers/paper00w3/putback", headers=headers, json={"drawer_id": "leases"},
    )
    assert bare.status_code == 400
    assert bare.json()["detail"] == SEAL
    assert _status(client, "paper00w3")[0] == "deleted"
    back = client.post("/api/papers/paper00w3/putback", headers=headers, json={
        "drawer_id": "leases",
        "wraps": _keys(NEW),
    })
    assert back.status_code == 200, back.text
    assert _status(client, "paper00w3") == ("ready", 1, "paper00w3")
    assert _drawer_wrap(client, biz, "paper00w3") == (base64.b64decode(IV), base64.b64decode(NEW))
    opened = _opened(client, aheaders, "paper00w3")
    assert opened.status_code == 200, opened.text
    listed = client.get("/api/papers", headers=aheaders).json()["papers"]
    assert [row["id"] for row in listed] == ["paper00w3"]
    assert listed[0]["drawer_id"] == "leases"
    sealed = [item for item in listed[0]["wraps"] if item["holder"] == "drawer"]
    assert sealed == [{"holder": "drawer", "iv": IV, "wrapped": NEW}]
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    current = app.split("async function makePaperCurrent", 1)[1].split("async function putPaperBack", 1)[0]
    restored = app.split("async function putPaperBack", 1)[1].split("async function deleteSavedPaper", 1)[0]
    assert "sealPaperWraps" in current
    assert "sealPaperWraps" in restored
