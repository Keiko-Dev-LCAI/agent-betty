/** Letter drafts. The owner copies them. Betty never sends them. */

import { keep } from "./program.js?v=20261225-13";
import { billMoney } from "./format.js?v=20261225-13";

export const LETTER_TEMPLATES = keep([
  {
    id: "dispute",
    title: "Vendor dispute",
    body: "We are writing about invoice {{invoice}}. Our books show {{amount}}, due {{due}}, from {{vendor}}. Please review the charge and reply with a correction or a short explanation.",
  },
  {
    id: "late",
    title: "Late payment note",
    body: "We are writing about invoice {{invoice}} from {{vendor}}, due {{due}}, for {{amount}}. Payment is late on our side. Please confirm the amount still due and where to pay it.",
  },
]);

function fill(body, map) {
  return String(body || "").replace(/\{\{(\w+)\}\}/g, (_, key) => map[key] || "");
}

export function templateText(id) {
  const tpl = LETTER_TEMPLATES.find((row) => row.id === id) || LETTER_TEMPLATES[0];
  return `${tpl.title}\n\n${tpl.body}\n\nCopy this draft. Betty does not send it.`;
}

export function draftLetter(kind, input) {
  const tpl = LETTER_TEMPLATES.find((row) => row.id === kind) || LETTER_TEMPLATES[0];
  const bill = (input && input.bill) || {};
  const vendor = (input && input.vendor) || {};
  const business = (input && input.business) || {};
  const map = {
    invoice: String(bill.invoice_number || "the invoice").slice(0, 40),
    amount: billMoney(bill),
    due: String(bill.due_date || "the due date").slice(0, 10),
    vendor: String(vendor.legal_name || "the vendor").slice(0, 120),
    business: String(business.name || business.legal_name || "Our business").slice(0, 120),
  };
  const text = [
    map.business,
    "",
    tpl.title,
    "",
    fill(tpl.body, map),
    "",
    "Copy this draft. Betty does not send it.",
  ].join("\n");
  return { id: tpl.id, title: tpl.title, text, sends: false };
}
