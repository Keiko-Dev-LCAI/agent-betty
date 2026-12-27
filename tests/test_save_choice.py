"""Save-over shows box values, names only the other person's edits, and fingerprints the saved vendor."""

from pathlib import Path

from tests.bzutil import call_js, js_dir

ROOT = Path(__file__).resolve().parents[1]

SCRIPT = r"""
import { mergeOver, refreshNotice, refreshPlan, showValue } from "./formbase.js";
import { paymentFingerprint } from "./vendorpay.js";

const logins = [
  { id: "login-mill-440", label: "Mill office" },
  { id: "login-yard-771", label: "Yard gate" },
];

if (showValue(6635, "amount_cents") !== "$66.35") throw new Error("yours money");
if (showValue("7108", "credit_limit_cents") !== "$71.08") throw new Error("theirs money");
if (showValue(6635) !== "6635") throw new Error("plain number");
if (showValue("2026-11-06", "due_date") !== "Nov 6, 2026") throw new Error("yours date");
if (showValue("2027-01-19", "paid_date") !== "Jan 19, 2027") throw new Error("theirs date");
const yoursList = showValue([{ name: "Cedar trim" }, { name: "Ash rail" }], "categories");
const theirsList = showValue(["Cedar trim", "Oak sill"], "categories");
if (yoursList !== "Cedar trim, Ash rail") throw new Error(`yours list ${yoursList}`);
if (theirsList !== "Cedar trim, Oak sill") throw new Error(`theirs list ${theirsList}`);
if (showValue("login-mill-440", "login_id", logins) !== "Mill office") throw new Error("yours login");
if (showValue("login-yard-771", "login_id", logins) !== "Yard gate") throw new Error("theirs login");
if (showValue("login-mill-440", "login_id") !== "a saved login") throw new Error("unnamed login");
if (showValue("", "amount_cents") !== "(empty)") throw new Error("empty money");
const line = `Amount. Yours: ${showValue(6635, "amount_cents")} Theirs: ${showValue(7108, "amount_cents")} Pick one.`;
if (line !== "Amount. Yours: $66.35 Theirs: $71.08 Pick one.") throw new Error(line);
if (line.includes("6635") || line.includes("7108")) throw new Error("raw cents");

const opened = { id: "v-lumen-440", rev: 2, role: "Buyer", notes: "Dock 2" };
const typed = { role: "Buyer", notes: "Gate 7" };
const latest = { id: "v-lumen-440", rev: 3, role: "Receiver", notes: "Dock 2" };
const labels = { role: "Role", notes: "Notes" };
const snap = { rev: 2, kind: "vendor", id: "v-lumen-440", values: opened, labels };
const plan = refreshPlan(snap, true, null, latest, "mill-writer", typed);
if (plan.action !== "told") throw new Error("tell");
const changed = (plan.notice.split("Changed:")[1] || "");
if (!changed.includes("Role")) throw new Error(`other ${plan.notice}`);
if (changed.includes("Notes")) throw new Error(`own ${plan.notice}`);
const direct = refreshNotice("vendor", "mill-writer", opened, latest, labels);
if (direct !== plan.notice) throw new Error("opened copy");

const drawn = {
  id: "v-lumen-440",
  rev: 2,
  pay_site: "https://pay.lumen-mill.example/desk",
  website: "https://lumen-mill.example",
  account_number: "44018",
  street: "18 ash row",
  city: "millford",
  region: "OR",
  postal: "00040",
  country: "us",
  notes: "Dock 2",
};
const mine = { ...drawn, pay_site: "https://pay.lumen-mill.example/yard" };
const theirs = { ...drawn, rev: 3, account_number: "44091" };
const payLabels = { pay_site: "Pay site", account_number: "Account", notes: "Notes" };
const merged = mergeOver(drawn, mine, theirs, payLabels);
if (merged.conflicts.length) throw new Error("split conflict");
if (merged.record.pay_site !== mine.pay_site) throw new Error("saved site");
if (merged.record.account_number !== theirs.account_number) throw new Error("saved account");
const savedFp = await paymentFingerprint(merged.record);
const mineFp = await paymentFingerprint(mine);
const theirsFp = await paymentFingerprint(theirs);
if (savedFp === mineFp || savedFp === theirsFp) throw new Error("fingerprint fits a side");
if (!/^[0-9a-f]{64}$/.test(savedFp)) throw new Error("fingerprint shape");
process.stdout.write("ok\n");
"""


def test_save_over_shows_the_box_and_the_saved_vendor(tmp_path):
    folder = js_dir(tmp_path)
    done = call_js(folder, SCRIPT)
    assert done.returncode == 0, done.stderr or done.stdout
    assert "ok" in done.stdout


def test_the_saved_vendor_is_fingerprinted_after_the_merge():
    page = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    start = page.find("async function saveExisting")
    assert start > 0
    chunk = page[start:page.find("\nasync function ", start + 10)]
    assert chunk.find("recordForWrite") < chunk.find("stampComputed")
    assert "await stampComputed(kind, sending)" in chunk
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    hold = view[view.find("function staleHoldHTML"):view.find("function fieldErrorMark")]
    assert "showValue(row.yours, row.field, logins)" in hold
    assert "showValue(row.theirs, row.field, logins)" in hold
    assert "String(row.yours)" not in hold
    assert "String(row.theirs)" not in hold
