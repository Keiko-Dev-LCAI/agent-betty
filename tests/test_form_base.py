"""An open form stays on the copy it was drawn from."""

from tests.bzutil import call_js, js_dir

SCRIPT = r"""
import { conflictText } from "./recordkind.js";
import {
  applyPicks, holdClears, mergeOver, personRecord, refreshNotice, refreshPlan, showValue,
} from "./formbase.js";

if (conflictText("contact", "") !== "Someone else changed this contact. Here's the latest version.") {
  throw new Error("two-arg contact");
}
if (conflictText("event", "kiln-writer") !== "Someone else changed this event. kiln-writer saved it. Here's the latest version.") {
  throw new Error("two-arg event");
}

const kinds = [
  ["contact", "c1", ["role", "Role", "Clerk", "Lead"], ["notes", "Notes", "Old note", "Their note"]],
  ["site", "s1", ["name", "Name", "Northpier", "Harbor"], ["purpose", "What it's for", "Pay", "Orders"]],
  ["policy", "p1", ["title", "Title", "Hours", "Holiday"], ["body", "Section", "Weekdays", "Closed Friday"]],
  ["bill", "b1", ["category", "Category", "Paper", "Glass"], ["notes", "Notes", "Dock", "Gate 4"]],
  ["vendor", "v1", ["legal_name", "Legal name", "Northpier", "Harbor"], ["notes", "Notes", "Net 30", "Net 15"]],
  ["login", "l1", ["label", "Label", "Sample", "Backup"], ["username", "Username", "clerk", "lead"]],
  ["profile", "profile", ["legal_name", "Legal name", "Northpier", "Harbor"], ["phone", "Phone", "2175550100", "2175550199"]],
  ["event", "ev1", ["title", "Title", "Delivery", "Pickup"], ["notes", "Notes", "Morning", "Afternoon"]],
  ["customize", "customize", ["template", "Template", "basic", "full"], ["categories", "Category", ["Paper"], ["Glass"]]],
];

function row(kind, rev, left, right) {
  const record = { id: kind.id, rev };
  record[kind.a[0]] = left;
  record[kind.b[0]] = right;
  return record;
}

function labelsOf(kind) {
  return { [kind.a[0]]: kind.a[1], [kind.b[0]]: kind.b[1] };
}

function third(value) {
  return Array.isArray(value) ? ["Other"] : `${value} other`;
}

for (const spec of kinds) {
  const kind = { kind: spec[0], id: spec[1], a: spec[2], b: spec[3] };
  const labels = labelsOf(kind);
  const drawn = row(kind, 2, kind.a[2], kind.b[2]);
  const snap = { rev: drawn.rev, kind: kind.kind, id: kind.id, values: drawn, labels };

  const typedA = row(kind, 9, kind.a[3], kind.b[2]);
  typedA.updated_at = "later";
  const sent = personRecord(drawn, typedA);
  if (sent.rev !== 2) throw new Error(`${kind.kind} rev`);
  if (JSON.stringify(sent[kind.a[0]]) !== JSON.stringify(kind.a[3])) throw new Error(`${kind.kind} mine`);
  if (JSON.stringify(sent[kind.b[0]]) !== JSON.stringify(kind.b[2])) throw new Error(`${kind.kind} untouched`);
  if (sent.updated_at) throw new Error(`${kind.kind} updated`);

  const latestB = row(kind, 3, kind.a[2], kind.b[3]);
  const orderA = mergeOver(drawn, row(kind, 2, kind.a[3], kind.b[2]), latestB, labels);
  if (orderA.conflicts.length) throw new Error(`${kind.kind} order A conflict`);
  if (JSON.stringify(orderA.record[kind.a[0]]) !== JSON.stringify(kind.a[3])) throw new Error(`${kind.kind} order A mine`);
  if (JSON.stringify(orderA.record[kind.b[0]]) !== JSON.stringify(kind.b[3])) throw new Error(`${kind.kind} order A theirs`);
  if (orderA.record.rev !== 3) throw new Error(`${kind.kind} order A rev`);

  const latestA = row(kind, 4, kind.a[3], kind.b[2]);
  const orderB = mergeOver(drawn, row(kind, 2, kind.a[2], kind.b[3]), latestA, labels);
  if (orderB.conflicts.length) throw new Error(`${kind.kind} order B conflict`);
  if (JSON.stringify(orderB.record[kind.a[0]]) !== JSON.stringify(kind.a[3])) throw new Error(`${kind.kind} order B theirs`);
  if (JSON.stringify(orderB.record[kind.b[0]]) !== JSON.stringify(kind.b[3])) throw new Error(`${kind.kind} order B mine`);

  const collided = row(kind, 5, third(kind.a[2]), kind.b[2]);
  const same = mergeOver(drawn, row(kind, 2, kind.a[3], kind.b[2]), collided, labels);
  if (same.conflicts.length !== 1) throw new Error(`${kind.kind} same count`);
  if (same.conflicts[0].label !== kind.a[1]) throw new Error(`${kind.kind} same label`);
  if (JSON.stringify(same.conflicts[0].yours) !== JSON.stringify(kind.a[3])) throw new Error(`${kind.kind} yours`);
  if (JSON.stringify(same.conflicts[0].theirs) !== JSON.stringify(third(kind.a[2]))) throw new Error(`${kind.kind} theirs`);
  if (JSON.stringify(same.record[kind.a[0]]) === JSON.stringify(kind.a[3])) throw new Error(`${kind.kind} overwrite`);
  const picked = applyPicks(same.record, same.conflicts, { [kind.a[0]]: kind.a[3] });
  if (JSON.stringify(picked[kind.a[0]]) !== JSON.stringify(kind.a[3])) throw new Error(`${kind.kind} pick`);
  const theirs = applyPicks(same.record, same.conflicts, { [kind.a[0]]: third(kind.a[2]) });
  if (JSON.stringify(theirs[kind.a[0]]) !== JSON.stringify(third(kind.a[2]))) throw new Error(`${kind.kind} pick theirs`);

  const dirty = refreshPlan(snap, true, null, latestB, "kiln-writer", { [kind.a[0]]: kind.a[3] });
  if (dirty.action !== "told" || !dirty.notice) throw new Error(`${kind.kind} tell`);
  const notice = dirty.notice;
  if (!notice.includes("This page still shows what you typed.")) throw new Error(`${kind.kind} yours sentence`);
  if (notice.includes("Here's the latest version")) throw new Error(`${kind.kind} latest sentence`);
  const changed = notice.split("Changed:")[1] || "";
  if (changed.includes(kind.a[1])) throw new Error(`${kind.kind} own label ${changed}`);
  if (!changed.includes(kind.b[1])) throw new Error(`${kind.kind} other label ${changed}`);
  if (changed.includes(kind.a[0]) || changed.includes(kind.b[0])) throw new Error(`${kind.kind} code ${changed}`);
  if (refreshPlan(snap, false, null, latestB, "kiln-writer", {}).action !== "replaced") throw new Error(`${kind.kind} clean`);
  if (refreshPlan(null, true, null, latestB, "kiln-writer", {}).action !== "placed") throw new Error(`${kind.kind} closed`);
  if (refreshPlan(snap, true, null, drawn, "kiln-writer", { [kind.a[0]]: kind.a[3] }).action !== "kept") throw new Error(`${kind.kind} older`);
  const again = refreshPlan(snap, true, { id: kind.id, rev: latestB.rev }, latestB, "kiln-writer", {});
  if (!again.again) throw new Error(`${kind.kind} again`);
  if (!holdClears({ id: kind.id }, ["other"])) throw new Error(`${kind.kind} leave`);
  if (holdClears({ id: kind.id }, [kind.id])) throw new Error(`${kind.kind} stay`);
}

if (holdClears(null, []) !== false) throw new Error("no hold");
const quiet = refreshNotice("contact", "", { role: "Lead" }, { role: "Clerk" }, {});
if (!quiet.includes("Changed: the saved copy.")) throw new Error("quiet");
if (quiet.includes("role")) throw new Error("quiet code");
if (showValue("") !== "(empty)" || showValue("x".repeat(90)).length !== 81) throw new Error("show");
const boxNotice = refreshNotice(
  "bill", "",
  { amount_cents: 184000, ships_cold: "" },
  { amount_cents: 226400, ships_cold: false },
  { amount_cents: "Amount", ships_cold: "Ships cold" },
);
if (!boxNotice.includes("Amount")) throw new Error("amount named");
if (boxNotice.includes("Ships cold")) throw new Error(`unticked named ${boxNotice}`);
const ticked = refreshNotice(
  "bill", "",
  { ships_cold: false },
  { ships_cold: true },
  { ships_cold: "Ships cold" },
);
if (!ticked.includes("Ships cold")) throw new Error("ticked unnamed");
const zero = refreshNotice("bill", "", { crates: 0 }, { crates: false }, { crates: "Crates" });
if (!zero.includes("Crates")) throw new Error("zero collapsed");
const list = refreshNotice("bill", "", { tags: [] }, { tags: "" }, { tags: "Tags" });
if (!list.includes("Tags")) throw new Error("list collapsed");
process.stdout.write("ok\n");
"""


def test_open_form_keeps_the_drawn_copy(tmp_path):
    folder = js_dir(tmp_path)
    done = call_js(folder, SCRIPT)
    assert done.returncode == 0, done.stderr or done.stdout
    assert "ok" in done.stdout
