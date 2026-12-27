const PAYMENT_KEYS = ["pay_site", "website", "account_number", "street", "city", "region", "postal", "country"];

export function paymentText(vendor) {
  return PAYMENT_KEYS.map((key) => String((vendor && vendor[key]) || "").trim().toLowerCase()).join("\n");
}

export async function paymentFingerprint(vendor) {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(paymentText(vendor)));
  return [...new Uint8Array(digest)].map((byte) => byte.toString(16).padStart(2, "0")).join("");
}
