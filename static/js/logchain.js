/** Checks the activity log's chain. chainlog.py on the server writes it, and both must agree on the two forms. */

async function hashOf(text) {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(digest)].map((byte) => byte.toString(16).padStart(2, "0")).join("");
}

/** The first form. Rows saved before the second form keep it. */
function firstForm(row, prev) {
  const parts = [prev, row.ts || "", (row.wallet || "").toLowerCase(), row.action || "", row.target || "", row.details_ct || ""];
  if (row.rev) parts.push(String(row.rev));
  return parts.join("\n");
}

/** The second form covers the whole row. The names are in alphabetical order, as the server writes them. */
function secondForm(row, prev) {
  return JSON.stringify({
    action: String(row.action || ""),
    business_id: String(row.business_id || ""),
    details_ct: String(row.details_ct || ""),
    details_iv: String(row.details_iv || ""),
    prev_hash: prev,
    promise: String(row.promise || ""),
    rev: String(row.rev || ""),
    target: String(row.target || ""),
    ts: String(row.ts || ""),
    v: 2,
    wallet: String(row.wallet || "").toLowerCase(),
  });
}

export async function verifyChain(rows) {
  let prev = "GENESIS";
  for (const row of rows || []) {
    const stored = row.entry_hash || "";
    if ((row.prev_hash || "") !== prev || !stored) return false;
    if (stored !== await hashOf(secondForm(row, prev)) && stored !== await hashOf(firstForm(row, prev))) return false;
    prev = stored;
  }
  return true;
}
