import assert from "node:assert/strict";
import {
  NEW_CONTACT, cardView, codeDots, groupsToShow, keptCode, pastEnd, phoneHref, wallLines,
} from "../static/js/hurry.js";

assert.equal(phoneHref("(217) 555-0100"), "tel:2175550100");
assert.equal(phoneHref("+1 217 555 0100"), "tel:+12175550100");
assert.equal(phoneHref("call the plumber"), "");
assert.equal(phoneHref("12345"), "");
assert.equal(phoneHref("1".repeat(16)), "");

assert.equal(pastEnd("2026-01-01", "2026-01-02"), true);
assert.equal(pastEnd("2026-01-02", "2026-01-02"), false);
assert.equal(pastEnd("soon", "2026-01-02"), false);

assert.equal(keptCode("0012"), "0012");
assert.equal(keptCode(12), "");
assert.equal(codeDots(), "••••");

const groups = [
  { id: "repairs", name: "Emergency repairs" },
  { id: "insure", name: "Insurance" },
];
const cards = [{ id: "card0001", group_id: "repairs" }];
assert.deepEqual(groupsToShow(groups, cards, []).map((group) => group.id), ["repairs"]);

const missing = cardView({ id: "card0001", group_id: "repairs", target_kind: "contact" }, null, "2026-12-26", true);
assert.equal(missing.missing, true);
assert.equal(missing.line, NEW_CONTACT);
const hidden = cardView({ id: "card0001", target_kind: "contact" }, null, "2026-12-26", false);
assert.equal(hidden.line, "This card is not available.");
const paper = cardView({ id: "card0002", target_kind: "paper" }, null, "2026-12-26", true);
assert.equal(paper.line, "This card needs a new paper");

const late = cardView(
  { id: "card0003", group_id: "insure", target_kind: "paper" },
  { name: "Shop policy", policy_no: "POL-9", phone: "2175550100", end: "2020-01-01" },
  "2026-12-26",
  true,
);
assert.equal(late.late, true);
assert.equal(late.policy, "POL-9");
assert.equal(late.openLabel, "Open policy");

const lines = wallLines([late], false);
assert.equal(lines.length, 1);
assert.equal(lines[0].includes("POL-9"), false);
assert.equal(lines[0].includes("2175550100"), true);
assert.equal(wallLines([late], true)[0].includes("POL-9"), true);
assert.equal(wallLines([{ missing: true, policy: "POL-9" }], true).length, 0);

console.log("NODE_OK");
