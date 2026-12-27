import { keep } from "./program.js?v=20261225-13";

const PIECE = 32 * 1024;

function amount(n) {
  const value = Math.max(0, Number(n) || 0);
  if (value >= 1024 * 1024) return `${Math.floor(value / (1024 * 1024))} MB`;
  if (value >= 1024) return `${Math.floor(value / 1024)} KB`;
  return `${value} bytes`;
}

export function usageSentence(used, cap) {
  const line = `Used ${amount(used)} of ${amount(cap)}`;
  const full = Number(cap) === 0 || (Number(cap) > 0 && Number(used) * 5 >= Number(cap) * 4);
  return full ? `${line}. Papers are nearly full.` : line;
}

export function pieceCount(size) {
  const n = Math.ceil((Number(size) || 0) / PIECE);
  return n < 1 ? 1 : n;
}

export function nextMissing(have, count) {
  const got = new Set(have || []);
  const last = Number(count) || 0;
  for (let n = 0; n < last; n += 1) {
    if (!got.has(n)) return n;
  }
  return -1;
}

export async function loadCabinet(call) {
  const cards = await call("/api/papers");
  const text = await call("/api/papers/text");
  return { cards: (cards && cards.papers) || [], text: (text && text.papers) || [] };
}

export function filesToMove(docs) {
  const files = (docs && docs.files) || [];
  const linked = new Set();
  for (const vendor of (docs && docs.vendors) || []) {
    if (vendor && vendor.w9_file_id) linked.add(vendor.w9_file_id);
  }
  return files.filter((row) => row && row.data && !row.adopted).map((row) => ({
    id: row.id,
    name: row.name || "",
    data: row.data,
    w9: linked.has(row.id),
  }));
}

export function ownerWrap(packed) {
  return { holder: "owner", iv: "cGFja2VkLWl2MTI=", wrapped: packed };
}

export const FIRST_DRAWERS = keep([
  ["leases", "Leases"],
  ["contracts", "Contracts"],
  ["insurance", "Insurance"],
  ["taxes", "Taxes"],
  ["planfile", "Business plan"],
  ["newhire", "New hire papers"],
  ["accident", "Accident reports"],
  ["unemploy", "Unemployment claims"],
  ["handbook", "Employee handbook"],
  ["otherbox", "Other"],
]);

export const HANDBOOK = "handbook";
export const ACCESS_NOTE = "They may still have papers they already saved or printed.";
