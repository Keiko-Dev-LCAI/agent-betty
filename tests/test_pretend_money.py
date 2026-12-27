"""A demo says the money is pretend, in one sentence, on screen, on paper, and in a file."""

import io
import json
import zipfile
from pathlib import Path

import backup
import demopolicy

ROOT = Path(__file__).resolve().parents[1]
SENTENCE = "Pretend money. No real payment is made."
OWN_COPY = (
    "You run your own copy, and you pay for and set up your own services. "
    "Agent Betty (and its maker) never pays for them, never holds your keys, logins or money."
)


def _slice(text, start, end):
    return text.split(start, 1)[1].split(end, 1)[0]


def test_one_shared_sentence():
    assert demopolicy.PRETEND_MONEY == SENTENCE
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    assert view.count(SENTENCE) == 1
    assert f'export const PRETEND_MONEY = "{SENTENCE}";' in view
    assert "function pretendMoney" in view
    body = _slice(view, "export function pretendMoney", "export function stampSwitchNote")
    assert 's.config.mode !== "demo"' in body
    assert "data-pretend-money" in body
    assert SENTENCE not in app
    assert "PRETEND_MONEY" in app


def test_money_screens_printouts_and_exports_use_it():
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    sheet = (ROOT / "static/js/sheet.js").read_text(encoding="utf-8")
    bill = _slice(view, "function billDetail", "function chromePanel")
    assert bill.index("pretendMoney(s)") < bill.index("${stamp}")
    pay = _slice(view, "function payPanel", "function autopayCheckButton")
    assert 'run.status === "confirm" || run.status === "paid" ? pretendMoney(s)' in pay
    auto = _slice(view, "function autopayPanel", "function autopayVendor")
    assert 'run.status === "confirm" || run.status === "paid" ? pretendMoney(s)' in auto
    for name in ("function dashboard(s)", "function bills(s)", "function history(s)", "function alerts(s)", "function receipt(s)"):
        assert "pretendMoney(s)" in _slice(view, name, "\nfunction ")
    for name in ("function printBill(", "function printReceipt(", "function printHistory(", "function printSheet(", "function printReport(", "function printBriefing("):
        assert "pretendMoney(S)" in _slice(app, name, "\nfunction ")
    assert "note: S.config && S.config.mode === \"demo\" ? PRETEND_MONEY" in app
    assert "PRETEND_MONEY" in _slice(app, "function reconcileExport", "function ")
    assert "PRETEND_MONEY" in _slice(app, "async function exportContacts", "function ")
    assert "PRETEND_MONEY" in _slice(app, "async function exportLog", "function ")
    assert "note ?" in _slice(sheet, "export async function exportWorkbook", "function ")


def test_a_demo_backup_carries_the_sentence_and_a_self_hosted_one_does_not():
    empty = {"records": [], "members": [], "activity": [], "rules": {}}
    demo = json.loads(zipfile.ZipFile(io.BytesIO(backup.build_zip(empty, "test", mode="demo"))).read("manifest.json"))
    assert demo["mode"] == "demo"
    assert demo["notice"] == SENTENCE
    hosted = json.loads(zipfile.ZipFile(io.BytesIO(backup.build_zip(empty, "test", mode="self-hosted"))).read("manifest.json"))
    assert hosted["mode"] == "self-hosted"
    assert "notice" not in hosted
    plain = json.loads(zipfile.ZipFile(io.BytesIO(backup.build_zip(empty, "test"))).read("manifest.json"))
    assert "mode" not in plain
    assert "notice" not in plain


def test_self_hosted_words_stay_and_the_demo_lines_say_which_copy():
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    help_page = (ROOT / "static/help/help.md").read_text(encoding="utf-8")
    assert OWN_COPY in view
    assert OWN_COPY in readme
    assert readme.index(OWN_COPY) < readme.index("Agent Betty is open-source")
    landing = _slice(view, "function landing", "function terms")
    assert "whoPaysBox" not in landing
    # The second "sample data only" repeated the badge. The badge still says it.
    assert "sample data only" not in landing
    assert "DEMO: sample data only" in view
    assert "Betty signs in to the vendor's own website, or your bank's bill pay" in view
    assert "Real vendor and bank sites run in your own Chrome." in view
    assert "The demo can only pay the sample biller." in view
    assert "On a copy you run yourself, Betty signs in" in readme
    assert "On a copy you run yourself, Betty signs in" in view
    assert SENTENCE in (ROOT / "static/notice-demo.html").read_text(encoding="utf-8")
    assert SENTENCE in (ROOT / "static/addons.html").read_text(encoding="utf-8")
    assert SENTENCE in help_page
    assert "Add an Approver" in help_page
    assert "one-time server nonce" in help_page
    assert help_page.lower().count("monday through sunday") == 2
    assert "Your question and the matching bills, contacts and sheet rows are sent to the AI service." in help_page
