import assert from "node:assert/strict";
import { PaperIndex, paperWords } from "../static/js/paperfind.js";

const index = new PaperIndex();
index.add({ id: "a", name: "Shop lease", tags: ["building"], pages: [{ text: "Commercial Lease\nMonthly rent is $3,475.00" }, { text: "Article 9\nThe boiler and chimney are the landlord's job.\nThis lease ends on March 31, 2028." }] });
index.add({ id: "b", name: "Truck insurance", who: "Merriton Mutual", pages: [{ text: "Policy HX-20-771\nClaims phone 555-0190" }] });
index.add({ id: "c", name: "IMG_2044", words: ["safe combination card from Dana"], pages: [{ text: "" }] });
index.add({ id: "d", name: "Contrat", pages: [{ text: "Le propriétaire répare la chaudière.\nÉchéance : 31 août 2027" }] });
index.add({ id: "e", name: "租赁合同", pages: [{ text: "房东负责修理锅炉" }] });

const first = (query) => index.search(query).results[0];
let hit = first("chimney");
assert.equal(hit.id, "a");
assert.equal(hit.page, 2);
assert.match(hit.line, /boiler and chimney/);
assert.equal(first("lease ends").page, 2);
assert.equal(first("LANDLORD chimny").id, "a", "a small slip still finds it");
assert.equal(first("hx-20-771").id, "b");
assert.equal(first("merriton").id, "b");
assert.equal(first("merriton").where, "card");
assert.equal(first("combination").id, "c");
assert.equal(first("echeance").id, "d");
assert.equal(first("chaudière").page, 1);
assert.equal(first("锅炉").id, "e");
assert.equal(first("3,475.00").id, "a");
assert.equal(index.search("3,476.00").all, false, "a number is never matched to a near one");
assert.deepEqual(index.search("zzyzx").results, []);
assert.deepEqual(index.search("  ").results, []);

const some = index.search("chimney zzyzx");
assert.equal(some.all, false);
assert.equal(some.results[0].id, "a");
assert.deepEqual(index.search("lease", { only: (paper) => paper.id !== "a" }).results, []);

const said = index.passages("When does our lease end?");
assert.equal(said[0].id, "a");
assert.equal(said[0].page, 2);
assert.match(said[0].text, /March 31, 2028/);
assert.ok(index.passages("lease", { room: 40 }).every((row) => row.text.length <= 40));

index.add({ id: "a", name: "Shop lease", pages: [{ text: "New text" }] });
assert.deepEqual(index.search("chimney").results, [], "an older copy is not found");
index.remove("b");
assert.deepEqual(index.search("merriton").results, []);
index.clear();
assert.equal(index.size, 0);
assert.deepEqual(index.search("lease").results, []);
assert.deepEqual(paperWords("CC-4471, $2,150.00"), ["CC", "4471", "2", "150", "00"]);

// 300 papers of 5 pages, about 400 words a page.
const names = Array.from({ length: 4000 }, (_, at) => `word${(at * 7919) % 99991}`);
let seed = 5;
const pick = () => names[(seed = (seed * 48271) % 2147483647) % names.length];
let began = performance.now();
for (let paper = 0; paper < 300; paper += 1) {
  const pages = Array.from({ length: 5 }, () => ({ text: Array.from({ length: 40 }, () => Array.from({ length: 10 }, pick).join(" ")).join("\n") }));
  if (paper === 217) pages[3].text += "\nThe quillfeather clause ends here";
  index.add({ id: `p${paper}`, name: `Paper ${paper}`, pages });
}
const built = performance.now() - began;
began = performance.now();
hit = first("quillfeather clause");
const found = performance.now() - began;
assert.equal(hit.id, "p217");
assert.equal(hit.page, 4);
assert.ok(found < 1000, `search took ${found} ms`);
console.log(`PASS paper find, 300 papers indexed in ${Math.round(built)} ms, found in ${Math.round(found)} ms`);
