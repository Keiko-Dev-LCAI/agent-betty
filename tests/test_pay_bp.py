"""Spreadsheet writes use the sheet origin, and a reorder is not a bill."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.buildnum import strip_build
from tests.test_api import _agree_and_pin, _fresh, _sign_in

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "static" / "vendor" / "xlsx.full.min.js"
SENTENCE = "Enter the real invoice before this can be approved or paid."


def test_origin_formats_sale_undo_and_reorder_draft(tmp_path):
    node = shutil.which("node")
    assert node
    folder = tmp_path / "js"
    folder.mkdir()
    for name in ("office.js", "sheetread.js", "alerts.js", "format.js", "program.js"):
        source = (ROOT / "static" / "js" / name).read_text(encoding="utf-8")
        (folder / name).write_text(strip_build(source), encoding="utf-8")
    script = r"""
import { createRequire } from "module";
import { writeFileSync } from "fs";
import {
  addXlsxRow, applyDecimalXml, billFromDraft, deleteXlsxRow, draftRefusal, fileFingerprint,
  gridAddress, isPlainFormat, parseWorkbook, reorderRecord, setXlsxCell, shiftFormula, styleFormats,
} from "./office.js";
import { computeBillAlerts } from "./alerts.js";

const require = createRequire(import.meta.url);
const xmlDom = require(XMLDOM_PATH);
globalThis.DOMParser = xmlDom.DOMParser;
globalThis.XMLSerializer = xmlDom.XMLSerializer;
const XLSX = require(XLSX_PATH);
globalThis.XLSX = XLSX;

const styles = `<styleSheet><numFmts count="2"><numFmt numFmtId="164" formatCode="$#,##0.00"/><numFmt numFmtId="165" formatCode="m/d/yyyy h:mm"/></numFmts><cellXfs count="5"><xf numFmtId="0"/><xf numFmtId="2"/><xf numFmtId="164"/><xf numFmtId="9"/><xf numFmtId="165"/></cellXfs></styleSheet>`;
const formats = styleFormats(styles);
if (!isPlainFormat(formats[1]) || isPlainFormat(formats[2]) || isPlainFormat(formats[3]) || isPlainFormat(formats[4])) process.exit(1);
const grid = Array.from({ length: 8 }, () => ["", "", "", "", ""]);
grid[1] = ["Kelp soap", "$23.10", "formatted-plain", "18%", "3/2/2026 12:00"];
grid[6] = ["sentinel", "sentinel", "sentinel", "sentinel", "sentinel"];
const xml = [
  '<c r="D7"><v>Kelp soap</v></c>',
  '<c r="E7" s="2"><v>23.1</v></c>',
  '<c r="F7" s="1"><v>8.40</v></c>',
  '<c r="G7" s="3"><v>0.18</v></c>',
  '<c r="H7" s="4"><v>46084.5</v></c>',
].join("");
applyDecimalXml(grid, `<sheetData>${xml}</sheetData>`, { origin: { r: 5, c: 3 }, formats });
if (grid[1][1] !== "$23.10" || grid[1][2] !== "8.40" || grid[1][3] !== "18%" || grid[1][4] !== "3/2/2026 12:00") process.exit(2);
if (grid[6].some((cell) => cell !== "sentinel")) process.exit(3);
const addr = gridAddress(4, 2, { r: 3, c: 3 });
if (addr.r !== 6 || addr.c !== 5) process.exit(4);
if (shiftFormula("SUM(C3:C4)", 5, 1) !== "SUM(C3:C4)") process.exit(5);
if (shiftFormula("SUM(C3:C5)", 4, 1) !== "SUM(C3:C6)") process.exit(6);

const stock = {};
stock["D4"] = { t: "s", v: "Cedar stock" };
stock["D6"] = { t: "s", v: "Item" };
stock["E6"] = { t: "s", v: "Price" };
stock["F6"] = { t: "s", v: "On hand" };
stock["D7"] = { t: "s", v: "Kelp soap" };
stock["E7"] = { t: "n", v: 23.1, z: "$#,##0.00" };
stock["F7"] = { t: "n", v: 4, z: "0" };
stock["!merges"] = [{ s: { r: 3, c: 3 }, e: { r: 3, c: 5 } }];
stock["!ref"] = "D4:F8";
const book = XLSX.utils.book_new();
XLSX.utils.book_append_sheet(book, stock, "Stock");
const packed = XLSX.write(book, { type: "array", bookType: "xlsx", cellStyles: true });
const edited = await setXlsxCell(packed, "Stock", 4, 2, "6");
const back = XLSX.read(edited, { type: "array", cellNF: true, cellStyles: true });
const ws = back.Sheets.Stock;
if (!ws["F7"] || Number(ws["F7"].v) !== 6) process.exit(7);
if (ws["A4"] || ws["C4"] || ws["A7"]) process.exit(8);
const parsed = await parseWorkbook("stock.xlsx", edited);
const data = parsed[0].grid[3] || [];
if (String(data[2]) !== "6") process.exit(9);
const price = String(data[1]);
if (!price.includes("$") || price === "23.1") process.exit(10);
if (!parsed[0].origin || parsed[0].origin.r !== 3 || parsed[0].origin.c !== 3) process.exit(11);

const sale = {};
sale["A1"] = { t: "s", v: "Week board" };
sale["A2"] = { t: "s", v: "Item" };
sale["B2"] = { t: "s", v: "Qty" };
sale["C2"] = { t: "s", v: "Amount" };
sale["A3"] = { t: "s", v: "Kelp soap" };
sale["B3"] = { t: "n", v: 2, z: "0" };
sale["C3"] = { t: "n", v: 8.4, z: "$#,##0.00" };
sale["A4"] = { t: "s", v: "Moss tin" };
sale["B4"] = { t: "n", v: 5, z: "0" };
sale["C4"] = { t: "n", v: 23.1, z: "$#,##0.00" };
sale["A5"] = { t: "s", v: "Total" };
sale["C5"] = { t: "n", v: 31.5, f: "SUM(C3:C4)", z: "$#,##0.00" };
sale["!merges"] = [{ s: { r: 0, c: 0 }, e: { r: 0, c: 2 } }];
sale["!ref"] = "A1:C5";
const saleBook = XLSX.utils.book_new();
XLSX.utils.book_append_sheet(saleBook, sale, "Sales");
if (!saleBook.Workbook) saleBook.Workbook = {};
saleBook.Workbook.Names = [{ Name: "SaleTotal", Ref: "Sales!$C$3:$C$4" }];
const salePacked = XLSX.write(saleBook, { type: "array", bookType: "xlsx", cellStyles: true });
const added = await addXlsxRow(salePacked, "Sales", 5, [{ col: 0, value: "Linen wrap" }, { col: 1, value: "1" }, { col: 2, value: "8.40" }]);
const addedBook = XLSX.read(added, { type: "array", cellFormula: true });
const addedSheet = addedBook.Sheets.Sales;
if (!addedSheet["A5"] || String(addedSheet["A5"].v) !== "Linen wrap") process.exit(12);
if (!addedSheet["A6"] || String(addedSheet["A6"].v) !== "Total") process.exit(13);
if (!addedSheet["C6"] || String(addedSheet["C6"].f || "") !== "SUM(C3:C4)") process.exit(14);
const merge = (addedSheet["!merges"] || [])[0];
if (!merge || merge.s.r !== 0 || merge.e.r !== 0 || merge.e.c !== 2) process.exit(15);
const removed = await deleteXlsxRow(added, "Sales", 5);
const removedBook = XLSX.read(removed, { type: "array", cellFormula: true });
const removedSheet = removedBook.Sheets.Sales;
if (removedSheet["A5"] && String(removedSheet["A5"].v) === "Linen wrap") process.exit(16);
if (!removedSheet["A5"] || String(removedSheet["A5"].v) !== "Total") process.exit(17);
if (!removedSheet["C5"] || String(removedSheet["C5"].f || "") !== "SUM(C3:C4)") process.exit(18);
if (String(removedSheet["A6"] && removedSheet["A6"].v || "") === "Total") process.exit(19);
const before = await fileFingerprint(added);
const after = await fileFingerprint(removed);
if (!before || before === after) process.exit(20);
writeFileSync("/tmp/ab-bp-sale.xlsx", Buffer.from(added));
writeFileSync("/tmp/ab-bp-undone.xlsx", Buffer.from(removed));

const draft = reorderRecord({ vendorId: "v-northpier", amountCents: 1840, notes: "Kelp soap x 3", lines: ["Kelp soap x 3"] });
if (draft.kind !== "po_draft" || draft.status === "Unpaid" || draft.due_date || draft.invoice_number) process.exit(21);
if (draftRefusal(draft) !== "Enter the real invoice before this can be approved or paid.") process.exit(22);
const blank = billFromDraft(draft, "   ");
if (blank.record || blank.error !== draftRefusal(draft)) process.exit(23);
const billed = billFromDraft(draft, "NP-4419");
if (!billed.record || billed.record.invoice_number !== "NP-4419" || billed.record.status !== "Unpaid" || billed.record.due_date) process.exit(24);
const alerts = computeBillAlerts({
  bills: [
    draft,
    { id: "b-real", vendor_id: "v-northpier", status: "Unpaid", due_date: "2026-12-20", amount_cents: 500, invoice_number: "NP-100", invoice_date: "2026-12-01" },
  ],
  vendors: [{ id: "v-northpier", legal_name: "Northpier Dairy" }],
  rules: {},
  limitCents: 500000,
  today: "2026-12-20",
  activity: [],
});
const due = alerts.filter((row) => row.rule === "due_soon" || row.rule === "overdue");
if (due.some((row) => (row.bill_ids || []).includes(draft.id))) process.exit(25);
if (!due.some((row) => (row.bill_ids || []).includes("b-real"))) process.exit(26);
console.log("ok");
"""
    ready = script.replace("XLSX_PATH", json.dumps(VENDOR.as_posix())).replace(
        "XMLDOM_PATH", json.dumps((ROOT / "tests" / "vendor" / "xmldom" / "lib" / "index.js").as_posix()),
    )
    ran = subprocess.run([node, "--input-type=module", "--eval", ready], cwd=folder, capture_output=True, text=True, check=False)  # noqa: S603  argument list is written here; the shell is not used
    assert ran.returncode == 0, ran.stderr + ran.stdout


def test_libreoffice_opens_the_written_sheets():
    lo = shutil.which("soffice") or shutil.which("loffice")
    if not lo:
        pytest.skip("spreadsheet app not run")
    probe = Path("/tmp/ab-bp-plain.csv")  # noqa: S108  this path is the named scratch file for this check
    probe.write_text("Item,Amount\nKelp,8.40\n", encoding="utf-8")
    profile = Path("/tmp/ab-bp-profile-probe")  # noqa: S108  this path is the named scratch file for this check
    if profile.exists():
        shutil.rmtree(profile)
    profile.mkdir()
    out = Path("/tmp/ab-bp-lo")  # noqa: S108  this path is the named scratch file for this check
    if out.exists():
        shutil.rmtree(out)
    out.mkdir()
    probe_run = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        [
            lo, "--headless", "--norestore", "--nolockcheck",
            f"-env:UserInstallation=file://{profile}",
            "--convert-to", "xlsx", "--outdir", str(out), str(probe),
        ],
        capture_output=True, text=True, check=False, timeout=120,
    )
    if probe_run.returncode != 0:
        pytest.skip("spreadsheet app not run")
    for name in ("ab-bp-sale.xlsx", "ab-bp-undone.xlsx"):
        ran = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
            [
                lo, "--headless", "--norestore", "--nolockcheck",
                f"-env:UserInstallation=file://{profile}",
                "--convert-to", "csv", "--outdir", str(out), f"/tmp/{name}",  # noqa: S108  this path is the named scratch file for this check
            ],
            capture_output=True, text=True, check=False, timeout=120,
        )
        assert ran.returncode == 0, ran.stderr + ran.stdout


def test_purchase_order_draft_is_refused_by_approve_and_pay(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    made = client.post("/api/records", headers=headers, json={
        "kind": "po_draft",
        "id": "po-kelp-soap",
        "iv": "iviviviviviviviv",
        "ciphertext": "Y2lwaGVydGV4dA==",
    })
    assert made.status_code == 200, made.text
    listed = client.get("/api/records", headers=headers)
    assert listed.status_code == 200, listed.text
    rows = [row for row in listed.json()["records"] if row["id"] == "po-kelp-soap"]
    assert [row["kind"] for row in rows] == ["po_draft"]
    acted = client.post("/api/bills/po-kelp-soap/act", headers=headers, json={
        "action": "approve", "base_rev": made.json()["rev"],
    })
    assert acted.status_code == 400, acted.text
    assert SENTENCE in acted.text
    auto = client.post("/api/bills/po-kelp-soap/auto", headers=headers, json={})
    assert auto.status_code == 400, auto.text
    assert SENTENCE in auto.text
    started = client.post("/api/runs", headers=headers, json={"bill_id": "po-kelp-soap"})
    assert started.status_code == 400, started.text
    assert SENTENCE in started.text
