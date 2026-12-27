import assert from "node:assert/strict";
import {
  PAPER_MISS, PaperIndex, asksAboutPaper, blocksLedgerAsk, drawerIncluded, passagesForAsk,
} from "../static/js/paperfind.js";

assert.equal(PAPER_MISS, "Betty couldn't find that in the papers you can open.");
assert.equal(drawerIncluded("taxes", "Taxes", null), false);
assert.equal(drawerIncluded("leases", "Leases", null), true);
assert.equal(drawerIncluded("taxes", "Taxes", 1), true);
assert.equal(drawerIncluded("box1", "New hire papers", null), false);
assert.equal(drawerIncluded("leases", "Leases", 0), false);
assert.equal(asksAboutPaper("When does our lease end?", []), true);
assert.equal(asksAboutPaper("How much do we owe?", []), false);
const hirePapers = [{ id: "h", kind: "paper", name: "First-week list", drawerId: "newhire", drawer: "New hire papers" }];
const hireDrawers = [{ id: "newhire", name: "New hire papers", ask: null }];
assert.equal(blocksLedgerAsk("what did we pay this week", hirePapers, hireDrawers), false);
assert.equal(blocksLedgerAsk("When does our lease end?", hirePapers, hireDrawers), true);

const index = new PaperIndex();
index.add({
  id: "lease1",
  kind: "paper",
  name: "Shop lease",
  drawer: "Leases",
  drawerId: "leases",
  pages: [{ text: "The lease ends on March 1." }],
});
index.add({
  id: "tax1",
  kind: "paper",
  name: "Quarter tax",
  drawer: "Taxes",
  drawerId: "taxes",
  pages: [{ text: "The lease deduction is listed here." }],
});
index.add({
  id: "code:alarm",
  kind: "code",
  name: "Gate",
  drawer: "In a hurry",
  drawerId: "",
  pages: [{ text: "The lease code is not for Ask." }],
});
const papers = [
  { id: "lease1", kind: "paper", name: "Shop lease", drawerId: "leases", drawer: "Leases" },
  { id: "tax1", kind: "paper", name: "Quarter tax", drawerId: "taxes", drawer: "Taxes" },
];
const closed = [
  { id: "leases", name: "Leases", ask: null },
  { id: "taxes", name: "Taxes", ask: null },
];
const found = passagesForAsk(index, "When does our lease end?", papers, closed);
assert.deepEqual(found.map((row) => row.id), ["lease1"]);
assert.equal(found[0].page, 1);
assert.ok(found[0].text.includes("March"));
const opened = passagesForAsk(index, "When does our lease end?", papers, [
  { id: "leases", name: "Leases", ask: null },
  { id: "taxes", name: "Taxes", ask: 1 },
]);
assert.ok(opened.some((row) => row.id === "tax1"));
assert.equal(passagesForAsk(index, "When does our lease end?", [], closed).length, 0);
assert.ok(!opened.some((row) => String(row.id).startsWith("code:")));
