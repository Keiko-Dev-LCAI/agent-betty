"""A critical security alert snooze needs the owner and the payment PIN."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from eth_account import Account

import server
from dates import CAP_ZONE
from tests.test_api import _accept, _agree_and_pin, _fresh, _share_vault, _sign_in

PIN = "482913"
WRONG = "710284"


def _week_ahead():
    today = datetime.now(ZoneInfo(CAP_ZONE)).date()
    return (today + timedelta(days=7)).isoformat()


def test_a_critical_snooze_needs_the_owner_and_the_pin(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, owner_headers = _sign_in(client)
    _agree_and_pin(client, owner_headers, PIN)
    approver = Account.from_key("0x" + "4b" * 32)
    invited = client.post("/api/members/invite", headers=owner_headers, json={
        "wallet": approver.address, "payment_pin": PIN,
    })
    assert invited.status_code == 200, invited.text
    company = invited.json()["business_id"]
    _accept(client, approver.key, company)
    _share_vault(client, owner_headers, invited.json()["id"])
    _approver, approver_headers = _sign_in(client, approver.key, company)
    _agree_and_pin(client, approver_headers, WRONG)
    me = client.get("/api/me", headers=owner_headers).json()
    box = server.app.state.box
    critical = box.db.add_security_alert(
        me["business_id"], "critical", "host_moved",
        "Quill Harbor pay site changed overnight.", me["wallet"],
    )
    refused = client.post(
        f"/api/alerts/security/{critical}",
        headers=approver_headers,
        json={"action": "snooze", "for": "week"},
    )
    assert refused.status_code == 403, refused.text
    assert refused.json()["detail"] == "Owner only"
    row = box.db.security_alert(me["business_id"], critical)
    assert row["status"] == "open"
    assert not row["snooze_until"]
    missing = client.post(
        f"/api/alerts/security/{critical}",
        headers=owner_headers,
        json={"action": "snooze", "for": "week"},
    )
    assert missing.status_code == 400, missing.text
    assert box.db.security_alert(me["business_id"], critical)["status"] == "open"
    wrong = client.post(
        f"/api/alerts/security/{critical}",
        headers=owner_headers,
        json={"action": "snooze", "for": "week", "payment_pin": WRONG},
    )
    assert wrong.status_code == 403, wrong.text
    assert box.db.security_alert(me["business_id"], critical)["status"] == "open"
    saved = client.post(
        f"/api/alerts/security/{critical}",
        headers=owner_headers,
        json={"action": "snooze", "for": "week", "payment_pin": PIN},
    )
    assert saved.status_code == 200, saved.text
    snoozed = box.db.security_alert(me["business_id"], critical)
    assert snoozed["status"] == "snoozed"
    assert snoozed["snooze_until"] == _week_ahead()
    note = box.db.add_security_alert(
        me["business_id"], "warning", "new_device",
        "A new device opened the kiln desk.", me["wallet"],
    )
    quiet = client.post(
        f"/api/alerts/security/{note}",
        headers=approver_headers,
        json={"action": "snooze", "for": "day"},
    )
    assert quiet.status_code == 200, quiet.text
    assert box.db.security_alert(me["business_id"], note)["status"] == "snoozed"
    actions = [item["action"] for item in box.db.activity(me["business_id"])]
    assert actions.count("alert_snooze") == 2
    client.close()
