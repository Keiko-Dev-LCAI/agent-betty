"""Sample payable bills stay clear of an amount alert. A far bill stays blocked until the owner checks it."""

import json
import re
import subprocess
from pathlib import Path

from eth_account import Account

from tests.test_api import _accept, _agree_and_pin, _fresh, _share_vault, _sign_in
from tests.termseal import attach

ROOT = Path(__file__).resolve().parents[1]
PIN = "482913"
SITE = "https://pay.sample.example/desk"
FAR_ID = "b-reed-7250"
FAR_INVOICE = "RD-7250"


def _detail(response):
    body = response.json()["detail"]
    if isinstance(body, dict):
        return str(body.get("message") or "")
    return str(body)


def _sample_bills():
    script = """
import { sampleCompany } from "./static/js/sample.js";
const company = sampleCompany("2026-12-16");
const names = {};
for (const vendor of company.vendors) names[vendor.id] = vendor.legal_name || "";
const bills = company.bills.map((bill) => ({
  id: bill.id,
  vendor_id: bill.vendor_id,
  invoice_number: bill.invoice_number,
  amount_cents: bill.amount_cents,
  status: bill.status,
  due_date: bill.due_date || "",
  payee: names[bill.vendor_id] || "Sample vendor",
}));
console.log(JSON.stringify(bills));
"""
    result = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        ["node", "--input-type=module", "-e", script],  # noqa: S607  the program name is a fixed tool, not a request value
        cwd=ROOT, check=True, capture_output=True, text=True,
    )
    return json.loads(result.stdout)


def _desk(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _who, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    me = client.get("/api/me", headers=headers).json()
    return client, headers, me


def _save(client, headers, bill):
    made = client.post("/api/records", headers=headers, json=attach({
        "kind": "bill",
        "id": bill["id"],
        "iv": "iviviviviviviviv",
        "ciphertext": "Y2lwaGVydGV4dA==",
        "amount_cents": bill["amount_cents"],
        "payee": bill["payee"],
        "invoice_number": bill["invoice_number"],
        "vendor_site": SITE,
        "pay_site": SITE,
        "vendor_id": bill["vendor_id"],
        "due_date": bill["due_date"],
    }))
    assert made.status_code == 200, made.text
    return made.json()


def _seed(client, headers, me, bills):
    import server

    box = server.app.state.box
    for bill in bills:
        _save(client, headers, bill)
        if bill["status"] == "Paid":
            box.db.append_activity(me["business_id"], me["wallet"], "bill_paid", bill["id"], "", "")
    return box


def _amount_rows(client, headers):
    rows = client.get("/api/alerts/security", headers=headers).json()["alerts"]
    return [row for row in rows if row["rule"] == "amount_off"]


def _ids(rows):
    found = []
    for row in rows:
        found.extend(part for part in str(row["bill_ids"] or "").split(",") if part)
    return found


def _run(client, headers, bill):
    return client.post("/api/runs", headers=headers, json={
        "bill_id": bill["id"],
        "vendor_id": bill["vendor_id"],
        "vendor_site": SITE,
        "amount_cents": bill["amount_cents"],
        "payee": bill["payee"],
        "invoice_number": bill["invoice_number"],
        "status": "Approved, waiting for Betty",
        "browser_mode": "chrome",
        "device_id": "ab" * 8,
    })


def test_sample_payable_bills_are_not_amount_blocked(monkeypatch, tmp_path):
    bills = _sample_bills()
    client, headers, me = _desk(monkeypatch, tmp_path)
    import server

    box = _seed(client, headers, me, bills)
    flagged = set(_ids(_amount_rows(client, headers)))
    payable = [bill for bill in bills if str(bill["status"]).startswith("Approved")]
    assert payable
    assert flagged.isdisjoint({bill["id"] for bill in payable})
    assert "b-nd4" in flagged
    assert "b-nd5" not in flagged
    business = me["business_id"]
    for bill in payable:
        blocks = server._security_blocks(box, business, bill["vendor_id"], bill["id"])
        assert not any(row["rule"] == "amount_off" for row in blocks)
        assert server._alert_open(box, business, bill["vendor_id"], bill["id"], "amount_off") is False
    kept = server._security_blocks(box, business, "v-dairy", "b-nd4")
    assert any(row["rule"] == "amount_off" for row in kept)
    from sample_biller.site import _seed as biller_seed

    page = biller_seed()
    for bill in bills:
        number = bill["invoice_number"]
        if number in page:
            assert page[number]["cents"] == bill["amount_cents"]


def test_a_far_bill_stays_blocked_until_the_owner_checks(monkeypatch, tmp_path):
    bills = _sample_bills()
    client, headers, me = _desk(monkeypatch, tmp_path)
    import server

    paid = [bill for bill in bills if bill["vendor_id"] == "v-dairy" and bill["status"] == "Paid"]
    assert len(paid) >= 3
    ordered = sorted(bill["amount_cents"] for bill in paid)
    mid = ordered[len(ordered) // 2]
    box = _seed(client, headers, me, bills)
    far = {
        "id": FAR_ID,
        "vendor_id": "v-dairy",
        "invoice_number": FAR_INVOICE,
        "amount_cents": max(7250, mid * 4),
        "status": "Approved, waiting for Betty",
        "due_date": "2026-12-20",
        "payee": paid[0]["payee"],
    }
    _save(client, headers, far)
    rows = [row for row in _amount_rows(client, headers) if FAR_ID in str(row["bill_ids"] or "")]
    assert len(rows) == 1
    assert rows[0]["severity"] == "warning"
    business = me["business_id"]
    usual = server._security_blocks(box, business, "v-dairy", "b-nd5")
    assert not any(row["rule"] == "amount_off" for row in usual)
    refused = _run(client, headers, far)
    assert refused.status_code == 403
    assert "Amount is off" in _detail(refused)
    approver = Account.from_key("0x" + "5c" * 32)
    invited = client.post("/api/members/invite", headers=headers, json={
        "wallet": approver.address, "payment_pin": PIN,
    })
    assert invited.status_code == 200, invited.text
    company = invited.json()["business_id"]
    _accept(client, approver.key, company)
    _share_vault(client, headers, invited.json()["id"])
    _who, approver_headers = _sign_in(client, approver.key, company)
    _agree_and_pin(client, approver_headers, "135790")
    alert_id = rows[0]["id"]
    denied = client.post(
        f"/api/alerts/security/{alert_id}",
        headers=approver_headers,
        json={"action": "checked"},
    )
    assert denied.status_code == 403
    assert denied.json()["detail"] == "Owner only"
    quiet = client.post(
        f"/api/alerts/security/{alert_id}",
        headers=approver_headers,
        json={"action": "dismiss"},
    )
    assert quiet.status_code == 200, quiet.text
    still = server._security_blocks(box, business, "v-dairy", FAR_ID)
    assert any(row["rule"] == "amount_off" for row in still)
    missing = client.post(
        f"/api/alerts/security/{alert_id}",
        headers=headers,
        json={"action": "checked"},
    )
    assert missing.status_code == 400
    assert missing.json()["detail"] == "Enter your payment PIN."
    checked = client.post(
        f"/api/alerts/security/{alert_id}",
        headers=headers,
        json={"action": "checked", "payment_pin": PIN},
    )
    assert checked.status_code == 200, checked.text
    lifted_blocks = server._security_blocks(box, business, "v-dairy", FAR_ID)
    assert not any(row["rule"] == "amount_off" for row in lifted_blocks)
    lifted = _run(client, headers, far)
    assert "Amount is off" not in _detail(lifted)
    kept = server._security_blocks(box, business, "v-dairy", "b-nd4")
    assert any(row["rule"] == "amount_off" for row in kept)


def test_payment_block_copy_names_only_that_bill():
    src = (ROOT / "static/js/alerts.js").read_text(encoding="utf-8")
    src = re.sub(r'from "\./format\.js\?v=[^"]+"', 'from "./static/js/format.js"', src)
    runner = (
        'import { codeLabel } from "./static/js/words.js";\n'
        + src
        + """
const rows = [{id:"amt", rule:"amount_off", severity:"warning", status:"open", kind:"security", vendor_id:"v-dairy", bill_ids:["b-nd4"], message:"Amount is off"}];
const far = paymentBlockCopy({id:"b-nd4", vendor_id:"v-dairy"}, rows, codeLabel);
const usual = blocksForBill({id:"b-nd5", vendor_id:"v-dairy"}, rows).map((row) => row.id);
const stringIds = blocksForBill({id:"b-nd5", vendor_id:"v-dairy"}, [{...rows[0], bill_ids:"b-nd4"}]).map((row) => row.id);
console.log(JSON.stringify({far, usual, stringIds}));
"""
    )
    result = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        ["node", "--input-type=module", "-e", runner],  # noqa: S607  the program name is a fixed tool, not a request value
        cwd=ROOT, check=True, capture_output=True, text=True,
    )
    body = json.loads(result.stdout)
    assert body["usual"] == []
    assert body["stringIds"] == []
    assert body["far"][0]["id"] == "amt"
    assert body["far"][0]["name"] == "Amount is off"
    assert body["far"][0]["reason"] == "This bill's amount is far from the usual one."
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    detail = view.split("function billDetail", 1)[1].split("function markForm", 1)[0]
    card = view.split("function approvalCard", 1)[1].split("\nfunction ", 1)[0]
    note = view.split("function payBlockNote", 1)[1].split("function approvals", 1)[0]
    assert "payBlockNote(s, bill)" in detail
    assert "payBlockNote(s, bill)" in card
    assert 'data-action="show-alert"' in note
    assert "An Owner must check this." in note
    assert "Open the alert and check it with your payment PIN." in note
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    setter = app.split("async function setAlert", 1)[1].split("\nfunction valueOf", 1)[0]
    assert "ownerMustCheck(gate)" in setter
    assert '"show-alert"' in app
