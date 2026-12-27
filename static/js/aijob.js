/** Poll one AI job. The page shows this sentence plus the seconds already waited. */

export const THINKING = "Betty is working. This can take about half a minute.";

export function thinkingElapsed(started, now) {
  const from = Number(started);
  const at = Number(now);
  if (!Number.isFinite(from) || !Number.isFinite(at) || at < from) return 0;
  return Math.floor((at - from) / 1000);
}
export const AI_WAIT_MS = 90000;

export function takenResult(result) {
  if (!result || typeof result !== "object" || Array.isArray(result)) return true;
  const keys = Object.keys(result);
  return keys.length === 1 && keys[0] === "fail";
}
const GAP_MS = 2000;
const TRIES = 3;

export async function pollAiJob(jobId, call, onElapsed, control) {
  const started = Date.now();
  const stop = control || {};
  let failures = 0;
  for (;;) {
    if (stop.cancelled) return { ok: false, text: "Cancelled.", cancelled: true };
    if (Date.now() - started >= AI_WAIT_MS) {
      return { ok: false, text: "The AI job did not finish.", dropped: true };
    }
    let row = null;
    try {
      row = await call("/api/ai-jobs/" + encodeURIComponent(jobId));
      failures = 0;
    } catch (error) {
      failures += 1;
      if (failures >= TRIES) throw error;
      await new Promise((resolve) => setTimeout(resolve, GAP_MS));
      continue;
    }
    const elapsed = Math.max(0, Math.round((Date.now() - started) / 1000));
    if (onElapsed) onElapsed(elapsed, row);
    if (row && (row.status === "done" || row.status === "failed")) {
      if (takenResult(row.result)) return { taken: true };
      return row.result;
    }
    await new Promise((resolve) => setTimeout(resolve, GAP_MS));
  }
}
