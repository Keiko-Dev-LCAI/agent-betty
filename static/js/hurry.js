/** One page for the numbers a person needs quickly. Cards point at records. Codes stay off this file's search. */

import { keep } from "./program.js?v=20261225-13";

export const FIRST_GROUPS = keep([
  ["repairs", "Emergency repairs"],
  ["insure", "Insurance"],
  ["landlord", "Lease and landlord"],
  ["otherhurry", "Other"],
]);

export const PIN_LINE = "Pinning lets these people open this one paper. The rest of the drawer stays closed.";
export const ALARM_LINE = "Betty can't change the alarm itself.";
export const CODE_HINT = "Put the code here, not in the note.";
export const NET_LINE = "This page needs a sign-in and the internet. The printed page is the copy for the wall.";
export const NEW_CONTACT = "This card needs a new contact";
export const OFFER_LINE = "Add your plumber, insurance and lease";
export const DEMO_CODE_IDS = keep(["codedemoalarm", "codedemogate"]);
export const SHOW_MS = 30000;

const PHONE = /^[+0-9().\-\s]{7,40}$/;

export function phoneHref(value) {
  const text = String(value || "").trim();
  if (!PHONE.test(text)) return "";
  const digits = text.replace(/\D/g, "");
  if (digits.length < 7 || digits.length > 15) return "";
  const body = text.replace(/[^\d+]/g, "");
  if (!/^\+?\d+$/.test(body)) return "";
  return `tel:${body}`;
}

export function pastEnd(end, today) {
  const day = String(end || "");
  const now = String(today || "");
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day) || !/^\d{4}-\d{2}-\d{2}$/.test(now)) return false;
  return day < now;
}

export function keptCode(value) {
  if (typeof value === "number") return "";
  return String(value ?? "");
}

export function codeDots() {
  return "••••";
}

export function groupsToShow(groups, cards, codes) {
  const used = new Set();
  for (const card of cards || []) {
    if (card && card.group_id) used.add(card.group_id);
  }
  for (const code of codes || []) {
    if (code && code.group_id) used.add(code.group_id);
  }
  return (groups || []).filter((group) => group && used.has(group.id));
}

export function cardView(card, found, today, owner) {
  const group = String((card && card.group_id) || "");
  if (!found) {
    const kind = String((card && card.target_kind) || "");
    let line = "This card is not available.";
    if (owner) {
      if (kind === "vendor") line = "This card needs a new vendor";
      else if (kind === "paper") line = "This card needs a new paper";
      else line = NEW_CONTACT;
    }
    return {
      id: card && card.id,
      group_id: group,
      missing: true,
      line,
    };
  }
  const end = String(found.end || "");
  const late = (group === "insure" || group === "landlord") && pastEnd(end, today);
  let openLabel = "Open paper";
  if (group === "landlord") openLabel = "Open lease";
  else if (group === "insure") openLabel = "Open policy";
  return {
    id: card.id,
    group_id: group,
    missing: false,
    name: String(found.name || ""),
    fixes: String(found.fixes || found.role || ""),
    phone: String(found.phone || ""),
    phone2: String(found.phone2 || ""),
    hours: String(found.hours || ""),
    note: String(found.notes || found.note || ""),
    policy: String(found.policy_no || ""),
    claims: String(found.claims_phone || ""),
    landlord: String(found.landlord || found.person || ""),
    end,
    late,
    open: card.target_kind === "paper" ? String(card.target_id || "") : "",
    openLabel,
  };
}

export function wallLines(views, tickPolicy) {
  const lines = [];
  for (const view of views || []) {
    if (!view || view.missing) continue;
    const bits = [view.name, view.phone, view.phone2].filter(Boolean);
    if (tickPolicy && view.policy) bits.push(view.policy);
    if (bits.length) lines.push(bits.join(" · "));
  }
  return lines;
}
