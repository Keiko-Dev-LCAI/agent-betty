"""Contacts stay encrypted. The server never keeps a plaintext directory."""

import shutil
import subprocess
from pathlib import Path

from eth_account import Account

from contacts import clean_contact, notes_blocked
from tests.test_api import _accept, _agree_and_pin, _fresh, _sign_in

ROOT = Path(__file__).resolve().parents[1]
CIPHER = {"iv": "iviviviviviviviv", "ciphertext": "bm90LWJsb2NrZWQ="}
MARKER = "UniqueCrumbNameZZ"
PHONE = "(217) 555-0199"


def _count(client, headers, kind):
    listed = client.get("/api/records", headers=headers)
    assert listed.status_code == 200, listed.text
    return sum(1 for row in listed.json()["records"] if row["kind"] == kind)


def test_clean_contact_keeps_one_card():
    raw = {
        "name": "Riley Mills",
        "phone": "(217) 555-0101",
        "email": "riley@harborline.example",
        "site": "https://pay.harborline.example",
        "notes": "do not keep this note",
        "password": "nope",
        "ssn": "000-00-0000",
    }
    assert clean_contact(raw) == {
        "name": "Riley Mills",
        "phone": "(217) 555-0101",
        "email": "riley@harborline.example",
        "site": "https://pay.harborline.example",
    }
    assert clean_contact(None) == {}
    assert clean_contact({"notes": "only a note"}) == {}
    assert len(clean_contact({"name": "n" * 500})["name"]) == 200
    assert notes_blocked("ssn 123-45-6789") is True
    assert notes_blocked("Sample employee") is False


def test_contact_is_encrypted_and_isolated(monkeypatch, tmp_path):
    demo = _fresh(monkeypatch, tmp_path, mode="demo", owner="")
    _owner_a, headers_a = _sign_in(demo, "0x" + "11" * 32)
    _owner_b, headers_b = _sign_in(demo, "0x" + "44" * 32)
    _agree_and_pin(demo, headers_a)
    _agree_and_pin(demo, headers_b)
    vendors_before = _count(demo, headers_a, "vendor")
    saved = demo.post("/api/records", headers=headers_a, json={
        "kind": "contact",
        "id": "c-plant",
        "name": MARKER,
        "phone": PHONE,
        "notes": "hello",
        **CIPHER,
    })
    assert saved.status_code == 200, saved.text
    assert _count(demo, headers_a, "vendor") == vendors_before
    assert _count(demo, headers_a, "contact") == 1
    assert _count(demo, headers_b, "contact") == 0
    raw = (tmp_path / "agentbetty.db").read_bytes()
    assert MARKER.encode() not in raw
    assert PHONE.encode() not in raw
    stale = demo.put("/api/records/c-plant", headers=headers_a, json={
        **CIPHER, "rev": saved.json()["rev"], "base_rev": saved.json()["rev"],
    })
    assert stale.status_code == 422, stale.text
    assert stale.json()["detail"] == "That request was not valid: rev"
    older = demo.put("/api/records/c-plant", headers=headers_a, json={
        **CIPHER, "ciphertext": "b2xkZXJjb3B5", "base_rev": saved.json()["rev"] + 9,
    })
    assert older.status_code == 409, older.text
    kept = next(row for row in demo.get("/api/records", headers=headers_a).json()["records"] if row["id"] == "c-plant")
    assert kept["ciphertext"] == CIPHER["ciphertext"]
    assert kept["rev"] == saved.json()["rev"]
    raw = (tmp_path / "agentbetty.db").read_bytes()
    assert MARKER.encode() not in raw
    secret = demo.post("/api/records", headers=headers_a, json={
        "kind": "contact",
        "notes": "ssn 123-45-6789",
        **CIPHER,
    })
    assert secret.status_code == 400


def test_approver_cannot_delete_unless_owner_allows_edits(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, owner_headers = _sign_in(client)
    _agree_and_pin(client, owner_headers, "2468")
    approver = Account.from_key("0x" + "33" * 32)
    invited = client.post("/api/members/invite", headers=owner_headers, json={
        "wallet": approver.address, "payment_pin": "2468",
    })
    assert invited.status_code == 200, invited.text
    _accept(client, "0x" + "33" * 32, invited.json()["business_id"])
    shared = client.post("/api/members/wrap", headers=owner_headers, json={
        "payment_pin": "2468",
        "wraps": [{"member_id": invited.json()["id"], "wrapped_bdk": "wrapped-key-blob!!"}],
    })
    assert shared.status_code == 200, shared.text
    _person, approver_headers = _sign_in(client, "0x" + "33" * 32)
    _agree_and_pin(client, approver_headers, "1357")
    made = client.post("/api/records", headers=owner_headers, json={"kind": "contact", "id": "c-1", **CIPHER})
    assert made.status_code == 200, made.text
    blocked = client.post("/api/records", headers=approver_headers, json={"kind": "contact", "id": "c-2", **CIPHER})
    assert blocked.status_code == 403
    opened = client.post("/api/settings/contacts", headers=owner_headers, json={"on": True})
    assert opened.status_code == 200, opened.text
    assert client.get("/api/me", headers=approver_headers).json()["approver_contacts"] is True
    edited = client.post("/api/records", headers=approver_headers, json={"kind": "contact", "id": "c-2", **CIPHER})
    assert edited.status_code == 200, edited.text
    denied = client.post("/api/records", headers=approver_headers, json={"kind": "login", "id": "login-2", **CIPHER, "payment_pin": "1357"})
    assert denied.status_code == 403
    removed = client.delete("/api/records/c-1", headers=approver_headers)
    assert removed.status_code == 403
    gone = client.delete("/api/records/c-1", headers=owner_headers)
    assert gone.status_code == 200, gone.text


def test_export_without_pin_is_403(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    missing = client.post("/api/contacts/export", headers=headers, json={})
    assert missing.status_code == 400
    assert missing.json()["detail"] == "Enter your payment PIN."
    assert "records" not in missing.json()
    wrong = client.post("/api/contacts/export", headers=headers, json={"payment_pin": "0000"})
    assert wrong.status_code == 403
    allowed = client.post("/api/contacts/export", headers=headers, json={"payment_pin": "482913"})
    assert allowed.status_code == 200, allowed.text
    assert allowed.json() == {"ok": True}
    assert MARKER not in allowed.text
    log = client.get("/api/activity", headers=headers)
    assert any(row["action"] == "contact_export" for row in log.json()["entries"])


def test_run_request_carries_only_one_contact(monkeypatch, tmp_path):
    captured = {}

    def fake_launch(_db, spec):
        captured["contact"] = spec.get("contact")
        return {"id": "run-skip", "status": "queued", "bill_id": spec.get("bill_id") or ""}

    client = _fresh(monkeypatch, tmp_path)
    import server
    monkeypatch.setattr(server.payrun, "launch", fake_launch)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    started = client.post("/api/runs", headers=headers, json={
        "payment_pin": "482913",
        "bill_id": "b1",
        "login": {"username": "demo-bakery", "password": "not-stored-here"},
        "contact": {
            "name": "Riley Mills",
            "phone": "(217) 555-0101",
            "email": "riley@harborline.example",
            "site": "https://pay.harborline.example",
            "notes": "do not keep this note",
            "password": "nope",
            "ssn": "000-00-0000",
        },
    })
    assert started.status_code == 200, started.text
    assert captured["contact"] == {
        "name": "Riley Mills",
        "phone": "(217) 555-0101",
        "email": "riley@harborline.example",
        "site": "https://pay.harborline.example",
    }
    assert "notes" not in captured["contact"]
    assert "password" not in captured["contact"]


def test_directory_does_not_copy_vendors_or_secrets():
    node = shutil.which("node")
    assert node, "node is required"
    script = r"""
import { directoryRows, exportRows, notesBlocked, contactForRun } from "./static/js/contacts.js";
import { buildBriefing } from "./static/js/briefing.js";
const vendors = [{ id: "v-dairy", legal_name: "Northpier Dairy Co-op", phone: "(217) 555-0106", email: "coop@northpier.example", contacts: [{ name: "Riley Mills", phone: "(217) 555-0101" }] }];
const listed = directoryRows({ vendors, contacts: [], sites: [], tab: "vendors", query: "Northpier" });
if (listed.length !== 1 || listed[0].kind !== "vendor" || listed[0].id !== "v-dairy") process.exit(2);
const card = contactForRun(vendors[0], [{ vendor_id: "v-dairy", name: "Pat", phone: "(217) 555-0190", notes: "secret note", password: "nope" }]);
if (card.notes || card.password || card.phone !== "(217) 555-0190") process.exit(3);
if (notesBlocked("ssn 12")) process.exit(4);
if (!notesBlocked("DE89 3704 0044 0532 0130 00")) process.exit(41);
if (notesBlocked("Sample employee")) process.exit(5);
const dumped = JSON.stringify(exportRows({
  vendors, contacts: [], sites: [], logins: [{ password: "sample-secret-pass" }],
}));
if (dumped.includes("sample-secret-pass")) process.exit(6);
const brief = buildBriefing({
  today: "2026-12-16",
  dueDays: 3,
  role: "owner",
  wallet: "0xaaa",
  vendors,
  contacts: [],
  bills: [
    { id: "late", vendor_id: "v-dairy", status: "Unpaid", amount_cents: 1200, due_date: "2026-12-01" },
    { id: "soon", vendor_id: "v-dairy", status: "Unpaid", amount_cents: 400, due_date: "2026-12-18" },
  ],
  alerts: [],
  runs: [],
});
const due = brief.sections.find((section) => section.id === "due");
const overdue = due.items.find((row) => row.label.includes("Overdue"));
const soon = due.items.find((row) => row.label.includes("Due soon"));
if (!overdue.label.includes("555-0101")) process.exit(7);
if (soon.label.includes("555-0101")) process.exit(8);
if (JSON.stringify(brief.facts).includes("555-0101")) process.exit(9);
console.log("ok");
"""
    ran = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        [node, "--input-type=module", "--eval", script],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert ran.returncode == 0, ran.stderr + ran.stdout
    assert ran.stdout.strip() == "ok"
    view = (ROOT / "static" / "js" / "view.js").read_text(encoding="utf-8")
    assert "Add employee contacts" in view
    assert "Add vendor contacts and important websites" in view
    assert "Contact vendor:" in view
    assert "Betty does not email or call." in view
    assert "Login saved" in view
