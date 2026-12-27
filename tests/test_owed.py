import shutil
import subprocess
from pathlib import Path

from tests.buildnum import strip_build
from tests.bzutil import vendor_for

ROOT = Path(__file__).resolve().parents[1]


def test_one_owed_total_on_every_surface():
    node = shutil.which("node")
    assert node
    folder = Path("/tmp/ab-owed-js")  # noqa: S108  this path is the named scratch file for this check
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir()
    for path in (ROOT / "static" / "js").glob("*.js"):
        text = strip_build(path.read_text(encoding="utf-8"))
        (folder / path.name).write_text(text, encoding="utf-8")
    vendor_for(folder)
    script = r"""
import { sampleCompany } from "./sample.js";
import { billFacts, owedSnapshot, owedTotal } from "./owed.js";
import { reportPack } from "./reports.js";
import { BILL_COLUMNS, billRows, exportCells, filterBills, totals } from "./sheet.js";
import { summaryBlock } from "./ask.js";
import { buildBriefing } from "./briefing.js";

const today = "2026-12-19";
const company = sampleCompany();
const bills = company.bills;
const vendors = company.vendors;
const activity = [];
const owed = owedTotal(bills, today, activity);
const snap = owedSnapshot(bills, today, activity);
if (snap.owed !== owed) process.exit(2);
const pack = reportPack({ bills, vendors, activity, runs: [], today, from: "2026-01-01", to: "2026-12-31" });
if (pack.payables.total !== owed) process.exit(3);
const rows = billRows(bills, vendors, today, activity, {});
if (totals(rows).unpaid !== owed) process.exit(4);
const late = rows.find((row) => row.invoice === "88-1102");
if (!late || late.status !== "Overdue" || late.daysLate) process.exit(5);
if (!exportCells(BILL_COLUMNS, late).includes("Overdue")) process.exit(6);
if (late.late !== 7) process.exit(7);
const reviewed = rows.find((row) => row.invoice === "SW-0912");
if (!reviewed || reviewed.late !== "" || reviewed.owed !== true || reviewed.status !== "Needs review") process.exit(8);
const block = summaryBlock({ bills, vendors, activity }, today);
function dollars(cents) {
  const abs = Math.abs(Math.trunc(Number(cents) || 0));
  const whole = String(Math.trunc(abs / 100)).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `$${whole}.${String(abs % 100).padStart(2, "0")}`;
}
if (!block.startsWith("Open total: " + dollars(owed))) process.exit(9);
if (!block.includes("Dec 19-26")) process.exit(10);
const brief = buildBriefing({ role: "owner", today, bills, vendors, activity, dueDays: 7 });
if (brief.owed_cents !== owed) process.exit(11);
const due = brief.sections.find((section) => section.id === "due");
if (!due.items.some((row) => row.href === "#/bill/b-nd5")) process.exit(12);
if (snap.week.phrase !== "Dec 14-20") process.exit(13);
if (!snap.week.bills.some((bill) => bill.invoice_number === "ND-1042")) process.exit(14);
const target = bills.find((bill) => bill.invoice_number === "ND-1004");
const approved = bills.map((bill) => bill.id === target.id ? { ...bill, status: "Approved, waiting for Betty" } : bill);
if (owedTotal(approved, today, activity) !== owed) process.exit(15);
const paid = approved.map((bill) => bill.id === target.id ? { ...bill, status: "Paid", paid_date: today } : bill);
const paidActivity = activity.concat([{ action: "bill_mark_hand", target: target.id }]);
if (owedTotal(paid, today, paidActivity) !== owed - target.amount_cents) process.exit(16);
if (owedTotal(paid, today, activity) !== owed) process.exit(18);
const facts = billFacts(reviewed && bills.find((bill) => bill.invoice_number === "SW-0912"), today, activity);
if (facts.daysLate !== null || facts.owed !== true) process.exit(17);
const kiln = {
  id: "b-loom-7731",
  invoice_number: "HL-7731",
  status: "Waiting approval",
  due_date: "2026-12-02",
  amount_cents: 1840,
  vendor_id: "v-loom",
};
const kilnFacts = billFacts(kiln, today, activity);
if (kilnFacts.label !== "Waiting approval · Overdue" || kilnFacts.owed !== true || kilnFacts.daysLate !== 17) process.exit(19);
const reed = {
  id: "b-reed-2204",
  invoice_number: "RD-2204",
  status: "Paid",
  due_date: "2026-12-11",
  paid_date: "2026-12-18",
  amount_cents: 900,
  vendor_id: "v-reed",
};
if (billFacts(reed, today, []).label !== "Needs review" || billFacts(reed, today, []).owed !== true) process.exit(20);
if (billFacts(reed, today, []).daysLate !== 7) process.exit(21);
const proved = [{ action: "bill_paid", target: reed.id }];
if (billFacts(reed, today, proved).owed !== false || billFacts(reed, today, proved).label !== "Paid") process.exit(22);
const lateUnpaid = {
  id: "b-kiln-4418",
  invoice_number: "KU-4418",
  status: "Unpaid",
  due_date: "2026-12-01",
  amount_cents: 500,
  vendor_id: "v-loom",
};
const sheet = billRows([...bills, kiln, lateUnpaid, reed], vendors, today, activity, {});
const unpaid = filterBills(sheet, { status: "Unpaid" }, today);
if (!unpaid.some((row) => row.invoice === "KU-4418") || !unpaid.some((row) => row.invoice === "88-1102")) process.exit(23);
const overdueOnly = filterBills(sheet, { status: "Overdue" }, today);
if (!overdueOnly.some((row) => row.invoice === "KU-4418") || !overdueOnly.some((row) => row.invoice === "HL-7731")) process.exit(24);
const waiting = filterBills(sheet, { status: "Waiting approval" }, today);
if (!waiting.some((row) => row.invoice === "HL-7731")) process.exit(25);
if (unpaid.some((row) => row.invoice === "RD-2204")) process.exit(26);
console.log("ok");
"""
    ran = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        [node, "--input-type=module", "--eval", script],
        cwd=folder, capture_output=True, text=True, check=False,
    )
    assert ran.returncode == 0, ran.stderr + ran.stdout
    assert ran.stdout.strip() == "ok"
    view = (ROOT / "static" / "js" / "view.js").read_text(encoding="utf-8")
    assert view.count("owedSnapshot(") >= 2
    assert "Due this week (" in view
    assert "Owed ${esc(formatCents(data.owed_cents))}" in view
