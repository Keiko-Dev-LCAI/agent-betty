import { paidConfirmed } from "./alerts.js?v=20261225-13";
import { daysBetween, dollarCents, ymdParts } from "./format.js?v=20261225-13";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

function dayOf(value) {
  const text = String(value || "").slice(0, 10);
  return /^\d{4}-\d{2}-\d{2}$/.test(text) ? text : "";
}

function paidStatus(bill) {
  return String((bill && bill.status) || "").trim().toLowerCase().startsWith("paid");
}

let factActivity = null;
const factCache = new Map();

export function billFacts(bill, today, activity) {
  if (factActivity !== activity) {
    factCache.clear();
    factActivity = activity;
  }
  const row = bill || {};
  const stored = String(row.status || "Unpaid");
  const dueKey = dayOf(row.due_date);
  const paidKey = dayOf(row.paid_date);
  const dayKey = dayOf(today);
  const cacheKey = [row.id, row.rev, dayKey, stored, dueKey, paidKey, row.amount_cents].join("|");
  const cached = factCache.get(cacheKey);
  if (cached) return cached;
  if (stored === "Practice") return { owed: false, label: "Practice", overdue: false, daysLate: null, state: "practice" };
  const due = dayOf(row.due_date);
  const paidOn = dayOf(row.paid_date);
  const day = dayOf(today);
  const markedPaid = paidStatus(row);
  const check = Array.isArray(activity);
  const unconfirmed = markedPaid && check && !paidConfirmed(row, activity);
  const past = Boolean(due && day && due < day);
  const settledOnTime = Boolean(paidOn && due && paidOn <= due);
  let label = stored || "Unpaid";
  if (unconfirmed) label = "Needs review";
  else if (!markedPaid && past && !settledOnTime) {
    const plain = !stored || stored === "Unpaid" || stored === "Open" || stored === "Draft";
    label = plain ? "Overdue" : `${stored} · Overdue`;
  }
  const owed = !markedPaid || unconfirmed;
  let daysLate = null;
  if (paidOn && due && paidOn > due) daysLate = daysBetween(due, paidOn);
  else if (owed && past && !paidOn) daysLate = daysBetween(due, day);
  if (!(daysLate > 0)) daysLate = null;
  const overdue = owed && past && !settledOnTime;
  let state = "owed";
  if (unconfirmed) state = "unconfirmed";
  else if (markedPaid) state = "paid";
  else if (overdue) state = "overdue";
  else if (stored.startsWith("Approved")) state = "approved";
  const facts = { owed, label, overdue, daysLate, state };
  factCache.set(cacheKey, facts);
  return facts;
}

export function paidTotal(bills, today, activity, prefix) {
  const start = String(prefix || "");
  let cents = 0;
  for (const bill of bills || []) {
    if (billFacts(bill, today, activity).state !== "paid") continue;
    if (start && !String((bill && bill.paid_date) || "").startsWith(start)) continue;
    cents += dollarCents(bill);
  }
  return cents;
}

export function owedTotal(bills, today, activity) {
  let cents = 0;
  for (const bill of bills || []) {
    if (billFacts(bill, today, activity).owed) cents += dollarCents(bill);
  }
  return cents;
}

export function weekBounds(today) {
  const parts = ymdParts(dayOf(today));
  if (!parts) return { start: "", end: "" };
  const utc = new Date(Date.UTC(parts.year, parts.month - 1, parts.day));
  const weekday = utc.getUTCDay();
  const mondayOffset = weekday === 0 ? -6 : 1 - weekday;
  const start = new Date(utc);
  start.setUTCDate(start.getUTCDate() + mondayOffset);
  const end = new Date(start);
  end.setUTCDate(end.getUTCDate() + 6);
  const iso = (date) => date.toISOString().slice(0, 10);
  return { start: iso(start), end: iso(end) };
}

export function weekPhrase(start, end) {
  const a = ymdParts(dayOf(start));
  const b = ymdParts(dayOf(end));
  if (!a || !b) return "";
  if (a.month === b.month) return `${MONTHS[a.month - 1]} ${a.day}-${b.day}`;
  return `${MONTHS[a.month - 1]} ${a.day}-${MONTHS[b.month - 1]} ${b.day}`;
}

export function dueThisWeek(bills, today, activity) {
  const week = weekBounds(today);
  const rows = (bills || []).filter((bill) => {
    const due = dayOf(bill && bill.due_date);
    return billFacts(bill, today, activity).owed && due && week.start && due >= week.start && due <= week.end;
  });
  return { start: week.start, end: week.end, phrase: weekPhrase(week.start, week.end), bills: rows };
}

export function owedSnapshot(bills, today, activity) {
  let owed = 0;
  let overdue = 0;
  for (const bill of bills || []) {
    const facts = billFacts(bill, today, activity);
    const cents = dollarCents(bill);
    if (facts.owed) owed += cents;
    if (facts.overdue) overdue += cents;
  }
  return { owed, overdue, week: dueThisWeek(bills, today, activity) };
}
