import { BUSY_SIGN_MS } from "./failopen.js?v=20261225-13";

const DATE_LINE = "Please pick the date, or type month, day, year";

function isDateBox(el) {
  return !!(el && String(el.type || "").toLowerCase() === "date");
}

function dateYear(el) {
  const match = /^(\d+)-/.exec(String((el && el.value) || ""));
  return match ? Number(match[1]) : 0;
}

function farDate(el) {
  const year = dateYear(el);
  return year !== 0 && (year < 2000 || year > 2100);
}

function holdFarDate(form) {
  if (!form || !form.querySelectorAll) return false;
  let held = false;
  form.querySelectorAll("input").forEach((box) => {
    if (!isDateBox(box) || !farDate(box)) return;
    noteBeside(box, DATE_LINE);
    held = true;
  });
  return held;
}

export function noteBeside(el, text) {
  const parent = el && el.parentElement;
  if (!parent || typeof parent.querySelector !== "function") return;
  let note = parent.querySelector("[data-field-hold]");
  if (!text) {
    if (note && typeof note.remove === "function") note.remove();
    return;
  }
  if (!note) {
    note = document.createElement("span");
    note.dataset.fieldHold = "1";
    note.className = "error";
    if (typeof el.insertAdjacentElement === "function") el.insertAdjacentElement("afterend", note);
  }
  note.textContent = text;
}

const allow = new Map();

export function registerActions(map) {
  for (const [name, fn] of Object.entries(map)) {
    if (typeof fn === "function") allow.set(name, fn);
  }
}

function skipsCheck(action) {
  return action === "setup-back" || action === "log-off" || action === "toast-close" || action.startsWith("cancel-") || action.startsWith("close-");
}

function formOf(el) {
  if (el.form) return el.form;
  if (String(el.tagName || "").toLowerCase() === "form") return el;
  return el.closest ? el.closest("form") : null;
}

function isSubmit(event, el) {
  if (event.type === "submit") return true;
  const tag = String(el.tagName || "").toLowerCase();
  const kind = String(el.type || "").toLowerCase();
  return tag === "button" && kind === "submit";
}

const TOUR_ALLOW = new Set(["tour-next", "tour-back", "tour-skip", "word-help", "start-tour"]);

function tourLocked() {
  const root = document.documentElement;
  return !!(root && root.dataset && root.dataset.tour === "1");
}

function showBusySign() {
  if (typeof document === "undefined" || !document.body || typeof document.createElement !== "function") return;
  if (typeof document.getElementById === "function" && document.getElementById("action-busy")) return;
  const sign = document.createElement("p");
  sign.id = "action-busy";
  if (typeof sign.setAttribute === "function") sign.setAttribute("role", "status");
  sign.textContent = "Working…";
  if (typeof document.body.appendChild === "function") document.body.appendChild(sign);
}

function liveBusyControl(actionName) {
  if (!actionName || typeof document === "undefined" || typeof document.querySelector !== "function") return null;
  const escape = globalThis.CSS && typeof CSS.escape === "function" ? CSS.escape : (value) => String(value);
  try {
    return document.querySelector(`[data-action="${escape(actionName)}"]`);
  } catch {
    return null;
  }
}

function finishBusy(el, actionName, timer, mark) {
  clearTimeout(timer);
  const nodes = [el];
  const live = liveBusyControl(actionName);
  if (live && live !== el) nodes.push(live);
  for (const node of nodes) {
    if (!node || !node.dataset) continue;
    delete node.dataset.busy;
    if (typeof node.removeAttribute === "function") node.removeAttribute("aria-busy");
    node.disabled = false;
  }
  const root = typeof document !== "undefined" ? document.documentElement : null;
  if (root && root.dataset && root.dataset.actionBusy === actionName) delete root.dataset.actionBusy;
  if (!mark.shown) return;
  const sign = typeof document !== "undefined" && typeof document.getElementById === "function"
    ? document.getElementById("action-busy")
    : null;
  if (sign && typeof sign.remove === "function") sign.remove();
}

function invoke(event) {
  const submitter = event.type === "submit" ? event.submitter : null;
  const el = submitter && submitter.dataset && submitter.dataset.action
    ? submitter
    : event.target.closest("[data-action]");
  if (!el) return;
  const fn = allow.get(el.dataset.action || "");
  if (!fn) return;
  if (tourLocked() && !TOUR_ALLOW.has(el.dataset.action || "")) {
    event.preventDefault();
    return;
  }
  const tag = String(el.tagName || "").toLowerCase();
  const kind = String(el.type || "").toLowerCase();
  // A tick, radio, list, text, or date field runs on change. Its click would run the action again.
  // A file field's click opens the picker, so that click is not cancelled and does not run the action.
  const field = tag === "select" || tag === "textarea"
    || (tag === "input" && kind !== "button" && kind !== "submit" && kind !== "reset" && kind !== "image");
  if (field) {
    if (event.type !== "change") return;
  } else if (event.type === "change") {
    return;
  }
  if (isSubmit(event, el) && !skipsCheck(el.dataset.action || "")) {
    const form = formOf(el);
    if (form && typeof form.checkValidity === "function" && !form.checkValidity()) {
      event.preventDefault();
      if (typeof form.reportValidity === "function") form.reportValidity();
      return;
    }
    if (form && holdFarDate(form)) {
      event.preventDefault();
      return;
    }
  }
  if (el.dataset.busy === "1") {
    event.preventDefault();
    return;
  }
  if (event.type === "submit") event.preventDefault();
  else if (event.type === "click" && (tag === "a" || tag === "button")) event.preventDefault();
  el.dataset.busy = "1";
  if (typeof el.setAttribute === "function") el.setAttribute("aria-busy", "true");
  el.disabled = true;
  const actionName = el.dataset.action || "";
  const root = typeof document !== "undefined" ? document.documentElement : null;
  if (root && root.dataset) root.dataset.actionBusy = actionName;
  const mark = { shown: false };
  const timer = setTimeout(() => {
    mark.shown = true;
    showBusySign();
  }, BUSY_SIGN_MS);
  if (timer.unref) timer.unref();
  let result;
  try {
    result = fn(el, event);
  } catch (error) {
    finishBusy(el, actionName, timer, mark);
    throw error;
  }
  if (result && typeof result.then === "function") {
    return result.then(() => {
      finishBusy(el, actionName, timer, mark);
    }, (error) => {
      finishBusy(el, actionName, timer, mark);
      throw error;
    });
  }
  finishBusy(el, actionName, timer, mark);
}

document.addEventListener("click", (event) => {
  if (!tourLocked()) return;
  const link = event.target && event.target.closest && event.target.closest("a[href]");
  if (!link) return;
  const actionEl = event.target.closest("[data-action]");
  const action = actionEl && actionEl.dataset ? actionEl.dataset.action : "";
  if (TOUR_ALLOW.has(action)) return;
  event.preventDefault();
  event.stopPropagation();
}, true);
document.addEventListener("click", invoke);
document.addEventListener("submit", invoke);
document.addEventListener("change", (event) => {
  if (!tourLocked()) return;
  event.preventDefault();
  event.stopPropagation();
}, true);
document.addEventListener("change", invoke);
document.addEventListener("invalid", (event) => {
  const target = event.target;
  if (!isDateBox(target)) return;
  event.preventDefault();
  noteBeside(target, DATE_LINE);
}, true);

document.addEventListener("input", (event) => {
  const target = event.target;
  if (isDateBox(target)) {
    const off = (target.validity && target.validity.badInput) || farDate(target);
    noteBeside(target, off ? DATE_LINE : "");
  }
  const el = event.target.closest("[data-live]");
  if (!el) return;
  const fn = allow.get(el.dataset.action || "");
  if (!fn) return;
  fn(el, event);
});
