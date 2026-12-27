import { esc, formatCents, madeUpLine } from "./format.js?v=20261225-13";

function owner(s) {
  return s.me && (s.me.effective_role || s.me.role) === "owner";
}

function money(cents) {
  return esc(formatCents(cents));
}

function savedTable(saved) {
  if (!saved) return `<p class="fine">Upload a bank CSV or OFX, or get the sample bank activity. Paid bills match on amount inside your window. A payee word makes the match Likely.</p>`;
  const matches = saved.matches || [];
  const unmatched = saved.unmatched_rows || [];
  const deposits = saved.deposits || [];
  const body = [
    ...matches.map((row) => `<tr><td>Confirmed</td><td>${esc(row.invoice || "")}</td><td>${esc(row.date || "")}</td><td>${esc(row.description || "")}</td><td class="amt">${money(row.bank_cents ?? row.amount_cents)}</td></tr>`),
    ...unmatched.map((row) => `<tr><td>Unmatched</td><td></td><td>${esc(row.date || "")}</td><td>${esc(row.description || "")}</td><td class="amt">${money(row.amount_cents)}</td></tr>`),
    ...deposits.map((row) => `<tr><td>Deposit</td><td></td><td>${esc(row.date || "")}</td><td>${esc(row.description || "")}</td><td class="amt">${money(row.amount_cents)}</td></tr>`),
  ].join("");
  return `<p>${esc(String(saved.reconciled_count || matches.length))} reconciled. Difference ${money(saved.difference_cents)}.</p>
    <table class="cards"><thead><tr><th>Status</th><th>Invoice</th><th>Date</th><th>Bank row</th><th>Amount</th></tr></thead><tbody>${body}</tbody></table>`;
}

function workTable(work, s) {
  const result = work.result || { matches: [], asks: [], unmatched_rows: [], difference_cents: 0 };
  const confirmed = work.confirmed || {};
  const matchRowsHtml = (result.matches || []).map((row) => {
    const key = `${row.bill_id}|${row.row_index}`;
    const done = confirmed[key];
    const button = done
      ? `<span class="pill paid">Confirmed</span>`
      : `<button type="button" class="btn" data-action="reconcile-confirm" data-bill="${esc(row.bill_id)}" data-row="${esc(row.row_index)}">Confirm</button>`;
    const level = row.level === "suggested" ? "Suggested" : "Likely";
    return `<tr><td>${level}</td><td>${esc(row.invoice)}</td><td>${esc(row.date)}</td><td>${esc(row.description)}</td><td class="amt">${money(row.bank_cents)}</td><td>${button}</td></tr>`;
  }).join("");
  const asks = (result.asks || []).map((ask, index) => {
    if ((work.skipped || {})[index] || (work.picked || {})[index]) {
      const picked = (work.picked || {})[index];
      const label = picked ? `Using ${picked.invoice}` : "Skipped";
      return `<tr><td>Tie</td><td colspan="4">${esc(label)}</td><td></td></tr>`;
    }
    const choices = (ask.rows || []).map((row) => `<button type="button" class="btn ghost" data-action="reconcile-pick" data-ask="${index}" data-row="${esc(row.index)}">${esc(row.description)} ${money(row.amount_cents)}</button>`).join(" ");
    const bills = (ask.bills || []).map((bill) => esc(bill.invoice)).join(", ");
    return `<tr><td>Your pick</td><td colspan="4">${bills} matches more than one row. ${choices} <button type="button" class="btn ghost" data-action="reconcile-skip" data-ask="${index}">Skip</button></td><td></td></tr>`;
  }).join("");
  const extra = (result.unmatched_rows || []).map((row) => `<tr><td>Unmatched</td><td></td><td>${esc(row.date)}</td><td>${esc(row.description)}</td><td class="amt">${money(row.amount_cents)}</td><td></td></tr>`).join("");
  const deposits = (result.deposits || []).map((row) => `<tr><td>Deposit</td><td></td><td>${esc(row.date)}</td><td>${esc(row.description)}</td><td class="amt">${money(row.amount_cents)}</td><td></td></tr>`).join("");
  const waited = Math.max(0, Math.floor(Number(s && s.aiElapsed) || 0));
  const thinking = s && s.aiThinking
    ? `<p class="fine" data-ai-elapsed>${esc(s.aiThinking)} <span data-ai-seconds>(${waited}s)</span> <button type="button" class="btn ghost" data-action="ai-cancel">Cancel</button></p>`
    : "";
  const suggest = result.needs_ai
    ? `<p><button type="button" class="btn ghost" data-action="reconcile-suggest">Suggest a leftover match</button> ${esc(work.suggestion || "")}</p>${thinking}`
    : thinking;
  const note = work.note ? `<p class="fine">${esc(work.note)}</p>` : "";
  const ready = (result.matches || []).every((row) => confirmed[`${row.bill_id}|${row.row_index}`])
    && (result.asks || []).every((_ask, index) => (work.skipped || {})[index] || (work.picked || {})[index]);
  return `${note}<p>${(result.matches || []).length} to confirm. Difference ${money(result.difference_cents)}.</p>
    ${suggest}
    <table class="cards"><thead><tr><th>Status</th><th>Invoice</th><th>Date</th><th>Bank row</th><th>Amount</th><th></th></tr></thead><tbody>${matchRowsHtml}${asks}${extra}${deposits}</tbody></table>
    <p><button type="button" class="btn" data-action="reconcile-save"${ready ? "" : " disabled"}>Save reconciliation</button></p>`;
}

export function reconcilePage(s) {
  if (!owner(s)) return `<p class="fine">Owner only.</p>`;
  const work = s.reconcileWork;
  const saved = s.docs && s.docs.reconcile;
  return `<div class="row">
      ${madeUpLine(s)}<label class="btn ghost">Upload CSV, OFX, or Excel<input id="reconcile-file" type="file" accept=".csv,.ofx,.qfx,.xlsx,text/csv" hidden></label>
      <button type="button" class="btn" data-action="reconcile-sample">Get sample bank activity</button>
      ${work ? `<button type="button" class="btn ghost" data-action="reconcile-cancel">Cancel</button>` : ""}
      <button type="button" class="btn ghost" data-action="reconcile-export"${work || saved ? "" : " disabled"}>Export CSV</button>
      <label class="fine">Match window
        <input id="reconcile-window" type="number" min="0" max="30" value="${esc(String(s.reconcileWindow ?? 5))}" data-action="reconcile-window"> days
      </label>
    </div>
    ${s.reconcileWindowNote ? `<p class="fine">${esc(s.reconcileWindowNote)}</p>` : ""}
    <p class="fine">The file is read in this browser. A unique amount and date is Suggested. A payee word or invoice number makes it Likely. You confirm either one. Deposits are listed apart and are not part of the difference.</p>
    <div class="table-card">${work ? workTable(work, s) : savedTable(saved)}</div>`;
}
