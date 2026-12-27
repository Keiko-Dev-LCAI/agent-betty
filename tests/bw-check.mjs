import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { pathToFileURL } from "node:url";

const mode = process.argv[2];
const root = process.argv[3];
const build = fs.readFileSync(path.join(root, "build.txt"), "utf8").trim();

function check(cond, message) {
  if (!cond) throw new Error(message);
}

function memory() {
  const map = new Map();
  return {
    getItem: (key) => (map.has(key) ? map.get(key) : null),
    setItem: (key, value) => map.set(key, String(value)),
    removeItem: (key) => map.delete(key),
    key: (index) => [...map.keys()][index] ?? null,
    get length() { return map.size; },
  };
}

const HISTORY = [
  { role: "you", text: "What did Cedar Malt invoice in March?" },
  { role: "betty", text: "Cedar Malt invoice CM-44 is $64.00." },
  { role: "you", text: "Which bill is still open for Wren Ledger?" },
  { role: "betty", text: "Wren Ledger WL-19 is still open." },
];

function installBrowser() {
  globalThis.localStorage = memory();
  globalThis.sessionStorage = memory();
  globalThis.document = {
    getElementById: () => null,
    addEventListener: () => {},
    activeElement: null,
    querySelector: () => null,
    querySelectorAll: () => [],
    createElement: () => ({ style: {}, setAttribute() {}, appendChild() {} }),
  };
  if (typeof globalThis.addEventListener !== "function") globalThis.addEventListener = () => {};
  globalThis.window = globalThis;
  globalThis.fetch = async () => {
    throw new TypeError("offline");
  };
}

async function loadApp() {
  const appUrl = pathToFileURL(path.join(root, "static/js/app.js")).href + "?v=" + build;
  const apiUrl = pathToFileURL(path.join(root, "static/js/api.js")).href + "?v=" + build;
  const app = await import(appUrl);
  const api = await import(apiUrl);
  return { app, api };
}

function seedDesk(sessionState, officeFileCache) {
  sessionState.askHistory = HISTORY.map((row) => ({ ...row }));
  sessionState.docs.logins = [{ id: "lg-cedar", username: "cedar", password: "cedar-lock-4419" }];
  sessionState.messages = [{ id: "msg-cedar", text: "Cedar Malt sent the March invoice." }];
  sessionState.team = [{ id: "mem-cedar", wallet: "0x" + "c4".repeat(20) }];
  sessionState.activity = [{ id: "act-cedar", action: "ask" }];
  sessionState.agentBills = [{ id: "bill-cedar", invoice: "CM-44" }];
  sessionState.officeRows = [{ id: "row-cedar", item: "malt" }];
  sessionState.kek = { marker: "open" };
  sessionState.me = { wallet: "0x" + "c4".repeat(20), wrapped_private: "wrap-cedar" };
  officeFileCache.set("cedar-malt.xlsx", { sheets: ["March"] });
  sessionStorage.setItem("ab.ask", JSON.stringify(HISTORY));
  sessionStorage.setItem("ab.stopped", JSON.stringify({ bill: "cm-44", text: "Betty stopped." }));
  sessionStorage.setItem("ab.hold", "cm-44");
  localStorage.setItem("ab.sheet.cols", JSON.stringify(["notes"]));
  localStorage.setItem("ab.voice", "1");
  localStorage.setItem("ab.device", "device-cedar-441");
}

async function sessionCheck() {
  installBrowser();
  const { app, api } = await loadApp();
  const { logOff, lockScreen, start, sessionState, officeFileCache } = app;
  const { api: callApi, getToken, setToken } = api;
  let lockedAgain = false;
  sessionState.idleTimer = setTimeout(() => { lockedAgain = true; }, 40);
  seedDesk(sessionState, officeFileCache);
  setToken("token-cedar-a", false);
  await logOff();
  await new Promise((resolve) => setTimeout(resolve, 70));
  check(lockedAgain === false, "idle timer still fired after log off");
  check(!sessionState.askHistory, "ask history stayed after log off");
  check(!sessionState.docs.logins.length, "saved login stayed after log off");
  check(!sessionState.messages, "messages stayed after log off");
  check(!sessionState.team.length, "team stayed after log off");
  check(!sessionState.activity.length, "activity stayed after log off");
  check(!sessionState.agentBills, "agent bills stayed after log off");
  check(!sessionState.officeRows.length, "office rows stayed after log off");
  check(officeFileCache.size === 0, "office cache stayed after log off");
  check(sessionState.kek === null, "key stayed after log off");
  check(sessionStorage.getItem("ab.ask") === null, "ab.ask stayed after log off");
  check(sessionStorage.getItem("ab.stopped") === null, "ab.stopped stayed after log off");
  check(sessionStorage.getItem("ab.hold") === null, "ab.hold stayed after log off");
  check(sessionStorage.getItem("ab.token") === null, "session token stayed after log off");
  check(localStorage.getItem("ab.token") === null, "stored token stayed after log off");
  check(localStorage.getItem("ab.sheet.cols") === null, "sheet columns stayed after log off");
  check(localStorage.getItem("ab.voice") === "1", "voice setting was cleared");
  check(localStorage.getItem("ab.device") === "device-cedar-441", "device id was cleared");
  check(getToken() === "", "token remained after log off");
  check(sessionState.screen === "landing", "log off did not return to the landing screen");
  sessionState.me = { wallet: "0x" + "d7".repeat(20) };
  check(sessionStorage.getItem("ab.ask") === null, "wallet B still sees A's questions");
  check(!sessionState.askHistory, "wallet B still has A's answers in memory");

  seedDesk(sessionState, officeFileCache);
  setToken("token-cedar-lock", false);
  sessionState.screen = "app";
  await lockScreen("the screen locked");
  check(sessionState.screen === "lock", "lock did not stay on the lock screen");
  check(getToken() === "token-cedar-lock", "lock dropped the sign-in");
  check(sessionStorage.getItem("ab.token") === "token-cedar-lock", "lock dropped the stored sign-in");
  check(sessionState.me.wallet === "0x" + "c4".repeat(20), "lock forgot who is signed in");
  check(sessionState.me.wrapped_private === "wrap-cedar", "lock dropped the wrapped key");
  check(!sessionState.askHistory, "lock kept the questions");
  check(!sessionState.docs.logins.length, "lock kept a saved login");
  check(sessionStorage.getItem("ab.ask") === null, "lock kept ab.ask");
  check(officeFileCache.size === 0, "lock kept the office cache");

  globalThis.fetch = async (url) => {
    const path = String(url);
    if (path === "/api/config") return { ok: false, status: 503, text: async () => "" };
    if (path === "/api/records") return { ok: false, status: 401, text: async () => "{\"detail\":\"Sign in again\"}" };
    return { ok: false, status: 404, text: async () => "" };
  };
  await start();
  seedDesk(sessionState, officeFileCache);
  setToken("token-cedar-lost", false);
  await callApi("/api/records");
  await new Promise((resolve) => setTimeout(resolve, 30));
  check(sessionState.screen === "landing", "a lost sign-in stayed in the app");
  check(sessionState.error === "Sign in again", "a lost sign-in had no message");
  check(getToken() === "", "a lost sign-in kept the token");
  check(!sessionState.askHistory, "a lost sign-in kept the questions");
  check(!sessionState.docs.logins.length, "a lost sign-in kept a saved login");
  check(sessionStorage.getItem("ab.ask") === null, "a lost sign-in kept ab.ask");
  console.log("PASS session");
}

async function shellCheck() {
  const saved = new Map();
  const cacheApi = {
    async put(request, response) {
      saved.set(request.url, response.status);
    },
    async match(request) {
      if (!saved.has(request.url)) return undefined;
      return new Response("cached-shell", { status: 200 });
    },
  };
  const listeners = {};
  let online = true;
  const pages = new Map();
  const origin = "https://desk.wren-ledger.example";
  const sandbox = {
    self: {
      addEventListener(type, fn) {
        listeners[type] = listeners[type] || [];
        listeners[type].push(fn);
      },
      skipWaiting() {},
      clients: { claim() { return Promise.resolve(); } },
      registration: { showNotification() { return Promise.resolve(); } },
    },
    location: { origin },
    caches: {
      open: async () => cacheApi,
      keys: async () => [],
      match: (request) => cacheApi.match(request),
      delete: async () => true,
    },
    fetch: async (request) => {
      const url = typeof request === "string" ? request : request.url;
      if (!online) throw new TypeError("offline");
      const page = pages.get(url);
      if (!page) return new Response("missing", { status: 404 });
      return new Response(page.body, { status: page.status });
    },
    Request,
    Response,
    URL,
  };
  vm.runInNewContext(fs.readFileSync(path.join(root, "static/sw.js"), "utf8"), sandbox);
  const shellUrl = origin + "/js/app.js?v=" + build;
  const brokenShell = origin + "/css/app.css?v=" + build;
  const outside = origin + "/vendors/cedar-malt";
  pages.set(shellUrl, { status: 200, body: "app" });
  pages.set(brokenShell, { status: 500, body: "broken" });
  pages.set(outside, { status: 200, body: "old bills for cedar" });

  function fire(url) {
    let promise;
    const event = {
      request: new Request(url),
      respondWith(value) { promise = value; },
      waitUntil() {},
    };
    for (const fn of listeners.fetch || []) fn(event);
    return promise;
  }

  const shell = await fire(shellUrl);
  check(shell.status === 200, "shell fetch failed");
  check(saved.get(shellUrl) === 200, "an ok shell file was not cached");
  const broken = await fire(brokenShell);
  check(broken.status === 500, "a broken shell file was hidden");
  check(!saved.has(brokenShell), "a 500 shell file was cached");
  const page = await fire(outside);
  check(page.status === 200, "a page outside the shell did not load");
  check(await page.text() === "old bills for cedar", "outside page body changed");
  check(!saved.has(outside), "a page outside the shell was cached");
  check(fire("https://other.example/vendors/cedar-malt") === undefined, "a cross-origin fetch was handled");
  online = false;
  const again = await fire(shellUrl);
  check(await again.text() === "cached-shell", "an offline shell file was not served from cache");
  let offlineOutside = false;
  try {
    await fire(outside);
  } catch {
    offlineOutside = true;
  }
  check(offlineOutside, "an offline page outside the shell returned stale content");
  check(!saved.has(outside), "offline stored the outside page");
  console.log("PASS shell");
}

if (mode === "session") await sessionCheck();
else if (mode === "shell") await shellCheck();
else throw new Error("unknown mode");
