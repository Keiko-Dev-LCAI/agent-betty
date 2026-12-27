"""A mismatched LCAI payment is saved and cannot be paid again."""

import importlib.util
from pathlib import Path

from eth_account import Account

from agents_a2a import CHAIN_REVIEW, lcai_data_hex, lcai_value_wei

_spec = importlib.util.spec_from_file_location("betty_j_a2a", Path(__file__).with_name("test_agents_a2a.py"))
_a2a = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_a2a)

PIN = _a2a._api._agree_and_pin.__defaults__[0]


def test_a_wrong_amount_is_saved_and_a_second_pay_is_refused(monkeypatch, tmp_path):
    client, headers = _a2a._owner(monkeypatch, tmp_path)
    address = Account.create().address
    key, _pid = _a2a._partner(client, headers, lcai_address=address)
    note = (
        f"INVOICE NO: HARBOR-4419\nFROM: Northpier Dairy Co-op\nPay to: {address}\n"
        "Amount due 9 LCAI"
    )
    reply = _a2a._reply(_a2a._send(client, key, note))
    assert "filed" in reply.lower(), reply
    bill = client.get("/api/agents/inbox", headers=headers).json()["bills"][0]
    assert bill["lcai"] == "9"
    assert bill["status"] == "Waiting approval"
    approved = _a2a._approve_agent(client, headers, bill)
    assert approved.status_code == 200, approved.text
    bill = client.get("/api/agents/inbox", headers=headers).json()["bills"][0]
    assert bill["status"] != "Paid"
    wallet = client.get("/api/me", headers=headers).json()["wallet"]
    tx = "0x" + "91" * 32
    other = "0x" + "6e" * 32
    data = lcai_data_hex(bill["invoice_number"], bill["id"])
    value = lcai_value_wei("9")
    proof = (
        {"from": wallet, "to": address, "value": hex(value + 7), "input": data},
        {"status": "0x1"},
        {
            "hash": tx,
            "status": "ok",
            "result": "success",
            "from": {"hash": wallet},
            "to": {"hash": address},
            "value": str(value + 7),
            "raw_input": data,
        },
    )
    monkeypatch.setattr("agents_a2a.load_lcai_proof", lambda _tx: proof)
    body = {"bill_id": bill["id"], "payment_pin": PIN, "tx_hash": tx}
    from tests.test_s5 import mark_finished
    mark_finished(client, headers)
    recorded = client.post("/api/agents/lcai/record", headers=headers, json=body)
    assert recorded.status_code == 200, recorded.text
    assert recorded.json()["ok"] is False
    assert recorded.json()["status"] == CHAIN_REVIEW
    assert recorded.json()["status"] != "Paid"
    assert recorded.json()["tx_hash"] == tx
    saved = client.get("/api/agents/inbox", headers=headers).json()["bills"][0]
    assert saved["status"] == CHAIN_REVIEW
    assert saved["tx_hash"] == tx
    assert saved["payable"] is False
    assert client.post("/api/agents/lcai/prepare", headers=headers, json={"bill_id": bill["id"], "payment_pin": PIN}).status_code == 400
    mismatched = client.post("/api/agents/lcai/record", headers=headers, json={**body, "tx_hash": other})
    assert mismatched.status_code == 400
    assert len(client.get("/api/agents/inbox", headers=headers).json()["bills"]) == 1
