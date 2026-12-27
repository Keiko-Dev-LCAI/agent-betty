"""A paper reminder stores an epoch and a kind. The name stays on the device."""

import sqlite3
from pathlib import Path

import remindplan
from tests.test_api import _agree_and_pin, _fresh, _sign_in
from tests.test_request_walk import walk

ROOT = Path(__file__).resolve().parents[1]


def test_a_paper_reminder_names_nothing():
    assert remindplan.push_text("paper") == "A paper needs your attention."
    now = 1_700_000_000
    kept = remindplan.clean_items([{"epoch": now + 86400, "kind": "paper"}], now)
    assert kept == [{"epoch": now + 86400, "kind": "paper"}]
    dropped = remindplan.clean_items(
        [{"epoch": now + 86400, "kind": "paper", "name": "Lease"}],
        now,
    )
    assert dropped == []
    late = remindplan.clean_items(
        [{"epoch": now + remindplan.YEAR + 5, "kind": "paper"}],
        now,
    )
    assert late == []


def test_a_paper_reminder_is_stored_without_a_name(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    assert walk(client.app.routes) == []
    now = 1_800_000_000
    monkeypatch.setattr(remindplan, "clock", lambda: now)
    saved = client.post("/api/reminders", headers=headers, json={"items": [
        {"epoch": now + 500, "kind": "paper", "name": "Lease"},
        {"epoch": now + 600, "kind": "paper"},
    ]})
    assert saved.status_code == 200, saved.text
    assert saved.json()["saved"] == 1
    assert "Lease" not in saved.text
    con = sqlite3.connect(tmp_path / "agentbetty.db")
    rows = con.execute(
        "SELECT kind, bill_id FROM reminders WHERE sent=0 AND kind!='ready' AND kind!='autopay'"
    ).fetchall()
    con.close()
    assert rows == [("paper", "")]


def test_the_page_asks_before_it_saves_a_date():
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    dates = (ROOT / "static/js/paperdates.js").read_text(encoding="utf-8")
    assert "Papers ending soon" in view
    assert "Save this date?" in view
    assert "Answer by" in view
    assert "suggestDate" in app
    assert 'kind: "paper"' in dates
    for text in (view, app, dates):
        assert "legal deadline" not in text.lower()
