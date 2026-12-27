"""Outside-agent reply links stay on the checked host and the proved transaction."""

import json

import outside_agent
from tests.test_api import _agree_and_pin, _fresh, _sign_in

PIN = "375192"
HOST = "slip.flint-harbor.example"
OWN = "https://slip.flint-harbor.example/r/slip-5509"
OTHER = "http://other.flint-harbor.example/r/slip-5509"
DATA = "data:text/html,pay-again-5509"
SHORT = "0x" + "c7" * 31 + "c"
PROVED = "0x" + "d8" * 32


def test_a_reply_link_stays_plain_until_the_host_and_the_chain_check_pass():
    http_other = outside_agent.checked_reply(
        json.dumps({"receipt_url": OTHER, "transaction": SHORT}), HOST, "",
    )
    assert http_other == {"link_receipt": "", "link_tx": ""}
    data_link = outside_agent.checked_reply(
        json.dumps({"receipt_url": DATA, "transaction": SHORT}), HOST, SHORT,
    )
    assert data_link == {"link_receipt": "", "link_tx": ""}
    own = outside_agent.checked_reply(
        json.dumps({"receipt_url": OWN, "transaction": SHORT}), HOST, "",
    )
    assert own["link_receipt"] == OWN
    assert own["link_tx"] == ""
    missed = "0x" + "e9" * 32
    kept = outside_agent.checked_reply(
        json.dumps({"receipt_url": OWN, "transaction": missed}), HOST, PROVED,
    )
    assert kept["link_receipt"] == OWN
    assert kept["link_tx"] == PROVED
    assert missed not in kept["link_tx"]


def test_a_saved_pay_returns_only_the_checked_link(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="demo")
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    me = client.get("/api/me", headers=headers).json()
    import server

    database = server.app.state.box.db
    outside_agent.ensure(database)
    answer = json.dumps({"receipt_url": OWN, "transaction": SHORT, "verdict": "pass"})
    with database.lock:
        database.conn.execute(
            """INSERT INTO outside_pays(
                 id, business_id, bill_id, agent_name, skill_id, amount_atomic, pay_to, tx_hash,
                 answer, answer_sha, receipt, flagged, day, created_at, status, agent_host)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                "op-flint-5509", me["business_id"], "b-flint-5509", "Flint desk", "slip-check",
                20000, "flint-payee", PROVED, answer, "ab" * 32, "", 0,
                "2026-12-22", "2026-12-22T04:30:00Z", "proved", HOST,
            ),
        )
        database.conn.commit()
    rows = outside_agent.list_pays(database, me["business_id"])
    assert len(rows) == 1
    assert rows[0]["link_receipt"] == OWN
    assert rows[0]["link_tx"] == PROVED
    assert rows[0]["basescan"].endswith(PROVED)
    with database.lock:
        database.conn.execute(
            "UPDATE outside_pays SET answer=?, tx_hash=?, status='proved' WHERE id=?",
            (json.dumps({"receipt_url": OTHER, "transaction": SHORT}), SHORT, "op-flint-5509"),
        )
        database.conn.commit()
    listed = outside_agent.list_pays(database, me["business_id"])
    assert listed[0]["link_receipt"] == ""
    assert listed[0]["link_tx"] == ""
    assert listed[0]["basescan"] == ""
    client.close()
