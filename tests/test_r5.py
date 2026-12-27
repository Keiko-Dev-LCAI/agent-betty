"""Moving a paper keeps the people pinned to it."""

from pathlib import Path

from tests.test_f1 import IV, WRAP, _open
from tests.test_f2 import NAME_CT as DRAWER_CT, _approver, _drawer
from tests.test_f5a import _group, _ready

ROOT = Path(__file__).resolve().parents[1]


def _holders(client, biz, paper_id):
    rows = client.app.state.box.db.conn.execute(
        "SELECT holder FROM paper_wraps WHERE business_id=? AND paper_id=? ORDER BY holder",
        (biz, paper_id),
    ).fetchall()
    return [str(row["holder"]) for row in rows]


def test_a_move_keeps_the_pin(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    member, aheaders = _approver(client, headers, biz)
    assert _drawer(client, headers, "taxes").status_code == 200
    assert _drawer(client, headers, "leases").status_code == 200
    _ready(client, headers, "paper00u1", "taxes")
    assert _group(client, headers).status_code == 200
    saved = client.post("/api/hurry/cards", headers=headers, json={
        "id": "card000u1",
        "group_id": "repairs",
        "target_kind": "paper",
        "target_id": "paper00u1",
        "everyone": False,
        "people": [member],
    })
    assert saved.status_code == 200, saved.text
    pinned = client.post("/api/hurry/cards/card000u1/pin", headers=headers, json={"wraps": [
        {"holder": member, "iv": IV, "wrapped": WRAP},
    ]})
    assert pinned.status_code == 200, pinned.text
    opened = client.get("/api/papers/paper00u1/content?piece=content&n=0", headers=aheaders)
    assert opened.status_code == 200, opened.text
    moved = client.post("/api/papers/paper00u1/move", headers=headers, json={
        "drawer_id": "leases",
        "wraps": [
            {"holder": "owner", "iv": IV, "wrapped": WRAP},
            {"holder": "drawer", "iv": IV, "wrapped": DRAWER_CT},
        ],
    })
    assert moved.status_code == 200, moved.text
    assert member in _holders(client, biz, "paper00u1")
    assert "owner" in _holders(client, biz, "paper00u1")
    still = client.get("/api/papers/paper00u1/content?piece=content&n=0", headers=aheaders)
    assert still.status_code == 200, still.text
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    assert "People pinned to this paper can still open it." in view
