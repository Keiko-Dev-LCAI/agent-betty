"""A paid bill stays paid, an unrecorded account stops, and an anchor names its wallet."""

from eth_account import Account

from tests.bzutil import call_js, js_dir
from tests.test_api import _act, _agree_and_pin, _approver_limit, _bill, _fresh, _sign_in
from tests.test_approvals import _promises, _team


def test_a_paid_run_refuses_another_pay(monkeypatch, tmp_path):
    key = "0x" + "3c" * 32
    client = _fresh(monkeypatch, tmp_path, mode="self-hosted", owner=Account.from_key(key).address)
    owner, headers = _sign_in(client, key)
    _agree_and_pin(client, headers)
    me = client.get("/api/me", headers=headers).json()
    database = client.app.state.box.db
    run_id = database.create_run(me["business_id"], "b-hearth-2204", owner.address, 4, False, 0)
    assert run_id
    database.update_run(run_id, status="paid")
    _bill(client, headers, "b-hearth-2204")
    again = client.post("/api/runs", headers=headers, json={
        "bill_id": "b-hearth-2204",
        "amount_cents": 2204,
        "invoice_number": "HK-2204",
        "payee": "Hearth Goods",
        "status": "Approved, waiting for Betty",
    })
    assert again.status_code == 400, again.text
    assert again.json()["detail"] == "This bill is already paid."


def test_reopen_lists_only_the_unstamped_paid_bill(tmp_path):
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
  style: {},
  dataset: {},
  classList: { add() {}, remove() {} },
  setAttribute() {},
  addEventListener() {},
  append() {},
  querySelector() { return null; },
  querySelectorAll() { return []; },
});
const appNode = el();
Object.defineProperty(appNode, "innerHTML", {
  set(value) { this.html = String(value); },
  get() { return this.html || ""; },
});
globalThis.document = {
  getElementById: (id) => (id === "app" ? appNode : null),
  activeElement: null,
  createElement: () => el(),
  querySelector: () => null,
  querySelectorAll: () => [],
  addEventListener() {},
};
globalThis.window = globalThis;
globalThis.addEventListener ||= () => {};
const { billsToStamp } = await import("./app.js");
const ids = billsToStamp(
  [
    { id: "b-hearth-2204", status: "Approved, waiting for Betty" },
    { id: "b-other-2204", status: "Approved, waiting for Betty" },
    { id: "b-done-2204", status: "Paid" },
  ],
  [
    { bill_id: "b-hearth-2204", status: "paid" },
    { bill_id: "b-done-2204", status: "paid" },
    { bill_id: "b-other-2204", status: "running" },
  ],
);
if (JSON.stringify(ids) !== JSON.stringify(["b-hearth-2204"])) throw new Error(JSON.stringify(ids));
process.stdout.write("ok");
"""
    ran = call_js(folder, script, timeout=40)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"


def test_an_autopay_match_stamps_and_a_second_pay_stops(monkeypatch, tmp_path):
    key = "0x" + "5a" * 32
    client = _fresh(monkeypatch, tmp_path, mode="self-hosted", owner=Account.from_key(key).address)
    owner, headers = _sign_in(client, key)
    _agree_and_pin(client, headers)
    me = client.get("/api/me", headers=headers).json()
    database = client.app.state.box.db
    matched = _bill(client, headers, "b-quill-6400")
    other = _bill(client, headers, "b-mallow-3180")
    direct = _bill(client, headers, "b-kiln-4417")
    run_id = database.create_run(me["business_id"], "autopay-check", owner.address, 4, False, 0)
    assert run_id
    database.update_run(run_id, status="paid")
    database.append_activity(me["business_id"], owner.address, "bill_paid", "b-quill-6400", "", "")
    direct_run = database.create_run(me["business_id"], "b-kiln-4417", owner.address, 4, False, 0)
    assert direct_run
    database.update_run(direct_run, status="paid")
    forged = client.post("/api/activity", headers=headers, json={"action": "bill_paid", "target": "b-mallow-3180"})
    assert forged.status_code == 400, forged.text
    refused = _act(
        client, headers, "b-mallow-3180", action="paid_stamp", rev=other["rev"],
        amount_cents=3180, payee="Mallow Kiln", invoice_number="MV-3180",
        vendor_site="https://pay.mallow.example/bill",
    )
    assert refused.status_code == 409, refused.text
    assert refused.json()["detail"] == "That bill is not paid yet."
    stamped = _act(
        client, headers, "b-quill-6400", action="paid_stamp", rev=matched["rev"],
        amount_cents=6400, payee="Quill Harbor Mill", invoice_number="QH-6400",
        vendor_site="https://pay.quill-harbor.example/bill",
    )
    assert stamped.status_code == 200, stamped.text
    kept = _act(
        client, headers, "b-kiln-4417", action="paid_stamp", rev=direct["rev"],
        amount_cents=4417, payee="Kiln Board", invoice_number="KB-4417",
        vendor_site="https://pay.kiln.example/bill",
    )
    assert kept.status_code == 200, kept.text
    again = client.post("/api/runs", headers=headers, json={
        "bill_id": "b-quill-6400",
        "amount_cents": 6400,
        "invoice_number": "QH-6400",
        "payee": "Quill Harbor Mill",
        "status": "Approved, waiting for Betty",
    })
    assert again.status_code == 400, again.text
    assert again.json()["detail"] == "This bill is already paid."


def test_a_paid_bill_is_ready_to_stamp_after_the_page_closes(tmp_path):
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
  style: {},
  dataset: {},
  classList: { add() {}, remove() {} },
  setAttribute() {},
  addEventListener() {},
  append() {},
  querySelector() { return null; },
  querySelectorAll() { return []; },
});
const appNode = el();
Object.defineProperty(appNode, "innerHTML", {
  set(value) { this.html = String(value); },
  get() { return this.html || ""; },
});
globalThis.document = {
  getElementById: (id) => (id === "app" ? appNode : null),
  activeElement: null,
  createElement: () => el(),
  querySelector: () => null,
  querySelectorAll: () => [],
  addEventListener() {},
};
globalThis.window = globalThis;
globalThis.addEventListener ||= () => {};
const { billsToStamp, payPollContinues } = await import("./app.js");
if (!payPollContinues("app", "run-quill", "running")) throw new Error("running");
if (!payPollContinues("app", "run-quill", "confirm")) throw new Error("confirm");
if (payPollContinues("app", "run-quill", "paid")) throw new Error("paid");
if (payPollContinues("landing", "run-quill", "running")) throw new Error("landing");
if (payPollContinues("app", "", "running")) throw new Error("empty");
const ids = billsToStamp(
  [
    { id: "b-quill-6400", status: "Approved, waiting for Betty" },
    { id: "b-mallow-3180", status: "Approved, waiting for Betty" },
    { id: "b-kiln-4417", status: "Paid" },
  ],
  [{ bill_id: "autopay-check", status: "paid" }],
  [
    { action: "bill_paid", target: "b-quill-6400" },
    { action: "bill_edit", target: "b-mallow-3180" },
    { action: "bill_paid", target: "b-kiln-4417" },
  ],
);
if (JSON.stringify(ids) !== JSON.stringify(["b-quill-6400"])) throw new Error(JSON.stringify(ids));
process.stdout.write("ok");
"""
    ran = call_js(folder, script, timeout=40)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"


def test_anchor_names_the_wallet_and_a_short_input(tmp_path):
    folder = js_dir(tmp_path)
    script = r"""
import { anchorGate, parseTxData, txDataHex } from "./anchor.js";
const hash = "cd".repeat(32);
const full = txDataHex(hash, "kiln");
const parsed = parseTxData(full);
if (parsed.hash !== hash || parsed.job !== "kiln") throw new Error("round " + JSON.stringify(parsed));
const exact = full.slice(0, full.length - "kiln".length * 2);
const bare = parseTxData(exact);
if (bare.hash !== hash || bare.job !== "") throw new Error("bare " + JSON.stringify(bare));
let odd = "";
try { parseTxData(exact + "a"); } catch (error) { odd = error.message; }
if (odd !== "That transaction is not an Agent Betty anchor.") throw new Error(odd);
const wallet = "0x" + "ab".repeat(20);
const other = "0x" + "ef".repeat(20);
const pending = anchorGate({ pending: true, blockTime: "", from: wallet, input: exact }, wallet);
if (pending.ok || pending.text !== "pending" || pending.text.includes("written")) throw new Error(JSON.stringify(pending));
const forged = anchorGate({ pending: false, blockTime: "2026-04-19", from: other, input: exact }, wallet);
if (forged.ok || forged.text.includes("Matches") || forged.text.includes("written")) throw new Error(JSON.stringify(forged));
const same = anchorGate({ pending: false, blockTime: "2026-04-19", from: wallet, input: exact }, wallet);
if (!same.ok || same.parsed.hash !== hash) throw new Error(JSON.stringify(same));
process.stdout.write("ok");
"""
    ran = call_js(folder, script, timeout=20)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"


def test_anchor_setup_stores_the_member_wallet(monkeypatch, tmp_path):
    key = "0x" + "5a" * 32
    client = _fresh(monkeypatch, tmp_path, mode="self-hosted", owner=Account.from_key(key).address)
    owner, headers = _sign_in(client, key)
    _agree_and_pin(client, headers)
    saved = client.post("/api/settings/anchor", headers=headers, json={"on": True, "payment_pin": "482913"})
    assert saved.status_code == 200, saved.text
    assert saved.json()["anchor_wallet"] == owner.address.lower()
    me = client.get("/api/me", headers=headers).json()
    assert me["anchor_wallet"] == owner.address.lower()
    off = client.post("/api/settings/anchor", headers=headers, json={"on": False, "payment_pin": "482913"})
    assert off.status_code == 200, off.text
    assert off.json()["anchor_wallet"] == ""


def test_approver_amounts_that_are_not_whole_cents_never_reach_the_limit(monkeypatch, tmp_path):
    client, headers, approver_headers, _invited = _team(monkeypatch, tmp_path)
    _approver_limit(client, headers, 1840)
    made = _bill(
        client, headers, "b-hearth-2204",
        amount_cents=1900, payee="Sample Vendor", invoice_number="INV-100",
        vendor_site="https://pay.example.test/bill",
    )
    for raw in (-40, 18.4, "900"):
        denied = _act(client, approver_headers, "b-hearth-2204", rev=made["rev"], amount_cents=raw)
        assert denied.status_code == 422, (raw, denied.text)
        assert denied.json()["detail"] == "That request was not valid: amount_cents"
        assert _promises(client, headers, "b-hearth-2204") == []
    zero = _act(client, approver_headers, "b-hearth-2204", rev=made["rev"], amount_cents=0)
    assert zero.status_code == 400, zero.text
    assert zero.json()["detail"] == "This is not what was approved."
    assert _promises(client, headers, "b-hearth-2204") == []
    over = _act(client, approver_headers, "b-hearth-2204", rev=made["rev"], amount_cents=1900)
    assert over.status_code == 403, over.text
    assert over.json()["detail"] == "That bill is over your approval limit."
    assert _promises(client, headers, "b-hearth-2204") == []
