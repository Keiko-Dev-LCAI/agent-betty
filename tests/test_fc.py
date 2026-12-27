"""Office write-back changes one cell and leaves the rest of the file."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
OFFICE = ROOT / "static" / "js" / "office.js"
APP = ROOT / "static" / "js" / "app.js"
VIEW = ROOT / "static" / "js" / "view.js"
XMLDOM = ROOT / "tests" / "vendor" / "xmldom" / "lib" / "index.js"
FORMULA = "This cell is a formula, Betty did not change it."


def test_one_cell_edit_keeps_the_rest_of_the_workbook(tmp_path):
    node = shutil.which("node")
    assert node
    chart = tmp_path / "chart.xlsx"
    script = r"""
import { createRequire } from "module";
import { readFileSync, writeFileSync } from "fs";
const require = createRequire(import.meta.url);
const xmlDom = require(XMLDOM_PATH);
globalThis.DOMParser = xmlDom.DOMParser;
globalThis.XMLSerializer = xmlDom.XMLSerializer;
const {
  FORMULA_CELL_TEXT, keptBackups, readBackupCell, restoreXlsxCells, setXlsxCell, unzip, zipEntryBytes, zipStore,
} = await import(OFFICE_PATH);

const enc = (text) => new TextEncoder().encode(text);
function same(a, b) {
  if (!a || !b || a.length !== b.length) return false;
  for (let i = 0; i < a.length; i += 1) if (a[i] !== b[i]) return false;
  return true;
}
function attr(value) {
  return String(value).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/'/g, "&apos;").replace(/"/g, "&quot;");
}
function pack(parts) {
  const files = new Map();
  for (const [name, text] of Object.entries(parts)) files.set(name, enc(text));
  return zipStore(files);
}
const styles = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><numFmts count="1"><numFmt numFmtId="164" formatCode="0%"/></numFmts><fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts><fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FFD6E2F0"/></patternFill></fill></fills><borders count="1"><border/></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="4"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="0" fillId="1" borderId="0" xfId="0"/></cellXfs></styleSheet>`;
function book(sheets, extras) {
  const more = extras || {};
  const sheetOverrides = sheets.map((_, i) => `<Override PartName="/xl/worksheets/sheet${i + 1}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>`).join("");
  const parts = {};
  parts["[Content_Types].xml"] = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>${sheetOverrides}<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>${more.overrides || ""}</Types>`;
  parts["_rels/.rels"] = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>`;
  const tags = sheets.map((sheet, i) => `<sheet name="${attr(sheet.name)}" sheetId="${i + 1}" r:id="rId${i + 1}"/>`).join("");
  parts["xl/workbook.xml"] = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>${tags}</sheets></workbook>`;
  const rels = sheets.map((_, i) => `<Relationship Id="rId${i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet${i + 1}.xml"/>`).join("");
  parts["xl/_rels/workbook.xml.rels"] = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">${rels}<Relationship Id="rId${sheets.length + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>${more.rels || ""}</Relationships>`;
  parts["xl/styles.xml"] = styles;
  sheets.forEach((sheet, i) => { parts[`xl/worksheets/sheet${i + 1}.xml`] = sheet.xml; });
  Object.assign(parts, more.files || {});
  return pack(parts);
}
function worksheet(inner, tail) {
  return `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><dimension ref="A1:E7"/><sheetData>${inner}</sheetData>${tail || ""}</worksheet>`;
}
async function xmlOf(buf, name) {
  const files = await unzip(buf);
  return new TextDecoder().decode(files.get(name) || new Uint8Array());
}

const stock = book([{
  name: "Stock",
  xml: worksheet('<row r="7"><c r="B7" s="3"/><c r="C7"><v>63.10</v></c></row>'),
}]);
const edited = await setXlsxCell(stock, "Stock", 7, 1, 4);
const stockXml = await xmlOf(edited, "xl/worksheets/sheet1.xml");
if (!stockXml.includes('<c r="C7"><v>63.10</v></c>')) process.exit(1);
if (!stockXml.includes('r="B7"') || !stockXml.includes('s="3"') || !stockXml.includes("<v>4</v>")) process.exit(2);
if (stockXml.split("63.10").length !== 2) process.exit(3);
if (!same(zipEntryBytes(stock, "xl/styles.xml"), zipEntryBytes(edited, "xl/styles.xml"))) process.exit(4);

const named = book([
  { name: "Pièces & Outils", xml: worksheet('<row r="1"><c r="A1"><v>11</v></c></row>') },
  { name: "Mom's Café <2>", xml: worksheet('<row r="1"><c r="A1"><v>22</v></c></row>') },
]);
const cafe = await setXlsxCell(named, "Mom's Café <2>", 1, 0, 9);
if (!same(zipEntryBytes(named, "xl/worksheets/sheet1.xml"), zipEntryBytes(cafe, "xl/worksheets/sheet1.xml"))) process.exit(5);
const cafeXml = await xmlOf(cafe, "xl/worksheets/sheet2.xml");
if (!cafeXml.includes("<v>9</v>") || cafeXml.includes("<v>22</v>")) process.exit(6);
const pieces = await setXlsxCell(named, "Pièces & Outils", 1, 0, 8);
if (!same(zipEntryBytes(named, "xl/worksheets/sheet2.xml"), zipEntryBytes(pieces, "xl/worksheets/sheet2.xml"))) process.exit(7);
let missing = "";
try { await setXlsxCell(named, "No such sheet", 1, 0, 1); } catch (error) { missing = error.message; }
if (missing !== "That sheet is missing.") process.exit(8);

const formulaBook = book([{
  name: "Stock",
  xml: worksheet('<row r="4"><c r="E4"><f>E4-F4</f><v>1</v></c></row>'),
}]);
let refused = "";
try { await setXlsxCell(formulaBook, "Stock", 4, 4, 3); } catch (error) { refused = error.message; }
if (refused !== FORMULA_CELL_TEXT) process.exit(9);
const formulaXml = await xmlOf(formulaBook, "xl/worksheets/sheet1.xml");
if (!formulaXml.includes("<f>E4-F4</f>")) process.exit(10);

const shared = book([{
  name: "Stock",
  xml: worksheet('<row r="3"><c r="B3" t="s" s="2"><v>0</v></c></row>'),
}], {
  files: {
    "xl/sharedStrings.xml": `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" count="1" uniqueCount="1"><si><t>see shelf B</t></si></sst>`,
  },
});
const saved = await setXlsxCell(shared, "Stock", 3, 1, 9);
const savedXml = await xmlOf(saved, "xl/worksheets/sheet1.xml");
if (!savedXml.includes("<v>9</v>") || savedXml.includes('t="s"')) process.exit(11);
const undone = await restoreXlsxCells(saved, shared, "Stock", [{ row: 3, col: 1 }]);
if (await readBackupCell(undone, "Stock", 3, 1) !== "see shelf B") process.exit(12);
const undoneXml = await xmlOf(undone, "xl/worksheets/sheet1.xml");
if (!undoneXml.includes('t="s"') || !undoneXml.includes('s="2"') || !undoneXml.includes("<v>0</v>")) process.exit(13);
if (!same(zipEntryBytes(shared, "xl/sharedStrings.xml"), zipEntryBytes(undone, "xl/sharedStrings.xml"))) process.exit(14);

const chartXml = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<c:chartSpace xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><c:chart><c:title><c:tx><c:rich><a:p><a:r><a:t>chart-kiln-63</a:t></a:r></a:p></c:rich></c:tx></c:title></c:chart></c:chartSpace>`;
const drawingXml = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<xdr:wsDr xmlns:xdr="http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><xdr:twoCellAnchor><xdr:from><xdr:col>0</xdr:col><xdr:colOff>0</xdr:colOff><xdr:row>0</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:from><xdr:to><xdr:col>4</xdr:col><xdr:colOff>0</xdr:colOff><xdr:row>8</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:to><xdr:graphicFrame><xdr:nvGraphicFramePr><xdr:cNvPr id="2" name="Chart 1"/><xdr:cNvGraphicFramePr/></xdr:nvGraphicFramePr><xdr:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/></xdr:xfrm><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/chart"><c:chart r:id="rId1"/></a:graphicData></a:graphic></xdr:graphicFrame><xdr:clientData/></xdr:twoCellAnchor></xdr:wsDr>`;
const chartBook = book([{
  name: "Stock",
  xml: worksheet(
    '<row r="1"><c r="A1"><v>1</v></c><c r="C1" s="1"><v>0.25</v></c></row>',
    '<dataValidations count="1"><dataValidation type="list" sqref="D4"><formula1>"Red,Blue"</formula1></dataValidation></dataValidations><drawing r:id="rId1"/>',
  ),
}], {
  overrides: '<Override PartName="/xl/charts/chart1.xml" ContentType="application/vnd.openxmlformats-officedocument.drawingml.chart+xml"/><Override PartName="/xl/drawings/drawing1.xml" ContentType="application/vnd.openxmlformats-officedocument.drawing+xml"/>',
  files: {
    "xl/charts/chart1.xml": chartXml,
    "xl/drawings/drawing1.xml": drawingXml,
    "xl/worksheets/_rels/sheet1.xml.rels": `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/drawing" Target="../drawings/drawing1.xml"/></Relationships>`,
    "xl/drawings/_rels/drawing1.xml.rels": `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/chart" Target="../charts/chart1.xml"/></Relationships>`,
  },
});
const chartEdited = await setXlsxCell(chartBook, "Stock", 1, 0, 4);
if (!same(zipEntryBytes(chartBook, "xl/charts/chart1.xml"), zipEntryBytes(chartEdited, "xl/charts/chart1.xml"))) process.exit(15);
if (!same(zipEntryBytes(chartBook, "xl/styles.xml"), zipEntryBytes(chartEdited, "xl/styles.xml"))) process.exit(16);
if (!same(zipEntryBytes(chartBook, "xl/drawings/drawing1.xml"), zipEntryBytes(chartEdited, "xl/drawings/drawing1.xml"))) process.exit(17);
const chartSheet = await xmlOf(chartEdited, "xl/worksheets/sheet1.xml");
if (!chartSheet.includes('sqref="D4"') || !chartSheet.includes("<v>0.25</v>") || !chartSheet.includes("<v>4</v>")) process.exit(18);
if (!(await xmlOf(chartEdited, "xl/styles.xml")).includes('formatCode="0%"')) process.exit(19);
writeFileSync(CHART_PATH, Buffer.from(chartEdited));

const now = Date.UTC(2026, 11, 24, 12, 0, 0);
const copies = [];
for (let i = 0; i < 25; i += 1) copies.push({ name: `copy-${String(i).padStart(2, "0")}-shelf.xlsx`, modified: now - i * 1000 });
const ring = keptBackups(copies, now);
if (ring.keep.length !== 20 || ring.drop.length !== 5) process.exit(20);
const aged = keptBackups([
  { name: "recent-shelf.xlsx", modified: now },
  { name: "old-shelf.xlsx", modified: now - (31 * 24 * 60 * 60 * 1000) },
], now);
if (aged.keep.length !== 1 || aged.drop.length !== 1 || aged.drop[0] !== "old-shelf.xlsx") process.exit(21);

const app = readFileSync(APP_PATH, "utf8");
const view = readFileSync(VIEW_PATH, "utf8");
if (!app.includes("FORMULA_CELL_TEXT") || !app.includes("pruneOfficeBackups") || !app.includes("restoreXlsxCells")) process.exit(22);
if (!view.includes("Betty backups folder") || !view.includes("last 20 copies from the past 30 days")) process.exit(23);
console.log("ok");
"""
    ready = (
        script.replace("XMLDOM_PATH", json.dumps(XMLDOM.as_posix()))
        .replace("OFFICE_PATH", json.dumps(OFFICE.as_posix()))
        .replace("APP_PATH", json.dumps(APP.as_posix()))
        .replace("VIEW_PATH", json.dumps(VIEW.as_posix()))
        .replace("CHART_PATH", json.dumps(chart.as_posix()))
    )
    ran = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        [node, "--input-type=module", "--eval", ready],
        capture_output=True, text=True, check=False,
    )
    assert ran.returncode == 0, ran.stderr + ran.stdout
    assert chart.is_file()

    lo = shutil.which("soffice") or shutil.which("loffice")
    if not lo:
        return
    profile = tmp_path / "profile"
    out = tmp_path / "lo"
    profile.mkdir()
    out.mkdir()
    env = {key: value for key, value in __import__("os").environ.items() if key not in {"DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY"}}
    env["SAL_USE_VCLPLUGIN"] = "svp"
    opened = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        [
            lo, "--headless", "--norestore", "--nolockcheck",
            f"-env:UserInstallation=file://{profile}",
            "--convert-to", "csv", "--outdir", str(out), str(chart),
        ],
        capture_output=True, text=True, check=False, timeout=120, env=env,
    )
    text = opened.stdout + opened.stderr
    if opened.returncode != 0 and "source file could not be loaded" in text:
        return
    assert opened.returncode == 0, text
    assert "repair" not in text.lower()
    assert "corrupt" not in text.lower()
