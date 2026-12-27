import { keep } from "./program.js?v=20261225-13";
import { addDays, billMoney, daysBetween, dollarCents, shortWallet } from "./format.js?v=20261225-13";
import { monthLength, zoneParts } from "./clock.js?v=20261225-13";
import { billFacts, owedTotal } from "./owed.js?v=20261225-13";

function settled(bill, today, activity) {
  return billFacts(bill, today, activity).state === "paid";
}

const ADVICE = "Not financial or tax advice.";

function inRange(day, from, to) {
  const text = String(day || "");
  if (!/^\d{4}-\d{2}-\d{2}/.test(text)) return false;
  const stamp = text.slice(0, 10);
  if (from && stamp < from) return false;
  if (to && stamp > to) return false;
  return true;
}

function shiftYear(day, delta) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day || "")) return "";
  return `${Number(day.slice(0, 4)) + delta}${day.slice(4)}`;
}

function vendorName(vendors, id) {
  const row = (vendors || []).find((item) => item.id === id);
  return (row && (row.legal_name || row.name)) || "Vendor";
}

function passes(bill, options, vendors) {
  if (options.category && billCategory(bill, vendors) !== options.category) return false;
  if (options.fieldId && String(options.fieldValue || "") !== "") {
    const custom = bill.custom || {};
    if (String(custom[options.fieldId] ?? "") !== String(options.fieldValue)) return false;
  }
  return true;
}

function sumBy(rows, keyFn) {
  const map = new Map();
  for (const row of rows) {
    const key = keyFn(row) || "Uncategorized";
    map.set(key, (map.get(key) || 0) + dollarCents(row));
  }
  return [...map.entries()]
    .map(([name, cents]) => ({ name, cents }))
    .sort((a, b) => b.cents - a.cents || a.name.localeCompare(b.name));
}

function topVendors(rows) {
  const ranked = sumBy(rows, (bill) => bill.vendor_name);
  const head = ranked.slice(0, 10);
  const rest = ranked.slice(10);
  if (!rest.length) return head;
  const other = rest.reduce((n, row) => n + row.cents, 0);
  return [...head, { name: "other", cents: other }];
}

function ageBucket(due, today) {
  const days = daysBetween(due, today);
  if (days === null || days <= 0) return "current";
  if (days <= 30) return "1-30";
  if (days <= 60) return "31-60";
  if (days <= 90) return "61-90";
  return "90+";
}

function average(values) {
  const nums = values.filter((value) => Number.isFinite(value));
  if (!nums.length) return 0;
  return Math.round(nums.reduce((n, value) => n + value, 0) / nums.length);
}

export function barStep(cents, max) {
  if (!max || cents <= 0) return 0;
  return Math.max(1, Math.min(10, Math.round((cents / max) * 10)));
}

export function reportsVisible(role, menu) {
  if (!role || role === "owner") return true;
  return !menu || menu.reports !== false;
}

export function reportPack(input) {
  const options = input || {};
  const from = options.from || "";
  const to = options.to || "";
  const today = options.today || to || "";
  const filter = {
    category: options.category || "",
    fieldId: options.fieldId || "",
    fieldValue: options.fieldValue || "",
  };
  const chosen = (options.bills || []).filter((bill) => passes(bill, filter, options.vendors)).map((bill) => ({
    ...bill,
    vendor_name: vendorName(options.vendors, bill.vendor_id),
  }));
  const paid = chosen.filter((bill) => settled(bill, today, options.activity) && inRange(bill.paid_date, from, to));
  const lastFrom = shiftYear(from, -1);
  const lastTo = shiftYear(to, -1);
  const lastPaid = chosen.filter((bill) => settled(bill, today, options.activity) && inRange(bill.paid_date, lastFrom, lastTo));
  const byMonth = sumBy(paid, (bill) => String(bill.paid_date || "").slice(0, 7)).sort((a, b) => a.name.localeCompare(b.name));
  const byQuarter = sumBy(paid, (bill) => {
    const month = Number(String(bill.paid_date || "").slice(5, 7));
    const year = String(bill.paid_date || "").slice(0, 4);
    if (!year || !month) return "";
    return `${year} Q${Math.ceil(month / 3)}`;
  });
  const open = chosen.filter((bill) => billFacts(bill, today, options.activity).owed);
  const ages = { current: 0, "1-30": 0, "31-60": 0, "61-90": 0, "90+": 0 };
  for (const bill of open) ages[ageBucket(bill.due_date, today)] += dollarCents(bill);
  const upcoming = open
    .filter((bill) => bill.due_date && (!today || bill.due_date >= today))
    .sort((a, b) => String(a.due_date).localeCompare(String(b.due_date)))
    .slice(0, 8)
    .map((bill) => ({ name: bill.vendor_name, due: bill.due_date, cents: dollarCents(bill), money: billMoney(bill), invoice: bill.invoice_number || "" }));
  const payDays = paid.map((bill) => daysBetween(bill.invoice_date || bill.received, bill.paid_date));
  const activity = options.activity || [];
  const approvals = activity.filter((row) => row.action === "bill_approve" && inRange(row.ts, from, to));
  const byWhomMap = new Map();
  for (const row of approvals) {
    const label = shortWallet(row.wallet);
    byWhomMap.set(label, (byWhomMap.get(label) || 0) + 1);
  }
  const approveToPaid = [];
  for (const bill of paid) {
    const rows = activity.filter((row) => row.action === "bill_approve" && row.target === bill.id);
    const latest = rows.map((row) => String(row.ts || "").slice(0, 10)).sort().pop();
    const days = daysBetween(latest, bill.paid_date);
    if (days !== null && days >= 0) approveToPaid.push(days);
  }
  const runs = options.runs || [];
  const steps = runs.map((row) => Number(row.step_count) || 0);
  const monthMax = byMonth.reduce((n, row) => Math.max(n, row.cents), 0);
  return {
    advice: ADVICE,
    from,
    to,
    spend: {
      total: paid.reduce((n, bill) => n + (dollarCents(bill)), 0),
      last_year: lastPaid.reduce((n, bill) => n + (dollarCents(bill)), 0),
      by_month: byMonth.map((row) => ({ ...row, step: barStep(row.cents, monthMax) })),
      by_quarter: byQuarter,
      by_category: sumBy(paid, (bill) => billCategory(bill, options.vendors)),
      by_vendor: topVendors(paid),
    },
    payables: {
      ages,
      total: owedTotal(chosen, today, options.activity),
      upcoming,
      avg_days: average(payDays),
    },
    approvals: {
      requested: chosen.filter((bill) => inRange(bill.invoice_date || bill.received || bill.paid_date, from, to)).length,
      approved: approvals.length,
      paid: paid.length,
      by_whom: [...byWhomMap.entries()].map(([name, count]) => ({ name, count })),
      avg_days: average(approveToPaid),
    },
    runs: {
      passed: runs.filter((row) => row.status === "paid").length,
      needs_review: runs.filter((row) => row.status === "needs_review").length,
      failed: runs.filter((row) => row.status === "failed").length,
      avg_steps: average(steps),
    },
  };
}

export function publicTake(pack) {
  const spend = (pack && pack.spend) || {};
  const payables = (pack && pack.payables) || {};
  return {
    totals: {
      spend_cents: Number(spend.total) || 0,
      open_cents: Number(payables.total) || 0,
    },
    categories: (spend.by_category || []).map((row, index) => ({ id: `c${index}`, cents: Number(row.cents) || 0 })),
    vendors: (spend.by_vendor || []).map((row, index) => ({ id: `v${index}`, cents: Number(row.cents) || 0 })),
  };
}

export function reportLabels(pack) {
  const spend = (pack && pack.spend) || {};
  const labels = {};
  (spend.by_category || []).forEach((row, index) => {
    labels[`c${index}`] = String(row.name || "").replace(/\s+/g, " ").trim().slice(0, 80);
  });
  (spend.by_vendor || []).forEach((row, index) => {
    labels[`v${index}`] = String(row.name || "").replace(/\s+/g, " ").trim().slice(0, 80);
  });
  return labels;
}

export function applyReportLabels(text, labels) {
  let out = String(text || "");
  const entries = Object.entries(labels || {}).filter(([id, label]) => /^[cv]\d{1,2}$/.test(id) && String(label || "").trim());
  entries.sort((a, b) => b[0].length - a[0].length || (a[0] < b[0] ? 1 : -1));
  for (const [id, label] of entries) {
    out = out.replace(new RegExp(`\\b${id}\\b`, "g"), String(label).replace(/\s+/g, " ").trim());
  }
  return out;
}

export function reportRows(pack) {
  const columns = [["section", "Section"], ["name", "Name"], ["amount", "Amount"]];
  const rows = [];
  const spend = (pack && pack.spend) || {};
  rows.push({ section: "Spend", name: "Total", amount: spend.total || 0 });
  rows.push({ section: "Spend", name: "Year before", amount: spend.last_year || 0 });
  for (const row of spend.by_category || []) rows.push({ section: "Category", name: row.name, amount: row.cents });
  for (const row of spend.by_vendor || []) rows.push({ section: "Vendor", name: row.name, amount: row.cents });
  for (const row of spend.by_month || []) rows.push({ section: "Month", name: row.name, amount: row.cents });
  const ages = (pack && pack.payables && pack.payables.ages) || {};
  for (const key of ["current", "1-30", "31-60", "61-90", "90+"]) {
    rows.push({ section: "Payables", name: key, amount: ages[key] || 0 });
  }
  return { columns, rows };
}

export const REPORT_TYPES = keep([
  "Summary",
  "Bills due",
  "Paid this period",
  "Spending by vendor/category",
  "Supplies",
  "Aging",
]);

const SAVED_COLUMNS = keep({
  Summary: [["section", "Section"], ["name", "Name"], ["amount", "Amount"]],
  "Bills due": [["vendor", "Vendor"], ["invoice", "Invoice"], ["due", "Due"], ["amount", "Amount"], ["status", "Status"]],
  "Paid this period": [["vendor", "Vendor"], ["invoice", "Invoice"], ["paid", "Paid"], ["amount", "Amount"], ["conf", "Confirmation"]],
  "Spending by vendor/category": [["name", "Name"], ["kind", "Kind"], ["amount", "Amount"]],
  Supplies: [["vendor", "Vendor"], ["category", "Category"], ["invoice", "Invoice"], ["due", "Due"], ["amount", "Amount"], ["status", "Status"]],
  Aging: [["bucket", "Bucket"], ["amount", "Amount"]],
});

function monthLast(day) {
  const year = Number(day.slice(0, 4));
  const month = Number(day.slice(5, 7));
  const last = new Date(Date.UTC(year, month, 0)).getUTCDate();
  return `${day.slice(0, 7)}-${String(last).padStart(2, "0")}`;
}

export function relativeRange(range, today) {
  const day = String(today || "").slice(0, 10);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) return { from: "", to: "" };
  if (range === "next7") return { from: day, to: addDays(day, 6) };
  if (range === "last7") return { from: addDays(day, -6), to: day };
  const year = Number(day.slice(0, 4));
  const month = Number(day.slice(5, 7));
  if (range === "last_month") {
    const prevMonth = month === 1 ? 12 : month - 1;
    const prevYear = month === 1 ? year - 1 : year;
    const last = new Date(Date.UTC(prevYear, prevMonth, 0)).getUTCDate();
    const mm = String(prevMonth).padStart(2, "0");
    return { from: `${prevYear}-${mm}-01`, to: `${prevYear}-${mm}-${String(last).padStart(2, "0")}` };
  }
  return { from: `${day.slice(0, 7)}-01`, to: monthLast(day) };
}

export function dueRange(range, today) {
  if (range === "last7" || range === "next7") return relativeRange("next7", today);
  if (range === "last_month") return relativeRange("last_month", today);
  return relativeRange("month", today);
}

export function reportColumnPlan(type, wanted) {
  const name = REPORT_TYPES.includes(type) ? type : "Summary";
  const table = SAVED_COLUMNS[name];
  const known = new Set(table.map((col) => col[0]));
  const picked = (wanted || []).map(String).filter((key) => known.has(key));
  const hasLabel = picked.some((key) => key !== "amount");
  if (!picked.length || !hasLabel) return table;
  return table.filter((col) => picked.includes(col[0]));
}

function listed(values, needle) {
  if (!values || !values.length) return true;
  return values.map(String).includes(String(needle || ""));
}

function billCategory(bill, vendors) {
  if (bill.category) return String(bill.category);
  const vendor = (vendors || []).find((row) => row.id === bill.vendor_id);
  return (vendor && vendor.category) || "";
}

function packColumns(type, rows, wanted) {
  return { columns: reportColumnPlan(type, wanted), rows };
}

function rowStatus(bill, today, activity) {
  const label = billFacts(bill, today, activity).label;
  if (String(bill.kind || "") !== "lcai") return label;
  return `${label} · ${billMoney(bill)}`;
}

export function savedRows(def, docs, today) {
  const spec = def || {};
  const type = REPORT_TYPES.includes(spec.type) ? spec.type : "Summary";
  const range = relativeRange(spec.range || "month", today);
  const source = docs || {};
  const chosen = (source.bills || []).map((bill) => ({
    ...bill,
    vendor_name: vendorName(source.vendors, bill.vendor_id),
    category_name: billCategory(bill, source.vendors),
  })).filter((bill) => listed(spec.vendors, bill.vendor_id) && listed(spec.categories, bill.category_name));
  if (type === "Summary") {
    const pack = reportPack({
      bills: chosen,
      vendors: source.vendors,
      activity: source.activity || [],
      runs: source.runs || [],
      today,
      from: range.from,
      to: range.to,
    });
    return packColumns("Summary", reportRows(pack).rows, spec.columns);
  }
  if (type === "Bills due") {
    const due = dueRange(spec.range || "month", today);
    const rows = chosen
      .filter((bill) => billFacts(bill, today, source.activity).owed && inRange(bill.due_date, due.from, due.to))
      .map((bill) => ({
        vendor: bill.vendor_name,
        invoice: bill.invoice_number || "",
        due: bill.due_date || "",
        amount: dollarCents(bill),
        status: rowStatus(bill, today, source.activity),
      }));
    return packColumns(type, rows, spec.columns);
  }
  if (type === "Paid this period") {
    const rows = chosen
      .filter((bill) => settled(bill, today, source.activity) && inRange(bill.paid_date, range.from, range.to))
      .map((bill) => ({
        vendor: bill.vendor_name,
        invoice: bill.invoice_number || "",
        paid: bill.paid_date || "",
        amount: dollarCents(bill),
        conf: bill.conf_number || "",
      }));
    return packColumns(type, rows, spec.columns);
  }
  if (type === "Spending by vendor/category") {
    const paid = chosen.filter((bill) => settled(bill, today, source.activity) && inRange(bill.paid_date, range.from, range.to));
    const rows = [
      ...sumBy(paid, (bill) => bill.vendor_name).map((row) => ({ name: row.name, kind: "Vendor", amount: row.cents })),
      ...sumBy(paid, (bill) => bill.category_name).map((row) => ({ name: row.name, kind: "Category", amount: row.cents })),
    ];
    return packColumns(type, rows, spec.columns);
  }
  if (type === "Supplies") {
    const rows = chosen
      .filter((bill) => inRange(bill.due_date, range.from, range.to) || inRange(bill.paid_date, range.from, range.to) || inRange(bill.invoice_date, range.from, range.to))
      .map((bill) => ({
        vendor: bill.vendor_name,
        category: bill.category_name,
        invoice: bill.invoice_number || "",
        due: bill.due_date || "",
        amount: dollarCents(bill),
        status: rowStatus(bill, today, source.activity),
      }));
    return packColumns(type, rows, spec.columns);
  }
  const ages = { current: 0, "1-30": 0, "31-60": 0, "61-90": 0, "90+": 0 };
  for (const bill of chosen) {
    if (!billFacts(bill, today, source.activity).owed) continue;
    ages[ageBucket(bill.due_date, today)] += dollarCents(bill);
  }
  const rows = ["current", "1-30", "31-60", "61-90", "90+"].map((bucket) => ({ bucket, amount: ages[bucket] }));
  return packColumns("Aging", rows, spec.columns);
}

export function reportOccurrence(schedule, now) {
  if (!schedule || !schedule.kind || schedule.kind === "off") return "";
  if (!["daily", "weekly", "monthly"].includes(schedule.kind)) return "";
  const match = /^([01]\d|2[0-3]):([0-5]\d)$/.exec(String(schedule.time || ""));
  if (!match) return "";
  let parts;
  try {
    parts = zoneParts(now || new Date(), schedule.tz || "UTC");
  } catch {
    return "";
  }
  const hour = Number(match[1]);
  const minute = Number(match[2]);
  if (parts.hour < hour || (parts.hour === hour && parts.minute < minute)) return "";
  if (schedule.kind === "weekly" && parts.weekday !== Number(schedule.weekday)) return "";
  if (schedule.kind === "monthly") {
    const want = Number(schedule.day);
    if (!Number.isInteger(want) || want < 1 || want > 31) return "";
    if (Number(parts.day) !== Math.min(want, monthLength(parts.year, parts.month))) return "";
  }
  return `${parts.year}-${parts.month}-${parts.day}T${match[1]}:${match[2]}`;
}

export function reportIsDue(schedule, now, seen) {
  const key = reportOccurrence(schedule, now);
  return Boolean(key) && key !== String(seen || "");
}

export function scheduleOf(def, rows, tzFallback) {
  const row = (rows || []).find((item) => item.id === (def && def.id));
  const local = (def && def.schedule) || {};
  const tz = (row && row.tz) || tzFallback || "UTC";
  if (row && row.kind && row.kind !== "off") {
    return { kind: row.kind, time: row.hhmm, weekday: Number(row.weekday), day: Number(row.month_day), tz };
  }
  if (!row && local.kind && local.kind !== "off") {
    return { kind: local.kind, time: local.time || "08:00", weekday: Number(local.weekday), day: Number(local.day), tz };
  }
  return null;
}
