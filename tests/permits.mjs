import assert from "node:assert/strict";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath, pathToFileURL } from "node:url";

const root = new URL("../", import.meta.url);
const formatPath = fileURLToPath(new URL("static/js/format.js", root));
const source = readFileSync(new URL("static/js/permits.js", root), "utf8").replace(
  /from "\.\/format\.js\?v=[^"]+"/,
  `from ${JSON.stringify(pathToFileURL(formatPath).href)}`,
);
const dir = process.env.TMPDIR;
if (!dir) throw new Error("Set TMPDIR before this check.");
mkdirSync(dir, { recursive: true });
const file = `${dir}/permits.mjs`;
writeFileSync(file, source);
const permits = await import(pathToFileURL(file).href);

const legacy = { role: "approver" };
assert.equal(permits.navAllowed(legacy, "bills"), true);
assert.equal(permits.navAllowed(legacy, "logins"), true);
assert.equal(permits.switchStamp(legacy), "");

const off = { switch_mode: 1, switches: {}, limit_cents: null, preview_as: "" };
assert.equal(permits.navAllowed(off, "bills"), false);
assert.equal(permits.navAllowed(off, "reconcile"), false);
assert.equal(permits.navAllowed(off, "messages"), true);

const on = { switch_mode: 1, switches: { bills: 1, sheets: 2 }, limit_cents: 2000, preview_as: "" };
assert.equal(permits.navAllowed(on, "bills"), true);
assert.equal(permits.navAllowed(on, "logins"), false);
assert.equal(permits.navAllowed(on, "stock"), true);
assert.notEqual(permits.switchStamp(off), permits.switchStamp(on));
assert.notEqual(permits.switchStamp(on), permits.switchStamp({ ...on, preview_as: "someone" }));

const owner = { role: "owner", member_id: "owner-1" };
const person = {
  id: "person-1",
  role: "approver",
  wallet: "0xabc",
  status: "Active",
  switches: { approve: 1, pay: 2, logins: 2 },
  waiting: ["pay", "logins"],
};
const plain = permits.switchCard(person, owner, "");
assert.equal(plain.includes('class="check" hidden'), true);
assert.equal(plain.includes('name="taxes" checked'), false);
assert.match(plain, /Share the Taxes drawer too\?/);
assert.match(plain, /Waiting for the Owner/);
assert.match(plain, /This person can approve bills/);
assert.match(plain, /This person can pay approved bills/);
assert.match(plain, /This person can see the saved logins list/);
const book = permits.switchCard(person, owner, "bookkeeper");
assert.equal(book.includes('class="check" hidden'), false);
assert.equal(book.includes('name="taxes" checked'), false);
assert.equal(permits.switchCard({ role: "owner", wallet: "0xabc" }, owner, ""), "");

assert.match(permits.ownerAlone(), /confirming drafts stay with the Owner/);
assert.match(permits.ownerAlone(), /second Owner/);
assert.match(permits.rekeyLine("due"), /The new company key is made when an Owner signs in/);
assert.equal(permits.rekeyLine(""), "");
const banner = permits.draftsBanner({ me: { role: "owner" }, docs: { drafts: [{ id: "a" }, { id: "b" }, { id: "c" }] } });
assert.match(banner, /Drafts to check \(3\)/);
assert.match(banner, /href="#\/bill\/a"/);
assert.match(banner, /Not read yet/);
assert.doesNotMatch(banner, /href="#\/bills"/);
assert.equal(permits.draftsBanner({ me: { role: "approver", switch_mode: 1 }, docs: { drafts: [{ id: "a" }] } }), "");
const named = permits.draftsBanner({
  me: { role: "owner" },
  docs: {
    vendors: [{ id: "v1", legal_name: "Northpier Dairy" }],
    drafts: [{ id: "b-1", file_name: "nd.pdf", vendor_id: "v1", amount_cents: 1250, read_state: "Reading" }],
  },
});
assert.match(named, /nd\.pdf/);
assert.match(named, /Northpier Dairy/);
assert.match(named, /\$12\.50/);
assert.match(named, /Reading/);
assert.match(named, /href="#\/bill\/b-1"/);
const unread = permits.draftsBanner({ me: { role: "owner" }, docs: { drafts: [{ id: "b-2", read_note: "No <total>." }] } });
assert.match(unread, /No &lt;total&gt;\./);
assert.match(unread, /data-action="read-again" data-id="b-2"/);
assert.doesNotMatch(named, /read-again/);

const words = readFileSync(new URL("static/js/words.js", root), "utf8");
assert.match(words, /What a person can do was changed\./);
assert.match(words, /A person was removed\. The new company key is made when an Owner signs in\./);
const worker = readFileSync(new URL("static/sw.js", root), "utf8");
assert.equal(worker.includes("permits.js"), false);

const quiet = {
  id: "person-2",
  role: "approver",
  wallet: "0xdef",
  status: "Active",
  switches: {},
  hr_may: [],
};
const helperCard = permits.switchCard(quiet, owner, "helper");
assert.match(helperCard, /name="sw-contacts" value="1" checked/);
assert.match(helperCard, /name="sw-calendar" value="1" checked/);
assert.equal(helperCard.includes('name="sw-bills" value="1" checked'), false);
assert.match(helperCard, /name="drawer-leases"/);
assert.match(helperCard, /name="drawer-taxes"/);
assert.equal(permits.shownState(quiet, "contacts", "helper"), 1);
assert.equal(permits.shownState(person, "pay", ""), 2);
assert.equal(permits.SET_ON.approver.pay, 1);
assert.equal(permits.SET_ON.bookkeeper.approve, undefined);

const hrPerson = { ...quiet, switches: { hr: 1 }, hr_may: ["contacts", "drawer:taxes"] };
const hrCard = permits.switchCard(hrPerson, owner, "");
assert.match(hrCard, /What this person may give/);
assert.match(hrCard, /name="hr-contacts" value="1" checked/);
assert.match(hrCard, /name="hr-drawer-taxes" value="1" checked/);
assert.equal(hrCard.includes('name="hr-bills" value="1" checked'), false);

function formOf(map) {
  return {
    querySelector(selector) {
      const found = /name="([^"]+)"/.exec(selector);
      if (!found) return null;
      return Object.prototype.hasOwnProperty.call(map, found[1]) ? map[found[1]] : null;
    },
  };
}
const saved = permits.switchPayload(formOf({
  "sw-bills": { checked: true },
  "sw-sheets": { value: "2" },
  "sw-hr": { checked: true },
  "hr-contacts": { checked: true },
  "hr-drawer-taxes": { checked: true },
  taxes: { checked: true },
  "drawer-taxes": { checked: true },
  "drawer-leases": { checked: true },
  limit: { value: "" },
}));
assert.equal(saved.error, undefined);
assert.equal(saved.body.starting, undefined);
assert.equal(saved.body.limit_cents, null);
assert.equal(saved.body.switches.bills, 1);
assert.equal(saved.body.switches.sheets, 2);
assert.equal(saved.body.switches.approve, 0);
assert.deepEqual(saved.body.hr_may, ["contacts", "drawer:taxes"]);
assert.deepEqual(saved.drawers, ["taxes", "leases"]);
const badLimit = permits.switchPayload(formOf({ limit: { value: "nope" } }));
assert.equal(badLimit.error, "Type a limit in dollars, or leave it empty.");
assert.equal(badLimit.body, undefined);
const negativeLimit = permits.switchPayload(formOf({ limit: { value: "-1" } }));
assert.equal(negativeLimit.error, "Type a limit in dollars, or leave it empty.");
const dollars = permits.switchPayload(formOf({ limit: { value: "50.00" } }));
assert.equal(dollars.body.limit_cents, 5000);

const back = permits.seeAsLine({ preview_as: "person-2", switches: {} }, [quiet]);
assert.match(back, /You are seeing Betty as 0xdef/);
assert.match(back, /data-action="see-as"/);
assert.match(back, /Back to my desk/);
assert.equal(back.includes("data-id"), false);
assert.equal(permits.seeAsLine({ preview_as: "" }, []), "");
assert.match(permits.seeAsLine({ preview_as: "missing", switches: {} }, []), /this person/);
assert.match(permits.seeAsLine({ preview_as: "missing", switches: {} }, []), /Back to my desk/);

assert.match(plain, /data-hr-list hidden/);
assert.match(plain, /What this person may give/);
assert.equal(hrCard.includes("data-hr-list hidden"), false);
assert.match(hrCard, /data-hr-list>/);
const list = { hidden: true };
permits.showHrList({ querySelector() { return list; } }, true);
assert.equal(list.hidden, false);
permits.showHrList({ querySelector() { return list; } }, false);
assert.equal(list.hidden, true);

const held = permits.switchCard(quiet, owner, "", [{ id: "taxes", people: ["person-2"], everyone: false }]);
assert.match(held, /name="drawer-taxes" value="1" checked/);
assert.equal(held.includes('name="drawer-taxes" value="1" checked disabled'), false);
assert.equal(held.includes('name="drawer-leases" value="1" checked'), false);
const all = permits.switchCard(quiet, owner, "", [{ id: "leases", people: [], everyone: true }]);
assert.match(all, /name="drawer-leases" value="1" checked disabled/);
assert.match(all, /Everyone on the team can open this\./);
const hrViewer = {
  role: "approver",
  member_id: "hr-1",
  switch_mode: 1,
  switches: { hr: 1 },
  hr_may: ["drawer:taxes", "drawer:leases"],
};
const rows = [
  { id: "taxes", people: ["person-2"], everyone: false },
  { id: "leases", people: [], everyone: false },
];
const open = permits.switchCard(quiet, hrViewer, "", rows);
assert.match(open, /name="drawer-leases" value="1"/);
assert.equal(open.includes('name="drawer-leases" value="1" checked'), false);
assert.equal(open.includes('name="drawer-leases" value="1" disabled'), false);
assert.match(open, /name="drawer-taxes" value="1" checked disabled/);
assert.match(open, /Only an Owner can change this drawer\./);
const ownerPlan = permits.drawerChanges("person-2", ["leases"], rows, owner);
assert.deepEqual(ownerPlan.give, ["leases"]);
assert.deepEqual(ownerPlan.take, ["taxes"]);
const hrPlan = permits.drawerChanges("person-2", ["taxes", "leases"], rows, hrViewer);
assert.deepEqual(hrPlan.give, ["leases"]);
assert.deepEqual(hrPlan.take, []);
const blocked = permits.drawerChanges("person-2", ["handbook"], [{ id: "handbook", people: [], everyone: false }], {
  role: "approver",
  switches: { hr: 1 },
  hr_may: ["drawer:taxes"],
});
assert.equal(blocked.error, "Only an Owner can change this drawer.");
const takeAway = permits.drawerChanges("person-2", [], rows, hrViewer);
assert.equal(takeAway.error, "Only an Owner can change this drawer.");
const missing = permits.drawerChanges("person-2", ["taxes"], [], owner);
assert.equal(missing.error, "Open that drawer once before sharing it.");
const every = permits.drawerChanges("person-2", ["taxes"], [{ id: "taxes", everyone: true, people: [] }], owner);
assert.deepEqual(every.give, []);
assert.deepEqual(every.take, []);
const appJs = readFileSync(new URL("static/js/app.js", root), "utf8");
assert.match(appJs, /showHrList\(event\.target\.form, !!event\.target\.checked\)/);
assert.match(appJs, /shareDrawerKey\(/);
