"""A demo wallet is not asked for money, including the receipt stamp."""

from pathlib import Path

import demopolicy
from tests.bzutil import call_js, js_dir

ROOT = Path(__file__).resolve().parents[1]
FEE = "The receipt stamp is optional. The wallet pays a small Lightchain network fee."
REFUSAL = "A demo does not make a real payment."


def test_the_stamp_is_the_named_wallet_exception():
    assert demopolicy.STAMP_FEE == FEE
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    form = view.split("function receiptsAnchorForm", 1)[1].split("function receiptForBill", 1)[0]
    receipts = form.split('id="sec-anchor"', 1)[1]
    shared = "A stamp lets you check later that a saved receipt was not changed. It does not prove that the bank moved the money."
    assert form.index(shared) < form.index("data-stamp-which")
    assert form.count(shared) == 1
    assert "DEMO_STAMP_LINE" in form
    assert "STAMP_FEE_LINE" in form
    assert "stampSwitchNote(s)" not in form
    label_at = receipts.index("<label class=\"check\">")
    label_end = receipts.index("</label>", label_at)
    assert "Stamp each new receipt." in receipts[label_at:label_end]
    assert 'name="on"' in receipts[label_at:label_end]
    assert 's.me.anchor_on ? " checked" : ""' in receipts[label_at:label_end]
    assert "Save this choice" in receipts
    assert "Stamp today's receipts now" in receipts
    api = (ROOT / "static/js/api.js").read_text(encoding="utf-8")
    pay = api.split("export async function sendValueTransaction", 1)[1].split("export async function signBaseUsdc", 1)[0]
    usdc = api.split("export async function signBaseUsdc", 1)[1].split("export async function sendSelfTransaction", 1)[0]
    stamp = api.split("export async function sendSelfTransaction", 1)[1].split("export async function personalSign", 1)[0]
    sign = api.split("export async function personalSign", 1)[1]
    assert pay.index("await requireWalletMoney()") < pay.index("ethereum.request")
    assert usdc.index("await requireWalletMoney()") < usdc.index("ethereum.request")
    assert stamp.index("await requireWalletMoney()") < stamp.index("ethereum.request")
    assert "sayStampFee" not in api
    assert "stampFeeFirst" not in api
    assert "requireWalletMoney" not in sign
    assert "serverMode" not in sign
    shared = (ROOT / "static/js/walletmoney.js").read_text(encoding="utf-8")
    assert FEE in shared
    assert REFUSAL in shared


def test_a_demo_wallet_is_not_asked_for_money(tmp_path):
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
globalThis.window = globalThis;
const practiceLine = "Practice stamp. Nothing is written to Lightchain and nothing is paid.";
const refusal = "A demo does not make a real payment.";
const timeline = [];
let mode = "demo";
let fail = false;
let chain = "0x23f0";
globalThis.fetch = async () => {
  timeline.push("config");
  if (fail) throw new Error("offline");
  return { ok: true, json: async () => ({ mode }) };
};
const from = "0x" + Array.from({ length: 40 }, (_, i) => (i % 16).toString(16)).join("");
globalThis.ethereum = {
  request: async ({ method, params }) => {
    timeline.push("wallet:" + method);
    if (method === "eth_sendTransaction") timeline.push("tx:" + JSON.stringify(params && params[0]));
    if (method === "eth_requestAccounts") return [from];
    if (method === "eth_chainId") return chain;
    if (method === "eth_sendTransaction") return "0xsent";
    if (method === "eth_signTypedData_v4" || method === "personal_sign") return "0xsigned";
    throw new Error(method);
  },
};
window.ethereum = ethereum;
globalThis.document = {
  getElementById: () => null,
  createElement: () => {
    const node = { id: "", className: "", setAttribute() {} };
    Object.defineProperty(node, "textContent", {
      set(value) { timeline.push("fee:" + String(value)); },
      get() { return ""; },
    });
    return node;
  },
  body: { prepend() {}, insertBefore() {} },
};
const { sendValueTransaction, signBaseUsdc, sendSelfTransaction, personalSign } = await import("./api.js");
const { stampSwitchNote } = await import("./view.js");
const accept = {
  scheme: "exact",
  network: "eip155:8453",
  asset: from,
  payTo: from,
  maxAmountRequired: "1",
  extra: { name: "USD Coin", version: "2" },
};

async function refuses(run) {
  timeline.length = 0;
  let caught = "";
  try { await run(); } catch (error) { caught = String(error && error.message || ""); }
  if (caught !== refusal) throw new Error("refusal");
  if (timeline.some((item) => item.startsWith("wallet:"))) throw new Error("wallet opened");
}

mode = "demo";
fail = false;
await refuses(() => sendValueTransaction({ to: from, valueWei: "1", data: "0x" }));
await refuses(() => signBaseUsdc(accept));
fail = true;
await refuses(() => sendValueTransaction({ to: from, valueWei: "1", data: "0x" }));
await refuses(() => signBaseUsdc(accept));
fail = false;
mode = "   ";
await refuses(() => sendValueTransaction({ to: from, valueWei: "1", data: "0x" }));
mode = "";
await refuses(() => signBaseUsdc(accept));

mode = "self-hosted";
chain = "0x23f0";
timeline.length = 0;
const sent = await sendValueTransaction({ to: from, valueWei: "1", data: "0x" });
if (sent !== "0xsent") throw new Error("value");
if (!timeline.includes("wallet:eth_sendTransaction")) throw new Error("value wallet");
if (timeline.some((item) => item.startsWith("fee:"))) throw new Error("fee on value");

chain = "0x2105";
timeline.length = 0;
const signed = await signBaseUsdc(accept);
if (!signed) throw new Error("usdc");
if (!timeline.includes("wallet:eth_signTypedData_v4")) throw new Error("usdc wallet");

timeline.length = 0;
fail = true;
const mark = await personalSign("AgentBetty|login|check", from);
if (mark !== "0xsigned") throw new Error("sign");
if (!timeline.includes("wallet:personal_sign")) throw new Error("sign wallet");
if (timeline.includes("config")) throw new Error("sign asked the server");

mode = "demo";
fail = false;
chain = "0x23f0";
await refuses(() => sendSelfTransaction("0xdata"));
fail = true;
await refuses(() => sendSelfTransaction("0xdata"));
mode = "   ";
fail = false;
await refuses(() => sendSelfTransaction("0xdata"));

mode = "self-hosted";
fail = false;
timeline.length = 0;
const quiet = await sendSelfTransaction("0xdata");
if (quiet !== "0xsent") throw new Error("self stamp");
if (timeline.some((item) => item.startsWith("fee:"))) throw new Error("self fee");
const selfTx = timeline.filter((item) => item.startsWith("tx:")).map((item) => JSON.parse(item.slice(3)));
if (selfTx.length !== 1 || selfTx[0].from !== from || selfTx[0].to !== from || selfTx[0].value !== "0x0") throw new Error("self shape");

const demoNote = stampSwitchNote({ config: { mode: "demo" }, me: {} });
if (!demoNote.includes(practiceLine) || !demoNote.includes("data-practice-stamp")) throw new Error("switch");
if (demoNote.includes("real LCAI")) throw new Error("demo fee");
if (stampSwitchNote({ config: { mode: "self-hosted" }, me: { anchor_on: 1 } })) throw new Error("self switch");
if (stampSwitchNote({ me: {} })) throw new Error("blank switch");
process.stdout.write("ok");
"""
    ran = call_js(folder, script, timeout=40)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"
