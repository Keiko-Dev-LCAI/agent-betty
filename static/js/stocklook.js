import { parseNumber, shortfallOf, stockTone, updatedLabel, vendorMatch } from "./office.js?v=20261225-13";

const STOCK_KINDS = new Set(["inventory", "purchase_orders", "price_list"]);

function textOf(value) {
  return String(value == null ? "" : value).trim();
}

export function knownCount(value) {
  if (value == null) return "not known";
  const text = textOf(value);
  if (!text) return "not known";
  const number = parseNumber(text);
  if (number === null) return null;
  return String(number);
}

function placeOf(row) {
  const where = textOf(row && row.location);
  if (where) return where;
  return [row && row.file, row && row.sheet].filter(Boolean).join(" / ");
}

function rowKey(row) {
  if (row && row.id) return String(row.id);
  return [row && row.file, row && row.sheet, row && row.source_row, row && row.item_name, row && row.location].map((part) => String(part || "")).join("|");
}

function itemLabel(row) {
  const name = textOf(row && row.name) || "That item";
  return row && row.place ? `${name} at ${row.place}` : name;
}

function stockRows(rows) {
  return (rows || []).filter((row) => row && STOCK_KINDS.has(row.kind));
}

export function readSnapshot(rows) {
  return stockRows(rows).map((row) => ({
    id: rowKey(row),
    name: textOf(row.item_name) || "That item",
    place: placeOf(row),
    file: textOf(row.file),
    tone: stockTone(row),
    on: knownCount(row.quantity_on_hand),
    order: knownCount(row.quantity_on_order),
    reorder: knownCount(row.reorder_point),
    supplier: textOf(row.supplier),
    shortfall: shortfallOf(row),
  }));
}

function countsOf(row) {
  const parts = [];
  if (row.on !== null) parts.push(`On hand ${row.on}`);
  if (row.order !== null) parts.push(`On order ${row.order}`);
  if (row.reorder !== null) parts.push(`Reorder point ${row.reorder}`);
  return parts.join(". ");
}

function pushOnce(list, line) {
  if (line && !list.includes(line)) list.push(line);
}

export function stockLook(previous, rows, opts) {
  const options = opts || {};
  const prior = Array.isArray(previous) ? previous : null;
  if (options.deskOpen === false) {
    return {
      open: false,
      lines: [],
      ages: [],
      unread: [],
      closed: "The desk is closed. This check is not running.",
      snap: prior || [],
    };
  }
  const current = readSnapshot(rows);
  const beforeById = new Map((prior || []).map((row) => [row.id, row]));
  const first = !prior;
  const lines = [];
  const unread = [];
  for (const line of options.unread || []) pushOnce(unread, String(line || ""));
  for (const row of current) {
    if (row.on === null) pushOnce(unread, `${itemLabel(row)} could not be read. On hand was not a number.`);
    if (row.order === null) pushOnce(unread, `${itemLabel(row)} could not be read. On order was not a number.`);
    if (row.reorder === null) pushOnce(unread, `${itemLabel(row)} could not be read. The reorder point was not a number.`);
    const before = beforeById.get(row.id);
    const bits = [];
    if (!first && before) {
      if (row.tone === "out" && before.tone !== "out") bits.push(`${itemLabel(row)} ran out.`);
      else if (row.tone === "low" && before.tone !== "low" && before.tone !== "out") bits.push(`${itemLabel(row)} became low.`);
      else if ((before.tone === "low" || before.tone === "out") && row.tone === "" && row.on !== "not known" && row.on !== null) {
        bits.push(`${itemLabel(row)} is back in stock.`);
      }
    } else if (row.tone === "out") bits.push(`${itemLabel(row)} is out.`);
    else if (row.tone === "low") bits.push(`${itemLabel(row)} is low.`);
    if (row.shortfall > 0 && !row.supplier) bits.push(`${itemLabel(row)} has no supplier, so no draft was made.`);
    if (!bits.length && row.on === "not known") {
      lines.push(`${itemLabel(row)}: on hand is not known.`);
      continue;
    }
    if (bits.length) {
      const counts = countsOf(row);
      lines.push(`${bits.join(" ")}${counts ? ` ${counts}.` : ""}`.replace(/\s+/g, " ").trim());
    }
  }
  const removed = [];
  for (const path of options.removed || []) {
    const name = textOf(path);
    if (name) pushOnce(removed, name);
  }
  for (const path of removed) lines.push(`${path} was removed. Betty could not read it this time.`);
  if (!first) {
    const nowIds = new Set(current.map((row) => row.id));
    const goneFiles = new Set(removed);
    for (const before of prior || []) {
      if (!before || nowIds.has(before.id)) continue;
      if (before.file && goneFiles.has(before.file)) continue;
      if (before.tone === "low" || before.tone === "out") lines.push(`${itemLabel(before)} is not in the spreadsheet now.`);
    }
  }
  if (!lines.length && !unread.length) {
    lines.push(first ? "Nothing is low." : "Nothing became low or ran out since the last check.");
  }
  const ages = [];
  const now = Number(options.now) || Date.now();
  for (const file of options.files || []) {
    const path = textOf(file && file.path) || "The spreadsheet";
    const modified = Number(file && file.modified);
    if (!Number.isFinite(modified) || modified <= 0) ages.push(`${path}: the age of this spreadsheet is not known.`);
    else ages.push(`${path}: ${updatedLabel(modified, now)}`);
  }
  return { open: true, lines, ages, unread, closed: "", snap: current };
}

export function stockMorning(look, helperId) {
  if (!look) return [];
  const lines = [].concat(look.lines || [], look.unread || [], look.ages || []).filter(Boolean);
  const href = `#/helpers/${encodeURIComponent(helperId || "")}`;
  return lines.map((line) => ({ title: String(line), href, verb: "Open" }));
}

export function draftPlan(rows, vendors, drafts) {
  const low = (rows || []).filter((row) => (row.kind === "inventory" || row.kind === "purchase_orders") && shortfallOf(row) > 0);
  const groups = new Map();
  for (const row of low) {
    const key = textOf(row.supplier);
    const list = groups.get(key) || [];
    list.push(row);
    groups.set(key, list);
  }
  const missing = [];
  const make = [];
  const skip = [];
  for (const [supplier, list] of groups) {
    const vendor = supplier ? vendorMatch({ vendor_name: supplier }, vendors) : null;
    if (!vendor) {
      missing.push(supplier || "a supplier");
      continue;
    }
    let amount = 0;
    const notes = [];
    for (const row of list) {
      const count = shortfallOf(row);
      const cost = parseNumber(row.unit_cost) || 0;
      amount += Math.round(cost * count * 100);
      notes.push(`${textOf(row.item_name) || "Item"} x ${count}`);
    }
    const text = notes.join("; ");
    const existing = (drafts || []).find((draft) => draft
      && draft.vendor_id === vendor.id
      && !draft.billed_id
      && String(draft.status || "Draft") === "Draft"
      && String(draft.notes || "") === text
      && Number(draft.amount_cents) === amount);
    if (existing) skip.push(existing.id || text);
    else make.push({ vendorId: vendor.id, amountCents: amount, notes: text, lines: notes });
  }
  return { make, skip, missing };
}
