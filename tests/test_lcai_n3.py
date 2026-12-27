import shutil
import subprocess
from pathlib import Path

from tests.buildnum import strip_build
from tests.bzutil import vendor_for

ROOT = Path(__file__).resolve().parents[1]


def test_an_lcai_bill_stays_out_of_every_dollar_total():
    node = shutil.which("node")
    assert node
    folder = Path("/tmp/ab-lcai-n3-js")  # noqa: S108  this path is the named scratch file for this check
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir()
    for path in (ROOT / "static" / "js").glob("*.js"):
        text = strip_build(path.read_text(encoding="utf-8"))
        (folder / path.name).write_text(text, encoding="utf-8")
    vendor_for(folder)
    script = r"""
import { billMoney } from "./format.js";
import { owedSnapshot, owedTotal } from "./owed.js";
import { reportPack, savedRows } from "./reports.js";
import { billRows, totals } from "./sheet.js";
import { dataExcerpts, summaryBlock } from "./ask.js";
import { buildBriefing } from "./briefing.js";
import { computeBillAlerts, payBlockError } from "./alerts.js";
import { matchRows, unpaidFitNotes } from "./reconcile-match.js";
import { bettyLine } from "./messages.js";
import { draftLetter } from "./letters.js";
import { policyMatches } from "./policies.js";
import { watcherAlerts } from "./watchers.js";

const today = "2026-12-20";
const vendors = [
  { id: "v-quill", legal_name: "Quill Harbor Mill" },
  { id: "v-coin", legal_name: "Northpier Dairy Co-op" },
];
const dollar = {
  id: "b-quill-8801", invoice_number: "QUILL-8801", vendor_id: "v-quill", vendor_name: "Quill Harbor Mill",
  kind: "site", status: "Unpaid", amount_cents: 6420, due_date: today, invoice_date: "2026-12-01",
};
const coin = {
  id: "ag-coin-8801", invoice_number: "COIN-8801", vendor_id: "v-coin", vendor_name: "Northpier Dairy Co-op",
  kind: "lcai", lcai: "0.01", status: "Unpaid", amount_cents: 1, due_date: today, invoice_date: "2026-12-01",
};
const paidDollar = {
  ...dollar, id: "b-quill-8802", invoice_number: "QUILL-8802", status: "Paid", paid_date: "2026-12-11", amount_cents: 6420,
};
const paidCoin = {
  ...coin, id: "ag-coin-8802", invoice_number: "COIN-8802", status: "Paid", paid_date: "2026-12-11", amount_cents: 1,
};
const bills = [dollar, coin, paidDollar, paidCoin];
const activity = [{ action: "bill_paid", target: "b-quill-8802" }];

function fail(code, detail) {
  console.error(code, detail);
  process.exit(code);
}

if (billMoney(coin) !== "0.01 LCAI") fail(2, billMoney(coin));
if (billMoney(dollar) !== "$64.20") fail(3, billMoney(dollar));
if (owedTotal(bills, today, activity) !== 6420) fail(4, owedTotal(bills, today, activity));
const snap = owedSnapshot(bills, today, activity);
if (snap.owed !== 6420 || snap.overdue !== 0) fail(5, JSON.stringify(snap));
const pack = reportPack({ bills, vendors, activity, runs: [], today, from: "2026-12-01", to: "2026-12-31" });
if (pack.payables.total !== 6420) fail(6, pack.payables.total);
if (pack.spend.total !== 6420) fail(7, pack.spend.total);
const upcomingCoin = (pack.payables.upcoming || []).find((row) => row.invoice === "COIN-8801");
if (!upcomingCoin || upcomingCoin.cents !== 0 || upcomingCoin.money !== "0.01 LCAI") fail(8, JSON.stringify(upcomingCoin));
const due = savedRows({ type: "Bills due", range: "month" }, { bills, vendors, activity }, today);
const dueCoin = due.rows.find((row) => row.invoice === "COIN-8801");
if (!dueCoin || dueCoin.amount !== 0 || !String(dueCoin.status).includes("0.01 LCAI")) fail(9, JSON.stringify(dueCoin));
const dueDollar = due.rows.find((row) => row.invoice === "QUILL-8801");
if (!dueDollar || dueDollar.amount !== 6420) fail(10, JSON.stringify(dueDollar));
const rows = billRows(bills, vendors, today, activity, {});
const sheetCoin = rows.find((row) => row.invoice === "COIN-8801");
if (!sheetCoin || sheetCoin.amount !== 0 || !String(sheetCoin.notes).includes("0.01 LCAI")) fail(11, JSON.stringify(sheetCoin));
if (totals(rows).unpaid !== 6420) fail(12, totals(rows));
const block = summaryBlock({ bills, vendors }, today);
if (!block.includes("Open total: $64.20")) fail(13, block);
if (block.includes("$0.01")) fail(14, block);
const excerpt = dataExcerpts("What is COIN-8801?", { bills, vendors });
if (!excerpt.includes("0.01 LCAI") || excerpt.includes("$0.01")) fail(15, excerpt);
const brief = buildBriefing({ role: "owner", today, bills, vendors, activity, dueDays: 7 });
if (brief.owed_cents !== 6420) fail(16, brief.owed_cents);
const briefText = brief.sections.map((section) => section.items.map((row) => row.label).join("\n")).join("\n");
if (!briefText.includes("0.01 LCAI") || briefText.includes("$0.01")) fail(17, briefText);
const bank = matchRows([paidDollar, paidCoin], [
  { date: "2026-12-11", description: "NORTHPIER DAIRY COIN-8802", amount_cents: -1 },
  { date: "2026-12-11", description: "QUILL HARBOR QUILL-8802", amount_cents: -6420 },
]);
const matched = (bank.matches || []).map((row) => row.invoice);
if (matched.includes("COIN-8802") || !matched.includes("QUILL-8802")) fail(18, JSON.stringify(bank.matches));
if (unpaidFitNotes([coin], [{ description: "NORTHPIER DAIRY", amount_cents: -1 }])) fail(19, "unpaid fit");
const dueAlerts = computeBillAlerts({ bills: [dollar, coin], vendors, rules: {}, limitCents: 10000, today, activity });
const coinDue = dueAlerts.find((row) => (row.bill_ids || []).includes(coin.id));
if (!coinDue || !coinDue.message.includes("0.01 LCAI") || coinDue.message.includes("$0.01")) fail(20, JSON.stringify(coinDue));
const approvedCoin = { ...coin, id: "ag-coin-8803", status: "Approved, waiting for Betty" };
const approvedDollar = { ...dollar, id: "b-quill-8803", status: "Approved, waiting for Betty" };
const limitAlerts = computeBillAlerts({
  bills: [approvedCoin, approvedDollar], vendors, rules: {}, limitCents: 0, today, activity,
});
if (limitAlerts.some((row) => row.rule === "over_limit" && (row.bill_ids || []).includes(approvedCoin.id))) fail(21, "lcai over limit");
if (!limitAlerts.some((row) => row.rule === "over_limit" && (row.bill_ids || []).includes(approvedDollar.id))) fail(22, "dollar over limit");
if (payBlockError(approvedCoin, [], vendors, 0)) fail(23, "pay block");
const usual = [1, 2, 3].map((n) => ({
  id: `b-usual-88${n}`, vendor_id: "v-coin", invoice_number: `USUAL-88${n}`, kind: "site",
  status: "Paid", amount_cents: 4200, invoice_date: `2026-11-0${n}`,
}));
const odd = { ...coin, status: "Unpaid", amount_cents: 1 };
const usualActivity = usual.map((bill) => ({ action: "bill_paid", target: bill.id }));
const off = computeBillAlerts({ bills: [...usual, odd], vendors, rules: {}, limitCents: 100000, today, activity: usualActivity });
if (off.some((row) => row.rule === "amount_off" && (row.bill_ids || []).includes(odd.id))) fail(24, "amount off");
const letter = draftLetter("dispute", { bill: coin, vendor: vendors[1], business: { name: "Harbor Desk" } });
if (!letter.text.includes("0.01 LCAI") || letter.text.includes("$0.01")) fail(25, letter.text);
const line = bettyLine({ event_bill: coin.id, event_type: "approved" }, [coin], vendors);
if (!line.includes("0.01 LCAI") || line.includes("$0.01")) fail(26, line);
if (policyMatches({ tags: ["spending"], limit_cents: 1, body: "" }, coin, vendors[1])) fail(27, "policy");
if (!policyMatches({ tags: ["spending"], limit_cents: 1000, body: "" }, dollar, vendors[0])) fail(28, "dollar policy");
const jumped = watcherAlerts({
  bills: [
    { id: "b-prior-8804", vendor_id: "v-quill", kind: "site", status: "Unpaid", amount_cents: 1000, invoice_date: "2026-11-02", due_date: "2026-11-20" },
    { id: "ag-coin-8804", vendor_id: "v-quill", kind: "lcai", lcai: "0.01", status: "Unpaid", amount_cents: 90000, invoice_date: "2026-12-02", due_date: today },
  ],
  vendors, today, jumpPercent: 25,
});
if (jumped.some((row) => row.rule === "amount_jump")) fail(29, JSON.stringify(jumped));
console.log("ok");
"""
    ran = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        [node, "--input-type=module", "--eval", script],
        cwd=folder, capture_output=True, text=True, check=False,
    )
    assert ran.returncode == 0, ran.stderr + ran.stdout
    assert ran.stdout.strip() == "ok"
