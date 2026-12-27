import { keep } from "./program.js?v=20261225-13";
import { dollarCents } from "./format.js?v=20261225-13";

/** One limit for a policy file. The label, the reader, and the server file cap all use it. */
export const POLICY_FILE_MAX = 5 * 1024 * 1024;

export const POLICY_TAGS = keep(["spending", "approvals", "vendors", "payments", "HR", "other"]);

export const POLICY_TEMPLATES = keep([
  {
    id: "p-expense",
    title: "Expense policy",
    tags: ["spending"],
    draft: true,
    limit_cents: 100000,
    body: "Edit me. This is not legal advice.\n\n## Spending\nBills over $1,000 need the Owner.\n",
  },
  {
    id: "p-approval",
    title: "Approval policy",
    tags: ["approvals"],
    draft: true,
    limit_cents: 100000,
    body: "Edit me. This is not legal advice.\n\n## Approvals\nAn Approver can approve a bill inside the app limit. The Owner approves bills over $1,000.\n",
  },
  {
    id: "p-vendor",
    title: "Vendor policy",
    tags: ["vendors"],
    draft: true,
    limit_cents: 100000,
    body: "Edit me. This is not legal advice.\n\n## Vendors\nA new vendor, a W-9, or changed bank details need the Owner to check them before Betty pays.\n",
  },
  {
    id: "p-handbook",
    title: "Employee handbook",
    tags: ["HR"],
    draft: true,
    limit_cents: 100000,
    body: "Edit me. This is not legal advice.\n\n## Welcome\n\n## Pay days\n\n## Time off\n",
  },
]);

function escapeText(value) {
  return String(value || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export function renderPolicy(text) {
  const lines = escapeText(text).split("\n");
  const out = [];
  for (const line of lines) {
    if (line.startsWith("### ")) out.push(`<h3>${line.slice(4)}</h3>`);
    else if (line.startsWith("## ")) out.push(`<h2>${line.slice(3)}</h2>`);
    else if (line.startsWith("# ")) out.push(`<h2>${line.slice(2)}</h2>`);
    else if (line.startsWith("- ")) out.push(`<li>${line.slice(2)}</li>`);
    else if (!line.trim()) out.push("");
    else out.push(`<p>${line.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")}</p>`);
  }
  return out.join("");
}

function blob(policy) {
  return `${policy.title || ""}\n${policy.body || ""}`.toLowerCase();
}

function centsOf(raw) {
  const text = String(raw || "").replace(/\s/g, "");
  if (!text) return null;
  let whole = text;
  let frac = "";
  if (/^\d{1,3}(\.\d{3})+(,\d{1,2})?$/.test(text)) {
    const parts = text.split(",");
    whole = parts[0].replace(/\./g, "");
    frac = parts[1] || "";
  } else if (/^\d{1,3}(,\d{3})+(\.\d{1,2})?$/.test(text)) {
    const parts = text.split(".");
    whole = parts[0].replace(/,/g, "");
    frac = parts[1] || "";
  } else if (/^\d+,\d{1,2}$/.test(text)) {
    [whole, frac] = text.split(",");
  } else if (/^\d+\.\d{1,2}$/.test(text)) {
    [whole, frac] = text.split(".");
  } else if (/^\d+$/.test(text)) {
    whole = text;
  } else {
    return null;
  }
  const cents = Number(whole) * 100 + Number((String(frac) + "00").slice(0, 2));
  return Number.isFinite(cents) ? cents : null;
}

export function moneyLimitCents(policy) {
  const set = policy && policy.limit_cents;
  if (set != null && set !== "" && Number.isFinite(Number(set))) return Math.trunc(Number(set));
  const match = String((policy && policy.body) || "").match(/(?:(?:[$€£]|USD|EUR)\s*([0-9][0-9.,]*)|([0-9][0-9.,]*)\s*[$€£])/i);
  if (!match) return null;
  return centsOf(match[1] || match[2] || "");
}

export function policyMatches(policy, bill, vendor) {
  const tags = new Set(policy.tags || []);
  const text = blob(policy);
  const amount = bill && String(bill.kind || "") === "lcai" ? null : dollarCents(bill);
  const vendorName = String((vendor && (vendor.legal_name || vendor.dba)) || "").toLowerCase();
  const category = String((bill && bill.category) || (vendor && vendor.category) || "").toLowerCase();
  const status = String((bill && bill.status) || "").toLowerCase();
  if (tags.has("spending")) {
    const limit = moneyLimitCents(policy);
    if (limit != null && amount != null && amount >= limit) return true;
  }
  if (tags.has("approvals") && (status.includes("approv") || status.includes("review"))) return true;
  if (vendorName && text.includes(vendorName)) return true;
  if (category && category.length > 2 && text.includes(category)) return true;
  return false;
}

export function policyExcerpt(policies, bill, vendor) {
  const parts = [];
  for (const policy of policies || []) {
    if (!policyMatches(policy, bill, vendor)) continue;
    const bit = `${policy.title || "Policy"}: ${String(policy.body || "").replace(/\s+/g, " ").trim()}`;
    if (bit.trim()) parts.push(bit);
  }
  return parts.join("\n").slice(0, 1500);
}

function plainSentence(body) {
  const kept = [];
  for (const line of String(body || "").split("\n")) {
    const trimmed = line.trim();
    if (!trimmed || /^#{1,6}\s+/.test(trimmed)) continue;
    kept.push(trimmed.replace(/\*\*/g, "").replace(/[*_`]/g, ""));
  }
  const text = kept.join(" ").replace(/\s+/g, " ").trim();
  const match = text.match(/^.*?[.!?](?:\s|$)/);
  return (match ? match[0] : text).trim().slice(0, 180);
}

export function policyNote(policies, bill, vendor) {
  const match = (policies || []).find((policy) => {
    if (policy.draft === true) return false;
    return policyMatches(policy, bill, vendor);
  });
  if (!match) return "";
  const sentence = plainSentence(match.body);
  if (!sentence) return "";
  return `This may break your ${match.title || "policy"}: ${sentence}`;
}
