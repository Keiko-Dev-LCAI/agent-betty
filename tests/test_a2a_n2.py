"""Unknown agent keys share one limit per client IP and write nothing."""

from fastapi.testclient import TestClient

from tests.test_agents_a2a import _owner, _partner, _reply, _send


def _counts(client):
    database = client.app.state.box.db
    with database.lock:
        activity = database.conn.execute("SELECT COUNT(*) AS n FROM activity").fetchone()["n"]
        tasks = database.conn.execute("SELECT COUNT(*) AS n FROM agent_tasks").fetchone()["n"]
        refused = database.conn.execute(
            "SELECT COUNT(*) AS n FROM activity WHERE action='agent_refused'"
        ).fetchone()["n"]
    return activity, tasks, refused


def test_five_hundred_unknown_keys_hit_one_ip_and_store_nothing(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENT_RATE_PER_MIN", "30")
    client, headers = _owner(monkeypatch, tmp_path)
    key, _partner_id = _partner(client, headers)
    before_activity, before_tasks, before_refused = _counts(client)
    assert before_tasks == 0
    assert before_refused == 0
    refused = 0
    busy = 0
    for index in range(500):
        text = _reply(_send(client, f"abk_made_up_{index}", "INVOICE NO: N2\nTOTAL 1.00"))
        if "does not accept" in text:
            refused += 1
        elif "Try again in a minute" in text:
            busy += 1
        else:
            raise AssertionError(text)
    assert refused == 30
    assert busy == 470
    activity, tasks, refused_rows = _counts(client)
    assert activity == before_activity
    assert tasks == 0
    assert refused_rows == 0
    other = TestClient(client.app, client=("203.0.113.9", 50000))
    other_text = _reply(_send(other, "abk_made_up_other", "INVOICE NO: N2\nTOTAL 1.00"))
    assert "does not accept" in other_text
    assert "Try again" not in other_text
    filed = _reply(_send(
        client,
        key,
        "INVOICE NO: N2-1\nFROM: NORTHPIER DAIRY\nMILK 4.00\nTOTAL 4.00",
    ))
    assert "filed invoice" in filed.lower()
    _after_activity, after_tasks, _after_refused = _counts(client)
    assert after_tasks == 1


def test_a_revoked_key_writes_no_activity_and_no_task(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    key, partner_id = _partner(client, headers)
    assert client.post(f"/api/agents/partners/{partner_id}/revoke", headers=headers).status_code == 200
    before_activity, before_tasks, before_refused = _counts(client)
    text = _reply(_send(
        client,
        key,
        "INVOICE NO: BRINE-5520\nFROM: NORTHPIER DAIRY\nOATS 6.40\nTOTAL 6.40",
    ))
    assert "does not accept" in text
    activity, tasks, refused_rows = _counts(client)
    assert activity == before_activity
    assert tasks == before_tasks
    assert refused_rows == before_refused
    assert refused_rows == 0
