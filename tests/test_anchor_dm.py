"""A receipt anchor follows the paid run, the payer, and one confirm."""

import json
from pathlib import Path

from eth_account import Account

from anchor import build_tx_data, receipt_hash, seal_receipt
from tests.bzutil import call_js, js_dir
from tests.test_api import _agree_and_pin, _bill, _fresh, _sign_in
from tests.test_anchor import seal_paid

ROOT = Path(__file__).resolve().parents[1]
PIN = "572046"
SALT = bytes(range(8, 40))
BILL = "b-cedar-8812"
OTHER = "b-maple-2291"
FIELDS = {
    "amount_cents": 8640,
    "bill_id": BILL,
    "conf": "CR-8812-OK",
    "date": "2026-08-14",
    "host": "pay.cedar-glass.example",
    "jobs": ["job-cedar-8812"],
    "note": "Cedar glass receipt",
    "screenshot_sha256": "",
}


def _owner(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="self-hosted")
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    me = client.get("/api/me", headers=headers).json()
    return client, headers, me


def _chain(tx_hash, data: bytes, sender: str, status="0x1"):
    data_hex = "0x" + data.hex()
    tx = {"hash": tx_hash, "input": data_hex, "from": sender}
    scan = {"hash": tx_hash, "raw_input": data_hex, "from": sender}
    return tx, {"status": status}, scan


def _patch(monkeypatch, proof):
    monkeypatch.setattr("agents_a2a.load_lcai_proof", lambda tx_hash: proof)


def _post(client, headers, bill_id, tx_hash, proof="", pin=""):
    body = {"bill_id": bill_id, "tx_hash": tx_hash, "receipt_hash": "ee" * 32}
    if proof:
        body["anchor_proof"] = proof
    if pin:
        body["payment_pin"] = pin
    return client.post("/api/anchors", headers=headers, json=body)


def test_a_paid_bill_is_checked_and_the_same_tx_is_refused_for_another_bill(monkeypatch, tmp_path):
    client, headers, me = _owner(monkeypatch, tmp_path)
    import server

    database = server.app.state.box.db
    seal_paid(database, me["business_id"], me["wallet"], FIELDS, SALT)
    other = dict(FIELDS)
    other["bill_id"] = OTHER
    other["conf"] = "MP-2291-OK"
    seal_paid(database, me["business_id"], me["wallet"], other, SALT)
    digest = receipt_hash(FIELDS, SALT)
    tx_hash = "0x" + "c3" * 32
    _patch(monkeypatch, _chain(tx_hash, build_tx_data(digest, "job-cedar-8812"), me["wallet"]))
    saved = _post(client, headers, BILL, tx_hash, pin=PIN)
    assert saved.status_code == 200, saved.text
    assert saved.json()["checked"] is True
    refused = _post(client, headers, OTHER, tx_hash, pin=PIN)
    assert refused.status_code == 400, refused.text
    assert "different receipt" in refused.text.lower()
    rows = list(database.anchors(me["business_id"]))
    assert len(rows) == 1
    assert rows[0]["bill_id"] == BILL
    assert rows[0]["checked"] == 1


def test_a_reverted_tx_another_wallet_and_an_unpaid_bill_are_refused(monkeypatch, tmp_path):
    client, headers, me = _owner(monkeypatch, tmp_path)
    import server

    database = server.app.state.box.db
    seal_paid(database, me["business_id"], me["wallet"], FIELDS, SALT)
    digest = receipt_hash(FIELDS, SALT)
    raw = build_tx_data(digest, "job-cedar-8812")
    reverted = "0x" + "d4" * 32
    _patch(monkeypatch, _chain(reverted, raw, me["wallet"], status="0x0"))
    stopped = _post(client, headers, BILL, reverted, pin=PIN)
    assert stopped.status_code == 400, stopped.text
    assert "did not succeed" in stopped.text.lower()
    other_tx = "0x" + "e5" * 32
    stranger = Account.create()
    _patch(monkeypatch, _chain(other_tx, raw, stranger.address))
    wrong = _post(client, headers, BILL, other_tx, pin=PIN)
    assert wrong.status_code == 400, wrong.text
    assert "your wallet" in wrong.text.lower()
    _bill(client, headers, "b-unpaid-4408")
    unpaid_tx = "0x" + "f6" * 32
    _patch(monkeypatch, _chain(unpaid_tx, raw, me["wallet"]))
    unpaid = _post(client, headers, "b-unpaid-4408", unpaid_tx, pin=PIN)
    assert unpaid.status_code == 400, unpaid.text
    assert "not paid" in unpaid.text.lower()
    assert list(database.anchors(me["business_id"])) == []


def test_the_request_hash_is_not_stored_or_pushed(monkeypatch, tmp_path):
    sent = []
    import outbound
    monkeypatch.setattr(outbound, "allowed", lambda url, resolve=None: True)
    monkeypatch.setattr("outside_agent.send_a2a", lambda url, payload, version, mode=None: sent.append(payload))
    client, headers, me = _owner(monkeypatch, tmp_path)
    import server

    database = server.app.state.box.db
    seal_paid(database, me["business_id"], me["wallet"], FIELDS, SALT)
    with database.lock:
        database.conn.execute(
            """INSERT INTO agent_bills(
                 id, business_id, partner_id, vendor_id, invoice_number, amount_cents, kind, status,
                 reply_to, created_at, payable, receipt_hash)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                BILL, me["business_id"], "p-cedar", "v-cedar", "CR-8812", 8640, "site", "Paid",
                "https://partner.cedar-glass.example/a2a", "2026-08-14T00:00:00Z", 1, "",
            ),
        )
        database.conn.commit()
    digest = receipt_hash(FIELDS, SALT)
    tx_hash = "0x" + "a7" * 32
    _patch(monkeypatch, _chain(tx_hash, build_tx_data(digest, "job-cedar-8812"), me["wallet"]))
    saved = _post(client, headers, BILL, tx_hash, pin=PIN)
    assert saved.status_code == 200, saved.text
    outbound.drain()
    stored = database._one("SELECT receipt_hash, anchor_tx FROM agent_bills WHERE id=?", (BILL,))
    assert stored["receipt_hash"] == digest.hex()
    assert stored["anchor_tx"] == tx_hash
    assert len(sent) == 1
    notice = json.dumps(sent[0])
    assert f"https://lightscan.app/tx/{tx_hash}" in notice
    assert digest.hex() in notice
    assert "ee" * 32 not in notice
    assert "CR-8812-OK" not in notice
    assert "pay.cedar-glass.example" not in notice
    assert "Cedar glass receipt" not in notice
    assert SALT.hex() not in notice
    assert stored["receipt_hash"] != "ee" * 32


def test_confirm_proof_anchors_with_one_pin_check(monkeypatch, tmp_path):
    client, headers, me = _owner(monkeypatch, tmp_path)
    import server

    database = server.app.state.box.db
    run_id = database.create_run(me["business_id"], BILL, me["wallet"], 8, False)
    assert run_id
    database.update_run(run_id, status="paid")
    database.note_paid_receipt(
        me["business_id"], BILL, me["wallet"], run_id, seal_receipt(FIELDS, SALT)["inner"],
    )
    calls = {"n": 0}
    real = server._check_pin

    def wrapped(box, member, pin):
        calls["n"] += 1
        return real(box, member, pin)

    monkeypatch.setattr(server, "_check_pin", wrapped)
    monkeypatch.setattr("payrun.submit_confirm", lambda db, business_id, run_id: {"id": run_id, "status": "running"})
    digest = receipt_hash(FIELDS, SALT)
    tx_hash = "0x" + "b8" * 32
    _patch(monkeypatch, _chain(tx_hash, build_tx_data(digest, "job-cedar-8812"), me["wallet"]))
    confirmed = client.post(f"/api/runs/{run_id}/confirm", headers=headers, json={"payment_pin": PIN})
    assert confirmed.status_code == 200, confirmed.text
    proof = confirmed.json().get("anchor_proof") or ""
    assert proof
    assert calls["n"] == 1
    fetched = client.get(f"/api/runs/{run_id}", headers=headers)
    assert fetched.status_code == 200, fetched.text
    assert "anchor_proof" not in fetched.json()
    saved = _post(client, headers, BILL, tx_hash, proof=proof)
    assert saved.status_code == 200, saved.text
    assert saved.json()["checked"] is True
    assert calls["n"] == 1
    again = _post(client, headers, BILL, tx_hash, proof=proof)
    assert again.status_code == 403, again.text


def test_the_pay_screen_does_not_ask_for_a_second_pin(tmp_path):
    source = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    publish = source.split("async function publishAnchor", 1)[1].split("async function prepareBriefing", 1)[0]
    assert publish.index("anchorCredential") < publish.index("await askPin")
    confirm = source.split("async function payConfirm", 1)[1].split("async function payCancel", 1)[0]
    assert "holdAnchorProof" in confirm
    assert "askPin" not in confirm
    folder = js_dir(tmp_path)
    script = r"""
const memory = () => {
  const data = new Map();
  return {
    getItem: (key) => (data.has(key) ? data.get(key) : null),
    setItem: (key, value) => data.set(key, String(value)),
    removeItem: (key) => data.delete(key),
    key: (index) => [...data.keys()][index] ?? null,
    get length() { return data.size; },
  };
};
globalThis.localStorage = memory();
globalThis.sessionStorage = memory();
const el = () => ({
  style: {}, dataset: {}, classList: { add() {}, remove() {} },
  setAttribute() {}, addEventListener() {}, append() {},
  querySelector() { return null; }, querySelectorAll() { return []; },
});
const appNode = el();
Object.defineProperty(appNode, "innerHTML", { set(value) { this.html = String(value); }, get() { return this.html || ""; } });
globalThis.document = {
  getElementById: (id) => (id === "app" ? appNode : null),
  activeElement: null, createElement: () => el(),
  querySelector: () => null, querySelectorAll: () => [], addEventListener() {},
};
globalThis.window = globalThis;
globalThis.addEventListener ||= () => {};
const { anchorCredential } = await import("./app.js");
const held = anchorCredential("confirm-proof", "");
if (!held.proof || held.pin) throw new Error("second");
const open = anchorCredential("", "");
if (open.proof || open.pin) throw new Error("empty");
process.stdout.write("ok");
"""
    ran = call_js(folder, script, timeout=40)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"
