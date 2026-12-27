/** Match a bank CSV or OFX to paid bills. The file stays in this browser. */

import { maxOf } from "./sheetread.js?v=20261225-13";
import { formatCents } from "./format.js?v=20261225-13";
import { guardCell } from "./sheet.js?v=20261225-13";

const WINDOW_DAYS = 5;
const MONTHS = {
  jan: 1, january: 1, feb: 2, february: 2, mar: 3, march: 3, apr: 4, april: 4, may: 5,
  jun: 6, june: 6, jul: 7, july: 7, aug: 8, august: 8, sep: 9, sept: 9, september: 9,
  oct: 10, october: 10, nov: 11, november: 11, dec: 12, december: 12,
};

const BANK_REFUSE = "This file's dates or amounts can be read two ways. Pick one format and try again.";

function stripMoney(raw) {
  let text = String(raw ?? "").trim();
  let negative = false;
  if (!text) return { text: "", negative };
  if (text.startsWith("(") && text.endsWith(")")) {
    negative = true;
    text = text.slice(1, -1).trim();
  }
  const upper = text.toUpperCase();
  if (upper.endsWith("DR")) {
    negative = true;
    text = text.slice(0, -2).trim();
  } else if (upper.endsWith("CR")) {
    text = text.slice(0, -2).trim();
  }
  text = text.replace(/[€£$¥₹]/g, "").replace(/usd|eur|gbp/ig, "").replace(/\s/g, "");
  if (text.startsWith("-")) {
    negative = true;
    text = text.slice(1);
  } else if (text.startsWith("+")) {
    text = text.slice(1);
  }
  return { text, negative };
}

function groupsOk(groups) {
  if (!groups.length || !/^\d+$/.test(groups[0]) || groups[0].length < 1 || groups[0].length > 3) return false;
  return groups.slice(1).every((part) => /^\d+$/.test(part) && part.length === 3);
}

function classifyAmount(text) {
  if (!/^\d[\d.,]*$/.test(text)) return "";
  const lastDot = text.lastIndexOf(".");
  const lastComma = text.lastIndexOf(",");
  if (lastDot < 0 && lastComma < 0) return "plain";
  if (lastDot < 0) {
    const parts = text.split(",");
    if (parts[parts.length - 1].length === 3 && groupsOk(parts)) return "thousands";
  }
  const decimalIsComma = lastComma > lastDot;
  const sep = decimalIsComma ? "," : ".";
  const thou = decimalIsComma ? "." : ",";
  const cut = text.lastIndexOf(sep);
  const frac = text.slice(cut + 1);
  const head = text.slice(0, cut).split(thou).join("");
  if (!/^\d+$/.test(head)) return "";
  if (sep === "," && frac.length === 3 && !text.includes(".")) {
    return groupsOk(text.split(",")) ? "thousands" : "";
  }
  // One dot and exactly three digits (1.234, 1.000). More dots stay ambiguous.
  if (sep === "." && frac.length === 3 && !text.includes(",") && text.indexOf(".") === lastDot) return "";
  if (frac.length > 3 && !/^0+$/.test(frac.slice(2))) return "";
  if ((text.includes(".") && text.includes(",")) && !groupsOk(text.slice(0, cut).split(thou))) return "";
  if (frac.length === 1 || frac.length === 2 || (frac.length > 3 && /^0+$/.test(frac.slice(2)))) {
    return decimalIsComma ? "comma" : "dot";
  }
  if (frac.length === 3 && !text.includes(thou)) return "ambiguous";
  return "";
}

function centsFrom(text, style) {
  const kind = classifyAmount(text);
  if (!kind) return null;
  const use = style || (kind === "plain" ? "dot" : kind);
  if (use === "ambiguous" || use === "refuse") return null;
  if (kind === "thousands") {
    const digits = text.split(",").join("");
    const cents = Number(digits) * 100;
    return Number.isSafeInteger(cents) ? cents : null;
  }
  if (kind === "ambiguous") {
    if (!style) return null;
    const digits = text.split(style === "comma" ? "." : ",").join("");
    const cents = Number(digits) * 100;
    return Number.isSafeInteger(cents) ? cents : null;
  }
  if (kind !== "plain" && kind !== use) return null;
  if (kind === "plain") {
    const cents = Number(text) * 100;
    return Number.isSafeInteger(cents) ? cents : null;
  }
  const sep = use === "comma" ? "," : ".";
  const thou = use === "comma" ? "." : ",";
  const [whole, frac = ""] = text.split(thou).join("").split(sep);
  const cents = Number(whole) * 100 + Number((frac + "00").slice(0, 2));
  return Number.isSafeInteger(cents) ? cents : null;
}

export function parseCents(raw, style) {
  const { text, negative } = stripMoney(raw);
  if (!text) return null;
  const cents = centsFrom(text, style);
  if (cents === null) return null;
  return negative ? -cents : cents;
}

function windowDays(value) {
  const parsed = Number.parseInt(value, 10);
  const days = Number.isFinite(parsed) ? parsed : WINDOW_DAYS;
  return Math.max(0, Math.min(30, days));
}

export function typedReconcileWindow(text) {
  const raw = String(text ?? "").trim();
  if (!/^\d{1,4}$/.test(raw)) return WINDOW_DAYS;
  const days = Number(raw);
  if (!Number.isInteger(days) || days < 0) return WINDOW_DAYS;
  if (days > 30) return 30;
  return days;
}

export function windowClampNote(text) {
  const raw = String(text ?? "").trim();
  if (!/^\d{1,4}$/.test(raw)) return "";
  const days = Number(raw);
  if (!Number.isInteger(days) || days <= 30) return "";
  return "The match window is 30 days. A higher number was set to 30.";
}

export function readReconcileWindow(stored) {
  if (stored == null || String(stored).trim() === "") return WINDOW_DAYS;
  return typedReconcileWindow(stored);
}

function dayNumber(value, order = "mdy") {
  const text = String(value || "").trim().replace(/,/g, " ").replace(/\s+/g, " ");
  if (!text) return null;
  let year = 0;
  let month = 0;
  let day = 0;
  let match = text.match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (match) {
    year = Number(match[1]);
    month = Number(match[2]);
    day = Number(match[3]);
  } else if (/^\d{8}(\D|$)/.test(text)) {
    year = Number(text.slice(0, 4));
    month = Number(text.slice(4, 6));
    day = Number(text.slice(6, 8));
  } else if ((match = text.match(/^(\d{1,2})[\/.](\d{1,2})[\/.](\d{2}|\d{4})$/))) {
    const first = Number(match[1]);
    const second = Number(match[2]);
    year = Number(match[3]);
    if (year < 100) year += 2000;
    if (order === "dmy") {
      day = first;
      month = second;
    } else {
      month = first;
      day = second;
    }
  } else if ((match = text.match(/^([A-Za-z]+)\s+(\d{1,2})\s+(\d{4})$/))) {
    month = MONTHS[match[1].toLowerCase()] || 0;
    day = Number(match[2]);
    year = Number(match[3]);
  } else return null;
  if (month < 1 || month > 12 || day < 1 || day > 31) return null;
  const stamp = Date.UTC(year, month - 1, day);
  if (Number.isNaN(stamp)) return null;
  const check = new Date(stamp);
  if (check.getUTCFullYear() !== year || check.getUTCMonth() + 1 !== month || check.getUTCDate() !== day) return null;
  return Math.floor(stamp / 86400000);
}

function header(name) {
  return String(name || "").trim().toLowerCase().replace(/\s+/g, " ");
}

function best(headers, ranks, skip = []) {
  let index = null;
  let score = 0;
  for (const item of headers) {
    if (skip.some((word) => item.label.includes(word))) continue;
    let rank = 0;
    for (const [word, weight] of ranks) {
      if (item.label.includes(word)) rank = Math.max(rank, weight);
    }
    if (rank > score) {
      score = rank;
      index = item.index;
    }
  }
  return index;
}

const DATE_RANK = [["transaction date", 6], ["posting date", 5], ["post date", 5], ["posted", 4], ["date", 2]];
const DESC_RANK = [["description", 6], ["memo", 5], ["payee", 5], ["narrative", 4], ["name", 3], ["details", 2]];
const AMOUNT_RANK = [["trnamt", 6], ["amount", 5], ["amt", 4], ["value", 2]];
const DEBIT_RANK = [["withdrawal", 5], ["debit", 4]];
const CREDIT_RANK = [["deposit", 5], ["credit", 4]];

function slashParts(value) {
  const match = String(value || "").trim().match(/^(\d{1,2})[\/.](\d{1,2})[\/.](\d{2}|\d{4})$/);
  if (!match) return null;
  return { a: Number(match[1]), b: Number(match[2]) };
}

function dateOrder(values) {
  let dmy = false;
  let mdy = false;
  let ambiguous = false;
  for (const value of values) {
    const parts = slashParts(value);
    if (!parts) continue;
    if (parts.a > 12 && parts.b <= 12) dmy = true;
    else if (parts.b > 12 && parts.a <= 12) mdy = true;
    else if (parts.a !== parts.b && parts.a <= 12 && parts.b <= 12) ambiguous = true;
  }
  if (dmy && mdy) return "refuse";
  if (dmy) return "dmy";
  if (mdy) return "mdy";
  if (ambiguous) return "refuse";
  return "mdy";
}

function amountStyle(values) {
  let dot = false;
  let comma = false;
  let ambiguous = false;
  for (const value of values) {
    const kind = classifyAmount(stripMoney(value).text);
    if (kind === "dot") dot = true;
    else if (kind === "comma") comma = true;
    else if (kind === "ambiguous") ambiguous = true;
  }
  if (dot && comma) return "refuse";
  if (comma) return "comma";
  if (dot) return "dot";
  if (ambiguous) return "refuse";
  return "dot";
}

function isoFrom(value, order = "mdy") {
  const day = dayNumber(value, order);
  if (day === null) return "";
  const date = new Date(day * 86400000);
  const month = String(date.getUTCMonth() + 1).padStart(2, "0");
  const dom = String(date.getUTCDate()).padStart(2, "0");
  return `${date.getUTCFullYear()}-${month}-${dom}`;
}

function makeRow(date, description, cents, index, order = "mdy") {
  const iso = isoFrom(date, order);
  if (!iso || cents === null || cents === undefined) return null;
  return {
    index,
    date: iso,
    description: String(description || "").replace(/\s+/g, " ").trim(),
    amount_cents: cents,
  };
}

function delimiterOf(sample) {
  const text = String(sample || "");
  const first = text.split(/\r?\n/)[0] || "";
  const marks = [",", ";", "\t"];
  const counts = marks.map((sep) => (first.match(sep === "\t" ? /\t/g : new RegExp(sep === "," ? "," : ";", "g")) || []).length);
  const top = maxOf(counts);
  if (!top) return ",";
  const tied = marks.filter((sep, index) => counts[index] === top);
  if (tied.length === 1) return tied[0];
  let best = tied[0];
  let score = -1;
  for (const sep of tied) {
    let points = 0;
    for (const row of splitCsv(text, sep)) {
      const dates = row.filter((cell) => dayNumber(cell) !== null || dayNumber(cell, "dmy") !== null).length;
      const money = row.filter((cell) => parseCents(cell) !== null && /\d/.test(String(cell || ""))).length;
      if (dates && money) points += dates + money;
    }
    if (points > score) {
      score = points;
      best = sep;
    }
  }
  return best;
}

function splitCsv(text, delimiter = ",") {
  const rows = [];
  let row = [];
  let cell = "";
  let quote = false;
  for (let i = 0; i < text.length; i += 1) {
    const ch = text[i];
    if (quote) {
      if (ch === '"') {
        if (text[i + 1] === '"') {
          cell += '"';
          i += 1;
        } else quote = false;
      } else cell += ch;
    } else if (ch === '"') quote = true;
    else if (ch === delimiter) {
      row.push(cell);
      cell = "";
    } else if (ch === "\n") {
      row.push(cell);
      rows.push(row);
      row = [];
      cell = "";
    } else if (ch !== "\r") cell += ch;
  }
  if (cell.length || row.length) {
    row.push(cell);
    rows.push(row);
  }
  return rows.filter((item) => item.some((value) => String(value).trim()));
}

function moneyish(value) {
  return parseCents(value) !== null && /\d/.test(String(value || ""));
}

function detectColumns(table) {
  let width = 0;
  for (const row of table) {
    const n = row.length;
    if (n > width) width = n;
  }
  const cells = (col) => table.map((row) => (col < row.length ? row[col] : ""));
  const dateScores = [];
  const moneyScores = [];
  const textScores = [];
  for (let col = 0; col < width; col += 1) {
    const vals = cells(col);
    const count = Math.max(vals.length, 1);
    dateScores.push(vals.filter((value) => dayNumber(value) !== null || dayNumber(value, "dmy") !== null).length / count);
    moneyScores.push(vals.filter((value) => moneyish(value)).length / count);
    textScores.push(vals.filter((value) => dayNumber(value) === null && dayNumber(value, "dmy") === null && !moneyish(value) && String(value).trim()).length / count);
  }
  const dateMax = maxOf(dateScores);
  const dateAt = dateMax >= 0.5 ? dateScores.indexOf(dateMax) : null;
  const moneyCols = moneyScores.map((score, index) => (score >= 0.5 && index !== dateAt ? index : -1)).filter((index) => index >= 0);
  const negatives = (col) => cells(col).filter((value) => (parseCents(value) || 0) < 0).length;
  const amountAt = moneyCols.length ? moneyCols.slice().sort((a, b) => negatives(b) - negatives(a) || a - b)[0] : null;
  const textCols = [...Array(width).keys()].filter((index) => index !== dateAt && index !== amountAt);
  const descAt = textCols.length ? textCols.slice().sort((a, b) => textScores[b] - textScores[a])[0] : null;
  return { dateAt, descAt, amountAt };
}

function readCsv(text) {
  const sample = String(text || "").replace(/^\uFEFF/, "").trim();
  if (!sample) return { rows: [], error: "" };
  const table = splitCsv(sample, delimiterOf(sample));
  if (!table.length) return { rows: [], error: "" };
  const headers = table[0].map((cell, index) => ({ label: header(cell), index }));
  let dateAt = best(headers, DATE_RANK, ["balance"]);
  let descAt = best(headers, DESC_RANK);
  let amountAt = best(headers, AMOUNT_RANK, ["balance", "bal", "debit", "credit", "withdrawal", "deposit"]);
  let debitAt = best(headers, DEBIT_RANK);
  const creditAt = best(headers, CREDIT_RANK, ["description"]);
  let start = 1;
  if (dateAt === null || (amountAt === null && debitAt === null && creditAt === null)) {
    const found = detectColumns(table);
    dateAt = found.dateAt;
    descAt = found.descAt;
    amountAt = found.amountAt;
    debitAt = null;
    const first = dateAt !== null && dateAt < table[0].length ? table[0][dateAt] : "";
    start = dayNumber(first) !== null || dayNumber(first, "dmy") !== null ? 0 : 1;
  }
  const body = table.slice(start);
  const column = (index) => body.map((row) => (index === null || index === undefined || index >= row.length ? "" : row[index]));
  const order = dateAt === null ? "mdy" : dateOrder(column(dateAt));
  const moneyColumns = [amountAt, debitAt, creditAt].filter((index) => index !== null && index !== undefined);
  const style = amountStyle(moneyColumns.flatMap((index) => column(index)));
  if (order === "refuse" || style === "refuse") return { rows: [], error: BANK_REFUSE };
  const rows = [];
  for (const raw of body) {
    const cell = (index) => (index === null || index === undefined || index >= raw.length ? "" : raw[index]);
    let cents = amountAt === null ? null : parseCents(cell(amountAt), style);
    if (cents === null && debitAt !== null) {
      const debit = parseCents(cell(debitAt), style);
      cents = debit === null ? null : -Math.abs(debit);
    }
    if (cents === null && creditAt !== null && start === 1) {
      const credit = parseCents(cell(creditAt), style);
      cents = credit === null ? null : Math.abs(credit);
    }
    const made = makeRow(cell(dateAt), cell(descAt), cents, rows.length, order);
    if (made) rows.push(made);
  }
  if (!rows.length) {
    const gap = bankGap(dateAt, descAt, amountAt, debitAt, creditAt);
    if (gap) return { rows: [], error: gap };
  }
  return { rows, error: "" };
}

function bankGap(dateAt, descAt, amountAt, debitAt, creditAt) {
  const missing = [];
  if (dateAt == null) missing.push("a date");
  if (amountAt == null && debitAt == null && creditAt == null) missing.push("an amount");
  if (descAt == null) missing.push("a description");
  if (!missing.length) return "";
  if (missing.length === 1) return `This file is missing ${missing[0]}.`;
  const last = missing.pop();
  return `This file is missing ${missing.join(", ")} and ${last}.`;
}

export function parseCsv(text) {
  return readCsv(text).rows;
}

export function parseOfx(text) {
  const chunks = String(text || "").split(/<STMTTRN>/i).slice(1);
  const rows = [];
  for (const chunk of chunks) {
    const found = {};
    for (const match of chunk.matchAll(/<(DTPOSTED|TRNAMT|NAME|MEMO)>([^<\r\n]*)/gi)) {
      found[match[1].toUpperCase()] = match[2].trim();
    }
    const made = makeRow(found.DTPOSTED || "", `${found.NAME || ""} ${found.MEMO || ""}`, parseCents(found.TRNAMT || ""), rows.length);
    if (made) rows.push(made);
  }
  return rows;
}

export function readBank(text) {
  const sample = String(text || "");
  if (/<OFX|<STMTTRN/i.test(sample)) return { rows: parseOfx(sample), error: "" };
  return readCsv(sample);
}

export function parseBank(text) {
  return readBank(text).rows;
}

function paid(bill) {
  return String((bill && bill.status) || "").toLowerCase().startsWith("paid");
}

function billDate(bill) {
  const paidOn = String((bill && bill.paid_date) || "").trim();
  if (paidOn) return paidOn.slice(0, 10);
  return String((bill && bill.due_date) || "").slice(0, 10);
}

function vendorOf(bill) {
  return String(bill.vendor || bill.payee || bill.vendor_name || "");
}

function invoiceOf(bill) {
  return String(bill.invoice_number || bill.invoice || "").trim();
}

export function unpaidFitNotes(bills, rows) {
  const notes = [];
  const seen = new Set();
  for (const row of rows || []) {
    const cents = Number(row && row.amount_cents);
    if (!Number.isFinite(cents)) continue;
    const amount = Math.abs(Math.trunc(cents));
    for (const bill of bills || []) {
      if (!bill || paid(bill) || amountOf(bill) !== amount) continue;
      if (!payeeHit(bill, row.description)) continue;
      const invoice = invoiceOf(bill) || vendorOf(bill) || "This bill";
      const key = `${invoice}|${amount}`;
      if (seen.has(key)) continue;
      seen.add(key);
      notes.push(`${invoice} is not marked Paid, so this bank row stays unmatched until that payment is marked Paid.`);
    }
  }
  return notes.join(" ");
}

export function payeeHit(bill, description) {
  const desc = String(description || "").toLowerCase();
  const invoice = invoiceOf(bill).toLowerCase();
  if (invoice && desc.includes(invoice)) return true;
  const words = vendorOf(bill).toLowerCase().match(/[a-z0-9]{4,}/g) || [];
  return words.some((word) => desc.includes(word));
}

function close(left, right, span) {
  const a = dayNumber(left);
  const b = dayNumber(right);
  if (a === null || b === null) return false;
  return Math.abs(a - b) <= span;
}

function billId(bill, fallback) {
  return String(bill.id || bill.invoice_number || bill.invoice || "").trim() || `bill-${fallback}`;
}

function amountOf(bill) {
  if (bill && String(bill.kind || "") === "lcai") return null;
  const cents = Number(bill.amount_cents);
  if (!Number.isFinite(cents)) return null;
  return Math.abs(Math.trunc(cents));
}

export function matchRows(bills, rows, span = WINDOW_DAYS) {
  const prepared = (rows || []).map((row, index) => ({ ...row, index: Number.isFinite(row.index) ? row.index : index }));
  const eligible = [];
  (bills || []).forEach((bill, index) => {
    if (!bill || !paid(bill)) return;
    const cents = amountOf(bill);
    if (cents === null || !billDate(bill)) return;
    eligible.push({ index, bill, cents });
  });
  const spanDays = windowDays(span);
  const candidates = prepared.filter((row) => Number.isFinite(row.amount_cents));
  const outflows = candidates.some((row) => row.amount_cents < 0)
    ? candidates.filter((row) => row.amount_cents < 0)
    : candidates;
  const pairs = [];
  for (const item of eligible) {
    const id = billId(item.bill, item.index);
    for (const row of outflows) {
      if (Math.abs(row.amount_cents) !== item.cents) continue;
      if (!close(billDate(item.bill), row.date, spanDays)) continue;
      pairs.push({ bill_id: id, bill: item.bill, row, hit: payeeHit(item.bill, row.description) });
    }
  }
  const byBill = new Map();
  const byRow = new Map();
  for (const pair of pairs) {
    if (!byBill.has(pair.bill_id)) byBill.set(pair.bill_id, []);
    byBill.get(pair.bill_id).push(pair);
    if (!byRow.has(pair.row.index)) byRow.set(pair.row.index, []);
    byRow.get(pair.row.index).push(pair.bill_id);
  }
  const matches = [];
  const askPairs = [];
  for (const [id, found] of byBill) {
    const rowIds = [];
    for (const pair of found) {
      if (!rowIds.includes(pair.row.index)) rowIds.push(pair.row.index);
    }
    const unique = rowIds.length === 1 && (byRow.get(rowIds[0]) || []).length === 1;
    if (unique) {
      const pair = found[0];
      matches.push({
        bill_id: id,
        invoice: invoiceOf(pair.bill),
        vendor: vendorOf(pair.bill),
        row_index: pair.row.index,
        date: pair.row.date,
        description: pair.row.description,
        amount_cents: amountOf(pair.bill),
        bank_cents: pair.row.amount_cents,
        level: pair.hit ? "likely" : "suggested",
      });
    } else askPairs.push(...found);
  }
  const asks = groupAsks(askPairs);
  const matchedRows = new Set(matches.map((item) => item.row_index));
  const askedRows = new Set(asks.flatMap((ask) => ask.row_indexes));
  const signed = prepared.filter((row) => Number.isFinite(row.amount_cents));
  const hasOutflow = signed.some((row) => row.amount_cents < 0);
  const deposits = signed
    .filter((row) => hasOutflow && row.amount_cents > 0 && !matchedRows.has(row.index) && !askedRows.has(row.index))
    .map((row) => ({ index: row.index, date: row.date, description: row.description, amount_cents: row.amount_cents }));
  const depositIds = new Set(deposits.map((row) => row.index));
  const unmatchedRows = signed
    .filter((row) => !matchedRows.has(row.index) && !askedRows.has(row.index) && !depositIds.has(row.index) && (row.amount_cents < 0 || !hasOutflow))
    .map((row) => ({ index: row.index, date: row.date, description: row.description, amount_cents: row.amount_cents }));
  const matchedBills = new Set(matches.map((item) => item.bill_id));
  const askedBills = new Set(asks.flatMap((ask) => ask.bill_ids));
  const unmatchedBills = eligible
    .filter((item) => {
      const id = billId(item.bill, item.index);
      return !matchedBills.has(id) && !askedBills.has(id);
    })
    .map((item) => ({
      bill_id: billId(item.bill, item.index),
      invoice: invoiceOf(item.bill),
      vendor: vendorOf(item.bill),
      amount_cents: item.cents,
      date: billDate(item.bill),
    }));
  const difference = unmatchedRows.reduce((sum, row) => sum + row.amount_cents, 0);
  return {
    matches,
    asks,
    unmatched_rows: unmatchedRows,
    unmatched_bills: unmatchedBills,
    deposits,
    difference_cents: difference,
    needs_ai: needsAi(unmatchedRows, unmatchedBills),
  };
}

function groupAsks(pairs) {
  if (!pairs.length) return [];
  const parent = new Map();
  function find(node) {
    if (!parent.has(node)) parent.set(node, node);
    let cursor = node;
    while (parent.get(cursor) !== cursor) {
      parent.set(cursor, parent.get(parent.get(cursor)));
      cursor = parent.get(cursor);
    }
    return cursor;
  }
  function union(left, right) {
    const ra = find(left);
    const rb = find(right);
    if (ra !== rb) parent.set(rb, ra);
  }
  for (const pair of pairs) union(`b:${pair.bill_id}`, `r:${pair.row.index}`);
  const groups = new Map();
  for (const pair of pairs) {
    const root = find(`b:${pair.bill_id}`);
    if (!groups.has(root)) groups.set(root, { bills: new Map(), rows: new Map() });
    const bucket = groups.get(root);
    bucket.bills.set(pair.bill_id, pair.bill);
    bucket.rows.set(pair.row.index, pair.row);
  }
  return [...groups.values()].map((bucket) => {
    const bills = [...bucket.bills.entries()].map(([id, bill]) => ({
      bill_id: id,
      invoice: invoiceOf(bill),
      vendor: vendorOf(bill),
      amount_cents: amountOf(bill),
    }));
    const rows = [...bucket.rows.entries()].map(([index, row]) => ({
      index,
      date: row.date,
      description: row.description,
      amount_cents: row.amount_cents,
    }));
    return {
      bill_ids: bills.map((bill) => bill.bill_id),
      bills,
      row_indexes: rows.map((row) => row.index),
      rows,
    };
  });
}

function needsAi(rows, bills) {
  return rows.some((row) => bills.some((bill) => payeeHit(bill, row.description)));
}

function csvCell(value) {
  const text = String(guardCell(value) ?? "");
  if (/[",\r\n]/.test(text)) return `"${text.replace(/"/g, '""')}"`;
  return text;
}

export function confirmedPayload(result, confirmedMap, pickedMap) {
  const source = result || {};
  const confirmed = (source.matches || []).filter((row) => confirmedMap && confirmedMap[`${row.bill_id}|${row.row_index}`]);
  const picked = Object.values(pickedMap || {});
  return {
    matches: [...confirmed, ...picked],
    unmatched_rows: source.unmatched_rows || [],
    deposits: source.deposits || [],
    difference_cents: Number.isFinite(source.difference_cents) ? source.difference_cents : 0,
    reconciled_count: confirmed.length + picked.length,
  };
}

export function exportCsvText(payload) {
  const lines = ["status,invoice,date,description,amount"];
  const push = (status, invoice, date, description, cents) => {
    lines.push([status, csvCell(invoice || ""), csvCell(date || ""), csvCell(description || ""), csvCell(formatCents(cents))].join(","));
  };
  for (const row of (payload && payload.matches) || []) {
    push("confirmed", row.invoice, row.date, row.description, row.bank_cents ?? row.amount_cents);
  }
  for (const row of (payload && payload.deposits) || []) {
    push("deposit", "", row.date, row.description, row.amount_cents);
  }
  for (const row of (payload && payload.unmatched_rows) || []) {
    push("unmatched", "", row.date, row.description, row.amount_cents);
  }
  push("difference", "", "", "", payload && payload.difference_cents);
  return lines.join("\r\n");
}

export function wipeRows(rows) {
  for (const row of rows || []) {
    row.description = "";
    row.date = "";
    row.amount_cents = 0;
  }
  if (rows) rows.length = 0;
}
