"""Log off stays on the landing page. A lock drops plaintext. Stay issues a new token."""

import base64
import time
from pathlib import Path

from tests.bzutil import call_js, js_dir
from tests.test_api import _agree_and_pin, _fresh, _sign_in

ROOT = Path(__file__).resolve().parents[1]
SECRET = "kQ7#wren-lamp"


def _token_exp(token):
    payload = token.split(".", 1)[0]
    pad = "=" * (-len(payload) % 4)
    raw = base64.urlsafe_b64decode(payload + pad).decode()
    return int(raw.split("|")[2])


def test_log_off_stays_landing_and_a_lock_drops_the_password(tmp_path):
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    lost = app[app.index("bindAuthLost"):app.index("const prefs = loadSheetPrefs")]
    removed = app[app.index('detail === "removed"'):app.index("const problem = plainProblem")]
    removal = app[app.index("async function removeComputer"):app.index("function submitPin")]
    signed_off = app[app.index("export async function logOff"):app.index("async function removeComputer")]
    locked = app[app.index("export async function lockScreen"):app.index("let deskSnap")]
    unlock = app[app.index("async function unlock"):app.index("async function openDesk")]
    assert "wipeSession" in lost
    assert "wipeSession" in removed
    assert "wipeSession" in removal
    assert "wipeSession" in signed_off
    assert "wipeSession" in locked
    assert "await openDesk()" in unlock
    assert 'setToken(saved.token, !!saved.stay)' in app

    folder = js_dir(tmp_path)
    script = r"""
const memory = () => {
  const data = new Map();
  return {
    getItem: (key) => (data.has(key) ? data.get(key) : null),
    setItem: (key, value) => data.set(key, String(value)),
    removeItem: (key) => data.delete(key),
    clear: () => data.clear(),
    key: (index) => [...data.keys()][index] ?? null,
    get length() { return data.size; },
  };
};
const disk = memory();
const tab = memory();
globalThis.localStorage = disk;
globalThis.sessionStorage = tab;
const page = {
  innerHTML: "",
  dataset: {},
  classList: { add() {}, remove() {} },
  style: {},
  querySelector() { return null; },
  querySelectorAll() { return []; },
  addEventListener() {},
  setAttribute() {},
  prepend() {},
  focus() {},
};
const listeners = [];
globalThis.document = {
  getElementById: (id) => (id === "app" ? page : null),
  activeElement: null,
  documentElement: { dataset: {} },
  body: null,
  createElement: () => page,
  querySelector: () => null,
  querySelectorAll: () => [],
  addEventListener(type, fn) { listeners.push({ type, fn }); },
};
const windowListeners = [];
globalThis.location = { hash: "" };
globalThis.window = {
  addEventListener(type, fn) { windowListeners.push({ type, fn }); },
  removeEventListener() {},
  speechSynthesis: { cancel() {} },
  location: globalThis.location,
};
globalThis.matchMedia = () => ({ matches: false });
globalThis.CSS = { escape: (value) => String(value) };
globalThis.requestAnimationFrame = () => 0;
const pending = [];
let seq = 1;
globalThis.setTimeout = (fn, ms) => {
  const id = seq++;
  pending.push({ id, fn, ms: Number(ms) || 0, kind: "t" });
  return id;
};
globalThis.clearTimeout = (id) => {
  const index = pending.findIndex((row) => row.id === id);
  if (index >= 0) pending.splice(index, 1);
};
globalThis.setInterval = (fn, ms) => {
  const id = seq++;
  pending.push({ id, fn, ms: Number(ms) || 0, kind: "i" });
  return id;
};
globalThis.clearInterval = (id) => {
  const index = pending.findIndex((row) => row.id === id);
  if (index >= 0) pending.splice(index, 1);
};
let lockPosts = 0;
globalThis.fetch = async (path) => {
  const url = String(path);
  const stayOn = lockPosts === 0;
  if (url.includes("/api/settings/lock")) {
    lockPosts += 1;
    const token = stayOn ? "stay-token-fp" : "tab-token-fp";
    const body = {
      ok: true,
      idle_minutes: 5,
      idle_max: 60,
      stay: stayOn,
      session_exp: stayOn ? 1893456000 : 1890000000,
      token,
    };
    return { ok: true, status: 200, headers: { get() { return null; } }, text: async () => JSON.stringify(body) };
  }
  return {
    ok: true,
    status: 200,
    headers: { get() { return null; } },
    text: async () => JSON.stringify({ mode: "self-hosted", idle_minutes: 5, stay_hours: 36 }),
  };
};
globalThis.FormData = class {
  constructor(form) { this.form = form; }
  get(name) {
    const value = this.form && this.form.values ? this.form.values[name] : null;
    return value == null ? null : String(value);
  }
};
const { lockScreen, logOff, sessionState, officeFileCache, start } = await import("./app.js");
const { setToken, getToken } = await import("./api.js");
await start();
sessionState.screen = "app";
sessionState.me = { effective_role: "approver", idle_minutes: 5, idle_max: 60, stay: false };
const button = {
  tagName: "BUTTON",
  type: "submit",
  dataset: { action: "save-lock" },
  form: { values: { idle_minutes: "5", stay: "on" }, checkValidity() { return true; } },
  setAttribute() {},
  disabled: false,
};
const submit = {
  type: "submit",
  target: button,
  submitter: button,
  preventDefault() {},
  stopPropagation() {},
};
const handler = listeners.find((row) => row.type === "submit");
if (!handler) throw new Error("no submit");
await handler.fn(submit);
if (disk.getItem("ab.stay") !== "1") throw new Error("stay off");
if (disk.getItem("ab.token") !== "stay-token-fp") throw new Error("token not kept");
if (tab.getItem("ab.token")) throw new Error("stay token in the tab");
tab.clear();
const reopened = disk.getItem("ab.stay") === "1" ? disk.getItem("ab.token") : (tab.getItem("ab.token") || "");
if (reopened !== "stay-token-fp") throw new Error("signed out on reopen");
button.form.values.stay = "";
await handler.fn(submit);
if (disk.getItem("ab.token") || disk.getItem("ab.stay")) throw new Error("stay left on disk");
if (tab.getItem("ab.token") !== "tab-token-fp") throw new Error("token left the tab");

const secret = process.env.FP_SECRET;
const login = { id: "v1", password: secret };
const ask = { text: secret };
const message = { id: "m1", text: secret };
const bank = { note: secret };
const imported = { password: secret };
const sheet = { cells: [secret] };
sessionState.screen = "app";
sessionState.docs.logins = [login];
sessionState.askHistory = [ask];
sessionState.messages = [message];
sessionState.reconcileWork = { rows: [bank] };
sessionState.loginImport = { rows: [imported] };
officeFileCache.set("vendors.xlsx", { sheets: [sheet] });
page.innerHTML = secret;
setToken("desk-token", false);
for (const row of windowListeners) if (row.type === "pointerdown") row.fn({ button: 0, target: null });
if (!pending.some((row) => row.kind === "t" && row.ms >= 5 * 60 * 1000)) throw new Error("idle was not armed");
await logOff();
if (sessionState.screen !== "landing") throw new Error("left landing");
if (pending.some((row) => row.kind === "t" && row.ms >= 5 * 60 * 1000)) throw new Error("idle still armed");
if (pending.some((row) => row.kind === "i")) throw new Error("poll still armed");
for (const row of pending.filter((item) => item.kind === "t" && item.ms >= 5 * 60 * 1000)) row.fn();
if (sessionState.screen !== "landing") throw new Error("pin screen");
if (String(page.innerHTML).includes("Enter your login PIN")) throw new Error("pin sentence");
if (String(page.innerHTML).includes(secret)) throw new Error("password on the page");
if (login.password || ask.text || message.text || bank.note || imported.password || sheet.cells[0]) throw new Error("password stayed after log off");

login.password = secret;
ask.text = secret;
message.text = secret;
bank.note = secret;
imported.password = secret;
sheet.cells[0] = secret;
sessionState.screen = "app";
sessionState.docs.logins = [login];
sessionState.askHistory = [ask];
sessionState.messages = [message];
sessionState.reconcileWork = { rows: [bank] };
sessionState.loginImport = { rows: [imported] };
officeFileCache.set("vendors.xlsx", { sheets: [sheet] });
page.innerHTML = secret;
setToken("desk-token", false);
await lockScreen("the screen locked");
const heap = JSON.stringify({ state: sessionState, office: [...officeFileCache.entries()], page: page.innerHTML });
if (login.password) throw new Error("password stayed on the login");
if (ask.text || message.text || bank.note || imported.password || sheet.cells[0]) throw new Error("password stayed");
if (heap.includes(secret)) throw new Error("password in the heap");
if (sessionState.screen !== "lock") throw new Error("not locked");
if (getToken() !== "desk-token") throw new Error("lock dropped the session");
process.stdout.write("ok");
"""
    ran = call_js(folder, script, {"FP_SECRET": SECRET}, timeout=60)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"


def test_changing_stay_issues_a_token_for_that_expiry(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, SESSION_HOURS="3", STAY_HOURS="36", STAY_CAP_DAYS="7")
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    turned = client.post("/api/settings/lock", headers=headers, json={"idle_minutes": 5, "stay": True})
    assert turned.status_code == 200, turned.text
    body = turned.json()
    assert body["stay"] is True
    assert body["token"]
    assert _token_exp(body["token"]) == body["session_exp"]
    assert 36 * 3600 - 30 < body["session_exp"] - time.time() < 36 * 3600 + 30
    assert client.get("/api/me", headers=headers).status_code == 401
    fresh = {"Authorization": "Bearer " + body["token"]}
    assert client.get("/api/me", headers=fresh).status_code == 200

    off = client.post("/api/settings/lock", headers=fresh, json={"idle_minutes": 5, "stay": False})
    assert off.status_code == 200, off.text
    gone = off.json()
    assert gone["stay"] is False
    assert gone["token"]
    assert gone["token"] != body["token"]
    assert _token_exp(gone["token"]) == gone["session_exp"]
    assert 3 * 3600 - 30 < gone["session_exp"] - time.time() < 3 * 3600 + 30
    assert client.get("/api/me", headers=fresh).status_code == 401
    tab = {"Authorization": "Bearer " + gone["token"]}
    assert client.get("/api/me", headers=tab).status_code == 200
    same = client.post("/api/settings/lock", headers=tab, json={"idle_minutes": 5, "stay": False})
    assert same.status_code == 200, same.text
    assert "token" not in same.json()
    assert client.get("/api/me", headers=tab).status_code == 200
    client.close()
