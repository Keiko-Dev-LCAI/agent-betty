"""A server failure stays on screen, and one click sends one record."""

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "static" / "js"
SENTENCE = "Betty's server had a problem. Nothing was saved. Try again in a minute."
STAMP = "Apr 2, 3:08 PM"
CONTACT = "Rowan Hale"
VENDOR = "Cedar Mill Supply"
POLICY = "Front desk hours"

PLAIN = r"""
import { pathToFileURL } from "url";
const mod = await import(pathToFileURL(process.env.FAILOPEN).href);
const html = "<html><head><title>503 Service Unavailable</title></head><body>Service Unavailable</body></html>";
const raw = mod.plainProblem(500, { detail: "Internal Server Error" });
if (!raw || raw.message !== process.env.SENTENCE) throw new Error("sentence");
if (raw.detail !== "Internal Server Error") throw new Error("detail");
if (raw.message.includes("Internal Server Error")) throw new Error("raw in sentence");
const page = mod.plainProblem(503, { detail: html });
if (page.message !== process.env.SENTENCE) throw new Error("503 sentence");
if (!page.detail.includes("503")) throw new Error("503 detail");
if (page.message.includes("503")) throw new Error("html in sentence");
for (const code of [200, 400, 401, 403, 404, 409, 422]) {
  if (mod.plainProblem(code, { detail: "nope" }) !== null) throw new Error("status " + code);
}
const down = mod.plainProblem(0, { detail: "The app couldn't reach its server." });
if (!down || down.message !== process.env.SENTENCE) throw new Error("network");
if (mod.connectScreen(1000) !== "connecting") throw new Error("connecting");
if (mod.connectScreen(29999) !== "connecting") throw new Error("still connecting");
if (mod.connectScreen(40000) !== "offline") throw new Error("40s");
if (mod.connectScreen(mod.CONNECT_GIVE_UP_MS) !== "offline") throw new Error("give up");
if (mod.BUSY_SIGN_MS !== 300) throw new Error("busy wait");
const line = mod.refreshLine(process.env.STAMP);
if (line !== "Could not refresh. Showing data from " + process.env.STAMP + ".") throw new Error(line);
if (!mod.refreshLine("").includes("the last open")) throw new Error("empty stamp");
const first = { dataset: { action: "save-contact", group: "employee" }, form: { id: "contact-form" } };
const again = { dataset: { action: "save-contact", group: "employee" }, form: { id: "contact-form" } };
const idA = mod.clientRecordId(first, "contact", "");
const idB = mod.clientRecordId(again, "contact", "");
if (!idA || idA !== idB) throw new Error("fresh id " + idA + " " + idB);
const kept = mod.clientRecordId(again, "contact", "c-rowan");
if (kept !== "c-rowan") throw new Error("existing");
mod.releaseFreshId(first, "contact");
const third = { dataset: { action: "save-contact", group: "employee" }, form: { id: "contact-form" } };
const idC = mod.clientRecordId(third, "contact", "");
if (idC === idA) throw new Error("released id reused");
process.stdout.write("ok");
"""

REFRESH = r"""
import { pathToFileURL } from "url";
function memory() {
  const data = new Map();
  return {
    getItem: (key) => (data.has(key) ? data.get(key) : null),
    setItem: (key, value) => data.set(key, String(value)),
    removeItem: (key) => data.delete(key),
  };
}
globalThis.localStorage = memory();
globalThis.sessionStorage = memory();
const html = "<html><head><title>503 Service Unavailable</title></head><body>Service Unavailable</body></html>";
let next = { status: 200, text: "{}" };
globalThis.fetch = async () => ({
  ok: next.status >= 200 && next.status < 300,
  status: next.status,
  headers: { get: () => null },
  text: async () => next.text,
});
const api = await import(pathToFileURL(process.env.API_FILE).href);
const fail = await import(pathToFileURL(process.env.FAILOPEN).href);
api.setRefreshGood(process.env.STAMP);
next = { status: 503, text: html };
const records = await api.api("/api/records?after_seq=4");
if (records.status !== 503) throw new Error("status");
if (!String(records.data.detail).includes("503")) throw new Error("html detail");
if (!api.refreshIsFailed()) throw new Error("flag");
if (api.refreshBannerStamp() !== process.env.STAMP) throw new Error("stamp");
const line = fail.refreshLine(api.refreshBannerStamp());
if (!line.includes(process.env.STAMP) || line.includes("503") || line.includes("<html")) throw new Error(line);
const problem = fail.plainProblem(records.status, records.data);
if (problem.message.includes("503") || problem.message !== process.env.SENTENCE) throw new Error("banner sentence");
next = { status: 200, text: '{"seq":5}' };
await api.api("/api/records?after_seq=4");
if (api.refreshIsFailed()) throw new Error("cleared");
next = { status: 500, text: '{"detail":"Internal Server Error"}' };
const saved = await api.api("/api/records", { method: "POST", body: { id: "v-cedar-mill", name: process.env.VENDOR } });
if (saved.status !== 500) throw new Error("post");
if (api.refreshIsFailed()) throw new Error("post flagged a refresh");
const vendor = fail.plainProblem(saved.status, saved.data);
if (vendor.message !== process.env.SENTENCE) throw new Error("vendor sentence");
if (vendor.detail !== "Internal Server Error") throw new Error("vendor detail");
if (vendor.message.includes(process.env.VENDOR)) throw new Error("vendor name in the sentence");
next = { status: 503, text: html };
await api.api("/api/desk/changes?since=2026-04-02T15:08:00Z");
if (!api.refreshIsFailed()) throw new Error("desk");
if (api.refreshBannerStamp() !== process.env.STAMP) throw new Error("desk stamp");
next = { status: 500, text: "nope" };
await api.api("/api/health");
if (!api.refreshIsFailed()) throw new Error("health cleared the desk failure");
process.stdout.write("ok");
"""

CLICK = r"""
import { pathToFileURL } from "url";
const listeners = { click: [], submit: [], change: [], input: [] };
const nodes = [];
const byAction = new Map();
globalThis.document = {
  documentElement: { dataset: {} },
  body: {
    appendChild(node) { nodes.push(node); return node; },
  },
  addEventListener(type, fn) { (listeners[type] ||= []).push(fn); },
  createElement() {
    return {
      id: "",
      textContent: "",
      setAttribute() {},
      remove() {
        const at = nodes.indexOf(this);
        if (at >= 0) nodes.splice(at, 1);
      },
    };
  },
  getElementById(id) { return nodes.find((node) => node.id === id) || null; },
  querySelector(sel) {
    const found = /data-action="([^"]+)"/.exec(String(sel || ""));
    return found ? (byAction.get(found[1]) || null) : null;
  },
};
globalThis.CSS = { escape: (value) => String(value) };
const { registerActions } = await import(pathToFileURL(process.env.ACTIONS_FILE).href);
const { clientRecordId } = await import(pathToFileURL(process.env.FAILOPEN).href);

function button(action, group) {
  const el = {
    tagName: "BUTTON",
    type: "button",
    disabled: false,
    dataset: { action, group: group || "", id: "" },
    form: { id: action + "-form" },
    closest(sel) { return sel === "[data-action]" ? this : null; },
    setAttribute(name, value) { this[name] = value; },
    removeAttribute(name) { delete this[name]; },
  };
  byAction.set(action, el);
  return el;
}
function fire(node) {
  const event = { type: "click", target: node, submitter: null, preventDefault() {} };
  for (const fn of listeners.click || []) fn(event);
}

const ids = [];
let release;
const gate = new Promise((resolve) => { release = resolve; });
let policyCalls = 0;
let policyRelease;
const policyGate = new Promise((resolve) => { policyRelease = resolve; });
registerActions({
  "save-contact": async (el) => {
    ids.push(clientRecordId(el, "contact", el.dataset.id || "") + ":" + process.env.CONTACT);
    await gate;
  },
  "save-policy": async () => {
    policyCalls += 1;
    if (process.env.POLICY !== "Front desk hours") throw new Error("policy title");
    await policyGate;
  },
});

const contact = button("save-contact", "employee");
fire(contact);
fire(contact);
fire(contact);
if (ids.length !== 1 || !ids[0].endsWith(":" + process.env.CONTACT)) throw new Error("clicks " + ids.join(","));
if (!contact.disabled) throw new Error("contact enabled");
if (contact["aria-busy"] !== "true") throw new Error("contact aria");
const policy = button("save-policy");
fire(policy);
fire(policy);
fire(policy);
if (policyCalls !== 1) throw new Error("policy " + policyCalls);
if (!policy.disabled) throw new Error("policy enabled");
await new Promise((resolve) => setTimeout(resolve, 350));
const sign = nodes.find((node) => node.id === "action-busy");
if (!sign || sign.textContent !== "Working…") throw new Error("sign");
release();
policyRelease();
await new Promise((resolve) => setTimeout(resolve, 0));
if (contact.disabled || policy.disabled) throw new Error("still busy");
if (nodes.some((node) => node.id === "action-busy")) throw new Error("sign stayed");
process.stdout.write("ok");
"""


def _run(script, extra):
    env = {**os.environ, "SENTENCE": SENTENCE, "STAMP": STAMP, **extra}
    ran = subprocess.run(  # noqa: S603
        ["node", "--input-type=module", "-e", script],  # noqa: S607
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"


def _body(text, name):
    marker = f"async function {name}("
    start = text.index(marker)
    rest = text[start:]
    end = len(rest)
    for needle in ("\nasync function ", "\nfunction ", "\nexport async function ", "\nexport function "):
        at = rest.find(needle, 1)
        if at != -1:
            end = min(end, at)
    return rest[:end]


def test_a_server_failure_uses_one_sentence():
    _run(PLAIN, {"FAILOPEN": str(JS / "failopen.js")})


def test_a_failed_refresh_keeps_the_last_good_time():
    _run(REFRESH, {"FAILOPEN": str(JS / "failopen.js"), "API_FILE": str(JS / "api.js"), "VENDOR": VENDOR})


def test_one_click_sends_once_and_shows_a_busy_sign():
    _run(CLICK, {
        "FAILOPEN": str(JS / "failopen.js"),
        "ACTIONS_FILE": str(JS / "actions.js"),
        "CONTACT": CONTACT,
        "POLICY": POLICY,
    })


def test_the_screens_wire_the_failure_and_the_one_click():
    app = (JS / "app.js").read_text(encoding="utf-8")
    view = (JS / "view.js").read_text(encoding="utf-8")
    actions = (JS / "actions.js").read_text(encoding="utf-8")
    api = (JS / "api.js").read_text(encoding="utf-8")
    assert "failopen.js?v=" in app
    assert "failopen.js?v=" in actions
    call = _body(app, "call")
    assert call.index("detail === \"removed\"") < call.index("plainProblem(")
    assert call.index("plainProblem(") < call.index("The request failed.")
    assert "console.error(problem.detail)" in call
    assert "error.serverProblem = true" in call
    opened = _body(app, "openSession")
    assert "CONNECT_GIVE_UP_MS" in opened
    assert "connectScreen(CONNECT_GIVE_UP_MS)" in opened
    boot = _body(app, "bootSession")
    assert "await openSession()" in boot
    assert "await resume()" not in boot
    assert 'liveRefresh().catch(() => {})' not in app
    assert "showRefreshProblem" in _body(app, "liveRefresh")
    for name in ("saveContact", "saveNote", "saveCalendar", "savePolicy"):
        body = _body(app, name)
        assert "clientRecordId(" in body
        assert "Date.now()" not in body
    assert '"try-again": tryAgain' in app
    assert "if (s.connecting) return connectingPage(s);" in view
    assert view.index("if (s.connecting)") < view.index('s.screen === "offline"')
    assert "<h1>Connecting…</h1>" in view
    assert 'data-action="try-again">Try again</button>' in view
    assert 'data-refresh-problem' in view
    assert "Could not refresh. Showing data from" not in view
    assert "BUSY_SIGN_MS" in actions
    assert 'sign.textContent = "Working…"' in actions
    assert 'el.dataset.busy === "1"' in actions
    assert 'bare === "/api/records"' in api
    assert "refreshFailed = true" in api
