"""One invoice is one bill, and a paid bill is logged by its id."""

import importlib.util
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from eth_account import Account

import agents_a2a
import outbound
from agents_a2a import BettyHandler, lcai_data_hex, lcai_value_wei, settle_lcai_pending
from tests.bzutil import call_js, js_dir

_spec = importlib.util.spec_from_file_location("betty_fm_a2a", Path(__file__).with_name("test_agents_a2a.py"))
_a2a = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_a2a)

PIN = _a2a._api._agree_and_pin.__defaults__[0]
INVOICE = "Invoice TR-8812\nTotal 412.75\n"
LOWER = "Invoice tr 8812\nTotal 412.75\n"


def _inbox(client, headers):
    return client.get("/api/agents/inbox", headers=headers).json()["bills"]


def _partner_row(client, partner_id):
    import server
    row = server.app.state.box.db.conn.execute(
        "SELECT * FROM agent_partners WHERE id=?", (partner_id,),
    ).fetchone()
    return dict(row)


def test_one_invoice_sent_three_times_is_one_bill(monkeypatch, tmp_path):
    client, headers = _a2a._owner(monkeypatch, tmp_path)
    _key, partner_id = _a2a._partner(client, headers)
    partner = _partner_row(client, partner_id)
    import server
    handler = BettyHandler(server.app.state.box)

    def slow(self, business_id, text, files=None, partner_id=""):
        time.sleep(6)
        return {"skill": "send-invoice", "total": "412.75", "invoice_number": "TR-8812", "job_id": "slow-tr"}

    monkeypatch.setattr(BettyHandler, "_read_job", slow)
    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=3) as pool:
        replies = list(pool.map(lambda _n: handler._file(partner, INVOICE, "", None, True), range(3)))
    elapsed = time.monotonic() - started
    filed = [row for row in replies if "already filed" not in row.lower() and "filed invoice" in row.lower()]
    dupes = [row for row in replies if "already filed" in row.lower()]
    assert len(filed) == 1, replies
    assert len(dupes) == 2, replies
    assert elapsed < 12, elapsed
    bills = _inbox(client, headers)
    assert len(bills) == 1
    assert bills[0]["invoice_number"] == "TR-8812"
    assert bills[0]["amount_cents"] == 41275
    again = handler._file(partner, LOWER, "", None, True)
    assert "already filed" in again.lower(), again
    assert len(_inbox(client, headers)) == 1


def test_an_lcai_payment_logs_the_bill_id(monkeypatch, tmp_path):
    from tests.test_s5 import mark_finished

    client, headers = _a2a._owner(monkeypatch, tmp_path)
    mark_finished(client, headers)
    address = Account.create().address
    _key, _pid = _a2a._partner(client, headers, lcai_address=address)
    note = (
        f"INVOICE NO: TR-8812\nFROM: Northpier Dairy Co-op\nPay to: {address}\n"
        "Amount due 3 LCAI"
    )
    reply = _a2a._reply(_a2a._send(client, _key, note))
    assert "filed" in reply.lower(), reply
    bill = _inbox(client, headers)[0]
    assert _a2a._approve_agent(client, headers, bill).status_code == 200
    bill = _inbox(client, headers)[0]
    wallet = client.get("/api/me", headers=headers).json()["wallet"]
    tx = "0x" + "a8" * 32
    data = lcai_data_hex(bill["invoice_number"], bill["id"])
    value = lcai_value_wei(bill["lcai"] or "3")
    proof_tx = {"from": wallet, "to": address, "value": hex(value), "input": data}
    proof_receipt = {"status": "0x1"}
    proof_scan = {
        "hash": tx,
        "status": "ok",
        "result": "success",
        "from": {"hash": wallet},
        "to": {"hash": address},
        "value": str(value),
        "raw_input": data,
    }

    class Reply:
        def __init__(self, body):
            self.status_code = 200
            self._body = body

        def json(self):
            return self._body

    def fake_send(method, url, **kwargs):
        body = kwargs.get("json") or {}
        if method == "POST" and body.get("method") == "eth_getTransactionByHash":
            return Reply({"result": proof_tx})
        if method == "POST" and body.get("method") == "eth_getTransactionReceipt":
            return Reply({"result": proof_receipt})
        return Reply(proof_scan)

    monkeypatch.setattr(outbound, "send", fake_send)
    recorded = client.post(
        "/api/agents/lcai/record",
        headers=headers,
        json={"bill_id": bill["id"], "payment_pin": PIN, "tx_hash": tx},
    )
    assert recorded.status_code == 200, recorded.text
    import server
    database = server.app.state.box.db
    if recorded.json().get("status") != "Paid":
        assert settle_lcai_pending(database) == 1
    paid = _inbox(client, headers)[0]
    assert paid["status"] == "Paid"
    assert paid["id"] == bill["id"]
    business_id = client.get("/api/me", headers=headers).json()["business_id"]
    rows = database.activity(business_id)
    paid_rows = [row for row in rows if row["action"] == "bill_paid" and row["target"] == paid["id"]]
    assert len(paid_rows) == 1
    assert not any(row["target"] == "Paid" for row in rows)
    alerts = client.get("/api/alerts/security", headers=headers).json()["alerts"]
    assert not any("Marked Paid" in str(row.get("message") or "") for row in alerts)
    folder = js_dir(tmp_path)
    script = """
import { computeBillAlerts } from "./alerts.js";
const bill = JSON.parse(process.env.BILL);
const activity = JSON.parse(process.env.ACTIVITY);
const alerts = computeBillAlerts({
  bills: [bill],
  vendors: [{ id: bill.vendor_id, legal_name: "Northpier Dairy Co-op" }],
  rules: {},
  limitCents: 100000,
  today: "2026-12-25",
  activity,
});
const critical = alerts.filter((row) => row.severity === "critical" && row.rule === "paid_unconfirmed");
if (critical.length) throw new Error(critical[0].message);
console.log("ok");
"""
    done = call_js(folder, script, {
        "BILL": __import__("json").dumps(paid),
        "ACTIVITY": __import__("json").dumps([{"action": row["action"], "target": row["target"]} for row in rows]),
    })
    assert done.returncode == 0, done.stderr or done.stdout
