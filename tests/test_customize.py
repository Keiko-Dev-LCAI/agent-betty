"""Custom categories, approval limits, templates, and the Notes page."""

import shutil
import subprocess
from pathlib import Path

from eth_account import Account

from db import DB
from payrun import PayError, _approved, _check
from tests.test_api import _accept, _agree_and_pin, _fresh, _share_vault, _sign_in

ROOT = Path(__file__).resolve().parents[1]


def _db(tmp_path):
    return DB(tmp_path / "customize.db")


def test_limits_are_enforced_without_storing_bill_amounts(tmp_path):
    database = _db(tmp_path)
    business_id = database.create_business("self-hosted", 10000, "{}", {})
    spec = {
        "role": "approver",
        "bill_status": "Approved, waiting for Betty",
        "amount_cents": 2000,
        "limit_cents": 10000,
        "approver_limit_cents": 1000,
        "business_id": business_id,
        "bill_id": "b1",
    }
    try:
        _check(database, spec)
    except PayError as exc:
        assert exc.status == 403
        assert exc.message == "That bill is over your approval limit."
    else:
        raise AssertionError("approver over the cap was allowed")
    level = {**spec, "amount_cents": 1000, "vendor_site": ""}
    try:
        _check(database, level)
    except PayError as exc:
        assert exc.message == "This vendor has no site set."
    else:
        raise AssertionError("an amount equal to the cap should pass the approver check")
    owner = {**spec, "role": "owner", "vendor_site": ""}
    try:
        _check(database, owner)
    except PayError as exc:
        assert exc.message == "This vendor has no site set."
    else:
        raise AssertionError("owner should not be stopped by the approver cap")

    database.append_activity(business_id, "0xaaa", "bill_add", "b2", "", "")
    database.append_activity(business_id, "0xAAA", "bill_approve", "b2", "", "", "1", "sealed")
    database.append_activity(business_id, "0xaaa", "bill_approve", "b2", "", "", "1", "sealed")
    one = {
        "business_id": business_id, "bill_id": "b2",
        "amount_cents": 5000, "two_approval_cents": 1000,
    }
    try:
        _approved(database, one)
    except PayError as exc:
        assert exc.message == "This bill needs a second approval."
    else:
        raise AssertionError("one wallet counted twice")
    database.append_activity(business_id, "0xbbb", "bill_approve", "b2", "", "", "1", "sealed")
    _approved(database, one)

    database.append_activity(business_id, "0xaaa", "pay_test_approve", "pay-test", "", "", "1", "sealed")
    _approved(database, {
        "business_id": business_id, "bill_id": "pay-test",
        "amount_cents": 5000, "two_approval_cents": 0,
    })
    database.append_activity(business_id, "0xaaa", "bill_approve", "b3", "", "", "2", "sealed")
    _approved(database, {
        "business_id": business_id, "bill_id": "b3",
        "amount_cents": 9000, "two_approval_cents": -1,
    })
    database.close()


def test_customize_save_logs_names_not_values(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers, "482913")
    planted = "FlourCategory"
    missing = client.post("/api/settings/customize", headers=headers, json={
        "approver_limit_cents": 1000,
        "two_approval_cents": "",
        "menu": {"log": False},
    })
    assert missing.status_code == 400
    assert missing.json()["detail"] == "Enter your payment PIN."
    saved = client.post("/api/settings/customize", headers=headers, json={
        "payment_pin": "482913",
        "approver_limit_cents": 2500,
        "two_approval_cents": "",
        "menu": {"log": False, "team": False, "logins": False},
        "label": planted,
    })
    assert saved.status_code == 422, saved.text
    assert saved.json()["detail"] == "That request was not valid: label"
    saved = client.post("/api/settings/customize", headers=headers, json={
        "payment_pin": "482913",
        "approver_limit_cents": 2500,
        "two_approval_cents": "",
        "menu": {"log": False, "team": False, "logins": False},
    })
    assert saved.status_code == 200, saved.text
    body = saved.json()
    assert body["approver_limit_cents"] == 2500
    assert body["two_approval_cents"] == -1
    assert body["menu"]["log"] is False
    assert planted not in saved.text
    me = client.get("/api/me", headers=headers).json()
    assert me["approver_limit_cents"] == 2500
    assert me["menu"]["team"] is False
    assert me["menu"]["sheet"] is True
    record = client.post("/api/records", headers=headers, json={
        "kind": "customize",
        "id": "customize",
        "iv": "iviviviviviviviv",
        "ciphertext": "Y2lwaGVydGV4dA==",
        "payment_pin": "482913",
        "sections": ["categories", "fields", "template"],
        "category": planted,
    })
    assert record.status_code == 422, record.text
    assert record.json()["detail"] == "That request was not valid: category"
    record = client.post("/api/records", headers=headers, json={
        "kind": "customize",
        "id": "customize",
        "iv": "iviviviviviviviv",
        "ciphertext": "Y2lwaGVydGV4dA==",
        "payment_pin": "482913",
        "sections": ["categories", "fields", "template"],
    })
    assert record.status_code == 200, record.text
    assert planted not in record.text
    listed = client.get("/api/records?kind=customize", headers=headers)
    assert listed.status_code == 200
    assert planted not in listed.text
    assert "Y2lwaGVydGV4dA==" in listed.text
    entries = client.get("/api/activity", headers=headers).json()["entries"]
    targets = [row["target"] for row in entries if row["action"] == "customize_change"]
    assert "approver_limit,two_approval,menu" in targets
    assert "categories,fields,template" in targets
    assert all(planted not in target and "2500" not in target for target in targets)

    approver = Account.from_key("0x" + "44" * 32)
    invited = client.post("/api/members/invite", headers=headers, json={
        "wallet": approver.address, "payment_pin": "482913",
    })
    assert invited.status_code == 200, invited.text
    _accept(client, "0x" + "44" * 32, invited.json()["business_id"])
    _share_vault(client, headers, invited.json()["id"])
    _person, approver_headers = _sign_in(client, "0x" + "44" * 32)
    _agree_and_pin(client, approver_headers, "1357")
    from tests.termseal import attach
    made = client.post("/api/records", headers=headers, json=attach({
        "kind": "bill", "id": "b-cap", "iv": "iviviviviviviviv", "ciphertext": "Y2lwaGVydGV4dA==",
        "activity": {"action": "bill_add", "target": "b-cap"},
        "amount_cents": 500, "payee": "Sample Vendor", "invoice_number": "INV-100",
        "vendor_site": "https://pay.example.test/bill",
    }))
    assert made.status_code == 200, made.text
    rev = made.json()["rev"]
    base = {
        "action": "approve", "iv": "iviviviviviv2222", "ciphertext": "bmV3Y2lwaGVy",
        "payment_pin": "1357", "base_rev": rev,
    }
    bare = client.post("/api/bills/b-cap/act", headers=approver_headers, json=base)
    assert bare.status_code == 400
    assert bare.json()["detail"] == "This is not what was approved."
    over = client.post("/api/bills/b-cap/act", headers=approver_headers, json={**base, "amount_cents": 3000})
    assert over.status_code == 400
    assert over.json()["detail"] == "This is not what was approved."
    owner_bill = client.post("/api/records", headers=headers, json=attach({
        "kind": "bill", "id": "b-owner", "iv": "iviviviviviviviv", "ciphertext": "Y2lwaGVydGV4dA==",
        "activity": {"action": "bill_add", "target": "b-owner"},
        "amount_cents": 1200, "payee": "Sample Vendor", "invoice_number": "INV-100",
        "vendor_site": "https://pay.example.test/bill",
    }))
    assert owner_bill.status_code == 200, owner_bill.text
    terms = {
        "payee": "Sample Vendor",
        "invoice_number": "INV-100",
        "vendor_site": "https://pay.example.test/bill",
    }
    owner_ok = client.post("/api/bills/b-owner/act", headers=headers, json=attach({
        "action": "approve", "iv": "iviviviviviv2222", "ciphertext": "bmV3Y2lwaGVy",
        "payment_pin": "482913",
        "amount_cents": 1200, "base_rev": owner_bill.json()["rev"], **terms,
    }))
    assert owner_ok.status_code == 200, owner_ok.text
    ok = client.post("/api/bills/b-cap/act", headers=approver_headers, json=attach({**base, "amount_cents": 500, **terms}))
    assert ok.status_code == 200, ok.text
    refused = client.post("/api/records", headers=approver_headers, json={
        "kind": "customize", "id": "customize-2", "iv": "iviviviviviviviv",
        "ciphertext": "Y2lwaGVydGV4dA==", "payment_pin": "1357", "sections": ["categories"],
    })
    assert refused.status_code == 403


def test_hidden_menu_still_enforces_roles(monkeypatch, tmp_path):
    demo = _fresh(monkeypatch, tmp_path, mode="demo")
    _owner, headers = _sign_in(demo)
    _agree_and_pin(demo, headers, "482913")
    saved = demo.post("/api/settings/customize", headers=headers, json={
        "payment_pin": "482913",
        "approver_limit_cents": "",
        "two_approval_cents": "",
        "menu": {"team": False, "logins": False},
    })
    assert saved.status_code == 200, saved.text
    preview = demo.post("/api/demo/preview", headers=headers, json={"role": "approver"})
    assert preview.status_code == 200, preview.text
    assert demo.get("/api/me", headers=headers).json()["effective_role"] == "approver"
    invite = demo.post("/api/members/invite", headers=headers, json={
        "wallet": Account.from_key("0x" + "55" * 32).address, "payment_pin": "482913",
    })
    assert invite.status_code == 403
    login = demo.post("/api/records", headers=headers, json={
        "kind": "login", "id": "login-hidden", "iv": "iviviviviviviviv",
        "ciphertext": "Y2lwaGVydGV4dA==", "payment_pin": "482913",
    })
    assert login.status_code == 403


def test_notes_are_ciphertext_and_owner_only(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path / "notes")
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers, "482913")
    title = "Vault door code"
    made = client.post("/api/records", headers=headers, json={
        "kind": "note", "id": "note-1", "iv": "iviviviviviviviv", "ciphertext": "bm90ZS1ib2R5",
        "title": title,
    })
    assert made.status_code == 200, made.text
    assert title not in made.text
    listed = client.get("/api/records?kind=note", headers=headers)
    assert title not in listed.text
    assert "bm90ZS1ib2R5" in listed.text
    entries = client.get("/api/activity", headers=headers).json()["entries"]
    assert any(row["action"] == "note_save" and row["target"] == "note-1" for row in entries)
    approver = Account.from_key("0x" + "66" * 32)
    invited = client.post("/api/members/invite", headers=headers, json={
        "wallet": approver.address, "payment_pin": "482913",
    })
    assert invited.status_code == 200, invited.text
    _accept(client, "0x" + "66" * 32, invited.json()["business_id"])
    _person, approver_headers = _sign_in(client, "0x" + "66" * 32)
    _agree_and_pin(client, approver_headers, "1357")
    denied = client.post("/api/records", headers=approver_headers, json={
        "kind": "note", "id": "note-2", "iv": "iviviviviviviviv", "ciphertext": "bm90ZS1ib2R5",
    })
    assert denied.status_code == 403


def test_templates_list_the_four_files(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    listed = client.get("/api/templates")
    assert listed.status_code == 200
    assert listed.json()["templates"][:4] == ["retail", "contractor", "office", "basic"]
    retail = client.get("/templates/retail.json")
    assert retail.status_code == 200
    assert retail.headers["content-type"].startswith("application/json")
    body = retail.json()
    assert body["id"] == "retail"
    assert body["name"] == "Retail shop / café"
    names = [row["name"] for row in body["categories"]]
    assert "Inventory" in names and "Card fees" in names
    assert "Northpier" not in retail.text
    guide = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "Make it your own (for developers)" in guide
    assert "#/notes" in guide
    assert "note_save" in guide


def test_sheet_keeps_custom_fields_and_merge_keeps_user_rows():
    node = shutil.which("node")
    assert node
    script = r"""
import { mergeTemplate } from "./static/js/customize.js";
import { billRows, billColumns, exportCells, filterBills } from "./static/js/sheet.js";
const current = {
  id: "customize",
  template: "basic",
  categories: [{ id: "flour", name: "Flour", tax: false, archived: false }],
  fields: [],
};
const merged = mergeTemplate(current, {
  id: "retail",
  categories: [{ name: "Inventory", tax: true }, { name: "Flour", tax: true }],
  fields: [{ name: "PO number", record: "bill", type: "text", show: true }],
});
const flour = merged.categories.filter((row) => row.name === "Flour");
if (flour.length !== 1 || flour[0].tax !== false) process.exit(2);
if (!merged.categories.some((row) => row.name === "Inventory")) process.exit(3);
const field = merged.fields[0];
const bills = [{
  id: "b1", vendor_id: "v", invoice_number: "1", amount_cents: 100,
  category: "Flour", custom: { [field.id]: "PO-9" }, status: "Unpaid",
}];
const customize = { fields: merged.fields };
const rows = billRows(bills, [{ id: "v", legal_name: "Mill" }], "2026-12-16", [], customize);
const cells = exportCells(billColumns(customize), rows[0]);
if (!cells.includes("PO-9") || !cells.includes("Flour")) process.exit(4);
if (filterBills(rows, { q: "po-9" }, "2026-12-16").length !== 1) process.exit(5);
const packed = Array.from({ length: 15 }, (_, i) => ({ name: "F" + i, record: "bill", type: "text", show: true }));
const capped = mergeTemplate({ fields: [] }, { id: "x", fields: [...packed, { name: "Extra", record: "bill", type: "text", show: true }] });
if (capped.fields.length !== 15) process.exit(6);
if (capped.fields.some((row) => row.name === "Extra")) process.exit(7);
console.log("ok");
"""
    ran = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        [node, "--input-type=module", "--eval", script],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert ran.returncode == 0, ran.stderr
    assert ran.stdout.strip() == "ok"
