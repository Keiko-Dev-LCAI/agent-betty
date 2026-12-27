/** Bill watchers. They write alert lines only. They never start a payment. */

import { dollarCents } from "./format.js?v=20261225-13";

function money(cents) {
  const abs = Math.abs(Math.trunc(Number(cents) || 0));
  return `$${Math.floor(abs / 100)}.${String(abs % 100).padStart(2, "0")}`;
}

function dayNumber(value) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(String(value || ""))) return null;
  const [year, month, day] = String(value).split("-").map(Number);
  if (month < 1 || month > 12 || day < 1 || day > 31) return null;
  return Math.floor(Date.UTC(year, month - 1, day) / 86400000);
}

function daysBetween(earlier, later) {
  const left = dayNumber(earlier);
  const right = dayNumber(later);
  if (left === null || right === null) return null;
  return right - left;
}

function monthKey(value) {
  return /^\d{4}-\d{2}-\d{2}$/.test(String(value || "")) ? String(value).slice(0, 7) : "";
}

function previousMonth(key) {
  const [year, month] = key.split("-").map(Number);
  if (month === 1) return `${year - 1}-12`;
  return `${year}-${String(month - 1).padStart(2, "0")}`;
}

export function watcherAlerts({ bills, vendors, today, jumpPercent }) {
  const pct = Number(jumpPercent);
  const jump = Number.isFinite(pct) && pct >= 0 && pct <= 500 ? pct : 25;
  const list = Array.isArray(bills) ? bills : [];
  const people = Array.isArray(vendors) ? vendors : [];
  const nameOf = (id) => (people.find((row) => row.id === id) || {}).legal_name || "A vendor";
  const out = [];

  for (const bill of list) {
    if (!bill || bill.status === "Paid") continue;
    const key = monthKey(bill.invoice_date || bill.due_date);
    if (!key) continue;
    const earlier = previousMonth(key);
    const prior = list.filter((row) => row && row.id !== bill.id && row.vendor_id === bill.vendor_id && monthKey(row.invoice_date || row.due_date) === earlier);
    if (!prior.length) continue;
    const base = prior.reduce((best, row) => (dollarCents(row) > dollarCents(best) ? row : best), prior[0]);
    const before = dollarCents(base);
    const now = dollarCents(bill);
    if (!before || !Number.isFinite(now) || now <= before) continue;
    const rose = ((now - before) / before) * 100;
    if (rose <= jump) continue;
    out.push({
      id: `amount_jump:${bill.id}`,
      rule: "amount_jump",
      severity: "warning",
      vendor_id: bill.vendor_id || "",
      bill_ids: [bill.id],
      pays: false,
      message: `${nameOf(bill.vendor_id)} jumped ${Math.round(rose)}% vs last month (${money(before)} to ${money(now)}). Warning only.`,
    });
  }

  for (const bill of list) {
    if (!bill) continue;
    const status = String(bill.status || "");
    if (status === "Paid" || status.startsWith("Approved")) continue;
    const away = daysBetween(today, bill.due_date);
    if (away === null || away < 0 || away > 3) continue;
    const when = away === 0 ? "today" : `in ${away} day${away === 1 ? "" : "s"}`;
    out.push({
      id: `due_unapproved:${bill.id}`,
      rule: "due_unapproved",
      severity: "warning",
      vendor_id: bill.vendor_id || "",
      bill_ids: [bill.id],
      pays: false,
      message: `${nameOf(bill.vendor_id)} is due ${when} and is not approved. This does not pay it.`,
    });
  }

  for (const vendor of people) {
    if (!vendor || vendor.active === false) continue;
    const payeeMoved = Boolean(vendor.site_payee) && Boolean(vendor.legal_name)
      && String(vendor.site_payee).trim().toLowerCase() !== String(vendor.legal_name).trim().toLowerCase();
    const bankMoved = Boolean(vendor.site_bank_last4) && Boolean(vendor.saved_bank_last4)
      && String(vendor.site_bank_last4) !== String(vendor.saved_bank_last4);
    if (vendor.payment_changed === true || payeeMoved || bankMoved) {
      out.push({
        id: `payee_bank:${vendor.id}`,
        rule: "payee_bank",
        severity: "critical",
        vendor_id: vendor.id,
        bill_ids: [],
        pays: false,
        message: `${vendor.legal_name || "A vendor"} changed its payee name or bank details. Check the site. Betty will not pay from this warning.`,
      });
    }
    if (vendor.biller_autopay === "on" && vendor.autopay_seen === "off") {
      out.push({
        id: `autopay_off:${vendor.id}`,
        rule: "autopay_watch",
        severity: "critical",
        vendor_id: vendor.id,
        bill_ids: [],
        pays: false,
        message: `The autopay check found autopay off for ${vendor.legal_name || "a vendor"}. This warning does not turn it on or pay.`,
      });
    }
  }
  return out;
}

export function watcherPays(rows) {
  return (rows || []).some((row) => row && row.pays === true);
}
