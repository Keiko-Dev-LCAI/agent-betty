import { takenResult } from "./aijob.js?v=20261225-13";

export function readCap(source) {
  if (!source || typeof source !== "object") return null;
  const nested = source.cap && typeof source.cap === "object" ? source.cap : null;
  const raw = nested && (nested.reason || nested.again) ? nested : ((source.reason || source.again) ? source : null);
  if (!raw) return null;
  const reason = String(raw.reason || "").trim();
  const again = String(raw.again || "").trim();
  if (!reason || !again) return null;
  return { reason, again, still: String(raw.still || "").trim() };
}

export function capSentence(field) {
  if (!field) return "";
  return [field.reason, field.again, field.still].filter(Boolean).join(" ");
}

export function askOutcome(error) {
  const message = String((error && error.message) || "Ask did not finish.").trim() || "Ask did not finish.";
  const status = Number(error && error.status) || 0;
  if (status === 429) {
    const field = readCap(error);
    if (field) return capSentence(field);
    return `${message} Try again tomorrow.`;
  }
  if (status === 408 || status === 503 || status === 504) return `${message} Try again in a few minutes.`;
  return `${message} Try again.`;
}

export function pushAsk(history, row) {
  const list = Array.isArray(history) ? history.slice() : [];
  if (row) list.push(row);
  return list.slice(-30);
}

const ASK_JOB = /^aj-[a-f0-9]{16}$/;

export function rememberAskJob(storage, job, question) {
  const id = String(job || "");
  if (!ASK_JOB.test(id) || !storage) return false;
  try {
    storage.setItem("ab.askPending", JSON.stringify({ job: id, question: String(question || "").slice(0, 500) }));
    return true;
  } catch {
    return false;
  }
}

export function readAskJob(storage) {
  if (!storage) return null;
  try {
    const parsed = JSON.parse(storage.getItem("ab.askPending") || "null");
    const id = parsed && String(parsed.job || "");
    if (!ASK_JOB.test(id)) return null;
    return { job: id, question: String(parsed.question || "").slice(0, 500) };
  } catch {
    return null;
  }
}

export function forgetAskJob(storage) {
  if (!storage) return;
  try { storage.removeItem("ab.askPending"); } catch { /* private mode */ }
}

export const STILL_WORKING = "Betty is still working.";
export const ASK_WAIT_MS = 180000;
const ASK_GAP_MS = 2000;
const ASK_TRIES = 3;

export async function pollAsk(jobId, call, onElapsed, control) {
  const started = Date.now();
  const stop = control || {};
  let failures = 0;
  for (;;) {
    if (stop.cancelled) return { ok: false, text: "Cancelled.", cancelled: true };
    if (Date.now() - started >= ASK_WAIT_MS) {
      return { ok: false, text: "The AI job did not finish.", dropped: true };
    }
    let row = null;
    try {
      row = await call("/api/ai-jobs/" + encodeURIComponent(jobId));
      failures = 0;
    } catch (error) {
      failures += 1;
      if (failures >= ASK_TRIES) throw error;
      await new Promise((resolve) => setTimeout(resolve, ASK_GAP_MS));
      continue;
    }
    const elapsed = Math.max(0, Math.round((Date.now() - started) / 1000));
    if (onElapsed) onElapsed(elapsed, row);
    if (row && (row.status === "done" || row.status === "failed")) {
      if (takenResult(row.result)) return { taken: true };
      return row.result;
    }
    await new Promise((resolve) => setTimeout(resolve, ASK_GAP_MS));
  }
}
