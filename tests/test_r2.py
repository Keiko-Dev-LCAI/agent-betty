"""A paper is not saved until its content pieces are complete."""

import base64

from tests.test_f1 import CARD_IV, _card, _open, _start


def _status(client, paper_id):
    row = client.app.state.box.db.conn.execute(
        "SELECT status FROM papers WHERE id=?", (paper_id,),
    ).fetchone()
    return str(row["status"])


def _piece(client, headers, paper_id, n, raw):
    return client.put(
        f"/api/papers/{paper_id}/pieces/content/{n}",
        headers=headers,
        json={"iv": CARD_IV, "ciphertext": base64.b64encode(raw).decode()},
    )


def test_a_paper_with_a_missing_piece_stays_open(monkeypatch, tmp_path):
    client, headers, _biz = _open(monkeypatch, tmp_path)
    started = _start(client, headers, "paper00q1", drawer_id="taxes", size=4)
    assert started.status_code == 200, started.text
    assert _card(client, headers, "paper00q1").status_code == 200
    early = client.post("/api/papers/paper00q1/finish", headers=headers, json={})
    assert early.status_code == 400
    assert early.json()["detail"] == "not complete yet"
    assert _status(client, "paper00q1") == "open"
    _ready = _start(client, headers, "paper00q2", drawer_id="taxes", size=4)
    assert _ready.status_code == 200, _ready.text
    assert _card(client, headers, "paper00q2").status_code == 200
    assert _piece(client, headers, "paper00q2", 0, b"x" * 20).status_code == 200
    done = client.post("/api/papers/paper00q2/finish", headers=headers, json={})
    assert done.status_code == 200, done.text
    assert _status(client, "paper00q2") == "ready"
    gap = _start(client, headers, "paper00q3", drawer_id="taxes", size=8, replaces="paper00q2")
    assert gap.status_code == 200, gap.text
    assert _card(client, headers, "paper00q3").status_code == 200
    assert _piece(client, headers, "paper00q3", 0, b"x" * 20).status_code == 200
    assert _piece(client, headers, "paper00q3", 2, b"y" * 20).status_code == 200
    missed = client.post("/api/papers/paper00q3/finish", headers=headers, json={})
    assert missed.status_code == 400
    assert missed.json()["detail"] == "not complete yet"
    assert _status(client, "paper00q3") == "open"
    assert _status(client, "paper00q2") == "ready"
