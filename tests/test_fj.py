"""One bounded spreadsheet reader. A bad file does not block the rest."""

import json
from pathlib import Path

from tests.bzutil import call_js, js_dir

ROOT = Path(__file__).resolve().parents[1]
XLSX = ROOT / "static" / "vendor" / "xlsx.full.min.js"
XMLDOM = ROOT / "tests" / "vendor" / "xmldom" / "lib" / "index.js"


def _app():
    return (ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")


def _fn(source, name):
    start = source.split(f"function {name}", 1)[1]
    return start.split("\nfunction ", 1)[0].split("\nasync function ", 1)[0]


def test_headers_keep_their_columns_and_a_huge_sheet_is_refused(tmp_path):
    script = r"""
import { createRequire } from "module";
import { FILE_MAX, TOO_BIG, ZIP_ENTRIES, fileTooBig, freshZipBudget, noteZipEntry, rowsFromGrid } from "./sheetread.js";
import { forgetSkip, headerKey, officeMapStep, rememberSkip, parseWorkbook, unzip, zipStore } from "./office.js";
import { unzip as readSheetZip } from "./sheet.js";
import { renderScreen } from "./view.js";

const require = createRequire(import.meta.url);
const xmlDom = require(process.env.FJ_XMLDOM);
globalThis.DOMParser = xmlDom.DOMParser;
globalThis.XMLSerializer = xmlDom.XMLSerializer;
const XLSX = require(process.env.FJ_XLSX);
globalThis.XLSX = XLSX;

function fail(code) { process.stderr.write(code + "\n"); process.exit(1); }

const book = XLSX.utils.book_new();
const vendors = XLSX.utils.aoa_to_sheet([
  ["Proveedor", "", "Sitio", "Cuenta"],
  ["Molino Sur", "skip-me", "https://pay.molino.example", "44021"],
]);
XLSX.utils.book_append_sheet(book, vendors, "Vendors");
const phones = XLSX.utils.aoa_to_sheet([
  ["Teléfono", "Teléfono"],
  ["555-0100", "555-0199"],
]);
XLSX.utils.book_append_sheet(book, phones, "Phones");
const packed = XLSX.write(book, { type: "array", bookType: "xlsx" });
const sheets = await parseWorkbook("vendors.xlsx", packed);
const vendor = rowsFromGrid(sheets[0].grid);
const row = vendor.rows[0] || {};
if (row.Proveedor !== "Molino Sur") fail("name");
if (row.B !== "skip-me") fail("blank");
if (row.Sitio !== "https://pay.molino.example") fail("site");
if (row.Cuenta !== "44021") fail("account");
const phone = rowsFromGrid(sheets[1].grid);
const both = phone.rows[0] || {};
if (phone.headers[0] !== "Teléfono" || phone.headers[1] !== "Teléfono 2") fail("dup-header");
if (both["Teléfono"] !== "555-0100" || both["Teléfono 2"] !== "555-0199") fail("dup-value");

if (fileTooBig(FILE_MAX) || !fileTooBig(FILE_MAX + 1)) fail("cap");
const startedSize = performance.now();
let sizeMessage = "";
try { await parseWorkbook("big.xlsx", new Uint8Array(FILE_MAX + 1)); }
catch (err) { sizeMessage = err.message; }
if (sizeMessage !== TOO_BIG || performance.now() - startedSize > 1000) fail("size");

let expanded = false;
const reader = {
  read() { return { SheetNames: ["Bomb"], Sheets: { Bomb: { "!ref": "A1:XFD1048576" } } }; },
  utils: { sheet_to_json() { expanded = true; return []; } },
};
const startedRef = performance.now();
let refMessage = "";
try { await parseWorkbook("bomb.xlsx", new Uint8Array(4096), reader); }
catch (err) { refMessage = err.message; }
if (refMessage !== TOO_BIG || expanded || performance.now() - startedRef > 1000) fail("ref");

const loaded = [];
let refused = "";
const csv = new TextEncoder().encode("Proveedor,Sitio\nMolino,https://pay.molino.example\n");
for (const file of [
  { name: "bomb.xlsx", buf: new Uint8Array(4096), reader },
  { name: "ok.csv", buf: csv },
]) {
  try {
    const got = await parseWorkbook(file.name, file.buf, file.reader);
    loaded.push(rowsFromGrid(got[0].grid).rows[0].Sitio);
  } catch (err) {
    refused = err.message;
  }
}
if (refused !== TOO_BIG || loaded[0] !== "https://pay.molino.example") fail("others");

let ratio = "";
try { noteZipEntry(freshZipBudget(), 900 * 1024, Math.floor(1.5 * 1024 * 1024 * 1024)); }
catch (err) { ratio = err.message; }
if (ratio !== TOO_BIG) fail("ratio");
const budget = freshZipBudget();
for (let i = 0; i < ZIP_ENTRIES; i += 1) noteZipEntry(budget, 1, 1);
let countMessage = "";
try { noteZipEntry(budget, 1, 1); }
catch (err) { countMessage = err.message; }
if (countMessage !== TOO_BIG) fail("count");

function u16(view, offset, value) { view.setUint16(offset, value, true); }
function u32(view, offset, value) { view.setUint32(offset, value >>> 0, true); }
const bombName = new TextEncoder().encode("xl/worksheets/sheet1.xml");
const declared = Math.floor(1.5 * 1024 * 1024 * 1024);
const comp = 900 * 1024;
const central = new Uint8Array(46 + bombName.length);
const centralView = new DataView(central.buffer);
u32(centralView, 0, 0x02014b50);
u16(centralView, 10, 8);
u32(centralView, 20, comp);
u32(centralView, 24, declared);
u16(centralView, 28, bombName.length);
central.set(bombName, 46);
const eocd = new Uint8Array(22);
const endView = new DataView(eocd.buffer);
u32(endView, 0, 0x06054b50);
u16(endView, 8, 1);
u16(endView, 10, 1);
u32(endView, 12, central.length);
const officeBomb = new Uint8Array(central.length + eocd.length);
officeBomb.set(central, 0);
officeBomb.set(eocd, central.length);
let officeMessage = "";
try { await unzip(officeBomb); }
catch (err) { officeMessage = err.message; }
if (officeMessage !== TOO_BIG) fail("office-zip");

const many = new Uint8Array(22);
const manyView = new DataView(many.buffer);
u32(manyView, 0, 0x06054b50);
u16(manyView, 10, ZIP_ENTRIES + 1);
let manyMessage = "";
try { await unzip(many); }
catch (err) { manyMessage = err.message; }
if (manyMessage !== TOO_BIG) fail("office-count");

const local = new Uint8Array(30 + bombName.length);
const localView = new DataView(local.buffer);
u32(localView, 0, 0x04034b50);
u16(localView, 8, 8);
u32(localView, 18, comp);
u32(localView, 22, declared);
u16(localView, 26, bombName.length);
local.set(bombName, 30);
let sheetMessage = "";
try { await readSheetZip(local); }
catch (err) { sheetMessage = err.message; }
if (sheetMessage !== TOO_BIG) fail("sheet-zip");

const stored = new Map();
stored.set("hello.txt", new TextEncoder().encode("hello"));
const round = zipStore(stored);
const back = await unzip(round);
if (new TextDecoder().decode(back.get("hello.txt")) !== "hello") fail("round");
const sheetBack = await readSheetZip(round);
const hello = sheetBack.find((file) => file.name === "hello.txt");
if (!hello || new TextDecoder().decode(hello.data) !== "hello") fail("sheet-round");

const queue = [];
for (let i = 0; i < 45; i += 1) queue.push({ grid: [[`Col${i}`, "Amt"], ["x", "1"]] });
let mapped = 0;
let posts = 0;
while (queue.length) {
  const step = officeMapStep(queue[0], [], [], mapped);
  if (step.action === "more") break;
  if (step.action !== "post") fail("batch-action");
  posts += 1;
  mapped += 1;
  queue.shift();
}
if (posts !== 3 || queue.length !== 42) fail("batch");
mapped = 0;
let morePosts = 0;
while (queue.length && morePosts < 3) {
  const step = officeMapStep(queue[0], [], [], mapped);
  if (step.action !== "post") fail("more-action");
  morePosts += 1;
  mapped += 1;
  queue.shift();
}
if (morePosts !== 3) fail("map-more");

const first = { grid: [["Proveedor", "Sitio"], ["Molino", "https://pay.molino.example"]] };
const key = headerKey(first.grid[0]);
const skipped = rememberSkip([], key);
if (officeMapStep(first, [], skipped, 0).action !== "skip") fail("remember");
const changed = { grid: [["Proveedor", "Cuenta"], ["Molino", "44021"]] };
if (headerKey(changed.grid[0]) === key) fail("same-key");
if (officeMapStep(changed, [], skipped, 0).action !== "post") fail("changed-header");
if (officeMapStep(first, [], forgetSkip(skipped, [key]), 0).action !== "post") fail("saved");

const base = {
  screen: "app", page: "stock", pageId: "", today: "2026-12-25",
  config: { mode: "self-hosted", ai_mode: "mock" },
  me: { effective_role: "owner", role: "owner", status: "active", rules: {}, pay_tested: [], models: {} },
  docs: { bills: [], vendors: [], profile: { legal_name: "Harbor" }, contacts: [], sites: [], policies: [], office: {} },
  officeSupported: true, officeLost: false, officeHits: [], officeFiles: [],
  toasts: [], alertRows: [], activity: [],
};
const quiet = renderScreen(base);
if (!quiet.includes("Nothing is here yet") || quiet.includes("Connect a folder first")) fail("stock");
if (quiet.includes("office-map-more")) fail("no-more");
const stock = renderScreen({ ...base, officeMapMore: true });
if (!stock.includes('data-action="office-map-more"') || !stock.includes("Map more")) fail("stock-more");
const settings = renderScreen({
  ...base,
  page: "settings",
  pageId: "office",
  officeMapMore: true,
  officeMessage: TOO_BIG,
  officeFiles: [{ path: "bomb.xlsx", ticked: true }, { path: "ok.csv", ticked: true }],
});
if (!settings.includes("bomb.xlsx") || !settings.includes("office-tick")) fail("untick");
if (!settings.includes("Read the ticked files") || !settings.includes("Map more")) fail("settings-buttons");
if (!settings.includes(TOO_BIG)) fail("settings-message");
process.stdout.write("ok");
"""
    done = call_js(
        js_dir(tmp_path),
        script,
        {"FJ_XLSX": XLSX.as_posix(), "FJ_XMLDOM": XMLDOM.as_posix()},
        timeout=60,
    )
    assert done.returncode == 0, done.stderr or done.stdout


def test_file_handlers_report_through_guard_and_settings_lists_names():
    app = _app()
    assert '"setup-vendor-file": guard(setupVendorFile)' in app
    assert '"contact-file": guard(contactFile)' in app
    assert '"contact-import": guard(importContacts)' in app
    assert '"office-read": guard(readOfficeFiles)' in app
    assert '"office-refresh": guard(refreshOffice)' in app
    assert '"office-save-map": guard(saveOfficeMap)' in app
    assert '"office-map-more": guard(mapMoreOffice)' in app
    assert "const onReconcileFile = guard(" in app
    assert "fileTooBig(file.size)" in app
    assert "rowsFromGrid" in app
    assert "officeMapStep" in app
    assert "rememberSkip" in app
    assert "forgetSkip" in app
    settings = app.split('S.page === "settings" && S.pageId === "office"', 1)[1].split('if (S.page === "log")', 1)[0]
    assert "loadOfficeFiles()" in settings
    assert "readOfficeFiles" not in settings
    assert "getFile" not in settings
    refresh = _fn(app, "refreshOffice")
    assert 'if (pressed) told("Connect a folder first (Settings > Office)")' in refresh
    sheet = (ROOT / "static" / "js" / "sheet.js").read_text(encoding="utf-8")
    unzip = sheet.split("export async function unzip", 1)[1].split("\nfunction ", 1)[0]
    assert "const headerAt = offset" in unzip
    assert unzip.index("headerAt + 22") < unzip.index("inflateRaw")
    assert unzip.index("zipEntryAllowed") < unzip.index("inflateRaw")
    match = (ROOT / "static" / "js" / "reconcile-match.js").read_text(encoding="utf-8")
    assert "Math.max(..." not in match
    assert "maxOf(" in match


def test_a_long_bank_csv_does_not_throw_a_range_error(tmp_path):
    script = r"""
import { readBank } from "./reconcile-match.js";
import { FILE_MAX, fileTooBig } from "./sheetread.js";
const lines = ["Datum;Omschrijving;Bedrag"];
for (let i = 0; i < 220000; i += 1) {
  const day = String((i % 27) + 1).padStart(2, "0");
  lines.push("2024-01-" + day + ";Groente " + i + ";12.50");
}
const text = lines.join("\n");
const out = { bytes: text.length, over: fileTooBig(text.length), cap: FILE_MAX };
if (out.over) {
  process.stdout.write(JSON.stringify(out));
  process.exit(0);
}
const started = performance.now();
try {
  const got = readBank(text);
  out.threw = "";
  out.error = got.error || "";
  out.rows = got.rows.length;
  out.date = got.rows[0] ? got.rows[0].date : "";
  out.desc = got.rows[0] ? got.rows[0].description : "";
  out.cents = got.rows[0] ? got.rows[0].amount_cents : null;
} catch (err) {
  out.threw = String(err && err.message || err);
  out.rows = 0;
  out.error = "";
}
out.elapsed = performance.now() - started;
process.stdout.write(JSON.stringify(out));
"""
    done = call_js(js_dir(tmp_path), script, timeout=120)
    assert done.returncode == 0, done.stderr or done.stdout
    got = json.loads(done.stdout)
    assert got["over"] is False
    assert "RangeError" not in got.get("threw", "")
    assert got["threw"] == ""
    assert got["rows"] > 0 or got["error"]
    if got["rows"]:
        assert got["date"] == "2024-01-01"
        assert got["desc"].startswith("Groente")
        assert got["cents"] == 1250
