/** Program tables (columns, menus, words, choices) are frozen here. The desk wipe leaves a frozen value alone. */

function own(value) {
  if (!value || typeof value !== "object") return false;
  const proto = Object.getPrototypeOf(value);
  return proto === Object.prototype || proto === null;
}

function parts(value) {
  if (value instanceof Set || value instanceof Map) return [...value.values()];
  if (Array.isArray(value)) return value;
  if (own(value)) return Object.values(value);
  return null;
}

function leaf(item, seen) {
  if (item == null) return false;
  const kind = typeof item;
  if (kind === "string" || kind === "number" || kind === "boolean") return true;
  if (kind !== "object") return false;
  if (Array.isArray(item) || own(item)) {
    const nested = parts(item);
    if (!nested || !nested.length) return true;
  }
  return isProgramTable(item, seen);
}

export function isProgramTable(value, seen = new Set()) {
  if (!value || typeof value !== "object" || seen.has(value)) return false;
  const list = parts(value);
  if (!list || !list.length) return false;
  seen.add(value);
  return list.every((item) => leaf(item, seen));
}

export function keep(value) {
  if (!isProgramTable(value) || Object.isFrozen(value)) return value;
  for (const item of parts(value)) keep(item);
  return Object.freeze(value);
}

export function frozenTable(value, seen = new Set()) {
  if (!value || typeof value !== "object") return true;
  if (seen.has(value)) return true;
  if (!Object.isFrozen(value)) return false;
  seen.add(value);
  const list = parts(value);
  if (!list) return true;
  return list.every((item) => frozenTable(item, seen));
}
