/** How the autopay check moves from one vendor to the next. */

const CONTINUES = ["paid", "needs_review", "scheduled", "done", "failed", "cancelled", "timed_out", "expired", "interrupted"];
const CHECKED = ["paid", "needs_review", "scheduled", "done", "failed"];
const STOPPED = ["cancelled", "timed_out", "expired", "interrupted"];

export function autopayContinues(status) {
  return CONTINUES.includes(String(status || ""));
}

export function autopayEndLabel(status) {
  const text = String(status || "");
  if (CHECKED.includes(text)) return "checked";
  if (STOPPED.includes(text)) return "stopped";
  if (text === "skipped: no login" || text === "queued" || text === "checked" || text === "stopped") return text;
  return "";
}

export function autopayBoard(rows) {
  return (rows || []).map((row) => ({
    vendor_id: String((row && row.vendor_id) || ""),
    status: String((row && row.status) || ""),
  }));
}
