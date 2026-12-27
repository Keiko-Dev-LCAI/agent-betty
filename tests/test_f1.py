"""Papers stay in pieces. Sign-in does not receive the text or the content."""

import base64

from eth_account import Account

import backup
import paperstore
import server
from tests.test_api import _accept, _agree_and_pin, _fresh, _invite_approver, _share_vault, _sign_in
from tests.test_request_walk import walk

IV = base64.b64encode(b"packed-iv12").decode()
WRAP = base64.b64encode(b"wrapped-key-bytes").decode()
OTHER = base64.b64encode(b"wrapped-key-other").decode()
CARD_IV = base64.b64encode(b"iviviviviviv").decode()
CARD = base64.b64encode(b"MARKERCARD99!!").decode()
GB = 1024 * 1024 * 1024
MB = 1024 * 1024


def _open(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    me = client.get("/api/me", headers=headers).json()
    return client, headers, me["business_id"]


def _wrap(paper_id=""):
    item = {"holder": "owner", "iv": IV, "wrapped": WRAP}
    if paper_id:
        item["paper_id"] = paper_id
    return item


def _start(client, headers, paper_id, **extra):
    body = {"id": paper_id, "size": 0, "kind": "file", "wraps": [_wrap()]}
    body.update(extra)
    return client.post("/api/papers", headers=headers, json=body)


def _card(client, headers, paper_id, blob=CARD):
    return client.put(
        f"/api/papers/{paper_id}/pieces/card/0",
        headers=headers,
        json={"iv": CARD_IV, "ciphertext": blob},
    )


def test_cap_leaves_room_and_shrinks_on_a_tight_disk():
    assert paperstore.cap_from_volume(100 * GB, 80 * GB) == 60 * GB
    assert paperstore.cap_from_volume(100 * GB, 8 * GB) == 8 * GB - 64 * MB
    assert paperstore.cap_from_volume(2 * GB, 2 * GB) == 2 * GB - 512 * MB


def test_a_half_finished_upload_is_hidden_and_a_full_one_is_not(monkeypatch, tmp_path):
    client, headers, _biz = _open(monkeypatch, tmp_path)
    assert walk(client.app.routes) == []
    started = _start(client, headers, "paper0001")
    assert started.status_code == 200, started.text
    assert client.get("/api/papers", headers=headers).json()["papers"] == []
    again = _start(client, headers, "paper0001")
    assert again.status_code == 409
    missing = client.put(
        "/api/papers/paper0099/pieces/card/0",
        headers=headers,
        json={"iv": CARD_IV, "ciphertext": CARD},
    )
    assert missing.status_code == 404
    bare = client.post("/api/papers/paper0001/finish", headers=headers, json={})
    assert bare.status_code == 400
    assert "no card" in bare.json()["detail"]
    huge = base64.b64encode(b"a" * (32 * 1024 + 1)).decode()
    over = client.put(
        "/api/papers/paper0001/pieces/card/0",
        headers=headers,
        json={"iv": CARD_IV, "ciphertext": huge},
    )
    assert over.status_code == 400, over.text
    too_big = _start(client, headers, "paper0002", size=25 * 1024 * 1024 + 1)
    assert too_big.status_code == 400
    assert "25 MB" in too_big.json()["detail"]
    saved = _card(client, headers, "paper0001")
    assert saved.status_code == 200, saved.text
    replaced = _card(client, headers, "paper0001")
    assert replaced.status_code == 200, replaced.text
    progress = client.get("/api/papers/paper0001/progress", headers=headers).json()
    assert progress["pieces"]["card"] == [0]
    done = client.post("/api/papers/paper0001/finish", headers=headers, json={})
    assert done.status_code == 200, done.text
    listed = client.get("/api/papers", headers=headers).json()["papers"]
    assert [row["id"] for row in listed] == ["paper0001"]
    text = client.get("/api/papers/text", headers=headers).json()["papers"]
    assert text[0]["id"] == "paper0001"
    assert "ciphertext" not in text[0]
    desk = client.get("/api/desk", headers=headers).text
    assert CARD not in desk
    closed = client.get("/api/papers/paper0001/content?piece=content&n=0", headers=headers)
    assert closed.status_code == 404


def test_room_warns_at_eighty_percent(monkeypatch, tmp_path):
    def tiny(_path):
        return 1000, 1000

    monkeypatch.setattr(paperstore, "volume_bytes", tiny)
    client, headers, _biz = _open(monkeypatch, tmp_path)
    started = _start(client, headers, "paper0003")
    assert started.status_code == 200, started.text
    blob = base64.b64encode(b"a" * 400).decode()
    saved = _card(client, headers, "paper0003", blob)
    assert saved.status_code == 200, saved.text
    usage = client.get("/api/papers/usage", headers=headers).json()
    assert usage["cap"] == 500
    assert usage["used"] == 400
    assert usage["warn"] is True
    bigger = base64.b64encode(b"b" * 600).decode()
    refused = _card(client, headers, "paper0003", bigger)
    assert refused.status_code == 413, refused.text


def test_rekey_keeps_wraps_until_new_ones_arrive(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    assert _start(client, headers, "paper0004").status_code == 200
    assert _start(client, headers, "paper0005").status_code == 200
    assert _card(client, headers, "paper0004").status_code == 200
    assert _card(client, headers, "paper0005").status_code == 200
    assert client.post("/api/papers/paper0004/finish", headers=headers, json={}).status_code == 200
    assert client.post("/api/papers/paper0005/finish", headers=headers, json={}).status_code == 200
    kept = _rekey(client, headers, biz)
    assert kept.status_code == 200, kept.text
    still = _rekey(client, headers, biz, [])
    assert still.status_code == 200, still.text
    wraps = client.get("/api/papers", headers=headers).json()["papers"][0]["wraps"]
    assert wraps[0]["wrapped"] == WRAP
    changed = _rekey(client, headers, biz, [_wrap("paper0004") | {"wrapped": OTHER}])
    assert changed.status_code == 200, changed.text
    rows = {row["id"]: row for row in client.get("/api/papers", headers=headers).json()["papers"]}
    assert rows["paper0004"]["wraps"][0]["wrapped"] == OTHER
    assert rows["paper0005"]["wraps"][0]["wrapped"] == WRAP


def test_adopt_moves_the_file_off_the_desk(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    old = "OLDBYTESMARKER99"
    made = client.post("/api/records", headers=headers, json={
        "kind": "file", "id": "file0001aa", "iv": "iviviviv", "ciphertext": old,
    })
    assert made.status_code == 200, made.text
    vendor = client.post("/api/records", headers=headers, json={
        "kind": "vendor", "id": "vendor001", "iv": "iviviviv", "ciphertext": "vendor-card",
        "activity": {"action": "vendor_create", "target": "vendor001"},
    })
    assert vendor.status_code == 200, vendor.text
    started = _start(client, headers, "paper0006", w9=True, vendor_id="vendor001", drawer_id="taxes")
    assert started.status_code == 200, started.text
    assert _card(client, headers, "paper0006").status_code == 200
    finished = client.post("/api/papers/paper0006/finish", headers=headers, json={
        "adopt_id": "file0001aa",
        "record_iv": "iviviviv12",
        "record_cipher": "smallcard",
    })
    assert finished.status_code == 200, finished.text
    assert finished.json()["rev"] >= 2
    rows = client.get("/api/records?kind=file", headers=headers).json()["records"]
    assert rows[0]["ciphertext"] == "smallcard"
    assert old not in client.get("/api/desk", headers=headers).text
    piece = client.get("/api/papers/paper0006/content?piece=content&n=0", headers=headers)
    assert piece.status_code == 200, piece.text
    assert base64.b64decode(piece.json()["ciphertext"]) == old.encode()
    db = client.app.state.box.db
    left = db.conn.execute(
        "SELECT id FROM record_revs WHERE business_id=? AND id=?",
        (biz, "file0001aa"),
    ).fetchall()
    assert left == []
    vendors = client.get("/api/records?kind=vendor", headers=headers).json()["records"]
    assert vendors[0]["w9_on_file"] is True
    other = Account.create()
    invited = _invite_approver(client, headers, other.address)
    _accept(client, other, biz)
    _share_vault(client, headers, invited["id"])
    _person, aheaders = _sign_in(client, other, biz)
    _agree_and_pin(client, aheaders)
    denied = client.get("/api/papers", headers=aheaders)
    assert denied.status_code == 200, denied.text
    assert denied.json()["papers"] == []
    hidden = client.get("/api/papers/paper0006/content?piece=content&n=0", headers=aheaders)
    assert hidden.status_code == 404
    seen_resp = client.get("/api/records?kind=vendor", headers=aheaders)
    assert seen_resp.status_code == 200, seen_resp.text
    seen = seen_resp.json()["records"]
    assert seen[0]["w9_on_file"] is True
    assert old not in client.get("/api/desk", headers=aheaders).text


def test_backup_round_trip_and_an_old_zip_has_no_papers(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    for paper_id in ("paper0007", "paper0008"):
        assert _start(client, headers, paper_id).status_code == 200
        assert _card(client, headers, paper_id).status_code == 200
        assert client.post(f"/api/papers/{paper_id}/finish", headers=headers, json={}).status_code == 200
    box = client.app.state.box
    me = client.get("/api/me", headers=headers).json()
    downloaded = client.post(
        "/api/backup", headers=headers, json={"payment_pin": _agree_and_pin.__defaults__[0]},
    )
    assert downloaded.status_code == 200, downloaded.text[:200]
    assert "zip" in downloaded.headers["content-type"]
    opened = backup.read_zip(downloaded.content, secret=box.secret, kinds=server.KINDS, company_id=biz)
    assert len(opened["papers"]) == 2
    snap = server._backup_snapshot(box, biz)
    raw = backup.build_zip(snap, "20261225-5", box.secret, company_id=biz, mode=box.mode)
    parsed = backup.read_zip(raw, secret=box.secret, kinds=server.KINDS, company_id=biz)
    assert len(parsed["papers"]) == 2
    assert parsed["papers"][0]["pieces"][0]["ciphertext"]
    box.db.restore_company(biz, me["wallet"], parsed, kinds=server.KINDS)
    restored = client.get("/api/papers", headers=headers).json()["papers"]
    assert sorted(row["id"] for row in restored) == ["paper0007", "paper0008"]
    old = backup.build_zip({"records": [], "members": [], "activity": [], "rules": {}}, "test")
    empty = backup.read_zip(old, kinds=server.KINDS)
    assert empty["papers"] == []


def _rekey(client, headers, biz, paper_wraps=None, drawer_wraps=None):
    db = client.app.state.box.db
    records = []
    for row in db.records(biz):
        records.append({
            "id": row["id"],
            "base_rev": int(row["rev"]),
            "iv": row["iv"],
            "ciphertext": row["ciphertext"],
            "secret_iv": row["secret_iv"] if "secret_iv" in row.keys() else "",
            "secret_ciphertext": row["secret_ciphertext"] if "secret_ciphertext" in row.keys() else "",
        })
    activity = []
    for row in db.iter_activity(biz):
        activity.append({
            "id": int(row["id"]),
            "details_iv": row["details_iv"] or "",
            "details_ct": row["details_ct"] or "",
        })
    body = {
        "payment_pin": _agree_and_pin.__defaults__[0],
        "records": records,
        "messages": [],
        "activity": activity,
        "wraps": [],
    }
    if paper_wraps is not None:
        body["paper_wraps"] = paper_wraps
    if drawer_wraps is not None:
        body["drawer_wraps"] = drawer_wraps
    return client.post("/api/rekey", headers=headers, json=body)
