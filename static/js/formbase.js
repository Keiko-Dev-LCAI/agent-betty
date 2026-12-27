import { formatCents, formatLong } from "./format.js?v=20261225-13";
import { conflictText } from "./recordkind.js?v=20261225-13";

const SKIP = new Set(["rev", "updated_at"]);

function emptyValue(value) {
  return value == null || value === "" || value === false;
}

export function sameValue(left, right) {
  if (emptyValue(left) && emptyValue(right)) return true;
  const a = left === undefined ? null : left;
  const b = right === undefined ? null : right;
  return JSON.stringify(a) === JSON.stringify(b);
}

export function cloneRecord(row) {
  return JSON.parse(JSON.stringify(row || {}));
}

export function personRecord(drawn, typed) {
  const next = cloneRecord(drawn);
  for (const key of Object.keys(typed || {})) {
    if (SKIP.has(key)) continue;
    if (!sameValue(drawn ? drawn[key] : null, typed[key])) next[key] = typed[key];
  }
  next.rev = drawn ? drawn.rev : next.rev;
  return next;
}

export function overlayTyped(drawn, typed) {
  const next = cloneRecord(drawn);
  for (const key of Object.keys(typed || {})) {
    if (SKIP.has(key)) continue;
    if (drawn && Object.prototype.hasOwnProperty.call(drawn, key)) next[key] = typed[key];
  }
  return next;
}

export function changedLabels(current, latest, labels) {
  const names = [];
  for (const [key, label] of Object.entries(labels || {})) {
    const words = String(label || "").trim();
    if (!words) continue;
    if (!sameValue(current ? current[key] : null, latest ? latest[key] : null)) names.push(words);
  }
  return names;
}

export function refreshNotice(kind, writer, opened, latest, labels) {
  const names = changedLabels(opened, latest, labels);
  const changed = names.length ? names.join(", ") : "the saved copy";
  return `${conflictText(kind, writer, "yours")} Changed: ${changed}.`;
}

export function mergeOver(drawn, typed, latest, labels) {
  const record = cloneRecord(latest);
  const conflicts = [];
  const keys = new Set([...Object.keys(drawn || {}), ...Object.keys(typed || {})]);
  for (const key of keys) {
    if (SKIP.has(key)) continue;
    const base = drawn ? drawn[key] : null;
    const mine = typed ? typed[key] : null;
    const theirs = latest ? latest[key] : null;
    if (sameValue(base, mine)) continue;
    const words = labels && String(labels[key] || "").trim();
    if (words && !sameValue(base, theirs) && !sameValue(mine, theirs)) {
      conflicts.push({ field: key, label: words, yours: mine, theirs });
      continue;
    }
    record[key] = typed[key];
  }
  record.rev = latest ? latest.rev : record.rev;
  return { record, conflicts };
}

export function applyPicks(record, conflicts, picks) {
  const next = cloneRecord(record);
  for (const row of conflicts || []) {
    if (!picks || !Object.prototype.hasOwnProperty.call(picks, row.field)) continue;
    next[row.field] = picks[row.field];
  }
  return next;
}

export function holdClears(hold, openIds) {
  if (!hold || !hold.id) return false;
  return !(openIds || []).includes(hold.id);
}

// drawn is the snapshot { rev, kind, values, labels } or null when that record is not on screen.
export function refreshPlan(drawn, dirty, hold, latest, writer, typed) {
  if (!drawn) return { action: "placed" };
  const rev = Number(drawn.rev);
  const nextRev = Number(latest && latest.rev);
  if (Number.isFinite(rev) && Number.isFinite(nextRev) && nextRev <= rev) return { action: "kept" };
  if (!dirty) return { action: "replaced" };
  if (hold && hold.id === latest.id && Number(hold.rev) === nextRev) return { action: "told", again: true };
  const notice = refreshNotice(drawn.kind, writer, drawn.values, latest, drawn.labels || {});
  return { action: "told", notice };
}

function clip(text) {
  const shown = String(text);
  return shown.length > 80 ? `${shown.slice(0, 80)}…` : shown;
}

function listNames(value) {
  const parts = [];
  for (const item of value) {
    if (item == null || item === "") continue;
    if (typeof item === "string" || typeof item === "number") {
      parts.push(String(item));
      continue;
    }
    if (typeof item === "object") {
      const name = String(item.name || item.label || item.title || "").trim();
      if (name) parts.push(name);
    }
  }
  return parts.join(", ");
}

function savedLoginName(value, logins) {
  const key = String(value ?? "");
  if (!key || !Array.isArray(logins)) return "";
  const row = logins.find((item) => item && String(item.id) === key);
  if (!row) return "";
  return String(row.label || row.name || "").trim();
}

function moneyText(value) {
  if (typeof value === "number" && Number.isFinite(value)) return formatCents(value);
  if (typeof value === "string" && /^-?\d+$/.test(value.trim())) return formatCents(value.trim());
  return "";
}

export function showValue(value, field, logins) {
  if (value == null || value === "") return "(empty)";
  const key = String(field || "");
  if (Array.isArray(value)) {
    const names = listNames(value);
    return names ? clip(names) : "(empty)";
  }
  if (key === "login_id" || key.endsWith("_login_id")) {
    return savedLoginName(value, logins) || "a saved login";
  }
  if (key.endsWith("_cents")) {
    const money = moneyText(value);
    if (money) return money;
  }
  if ((key.endsWith("_date") || key === "date" || key === "due" || key === "last_paid") && typeof value !== "boolean") {
    const dated = formatLong(value);
    if (dated) return dated;
  }
  if (typeof value === "string" || typeof value === "number" || typeof value === "boolean") return clip(value);
  if (typeof value === "object") {
    const named = String(value.name || value.label || "").trim();
    if (named) return clip(named);
  }
  return "a saved value";
}
