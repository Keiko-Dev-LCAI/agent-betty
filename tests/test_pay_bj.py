"""Request size, shape, and rate. These inputs are not in the other tests."""

import re
import time

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

import backup
import limits
import office
from chainlog import verify_chain
from db import DB
from tests.test_api import _agree_and_pin, _fresh, _sign_in

PIN = "482913"
HEX_ID = re.compile(r"^[0-9a-f]{32}$")


def _scope(peer, forwarded=""):
    headers = []
    if forwarded:
        headers.append((b"cf-connecting-ip", forwarded.encode()))
    return {"client": (peer, 4000), "headers": headers}


def test_cloudflare_header_counts_only_from_a_cloudflare_peer(monkeypatch):
    monkeypatch.delenv("HOSTING_PROXY_NETS", raising=False)
    direct = limits.client_key(_scope("127.0.0.1"))
    spoofed = limits.client_key(_scope("127.0.0.1", "203.0.113.9"))
    assert spoofed == direct
    forwarded = limits.client_key(_scope("104.16.1.2", "203.0.113.9"))
    assert forwarded == limits.bucket_key("203.0.113.9")
    assert forwarded != limits.bucket_key("104.16.1.2")
    same = limits.bucket_key("2001:db8:1:2::1")
    assert same == limits.bucket_key("2001:db8:1:2::abcd")
    assert same != limits.bucket_key("2001:db8:1:3::1")


def test_thirty_megabytes_to_contacts_is_refused(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    huge = b'{"on":true,"pad":"' + (b"k" * (30 * 1024 * 1024)) + b'"}'
    response = client.post(
        "/api/settings/contacts",
        content=huge,
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 413, response.text
    assert "65536" in response.text
    assert "5 MB" not in response.text
    assert "2 MB" not in response.text


def test_two_thousand_nested_objects_are_refused(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    nested = '{"k":' * 2000 + "1" + "}" * 2000
    response = client.post(
        "/api/auth/nonce",
        content=nested.encode(),
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 400, response.text
    assert response.json()["detail"] == "Send JSON."


def test_record_id_with_a_newline_is_not_stored(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _who, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    made = client.post("/api/records", headers=headers, json={
        "kind": "bill",
        "id": "kelp\n4419",
        "iv": "iviviviviviviviv",
        "ciphertext": "Y2lwaGVydGV4dA==",
    })
    assert made.status_code == 422, made.text
    assert made.json()["detail"] == "That request was not valid: id"
    me = client.get("/api/me", headers=headers).json()
    import server
    assert server.app.state.box.db.record(me["business_id"], "kelp\n4419") is None
    listed = client.get("/api/records", headers=headers, params={"kind": "bill"})
    assert listed.status_code == 200, listed.text
    assert all("\n" not in row["id"] for row in listed.json()["records"])


def test_one_address_is_limited_and_another_is_not(monkeypatch, tmp_path):
    # The read burst is 100 and refills at 2 per second. Hold the limiter clock
    # so a slow health check during the full suite cannot refill before the spoof.
    monkeypatch.setattr(limits, "monotonic_now", lambda: 1_700_000_000.0)
    base = _fresh(monkeypatch, tmp_path)
    one = TestClient(base.app, client=("198.51.100.10", 4000))
    codes = [one.get("/api/health").status_code for _ in range(1000)]
    assert 429 in codes
    other = TestClient(base.app, client=("198.51.100.11", 4000))
    assert other.get("/api/health").status_code == 200
    spoofed = one.get("/api/health", headers={"CF-Connecting-IP": "203.0.113.50"})
    assert spoofed.status_code == 429


def test_spending_limit_rejects_text_and_bool(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _who, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    for cents in ("7.5", "1e2", False):
        response = client.post("/api/settings/limit", headers=headers, json={
            "payment_pin": PIN,
            "cents": cents,
        })
        assert response.status_code == 422, response.text
        assert response.json()["detail"] == "That request was not valid: cents"
    ok = client.post("/api/settings/limit", headers=headers, json={
        "payment_pin": PIN,
        "cents": 2500,
    })
    assert ok.status_code == 200, ok.text
    assert ok.json()["cents"] == 2500


def test_rules_and_autoapprove_reject_fractions(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _who, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    low = client.post("/api/settings/rules", headers=headers, json={
        "payment_pin": PIN,
        "rules": {"due_soon": {"on": True, "threshold": -999999}},
    })
    assert low.status_code == 400, low.text
    assert "whole number" in low.text
    huge = client.post("/api/settings/rules", headers=headers, json={
        "payment_pin": PIN,
        "rules": {"amount_off": {"on": True, "threshold": 10**40}},
    })
    assert huge.status_code == 422, huge.text
    assert huge.json()["detail"] == "That request was not valid: threshold"
    fraction = client.post("/api/autoapprove", headers=headers, json={
        "payment_pin": PIN,
        "vendor_id": "v-kelp-4419",
        "on": True,
        "max_cents": 12.9,
        "lead_days": 1,
    })
    assert fraction.status_code == 422, fraction.text
    assert fraction.json()["detail"] == "That request was not valid: max_cents"
    lead = client.post("/api/autoapprove", headers=headers, json={
        "payment_pin": PIN,
        "vendor_id": "v-kelp-4419",
        "on": True,
        "max_cents": 100,
        "lead_days": 1.7,
    })
    assert lead.status_code == 422, lead.text
    assert lead.json()["detail"] == "That request was not valid: lead_days"


def test_model_layout_rejects_huge_and_infinite_numbers():
    from server import reject_model_layout
    started = time.perf_counter()
    with pytest.raises(HTTPException) as huge:
        reject_model_layout('{"layout":{"table_end":9e18}}', [["kelp"]])
    assert huge.value.status_code == 400
    with pytest.raises(HTTPException) as infinite:
        reject_model_layout('{"layout":{"table_end":-Infinity}}', [["kelp"]])
    assert infinite.value.status_code == 400
    clamped = office._row_number(10**12, 4)
    assert time.perf_counter() - started < 1
    assert clamped == 4


def test_backup_activity_that_is_not_objects_is_unreadable():
    raw = backup.build_zip({
        "records": [],
        "members": [],
        "activity": [1],
        "rules": {},
    }, "kelp-4419")
    with pytest.raises(backup.BackupError) as caught:
        backup.read_zip(raw)
    assert "not readable" in caught.value.message


def test_restore_gives_imported_rows_new_ids(tmp_path):
    database = DB(tmp_path / "restore.sqlite")
    first = database.create_business("self-hosted", 10000, "{}", {})
    second = database.create_business("self-hosted", 10000, "{}", {})
    database.conn.execute(
        """INSERT INTO auto_rules(id, business_id, vendor_id, max_cents, lead_days, fingerprint, set_by, set_at, active, applied)
           VALUES(?,?,?,?,?,?,?,?,?,?)""",
        ("rule-kelp-4419", second, "v-other", 100, 1, "abc", "0x" + "ab" * 20, "2026-12-20T00:00:00Z", 1, 0),
    )
    database.conn.commit()
    payload = {
        "records": [{
            "id": "b-kelp-4419",
            "kind": "bill",
            "iv": "iviviviviviviviv",
            "ciphertext": "Y2lwaGVydGV4dA==",
        }],
        "members": [],
        "activity": [{
            "ts": "2026-12-20T00:00:00Z",
            "wallet": "0x" + "cd" * 20,
            "action": "bill_add",
            "target": "b-kelp-4419",
            "prev_hash": "GENESIS",
            "entry_hash": "abc",
        }],
        "rules": {
            "auto_rules": [{
                "id": "rule-kelp-4419",
                "vendor_id": "v-kelp-4419",
                "max_cents": 400,
                "lead_days": 1,
                "fingerprint": "def",
                "set_by": "0x" + "cd" * 20,
                "set_at": "2026-12-20T00:00:00Z",
                "active": 1,
                "applied": 2,
            }],
            "schedules": [{
                "id": "sched-kelp-4419",
                "wallet": "0x" + "cd" * 20,
                "kind": "week",
                "hhmm": "08:15",
                "weekday": 2,
                "month_day": 0,
                "tz": "UTC",
            }],
        },
    }
    result = database.restore_company(first, "0x" + "11" * 20, payload, kinds=frozenset({"bill"}))
    assert result["records"] == 1
    stored = database.records(first, "bill")
    assert len(stored) == 1
    assert stored[0]["id"] != "b-kelp-4419"
    assert HEX_ID.fullmatch(stored[0]["id"])
    imported = database.imported_activity(first)
    assert imported[0]["target"] == stored[0]["id"]
    rules = list(database.auto_rules(first))
    assert len(rules) == 1
    assert rules[0]["id"] != "rule-kelp-4419"
    assert HEX_ID.fullmatch(rules[0]["id"])
    assert rules[0]["vendor_id"] == "v-kelp-4419"
    kept = database.conn.execute(
        "SELECT id FROM auto_rules WHERE business_id=?",
        (second,),
    ).fetchone()
    assert kept["id"] == "rule-kelp-4419"
    schedules = database.report_schedules(first)
    assert schedules[0]["id"] != "sched-kelp-4419"
    assert HEX_ID.fullmatch(schedules[0]["id"])


def test_activity_backstop_clips_a_long_row(tmp_path):
    database = DB(tmp_path / "clip.sqlite")
    business_id = database.create_business("self-hosted", 10000, "{}", {})
    row = database.append_activity(
        business_id, "0x" + "ab" * 20, "note", "k" * 2000, "i" * 70000, "c" * 70000,
    )
    assert len(row["target"]) == 500
    assert len(row["details_iv"]) == limits.TEXT_CAP
    assert len(row["details_ct"]) == limits.TEXT_CAP
    assert verify_chain([dict(row)]) is True
