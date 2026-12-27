/** One failure sentence, one refresh line, and one id for a repeated save. */

import { freshUploadId } from "./recordwrite.js?v=20261225-13";

export const SERVER_PROBLEM = "Betty's server had a problem. Nothing was saved. Try again in a minute.";
export const CONNECT_GIVE_UP_MS = 30000;
export const BUSY_SIGN_MS = 300;

const freshIds = new Map();

export function plainProblem(status, data) {
  const code = Number(status);
  const failed = code === 0 || (code >= 500 && code <= 599);
  if (!failed) return null;
  const detail = data && data.detail;
  const text = typeof detail === "string" ? detail : (detail && detail.message) || "";
  return { message: SERVER_PROBLEM, detail: String(text || "") };
}

export function refreshLine(when) {
  const time = String(when || "").trim() || "the last open";
  return `Could not refresh. Showing data from ${time}.`;
}

export function connectScreen(elapsedMs) {
  const waited = Number(elapsedMs);
  if (!Number.isFinite(waited) || waited < CONNECT_GIVE_UP_MS) return "connecting";
  return "offline";
}

function freshKey(el, prefix) {
  const action = (el && el.dataset && el.dataset.action) || "";
  const group = (el && el.dataset && el.dataset.group) || "";
  const formId = (el && el.form && el.form.id) || "";
  const place = (el && el.dataset && el.dataset.place) || "";
  return `${action}|${group}|${formId}|${place}|${prefix || ""}`;
}

export function clientRecordId(el, prefix, existing) {
  const known = String(existing || "").trim();
  if (known) return known;
  const key = freshKey(el, prefix);
  const held = (el && el.dataset && el.dataset.freshId) || freshIds.get(key) || "";
  if (held) {
    if (el && el.dataset) el.dataset.freshId = held;
    return held;
  }
  const made = freshUploadId(prefix);
  freshIds.set(key, made);
  if (el && el.dataset) el.dataset.freshId = made;
  return made;
}

export function releaseFreshId(el, prefix) {
  freshIds.delete(freshKey(el, prefix));
  if (el && el.dataset) delete el.dataset.freshId;
}
