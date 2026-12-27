"""A demo saves a practice stamp. It never stores a transaction hash or asks the chain."""

import re
from pathlib import Path

from anchor import receipt_hash
from tests.bzutil import call_js, js_dir
from tests.test_anchor import FIELDS, SALT, seal_paid
from tests.test_api import _agree_and_pin, _bill, _fresh, _sign_in

ROOT = Path(__file__).resolve().parents[1]
LINE = "Practice stamp. Nothing is written to Lightchain and nothing is paid."


def _owner(monkeypatch, tmp_path, mode):
    client = _fresh(monkeypatch, tmp_path, mode=mode)
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    me = client.get("/api/me", headers=headers).json()
    _bill(client, headers, FIELDS["bill_id"])
    import server

    seal_paid(server.app.state.box.db, me["business_id"], me["wallet"], FIELDS, SALT)
    return client, headers, me


def _post_practice(client, headers, receipt_hash_hex):
    return client.post("/api/anchors", headers=headers, json={
        "bill_id": FIELDS["bill_id"],
        "tx_hash": "",
        "practice": True,
        "receipt_hash": receipt_hash_hex,
        "payment_pin": "482913",
    })


def test_a_demo_saves_the_fingerprint_and_does_not_ask_the_chain(monkeypatch, tmp_path):
    called = []
    monkeypatch.setattr("agents_a2a.load_lcai_proof", lambda tx_hash: called.append(tx_hash))
    client, headers, me = _owner(monkeypatch, tmp_path, "demo")
    digest = receipt_hash(FIELDS, SALT).hex()
    posted = _post_practice(client, headers, digest)
    assert posted.status_code == 200, posted.text
    body = posted.json()
    assert body["practice_stamp"] == digest
    assert "tx_hash" not in body
    assert not body["practice_stamp"].startswith("0x")
    assert len(body["practice_stamp"]) == 64
    import server

    database = server.app.state.box.db
    assert list(database.anchors(me["business_id"])) == []
    stored = list(database.practice_stamps(me["business_id"]))
    assert len(stored) == 1
    assert stored[0]["fingerprint"] == digest
    assert stored[0]["bill_id"] == FIELDS["bill_id"]
    listed = client.get("/api/anchors", headers=headers)
    assert listed.status_code == 200, listed.text
    payload = listed.json()
    assert payload["anchors"] == []
    assert payload["practice_stamps"][0]["fingerprint"] == digest
    assert "lightscan" not in listed.text.lower()
    changed = dict(FIELDS)
    changed["amount_cents"] = 1201
    refused = _post_practice(client, headers, receipt_hash(changed, SALT).hex())
    assert refused.status_code == 400, refused.text
    assert "different receipt" in refused.text.lower()
    again = list(database.practice_stamps(me["business_id"]))
    assert len(again) == 1
    assert again[0]["fingerprint"] == digest
    assert called == []


def test_a_transaction_hash_on_a_demo_still_does_not_ask_the_chain(monkeypatch, tmp_path):
    called = []
    monkeypatch.setattr("agents_a2a.load_lcai_proof", lambda tx_hash: called.append(tx_hash))
    client, headers, me = _owner(monkeypatch, tmp_path, "demo")
    posted = client.post("/api/anchors", headers=headers, json={
        "bill_id": FIELDS["bill_id"],
        "tx_hash": "0x" + "cd" * 32,
        "practice": True,
        "payment_pin": "482913",
    })
    assert posted.status_code == 400, posted.text
    assert posted.json()["detail"] == "A demo does not make a real payment."
    import server

    assert list(server.app.state.box.db.practice_stamps(me["business_id"])) == []
    assert called == []


def test_a_real_stamp_already_on_a_demo_is_kept(monkeypatch, tmp_path):
    called = []
    monkeypatch.setattr("agents_a2a.load_lcai_proof", lambda tx_hash: called.append(tx_hash))
    client, headers, me = _owner(monkeypatch, tmp_path, "demo")
    import server

    database = server.app.state.box.db
    kept = "0x" + "ab" * 32
    database.add_anchor(me["business_id"], FIELDS["bill_id"], kept, checked=1)
    posted = _post_practice(client, headers, receipt_hash(FIELDS, SALT).hex())
    assert posted.status_code == 400, posted.text
    assert "already has a stamp" in posted.text.lower()
    rows = list(database.anchors(me["business_id"]))
    assert len(rows) == 1
    assert rows[0]["tx_hash"] == kept
    assert list(database.practice_stamps(me["business_id"])) == []
    assert called == []


def test_a_self_hosted_copy_does_not_take_a_practice_stamp(monkeypatch, tmp_path):
    called = []
    monkeypatch.setattr("agents_a2a.load_lcai_proof", lambda tx_hash: called.append(tx_hash))
    client, headers, me = _owner(monkeypatch, tmp_path, "self-hosted")
    posted = _post_practice(client, headers, receipt_hash(FIELDS, SALT).hex())
    assert posted.status_code == 400, posted.text
    assert "wallet" in posted.json()["detail"].lower()
    import server

    assert list(server.app.state.box.db.practice_stamps(me["business_id"])) == []
    assert called == []


def test_the_page_refuses_a_wallet_stamp_in_a_demo_and_checks_the_fingerprint():
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    publish = app.split("async function publishAnchor", 1)[1].split("function calendarBriefingState", 1)[0]
    assert publish.index('mode === "demo"') < publish.index("sendSelfTransaction")
    assert publish.index("if (!mode)") < publish.index("sendSelfTransaction")
    practice = app.split("async function savePracticeStamp", 1)[1].split("async function publishAnchor", 1)[0]
    assert "sendSelfTransaction" not in practice
    assert 'record.practice_stamp = fingerprint' in practice
    assert 'record.tx_hash = ""' in practice
    today = app.split("async function anchorToday", 1)[1].split("async function runVerify", 1)[0]
    assert today.index('mode === "demo"') < today.index("sendSelfTransaction")
    assert today.index("if (!mode)") < today.index("sendSelfTransaction")
    assert "function receiptsAnchorForm" in view
    assert "RECEIPT_STAMP" in view
    assert 'say("Anchor on Lightchain")' not in view
    assert LINE in (ROOT / "static/js/walletmoney.js").read_text(encoding="utf-8")


def test_a_changed_amount_says_the_receipt_was_changed(tmp_path):
    folder = js_dir(tmp_path)
    script = r"""
const line = "Practice stamp. Nothing is written to Lightchain and nothing is paid.";
const { practiceStampHtml, practiceCheck, stampSwitchNote } = await import("./view.js");
const { receiptHashHex } = await import("./anchor.js");
const salt = "ab".repeat(32);
const fields = {
  amount_cents: 1200,
  bill_id: "b-nd5",
  conf: "SB-DEMO",
  date: "2026-12-16",
  host: "biller.example",
  jobs: ["practice"],
  note: "Sample payment, practice AI",
  screenshot_sha256: "cd".repeat(32),
};
const same = await receiptHashHex(fields, salt);
const later = { ...fields, amount_cents: 1201 };
const changedAmount = await receiptHashHex(later, salt);
const changedDate = await receiptHashHex({ ...fields, date: "2026-12-17" }, salt);
if (same === changedAmount || same === changedDate) throw new Error("hash");
const match = practiceCheck(same, same);
if (!match.ok || match.text !== "The saved receipt is the same as when it was stamped.") throw new Error("match");
const amount = practiceCheck(same, changedAmount);
if (amount.ok || amount.text !== "The saved receipt was changed after it was stamped.") throw new Error("amount");
const date = practiceCheck(same, changedDate);
if (date.ok || date.text !== "The saved receipt was changed after it was stamped.") throw new Error("date");
const html = practiceStampHtml({ practice_stamp: same, tx_hash: "" });
if (!html.includes(line)) throw new Error("sentence");
if (html.toLowerCase().includes("lightscan")) throw new Error("lightscan");
if (html.toLowerCase().includes("block")) throw new Error("block");
if (html.includes("0x")) throw new Error("looks like a transaction");
const kept = practiceStampHtml({ practice_stamp: same, tx_hash: "0x" + "11".repeat(32) });
if (kept) throw new Error("real stamp hidden");
const note = stampSwitchNote({ config: { mode: "demo" }, me: {} });
if (!note.includes(line)) throw new Error("switch");
if (stampSwitchNote({ config: { mode: "self-hosted" }, me: {} })) throw new Error("own copy");
process.stdout.write("ok");
"""
    ran = call_js(folder, script, timeout=40)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"


def test_the_stamp_buttons_say_what_they_did(tmp_path):
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    assert "No receipt to stamp today." not in app
    save = app.split("async function saveAnchor", 1)[1].split("async function anchorNow", 1)[0]
    practice = app.split("async function practiceToday", 1)[1].split("async function anchorToday", 1)[0]
    today = app.split("async function anchorToday", 1)[1].split("async function runVerify", 1)[0]
    told = app.split("function told", 1)[1].split("let spokenTicket", 1)[0]
    assert "stampChoiceText" in save
    assert "showStampAnswer" in save
    assert "stampGapText" in practice
    assert "stampCountText" in app.split("function finishStampPress", 1)[1].split("async function saveAnchor", 1)[0]
    assert "stampGapText" in today
    assert "speakStatus" in told
    assert 'node.id = "live-status"' in app
    assert 'setAttribute("role", "status")' in app
    form = view.split("function receiptsAnchorForm", 1)[1].split("function receiptForBill", 1)[0]
    assert "stampAnswerHtml" in form
    folder = js_dir(tmp_path)
    script = r"""
const { stampChoiceText, stampCountText, stampGapText, stampAnswerHtml } = await import("./view.js");
const on = stampChoiceText(true);
const off = stampChoiceText(false);
if (on !== "The stamp is now on.") throw new Error("on");
if (off !== "The stamp is off.") throw new Error("off");
if (stampCountText(1) !== "Stamped 1 receipt.") throw new Error("one");
if (stampCountText(2) !== "Stamped 2 receipts.") throw new Error("two");
if (stampGapText([], true) !== "No receipt from today.") throw new Error("none");
const done = "All of today's receipts already have one.";
const bare = "Nothing to stamp. A receipt from today was saved without one.";
if (stampGapText([{ tx_hash: "0xabc" }], true) !== done) throw new Error("chain");
if (stampGapText([{ practice_stamp: "ab" }], true) !== done) throw new Error("practice");
if (stampGapText([{ practice_stamp: "ab" }], false) !== bare) throw new Error("own practice");
if (stampGapText([{ vendor: "Northpier" }], true) !== bare) throw new Error("plain");
if (stampGapText([{ tx_hash: "0xabc" }, { vendor: "Northpier" }], false) !== bare) throw new Error("mix");
const html = stampAnswerHtml({
  text: "Stamped 1 receipt.",
  links: [{ href: "#/receipt/r-1", label: 'Northpier Dairy $12.00' }],
});
if (!html.includes('role="status"') || !html.includes("data-stamp-answer")) throw new Error("live");
if (!html.includes('href="#/receipt/r-1"')) throw new Error("link");
if (!html.includes("Northpier Dairy $12.00")) throw new Error("name");
if (html.includes('class="error"')) throw new Error("looks like an error");
if (stampAnswerHtml(null) !== "") throw new Error("empty");
process.stdout.write("ok");
"""
    ran = call_js(folder, script, timeout=40)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"


def test_a_sample_receipt_uses_a_real_stamp_and_a_blank_one_says_why(tmp_path):
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    sample = app.split("const SAMPLE_STAMP", 1)[1].split("async function ensureSamplePolicies", 1)[0]
    assert 'mode !== "demo"' in sample
    assert "anchorFields" in sample
    assert "practice_stamp: anchored.anchor_hash" in sample
    assert "sendSelfTransaction" not in sample
    assert "ND-1001" in sample
    assert not re.search(r"practice_stamp\s*[:=]\s*['\"][a-f0-9]{64}", sample)
    status = view.split("function anchorStatus", 1)[1].split("function verifyPage", 1)[0]
    shared = view.split("export function receiptStampWords", 1)[1].split("export function verifyChoiceHtml", 1)[0]
    assert "receiptStampWords" in status
    assert 'data-action="anchor-now"' in status
    assert "MISSING_STAMP_LINE" in shared
    assert "No receipt stamp yet" in shared
    assert shared.index("anchor_hash") < shared.index("MISSING_STAMP_LINE")
    assert "receiptStampWords" in view.split("export function verifyChoiceHtml", 1)[1].split("export function stampChoiceText", 1)[0]
    folder = js_dir(tmp_path)
    script = r"""
const { practiceCheck, MISSING_STAMP_LINE } = await import("./view.js");
const { receiptHashHex } = await import("./anchor.js");
if (MISSING_STAMP_LINE !== "This receipt has no stamp. It was saved without one.") throw new Error("line");
const salt = "ab".repeat(32);
const fields = {
  amount_cents: 1100,
  bill_id: "b-nd1",
  conf: "NP-1001",
  date: "2026-12-02",
  host: "biller.example",
  jobs: ["practice"],
  note: "Sample payment",
  screenshot_sha256: "",
};
const hash = await receiptHashHex(fields, salt);
if (!/^[a-f0-9]{64}$/.test(hash)) throw new Error("hash");
const match = practiceCheck(hash, hash);
if (!match.ok || match.text !== "The saved receipt is the same as when it was stamped.") throw new Error("match");
const changed = await receiptHashHex({ ...fields, amount_cents: 1101 }, salt);
if (changed === hash) throw new Error("same");
const moved = practiceCheck(hash, changed);
if (moved.ok || moved.text !== "The saved receipt was changed after it was stamped.") throw new Error("changed");
process.stdout.write("ok");
"""
    ran = call_js(folder, script, timeout=40)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"


def test_the_check_page_names_the_receipt_and_says_what_matched(tmp_path):
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    pointers = view.split("function bettyPointers", 1)[1].split("function demoCapsForm", 1)[0]
    page = view.split("function verifyPage", 1)[1].split("function categoryOptions", 1)[0]
    check = app.split("async function runVerify", 1)[1].split("function cleanRunIn", 1)[0]
    assert "hash on Lightchain" not in view
    assert "Receipt check says whether a saved receipt is the same as when it was stamped." in pointers
    assert "It does not prove the bank moved the money." in pointers
    assert "In this demo the stamp is practice, so nothing is on Lightchain." in pointers
    assert "On your own copy the stamp is the record on Lightchain." in pointers
    assert "data-check-which" in pointers
    assert "${bettyPointers(s)}" in view
    assert "data-verify-name" in page
    assert "receiptCheckName" in page
    assert "Back to this receipt" in page
    assert "practice || demo" not in page
    assert "receiptStampWords" in page
    assert "words.practice" in page
    assert "This check reads the stamp on Lightchain and compares it with this receipt." in page
    assert "It matches." not in page
    assert "It matches." not in check
    assert "Matches the record written" not in app
    assert "STAMP_SAME" in check
    assert "STAMP_CHANGED" in check
    folder = js_dir(tmp_path)
    script = r"""
const { receiptCheckName, STAMP_SAME, STAMP_CHANGED } = await import("./view.js");
const named = receiptCheckName({
  vendor: "Northpier Dairy Co-op",
  amount_cents: 1300,
  date: "2026-12-13",
});
if (named !== "Northpier Dairy Co-op, $13.00, Dec 13, 2026") throw new Error(named);
if (receiptCheckName(null) !== "This receipt") throw new Error("blank");
if (receiptCheckName({}) !== "This receipt") throw new Error("empty");
const partial = receiptCheckName({ vendor: "Harborline", date: "2026-12-02" });
if (partial !== "Harborline, Dec 2, 2026") throw new Error(partial);
if (STAMP_SAME !== "The saved receipt is the same as when it was stamped.") throw new Error("same");
if (STAMP_CHANGED !== "The saved receipt was changed after it was stamped.") throw new Error("changed");
process.stdout.write("ok");
"""
    ran = call_js(folder, script, timeout=40)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"


def test_the_check_page_lists_a_receipt_when_none_is_chosen(tmp_path):
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    page = view.split("function verifyPage", 1)[1].split("function categoryOptions", 1)[0]
    check = app.split("async function runVerify", 1)[1].split("function cleanRunIn", 1)[0]
    assert page.index("verifyChoiceHtml") < page.index("Back to this receipt")
    assert 'if (!S.pageId)' in check
    assert check.index("if (!receipt)") < check.index("No receipt stamp yet")
    folder = js_dir(tmp_path)
    script = r"""
const { verifyChoiceHtml, receiptStampWords, MISSING_STAMP_LINE } = await import("./view.js");
const { PRACTICE_STAMP_LINE } = await import("./walletmoney.js");
const row = {
  id: "r-b-nd2",
  bill_id: "b-nd2",
  vendor: "Northpier Dairy Co-op",
  amount_cents: 1200,
  date: "2026-12-11",
};
const stamped = {
  id: "r-b-nd1",
  bill_id: "b-nd1",
  vendor: "Northpier Dairy Co-op",
  amount_cents: 1100,
  date: "2026-12-09",
  practice_stamp: "ab".repeat(32),
};
const waiting = {
  id: "r-b-nd3",
  bill_id: "b-nd3",
  vendor: "Northpier Dairy Co-op",
  amount_cents: 1300,
  date: "2026-12-13",
  anchor_hash: "cd".repeat(32),
};
const blankWords = receiptStampWords(row);
if (blankWords.stamped || blankWords.text !== MISSING_STAMP_LINE) throw new Error("blank words");
const practiceWords = receiptStampWords(stamped);
if (!practiceWords.stamped || !practiceWords.practice || practiceWords.text !== PRACTICE_STAMP_LINE) throw new Error("practice words");
const waitWords = receiptStampWords(waiting);
if (waitWords.stamped || waitWords.text !== "No receipt stamp yet") throw new Error("wait words");
const chainWords = receiptStampWords({ tx_hash: "0xabc", practice_stamp: "ab" });
if (!chainWords.stamped || chainWords.practice) throw new Error("chain words");
const none = verifyChoiceHtml({ pageId: "", docs: { receipts: [] } });
if (!none.includes("There is no saved receipt to check.")) throw new Error("empty");
if (!none.includes('href="#/history"')) throw new Error("history");
if (none.includes("Press a receipt to open its check.")) throw new Error("empty press");
if (none.includes("Back to this receipt")) throw new Error("empty back");
if (none.includes("That receipt is not on this desk.")) throw new Error("empty missing");
const open = verifyChoiceHtml({ pageId: "", docs: { receipts: [row, stamped, waiting] } });
if (!open.includes("Press a receipt to open its check.")) throw new Error("press");
if (!open.includes('href="#/verify/b-nd2"')) throw new Error("open link");
if (!open.includes("Northpier Dairy Co-op, $12.00, Dec 11, 2026")) throw new Error("open name");
if (!open.includes(MISSING_STAMP_LINE)) throw new Error("open missing stamp");
if (!open.includes("Has a stamp.")) throw new Error("open has stamp");
if (!open.includes("No receipt stamp yet")) throw new Error("open waiting");
if (open.includes(PRACTICE_STAMP_LINE)) throw new Error("list practice");
if (open.includes("Back to this receipt")) throw new Error("open back");
if (open.includes("That receipt is not on this desk.")) throw new Error("open missing");
if (open.includes('href="#/history"')) throw new Error("open history");
const missing = verifyChoiceHtml({ pageId: "gone", docs: { receipts: [row] } });
if (!missing.includes("That receipt is not on this desk.")) throw new Error("missing");
if (!missing.includes('href="#/verify/b-nd2"')) throw new Error("missing link");
if (!missing.includes("Press a receipt to open its check.")) throw new Error("missing press");
if (!missing.includes(MISSING_STAMP_LINE)) throw new Error("missing why");
if (missing.includes("Back to this receipt")) throw new Error("missing back");
const picked = verifyChoiceHtml({ pageId: "b-nd2", docs: { receipts: [row] } });
if (picked !== "") throw new Error("picked");
process.stdout.write("ok");
"""
    ran = call_js(folder, script, timeout=40)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"
    shown = r"""
const el = () => ({
  style: {}, dataset: {}, classList: { add() {}, remove() {} },
  setAttribute() {}, addEventListener() {}, append() {},
  querySelector() { return null; }, querySelectorAll() { return []; },
});
globalThis.document = {
  getElementById: () => null, activeElement: null, createElement: () => el(),
  querySelector: () => null, querySelectorAll: () => [], addEventListener() {},
};
globalThis.window = globalThis;
globalThis.matchMedia = () => ({ matches: false });
const { renderScreen } = await import("./view.js");
const { tourView } = await import("./tour.js");
const { PRACTICE_STAMP_LINE } = await import("./walletmoney.js");
function desk() {
  const state = tourView({ config: { mode: "demo" } }, 0);
  state.tour = null;
  state.page = "verify";
  state.error = "";
  return state;
}
const plain = desk();
plain.pageId = "b-plain";
plain.docs.receipts = [{ id: "r-plain", bill_id: "b-plain", vendor: "Northpier Dairy Co-op", amount_cents: 1300, date: "2026-12-13" }];
plain.verifyResult = { ok: false, text: "No receipt stamp yet" };
const plainHtml = renderScreen(plain);
if (plainHtml.includes(PRACTICE_STAMP_LINE)) throw new Error("plain practice");
if (!plainHtml.includes("This receipt has no stamp. It was saved without one.")) throw new Error("plain why");
if (!plainHtml.includes('href="#/receipt/r-plain"')) throw new Error("plain back");
const held = desk();
held.pageId = "b-held";
held.docs.receipts = [{ id: "r-held", bill_id: "b-held", vendor: "Northpier Dairy Co-op", amount_cents: 1100, date: "2026-12-09", practice_stamp: "ab".repeat(32) }];
held.verifyResult = { ok: true, text: "The saved receipt is the same as when it was stamped." };
const heldHtml = renderScreen(held);
if (!heldHtml.includes(PRACTICE_STAMP_LINE)) throw new Error("held practice");
if (heldHtml.includes("This receipt has no stamp.")) throw new Error("held missing");
process.stdout.write("ok");
"""
    ran = call_js(folder, shown, timeout=40)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"
