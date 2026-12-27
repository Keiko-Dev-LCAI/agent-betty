import { dollarCents, esc, hostOf } from "./format.js?v=20261225-13";

export function practicePayText() {
  return "Practice mode can only pay the sample bill.";
}

const CHAT_CANT_PAY = "Chat can't pay bills. Open the bill and use Pay now.";

export function practiceOnAskPay(s, text, billsUsed) {
  const answer = String(text || "");
  if (answer !== CHAT_CANT_PAY) return answer;
  const ids = Array.isArray(billsUsed) ? billsUsed.map((id) => String(id || "")).filter(Boolean) : [];
  if (ids.length !== 1) return answer;
  const bill = ((s && s.docs && s.docs.bills) || []).find((row) => row && String(row.id) === ids[0]);
  if (!bill || !practiceSentenceDue(s, bill)) return answer;
  return answer + " " + practicePayText();
}

function sampleOpenRows(s) {
  const rows = s && s.config && s.config.sample_open;
  return Array.isArray(rows) ? rows : null;
}

function vendorOf(s, bill) {
  const id = bill && bill.vendor_id;
  return ((s && s.docs && s.docs.vendors) || []).find((row) => row && row.id === id) || {};
}

function sameRow(bill, vendor, row) {
  if (!row || !bill) return false;
  const invoice = String(bill.invoice_number || "").trim();
  const payee = String((vendor && vendor.legal_name) || "").trim();
  return String(row.invoice || "").trim() === invoice
    && String(row.payee || "").trim() === payee
    && Number(row.cents) === dollarCents(bill);
}

export function practiceUsesSampleBrowser(s, vendor) {
  if (!(s && s.config && s.config.mode === "demo")) return false;
  if (vendor && (vendor.sample_path || vendor.sample_site)) return true;
  const host = hostOf((vendor && (vendor.pay_site || vendor.website)) || "");
  if (!host) return true;
  const urls = [s.config.sample_biller_url, s.config.sample_supplier_url];
  return urls.some((value) => value && hostOf(value) === host);
}

export function practiceCanFinish(s, bill, vendor) {
  if (!(s && s.config && s.config.mode === "demo")) return true;
  if (vendor && vendor.sample_path) return true;
  const rows = sampleOpenRows(s);
  if (!rows) return true;
  return rows.some((row) => sameRow(bill, vendor, row));
}

export function practiceSentenceDue(s, bill, vendor) {
  const who = vendor || vendorOf(s, bill);
  if (!practiceUsesSampleBrowser(s, who)) return false;
  return !practiceCanFinish(s, bill, who);
}

export function practiceVendorBlocked(s, vendor) {
  if (!vendor || !practiceUsesSampleBrowser(s, vendor)) return false;
  if (vendor.sample_path) return false;
  const rows = sampleOpenRows(s);
  if (!rows) return false;
  const open = ((s.docs && s.docs.bills) || []).filter((bill) => {
    return bill && bill.vendor_id === vendor.id && !String(bill.status || "").toLowerCase().startsWith("paid");
  });
  if (!open.length) {
    const payee = String(vendor.legal_name || "").trim();
    return !rows.some((row) => String(row.payee || "").trim() === payee);
  }
  return open.every((bill) => !practiceCanFinish(s, bill, vendor));
}

function practiceSampleBill(s) {
  const bills = ((s && s.docs && s.docs.bills) || []).filter((row) => row);
  const rows = sampleOpenRows(s) || [];
  const matches = bills.filter((bill) => rows.some((row) => sameRow(bill, vendorOf(s, bill), row)));
  const limit = Number(s && s.me && s.me.spending_limit_cents);
  const ready = matches.filter((bill) => bill.status === "Approved, waiting for Betty");
  const under = Number.isFinite(limit) && limit > 0
    ? ready.find((bill) => dollarCents(bill) <= limit)
    : null;
  return under || ready[0] || matches[0] || null;
}

export function practiceOffer(s, bill) {
  if (bill && !practiceSentenceDue(s, bill, vendorOf(s, bill))) return "";
  if (!bill && !(s && s.config && s.config.mode === "demo" && sampleOpenRows(s))) return "";
  const sample = practiceSampleBill(s);
  const link = sample ? ` <a data-practice-sample href="#/bill/${esc(sample.id)}">Open the sample bill</a>` : "";
  const who = bill && bill.id
    ? `<span data-practice-bill="${esc(bill.id)}">${esc(String(bill.invoice_number || ""))}</span> `
    : "";
  return `<p data-practice-pay>${who}${esc(practicePayText())}${link}</p>`;
}
