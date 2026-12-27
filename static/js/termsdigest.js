/** HMAC of pay terms under a key derived from the business vault key. */

const SALT = new TextEncoder().encode("AgentBetty.hkdf.v1");
const INFO = new TextEncoder().encode("betty-bill-terms-v1");

/** Same rule as alerts.js invoiceKey: letters and digits, upper case. */
export function invoiceKey(value) {
  return String(value || "").replace(/[^A-Za-z0-9]/g, "").toUpperCase();
}

function collapse(value) {
  return String(value || "").normalize("NFC").split(/\s+/).filter(Boolean).join(" ");
}

async function sha256Hex(text) {
  const bits = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(bits)].map((byte) => byte.toString(16).padStart(2, "0")).join("");
}

export function payHost(value) {
  const text = String(value || "").trim();
  if (!text || text.includes("\\")) return "";
  let parsed;
  try {
    parsed = new URL(text.includes("://") ? text : `https://${text}`);
  } catch {
    return "";
  }
  if (parsed.username || parsed.password) return "";
  if (parsed.protocol !== "http:" && parsed.protocol !== "https:") return "";
  return String(parsed.hostname || "").toLowerCase().replace(/\.$/, "");
}

async function accountFingerprint(account) {
  return sha256Hex(String(account || "").split(/\s+/).filter(Boolean).join(""));
}

async function canonical(payee, invoice, site, account) {
  return [
    "v1",
    collapse(payee),
    invoiceKey(invoice),
    payHost(site),
    await accountFingerprint(account),
  ].join("\n");
}

async function hmacHex(keyBytes, text) {
  const key = await crypto.subtle.importKey(
    "raw",
    keyBytes,
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"],
  );
  const sig = await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(text));
  return [...new Uint8Array(sig)].map((byte) => byte.toString(16).padStart(2, "0")).join("");
}

async function derivedKey(rawBytes) {
  const material = await crypto.subtle.importKey("raw", rawBytes, "HKDF", false, ["deriveBits"]);
  const bits = await crypto.subtle.deriveBits(
    { name: "HKDF", hash: "SHA-256", salt: SALT, info: INFO },
    material,
    256,
  );
  return new Uint8Array(bits);
}

export async function termsDigestRaw(rawBytes, fields) {
  const key = await derivedKey(rawBytes);
  const text = await canonical(fields.payee, fields.invoice, fields.site, fields.account);
  return hmacHex(key, text);
}

export async function termsDigest(bdk, fields) {
  const raw = new Uint8Array(await crypto.subtle.exportKey("raw", bdk));
  return termsDigestRaw(raw, fields);
}
