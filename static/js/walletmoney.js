export const RECEIPT_STAMP = "Receipt stamp";
export const DEMO_STAMP_LINE = "The receipt stamp is practice here. Nothing is written to Lightchain and nothing is paid.";
export const STAMP_FEE_LINE = "The receipt stamp is optional. The wallet pays a small Lightchain network fee.";
export const PRACTICE_STAMP_LINE = "Practice stamp. Nothing is written to Lightchain and nothing is paid.";
export const WALLET_MONEY_REFUSAL = "A demo does not make a real payment.";

export async function serverMode() {
  try {
    const response = await fetch("/api/config", { method: "GET", headers: { Accept: "application/json" } });
    if (!response || !response.ok || !response.json) return "";
    const data = await response.json();
    if (!data || typeof data.mode !== "string") return "";
    return data.mode.trim().toLowerCase();
  } catch {
    return "";
  }
}

export async function requireWalletMoney() {
  const mode = await serverMode();
  if (!mode || mode === "demo") throw new Error(WALLET_MONEY_REFUSAL);
}
