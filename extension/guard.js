/** Hands and eyes only. The server already decided with pay_gate. No second rule list. */

export function hostOf(url) {
  try { return new URL(url).hostname.toLowerCase(); } catch { return ""; }
}

export function hostLocked(ctx, url) {
  const host = hostOf(url);
  if (!host) return "bad_url";
  if (ctx && ctx.demo) {
    const sample = String(ctx.sampleHost || "").toLowerCase();
    if (!sample || host !== sample) return "demo_host";
  }
  const list = ctx && Array.isArray(ctx.hosts) ? ctx.hosts : null;
  if (list && list.length) {
    for (const item of list) {
      const site = String(item || "").toLowerCase();
      if (!site) continue;
      if (host === site || host.endsWith("." + site)) return "";
    }
    return "vendor_host";
  }
  const allowed = String((ctx && ctx.host) || "").toLowerCase();
  if (allowed && host !== allowed) return "vendor_host";
  return "";
}

function decisionOf(command) {
  const payload = (command && command.payload) || {};
  return payload.decision || command.decision || {};
}

export function commandStale(command, run, nowMono) {
  const op = String(command && command.op || "");
  const ttl = Number(command && command.ttl_s);
  const received = Number(command && command.received_mono);
  const now = Number(nowMono);
  const clock = Number.isFinite(now) ? now : (typeof performance !== "undefined" ? performance.now() : 0);
  if (Number.isFinite(ttl) && ttl > 0 && Number.isFinite(received) && Number.isFinite(clock) && clock > 0) {
    if (clock > received + ttl * 1000) return "expired";
  } else {
    const exp = Number(command && command.expires_at || 0);
    if (!exp || exp <= Date.now() / 1000) return "expired";
  }
  const decision = decisionOf(command);
  const kind = String(decision.kind || "");
  if (kind === "stop") return String(decision.rule || "stop");
  if (kind !== "allowed" && kind !== "pass") return "decision";
  if (op === "open") return String(command.run_id || "") ? "" : "run";
  if (op === "close" || op === "wipe") {
    if (!run || !run.runId) return "";
    if (String(command.run_id || "") !== String(run.runId || "")) return "run";
    return "";
  }
  if (!run || String(command.run_id || "") !== String(run.runId || "")) return "run";
  return "";
}

function fieldOf(outline, ref) {
  for (const field of (outline || {}).fields || []) {
    if (field && String(field.ref || "") === String(ref || "")) return field;
  }
  return null;
}

function knownRef(outline, ref) {
  const key = String(ref || "");
  if (!key) return false;
  for (const list of ["headings", "fields", "buttons"]) {
    for (const row of (outline || {})[list] || []) {
      if (row && String(row.ref || "") === key) return true;
    }
  }
  return false;
}

export function secretFits(field, role) {
  if (!field) return false;
  const type = String(field.type || "").toLowerCase();
  if (role === "password") return type === "password";
  if (role === "username") {
    const auto = String(field.autocomplete || "").toLowerCase();
    if (type === "password" || type === "hidden" || type === "number") return false;
    if (auto === "transaction-amount") return false;
    return true;
  }
  return false;
}

function amountField(field) {
  const type = String(field.type || "").toLowerCase();
  const auto = String(field.autocomplete || "").toLowerCase();
  return auto === "transaction-amount" || type === "number";
}

function guardGroupsOk(groups) {
  if (!groups.length || !/^\d+$/.test(groups[0]) || groups[0].length < 1 || groups[0].length > 3) return false;
  return groups.slice(1).every((part) => /^\d+$/.test(part) && part.length === 3);
}

function guardJoin(whole, frac) {
  if (!/^\d+$/.test(whole) || whole.length > 12) return null;
  const cents = Number(whole) * 100 + Number((frac + "00").slice(0, 2));
  return Number.isSafeInteger(cents) ? cents : null;
}

function guardCentDigits(frac) {
  if (frac.length === 1 || frac.length === 2) return frac;
  if (frac.length > 2 && /^0+$/.test(frac.slice(2))) return frac.slice(0, 2);
  return "";
}

export function parseCents(value) {
  let raw = String(value || "").trim().replace(/\busd\b/ig, "").replace(/[€$£\s]/g, "");
  let negative = false;
  if (raw.startsWith("(") && raw.endsWith(")")) {
    negative = true;
    raw = raw.slice(1, -1);
  }
  if (raw.startsWith("-")) {
    negative = true;
    raw = raw.slice(1);
  } else if (raw.startsWith("+")) {
    raw = raw.slice(1);
  }
  if (!/^\d+(?:[.,]\d+)*$/.test(raw)) return null;
  const hasDot = raw.includes(".");
  const hasComma = raw.includes(",");
  if (hasDot && hasComma) {
    const decAt = Math.max(raw.lastIndexOf("."), raw.lastIndexOf(","));
    const frac = guardCentDigits(raw.slice(decAt + 1));
    const whole = raw.slice(0, decAt);
    if (!frac) return null;
    const thou = raw[decAt] === "." ? "," : ".";
    if (!whole.includes(thou)) return null;
    const groups = whole.split(thou);
    if (!guardGroupsOk(groups)) return null;
    const joined = guardJoin(groups.join(""), frac);
    if (joined === null) return null;
    return negative ? -joined : joined;
  }
  if (!hasDot && !hasComma) {
    const cents = guardJoin(raw, "");
    return cents === null ? null : (negative ? -cents : cents);
  }
  const sep = hasDot ? "." : ",";
  const parts = raw.split(sep);
  const last = parts[parts.length - 1];
  const groups = parts.slice(0, -1);
  let cents = null;
  if (sep === "," && last.length === 3 && guardGroupsOk(parts)) {
    cents = guardJoin(parts.join(""), "");
  } else if (sep === "." && last.length === 3 && parts.length === 2) {
    return null;
  } else {
    const frac = guardCentDigits(last);
    if (frac) {
      if (groups.length === 1) cents = /^\d+$/.test(groups[0]) ? guardJoin(groups[0], frac) : null;
      else if (guardGroupsOk(groups)) cents = guardJoin(groups.join(""), frac);
    } else if (parts.length > 2 && guardGroupsOk(parts)) {
      cents = guardJoin(parts.join(""), "");
    }
  }
  if (cents === null) return null;
  return negative ? -cents : cents;
}

export function amountStop(outline, billCents) {
  const wanted = Number(billCents);
  if (!Number.isFinite(wanted)) return "";
  for (const field of (outline || {}).fields || []) {
    if (!field || !amountField(field)) continue;
    const shown = String(field.value || "").trim();
    if (!shown || shown === "••••") continue;
    const cents = parseCents(shown);
    if (cents === null || cents !== wanted) return "amount";
  }
  return "";
}

export function pageRule(command, run, outline) {
  const op = String(command && command.op || "");
  const payload = (command && command.payload) || {};
  if (op === "outline" || op === "act" || op === "type_secret") {
    const wrong = amountStop(outline, run && run.amountCents);
    if (wrong) return wrong;
  }
  if (op === "type_secret") {
    if (!secretFits(fieldOf(outline, payload.ref), payload.role)) return "secret_field";
  }
  if (op === "act" && String(payload.action || "") === "type") {
    const field = fieldOf(outline, payload.ref);
    if (field && String(field.type || "").toLowerCase() === "password") return "secret_field";
  }
  if (op === "act" && (payload.action === "click" || payload.action === "type" || payload.action === "select")) {
    if (!knownRef(outline, payload.ref)) return "ref";
  }
  if (op === "wait_code" && !knownRef(outline, payload.ref)) return "ref";
  return "";
}
