/** Stable record ids in the server's accepted character class. */

const ACCEPTED = /^[A-Za-z0-9_-]{1,80}$/;

function fnv1a64(text, seed) {
  let hash = BigInt(seed);
  const prime = 0x100000001b3n;
  const mask = (1n << 64n) - 1n;
  for (const ch of Array.from(String(text))) {
    hash ^= BigInt(ch.codePointAt(0));
    hash = (hash * prime) & mask;
  }
  return hash.toString(16).padStart(16, "0");
}

export function recordStoreId(key) {
  const text = String(key ?? "");
  if (ACCEPTED.test(text)) return text;
  const body = fnv1a64(text, "0xcbf29ce484222325") + fnv1a64(text, "0x84222325cbf29ce4");
  return ("r" + body).slice(0, 80);
}

/** The app keeps the readable key when it is the key that was stored. */
export function readableRecordId(storedId, bodyId) {
  const stored = String(storedId ?? "");
  const readable = typeof bodyId === "string" ? bodyId : "";
  if (readable && recordStoreId(readable) === stored) return readable;
  return stored;
}
