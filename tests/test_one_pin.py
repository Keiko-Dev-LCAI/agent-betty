"""One payment keeps the PIN it already collected. A later anchor does not ask again."""

from tests.bzutil import call_js, js_dir


def test_a_payment_pin_is_reused_for_its_anchor(tmp_path):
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
const { samePaymentPin } = await import("./app.js");
const kept = samePaymentPin("704418");
if (kept !== "704418") throw new Error("kept");
if (samePaymentPin("  2291 ") !== "2291") throw new Error("trim");
if (samePaymentPin("") !== "") throw new Error("empty");
if (samePaymentPin("12") !== "") throw new Error("short");
if (samePaymentPin("pin-7044") !== "") throw new Error("words");
process.stdout.write("ok");
"""
    ran = call_js(folder, script, timeout=40)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"
