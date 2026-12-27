import assert from "node:assert/strict";
import { reminderPlan } from "../static/js/calendar.js";
import {
  paperAttention, paperReminderItems, remindOn, shiftDate, suggestDate,
} from "../static/js/paperdates.js";
import { paperEntry } from "../static/js/papersearch.js";

assert.equal(shiftDate("2026-03-01", -90), "2025-12-01");
assert.equal(shiftDate("2024-03-01", -1), "2024-02-29");
assert.equal(shiftDate("2026-02-31", -1), "");
assert.equal(shiftDate("2026-03-01", 1.5), "");

assert.equal(remindOn({ end: "2026-03-01", remind: "90" }), "2025-12-01");
assert.equal(remindOn({ end: "2026-03-01", remind: "90", remindOn: "2026-02-01" }), "2026-02-01");
assert.equal(remindOn({ answer: "2026-05-10", remind: "7" }), "2026-05-03");
assert.equal(remindOn({ end: "2026-03-01", remind: "12" }), "");

const now = Date.parse("2026-01-01T12:00:00Z") / 1000;
const epochFor = (day) => Date.parse(`${day}T09:00:00Z`) / 1000;
const items = paperReminderItems([
  { kind: "paper", id: "p1", name: "Shop lease", end: "2026-07-20", remind: "1" },
  { kind: "paper", id: "p1b", name: "Same morning", end: "2026-07-20", remind: "1" },
  { kind: "paper", id: "p2", name: "Far lease", end: "2027-06-01", remind: "1" },
  { kind: "paper", id: "p3", name: "Claim", answer: "2026-04-01", remind: "30", answered: true },
  { kind: "contact", id: "c1", name: "Plumber", end: "2026-02-01", remind: "1" },
], now, epochFor);
assert.equal(items.length, 1);
assert.deepEqual(Object.keys(items[0]).sort(), ["epoch", "kind"]);
assert.equal(items[0].kind, "paper");
assert.equal(JSON.stringify(items).includes("Shop"), false);
assert.equal(JSON.stringify(items).includes("p1"), false);
const soon = epochFor("2026-07-19");
assert.equal(items[0].epoch, soon);
assert.equal(soon > now + 60 * 86400, true);
assert.equal(soon < now + 365 * 86400, true);

const plan = reminderPlan({
  docs: { bills: [], events: [], profile: { timezone: "UTC" } },
  me: { reminders: { payby: false, due: false, overdue: false, event: false } },
  paperEntries: [{ kind: "paper", id: "p1", name: "Shop lease", end: "2026-07-20", remind: "1" }],
}, now);
assert.equal(plan.length, 1);
assert.equal(plan[0].kind, "paper");
assert.equal(JSON.stringify(plan).includes("Shop"), false);
assert.equal(plan[0].epoch > now + 60 * 86400, true);

const found = suggestDate("Please answer by March 4, 2026\nOther text");
assert.deepEqual(found, { date: "2026-03-04", line: "Please answer by March 4, 2026" });
assert.equal(suggestDate("not a day 2026-02-31\nEnds 2026-04-02").date, "2026-04-02");
assert.equal(suggestDate("no date here"), null);

const box = paperAttention([
  { kind: "paper", id: "e1", name: "Policy", end: "2026-08-01" },
  { kind: "paper", id: "e2", name: "Old", end: "2026-01-01" },
  { kind: "paper", id: "a1", name: "Letter", answer: "2026-05-01", answered: false },
  { kind: "paper", id: "a2", name: "Later", answer: "2026-07-01", answered: false },
  { kind: "paper", id: "a3", name: "Done", answer: "2026-05-01", answered: true },
], "2026-06-01");
assert.deepEqual(box.ending.map((row) => row.id), ["e1"]);
assert.equal(box.answers.find((row) => row.id === "a1").late, true);
assert.equal(box.answers.find((row) => row.id === "a2").late, false);
assert.equal(box.answers.some((row) => row.id === "a3"), false);

const entry = paperEntry({
  id: "p9",
  card: { name: "Claim", date: "2026-01-02", answer: "2026-04-01", remind: "30" },
  drawerId: "taxes",
  drawerName: "Taxes",
  read: { v: 1, read: true, answered: false, pages: [] },
});
assert.equal(entry.dates.includes("2026-04-01"), true);
assert.equal(entry.remind, "30");
assert.equal(entry.answered, false);

console.log("NODE_OK");
