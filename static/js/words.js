import { keep } from "./program.js?v=20261225-13";

const TABLE = keep([
  ["API key", "access key (API key)", "This copy uses it to talk to Lightchain."],
  ["ciphertext", "locked text", "The saved copy nobody can read without the key."],
  ["USDOT", "trucking number (USDOT)", "The public number for a trucking company."],
  ["mistral", "the usual AI model", "The name of the model Betty uses most."],
  ["wallet", "sign-in account", "The free app or browser add-on that proves it is you."],
  ["anchor", "receipt proof", "That fingerprint, written on Lightchain."],
  ["AIVM", "Lightchain's computer", "The computer that runs Betty's AI."],
  ["LCAI", "Lightchain coins (LCAI)", "Lightchain's own coin. It pays for the AI that Betty uses."],
  ["hash", "fingerprint", "A short proof of a saved receipt."],
  ["DBA", "trading name (DBA)", "A trading name that is not the legal name."],
  ["W-9", "tax form (W-9)", "The tax form a vendor gives you."],
  ["OFX", "bank file (OFX)", "A file a bank gives you so you can match payments."],
  [".ics", "calendar file", "The usual download for a calendar."],
]);

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
}

function patternFor(term) {
  const escaped = term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  return new RegExp(`(?<![A-Za-z0-9])${escaped}(?![A-Za-z])`, "gi");
}

export function wordTable() {
  return TABLE.map(([term, plain, help]) => ({ term, plain, help }));
}

export function plainWords(text) {
  let out = String(text ?? "");
  const terms = [...TABLE].sort((a, b) => b[0].length - a[0].length);
  for (const [term, plain] of terms) out = out.replace(patternFor(term), plain);
  return out;
}

function spokenName(shown) {
  return String(shown).replace(/\s*\([^)]*\)\s*$/, "").trim();
}

function wordMark(shown, help) {
  const name = spokenName(shown);
  return `<span class="word-note">${escapeHtml(shown)}<button type="button" class="btn ghost" data-action="word-help" aria-label="What does ${escapeHtml(name)} mean?">?</button><span class="word-help" role="tooltip">${escapeHtml(help)}</span></span>`;
}

export function say(text) {
  let html = escapeHtml(text);
  const terms = [...TABLE].sort((a, b) => b[0].length - a[0].length);
  const used = new Set();
  for (const [term, shown, help] of terms) {
    html = html.replace(patternFor(term), () => {
      if (used.has(term)) return escapeHtml(shown);
      used.add(term);
      return wordMark(shown, help);
    });
  }
  return html;
}

export function closeWordHelps() {
  document.querySelectorAll(".word-help.open").forEach((el) => {
    el.classList.remove("open");
    el.style.left = "";
    el.style.top = "";
    el.style.bottom = "";
  });
}

export function placeWordHelp(help) {
  const pad = 8;
  const note = help.parentElement ? help.parentElement.getBoundingClientRect() : help.getBoundingClientRect();
  const spaceAbove = note.top - pad;
  const spaceBelow = window.innerHeight - note.bottom - pad;
  const above = spaceAbove >= 72 || spaceAbove >= spaceBelow;
  help.style.left = "0px";
  help.style.overflow = "auto";
  if (above) {
    help.style.bottom = "calc(100% + 4px)";
    help.style.top = "auto";
    help.style.maxHeight = Math.max(48, spaceAbove) + "px";
  } else {
    help.style.bottom = "auto";
    help.style.top = "calc(100% + 4px)";
    help.style.maxHeight = Math.max(48, spaceBelow) + "px";
  }
  const box = help.getBoundingClientRect();
  let shift = 0;
  if (box.left < pad) shift = pad - box.left;
  if (box.right + shift > window.innerWidth - pad) shift -= box.right + shift - (window.innerWidth - pad);
  help.style.left = shift + "px";
}

export function openWordHelp(button) {
  const note = button && button.closest ? button.closest(".word-note") : null;
  const help = note && note.querySelector(".word-help");
  if (!help) return;
  const was = help.classList.contains("open");
  closeWordHelps();
  if (!was) {
    help.classList.add("open");
    placeWordHelp(help);
  }
}

export function installWordHelp() {
  if (installWordHelp.done) return;
  installWordHelp.done = true;
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") closeWordHelps();
  });
  document.addEventListener("click", (event) => {
    const target = event.target;
    if (!target || !target.closest) return;
    if (target.closest("[data-action=word-help]") || target.closest(".word-help")) return;
    closeWordHelps();
  });
}

const CODES = keep({
  sign_in: ["Signed in", "Someone opened this business."],
  sign_host: ["Sign-in address", "The owner asked to use a new sign-in address."],
  device_new: ["New device", "A new device signed in."],
  member_share: ["Access shared", "The owner shared the desk key."],
  bill_add: ["Bill added", "A bill was added."],
  bill_approve: ["Approved", "Someone approved this bill."],
  bill_paid: ["Paid", "Betty recorded this bill as paid."],
  bill_stamp: ["Stamped paid", "The receipt was stamped."],
  bill_mark_hand: ["Marked paid by hand", "Someone marked this bill paid without Betty paying it."],
  bill_edit: ["Bill edited", "A bill was edited."],
  pay_run_start: ["Pay started", "A pay run started."],
  pay_run_end: ["Pay finished", "A pay run finished."],
  pay_test_approve: ["Pay test approved", "A practice pay was approved."],
  autopay_on: ["Autopay turned on", "Autopay was turned on for a vendor."],
  autopay_off: ["Autopay turned off", "Autopay was turned off for a vendor."],
  autopay_check: ["Autopay checked", "Betty read the autopay charges."],
  terms_agree: ["Agreed to the terms", "Someone agreed to the current terms."],
  demo_reset: ["Sample data reset", "The sample bills were put back."],
  alert_snooze: ["Alert snoozed", "A critical alert was snoozed."],
  office_write: ["Spreadsheet edited", "A cell in the office spreadsheet changed."],
  office_undo: ["Spreadsheet undone", "An office spreadsheet edit was undone."],
  message_post: ["Message sent", "Someone sent a message."],
  message_edit: ["Message edited", "Someone edited a message."],
  message_delete: ["Message deleted", "Someone deleted a message."],
  message_mute: ["Messages muted", "Someone muted a conversation."],
  due_soon: ["Due soon", "A bill is coming due."],
  overdue: ["Overdue", "A bill is past its due date."],
  duplicate: ["Possible duplicate", "A bill looks like another recent bill."],
  bill_separate: ["Separate bill", "The owner confirmed this invoice is a separate bill."],
  amount_off: ["Amount is off", "This bill's amount is far from the usual one."],
  new_vendor: ["New vendor", "A vendor was just added."],
  vendor_changed: ["Vendor changed", "A vendor's pay site or account changed."],
  over_limit: ["Over the limit", "A bill is over the spending limit."],
  needs_review: ["Needs review", "A bill needs a person to look."],
  pin_fail: ["Wrong PIN", "Payment PIN attempts failed."],
  new_device: ["New device", "A new device signed in."],
  team_change: ["Team changed", "Someone joined or left the team."],
  drawer_access: ["Drawer access changed", "Who can open a drawer was changed."],
  next_add: ["Next person added", "An Owner named who takes over."],
  next_remove: ["Next person removed", "An Owner removed someone from who takes over."],
  next_order: ["Line changed", "An Owner changed the order of who takes over."],
  next_accept: ["Next person accepted", "Someone accepted being next in line."],
  next_decline: ["Next person declined", "Someone declined being next in line."],
  next_down: ["Stepped down", "Someone stepped down from being next in line."],
  next_finish: ["Copies sealed", "The Owner sealed copies for who takes over."],
  handover_start: ["Handover started", "An Owner named who will take the company."],
  handover_tick: ["Handover list", "An item outside Betty was ticked."],
  handover_proof: ["Handover opened", "The new owner opened a record, a login, and a note."],
  handover_done: ["Handover finished", "The previous owner was removed and their next people were cleared."],
  next_line: ["Who takes over", "Who takes over was changed."],
  clock_warn: ["Warning", "A warning started because the Owner has been away."],
  clock_cancel: ["Cancelled", "An Owner signed in and cancelled the warning."],
  clock_open: ["Open", "The warning ran its course."],
  clock_take: ["Took over", "This person took over the company."],
  clock_back: ["I'm back", "An earlier Owner took the company back."],
  autopay_missing: ["Autopay missing", "A vendor's autopay was not found."],
  paid_unconfirmed: ["Paid, not confirmed", "A bill says paid without a confirmation."],
  pay: ["Pay a bill", "The model that pays a bill."],
  read: ["Read a page", "The model that reads a page."],
  review: ["Review a page", "The model that checks a page before paying."],
  chat: ["Answer a question", "The model that answers Ask Betty."],
  check: ["Check", "What this agent's card says it checks."],
  agent_invoice: ["Agent invoice", "Another agent filed an invoice."],
  agent_key: ["Agent key added", "A key for another agent was saved."],
  agent_receipt: ["Agent receipt", "A receipt from another agent was saved."],
  agent_refused: ["Agent refused", "An agent invoice was refused."],
  agent_revoke: ["Agent key removed", "A key for another agent was removed."],
  agent_truck_check: ["Trucking check", "Betty looked up a trucking company."],
  ai_budget: ["AI budget changed", "The daily AI budget was changed."],
  alert_checked: ["Alert checked", "Someone checked an alert."],
  alert_dismiss: ["Alert dismissed", "Someone dismissed an alert."],
  anchor_change: ["Receipt proof changed", "Receipt proof on the chain was turned on or off."],
  ask_betty: ["Asked Betty", "Someone asked Betty a question."],
  read_paper: ["Read a paper", "Betty read a bill or a bank match."],
  autoapprove_off: ["Auto-approve off", "Auto-approve was turned off for a vendor."],
  autoapprove_set: ["Auto-approve set", "Auto-approve was set for a vendor."],
  awake_set: ["Awake hours set", "The hours Betty stays awake were saved."],
  backup_downloaded: ["Backup downloaded", "Someone downloaded a backup."],
  bank_pay_on: ["Bank pay allowed", "Paying from a bank login was allowed."],
  bill_needs_review: ["Bill needs review", "A bill was marked for a person to look at."],
  bill_request: ["Bill requested", "Someone asked for a bill to be paid."],
  briefing_settings_change: ["Morning settings changed", "The morning list settings were changed."],
  calendar_connect: ["Calendar connected", "A calendar account was connected."],
  calendar_fetch: ["Calendar read", "Betty read a calendar link."],
  calendar_revoke: ["Calendar removed", "A connected calendar was removed."],
  calendar_sync: ["Calendar synced", "A calendar sync was recorded."],
  check_payment: ["Payment checked", "Betty looked up a payment and did not send money."],
  contact_export: ["Contacts exported", "Someone exported the contacts."],
  contacts_role: ["Contacts permission changed", "Who can edit contacts was changed."],
  customize_change: ["Settings changed", "Business settings were changed."],
  demo_cap: ["Demo limit changed", "A demo daily limit was changed."],
  export: ["Exported", "Someone exported a list."],
  form_submit: ["Form submitted", "A form was submitted."],
  lcai_check: ["Lightchain check", "Betty checked a Lightchain payment."],
  limit_change: ["Spending limit changed", "The spending limit was changed."],
  login_policy: ["Login rule saved", "A login rule was saved."],
  member_accept: ["Invite accepted", "Someone joined the team."],
  member_decline: ["Invite declined", "Someone declined a team invite."],
  member_invite: ["Person invited", "Someone was invited to the team."],
  member_remove: ["Person removed", "Someone was removed from the team."],
  member_role: ["Role changed", "A team member's role was changed."],
  switch_change: ["Access changed", "What a person can do was changed."],
  lockout: ["Person removed", "A person was removed. The new company key is made when an Owner signs in."],
  member_signout: ["Devices signed out", "A team member was signed out of their devices."],
  message_event: ["Betty update", "Betty posted an update."],
  model_change: ["AI model changed", "The AI model was changed."],
  model_check: ["AI model checked", "Betty checked that an AI model answers."],
  model_unlock: ["AI model unlocked", "An AI model was unlocked for pay."],
  note_save: ["Note saved", "A note was saved."],
  outside_agent_add: ["Outside agent added", "An outside agent was added."],
  outside_agent_paid: ["Outside agent paid", "An outside agent was paid."],
  outside_agent_quote: ["Outside agent quote", "Betty read a price from an outside agent."],
  outside_agent_remove: ["Outside agent removed", "An outside agent was removed."],
  "connection shown": ["Connection shown", "A saved connection was shown."],
  "code shown": ["Code shown", "A saved code was shown."],
  "password shown": ["Password shown", "A saved password was shown."],
  pay_cancel: ["Pay cancelled", "A pay run was cancelled."],
  pay_code: ["Pay code entered", "A site code was entered during a pay run."],
  pay_confirm: ["Pay confirmed", "Someone confirmed a payment."],
  pay_resolved: ["Pay resolved", "A pay run was marked resolved."],
  pay_stop: ["Pay stopped", "Someone stopped a pay run."],
  pay_stopped: ["Pay stopped", "A pay run stopped."],
  pin_lock_15: ["Payments locked", "Payments were locked for 15 minutes."],
  pin_lock_hard: ["Payments locked", "Payments stay locked until the next sign-in."],
  print: ["Printed", "Someone printed a page."],
  profile_change: ["Profile changed", "The business profile was changed."],
  helper_add: ["Helper added", "A helper was added."],
  helper_change: ["Helper changed", "A helper's job or skills were changed."],
  helper_pause: ["Helper paused", "A helper was paused."],
  helper_resume: ["Helper resumed", "A helper was turned back on."],
  helper_remove: ["Helper removed", "A helper was removed. Its history stays."],
  helper_connect: ["Helper connected", "A helper was connected."],
  helper_disconnect: ["Helper disconnected", "A helper was disconnected."],
  helper_switch: ["Helpers switch", "Helpers were turned on or off for this company."],
  helper_draft: ["Helper draft", "A helper made a draft. Nothing was published."],
  helper_publish: ["Helper published", "A reviewed draft was published."],
  helper_refuse: ["Helper refused", "A draft was refused. Nothing was published."],
  helper_undo: ["Helper undone", "A published change was undone."],
  helper_check: ["Website checked", "The website's links were checked. Nothing was published."],
  helper_read: ["Site read", "Betty read the site. Nothing was published."],
  helper_stock: ["Stock checked", "The stock sheet was checked. Nothing was ordered."],
  helper_said: ["You posted it", "You said this was posted. Betty did not post it."],
  helper_meet: ["Staff meeting", "A staff meeting was started. Nothing was published."],
  reconcile_save: ["Bank match saved", "A bank match was saved."],
  report_saved: ["Report saved", "A report was saved."],
  report_scheduled: ["Report scheduled", "A report was set to send on a schedule."],
  report_settings_change: ["Report settings changed", "Who can make reports was changed."],
  report_unscheduled: ["Report schedule removed", "A report schedule was removed."],
  rules_change: ["Alert rules changed", "The alert rules were changed."],
  self_check: ["Self check", "Betty checked itself."],
  setup_dismissed: ["Setup dismissed", "The setup list was dismissed."],
  setup_pays_ack: ["Who pays acknowledged", "Someone confirmed who pays the bills."],
  setup_step_done: ["Setup step saved", "A setup step was saved."],
  signin_host: ["Sign-in host saved", "A sign-in host was saved."],
  step_blocked: ["Step blocked", "Betty stopped a step that was not allowed."],
  tester_wallet: ["Tester changed", "A tester wallet was added or removed."],
  vault_add: ["Vault item added", "Something was added to the vault."],
  vault_delete: ["Vault item deleted", "Something was deleted from the vault."],
  vault_edit: ["Vault item edited", "Something in the vault was edited."],
  vault_reveal: ["Vault item shown", "Something in the vault was shown."],
  vendor_change: ["Vendor edited", "A vendor was edited."],
  vendor_create: ["Vendor added", "A vendor was added."],
});

const FIELDS = keep({
  name: "Name",
  legal_name: "Legal name",
  dba: "DBA",
  address1: "Address",
  address2: "Address line 2",
  city: "City",
  region: "State",
  postal: "ZIP",
  country: "Country",
  phone: "Phone",
  email: "Email",
  website: "Website",
  tax_id: "Tax ID",
  logo: "Logo",
  fiscal_month: "Fiscal month",
  timezone: "Time zone",
  currency: "Currency",
  approver_limit: "Approver limit",
  two_approval: "Second approval",
  menu: "Menu",
  categories: "Categories",
  fields: "Fields",
  template: "Template",
});

export function logStamp(row) {
  const action = String((row && row.action) || "");
  const stamp = String((row && row.promise) || "");
  if (!action.startsWith("helper_") || !stamp) return "";
  return stamp;
}

export function codeLabel(key) {
  const text = String(key ?? "").trim();
  const row = CODES[text];
  if (!row) return { plain: text ? `Other: ${text}` : "Other", meaning: "" };
  return { plain: row[0], meaning: row[1] };
}

export function codePlain(key) {
  return codeLabel(key).plain;
}

export function plainTarget(value) {
  const text = String(value ?? "").trim();
  if (!text || !text.includes(",")) {
    return FIELDS[text] || text;
  }
  const parts = text.split(",").map((part) => part.trim()).filter(Boolean);
  if (!parts.length || parts.some((part) => !FIELDS[part])) return text;
  return parts.map((part) => FIELDS[part]).join(", ");
}
