/** Puts a started run on the desk state. The caller then starts that slot's poll. */

export function assignRunWatch(state, run, kind) {
  const row = run && run.id ? run : null;
  if (kind === "autopay") {
    state.autopayRun = row;
    return { slot: "autopay", poll: !!row };
  }
  state.payRun = row;
  state.payRunId = row ? row.id : "";
  return { slot: "pay", poll: !!row };
}
