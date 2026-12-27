"""Words a person adds sit beside the paper, and a text change replaces every piece."""

import base64
from pathlib import Path

import backup
import paperstore
import server

from tests.test_f1 import CARD_IV, _card, _open, _start
from tests.test_f2 import _approver, _drawer, _grant

ROOT = Path(__file__).resolve().parents[1]
ONE = base64.b64encode(b"paper-text-piece-0").decode()
TWO = base64.b64encode(b"paper-text-piece-1").decode()
NOTE = base64.b64encode(b"words-beside-paper").decode()
NEW = base64.b64encode(b"paper-text-replaced").decode()


def _listed(client, headers, paper_id):
    rows = client.get("/api/papers/text", headers=headers).json()["papers"]
    return [row for row in rows if row["id"] == paper_id][0]


def test_added_words_do_not_mix_with_the_paper(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    assert _drawer(client, headers, "taxes").status_code == 200
    member_id, aheaders = _approver(client, headers, biz)
    assert _grant(client, headers, "taxes", [member_id], "look", "").status_code == 200
    started = _start(client, headers, "paper00v1", drawer_id="taxes")
    assert started.status_code == 200, started.text
    assert _card(client, headers, "paper00v1").status_code == 200
    for n, blob in ((0, ONE), (1, TWO)):
        piece = client.put(
            f"/api/papers/paper00v1/pieces/text/{n}",
            headers=headers,
            json={"iv": CARD_IV, "ciphertext": blob},
        )
        assert piece.status_code == 200, piece.text
    done = client.post("/api/papers/paper00v1/finish", headers=headers, json={})
    assert done.status_code == 200, done.text
    blocked = client.put(
        "/api/papers/paper00v1/text",
        headers=aheaders,
        json={"iv": CARD_IV, "ciphertext": NOTE},
    )
    assert blocked.status_code == 404
    saved = _listed(client, headers, "paper00v1")
    assert [row["ciphertext"] for row in saved["pieces"]] == [ONE, TWO]
    noted = client.put(
        "/api/papers/paper00v1/text",
        headers=aheaders,
        json={"iv": CARD_IV, "ciphertext": NOTE, "beside": True},
    )
    assert noted.status_code == 200, noted.text
    kept = _listed(client, headers, "paper00v1")
    assert [row["ciphertext"] for row in kept["pieces"]] == [ONE, TWO]
    assert kept["note"]["ciphertext"] == NOTE
    replaced = client.put(
        "/api/papers/paper00v1/text",
        headers=headers,
        json={"iv": CARD_IV, "ciphertext": NEW},
    )
    assert replaced.status_code == 200, replaced.text
    fresh = _listed(client, headers, "paper00v1")
    assert [row["ciphertext"] for row in fresh["pieces"]] == [NEW]
    assert fresh["note"]["ciphertext"] == NOTE
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    assert "These words stay beside the paper." in view
    assert "beside: true" in app
    box = client.app.state.box
    snap = server._backup_snapshot(box, biz)
    saved_row = [row for row in snap["papers"] if row["id"] == "paper00v1"][0]
    assert "note" in [piece["part"] for piece in saved_row["pieces"]]
    path = tmp_path / "words.betty-backup"
    backup.write_zip(snap, path, "20261225-5", box.secret, company_id=biz, mode=box.mode)
    box.db.conn.execute("DELETE FROM papers WHERE business_id=?", (biz,))
    box.db.conn.execute("DELETE FROM paper_pieces WHERE business_id=?", (biz,))
    box.db.conn.commit()
    restored = paperstore.restore_stream(box.db, biz, path)
    assert restored["papers"] >= 1
    back = _listed(client, headers, "paper00v1")
    assert [row["ciphertext"] for row in back["pieces"]] == [NEW]
    assert back["note"]["ciphertext"] == NOTE
