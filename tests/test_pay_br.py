"""File buttons open, waits end, and a stopped form does not block the next one."""

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

import httpx

import forms
from browser_client import BrowserError
from forms import FormError
from lightchain import Lightchain, LightchainError, job_milli
from tests.buildnum import copy_imports, strip_build
from tests.test_api import _fresh

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node") or "/usr/bin/node"
PLAYWRIGHT = Path("/tmp/ab-guard-node/node_modules/playwright/index.js")  # noqa: S108  this path is the named scratch file for this check
SENTENCE = (
    "Settings is split into tabs: Business, Security, Approvals, Betty & AI, "
    "Other AI agents, Bills setup, Briefing & reports, Receipts, Backup & demo, "
    "and Office spreadsheets. The address looks like #/settings/security."
)



def _desk_spec(url):
    return {
        "business_id": "biz-mallow-hours",
        "wallet": "0x" + "ab" * 20,
        "url": url,
        "sample_host": "hours-desk.example",
        "mode": "self",
        "browser_url": "http://127.0.0.1:9",
        "browser_token": "browser-test-token",
        "purpose": "supplier hours",
        "username": "",
        "password": "",
    }


class _Desk:
    def __init__(self, _url, _token):
        self.events = []
        self.closed_status = None

    def wake(self):
        self.events.append("wake")

    def open(self, host):
        self.events.append("open:" + host)
        return "sid-mallow"

    def goto(self, sid, url):
        self.events.append("goto:" + url)

    def outline(self, sid):
        return {
            "title": "Supplier hours",
            "fields": [{"ref": "shift", "label": "Shift hours", "name": "shift", "type": "text"}],
            "buttons": [{"ref": "save-hours", "text": "Save"}],
        }

    def act(self, sid, step, ref, text):
        self.events.append("act:" + step)

    def close(self, sid):
        self.closed_status = [
            row.get("status") for row in forms._RUNS.values() if row.get("browser") is self
        ]

    def screenshot(self, sid):
        raise BrowserError("no shot")


def _clear():
    forms._RUNS.clear()


def test_a_blocked_form_closes_and_the_next_one_starts(monkeypatch):
    monkeypatch.setattr(forms, "BrowserClient", _Desk)
    _clear()
    try:
        blocked = forms.start(_desk_spec("https://hours-desk.example/send-money"))
        assert blocked["status"] == "failed"
        assert "isn't allowed" in blocked["message"]
        first = next(iter(forms._RUNS.values()))
        assert first["browser"].closed_status == ["failed"]
        assert all(not item.startswith("goto:") for item in first["browser"].events)
        opened = forms.start(_desk_spec("https://hours-desk.example/supplier-hours"))
        assert opened["status"] == "needs_you"
        assert opened["message"] == "Betty needs this"
        parked = forms._RUNS[opened["id"]]
        assert parked["sid"] == ""
        assert parked["needs"]
        assert parked["browser"].closed_status == ["needs_you"]
        assert any(item.startswith("open:") for item in parked["browser"].events)
    finally:
        _clear()


def test_a_stale_open_form_expires_and_a_missing_age_does_not(monkeypatch):
    monkeypatch.setattr(forms, "BrowserClient", _Desk)
    _clear()
    try:
        old = {
            "id": "run-old-hours",
            "business_id": "biz-mallow-hours",
            "status": "running",
            "opened_at": time.time() - 10000,
            "message": "Filling the form…",
            "fields": [{"ref": "shift", "label": "Shift hours"}],
            "needs": [],
            "screenshot": "iVBOR-not-real",
            "bag": {},
            "sid": "sid-old",
            "done_at": 0,
            "host": "hours-desk.example",
            "url": "https://hours-desk.example/supplier-hours",
        }

        class Marker:
            def __init__(self):
                self.at = None

            def close(self, sid):
                self.at = (old["status"], old["message"])

        marker = Marker()
        old["browser"] = marker
        forms._RUNS[old["id"]] = old
        opened = forms.start(_desk_spec("https://hours-desk.example/supplier-hours"))
        assert old["status"] == "expired"
        assert old["message"] == "That form sat too long. Start it again."
        assert marker.at == ("expired", "That form sat too long. Start it again.")
        assert old["fields"] == []
        assert opened["status"] == "needs_you"

        _clear()
        fresh = {
            "id": "run-fresh-hours",
            "business_id": "biz-mallow-hours",
            "status": "running",
            "message": "Filling the form…",
            "fields": [],
            "needs": [],
            "screenshot": "",
            "bag": {},
            "browser": None,
            "sid": "",
            "done_at": 0,
            "host": "hours-desk.example",
        }
        forms._RUNS[fresh["id"]] = fresh
        try:
            forms.start(_desk_spec("https://hours-desk.example/supplier-hours"))
        except FormError as exc:
            assert exc.status == 409
            assert "open first" in exc.message
        else:
            raise AssertionError("a running form with no age was treated as finished")
        assert fresh["status"] == "running"
    finally:
        _clear()


def test_a_waiting_form_comes_back_without_a_second_submit(monkeypatch):
    class Resume(_Desk):
        def __init__(self, url, token):
            super().__init__(url, token)
            self.tries = 0

        def open(self, host, pinned=None):
            self.tries += 1
            if self.tries == 1:
                raise BrowserError("Betty couldn't open the vendor site (the browser is full).")
            self.events.append("open:" + host)
            return "sid-resume"

        def outline(self, sid):
            return {
                "title": "Supplier hours",
                "fields": [{"ref": "shift", "label": "Shift hours", "name": "shift", "type": "text"}],
                "buttons": [{"ref": "save-hours", "text": "Save", "type": "submit"}],
            }

        def screenshot(self, sid):
            return b"\x89PNG\r\n\x1a\n"

    monkeypatch.setattr(forms, "BrowserClient", Resume)
    _clear()
    try:
        opened = forms.start(_desk_spec("https://hours-desk.example/supplier-hours"))
        assert opened["status"] == "needs_you"
        run = forms._RUNS[opened["id"]]
        assert run["sid"] == ""
        assert run["browser"].tries == 2
        answered = forms.answer(
            "biz-mallow-hours", opened["id"], [{"ref": "shift", "value": "06:30"}],
        )
        assert answered["status"] == "confirm"
        assert forms._RUNS[opened["id"]]["sid"] == ""
        assert any(row["value"] == "06:30" for row in answered["fields"])
        assert "act:click" not in run["browser"].events
    finally:
        _clear()


def test_a_changed_page_does_not_submit(monkeypatch):
    class Gone(_Desk):
        def outline(self, sid):
            return {"title": "Signed out", "fields": [], "buttons": []}

        def screenshot(self, sid):
            return b"\x89PNG\r\n\x1a\n"

    monkeypatch.setattr(forms, "BrowserClient", Gone)
    _clear()
    try:
        state = {
            "id": "run-gone-hours",
            "business_id": "biz-mallow-hours",
            "status": "confirm",
            "message": "Check every field, then submit.",
            "fields": [{"ref": "shift", "label": "Shift hours", "value": "06:30", "source": "you"}],
            "needs": [],
            "screenshot": "",
            "bag": {},
            "sid": "",
            "submit_ref": "save-hours",
            "opened_at": time.time(),
            "done_at": 0,
            "host": "hours-desk.example",
            "url": "https://hours-desk.example/supplier-hours",
            "browser": Gone("http://127.0.0.1:9", "desk-token"),
            "cancel": False,
            "stop": forms._Stop(),
        }
        forms._RUNS[state["id"]] = state
        view = forms.submit("biz-mallow-hours", state["id"])
        assert view["status"] == "failed"
        assert view["message"] == "This form has to start again."
        assert "act:click" not in state["browser"].events
    finally:
        _clear()


def test_a_swapped_page_does_not_submit(monkeypatch):
    class Swap(_Desk):
        def __init__(self, url, token):
            super().__init__(url, token)
            self.reads = 0

        def open(self, host, pinned=None):
            self.events.append("open:" + host)
            return "sid-swap"

        def outline(self, sid):
            self.reads += 1
            if self.reads == 1:
                fields = [
                    {"ref": "left", "label": "City", "name": "city", "type": "text"},
                    {"ref": "right", "label": "Callback", "name": "callback", "type": "tel"},
                ]
            else:
                fields = [
                    {"ref": "left", "label": "Callback", "name": "callback", "type": "tel"},
                    {"ref": "right", "label": "City", "name": "city", "type": "text"},
                ]
            return {
                "title": "Supplier hours",
                "fields": fields,
                "buttons": [{"ref": "send", "text": "Send form", "type": "submit"}],
            }

        def screenshot(self, sid):
            return b"\x89PNG\r\n\x1a\n"

    monkeypatch.setattr(forms, "BrowserClient", Swap)
    _clear()
    try:
        opened = forms.start(_desk_spec("https://hours-desk.example/supplier-hours"))
        assert opened["status"] == "needs_you"
        run = forms._RUNS[opened["id"]]
        view = forms.answer(
            "biz-mallow-hours",
            opened["id"],
            [{"ref": "left", "value": "Spring"}, {"ref": "right", "value": "5550100"}],
        )
        assert view["status"] == "failed"
        assert view["message"] == "This form has to start again."
        assert not any(item.startswith("act:") for item in run["browser"].events)
    finally:
        _clear()


def test_a_changed_submit_button_does_not_submit(monkeypatch):
    class Renamed(_Desk):
        def __init__(self, url, token):
            super().__init__(url, token)
            self.reads = 0

        def open(self, host, pinned=None):
            self.events.append("open:" + host)
            return "sid-rename"

        def outline(self, sid):
            self.reads += 1
            text = "Send form" if self.reads == 1 else "Delete the account"
            return {
                "title": "Supplier hours",
                "fields": [
                    {"ref": "left", "label": "City", "name": "city", "type": "text"},
                    {"ref": "right", "label": "Callback", "name": "callback", "type": "tel"},
                ],
                "buttons": [{"ref": "send", "text": text, "type": "submit"}],
            }

        def screenshot(self, sid):
            return b"\x89PNG\r\n\x1a\n"

    monkeypatch.setattr(forms, "BrowserClient", Renamed)
    _clear()
    try:
        opened = forms.start(_desk_spec("https://hours-desk.example/supplier-hours"))
        assert opened["status"] == "needs_you"
        run = forms._RUNS[opened["id"]]
        view = forms.answer(
            "biz-mallow-hours",
            opened["id"],
            [{"ref": "left", "value": "Spring"}, {"ref": "right", "value": "5550100"}],
        )
        assert view["status"] == "failed"
        assert view["message"] == "This form has to start again."
        assert not any(item.startswith("act:") for item in run["browser"].events)
    finally:
        _clear()


def test_an_answer_error_sets_a_final_status_before_close():
    _clear()
    try:
        state = {
            "id": "run-answer-hours",
            "business_id": "biz-mallow-hours",
            "status": "needs_you",
            "message": "Betty needs this",
            "fields": [],
            "needs": [{"ref": "shift", "label": "Shift hours"}],
            "screenshot": "",
            "bag": {},
            "sid": "sid-answer",
            "submit_ref": "save-hours",
            "opened_at": time.time(),
            "done_at": 0,
            "host": "hours-desk.example",
            "url": "https://hours-desk.example/supplier-hours",
        }

        class Boom:
            def __init__(self):
                self.seen = None

            def act(self, sid, step, ref, text):
                raise RuntimeError("desk write failed")

            def close(self, sid):
                self.seen = state["status"]

        boom = Boom()
        state["browser"] = boom
        forms._RUNS[state["id"]] = state
        try:
            forms.answer("biz-mallow-hours", state["id"], [{"ref": "shift", "value": "06:30"}])
        except RuntimeError:
            pass
        else:
            raise AssertionError("the desk error was swallowed")
        assert state["status"] == "failed"
        assert state["message"] == "The form fill stopped."
        assert boom.seen == "failed"
    finally:
        _clear()


def test_cost_units_errors_and_one_deadline():
    assert job_milli("mistral-small:24b", {"usage": {"cost": 50, "unit": "milli"}}) == 50
    assert job_milli("mistral-small:24b", {"usage": {"cost": 0.07, "unit": "lcai"}}) == 70
    assert job_milli("mistral-small:24b", {"usage": {"cost": 12, "cost_unit": "thousandths"}}) == 12
    assert job_milli("mistral-small:24b", {"usage": {"cost": 3, "unit": "pebbles"}}) == 50

    def ok(request):
        return httpx.Response(200, json={
            "id": "job-mallow-1",
            "choices": [{"message": {"content": "{\"note\":\"Mallow invoice MV-88\"}"}}],
            "usage": {"cost": 0.07, "unit": "lcai"},
        })

    pinned = Lightchain(
        "https://hours-light.example", "desk-key", {"chat": "mistral-small:24b"},
        timeout=30, transport=httpx.MockTransport(ok),
    )
    answered = pinned.chat("chat", [{"role": "user", "content": "match the mallow row"}])
    assert answered["cost_milli"] == 70
    assert answered["parsed"]["note"] == "Mallow invoice MV-88"
    assert answered["job_id"] == "job-mallow-1"

    def listed(_request):
        return httpx.Response(200, json=["mallow", "rows"])

    listed_client = Lightchain(
        "https://hours-light.example", "desk-key", {"chat": "mistral-small:24b"},
        timeout=30, transport=httpx.MockTransport(listed),
    )
    try:
        listed_client.chat("chat", [{"role": "user", "content": "list the shift rows"}])
    except LightchainError as exc:
        assert "not JSON" in exc.message
        assert exc.dropped is False
    else:
        raise AssertionError("a list body was treated as a chat object")

    def connect(_request):
        raise httpx.ConnectError("hours desk refused")

    connector = Lightchain(
        "https://hours-light.example", "desk-key", {"chat": "mistral-small:24b"},
        timeout=30, transport=httpx.MockTransport(connect),
    )
    try:
        connector.models_list()
    except LightchainError as exc:
        assert exc.dropped is True
        assert "slow" in exc.message
        assert isinstance(exc.__cause__, httpx.ConnectError)
    else:
        raise AssertionError("ConnectError left models_list")

    calls = []
    clock = {"now": 5000.0}

    def slow(request):
        calls.append(json.loads(request.content)["model"])
        clock["now"] = 5300.0
        raise httpx.TimeoutException("slow")

    raced = Lightchain(
        "https://hours-light.example", "desk-key", {"chat": "auto"},
        timeout=300, transport=httpx.MockTransport(slow),
    )
    raced.now = lambda: clock["now"]
    try:
        raced.chat("chat", [{"role": "user", "content": "hours for mallow"}])
    except LightchainError as exc:
        assert exc.dropped is True
        assert "slow" in exc.message
    else:
        raise AssertionError("the second model ran after the deadline")
    assert calls == ["gemma4:26b"]


def test_a_restart_fails_a_queued_job_that_held_no_quota(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path / "hours", mode="demo", owner="")
    db = client.app.state.box.db
    made = db.create_ai_job("biz-mallow-hours", "ask")
    before = db.job_total("2026-12-20")
    row = db._one("SELECT status, quota_open FROM ai_jobs WHERE id=?", (made["id"],))
    assert row["status"] == "queued"
    assert int(row["quota_open"]) == 0
    db.release_open_ai_jobs()
    done = db._one("SELECT status, quota_open, result_json FROM ai_jobs WHERE id=?", (made["id"],))
    assert done["status"] == "failed"
    assert int(done["quota_open"]) == 0
    assert json.loads(done["result_json"])["text"] == "Interrupted. Nothing was answered."
    assert db.job_total("2026-12-20") == before


def test_gate_scrolls_and_screenshots_are_escaped():
    css = (ROOT / "static/css/app.css").read_text(encoding="utf-8")
    start = css.find("\n.gate {")
    assert start >= 0
    block = css[start:css.find("}", start)]
    assert "overflow: auto" in block
    assert "overflow: hidden" not in block
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    assert 'src="data:image/png;base64,${esc(' in view
    assert 'src="data:image/png;base64,${run.screenshot}' not in view
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    assert "That file has no logins." in app
    assert "That file has no events." in app
    assert "records could not be opened." in app
    assert "No suggestion came back." in app
    help_text = (ROOT / "static/help/help.md").read_text(encoding="utf-8")
    assert SENTENCE in help_text
    assert "Add an Approver" in help_text


def test_file_clicks_wait_and_tab_sentence(tmp_path):
    for name in (
        "actions.js", "aijob.js", "app.js", "view.js", "reconcile.js", "settings-tabs.js",
    ):
        subprocess.run([NODE, "--check", str(ROOT / "static/js" / name)], check=True)  # noqa: S603  argument list is written here; the shell is not used
    folder = tmp_path / "js"
    copy_imports(folder, "actions.js", "aijob.js", "settings-tabs.js", "calendar.js", "login-import.js")
    source = (ROOT / "static/js/actions.js").read_text(encoding="utf-8")
    assert "failopen.js?v=" in source
    assert (folder / "actions.js").read_text(encoding="utf-8") == strip_build(source)
    script = folder / "br-check.mjs"
    script.write_text(_NODE, encoding="utf-8")
    env = os.environ.copy()
    env["HELP_FILE"] = str(ROOT / "static/help/help.md")
    env["CSS_FILE"] = str(ROOT / "static/css/app.css")
    if PLAYWRIGHT.is_file():
        env["PLAYWRIGHT_ENTRY"] = str(PLAYWRIGHT)
    proc = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        [NODE, str(script)],
        cwd=folder,
        env=env,
        text=True,
        capture_output=True,
        timeout=90,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + "\n" + proc.stderr
    line = next(item for item in proc.stdout.splitlines() if item.startswith("BR_RESULT "))
    result = json.loads(line[len("BR_RESULT "):])
    assert result["unit"] == "ok"
    if result["picker"] == "not-run":
        assert result["pickerReason"]
    else:
        assert result["picker"] == "opened"
        assert result["files"] == [
            "backup-file", "cal-ics-file", "setup-vendor-file", "contact-file", "policy-file",
        ]
        assert result["gate"] == "scrolled"


_NODE = r"""
import { createRequire } from "module";
import { createServer } from "http";
import { readFileSync, writeFileSync } from "fs";

const require = createRequire(import.meta.url);
const listeners = { click: [], submit: [], change: [], input: [] };
globalThis.document = {
  addEventListener(type, fn) {
    (listeners[type] ||= []).push(fn);
  },
};

const { registerActions } = await import("./actions.js");
const { pollAiJob } = await import("./aijob.js");
const { settingsTabSentence } = await import("./settings-tabs.js");
const { parseIcs } = await import("./calendar.js");
const { parseLoginCsv } = await import("./login-import.js");

const ran = [];
registerActions({
  "backup-file": () => ran.push("backup-file"),
  "save-hours": () => ran.push("save-hours"),
  "note-hours": () => ran.push("note-hours"),
});

function nodeFor(tag, type, action) {
  const node = {
    tagName: tag,
    type: type || "",
    dataset: { action },
    closest(sel) {
      return sel === "[data-action]" ? node : null;
    },
  };
  return node;
}

function fire(type, node) {
  let prevented = false;
  const event = {
    type,
    target: node,
    submitter: null,
    preventDefault() { prevented = true; },
  };
  for (const fn of listeners[type] || []) fn(event);
  return prevented;
}

const file = nodeFor("INPUT", "file", "backup-file");
if (fire("click", file) !== false || ran.length !== 0) throw new Error("file click ran or cancelled the picker");
if (fire("change", file) !== false || ran.at(-1) !== "backup-file") throw new Error("file change did not run");
const button = nodeFor("BUTTON", "button", "save-hours");
if (fire("click", button) !== true || ran.at(-1) !== "save-hours") throw new Error("button click");
const link = nodeFor("A", "", "save-hours");
if (fire("click", link) !== true) throw new Error("link click");
const note = nodeFor("INPUT", "text", "note-hours");
const beforeNote = ran.length;
if (fire("click", note) !== false || ran.length !== beforeNote) throw new Error("text input click");
if (fire("change", note) !== false || ran.at(-1) !== "note-hours") throw new Error("text input change");
const form = nodeFor("FORM", "", "save-hours");
if (fire("submit", form) !== true) throw new Error("submit");

const realWait = globalThis.setTimeout;
globalThis.setTimeout = (fn) => realWait(fn, 0);
const control = { cancelled: true };
let cancelCalls = 0;
const cancelled = await pollAiJob("mv-88", async () => { cancelCalls += 1; return { status: "done", result: { text: "no" } }; }, null, control);
if (!cancelled.cancelled || cancelled.text !== "Cancelled." || cancelCalls !== 0) throw new Error("cancel");

let now = 10000;
const realNow = Date.now;
Date.now = () => now;
let hits = 0;
const timed = await pollAiJob("mv-88", async () => {
  hits += 1;
  now += 90000;
  return { status: "running" };
});
Date.now = realNow;
if (!timed.dropped || timed.text !== "The AI job did not finish." || hits !== 1) throw new Error("timeout " + JSON.stringify(timed));

let tries = 0;
const answered = await pollAiJob("mv-88", async () => {
  tries += 1;
  if (tries < 2) throw new Error("network down");
  return { status: "done", result: { ok: true, text: "Mallow invoice MV-88" } };
});
globalThis.setTimeout = realWait;
if (answered.text !== "Mallow invoice MV-88" || tries !== 2) throw new Error("retry");

const sentence = settingsTabSentence();
if (!sentence.includes("Other AI agents")) throw new Error("tabs");
const help = readFileSync(process.env.HELP_FILE, "utf8");
if (!help.includes(sentence)) throw new Error("help sentence");

const none = parseIcs("BEGIN:VCALENDAR\r\nPRODID:mallow\r\nEND:VCALENDAR\r\n", "America/Chicago");
if (none.length !== 0) throw new Error("empty ics");
const broken = parseIcs("this is not a calendar\nBEGIN:VTODO\nSUMMARY:nope\nEND:VTODO\n", "UTC");
if (broken.length !== 0) throw new Error("broken ics");
const parsed = parseLoginCsv("nickname\njust-a-word\n");
const noLogins = !parsed.rows.length && (!parsed.needsColumns || (parsed.headers || []).length < 2);
if (!noLogins) throw new Error("login " + JSON.stringify(parsed));

const result = { unit: "ok", picker: "not-run", pickerReason: "", files: [], gate: "not-run" };
let chromium = null;
if (process.env.PLAYWRIGHT_ENTRY) {
  try {
    chromium = require(process.env.PLAYWRIGHT_ENTRY).chromium;
  } catch (error) {
    result.pickerReason = String(error && error.message || error).slice(0, 180);
  }
} else {
  result.pickerReason = "playwright module is not on this machine";
}

if (chromium) {
  const ids = ["backup-file", "cal-ics-file", "setup-vendor-file", "contact-file", "policy-file"];
  const html = `<!doctype html><meta charset="utf-8"><style>input{display:block;width:240px;height:32px;margin:8px}</style>
${ids.map((id) => `<input id="${id}" type="file" data-action="${id}">`).join("")}
<script type="module">
import { registerActions } from "./actions.js";
const seen = [];
document.addEventListener("click", (event) => { window.__lastPrevented = event.defaultPrevented; });
registerActions({
  "backup-file": (el) => seen.push(["backup-file", el.files && el.files[0] ? el.files[0].name : ""]),
  "cal-ics-file": (el) => seen.push(["cal-ics-file", el.files && el.files[0] ? el.files[0].name : ""]),
  "setup-vendor-file": (el) => seen.push(["setup-vendor-file", el.files && el.files[0] ? el.files[0].name : ""]),
  "contact-file": (el) => seen.push(["contact-file", el.files && el.files[0] ? el.files[0].name : ""]),
  "policy-file": (el) => seen.push(["policy-file", el.files && el.files[0] ? el.files[0].name : ""]),
});
window.__seen = seen;
window.__ready = true;
</script>`;
  writeFileSync("picker.html", html);
  for (const id of ids) writeFileSync(id + ".txt", "mallow hours " + id + "\n");
  let browser = null;
  try {
    browser = await chromium.launch({ headless: true, args: ["--no-sandbox"] });
  } catch (error) {
    result.picker = "not-run";
    result.pickerReason = String(error && error.message || error).slice(0, 180);
  }
  if (browser) {
    const server = createServer((req, res) => {
      const name = (req.url || "/").split("?")[0];
      const file = name === "/" ? "picker.html" : name.replace(/^[/]+/, "");
      if (file.includes("..")) { res.statusCode = 404; res.end(""); return; }
      let body;
      try {
        body = file === "app.css" ? readFileSync(process.env.CSS_FILE) : readFileSync(file);
      } catch (error) {
        res.statusCode = 404;
        res.end("");
        return;
      }
      const type = file.endsWith(".js") ? "text/javascript" : file.endsWith(".css") ? "text/css" : "text/html";
      res.setHeader("content-type", type);
      res.end(body);
    });
    await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
    const port = server.address().port;
    try {
      const page = await browser.newPage({ viewport: { width: 1280, height: 600 } });
      const errors = [];
      page.on("pageerror", (error) => errors.push(String(error)));
      await page.goto("http://127.0.0.1:" + port + "/");
      try {
        await page.waitForFunction(() => window.__ready === true, null, { timeout: 5000 });
      } catch (error) {
        throw new Error(String(error && error.message || error) + " " + errors.join(" | "));
      }
      const opened = [];
      for (const id of ids) {
        const chooserPromise = page.waitForEvent("filechooser", { timeout: 4000 });
        await page.locator("#" + id).click({ timeout: 4000 });
        const chooser = await chooserPromise;
        const mid = await page.evaluate(() => ({ prevented: window.__lastPrevented, seen: window.__seen.length }));
        if (mid.prevented !== false || mid.seen !== opened.length) throw new Error("click cancelled " + id);
        await chooser.setFiles(id + ".txt");
        opened.push(id);
        const after = await page.evaluate(() => window.__seen.map((row) => row[0] + ":" + row[1]));
        if (after.at(-1) !== id + ":" + id + ".txt") throw new Error("file not picked " + id + " " + after.join(","));
      }
      result.picker = "opened";
      result.files = opened;
      result.pickerReason = "";
      writeFileSync("gate.html", `<!doctype html><html><head><meta charset="utf-8"><link rel="stylesheet" href="/app.css"><style>html{font-size:150%}</style></head><body><div class="gate"><h1>Hours desk</h1><p>Supplier hours for the week.</p><div style="height:640px"></div><button id="enter" type="button" class="btn">Open the hours desk</button></div></body></html>`);
      const gate = await browser.newPage({ viewport: { width: 1280, height: 600 } });
      await gate.goto("http://127.0.0.1:" + port + "/gate.html");
      const before = await gate.locator("#enter").boundingBox();
      if (!before || before.y < 600) throw new Error("gate button was not below the short window");
      await gate.locator("#enter").scrollIntoViewIfNeeded();
      const after = await gate.locator("#enter").boundingBox();
      if (!after || after.y < 0 || after.y + after.height > 600) throw new Error("gate button stayed cut off");
      const overflow = await gate.locator(".gate").evaluate((el) => getComputedStyle(el).overflowY);
      if (overflow === "hidden") throw new Error("gate overflow hidden");
      result.gate = "scrolled";
    } finally {
      await browser.close();
      await new Promise((resolve) => server.close(resolve));
    }
  }
}

console.log("BR_RESULT " + JSON.stringify(result));
"""
