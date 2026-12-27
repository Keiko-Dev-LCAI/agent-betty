/* Confirm returns while the run is still on the confirm step. The bill changes only when the run finishes. */

export function payOutcome(run) {
  const status = String((run && run.status) || "");
  const receipt = run && run.receipt ? run.receipt : {};
  const conf = String(receipt.conf_number || "").trim();
  if (status === "paid" && conf) {
    return {
      kind: "paid",
      paid_date: String(receipt.paid_date || ""),
      conf_number: conf,
    };
  }
  if (status === "paid") {
    return { kind: "review", reason: "The payment finished without a confirmation number." };
  }
  if (status === "scheduled") {
    const reason = String((run && run.last_message) || "").trim();
    return { kind: "scheduled", reason };
  }
  if (status === "needs_review") {
    const reason = String((run && run.last_message) || "").trim() || "The confirmation did not match the bill.";
    return { kind: "review", reason };
  }
  if (run && run.reached === false && !Number(run.submitted)) {
    const reason = String((run && run.last_message) || "").trim();
    return { kind: "again", reason };
  }
  return { kind: "wait" };
}

export function receiptModel(run, mode) {
  const name = String((run && run.model) || "").trim();
  if (name) return name;
  if (mode === "mock" || mode === "practice") return "practice";
  return "";
}
