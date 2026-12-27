/** A dropped file becomes a draft. The model may suggest fields. Code keeps a value only when that value is in the file text. */

import { keep } from "./program.js?v=20261225-13";

export const WATCH_MS = 30000;
export const FILL_IN = "Please fill in";
export const FOLDER_LINE = "This browser can't watch a folder. Choose files or take a photo.";
export const WATCH_LINE = "Betty looks in this folder about every 30 seconds while this company is open.";
export const NOT_A_BILL = "This is not a bill.";
export const VENDOR_WARN = "A vendor's pay site or account changed.";
export const PAY_ASK = "This number may be a customer number, not a bank account.";
export const NONE_SAVED = "None is saved yet.";
export const FILE_NOT_KEPT = "This file was not kept.";
export const FIELD_KEYS = keep(["vendor", "invoice", "date", "due", "amount"]);
const FILE_CIPHER_MAX = 12000000;
const ISO4217 = new Set("AED AFN ALL AMD AOA ARS AUD AWG AZN BAM BBD BDT BHD BIF BMD BND BOB BOV BRL BSD BTN BWP BYN BZD CAD CDF CHE CHF CHW CLF CLP CNY COP COU CRC CUP CVE CZK DJF DKK DOP DZD EGP ERN ETB EUR FJD FKP GBP GEL GHS GIP GMD GNF GTQ GYD HKD HNL HTG HUF IDR ILS INR IQD IRR ISK JMD JOD JPY KES KGS KHR KMF KPW KRW KWD KYD KZT LAK LBP LKR LRD LSL LYD MAD MDL MGA MKD MMK MNT MOP MRU MUR MVR MWK MXN MXV MYR MZN NAD NGN NIO NOK NPR NZD OMR PAB PEN PGK PHP PKR PLN PYG QAR RON RSD RUB RWF SAR SBD SCR SDG SEK SGD SHP SLE SOS SRD SSP STN SVC SYP SZL THB TJS TMT TND TOP TRY TTD TWD TZS UAH UGX USD USN UYI UYU UYW UZS VED VES VND VUV WST XAD XAF XAG XAU XBA XBB XBC XBD XCD XCG XDR XOF XPD XPF XPT XSU XTS XUA XXX YER ZAR ZMW ZWG".split(" "));
const MONTHS = {
  jan: 1, january: 1, feb: 2, february: 2, mar: 3, march: 3, apr: 4, april: 4, may: 5,
  jun: 6, june: 6, jul: 7, july: 7, aug: 8, august: 8, sep: 9, sept: 9, september: 9,
  oct: 10, october: 10, nov: 11, november: 11, dec: 12, december: 12,
};
const BILL_DB = "agentbetty-bills";
const BILL_STORE = "handles";

export function intakeOffer() {
  const watch = typeof globalThis.showDirectoryPicker === "function";
  return watch ? { watch: true, line: WATCH_LINE } : { watch: false, line: FOLDER_LINE };
}

export function fileSteady(prev, next) {
  if (!prev || !next) return false;
  return Number(prev.size) === Number(next.size) && Number(prev.mtime) === Number(next.mtime);
}

export async function contentHash(bytes) {
  const raw = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes || []);
  const copy = new Uint8Array(raw.byteLength);
  copy.set(raw);
  const digest = await crypto.subtle.digest("SHA-256", copy);
  return [...new Uint8Array(digest)].map((byte) => byte.toString(16).padStart(2, "0")).join("");
}

function billsDb() {
  return new Promise((resolve, reject) => {
    if (!globalThis.indexedDB) {
      reject(new Error("no store"));
      return;
    }
    const request = indexedDB.open(BILL_DB, 1);
    request.onupgradeneeded = () => request.result.createObjectStore(BILL_STORE);
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

export function saveIntakeHandle(handle) {
  return billsDb().then((db) => new Promise((resolve, reject) => {
    const tx = db.transaction(BILL_STORE, "readwrite");
    tx.objectStore(BILL_STORE).put(handle, "folder");
    tx.oncomplete = () => { db.close(); resolve(); };
    tx.onerror = () => reject(tx.error);
  }));
}

export function loadIntakeHandle() {
  return billsDb().then((db) => new Promise((resolve, reject) => {
    const tx = db.transaction(BILL_STORE, "readonly");
    const request = tx.objectStore(BILL_STORE).get("folder");
    request.onsuccess = () => { db.close(); resolve(request.result || null); };
    request.onerror = () => reject(request.error);
  }));
}

function bounded(hay, needle) {
  const text = String(hay || "");
  const want = String(needle || "");
  if (!want) return false;
  let from = 0;
  while (from <= text.length) {
    const at = text.indexOf(want, from);
    if (at < 0) return false;
    const before = at === 0 ? "" : text[at - 1];
    const after = text[at + want.length] || "";
    if (!/[a-z0-9]/i.test(before) && !/[a-z0-9]/i.test(after)) return true;
    from = at + 1;
  }
  return false;
}

function amountToken(hay, needle) {
  const flat = String(hay || "").replace(/[$,\s]/g, "");
  let from = 0;
  while (from <= flat.length) {
    const at = flat.indexOf(needle, from);
    if (at < 0) return false;
    const before = at === 0 ? "" : flat[at - 1];
    const after = flat[at + needle.length] || "";
    const leftOk = !/[0-9]/.test(before);
    const rightOk = !/[0-9./-]/.test(after);
    if (leftOk && rightOk) return true;
    from = at + 1;
  }
  return false;
}

export function valueInText(value, text) {
  const raw = String(value || "").trim();
  if (!raw) return false;
  const hay = String(text || "");
  const money = raw.replace(/[$,\s]/g, "");
  if (/^\d+(\.\d{2})?$/.test(money)) return amountToken(hay, money);
  return bounded(hay.toLowerCase(), raw.toLowerCase());
}

function eachMatch(re, text) {
  const flags = re.flags.includes("g") ? re.flags : `${re.flags}g`;
  return [...String(text || "").matchAll(new RegExp(re.source, flags))];
}

function centsOfToken(token) {
  if (token.includes(".") && token.includes(",")) {
    const decAt = Math.max(token.lastIndexOf("."), token.lastIndexOf(","));
    const frac = token.slice(decAt + 1);
    const whole = token.slice(0, decAt);
    if (frac.length !== 2 || !/^\d+$/.test(frac)) return null;
    const thou = token[decAt] === "." ? "," : ".";
    const groups = whole.split(thou);
    if (!groups.length || groups.some((part) => !/^\d+$/.test(part))) return null;
    if (groups[0].length < 1 || groups[0].length > 3) return null;
    if (groups.slice(1).some((part) => part.length !== 3)) return null;
    return { cents: Number(groups.join("")) * 100 + Number(frac), style: token[decAt] === "." ? "us" : "eu" };
  }
  if ((token.match(/\./g) || []).length + (token.match(/,/g) || []).length !== 1) return null;
  const sep = token.includes(".") ? "." : ",";
  const [left, right] = token.split(sep);
  if (!/^\d+$/.test(left) || !/^\d+$/.test(right) || !left) return null;
  if (right.length === 2) return { cents: Number(left) * 100 + Number(right), style: sep === "." ? "us" : "eu" };
  if (right.length === 3 && left.length >= 1 && left.length <= 3) return { cents: Number(left + right) * 100, style: "group" };
  return null;
}

function edgeMark(side, fromEnd) {
  if (!side) return "";
  if (fromEnd) {
    const code = /(?<![A-Za-z])([A-Za-z]{3})$/.exec(side);
    if (code && code[1] === code[1].toUpperCase()) return code[1];
    return side[side.length - 1];
  }
  const code = /^([A-Za-z]{3})(?![A-Za-z])/.exec(side);
  if (code && code[1] === code[1].toUpperCase()) return code[1];
  return side[0];
}

function lettersOnDollar(text, at) {
  let left = at;
  while (left > 0 && /[A-Za-z]/.test(text[left - 1])) left -= 1;
  let right = at + 1;
  while (right < text.length && /[A-Za-z]/.test(text[right])) right += 1;
  return text.slice(left, at) + text.slice(at + 1, right);
}

function otherDollar(letters) {
  const token = String(letters || "").toUpperCase();
  return !!token && token !== "US" && token !== "USD";
}

function gluedDollar(text, start, end) {
  const before = text.slice(0, start).replace(/ +$/, "");
  if (before.endsWith("$")) {
    const letters = lettersOnDollar(text, before.length - 1);
    return letters ? `${letters}$` : "$";
  }
  const afterRaw = text.slice(end);
  const after = afterRaw.replace(/^ +/, "");
  if (after.startsWith("$")) {
    const letters = lettersOnDollar(text, end + (afterRaw.length - after.length));
    return letters ? `$${letters}` : "$";
  }
  return "";
}

function currencyMark(text, start, end) {
  const glued = gluedDollar(text, start, end);
  if (glued) return otherDollar(glued.replace(/\$/g, "")) ? glued : "$";
  const before = text.slice(0, start).replace(/ +$/, "");
  const after = text.slice(end).replace(/^ +/, "");
  for (const mark of [edgeMark(before, true), edgeMark(after, false)]) {
    if (mark === "$" || mark === "USD") return mark;
    if (/^[A-Z]{3}$/.test(mark) && ISO4217.has(mark)) return mark;
    if (mark.length === 1 && mark.charCodeAt(0) > 127) return mark;
  }
  return "";
}

function oneAmount(text, token, start, end) {
  const parsed = centsOfToken(token);
  if (!parsed) return null;
  const mark = currencyMark(text, start, end);
  if (mark === "$" || mark === "USD") return { unit: "usd", cents: parsed.cents, at: start };
  if (mark.length === 3 || mark) return { unit: "other", at: start };
  if (parsed.style === "us") return { unit: "usd", cents: parsed.cents, at: start };
  if (parsed.style === "eu") return { unit: "other", at: start };
  return null;
}

function lcaiSpans(text) {
  return eachMatch(/\b(?:\d+(?:\.\d+)?)\s*LCAI\b/i, text).map((match) => [match.index, match.index + match[0].length]);
}

function overlaps(span, spans) {
  return spans.some(([left, right]) => !(span[1] <= left || span[0] >= right));
}

function amountsIn(text) {
  const raw = String(text || "");
  const spans = lcaiSpans(raw);
  const found = [];
  for (const match of eachMatch(/\b(?:\d+(?:\.\d+)?)\s*LCAI\b/i, raw)) {
    found.push({ unit: "lcai", at: match.index });
  }
  for (const match of eachMatch(/(?<!\d)(\d{1,3}(?:[.,]\d{3})+(?:[.,]\d{2})|\d{1,3}(?:[.,]\d{3})+|\d+[.,]\d{2})(?!\d)/, raw)) {
    const token = match[1];
    const at = match.index + match[0].indexOf(token);
    const end = at + token.length;
    if (overlaps([at, end], spans)) continue;
    const item = oneAmount(raw, token, at, end);
    if (item) found.push(item);
  }
  found.sort((a, b) => a.at - b.at);
  return found;
}

function bareAmount(line) {
  if (/^(?:\d+(?:\.\d+)?)\s*LCAI$/i.test(line.trim())) return { unit: "lcai" };
  const money = /^\$?\s*(\d{1,3}(?:,\d{3})+|\d+)\.(\d{2})$/.exec(line.trim());
  if (!money) return null;
  return { unit: "usd", cents: Number(money[1].replace(/,/g, "")) * 100 + Number(money[2]) };
}

function touchedOtherDollar(text) {
  const raw = String(text || "");
  for (let at = 0; at < raw.length; at += 1) {
    if (raw[at] === "$" && otherDollar(lettersOnDollar(raw, at))) return at;
  }
  return -1;
}

function looseSign(text) {
  const raw = String(text || "");
  for (let i = 0; i < raw.length; i += 1) {
    if (raw.charCodeAt(i) <= 127) continue;
    const prev = i ? raw[i - 1] : " ";
    const next = i + 1 < raw.length ? raw[i + 1] : " ";
    if (/[A-Za-z]/.test(prev) || /[A-Za-z]/.test(next)) continue;
    return true;
  }
  return false;
}

function namesOtherCurrency(text) {
  for (const match of eachMatch(/(?<![A-Za-z])([A-Z]{3})(?![A-Za-z])/, text)) {
    if (match[1] !== "USD" && ISO4217.has(match[1])) return true;
  }
  if (touchedOtherDollar(text) >= 0) return true;
  return looseSign(text);
}

function readTotal(text) {
  const labelled = [];
  const bare = [];
  let badLine = false;
  const labelRe = /(?:grand\s+total|amount\s+due|balance\s+due|total\s+due|^total)\b/i;
  for (const rawLine of String(text || "").split(/\n/)) {
    const line = rawLine.split(/\s+/).filter(Boolean).join(" ");
    if (!line) continue;
    const label = labelRe.exec(line);
    if (label) {
      const amounts = amountsIn(line.slice(label.index + label[0].length));
      if (amounts.length > 1) badLine = true;
      else if (amounts.length === 1) labelled.push(amounts[0]);
      continue;
    }
    const only = bareAmount(line);
    if (only) bare.push(only);
  }
  if (badLine || labelled.length > 1 || (!labelled.length && bare.length > 1)) {
    return { ok: false, amount: null, mixed: false, ask: false };
  }
  let chosen = labelled[0] || (bare.length === 1 ? bare[0] : null);
  const amounts = amountsIn(text);
  const foreign = amounts.filter((item) => item.unit === "other");
  const dollars = amounts.filter((item) => item.unit === "usd");
  if (namesOtherCurrency(text)) return { ok: true, amount: { unit: "other" }, mixed: false, ask: true };
  if (!chosen) {
    if (foreign.length === 1 && !dollars.length) chosen = foreign[0];
    else if (foreign.length > 1 && !dollars.length) return { ok: false, amount: null, mixed: true, ask: true };
    else if (dollars.length === 1 && !foreign.length) chosen = dollars[0];
    else if (foreign.length) return { ok: false, amount: null, mixed: true, ask: true };
  }
  if (chosen && chosen.unit === "other") return { ok: true, amount: chosen, mixed: false, ask: true };
  if (chosen && foreign.length) return { ok: false, amount: null, mixed: true, ask: true };
  if (!chosen) return { ok: true, amount: null, mixed: false, ask: false };
  const units = new Set(amounts.map((item) => item.unit));
  if (units.size > 1) return { ok: false, amount: chosen, mixed: true, ask: false };
  return { ok: true, amount: chosen, mixed: false, ask: false };
}

function lastMoney(line) {
  const spans = lcaiSpans(line);
  const found = eachMatch(/\$?\s*(\d{1,3}(?:,\d{3})+|\d+)\.(\d{2})\b/, line)
    .filter((match) => !overlaps([match.index, match.index + match[0].length], spans));
  if (!found.length) return null;
  const match = found[found.length - 1];
  return Number(match[1].replace(/,/g, "")) * 100 + Number(match[2]);
}

function lineItemCents(text) {
  const items = [];
  const skip = /\b(?:subtotal|total|amount due|balance due|grand total|tax|sales tax|shipping|freight|discount|invoice|date|from|vendor|supplier|account|routing|usdot|dot|po\b|purchase order)\b/i;
  for (const raw of String(text || "").split(/\n/)) {
    const line = raw.trim();
    if (!line || skip.test(line) || amountsIn(line).some((item) => item.unit === "other")) continue;
    if (line.includes("|")) {
      const cells = line.split("|").map((cell) => cell.trim()).filter(Boolean);
      if (cells.length < 2) continue;
      const amount = lastMoney(cells[cells.length - 1]);
      if (amount === null) continue;
      if (["item", "description", "qty", "amount"].includes(cells[0].toLowerCase())) continue;
      items.push(amount);
      continue;
    }
    const amount = lastMoney(line);
    if (amount === null) continue;
    const desc = line.replace(/\$?\s*(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2}\b/g, "").replace(/^[\s:-]+|[\s:-]+$/g, "");
    if (desc.length < 2) continue;
    items.push(amount);
  }
  if (!items.length) {
    const prose = /(\d+(?:\.\d+)?)\s+[A-Za-z].{0,40}?\bat\s+\$?\s*(\d{1,3}(?:,\d{3})+|\d+)\.(\d{2})/i.exec(String(text || ""));
    if (prose) items.push(Math.round(Number(prose[1]) * (Number(prose[2].replace(/,/g, "")) * 100 + Number(prose[3]))));
  }
  return items;
}

function labeledCents(text) {
  const out = {};
  const labeled = [
    ["total", /(?:grand\s+total|amount\s+due|balance\s+due|total\s+due|^total)\b/i],
    ["subtotal", /\bsubtotal\b/i],
    ["tax", /\b(?:sales\s+tax|tax)\b/i],
    ["shipping", /\b(?:shipping|freight)\b/i],
    ["discount", /\bdiscount\b/i],
  ];
  for (const line of String(text || "").split(/\n/)) {
    if (amountsIn(line).some((item) => item.unit === "other")) continue;
    const amount = lastMoney(line);
    if (amount === null) continue;
    for (const [key, pattern] of labeled) {
      if (pattern.test(line)) {
        out[key] = amount;
        break;
      }
    }
  }
  return out;
}

function partsFit(text, stated) {
  const labels = labeledCents(text);
  const items = lineItemCents(text);
  const tax = labels.tax || 0;
  const shipping = labels.shipping || 0;
  const discount = labels.discount || 0;
  let expected = stated;
  if (labels.subtotal !== undefined) expected = labels.subtotal + tax + shipping - discount;
  else if (items.length) expected = items.reduce((sum, item) => sum + item, 0) + tax + shipping - discount;
  if (expected !== stated) return false;
  if (labels.subtotal !== undefined && items.length) {
    const sum = items.reduce((total, item) => total + item, 0);
    if (sum !== labels.subtotal) return false;
  }
  return true;
}

export function payableCents(text) {
  const total = readTotal(text);
  if (!total.ok || total.ask || total.mixed || !total.amount || total.amount.unit !== "usd") return null;
  if (!Number.isInteger(total.amount.cents) || !partsFit(text, total.amount.cents)) return null;
  return total.amount.cents;
}

function moneyCents(amount) {
  const raw = String(amount ?? "").trim().replace(/[$\s]/g, "");
  if (!/^\d{1,7}(\.\d{2})?$/.test(raw) && !/^\d{1,3}(,\d{3})+(\.\d{2})?$/.test(raw)) return null;
  return amountCents(raw);
}

function ymd(year, month, day) {
  if (year < 2000 || year > 2100 || month < 1 || month > 12 || day < 1 || day > 31) return "";
  const leap = year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0);
  const mdays = [0, 31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  if (day > mdays[month]) return "";
  return `${year}-${String(month).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
}

function addIsoDays(iso, days) {
  const year = Number(iso.slice(0, 4));
  const month = Number(iso.slice(5, 7));
  const day = Number(iso.slice(8, 10));
  const next = new Date(Date.UTC(year, month - 1, day) + days * 86400000);
  return ymd(next.getUTCFullYear(), next.getUTCMonth() + 1, next.getUTCDate());
}

function readingsOf(token, order) {
  const text = String(token || "").trim().replace(/\./g, "");
  let match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(text);
  if (match) {
    const iso = ymd(Number(match[1]), Number(match[2]), Number(match[3]));
    return iso ? [iso] : [];
  }
  match = /^(\d{1,2})\/(\d{1,2})\/(\d{2}|\d{4})$/.exec(text);
  if (match) {
    let year = Number(match[3]);
    if (year < 100) year += 2000;
    const first = Number(match[1]);
    const second = Number(match[2]);
    const monthFirst = ymd(year, first, second);
    const dayFirst = ymd(year, second, first);
    if (first > 12 && second <= 12) return dayFirst ? [dayFirst] : [];
    if (second > 12 && first <= 12) return monthFirst ? [monthFirst] : [];
    if (order === "dmy") return dayFirst ? [dayFirst] : [];
    if (order === "mdy") return monthFirst ? [monthFirst] : [];
    const both = [];
    if (monthFirst) both.push(monthFirst);
    if (dayFirst && dayFirst !== monthFirst) both.push(dayFirst);
    return both;
  }
  match = /^([A-Za-z]+)\s+(\d{1,2}),?\s+(\d{4})$/.exec(text);
  if (match) {
    const month = MONTHS[match[1].toLowerCase()];
    const iso = month ? ymd(Number(match[3]), month, Number(match[2])) : "";
    return iso ? [iso] : [];
  }
  match = /^(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})$/.exec(text);
  if (match) {
    const month = MONTHS[match[2].toLowerCase()];
    const iso = month ? ymd(Number(match[3]), month, Number(match[1])) : "";
    return iso ? [iso] : [];
  }
  return [];
}

const DATE_TOKEN = /(\d{4}-\d{2}-\d{2}|\d{1,2}\/\d{1,2}\/\d{2,4}|[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4}|\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})/;

function settledOrder(text) {
  let dayFirst = false;
  let monthFirst = false;
  for (const match of eachMatch(DATE_TOKEN, text)) {
    const parts = /^(\d{1,2})\/(\d{1,2})\/(\d{2}|\d{4})$/.exec(match[1]);
    if (!parts) continue;
    const first = Number(parts[1]);
    const second = Number(parts[2]);
    if (first > 12 && second <= 12) dayFirst = true;
    if (second > 12 && first <= 12) monthFirst = true;
  }
  if (dayFirst === monthFirst) return "";
  return dayFirst ? "dmy" : "mdy";
}

function oneReading(value, order) {
  const raw = String(value || "").trim();
  const direct = readingsOf(raw, order);
  if (direct.length === 1) return direct[0];
  if (direct.length > 1) return "";
  const found = [];
  for (const match of eachMatch(DATE_TOKEN, raw)) {
    const readings = readingsOf(match[1], order);
    if (readings.length !== 1) return "";
    found.push(readings[0]);
  }
  const uniq = [...new Set(found)];
  return uniq.length === 1 ? uniq[0] : "";
}

function keptDate(value, line, text, otherLine, order) {
  const src = String(line || "").trim();
  if (!src || !String(text || "").includes(src)) return "";
  if (String(otherLine || "").trim() && src === String(otherLine || "").trim()) return "";
  const fromValue = oneReading(value, order);
  const fromLine = oneReading(src, order);
  if (!fromValue || fromValue !== fromLine) return "";
  return fromValue;
}

function findDates(line, order) {
  const names = Object.keys(MONTHS).sort((a, b) => b.length - a.length).join("|");
  const patterns = [
    /\d{4}-\d{2}-\d{2}/y,
    /\d{1,2}\/\d{1,2}\/\d{2,4}/y,
    new RegExp(`\\b(?:${names})\\b\\s+\\d{1,2},?\\s+\\d{4}`, "iy"),
    new RegExp(`\\d{1,2}\\s+\\b(?:${names})\\b\\s+\\d{4}`, "iy"),
  ];
  const found = [];
  const text = String(line || "");
  let at = 0;
  while (at < text.length) {
    let hit = "";
    for (const pattern of patterns) {
      pattern.lastIndex = at;
      const match = pattern.exec(text);
      if (match && match.index === at) {
        hit = match[0];
        break;
      }
    }
    if (!hit) {
      at += 1;
      continue;
    }
    const readings = readingsOf(hit, order);
    if (readings.length > 1) return null;
    if (readings.length === 1) found.push(readings[0]);
    at += hit.length;
  }
  return found;
}

function datesOnLine(line, order) {
  return findDates(line, order);
}

function pairOnLine(dateValue, dueValue, line, text, order) {
  const src = String(line || "").trim();
  if (!src || !String(text || "").includes(src)) return null;
  const found = datesOnLine(src, order);
  if (!found || found.length !== 2 || found[0] === found[1]) return null;
  const earlier = found[0] < found[1] ? found[0] : found[1];
  const later = found[0] < found[1] ? found[1] : found[0];
  if (oneReading(dateValue, order) !== earlier || oneReading(dueValue, order) !== later) return null;
  return { date: earlier, due: later };
}

function workedDue(text, invoiceIso) {
  const net = /\bNet\s+(15|30|45|60)\b/i.exec(String(text || ""));
  if (net) return { iso: addIsoDays(invoiceIso, Number(net[1])), note: `Worked out from Net ${net[1]}.` };
  if (/\bDue on receipt\b/i.test(String(text || ""))) return { iso: invoiceIso, note: "Worked out from Due on receipt." };
  return null;
}

const IBAN_OK = /^[A-Z]{2}\d{2}[A-Z0-9]{11,30}$/;

function ibansIn(text) {
  const raw = String(text || "");
  const out = [];
  for (const hit of raw.match(/[A-Za-z]{2}\d{2}(?:[ \-][A-Za-z0-9]{1,4}){3,10}/g) || []) {
    const compact = hit.replace(/[^A-Za-z0-9]/g, "").toUpperCase();
    if (IBAN_OK.test(compact) && !out.includes(compact)) out.push(compact);
  }
  for (const token of raw.match(/[A-Za-z0-9]{15,34}/g) || []) {
    const compact = token.toUpperCase();
    if (IBAN_OK.test(compact) && !out.includes(compact)) out.push(compact);
  }
  return out;
}

function parseSuffixRules(text) {
  const exact = new Set();
  const wild = new Set();
  const exceptions = new Set();
  for (const raw of String(text || "").split("\n")) {
    const line = raw.split("//", 1)[0].trim().toLowerCase().replace(/^\.+|\.+$/g, "");
    if (!line || line.includes(" ")) continue;
    if (line.startsWith("!")) {
      const name = line.slice(1).replace(/^\.+|\.+$/g, "");
      if (name) exceptions.add(name);
    } else if (line.startsWith("*.")) {
      const name = line.slice(2).replace(/^\.+|\.+$/g, "");
      if (name && !name.includes("*")) wild.add(name);
    } else if (!line.includes("*")) exact.add(line);
  }
  return { exact, wild, exceptions };
}

async function readSuffixList() {
  const url = new URL("../../lists/public_suffix_list.dat", import.meta.url);
  if (url.protocol === "file:") {
    const { readFile } = await import("node:fs/promises");
    return readFile(url, "utf8");
  }
  const response = await fetch("/lists/public_suffix_list.dat");
  if (!response.ok) throw new Error("The suffix list did not load.");
  return response.text();
}

let suffixRules = null;
let suffixLoad = null;

export async function ensureSuffixRules() {
  if (suffixRules) return suffixRules;
  if (!suffixLoad) {
    suffixLoad = readSuffixList().then((text) => {
      suffixRules = parseSuffixRules(text);
      suffixLoad = null;
      return suffixRules;
    }).catch(() => {
      suffixLoad = null;
      suffixRules = null;
      return null;
    });
  }
  return suffixLoad;
}

function lastLabelReal(label) {
  if (!suffixRules) return false;
  const name = String(label || "").toLowerCase();
  return suffixRules.exact.has(name) || suffixRules.wild.has(name);
}

function publicSuffix(labels) {
  if (!suffixRules) return labels.slice(-1);
  const exceptions = [];
  const normals = [];
  for (let index = 0; index < labels.length; index += 1) {
    const name = labels.slice(index).join(".");
    if (suffixRules.exceptions.has(name)) exceptions.push(labels.slice(index));
    if (suffixRules.exact.has(name)) normals.push(labels.slice(index));
    if (index > 0 && suffixRules.wild.has(name)) normals.push(labels.slice(index - 1));
  }
  if (exceptions.length) {
    const chosen = exceptions.reduce((best, item) => (item.length > best.length ? item : best));
    return chosen.slice(1);
  }
  if (!normals.length) return labels.slice(-1);
  return normals.reduce((best, item) => (item.length > best.length ? item : best));
}

export function registrableHost(host) {
  const name = String(host || "").trim().toLowerCase().replace(/\.+$/g, "");
  if (!name || name.includes("..") || name.split(".").some((part) => !part)) return "";
  if (/^\d{1,3}(?:\.\d{1,3}){3}$/.test(name) || name.includes(":")) return name;
  const labels = name.split(".");
  if (labels.length === 1) {
    if (suffixRules && (suffixRules.exact.has(name) || suffixRules.wild.has(name))) return "";
    return name;
  }
  const suffix = publicSuffix(labels);
  if (!suffix.length || suffix.length >= labels.length) return "";
  return labels.slice(-(suffix.length + 1)).join(".");
}

function siteHost(value) {
  let host = String(value || "").trim().toLowerCase();
  host = host.replace(/^[a-z][a-z0-9+.-]*:\/\//, "");
  host = host.split("/")[0].split("?")[0].split("#")[0];
  if (host.includes("@")) host = host.split("@").pop();
  host = host.split(":")[0];
  if (host.startsWith("www.")) host = host.slice(4);
  return host.replace(/\.+$/g, "");
}

function idDisplay(line) {
  const text = String(line || "");
  let pos = 0;
  while (pos < text.length && /\s/.test(text[pos])) pos += 1;
  const parts = [];
  let seenDigit = false;
  const token = /[A-Za-z0-9._-]+/y;
  while (pos < text.length) {
    token.lastIndex = pos;
    const found = token.exec(text);
    if (!found) break;
    const word = found[0];
    const hasDigit = /\d/.test(word);
    if (seenDigit && !hasDigit) break;
    parts.push(word);
    seenDigit = seenDigit || hasDigit;
    pos = token.lastIndex;
    const spaceAt = pos;
    while (pos < text.length && /\s/.test(text[pos])) pos += 1;
    token.lastIndex = pos;
    const next = token.exec(text);
    if (!next) break;
    if (seenDigit && !/\d/.test(next[0])) break;
    parts.push(text.slice(spaceAt, pos));
  }
  const display = parts.join("").replace(/^[ ._-]+|[ ._-]+$/g, "");
  if (!display) return "";
  if (!seenDigit && (/\s/.test(display) || !/[._-]/.test(display))) return "";
  return display;
}

function invoiceLabelSpans(text) {
  const spans = [];
  const re = /(?<![A-Za-z0-9])(?:invoice|inv|bill|rechnung)(?![A-Za-z0-9])\s*(?:number|no\.?|#)?\s*[:#.]?\s*([^\n\r]*)/gi;
  for (const match of text.matchAll(re)) {
    const head = match[1] || "";
    const id = idDisplay(head);
    const stripped = head.trimStart();
    if (!id || !stripped.startsWith(id)) continue;
    const headStart = (match.index || 0) + match[0].length - head.length;
    const idStart = headStart + (head.length - stripped.length);
    if (idStart > (match.index || 0)) spans.push([match.index || 0, idStart]);
  }
  return spans;
}

function hostPieces(token) {
  const pieces = [];
  const re = /[\p{L}\p{N}][\p{L}\p{N}-]*/gu;
  let prev = 0;
  for (const match of token.matchAll(re)) {
    const at = match.index || 0;
    pieces.push({
      text: match[0],
      start: at,
      end: at + match[0].length,
      spaced: pieces.length > 0 && /\s/.test(token.slice(prev, at)),
    });
    prev = at + match[0].length;
  }
  return pieces;
}

function hostsIn(text) {
  const raw = String(text || "");
  const spans = invoiceLabelSpans(raw);
  const found = [];
  const seen = new Set();
  const re = /[\p{L}\p{N}][\p{L}\p{N}-]*(?:\s*\.\s*[\p{L}\p{N}][\p{L}\p{N}-]*)+/gu;
  for (const match of raw.matchAll(re)) {
    const token = match[0];
    const at = match.index || 0;
    const pieces = hostPieces(token);
    let endIndex = -1;
    if (suffixRules) {
      for (let i = 1; i < pieces.length; i += 1) {
        if (lastLabelReal(pieces[i].text)) endIndex = i;
      }
    } else if (pieces.length > 1) {
      endIndex = pieces.length - 1;
    }
    if (endIndex < 1) continue;
    const kept = pieces.slice(0, endIndex + 1);
    const start = at + kept[0].start;
    const end = at + kept[endIndex].end;
    if (spans.some((span) => start < span[1] && end > span[0])) continue;
    const shown = raw.slice(start, end);
    const host = siteHost(kept.map((piece) => piece.text).join("."));
    if (!host.includes(".") || /^\d+(?:\.\d+)+$/.test(host)) continue;
    const site = suffixRules ? registrableHost(host) : host;
    if (suffixRules && !site) continue;
    const spaced = !!(suffixRules && kept.some((piece, index) => index > 0 && piece.spaced));
    const key = `${spaced ? "s" : "w"}:${shown}`;
    if (seen.has(key)) continue;
    seen.add(key);
    found.push({ shown, host, site, spaced });
  }
  return found;
}

function savedIds(vendor) {
  const source = vendor || {};
  const out = [];
  for (const key of ["account", "account_number", "routing", "bank_account", "iban"]) {
    const id = String(source[key] || "").replace(/[^A-Za-z0-9]/g, "").toUpperCase();
    if (id && !out.includes(id)) out.push(id);
  }
  return out;
}

function firstSavedHost(vendor) {
  const source = vendor || {};
  for (const key of ["pay_site", "website", "site"]) {
    const raw = String(source[key] || "").trim();
    const host = siteHost(raw);
    if (host) return { raw, host };
  }
  return null;
}

function savedHosts(vendor) {
  const source = vendor || {};
  const out = [];
  for (const key of ["pay_site", "website", "site"]) {
    const raw = String(source[key] || "").trim();
    const host = siteHost(raw);
    const site = registrableHost(host);
    if (!host || !site || out.some((item) => item.site === site)) continue;
    out.push({ raw, host, site });
  }
  return out;
}

function digitsOf(value) {
  return String(value || "").replace(/\D/g, "");
}

function savedAccountDigits(vendor) {
  const source = vendor || {};
  const out = [];
  for (const key of ["account", "account_number", "routing", "bank_account"]) {
    const digits = digitsOf(source[key]);
    if (digits.length >= 6 && digits.length <= 17 && !out.includes(digits)) out.push(digits);
  }
  return out;
}

function knownNumberDigits(vendor) {
  const set = new Set(savedAccountDigits(vendor));
  const source = vendor || {};
  for (const key of ["phone", "postal", "postcode", "zip"]) {
    const digits = digitsOf(source[key]);
    if (digits.length >= 5) set.add(digits);
  }
  return set;
}

function phoneLengths(vendor) {
  const lengths = new Set([10]);
  const source = vendor || {};
  for (const key of ["phone", "postal", "postcode", "zip"]) {
    const digits = digitsOf(source[key]);
    if (digits.length >= 5) lengths.add(digits.length);
  }
  return lengths;
}

function bareNumbers(text) {
  let raw = String(text || "");
  raw = raw.replace(/[A-Za-z]{2}\d{2}(?:[ \-][A-Za-z0-9]{1,4}){3,10}/g, " ");
  raw = raw.replace(/[A-Za-z0-9]{15,34}/g, (token) => (IBAN_OK.test(token.toUpperCase()) ? " " : token));
  raw = raw.replace(/\d{4}-\d{2}-\d{2}/g, " ");
  raw = raw.replace(/\d{1,2}\/\d{1,2}\/\d{2,4}/g, " ");
  raw = raw.replace(/(?<!\d)(?:\d{1,3}(?:[.,]\d{3})+(?:[.,]\d{2})|\d{1,3}(?:[.,]\d{3})+|\d+[.,]\d{2})(?!\d)/g, " ");
  const out = [];
  const seen = new Set();
  for (const run of raw.match(/\(?\d[\d\s().+-]*\d\)?/g) || []) {
    const shown = run.trim();
    const digits = shown.replace(/\D/g, "");
    if (digits.length < 6 || digits.length > 17 || seen.has(digits)) continue;
    seen.add(digits);
    out.push({ digits, shown });
  }
  return out;
}

function paySentence(found, saved) {
  if (!saved) return `This bill says ${found}. ${NONE_SAVED}`;
  return `This bill says ${found}. Saved for this vendor: ${saved}.`;
}

export function paymentNotes(text, vendor) {
  const savedAcc = savedIds(vendor);
  const savedDigits = savedAccountDigits(vendor);
  const known = knownNumberDigits(vendor);
  const lengths = phoneLengths(vendor);
  const hostRows = savedHosts(vendor);
  const lines = [];
  const quiet = [];
  let warn = false;
  let ask = false;
  let note = "";
  const asks = [];
  for (const iban of ibansIn(text)) {
    if (savedAcc.includes(iban)) continue;
    warn = true;
    lines.push(paySentence(iban, savedAcc[0] || ""));
  }
  for (const item of hostsIn(text)) {
    if (!suffixRules) {
      const savedWhole = firstSavedHost(vendor);
      if (savedWhole && savedWhole.host === item.host) continue;
      if (!savedWhole) {
        note = NONE_SAVED;
        continue;
      }
      warn = true;
      lines.push(paySentence(item.shown, savedWhole.raw));
      continue;
    }
    if (item.site && hostRows.some((row) => row.site === item.site)) continue;
    if (!hostRows.length) {
      note = NONE_SAVED;
      continue;
    }
    if (item.spaced) {
      quiet.push(`${item.shown} isn't saved for this vendor. It may be a web address. Don't pay to it unless you know it.`);
      continue;
    }
    warn = true;
    lines.push(paySentence(item.shown, hostRows[0].raw));
  }
  for (const number of bareNumbers(text)) {
    if (known.has(number.digits)) continue;
    if (savedDigits.some((item) => item.length === number.digits.length)) {
      warn = true;
      lines.push(paySentence(number.shown, savedDigits.find((item) => item.length === number.digits.length) || savedDigits[0]));
      continue;
    }
    if (lengths.has(number.digits.length)) {
      quiet.push(`${number.shown} isn't saved for this vendor. It may be a phone number. Don't pay to it unless you know it.`);
      continue;
    }
    ask = true;
    asks.push(`${number.digits} may be a customer number, not a bank account.`);
  }
  if (warn && note === NONE_SAVED) note = "";
  if (quiet.length) note = [note, ...quiet].filter(Boolean).join(" ");
  if (warn) ask = false;
  return { warn, ask, line: lines.join(" "), askLine: ask ? asks.join(" ") : "", note };
}

export function oneReadSentence(text) {
  const raw = String(text || "").replace(/\s+/g, " ").trim();
  if (!raw || raw === "The request failed.") return "The paper could not be read.";
  const stop = raw.search(/[.!?](\s|$)/);
  const line = stop >= 0 ? raw.slice(0, stop + 1) : raw;
  return line.slice(0, 240);
}

export function intakeFilePlan(size) {
  const bytes = Number(size);
  if (!Number.isFinite(bytes) || bytes < 1) return { keep: false, line: FILE_NOT_KEPT };
  const dataUrl = Math.ceil(bytes / 3) * 4 + 48;
  const sealed = Math.ceil((dataUrl + 180 + 16) / 3) * 4;
  if (sealed > FILE_CIPHER_MAX) return { keep: false, line: FILE_NOT_KEPT };
  return { keep: true, line: "" };
}

function paperHasAmount(text) {
  const hay = String(text || "");
  return /(?:^|[^0-9])\$\s?\d{1,7}(?:[.,]\d{2})?(?!\d)/.test(hay) || /(?:^|[^0-9])\d{1,7}[.,]\d{2}(?!\d)/.test(hay);
}

function paperHasInvoice(text) {
  return /\b(?:invoice|inv|bill)\b[^0-9]{0,16}[A-Za-z0-9-]{0,16}\d/i.test(String(text || ""));
}

export function paymentDiffers(text, vendor) {
  return paymentNotes(text, vendor).warn;
}

export function applyRead(guess, text) {
  const source = String(text || "");
  const incoming = guess && typeof guess === "object" ? guess : {};
  const read = {
    vendor: "", invoice: "", date: "", due: "", amount: "",
    gaps: [], vendorWarn: false, payAsk: false, payLine: "", payAskLine: "", payNote: "",
    dueWorked: false, dueNote: "",
    drawer: false, status: "Draft",
  };
  for (const key of ["vendor", "invoice"]) {
    const value = String(incoming[key] ?? "").trim().slice(0, 120);
    if (value && valueInText(value, source)) read[key] = value;
    else read.gaps.push(key);
  }
  const want = moneyCents(incoming.amount);
  const found = payableCents(source);
  if (want !== null && found !== null && want === found) read.amount = String(incoming.amount ?? "").trim().slice(0, 120);
  else read.gaps.push("amount");
  const order = settledOrder(source);
  const dateLine = incoming.date_line || incoming.dateLine || "";
  const dueLine = incoming.due_line || incoming.dueLine || "";
  const sameLine = String(dateLine || "").trim() && String(dateLine).trim() === String(dueLine || "").trim();
  const pair = sameLine ? pairOnLine(incoming.date, incoming.due, dateLine, source, order) : null;
  let dateIso = pair ? pair.date : keptDate(incoming.date, dateLine, source, "", order);
  let dueIso = pair ? pair.due : keptDate(incoming.due, dueLine, source, dateLine, order);
  if (dateIso) read.date = dateIso;
  else read.gaps.push("date");
  if (!dueIso && dateIso) {
    const worked = workedDue(source, dateIso);
    if (worked) {
      dueIso = worked.iso;
      read.dueWorked = true;
      read.dueNote = worked.note;
    }
  }
  if (dueIso) read.due = dueIso;
  else read.gaps.push("due");
  const notes = paymentNotes(source, incoming.vendorRecord);
  read.vendorWarn = notes.warn;
  read.payAsk = notes.ask;
  read.payLine = notes.line;
  read.payAskLine = notes.askLine;
  read.payNote = notes.note;
  read.drawer = !paperHasAmount(source) && !paperHasInvoice(source);
  return read;
}

export async function planIntake({ guess, text, failed, vendors }) {
  await ensureSuffixRules();
  if (failed) {
    const read = applyRead({}, "");
    read.drawer = false;
    read.gaps = FIELD_KEYS.slice();
    return { kind: "draft", read, gaps: read.gaps };
  }
  const read = applyRead(guess, text);
  const vendor = matchVendor(read.vendor, vendors);
  const notes = paymentNotes(String(text || ""), vendor);
  read.vendorWarn = notes.warn;
  read.payAsk = notes.ask;
  read.payLine = notes.line;
  read.payAskLine = notes.askLine;
  read.payNote = notes.note;
  read.vendorId = vendor ? vendor.id : "";
  if (read.drawer) return { kind: "drawer", read, gaps: read.gaps };
  return { kind: "draft", read, gaps: read.gaps };
}

export function readGuess(text) {
  const raw = String(text || "");
  const start = raw.indexOf("{");
  const end = raw.lastIndexOf("}");
  if (start < 0 || end <= start) return {};
  try {
    const parsed = JSON.parse(raw.slice(start, end + 1));
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) return {};
    const out = {};
    for (const key of FIELD_KEYS.concat(["date_line", "due_line"])) {
      if (parsed[key] !== undefined && parsed[key] !== null) out[key] = String(parsed[key]).slice(0, 220);
    }
    return out;
  } catch {
    return {};
  }
}

export function amountCents(amount) {
  const raw = String(amount || "").trim().replace(/[$\s]/g, "");
  if (!/^\d{1,7}(\.\d{2})?$/.test(raw) && !/^\d{1,3}(,\d{3})+(\.\d{2})?$/.test(raw)) return 0;
  const money = raw.replace(/,/g, "");
  const [dollars, cents] = money.split(".");
  return (Number(dollars) * 100) + Number((cents || "00").padEnd(2, "0").slice(0, 2));
}

export function matchVendor(name, vendors) {
  const want = String(name || "").trim().toLowerCase();
  if (!want) return null;
  return (vendors || []).find((row) => String((row && row.legal_name) || "").trim().toLowerCase() === want) || null;
}

export function modelFee(models, modelId) {
  const row = (models || []).find((item) => item && item.id === modelId);
  if (!row || row.fee === undefined || row.fee === null || row.fee === "") return null;
  const fee = Number(row.fee);
  return Number.isFinite(fee) ? fee : null;
}

export function costPerFile(models, modelId) {
  const fee = modelFee(models, modelId);
  if (fee === null) return "The price is on the model list.";
  return `${fee} LCAI per file`;
}

export function jobsThatFit(spent, cap, fee) {
  const used = Number(spent);
  const limit = Number(cap);
  const each = Number(fee);
  if (!Number.isFinite(used) || !Number.isFinite(limit) || !Number.isFinite(each) || each <= 0) return 0;
  if (used >= limit) return 0;
  return Math.floor((limit - used) / each);
}

export function nextFiles(items, room) {
  const out = [];
  let left = Number(room);
  if (!Number.isFinite(left)) left = 0;
  for (const item of items || []) {
    if (!item || !item.steady || item.taken) continue;
    if (left < 1) break;
    out.push(item.hash);
    left -= 1;
  }
  return out;
}

export function drawerTapTarget(drawers, current) {
  const rows = drawers || [];
  const id = String(current || "");
  if (id && rows.some((row) => row && row.id === id)) return id;
  if (rows.length === 1 && rows[0] && rows[0].id) return rows[0].id;
  return "";
}
