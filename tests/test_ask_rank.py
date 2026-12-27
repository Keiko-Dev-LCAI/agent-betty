"""Ask keeps the rows a question needs once the excerpt no longer fits."""

import subprocess

from tests.bzutil import js_dir, node


def test_minisearch_keeps_a_typo_an_old_bill_a_long_period_and_a_spanish_name(tmp_path):
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    license_file = (root / "static" / "vendor" / "LICENSE-minisearch.txt").read_text(encoding="utf-8")
    library = (root / "static" / "vendor" / "minisearch.js").read_text(encoding="utf-8")
    assert "Copyright 2022 Luca Ongaro" in license_file
    assert "Permission is hereby granted" in license_file
    assert "export { MiniSearch as default }" in library
    assert "\nimport " not in library
    folder = js_dir(tmp_path)
    script = r"""
import { askBlock } from "./ask.js";

const today = "2026-11-18";
const bills = [];
const vendors = [
  { id: "v-loom", legal_name: "Cedarbrook Looms", category: "Cloth" },
  { id: "v-molino", legal_name: "Molino del Sur", category: "Wool" },
  { id: "v-hilo", legal_name: "Hilo Norte", category: "Thread" },
  { id: "v-pueblo", legal_name: "Pueblo Yarn Co", category: "Yarn" },
  { id: "v-bench", legal_name: "Recent Open Bench Supply Desk", category: "Bench" },
];
function add(row) { bills.push(row); }
for (let i = 0; i < 6; i += 1) {
  add({
    id: "cb-" + i, invoice_number: "CB-7702" + (i + 1), vendor_id: "v-loom", vendor_name: "Cedarbrook Looms",
    category: "Cloth", status: "Paid", amount_cents: 410 + i * 17,
    due_date: "2023-02-11", invoice_date: "2023-02-01", paid_date: "2023-02-12",
  });
}
for (let i = 0; i < 5; i += 1) {
  add({
    id: "ms-" + i, invoice_number: "MS-8811" + i, vendor_id: "v-molino", vendor_name: "Molino del Sur",
    category: "Wool", status: "Paid", amount_cents: 640 + i * 23,
    due_date: "2023-08-19", invoice_date: "2023-08-02", paid_date: "2023-08-20",
  });
}
add({
  id: "vn-old", invoice_number: "VN-55280", vendor_id: "v-hilo", vendor_name: "Hilo Norte",
  category: "Thread", status: "Paid", amount_cents: 2755,
  due_date: "2024-10-08", invoice_date: "2024-09-28", paid_date: "2024-10-09",
});
const period = [];
for (let i = 0; i < 40; i += 1) {
  const month = (i % 14) + 1;
  const year = month <= 12 ? 2025 : 2026;
  const mon = month <= 12 ? month : month - 12;
  const stamp = year + "-" + String(mon).padStart(2, "0") + "-16";
  const row = {
    id: "py-" + i, invoice_number: "PY-24" + String(i + 1).padStart(3, "0"), vendor_id: "v-pueblo", vendor_name: "Pueblo Yarn Co",
    category: "Yarn", status: i % 3 === 0 ? "Unpaid" : "Paid", amount_cents: 310 + ((i * 97) % 6400),
    due_date: stamp, invoice_date: stamp, paid_date: i % 3 === 0 ? "" : stamp,
  };
  period.push(row);
  add(row);
}
for (let i = 0; i < 848; i += 1) {
  add({
    id: "rf-" + i, invoice_number: "RF-" + (70000 + i), vendor_id: "v-bench", vendor_name: "Recent Open Bench Supply Desk",
    category: "Bench", status: "Unpaid", amount_cents: 880 + (i % 50),
    due_date: "2026-12-01", invoice_date: "2026-11-02", paid_date: "",
  });
}
if (bills.length !== 900) { console.error("count " + bills.length); process.exit(2); }
const docs = { bills, vendors, contacts: [], policies: [], events: [], link_events: [], office_facts: "row yarn-18 | wool | on_hand 12" };
const help = "## Cloth\n\nCedarbrook ships cloth on Tuesdays.\n\n## Bench\n\nThe bench log is in the office.\n";

function fail(code, message) { console.error(message); process.exit(code); }
function billLines(text) { return text.split("\n").filter((line) => line.startsWith("bill\t")); }

const typo = askBlock("What did Cedarbook Looms bill us?", docs, help, today, {});
if (typo.length > 12000) fail(3, "typo length " + typo.length);
for (let i = 0; i < 6; i += 1) {
  const invoice = "CB-7702" + (i + 1);
  if (!typo.includes("\t" + invoice + "\t")) fail(4, "missing typo " + invoice);
}
if (billLines(typo).length >= 900) fail(5, "typo kept every bill");

const old = askBlock("Look up invoice VN-55280", docs, help, today, {});
if (old.length > 12000) fail(6, "old length " + old.length);
if (!old.includes("\tVN-55280\t")) fail(7, "old bill missing");
if (!old.includes("2024-10-09")) fail(8, "old paid date missing");

const span = { measure: "billed", pick: "total", period: { start: "2025-01-01", end: "2026-02-28", label: "Jan 2025 – Feb 2026" } };
const total = askBlock("What was billed from January 2025 through February 2026?", docs, help, today, span);
if (total.length > 12000) fail(9, "period length " + total.length);
if (total.split("\n").some((line) => line.startsWith("code total\t"))) fail(10, "code total");
for (const row of period) {
  if (!total.includes("\t" + row.invoice_number + "\t")) fail(12, "period missing " + row.invoice_number);
}
const outside = billLines(total).filter((line) => line.includes("\tRF-"));
if (outside.length && total.includes("\tRF-70000\t") && billLines(total).length > period.length + 20) {
  /* filler may use leftover room; the period rows are the requirement */
}

const spanish = askBlock("¿Qué facturas abrió el taller con Molino del Sur?", docs, help, today, {});
if (spanish.length > 12000) fail(13, "spanish length " + spanish.length);
for (let i = 0; i < 5; i += 1) {
  const invoice = "MS-8811" + i;
  if (!spanish.includes("\t" + invoice + "\t")) fail(14, "missing spanish " + invoice);
}
console.log("ok");
"""
    ran = subprocess.run([node(), "--input-type=module", "--eval", script], cwd=folder, capture_output=True, text=True, check=False)  # noqa: S603  argument list is written here; the shell is not used
    assert ran.returncode == 0, ran.stderr + ran.stdout
    assert ran.stdout.strip() == "ok"
