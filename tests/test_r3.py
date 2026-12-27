"""A deleted paper can be put back by the Owner."""

import base64
from pathlib import Path

from tests.test_f1 import IV, WRAP, _open
from tests.test_f2 import _approver, _drawer
from tests.test_f3 import _drop, _finish, _status

ROOT = Path(__file__).resolve().parents[1]
NEW = base64.b64encode(b"drawer-wrap-new!").decode()


def _sealed(**extra):
    body = {
        "wraps": [
            {"holder": "owner", "iv": IV, "wrapped": WRAP},
            {"holder": "drawer", "iv": IV, "wrapped": NEW},
        ],
    }
    body.update(extra)
    return body


def _drawer_wrap(client, biz, paper_id):
    row = client.app.state.box.db.conn.execute(
        """SELECT iv, wrapped FROM paper_wraps
           WHERE business_id=? AND paper_id=? AND holder='drawer'""",
        (biz, paper_id),
    ).fetchone()
    if row is None:
        return None
    return bytes(row["iv"]), bytes(row["wrapped"])


def _drawer_of(client, biz, paper_id):
    row = client.app.state.box.db.conn.execute(
        "SELECT status, drawer_id FROM papers WHERE business_id=? AND id=?",
        (biz, paper_id),
    ).fetchone()
    return str(row["status"]), str(row["drawer_id"])


def test_the_owner_can_put_a_deleted_paper_back(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    assert _drawer(client, headers, "taxes").status_code == 200
    assert _drawer(client, headers, "leases").status_code == 200
    _member, aheaders = _approver(client, headers, biz)
    _finish(client, headers, "paper00s1", "taxes")
    _finish(client, headers, "paper00s2", "taxes", replaces="paper00s1")
    assert _drop(client, headers, "paper00s1").status_code == 200
    denied = client.post("/api/papers/paper00s1/putback", headers=aheaders, json={})
    assert denied.status_code == 403
    stayed = client.post(
        "/api/papers/paper00s1/putback", headers=headers, json=_sealed(drawer_id="leases"),
    )
    assert stayed.status_code == 200, stayed.text
    assert _drawer_of(client, biz, "paper00s1") == ("older", "taxes")
    assert _drawer_wrap(client, biz, "paper00s1") == (base64.b64decode(IV), base64.b64decode(NEW))
    assert _drawer_wrap(client, biz, "paper00s2") is None
    assert _status(client, "paper00s2")[0] == "ready"
    assert _drop(client, headers, "paper00s2").status_code == 200
    assert _status(client, "paper00s1")[0] == "deleted"
    back = client.post("/api/papers/paper00s2/putback", headers=headers, json=_sealed())
    assert back.status_code == 200, back.text
    assert _drawer_of(client, biz, "paper00s2") == ("ready", "taxes")
    listed = client.get("/api/papers", headers=headers).json()["papers"]
    assert [row["id"] for row in listed] == ["paper00s2"]
    assert listed[0]["drawer_id"] == "taxes"
    gone = client.get("/api/papers/deleted", headers=headers).json()["papers"]
    assert "paper00s2" not in [row["id"] for row in gone]
    assert "paper00s1" in [row["id"] for row in gone]
    again = client.post("/api/papers/paper00s2/putback", headers=headers, json={})
    assert again.status_code == 404
    assert _drop(client, headers, "paper00s2").status_code == 200
    removed = client.delete("/api/drawers/taxes", headers=headers)
    assert removed.status_code == 200, removed.text
    stuck = client.post("/api/papers/paper00s2/putback", headers=headers, json={})
    assert stuck.status_code == 400
    assert stuck.json()["detail"] == "That drawer is gone. Pick another."
    assert _drawer_of(client, biz, "paper00s2")[0] == "deleted"
    missing = client.post(
        "/api/papers/paper00s2/putback", headers=headers, json={"drawer_id": "missing1"},
    )
    assert missing.status_code == 404
    assert missing.json()["detail"] == "That drawer is not in this company."
    moved = client.post(
        "/api/papers/paper00s2/putback", headers=headers, json=_sealed(drawer_id="leases"),
    )
    assert moved.status_code == 200, moved.text
    assert _drawer_of(client, biz, "paper00s2") == ("ready", "leases")
    assert _drawer_wrap(client, biz, "paper00s2") == (base64.b64decode(IV), base64.b64decode(NEW))
    assert _drawer_of(client, biz, "paper00s1") == ("deleted", "leases")
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    assert "Put it back" in view
    assert "paper-put-back" in app
