"""A paper and its older copies stay in one drawer."""

import base64

from tests.test_f1 import CARD_IV, _card, _open, _start
from tests.test_f2 import _approver, _drawer, _grant


def _ready(client, headers, paper_id, drawer_id, replaces=""):
    extra = {"drawer_id": drawer_id, "size": 4}
    if replaces:
        extra["replaces"] = replaces
    started = _start(client, headers, paper_id, **extra)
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


def _drawer_of(client, biz, paper_id):
    row = client.app.state.box.db.conn.execute(
        "SELECT status, drawer_id FROM papers WHERE business_id=? AND id=?",
        (biz, paper_id),
    ).fetchone()
    return str(row["status"]), str(row["drawer_id"])


def test_moving_a_paper_moves_its_older_copies(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    member, aheaders = _approver(client, headers, biz)
    assert _drawer(client, headers, "taxes").status_code == 200
    assert _drawer(client, headers, "leases").status_code == 200
    assert _grant(client, headers, "taxes", [member], "look", "").status_code == 200
    _ready(client, headers, "paper00r1", "taxes")
    _ready(client, headers, "paper00r2", "taxes", replaces="paper00r1")
    assert _drawer_of(client, biz, "paper00r1") == ("older", "taxes")
    moved = client.post("/api/papers/paper00r2/move", headers=headers, json={"drawer_id": "leases"})
    assert moved.status_code == 200, moved.text
    assert _drawer_of(client, biz, "paper00r2") == ("ready", "leases")
    assert _drawer_of(client, biz, "paper00r1") == ("older", "leases")
    hidden = client.get("/api/papers/paper00r1/content?piece=content&n=0", headers=aheaders)
    assert hidden.status_code == 404
    owner = client.get("/api/papers/paper00r1/content?piece=content&n=0", headers=headers)
    assert owner.status_code == 200, owner.text


def test_a_new_copy_in_another_drawer_moves_the_family(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    member, aheaders = _approver(client, headers, biz)
    assert _drawer(client, headers, "taxes").status_code == 200
    assert _drawer(client, headers, "leases").status_code == 200
    assert _grant(client, headers, "taxes", [member], "look", "").status_code == 200
    _ready(client, headers, "paper00r3", "taxes")
    _ready(client, headers, "paper00r4", "leases", replaces="paper00r3")
    assert _drawer_of(client, biz, "paper00r4") == ("ready", "leases")
    assert _drawer_of(client, biz, "paper00r3") == ("older", "leases")
    hidden = client.get("/api/papers/paper00r3/content?piece=content&n=0", headers=aheaders)
    assert hidden.status_code == 404
