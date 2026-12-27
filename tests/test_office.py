"""Office spreadsheets: one general read path. The sheet text is not stored."""

import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import ask
import office
from tests.aiwait import finish
from tests.buildnum import strip_build
from tests.test_api import _agree_and_pin, _fresh, _sign_in

ROOT = Path(__file__).resolve().parents[1]


def test_mask_and_checks_do_not_use_header_words():
    assert office.account_shaped("VL-884821")
    assert office.account_shaped("AC-22994821")
    assert not office.account_shaped("OAK-1042")
    assert not office.account_shaped("(217) 555-0100")
    assert not office.account_shaped("ada@example.com")
    assert not office.account_shaped("$12.00")
    assert not office.account_shaped("12")
    masked = office.mask_grid([["Oak table", "VL-884821", "(217) 555-0100"]])
    assert masked[0][1] == "****4821"
    assert "VL-884821" not in masked[0][1]
    assert masked[0][2] == "(217) 555-0100"
    prompted = office.messages("q7.xlsx", "Main", [["VL-884821", "OAK-1042"]])
    user = prompted[1]["content"]
    assert "VL-884821" not in user
    assert "****4821" in user
    assert "OAK-1042" in user
    bad_qty = office.check_mapping({
        "sheet_kind": "inventory",
        "layout": {"header_row": 1, "table_start": 2, "table_end": 4, "periods": "none"},
        "columns": [{"index": 0, "role": "item_name"}, {"index": 1, "role": "quantity_on_hand"}],
    }, [["Item", "Qty"], ["Oak", "three"], ["Pine", "many"], ["Elm", "lots"]])
    roles = {col["index"]: col["role"] for col in bad_qty["columns"]}
    assert roles[1] == "other"
    assert bad_qty["sure"] is False
    bad_total = office.check_mapping({
        "sheet_kind": "inventory",
        "layout": {"header_row": 1, "table_start": 2, "table_end": 3, "total_rows": [4], "periods": "none"},
        "columns": [{"index": 0, "role": "item_name"}, {"index": 1, "role": "quantity_on_hand"}],
    }, [["Item", "Qty"], ["Oak", "1"], ["Pine", "2"], ["Sum", "9"]])
    assert bad_total["sheet_kind"] == "other"
    assert bad_total["sure"] is False
    wide = office.check_mapping({
        "sheet_kind": "sales_summary",
        "layout": {"header_row": 1, "table_start": 2, "table_end": 4, "periods": "columns"},
        "columns": [
            {"index": 0, "role": "item_name"},
            {"index": 1, "role": "period"},
            {"index": 2, "role": "period"},
            {"index": 3, "role": "period"},
            {"index": 4, "role": "period"},
        ],
    }, [
        ["Item", "Jan", "Feb", "Mar", "Total"],
        ["Oak", "1", "2", "3", "6"],
        ["Pine", "4", "5", "6", "15"],
        ["Elm", "1", "1", "1", "3"],
    ])
    roles = {col["index"]: col["role"] for col in wide["columns"]}
    assert roles[1] == "period"
    assert roles[4] == "other"
    assert wide["sheet_kind"] == "sales_summary"
    money = office.check_mapping({
        "sheet_kind": "inventory",
        "layout": {"header_row": 1, "table_start": 2, "table_end": 3, "periods": "none"},
        "columns": [{"index": 0, "role": "item_name"}, {"index": 1, "role": "unit_price"}],
    }, [["Item", "Price"], ["Oak", "12.50"], ["Pine", "4.00"]])
    assert {col["index"]: col["role"] for col in money["columns"]}[1] == "unit_price"
    whole = office.check_mapping({
        "sheet_kind": "inventory",
        "layout": {"header_row": 1, "table_start": 2, "table_end": 3, "periods": "none"},
        "columns": [{"index": 0, "role": "item_name"}, {"index": 1, "role": "unit_price"}],
    }, [["Item", "Price"], ["Oak", "12"], ["Pine", "4"], ["Elm", "9"]])
    assert {col["index"]: col["role"] for col in whole["columns"]}[1] == "other"
    wide_price = office.check_mapping({
        "sheet_kind": "sales_detail",
        "layout": {"header_row": 1, "table_start": 2, "table_end": 2, "periods": "none"},
        "columns": [{"index": 0, "role": "item_name"}, {"index": 1, "role": "sale_amount"}],
    }, [["Item", "Amount"], ["Oak", "1299.00"], ["Pine", "72.00"], ["Elm", "60.00"]])
    assert {col["index"]: col["role"] for col in wide_price["columns"]}[1] == "sale_amount"
    assert wide_price["layout"]["table_end"] == 4
    assert office.parse_number("1299.00") == 1299
    assert office.is_money("42000.00") is True
    assert office.is_money("1299") is False
    longer = office.check_mapping({
        "sheet_kind": "sales_detail",
        "layout": {"header_row": 1, "table_start": 2, "table_end": 3, "periods": "none"},
        "columns": [{"index": 0, "role": "item_name"}, {"index": 1, "role": "quantity_sold"}],
    }, [["Item", "Qty"], ["Oak", "1"], ["Pine", "2"], ["Elm", "3"], ["Ash", "4"]])
    assert longer["layout"]["table_end"] == 5
    practice = office.practice_mapping([["Secret", "VL-884821"]])
    assert practice["sheet_kind"] == "other"
    assert practice["sure"] is False
    assert "VL-884821" not in json.dumps(practice)


def test_office_numbers_are_replaced_from_the_rows():
    data = "row s1 | file q7.xlsx | sheet Main | item Oak dining set | on_hand 3 | on_order 6 | cents 129900"
    answer, _card, _used = ask.checked({
        "answer": "We have 9 on hand.",
        "rows_used": ["s1"],
        "on_hand": 9,
    }, data)
    assert answer == "We have 3 on hand."
    plain, _card, _used = ask.checked("not json", data)
    assert plain == ""


def test_office_map_does_not_store_the_sheet(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="demo", owner="")
    owner, headers = _sign_in(client, "0x" + "44" * 32)
    _agree_and_pin(client, headers)
    wallet = owner.address.lower()
    grid = [["Item", "Account"], ["Oak table", "VL-884821"], ["MARKER-OFFICE-CELL", "1"]]
    done = finish(client, client.post("/api/office/map", headers=headers, json={
        "file": "q7.xlsx", "sheet": "Main", "grid": grid,
    }), headers)
    assert done.status_code == 200, done.text
    body = done.json()
    assert body["ok"] is True
    assert body["mapping"]["sure"] is False
    assert "grid" not in body
    blob = json.dumps(body)
    assert "VL-884821" not in blob
    assert "MARKER-OFFICE-CELL" not in blob
    empty = client.post("/api/office/map", headers=headers, json={"file": "q7.xlsx", "sheet": "Main", "grid": []})
    assert empty.status_code == 400
    day = datetime.now(ZoneInfo("America/New_York")).date().isoformat()
    db = client.app.state.box.db
    assert db._one("SELECT n FROM demo_jobs WHERE day=? AND wallet=?", (day, wallet)) is None
    assert db._one("SELECT n FROM demo_ask_runs WHERE day=? AND wallet=?", (day, wallet)) is None
    import sqlite3
    con = sqlite3.connect(tmp_path / "agentbetty.db")
    stored = " ".join(str(cell) for row in con.execute("SELECT result_json FROM ai_jobs") for cell in row)
    con.close()
    assert "VL-884821" not in stored
    assert "MARKER-OFFICE-CELL" not in stored


def test_browser_sheet_tools(tmp_path):
    node = shutil.which("node")
    assert node
    script = r"""
import { createRequire } from "module";
import {
  addXlsxRow, applyDecimalXml, applyMapping, checkMapping, editCsvGrid, fingerprintFor, headerKey,
  isMoney, maskGrid, matchSaved, officeFacts, parseCsv, parseNumber, searchRows, setXlsxCell, writeCsv,
} from "./office.js";
const require = createRequire(import.meta.url);
const xmlDom = require(XMLDOM_PATH);
globalThis.DOMParser = xmlDom.DOMParser;
globalThis.XMLSerializer = xmlDom.XMLSerializer;
globalThis.XLSX = require(XLSX_PATH);

const masked = maskGrid([["Oak", "VL-884821", "OAK-1042"]]);
if (masked[0][1] !== "****4821") process.exit(1);
if (String(masked).includes("VL-884821")) process.exit(2);
if (masked[0][2] !== "OAK-1042") process.exit(3);

const header = ["Item", "Qty Avl", "Sell $"];
const grid = [[], [], [], header, ["Oak table", "3", "12.00"]];
const key = headerKey(header);
const saved = [{
  fingerprint: key,
  sheet_kind: "inventory",
  layout: { header_row: 4, table_start: 5, table_end: 5, periods: "none", total_rows: [], subtotal_rows: [], blank_rows: [] },
  columns: [{ index: 0, role: "item_name" }, { index: 1, role: "quantity_on_hand" }, { index: 2, role: "unit_price" }],
}];
const hit = matchSaved(grid, saved);
if (!hit || hit.headerRow !== 4) process.exit(4);
if (fingerprintFor(grid, saved[0]) !== key) process.exit(5);
if (matchSaved([["Something else", "1"]], saved)) process.exit(6);

const wideGrid = [
  ["Item", "Jan", "Feb", "Mar", "Total"],
  ["Oak", "1", "2", "3", "6"],
  ["Pine", "4", "5", "6", "15"],
  ["Elm", "1", "1", "1", "3"],
];
const wide = checkMapping({
  sheet_kind: "sales_summary",
  layout: { header_row: 1, table_start: 2, table_end: 4, periods: "columns" },
  columns: [0, 1, 2, 3, 4].map((index) => ({ index, role: index === 0 ? "item_name" : "period" })),
}, wideGrid);
const wideRoles = Object.fromEntries(wide.columns.map((col) => [col.index, col.role]));
if (wideRoles[4] !== "other" || wideRoles[1] !== "period") process.exit(7);
const pivoted = applyMapping(wideGrid, wide, "w3.xlsx", "Y1");
if (!pivoted.some((row) => row.period === "Jan" && row.item_name === "Oak")) process.exit(8);
if (pivoted.some((row) => row.period === "Total")) process.exit(9);

const q = String.fromCharCode(34);
const sample = "name;qty;note\r\n" + q + "Oak; table" + q + ";3;" + q + "say " + q + q + "hi" + q + q + q + "\r\n";
const csv = parseCsv(sample);
if (csv.delim !== ";" || csv.eol !== "\r\n") process.exit(10);
const edited = editCsvGrid(csv.grid, [{ row: 2, col: 1, value: "4" }]);
const written = writeCsv(edited, csv);
if (!written.includes(";") || !written.includes("\r\n") || !written.includes(q + "Oak; table" + q)) process.exit(11);
if (!written.includes("say " + q + q + "hi" + q + q)) process.exit(12);

const ws = { "!ref": "A1:B2" };
ws["A1"] = { t: "s", v: "Item" };
ws["A2"] = { t: "n", v: 3, z: "0.00" };
ws["B2"] = { t: "n", v: 4, f: "A2+1", z: "0" };
const made = XLSX.utils.book_new();
XLSX.utils.book_append_sheet(made, ws, "Main");
const packed = XLSX.write(made, { type: "array", bookType: "xlsx", cellStyles: true });
const changed = await setXlsxCell(packed, "Main", 2, 0, "9");
const back = XLSX.read(changed, { type: "array", cellFormula: true, cellNF: true });
const main = back.Sheets.Main;
if (!main["A2"] || Number(main["A2"].v) !== 9) process.exit(13);
if (!main["B2"] || String(main["B2"].f || "") !== "A2+1") process.exit(14);
const inserted = await addXlsxRow(packed, "Main", 2, [{ col: 0, value: "New" }]);
const added = XLSX.read(inserted, { type: "array", cellFormula: true });
const sheet2 = added.Sheets.Main;
if (!sheet2["A2"] || String(sheet2["A2"].v) !== "New") process.exit(15);
if (!sheet2["A3"] || Number(sheet2["A3"].v) !== 3) process.exit(15);
if (!sheet2["B3"] || String(sheet2["B3"].f || "") !== "A3+1") process.exit(15);

const rows = [];
for (let i = 0; i < 20000; i += 1) rows.push({ item_name: `Item ${i} oak chair`, item_code: `C${i}`, notes: "plain", kind: "inventory" });
rows[15000] = { item_name: "Grey sectional sofa", item_code: "SOF-44", notes: "showroom", kind: "inventory" };
const started = performance.now();
const hits = searchRows(rows, "sectonal grey", 3);
const elapsed = performance.now() - started;
if (elapsed > 500) process.exit(16);
if (!hits.length || hits[0].item_code !== "SOF-44") process.exit(17);
const facts = officeFacts("grey sectional", rows);
if (!facts.includes("Grey sectional sofa") || !facts.includes("file ")) process.exit(18);
if (facts.includes("VL-884821")) process.exit(19);
const asked = officeFacts("do we have a grey sectional at the main store", rows);
if (!asked.includes("Grey sectional sofa")) process.exit(20);
const priced = [["Oak", "640", "1299"]];
applyDecimalXml(priced, '<c r="B1"><v>640.00</v></c><c r="C1"><v>1299.00</v></c>');
if (priced[0][1] !== "640.00" || priced[0][2] !== "1299.00") process.exit(21);
if (!isMoney("1299.00") || !isMoney("42000.00") || isMoney("1299")) process.exit(22);
if (parseNumber("1299.00") !== 1299) process.exit(23);
console.log("ok");
"""
    folder = tmp_path / "js"
    folder.mkdir()
    source = strip_build((ROOT / "static" / "js" / "office.js").read_text(encoding="utf-8"))
    (folder / "office.js").write_text(source, encoding="utf-8")
    (folder / "sheetread.js").write_text(strip_build((ROOT / "static" / "js" / "sheetread.js").read_text(encoding="utf-8")), encoding="utf-8")
    (folder / "program.js").write_text((ROOT / "static" / "js" / "program.js").read_text(encoding="utf-8"), encoding="utf-8")
    ready = script.replace("XLSX_PATH", json.dumps((ROOT / "static" / "vendor" / "xlsx.full.min.js").as_posix())).replace(
        "XMLDOM_PATH", json.dumps((ROOT / "tests" / "vendor" / "xmldom" / "lib" / "index.js").as_posix()),
    )
    ran = subprocess.run([node, "--input-type=module", "--eval", ready], cwd=folder, capture_output=True, text=True, check=False)  # noqa: S603  argument list is written here; the shell is not used
    assert ran.returncode == 0, ran.stderr + ran.stdout
