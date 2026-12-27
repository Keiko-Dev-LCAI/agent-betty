import { keep } from "./program.js?v=20261225-13";
import { missingWizardFields } from "./sample.js?v=20261225-13";

export const SETUP_LABELS = keep({
  1: "Company info",
  2: "Team, roles and permissions",
  3: "Logins",
  4: "Vendors",
  5: "Payment rules",
  6: "Who takes over",
});

export const OWNER_ONLY = keep([2, 3, 5]);

export function visibleSteps(role, hosted) {
  if (role === "owner") {
    const steps = [1, 2, 3, 4, 5];
    if (hosted) steps.push(6);
    return steps;
  }
  return [1, 4];
}

export function showSetupCard(setup, role) {
  if (role !== "owner" || !setup) return false;
  if (setup.dismissed) return false;
  return !!setup.needed;
}

export function queueInvite(pinSet, wallet, role, pending) {
  const list = Array.isArray(pending) ? pending.map((row) => ({ wallet: row.wallet, role: row.role })) : [];
  const row = { wallet: String(wallet || "").trim(), role: String(role || "approver") };
  if (!row.wallet) return { pending: list, send: null };
  if (!pinSet) {
    list.push(row);
    return { pending: list, send: null };
  }
  return { pending: list, send: row };
}

function textOf(value) {
  return String(value || "").trim();
}

export function setupFacts(s) {
  const state = s || {};
  const docs = state.docs || {};
  const me = state.me || {};
  return {
    role: me.effective_role || me.role || "owner",
    profile: docs.profile || state.setupProfile || null,
    team: state.team || [],
    logins: docs.logins || [],
    vendors: docs.vendors || [],
    me: state.me || null,
    autoRules: state.autoRules || [],
    hosted: !!(me.mode && me.mode !== "demo"),
  };
}

export function profileStepDone(profile) {
  if (!profile || typeof profile !== "object") return false;
  return missingWizardFields(profile).length === 0;
}

export function teamStepDone(team) {
  if (!Array.isArray(team)) return false;
  return team.some((person) => {
    if (!person || typeof person !== "object") return false;
    if (textOf(person.status).toLowerCase() === "removed") return false;
    return !!(textOf(person.id) || textOf(person.wallet));
  });
}

export function loginStepDone(logins) {
  if (!Array.isArray(logins)) return false;
  return logins.some((row) => row && textOf(row.id));
}

export function vendorStepDone(vendors) {
  if (!Array.isArray(vendors)) return false;
  return vendors.some((row) => row && textOf(row.id) && row.active !== false);
}

function ruleTurnedOn(rules) {
  if (!rules || typeof rules !== "object") return false;
  return Object.keys(rules).some((key) => rules[key] && rules[key].on === true);
}

export function rulesStepDone(me, autoRules) {
  if (me && Number(me.spending_limit_cents) > 0) return true;
  if (me && Number(me.approver_limit_cents) > 0) return true;
  if (me && ruleTurnedOn(me.rules)) return true;
  return Array.isArray(autoRules) && autoRules.some((row) => row && row.active === true);
}

export function setupMarks(facts) {
  const source = facts || {};
  const marks = {
    1: profileStepDone(source.profile),
    2: teamStepDone(source.team),
    3: loginStepDone(source.logins),
    4: vendorStepDone(source.vendors),
    5: rulesStepDone(source.me, source.autoRules),
    6: !!(source.me && source.me.next_ready),
  };
  const steps = visibleSteps(source.role || "owner", source.hosted);
  const done = steps.filter((step) => marks[step]).length;
  return { marks, done, total: steps.length, needed: done < steps.length };
}

export function seedProgress(label, index, total) {
  const name = textOf(label) || "records";
  const at = Math.max(0, Number(index) || 0);
  const all = Math.max(0, Number(total) || 0);
  if (!all) return `Saving the business… ${name}`;
  return `Saving the business… ${name} ${at} of ${all}`;
}
