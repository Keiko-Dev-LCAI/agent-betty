"""A refusal or a wrong PIN stays inside the open window.

The old 429 was a banner on the page behind the window, and the PIN
window closed before the words arrived. Nobody could read them. A
used-up day replaces the action with Close. A wrong PIN keeps Confirm
so a second try works. Two morning bills that share a vendor, amount,
and due date stay distinct by bill number and a written date.
"""

from pathlib import Path

from tests.bzutil import call_js, js_dir

ROOT = Path(__file__).resolve().parents[1]
USED = "Demo use from this network is used up today."
WRONG = "Wrong payment PIN."
PIN_RULE = "Use a payment PIN of 4 to 12 digits."
EXTRA = "Trying again will not help today."


def test_open_window_holds_the_refusal_and_morning_lines_name_the_bill(tmp_path):
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    view_import = app.split('from "./view.js', 1)[0].rsplit("import {", 1)[1]
    assert "windowOpen" in view_import
    submit = app.split("function submitPin", 1)[1].split("function cancelPin", 1)[0]
    assert "S.pinAsk = null" not in submit
    assert f'S.error = "{PIN_RULE}"' in submit
    assert submit.index("ask.pending = true") < submit.index("if (ask.resolve) ask.resolve(pin)")
    assert "return;" in submit.split(PIN_RULE, 1)[1].split("S.error = \"\"", 1)[0]
    cancel = app.split("function cancelPin", 1)[1].split("async function copyWallet", 1)[0]
    assert 'if (resolve && !pending) resolve("");' in cancel
    guard = app.split("error.status === 429", 1)[1].split("error.status === 0", 1)[0]
    assert "windowOpen(S)" in guard
    assert "S.error = message" in guard
    assert "showCatching(true, message)" in guard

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
globalThis.document = {
  getElementById: () => null,
  activeElement: null,
  createElement: () => el(),
  querySelector: () => null,
  querySelectorAll: () => [],
  addEventListener() {},
};
globalThis.window = globalThis;
globalThis.matchMedia = () => ({ matches: false });

const { renderScreen, overlayHTML, windowOpen, walletHelpBody } = await import("./view.js");
const { tourView } = await import("./tour.js");
const { buildBriefing, signInReturn } = await import("./briefing.js");
const { ADDONS, addonHtml } = await import("./addons.js");

const USED = "Demo use from this network is used up today.";
const WRONG = "Wrong payment PIN.";
const PIN_RULE = "Use a payment PIN of 4 to 12 digits.";
const EXTRA = "Trying again will not help today.";
const CHANGED = "The wording on this refusal was changed.";
const WORDS = "It works again on December 24, 2026, Eastern Time.";
const FIELD = {
  reason: "The daily practice payments are finished.",
  again: "Next opening is listed on the field.",
  still: "Open a paid bill or run your own copy.",
};

function desk(index) {
  const state = tourView({ config: { mode: "demo" } }, index || 0);
  state.tour = null;
  state.tourAsk = false;
  state.error = "";
  return state;
}
function paint(state) {
  return renderScreen(state) + overlayHTML(state);
}
function stray(html) {
  let count = 0;
  const parts = html.split('<p class="error"');
  for (let i = 1; i < parts.length; i += 1) {
    if (!parts[i].startsWith(' role="alert" data-window-error')) count += 1;
  }
  return count;
}
function sliceWindow(html, name) {
  const mark = 'data-window="' + name + '"';
  const at = html.indexOf(mark);
  if (at < 0) throw new Error("missing " + name);
  const end = html.indexOf("</form>", at);
  return html.slice(at, end < 0 ? html.length : end);
}
function must(ok, label) {
  if (!ok) throw new Error(label);
}

must(windowOpen({ pinAsk: { reason: "Payment PIN" } }), "pin flag");
must(windowOpen({ separateAsk: {} }), "separate flag");
must(windowOpen({ progressOpen: true }), "progress flag");
must(windowOpen({ noticeHtml: "<p>Terms</p>" }), "notice flag");
must(windowOpen({ payRun: { status: "confirm" } }), "pay flag");
must(windowOpen({ autopayRun: { status: "confirm" } }), "autopay flag");
must(!windowOpen({ payRun: { status: "running" } }), "running flag");
must(!windowOpen({ error: USED }), "error alone");

function withPay(error, field) {
  const state = desk(1);
  const bill = state.docs.bills.find((row) => row.id === "b-nd5");
  const vendor = state.docs.vendors.find((row) => row.id === bill.vendor_id) || {};
  state.payRun = {
    id: "run-f10",
    bill_id: bill.id,
    status: "confirm",
    steps: [],
    review: {
      page_payee: vendor.legal_name || "",
      page_amount_cents: bill.amount_cents,
      page_invoice: bill.invoice_number,
    },
  };
  state.error = error;
  if (field) state.capField = field;
  return state;
}
function withAuto(error, field) {
  const state = desk(0);
  state.autopayRun = { id: "auto-f10", status: "confirm", steps: [] };
  state.error = error;
  if (field) state.capField = field;
  return state;
}
function withPin(error, pending, field) {
  const state = desk(0);
  state.pinAsk = { reason: "Payment PIN", pending: !!pending };
  state.error = error;
  if (field) state.capField = field;
  return state;
}

const usedPay = paint(withPay(CHANGED, FIELD));
const usedPayForm = sliceWindow(usedPay, "pay");
must(stray(usedPay) === 0, "used pay top " + stray(usedPay));
must(usedPayForm.includes('role="alert"'), "used pay alert");
must(usedPayForm.includes(CHANGED) && usedPayForm.includes(EXTRA), "used pay words");
must(!usedPayForm.includes(WORDS), "used pay old words");
must(usedPayForm.includes('data-action="pay-cancel"') && usedPayForm.includes(">Close<"), "used pay close");
must(!usedPayForm.includes("pay-confirm") && !usedPayForm.includes('name="pin"'), "used pay still asks");
const wordsPay = paint(withPay(WORDS));
const wordsPayForm = sliceWindow(wordsPay, "pay");
must(wordsPayForm.includes(WORDS) && !wordsPayForm.includes(EXTRA), "words pay extra");
must(wordsPayForm.includes('data-action="pay-confirm"') && !wordsPayForm.includes(">Close<"), "words pay still asks");

const wrongPay = paint(withPay(WRONG));
const wrongForm = sliceWindow(wrongPay, "pay");
must(stray(wrongPay) === 0, "wrong pay top " + stray(wrongPay));
must(wrongForm.includes(WRONG) && !wrongForm.includes(EXTRA), "wrong pay words");
must(wrongForm.includes('data-action="pay-confirm"') && wrongForm.includes('name="pin"'), "wrong pay retry");
must(!wrongForm.includes(">Close<"), "wrong pay closed");

const usedAuto = paint(withAuto(CHANGED, FIELD));
const usedAutoForm = sliceWindow(usedAuto, "autopay");
must(stray(usedAuto) === 0, "used auto top " + stray(usedAuto));
must(usedAutoForm.includes(CHANGED) && usedAutoForm.includes(EXTRA), "used auto words");
must(usedAutoForm.includes('data-action="autopay-cancel"') && usedAutoForm.includes(">Close<"), "used auto close");
must(!usedAutoForm.includes("autopay-confirm") && !usedAutoForm.includes('name="pin"'), "used auto still asks");
const wordsAuto = paint(withAuto(USED));
const wordsAutoForm = sliceWindow(wordsAuto, "autopay");
must(wordsAutoForm.includes(USED) && !wordsAutoForm.includes(EXTRA), "words auto extra");
must(wordsAutoForm.includes('data-action="autopay-confirm"'), "words auto still asks");

const wrongAuto = paint(withAuto(WRONG));
const wrongAutoForm = sliceWindow(wrongAuto, "autopay");
must(stray(wrongAuto) === 0, "wrong auto top");
must(wrongAutoForm.includes(WRONG) && wrongAutoForm.includes('data-action="autopay-confirm"'), "wrong auto retry");
must(!wrongAutoForm.includes(EXTRA), "wrong auto extra");

const badPin = paint(withPin(PIN_RULE, false));
const badForm = sliceWindow(badPin, "pin");
must(stray(badPin) === 0, "bad pin top " + stray(badPin));
must(badForm.includes(PIN_RULE), "bad pin words");
must((badForm.match(/data-action="submit-pin"/g) || []).length === 1, "one continue");
must(badForm.includes('data-sends="pin"') && badForm.includes(">Cancel<"), "bad pin retry");
must(!badForm.includes(">Close<") && !badForm.includes(EXTRA), "bad pin closed");

const serverPin = paint(withPin(WRONG, true));
const serverForm = sliceWindow(serverPin, "pin");
must(stray(serverPin) === 0, "server pin top");
must(serverForm.includes(WRONG) && serverForm.includes(">Close<"), "server pin close");
must(!serverForm.includes("submit-pin") && !serverForm.includes(EXTRA), "server pin continue");

const dayPin = paint(withPin(CHANGED, true, FIELD));
const dayForm = sliceWindow(dayPin, "pin");
must(dayForm.includes(CHANGED) && dayForm.includes(EXTRA) && dayForm.includes(">Close<"), "day pin");
must(!dayForm.includes("submit-pin") && !dayForm.includes('name="pin"'), "day pin retry");
const wordsPin = paint(withPin(WORDS, true));
const wordsPinForm = sliceWindow(wordsPin, "pin");
must(wordsPinForm.includes(WORDS) && wordsPinForm.includes(">Close<") && !wordsPinForm.includes(EXTRA), "words pin");

const checking = paint(withPin("", true));
const checkingForm = sliceWindow(checking, "pin");
must(checkingForm.includes("Checking…") && !checkingForm.includes("submit-pin"), "checking");
must(stray(checking) === 0, "checking top");

const bare = desk(0);
bare.error = USED;
const bareHtml = paint(bare);
must(!windowOpen(bare), "bare closed");
must(stray(bareHtml) === 1, "bare top " + stray(bareHtml));
must(bareHtml.includes(USED) && !bareHtml.includes("data-window-error") && !bareHtml.includes(EXTRA), "bare words");

const notice = desk(0);
notice.noticeHtml = "<p>Terms</p>";
notice.error = "Please try again tomorrow.";
const noticeHtml = paint(notice);
const noticeAt = noticeHtml.indexOf('data-window="notice"');
must(noticeAt >= 0 && stray(noticeHtml) === 0, "notice top");
must(!noticeHtml.slice(noticeAt, noticeAt + 500).includes(EXTRA), "notice words");
must(noticeHtml.includes('data-action="close-notice"'), "notice close");
const heldNotice = desk(0);
heldNotice.noticeHtml = "<p>Terms</p>";
heldNotice.error = CHANGED;
heldNotice.capField = FIELD;
const heldHtml = paint(heldNotice);
const heldAt = heldHtml.indexOf('data-window="notice"');
must(heldAt >= 0 && heldHtml.slice(heldAt, heldAt + 700).includes(EXTRA), "notice field");
must(heldHtml.slice(heldAt, heldAt + 700).includes(CHANGED), "notice changed");

const morning = desk(0);
morning.page = "briefing";
morning.today = "2026-12-22";
morning.briefing = buildBriefing({
  role: "owner",
  today: "2026-12-22",
  vendors: [{ id: "v-dairy", legal_name: "Northpier Dairy" }],
  bills: [
    { id: "b-a", vendor_id: "v-dairy", invoice_number: "ND-1042", amount_cents: 1200, due_date: "2026-12-26", status: "Approved, waiting for Betty" },
    { id: "b-b", vendor_id: "v-dairy", invoice_number: "ND-1043", amount_cents: 1200, due_date: "2026-12-26", status: "Approved, waiting for Betty" },
  ],
  events: [{ id: "ev-1", title: "Dock delivery", date: "2026-12-22", start: "09:00" }],
  runsReady: true,
  calendarReady: true,
});
const morningHtml = paint(morning);
const lines = [...morningHtml.matchAll(/<p class="morning-line"><span>([^<]*)<\/span>/g)].map((row) => row[1]);
const dairy = lines.filter((line) => line.includes("Northpier Dairy"));
must(dairy.length === 2 && dairy[0] !== dairy[1], "dairy lines " + JSON.stringify(lines));
must(dairy.includes("Northpier Dairy · ND-1042 · $12.00 · Ready to pay · Dec 26, 2026"), "nd1042 " + dairy.join(" | "));
must(dairy.includes("Northpier Dairy · ND-1043 · $12.00 · Ready to pay · Dec 26, 2026"), "nd1043 " + dairy.join(" | "));
must(lines.includes("Dock delivery · Dec 22, 2026"), "appt " + JSON.stringify(lines));
must(!lines.some((line) => /\d{4}-\d{2}-\d{2}/.test(line)), "iso line");

const one = desk(0);
one.page = "companies";
one.companies = [];
const oneHtml = paint(one);
must(oneHtml.includes("You are in ") && !oneHtml.includes("<h2>Companies</h2>"), "one company");
must(oneHtml.includes("sign out and sign in again") && oneHtml.includes('data-action="log-off"'), "one switch");
must(oneHtml.includes('href="#/addons"') && !oneHtml.includes("pick-company"), "one back");

const many = desk(0);
many.page = "companies";
many.companies = [
  { business_id: "biz-a", name: "Northpier Salt", role: "owner" },
  { business_id: "biz-b", name: "Harbor Glass", role: "approver" },
];
const manyHtml = paint(many);
must(manyHtml.includes("This sign-in is on more than one company."), "many lead");
must(manyHtml.includes('data-action="pick-company" data-id="biz-a"'), "pick a");
must(manyHtml.includes("Northpier Salt · Owner") && manyHtml.includes("Harbor Glass · Approver"), "pick labels");
must(!manyHtml.includes("You are in "), "many here");

const back = signInReturn("#/companies");
must(back.why === "Sign in to open Companies." && back.place === "#/companies", "signed out");

const help = walletHelpBody({ config: { mode: "demo" } });
must(help.startsWith("<p>To sign in you need a wallet."), "wallet start");
must(!/Rabby|Coinbase|Ledger|Trezor|Rainbow|Trust Wallet|Brave/.test(help), "other wallet");
must(!help.includes("metamask.io"), "old wallet host");

for (const title of ["Sync the calendar with Google or Outlook", "Download the bank file", "Download books for other software"]) {
  const card = ADDONS.find((row) => row.title === title);
  if (!card || card.limits.startsWith("Not built")) throw new Error("prefix " + title);
}
const cards = addonHtml({ features: [{ id: "companies", href: "#/companies", name: "Companies" }] });
must(cards.includes('href="/#/companies"'), "companies href");
must(cards.includes("<b>What it cannot do.</b>") && !cards.includes("<b>Limits.</b>"), "limits label");
must(cards.includes(">Developer guide<"), "guide link");

process.stdout.write("ok");
"""
    ran = call_js(folder, script, timeout=40)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"
    wallet = (ROOT / "server.py").read_text(encoding="utf-8")
    page = wallet.split("def _wallet_html", 1)[1].split("\ndef ", 1)[0]
    assert "MetaMask is one that works with Betty in a computer browser." in page
    assert 'href="https://metamask.com/download" target="_blank" rel="noopener"' in page
    assert "Use this link. Copies of this page exist that steal wallets." in page
    assert "metamask.io" not in page.lower()
    for name in ("Rabby", "Coinbase", "Ledger", "Trezor", "Rainbow", "Trust Wallet", "Brave"):
        assert name not in page


def test_a_cap_refusal_stays_next_to_the_start(tmp_path):
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    assert "function holdCap" in app
    assert "function releaseCap" in app
    moved = app.split("function syncHash", 1)[1].split("S.page = nextPage", 1)[0]
    assert 'S.capNote = ""' in moved
    guard = app.split("error.status === 429", 1)[1].split("error.status === 0", 1)[0]
    hold = app.split("function holdCap", 1)[1].split("function releaseCap", 1)[0]
    assert 'holdCap(message, "", error && error.cap)' in guard
    assert "error.cap" in guard
    assert "It works again on" not in hold
    assert "readCap" in hold
    assert "windowOpen(S)" in guard
    assert "showCatching(true, message)" in guard
    assert "It works again on" not in (ROOT / "static/js/ask-outcome.js").read_text(encoding="utf-8")
    assert "capField" in view.split("function capHeld", 1)[1].split("export function capNoteHtml", 1)[0]
    assert "It works again on" not in view.split("function capHeld", 1)[1].split("function err", 1)[0]
    bill = view.split("function billDetail", 1)[1].split("function chromePanel", 1)[0]
    assert bill.index('data-action="pay-now"') < bill.index('capNoteHtml(s, "pay")')
    ask = view.split("function askPanel", 1)[1].split("function browserDot", 1)[0]
    assert ask.index('capNoteHtml(s, "ask")') < ask.index('data-action="ask-send"')
    forms = view.split("function formsPage", 1)[1].split("function canMakeReports", 1)[0]
    assert 'data-action="fill-form"' in forms and 'capNoteHtml(s, "form")' in forms
    take_at = view.index('data-action="report-take"')
    assert 'capNoteHtml(s, "summary")' in view[take_at:take_at + 500]
    morning = view.split("function briefingTail", 1)[1].split("function morningStatus", 1)[0]
    assert 'capNoteHtml(s, "summary")' in morning
    auto = view.split("function autopayCheckButton", 1)[1].split("function autopayPanel", 1)[0]
    assert 'capNoteHtml(s, "autopay")' in auto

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
globalThis.document = {
  getElementById: () => null, activeElement: null, createElement: () => el(),
  querySelector: () => null, querySelectorAll: () => [], addEventListener() {},
};
globalThis.window = globalThis;
globalThis.matchMedia = () => ({ matches: false });
const { capNoteHtml } = await import("./view.js");
const note = "This free demo allows a set number of practice payments a day for each internet connection. People who share a connection share that number. It works again on December 24, 2026, Eastern Time. You can still open a paid bill, its receipt and its check, or run your own copy.";
const pay = capNoteHtml({ capNote: note, capWhere: "pay" }, "pay");
if (!pay.includes('role="status"') || !pay.includes("data-cap-note") || !pay.includes(note)) throw new Error("pay " + pay);
if (capNoteHtml({ capNote: note, capWhere: "pay" }, "ask") !== "") throw new Error("wrong place");
if (capNoteHtml({ capNote: "", capWhere: "pay" }, "pay") !== "") throw new Error("empty");
if (capNoteHtml(null, "pay") !== "") throw new Error("missing");
process.stdout.write("ok");
"""
    ran = call_js(folder, script, timeout=40)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"
