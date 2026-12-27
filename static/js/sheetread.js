/** One bounded read for office files, setup imports, and bank files. */

export const TOO_BIG = "This sheet is too big for Betty";
export const FILE_MAX = 10 * 1024 * 1024;
export const ROW_MAX = 5000;
export const COL_MAX = 100;
export const ZIP_ENTRIES = 400;
export const INFLATE_MAX = 50 * 1024 * 1024;
export const ZIP_RATIO = 64;
export const MAP_BATCH = 3;

export function freshZipBudget() {
  return { count: 0, bytes: 0 };
}

export function columnName(index) {
  let n = Number(index) + 1;
  let name = "";
  if (!Number.isFinite(n) || n < 1) return "A";
  while (n > 0) {
    n -= 1;
    name = String.fromCharCode(65 + (n % 26)) + name;
    n = Math.floor(n / 26);
  }
  return name;
}

export function columnIndex(letters) {
  let n = 0;
  for (const ch of String(letters || "").toUpperCase()) {
    if (ch < "A" || ch > "Z") return 0;
    n = n * 26 + (ch.charCodeAt(0) - 64);
  }
  return n;
}

/** Headers keep the real column. A blank cell is named by its letter. A repeated label stays as its own column. */
export function headerColumns(row) {
  const used = new Map();
  const headers = [];
  const cells = Array.isArray(row) ? row : [];
  const width = Math.min(cells.length, COL_MAX);
  for (let index = 0; index < width; index += 1) {
    let label = String(cells[index] ?? "").trim();
    if (!label) label = columnName(index);
    const seen = used.get(label) || 0;
    used.set(label, seen + 1);
    if (seen) label = `${label} ${seen + 1}`;
    headers.push({ index, label });
  }
  return headers;
}

export function rowObject(row, headers) {
  const obj = {};
  for (const header of headers || []) {
    obj[header.label] = String((row && row[header.index]) ?? "").trim();
  }
  return obj;
}

/** One import object. Blank and repeated headers stay on their own columns. */
export function rowsFromGrid(grid) {
  const rowsIn = Array.isArray(grid) ? grid : [];
  if (!rowsIn.length) return { headers: [], columns: [], rows: [], map: {} };
  const columns = headerColumns(rowsIn[0]);
  const rows = [];
  for (let i = 1; i < rowsIn.length; i += 1) {
    const row = rowsIn[i] || [];
    let any = false;
    for (let c = 0; c < row.length; c += 1) {
      if (String(row[c] ?? "").trim()) {
        any = true;
        break;
      }
    }
    if (any) rows.push(rowObject(row, columns));
  }
  return { headers: columns.map((col) => col.label), columns, rows, map: {} };
}

export function rangeOf(ref) {
  const match = String(ref || "").trim().match(/^([A-Z]+)(\d+)(?::([A-Z]+)(\d+))?$/i);
  if (!match) return { rows: 0, cols: 0 };
  const startRow = Number(match[2]);
  const endRow = Number(match[4] || match[2]);
  const startCol = columnIndex(match[1]);
  const endCol = columnIndex(match[3] || match[1]);
  return {
    rows: Math.max(0, endRow - startRow + 1),
    cols: Math.max(0, endCol - startCol + 1),
  };
}

export function rangeTooBig(ref) {
  const size = rangeOf(ref);
  return size.rows > ROW_MAX || size.cols > COL_MAX;
}

export function fileTooBig(size) {
  return Number(size) > FILE_MAX;
}

/** True when this zip entry would pass the shared inflate budget. Does not record it. */
export function zipEntryAllowed(budget, compSize, plainSize) {
  const state = budget || freshZipBudget();
  const comp = Number(compSize) || 0;
  const plain = Number(plainSize) || 0;
  if (state.count + 1 > ZIP_ENTRIES) return false;
  if (comp > FILE_MAX || plain > INFLATE_MAX) return false;
  if (comp > 0 && plain / comp > ZIP_RATIO) return false;
  if (state.bytes + plain > INFLATE_MAX) return false;
  return true;
}

export function noteZipEntry(budget, compSize, plainSize) {
  const state = budget || freshZipBudget();
  const plain = Number(plainSize) || 0;
  if (!zipEntryAllowed(state, compSize, plain)) throw new Error(TOO_BIG);
  state.count += 1;
  state.bytes += plain;
  return state;
}

export function maxOf(values) {
  let top = null;
  for (const value of values || []) {
    const n = Number(value);
    if (!Number.isFinite(n)) continue;
    if (top === null || n > top) top = n;
  }
  return top === null ? 0 : top;
}

/** How many unmapped sheets get an AI job now. The rest wait for Map more. */
export function batchPlan(count, skipped) {
  const waiting = Math.max(0, Number(count) - Number(skipped || 0));
  const now = Math.min(MAP_BATCH, waiting);
  return { now, more: waiting > now };
}
