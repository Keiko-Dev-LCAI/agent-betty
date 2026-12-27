"""Betty Briefing schedule, summary prompt, and the video spot."""

import json
import logging
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from briefing import BODY, briefing_plan
from tests.aiwait import finish
from tests.test_api import _agree_and_pin, _fresh, _sign_in

ROOT = Path(__file__).resolve().parents[1]


def test_push_worker_shows_the_briefing_payload():
    text = (ROOT / "static" / "sw.js").read_text(encoding="utf-8")
    assert 'data.kind === "security" || data.kind === "briefing"' in text
    assert "Agent Betty: you have bills to check" in text


def test_schedule_is_generic_and_skips_muted_members_and_weekends():
    zone = ZoneInfo("America/New_York")
    now = datetime(2026, 12, 16, 13, 2, tzinfo=timezone.utc)
    assert now.astimezone(zone).weekday() == 2
    biz = {
        "briefing_on": 1,
        "briefing_tz": "America/New_York",
        "briefing_time": "08:00",
        "briefing_days": "weekdays",
        "briefing_last": "",
    }
    members = [{"wallet": "0xaaa", "briefing_mute": 0}, {"wallet": "0xbbb", "briefing_mute": 1}]
    subs = [{"wallet": "0xAAA"}, {"wallet": "0xBBB"}]
    plan = briefing_plan(biz, members, subs, now)
    assert plan["body"] == BODY == "Your Betty Briefing is ready"
    assert "$" not in plan["body"] and "Northpier" not in plan["body"]
    assert plan["wallets"] == ["0xaaa"]
    assert briefing_plan({**biz, "briefing_time": "08:05"}, members, subs, now) is None
    saturday = datetime(2026, 12, 19, 13, 2, tzinfo=timezone.utc)
    assert saturday.astimezone(zone).weekday() == 5
    assert briefing_plan(biz, members, subs, saturday) is None
    everyday = briefing_plan({**biz, "briefing_days": "every"}, members, subs, saturday)
    assert everyday["wallets"] == ["0xaaa"]
    assert briefing_plan({**biz, "briefing_last": plan["date"]}, members, subs, now) is None


def test_summary_off_makes_no_ai_call_and_on_uses_one_chat_job(monkeypatch, tmp_path):
    calls = []

    def chat(self, job, messages, max_tokens=256, require_json=True):
        calls.append({"job": job, "model": self.model_for(job), "blob": json.dumps(messages)})
        return {"ok": True, "model": self.model_for(job), "content": "Packaging is steady.", "parsed": None}

    quiet = _fresh(monkeypatch, tmp_path / "off", BETTY_AI="live", key="test-key")
    import lightchain
    import server
    monkeypatch.setattr(lightchain.Lightchain, "chat", chat)
    _account, headers = _sign_in(quiet)
    _agree_and_pin(quiet, headers)
    secret_items = [{
        "vendor": "Northpier",
        "amount": "$12.00",
        "due": "2026-12-20",
        "title": "Due soon",
        "password": "sample-secret-pass",
        "account_number": "000111222",
        "tax_id": "12-3456789",
    }]
    refused = quiet.post("/api/briefing/summary", headers=headers, json={"items": secret_items})
    assert refused.status_code == 422, refused.text
    assert refused.json()["detail"] == "That request was not valid: password"
    assert calls == []
    items = [{
        "vendor": "Northpier",
        "amount": "$12.00",
        "due": "2026-12-20",
        "title": "Due soon",
    }]
    off = quiet.post("/api/briefing/summary", headers=headers, json={"items": items})
    assert off.status_code == 200, off.text
    assert off.json()["called"] is False
    assert calls == []

    turned = quiet.post("/api/settings/briefing", headers=headers, json={
        "payment_pin": "482913",
        "on": True,
        "time": "09:40",
        "days": "weekdays",
        "tz": "America/New_York",
        "summary": True,
    })
    assert turned.status_code == 200, turned.text
    me = quiet.get("/api/me", headers=headers).json()
    server.app.state.box.db.update_business(me["business_id"], model_chat="qwen3.6:27b", model_pay="mistral-small:24b")
    sent = finish(quiet, quiet.post("/api/briefing/summary", headers=headers, json={"items": items}), headers)
    assert sent.status_code == 200, sent.text
    assert sent.json()["text"] == "Packaging is steady."
    assert sent.json()["model"] == "qwen3.6:27b"
    assert len(calls) == 1
    assert calls[0]["job"] == "chat"
    assert calls[0]["model"] == "qwen3.6:27b"
    assert "sample-secret-pass" not in calls[0]["blob"]
    assert "000111222" not in calls[0]["blob"]
    assert "12-3456789" not in calls[0]["blob"]
    assert "Northpier" in calls[0]["blob"]
    rows = [dict(row) for row in server.app.state.box.db.activity(me["business_id"]) if row["action"] == "briefing_settings_change"]
    assert len(rows) == 1
    assert rows[0]["target"] == "briefing_on,briefing_time,briefing_days,briefing_tz,briefing_summary"
    assert "09:40" not in rows[0]["target"]
    assert "America/New_York" not in rows[0]["target"]


def test_practice_summary_does_not_call_lightchain(monkeypatch, tmp_path):
    calls = []

    def chat(self, job, messages, max_tokens=256, require_json=True):
        calls.append(job)
        return {"content": "should-not-run"}

    client = _fresh(monkeypatch, tmp_path, BETTY_AI="mock", key="present-but-unused")
    import lightchain
    import server
    monkeypatch.setattr(lightchain.Lightchain, "chat", chat)
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    client.post("/api/settings/briefing", headers=headers, json={
        "payment_pin": "482913", "on": False, "time": "08:00", "days": "weekdays", "tz": "UTC", "summary": True,
    })
    sent = finish(client, client.post("/api/briefing/summary", headers=headers, json={"items": [{"vendor": "Northpier", "amount": "$1", "due": "2026-12-16", "title": "Paid today"}]}), headers)
    assert sent.status_code == 200, sent.text
    assert "Practice summary" in sent.json()["text"]
    assert calls == []


def test_video_url_is_empty_https_mp4_or_ignored(monkeypatch, tmp_path, caplog):
    caplog.set_level(logging.WARNING, logger="agentbetty")
    empty = _fresh(monkeypatch, tmp_path / "empty")
    assert empty.get("/api/config").json()["video_url"] == ""
    https = _fresh(monkeypatch, tmp_path / "https", BETTY_VIDEO_URL="https://example.com/betty")
    assert https.get("/api/config").json()["video_url"] == "https://example.com/betty"
    mp4 = _fresh(monkeypatch, tmp_path / "mp4", BETTY_VIDEO_URL="/media/betty.mp4")
    assert mp4.get("/api/config").json()["video_url"] == "/media/betty.mp4"
    bad = _fresh(monkeypatch, tmp_path / "bad", BETTY_VIDEO_URL="javascript:alert(1)")
    assert bad.get("/api/config").json()["video_url"] == ""
    assert "BETTY_VIDEO_URL" in caplog.text


def test_browser_briefing_hides_owner_only_items():
    node = shutil.which("node")
    assert node, "node is required to check the briefing"
    script = r"""
import { buildBriefing, spokenText, videoSlot } from "./static/js/briefing.js";
const shared = {
  today: "2026-12-16",
  dueDays: 3,
  vendors: [{ id: "v1", legal_name: "Northpier" }],
  bills: [
    { id: "a", vendor_id: "v1", status: "Waiting approval", amount_cents: 100, assignee: "0xaaa", requested_by: "Owner" },
    { id: "b", vendor_id: "v1", status: "Waiting approval", amount_cents: 200, assignee: "0xbbb", requested_by: "Owner" },
  ],
  alerts: [],
  runs: [],
  logins: [{ password: "sample-secret-pass" }],
  rules: { team: "hidden-rule" },
};
const made = buildBriefing({ ...shared, role: "approver", wallet: "0xaaa" });
const blob = JSON.stringify(made);
if (blob.includes("sample-secret-pass")) process.exit(2);
if (blob.includes("hidden-rule")) process.exit(3);
const waiting = made.sections.find((section) => section.id === "waiting");
if (waiting.title !== "Waiting on you") process.exit(4);
if (waiting.items.length !== 1 || !waiting.items[0].href.endsWith("/a")) process.exit(5);
if (blob.includes("requested by")) process.exit(6);
const owner = buildBriefing({ ...shared, role: "owner", wallet: "0xowner" });
const own = owner.sections.find((section) => section.id === "waiting");
if (own.items.length !== 2) process.exit(7);
if (!own.items.some((row) => row.label.includes("requested by Owner"))) process.exit(8);
if (videoSlot("").kind !== "none") process.exit(9);
if (videoSlot("https://example.com/a").kind !== "link") process.exit(10);
if (videoSlot("/media/betty.mp4").kind !== "video") process.exit(11);
if (videoSlot("javascript:alert(1)").kind !== "none") process.exit(12);
const said = spokenText("## Paid today. payment PIN 1234. Done");
if (said.includes("#") || said.toLowerCase().includes("pin") || said.includes("1234")) process.exit(13);
console.log("ok");
"""
    ran = subprocess.run([node, "--input-type=module", "--eval", script], cwd=ROOT, capture_output=True, text=True, check=False)  # noqa: S603  argument list is written here; the shell is not used
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"


def test_morning_list_opens_once_and_does_not_pay(monkeypatch, tmp_path):
    node = shutil.which("node")
    assert node, "node is required to check the morning list"
    script = r"""
import { buildBriefing, morningDestination, morningStatusLines, signInReturn } from "./static/js/briefing.js";
const vendors = [{ id: "v1", legal_name: "Harbor Desk" }];
const bills = [
  { id: "wait-me", vendor_id: "v1", status: "Waiting approval", amount_cents: 1200, due_date: "2026-12-21", assignee: "0xaaa" },
  { id: "wait-other", vendor_id: "v1", status: "Waiting approval", amount_cents: 800, due_date: "2026-12-21", assignee: "0xbbb" },
  { id: "late", vendor_id: "v1", status: "Unpaid", amount_cents: 500, due_date: "2026-12-18" },
  { id: "ready", vendor_id: "v1", status: "Approved, waiting for Betty", amount_cents: 900, due_date: "2026-12-21" },
  { id: "sat", vendor_id: "v1", status: "Paid", amount_cents: 100, paid_date: "2026-12-19" },
  { id: "fri", vendor_id: "v1", status: "Paid", amount_cents: 100, paid_date: "2026-12-18" },
  { id: "mon", vendor_id: "v1", status: "Paid", amount_cents: 100, paid_date: "2026-12-21" },
];
const alerts = [
  { id: "a1", severity: "critical", status: "open", rule: "vendor_changed", message: "Payment is blocked" },
  { id: "a2", severity: "warning", status: "open", message: "A warning" },
];
const shared = {
  today: "2026-12-21",
  days: "weekdays",
  dueDays: 3,
  vendors,
  bills,
  alerts,
  runs: [{ status: "needs_you", bill_id: "stuck" }],
  events: [{ id: "ev1", title: "Dock count", date: "2026-12-21", start: "09:00", type: "appointment" }],
  setup: [{ label: "Payment rules" }],
};
const approver = buildBriefing({ ...shared, role: "approver", wallet: "0xaaa" });
if (approver.morning.map((section) => section.id).join(",") !== "waiting,due,alerts,today") process.exit(2);
if (approver.morning[0].items.length !== 1 || !approver.morning[0].items[0].href.endsWith("/wait-me")) process.exit(3);
if (approver.morning[0].items[0].verb !== "Approve" || approver.morning[0].items[0].go !== "#/approvals") process.exit(4);
const paidIds = (approver.paid.items || []).map((row) => row.href);
if (!paidIds.some((href) => href.endsWith("/sat")) || !paidIds.some((href) => href.endsWith("/mon"))) process.exit(5);
if (paidIds.some((href) => href.endsWith("/fri"))) process.exit(6);
if (!approver.paid.items.every((row) => row.due)) process.exit(7);
const owner = buildBriefing({ ...shared, role: "owner", wallet: "0xowner" });
if (owner.morning.map((section) => section.id).join(",") !== "blocks,runs,ready,waiting,due,today,setup") process.exit(8);
const ready = owner.morning.find((section) => section.id === "ready");
if (!ready || ready.items[0].verb !== "Pay" || ready.items[0].go !== "#/bill/ready") process.exit(9);
if (ready.items[0].href !== ready.items[0].go) process.exit(10);
const quiet = buildBriefing({ role: "owner", today: "2026-12-21", days: "weekdays", bills: [], vendors: [], alerts: [], runs: [] });
if (!quiet.quiet || quiet.rest || quiet.paid || !quiet.ready) process.exit(11);
const held = buildBriefing({ role: "owner", today: "2026-12-21", days: "weekdays", bills: [], vendors: [], alerts: [], runs: [], runsReady: false, calendarReady: false });
if (held.quiet || held.ready || held.rest) process.exit(18);
const waiting = buildBriefing({ ...shared, role: "approver", wallet: "0xaaa", runs: [], runsReady: false, calendarReady: false, linkEvents: [{ title: "Kiln door check", date: "2026-12-21", start: "09:00" }] });
if (waiting.quiet || waiting.ready) process.exit(19);
if (!waiting.morning.some((section) => section.title === "Waiting on you")) process.exit(20);
if (!JSON.stringify(waiting).includes("Kiln door check")) process.exit(21);
const missed = buildBriefing({ role: "owner", today: "2026-12-21", days: "weekdays", bills: [], vendors: [], alerts: [], runs: [], runsReady: true, calendarReady: true, calendarError: true });
if (missed.quiet || !missed.ready) process.exit(22);
const lines = morningStatusLines({ runsReady: false, calendarReady: true, calendarError: true });
if (lines.join("|") !== "Still loading|Couldn't load your calendar") process.exit(23);
if (morningStatusLines({ runsReady: true, calendarReady: true }).length) process.exit(24);
const one = buildBriefing({ ...shared, role: "approver", wallet: "0xaaa", bills: [bills[0]], alerts: [], events: [], setup: [] });
if (!one.rest || one.quiet) process.exit(12);
const first = morningDestination({ seen: false, hash: "", role: "owner", hidden: false });
if (!first.redirect || first.hash !== "#/briefing" || !first.mark) process.exit(13);
const again = morningDestination({ seen: true, hash: "#/bills", role: "owner", hidden: false });
if (again.redirect || again.mark) process.exit(14);
const bill = morningDestination({ seen: false, hash: "#/bill/late", role: "owner", hidden: false });
if (bill.redirect || bill.hash !== "#/bill/late" || !bill.mark) process.exit(15);
const hidden = morningDestination({ seen: false, hash: "", role: "approver", hidden: true });
if (hidden.hash !== "#/approvals") process.exit(16);
const ownerHidden = morningDestination({ seen: false, hash: "", role: "owner", hidden: true });
if (ownerHidden.hash !== "#/briefing") process.exit(17);
// A named page such as Alerts stays put. An empty hash and the dashboard still open the morning list.
const alertPage = morningDestination({ seen: false, hash: "#/alerts", role: "owner", hidden: false });
if (alertPage.redirect || alertPage.hash !== "#/alerts" || alertPage.mark) process.exit(25);
const dash = morningDestination({ seen: false, hash: "#/dashboard", role: "owner", hidden: false });
if (!dash.redirect || dash.hash !== "#/briefing" || !dash.mark) process.exit(26);
const back = signInReturn("#/alerts");
if (back.why !== "Sign in to open Alerts." || back.place !== "#/alerts") process.exit(27);
const home = signInReturn("");
if (home.why || home.place) process.exit(28);
const desk = signInReturn("#/dashboard");
if (desk.why || desk.place) process.exit(29);
const companies = signInReturn("#/companies");
if (companies.why !== "Sign in to open Companies." || companies.place !== "#/companies") process.exit(30);
console.log("ok");
"""
    ran = subprocess.run([node, "--input-type=module", "--eval", script], cwd=ROOT, capture_output=True, text=True, check=False)  # noqa: S603  argument list is written here; the shell is not used
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"
    page = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    start = page.index("function morningBlock")
    end = page.index("function dashboard")
    block = page[start:end]
    assert 'data-action="approve"' not in block
    assert 'data-action="pay"' not in block
    assert "<a class=\"btn\"" in block
    assert "Nothing else needs you." in block
    assert "Nothing needs you this morning." in block
    assert "Good morning," in block
