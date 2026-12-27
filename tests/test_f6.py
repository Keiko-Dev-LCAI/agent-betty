"""Quiet drawers stay out of Ask Betty until the owner turns that drawer on."""

from pathlib import Path

import server
from tests.test_api import _agree_and_pin
from tests.test_f1 import _open
from tests.test_f2 import _approver, _drawer
from tests.test_request_walk import walk

ROOT = Path(__file__).resolve().parents[1]
PIN = _agree_and_pin.__defaults__[0]
SENTENCE = (
    "When a question matches a paper you can open, those matching lines are sent too, "
    "with the paper name and the page. Taxes, new hire papers, accident reports, and "
    "unemployment claims are left out until the owner turns that drawer on."
)


def _bad_pin():
    flip = "0" if PIN[:1] != "0" else "1"
    return flip + PIN[1:]


def test_a_quiet_drawer_stays_out_until_the_owner_turns_it_on(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    assert walk(client.app.routes) == []
    assert _drawer(client, headers, "taxes").status_code == 200
    assert _drawer(client, headers, "leases").status_code == 200
    listed = {row["id"]: row for row in client.get("/api/drawers", headers=headers).json()["drawers"]}
    assert listed["taxes"]["ask"] is None
    assert listed["leases"]["ask"] is None
    missing = client.post("/api/drawers/taxes/ask", headers=headers, json={"on": True})
    assert missing.status_code == 400
    wrong = client.post(
        "/api/drawers/taxes/ask", headers=headers, json={"payment_pin": _bad_pin(), "on": True},
    )
    assert wrong.status_code == 403
    member_id, aheaders = _approver(client, headers, biz)
    assert member_id
    denied = client.post(
        "/api/drawers/taxes/ask", headers=aheaders, json={"payment_pin": PIN, "on": True},
    )
    assert denied.status_code == 403
    saved = client.post(
        "/api/drawers/taxes/ask", headers=headers, json={"payment_pin": PIN, "on": True},
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["ask"] == 1
    again = {row["id"]: row for row in client.get("/api/drawers", headers=headers).json()["drawers"]}
    assert again["taxes"]["ask"] == 1
    assert again["leases"]["ask"] is None
    snap = server._backup_snapshot(client.app.state.box, biz)
    by_id = {row["id"]: row for row in snap["drawers"]}
    assert by_id["taxes"]["ask"] == 1
    assert "ask" not in by_id["leases"]
    for name in ("NOTICE.md", "static/notice.html", "static/help/help.md", "SECURITY.md", "static/js/privacy.js"):
        assert SENTENCE in (ROOT / name).read_text(encoding="utf-8")
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    assert "PLAIN.paper" in view
    assert "Include this drawer in Ask Betty" in view
    assert "data-action=\"paper-open\"" in view
    assert "PAPER_MISS" in app
    assert "passagesForAsk" in app
