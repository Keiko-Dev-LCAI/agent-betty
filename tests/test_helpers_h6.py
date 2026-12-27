"""Stock checks reuse the spreadsheet reader and the one shortfall rule."""

from tests.bzutil import call_js, js_dir


def test_stock_look_reads_real_sheets_and_does_not_repeat_a_draft(tmp_path):
    folder = js_dir(tmp_path)
    script = r"""
import { parseWorkbook, mappingFromGrid, applyMapping } from "./office.js";
import { stockLook, stockMorning, draftPlan, knownCount } from "./stocklook.js";
import { helpersPage } from "./helperpage.js";

const now = Date.UTC(2026, 11, 25, 12, 0, 0);

async function rowsOf(name, csv) {
  const sheets = await parseWorkbook(name, new TextEncoder().encode(csv));
  const rows = [];
  for (const sheet of sheets) {
    const mapping = mappingFromGrid(sheet.grid);
    if (!mapping || mapping.sheet_kind !== "inventory") throw new Error("map " + name);
    for (const row of applyMapping(sheet.grid, mapping, name, sheet.name)) rows.push(row);
  }
  return rows;
}

function joined(look) {
  return []
    .concat(look.lines || [], look.unread || [], look.ages || [], [look.closed || ""])
    .join("\n");
}

const missing = await rowsOf("missing.csv", "item_name,reorder_point\nSalt,4\n");
const missingLook = stockLook(null, missing, { deskOpen: true, now, files: [{ path: "missing.csv", modified: now - 5 * 60000 }] });
const missingText = joined(missingLook);
if (!missingText.includes("not known")) throw new Error("missing number");
if (missingText.includes("On hand 0") || missingText.includes("on hand 0")) throw new Error("missing became zero");
if (knownCount("") !== "not known" || knownCount("lots") !== null) throw new Error("count");

const messy = await rowsOf("messy.csv", "item_name,quantity_on_hand,reorder_point\nSalt,10,2\nSoap,lots,2\nTape,4,2\n");
const messyLook = stockLook(null, messy, { deskOpen: true, now, files: [{ path: "messy.csv", modified: 0 }] });
const messyText = joined(messyLook);
if (!messyText.includes("Soap could not be read") && !messyText.includes("Soap at") ) throw new Error("text cell");
if (!messyText.includes("not a number")) throw new Error("unread");
if (messyText.includes("On hand 0")) throw new Error("text became zero");
if (!messyText.includes("age of this spreadsheet is not known")) throw new Error("age");

const decimal = await rowsOf("decimal.csv", "item_name,quantity_on_hand,reorder_point,quantity_on_order\nSalt,1.5,2,0.5\n");
const decimalText = joined(stockLook(null, decimal, { deskOpen: true, now, files: [{ path: "decimal.csv", modified: now }] }));
if (!decimalText.includes("1.5")) throw new Error("decimal");
if (!decimalText.includes("0.5")) throw new Error("decimal order");
if (!decimalText.includes("Updated just now")) throw new Error("fresh age");

const negative = await rowsOf("negative.csv", "item_name,quantity_on_hand,reorder_point\nSalt,-3,2\n");
const negativeText = joined(stockLook(null, negative, { deskOpen: true, now }));
if (!negativeText.includes("-3")) throw new Error("negative");
if (!negativeText.includes("is out")) throw new Error("negative tone");

const places = await rowsOf("places.csv", "item_name,location,quantity_on_hand,reorder_point\nSalt,Dock,1,4\nSalt,Shop,0,4\n");
const placesText = joined(stockLook(null, places, { deskOpen: true, now }));
if (!placesText.includes("Salt at Dock") || !placesText.includes("Salt at Shop")) throw new Error("two places");

const bare = await rowsOf("bare.csv", "item_name,quantity_on_hand,reorder_point,supplier\nSalt,1,4,\n");
const bareText = joined(stockLook(null, bare, { deskOpen: true, now }));
if (!bareText.includes("no supplier") || !bareText.includes("no draft was made")) throw new Error("supplier");

const firstRows = await rowsOf("stock.csv", "item_name,quantity_on_hand,reorder_point,supplier\nSalt,10,2,Northpier\n");
const first = stockLook(null, firstRows, { deskOpen: true, now, files: [{ path: "stock.csv", modified: now - 60000 }] });
const secondRows = await rowsOf("stock.csv", "item_name,quantity_on_hand,reorder_point,supplier\nSalt,1,4,Northpier\n");
const second = stockLook(first.snap, secondRows, { deskOpen: true, now, files: [{ path: "stock.csv", modified: now }] });
if (!joined(second).includes("became low")) throw new Error("changed file");
const removed = stockLook(first.snap, [], { deskOpen: true, now, removed: ["stock.csv"], files: [] });
const removedText = joined(removed);
if (!removedText.includes("stock.csv was removed")) throw new Error("removed file");
if (removedText.includes("back in stock")) throw new Error("removed is not back");

const closed = stockLook(first.snap, secondRows, { deskOpen: false, now });
const closedText = joined(closed);
if (!closedText.includes("The desk is closed. This check is not running.")) throw new Error("closed");
if (closedText.toLowerCase().includes("watching")) throw new Error("watching");
if (closed.lines.length) throw new Error("closed invented a check");

const low = secondRows;
const vendors = [{ id: "v1", legal_name: "Northpier" }];
const once = draftPlan(low, vendors, []);
if (once.make.length !== 1 || once.skip.length) throw new Error("first draft");
if (once.make[0].notes !== "Salt x 3") throw new Error("notes " + once.make[0].notes);
const again = draftPlan(low, vendors, [{
  id: "po-1", vendor_id: "v1", status: "Draft", billed_id: "",
  notes: once.make[0].notes, amount_cents: once.make[0].amountCents,
}]);
if (again.make.length || again.skip.length !== 1) throw new Error("second draft");

const covered = await rowsOf("covered.csv", "item_name,quantity_on_hand,reorder_point,quantity_on_order,supplier,unit_cost\nSalt,1,4,2,Northpier,$2.00\n");
const coveredPlan = draftPlan(covered, vendors, []);
if (!coveredPlan.make.length || coveredPlan.make[0].amountCents !== 200) throw new Error("amount " + JSON.stringify(coveredPlan));

const page = helpersPage({
  me: { role: "owner", effective_role: "owner" },
  pageId: "helper-1",
  officeSupported: false,
  config: { mode: "demo", helper_skills: [{ id: "stock_watch", name: "Stock watch" }] },
  docs: {
    profile: {},
    helpers: [{ id: "helper-1", name: "inventory", job: "Check stock and draft reorders.", skills: ["stock_watch"] }],
    connections: [],
    helperJobs: [],
  },
  stockLook: messyLook,
});
if (!page.includes("Office spreadsheets need Chrome or Edge on a computer.")) throw new Error("browser");
if (!page.includes("Upload a spreadsheet for one check")) throw new Error("upload");
if (!page.includes("A draft is not an order. Nothing goes to a supplier.")) throw new Error("not an order");
if (page.toLowerCase().includes("watching")) throw new Error("page watching");
if (page.includes("Check now")) throw new Error("check now without a folder");
const openPage = helpersPage({
  me: { role: "owner", effective_role: "owner" },
  pageId: "helper-1",
  officeSupported: true,
  config: { mode: "demo", helper_skills: [{ id: "stock_watch", name: "Stock watch" }] },
  docs: {
    profile: {},
    helpers: [{ id: "helper-1", name: "inventory", job: "Check stock and draft reorders.", skills: ["stock_watch"] }],
    connections: [],
    helperJobs: [],
  },
  stockLook: second,
});
if (!openPage.includes("Check now") || !openPage.includes("became low")) throw new Error("open page");
const morning = stockMorning(second, "helper-1");
if (!morning.length || !morning[0].title.includes("became low")) throw new Error("morning");
if (JSON.stringify(morning).includes("Alerts")) throw new Error("alerts");
process.stdout.write("ok");
"""
    done = call_js(folder, script)
    assert done.returncode == 0, done.stderr or done.stdout
    assert done.stdout == "ok"
