import { keep } from "./program.js?v=20261225-13";
import { TOO_BIG, freshZipBudget, noteZipEntry, zipEntryAllowed } from "./sheetread.js?v=20261225-13";
import { shownFields } from "./customize.js?v=20261225-13";
import { billMoney, dollarCents, excelSerial, exportFileName, formatCents, formatLong, last4, todayYMD } from "./format.js?v=20261225-13";
import { billFacts } from "./owed.js?v=20261225-13";

export const BILL_COLUMNS = keep([
  ["vendor", "Vendor"],
  ["invoice", "Invoice #"],
  ["invoice_date", "Invoice date"],
  ["received", "Date received"],
  ["amount", "Amount"],
  ["due", "Due date"],
  ["terms", "Terms"],
  ["category", "Category"],
  ["status", "Status"],
  ["paid_date", "Paid date"],
  ["conf", "Conf #"],
  ["approved", "Approved by"],
  ["late", "Days late"],
  ["notes", "Notes"],
]);

export const VENDOR_COLUMNS = keep([
  ["name", "Name"],
  ["dba", "DBA"],
  ["type", "Type"],
  ["remit", "Remit-to address"],
  ["phone", "Phone"],
  ["fax", "Fax"],
  ["email", "Email"],
  ["website", "Website"],
  ["contact", "Main contact"],
  ["others", "Other contacts count"],
  ["account", "Our account #"],
  ["terms", "Terms"],
  ["category", "Default category"],
  ["form1099", "1099"],
  ["w9", "W-9 on file"],
  ["tax", "Tax ID"],
  ["billed", "Total billed"],
  ["paid", "Total paid"],
  ["open", "Open balance"],
  ["last_paid", "Last paid date"],
  ["notes", "Notes"],
  ["active", "Active"],
]);

export function billColumns(customize) {
  const extra = shownFields(customize, "bill").map((field) => [`c_${field.id}`, field.name]);
  return [...BILL_COLUMNS, ...extra];
}

export function vendorColumns(customize) {
  const extra = shownFields(customize, "vendor").map((field) => [`c_${field.id}`, field.name]);
  return [...VENDOR_COLUMNS, ...extra];
}

function attachCustom(row, record, customize, kind) {
  const custom = (record && record.custom) || {};
  for (const field of shownFields(customize, kind)) {
    row[`c_${field.id}`] = custom[field.id] ?? "";
  }
  return row;
}

const DATE_KEYS = new Set(["invoice_date", "received", "due", "paid_date", "last_paid"]);
const MONEY_KEYS = new Set(["amount", "billed", "paid", "open"]);

export function guardCell(value) {
  if (typeof value === "number") return value;
  const text = String(value ?? "");
  if (/^[=+\-@\t\r]/.test(text)) return `'${text}`;
  return text;
}

export function loadSheetPrefs() {
  let hidden = [];
  let sort = [{ key: "due", dir: "asc" }];
  try {
    hidden = JSON.parse(localStorage.getItem("ab.sheet.cols") || "[]");
    const saved = JSON.parse(localStorage.getItem("ab.sheet.sort") || "null");
    if (Array.isArray(saved) && saved.length) sort = saved;
  } catch {
    hidden = [];
  }
  return { hidden, sort };
}

export function saveSheetPrefs(sheet) {
  localStorage.setItem("ab.sheet.cols", JSON.stringify(sheet.hidden || []));
  localStorage.setItem("ab.sheet.sort", JSON.stringify(sheet.sort || []));
}

function vendorOf(vendors, id) {
  return vendors.find((vendor) => vendor.id === id) || {};
}

function address(vendor) {
  return [vendor.street, vendor.city, vendor.region, vendor.postal, vendor.country].filter(Boolean).join(", ");
}

function contactLine(vendor) {
  const person = (vendor.contacts || [])[0];
  if (!person) return "";
  return [person.name, person.role, person.phone, person.email].filter(Boolean).join(", ");
}

function noteOf(bill) {
  const note = String((bill && bill.notes) || "").trim();
  if (!bill || String(bill.kind || "") !== "lcai") return note;
  const label = billMoney(bill);
  if (!note) return label;
  return note.includes(label) ? note : `${note} · ${label}`;
}

export function billRows(bills, vendors, today, activity, customize) {
  return bills.filter((bill) => String(bill.status || "") !== "Draft" && !bill.draft).map((bill) => {
    const vendor = vendorOf(vendors, bill.vendor_id);
    const facts = billFacts(bill, today, activity);
    return attachCustom({
      id: bill.id,
      vendor_id: bill.vendor_id,
      vendor: vendor.legal_name || "",
      invoice: bill.invoice_number || "",
      invoice_date: bill.invoice_date || "",
      received: bill.date_received || "",
      amount: dollarCents(bill),
      due: bill.due_date || "",
      terms: vendor.terms || "",
      category: bill.category || vendor.category || "",
      status: facts.label,
      stored_status: String(bill.status || "Unpaid"),
      paid_date: bill.paid_date || "",
      conf: bill.conf_number || "",
      approved: bill.approved_by || "",
      late: facts.daysLate == null ? "" : facts.daysLate,
      notes: noteOf(bill),
      overdue: facts.overdue,
      owed: facts.owed,
      state: facts.state,
    }, bill, customize, "bill");
  });
}

export function vendorRows(vendors, bills, activity, customize) {
  return vendors.map((vendor) => {
    const mine = bills.filter((bill) => bill.vendor_id === vendor.id);
    const billed = mine.reduce((sum, bill) => sum + dollarCents(bill), 0);
    const paidBills = mine.filter((bill) => billFacts(bill, "", activity).state === "paid");
    const paid = paidBills.reduce((sum, bill) => sum + dollarCents(bill), 0);
    const last = paidBills.map((bill) => bill.paid_date).filter(Boolean).sort().pop() || "";
    return attachCustom({
      id: vendor.id,
      name: vendor.legal_name || "",
      dba: vendor.dba || "",
      type: vendor.vendor_type || "",
      remit: address(vendor),
      phone: vendor.phone || "",
      fax: vendor.fax || "",
      email: vendor.email || "",
      website: vendor.website || "",
      contact: contactLine(vendor),
      others: Math.max(0, (vendor.contacts || []).length - 1),
      account: vendor.account_number || "",
      terms: vendor.terms || "",
      category: vendor.category || "",
      form1099: vendor.form_1099 ? "Yes" : "No",
      w9: vendor.w9_on_file ? `Yes ${vendor.w9_date || ""}`.trim() : "No",
      tax: last4(vendor.tax_id),
      billed,
      paid,
      open: billed - paid,
      last_paid: last,
      notes: vendor.notes || "",
      active: vendor.active === false ? "No" : "Yes",
    }, vendor, customize, "vendor");
  });
}

function compareValue(key, a, b) {
  const left = a[key];
  const right = b[key];
  if (DATE_KEYS.has(key)) return String(left || "9999-99-99").localeCompare(String(right || "9999-99-99"));
  if (MONEY_KEYS.has(key) || key === "late" || key === "others") return (Number(left) || 0) - (Number(right) || 0);
  return String(left || "").localeCompare(String(right || ""), undefined, { numeric: true, sensitivity: "base" });
}

export function sortRows(rows, sort) {
  const keys = sort && sort.length ? sort : [{ key: "due", dir: "asc" }];
  return [...rows].sort((a, b) => {
    for (const key of keys) {
      const diff = compareValue(key.key, a, b);
      if (diff) return key.dir === "desc" ? -diff : diff;
    }
    return 0;
  });
}

function statusChosen(row, wanted) {
  if (!wanted) return true;
  const state = String(row.state || "");
  if (wanted === "Open") return state !== "paid";
  if (wanted === "Paid") return state === "paid";
  const stored = String(row.stored_status || "");
  const label = String(row.status || "");
  if (wanted === "Approved") return state === "approved" || stored.startsWith("Approved") || label.startsWith("Approved");
  if (wanted === "Overdue") return state === "overdue" || label === "Overdue" || stored === "Overdue";
  return label === wanted || stored === wanted;
}

export function filterBills(rows, filters, today) {
  return rows.filter((row) => {
    if (filters.vendors && filters.vendors.length && !filters.vendors.includes(row.vendor_id)) return false;
    if (!statusChosen(row, filters.status)) return false;
    if (filters.dueFrom && row.due && row.due < filters.dueFrom) return false;
    if (filters.dueTo && row.due && row.due > filters.dueTo) return false;
    if (filters.paidFrom && (!row.paid_date || row.paid_date < filters.paidFrom)) return false;
    if (filters.paidTo && (!row.paid_date || row.paid_date > filters.paidTo)) return false;
    if (filters.q) {
      const custom = Object.keys(row).filter((key) => key.startsWith("c_")).map((key) => row[key]).join(" ");
      const hay = `${row.vendor} ${row.invoice} ${row.notes} ${row.category} ${custom}`.toLowerCase();
      if (!hay.includes(filters.q.toLowerCase())) return false;
    }
    if (filters.view === "unpaid") return row.state !== "paid";
    if (filters.view === "overdue") return row.state === "overdue";
    if (filters.view === "month") return row.state === "paid" && row.paid_date.startsWith(today.slice(0, 7));
    if (filters.view === "year") return row.state === "paid" && row.paid_date.startsWith(today.slice(0, 4));
    return true;
  });
}

export function totals(rows) {
  let amount = 0;
  let paid = 0;
  let unpaid = 0;
  for (const row of rows) {
    amount += row.amount || 0;
    if (row.state !== "paid") unpaid += row.amount || 0;
    else paid += row.amount || 0;
  }
  return { count: rows.length, amount, paid, unpaid };
}

function centsNumber(cents) {
  const sign = cents < 0 ? -1 : 1;
  const abs = Math.abs(Number(cents) || 0);
  return sign * (Math.floor(abs / 100) + (abs % 100) / 100);
}

function sheetFromRows(columns, rows, preface) {
  const top = (preface || []).map((line) => [guardCell(line)]);
  const header = columns.map((col) => guardCell(col[1]));
  const body = rows.map((row) => columns.map((col) => {
    if (MONEY_KEYS.has(col[0])) return centsNumber(row[col[0]]);
    if (DATE_KEYS.has(col[0])) return row[col[0]] || "";
    if (col[0] === "late" || col[0] === "others") return row[col[0]] === "" ? "" : Number(row[col[0]]);
    return guardCell(row[col[0]]);
  }));
  const headerRow = top.length;
  const ws = window.XLSX.utils.aoa_to_sheet([...top, header, ...body]);
  const range = window.XLSX.utils.decode_range(ws["!ref"]);
  for (let r = headerRow + 1; r <= range.e.r; r += 1) {
    columns.forEach((col, c) => {
      const addr = window.XLSX.utils.encode_cell({ r, c });
      const cell = ws[addr];
      if (!cell || cell.v === "" || cell.v === undefined) return;
      if (MONEY_KEYS.has(col[0]) && typeof cell.v === "number") cell.z = '"$"#,##0.00';
      if (DATE_KEYS.has(col[0]) && typeof cell.v === "string" && /^\d{4}-\d{2}-\d{2}$/.test(cell.v)) {
        const serial = excelSerial(cell.v);
        cell.t = "n";
        cell.v = serial;
        cell.z = "yyyy-mm-dd";
      }
    });
  }
  ws["!freeze"] = { xSplit: 0, ySplit: headerRow + 1 };
  const tableRef = window.XLSX.utils.encode_range({ s: { r: headerRow, c: 0 }, e: range.e });
  ws["!autofilter"] = { ref: tableRef };
  ws["!cols"] = columns.map((col) => ({ wch: Math.max(14, col[1].length + 2) }));
  for (let c = 0; c <= range.e.c; c += 1) {
    const addr = window.XLSX.utils.encode_cell({ r: headerRow, c });
    if (ws[addr]) ws[addr].s = { font: { bold: true } };
  }
  return ws;
}

function trigger(filename, bytes, type) {
  const blob = new Blob([bytes], { type });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function exportCells(columns, row) {
  return columns.map((col) => {
    const value = row[col[0]];
    return value === undefined || value === null ? "" : value;
  });
}

export async function exportWorkbook({ bills, vendors, byVendor, tab, legalName, rangeLabel, businessName, day, billColumns: billCols, vendorColumns: vendorCols, note }) {
  const preface = [...(note ? [note] : []), legalName || businessName || "Your business", rangeLabel || day || "", ""];
  const billHeader = billCols && billCols.length ? billCols : BILL_COLUMNS;
  const vendorHeader = vendorCols && vendorCols.length ? vendorCols : VENDOR_COLUMNS;
  const book = window.XLSX.utils.book_new();
  window.XLSX.utils.book_append_sheet(book, sheetFromRows(billHeader, bills, preface), "Bills");
  window.XLSX.utils.book_append_sheet(book, sheetFromRows(vendorHeader, vendors, preface), "Vendors");
  if (byVendor) {
    const grouped = [];
    const names = [...new Set(bills.map((row) => row.vendor))];
    for (const name of names) {
      const mine = bills.filter((row) => row.vendor === name);
      grouped.push(...mine);
      const sum = totals(mine);
      grouped.push({
        vendor: `${name} subtotal`, invoice: "", invoice_date: "", received: "", amount: sum.amount,
        due: "", terms: "", category: "", status: "", paid_date: "", conf: "", approved: "", late: "", notes: `${sum.count} bills`,
      });
    }
    window.XLSX.utils.book_append_sheet(book, sheetFromRows(billHeader, grouped, preface), "By vendor");
  }
  const out = window.XLSX.write(book, { bookType: "xlsx", type: "array", cellStyles: true, bookSST: true });
  const frozen = await freezeHeader(new Uint8Array(out), preface.length + 1);
  const stamp = day || todayYMD();
  const name = `${exportFileName(businessName || legalName, tab === "vendors" ? "vendors" : "bills", stamp)}.xlsx`;
  trigger(name, frozen, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet");
}

const CRC_TABLE = new Uint32Array(256);
for (let n = 0; n < 256; n += 1) {
  let c = n;
  for (let k = 0; k < 8; k += 1) c = (c & 1) ? (0xedb88320 ^ (c >>> 1)) : (c >>> 1);
  CRC_TABLE[n] = c >>> 0;
}

function crc32(bytes) {
  let c = 0xffffffff;
  for (const byte of bytes) c = CRC_TABLE[(c ^ byte) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

async function inflateRaw(data) {
  const stream = new Blob([data]).stream().pipeThrough(new DecompressionStream("deflate-raw"));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}

async function deflateRaw(data) {
  const stream = new Blob([data]).stream().pipeThrough(new CompressionStream("deflate-raw"));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}

export async function unzip(bytes) {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const files = [];
  const budget = freshZipBudget();
  let offset = 0;
  while (offset + 30 <= bytes.length && view.getUint32(offset, true) === 0x04034b50) {
    const headerAt = offset;
    const flags = view.getUint16(offset + 6, true);
    const method = view.getUint16(offset + 8, true);
    let compSize = view.getUint32(offset + 18, true);
    const declared = view.getUint32(headerAt + 22, true);
    if (declared && !zipEntryAllowed(budget, compSize, declared)) throw new Error(TOO_BIG);
    const nameLen = view.getUint16(offset + 26, true);
    const extraLen = view.getUint16(offset + 28, true);
    const nameStart = offset + 30;
    const name = new TextDecoder().decode(bytes.subarray(nameStart, nameStart + nameLen));
    let dataStart = nameStart + nameLen + extraLen;
    if (flags & 0x8) {
      const marker = [0x50, 0x4b, 0x07, 0x08];
      let end = dataStart;
      while (end + 4 <= bytes.length && !(bytes[end] === marker[0] && bytes[end + 1] === marker[1] && bytes[end + 2] === marker[2] && bytes[end + 3] === marker[3])) end += 1;
      compSize = end - dataStart;
      dataStart = nameStart + nameLen + extraLen;
      offset = end + 16;
    } else {
      offset = dataStart + compSize;
    }
    const packed = bytes.subarray(dataStart, dataStart + compSize);
    const data = method === 8 ? await inflateRaw(packed) : packed;
    noteZipEntry(budget, compSize, data.length);
    files.push({ name, data });
  }
  return files;
}

function concat(parts) {
  const size = parts.reduce((sum, part) => sum + part.length, 0);
  const out = new Uint8Array(size);
  let offset = 0;
  for (const part of parts) {
    out.set(part, offset);
    offset += part.length;
  }
  return out;
}

function u16(value) {
  return new Uint8Array([value & 255, (value >> 8) & 255]);
}

function u32(value) {
  return new Uint8Array([value & 255, (value >> 8) & 255, (value >> 16) & 255, (value >> 24) & 255]);
}

async function zip(files) {
  const locals = [];
  const centrals = [];
  let offset = 0;
  for (const file of files) {
    const name = new TextEncoder().encode(file.name);
    const data = file.data;
    const packed = await deflateRaw(data);
    const crc = crc32(data);
    const local = concat([
      u32(0x04034b50), u16(20), u16(0), u16(8), u16(0), u16(0), u32(crc),
      u32(packed.length), u32(data.length), u16(name.length), u16(0), name, packed,
    ]);
    const central = concat([
      u32(0x02014b50), u16(20), u16(20), u16(0), u16(8), u16(0), u16(0), u32(crc),
      u32(packed.length), u32(data.length), u16(name.length), u16(0), u16(0), u16(0), u16(0), u32(0), u32(offset), name,
    ]);
    locals.push(local);
    centrals.push(central);
    offset += local.length;
  }
  const central = concat(centrals);
  const end = concat([
    u32(0x06054b50), u16(0), u16(0), u16(files.length), u16(files.length), u32(central.length), u32(offset), u16(0),
  ]);
  return concat([...locals, central, end]);
}

export function frozenSheetXml(xml, split, selected) {
  const row = Number(split) + 1;
  const flag = selected === "0" ? "0" : "1";
  const pane = `<sheetViews><sheetView workbookViewId="0" tabSelected="${flag}"><pane xSplit="0" ySplit="${split}" topLeftCell="A${row}" activePane="bottomLeft" state="frozen"/><selection pane="bottomLeft" activeCell="A${row}" sqref="A${row}"/></sheetView></sheetViews>`;
  if (String(xml || "").includes("<sheetViews")) return xml.replace(/<sheetViews[\s\S]*?<\/sheetViews>/, pane);
  return String(xml || "").replace("<sheetData", `${pane}<sheetData`);
}

async function freezeHeader(bytes, split) {
  const files = await unzip(bytes);
  for (const file of files) {
    if (!/^xl\/worksheets\/sheet\d+\.xml$/.test(file.name)) continue;
    const selected = /sheet1\.xml$/.test(file.name) ? "1" : "0";
    const xml = frozenSheetXml(new TextDecoder().decode(file.data), split, selected);
    file.data = new TextEncoder().encode(xml);
  }
  return zip(files);
}

export function rowsToSheet(columns, rows, preface) {
  return sheetFromRows(columns, rows, preface);
}

export async function tableWorkbook(sheets, prefaceLength) {
  const book = window.XLSX.utils.book_new();
  for (const item of sheets || []) window.XLSX.utils.book_append_sheet(book, item.sheet, item.name);
  const out = window.XLSX.write(book, { bookType: "xlsx", type: "array", cellStyles: true, bookSST: true });
  return freezeHeader(new Uint8Array(out), Number(prefaceLength) + 1);
}

function csvEscape(value) {
  const guarded = guardCell(value);
  const text = typeof guarded === "number" ? String(guarded) : String(guarded);
  return `"${text.replace(/"/g, '""')}"`;
}

export function exportCsv(columns, rows, filename, preface) {
  const lines = (preface || []).map((line) => csvEscape(line));
  lines.push(columns.map((col) => csvEscape(col[1])).join(","));
  for (const row of rows) {
    lines.push(columns.map((col) => {
      if (MONEY_KEYS.has(col[0])) return csvEscape(formatCents(row[col[0]]));
      return csvEscape(row[col[0]] ?? "");
    }).join(","));
  }
  const csv = `\uFEFF${lines.join("\r\n")}`;
  trigger(filename, new TextEncoder().encode(csv), "text/csv;charset=utf-8");
}

export function displayCell(key, value) {
  if (MONEY_KEYS.has(key)) return formatCents(value || 0);
  if (DATE_KEYS.has(key)) return formatLong(value);
  return value ?? "";
}
