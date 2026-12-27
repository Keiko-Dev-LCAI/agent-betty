"""One number, one label, and one guard for reconcile, reports, alerts, and exports."""

import json
import shutil
import subprocess
import zipfile
from pathlib import Path

from agents_parse import invoice_key
from tests.buildnum import strip_build
from tests.test_api import _fresh

ROOT = Path(__file__).resolve().parents[1]
JS = (
    "alerts.js", "format.js", "owed.js", "customize.js", "reports.js", "clock.js", "letters.js",
    "pay-outcome.js", "reconcile-match.js", "sheet.js", "sheetread.js", "program.js",
)


def test_config_publishes_the_paid_log(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path / "cfg")
    body = client.get("/api/config")
    assert body.status_code == 200, body.text
    assert body.json()["paid_log_actions"] == ["bill_mark_hand", "bill_paid", "bill_stamp"]
    assert invoice_key("EF 91") == invoice_key("ef-91") == "EF91"


def test_shared_numbers_labels_and_export_guard(tmp_path):
    node = shutil.which("node")
    assert node
    folder = tmp_path / "js"
    folder.mkdir()
    for name in JS:
        text = strip_build((ROOT / "static/js" / name).read_text(encoding="utf-8"))
        (folder / name).write_text(text, encoding="utf-8")
    out = tmp_path / "sheets.xlsx"
    script = r"""
import { createRequire } from "module";
import { writeFileSync } from "fs";
import { computeBillAlerts, invoiceKey, paidConfirmed, payBlockError, usePaidActions } from "./alerts.js";
import { draftLetter } from "./letters.js";
import { receiptModel } from "./pay-outcome.js";
import { confirmedPayload, exportCsvText, matchRows, parseBank, typedReconcileWindow, windowClampNote } from "./reconcile-match.js";
import { dueRange, reportColumnPlan, savedRows } from "./reports.js";
import { frozenSheetXml, rowsToSheet, tableWorkbook } from "./sheet.js";

const require = createRequire(import.meta.url);
const XLSX = require(XLSX_PATH);
globalThis.XLSX = XLSX;
globalThis.window = globalThis;

if (invoiceKey("EF 91") !== "EF91" || invoiceKey("ef-91") !== "EF91") throw new Error("invoice key");
usePaidActions(["bill_stamp"]);
const stamped = { id: "b-cedar", status: "Paid", vendor_id: "v-cedar", invoice_number: "CM-14" };
if (paidConfirmed(stamped, [{ action: "bill_mark_hand", target: "b-cedar" }])) throw new Error("hand followed the published list");
if (!paidConfirmed(stamped, [{ action: "bill_stamp", target: "b-cedar" }])) throw new Error("stamp");
usePaidActions(["bill_mark_hand", "bill_paid", "bill_stamp"]);

const vendor = { id: "v-cedar", legal_name: "Cedar Malt", biller_autopay: "on" };
const paidBill = { id: "b-cedar", vendor_id: "v-cedar", invoice_number: "CM-14", status: "Paid", amount_cents: 6400, due_date: "2026-04-01", paid_date: "2026-04-04" };
const quiet = computeBillAlerts({ bills: [paidBill], vendors: [vendor], rules: {}, limitCents: 100000, today: "2026-04-04", activity: [{ action: "bill_stamp", target: "b-cedar" }] });
if (quiet.some((row) => row.rule === "paid_unconfirmed" || row.severity === "critical")) throw new Error("autopay confirmed");
const missing = computeBillAlerts({ bills: [{ id: "b-open", vendor_id: "v-cedar", invoice_number: "CM-15", status: "Unpaid", amount_cents: 6400, due_date: "2026-03-01" }], vendors: [vendor], rules: {}, limitCents: 500000, today: "2026-04-10", activity: [] });
const late = missing.find((row) => row.rule === "autopay_missing");
if (!late || !late.message.includes("Cedar Malt") || !late.message.includes("CM-15")) throw new Error("named autopay");
const switched = computeBillAlerts({ bills: [{ id: "b-open", vendor_id: "v-cedar", invoice_number: "CM-15", status: "Unpaid", amount_cents: 6400, due_date: "2026-03-01" }], vendors: [vendor], rules: { autopay_missing: { on: false } }, limitCents: 500000, today: "2026-04-10", activity: [] });
if (switched.some((row) => row.rule === "autopay_missing")) throw new Error("autopay switch");
const blocked = payBlockError({ id: "b-open", vendor_id: "v-cedar", amount_cents: 6400 }, [late], [vendor], 100);
if (!blocked.includes("Cedar Malt") || !blocked.includes("check it first") || blocked === "That bill is over the limit.") throw new Error("block text");
const over = payBlockError({ id: "b-open", vendor_id: "v-cedar", amount_cents: 6400 }, [], [vendor], 100);
if (over !== "That bill is over the limit.") throw new Error("limit text");

const same = computeBillAlerts({
  bills: [
    { id: "b-a", vendor_id: "v-cedar", invoice_number: "EF 91", invoice_date: "2026-04-04", amount_cents: 500, status: "Unpaid" },
    { id: "b-b", vendor_id: "v-cedar", invoice_number: "ef-91", invoice_date: "2026-04-06", amount_cents: 800, status: "Unpaid" },
    { id: "b-c", vendor_id: "v-other", invoice_number: "EF 91", invoice_date: "2026-04-04", amount_cents: 500, status: "Unpaid" },
  ],
  vendors: [vendor, { id: "v-other", legal_name: "Other Malt" }],
  rules: {}, limitCents: 100000, today: "2026-04-06", activity: [],
});
const dupes = same.filter((row) => row.rule === "duplicate" || row.rule === "vendor_changed" || row.rule === "amount_off");
if (dupes.length !== 0) throw new Error("browser invented a server alert");

const bank = parseBank("date,description,amount\n2026-04-04,COUNTER DROP,22.40\n2026-04-04,ACH IN,61.15\n2026-04-04,CARD RETURN,-7.75\n");
const result = matchRows([], bank, 5);
if (result.deposits.length !== 2 || result.difference_cents !== -775) throw new Error("difference");
const payload = confirmedPayload(result, {}, {});
if (payload.difference_cents !== result.difference_cents) throw new Error("saved difference");
const csv = exportCsvText(payload);
if (!csv.includes("COUNTER DROP") || !csv.includes("ACH IN") || csv.includes("$75.80") || !csv.includes("'-$7.75")) throw new Error("export difference");
const memo = exportCsvText(confirmedPayload(matchRows([], [{ date: "2026-04-04", description: "+SUM(B2:B4)", amount_cents: -775 }], 5), {}, {}));
if (!memo.includes("'+SUM(B2:B4)")) throw new Error("formula guard");
if (typedReconcileWindow("46") !== 30 || windowClampNote("46") !== "The match window is 30 days. A higher number was set to 30.") throw new Error("window");
if (typedReconcileWindow("12") !== 12 || windowClampNote("12") !== "") throw new Error("window plain");

const docs = {
  bills: [
    { id: "b1", vendor_id: "v-cedar", status: "Unpaid", amount_cents: 1100, due_date: "2026-04-10", invoice_number: "CM-10" },
    { id: "b2", vendor_id: "v-cedar", status: "Unpaid", amount_cents: 2200, due_date: "2026-04-27", invoice_number: "CM-27" },
    { id: "b3", vendor_id: "v-cedar", status: "Unpaid", amount_cents: 3300, due_date: "2026-05-02", invoice_number: "CM-52" },
  ],
  vendors: [vendor],
  activity: [],
};
const due = savedRows({ type: "Bills due", range: "month" }, docs, "2026-04-04");
const invoices = due.rows.map((row) => row.invoice).sort();
if (invoices.join(",") !== "CM-10,CM-27") throw new Error("bills due " + invoices.join(","));
if (!due.columns.some((col) => col[0] === "vendor" && col[1] === "Vendor")) throw new Error("due labels");
const span = dueRange("month", "2026-04-04");
if (span.to !== "2026-04-30") throw new Error("month end");
const summary = savedRows({ type: "Summary", range: "month", columns: ["amount"] }, { bills: [], vendors: [], activity: [] }, "2026-04-04");
if (!summary.columns.some((col) => col[0] === "section") || !summary.columns.some((col) => col[0] === "name")) throw new Error("summary labels");
const aging = reportColumnPlan("Aging", ["amount"]);
if (!aging.some((col) => col[0] === "bucket" && col[1] === "Bucket")) throw new Error("aging labels");

const letter = draftLetter("dispute", { bill: { invoice_number: "CM-15", amount_cents: -2917044, due_date: "2026-04-10" }, vendor, business: { name: "Harbor Desk" } });
if (!letter.text.includes("-$29,170.44")) throw new Error("credit letter");
if (receiptModel({ model: "qwen3.6:27b" }, "live") !== "qwen3.6:27b") throw new Error("run model");
if (receiptModel({}, "live") !== "" || receiptModel({}, "mock") !== "practice") throw new Error("empty model");

const pane = frozenSheetXml('<worksheet><sheetViews><sheetView tabSelected="1"><pane ySplit="3"/></sheetView></sheetViews><sheetData/></worksheet>', 4, "0");
if (!pane.includes('ySplit="4"') || !pane.includes('tabSelected="0"') || pane.includes('ySplit="3"')) throw new Error("freeze xml");
const preface = ["Cedar Malt", "April", ""];
const bytes = await tableWorkbook([
  { name: "Bills", sheet: rowsToSheet([["vendor", "Vendor"], ["amount", "Amount"]], [{ vendor: "+SUM(B2:B4)", amount: 1200 }], preface) },
  { name: "Vendors", sheet: rowsToSheet([["name", "Name"]], [{ name: "Cedar Malt" }], preface) },
], preface.length);
writeFileSync(OUT_PATH, Buffer.from(bytes));
console.log("ok");
"""
    script = script.replace("XLSX_PATH", json.dumps(str(ROOT / "static/vendor/xlsx.full.min.js")))
    script = script.replace("OUT_PATH", json.dumps(str(out)))
    ran = subprocess.run([node, "--input-type=module", "--eval", script], cwd=folder, capture_output=True, text=True, check=False)  # noqa: S603  argument list is written here; the shell is not used
    assert ran.returncode == 0, ran.stderr + ran.stdout
    assert ran.stdout.strip() == "ok"
    with zipfile.ZipFile(out) as book:
        first = book.read("xl/worksheets/sheet1.xml").decode()
        second = book.read("xl/worksheets/sheet2.xml").decode()
        shared = book.read("xl/sharedStrings.xml").decode() if "xl/sharedStrings.xml" in book.namelist() else ""
    assert 'ySplit="4"' in first
    assert 'tabSelected="1"' in first
    assert 'tabSelected="0"' in second
    packed = first + shared
    assert "'+SUM(B2:B4)" in packed or "&apos;+SUM(B2:B4)" in packed
    assert "<f>+SUM" not in first
