"""A saved paper can be replaced, moved, renamed, and hidden for 30 days."""

import base64

import backup
import paperstore
import server
from tests.test_api import _agree_and_pin
from tests.test_f1 import CARD, CARD_IV, _card, _open, _start
from tests.test_f2 import _approver, _drawer, _grant, _paper
from tests.test_request_walk import walk

PIN = _agree_and_pin.__defaults__[0]


def _bad_pin():
    flip = "0" if PIN[:1] != "0" else "1"
    return flip + PIN[1:]


def _drop(client, headers, paper_id, pin=PIN):
    return client.request(
        "DELETE", f"/api/papers/{paper_id}", headers=headers, json={"payment_pin": pin},
    )


def _finish(client, headers, paper_id, drawer_id, replaces=""):
    extra = {"drawer_id": drawer_id}
    if replaces:
        extra["replaces"] = replaces
    started = _start(client, headers, paper_id, **extra)
    assert started.status_code == 200, started.text
    assert _card(client, headers, paper_id).status_code == 200
    piece = client.put(
        f"/api/papers/{paper_id}/pieces/content/0",
        headers=headers,
        json={"iv": CARD_IV, "ciphertext": base64.b64encode(b"x" * 16).decode()},
    )
    assert piece.status_code == 200, piece.text
    done = client.post(f"/api/papers/{paper_id}/finish", headers=headers, json={})
    assert done.status_code == 200, done.text


def _status(client, paper_id):
    row = client.app.state.box.db.conn.execute(
        "SELECT status, version, family FROM papers WHERE id=?", (paper_id,),
    ).fetchone()
    return None if row is None else (row["status"], int(row["version"]), row["family"])


def test_a_paper_keeps_five_older_copies_and_a_delete_waits_30_days(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    assert walk(client.app.routes) == []
    assert _drawer(client, headers, "taxes").status_code == 200
    assert _drawer(client, headers, "leases").status_code == 200
    member_id, aheaders = _approver(client, headers, biz)
    assert _grant(client, headers, "taxes", [member_id], "add", "").status_code == 200
    ids = [f"paper00a{n}" for n in range(1, 8)]
    _finish(client, headers, ids[0], "taxes")
    for older, newer in zip(ids, ids[1:]):
        _finish(client, headers, newer, "taxes", replaces=older)
    assert _status(client, ids[0]) is None
    assert _status(client, ids[1])[0] == "older"
    assert _status(client, ids[-1]) == ("ready", 7, ids[0])
    listed = client.get("/api/papers", headers=headers).json()["papers"]
    assert [row["id"] for row in listed] == [ids[-1]]
    assert listed[0]["older"] == 5
    assert listed[0]["version"] == 7
    older_body = client.get(f"/api/papers/{ids[1]}/content?piece=content&n=0", headers=headers)
    assert older_body.status_code == 200, older_body.text
    assert client.get(f"/api/papers/{ids[-1]}/content?piece=content&n=0", headers=aheaders).status_code == 200
    missing_pin = _drop(client, headers, ids[-1], "")
    assert missing_pin.status_code == 400
    assert missing_pin.json()["detail"] == "Enter your payment PIN."
    wrong = _drop(client, headers, ids[-1], _bad_pin())
    assert wrong.status_code == 403
    assert wrong.json()["detail"] == "Wrong payment PIN."
    assert [row["id"] for row in client.get("/api/papers", headers=headers).json()["papers"]] == [ids[-1]]
    gone = _drop(client, headers, ids[-1])
    assert gone.status_code == 200, gone.text
    assert client.get("/api/papers", headers=headers).json()["papers"] == []
    assert _status(client, ids[1])[0] == "deleted"
    assert _status(client, ids[-1])[0] == "deleted"
    hidden = client.get("/api/papers/deleted", headers=headers)
    assert hidden.status_code == 200, hidden.text
    assert ids[-1] in [row["id"] for row in hidden.json()["papers"]]
    assert client.get("/api/papers/deleted", headers=aheaders).status_code == 403
    assert client.get(f"/api/papers/{ids[-1]}/content?piece=content&n=0", headers=aheaders).status_code == 404
    still = client.get(f"/api/papers/{ids[-1]}/content?piece=content&n=0", headers=headers)
    assert still.status_code == 200, still.text
    renamed = client.put(
        f"/api/papers/{ids[-1]}/card",
        headers=headers,
        json={"iv": CARD_IV, "ciphertext": base64.b64encode(b"renamed-card!!").decode()},
    )
    assert renamed.status_code == 404
    moved = client.post("/api/papers/" + ids[1] + "/move", headers=headers, json={"drawer_id": "leases"})
    assert moved.status_code == 404
    ready = "paper00b1"
    _finish(client, headers, ready, "taxes")
    refused = client.post(f"/api/papers/{ready}/move", headers=headers, json={"drawer_id": "missing1"})
    assert refused.status_code == 404
    assert refused.json()["detail"] == "That drawer is not in this company."
    moved = client.post(f"/api/papers/{ready}/move", headers=headers, json={"drawer_id": "leases"})
    assert moved.status_code == 200, moved.text
    cards = client.get("/api/papers", headers=headers).json()["papers"]
    assert cards[0]["id"] == ready
    assert cards[0]["drawer_id"] == "leases"
    new_card = base64.b64encode(b"card-renamed-ok").decode()
    saved = client.put(
        f"/api/papers/{ready}/card", headers=headers, json={"iv": CARD_IV, "ciphertext": new_card},
    )
    assert saved.status_code == 200, saved.text
    again = client.get("/api/papers", headers=headers).json()["papers"][0]
    assert again["pieces"][0]["ciphertext"] == new_card
    other = client.post("/api/papers", headers=aheaders, json={
        "id": "paper00b2", "drawer_id": "taxes", "size": 0, "kind": "txt",
        "replaces": ready, "wraps": [{"holder": "owner", "iv": CARD_IV, "wrapped": CARD}],
    })
    assert other.status_code == 404
    started = _start(client, headers, "paper00b3", drawer_id="taxes")
    assert started.status_code == 200, started.text
    wiped = _drop(client, headers, "paper00b3", "")
    assert wiped.status_code == 200, wiped.text
    assert client.get("/api/papers/paper00b3/progress", headers=headers).status_code == 404
    db = client.app.state.box.db
    db.conn.execute(
        "UPDATE papers SET deleted_at=? WHERE business_id=? AND id=?",
        ("2000-01-01T00:00:00Z", biz, ids[-1]),
    )
    db.conn.commit()
    left = client.get("/api/papers/deleted", headers=headers).json()["papers"]
    assert ids[-1] not in [row["id"] for row in left]
    assert ids[1] in [row["id"] for row in left]


def test_a_backup_keeps_older_and_deleted_papers(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    me = client.get("/api/me", headers=headers).json()
    assert _drawer(client, headers, "taxes").status_code == 200
    _finish(client, headers, "paper00c1", "taxes")
    _finish(client, headers, "paper00c2", "taxes", replaces="paper00c1")
    _paper(client, headers, "paper00c3", "taxes")
    assert _drop(client, headers, "paper00c3").status_code == 200
    box = client.app.state.box
    snap = server._backup_snapshot(box, biz)
    by_id = {row["id"]: row for row in snap["papers"]}
    assert by_id["paper00c1"]["status"] == "older"
    assert by_id["paper00c2"]["status"] == "ready"
    assert by_id["paper00c2"]["version"] == 2
    assert by_id["paper00c2"]["family"] == "paper00c1"
    assert by_id["paper00c3"]["status"] == "deleted"
    assert by_id["paper00c3"]["deleted_at"]
    path = tmp_path / "cabinet.betty-backup"
    backup.write_zip(snap, path, "20261225-5", box.secret, company_id=biz, mode=box.mode)
    raw = backup.build_zip(snap, "20261225-5", box.secret, company_id=biz, mode=box.mode)
    box.db.conn.execute("DELETE FROM papers WHERE business_id=?", (biz,))
    box.db.conn.commit()
    restored = paperstore.restore_stream(box.db, biz, path)
    assert restored["papers"] == 3
    assert _status(client, "paper00c1")[0] == "older"
    assert _status(client, "paper00c2") == ("ready", 2, "paper00c1")
    assert _status(client, "paper00c3")[0] == "deleted"
    parsed = backup.read_zip(raw, secret=box.secret, kinds=server.KINDS, company_id=biz)
    box.db.restore_company(biz, me["wallet"], parsed, kinds=server.KINDS)
    assert _status(client, "paper00c1")[0] == "older"
    assert _status(client, "paper00c3")[0] == "deleted"
