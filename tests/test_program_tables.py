"""Program tables stay frozen, and a desk wipe still clears company text."""

from pathlib import Path

from tests.bzutil import call_js, js_dir

ROOT = Path(__file__).resolve().parents[1]

SCRIPT = r"""
import { readdir } from "node:fs/promises";
import path from "node:path";
import { pathToFileURL } from "node:url";

function memory() {
  const data = new Map();
  return {
    getItem: (key) => (data.has(key) ? data.get(key) : null),
    setItem: (key, value) => data.set(key, String(value)),
    removeItem: (key) => data.delete(key),
    key: (index) => [...data.keys()][index] ?? null,
    get length() { return data.size; },
  };
}
function listen() {}
globalThis.localStorage = memory();
globalThis.sessionStorage = memory();
globalThis.addEventListener = listen;
globalThis.removeEventListener = listen;
globalThis.document = {
  body: { dataset: {}, addEventListener: listen, removeEventListener: listen },
  documentElement: { dataset: {} },
  head: { append() {} },
  activeElement: null,
  getElementById() { return null; },
  querySelector() { return null; },
  querySelectorAll() { return []; },
  createElement() {
    return { style: {}, dataset: {}, classList: { add() {}, remove() {} }, setAttribute() {}, append() {}, addEventListener: listen };
  },
  addEventListener: listen,
  removeEventListener: listen,
};
globalThis.window = globalThis;
function put(name, value) {
  const desc = Object.getOwnPropertyDescriptor(globalThis, name);
  if (desc && desc.writable === false && desc.configurable === false) return;
  try {
    Object.defineProperty(globalThis, name, { value, configurable: true, writable: true });
  } catch {
    try { globalThis[name] = value; } catch { /* a built-in stays */ }
  }
}
put("location", { hash: "", search: "", href: "http://127.0.0.1/", origin: "http://127.0.0.1", pathname: "/" });
put("history", { replaceState() {}, pushState() {}, back() {}, forward() {} });
globalThis.fetch = async () => ({ ok: true, status: 200, json: async () => ({}), text: async () => "" });
globalThis.matchMedia = () => ({ matches: false, addEventListener: listen, removeEventListener: listen });

const { isProgramTable, frozenTable, keep } = await import("./program.js");
const names = (await readdir(".")).filter((name) => name.endsWith(".js")).sort();
const misses = [];
for (const name of names) {
  try {
    const mod = await import(pathToFileURL(path.join(process.cwd(), name)).href);
    for (const [key, value] of Object.entries(mod)) {
      if (key === "sessionState" || key === "officeFileCache") continue;
      if (!isProgramTable(value)) continue;
      if (!frozenTable(value)) misses.push(`${name} ${key}`);
    }
  } catch (error) {
    const line = String((error && error.message) || "failed").split("\n")[0].slice(0, 180);
    misses.push(`${name} import ${line}`);
  }
}
try {
  const sheet = await import("./sheet.js");
  const app = await import("./app.js");
  const company = { name: "Harbor Desk", notes: { line: "Dock" } };
  const table = keep(["Vendor", "Amount"]);
  app.sessionState.extraCompany = company;
  app.sessionState.extraTable = table;
  app.sessionState.billColumns = sheet.billColumns(null);
  await app.wipeSession();
  if (company.name !== "" || company.notes.line !== "") misses.push("company kept");
  if (table[0] !== "Vendor" || table[1] !== "Amount") misses.push("table wiped");
  if (sheet.BILL_COLUMNS[0][1] !== "Vendor" || sheet.VENDOR_COLUMNS[0][1] !== "Name") misses.push("columns wiped");
  if (sheet.billColumns(null)[0][1] !== "Vendor") misses.push("fresh columns wiped");
} catch (error) {
  const line = String((error && error.message) || "wipe failed").split("\n")[0].slice(0, 180);
  misses.push(`wipe ${line}`);
}
if (misses.length) {
  process.stdout.write(misses.join("\n"));
  process.exit(1);
}
process.stdout.write("ok");
process.exit(0);
"""


def test_exported_tables_are_frozen_and_company_text_is_wiped(tmp_path):
    folder = js_dir(tmp_path)
    ran = call_js(folder, SCRIPT, timeout=120)
    assert ran.returncode == 0, (ran.stdout or "")[-500:] or (ran.stderr or "")[-500:]
    assert ran.stdout.strip() == "ok"
    assert (ROOT / "static" / "js" / "program.js").is_file()
