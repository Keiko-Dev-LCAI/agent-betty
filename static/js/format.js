const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const MONTHS_LONG = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

export function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[ch]));
}

/** User-written text: escaped, and isolated so a right-to-left name cannot pull the next amount across. */
export function userText(value) {
  return `<bdi dir="auto">${esc(value)}</bdi>`;
}

export function todayYMD(zone = "America/New_York") {
  const named = String(zone || "").trim();
  const options = { year: "numeric", month: "2-digit", day: "2-digit" };
  if (named) options.timeZone = named;
  let parts;
  try {
    parts = new Intl.DateTimeFormat("en-US", options).formatToParts(new Date());
  } catch {
    parts = new Intl.DateTimeFormat("en-US", { year: "numeric", month: "2-digit", day: "2-digit" }).formatToParts(new Date());
  }
  const pick = (type) => parts.find((part) => part.type === type).value;
  return `${pick("year")}-${pick("month")}-${pick("day")}`;
}

export function ymdParts(value) {
  if (!value || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return null;
  const [year, month, day] = value.split("-").map(Number);
  if (month < 1 || month > 12 || day < 1 || day > 31) return null;
  return { year, month, day };
}

export function ymdToDay(value) {
  const parts = ymdParts(value);
  if (!parts) return null;
  return Math.floor(Date.UTC(parts.year, parts.month - 1, parts.day) / 86400000);
}

export function addDays(value, count) {
  const parts = ymdParts(value);
  if (!parts) return "";
  const stamp = Date.UTC(parts.year, parts.month - 1, parts.day) + count * 86400000;
  const date = new Date(stamp);
  const month = String(date.getUTCMonth() + 1).padStart(2, "0");
  const day = String(date.getUTCDate()).padStart(2, "0");
  return `${date.getUTCFullYear()}-${month}-${day}`;
}

export function formatLong(value) {
  const parts = ymdParts(value);
  if (!parts) return "";
  return `${MONTHS[parts.month - 1]} ${parts.day}, ${parts.year}`;
}

export function formatMonth(value) {
  const parts = ymdParts(value);
  if (!parts) return "";
  return `${MONTHS_LONG[parts.month - 1]} ${parts.year}`;
}

function groupsOk(groups) {
  if (!groups.length || !/^\d+$/.test(groups[0]) || groups[0].length < 1 || groups[0].length > 3) return false;
  return groups.slice(1).every((part) => /^\d+$/.test(part) && part.length === 3);
}

function joinCents(whole, frac) {
  if (!/^\d+$/.test(whole) || whole.length > 12) return null;
  const cents = Number(whole) * 100 + Number((frac + "00").slice(0, 2));
  return Number.isSafeInteger(cents) ? cents : null;
}

// One or two digits at the end are the cents. A longer tail counts only when it is zeros.
// A comma and exactly three digits are thousands. A dot and exactly three digits is not an amount.
function centDigits(frac) {
  if (frac.length === 1 || frac.length === 2) return frac;
  if (frac.length > 2 && /^0+$/.test(frac.slice(2))) return frac.slice(0, 2);
  return "";
}

function strictCents(raw) {
  const hasDot = raw.includes(".");
  const hasComma = raw.includes(",");
  if (hasDot && hasComma) {
    const decAt = Math.max(raw.lastIndexOf("."), raw.lastIndexOf(","));
    const frac = centDigits(raw.slice(decAt + 1));
    const whole = raw.slice(0, decAt);
    if (!frac) return null;
    const thou = raw[decAt] === "." ? "," : ".";
    if (!whole.includes(thou)) return null;
    const groups = whole.split(thou);
    if (!groupsOk(groups)) return null;
    return joinCents(groups.join(""), frac);
  }
  if (!hasDot && !hasComma) return joinCents(raw, "");
  const sep = hasDot ? "." : ",";
  const parts = raw.split(sep);
  const last = parts[parts.length - 1];
  const groups = parts.slice(0, -1);
  // Thousands first, including 1,000. One dot and three digits is not cents.
  if (sep === "," && last.length === 3 && groupsOk(parts)) return joinCents(parts.join(""), "");
  if (sep === "." && last.length === 3 && parts.length === 2) return null;
  const frac = centDigits(last);
  if (frac) {
    if (groups.length === 1) return /^\d+$/.test(groups[0]) ? joinCents(groups[0], frac) : null;
    if (!groupsOk(groups)) return null;
    return joinCents(groups.join(""), frac);
  }
  if (parts.length > 2 && groupsOk(parts)) return joinCents(parts.join(""), "");
  return null;
}

export function parseCents(text) {
  let raw = String(text ?? "").trim().replace(/\busd\b/ig, "").replace(/[$\s]/g, "");
  let negative = false;
  if (raw.startsWith("(") && raw.endsWith(")")) {
    negative = true;
    raw = raw.slice(1, -1);
  }
  if (raw.startsWith("-")) {
    negative = true;
    raw = raw.slice(1);
  } else if (raw.startsWith("+")) {
    raw = raw.slice(1);
  }
  if (!/^\d+(?:[.,]\d+)*$/.test(raw)) return null;
  const cents = strictCents(raw);
  if (cents === null) return null;
  return negative ? -cents : cents;
}

export function dollarCents(bill) {
  if (bill && String(bill.kind || "") === "lcai") return 0;
  const cents = Number(bill && bill.amount_cents);
  if (!Number.isFinite(cents)) return 0;
  return Math.trunc(cents);
}

export function billMoney(bill) {
  if (bill && String(bill.kind || "") === "lcai") {
    const text = String(bill.lcai || "").trim();
    return text ? `${text} LCAI` : "LCAI";
  }
  return formatCents(bill && bill.amount_cents);
}

export const UNREAD_AMOUNT = "Betty could not read the amount on the page";

export function amountWasRead(value) {
  if (value === null || value === undefined || value === false || value === true) return false;
  if (typeof value === "string" && value.trim() === "") return false;
  return true;
}

export function formatCents(cents) {
  const value = Number(cents) || 0;
  const negative = value < 0;
  const abs = Math.abs(value);
  const dollars = Math.floor(abs / 100).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  const change = String(abs % 100).padStart(2, "0");
  return `${negative ? "-$" : "$"}${dollars}.${change}`;
}

export function daysBetween(earlier, later) {
  const a = ymdToDay(earlier);
  const b = ymdToDay(later);
  if (a === null || b === null) return null;
  return b - a;
}

export function shortWallet(wallet) {
  const text = String(wallet || "");
  if (text.length < 12) return text;
  return `${text.slice(0, 6)}…${text.slice(-4)}`;
}

export function safeExportName(name) {
  const cleaned = String(name || "").replace(/[^A-Za-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 48);
  return cleaned || "business";
}

export function exportFileName(business, kind, day) {
  const safeKind = kind === "vendors" ? "vendors" : kind === "log" ? "log" : "bills";
  const safeDay = /^\d{4}-\d{2}-\d{2}$/.test(String(day || "")) ? day : "day";
  return `${safeExportName(business)}-${safeKind}-${safeDay}`;
}

export function last4(value) {
  const digits = String(value || "").replace(/\W/g, "");
  if (!digits) return "";
  return digits.slice(-4);
}

export function pinIsWeak(pin) {
  const text = String(pin || "");
  if (!/^\d{4,12}$/.test(text)) return true;
  if (new Set(text).size === 1) return true;
  if (text.length === 4 && (text.startsWith("19") || text.startsWith("20"))) return true;
  const steps = [];
  for (let i = 0; i < text.length - 1; i += 1) steps.push(Number(text[i + 1]) - Number(text[i]));
  if (steps.length && (steps.every((step) => step === 1) || steps.every((step) => step === -1))) return true;
  return false;
}

export function excelSerial(value) {
  const day = ymdToDay(value);
  if (day === null) return null;
  const epoch = Math.floor(Date.UTC(1899, 11, 30) / 86400000);
  return day - epoch;
}

export const MADE_UP = "Demo: use made-up details only.";

let madeUpUsed = false;

export function resetMadeUpLine() {
  madeUpUsed = false;
}

export function madeUpLine(s) {
  if (!s || !s.config || s.config.mode !== "demo") return "";
  if (madeUpUsed) return "";
  madeUpUsed = true;
  return `<p class="fine" data-made-up>${esc(MADE_UP)}</p>`;
}

export function hostOf(value) {
  const raw = String(value || "").trim();
  if (!raw || raw.includes("\\") || /[\u0000-\u001f\u007f]/.test(raw)) return "";
  const text = /^[a-z][a-z0-9+.-]*:\/\//i.test(raw) ? raw : `https://${raw}`;
  let parsed;
  try {
    parsed = new URL(text);
  } catch {
    return "";
  }
  let host = String(parsed.hostname || "").toLowerCase().replace(/\.$/, "");
  if (host.startsWith("www.")) host = host.slice(4);
  return host;
}
