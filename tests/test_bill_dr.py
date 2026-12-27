"""One bill state drives the owed total, the paid total, and the Open filter."""

import shutil
import subprocess
from pathlib import Path

from tests.buildnum import strip_build

ROOT = Path(__file__).resolve().parents[1]


def test_one_state_for_an_open_bill_and_an_unconfirmed_payment():
    node = shutil.which("node")
    assert node
    folder = Path("/tmp/ab-dr-js")  # noqa: S108  this path is the named scratch file for this check
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir()
    for path in (ROOT / "static" / "js").glob("*.js"):
        text = strip_build(path.read_text(encoding="utf-8"))
        (folder / path.name).write_text(text, encoding="utf-8")
    script = r"""
import { billFacts, owedTotal, paidTotal } from "./owed.js";
import { billRows, filterBills, totals } from "./sheet.js";
import { reportPack } from "./reports.js";

const today = "2026-12-22";
const openBill = {
  id: "b-harbor-6614",
  invoice_number: "HV-6614",
  status: "Approved, waiting for Betty",
  due_date: "2026-11-20",
  amount_cents: 6614,
  vendor_id: "v-harbor",
};
const unchecked = {
  id: "b-glass-6614",
  invoice_number: "GL-6614",
  status: "Paid",
  due_date: "2026-12-01",
  paid_date: "2026-12-15",
  amount_cents: 4480,
  vendor_id: "v-glass",
};
const settled = {
  id: "b-birch-6614",
  invoice_number: "BR-6614",
  status: "Paid",
  due_date: "2026-12-04",
  paid_date: "2026-12-08",
  amount_cents: 2200,
  vendor_id: "v-birch",
};
const vendors = [
  { id: "v-harbor", legal_name: "Harbor Glass" },
  { id: "v-glass", legal_name: "Glass Ledger" },
  { id: "v-birch", legal_name: "Birch Supply" },
];
const activity = [{ action: "bill_paid", target: settled.id }];
const bills = [openBill, unchecked, settled];
const openFacts = billFacts(openBill, today, activity);
if (openFacts.state !== "overdue" || openFacts.label !== "Approved, waiting for Betty · Overdue" || openFacts.owed !== true) process.exit(2);
const missed = billFacts(unchecked, today, activity);
if (missed.state !== "unconfirmed" || missed.owed !== true) process.exit(3);
if (billFacts(settled, today, activity).state !== "paid") process.exit(4);
const owed = owedTotal(bills, today, activity);
if (owed !== 6614 + 4480) process.exit(5);
if (paidTotal(bills, today, activity, "2026-12") !== 2200) process.exit(6);
const rows = billRows(bills, vendors, today, activity, {});
const shown = totals(rows);
if (shown.unpaid !== owed || shown.paid !== 2200) process.exit(7);
const opened = filterBills(rows, { status: "Open" }, today);
if (!opened.some((row) => row.invoice === "HV-6614")) process.exit(8);
if (!opened.some((row) => row.invoice === "GL-6614")) process.exit(9);
if (opened.some((row) => row.invoice === "BR-6614")) process.exit(10);
const month = filterBills(rows, { view: "month" }, today);
if (month.some((row) => row.invoice === "GL-6614")) process.exit(11);
if (!month.some((row) => row.invoice === "BR-6614")) process.exit(12);
const paidOnly = filterBills(rows, { status: "Paid" }, today);
if (paidOnly.some((row) => row.invoice === "GL-6614") || paidOnly.length !== 1) process.exit(13);
const pack = reportPack({ bills, vendors, activity, runs: [], today, from: "2026-12-01", to: "2026-12-31" });
if (pack.spend.total !== 2200 || pack.payables.total !== owed) process.exit(14);
console.log("ok");
"""
    ran = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        [node, "--input-type=module", "--eval", script],
        cwd=folder, capture_output=True, text=True, check=False,
    )
    assert ran.returncode == 0, ran.stderr + ran.stdout
    assert ran.stdout.strip() == "ok"
