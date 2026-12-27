"""Easy mode, watchers, letter drafts, and sign-in hosts."""

import shutil
import subprocess
from pathlib import Path

from hosts import clean_sign_in_host, clean_sign_in_hosts

ROOT = Path(__file__).resolve().parents[1]


def test_sign_in_hosts_are_https_names_only():
    assert clean_sign_in_host("https://login.vendor.example/start") == "login.vendor.example"
    assert clean_sign_in_host("login.vendor.example") == "login.vendor.example"
    assert clean_sign_in_host("http://login.vendor.example") == ""
    assert clean_sign_in_host("javascript:alert(1)") == ""
    assert clean_sign_in_host("not a host") == ""
    assert clean_sign_in_hosts([
        "https://login.vendor.example",
        "login.vendor.example",
        "http://evil.example",
        "sso.vendor.example",
    ]) == ["login.vendor.example", "sso.vendor.example"]


def test_pay_spec_keeps_the_sign_in_list():
    text = (ROOT / "server.py").read_text(encoding="utf-8")
    assert text.count('"sign_in_hosts": clean_sign_in_hosts(body.get("sign_in_hosts"))') == 0
    assert "clean_sign_in_hosts(body.get(\"sign_in_hosts\"))" not in text
    assert "sign_in_hosts_for" in text
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    assert "sign_in_hosts:" not in app
    assert "serverSignInHosts" in app
    assert "hand-over-sign-host" in app
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    assert "Add sign-in host" in view
    assert "needs the payment PIN" in view


def test_easy_voice_watchers_and_letters_in_the_browser():
    node = shutil.which("node")
    assert node, "node is required"
    script = r"""
import { watcherAlerts, watcherPays } from "./static/js/watchers.js";
import { draftLetter, templateText } from "./static/js/letters.js";
import { EASY_BUTTONS, spokenPin } from "./static/js/easy.js";
import { cleanSignInHost } from "./static/js/signin-hosts.js";

const bills = [
  { id: "old", vendor_id: "v", amount_cents: 10000, invoice_date: "2026-11-02", status: "Paid", due_date: "2026-11-10" },
  { id: "now", vendor_id: "v", amount_cents: 20000, invoice_date: "2026-12-02", status: "Unpaid", due_date: "2026-12-20" },
  { id: "ok", vendor_id: "v", amount_cents: 5000, invoice_date: "2026-12-03", status: "Approved, waiting for Betty", due_date: "2026-12-19" },
];
const vendors = [
  { id: "v", legal_name: "Northpier", active: true, payment_changed: false, biller_autopay: "on", autopay_seen: "off" },
  { id: "paper", legal_name: "Paperbox", active: true, payment_changed: true },
];
const rows = watcherAlerts({ bills, vendors, today: "2026-12-18", jumpPercent: 25 });
const rules = new Set(rows.map((row) => row.rule));
if (!rules.has("amount_jump")) process.exit(2);
if (!rules.has("due_unapproved")) process.exit(3);
if (!rules.has("payee_bank")) process.exit(4);
if (!rules.has("autopay_watch")) process.exit(5);
if (rows.some((row) => row.bill_ids && row.bill_ids.includes("ok") && row.rule === "due_unapproved")) process.exit(6);
if (watcherPays(rows)) process.exit(7);
if (rows.some((row) => row.pays !== false)) process.exit(8);
const letter = draftLetter("dispute", {
  bill: { invoice_number: "ND-1042", amount_cents: 1200, due_date: "2026-12-20" },
  vendor: { legal_name: "Northpier" },
  business: { name: "Sample Bakery" },
});
if (letter.sends !== false) process.exit(9);
if (letter.text.includes("mailto:") || letter.text.toLowerCase().includes("send this")) process.exit(10);
if (!letter.text.includes("ND-1042") || !letter.text.includes("$12.00")) process.exit(11);
if (!templateText("late").includes("Betty does not send it")) process.exit(12);
const labels = EASY_BUTTONS.map((row) => row.label).join("|");
if (labels !== "Bills due|Approve|Ask Betty|This morning") process.exit(13);
if (!spokenPin("12 34") || spokenPin("pay the bill")) process.exit(14);
if (cleanSignInHost("http://login.vendor.example") !== "") process.exit(15);
if (cleanSignInHost("https://Login.Vendor.Example/go") !== "login.vendor.example") process.exit(16);
console.log("ok");
"""
    ran = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        [node, "--input-type=module", "--eval", script],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert ran.returncode == 0, ran.stderr + ran.stdout
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    assert "EASY_BUTTONS" in view and "Easy mode" in view
    assert "Dispute letter" in view and "Late note" in view
    assert "Letter templates" in view
    assert 'data-voice=\\"off\\"' in view
    assert "Type the payment PIN. Betty does not take a spoken PIN." in app
    assert "function chosenBackup()" in app
    assert "S.backupFile = null" in app
    assert "watcherAlerts" in app
    for name in ("watchers.js", "letters.js", "easy.js", "signin-hosts.js"):
        source = (ROOT / "static/js" / name).read_text(encoding="utf-8")
        assert "mailto:" not in source
        assert "/api/runs" not in source
        assert "fetch(" not in source
