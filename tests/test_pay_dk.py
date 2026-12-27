"""A paid bill is recorded once. The same invoice is not paid twice."""

import pytest

from db import DB
from payrun import PayError, _check, _finish_autopay
from termsdigest import paid_terms_key
from tests.bzutil import call_js, js_dir
from tests.termseal import attach
from tests.test_api import _agree_and_pin, _bill, _fresh, _sign_in

PIN = "618274"
VENDOR = "v-reed"
SITE = "https://pay.reed.example/desk"


def _quiet(database, business):
    rows = database.security_alerts(business)
    return [row for row in rows if str(row["rule"] or "") == "autopay_missing"]


def _paid_rows(client, headers, bill_id):
    listed = client.get("/api/activity", headers=headers)
    assert listed.status_code == 200, listed.text
    return [
        row for row in listed.json()["entries"]
        if row["action"] == "bill_paid" and row["target"] == bill_id
    ]


def test_check_marks_both_bills_and_a_later_day_stays_quiet(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    account, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    _bill(client, headers, "b-plume-2281", amount_cents=1840, payee="Plume Glass", invoice_number="PL-2281", vendor_id="v-plume", vendor_site="https://pay.plume.example/bills", due_date="2026-12-20")
    _bill(client, headers, "b-plume-2282", amount_cents=4215, payee="Plume Glass", invoice_number="PL-2282", vendor_id="v-plume", vendor_site="https://pay.plume.example/bills", due_date="2026-12-20")
    _bill(client, headers, "b-plume-2283", amount_cents=1840, payee="Plume Glass", invoice_number="PL-2283", vendor_id="v-plume", vendor_site="https://pay.plume.example/bills", due_date="2026-12-22")
    me = client.get("/api/me", headers=headers).json()
    database = client.app.state.box.db
    run_id = database.create_run(me["business_id"], "autopay-check", account.address, 4, False, 0)
    assert run_id
    spec = {
        "intent": "autopay_check",
        "business_id": me["business_id"],
        "wallet": account.address,
        "vendor_id": "v-plume",
        "vendor_site": "https://pay.plume.example/bills",
        "max_cents": 100000,
        "today": "2026-12-20",
        "bills": [
            {"id": "b-plume-2281", "invoice_number": "PL-2281", "amount_cents": 1840, "due_date": "2026-12-20", "vendor_id": "v-plume", "payee": "Plume Glass"},
            {"id": "b-plume-2282", "invoice_number": "PL-2282", "amount_cents": 4215, "due_date": "2026-12-20", "vendor_id": "v-plume", "payee": "Plume Glass"},
            {"id": "b-plume-2283", "invoice_number": "PL-2283", "amount_cents": 1840, "due_date": "2026-12-22", "vendor_id": "v-plume", "payee": "Plume Glass"},
        ],
    }
    outline = {
        "title": "Charge history",
        "host": "pay.plume.example",
        "text": [
            "Invoice PL-2281",
            "Confirmation number SB-PL2281",
            "Amount paid $18.40",
            "Payment date December 20, 2026",
            "Invoice PL-2282",
            "Confirmation number SB-PL2282",
            "Amount paid $42.15",
            "Payment date December 20, 2026",
        ],
        "headings": [{"text": "Charge history"}],
        "buttons": [],
        "fields": [],
    }

    def finish(status, message):
        database.update_run(run_id, status=status, last_message=message)

    _finish_autopay(database, run_id, spec, outline, None, finish, "")
    listed = client.get("/api/records", headers=headers)
    assert listed.status_code == 200, listed.text
    paid = {row["id"]: row.get("paid") for row in listed.json()["records"] if row["kind"] == "bill"}
    assert paid["b-plume-2281"]["status"] == "Paid"
    assert paid["b-plume-2281"]["conf_number"] == "SB-PL2281"
    assert paid["b-plume-2282"]["status"] == "Paid"
    assert paid["b-plume-2282"]["conf_number"] == "SB-PL2282"
    third = paid.get("b-plume-2283") or {}
    assert third.get("status") != "Paid"
    assert len(_paid_rows(client, headers, "b-plume-2281")) == 1
    assert len(_paid_rows(client, headers, "b-plume-2282")) == 1
    spec["today"] = "2026-12-24"
    later = {
        "title": "Charge history",
        "host": "pay.plume.example",
        "text": ["No autopay charges"],
        "headings": [],
        "buttons": [],
        "fields": [],
    }
    _finish_autopay(database, run_id, spec, later, None, finish, "")
    assert _quiet(database, me["business_id"]) == []
    assert len(_paid_rows(client, headers, "b-plume-2281")) == 1
    assert len(_paid_rows(client, headers, "b-plume-2282")) == 1


def _pay_spec(business, bill, invoice, cents=9050):
    return {
        "intent": "",
        "role": "owner",
        "mode": "self-hosted",
        "business_id": business,
        "bill_id": bill,
        "vendor_id": VENDOR,
        "bill_status": "Approved, waiting for Betty",
        "amount_cents": cents,
        "limit_cents": 100000,
        "vendor_site": SITE,
        "invoice_number": invoice,
        "payee": "Reed Glass",
        "username": "user",
        "password": "secret",
        "browser_url": "http://127.0.0.1:9",
        "browser_token": "browser-test-token",
    }


def test_same_invoice_key_on_another_bill_is_refused(tmp_path):
    path = tmp_path / "reed.db"
    database = DB(path)
    business = database.create_business("self-hosted", 100000, "{}", {})
    run_id = database.create_run(business, "b-reed-4410", "desk-reed", 4, False, 0)
    assert run_id
    database.settle_matches(business, "desk-reed", run_id, [{
        "bill_id": "b-reed-4410",
        "vendor_id": VENDOR,
        "invoice_number": "rx 4410",
        "amount_cents": 9050,
        "conf_number": "SB-REED-A",
        "paid_date": "2026-12-20",
        "page_host": "pay.reed.example",
        "terms_key": paid_terms_key(VENDOR, "rx 4410", 9050),
    }])
    blob = path.read_bytes()
    for extra in ("-wal", "-shm"):
        side = path.parent / (path.name + extra)
        if side.exists():
            blob += side.read_bytes()
    for needle in (b"rx 4410", b"RX-4410", b"RX4410"):
        assert needle not in blob
    with pytest.raises(PayError) as caught:
        _check(database, _pay_spec(business, "b-reed-4411", "RX-4410"))
    assert caught.value.status == 409
    assert caught.value.message == "Already paid on b-reed-4410. The owner confirms that payment with the PIN to pay it again."
    again = _pay_spec(business, "b-reed-4411", "RX-4410")
    again["pin_ok"] = True
    again["confirm_paid"] = "b-reed-4410"
    try:
        _check(database, again)
    except PayError as exc:
        assert "Already paid on" not in exc.message
    else:
        raise AssertionError("the confirmed pay still has to pass the other checks")
    try:
        _check(database, _pay_spec(business, "b-reed-5502", "rx 5502"))
    except PayError as exc:
        assert "Already paid on" not in exc.message
    else:
        raise AssertionError("a different invoice still has to pass the other checks")
    with pytest.raises(PayError) as same:
        _check(database, _pay_spec(business, "b-reed-4410", "rx 4410"))
    assert same.value.status == 400
    assert same.value.message == "This bill is already paid."


def test_only_a_rev_conflict_is_the_stale_screen(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    made = _bill(
        client, headers, "b-reed-tab",
        amount_cents=9050, payee="Reed Glass", invoice_number="rx 4410",
        vendor_id=VENDOR, vendor_site=SITE, due_date="2026-12-20",
    )
    stale = client.put(
        "/api/records/b-reed-tab",
        headers=headers,
        json=attach({
            "iv": "iviviviviviviviv",
            "ciphertext": "Y2lwaGVydGV4dA==",
            "rev": made["rev"] + 3,
            "base_rev": made["rev"],
            "amount_cents": 9050,
            "payee": "Reed Glass",
            "invoice_number": "rx 4410",
            "vendor_site": SITE,
            "vendor_id": VENDOR,
        }),
    )
    assert stale.status_code == 422, stale.text
    assert stale.json()["detail"] == "That request was not valid: rev"
    older = client.put("/api/records/b-reed-tab", headers=headers, json={
        "iv": "iviviviviviviviv",
        "ciphertext": "c3RhbGU=",
        "base_rev": made["rev"] + 3,
    })
    assert older.status_code == 409, older.text
    assert older.json()["detail"] == "Someone else changed this bill. Here's the latest version."
    business_id = client.get("/api/me", headers=headers).json()["business_id"]
    assert client.app.state.box.db.record(business_id, "b-reed-tab")["ciphertext"] == "Y2lwaGVydGV4dA=="
    unpaid = client.post(
        "/api/bills/b-reed-tab/act",
        headers=headers,
        json=attach({
            "action": "paid_stamp",
            "iv": "iviviviviviviviv",
            "ciphertext": "Y2lwaGVydGV4dA==",
            "amount_cents": 9050,
            "payee": "Reed Glass",
            "invoice_number": "rx 4410",
            "vendor_site": SITE,
            "base_rev": made["rev"],
        }),
    )
    assert unpaid.status_code == 409, unpaid.text
    assert unpaid.json()["detail"] == "That bill is not paid yet."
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
const { staleCopy, applyServerPaid, billsToStamp } = await import("./app.js");
const rev = "Someone else changed this bill. Here's the latest version.";
if (!staleCopy(409, rev)) throw new Error("rev");
if (staleCopy(409, "That bill is not paid yet.")) throw new Error("stamp");
if (staleCopy(409, "Waiting for your Chrome.")) throw new Error("chrome");
if (staleCopy(400, rev)) throw new Error("status");
const bill = { id: "b-plume-2281", status: "Approved, waiting for Betty" };
applyServerPaid(bill, { status: "Paid", paid_date: "2026-12-20", conf_number: "SB-PL2281" });
if (bill.status !== "Paid" || bill.conf_number !== "SB-PL2281") throw new Error("paid");
const ids = billsToStamp([bill], [], [{ action: "bill_paid", target: "b-plume-2281" }]);
if (ids.length !== 0) throw new Error(JSON.stringify(ids));
process.stdout.write("ok");
"""
    ran = call_js(folder, script, timeout=40)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"
