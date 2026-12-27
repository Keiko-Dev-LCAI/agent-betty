/** Easy mode. Four big buttons. Speech never carries a payment PIN. */

import { keep } from "./program.js?v=20261225-13";

export const EASY_BUTTONS = keep([
  { id: "bills", label: "Bills due", href: "#/bills" },
  { id: "approve", label: "Approve", href: "#/approvals" },
  { id: "ask", label: "Ask Betty", action: "ask-open" },
  { id: "briefing", label: "This morning", href: "#/briefing" },
]);

export function spokenPin(text) {
  const compact = String(text || "").replace(/[\s-]/g, "");
  return /^\d{4,12}$/.test(compact);
}
