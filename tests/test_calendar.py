"""Calendar math, reminder payloads, drafts, and Auto model choice."""

import sqlite3
import subprocess
from datetime import date, datetime, timezone
from pathlib import Path

from eth_account import Account

import automodel
import calendarmath
import remindplan
from tests.test_api import _accept, _agree_and_pin, _fresh, _sign_in

ROOT = Path(__file__).resolve().parents[1]
IV = "iv-iv-iv-iv"
CT = "cipher-text-ok"


def test_weekend_pay_by_moves_to_friday():
    assert calendarmath.pay_by(date(2026, 12, 21), 3) == date(2026, 12, 18)
    assert calendarmath.pay_by(date(2026, 12, 19), 0) == date(2026, 12, 18)
    assert calendarmath.pay_by(date(2026, 12, 20), 0) == date(2026, 12, 18)
    assert calendarmath.pay_by(date(2026, 12, 18), 0) == date(2026, 12, 18)
    assert calendarmath.pay_by(date(2026, 12, 23), 3) == date(2026, 12, 18)
    assert calendarmath.clamp_lead(99) == 10
    assert calendarmath.clamp_lead(True) == 3


def test_local_epoch_handles_dst():
    zone = "America/New_York"
    winter = calendarmath.local_epoch(date(2026, 3, 7), 9, 0, zone)
    summer = calendarmath.local_epoch(date(2026, 3, 9), 9, 0, zone)
    assert datetime.fromtimestamp(winter, timezone.utc).hour == 14
    assert datetime.fromtimestamp(summer, timezone.utc).hour == 13


def test_repeat_stops_at_twenty_or_the_until_date():
    days = calendarmath.expand_repeat(date(2026, 12, 22), "weekly", date(2027, 1, 19), 20)
    assert days[0] == date(2026, 12, 22)
    assert days[-1] <= date(2027, 1, 19)
    assert len(days) <= 20
    assert len(calendarmath.expand_repeat(date(2026, 1, 1), "daily", None, 20)) == 20
    assert calendarmath.expand_repeat(date(2026, 1, 31), "monthly", None, 2)[1] == date(2026, 2, 28)


def test_js_pay_by_matches_python():
    script = r"""
import { payBy } from "./static/js/calendar-math.js";
const cases = [
  ["2026-12-21", 3, "2026-12-18"],
  ["2026-12-19", 0, "2026-12-18"],
  ["2026-12-20", 0, "2026-12-18"],
  ["2026-12-18", 0, "2026-12-18"],
  ["2026-12-23", 3, "2026-12-18"],
];
for (const [due, lead, want] of cases) {
  if (payBy(due, lead) !== want) process.exit(2);
}
console.log("ok");
"""
    ran = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        ["node", "--input-type=module", "--eval", script],  # noqa: S607  the program name is a fixed tool, not a request value
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert ran.returncode == 0, ran.stderr
    assert ran.stdout.strip() == "ok"


def test_reminder_payload_drops_plaintext_and_old_rows():
    now = 1_700_000_000.0
    future = now + 3600
    cleaned = remindplan.clean_items([
        {"epoch": future, "kind": "bill_due", "title": "Rent", "amount": 12},
        {"epoch": future, "kind": "event"},
        {"epoch": future, "kind": "nope"},
        future + 10,
        {"epoch": now - 10, "kind": "event"},
        {"epoch": now + remindplan.YEAR + 5, "kind": "event"},
    ], now)
    assert cleaned == [
        {"epoch": future, "kind": "event"},
        {"epoch": future + 10, "kind": "bill"},
    ]
    assert remindplan.push_text("bill_payby") == "Agent Betty: a bill needs paying today."
    assert remindplan.push_text("bill_due") == "Agent Betty: a bill is due today."
    assert remindplan.push_text("bill_overdue") == "Agent Betty: a bill is overdue."
    assert remindplan.push_text("event") == "Agent Betty: you have a reminder."
    assert remindplan.push_text("refresh") == "Agent Betty: open the app to refresh your reminders."
    assert remindplan.push_text("mystery") in remindplan.PUSH_SET
    assert remindplan.refresh_due(None, now, None) is False
    assert remindplan.refresh_due(now - 10 * 86400, now, None) is False
    assert remindplan.refresh_due(now - 61 * 86400, now, None) is True
    assert remindplan.refresh_due(now - 61 * 86400, now, now - 2 * 86400) is False
    assert remindplan.refresh_due(now - 61 * 86400, now, now - 8 * 86400) is True


def test_event_card_uses_a_real_date_and_shows_the_weekday():
    from ask import event_card

    card = event_card({"title": "Call", "date": "2026-12-31", "start": "15:30", "with": "Dana"})
    assert card["date"] == "2026-12-31"
    assert card["weekday"] == "Thu Dec 31"
    assert card["start"] == "15:30"
    assert card["with"] == "Dana"
    assert card["ask"] == ""
    missing = event_card({"title": "Lunch", "date": "2026-12-24", "start": ""})
    assert missing["weekday"] == "Thu Dec 24"
    assert missing["ask"] == "What time?"
    assert event_card({"title": "Add", "date": "tomorrow", "start": "09:00"}) is None
    assert event_card({"date": "2026-02-31"}) is None
    assert event_card(None) is None


def test_auto_never_picks_an_untested_pay_model_and_keeps_an_owner_pick():
    assert automodel.order("pay", "auto", pay_tested=["mistral-small:24b"]) == ["mistral-small:24b"]
    assert "tiny-test" not in automodel.order("pay", "auto", pay_tested=["mistral-small:24b", "qwen3.6:27b"])
    assert automodel.order("pay", "tiny-test", pay_tested=["mistral-small:24b"]) == []
    assert automodel.order("pay", "qwen3.6:27b", pay_tested=["mistral-small:24b", "qwen3.6:27b"]) == ["qwen3.6:27b"]
    assert automodel.order("chat", "auto", live_ids=["qwen3.6:27b"]) == []
    assert automodel.order("chat", "mistral-small:24b") == ["mistral-small:24b"]
    assert automodel.resolve_saved("") == "auto"
    assert automodel.resolve_saved("mistral-small:24b") == "mistral-small:24b"
    assert automodel.allow_fallback("pay", clicked=False) is False
    assert automodel.allow_fallback("chat", clicked=True) is False
    assert automodel.allow_fallback("chat", clicked=False) is True
    assert automodel.label("mistral-small:24b", True) == "mistral-small:24b (Auto)"


def test_a_new_business_starts_on_auto(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    me = client.get("/api/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["models"] == {"pay": "auto", "read": "auto", "review": "auto", "chat": "auto"}


def test_event_is_ciphertext_and_a_member_edits_only_their_own(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers, "246810")
    made = client.post("/api/records", headers=headers, json={
        "kind": "event", "id": "ev-1", "iv": IV, "ciphertext": CT,
    })
    assert made.status_code == 200, made.text
    listed = client.get("/api/records?kind=event", headers=headers)
    row = listed.json()["records"][0]
    assert row["writer"] == _owner.address.lower()
    assert "title" not in row
    assert CT in row["ciphertext"]
    other = Account.from_key("0x" + "33" * 32)
    invited = client.post("/api/members/invite", headers=headers, json={
        "wallet": other.address, "payment_pin": "246810",
    })
    assert invited.status_code == 200, invited.text
    _accept(client, "0x" + "33" * 32, invited.json()["business_id"])
    shared = client.post("/api/members/wrap", headers=headers, json={
        "payment_pin": "246810",
        "wraps": [{"member_id": invited.json()["id"], "wrapped_bdk": "wrapped-key-blob!!"}],
    })
    assert shared.status_code == 200, shared.text
    _person, other_headers = _sign_in(client, "0x" + "33" * 32)
    _agree_and_pin(client, other_headers, "135790")
    db_path = tmp_path / "agentbetty.db"
    con = sqlite3.connect(db_path)
    con.execute("UPDATE members SET role='member' WHERE lower(wallet)=lower(?)", (other.address,))
    con.commit()
    con.close()
    blocked = client.put("/api/records/ev-1", headers=other_headers, json={
        "kind": "event", "iv": IV, "ciphertext": CT + "x", "base_rev": made.json()["rev"],
    })
    assert blocked.status_code == 403
    own = client.post("/api/records", headers=other_headers, json={
        "kind": "event", "id": "ev-own", "iv": IV, "ciphertext": CT,
    })
    assert own.status_code == 200, own.text
    edited = client.put("/api/records/ev-own", headers=other_headers, json={
        "kind": "event", "iv": IV, "ciphertext": CT + "y", "base_rev": own.json()["rev"],
    })
    assert edited.status_code == 200, edited.text
    owner_edit = client.put("/api/records/ev-own", headers=headers, json={
        "kind": "event", "iv": IV, "ciphertext": CT + "z", "base_rev": edited.json()["rev"],
    })
    assert owner_edit.status_code == 200, owner_edit.text


def test_reminders_replace_the_plan_and_hide_plaintext(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    now = 1_800_000_000
    monkeypatch.setattr(remindplan, "clock", lambda: now)
    first = client.post("/api/reminders", headers=headers, json={"items": [
        {"epoch": now + 100, "kind": "event", "title": "Secret meeting", "vendor": "Northpier"},
        {"epoch": now + 200, "kind": "bill_due"},
        {"epoch": now + 300, "kind": "bill_payby"},
    ]})
    assert first.status_code == 200, first.text
    body = first.json()
    assert set(body) <= {"ok", "saved"}
    assert "Secret" not in first.text
    assert "Northpier" not in first.text
    second = client.post("/api/reminders", headers=headers, json={"items": [
        {"epoch": now + 400, "kind": "bill_overdue"},
    ]})
    assert second.status_code == 200, second.text
    con = sqlite3.connect(tmp_path / "agentbetty.db")
    rows = con.execute("SELECT kind FROM reminders WHERE sent=0 AND kind!='ready' AND kind!='autopay'").fetchall()
    con.close()
    assert [row[0] for row in rows] == ["bill_overdue"]
