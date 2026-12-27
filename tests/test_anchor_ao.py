"""An anchor has to be this bill's successful receipt from this wallet."""

import json
import os
import subprocess
from pathlib import Path

from anchor import build_tx_data, receipt_hash
from tests.test_anchor import seal_paid
from tests.test_api import _agree_and_pin, _bill, _fresh, _sign_in

ROOT = Path(__file__).resolve().parents[1]

BILL = "bill-kiln-4418"
OTHER = "bill-slate-5520"
SALT = bytes(range(1, 33))
FIELDS = {
    "amount_cents": 33750,
    "bill_id": BILL,
    "conf": "KL-4418-OK",
    "date": "2026-11-04",
    "host": "pay.kiln-glass.example",
    "jobs": ["job-kiln-4418"],
    "note": "Kiln glass receipt",
    "screenshot_sha256": "",
}


def _owner(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="self-hosted")
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    wallet = client.get("/api/me", headers=headers).json()["wallet"]
    return client, headers, wallet


def _chain(tx_hash, data: bytes, sender: str, status="0x1", scan_from=None):
    data_hex = "0x" + data.hex()
    tx = {"hash": tx_hash, "input": data_hex, "from": sender}
    scan = {
        "hash": tx_hash,
        "raw_input": data_hex,
        "from": sender if scan_from is None else scan_from,
    }
    return tx, {"status": status}, scan


def _patch(monkeypatch, proof):
    monkeypatch.setattr("agents_a2a.load_lcai_proof", lambda tx_hash: proof)


def _rows(client, headers):
    import server

    business_id = client.get("/api/me", headers=headers).json()["business_id"]
    return business_id, [dict(row) for row in server.app.state.box.db.anchors(business_id)]


def _post(client, headers, tx_hash, fields, salt, pin="482913"):
    digest = receipt_hash(fields, salt).hex()
    posted = client.post("/api/anchors", headers=headers, json={
        "bill_id": fields["bill_id"],
        "tx_hash": tx_hash,
        "receipt_hash": digest,
        "payment_pin": pin,
    })
    return posted, digest


def test_a_reverted_anchor_is_refused(monkeypatch, tmp_path):
    client, headers, wallet = _owner(monkeypatch, tmp_path)
    _bill(client, headers, BILL)
    import server
    seal_paid(server.app.state.box.db, client.get("/api/me", headers=headers).json()["business_id"], wallet, FIELDS, SALT)
    digest = receipt_hash(FIELDS, SALT)
    tx_hash = "0x" + "91" * 32
    _patch(monkeypatch, _chain(tx_hash, build_tx_data(digest, "job-kiln-4418"), wallet, status="0x0"))
    posted, _digest = _post(client, headers, tx_hash, FIELDS, SALT)
    assert posted.status_code == 400, posted.text
    assert "did not succeed" in posted.text.lower()
    _business, rows = _rows(client, headers)
    assert rows == []


def test_an_anchor_from_another_wallet_is_refused(monkeypatch, tmp_path):
    client, headers, wallet = _owner(monkeypatch, tmp_path)
    _bill(client, headers, BILL)
    import server
    seal_paid(server.app.state.box.db, client.get("/api/me", headers=headers).json()["business_id"], wallet, FIELDS, SALT)
    digest = receipt_hash(FIELDS, SALT)
    tx_hash = "0x" + "a3" * 32
    other = "0x" + "44" * 20
    _patch(monkeypatch, _chain(tx_hash, build_tx_data(digest, "job-kiln-4418"), other))
    posted, _digest = _post(client, headers, tx_hash, FIELDS, SALT)
    assert posted.status_code == 400, posted.text
    assert "your wallet" in posted.text.lower()
    scan_hash = "0x" + "b7" * 32
    _patch(monkeypatch, _chain(
        scan_hash, build_tx_data(digest, "job-kiln-4418"), wallet, scan_from="0x" + "55" * 20,
    ))
    disagreed, _digest = _post(client, headers, scan_hash, FIELDS, SALT)
    assert disagreed.status_code == 400, disagreed.text
    assert "your wallet" in disagreed.text.lower()
    _business, rows = _rows(client, headers)
    assert rows == []
    assert wallet.lower() != other


def test_a_receipt_for_another_bill_is_refused(monkeypatch, tmp_path):
    client, headers, wallet = _owner(monkeypatch, tmp_path)
    _bill(client, headers, BILL)
    import server
    seal_paid(server.app.state.box.db, client.get("/api/me", headers=headers).json()["business_id"], wallet, FIELDS, SALT)
    other_fields = dict(FIELDS)
    other_fields["bill_id"] = OTHER
    other_fields["conf"] = "SL-5520-OK"
    digest = receipt_hash(other_fields, SALT)
    tx_hash = "0x" + "c5" * 32
    _patch(monkeypatch, _chain(tx_hash, build_tx_data(digest, "job-kiln-4418"), wallet))
    posted = client.post("/api/anchors", headers=headers, json={
        "bill_id": BILL,
        "tx_hash": tx_hash,
        "receipt_hash": digest.hex(),
        "payment_pin": "482913",
    })
    assert posted.status_code == 400, posted.text
    assert "different receipt" in posted.text.lower()
    _business, rows = _rows(client, headers)
    assert rows == []


def test_a_bill_from_another_business_is_refused(monkeypatch, tmp_path):
    client, headers, wallet = _owner(monkeypatch, tmp_path)
    digest = receipt_hash(FIELDS, SALT)
    tx_hash = "0x" + "d2" * 32
    _patch(monkeypatch, _chain(tx_hash, build_tx_data(digest, "job-kiln-4418"), wallet))
    posted, _digest = _post(client, headers, tx_hash, FIELDS, SALT)
    assert posted.status_code == 400, posted.text
    assert "not on this business" in posted.text.lower()
    _business, rows = _rows(client, headers)
    assert rows == []


def test_a_stored_receipt_hash_is_not_replaced_or_pushed(monkeypatch, tmp_path):
    sent = []
    import outbound
    monkeypatch.setattr(outbound, "allowed", lambda url, resolve=None: True)
    monkeypatch.setattr("outside_agent.send_a2a", lambda url, payload, version, mode=None: sent.append((url, payload)))
    client, headers, wallet = _owner(monkeypatch, tmp_path)
    business_id, _existing = _rows(client, headers)
    agent_fields = dict(FIELDS)
    agent_fields["bill_id"] = "ag-kiln-4418"
    kept = receipt_hash(agent_fields, SALT)
    later = dict(agent_fields)
    later["conf"] = "KL-4418-LATER"
    replaced = receipt_hash(later, SALT)
    import server

    database = server.app.state.box.db
    with database.lock:
        database.conn.execute(
            """INSERT INTO agent_bills(
                 id, business_id, partner_id, vendor_id, invoice_number, amount_cents, kind, status,
                 reply_to, created_at, payable, receipt_hash)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                "ag-kiln-4418", business_id, "p-kiln", "v-kiln", "KL-4418", 33750, "site", "Paid",
                "https://partner.kiln-glass.example/a2a", "2026-11-04T00:00:00Z", 1, kept.hex(),
            ),
        )
        database.conn.commit()
    seal_paid(database, business_id, wallet, agent_fields, SALT)
    tx_hash = "0x" + "e4" * 32
    _patch(monkeypatch, _chain(tx_hash, build_tx_data(replaced, "job-kiln-4418"), wallet))
    refused, _digest = _post(client, headers, tx_hash, later, SALT)
    assert refused.status_code == 400, refused.text
    assert "different receipt" in refused.text.lower()
    outbound.drain()
    assert sent == []
    stored = database._one("SELECT receipt_hash, anchor_tx FROM agent_bills WHERE id=?", ("ag-kiln-4418",))
    assert stored["receipt_hash"] == kept.hex()
    assert stored["anchor_tx"] == ""
    _business, rows = _rows(client, headers)
    assert rows == []
    import agents_a2a

    agents_a2a.on_anchor(database, business_id, "ag-kiln-4418", "0x" + "e4" * 32, replaced.hex())
    outbound.drain()
    assert sent == []
    stored = database._one("SELECT receipt_hash, anchor_tx FROM agent_bills WHERE id=?", ("ag-kiln-4418",))
    assert stored["receipt_hash"] == kept.hex()
    assert stored["anchor_tx"] == ""
    good_hash = "0x" + "f6" * 32
    _patch(monkeypatch, _chain(good_hash, build_tx_data(kept, "job-kiln-4418"), wallet))
    saved, digest = _post(client, headers, good_hash, agent_fields, SALT)
    assert saved.status_code == 200, saved.text
    assert digest == kept.hex()
    outbound.drain()
    assert len(sent) == 1
    assert sent[0][0] == "https://partner.kiln-glass.example/a2a"
    notice = json.dumps(sent[0][1])
    assert f"https://lightscan.app/tx/{good_hash}" in notice
    assert kept.hex() in notice
    assert replaced.hex() not in notice
    assert "KL-4418-LATER" not in notice
    assert SALT.hex() not in notice
    assert "pay.kiln-glass.example" not in notice
    assert "Kiln glass receipt" not in notice
    stored = database._one("SELECT receipt_hash FROM agent_bills WHERE id=?", ("ag-kiln-4418",))
    assert stored["receipt_hash"] == kept.hex()


def test_client_verify_rejects_another_sender_and_a_reverted_tx():
    node = subprocess.run(["node", "--version"], capture_output=True, text=True, check=False)  # noqa: S607  the program name is a fixed tool, not a request value
    assert node.returncode == 0, node.stderr
    script = """
import { anchorGate } from "./static/js/anchor.js";
const wallet = "0x" + "11".repeat(20);
const other = "0x" + "22".repeat(20);
const mined = { blockTime: "2026-11-04", pending: false, input: "0x", status: "0x1" };
const wrongFrom = anchorGate({ ...mined, from: other }, wallet);
if (wrongFrom.ok) process.exit(2);
const reverted = anchorGate({ ...mined, from: wallet, status: "0x0" }, wallet);
if (reverted.ok || !/succeed/i.test(reverted.text || "")) process.exit(3);
console.log("ok");
"""
    env = dict(os.environ)
    ran = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        ["node", "--input-type=module", "--eval", script],  # noqa: S607  the program name is a fixed tool, not a request value
        cwd=ROOT, capture_output=True, text=True, check=False, env=env,
    )
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"
