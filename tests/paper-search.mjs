import assert from "node:assert/strict";
import { PaperIndex } from "../static/js/paperfind.js";
import {
  HARD_LINE, TEXT_CAP, applyFilters, contactEntries, endsSoon, filterChoices, hitView, paperEntry,
  parseRead, policyEntries, printableLines, readingLine, resumePages, packRead, vendorEntries,
} from "../static/js/papersearch.js";

assert.equal(HARD_LINE, "Hard to read. Add a few words so you can find it.");
assert.equal(readingLine(3, 8), "Reading page 3 of 8");
assert.equal(readingLine(0, 8), "");
assert.equal(parseRead("").read, false);
assert.equal(parseRead({ v: 1, read: "yes", pages: [{ text: "nope" }] }).read, false);
assert.equal(parseRead(null).read, false);

const unread = paperEntry({ id: "x", card: { name: "Scan" }, drawerId: "taxes", drawerName: "Taxes", read: "" });
assert.equal(unread.read, false);
assert.equal(unread.hard, false);
assert.deepEqual(unread.pages, []);

const lease = paperEntry({
  id: "a",
  card: { name: "Shop lease", tags: ["building"], date: "2024-03-01", end: "2026-03-01", person: "Dana", note: "Boiler clause" },
  drawerId: "leases",
  drawerName: "Leases",
  read: { v: 1, read: true, pages: [{ text: "The boiler and chimney are listed here.", how: "text", sure: 100, hard: false }] },
});
const scan = paperEntry({
  id: "b",
  card: { name: "IMG_2044", date: "2024-01-02", end: "2026-12-20", person: "Lee" },
  drawerId: "otherbox",
  drawerName: "Other",
  read: { v: 1, read: false, hard: true, words: "safe combination card", pages: [] },
});
assert.equal(scan.read, false);
assert.equal(scan.hard, true);

const contact = contactEntries([{ id: "c1", name: "Rin", role: "Plumber", phone: "555-0144", notes: "Shut-off valve" }])[0];
const vendor = vendorEntries([{ id: "v1", legal_name: "Harborline Flour", dba: "Harborline", phone: "555-0100", account: "999", bank: "Secret Bank" }])[0];
const rule = policyEntries([{ id: "p1", title: "Shop hours", body: "The shop opens at 7." }])[0];
assert.equal(contact.group, "Contacts");
assert.equal(contact.id, "contact:c1");
assert.equal(vendor.group, "Vendors");
assert.equal(vendor.id, "vendor:v1");
assert.equal(vendor.pages[0].text.includes("Secret Bank"), false);
assert.equal(vendor.pages[0].text.includes("999"), false);
assert.equal(vendor.pages[0].text.includes("555-0100"), true);
assert.equal(rule.group, "Rules");
assert.equal(rule.href, "#/policies");

const index = new PaperIndex();
for (const entry of [lease, scan, contact, vendor, rule]) index.add(entry);
assert.equal(index.search("chimney").results[0].id, "a");
assert.equal(index.search("chimney").results[0].page, 1);
assert.match(index.search("chimney").results[0].line, /chimney/);
assert.equal(index.search("combination").results[0].id, "b");
assert.equal(index.search("plumber").results[0].id, "contact:c1");
assert.equal(index.search("harborline").results[0].drawer || index.search("harborline").results[0].paper.drawer, "Vendors");
assert.equal(index.search("opens at 7").results[0].id, "policy:p1");
const shown = hitView(index.search("chimney").results[0], lease);
assert.equal(shown.name, "Shop lease");
assert.equal(shown.drawer, "Leases");
assert.equal(shown.date, "2024-03-01");
assert.equal(shown.page, 1);

assert.equal(endsSoon("2026-03-01", "2026-01-01"), true);
assert.equal(endsSoon("2026-12-20", "2026-01-01"), false);
assert.equal(endsSoon("2025-12-01", "2026-01-01"), false);
assert.deepEqual(applyFilters([lease, scan, contact], { drawer: "leases" }, "2026-01-01").map((row) => row.id), ["a"]);
assert.deepEqual(applyFilters([lease, scan], { year: "2024" }, "2026-01-01").map((row) => row.id), ["a", "b"]);
assert.deepEqual(applyFilters([lease, scan], { person: "dana" }, "2026-01-01").map((row) => row.id), ["a"]);
assert.deepEqual(applyFilters([lease, scan], { soon: true }, "2026-01-01").map((row) => row.id), ["a"]);
assert.deepEqual(applyFilters([lease, scan], { hard: true }, "2026-01-01").map((row) => row.id), ["b"]);
const choices = filterChoices([lease, scan, contact]);
assert.deepEqual(choices.drawers.map((row) => row.id), ["leases", "otherbox"]);
assert.deepEqual(choices.people, ["Dana", "Lee"]);

const printed = printableLines([lease, scan, contact]);
assert.equal(printed[0], "Leases");
assert.equal(printed.join("\n").includes("chimney"), false);
assert.equal(printed.join("\n").includes("Shut-off"), false);

const again = resumePages({ v: 1, pages: [{ text: "kept", how: "text", sure: 90, hard: false }, { text: "", how: "", sure: 0, hard: false }] });
assert.equal(again[0].waiting, undefined);
assert.equal(again[1].waiting, true);
const packed = packRead({ v: 1, read: true, hard: true, words: "note", pages: [{ text: "a".repeat(50000), how: "text", sure: 80, hard: true }] });
assert.ok(JSON.stringify(packed).length <= TEXT_CAP);
assert.equal(packed.read, true);
assert.equal(packed.words, "note");

console.log("NODE_OK");
