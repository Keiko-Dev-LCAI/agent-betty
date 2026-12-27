"""One payment is one record, written before any money moves."""

import importlib.util
import json
from pathlib import Path

from eth_account import Account

import agents_a2a
import outbound
import outside_agent
from agents_a2a import SENT_CHAIN, lcai_data_hex, lcai_value_wei, settle_lcai_pending

_spec = importlib.util.spec_from_file_location("betty_bc_a2a", Path(__file__).with_name("test_agents_a2a.py"))
_a2a = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_a2a)

_spec2 = importlib.util.spec_from_file_location("betty_bc_outside", Path(__file__).with_name("test_outside_agents.py"))
_out = importlib.util.module_from_spec(_spec2)
_spec2.loader.exec_module(_out)

PIN = _a2a._api._agree_and_pin.__defaults__[0]
ROOT = Path(__file__).resolve().parents[1]


def _inbox(client, headers):
    return client.get("/api/agents/inbox", headers=headers).json()["bills"]


def test_an_unmined_lcai_payment_stays_one_record(monkeypatch, tmp_path):
    client, headers = _a2a._owner(monkeypatch, tmp_path)
    address = Account.create().address
    key, _pid = _a2a._partner(client, headers, lcai_address=address)
    note = (
        f"INVOICE NO: CEDAR-77\nFROM: Northpier Dairy Co-op\nPay to: {address}\n"
        "Amount due 2 LCAI"
    )
    reply = _a2a._reply(_a2a._send(client, key, note))
    assert "filed" in reply.lower(), reply
    bill = _inbox(client, headers)[0]
    assert bill["status"] == "Waiting approval"
    approved = _a2a._approve_agent(client, headers, bill)
    assert approved.status_code == 200, approved.text
    bill = _inbox(client, headers)[0]
    assert bill["amount_cents"] == 0
    assert bill["lcai"] == "2"
    wallet = client.get("/api/me", headers=headers).json()["wallet"]
    tx = "0x" + "c3" * 32
    other = "0x" + "d4" * 32
    data = lcai_data_hex(bill["invoice_number"], bill["id"])
    value = lcai_value_wei("2")
    proof = (
        {"from": wallet, "to": address, "value": hex(value), "input": data},
        {"status": "0x1"},
        {
            "hash": tx,
            "status": "ok",
            "result": "success",
            "from": {"hash": wallet},
            "to": {"hash": address},
            "value": str(value),
            "raw_input": data,
        },
    )
    seen = {"n": 0}

    def fake(_tx_hash):
        seen["n"] += 1
        if seen["n"] <= 3:
            return (None, None, None)
        return proof

    monkeypatch.setattr("agents_a2a.load_lcai_proof", fake)
    body = {"bill_id": bill["id"], "payment_pin": PIN, "tx_hash": tx}
    from tests.test_s5 import mark_finished
    mark_finished(client, headers)
    recorded = client.post("/api/agents/lcai/record", headers=headers, json=body)
    assert recorded.status_code == 200, recorded.text
    assert recorded.json()["ok"] is True
    assert recorded.json()["status"] == SENT_CHAIN
    assert recorded.json()["tx_hash"] == tx
    assert recorded.json()["amount_cents"] == 0
    waiting = _inbox(client, headers)[0]
    assert waiting["status"] == SENT_CHAIN
    assert waiting["tx_hash"] == tx
    assert waiting["payable"] is False
    blocked = client.post("/api/agents/lcai/prepare", headers=headers, json={"bill_id": bill["id"], "payment_pin": PIN})
    assert blocked.status_code == 400
    mismatched = client.post("/api/agents/lcai/record", headers=headers, json={**body, "tx_hash": other})
    assert mismatched.status_code == 400
    import server

    database = server.app.state.box.db
    assert settle_lcai_pending(database) == 0
    assert settle_lcai_pending(database) == 0
    still = _inbox(client, headers)[0]
    assert still["status"] == SENT_CHAIN
    assert still["tx_hash"] == tx
    assert settle_lcai_pending(database) == 1
    paid = _inbox(client, headers)[0]
    assert paid["status"] == "Paid"
    assert paid["tx_hash"] == tx
    again = client.post("/api/agents/lcai/record", headers=headers, json=body)
    assert again.status_code == 200, again.text
    assert again.json()["status"] == "Paid"
    assert again.json()["tx_hash"] == tx
    assert "2 LCAI" in again.json()["receipt"]
    assert "0.00" not in again.json()["receipt"]
    assert client.post("/api/agents/lcai/prepare", headers=headers, json={"bill_id": bill["id"], "payment_pin": PIN}).status_code == 400
    assert len(_inbox(client, headers)) == 1
    assert seen["n"] == 4


def test_the_desk_uses_the_recorded_status_and_amount():
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    start = app.index("async function payAgentLcai")
    stop = app.index("async function refreshAlerts")
    body = app[start:stop]
    assert "amount_cents: 0" not in body
    assert "recorded.status" in body
    assert 'recorded.status !== "Paid"' in body
    assert "amount_cents: cents" in body
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    assert "This payment may have gone through, check Basescan" in view


def test_quotes_cannot_pass_the_daily_cap_together(monkeypatch, tmp_path):
    world = _out.World()
    world.quote = {"status": 200, "headers": {}, "body": _out._inband([_out._accept(amount="10000")])}
    world.receipt = _out._receipt(atomic=10000)
    client, headers, world, agent = _out._ready(monkeypatch, tmp_path, world, daily=4)
    quotes = []
    for _ in range(6):
        quoted = _out._quote(client, headers, agent["id"], text="Count the cedar pallets on dock 4.").json()
        quotes.append(quoted)
    seq = {"n": 0}

    def exchange(request):
        blob = json.dumps(request.get("json")) if request.get("json") is not None else ""
        names = {str(key).upper() for key in (request.get("headers") or {})}
        if "payment-submitted" in blob or "X-PAYMENT" in names or "PAYMENT-SIGNATURE" in names:
            seq["n"] += 1
            tx = "0x" + f"{80 + seq['n']:064x}"
            world.settle = _out._done("Cedar count is 18.", tx)
            world.receipt = _out._receipt(atomic=10000, tx=tx)
        return world(request)

    monkeypatch.setattr(outside_agent, "exchange", exchange)
    paid = 0
    refused = 0
    for quoted in quotes:
        settled = _out._settle(client, headers, quoted["quote_id"], quoted["accept"])
        if settled.status_code == 200:
            paid += 1
        else:
            refused += 1
            assert "daily cap" in settled.text
    assert paid == 4
    assert refused == 2
    pays = _out._pays(client, headers)
    assert len(pays) == 4
    assert {row["status"] for row in pays} == {"proved"}
    assert len({row["tx_hash"] for row in pays}) == 4


def test_a_timeout_after_the_authorization_stays_reserved(monkeypatch, tmp_path):
    world = _out.World()
    client, headers, world, agent = _out._ready(monkeypatch, tmp_path, world, daily=2)
    quoted = _out._quote(client, headers, agent["id"], text="Count the elm crates.").json()

    def exchange(request):
        blob = json.dumps(request.get("json")) if request.get("json") is not None else ""
        if "payment-submitted" in blob:
            raise ValueError("down")
        return world(request)

    monkeypatch.setattr(outside_agent, "exchange", exchange)
    settled = _out._settle(client, headers, quoted["quote_id"], quoted["accept"])
    assert settled.status_code == 400
    assert settled.json()["detail"] == "This payment may have gone through, check Basescan"
    pays = _out._pays(client, headers)
    assert len(pays) == 1
    assert pays[0]["status"] == "unknown"
    assert not str(pays[0]["tx_hash"]).startswith("0x")
    again = _out._quote(client, headers, agent["id"], text="Count the elm crates again.")
    assert again.status_code == 400
    assert "daily cap" in again.text


def test_a_repeated_chain_hash_is_not_a_second_payment(monkeypatch, tmp_path):
    tx = "0x" + "91" * 32
    nonce2 = "0x" + "e7" * 32
    world = _out.World()
    world.settle = _out._done("First pallet count.", tx)
    world.receipt = _out._receipt(tx=tx)
    client, headers, world, agent = _out._ready(monkeypatch, tmp_path, world)
    first_quote = _out._quote(client, headers, agent["id"], text="First cedar row.").json()
    first = _out._settle(client, headers, first_quote["quote_id"], first_quote["accept"])
    assert first.status_code == 200, first.text
    assert first.json()["tx_hash"] == tx
    world.settle = _out._done("Second pallet count.", tx)
    world.receipt = _out._receipt(tx=tx, nonce=nonce2)
    second_quote = _out._quote(client, headers, agent["id"], text="Second cedar row.").json()
    second = _out._settle(
        client,
        headers,
        second_quote["quote_id"],
        second_quote["accept"],
        payment=_out._payment(value=20000, nonce=nonce2),
    )
    assert second.status_code == 400
    assert second.json()["detail"] == outside_agent.MAYBE_ON_BASE
    pays = _out._pays(client, headers)
    assert sum(1 for row in pays if row["tx_hash"] == tx) == 1
    assert any(row["status"] == "unknown" and not str(row["tx_hash"]).startswith("0x") for row in pays)


def test_an_older_equal_transfer_is_not_this_payment(monkeypatch, tmp_path):
    old = "0x" + "6a" * 32
    world = _out.World()
    world.settle = _out._done("No chain receipt.", "")
    world.logs = [_out._log(_out.PAYER, _out.PAY_TO, 20000, old)]
    client, headers, _world, agent = _out._ready(monkeypatch, tmp_path, world)
    quoted = _out._quote(client, headers, agent["id"], text="Look up the harbor pallet.").json()
    settled = _out._settle(client, headers, quoted["quote_id"], quoted["accept"])
    assert settled.status_code == 400
    assert settled.json()["detail"] == outside_agent.MAYBE_ON_BASE
    pays = _out._pays(client, headers)
    assert len(pays) == 1
    assert pays[0]["status"] == "unknown"
    assert pays[0]["tx_hash"] != old


def test_receipt_sent_at_is_set_only_after_a_send(monkeypatch, tmp_path):
    sent = []

    def boom(url, payload, version="1.0", extension="", transport=None, resolve=None):
        raise ValueError("down")

    monkeypatch.setattr(outbound, "allowed", lambda url, resolve=None: True)
    monkeypatch.setattr(outside_agent, "send_a2a", boom)
    client, headers = _a2a._owner(monkeypatch, tmp_path)
    import server

    database = server.app.state.box.db
    business_id = client.get("/api/me", headers=headers).json()["business_id"]
    with database.lock:
        database.conn.execute(
            """INSERT INTO agent_bills(id, business_id, partner_id, vendor_id, invoice_number, amount_cents, kind, status, reply_to, created_at, payable)
               VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
            ("ag-cedar", business_id, "p1", "v1", "CEDAR-9", 1840, "site", "Approved, waiting for Betty", "", "2026-12-20T00:00:00Z", 1),
        )
        database.conn.commit()
    spec = {"bill_id": "ag-cedar", "business_id": business_id}
    receipt = {"paid_date": "2026-12-20", "conf_number": "C9"}
    agents_a2a.on_browser_paid(database, spec, receipt)
    outbound.drain()
    stored = database._one("SELECT status, receipt_sent_at FROM agent_bills WHERE id=?", ("ag-cedar",))
    assert stored["status"] == "Paid"
    assert stored["receipt_sent_at"] == ""
    with database.lock:
        database.conn.execute(
            "UPDATE agent_bills SET reply_to=? WHERE id=?",
            ("https://harbor.example/a2a", "ag-cedar"),
        )
        database.conn.commit()
    agents_a2a.on_browser_paid(database, spec, receipt)
    outbound.drain()
    stored = database._one("SELECT receipt_sent_at FROM agent_bills WHERE id=?", ("ag-cedar",))
    assert stored["receipt_sent_at"] == ""
    assert sent == []

    def ok(url, payload, version="1.0", extension="", transport=None, resolve=None):
        sent.append(url)

    monkeypatch.setattr(outside_agent, "send_a2a", ok)
    agents_a2a.on_browser_paid(database, spec, receipt)
    outbound.drain()
    stored = database._one("SELECT receipt_sent_at FROM agent_bills WHERE id=?", ("ag-cedar",))
    assert stored["receipt_sent_at"]
    assert sent == ["https://harbor.example/a2a"]
