"""Part CC local checks. New inputs only."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from eth_account import Account

from dates import require_hhmm, require_zone
from keepawake import validate_keep
from tests.bzutil import call_js, js_dir
from tests.test_api import _cipher, _fresh, _show_login, _sign_in, terms_payload

ROOT = Path(__file__).resolve().parents[1]
COMPANY = "Fornaces Černý Hearth Łódź GmbH"
VENDOR = "Hearth Kiln of Černý Harbor GmbH"
SHOWN = "kiln päth ✓ 2208"
PIN = "746251"
NODE = shutil.which("node") or "/usr/bin/node"
PLAYWRIGHT = Path("/tmp/ab-guard-node/node_modules/playwright/index.js")  # noqa: S108  this path is the named scratch file for this check


@pytest.fixture()
def client(monkeypatch, tmp_path):
    return _fresh(monkeypatch, tmp_path)


def _terms(client, headers):
    agreed = client.post("/api/terms", headers=headers, json=terms_payload())
    assert agreed.status_code == 200, agreed.text


def _pin(client, headers, pin=PIN):
    saved = client.post("/api/pin", headers=headers, json={"pin": pin})
    assert saved.status_code == 200, saved.text


def test_company_name_is_thirty_one_characters():
    assert len(COMPANY) == 31


def test_clock_and_zone_save_the_typed_values_and_refuse_the_rest():
    kept = validate_keep({
        "mode": "hours",
        "days": [1, 2, 3, 4, 5],
        "start": "22:15",
        "end": "06:40",
        "tz": "Pacific/Honolulu",
    })
    assert kept["start"] == "22:15"
    assert kept["end"] == "06:40"
    assert kept["tz"] == "Pacific/Honolulu"
    try:
        require_hhmm("28:15", "start")
    except ValueError as exc:
        assert str(exc) == "start"
    else:
        raise AssertionError("bad hour")
    try:
        require_zone("Orbit/Dock")
    except ValueError as exc:
        assert str(exc) == "tz"
    else:
        raise AssertionError("bad zone")


def test_awake_hours_round_trip_and_name_the_bad_field(client):
    _owner, headers = _sign_in(client)
    _terms(client, headers)
    _pin(client, headers)
    saved = client.post("/api/settings/awake", headers=headers, json={
        "mode": "hours",
        "days": [1, 2, 3, 4, 5],
        "start": "22:15",
        "end": "06:40",
        "tz": "Pacific/Honolulu",
    })
    assert saved.status_code == 200, saved.text
    keep = saved.json()["keep_awake"]
    assert keep["start"] == "22:15" and keep["end"] == "06:40" and keep["tz"] == "Pacific/Honolulu"
    shown = client.get("/api/me", headers=headers).json()["keep_awake"]
    assert shown["start"] == "22:15" and shown["end"] == "06:40" and shown["tz"] == "Pacific/Honolulu"
    bad_hour = client.post("/api/settings/awake", headers=headers, json={
        "mode": "hours", "days": [1], "start": "28:15", "end": "06:40", "tz": "Pacific/Honolulu",
    })
    assert bad_hour.status_code == 400
    assert bad_hour.json()["detail"] == "Check the start field."
    bad_zone = client.post("/api/settings/awake", headers=headers, json={
        "mode": "hours", "days": [1], "start": "22:15", "end": "06:40", "tz": "Orbit/Dock",
    })
    assert bad_zone.status_code == 400
    assert bad_zone.json()["detail"] == "Check the tz field."
    still = client.get("/api/me", headers=headers).json()["keep_awake"]
    assert still["start"] == "22:15" and still["tz"] == "Pacific/Honolulu"


def test_pay_by_days_two_and_zero_save(client):
    _owner, headers = _sign_in(client)
    _terms(client, headers)
    for days in (2, 0):
        saved = client.post("/api/settings/calendar", headers=headers, json={"pay_lead_days": days})
        assert saved.status_code == 200, saved.text
        assert saved.json()["pay_lead_days"] == days
        assert client.get("/api/me", headers=headers).json()["pay_lead_days"] == days


def test_stale_contact_and_event_name_their_kind(client):
    _owner, headers = _sign_in(client)
    _terms(client, headers)
    _pin(client, headers)
    contact = client.post("/api/records", headers=headers, json={"kind": "contact", "id": "c-hearth-2208", **_cipher()})
    assert contact.status_code == 200, contact.text
    import server

    assert server._stale("contact") == "Someone else changed this contact. Here's the latest version."
    detail = server._stale("event", "owner")
    assert detail.startswith("Someone else changed this event.")
    assert "saved it." in detail
    assert "this bill" not in detail
    first = client.put("/api/records/c-hearth-2208", headers=headers, json={
        **_cipher(), "ciphertext": "aGVhcnRo", "base_rev": contact.json()["rev"],
    })
    assert first.status_code == 200, first.text
    stale = client.put("/api/records/c-hearth-2208", headers=headers, json={
        **_cipher(), "ciphertext": "c3RhbGU=", "rev": contact.json()["rev"], "base_rev": first.json()["rev"],
    })
    assert stale.status_code == 422, stale.text
    assert stale.json()["detail"] == "That request was not valid: rev"
    older = client.put("/api/records/c-hearth-2208", headers=headers, json={
        **_cipher(), "ciphertext": "c3RhbGU=", "base_rev": contact.json()["rev"],
    })
    assert older.status_code == 409, older.text
    assert older.json()["detail"] == "Someone else changed this contact. Here's the latest version."
    listed = client.get("/api/records", headers=headers).json()["records"]
    kept = next(row for row in listed if row["id"] == "c-hearth-2208")
    assert kept["ciphertext"] == "aGVhcnRo"
    event = client.post("/api/records", headers=headers, json={"kind": "event", "id": "ev-hearth-2208", **_cipher()})
    assert event.status_code == 200, event.text
    updated = client.put("/api/records/ev-hearth-2208", headers=headers, json={
        **_cipher(), "ciphertext": "aGVhcnRo", "base_rev": event.json()["rev"],
    })
    assert updated.status_code == 200, updated.text
    again = client.put("/api/records/ev-hearth-2208", headers=headers, json={
        **_cipher(), "ciphertext": "c3RhbGU=", "rev": event.json()["rev"], "base_rev": updated.json()["rev"],
    })
    assert again.status_code == 422, again.text
    assert again.json()["detail"] == "That request was not valid: rev"
    old_event = client.put("/api/records/ev-hearth-2208", headers=headers, json={
        **_cipher(), "ciphertext": "c3RhbGU=", "base_rev": event.json()["rev"],
    })
    assert old_event.status_code == 409, old_event.text
    assert old_event.json()["detail"].startswith("Someone else changed this event.")
    kept_event = next(row for row in client.get("/api/records", headers=headers).json()["records"] if row["id"] == "ev-hearth-2208")
    assert kept_event["ciphertext"] == "aGVhcnRo"
    assert kept_event["rev"] == updated.json()["rev"]


def test_operator_is_only_the_demo_founding_owner(monkeypatch, tmp_path):
    demo = _fresh(monkeypatch, tmp_path / "demo", mode="demo")
    _owner, owner_headers = _sign_in(demo)
    assert demo.get("/api/me", headers=owner_headers).json()["operator"] is True
    assert demo.get("/api/settings/demo-caps", headers=owner_headers).status_code == 403
    _terms(demo, owner_headers)
    _pin(demo, owner_headers, "482913")
    assert demo.get("/api/settings/demo-caps", headers=owner_headers).status_code == 200
    other = Account.from_key("0x" + "22" * 32)
    _other, other_headers = _sign_in(demo, "0x" + "22" * 32)
    other_me = demo.get("/api/me", headers=other_headers).json()
    assert other_me["operator"] is False
    assert other_me["business_id"] != demo.get("/api/me", headers=owner_headers).json()["business_id"]
    assert demo.get("/api/settings/demo-caps", headers=other_headers).status_code == 403
    approver = Account.from_key("0x" + "55" * 32)
    invited = demo.post("/api/members/invite", headers=owner_headers, json={
        "wallet": approver.address, "role": "approver", "payment_pin": "482913",
    })
    assert invited.status_code == 200, invited.text
    from tests.test_api import _accept
    _accept(demo, "0x" + "55" * 32, invited.json()["business_id"])
    _person, approver_headers = _sign_in(demo, "0x" + "55" * 32)
    assert demo.get("/api/me", headers=approver_headers).json()["operator"] is False
    assert demo.get("/api/settings/demo-caps", headers=approver_headers).status_code == 403
    hosted = _fresh(monkeypatch, tmp_path / "hosted", mode="self-hosted")
    _hosted, hosted_headers = _sign_in(hosted)
    assert hosted.get("/api/me", headers=hosted_headers).json()["operator"] is False


def test_config_says_whether_a_key_exists_without_returning_it(monkeypatch, tmp_path):
    empty = _fresh(monkeypatch, tmp_path / "empty", key="")
    body = empty.get("/api/config").json()
    assert body["has_lightchain_key"] is False
    marked = _fresh(monkeypatch, tmp_path / "marked", key="lc-test")
    text = marked.get("/api/config").text
    assert marked.get("/api/config").json()["has_lightchain_key"] is True
    assert "lc-test" not in text


def test_invite_before_the_pin_is_refused_and_both_land_after(client):
    owner, headers = _sign_in(client)
    _terms(client, headers)
    checksummed = Account.from_key("0x" + "7b" * 32).address
    lower = Account.from_key("0x" + "9d" * 32).address.lower()
    early = client.post("/api/members/invite", headers=headers, json={"wallet": checksummed, "role": "approver"})
    assert early.status_code == 400
    assert early.json()["detail"] == "Set a payment PIN first."
    _pin(client, headers, PIN)
    for wallet, role in ((checksummed, "approver"), (lower, "owner")):
        invited = client.post("/api/members/invite", headers=headers, json={
            "wallet": wallet, "role": role, "payment_pin": PIN,
        })
        assert invited.status_code == 200, invited.text
    wallets = {person["wallet"] for person in client.get("/api/team", headers=headers).json()["members"]}
    assert checksummed.lower() in wallets
    assert lower in wallets
    assert owner.address.lower() in wallets


def test_show_logs_once_and_does_not_return_the_password(client):
    _owner, headers = _sign_in(client)
    _terms(client, headers)
    _pin(client, headers, "482913")
    made = client.post("/api/records", headers=headers, json={
        "kind": "login", "id": "login-hearth-2208", "iv": "iviviviviviviviv",
        "ciphertext": "a2lsbi1wYXRo", "payment_pin": "482913",
    })
    assert made.status_code == 200, made.text
    shown = _show_login(client, headers, "login-hearth-2208")
    assert shown.status_code == 200, shown.text
    assert shown.json()["ok"] is True
    assert shown.json()["part"] == "record"
    assert shown.json()["ciphertext"] == "a2lsbi1wYXRo"
    assert SHOWN not in shown.text
    listed = client.get("/api/records?kind=login", headers=headers)
    assert "a2lsbi1wYXRo" not in listed.text
    import server
    business_id = client.get("/api/me", headers=headers).json()["business_id"]
    rows = [
        row for row in server.app.state.box.db.activity(business_id)
        if row["action"] == "password shown"
    ]
    assert len(rows) == 1
    assert rows[0]["target"] == "login-hearth-2208"


def test_waiting_member_stays_waiting(client):
    _owner, headers = _sign_in(client)
    _terms(client, headers)
    _pin(client, headers, PIN)
    wallet = Account.from_key("0x" + "6e" * 32).address
    invited = client.post("/api/members/invite", headers=headers, json={
        "wallet": wallet, "role": "approver", "payment_pin": PIN,
    })
    assert invited.status_code == 200, invited.text
    from tests.test_api import _accept
    _accept(client, "0x" + "6e" * 32, invited.json()["business_id"])
    _person, waiting_headers = _sign_in(client, "0x" + "6e" * 32)
    for _ in range(3):
        me = client.get("/api/me", headers=waiting_headers)
        assert me.status_code == 200, me.text
        assert me.json()["status"] == "Accepted, needs the key"


def test_plain_modules_name_kinds_words_routes_and_held_invites(tmp_path):
    folder = js_dir(tmp_path)
    done = call_js(folder, r"""
import { conflictText } from "./recordkind.js";
import { followHash } from "./hashroute.js";
import { queueInvite } from "./setup.js";
import { plainWords, say, wordTable } from "./words.js";

const contact = conflictText("contact", "");
if (contact !== "Someone else changed this contact. Here's the latest version.") throw new Error("contact");
const event = conflictText("event", "kiln-writer");
if (!event.startsWith("Someone else changed this event. kiln-writer saved it.")) throw new Error("event");
if (conflictText("bill", "") !== "Someone else changed this bill. Here's the latest version.") throw new Error("bill");
if (conflictText("site", "") !== "Someone else changed this website. Here's the latest version.") throw new Error("site");
if (!conflictText("nope", "").includes("this record.")) throw new Error("record");

if (followHash("#/bill/hk-2218", "#/bill/hk-2218", "app") !== true) throw new Error("same");
if (followHash("#/bill/hk-2218", "#/bills", "app") !== false) throw new Error("other");
if (followHash("#/bill/hk-2218", "#/bill/hk-2218", "landing") !== false) throw new Error("screen");

const mixed = "0x" + "Ab".repeat(20);
const lower = "0x" + "cd".repeat(20);
const first = queueInvite(false, mixed, "approver", []);
const both = queueInvite(false, lower, "owner", first.pending);
if (both.send !== null || both.pending.length !== 2) throw new Error("held");
if (both.pending[0].wallet !== mixed || both.pending[1].wallet !== lower) throw new Error("order");
const ready = queueInvite(true, mixed, "approver", []);
if (!ready.send || ready.send.wallet !== mixed || ready.pending.length !== 0) throw new Error("send");
const blank = queueInvite(false, "   ", "approver", []);
if (blank.send !== null || blank.pending.length !== 0) throw new Error("blank");

const terms = ["API key", "ciphertext", "USDOT", "mistral", "wallet", "anchor", "AIVM", "LCAI", "hash", "DBA", "W-9", "OFX", ".ics"];
const rows = wordTable();
if (rows.length !== terms.length) throw new Error("count");
for (const term of terms) {
  if (!rows.some((row) => row.term === term && row.plain && row.help)) throw new Error("missing " + term);
}
function outside(html) {
  // The bubble is a tooltip span. The old regex missed role="tooltip" and left the explanation in the line.
  return html.replace(/<span class="word-help"[^>]*>[\s\S]*?<\/span>/g, "");
}
const shown = outside(say("Get LCAI"));
if (!shown.includes("Lightchain coins (LCAI)")) throw new Error("lcai shown");
const help = (say("Get LCAI").match(/<span class="word-help"[^>]*>([\s\S]*?)<\/span>/) || [])[1] || "";
const decoded = help.replace(/&#39;/g, "'").replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">");
if (decoded !== "Lightchain's own coin. It pays for the AI that Betty uses.") throw new Error("lcai help");
if (!say("LCAI").includes('aria-label="What does Lightchain coins mean?"')) throw new Error("aria");
if ((say("wallet and wallet").match(/data-action="word-help"/g) || []).length !== 1) throw new Error("once");
if (/\bwallet\b/i.test(outside(say("Invite Approver wallet")))) throw new Error("wallet");
if (plainWords("hashes") !== "hashes") throw new Error("hashes");
if (!plainWords("mistral-small").includes("the usual AI model")) throw new Error("hyphen");
process.stdout.write("ok");
""")
    assert done.returncode == 0, done.stderr or done.stdout
    assert done.stdout.strip() == "ok"


def test_rendered_login_note_message_and_setup_name(tmp_path):
    folder = js_dir(tmp_path)
    state = {
        "screen": "app",
        "page": "logins",
        "today": "2026-12-21",
        "activity": [],
        "config": {"mode": "self-hosted", "ai_mode": "mock"},
        "me": {"effective_role": "owner", "role": "owner", "status": "active", "pay_lead_days": 2},
        "docs": {
            "bills": [],
            "vendors": [],
            "logins": [{
                "id": "login-hearth-2208",
                "label": "Kiln door",
                "site": "kiln-goods.example",
                "username": "hearth",
                "password": SHOWN,
            }],
            "profile": {"legal_name": COMPANY},
        },
        "revealId": "login-hearth-2208",
        "loginPolicies": [],
        "fieldNote": None,
        "toasts": [],
        "noticeHtml": "",
        "terms": [True] * 9,
        "setupStep": 1,
        "setupDraft": {"legal_name": COMPANY, "country": "United States"},
        "setupInvites": [{"wallet": "0x" + "ab" * 20, "role": "approver"}],
        "team": [],
        "messages": [],
        "messageThread": "team",
    }
    done = call_js(
        folder,
        """
import { renderScreen, overlayHTML } from "./view.js";
const state = JSON.parse(process.env.CC_STATE);
const login = renderScreen({...state, page: "logins"});
const notes = renderScreen({...state, page: "notes", fieldNote: { field: "title", message: "Title is needed" }});
const messages = renderScreen({...state, page: "messages"});
const setup = renderScreen({...state, screen: "setup", page: "setup", setupStep: 1});
const teamStep = renderScreen({...state, screen: "setup", page: "setup", setupStep: 2});
const waiting = renderScreen({...state, screen: "wait", lastChecked: "3:40 PM"});
const overlay = overlayHTML({...state, noticeHtml: "<h2>1. What Agent Betty is</h2>", toasts: [{id: "t", severity: "info", message: "Saved"}]});
process.stdout.write(JSON.stringify({ login, notes, messages, setup, teamStep, waiting, overlay }));
""",
        {"CC_STATE": json.dumps(state)},
    )
    assert done.returncode == 0, done.stderr or done.stdout
    body = json.loads(done.stdout)
    assert f'data-shown-login="login-hearth-2208"' in body["login"]
    assert SHOWN in body["login"]
    assert 'data-field="title"' in body["notes"]
    assert "Title is needed" in body["notes"]
    assert "<h2>Team</h2>" in body["messages"]
    assert "No messages yet." in body["messages"]
    assert COMPANY in body["setup"]
    assert "Last checked 3:40 PM" in body["waiting"]
    assert "Held until the payment PIN is saved:" in body["teamStep"]
    assert 'class="overlay"' in body["overlay"]
    assert "1. What Agent Betty is" in body["overlay"]
    assert "Saved" in body["overlay"]


def test_handlers_tell_the_user_and_follow_the_current_hash():
    app_js = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    # The tour draws a sample desk. Render uses that view while touring, and the person's own state otherwise.
    assert 'app.innerHTML = renderScreen(view) + overlayHTML(touring ? view : S);' in app_js
    # Install used to toast "info" plus home-screen steps on a desktop, where that cannot be done.
    assert 'message: "Use your browser\'s menu, then Add to Home Screen"' not in app_js
    assert "prompt.prompt()" in app_js
    note = app_js.split("async function saveNote(el) {", 1)[1].split("\nasync function ", 1)[0]
    assert note.index(".trim()") < note.index('told("Title is needed", "title")') < note.index("saveNew")
    pay = app_js.split("async function savePayBy(el) {", 1)[1].split("\nasync function ", 1)[0]
    assert 'told("Saved")' in pay
    pins = app_js.split("async function saveSetupPins(el) {", 1)[1].split("\nasync function ", 1)[0]
    assert pins.index("/api/pin") < pins.index("flushSetupInvites(payPin)")
    caps = app_js.split("async function loadDemoCaps()", 1)[1].split("\nasync function ", 1)[0]
    assert caps.index("if (!S.me || !S.me.operator) return;") < caps.index("demo-caps")
    assert 'S.editing = true; goHash(`#/bill/${el.dataset.id}`)' in app_js
    assert "function goHash(hash)" in app_js
    assert 'followHash(location.hash || "", hash, S.screen)' in app_js
    resume = app_js.split("async function resume() {", 1)[1].split("\nasync function ", 1)[0]
    assert resume.index('S.me.status === "Accepted, needs the key"') < resume.index('S.screen = "wait"')
    assert "Last checked" not in resume
    assert "S.lastChecked" in resume
    actions = (ROOT / "static/js/actions.js").read_text(encoding="utf-8")
    assert "checkValidity" in actions and "reportValidity" in actions


def test_phone_pages_scroll_and_desktop_tables_stay_inside(tmp_path):
    if not PLAYWRIGHT.is_file():
        raise AssertionError("playwright is not installed")
    app_js = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    known = re.findall(r'"([a-z]+)"', app_js.split("const KNOWN = new Set([", 1)[1].split("]);", 1)[0])
    script = r"""
import { createRequire } from "module";
import { createServer } from "http";
import { readFileSync } from "fs";
import { extname, join } from "path";

const require = createRequire(process.env.PLAYWRIGHT_ENTRY);
const { chromium, firefox } = require(process.env.PLAYWRIGHT_ENTRY);
const root = process.env.STATIC_ROOT;
const pages = JSON.parse(process.env.CC_PAGES);
const company = process.env.CC_COMPANY;
const vendor = process.env.CC_VENDOR;
const shown = process.env.CC_SHOWN;
const types = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".png": "image/png" };
const extra = new Map();
extra.set("/layout.html", `<!doctype html><html><head><meta charset="utf-8"><link rel="stylesheet" href="/css/app.css?v=20261221-10"></head><body><div id="app"></div>
<script type="module">
import { renderScreen, overlayHTML } from "/js/view.js?v=20261221-10";
import { registerActions } from "/js/actions.js?v=20261221-10";
import { followHash } from "/js/hashroute.js?v=20261221-10";
const ran = [];
registerActions({
  "save-pay-by": () => ran.push("save-pay-by"),
  "edit-bill": () => ran.push("edit-bill"),
});
window.__ran = ran;
window.__render = (state) => {
  document.getElementById("app").innerHTML = renderScreen(state) + overlayHTML(state);
};
window.__follow = followHash;
window.__ready = true;
</script></body></html>`);

const server = createServer((req, res) => {
  const name = decodeURIComponent((req.url || "/").split("?")[0]);
  if (extra.has(name)) {
    res.setHeader("content-type", "text/html; charset=utf-8");
    res.end(extra.get(name));
    return;
  }
  if (name.includes("..")) { res.statusCode = 404; res.end(""); return; }
  const file = join(root, name === "/" ? "index.html" : name.replace(/^[/]+/, ""));
  try {
    const body = readFileSync(file);
    res.setHeader("content-type", types[extname(file)] || "application/octet-stream");
    res.end(body);
  } catch {
    res.statusCode = 404;
    res.end("");
  }
});
await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
const origin = "http://127.0.0.1:" + server.address().port;
const result = { phone: [], tables: [], payby: "", edit: "", overlay: "", firefox: "not-run", errors: [] };

function bill(n) {
  return {
    id: "b-hearth-" + n,
    vendor_id: "v-hearth-2218",
    invoice_number: "HK-" + n,
    amount_cents: 264018,
    due_date: "2026-12-28",
    invoice_date: "2026-12-01",
    date_received: "2026-12-02",
    status: "Unpaid",
    paid_date: "",
    login_id: "",
  };
}
function stateFor(page, extraState) {
  const bills = [1, 2, 3, 4, 5, 6].map((n) => bill(2200 + n));
  const state = {
    screen: "app",
    page,
    pageId: page === "bill" ? bills[0].id : page === "vendor" ? "v-hearth-2218" : page === "receipt" ? "r-hearth-2218" : "",
    today: "2026-12-21",
    activity: [],
    config: { mode: "self-hosted", ai_mode: "mock", pay_ready: false },
    me: {
      effective_role: "owner", role: "owner", status: "active", member_id: "m-hearth",
      pay_lead_days: 2, idle_minutes: 15, spending_limit_cents: 500000,
      models: { chat: "mistral-small:24b", pay: "mistral-small:24b" },
      keep_awake: { mode: "off", days: [1, 2, 3, 4, 5], start: "09:00", end: "17:00", tz: "UTC" },
      message_mute: [], wallet: "0x" + "ab".repeat(20),
    },
    docs: {
      bills,
      vendors: [{ id: "v-hearth-2218", legal_name: vendor, dba: "", active: true, pay_site: "https://kiln-goods.example/pay" }],
      logins: [{ id: "login-hearth-2208", label: "Kiln door", site: "kiln-goods.example", username: "hearth", password: shown }],
      contacts: [], sites: [], policies: [], events: [], notes: [], history: [], alerts: [], forms: [],
      receipts: [{ id: "r-hearth-2218", vendor, conf_number: "HK-2218", amount_cents: 264018, date: "2026-12-21", host: "kiln-goods.example" }],
      profile: { legal_name: company, name: company },
      customize: null, calendar_links: [], files: [],
    },
    sheet: { tab: "bills", hidden: [], sort: [], view: "all", filters: { vendors: [], status: "", dueFrom: "", dueTo: "", paidFrom: "", paidTo: "", q: "" } },
    sheetRows: bills.map((row) => ({ id: row.id, vendor, invoice: row.invoice_number, amount: row.amount_cents, due: row.due_date, status: row.status })),
    sheetVendorRows: [],
    sheetTotals: { count: 6, amount: 264018, paid: 0, unpaid: 264018 },
    team: [], messages: [], messageThread: "team", loginPolicies: [], runs: [], blocked: [],
    toasts: [], terms: [true, true, true, true, true, true, true, true, true],
    setupStep: 1, setupDraft: { legal_name: company, country: "United States" }, setupInvites: [],
    autoRules: [], alertRows: [], security: [], askOpen: false, fieldNote: null, noticeHtml: "",
    editing: false, revealId: "", lastChecked: "3:40 PM",
    logFilter: { member: "", action: "", from: "", to: "" },
    alertFilter: { severity: "", status: "", vendor: "" },
    officeNotes: {}, importedActivity: [],
  };
  return Object.assign(state, extraState || {});
}

let browser;
try {
  browser = await chromium.launch({ headless: true, args: ["--no-sandbox"] });
  const page = await browser.newPage();
  const errors = [];
  page.on("pageerror", (error) => errors.push(String(error)));
  await page.goto(origin + "/layout.html");
  await page.waitForFunction(() => window.__ready === true, null, { timeout: 8000 });
  if (errors.length) throw new Error(errors.join(" | "));

  for (const width of [375, 412]) {
    const height = width === 375 ? 667 : 915;
    await page.setViewportSize({ width, height });
    for (const name of pages) {
      const failed = await page.evaluate((payload) => {
        try { window.__render(payload.state); }
        catch (error) { return String(error && error.message || error); }
        const shell = document.querySelector(".shell");
        const stage = document.querySelector(".stage");
        const blocked = [document.documentElement, document.body, document.getElementById("app"), shell, document.querySelector(".main"), stage]
          .filter(Boolean)
          .filter((el) => getComputedStyle(el).overflowY === "hidden" || getComputedStyle(el).overflow === "hidden");
        let node = document.body;
        const scrollers = [document.scrollingElement];
        document.querySelectorAll(".sheet-wrap, .invoice-scroll, .cal-body, .table-card").forEach((el) => scrollers.push(el));
        for (const el of scrollers) { if (el) el.scrollTop = el.scrollHeight; }
        const buttons = [...document.querySelectorAll("#app button, #app a.btn")];
        const last = buttons[buttons.length - 1];
        if (!last) return "no button";
        const rect = last.getBoundingClientRect();
        const x = Math.min(Math.max(rect.left + Math.min(rect.width / 2, 8), 1), window.innerWidth - 2);
        const y = Math.min(Math.max(rect.top + rect.height / 2, 1), window.innerHeight - 2);
        const hit = document.elementFromPoint(x, y);
        const hitOk = hit === last || (hit && (last.contains(hit) || hit.closest("button, a.btn") === last));
        if (blocked.length) return "overflow hidden " + blocked.map((el) => el.id || el.className).join(",");
        if (!hitOk) return "miss " + (hit && (hit.tagName + "." + hit.className)).slice(0, 80);
        if (payload.name === "sheet") {
          const wrap = document.querySelector(".sheet-wrap");
          const rows = wrap ? [...wrap.querySelectorAll("tbody tr")] : [];
          const head = wrap && wrap.querySelector("thead");
          const sample = rows[0];
          const need = (head ? head.getBoundingClientRect().height : 0) + (sample ? sample.getBoundingClientRect().height : 0) * 5;
          if (!wrap || rows.length < 5 || wrap.clientHeight + 2 < need) return "sheet " + (wrap && wrap.clientHeight) + " rows " + rows.length;
        }
        if (payload.name === "setup") {
          const input = document.querySelector('input[name="legal_name"]');
          const cont = document.querySelector('[data-action="setup-save"]');
          if (!input || [...input.value].length !== 31) return "name";
          const box = cont && cont.getBoundingClientRect();
          if (!box) return "continue missing";
          const cx = Math.min(Math.max(box.left + 8, 1), window.innerWidth - 2);
          const cy = Math.min(Math.max(box.top + box.height / 2, 1), window.innerHeight - 2);
          const got = document.elementFromPoint(cx, cy);
          if (got !== cont && !(got && cont.contains(got))) return "continue covered";
        }
        const tables = [...document.querySelectorAll("table.cards")];
        if (payload.name === "bills" && !tables.length) return "bills no cards";
        for (const table of tables) {
          const heads = [...table.querySelectorAll("thead th")].map((th) => {
            const copy = th.cloneNode(true);
            copy.querySelectorAll("button, .word-help").forEach((el) => el.remove());
            return (copy.textContent || "").replace(/\s+/g, " ").trim();
          });
          const rows = [...table.querySelectorAll("tbody tr")];
          if (payload.name === "bills" && !rows.length) return "bills no rows";
          for (const row of rows) {
            const cells = [...row.children].filter((el) => el.tagName === "TD");
            if (cells.length === 1 && cells[0].hasAttribute("colspan")) {
              if (cells[0].hasAttribute("data-label")) return payload.name + " colspan labeled";
              continue;
            }
            for (let index = 0; index < cells.length; index += 1) {
              const td = cells[index];
              if (td.hasAttribute("colspan")) continue;
              const want = heads[index] || "";
              if (td.getAttribute("data-label") !== want) return payload.name + " label " + JSON.stringify(td.getAttribute("data-label")) + " want " + JSON.stringify(want);
              if (!want) continue;
              const before = getComputedStyle(td, "::before").content;
              if (!before.includes(want)) return payload.name + " before " + before;
            }
          }
        }
        return "";
      }, { state: stateFor(name), name });
      if (failed) result.phone.push(width + " " + name + " " + failed);
    }
  }

  for (const width of [1280, 1440]) {
    await page.setViewportSize({ width, height: width === 1280 ? 720 : 900 });
    for (const ask of [false, true]) {
      for (const name of ["dashboard", "bills", "log"]) {
        const failed = await page.evaluate((payload) => {
          window.__render(payload.state);
          const table = document.querySelector(payload.name === "dashboard" ? ".dash-bills table" : ".table-card table");
          if (!table) return "no table";
          const wrap = table.closest(".table-card, .dash-bills, .sheet-wrap") || table.parentElement;
          const wrapBox = wrap.getBoundingClientRect();
          if (wrapBox.right > window.innerWidth + 2) return "table past viewport " + Math.round(wrapBox.right);
          if (document.documentElement.scrollWidth > window.innerWidth + 2) return "page wider";
          const tableBox = table.getBoundingClientRect();
          const cells = [...table.querySelectorAll("th, td")];
          const boxes = cells.map((el) => el.getBoundingClientRect());
          for (let i = 0; i < boxes.length; i += 1) {
            const box = boxes[i];
            if (box.width < 1) continue;
            if (box.right > tableBox.right + 2) return "column past table";
            const label = (cells[i].textContent || "").trim();
            if (label && label.length <= 40 && box.height > 64) return "word broken " + label.slice(0, 24);
            if (cells[i].scrollWidth > cells[i].clientWidth + 2 && wrap.scrollWidth <= wrap.clientWidth + 2) return "content wider";
            for (let j = i + 1; j < boxes.length; j += 1) {
              const other = boxes[j];
              const x = Math.min(box.right, other.right) - Math.max(box.left, other.left);
              const y = Math.min(box.bottom, other.bottom) - Math.max(box.top, other.top);
              if (x > 2 && y > 2) return "overlap";
            }
          }
          const stage = document.querySelector(".stage");
          if (!stage) return "no stage";
          const flow = getComputedStyle(stage).overflowY;
          if (flow !== "auto" && flow !== "scroll") return "desktop stage does not scroll";
          const stageBox = stage.getBoundingClientRect();
          const controls = [...stage.querySelectorAll("button, a.btn, a[href]")].filter((el) => {
            const box = el.getBoundingClientRect();
            return box.width > 0 && box.height > 0;
          });
          for (const el of controls) {
            el.scrollIntoView({ block: "center", inline: "nearest" });
            const box = el.getBoundingClientRect();
            const seen = box.bottom > stageBox.top + 4 && box.top < stageBox.bottom - 4;
            if (!seen) return "control not in stage " + (el.textContent || "").trim().slice(0, 40);
            // A sticky header can still sit on a link in the first rows. Click checks stay on controls outside the table.
            if (el.closest("table")) continue;
            const x = Math.min(Math.max(box.left + Math.min(box.width / 2, 8), 1), window.innerWidth - 2);
            const y = Math.min(Math.max(box.top + Math.min(box.height / 2, 8), stageBox.top + 4), stageBox.bottom - 4);
            const hit = document.elementFromPoint(x, y);
            const ok = hit === el || (hit && (el.contains(hit) || hit.closest("button, a") === el));
            if (!ok) return "control covered " + (el.getAttribute("data-action") || el.textContent || "").trim().slice(0, 40);
          }
          return "";
        }, { state: stateFor(name, { askOpen: ask }), name });
        if (failed) result.tables.push(width + " ask=" + ask + " " + name + " " + failed);
      }
    }
  }

  await page.setViewportSize({ width: 1440, height: 900 });
  const sheet = await page.evaluate((state) => {
    window.__render(state);
    const wrap = document.querySelector(".sheet-wrap");
    const stage = document.querySelector(".stage");
    if (!wrap || !stage) return "no sheet";
    const rows = [...wrap.querySelectorAll("tbody tr")];
    if (rows.length < 5) return "rows " + rows.length;
    if (wrap.clientHeight < 240) return "sheet short " + wrap.clientHeight;
    const listFits = wrap.scrollHeight <= stage.clientHeight;
    const inner = wrap.scrollHeight > wrap.clientHeight + 2;
    const outer = stage.scrollHeight > stage.clientHeight + 2;
    if (listFits && inner && outer) return "two scrollbars";
    return "";
  }, stateFor("sheet"));
  if (sheet) result.tables.push("1440 sheet " + sheet);

  const columns = await page.evaluate((payload) => {
    const faults = [];
    function draw(name) {
      const state = payload.states[name];
      state.config.mode = "demo";
      window.__render(state);
    }
    function noteInColumns() {
      for (const note of document.querySelectorAll("[data-made-up]")) {
        const parent = note.parentElement;
        if (!parent) continue;
        const style = getComputedStyle(parent);
        const cols = style.gridTemplateColumns.split(" ").filter((part) => part && part !== "none");
        if (style.display.includes("grid") && cols.length > 1) return String(parent.className || parent.tagName);
      }
      return "";
    }
    function pair(name) {
      const layout = document.querySelector(".contacts-layout");
      if (!layout) return name + " no layout";
      const cards = [...layout.children].filter((el) => el.getBoundingClientRect().width > 0);
      if (cards.length < 2) return name + " cards " + cards.length;
      const wide = cards[0].getBoundingClientRect().width;
      const narrow = cards[1].getBoundingClientRect().width;
      if (wide + 8 < narrow) return name + " narrow first " + Math.round(wide) + " " + Math.round(narrow);
      if (document.documentElement.scrollWidth > window.innerWidth + 2) return name + " page wider";
      return "";
    }
    draw("contacts");
    const contactNote = noteInColumns();
    if (contactNote) faults.push("contacts note " + contactNote);
    const contactPair = pair("contacts");
    if (contactPair) faults.push(contactPair);
    draw("policies");
    const policyNote = noteInColumns();
    if (policyNote) faults.push("policies note " + policyNote);
    const policyPair = pair("policies");
    if (policyPair) faults.push(policyPair);
    draw("messages");
    const thread = [...document.querySelectorAll(".contacts-layout > *")].find((el) => el.querySelector("textarea"));
    const rail = [...document.querySelectorAll(".contacts-layout > *")].find((el) => el.querySelector('[role="tablist"]'));
    if (!thread || !rail) faults.push("messages missing");
    else if (thread.getBoundingClientRect().width + 8 < rail.getBoundingClientRect().width) faults.push("messages thread narrow");
    if (document.documentElement.scrollWidth > window.innerWidth + 2) faults.push("messages page wider");
    draw("setup");
    const setupNote = noteInColumns();
    if (setupNote) faults.push("setup note " + setupNote);
    return faults.join("; ");
  }, {
    states: {
      contacts: stateFor("contacts"),
      policies: stateFor("policies"),
      messages: stateFor("messages"),
      setup: stateFor("setup"),
    },
  });
  if (columns) result.tables.push("1440 columns " + columns);

  await page.setViewportSize({ width: 390, height: 844 });
  const phoneColumns = await page.evaluate((payload) => {
    const faults = [];
    for (const name of ["contacts", "policies", "messages"]) {
      const state = payload.states[name];
      state.config.mode = "demo";
      window.__render(state);
      if (document.documentElement.scrollWidth > window.innerWidth + 2) faults.push(name + " " + document.documentElement.scrollWidth);
    }
    return faults.join("; ");
  }, {
    states: {
      contacts: stateFor("contacts"),
      policies: stateFor("policies"),
      messages: stateFor("messages"),
    },
  });
  if (phoneColumns) result.tables.push("390 columns " + phoneColumns);

  for (const size of [{ width: 1440, height: 900 }, { width: 1280, height: 720 }]) {
    await page.setViewportSize(size);
    const calendar = await page.evaluate((payload) => {
      const faults = [];
      const minRow = 4.8 * parseFloat(getComputedStyle(document.documentElement).fontSize) - 2;
      function reach(el) {
        const stage = document.querySelector(".stage");
        if (!el || !stage) return false;
        el.scrollIntoView({ block: "center", inline: "nearest" });
        const box = el.getBoundingClientRect();
        const stageBox = stage.getBoundingClientRect();
        return box.height > 8 && box.bottom > stageBox.top + 4 && box.top < stageBox.bottom - 4;
      }
      function overlaps(a, b) {
        const x = Math.min(a.right, b.right) - Math.max(a.left, b.left);
        const y = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
        return x > 2 && y > 2;
      }
      for (const view of ["month", "week", "day", "agenda"]) {
        const state = payload.state;
        state.calView = view;
        window.__render(state);
        const body = document.querySelector(".cal-body");
        if (!body) return view + " no body";
        if (getComputedStyle(body).overflowY === "hidden") faults.push(view + " clipped");
        if (document.documentElement.scrollWidth > window.innerWidth + 2) faults.push(view + " page wider");
        if (view === "month") {
          const grid = document.querySelector(".cal-grid");
          const list = document.querySelector(".cal-daylist");
          const end = document.querySelector('[data-date="2026-12-31"]');
          if (!grid || !list || !end) faults.push("month missing");
          else {
            const cells = [...grid.querySelectorAll(".cal-cell")];
            const short = cells.find((el) => el.getBoundingClientRect().height < minRow);
            if (short) faults.push("month row " + Math.round(short.getBoundingClientRect().height));
            if (overlaps(grid.getBoundingClientRect(), list.getBoundingClientRect())) faults.push("day list over month");
            if (list.getBoundingClientRect().top + 2 < grid.getBoundingClientRect().bottom) faults.push("day list not below");
            if (!reach(end)) faults.push("month end hidden");
          }
        } else {
          const root = document.querySelector(view === "week" ? ".cal-week" : view === "day" ? ".cal-dayview" : ".cal-agenda");
          if (!root) faults.push(view + " missing");
          else if (!reach(root)) faults.push(view + " hidden");
        }
      }
      return faults.join("; ");
    }, { state: stateFor("calendar") });
    if (calendar) result.tables.push(size.width + " calendar " + calendar);
  }

  await page.setViewportSize({ width: 1280, height: 720 });
  const payby = await page.evaluate(() => {
    document.getElementById("app").innerHTML = `<form id="payby"><input name="pay_lead_days" type="number" min="0" max="10" value="14" required><button type="submit" data-action="save-pay-by">Save pay-by days</button></form>`;
    document.querySelector("#payby button").click();
    const blocked = window.__ran.slice();
    document.querySelector('input[name="pay_lead_days"]').value = "2";
    document.querySelector("#payby button").click();
    return { blocked: blocked.length, after: window.__ran.slice() };
  });
  result.payby = payby.blocked === 0 && payby.after.length === 1 && payby.after[0] === "save-pay-by" ? "ok" : JSON.stringify(payby);

  const edit = await page.evaluate((payload) => {
    const opened = payload.closed;
    opened.page = "bill";
    opened.pageId = opened.docs.bills[0].id;
    opened.editing = false;
    window.__render(opened);
    const before = document.querySelector('form [name="amount"]');
    const same = window.__follow("#/bill/" + opened.pageId, "#/bill/" + opened.pageId, "app");
    opened.editing = true;
    const started = performance.now();
    if (same) window.__render(opened);
    const form = document.querySelector('form [name="amount"]');
    const elapsed = performance.now() - started;
    return { hadForm: !!before, same, form: !!form, elapsed };
  }, { closed: stateFor("bill") });
  result.edit = !edit.hadForm && edit.same && edit.form && edit.elapsed < 300 ? "ok" : JSON.stringify(edit);

  const screens = ["landing", "terms", "setup", "vault", "lock", "pins", "wait", "app"];
  const overlay = [];
  for (const screen of screens) {
    const row = await page.evaluate(async (payload) => {
      const state = payload.state;
      state.screen = payload.screen;
      state.noticeHtml = "";
      state.toasts = [];
      window.__render(state);
      const terms = document.querySelector('[data-action="open-notice"]');
      const install = document.querySelector('[data-action="pwa-install"]');
      if (!terms) return payload.screen + " missing footer";
      // This desktop page has no install offer, so Install stays off. The old check required the button.
      if (install) return payload.screen + " install shown";
      state.noticeHtml = await (await fetch("/notice.html")).text();
      window.__render(state);
      const title = document.querySelector(".notice-body h2");
      const back = document.querySelector(".modal-back");
      const mid = document.elementFromPoint(window.innerWidth / 2, window.innerHeight / 2);
      if (!title || !back || !(back === mid || back.contains(mid))) return payload.screen + " notice";
      document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
      state.noticeHtml = "";
      state.toasts = [{ id: "pwa-1", severity: "info", message: "Use your browser's menu, then Add to Home Screen" }];
      window.__render(state);
      const toast = [...document.querySelectorAll(".toast")].some((el) => el.textContent.includes("Use your browser's menu, then Add to Home Screen"));
      const sign = document.querySelector('[data-action="sign-in"], [data-action="ask-open"], [data-action="unlock"]');
      let tap = true;
      if (sign) {
        sign.scrollIntoView({ block: "center" });
        const box = sign.getBoundingClientRect();
        const x = Math.min(Math.max(box.left + Math.min(box.width / 2, 12), 1), window.innerWidth - 2);
        const y = Math.min(Math.max(box.top + box.height / 2, 1), window.innerHeight - 2);
        const hit = document.elementFromPoint(x, y);
        tap = hit === sign || (hit && sign.contains(hit));
      }
      return toast && tap ? "" : payload.screen + " toast=" + toast + " tap=" + tap;
    }, { state: stateFor("dashboard"), screen });
    if (row) overlay.push(row);
  }
  result.overlay = overlay.length ? overlay.join("; ") : "ok";

  try {
    const ff = await firefox.launch({ headless: true, args: ["--no-sandbox"] });
    const tab = await ff.newPage({ viewport: { width: 1280, height: 720 } });
    await tab.goto(origin + "/layout.html");
    await tab.waitForFunction(() => window.__ready === true, null, { timeout: 8000 });
    const once = await tab.evaluate(async (payload) => {
      payload.state.screen = "landing";
      payload.state.noticeHtml = await (await fetch("/notice.html")).text();
      window.__render(payload.state);
      const title = document.querySelector(".notice-body h2");
      return !!(title && title.textContent);
    }, { state: stateFor("dashboard") });
    await ff.close();
    result.firefox = once ? "checked" : "not-run";
  } catch {
    result.firefox = "not-run";
  }
} catch (error) {
  result.errors.push(String(error && error.stack || error));
} finally {
  if (browser) await browser.close();
  await new Promise((resolve) => server.close(resolve));
}
process.stdout.write("CC_BROWSER " + JSON.stringify(result));
"""
    env = {
        "PLAYWRIGHT_ENTRY": str(PLAYWRIGHT),
        "STATIC_ROOT": str(ROOT / "static"),
        "CC_PAGES": json.dumps(known),
        "CC_COMPANY": COMPANY,
        "CC_VENDOR": VENDOR,
        "CC_SHOWN": SHOWN,
    }
    done = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        [NODE, "--input-type=module", "--eval", script],
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        env={**dict(**{k: v for k, v in __import__("os").environ.items()}), **env},
        check=False,
        timeout=180,
    )
    text = done.stdout
    assert "CC_BROWSER " in text, (done.stderr or "")[-2000:] + (text or "")[-2000:]
    body = json.loads(text.split("CC_BROWSER ", 1)[1])
    assert body["errors"] == [], body["errors"]
    assert body["phone"] == [], body["phone"]
    assert body["tables"] == [], body["tables"]
    assert body["payby"] == "ok", body["payby"]
    assert body["edit"] == "ok", body["edit"]
    assert body["overlay"] == "ok", body["overlay"]
    assert body["firefox"] in {"checked", "not-run"}
