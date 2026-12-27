"""Receipt anchor: hash, payload, Merkle proof, and a plain anchors table."""

import json
import logging
import os
import shutil
import subprocess
from pathlib import Path

from eth_account import Account

from anchor import build_tx_data, merkle_proof, merkle_root, parse_tx_data, receipt_hash, seal_receipt, verify_proof
from tests.test_api import _accept, _agree_and_pin, _bill, _fresh, _invite_approver, _share_vault, _sign_in

ROOT = Path(__file__).resolve().parents[1]

FIELDS = {
    "amount_cents": 1200,
    "bill_id": "b-nd5",
    "conf": "SB-DEMO",
    "date": "2026-12-16",
    "host": "biller.example",
    "jobs": ["practice"],
    "note": "Sample payment, practice AI",
    "screenshot_sha256": "ab" * 32,
}
SALT = bytes(range(32))


def test_same_receipt_same_hash_and_salt_is_required():
    first = receipt_hash(FIELDS, SALT)
    assert first == receipt_hash(dict(FIELDS), SALT)
    changed = dict(FIELDS)
    changed["amount_cents"] = 1201
    assert receipt_hash(changed, SALT) != first
    try:
        receipt_hash(FIELDS, b"")
    except ValueError as exc:
        assert "salt" in str(exc)
    else:
        raise AssertionError("empty salt was accepted")


def test_tx_data_round_trip():
    digest = receipt_hash(FIELDS, SALT)
    raw = build_tx_data(digest, "practice")
    assert raw.startswith(b"AGENTBETTY1")
    parsed, job = parse_tx_data(raw)
    assert parsed == digest
    assert job == "practice"
    again, job_again = parse_tx_data("0x" + raw.hex())
    assert again == digest and job_again == "practice"


def test_merkle_proof_and_a_wrong_leaf():
    leaves = [receipt_hash({**FIELDS, "conf": str(i)}, SALT) for i in range(3)]
    root = merkle_root(leaves)
    proof = merkle_proof(leaves, 1)
    assert verify_proof(leaves[1], proof, root)
    assert not verify_proof(leaves[0], proof, root)


def _rows(client, headers):
    import server

    business_id = client.get("/api/me", headers=headers).json()["business_id"]
    return business_id, [dict(row) for row in server.app.state.box.db.anchors(business_id)]


def _quiet(blob: str):
    assert "1200" not in blob
    assert "Northpier" not in blob
    assert "biller.example" not in blob


def _post_anchor(client, headers, tx_hash, receipt_hash, pin="482913", fields=None, salt=None):
    body = {
        "bill_id": "b-nd5",
        "tx_hash": tx_hash,
        "receipt_hash": receipt_hash,
        "payment_pin": pin,
    }
    if fields:
        body["bill_id"] = fields["bill_id"]
    return client.post("/api/anchors", headers=headers, json=body)


def _chain(tx_hash, data: bytes, receipt=True, sender="", status="0x1"):
    data_hex = "0x" + data.hex()
    tx = {"hash": tx_hash, "input": data_hex}
    scan = {"hash": tx_hash, "raw_input": data_hex}
    if sender:
        tx["from"] = sender
        scan["from"] = sender
    mined = {"status": status} if receipt else None
    return tx, mined, scan


def _patch_proof(monkeypatch, proof):
    monkeypatch.setattr("agents_a2a.load_lcai_proof", lambda tx_hash: proof)


def seal_paid(database, business_id, wallet, fields, salt):
    run_id = database.create_run(business_id, str(fields["bill_id"]), wallet, 8, False)
    assert run_id
    database.update_run(run_id, status="paid")
    database.note_paid_receipt(
        business_id, str(fields["bill_id"]), wallet, run_id, seal_receipt(fields, salt)["inner"],
    )
    return run_id


def _owner(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="self-hosted")
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    return client, headers


def test_a_demo_refuses_a_transaction_hash_without_asking_the_chain(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="demo")
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    called = []
    monkeypatch.setattr("agents_a2a.load_lcai_proof", lambda tx_hash: called.append(tx_hash))
    posted = _post_anchor(client, headers, "0x" + "cd" * 32, "cd" * 32)
    assert posted.status_code == 400, posted.text
    assert posted.json()["detail"] == "A demo does not make a real payment."
    assert called == []


def test_a_fake_hash_is_refused_and_stores_nothing(monkeypatch, tmp_path, caplog):
    caplog.set_level(logging.INFO)
    client, headers = _owner(monkeypatch, tmp_path)
    me = client.get("/api/me", headers=headers).json()
    import server
    seal_paid(server.app.state.box.db, me["business_id"], me["wallet"], FIELDS, SALT)
    _patch_proof(monkeypatch, (None, None, None))
    posted = _post_anchor(client, headers, "0x" + "ab" * 32, "ab" * 32)
    assert posted.status_code == 400, posted.text
    assert "not found" in posted.text.lower()
    _business, rows = _rows(client, headers)
    assert rows == []
    _quiet(posted.text + caplog.text)


def test_a_real_tx_that_is_not_an_anchor_is_refused(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    me = client.get("/api/me", headers=headers).json()
    import server
    seal_paid(server.app.state.box.db, me["business_id"], me["wallet"], FIELDS, SALT)
    tx_hash = "0x" + "12" * 32
    _patch_proof(monkeypatch, _chain(tx_hash, bytes.fromhex("1234")))
    posted = _post_anchor(client, headers, tx_hash, "ab" * 32)
    assert posted.status_code == 400, posted.text
    assert "not an Agent Betty anchor" in posted.text
    _business, rows = _rows(client, headers)
    assert rows == []


def test_an_anchor_for_a_different_receipt_is_refused(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    me = client.get("/api/me", headers=headers).json()
    import server
    seal_paid(server.app.state.box.db, me["business_id"], me["wallet"], FIELDS, SALT)
    tx_hash = "0x" + "34" * 32
    other = build_tx_data(b"\x11" * 32, "practice")
    _patch_proof(monkeypatch, _chain(tx_hash, other))
    posted = _post_anchor(client, headers, tx_hash, "ab" * 32)
    assert posted.status_code == 400, posted.text
    assert "different receipt" in posted.text
    _business, rows = _rows(client, headers)
    assert rows == []


def test_a_correct_anchor_is_saved_without_amounts_or_names(monkeypatch, tmp_path, caplog):
    caplog.set_level(logging.INFO)
    client, headers = _owner(monkeypatch, tmp_path)
    _bill(client, headers, "b-nd5")
    sender = client.get("/api/me", headers=headers).json()["wallet"]
    import server
    seal_paid(server.app.state.box.db, client.get("/api/me", headers=headers).json()["business_id"], sender, FIELDS, SALT)
    tx_hash = "0x" + "56" * 32
    digest = receipt_hash(FIELDS, SALT)
    receipt = digest.hex()
    _patch_proof(monkeypatch, _chain(tx_hash, build_tx_data(digest, "practice"), sender=sender))
    posted = _post_anchor(client, headers, tx_hash, receipt, fields=FIELDS, salt=SALT)
    assert posted.status_code == 200, posted.text
    body = posted.json()
    assert set(body) == {"ok", "bill_id", "tx_hash", "created_at", "checked"}
    assert body["checked"] is True
    _business, rows = _rows(client, headers)
    assert len(rows) == 1
    assert set(rows[0]) == {"id", "business_id", "bill_id", "tx_hash", "created_at", "checked"}
    assert rows[0]["checked"] == 1
    listed = client.get("/api/anchors", headers=headers)
    assert listed.status_code == 200, listed.text
    assert listed.json()["anchors"][0]["checked"] is True
    _quiet(json.dumps(rows) + posted.text + listed.text + caplog.text)


def test_an_approver_who_did_not_pay_cannot_anchor_and_the_payer_can(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    me = client.get("/api/me", headers=headers)
    assert me.status_code == 200, me.text
    business_id = me.json()["business_id"]
    approver = Account.from_key("0x" + "22" * 32)
    invited = _invite_approver(client, headers, approver.address)
    _accept(client, approver.key, invited["business_id"])
    _share_vault(client, headers, invited["id"])
    _payer, payer_headers = _sign_in(client, approver.key, business_id)
    _agree_and_pin(client, payer_headers, "135792")
    _bill(client, headers, "b-nd5")
    tx_hash = "0x" + "78" * 32
    digest = receipt_hash(FIELDS, SALT)
    receipt = digest.hex()
    _patch_proof(monkeypatch, _chain(tx_hash, build_tx_data(digest, "practice"), sender=approver.address))
    refused = _post_anchor(client, payer_headers, tx_hash, receipt, pin="135792", fields=FIELDS, salt=SALT)
    assert refused.status_code == 403, refused.text
    _business, rows = _rows(client, headers)
    assert rows == []
    import server

    run_id = server.app.state.box.db.create_run(business_id, "b-nd5", approver.address, 5, False)
    assert run_id
    server.app.state.box.db.update_run(run_id, status="paid")
    server.app.state.box.db.note_paid_receipt(
        business_id, "b-nd5", approver.address, run_id, seal_receipt(FIELDS, SALT)["inner"],
    )
    saved = _post_anchor(client, payer_headers, tx_hash, receipt, pin="135792", fields=FIELDS, salt=SALT)
    assert saved.status_code == 200, saved.text
    assert saved.json()["checked"] is True
    _business, rows = _rows(client, headers)
    assert len(rows) == 1
    assert rows[0]["checked"] == 1


def test_a_receipt_is_sent_only_when_the_bill_is_paid(monkeypatch, tmp_path):
    sent = []
    import outbound
    monkeypatch.setattr(outbound, "allowed", lambda url, resolve=None: True)
    monkeypatch.setattr("outside_agent.send_a2a", lambda url, payload, version, mode=None: sent.append((url, payload)))
    client = _fresh(monkeypatch, tmp_path)
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    business_id, _rows_now = _rows(client, headers)
    import server

    database = server.app.state.box.db
    with database.lock:
        database.conn.execute(
            """INSERT INTO agent_bills(id, business_id, partner_id, vendor_id, invoice_number, amount_cents, kind, status, reply_to, created_at, payable)
               VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
            ("ag-ao1", business_id, "p1", "v1", "INV-1", 100, "site", "Approved, waiting for Betty", "https://supplier.example/a2a", "2026-12-19T00:00:00Z", 1),
        )
        database.conn.commit()
    import agents_a2a

    agents_a2a.on_anchor(database, business_id, "ag-ao1", "0x" + "ab" * 32, "cd" * 32)
    outbound.drain()
    assert sent == []
    stored = database._one("SELECT status, anchor_tx, receipt_sent_at FROM agent_bills WHERE id=?", ("ag-ao1",))
    assert stored["anchor_tx"] == "0x" + "ab" * 32
    assert stored["receipt_sent_at"] == ""
    with database.lock:
        database.conn.execute("UPDATE agent_bills SET status='Paid' WHERE id=?", ("ag-ao1",))
        database.conn.commit()
    agents_a2a.on_anchor(database, business_id, "ag-ao1", "0x" + "ab" * 32, "cd" * 32)
    outbound.drain()
    assert len(sent) == 1
    assert sent[0][0] == "https://supplier.example/a2a"
    assert "INV-1" in json.dumps(sent[0][1])


def test_verified_label_needs_a_checked_anchor():
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    assert "function anchorMark" in view
    assert "Not checked yet" in view
    assert "Verified on Lightchain" in view
    assert "anchorMark" in app
    assert "payment_pin: pin" in app
    assert "Verified on Lightchain" not in app


def test_browser_hash_matches_python():
    node = shutil.which("node")
    assert node, "node is required to check the anchor hash"
    digest = receipt_hash(FIELDS, SALT)
    raw = build_tx_data(digest, "practice")
    leaves = [receipt_hash({**FIELDS, "conf": str(i)}, SALT) for i in range(3)]
    root = merkle_root(leaves)
    proof = merkle_proof(leaves, 1)
    spec = {
        "fields": FIELDS,
        "salt": SALT.hex(),
        "hash": digest.hex(),
        "tx": "0x" + raw.hex(),
        "leaves": [leaf.hex() for leaf in leaves],
        "root": root.hex(),
        "proof": proof,
    }
    script = """
import { merkleRootHex, proofMatches, receiptHashHex, txDataHex } from "./static/js/anchor.js";
const spec = JSON.parse(process.env.ANCHOR_SPEC);
const hash = await receiptHashHex(spec.fields, spec.salt);
if (hash !== spec.hash) { console.error("hash", hash); process.exit(2); }
const tx = txDataHex(hash, "practice");
if (tx !== spec.tx) { console.error("tx", tx); process.exit(3); }
const root = await merkleRootHex(spec.leaves);
if (root !== spec.root) { console.error("root", root); process.exit(4); }
if (!(await proofMatches(spec.leaves[1], spec.proof, spec.root))) process.exit(5);
console.log("ok");
"""
    env = dict(os.environ)
    env["ANCHOR_SPEC"] = json.dumps(spec)
    ran = subprocess.run([node, "--input-type=module", "--eval", script], cwd=ROOT, capture_output=True, text=True, check=False, env=env)  # noqa: S603  argument list is written here; the shell is not used
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"
