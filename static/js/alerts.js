import { billMoney, daysBetween, dollarCents, formatCents, formatLong } from "./format.js?v=20261225-13";

function on(rules, key) {
  return !rules || !rules[key] || rules[key].on !== false;
}

function threshold(rules, key, fallback) {
  const value = rules && rules[key] ? Number(rules[key].threshold) : fallback;
  return Number.isFinite(value) ? value : fallback;
}

const PAID_LOG_FALLBACK = ["bill_mark_hand", "bill_paid", "bill_stamp"];
let paidActions = PAID_LOG_FALLBACK;

export function usePaidActions(list) {
  if (!Array.isArray(list)) return paidActions;
  const next = list.map((item) => String(item || "").trim()).filter(Boolean);
  if (next.length) paidActions = next;
  return paidActions;
}

/** Same rule as the server invoice id: letters and digits, upper case. */
export function invoiceKey(value) {
  return String(value || "").replace(/[^A-Za-z0-9]/g, "").toUpperCase();
}

let paidCache = { key: null, set: null };

/** One set of confirmed-paid bill ids for this log. Built once per load. */
export function paidIdSet(activity) {
  if (paidCache.key === activity && paidCache.set) return paidCache.set;
  const set = new Set();
  for (const row of activity || []) {
    if (row && paidActions.includes(row.action) && row.target) set.add(row.target);
  }
  paidCache = { key: activity, set };
  return set;
}

export function paidConfirmed(bill, activity) {
  if (!bill || bill.status !== "Paid") return false;
  if (activity instanceof Set) return activity.has(bill.id);
  return paidIdSet(activity).has(bill.id);
}

/** One record of what the user changed. Alerts that no longer apply are left out. */
export function pruneAlertState(state, liveIds) {
  const source = state && state.entries && typeof state.entries === "object" ? state.entries : {};
  const live = liveIds instanceof Set ? liveIds : new Set(liveIds || []);
  const entries = {};
  for (const id of Object.keys(source)) {
    if (!live.has(id)) continue;
    const row = source[id] || {};
    const status = String(row.status || "");
    if (status !== "checked" && status !== "snoozed" && status !== "dismissed") continue;
    entries[id] = { status, snooze_until: String(row.snooze_until || "") };
  }
  return { id: "alert-state", entries };
}

export function alertStateOf(rows) {
  const found = (rows || []).find((row) => row && row.id === "alert-state");
  const entries = { ...((found && found.entries) || {}) };
  for (const row of rows || []) {
    if (!row || row.id === "alert-state" || entries[row.id]) continue;
    const status = String(row.status || "");
    if (status !== "checked" && status !== "snoozed" && status !== "dismissed") continue;
    entries[row.id] = { status, snooze_until: String(row.snooze_until || "") };
  }
  return { ...(found || { id: "alert-state" }), id: "alert-state", entries };
}

export function computeBillAlerts({ bills, vendors, rules, limitCents, today, activity }) {
  const alerts = [];
  const vendorName = (id) => (vendors.find((vendor) => vendor.id === id) || {}).legal_name || "A vendor";
  const dueDays = threshold(rules, "due_soon", 3);

  if (on(rules, "due_soon")) {
    for (const bill of bills) {
      if (bill.status !== "Unpaid") continue;
      const away = daysBetween(today, bill.due_date);
      if (away === null || away < 0 || away > dueDays) continue;
      alerts.push({
        id: `due_soon:${bill.id}`,
        rule: "due_soon",
        severity: "info",
        vendor_id: bill.vendor_id,
        bill_ids: [bill.id],
        message: `${vendorName(bill.vendor_id)} has a bill due ${formatLong(bill.due_date)} for ${billMoney(bill)}.`,
      });
    }
  }
  if (on(rules, "overdue")) {
    for (const bill of bills) {
      if (bill.status !== "Unpaid") continue;
      const away = daysBetween(today, bill.due_date);
      if (away === null || away >= 0) continue;
      alerts.push({
        id: `overdue:${bill.id}`,
        rule: "overdue",
        severity: "warning",
        vendor_id: bill.vendor_id,
        bill_ids: [bill.id],
        message: `${vendorName(bill.vendor_id)} is overdue (${billMoney(bill)}, due ${formatLong(bill.due_date)}).`,
      });
    }
  }
  if (on(rules, "new_vendor")) {
    for (const vendor of vendors) {
      if (!vendor.is_new) continue;
      alerts.push({
        id: `new_vendor:${vendor.id}`,
        rule: "new_vendor",
        severity: "info",
        vendor_id: vendor.id,
        bill_ids: [],
        message: `A new vendor was added: ${vendor.legal_name}.`,
      });
    }
  }
  if (on(rules, "over_limit")) {
    for (const bill of bills) {
      if (paidConfirmed(bill, activity) || bill.status === "Unpaid" || bill.status === "Needs review") continue;
      if (dollarCents(bill) <= limitCents) continue;
      alerts.push({
        id: `over_limit:${bill.id}`,
        rule: "over_limit",
        severity: "warning",
        vendor_id: bill.vendor_id,
        bill_ids: [bill.id],
        message: `${vendorName(bill.vendor_id)} ${billMoney(bill)} is over the ${formatCents(limitCents)} spending limit.`,
      });
    }
  }
  if (on(rules, "needs_review")) {
    for (const bill of bills) {
      if (bill.status !== "Needs review") continue;
      alerts.push({
        id: `needs_review:${bill.id}`,
        rule: "needs_review",
        severity: "warning",
        vendor_id: bill.vendor_id,
        bill_ids: [bill.id],
        message: `${vendorName(bill.vendor_id)} needs review. ${(bill.reasons || []).join(" ")}`,
      });
    }
  }
  if (on(rules, "autopay_missing")) {
    const lateDays = threshold(rules, "autopay_missing", 3);
    for (const bill of bills) {
      if (bill.status === "Paid" || bill.status === "Needs review") continue;
      const vendor = vendors.find((item) => item.id === bill.vendor_id);
      if (!vendor || vendor.biller_autopay !== "on") continue;
      const late = daysBetween(bill.due_date, today);
      if (late === null || late < lateDays) continue;
      alerts.push({
        id: `autopay_missing:${bill.id}`,
        rule: "autopay_missing",
        severity: "critical",
        vendor_id: bill.vendor_id,
        bill_ids: [bill.id],
        message: `${vendorName(bill.vendor_id)} ${bill.invoice_number || bill.id}: No autopay charge found.`,
      });
    }
  }
  if (on(rules, "paid_unconfirmed")) {
    for (const bill of bills) {
      if (bill.status !== "Paid" || paidConfirmed(bill, activity)) continue;
      alerts.push({
        id: `paid_unconfirmed:${bill.id}`,
        rule: "paid_unconfirmed",
        severity: "critical",
        vendor_id: bill.vendor_id,
        bill_ids: [bill.id],
        message: `${vendorName(bill.vendor_id)} ${bill.invoice_number || bill.id}: Marked Paid, but no confirmation is in the log`.replace(/\s+:/, ":"),
      });
    }
  }
  return alerts;
}

export function openCriticalAlerts(rows, today) {
  const day = String(today || "");
  return (rows || []).filter((row) => {
    if (!row || row.severity !== "critical") return false;
    const status = row.status || "open";
    if (status === "checked" || status === "dismissed") return false;
    if (status === "snoozed" && row.snooze_until && day && row.snooze_until > day) return false;
    return true;
  });
}

export function alertLineText(rows, vendors, today) {
  const criticals = openCriticalAlerts(rows, today);
  if (!criticals.length) return "";
  const counts = new Map();
  for (const row of criticals) {
    const vendor = (vendors || []).find((item) => item.id === row.vendor_id);
    const name = String((vendor && (vendor.legal_name || vendor.dba)) || "").replace(/\s+/g, " ").trim();
    if (!name) continue;
    counts.set(name, (counts.get(name) || 0) + 1);
  }
  let name = "";
  let best = 0;
  for (const [label, count] of counts) {
    if (count > best) {
      best = count;
      name = label;
    }
  }
  const noun = criticals.length === 1 ? "critical alert" : "critical alerts";
  return `${criticals.length} ${noun}${name ? `: ${name}` : ""}. Open alerts`;
}

export function visibleAlerts(computed, stored, today) {
  return computed.filter((item) => {
    const prev = stored.find((row) => row.id === item.id);
    if (!prev) return true;
    if (prev.status === "checked" || prev.status === "dismissed") return false;
    if (prev.status === "snoozed" && prev.snooze_until && prev.snooze_until > today) return false;
    return true;
  }).map((item) => {
    const prev = stored.find((row) => row.id === item.id);
    return prev ? { ...item, ...prev, message: item.message } : item;
  });
}

const BILL_BLOCK_RULES = new Set(["duplicate", "vendor_changed", "paid_unconfirmed", "autopay_missing"]);
const VENDOR_BLOCK_RULES = new Set(["duplicate", "vendor_changed", "autopay_off", "autopay_missing"]);
const WIDE_RULES = new Set(["pin_fail", "team_change", "log_chain", "log_broken"]);

function idList(value) {
  if (Array.isArray(value)) return value.map(String);
  if (typeof value === "string" && value) return value.split(",").filter(Boolean);
  return [];
}

export function blockText(row, vendors) {
  let name = "";
  if (row && row.kind === "security") name = row.message || row.name || "";
  else if (row) {
    const vendor = (vendors || []).find((item) => item.id === row.vendor_id);
    name = (vendor && vendor.legal_name) || row.name || row.message || "";
  }
  name = String(name || "An open critical alert").replace(/\s+/g, " ").trim().replace(/\.+$/, "");
  if (/alert$/i.test(name)) return `${name}: check it first`;
  return `${name} alert: check it first`;
}

export function blocksForBill(bill, rows) {
  if (!bill) return [];
  const hits = [];
  for (const row of rows || []) {
    const status = row.status || "open";
    if (status === "checked") continue;
    const serverAmount = row.kind === "security" && row.rule === "amount_off";
    if (row.severity !== "critical" && !serverAmount) continue;
    if (status !== "open" && status !== "snoozed" && status !== "dismissed") continue;
    const ids = idList(row.bill_ids);
    const security = row.kind === "security" || WIDE_RULES.has(row.rule);
    if (security) {
      const wide = WIDE_RULES.has(row.rule) || (!row.vendor_id && !ids.length);
      const named = ids.includes(bill.id);
      const sameVendor = !!row.vendor_id && row.vendor_id === bill.vendor_id
        && (row.severity === "critical" || VENDOR_BLOCK_RULES.has(row.rule));
      if (wide || named || sameVendor) hits.push(row);
      continue;
    }
    const onBill = BILL_BLOCK_RULES.has(row.rule) && ids.includes(bill.id);
    const onVendor = VENDOR_BLOCK_RULES.has(row.rule) && row.vendor_id && row.vendor_id === bill.vendor_id;
    if (onBill || onVendor) hits.push(row);
  }
  return hits;
}

export function payBlockError(bill, rows, vendors, limitCents) {
  const blocks = blocksForBill(bill, rows);
  if (blocks.length) return blockText(blocks[0], vendors);
  const limit = Number(limitCents);
  if (bill && Number.isFinite(limit) && dollarCents(bill) > limit) return "That bill is over the limit.";
  return "";
}

const PAY_BLOCK_RULES = new Set(["duplicate", "vendor_changed", "amount_off", "paid_unconfirmed"]);

export function ownerMustCheck(row) {
  if (!row) return false;
  if (row.severity === "critical") return true;
  return row.kind === "security" && PAY_BLOCK_RULES.has(row.rule);
}

export function paymentBlockCopy(bill, rows, label) {
  const nameOf = typeof label === "function" ? label : () => ({ plain: "", meaning: "" });
  return blocksForBill(bill, rows).map((row) => {
    const words = nameOf(row.rule) || {};
    return {
      id: String(row.id || ""),
      name: words.plain || "Alert",
      reason: words.meaning || String(row.message || ""),
    };
  });
}

export function blockedBillIds(computed, stored) {
  const blocked = new Set();
  for (const item of computed) {
    if (item.rule !== "duplicate" && item.rule !== "vendor_changed") continue;
    const prev = stored.find((row) => row.id === item.id);
    if (prev && prev.status === "checked") continue;
    for (const id of item.bill_ids || []) blocked.add(id);
  }
  return blocked;
}
