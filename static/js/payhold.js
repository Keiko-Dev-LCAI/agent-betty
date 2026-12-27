import { keep } from "./program.js?v=20261225-13";

/** Whether Pay now is safe to show for this bill. The list must be fresh. */

export const OPEN_RUN = keep(new Set([
  "starting", "running", "needs_you", "confirm", "confirmed", "submitting", "submitted",
]));

export function heldInterrupt(billId, runs, payRun) {
  const list = Array.isArray(runs) ? runs : [];
  const found = list.find((row) => row && row.bill_id === billId && row.status === "interrupted" && Number(row.submitted));
  if (found) return found;
  if (payRun && payRun.bill_id === billId && payRun.status === "interrupted" && Number(payRun.submitted)) return payRun;
  return null;
}

export function mergeRunRow(runs, row) {
  const list = Array.isArray(runs) ? runs.slice() : [];
  if (!row || !row.id) return list;
  const index = list.findIndex((item) => item && item.id === row.id);
  if (index >= 0) list[index] = Object.assign({}, list[index], row);
  else list.push(row);
  return list;
}

export function openRun(billId, runs, payRun) {
  const list = Array.isArray(runs) ? runs : [];
  const found = list.find((row) => row && row.bill_id === billId && OPEN_RUN.has(row.status));
  if (found) return found;
  if (payRun && payRun.bill_id === billId && OPEN_RUN.has(payRun.status)) return payRun;
  return null;
}

export function slotFor(run) {
  const intent = String((run && run.intent) || "");
  return intent.startsWith("autopay") ? "autopay" : "pay";
}

export function runsToWatch(runs) {
  const plan = { pay: null, autopay: null };
  for (const row of Array.isArray(runs) ? runs : []) {
    if (!row || !OPEN_RUN.has(row.status)) continue;
    const slot = slotFor(row);
    if (!plan[slot]) plan[slot] = row;
  }
  return plan;
}

function ownPlace(value) {
  const here = String(value || "");
  if (!here.startsWith("#/") || here.length >= 200) return false;
  if (/^#\/bill\/[^/?#]+/.test(here)) return true;
  const page = here.match(/^#\/([a-z0-9-]+)(?:\/|$)/);
  if (!page) return false;
  return page[1] !== "dashboard" && page[1] !== "briefing";
}

/** The run stores who started it. An empty wallet matches nobody. */
export function samePerson(run, wallet) {
  const theirs = String((run && run.wallet) || "").trim().toLowerCase();
  const mine = String(wallet || "").trim().toLowerCase();
  return theirs !== "" && theirs === mine;
}

/** Dashboard and the morning page are where the desk opens, not a place the person chose. */
export function hasOwnPlace(hash, saved) {
  return ownPlace(hash) || ownPlace(saved);
}

export function returnBill(run, wallet, hash, saved) {
  if (!run || !run.bill_id || !String(run.intent || "")) return "";
  if (slotFor(run) !== "pay") return "";
  if (run.status !== "confirm" && run.status !== "needs_you" && run.status !== "running") return "";
  if (!samePerson(run, wallet) || hasOwnPlace(hash, saved)) return "";
  return `#/bill/${encodeURIComponent(run.bill_id)}`;
}

/** One line for an open run the viewer is not already looking at. A pay bill wins over autopay. */
export function paymentRunning(runs, page, pageId, wallet) {
  const open = (Array.isArray(runs) ? runs : []).filter((row) => row && OPEN_RUN.has(row.status));
  // Only the person who started it is asked. Everyone else hears that it runs.
  const asks = (row) => (row.status === "confirm" || row.status === "needs_you") && samePerson(row, wallet);
  const pays = open.filter((row) => slotFor(row) === "pay" && row.bill_id);
  const pay = pays.find(asks) || pays[0];
  if (!pay && !open.length) return null;
  if (pay && page === "bill" && String(pageId || "") === String(pay.bill_id)) return null;
  return {
    // Betty stops and waits a few minutes. A person on another page has to hear that.
    text: pay && asks(pay) ? "A payment waits for you. Open it to go on." : "A payment is running",
    href: pay ? `#/bill/${encodeURIComponent(pay.bill_id)}` : "#/dashboard",
  };
}

/** "pay" only after a fresh run list says this bill is not held. "check" is the hold. "wait" paints neither. */
export function payOffer(billId, runs, payRun, runsReady) {
  if (heldInterrupt(billId, runs, payRun)) return "check";
  if (openRun(billId, runs, payRun)) return "wait";
  if (!runsReady) return "wait";
  return "pay";
}
