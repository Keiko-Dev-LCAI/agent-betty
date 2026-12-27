/** One write choice: PUT with the stored rev, or POST when the id is new. */

export function storedRev(value) {
  if (value === null || value === undefined || value === false || value === true) return null;
  if (typeof value === "string" && value.trim() === "") return null;
  const number = Number(value);
  if (!Number.isInteger(number) || number < 1) return null;
  return number;
}

export function planWrite(body, stored, serverRow) {
  const known = stored || serverRow || null;
  const id = (body && body.id) || (known && known.id) || "";
  if (!known) return { method: "POST", id, rev: null };
  const rev = storedRev(body && body.rev) || storedRev(known.rev);
  return { method: "PUT", id, rev };
}

/** The poll result is the only place the cursor moves. */
export function cursorFromPoll(payloadSeq) {
  const number = Number(payloadSeq);
  if (!Number.isInteger(number) || number < 0) return null;
  return number;
}

export function freshUploadId(prefix) {
  const stem = String(prefix || "file").replace(/[^A-Za-z0-9]/g, "").slice(0, 12) || "file";
  let rand = "";
  if (globalThis.crypto && typeof crypto.randomUUID === "function") {
    rand = crypto.randomUUID().replace(/-/g, "");
  } else {
    rand = `${Date.now().toString(36)}${Math.floor(Math.random() * 1e9).toString(36)}`;
  }
  return `${stem}-${rand}`.slice(0, 80);
}

/** A new file id. The previous id stays on the record. */
export function withFileHistory(record, field, freshId) {
  const next = { ...(record || {}) };
  const oldId = String((record && record[field]) || "");
  next[field] = freshId;
  if (!oldId || oldId === freshId) return next;
  const history = Array.isArray(next.history) ? next.history.slice() : [];
  history.push(oldId);
  next.history = history;
  return next;
}
