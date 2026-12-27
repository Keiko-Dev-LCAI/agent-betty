import { keep } from "./program.js?v=20261225-13";
import { decryptForMember, decryptJson, encryptForMember, encryptJson } from "./crypto.js?v=20261225-13";
import { billMoney } from "./format.js?v=20261225-13";

export const PUSH_TEXT = "Agent Betty: you have a new message.";
export const EVENT_TYPES = keep(["approved", "paid", "needs_review", "policy", "autopay", "pin_locked", "setup"]);

export function bettyLine(event, bills, vendors) {
  const bill = (bills || []).find((row) => row.id === event.event_bill);
  const vendor = bill ? (vendors || []).find((row) => row.id === bill.vendor_id) : null;
  const who = vendor && vendor.legal_name ? vendor.legal_name : "A bill";
  const number = bill && (bill.invoice_number || bill.number) ? String(bill.invoice_number || bill.number) : "";
  const money = !bill ? "" : (String(bill.kind || "") === "lcai" || (bill.amount_cents !== undefined && bill.amount_cents !== null && bill.amount_cents !== ""))
    ? billMoney(bill) : "";
  const label = [who, number, money].filter(Boolean).join(" ");
  const kind = event.event_type;
  if (kind === "paid") return `${label} was paid. Receipt`;
  if (kind === "approved") return `${label} was approved.`;
  if (kind === "needs_review") return `${label} needs review.`;
  if (kind === "policy") return `${label} may break a company policy.`;
  if (kind === "autopay") return `${label} autopay check finished.`;
  if (kind === "pin_locked") return "The payment PIN is locked.";
  if (kind === "setup") return "Setup still has a step open.";
  return "Betty posted an update.";
}

export function visibleBetty(rows, role) {
  return (rows || []).filter((row) => {
    if (row.channel !== "betty" || row.deleted) return false;
    if (role === "owner") return true;
    return !!row.event_bill;
  });
}

export function unreadCount(rows, readIds, muted) {
  const seen = readIds || new Set();
  const quiet = new Set(muted || []);
  return (rows || []).filter((row) => {
    if (row.deleted || seen.has(row.id)) return false;
    if (row.channel === "betty" && quiet.has(row.event_type)) return false;
    return true;
  }).length;
}

export async function sealTeam(bdk, text) {
  return encryptJson(bdk, { text: String(text || "").slice(0, 2000) });
}

export async function openTeam(bdk, row) {
  const packed = await decryptJson(bdk, row.iv, row.ciphertext);
  return String((packed && packed.text) || "");
}

export async function sealDirect(myPrivate, myPublic, theirPublic, text) {
  const body = { text: String(text || "").slice(0, 2000) };
  const forThem = await encryptForMember(myPrivate, theirPublic, body);
  const forMe = await encryptForMember(myPrivate, myPublic, body);
  return {
    iv: forThem.iv,
    ciphertext: forThem.ciphertext,
    copy_iv: forMe.iv,
    copy_cipher: forMe.ciphertext,
  };
}

export async function openDirect(myPrivate, theirPublic, mine, row) {
  const packed = mine
    ? { iv: row.copy_iv, ciphertext: row.copy_cipher }
    : { iv: row.iv, ciphertext: row.ciphertext };
  const body = await decryptForMember(myPrivate, theirPublic, packed);
  return String((body && body.text) || "");
}
