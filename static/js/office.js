import { keep } from "./program.js?v=20261225-13";
import { INFLATE_MAX, MAP_BATCH, TOO_BIG, ZIP_ENTRIES, fileTooBig, freshZipBudget, noteZipEntry, rangeTooBig, zipEntryAllowed } from "./sheetread.js?v=20261225-13";

export const SHEET_KINDS = keep(["inventory", "price_list", "sales_detail", "sales_summary", "vendor_directory", "contact_list", "purchase_orders", "other"]);
export const ROLES = keep(["item_name", "item_code", "quantity_on_hand", "quantity_on_order", "reorder_point", "location", "unit_cost", "unit_price", "supplier", "expected_date", "sale_date", "period", "quantity_sold", "sale_amount", "customer", "vendor_name", "website", "account_number", "contact_name", "contact_role", "phone", "email", "address", "terms", "notes", "other"]);
export const ROLE_LABELS = keep({
  item_name: "Item name",
  item_code: "Item code",
  quantity_on_hand: "On hand",
  quantity_on_order: "On order",
  reorder_point: "Reorder at",
  location: "Location",
  unit_cost: "Our cost",
  unit_price: "Price",
  supplier: "Supplier",
  expected_date: "Expected date",
  sale_date: "Sale date",
  period: "Period",
  quantity_sold: "Quantity sold",
  sale_amount: "Sale amount",
  customer: "Customer",
  vendor_name: "Vendor",
  website: "Website",
  account_number: "Account number",
  contact_name: "Contact name",
  contact_role: "Contact role",
  phone: "Phone",
  email: "Email",
  address: "Address",
  terms: "Terms",
  notes: "Notes",
  other: "Other",
});
export const LOCK_MESSAGE = "That file is open on another computer. Try again in a minute.";

const QTY = new Set(["quantity_on_hand", "quantity_on_order", "reorder_point", "quantity_sold"]);
const DATE = new Set(["expected_date", "sale_date"]);
const MONEY = new Set(["unit_cost", "unit_price", "sale_amount"]);
const DB_NAME = "agentbetty-office";
const STORE = "kv";

function textOf(value) {
  return String(value ?? "").trim();
}

export function isEmail(value) {
  return /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(textOf(value));
}

export function isUrl(value) {
  const text = textOf(value);
  if (!text || text.includes(" ") || text.includes("@")) return false;
  return /^(https?:\/\/)?[a-z0-9][a-z0-9.-]*\.[a-z]{2,}([/:?#].*)?$/i.test(text);
}

export function isPhone(value) {
  const text = textOf(value);
  if (!text || /[A-Za-z]/.test(text)) return false;
  if (!/[\s().+/-]/.test(text) && !text.startsWith("+")) return false;
  const digits = text.replace(/\D/g, "");
  return digits.length >= 7 && digits.length <= 15;
}

export function isDate(value) {
  const text = textOf(value);
  return /^\d{4}-\d{1,2}-\d{1,2}$/.test(text) || /^\d{1,2}[/-]\d{1,2}[/-]\d{2,4}$/.test(text) || /^[A-Za-z]{3,9}\.?\s+\d{1,2},?\s+\d{2,4}$/.test(text);
}

export function isMoney(value) {
  const text = textOf(value);
  return /^[-(]?\$\s?\d{1,3}(?:,\d{3})*(?:\.\d{2})\)?$/.test(text) || /^\d{1,3}(?:,\d{3})*\.\d{2}$/.test(text) || /^\d{4,}\.\d{2}$/.test(text);
}

export function isNumber(value) {
  const text = textOf(value);
  return /^[-(]?\$?\s?\d{1,3}(?:,\d{3})*(?:\.\d+)?\)?$/.test(text) || /^\d{4,}(?:\.\d+)?$/.test(text);
}

export function parseNumber(value) {
  const text = textOf(value);
  if (!text || !isNumber(text)) return null;
  const neg = text.startsWith("(") || text.startsWith("-");
  const cleaned = text.replace(/[$,()]/g, "").replace(/-/g, "");
  const number = Number(cleaned);
  if (!Number.isFinite(number)) return null;
  return neg ? -number : number;
}

export function accountShaped(value) {
  const text = textOf(value);
  if (!text) return false;
  if (isEmail(text) || isUrl(text) || isPhone(text) || isDate(text) || isMoney(text)) return false;
  if (/^-?\d{1,7}(?:\.\d+)?$/.test(text.replace(/,/g, ""))) return false;
  const digits = text.replace(/\D/g, "");
  if (digits.length >= 8) return true;
  if (/[A-Za-z]/.test(text) && digits.length >= 6 && /[-/]/.test(text)) return true;
  return false;
}

export function maskAccount(value) {
  const text = textOf(value);
  const compact = text.replace(/\W/g, "");
  const tail = (compact || text).slice(-4);
  return tail ? `****${tail}` : "****";
}

export function maskCell(value, force = false) {
  const text = textOf(value);
  if (!text) return "";
  if (force || accountShaped(text)) return maskAccount(text);
  return text;
}

const ROLE_NAMES = new Set(["item_name", "item_code", "quantity_on_hand", "quantity_on_order", "reorder_point", "location", "unit_cost", "unit_price", "supplier", "expected_date", "sale_date", "period", "quantity_sold", "sale_amount", "customer", "vendor_name", "website", "account_number", "contact_name", "contact_role", "phone", "email", "address", "terms", "notes", "other"]);
const QTY_ROLES = new Set(["quantity_on_hand", "quantity_on_order", "reorder_point", "quantity_sold"]);
const MONEY_ROLES = new Set(["unit_cost", "unit_price", "sale_amount"]);

function guessRole(value) {
  const token = textOf(value).toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "");
  if (ROLE_NAMES.has(token)) return token;
  for (const part of token.split("_")) {
    if (ROLE_NAMES.has(part)) return part;
  }
  return "";
}

function digitRun(value) {
  let best = 0;
  let run = 0;
  for (const ch of textOf(value)) {
    if (ch >= "0" && ch <= "9") {
      run += 1;
      if (run > best) best = run;
    } else if (ch === "," || ch === " " || ch === "-") {
      continue;
    } else {
      run = 0;
    }
  }
  return best;
}

export function hideValue(value, role = "") {
  const text = textOf(value);
  if (!text) return false;
  if (isEmail(text) || isUrl(text) || isPhone(text) || isDate(text) || isMoney(text)) return false;
  if (QTY_ROLES.has(role) || MONEY_ROLES.has(role)) return accountShaped(text);
  if (role && digitRun(text) >= 5) return true;
  return accountShaped(text);
}

function columnRoles(grid, roles) {
  const rows = (grid || []).slice(0, 40).map((row) => (row || []).slice(0, 40));
  const width = rows.reduce((max, row) => Math.max(max, row.length), 0);
  const found = Array(width).fill("");
  if (roles && roles.length) {
    for (const item of roles) {
      const index = Number(item && item.index);
      const role = String((item && item.role) || "");
      if (Number.isInteger(index) && index >= 0 && index < width && ROLE_NAMES.has(role)) found[index] = role;
    }
    return found;
  }
  let best = [];
  let bestScore = 0;
  for (const row of rows.slice(0, 8)) {
    const guessed = row.map((cell) => guessRole(cell));
    const score = guessed.filter(Boolean).length;
    if (score > bestScore) {
      best = guessed;
      bestScore = score;
    }
  }
  if (!bestScore) return found;
  return best.concat(Array(width).fill("")).slice(0, width);
}

export function maskGrid(grid, accountIndexes = [], roles = null) {
  const indexes = new Set((accountIndexes || []).map((index) => Number(index)));
  const kinds = columnRoles(grid, roles);
  return (grid || []).slice(0, 40).map((row) => (row || []).slice(0, 40).map((cell, index) => {
    const role = kinds[index] || "";
    return maskCell(cell, indexes.has(index) || hideValue(cell, role));
  }));
}

export function gridText(grid) {
  return (grid || []).slice(0, 40).map((row, index) => {
    const cells = (row || []).slice(0, 40).map((cell) => textOf(cell).replace(/\|/g, "/").replace(/\s+/g, " ").slice(0, 200));
    return `Row ${index + 1}: ${cells.join(" | ")}`;
  }).join("\n").slice(0, 12000);
}

function extendSameRows(grid, layout) {
  const rows = grid || [];
  let end = Number(layout.table_end) || 0;
  if (!end || end >= rows.length) return;
  const start = Number(layout.table_start) || 1;
  const sig = typeSig(rows[start - 1] || []);
  const totals = new Set(layout.total_rows || []);
  for (let number = end + 1; number <= rows.length; number += 1) {
    if (totals.has(number)) break;
    const row = rows[number - 1] || [];
    if (!row.some((cell) => textOf(cell))) break;
    if (typeSig(row) !== sig) break;
    end = number;
  }
  layout.table_end = end;
}

function mostly(values, pred) {
  const rows = values.map((value) => textOf(value)).filter(Boolean);
  if (!rows.length) return true;
  const hits = rows.filter((value) => pred(value)).length;
  const need = rows.length < 3 ? rows.length : Math.ceil(rows.length * 0.6);
  return hits >= need;
}

function asIntList(value) {
  const found = [];
  for (const item of value || []) {
    const number = Number(item);
    if (Number.isInteger(number) && number > 0 && !found.includes(number)) found.push(number);
  }
  return found;
}

function layoutOf(raw) {
  const src = raw && typeof raw === "object" ? raw : {};
  const header = Number(src.header_row) || 0;
  const start = Number(src.table_start) || 0;
  const end = Number(src.table_end) || 0;
  const periods = ["rows", "columns", "none"].includes(src.periods) ? src.periods : "none";
  return {
    header_row: header >= 0 ? header : 0,
    table_start: start > 0 ? start : (header ? header + 1 : 1),
    table_end: end > 0 ? end : 0,
    total_rows: asIntList(src.total_rows),
    subtotal_rows: asIntList(src.subtotal_rows),
    blank_rows: asIntList(src.blank_rows),
    periods,
  };
}

function dataRows(grid, layout) {
  const rows = grid || [];
  const header = Number(layout.header_row) || 0;
  const start = Number(layout.table_start) || 1;
  const end = Number(layout.table_end) || rows.length;
  const skip = new Set([...(layout.total_rows || []), ...(layout.subtotal_rows || []), ...(layout.blank_rows || [])]);
  if (header) skip.add(header);
  const found = [];
  for (let number = Math.max(1, start); number <= end; number += 1) {
    if (skip.has(number) || number > rows.length) continue;
    found.push([number, rows[number - 1] || []]);
  }
  return found;
}

function columnValues(grid, layout, index) {
  return dataRows(grid, layout).map(([, row]) => (index < row.length ? row[index] : ""));
}

function totalOk(grid, layout) {
  const totals = layout.total_rows || [];
  if (!totals.length) return true;
  const rows = grid || [];
  const data = dataRows(grid, { ...layout, total_rows: [] });
  for (const totalN of totals) {
    if (totalN < 1 || totalN > rows.length) continue;
    const above = data.filter(([number]) => number < totalN).map(([, row]) => row);
    const total = rows[totalN - 1] || [];
    const width = Math.max(total.length, ...above.map((row) => row.length), 0);
    let matched = false;
    for (let col = 0; col < width; col += 1) {
      const nums = [];
      let usable = true;
      for (const row of above) {
        const cell = col < row.length ? row[col] : "";
        if (!textOf(cell)) continue;
        const number = parseNumber(cell);
        if (number === null) {
          usable = false;
          break;
        }
        nums.push(number);
      }
      const got = parseNumber(col < total.length ? total[col] : "");
      if (usable && nums.length && got !== null && Math.abs(nums.reduce((sum, n) => sum + n, 0) - got) <= 0.05) matched = true;
    }
    if (!matched) return false;
  }
  return true;
}

function demoteTotalColumns(grid, columns, layout) {
  if (layout.periods !== "columns") return;
  const indexes = columns.filter((col) => col.role === "period").map((col) => col.index);
  if (indexes.length < 3) return;
  const data = dataRows(grid, layout);
  const scores = [];
  for (const index of indexes) {
    const others = indexes.filter((item) => item !== index);
    let checked = 0;
    let hits = 0;
    let magnitude = 0;
    for (const [, row] of data) {
      const got = parseNumber(index < row.length ? row[index] : "");
      const parts = [];
      let blank = false;
      for (const other of others) {
        const part = parseNumber(other < row.length ? row[other] : "");
        if (part === null) {
          blank = true;
          break;
        }
        parts.push(part);
      }
      if (got === null || blank) continue;
      checked += 1;
      magnitude += Math.abs(got);
      if (Math.abs(got - parts.reduce((sum, n) => sum + n, 0)) <= 0.05) hits += 1;
    }
    if (checked >= 3 && hits / checked >= 0.6 && magnitude > 0) scores.push([magnitude, index]);
  }
  if (!scores.length || scores.length === indexes.length) return;
  const lose = scores.sort((a, b) => b[0] - a[0])[0][1];
  for (const col of columns) {
    if (col.index === lose && col.role === "period") col.role = "other";
  }
}

export function checkMapping(raw, grid) {
  const src = raw && typeof raw === "object" ? raw : {};
  let kind = String(src.sheet_kind || "other");
  let sure = true;
  if (!SHEET_KINDS.includes(kind)) {
    kind = "other";
    sure = false;
  }
  const period = src.period && typeof src.period === "object" ? src.period : {};
  let grain = String(period.grain || "none");
  if (!["day", "month", "year", "none"].includes(grain)) {
    grain = "none";
    sure = false;
  }
  const layout = layoutOf(src.layout);
  const columns = [];
  const seen = new Set();
  for (const item of src.columns || []) {
    if (!item || typeof item !== "object") {
      sure = false;
      continue;
    }
    const index = Number(item.index);
    if (!Number.isInteger(index) || index < 0 || index > 39 || seen.has(index)) continue;
    let role = String(item.role || "other");
    if (!ROLES.includes(role)) {
      role = "other";
      sure = false;
    }
    seen.add(index);
    columns.push({ index, role });
  }
  const rows = grid || [];
  extendSameRows(rows, layout);
  for (const col of columns) {
    const values = columnValues(rows, layout, col.index);
    let keep = true;
    if (QTY.has(col.role)) keep = mostly(values, isNumber);
    else if (DATE.has(col.role)) keep = mostly(values, isDate);
    else if (MONEY.has(col.role)) keep = mostly(values, isMoney);
    else if (col.role === "website") keep = mostly(values, isUrl);
    else if (col.role === "email") keep = mostly(values, isEmail);
    else if (col.role === "phone") keep = mostly(values, isPhone);
    if (!keep) {
      col.role = "other";
      sure = false;
    }
  }
  demoteTotalColumns(rows, columns, layout);
  if (!totalOk(rows, layout)) {
    kind = "other";
    sure = false;
  }
  if (!layout.table_end) layout.table_end = rows.length;
  return {
    sheet_kind: kind,
    period: { grain, start: String(period.start || "").slice(0, 10), end: String(period.end || "").slice(0, 10) },
    layout,
    columns,
    sure,
  };
}

export function headerKey(cells) {
  const trimmed = [...(cells || [])];
  while (trimmed.length && !textOf(trimmed[trimmed.length - 1])) trimmed.pop();
  const text = trimmed.map((cell) => textOf(cell).toLowerCase().replace(/\s+/g, " ")).join("|");
  let a = 2166136261;
  let b = 5381;
  for (let i = 0; i < text.length; i += 1) {
    const code = text.charCodeAt(i);
    a ^= code;
    a = Math.imul(a, 16777619);
    b = Math.imul(b, 33) ^ code;
  }
  const left = (a >>> 0).toString(16).padStart(8, "0");
  const right = (b >>> 0).toString(16).padStart(8, "0");
  return left + right;
}

export function typeSig(cells) {
  const parts = (cells || []).map((cell) => {
    const text = textOf(cell);
    if (!text) return "e";
    if (isDate(text)) return "d";
    if (isMoney(text)) return "m";
    if (isNumber(text)) return "n";
    return "t";
  });
  return `no-header|${parts.join("")}`;
}

export function fingerprintFor(grid, mapping) {
  const header = Number(mapping.layout && mapping.layout.header_row) || 0;
  if (header > 0 && grid[header - 1]) return headerKey(grid[header - 1]);
  return typeSig(grid[0] || []);
}

export function mappingFromGrid(grid) {
  const roles = columnRoles(grid, null);
  const columns = [];
  roles.forEach((role, index) => {
    if (role) columns.push({ index, role });
  });
  const rows = grid || [];
  if (!columns.length) {
    return checkMapping({
      sheet_kind: "other",
      period: { grain: "none", start: "", end: "" },
      layout: { header_row: 0, table_start: 1, table_end: rows.length, periods: "none" },
      columns: [],
    }, rows);
  }
  let header = 0;
  let best = 0;
  rows.slice(0, 8).forEach((row, index) => {
    const score = (row || []).map((cell) => guessRole(cell)).filter(Boolean).length;
    if (score > best) {
      best = score;
      header = index + 1;
    }
  });
  const kind = columns.some((col) => col.role === "quantity_on_hand" || col.role === "reorder_point") ? "inventory" : "other";
  return checkMapping({
    sheet_kind: kind,
    period: { grain: "none", start: "", end: "" },
    layout: {
      header_row: header,
      table_start: header ? header + 1 : 1,
      table_end: rows.length,
      periods: "none",
    },
    columns,
  }, rows);
}

export function matchSaved(grid, maps) {
  const rows = (grid || []).slice(0, 15);
  for (let i = 0; i < rows.length; i += 1) {
    const key = headerKey(rows[i]);
    const found = (maps || []).find((map) => map.fingerprint === key && map.layout && Number(map.layout.header_row) > 0);
    if (found) return { map: found, headerRow: i + 1 };
  }
  const sig = typeSig((grid || [])[0] || []);
  const none = (maps || []).find((map) => map.fingerprint === sig && !(map.layout && Number(map.layout.header_row) > 0));
  if (none) return { map: none, headerRow: 0 };
  return null;
}

/** One step of the office map queue. Three new sheets, then Map more. A remembered header is not sent again. */
export function officeMapStep(item, maps, skipped, mapped) {
  const grid = (item && item.grid) || [];
  const again = matchSaved(grid, maps || []);
  if (again) return { action: "bind", match: again, fingerprint: "" };
  const fingerprint = headerKey(grid[0] || []);
  if ((skipped || []).some((row) => row && row.fingerprint === fingerprint)) {
    return { action: "skip", fingerprint };
  }
  if ((Number(mapped) || 0) >= MAP_BATCH) return { action: "more", fingerprint };
  return { action: "post", fingerprint };
}

export function rememberSkip(skipped, fingerprint) {
  const key = String(fingerprint || "");
  const next = (skipped || []).filter((row) => row && row.fingerprint !== key);
  if (key) next.push({ fingerprint: key });
  return next.slice(-80);
}

export function forgetSkip(skipped, fingerprints) {
  const drop = new Set((fingerprints || []).filter(Boolean));
  return (skipped || []).filter((row) => row && !drop.has(row.fingerprint));
}

function periodMeasure(grid, cols, layout) {
  const values = [];
  for (const col of cols) values.push(...columnValues(grid, layout, col.index));
  return mostly(values, isMoney) ? "sale_amount" : "quantity_sold";
}

export function applyMapping(grid, mapping, file, sheet) {
  const layout = mapping.layout || {};
  const headerRow = Number(layout.header_row) || 0;
  const columns = mapping.columns || [];
  const periodCols = columns.filter((col) => col.role === "period");
  const wide = layout.periods === "columns" && periodCols.length >= 2;
  const header = headerRow ? (grid[headerRow - 1] || []) : [];
  const measure = wide ? periodMeasure(grid, periodCols, layout) : "";
  const rows = [];
  for (const [number, line] of dataRows(grid, layout)) {
    if ((line || []).every((cell) => !textOf(cell))) continue;
    if (wide) {
      const base = { file, sheet, kind: mapping.sheet_kind, source_row: number };
      for (const col of columns) {
        if (col.role === "period" || col.role === "other") continue;
        base[col.role] = textOf(line[col.index]);
        if (col.role === "quantity_on_hand" || col.role === "sale_amount" || col.role === "quantity_sold") {
          base.cell = { row: number, col: col.index };
        }
      }
      for (const col of periodCols) {
        const raw = textOf(line[col.index]);
        if (!raw) continue;
        rows.push({
          ...base,
          period: textOf(header[col.index]),
          [measure]: raw,
          cell: { row: number, col: col.index },
        });
      }
    } else {
      const row = { file, sheet, kind: mapping.sheet_kind, source_row: number, period: "" };
      for (const col of columns) {
        if (!col.role || col.role === "other") continue;
        row[col.role] = textOf(line[col.index]);
        if (col.role === "quantity_on_hand" || col.role === "sale_amount" || col.role === "quantity_sold") {
          row.cell = { row: number, col: col.index };
        }
      }
      rows.push(row);
    }
  }
  return rows;
}

function norm(value) {
  return textOf(value).toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
}

function tokens(value) {
  return norm(value).split(" ").filter(Boolean);
}

function levenshtein(a, b) {
  if (a === b) return 0;
  const al = a.length;
  const bl = b.length;
  if (!al) return bl;
  if (!bl) return al;
  if (Math.abs(al - bl) > 2) return 3;
  let prev = new Array(bl + 1);
  let cur = new Array(bl + 1);
  for (let j = 0; j <= bl; j += 1) prev[j] = j;
  for (let i = 1; i <= al; i += 1) {
    cur[0] = i;
    let rowMin = cur[0];
    for (let j = 1; j <= bl; j += 1) {
      const cost = a.charCodeAt(i - 1) === b.charCodeAt(j - 1) ? 0 : 1;
      const val = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost);
      cur[j] = val;
      if (val < rowMin) rowMin = val;
    }
    if (rowMin > 2) return 3;
    const swap = prev;
    prev = cur;
    cur = swap;
  }
  return prev[bl];
}

function tokenScore(q, r) {
  if (q === r) return 1;
  if (q.length >= 3 && (r.includes(q) || (q.includes(r) && r.length >= 3))) return 0.86;
  if (q.length < 3 || r.length < 3) return 0;
  const distance = levenshtein(q, r);
  const limit = q.length >= 6 ? 2 : 1;
  if (distance <= limit) return distance === 1 ? 0.8 : 0.7;
  return 0;
}

export function similarity(query, blob) {
  const qt = tokens(query);
  const rt = tokens(blob);
  if (!qt.length || !rt.length) return 0;
  const scores = [];
  for (const q of qt) {
    let best = 0;
    for (const r of rt) {
      const one = tokenScore(q, r);
      if (one > best) best = one;
      if (best === 1) break;
    }
    scores.push(best);
  }
  const all = scores.reduce((sum, one) => sum + one, 0) / qt.length;
  const long = scores.filter((_one, index) => qt[index].length >= 4).sort((a, b) => b - a);
  const focus = long.slice(0, Math.min(2, long.length));
  const focusScore = focus.length ? focus.reduce((sum, one) => sum + one, 0) / focus.length : 0;
  let covered = 0;
  for (const r of rt) {
    let best = 0;
    for (const q of qt) {
      const one = tokenScore(q, r);
      if (one > best) best = one;
      if (best === 1) break;
    }
    if (best >= 0.7) covered += 1;
  }
  let score = Math.max(all, focusScore, covered / rt.length);
  const compactQ = norm(query).replace(/ /g, "");
  const compactR = norm(blob).replace(/ /g, "");
  if (compactQ.length >= 3 && compactR.includes(compactQ)) score = Math.min(1, score + 0.15);
  return score;
}

export function searchRows(rows, query, limit = 20, fields = ["item_name", "item_code", "notes"]) {
  const q = textOf(query);
  if (!q) return [];
  const ranked = [];
  for (const row of rows || []) {
    const blob = fields.map((key) => row[key] || "").join(" ");
    const score = similarity(q, blob);
    if (score >= 0.45) ranked.push({ row, score });
  }
  ranked.sort((a, b) => b.score - a.score);
  return ranked.slice(0, limit).map((item) => item.row);
}

export function stockTone(row) {
  const on = parseNumber(row && row.quantity_on_hand);
  if (on === null) return "";
  if (on <= 0) return "out";
  const reorder = parseNumber(row.reorder_point);
  if (reorder !== null && on <= reorder) return "low";
  return "";
}

export function shortfallOf(row) {
  const on = parseNumber(row && row.quantity_on_hand);
  const reorder = parseNumber(row && row.reorder_point);
  if (on === null) return 0;
  const ordered = parseNumber(row && row.quantity_on_order);
  const coming = ordered !== null && ordered > 0 ? ordered : 0;
  if (reorder === null) return on <= 0 && coming < 1 ? 1 : 0;
  if (on > reorder) return 0;
  const need = reorder - on - coming;
  if (need <= 0) return 0;
  return Math.max(1, Math.round(need));
}

export function updatedLabel(then, now) {
  const min = Math.max(0, Math.round((Number(now) - Number(then)) / 60000));
  if (!Number.isFinite(min) || min <= 0) return "Updated just now";
  if (min === 1) return "Updated 1 min ago";
  return `Updated ${min} min ago`;
}

export function shortWhen(value) {
  const text = textOf(value);
  const iso = text.match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (!iso) return text;
  const date = new Date(Date.UTC(Number(iso[1]), Number(iso[2]) - 1, Number(iso[3])));
  return new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", timeZone: "UTC" }).format(date);
}

export function moneyText(value) {
  const number = parseNumber(value);
  if (number === null) return "";
  const cents = Math.round(number * 100);
  const sign = cents < 0 ? "-" : "";
  const abs = Math.abs(cents);
  const whole = String(Math.trunc(abs / 100)).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `${sign}$${whole}.${String(abs % 100).padStart(2, "0")}`;
}

export function copyLine(row) {
  const name = textOf(row && row.item_name) || "That item";
  const on = parseNumber(row.quantity_on_hand);
  const where = textOf(row.location) || [row.file, row.sheet].filter(Boolean).join(" / ");
  const price = moneyText(row.unit_price);
  const order = parseNumber(row.quantity_on_order);
  const due = shortWhen(row.expected_date);
  let line = name;
  if (on !== null) line += `, ${on} in stock`;
  if (where) line += ` at ${where}`;
  if (price) line += `, ${price}`;
  line += ".";
  if (order) line += ` ${order} more due ${due || "later"}.`;
  return line.replace(/\s+/g, " ").trim();
}

function centsOf(value) {
  const number = parseNumber(value);
  if (number === null) return null;
  return Math.round(number * 100);
}

const MONTH_INDEX = new Map([
  ["january", 1], ["jan", 1], ["januar", 1],
  ["february", 2], ["feb", 2], ["februar", 2],
  ["march", 3], ["mar", 3], ["märz", 3], ["maerz", 3], ["marz", 3],
  ["april", 4], ["apr", 4],
  ["may", 5], ["mai", 5],
  ["june", 6], ["jun", 6], ["juni", 6],
  ["july", 7], ["jul", 7], ["juli", 7],
  ["august", 8], ["aug", 8],
  ["september", 9], ["sep", 9], ["sept", 9],
  ["october", 10], ["oct", 10], ["oktober", 10], ["okt", 10],
  ["november", 11], ["nov", 11],
  ["december", 12], ["dec", 12], ["dezember", 12], ["dez", 12],
]);

function periodWhen(value) {
  const text = textOf(value);
  if (!text) return null;
  const iso = text.match(/^(\d{4})-(\d{2})(?:-(\d{2}))?(?:[T\s].*)?$/);
  if (iso) {
    const year = Number(iso[1]);
    const month = Number(iso[2]);
    const day = iso[3] ? Number(iso[3]) : 0;
    if (month < 1 || month > 12 || day > 31) return null;
    return { kind: "calendar", stamp: year * 10000 + month * 100 + day };
  }
  let month = 0;
  let year = 0;
  for (const word of text.toLowerCase().replace(/[.,]/g, " ").split(/\s+/)) {
    if (!word) continue;
    const found = MONTH_INDEX.get(word);
    if (found && !month) month = found;
    if (/^(?:19|20)\d{2}$/.test(word)) year = Number(word);
  }
  if (!month) return null;
  if (year) return { kind: "calendar", stamp: year * 10000 + month * 100 };
  return { kind: "month", stamp: month };
}

function trendEnds(groups, timeOf) {
  if (groups.length < 2) return null;
  const ordered = [...groups].sort((a, b) => timeOf(a) - timeOf(b));
  const older = ordered[0];
  const newer = ordered[ordered.length - 1];
  if (timeOf(older) === timeOf(newer)) return null;
  return { older, newer };
}

function groupSales(sales) {
  const groups = new Map();
  for (const row of sales || []) {
    const key = `${row.period || ""}|${row.sheet || ""}|${row.file || ""}`;
    const group = groups.get(key) || {
      period: row.period || "",
      file: row.file || "",
      sheet: row.sheet || "",
      cents: 0,
      qty: 0,
      centsKnown: false,
      qtyKnown: false,
      modified: 0,
      when: periodWhen(row.period),
    };
    const cents = centsOf(row.sale_amount);
    const qty = parseNumber(row.quantity_sold);
    if (cents !== null) {
      group.cents += cents;
      group.centsKnown = true;
    }
    if (qty !== null) {
      group.qty += qty;
      group.qtyKnown = true;
    }
    const modified = Number(row.modified);
    if (Number.isFinite(modified) && modified > group.modified) group.modified = modified;
    groups.set(key, group);
  }
  return [...groups.values()];
}

export function officeFacts(question, rows) {
  const list = rows || [];
  const fields = ["item_name", "item_code", "notes", "vendor_name", "contact_name", "supplier", "period", "customer", "website", "email"];
  const picked = searchRows(list, question, 60, fields);
  const names = new Set(picked.map((row) => norm(row.item_name)).filter(Boolean));
  const extra = list.filter((row) => (row.kind === "sales_detail" || row.kind === "sales_summary") && names.has(norm(row.item_name)) && !picked.includes(row)).slice(0, 40);
  const used = [...picked, ...extra].slice(0, 80);
  const lines = [];
  used.forEach((row, index) => {
    const id = row.id || `s${index + 1}`;
    row.id = id;
    const account = row.account_number ? ` | account ${maskAccount(row.account_number)}` : "";
    const on = parseNumber(row.quantity_on_hand);
    const order = parseNumber(row.quantity_on_order);
    const cents = centsOf(row.sale_amount || row.unit_price);
    lines.push([
      `row ${id}`,
      `file ${row.file || ""}`,
      `sheet ${row.sheet || ""}`,
      `item ${row.item_name || row.vendor_name || row.contact_name || ""}`,
      `on_hand ${on === null ? "" : on}`,
      `on_order ${order === null ? "" : order}`,
      `cents ${cents === null ? "" : cents}`,
    ].join(" | ") + account);
  });
  const sales = list.filter((row) => row.kind === "sales_detail" || row.kind === "sales_summary");
  const groups = groupSales(sales);
  for (const group of groups.slice(0, 36)) {
    if (!group.centsKnown && !group.qtyKnown) continue;
    lines.push(`trend ${group.period} | file ${group.file} | sheet ${group.sheet} | cents ${group.centsKnown ? group.cents : ""} | qty ${group.qtyKnown ? group.qty : ""}`);
  }
  const withMoney = groups.filter((group) => group.centsKnown);
  if (withMoney.length) {
    const best = withMoney.reduce((top, group) => (group.cents > top.cents ? group : top), withMoney[0]);
    lines.push(`best | period ${best.period} | file ${best.file} | sheet ${best.sheet} | cents ${best.cents}`);
  }
  if (withMoney.length >= 2) {
    const calendar = withMoney.filter((group) => group.when && group.when.kind === "calendar");
    const month = withMoney.filter((group) => group.when && group.when.kind === "month");
    const touched = withMoney.filter((group) => group.modified > 0);
    const ends = trendEnds(calendar, (group) => group.when.stamp)
      || trendEnds(month, (group) => group.when.stamp)
      || trendEnds(touched, (group) => group.modified);
    const dated = withMoney.filter((group) => (group.when && group.when.kind) || group.modified > 0).length;
    if (ends) {
      const newer = ends.newer;
      const older = ends.older;
      const change = newer.cents - older.cents;
      const percent = older.cents ? Math.round((change / older.cents) * 1000) / 10 : 0;
      lines.push(`trend_change | period ${newer.period} | cents ${change} | percent ${percent} | file ${newer.file} | sheet ${newer.sheet}`);
    } else if (dated < 2) {
      lines.push("trend_change | no date is known");
    }
  }
  const text = lines.join("\n");
  for (const row of used) {
    const raw = textOf(row.account_number);
    if (raw && accountShaped(raw) && text.includes(raw)) {
      throw new Error("An account number was left in the ask text.");
    }
  }
  return text;
}

export function domainOf(value) {
  const text = textOf(value).toLowerCase();
  if (!text) return "";
  try {
    const url = new URL(text.includes("://") ? text : `https://${text}`);
    return url.hostname.replace(/^www\./, "");
  } catch {
    return "";
  }
}

export function vendorMatch(row, vendors) {
  const name = row.vendor_name || "";
  const domain = domainOf(row.website);
  let best = null;
  let bestScore = 0;
  for (const vendor of vendors || []) {
    const score = similarity(name, `${vendor.legal_name || ""} ${vendor.dba || ""}`);
    const same = domain && domain === domainOf(vendor.website || vendor.pay_site || "");
    const value = same ? Math.max(score, 0.9) : score;
    if (value > bestScore) {
      bestScore = value;
      best = vendor;
    }
  }
  return best && bestScore >= 0.82 ? best : null;
}

export function vendorPreview(rows, vendors) {
  const vendorsIn = (rows || []).filter((row) => row.kind === "vendor_directory" && textOf(row.vendor_name));
  const contacts = (rows || []).filter((row) => row.kind === "contact_list" && textOf(row.contact_name));
  const vendorRows = vendorsIn.map((row) => {
    const match = vendorMatch(row, vendors);
    return { kind: "vendor", row, match, state: match ? "update" : "new" };
  });
  const contactRows = contacts.map((row) => {
    const tied = textOf(row.vendor_name);
    const vendor = tied ? vendorMatch({ vendor_name: tied, website: row.website }, vendors) : null;
    return { kind: "contact", row, match: vendor, state: "new" };
  });
  return [...vendorRows, ...contactRows];
}

export function vendorChanges(rows, snap) {
  const current = (rows || []).filter((row) => row.kind === "vendor_directory" && textOf(row.vendor_name));
  let count = 0;
  const changes = [];
  for (const row of current) {
    const prior = (snap || []).find((item) => norm(item.name) === norm(row.vendor_name) && item.file === row.file);
    if (!prior) continue;
    const website = domainOf(row.website);
    const account = row.account_number ? maskAccount(row.account_number) : "";
    if (website !== (prior.website || "") || account !== (prior.account || "")) {
      count += 1;
      changes.push(row);
    }
  }
  return { count, changes };
}

export function folderPickerAvailable() {
  return typeof globalThis.showDirectoryPicker === "function";
}

export function browserLabel() {
  const ua = (globalThis.navigator && navigator.userAgent) || "";
  if (ua.includes("Edg/")) return "Edge";
  if (ua.includes("Chrome/")) return "Chrome";
  return "Browser";
}

export const ADDON_ONLY = "The Chrome add-on works in Chrome, Edge, or Brave.";

export function addonBrowser() {
  const ua = (globalThis.navigator && navigator.userAgent) || "";
  return ua.includes("Edg/") || ua.includes("Chrome/") || ua.includes("Brave");
}

export function deskCode() {
  const bytes = new Uint8Array(2);
  crypto.getRandomValues(bytes);
  return [...bytes].map((byte) => byte.toString(16).padStart(2, "0")).join("").toUpperCase();
}

export function pickerMode(writeBack) {
  return { mode: writeBack ? "readwrite" : "read" };
}

export function isSheetName(name) {
  return /\.(xlsx|xls|csv)$/i.test(String(name || ""));
}

export async function listSheets(root) {
  const out = [];
  if (!root || typeof root.entries !== "function") return out;
  for await (const [name, handle] of root.entries()) {
    if (handle.kind === "file" && isSheetName(name)) out.push({ path: name, handle });
    else if (handle.kind === "directory" && name !== "Betty backups" && typeof handle.entries === "function") {
      for await (const [child, nested] of handle.entries()) {
        if (nested.kind === "file" && isSheetName(child)) out.push({ path: `${name}/${child}`, handle: nested });
      }
    }
  }
  out.sort((a, b) => a.path.localeCompare(b.path));
  return out;
}

function colIndex(letters) {
  let number = 0;
  for (const ch of letters) number = number * 26 + (ch.charCodeAt(0) - 64);
  return number - 1;
}

export function sheetOrigin(lib, ws) {
  const decode = lib && lib.utils && lib.utils.decode_range;
  if (!ws || !ws["!ref"] || typeof decode !== "function") return { r: 0, c: 0 };
  try {
    const range = decode(ws["!ref"]);
    return {
      r: range && range.s ? Number(range.s.r) || 0 : 0,
      c: range && range.s ? Number(range.s.c) || 0 : 0,
    };
  } catch {
    return { r: 0, c: 0 };
  }
}

export function gridAddress(row, col, origin) {
  const start = origin || { r: 0, c: 0 };
  return {
    r: (Number(row) - 1) + (Number(start.r) || 0),
    c: (Number(col) || 0) + (Number(start.c) || 0),
  };
}

function decodeXml(text) {
  return String(text || "").replace(/&quot;/g, '"').replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">");
}

export function styleFormats(stylesXml) {
  const xml = String(stylesXml || "");
  const custom = new Map();
  const fmts = xml.match(/<numFmts\b[^>]*>([\s\S]*?)<\/numFmts>/);
  for (const match of (fmts ? fmts[1] : "").matchAll(/<numFmt\b([^>]*)\/?>/g)) {
    const id = (match[1].match(/\bnumFmtId="(\d+)"/) || [])[1];
    const code = (match[1].match(/\bformatCode="([^"]*)"/) || [])[1];
    if (id && code != null) custom.set(id, decodeXml(code));
  }
  const xfs = xml.match(/<cellXfs\b[^>]*>([\s\S]*?)<\/cellXfs>/);
  const formats = [];
  for (const match of (xfs ? xfs[1] : "").matchAll(/<xf\b([^>]*)\/?>/g)) {
    const id = (match[1].match(/\bnumFmtId="(\d+)"/) || [])[1] || "0";
    formats.push(custom.has(id) ? custom.get(id) : id);
  }
  return formats;
}

export function isPlainFormat(fmt) {
  const text = String(fmt ?? "0");
  if (/^\d+$/.test(text)) {
    const id = Number(text);
    return id === 0 || id === 1 || id === 2 || id === 3 || id === 4;
  }
  if (/[$%@]/.test(text) || /[ydhms]/i.test(text)) return false;
  return true;
}

function plainStyledCell(attrs, formats) {
  const style = String(attrs || "").match(/\bs="(\d+)"/);
  if (!style) return true;
  if (!formats) return false;
  const fmt = formats[Number(style[1])];
  if (fmt == null || fmt === "") return false;
  return isPlainFormat(fmt);
}

export function applyDecimalXml(grid, xml, extra) {
  const rows = grid || [];
  const origin = (extra && extra.origin) || { r: 0, c: 0 };
  const formats = extra && extra.formats;
  const doc = parseSheetXml(xml);
  for (const cell of allByLocal(doc, "c")) {
    const ref = String(cell.getAttribute("r") || "");
    const match = ref.match(/^([A-Z]+)(\d+)$/);
    const valueNode = firstByLocal(cell, "v");
    const value = valueNode ? String(valueNode.textContent || "") : "";
    if (!match || !value.includes(".") || !plainStyledCell(styleAttr(cell), formats)) continue;
    const gridRow = Number(match[2]) - 1 - (Number(origin.r) || 0);
    const gridCol = colIndex(match[1]) - (Number(origin.c) || 0);
    if (gridRow < 0 || gridCol < 0 || !rows[gridRow]) continue;
    rows[gridRow][gridCol] = value;
  }
  return rows;
}

async function restoreDecimalCells(buf, sheets) {
  let files;
  try {
    files = await unzip(buf);
  } catch {
    return;
  }
  const styles = files.get("xl/styles.xml");
  const formats = styles ? styleFormats(new TextDecoder().decode(styles)) : null;
  for (const sheet of sheets || []) {
    let path = "";
    try {
      path = sheetPath(files, sheet.name);
    } catch {
      continue;
    }
    const xml = new TextDecoder().decode(files.get(path) || new Uint8Array());
    applyDecimalXml(sheet.grid, xml, { origin: sheet.origin || { r: 0, c: 0 }, formats });
  }
}

export async function parseWorkbook(name, buf, reader) {
  const bytes = buf instanceof Uint8Array ? buf : new Uint8Array(buf);
  if (fileTooBig(bytes.byteLength)) throw new Error(TOO_BIG);
  const lower = String(name || "").toLowerCase();
  if (lower.endsWith(".csv")) {
    const text = new TextDecoder("utf-8").decode(bytes);
    const parsed = parseCsv(text);
    return [{ name: "Sheet", grid: parsed.grid, csv: parsed }];
  }
  const xlsx = reader || globalThis.XLSX;
  if (!xlsx) throw new Error("The spreadsheet reader did not load.");
  const book = xlsx.read(bytes, { type: "array", cellDates: false });
  const sheets = book.SheetNames.map((sheetName) => {
    const ws = book.Sheets[sheetName] || {};
    if (rangeTooBig(ws["!ref"])) throw new Error(TOO_BIG);
    return {
      name: sheetName,
      origin: sheetOrigin(xlsx, ws),
      grid: xlsx.utils.sheet_to_json(ws, { header: 1, raw: false, defval: "" }) || [],
    };
  });
  if (lower.endsWith(".xlsx")) await restoreDecimalCells(buf, sheets);
  return sheets;
}

export function parseCsv(text) {
  const raw = String(text || "").replace(/^\uFEFF/, "");
  const eol = raw.includes("\r\n") ? "\r\n" : raw.includes("\r") ? "\r" : "\n";
  const first = raw.split(/\r\n|\n|\r/, 1)[0] || "";
  const counts = { ";": 0, ",": 0, "\t": 0 };
  let quoted = false;
  for (const ch of first) {
    if (ch === '"') quoted = !quoted;
    else if (!quoted && counts[ch] !== undefined) counts[ch] += 1;
  }
  const delim = Object.entries(counts).sort((a, b) => b[1] - a[1])[0][1] > 0
    ? Object.entries(counts).sort((a, b) => b[1] - a[1])[0][0]
    : ",";
  const grid = [];
  let row = [];
  let cell = "";
  let inQuotes = false;
  for (let i = 0; i < raw.length; i += 1) {
    const ch = raw[i];
    if (inQuotes) {
      if (ch === '"') {
        if (raw[i + 1] === '"') {
          cell += '"';
          i += 1;
        } else inQuotes = false;
      } else cell += ch;
    } else if (ch === '"') inQuotes = true;
    else if (ch === delim) {
      row.push(cell);
      cell = "";
    } else if (ch === "\n" || ch === "\r") {
      if (ch === "\r" && raw[i + 1] === "\n") i += 1;
      row.push(cell);
      grid.push(row);
      row = [];
      cell = "";
    } else cell += ch;
  }
  if (cell.length || row.length) {
    row.push(cell);
    grid.push(row);
  }
  return { grid, delim, eol };
}

function csvEscape(value, delim) {
  const text = String(value ?? "");
  if (text.includes(delim) || text.includes('"') || text.includes("\n") || text.includes("\r")) {
    return `"${text.replace(/"/g, '""')}"`;
  }
  return text;
}

export function writeCsv(grid, dialect) {
  const delim = (dialect && dialect.delim) || ",";
  const eol = (dialect && dialect.eol) || "\n";
  const lines = (grid || []).map((row) => (row || []).map((cell) => csvEscape(cell, delim)).join(delim));
  return lines.join(eol);
}

export function editCsvGrid(grid, edits) {
  const next = (grid || []).map((row) => [...row]);
  for (const edit of edits || []) {
    const row = Math.max(0, Number(edit.row) - 1);
    const col = Number(edit.col) || 0;
    while (next.length <= row) next.push([]);
    while (next[row].length <= col) next[row].push("");
    next[row][col] = String(edit.value ?? "");
  }
  return next;
}

export function folderPickerAvailableMessage() {
  return "Office spreadsheets need Chrome or Edge on a computer.";
}

function idb() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, 1);
    request.onupgradeneeded = () => request.result.createObjectStore(STORE);
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

async function idbPut(key, value) {
  const db = await idb();
  await new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, "readwrite");
    tx.objectStore(STORE).put(value, key);
    tx.oncomplete = resolve;
    tx.onerror = () => reject(tx.error);
  });
  db.close();
}

async function idbGet(key) {
  const db = await idb();
  const value = await new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, "readonly");
    const request = tx.objectStore(STORE).get(key);
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
  db.close();
  return value;
}

export function saveOfficeHandle(handle) {
  return idbPut("folder", handle);
}

export function loadOfficeHandle() {
  return idbGet("folder");
}

export function saveDeskCode(code) {
  return idbPut("desk", code);
}

export function loadDeskCode() {
  return idbGet("desk");
}

function idbDelete(key) {
  return idb().then((db) => new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, "readwrite");
    tx.objectStore(STORE).delete(key);
    tx.oncomplete = () => {
      db.close();
      resolve();
    };
    tx.onerror = () => {
      db.close();
      reject(tx.error);
    };
  }));
}

export function clearOfficeDesk() {
  return idbDelete("folder").then(() => idbDelete("desk"));
}

function crc32(bytes) {
  let crc = -1;
  for (const byte of bytes) {
    crc ^= byte;
    for (let bit = 0; bit < 8; bit += 1) crc = (crc >>> 1) ^ (crc & 1 ? 0xedb88320 : 0);
  }
  return (crc ^ -1) >>> 0;
}

function findEocd(bytes) {
  const start = Math.max(0, bytes.length - 22 - 65535);
  for (let i = bytes.length - 22; i >= start; i -= 1) {
    if (bytes[i] === 0x50 && bytes[i + 1] === 0x4b && bytes[i + 2] === 0x05 && bytes[i + 3] === 0x06) return i;
  }
  throw new Error("Not a spreadsheet.");
}

function u16(bytes, offset) {
  return bytes[offset] | (bytes[offset + 1] << 8);
}

function u32(bytes, offset) {
  return (bytes[offset] | (bytes[offset + 1] << 8) | (bytes[offset + 2] << 16) | (bytes[offset + 3] << 24)) >>> 0;
}

/** Stops as soon as the real size passes the limit. The size written in the file is not trusted. */
async function inflateRaw(bytes, limit = INFLATE_MAX) {
  const reader = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("deflate-raw")).getReader();
  const parts = [];
  let size = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    size += value.length;
    if (size > limit) {
      reader.cancel().catch(() => {});
      throw new Error(TOO_BIG);
    }
    parts.push(value);
  }
  const plain = new Uint8Array(size);
  let at = 0;
  for (const part of parts) {
    plain.set(part, at);
    at += part.length;
  }
  return plain;
}

/** Every entry, or only the ones "want" picks by name. */
export async function unzip(buf, want = null) {
  const bytes = buf instanceof Uint8Array ? buf : new Uint8Array(buf);
  const eocd = findEocd(bytes);
  const count = u16(bytes, eocd + 10);
  if (count > ZIP_ENTRIES) throw new Error(TOO_BIG);
  let offset = u32(bytes, eocd + 16);
  const files = new Map();
  const budget = freshZipBudget();
  for (let n = 0; n < count; n += 1) {
    if (u32(bytes, offset) !== 0x02014b50) throw new Error("Not a spreadsheet.");
    const method = u16(bytes, offset + 10);
    const compSize = u32(bytes, offset + 20);
    const declared = u32(bytes, offset + 24);
    const nameLen = u16(bytes, offset + 28);
    const extraLen = u16(bytes, offset + 30);
    const commentLen = u16(bytes, offset + 32);
    const localOff = u32(bytes, offset + 42);
    const name = new TextDecoder().decode(bytes.subarray(offset + 46, offset + 46 + nameLen));
    if (want && !want(name)) {
      offset += 46 + nameLen + extraLen + commentLen;
      continue;
    }
    if (declared && !zipEntryAllowed(budget, compSize, declared)) throw new Error(TOO_BIG);
    const nameAtLocal = u16(bytes, localOff + 26);
    const extraAtLocal = u16(bytes, localOff + 28);
    const dataOff = localOff + 30 + nameAtLocal + extraAtLocal;
    const packed = bytes.subarray(dataOff, dataOff + compSize);
    let plain = packed;
    if (method === 8) plain = await inflateRaw(packed, INFLATE_MAX - budget.bytes);
    else if (method !== 0) throw new Error("Not a spreadsheet.");
    noteZipEntry(budget, compSize, plain.length);
    files.set(name, plain);
    offset += 46 + nameLen + extraLen + commentLen;
  }
  return files;
}

function dosTime(date) {
  const d = date || new Date();
  const time = (d.getHours() << 11) | (d.getMinutes() << 5) | Math.floor(d.getSeconds() / 2);
  const day = ((d.getFullYear() - 1980) << 9) | ((d.getMonth() + 1) << 5) | d.getDate();
  return { time, day };
}

export function zipStore(files) {
  const names = [...files.keys()];
  const parts = [];
  const central = [];
  let offset = 0;
  const stamp = dosTime(new Date());
  for (const name of names) {
    const data = files.get(name);
    const nameBytes = new TextEncoder().encode(name);
    const crc = crc32(data);
    const local = new Uint8Array(30 + nameBytes.length);
    const view = new DataView(local.buffer);
    view.setUint32(0, 0x04034b50, true);
    view.setUint16(4, 20, true);
    view.setUint16(8, 0, true);
    view.setUint16(10, stamp.time, true);
    view.setUint16(12, stamp.day, true);
    view.setUint32(14, crc, true);
    view.setUint32(18, data.length, true);
    view.setUint32(22, data.length, true);
    view.setUint16(26, nameBytes.length, true);
    local.set(nameBytes, 30);
    parts.push(local, data);
    const cen = new Uint8Array(46 + nameBytes.length);
    const cv = new DataView(cen.buffer);
    cv.setUint32(0, 0x02014b50, true);
    cv.setUint16(4, 20, true);
    cv.setUint16(6, 20, true);
    cv.setUint16(12, stamp.time, true);
    cv.setUint16(14, stamp.day, true);
    cv.setUint32(16, crc, true);
    cv.setUint32(20, data.length, true);
    cv.setUint32(24, data.length, true);
    cv.setUint16(28, nameBytes.length, true);
    cv.setUint32(42, offset, true);
    cen.set(nameBytes, 46);
    central.push(cen);
    offset += local.length + data.length;
  }
  const centralSize = central.reduce((sum, part) => sum + part.length, 0);
  const eocd = new Uint8Array(22);
  const ev = new DataView(eocd.buffer);
  ev.setUint32(0, 0x06054b50, true);
  ev.setUint16(8, names.length, true);
  ev.setUint16(10, names.length, true);
  ev.setUint32(12, centralSize, true);
  ev.setUint32(16, offset, true);
  const all = [...parts, ...central, eocd];
  const size = all.reduce((sum, part) => sum + part.length, 0);
  const out = new Uint8Array(size);
  let at = 0;
  for (const part of all) {
    out.set(part, at);
    at += part.length;
  }
  return out;
}

export function colLetters(index) {
  let n = Number(index) + 1;
  let out = "";
  while (n > 0) {
    n -= 1;
    out = String.fromCharCode(65 + (n % 26)) + out;
    n = Math.floor(n / 26);
  }
  return out;
}

function escapeXml(value) {
  return String(value ?? "").replace(/[&<>]/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[ch]));
}

export const FORMULA_CELL_TEXT = "This cell is a formula, Betty did not change it.";
export const BACKUP_KEEP = 20;
const BACKUP_MS = 30 * 24 * 60 * 60 * 1000;
const SHEET_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main";
const REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships";

export function keptBackups(entries, nowMs) {
  const now = Number(nowMs) || 0;
  const cutoff = now - BACKUP_MS;
  const list = (entries || []).map((item) => ({
    name: String((item && item.name) || ""),
    modified: Number(item && item.modified) || 0,
  }));
  const recent = list.filter((item) => item.modified >= cutoff);
  recent.sort((a, b) => b.modified - a.modified || (a.name < b.name ? 1 : -1));
  const keep = recent.slice(0, BACKUP_KEEP);
  const names = new Set(keep.map((item) => item.name));
  return {
    keep: keep.map((item) => item.name),
    drop: list.filter((item) => !names.has(item.name)).map((item) => item.name),
  };
}

function parseXml(text) {
  if (typeof globalThis.DOMParser !== "function") throw new Error("The spreadsheet editor did not load.");
  const doc = new globalThis.DOMParser().parseFromString(String(text || ""), "application/xml");
  const root = doc && doc.documentElement;
  const name = root && (root.localName || root.nodeName);
  if (!root || name === "parsererror") throw new Error("Not a spreadsheet.");
  return doc;
}

function parseSheetXml(xml) {
  const trimmed = String(xml || "").trim();
  if (!trimmed) return parseXml("<root/>");
  if (trimmed.startsWith("<?xml") || trimmed.startsWith("<worksheet") || trimmed.startsWith("<root")) return parseXml(trimmed);
  return parseXml(`<root>${trimmed}</root>`);
}

function allByLocal(node, name) {
  if (!node || typeof node.getElementsByTagName !== "function") return [];
  const all = node.getElementsByTagName("*");
  const out = [];
  for (let i = 0; i < all.length; i += 1) {
    const el = all[i];
    if ((el.localName || el.nodeName) === name) out.push(el);
  }
  return out;
}

function firstByLocal(node, name) {
  const found = allByLocal(node, name);
  return found.length ? found[0] : null;
}

function styleAttr(cell) {
  const style = cell && cell.getAttribute("s");
  if (style == null || style === "") return "";
  return ` s="${style}"`;
}

function zipText(files, name) {
  const data = files.get(name);
  if (!data) return "";
  return new TextDecoder().decode(data);
}

function utf8(text) {
  return new TextEncoder().encode(String(text ?? ""));
}

function locateSheet(files, sheetName) {
  const bookXml = zipText(files, "xl/workbook.xml");
  const relXml = zipText(files, "xl/_rels/workbook.xml.rels");
  if (!bookXml || !relXml) throw new Error("That sheet is missing.");
  const wanted = allByLocal(parseXml(bookXml), "sheet").find((el) => el.getAttribute("name") === sheetName);
  if (!wanted) throw new Error("That sheet is missing.");
  const rid = wanted.getAttribute("r:id") || wanted.getAttributeNS(REL_NS, "id") || "";
  if (!rid) throw new Error("That sheet is missing.");
  const rel = allByLocal(parseXml(relXml), "Relationship").find((el) => el.getAttribute("Id") === rid);
  const target = rel ? String(rel.getAttribute("Target") || "") : "";
  if (!rel || !target || rel.getAttribute("TargetMode") === "External") throw new Error("That sheet is missing.");
  const clean = target.replace(/^\//, "");
  const path = clean.startsWith("xl/") ? clean : `xl/${clean.replace(/^\.\.\//, "")}`;
  if (!files.has(path)) throw new Error("That sheet is missing.");
  return path;
}

function splitRef(ref) {
  const match = /^([A-Z]+)(\d+)$/.exec(String(ref || ""));
  if (!match) return null;
  return { c: colIndex(match[1]), r: Number(match[2]) };
}

function originOfSheet(doc) {
  const dim = firstByLocal(doc, "dimension");
  const start = String((dim && dim.getAttribute("ref")) || "A1").split(":")[0];
  const pos = splitRef(start);
  if (!pos) return { r: 0, c: 0 };
  return { r: pos.r - 1, c: pos.c };
}

function sheetRef(xml, row, col) {
  const addr = gridAddress(row, col, originOfSheet(parseSheetXml(xml)));
  return `${colLetters(addr.c)}${addr.r + 1}`;
}

function endOfStartTag(xml, at) {
  let quote = "";
  for (let j = at; j < xml.length; j += 1) {
    const ch = xml[j];
    if (quote) {
      if (ch === quote) quote = "";
      continue;
    }
    if (ch === '"' || ch === "'") {
      quote = ch;
      continue;
    }
    if (ch === ">") return j + 1;
  }
  return -1;
}

function findMatchingClose(xml, tag, from) {
  const open = `<${tag}`;
  const close = `</${tag}>`;
  let depth = 1;
  let k = from;
  while (k < xml.length && depth > 0) {
    const nextOpen = xml.indexOf(open, k);
    const nextClose = xml.indexOf(close, k);
    if (nextClose < 0) return null;
    if (nextOpen >= 0 && nextOpen < nextClose) {
      const nch = xml[nextOpen + open.length];
      if (!nch || !/[A-Za-z0-9_:-]/.test(nch)) {
        const startEnd = endOfStartTag(xml, nextOpen);
        if (startEnd < 0) return null;
        if (!/\/\s*>$/.test(xml.slice(nextOpen, startEnd))) depth += 1;
        k = startEnd;
        continue;
      }
      k = nextOpen + open.length;
      continue;
    }
    depth -= 1;
    if (depth === 0) return { end: nextClose + close.length, innerEnd: nextClose };
    k = nextClose + close.length;
  }
  return null;
}

function scanElements(xml, tag) {
  const out = [];
  const open = `<${tag}`;
  let i = 0;
  while (i < xml.length) {
    const at = xml.indexOf(open, i);
    if (at < 0) break;
    const next = xml[at + open.length];
    if (next && /[A-Za-z0-9_:-]/.test(next)) {
      i = at + open.length;
      continue;
    }
    const startEnd = endOfStartTag(xml, at);
    if (startEnd < 0) break;
    if (/\/\s*>$/.test(xml.slice(at, startEnd))) {
      out.push({ start: at, end: startEnd });
      i = startEnd;
      continue;
    }
    const found = findMatchingClose(xml, tag, startEnd);
    if (!found) break;
    out.push({ start: at, end: found.end, innerStart: startEnd, innerEnd: found.innerEnd });
    i = found.end;
  }
  return out;
}

function startTag(xml, el) {
  const end = xml.indexOf(">", el.start);
  if (end < 0) return "";
  return xml.slice(el.start, end + 1);
}

function tagAttr(tag, name) {
  const found = String(tag).match(new RegExp(`(?:^|[\\s])${name}="([^"]*)"`));
  return found ? decodeXml(found[1]) : "";
}

function isNumericValue(value) {
  return typeof value === "number" || /^-?\d+(?:\.\d+)?$/.test(String(value ?? ""));
}

function formulaError() {
  const error = new Error(FORMULA_CELL_TEXT);
  error.formula = true;
  return error;
}

function cleanSerialize(node) {
  if (typeof globalThis.XMLSerializer !== "function") throw new Error("The spreadsheet editor did not load.");
  return String(new globalThis.XMLSerializer().serializeToString(node)).replace(/\s+xmlns(?::[A-Za-z0-9_]+)?="[^"]*"/g, "");
}

function findCell(doc, ref) {
  return allByLocal(doc, "c").find((el) => el.getAttribute("r") === ref) || null;
}

function cellHasFormula(cell) {
  return !!(cell && allByLocal(cell, "f").length);
}

function cellIsFormula(xml, ref) {
  return cellHasFormula(findCell(parseSheetXml(xml), ref));
}

function serializeEditedCell(cell, value) {
  const ns = cell.namespaceURI || SHEET_NS;
  const doc = cell.ownerDocument;
  while (cell.firstChild) cell.removeChild(cell.firstChild);
  cell.removeAttribute("t");
  if (isNumericValue(value)) {
    const node = doc.createElementNS(ns, "v");
    node.textContent = String(value);
    cell.appendChild(node);
  } else {
    cell.setAttribute("t", "inlineStr");
    const held = doc.createElementNS(ns, "is");
    const text = doc.createElementNS(ns, "t");
    const raw = String(value ?? "");
    if (/^\s|\s$/.test(raw)) text.setAttribute("xml:space", "preserve");
    text.textContent = raw;
    held.appendChild(text);
    cell.appendChild(held);
  }
  return cleanSerialize(cell);
}

function newCellXml(ref, value) {
  const doc = parseXml(`<root xmlns="${SHEET_NS}"/>`);
  const cell = doc.createElementNS(SHEET_NS, "c");
  cell.setAttribute("r", ref);
  return serializeEditedCell(cell, value);
}

function unionRef(current, ref) {
  const parts = String(current || "A1").split(":");
  const a = splitRef(parts[0]);
  const b = splitRef(parts[1] || parts[0]);
  const extra = splitRef(ref);
  if (!a || !b || !extra) return current;
  const r1 = Math.min(a.r, b.r, extra.r);
  const r2 = Math.max(a.r, b.r, extra.r);
  const c1 = Math.min(a.c, b.c, extra.c);
  const c2 = Math.max(a.c, b.c, extra.c);
  return `${colLetters(c1)}${r1}:${colLetters(c2)}${r2}`;
}

function expandDimension(xml, ref) {
  const found = String(xml).match(/<dimension\b[^>]*\bref="([^"]+)"/);
  if (!found) return xml;
  const next = unionRef(found[1], ref);
  if (next === found[1]) return xml;
  const tag = found[0];
  return xml.replace(tag, tag.replace(`ref="${found[1]}"`, `ref="${next}"`));
}

function insertCellXml(xml, ref, serial) {
  const rowNum = Number((String(ref).match(/\d+$/) || [])[0] || 0);
  const rows = scanElements(xml, "row");
  const row = rows.find((el) => Number(tagAttr(startTag(xml, el), "r")) === rowNum);
  let next;
  if (row) {
    const closeAt = row.end - "</row>".length;
    next = xml.slice(0, closeAt) + serial + xml.slice(closeAt);
  } else {
    const marker = xml.indexOf("</sheetData>");
    if (marker < 0) throw new Error("Not a spreadsheet.");
    next = `${xml.slice(0, marker)}<row r="${rowNum}">${serial}</row>${xml.slice(marker)}`;
  }
  return expandDimension(next, ref);
}

function writeCellXml(xml, ref, value) {
  if (cellIsFormula(xml, ref)) throw formulaError();
  const cell = findCell(parseSheetXml(xml), ref);
  const serial = cell ? serializeEditedCell(cell, value) : newCellXml(ref, value);
  const span = scanElements(xml, "c").find((el) => tagAttr(startTag(xml, el), "r") === ref);
  if (span) return xml.slice(0, span.start) + serial + xml.slice(span.end);
  return insertCellXml(xml, ref, serial);
}

function shiftRowPiece(piece, excelRow, delta) {
  let next = piece.replace(/\br="([A-Z]*)(\d+)"/g, (all, letters, num) => {
    const number = Number(num);
    if (number < excelRow) return all;
    return `r="${letters}${number + delta}"`;
  });
  next = next.replace(/\bref="([^"]+)"/g, (all, ref) => {
    const shifted = shiftFormula(ref, excelRow, delta);
    return shifted === ref ? all : `ref="${shifted}"`;
  });
  const formulas = scanElements(next, "f");
  for (let i = formulas.length - 1; i >= 0; i -= 1) {
    const el = formulas[i];
    if (el.innerStart == null) continue;
    const body = next.slice(el.innerStart, el.innerEnd);
    const shifted = shiftFormula(body, excelRow, delta);
    if (shifted !== body) next = next.slice(0, el.innerStart) + shifted + next.slice(el.innerEnd);
  }
  return next;
}

function shiftSheetRows(xml, excelRow, delta) {
  const rows = scanElements(xml, "row").slice().sort((a, b) => b.start - a.start);
  let next = xml;
  for (const row of rows) {
    const num = Number(tagAttr(startTag(next, row), "r"));
    if (!num) continue;
    const move = delta > 0 ? num >= excelRow : num > excelRow;
    if (!move) continue;
    const piece = next.slice(row.start, row.end);
    const shifted = shiftRowPiece(piece, excelRow, delta);
    next = next.slice(0, row.start) + shifted + next.slice(row.end);
  }
  return next;
}

function removeSheetRow(xml, excelRow) {
  const row = scanElements(xml, "row").find((el) => Number(tagAttr(startTag(xml, el), "r")) === excelRow);
  if (!row) return xml;
  return xml.slice(0, row.start) + xml.slice(row.end);
}

function insertRowXmlAt(xml, excelRow, rowXml) {
  const rows = scanElements(xml, "row");
  const after = rows.find((el) => Number(tagAttr(startTag(xml, el), "r")) > excelRow);
  if (after) return xml.slice(0, after.start) + rowXml + xml.slice(after.start);
  const marker = xml.indexOf("</sheetData>");
  if (marker < 0) throw new Error("Not a spreadsheet.");
  return xml.slice(0, marker) + rowXml + xml.slice(marker);
}

function shiftMergeRef(ref, excelRow, delta) {
  const match = /^([A-Z]+)(\d+):([A-Z]+)(\d+)$/.exec(String(ref || ""));
  if (!match) return ref;
  let top = Number(match[2]);
  let bottom = Number(match[4]);
  if (delta > 0) {
    if (top >= excelRow) top += delta;
    if (bottom >= excelRow) bottom += delta;
  } else if (top === excelRow && bottom === excelRow) {
    return "";
  } else {
    if (top > excelRow) top += delta;
    if (bottom > excelRow) bottom += delta;
    else if (bottom === excelRow) bottom -= 1;
  }
  if (bottom < top || top < 1) return "";
  return `${match[1]}${top}:${match[3]}${bottom}`;
}

function shiftMergesXml(xml, excelRow, delta) {
  return String(xml).replace(/<mergeCell\b([^>]*?)\bref="([^"]+)"([^>]*?)(\/?)>/g, (all, before, ref, after, slash) => {
    const next = shiftMergeRef(ref, excelRow, delta);
    if (next === ref) return all;
    if (!next) return "";
    return `<mergeCell${before} ref="${next}"${after}${slash}>`;
  });
}

function bumpDimension(xml, delta) {
  const found = String(xml).match(/<dimension\b[^>]*\bref="([A-Z]+\d+):([A-Z]+)(\d+)"/);
  if (!found) return xml;
  const startRow = Number(found[1].replace(/^[A-Z]+/, ""));
  const nextEnd = Math.max(startRow, Number(found[3]) + delta);
  if (nextEnd === Number(found[3])) return xml;
  const tag = found[0];
  return xml.replace(tag, tag.replace(`:${found[2]}${found[3]}"`, `:${found[2]}${nextEnd}"`));
}

function shiftNamesXml(xml, sheetName, excelRow, delta) {
  const quoted = `'${String(sheetName || "").replace(/'/g, "''")}'!`;
  const plain = `${sheetName}!`;
  return String(xml).replace(/<definedName\b([^>]*)>([\s\S]*?)<\/definedName>/g, (all, attrs, body) => {
    if (!body.includes(quoted) && !body.includes(plain)) return all;
    const shifted = shiftFormula(body, excelRow, delta);
    if (shifted === body) return all;
    return `<definedName${attrs}>${shifted}</definedName>`;
  });
}

function zipEntries(bytes) {
  const eocd = findEocd(bytes);
  const count = u16(bytes, eocd + 10);
  const commentLen = u16(bytes, eocd + 20);
  let offset = u32(bytes, eocd + 16);
  const entries = [];
  for (let n = 0; n < count; n += 1) {
    if (u32(bytes, offset) !== 0x02014b50) throw new Error("Not a spreadsheet.");
    const gp = u16(bytes, offset + 8);
    const compSize = u32(bytes, offset + 20);
    const uncompSize = u32(bytes, offset + 24);
    const nameLen = u16(bytes, offset + 28);
    const extraLen = u16(bytes, offset + 30);
    const commentLenC = u16(bytes, offset + 32);
    const localOff = u32(bytes, offset + 42);
    const name = new TextDecoder().decode(bytes.subarray(offset + 46, offset + 46 + nameLen));
    const centralLen = 46 + nameLen + extraLen + commentLenC;
    if (u32(bytes, localOff) !== 0x04034b50) throw new Error("Not a spreadsheet.");
    const dataOff = localOff + 30 + u16(bytes, localOff + 26) + u16(bytes, localOff + 28);
    let localEnd = dataOff + compSize;
    if ((gp & 8) !== 0) {
      let desc = dataOff + compSize;
      if (u32(bytes, desc) === 0x08074b50) desc += 4;
      desc += compSize === 0xffffffff || uncompSize === 0xffffffff ? 24 : 12;
      localEnd = desc;
    }
    entries.push({ name, localOff, localEnd, centralOff: offset, centralLen });
    offset += centralLen;
  }
  return { entries, comment: bytes.subarray(eocd + 22, eocd + 22 + commentLen) };
}

function concatBytes(parts) {
  const size = parts.reduce((sum, part) => sum + part.length, 0);
  const out = new Uint8Array(size);
  let at = 0;
  for (const part of parts) {
    out.set(part, at);
    at += part.length;
  }
  return out;
}

// Untouched entries stay the original zip bytes. Repacking the whole file would change them.
function replaceZipEntries(buf, updates) {
  const bytes = bytesOf(buf);
  const { entries, comment } = zipEntries(bytes);
  const parts = [];
  const centrals = [];
  let offset = 0;
  for (const entry of entries) {
    const next = updates.get(entry.name);
    if (!next) {
      const raw = bytes.slice(entry.localOff, entry.localEnd);
      parts.push(raw);
      const cen = bytes.slice(entry.centralOff, entry.centralOff + entry.centralLen);
      new DataView(cen.buffer, cen.byteOffset, cen.byteLength).setUint32(42, offset, true);
      centrals.push(cen);
      offset += raw.length;
      continue;
    }
    const data = next instanceof Uint8Array ? next : utf8(next);
    const nameBytes = new TextEncoder().encode(entry.name);
    const crc = crc32(data);
    const local = new Uint8Array(30 + nameBytes.length + data.length);
    const view = new DataView(local.buffer);
    view.setUint32(0, 0x04034b50, true);
    view.setUint16(4, 20, true);
    view.setUint16(6, 0x800, true);
    view.setUint16(8, 0, true);
    view.setUint32(14, crc, true);
    view.setUint32(18, data.length, true);
    view.setUint32(22, data.length, true);
    view.setUint16(26, nameBytes.length, true);
    local.set(nameBytes, 30);
    local.set(data, 30 + nameBytes.length);
    parts.push(local);
    const cen = new Uint8Array(46 + nameBytes.length);
    const cv = new DataView(cen.buffer);
    cv.setUint32(0, 0x02014b50, true);
    cv.setUint16(4, 20, true);
    cv.setUint16(6, 20, true);
    cv.setUint16(8, 0x800, true);
    cv.setUint32(16, crc, true);
    cv.setUint32(20, data.length, true);
    cv.setUint32(24, data.length, true);
    cv.setUint16(28, nameBytes.length, true);
    cv.setUint32(42, offset, true);
    cen.set(nameBytes, 46);
    centrals.push(cen);
    offset += local.length;
  }
  const centralSize = centrals.reduce((sum, part) => sum + part.length, 0);
  const eocd = new Uint8Array(22 + comment.length);
  const ev = new DataView(eocd.buffer);
  ev.setUint32(0, 0x06054b50, true);
  ev.setUint16(8, entries.length, true);
  ev.setUint16(10, entries.length, true);
  ev.setUint32(12, centralSize, true);
  ev.setUint32(16, offset, true);
  ev.setUint16(20, comment.length, true);
  eocd.set(comment, 22);
  return concatBytes([...parts, ...centrals, eocd]);
}

export function zipEntryBytes(buf, name) {
  const bytes = bytesOf(buf);
  const entry = zipEntries(bytes).entries.find((item) => item.name === name);
  if (!entry) return new Uint8Array();
  return bytes.slice(entry.localOff, entry.localEnd);
}

export function patchCell(xml, row, col, value) {
  return writeCellXml(String(xml || ""), `${colLetters(col)}${row}`, value);
}

function sheetPath(files, sheetName) {
  return locateSheet(files, sheetName);
}

function bytesOf(buf) {
  if (buf instanceof Uint8Array) return buf;
  if (buf instanceof ArrayBuffer) return new Uint8Array(buf);
  return new Uint8Array(buf);
}

export function shiftFormula(formula, pivot, delta) {
  const text = String(formula ?? "");
  const step = Number(delta) || 0;
  const at = Number(pivot) || 0;
  if (!text || !step) return text;
  const mapRow = (row) => {
    if (step > 0) return row >= at ? row + step : row;
    return row > at ? row + step : row;
  };
  let out = "";
  let i = 0;
  while (i < text.length) {
    if (text[i] === '"') {
      let j = i + 1;
      while (j < text.length && text[j] !== '"') j += 1;
      out += text.slice(i, Math.min(text.length, j + 1));
      i = j + 1;
      continue;
    }
    const rest = text.slice(i);
    const cell = rest.match(/^(\$?)([A-Z]{1,3})(\$?)(\d+)(?!\d)/);
    if (cell && text[i + cell[0].length] !== "(") {
      const row = mapRow(Number(cell[4]));
      out += row < 1 ? "#REF!" : `${cell[1]}${cell[2]}${cell[3]}${row}`;
      i += cell[0].length;
      continue;
    }
    const span = rest.match(/^(\$?)(\d+):(\$?)(\d+)(?!\d)/);
    if (span && (i === 0 || !/[A-Za-z]/.test(text[i - 1]))) {
      const left = mapRow(Number(span[2]));
      const right = mapRow(Number(span[4]));
      out += `${left < 1 ? "#REF!" : `${span[1]}${left}`}:${right < 1 ? "#REF!" : `${span[3]}${right}`}`;
      i += span[0].length;
      continue;
    }
    out += text[i];
    i += 1;
  }
  return out;
}

async function editSheetRows(buf, sheetName, atRow, delta, cells) {
  const files = await unzip(buf);
  const path = locateSheet(files, sheetName);
  let xml = zipText(files, path);
  const origin = originOfSheet(parseSheetXml(xml));
  const excelRow = Number(atRow) + (Number(origin.r) || 0);
  if (delta < 0) xml = removeSheetRow(xml, excelRow);
  xml = shiftSheetRows(xml, excelRow, delta);
  if (delta > 0) {
    const inner = (cells || []).map((cell) => {
      const addr = gridAddress(atRow, cell.col, origin);
      return newCellXml(`${colLetters(addr.c)}${addr.r + 1}`, cell.value);
    }).join("");
    xml = insertRowXmlAt(xml, excelRow, `<row r="${excelRow}">${inner}</row>`);
  }
  xml = bumpDimension(xml, delta);
  xml = shiftMergesXml(xml, excelRow, delta);
  const updates = new Map([[path, utf8(xml)]]);
  const book = zipText(files, "xl/workbook.xml");
  if (book) {
    const shifted = shiftNamesXml(book, sheetName, excelRow, delta);
    if (shifted !== book) updates.set("xl/workbook.xml", utf8(shifted));
  }
  return replaceZipEntries(buf, updates);
}

export async function setXlsxCell(buf, sheetName, row, col, value) {
  const files = await unzip(buf);
  const path = locateSheet(files, sheetName);
  const xml = zipText(files, path);
  const next = writeCellXml(xml, sheetRef(xml, row, col), value);
  return replaceZipEntries(buf, new Map([[path, utf8(next)]]));
}

export async function xlsxFormulaCell(buf, sheetName, row, col) {
  const files = await unzip(buf);
  const path = locateSheet(files, sheetName);
  const xml = zipText(files, path);
  return cellIsFormula(xml, sheetRef(xml, row, col));
}

export function insertRowXml(xml, atRow, cells) {
  const shifted = shiftSheetRows(String(xml || ""), atRow, 1);
  const inner = (cells || []).map((cell) => newCellXml(`${colLetters(cell.col)}${atRow}`, cell.value)).join("");
  return shiftMergesXml(bumpDimension(insertRowXmlAt(shifted, atRow, `<row r="${atRow}">${inner}</row>`), 1), atRow, 1);
}

export async function addXlsxRow(buf, sheetName, atRow, cells) {
  return editSheetRows(buf, sheetName, atRow, 1, cells);
}

export async function deleteXlsxRow(buf, sheetName, atRow) {
  return editSheetRows(buf, sheetName, atRow, -1, []);
}

function sharedText(files, index) {
  const sst = zipText(files, "xl/sharedStrings.xml");
  if (!sst) return String(index ?? "");
  const item = allByLocal(parseXml(sst), "si")[Number(index)];
  if (!item) return String(index ?? "");
  return allByLocal(item, "t").map((el) => el.textContent || "").join("");
}

function cellDisplay(files, cell) {
  if (!cell) return "";
  const kind = cell.getAttribute("t") || "";
  if (kind === "inlineStr") return allByLocal(cell, "t").map((el) => el.textContent || "").join("");
  const valueNode = firstByLocal(cell, "v");
  const raw = valueNode ? String(valueNode.textContent || "") : "";
  if (kind === "s") return sharedText(files, raw);
  return raw;
}

export async function readBackupCell(buf, sheetName, row, col) {
  const files = await unzip(buf);
  const path = locateSheet(files, sheetName);
  const xml = zipText(files, path);
  return cellDisplay(files, findCell(parseSheetXml(xml), sheetRef(xml, row, col)));
}

export async function restoreXlsxCells(liveBuf, backupBuf, sheetName, edits) {
  const liveFiles = await unzip(liveBuf);
  const backupFiles = await unzip(backupBuf);
  const livePath = locateSheet(liveFiles, sheetName);
  const backupPath = locateSheet(backupFiles, sheetName);
  let xml = zipText(liveFiles, livePath);
  const backupXml = zipText(backupFiles, backupPath);
  const origin = originOfSheet(parseSheetXml(xml));
  for (const edit of edits || []) {
    const addr = gridAddress(edit.row, edit.col, origin);
    const ref = `${colLetters(addr.c)}${addr.r + 1}`;
    const backupSpan = scanElements(backupXml, "c").find((el) => tagAttr(startTag(backupXml, el), "r") === ref);
    const liveSpan = scanElements(xml, "c").find((el) => tagAttr(startTag(xml, el), "r") === ref);
    const oldXml = backupSpan ? backupXml.slice(backupSpan.start, backupSpan.end) : "";
    if (liveSpan && oldXml) xml = xml.slice(0, liveSpan.start) + oldXml + xml.slice(liveSpan.end);
    else if (liveSpan) xml = xml.slice(0, liveSpan.start) + xml.slice(liveSpan.end);
    else if (oldXml) xml = insertCellXml(xml, ref, oldXml);
  }
  return replaceZipEntries(liveBuf, new Map([[livePath, utf8(xml)]]));
}

export async function fileFingerprint(buf) {
  const bytes = bytesOf(buf);
  const copy = new Uint8Array(bytes.byteLength);
  copy.set(bytes);
  const digest = await crypto.subtle.digest("SHA-256", copy);
  return [...new Uint8Array(digest)].map((byte) => byte.toString(16).padStart(2, "0")).join("");
}

export const DRAFT_PAY_TEXT = "Enter the real invoice before this can be approved or paid.";

export function reorderRecord(group) {
  const source = group || {};
  return {
    kind: "po_draft",
    vendor_id: String(source.vendorId || ""),
    invoice_number: "",
    invoice_date: "",
    date_received: "",
    amount_cents: Number(source.amountCents) || 0,
    due_date: "",
    category: "",
    notes: String(source.notes || "").slice(0, 500),
    status: "Draft",
    model: "none",
    lines: Array.isArray(source.lines) ? source.lines : [],
  };
}

export function draftRefusal(record) {
  if (!record || record.kind !== "po_draft") return "";
  return DRAFT_PAY_TEXT;
}

export function billFromDraft(draft, invoice) {
  if (!draft || draft.kind !== "po_draft") return { error: "That reorder is not on this desk." };
  const number = String(invoice ?? "").trim();
  if (!number || number.length > 40) return { error: DRAFT_PAY_TEXT };
  return {
    record: {
      vendor_id: draft.vendor_id || "",
      invoice_number: number,
      invoice_date: draft.invoice_date || "",
      date_received: draft.date_received || "",
      amount_cents: Number(draft.amount_cents) || 0,
      due_date: "",
      category: "",
      notes: String(draft.notes || "").slice(0, 500),
      status: "Unpaid",
      model: "none",
      lines: draft.lines || [],
    },
  };
}
