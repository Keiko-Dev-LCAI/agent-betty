"""Fast time stays on the demo. The lost-wallet sentence names who can still open the records."""

from pathlib import Path

import handover
import succession
from tests.test_api import _agree_and_pin, _fresh, _sign_in

ROOT = Path(__file__).resolve().parents[1]
LOST = "Without a second owner or a next person who has accepted, nobody can open the company's records if the wallet is lost."
HOST = "Betty does not survive an unpaid hosting account with no usable backup."
NOW = 1_800_000_000.0


def _clock(phase="normal"):
    return {
        "phase": phase,
        "seen_at": NOW,
        "last_tick": NOW,
        "run_seconds": 0,
        "open_seconds": 0,
        "hold_seconds": 0,
        "told": [],
        "taken": False,
        "taken_wallet": "",
    }


def test_pretend_opens_the_warning_then_the_takeover():
    warned = succession.pretend(_clock(), NOW, False)
    assert warned["phase"] == "warning"
    assert warned["last_tick"] == NOW
    opened = succession.pretend(warned, NOW, True)
    assert opened["phase"] == "open"
    assert opened["last_tick"] == NOW


def test_a_helper_joins_the_outside_list_and_a_password_does_not():
    items = handover.outside_items([], [{"id": "h1", "kind": "helper", "password": "vault-secret-991"}])
    text = " ".join(item["sentence"] for item in items)
    assert "A helper account saved here." in text
    assert "vault-secret-991" not in text
    assert any(item["id"] == "helper:h1" for item in items)


def test_fast_time_is_only_on_the_demo(monkeypatch, tmp_path):
    demo = _fresh(monkeypatch, tmp_path / "demo", mode="demo")
    _who, headers = _sign_in(demo)
    _agree_and_pin(demo, headers)
    first = demo.post("/api/next/pretend", headers=headers, json={})
    assert first.status_code == 200, first.text
    assert first.json()["phase"] == "warning"
    hosted = _fresh(monkeypatch, tmp_path / "hosted")
    _owner, host_headers = _sign_in(hosted)
    _agree_and_pin(hosted, host_headers)
    refused = hosted.post("/api/next/pretend", headers=host_headers, json={})
    assert refused.status_code == 403
    assert refused.json()["detail"] == "That is only on the demo."


def test_the_pages_say_who_can_open_the_records():
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    tour = (ROOT / "static/js/tour.js").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    help_file = (ROOT / "static/help/help.md").read_text(encoding="utf-8")
    notice = (ROOT / "static/notice.html").read_text(encoding="utf-8")
    demo_notice = (ROOT / "static/notice-demo.html").read_text(encoding="utf-8")
    kept = (ROOT / "NOTICE.md").read_text(encoding="utf-8")
    nxt = view.split("function nextPage", 1)[1].split("function team", 1)[0]
    assert LOST in view
    assert LOST in readme
    assert LOST in help_file
    assert LOST in notice
    assert LOST in demo_notice
    assert LOST in kept
    steps = tour.split("export const TOUR_STEPS", 1)[1].split("export function tourStep", 1)[0]
    assert LOST not in steps
    assert HOST in nxt
    assert "30" not in nxt and "14" not in nxt
    assert "Pretend 30 days went by" in view
    assert "next-pretend" in app
    assert "can't be taken over" not in view
    assert "always survives" not in view
    assert "nobody can recover my saved logins" not in view
