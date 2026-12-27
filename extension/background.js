import { actInPage, fieldFilled, outlineInPage } from "./page.js";
import { commandStale, hostLocked, hostOf, pageRule } from "./guard.js";

const SHIPPED = "https://agentbetty.win";
const NOT_GRANTED = "Nothing was paid. This bill was not changed.";
let run = null;
let login = { username: "", password: "" };
let pumping = false;
const pagePorts = new Set();
const booted = restoreRun();

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function restoreRun() {
  try {
    const stored = await chrome.storage.session.get("abRun");
    if (stored && stored.abRun && stored.abRun.runId) run = stored.abRun;
  } catch { /* session storage is missing in some test hosts */ }
}

async function saveRun() {
  try {
    if (!run) await chrome.storage.session.remove("abRun");
    else await chrome.storage.session.set({ abRun: run });
  } catch { /* session storage is missing in some test hosts */ }
}

async function settings() {
  const stored = await chrome.storage.local.get(["token", "origin", "device_id"]);
  const origin = typeof stored.origin === "string" && stored.origin ? stored.origin : SHIPPED;
  return {
    token: typeof stored.token === "string" ? stored.token : "",
    origin: origin.replace(/\/$/, ""),
    device_id: typeof stored.device_id === "string" ? stored.device_id : "",
  };
}

async function allowedOrigin(origin) {
  const clean = String(origin || "").replace(/\/$/, "");
  if (clean === SHIPPED) return true;
  const stored = await chrome.storage.local.get(["origin"]);
  return typeof stored.origin === "string" && stored.origin.replace(/\/$/, "") === clean;
}

function wipeLogin() {
  login = { username: "", password: "" };
}

async function postReply(id, body) {
  const { token, origin } = await settings();
  if (!token || !id) return;
  await fetch(origin + "/api/extension/reply", {
    method: "POST",
    headers: { authorization: "Bearer " + token, "content-type": "application/json" },
    body: JSON.stringify({ id, ...body }),
  });
}

async function postStop(reason) {
  const { token, origin } = await settings();
  if (!token || !run || !run.runId) return;
  await fetch(origin + "/api/extension/stop", {
    method: "POST",
    headers: { authorization: "Bearer " + token, "content-type": "application/json" },
    body: JSON.stringify({ run_id: run.runId, reason: reason || "Stopped from Chrome" }),
  });
}

async function outlineOf(tabId) {
  const [row] = await chrome.scripting.executeScript({ target: { tabId }, func: outlineInPage });
  const outline = row && row.result ? row.result : { title: "", text: [], fields: [], buttons: [], headings: [] };
  outline.url = "";
  try {
    const tab = await chrome.tabs.get(tabId);
    outline.url = tab.url || "";
    outline.host = hostOf(tab.url || "");
  } catch { /* tab closed */ }
  return outline;
}

async function showBanner(tabId, vendor, reason) {
  const args = [String(vendor || "this vendor").slice(0, 80), String(reason || "")];
  for (let attempt = 0; attempt < 10; attempt += 1) {
    try {
      await chrome.scripting.executeScript({
        target: { tabId },
        func: (name, why) => {
          document.documentElement.dataset.abVendor = name;
          if (why) {
            document.documentElement.dataset.abStop = "1";
            document.documentElement.dataset.abStopReason = why;
          }
        },
        args,
      });
      await chrome.scripting.executeScript({ target: { tabId }, files: ["banner.js"] });
      return;
    } catch {
      await sleep(250);
    }
  }
}

async function stopped(tabId) {
  if (run && run.abort === "stopped") return true;
  let tab;
  try {
    tab = await chrome.tabs.get(tabId);
  } catch {
    return true;
  }
  const url = String(tab.url || "");
  if (!url || url === "about:blank" || url.startsWith("chrome:") || url.startsWith("chrome-extension:")) return false;
  try {
    const [row] = await chrome.scripting.executeScript({
      target: { tabId },
      func: () => document.documentElement.dataset.abStop || "",
    });
    return Boolean(row && row.result === "1");
  } catch {
    return false;
  }
}

async function waitForPage(tabId) {
  const start = Date.now();
  while (Date.now() - start < 15000) {
    let tab;
    try {
      tab = await chrome.tabs.get(tabId);
    } catch {
      return false;
    }
    const url = String(tab.url || "");
    if (tab.status === "complete" && url && url !== "about:blank") return true;
    await sleep(200);
  }
  return false;
}

async function openRunTab() {
  const tab = await chrome.tabs.create({ url: "about:blank", active: true });
  try {
    const groupId = await chrome.tabs.group({ tabIds: [tab.id] });
    await chrome.tabGroups.update(groupId, { title: "Agent Betty", color: "purple" });
  } catch { /* grouping can fail while a window is closing */ }
  return tab;
}

let pendingAsk = null;

function siteOrigin(url) {
  try {
    const parsed = new URL(url);
    if (parsed.protocol !== "https:") return null;
    return { origin: parsed.origin, host: parsed.hostname || "this site" };
  } catch {
    return null;
  }
}

function waitMsOf(payload) {
  const seconds = Number(payload && payload.wait_s);
  if (Number.isFinite(seconds) && seconds >= 1) return Math.round(seconds * 1000);
  return 120000;
}

async function showWait(tabId, sentence) {
  try {
    await chrome.scripting.executeScript({
      target: { tabId },
      func: (line) => {
        let note = document.getElementById("ab-wait-note");
        if (!note) {
          note = document.createElement("p");
          note.id = "ab-wait-note";
          note.setAttribute("role", "status");
          note.style.cssText = "position:fixed;top:52px;left:16px;z-index:2147483646;background:#fff;color:#24185f;padding:8px 12px;border-radius:8px;font:15px sans-serif;";
          document.documentElement.append(note);
        }
        note.textContent = line;
      },
      args: [String(sentence || "")],
    });
  } catch { /* the allow page says the same sentence */ }
}

function askForSite(origin, host, why, waitMs) {
  if (pendingAsk) {
    if (pendingAsk.origin === origin && pendingAsk.tabId) {
      chrome.tabs.update(pendingAsk.tabId, { active: true }).catch(() => {});
    }
    if (pendingAsk.origin === origin) return pendingAsk.promise;
    return Promise.resolve(false);
  }
  let settle;
  const promise = new Promise((resolve) => { settle = resolve; });
  pendingAsk = { origin, promise, tabId: 0 };
  const ask = chrome.runtime.getURL(
    "ask.html?origin=" + encodeURIComponent(origin)
    + "&host=" + encodeURIComponent(host)
    + "&why=" + encodeURIComponent(why === "desk" ? "desk" : "pay"),
  );
  chrome.tabs.create({ url: ask, active: true }).then((tab) => {
    if (!pendingAsk || pendingAsk.promise !== promise) {
      chrome.tabs.remove(tab.id).catch(() => {});
      return;
    }
    pendingAsk.tabId = tab.id;
    const limit = Number(waitMs) > 0 ? Number(waitMs) : 120000;
    const timer = setTimeout(() => finish(false), limit);
    function finish(ok) {
      if (!pendingAsk || pendingAsk.promise !== promise) return;
      clearTimeout(timer);
      chrome.runtime.onMessage.removeListener(onMessage);
      chrome.tabs.onRemoved.removeListener(onRemoved);
      pendingAsk = null;
      chrome.tabs.remove(tab.id).catch(() => {});
      settle(Boolean(ok));
    }
    function onMessage(message, sender) {
      if (!message || message.type !== "perm" || !sender.tab || sender.tab.id !== tab.id) return;
      finish(Boolean(message.ok));
    }
    function onRemoved(tabId) {
      if (tabId === tab.id) finish(false);
    }
    chrome.runtime.onMessage.addListener(onMessage);
    chrome.tabs.onRemoved.addListener(onRemoved);
  }).catch(() => {
    if (!pendingAsk || pendingAsk.promise !== promise) return;
    pendingAsk = null;
    settle(false);
  });
  return promise;
}

async function ensureHost(url, waitMs) {
  const site = siteOrigin(url);
  if (!site) return false;
  const has = await chrome.permissions.contains({ origins: [site.origin + "/*"] });
  if (has) return true;
  return askForSite(site.origin, site.host, "pay", waitMs);
}

function runContext() {
  return {
    host: run ? run.host : "",
    hosts: run && Array.isArray(run.hosts) ? run.hosts : [],
    demo: run ? run.demo : false,
    sampleHost: run ? run.sampleHost : "",
  };
}

async function refuse(command, rule, message) {
  const reason = message
    || (rule === "demo_host"
      ? "Demo mode can only pay the sample biller."
      : rule === "bank_readonly"
        ? "This bank login is read-only."
        : rule === "amount"
          ? "The amount on the page does not match the bill."
          : rule === "secret_field"
            ? "That field cannot take this login."
            : rule === "expired"
              ? "That step expired."
              : rule === "run"
                ? "That pay run is not active."
                : rule === "ref"
                  ? "That control is not on the page."
                  : "this step isn't allowed");
  if (run && run.tabId) await showBanner(run.tabId, run.payee, reason).catch(() => {});
  await postReply(command.id, { ok: false, error: "blocked", rule });
}

async function handle(command) {
  if (!command || !command.id) return;
  await booted;
  const stale = commandStale(command, run);
  if (stale) {
    await postReply(command.id, { ok: false, error: "blocked", rule: stale });
    return;
  }
  if (command.op === "wipe") {
    wipeLogin();
    await postReply(command.id, { ok: true });
    return;
  }
  if (command.op === "close") {
    if (run && run.tabId) chrome.tabs.remove(run.tabId).catch(() => {});
    run = null;
    wipeLogin();
    await saveRun();
    await postReply(command.id, { ok: true });
    return;
  }
  if (command.op === "open") {
    if (run && run.tabId) chrome.tabs.remove(run.tabId).catch(() => {});
    const payload = command.payload || {};
    const tab = await openRunTab();
    run = {
      tabId: tab.id,
      runId: String(command.run_id || payload.run_id || ""),
      host: String(payload.host || "").toLowerCase(),
      hosts: Array.isArray(payload.hosts) ? payload.hosts.map((item) => String(item || "").toLowerCase()).filter(Boolean).slice(0, 40) : [],
      demo: Boolean(payload.demo),
      sampleHost: String(payload.sample_host || "").toLowerCase(),
      payee: payload.payee || "",
      amountCents: Number(payload.amount_cents) || 0,
      bank: Boolean(payload.bank),
      payAllowed: Boolean(payload.pay_allowed),
      intent: payload.intent || "pay",
      invoiceNumber: String(payload.invoice_number || "").slice(0, 40),
      paymentMethod: String(payload.payment_method || "").slice(0, 120),
      siteChecks: Array.isArray(payload.site_checks) ? payload.site_checks.map((item) => String(item || "").trim()).filter(Boolean).slice(0, 40) : [],
      bettyChecks: Array.isArray(payload.betty_checks) ? payload.betty_checks.map((item) => String(item || "").trim()).filter(Boolean).slice(0, 40) : [],
      abort: "",
    };
    await saveRun();
    await postReply(command.id, { ok: true });
    return;
  }
  if (!run || !run.tabId) {
    await postReply(command.id, { ok: false, error: "closed" });
    return;
  }
  if (await stopped(run.tabId).catch(() => true)) {
    run.abort = "stopped";
    await saveRun();
    await postReply(command.id, { ok: false, error: "stopped" });
    return;
  }
  const payload = command.payload || {};
  if (command.op === "goto") {
    const locked = hostLocked(runContext(), payload.url || "");
    if (locked) {
      await refuse(command, locked);
      return;
    }
    if (run && run.tabId) await showWait(run.tabId, "Waiting for you to allow this site.");
    const allowed = await ensureHost(payload.url, waitMsOf(payload));
    if (!allowed) {
      await postReply(command.id, { ok: false, error: NOT_GRANTED });
      return;
    }
    await chrome.tabs.update(run.tabId, { url: payload.url });
    await waitForPage(run.tabId);
    await showBanner(run.tabId, run.payee, "");
    await postReply(command.id, { ok: true });
    return;
  }
  if (command.op === "outline" || command.op === "act" || command.op === "type_secret" || command.op === "wait_code") {
    const outline = await outlineOf(run.tabId);
    if (outline.url && outline.url !== "about:blank") {
      const locked = hostLocked(runContext(), outline.url);
      if (locked) {
        await refuse(command, locked);
        return;
      }
    }
    const rule = pageRule(command, run, outline);
    if (rule) {
      await refuse(command, rule);
      return;
    }
    if (command.op === "outline") {
      await postReply(command.id, { ok: true, outline });
      return;
    }
    if (command.op === "type_secret") {
      const role = payload.role === "password" ? "password" : "username";
      const asked = await askPage("login-step", { role });
      let secret = asked && asked.ok && asked.body ? String(asked.body.secret || "") : "";
      if (!secret) {
        await postReply(command.id, { ok: false, error: "Open Betty again to send the login" });
        return;
      }
      try {
        const [typed] = await chrome.scripting.executeScript({
          target: { tabId: run.tabId },
          func: actInPage,
          args: ["type_secret", payload.ref || "", secret, role],
        });
        if (!typed || !typed.result || typed.result.ok === false) {
          await refuse(command, (typed && typed.result && typed.result.error) || "secret_field");
          return;
        }
      } finally {
        secret = "";
      }
      await postReply(command.id, { ok: true });
      return;
    }
    if (command.op === "wait_code") {
      await showBanner(run.tabId, run.payee, "");
      await chrome.scripting.executeScript({
        target: { tabId: run.tabId },
        func: (vendor) => {
          document.documentElement.dataset.abVendor = vendor;
          let note = document.getElementById("ab-code-note");
          if (!note) {
            note = document.createElement("p");
            note.id = "ab-code-note";
            note.textContent = "Waiting for you to type the code.";
            note.style.cssText = "position:fixed;top:52px;left:16px;z-index:2147483646;background:#fff;color:#24185f;padding:8px 12px;border-radius:8px;font:15px sans-serif;";
            document.documentElement.append(note);
          }
        },
        args: [run.payee || "this vendor"],
      });
      const started = Date.now();
      const limit = waitMsOf(payload);
      while (Date.now() - started < limit) {
        if (await stopped(run.tabId).catch(() => true)) {
          await postReply(command.id, { ok: false, error: "stopped" });
          return;
        }
        const [row] = await chrome.scripting.executeScript({
          target: { tabId: run.tabId },
          func: fieldFilled,
          args: [payload.ref || ""],
        });
        if (row && row.result) {
          await postReply(command.id, { ok: true, filled: true });
          return;
        }
        await sleep(400);
      }
      await postReply(command.id, { ok: false, error: "The code was not entered." });
      return;
    }
    const [acted] = await chrome.scripting.executeScript({
      target: { tabId: run.tabId },
      func: actInPage,
      args: [payload.action || "", payload.ref || "", payload.text || ""],
    });
    if (!acted || !acted.result || acted.result.ok === false) {
      await refuse(command, (acted && acted.result && acted.result.error) || "ref");
      return;
    }
    await postReply(command.id, { ok: true });
    return;
  }
  if (command.op === "shot") {
    try {
      const tab = await chrome.tabs.update(run.tabId, { active: true });
      const data = await chrome.tabs.captureVisibleTab(tab.windowId, { format: "png" });
      const png = String(data || "").split(",")[1] || "";
      if (!png) {
        await postReply(command.id, { ok: false, error: "No screenshot." });
        return;
      }
      await postReply(command.id, { ok: true, png });
    } catch (err) {
      const message = String((err && err.message) || "No screenshot.").slice(0, 160);
      await postReply(command.id, { ok: false, error: message });
    }
    return;
  }
  await postReply(command.id, { ok: false, error: "Unknown command." });
}

async function pump() {
  if (pumping) return;
  pumping = true;
  try {
    await booted;
    while (true) {
      const { token, origin } = await settings();
      if (!token) {
        await sleep(2000);
        continue;
      }
      let command = null;
      try {
        const res = await fetch(origin + "/api/extension/next", { headers: { authorization: "Bearer " + token } });
        if (res.status === 401) {
          await chrome.storage.local.remove(["token", "device_id"]);
          await sleep(2000);
          continue;
        }
        command = await res.json();
      } catch {
        await sleep(1500);
        continue;
      }
      if (!command || command.wait || !command.id) {
        await sleep(1500);
        continue;
      }
      command.received_mono = typeof performance !== "undefined" ? performance.now() : Date.now();
      try {
        await handle(command);
      } catch {
        await postReply(command.id, { ok: false, error: "The Chrome tab closed." }).catch(() => {});
      }
    }
  } finally {
    pumping = false;
  }
}

function askPage(type, body) {
  const port = [...pagePorts].at(-1);
  if (!port) return Promise.resolve({ ok: false, error: "Open Agent Betty in a tab." });
  return new Promise((resolve) => {
    const timer = setTimeout(() => {
      port.onMessage.removeListener(onMessage);
      resolve({ ok: false, error: "The Betty page is not answering." });
    }, 4000);
    function onMessage(message) {
      if (!message || message.request !== type) return;
      clearTimeout(timer);
      port.onMessage.removeListener(onMessage);
      resolve({ ok: true, body: message.body || {} });
    }
    port.onMessage.addListener(onMessage);
    try {
      port.postMessage({ type, body: body || {} });
    } catch {
      clearTimeout(timer);
      resolve({ ok: false, error: "Open Agent Betty in a tab." });
    }
  });
}

chrome.runtime.onConnectExternal.addListener((port) => {
  if (!port || port.name !== "betty") {
    try { port.disconnect(); } catch { /* already closed */ }
    return;
  }
  allowedOrigin(port.sender && port.sender.origin).then((ok) => {
    if (!ok) {
      port.disconnect();
      return;
    }
    pagePorts.add(port);
    port.onDisconnect.addListener(() => pagePorts.delete(port));
  });
});

chrome.runtime.onMessageExternal.addListener((message, sender, sendResponse) => {
  allowedOrigin(sender.origin).then((ok) => {
    if (!ok) {
      sendResponse({ ok: false, error: "origin" });
      return;
    }
    if (message && message.type === "pair") {
      chrome.storage.local.set({
        token: String(message.token || ""),
        origin: String(message.origin || sender.origin || SHIPPED).replace(/\/$/, ""),
        device_id: String(message.device_id || ""),
      }).then(() => {
        pump();
        sendResponse({ ok: true, device_id: message.device_id || "" });
      });
      return;
    }
    if (message && message.type === "login") {
      login = { username: String(message.username || ""), password: String(message.password || "") };
      sendResponse({ ok: true });
      return;
    }
    if (message && message.type === "ping") {
      settings().then(async (stored) => {
        let desk = false;
        try {
          desk = await chrome.permissions.contains({ origins: [stored.origin + "/*"] });
        } catch { desk = false; }
        sendResponse({ ok: Boolean(stored.token), device_id: stored.device_id, desk: desk === true });
      });
      return;
    }
    if (message && message.type === "ask-desk") {
      settings().then((stored) => {
        const site = siteOrigin(stored.origin);
        if (!site) {
          sendResponse({ ok: false, error: "This desk address cannot be allowed." });
          return;
        }
        askForSite(site.origin, site.host, "desk");
        sendResponse({ ok: true });
      });
      return;
    }
    if (message && message.type === "wipe") {
      wipeLogin();
      sendResponse({ ok: true });
      return;
    }
    sendResponse({ ok: false });
  });
  return true;
});

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message && message.type === "stop") {
    if (run && sender.tab && sender.tab.id !== run.tabId) {
      sendResponse({ ok: false });
      return;
    }
    if (run) run.abort = "stopped";
    saveRun().then(() => postStop("Stopped from the banner")).then(() => sendResponse({ ok: true }));
    return true;
  }
  if (message && message.type === "panel") {
    askPage(message.ask, message.body).then((reply) => sendResponse(reply || { ok: false }));
    return true;
  }
  return undefined;
});

chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true }).catch(() => {});
chrome.runtime.onInstalled.addListener(() => { pump(); });
pump();
