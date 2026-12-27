"""The Owner can see an older copy, open it, and make it the current one."""

import base64
from pathlib import Path

from tests.test_f1 import IV, WRAP, _open
from tests.test_f2 import _approver, _drawer, _grant
from tests.test_f3 import _finish, _status

ROOT = Path(__file__).resolve().parents[1]
NEW = base64.b64encode(b"drawer-wrap-new!").decode()


def test_the_owner_can_make_an_older_copy_current(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    assert _drawer(client, headers, "taxes").status_code == 200
    member_id, aheaders = _approver(client, headers, biz)
    assert _grant(client, headers, "taxes", [member_id], "look", "").status_code == 200
    _finish(client, headers, "paper00t1", "taxes")
    _finish(client, headers, "paper00t2", "taxes", replaces="paper00t1")
    listed = client.get("/api/papers", headers=headers).json()["papers"]
    assert [row["id"] for row in listed] == ["paper00t2"]
    assert listed[0]["older"] == 1
    copies = listed[0]["copies"]
    assert [row["id"] for row in copies] == ["paper00t1"]
    assert copies[0]["pieces"]
    assert copies[0]["wraps"]
    hidden = client.get("/api/papers", headers=aheaders).json()["papers"]
    assert "copies" not in hidden[0]
    opened = client.get("/api/papers/paper00t1/content?piece=content&n=0", headers=headers)
    assert opened.status_code == 200, opened.text
    denied = client.post("/api/papers/paper00t1/current", headers=aheaders, json={})
    assert denied.status_code == 403
    bare = client.post("/api/papers/paper00t1/current", headers=headers, json={})
    assert bare.status_code == 400
    assert bare.json()["detail"] == "Seal this paper for its drawer."
    assert _status(client, "paper00t1")[0] == "older"
    kept = listed[0]["wraps"]
    made = client.post("/api/papers/paper00t1/current", headers=headers, json={"wraps": [
        {"holder": "owner", "iv": IV, "wrapped": WRAP},
        {"holder": "drawer", "iv": IV, "wrapped": NEW},
    ]})
    assert made.status_code == 200, made.text
    assert _status(client, "paper00t1")[0] == "ready"
    assert _status(client, "paper00t2")[0] == "older"
    assert _status(client, "paper00t1")[1] > _status(client, "paper00t2")[1]
    again = client.get("/api/papers", headers=headers).json()["papers"]
    assert [row["id"] for row in again] == ["paper00t1"]
    assert [row["id"] for row in again[0]["copies"]] == ["paper00t2"]
    assert again[0]["copies"][0]["wraps"] == kept
    sealed = [item for item in again[0]["wraps"] if item["holder"] == "drawer"]
    assert sealed == [{"holder": "drawer", "iv": IV, "wrapped": NEW}]
    refused = client.post("/api/papers/paper00t1/current", headers=headers, json={})
    assert refused.status_code == 404
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    assert "Make this the current copy" in view
    assert "paper-current" in app
