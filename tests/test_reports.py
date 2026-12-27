"""Part C: saved reports. The server stores a schedule, never the report."""

import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from eth_account import Account

from reportsched import REPORT_TEXT, due_stamp
from tests.test_api import _accept, _agree_and_pin, _fresh, _sign_in, terms_payload

ROOT = Path(__file__).resolve().parents[1]
PIN = "482913"


@pytest.fixture()
def client(monkeypatch, tmp_path):
    return _fresh(monkeypatch, tmp_path)


def _at(year, month, day, hour, minute):
    return datetime(year, month, day, hour, minute, tzinfo=ZoneInfo("America/New_York"))


def test_due_stamp_covers_dst_weekly_and_monthly():
    assert _at(2026, 3, 9, 8, 0).utcoffset() != _at(2026, 11, 2, 8, 0).utcoffset()
    assert due_stamp(_at(2026, 3, 9, 7, 59), "America/New_York", "weekly", "08:00", 0, 1, "") is None
    assert due_stamp(_at(2026, 3, 9, 8, 0), "America/New_York", "weekly", "08:00", 0, 1, "") == "2026-03-09T08:00"
    assert due_stamp(_at(2026, 11, 2, 7, 59), "America/New_York", "weekly", "08:00", 0, 1, "") is None
    assert due_stamp(_at(2026, 11, 2, 8, 0), "America/New_York", "weekly", "08:00", 0, 1, "") == "2026-11-02T08:00"
    assert due_stamp(_at(2026, 3, 8, 12, 0), "America/New_York", "weekly", "08:00", 0, 1, "") is None
    sent = "2026-03-09T08:00"
    assert due_stamp(_at(2026, 3, 9, 8, 0), "America/New_York", "weekly", "08:00", 0, 1, sent) is None
    assert due_stamp(_at(2026, 2, 28, 8, 0), "America/New_York", "monthly", "08:00", 0, 31, "") == "2026-02-28T08:00"
    assert due_stamp(_at(2026, 1, 31, 8, 0), "America/New_York", "monthly", "08:00", 0, 31, "") == "2026-01-31T08:00"
    assert due_stamp(_at(2026, 2, 27, 8, 0), "America/New_York", "monthly", "08:00", 0, 31, "") is None
    assert due_stamp(_at(2026, 6, 15, 7, 30), "America/New_York", "daily", "07:30", 0, 1, "") == "2026-06-15T07:30"
    assert due_stamp(_at(2026, 6, 15, 7, 30), "America/New_York", "off", "07:30", 0, 1, "") is None


def test_push_text_names_nothing():
    assert REPORT_TEXT == "Agent Betty: your report is ready."
    assert "$" not in REPORT_TEXT
    assert "Monday" not in REPORT_TEXT
    source = (ROOT / "server.py").read_text(encoding="utf-8")
    assert '_push(box, item["business_id"], item["wallet"], REPORT_TEXT, "reminder")' in source
    assert 'READY_TEXT if kind == "ready"' in source
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    assert "Save as my report" in view
    assert "Who can make and schedule reports" in view
    assert 'data-action="save-report"' in view
    assert 'data-action="report-unschedule"' in view
    assert "is ready" in view
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "Scheduled reports send a \"ready\" push." in readme
    assert "Agent Betty never logs in by itself." in readme


def _setup(client):
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    me = client.get("/api/me", headers=headers)
    assert me.status_code == 200, me.text
    return headers, me.json()


def _schedule(client, headers, **over):
    body = {
        "id": "report-monday",
        "kind": "weekly",
        "time": "08:00",
        "weekday": 0,
        "day": 1,
        "tz": "America/New_York",
    }
    body.update(over)
    return client.post("/api/reports/schedule", headers=headers, json=body)


def test_server_stores_no_report_content(client):
    headers, me = _setup(client)
    saved = client.post("/api/reports/saved", headers=headers, json={
        "id": "report-morning",
    })
    assert saved.status_code == 200, saved.text
    named = client.post("/api/reports/saved", headers=headers, json={
        "id": "report-morning",
        "name": "Monday supply report",
    })
    assert named.status_code == 422, named.text
    assert named.json()["detail"] == "That request was not valid: name"
    scheduled = _schedule(client, headers)
    assert scheduled.status_code == 200, scheduled.text
    import server
    box = server.app.state.box
    row = dict(box.db.report_schedule(me["business_id"], "report-monday"))
    blob = json.dumps(row)
    assert "Monday" not in blob
    assert "Dairy" not in blob
    assert "Packaging" not in blob
    assert row["kind"] == "weekly"
    assert row["hhmm"] == "08:00"
    again = _schedule(client, headers, time="08:15")
    assert again.status_code == 200, again.text
    row = dict(box.db.report_schedule(me["business_id"], "report-monday"))
    assert row["hhmm"] == "08:15"
    assert "Monday" not in json.dumps(row)
    listed = client.get("/api/reports/schedules", headers=headers)
    assert listed.status_code == 200, listed.text
    public = json.dumps(listed.json())
    assert "Monday" not in public
    assert "Dairy" not in public
    activity = [dict(item) for item in box.db.activity(me["business_id"])]
    scheduled_rows = [item for item in activity if item["action"] == "report_scheduled"]
    assert scheduled_rows[-1]["target"] == "report-monday"
    assert "Monday" not in json.dumps(scheduled_rows[-1])
    assert "Dairy" not in json.dumps(scheduled_rows[-1])
    saved_rows = [item for item in activity if item["action"] == "report_saved"]
    assert saved_rows[-1]["target"] == "report-morning"
    assert "Morning" not in json.dumps(saved_rows[-1])
    off = _schedule(client, headers, kind="off")
    assert off.status_code == 200, off.text
    assert box.db.report_schedule(me["business_id"], "report-monday") is None
    activity = [dict(item) for item in box.db.activity(me["business_id"])]
    turned = [item for item in activity if item["action"] == "report_unscheduled"]
    assert turned[-1]["target"] == "report-monday"
    assert "Monday" not in json.dumps(turned[-1])


def test_role_without_permission_is_refused(client):
    headers, me = _setup(client)
    approver = Account.from_key("0x" + "33" * 32)
    invited = client.post("/api/members/invite", headers=headers, json={
        "wallet": approver.address, "payment_pin": PIN,
    })
    assert invited.status_code == 200, invited.text
    _accept(client, "0x" + "33" * 32, invited.json()["business_id"])
    _who, approver_headers = _sign_in(client, "0x" + "33" * 32)
    agreed = client.post("/api/terms", headers=approver_headers, json=terms_payload())
    assert agreed.status_code == 200, agreed.text
    refused = _schedule(client, approver_headers)
    assert refused.status_code == 403
    assert refused.json()["detail"] == "Not allowed"
    saved = client.post("/api/reports/saved", headers=approver_headers, json={"id": "report-monday", "name": "Monday supply report"})
    assert saved.status_code == 403
    assert saved.json()["detail"] == "Not allowed"
    import server
    assert server.app.state.box.db.report_schedule(me["business_id"], "report-monday") is None


def test_rules_save_keeps_report_roles(client):
    headers, _me = _setup(client)
    turned = client.post("/api/settings/report-roles", headers=headers, json={
        "payment_pin": PIN, "roles": ["owner", "approver"],
    })
    assert turned.status_code == 200, turned.text
    assert turned.json()["report_roles"] == ["owner", "approver"]
    saved = client.post("/api/settings/rules", headers=headers, json={"rules": {}})
    assert saved.status_code == 200, saved.text
    me = client.get("/api/me", headers=headers)
    assert me.json()["report_roles"] == ["owner", "approver"]
