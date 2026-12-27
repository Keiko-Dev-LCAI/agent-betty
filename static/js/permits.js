import { keep } from "./program.js?v=20261225-13";
import { esc, formatCents, shortWallet } from "./format.js?v=20261225-13";

export const SWITCHES = keep([
  "bills", "drafts", "approve", "pay", "logins", "reports", "bank", "contacts", "sheets", "calendar", "hr",
]);

export const WORDS = keep({
  bills: "See bills and vendors",
  drafts: "Add draft bills",
  approve: "Approve bills",
  pay: "Pay approved bills",
  logins: "See the saved logins list",
  reports: "See and export reports",
  bank: "Match the bank file",
  contacts: "Add and edit contacts and websites",
  sheets: "Stock and office spreadsheets",
  calendar: "Shared calendar, Rules & Policies",
  hr: "Manage people and permissions",
});

export const SETS = keep([
  ["", "No starting set"],
  ["helper", "Helper"],
  ["bookkeeper", "Bookkeeper"],
  ["approver", "Approver"],
]);

export const SET_ON = keep({
  helper: { contacts: 1, calendar: 1 },
  bookkeeper: { bills: 1, drafts: 1, reports: 1, bank: 1 },
  approver: { bills: 1, approve: 1, pay: 1, logins: 1, reports: 1, calendar: 1 },
});

const NAV_SWITCH = {
  bills: "bills",
  history: "bills",
  vendors: "bills",
  approvals: "approve",
  reports: "reports",
  sheet: "reports",
  stock: "sheets",
  reconcile: "bank",
  logins: "logins",
  calendar: "calendar",
  policies: "calendar",
  team: "hr",
};

export const DRAWERS = keep([
  ["leases", "Leases"],
  ["contracts", "Contracts"],
  ["insurance", "Insurance"],
  ["taxes", "Taxes"],
  ["planfile", "Plan file"],
  ["newhire", "New hire papers"],
  ["accident", "Accident reports"],
  ["unemploy", "Unemployment claims"],
  ["handbook", "Handbook"],
  ["otherbox", "Other"],
]);

const SENTENCE = {
  approve: "This person can approve bills, the same way an Approver does today.",
  pay: "This person can pay approved bills up to their limit, with their own payment PIN and every check that exists today.",
  logins: "This person can see the saved logins list. Showing a password keeps today's rules.",
};

export function onSwitches(me) {
  return !!(me && Number(me.switch_mode));
}

export function switchOn(me, key) {
  if (!onSwitches(me)) return false;
  const state = Number((me.switches || {})[key] || 0);
  if (key === "sheets") return state >= 1;
  return state === 1;
}

export function navAllowed(me, id) {
  if (!onSwitches(me)) return true;
  const key = NAV_SWITCH[id];
  if (!key) return true;
  return switchOn(me, key);
}

export function switchStamp(me) {
  if (!me || !Number(me.switch_mode)) return "";
  const switches = me.switches || {};
  const body = SWITCHES.map((key) => `${key}:${Number(switches[key] || 0)}`).join(",");
  return `${body}|${me.limit_cents ?? ""}|${me.preview_as || ""}`;
}

export function ownerAlone() {
  return "Adding or changing an Owner, limits, approval rules, a vendor's payment details, bank payment access, owner notes, who takes over, the backup, the Lightchain key, outside agents, and confirming drafts stay with the Owner. To share those, make someone a second Owner.";
}

export function rekeyLine(due) {
  if (!due) return "";
  return `<p class="warn">A person was removed. The new company key is made when an Owner signs in. It is not done yet.</p>`;
}

function draftVendorName(s, bill) {
  const id = bill && bill.vendor_id;
  if (!id) return "Not read yet";
  const vendor = ((s.docs && s.docs.vendors) || []).find((row) => row && row.id === id);
  const name = vendor && (vendor.legal_name || vendor.name);
  return name ? String(name) : "Not read yet";
}

export function draftsBanner(s) {
  const owner = s && s.me && (s.me.effective_role || s.me.role) === "owner";
  if (!owner) return "";
  const drafts = ((s.docs && s.docs.drafts) || []).filter((row) => row && row.id);
  if (!drafts.length) return "";
  const lines = drafts.map((bill) => {
    const file = bill.file_name || "Paper";
    const vendor = draftVendorName(s, bill);
    const amount = Number(bill.amount_cents) > 0 ? formatCents(bill.amount_cents) : "";
    const state = bill.read_state === "Reading" ? "Reading" : "Draft";
    const unread = bill.read_note
      ? `<p class="fine">${esc(bill.read_note)} <button type="button" class="linkish" data-action="read-again" data-id="${esc(bill.id)}">Read it again</button></p>`
      : "";
    return `<li>${esc(file)} ${esc(vendor)} ${esc(amount)} ${esc(state)} <a href="#/bill/${esc(bill.id)}">Check</a>${unread}</li>`;
  }).join("");
  return `<section class="drafts-to-check"><p class="fine">Drafts to check (${drafts.length})</p><ul>${lines}</ul></section>`;
}

function stateOf(person, key) {
  return Number((person.switches || {})[key] || 0);
}

export function shownState(person, key, picked) {
  if (picked && SET_ON[picked]) return Number(SET_ON[picked][key] || 0);
  return stateOf(person, key);
}

export function seeAsLine(me, team) {
  if (!me || !me.preview_as) return "";
  const row = (team || []).find((person) => person && person.id === me.preview_as);
  const name = row && row.wallet ? shortWallet(row.wallet) : "this person";
  return `<p class="banner-demo" data-see-as>You are seeing Betty as ${esc(name)}. <button type="button" class="btn ghost" data-action="see-as">Back to my desk</button></p>`;
}

function fieldNamed(form, name) {
  if (!form || !form.querySelector) return null;
  return form.querySelector(`[name="${name}"]`);
}

export function showHrList(form, on) {
  if (!form || !form.querySelector) return;
  const list = form.querySelector("[data-hr-list]");
  if (list) list.hidden = !on;
}

function viewerMay(viewer) {
  const owner = !!(viewer && (viewer.effective_role || viewer.role) === "owner" && !viewer.preview_as);
  const hr = !!(viewer && Number((viewer.switches || {}).hr) === 1) && !owner;
  return { owner, hr, may: new Set((viewer && viewer.hr_may) || []) };
}

export function drawerChanges(personId, checked, drawers, viewer) {
  const who = viewerMay(viewer);
  const want = new Set(checked || []);
  const rows = drawers || [];
  const known = new Set(rows.filter((row) => row && row.id).map((row) => row.id));
  for (const id of want) {
    if (!known.has(id)) return { error: "Open that drawer once before sharing it." };
  }
  const give = [];
  const take = [];
  const shown = new Set(DRAWERS.map((pair) => pair[0]));
  for (const drawer of rows) {
    if (!drawer || !shown.has(drawer.id) || drawer.everyone) continue;
    const people = (drawer.people || []).map((item) => String(item));
    const has = people.indexOf(String(personId)) !== -1;
    const on = want.has(drawer.id);
    if (on && !has) {
      if (!(who.owner || (who.hr && who.may.has(`drawer:${drawer.id}`)))) {
        return { error: "Only an Owner can change this drawer." };
      }
      give.push(drawer.id);
    }
    if (!on && has) {
      if (!who.owner) return { error: "Only an Owner can change this drawer." };
      take.push(drawer.id);
    }
  }
  return { give, take };
}

function drawerBox(person, viewer, drawers, id, label) {
  const who = viewerMay(viewer);
  const drawer = (drawers || []).find((row) => row && row.id === id) || null;
  const people = ((drawer && drawer.people) || []).map((item) => String(item));
  const everyone = !!(drawer && drawer.everyone);
  const has = everyone || people.indexOf(String(person.id)) !== -1;
  const allowed = who.owner || (who.hr && who.may.has(`drawer:${id}`) && !!drawer && !everyone);
  let locked = false;
  let sentence = "";
  if (everyone) {
    locked = true;
    sentence = "Everyone on the team can open this.";
  } else if (!allowed || (!who.owner && has)) {
    locked = true;
    sentence = "Only an Owner can change this drawer.";
  }
  const on = has ? " checked" : "";
  const off = locked ? " disabled" : "";
  const note = sentence ? `<p class="fine">${esc(sentence)}</p>` : "";
  return `<label class="check"><input type="checkbox" name="drawer-${id}" value="1"${on}${off}>${esc(label)}</label>${note}`;
}

export function switchPayload(form) {
  const body = { switches: {} };
  for (const key of SWITCHES) {
    const field = fieldNamed(form, `sw-${key}`);
    if (key === "sheets") {
      const number = Number(field && field.value);
      body.switches[key] = number === 1 || number === 2 ? number : 0;
    } else {
      body.switches[key] = field && field.checked ? 1 : 0;
    }
  }
  const limit = fieldNamed(form, "limit");
  const raw = limit ? String(limit.value || "").trim() : "";
  if (!raw) {
    body.limit_cents = null;
  } else if (!/^\d+(\.\d{1,2})?$/.test(raw)) {
    return { error: "Type a limit in dollars, or leave it empty." };
  } else {
    const cents = Math.round(Number(raw) * 100);
    if (!Number.isFinite(cents) || cents < 0) {
      return { error: "Type a limit in dollars, or leave it empty." };
    }
    body.limit_cents = cents;
  }
  if (body.switches.hr === 1) {
    const items = [];
    for (const key of SWITCHES) {
      const box = fieldNamed(form, `hr-${key}`);
      if (box && box.checked) items.push(key);
    }
    for (const pair of DRAWERS) {
      const box = fieldNamed(form, `hr-drawer-${pair[0]}`);
      if (box && box.checked) items.push(`drawer:${pair[0]}`);
    }
    body.hr_may = items;
  }
  const drawers = [];
  const addDrawer = (id) => {
    if (id && drawers.indexOf(id) === -1) drawers.push(id);
  };
  const taxes = fieldNamed(form, "taxes");
  if (taxes && taxes.checked) addDrawer("taxes");
  for (const pair of DRAWERS) {
    const box = fieldNamed(form, `drawer-${pair[0]}`);
    if (box && box.checked) addDrawer(pair[0]);
  }
  return { body, drawers };
}

export function switchCard(person, viewer, picked, drawers) {
  if (!person || person.role === "owner") return "";
  const name = shortWallet(person.wallet);
  const owner = viewer && (viewer.effective_role || viewer.role) === "owner" && !viewer.preview_as;
  const hr = switchOn(viewer, "hr");
  const self = viewer && person.id === viewer.member_id;
  const targetHr = stateOf(person, "hr") === 1;
  const canEdit = (owner || (hr && !self && !targetHr)) && person.status !== "Removed";
  const set = picked || "";
  const rows = SWITCHES.map((key) => {
    const state = shownState(person, key, set);
    const waiting = state === 2 ? ` <span class="fine">Waiting for the Owner</span>` : "";
    const sentence = SENTENCE[key] && (state === 1 || state === 2) ? `<p class="fine">${esc(SENTENCE[key])}</p>` : "";
    if (key === "sheets") {
      const look = state >= 1 ? " selected" : "";
      const change = state >= 2 ? " selected" : "";
      return `<label>${esc(WORDS[key])}<select name="sw-${key}"${canEdit ? "" : " disabled"}>
        <option value="0"${state < 1 ? " selected" : ""}>Off</option>
        <option value="1"${look && !change ? " selected" : ""}>Look</option>
        <option value="2"${change ? " selected" : ""}>Look and change</option>
      </select></label>${sentence}`;
    }
    const on = state === 1 || state === 2;
    return `<label class="check"><input type="checkbox" name="sw-${key}" value="1"${on ? " checked" : ""}${canEdit ? "" : " disabled"}>${esc(WORDS[key])}</label>${waiting}${sentence}`;
  }).join("");
  const sets = SETS.map(([value, label]) => `<option value="${esc(value)}"${value === set ? " selected" : ""}>${esc(label)}</option>`).join("");
  const taxesHidden = set === "bookkeeper" ? "" : " hidden";
  const limit = person.limit_cents == null ? "" : (Number(person.limit_cents) / 100).toFixed(2);
  const may = new Set(person.hr_may || []);
  const hrOn = shownState(person, "hr", set) === 1;
  const hrBlock = owner ? `<fieldset data-hr-list${hrOn ? "" : " hidden"}><legend>What this person may give</legend>${SWITCHES.map((key) => {
    const on = may.has(key) ? " checked" : "";
    return `<label class="check"><input type="checkbox" name="hr-${key}" value="1"${on}>${esc(WORDS[key])}</label>`;
  }).join("")}${DRAWERS.map(([id, label]) => {
    const on = may.has(`drawer:${id}`) ? " checked" : "";
    return `<label class="check"><input type="checkbox" name="hr-drawer-${id}" value="1"${on}>${esc(label)}</label>`;
  }).join("")}</fieldset>` : "";
  const drawerTicks = DRAWERS.map(([id, label]) => drawerBox(person, viewer, drawers, id, label)).join("");
  const yes = owner && (person.waiting || []).length
    ? `<button type="button" class="btn" data-action="switch-yes" data-id="${esc(person.id)}">Yes</button>`
    : "";
  const undo = owner
    ? `<button type="button" class="btn ghost" data-action="switch-undo" data-id="${esc(person.id)}">Undo</button>`
    : "";
  const see = owner
    ? `<button type="button" class="btn ghost" data-action="see-as" data-id="${esc(person.id)}">See Betty as ${esc(name)}</button>`
    : "";
  const lock = hr && !owner && !self && !targetHr && person.role !== "owner"
    ? `<button type="button" class="btn ghost" data-action="lockout" data-id="${esc(person.id)}">Remove</button>`
    : "";
  const save = canEdit
    ? `<button type="submit" class="btn" data-action="switch-save" data-id="${esc(person.id)}">Save</button>`
    : "";
  return `<form class="card pad stack" data-person="${esc(person.id)}">
    <h3>What ${esc(name)} can do</h3>
    <label>Starting set<select name="starting" data-action="switch-starting" data-live="1" data-id="${esc(person.id)}">${sets}</select></label>
    <label class="check"${taxesHidden}><input type="checkbox" name="taxes">Share the Taxes drawer too?</label>
    ${rows}
    ${hrBlock}
    <fieldset><legend>Drawers</legend>${drawerTicks}</fieldset>
    <label>Limit in dollars<input name="limit" value="${esc(limit)}" inputmode="decimal"></label>
    <div class="row">${save}${yes}${undo}${see}${lock}</div>
  </form>`;
}
