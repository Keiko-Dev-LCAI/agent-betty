import { createRequire } from "node:module";
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "..");
const staticDir = path.join(root, "static");
const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const harness = `<!doctype html>
<meta charset="utf-8">
<link rel="stylesheet" href="/css/app.css">
<body></body>
<script type="module">
import { renderScreen } from "/js/view.js";
import { seedProgress } from "/js/setup.js";
const wallet = "0x" + "cd".repeat(20);
const profile = {
  legal_name: "Harbor Loom Kiln",
  address1: "18 Reed Lane",
  city: "Northworks",
  region: "ME",
  postal: "04601",
  phone: "207-555-0190",
  timezone: "America/New_York",
};
function blankDocs(extra) {
  return Object.assign({
    bills: [],
    profile: null,
    vendors: [],
    logins: [],
    receipts: [],
    history: [],
    alerts: [],
    files: [],
    customize: null,
    notes: [],
    forms: [],
    reports: [],
    contacts: [],
    sites: [],
    policies: [],
    events: [],
    reconcile: null,
  }, extra || {});
}
function member() {
  return {
    role: "owner",
    effective_role: "owner",
    wallet,
    spending_limit_cents: 0,
    approver_limit_cents: -1,
    rules: {},
    menu: {},
    pay_tested: [],
    models: {},
    idle_minutes: 15,
    idle_max: 60,
    setup: {
      needed: true,
      dismissed: false,
      done: 5,
      total: 5,
      steps: { "1": 1, "2": 1, "3": 1, "4": 1, "5": 1 },
    },
  };
}
function state(extra) {
  const base = {
    page: "dashboard",
    pageId: "",
    today: "2026-12-19",
    docs: blankDocs(),
    activity: [],
    team: [],
    autoRules: [],
    me: member(),
    config: { mode: "demo", ai_mode: "mock", pay_ready: true, stay_hours: 24 },
    terms: [false, false, false, false, false, false, false, false, false],
    alertRows: [],
    toasts: [],
    reportSchedules: [],
    runs: [],
    security: [],
    blocked: [],
    sheet: { tab: "bills", view: "all", hidden: [], sort: [], filters: {} },
    officeSupported: false,
    setupDraft: {},
  };
  return Object.assign(base, extra || {});
}
window.seedLine = seedProgress;
window.renderState = (extra) => { document.body.innerHTML = renderScreen(state(extra)); };
document.body.dataset.ready = "1";
window.PROFILE = profile;
</script>`;

function contentType(file) {
  const ext = path.extname(file);
  if (ext === ".js") return "text/javascript";
  if (ext === ".css") return "text/css";
  return "application/octet-stream";
}

const server = http.createServer((req, res) => {
  const url = new URL(req.url || "/", "http://127.0.0.1");
  if (url.pathname === "/setup-marks.html") {
    res.setHeader("content-type", "text/html; charset=utf-8");
    res.end(harness);
    return;
  }
  const rel = decodeURIComponent(url.pathname).replace(/^\/+/, "");
  const file = path.resolve(staticDir, rel);
  if (!file.startsWith(staticDir + path.sep) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) {
    res.statusCode = 404;
    res.end("missing");
    return;
  }
  res.setHeader("content-type", contentType(file));
  fs.createReadStream(file).pipe(res);
});

await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
const { port } = server.address();
const browser = await chromium.launch({ headless: true, args: ["--no-sandbox"] });
const failed = [];
function fail(message) {
  failed.push(message);
  console.log("FAIL " + message);
}

try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  const errors = [];
  page.on("pageerror", (error) => errors.push(String(error)));
  await page.goto(`http://127.0.0.1:${port}/setup-marks.html`, { waitUntil: "networkidle" });
  await page.waitForSelector("body[data-ready]", { state: "attached" });
  if (errors.length) fail("boot " + errors[0]);

  const read = await page.evaluate(() => {
    const lines = () => [...document.querySelectorAll(".setup-card li")].map((li) => li.textContent.replace(/\\s+/g, " ").trim());
    const heading = () => ((document.querySelector(".setup-card h2") || {}).textContent || "").trim();
    const present = () => !!document.querySelector(".setup-card");
    const profile = window.PROFILE;
    const team = [{ id: "m-reed", wallet: "0x" + "cd".repeat(20), status: "Active", role: "owner" }];
    const gone = [{ id: "m-old", wallet: "0x" + "ee".repeat(20), status: "Removed", role: "approver" }];
    const flagsOn = { needed: true, dismissed: false, done: 5, total: 5, steps: { "1": 1, "2": 1, "3": 1, "4": 1, "5": 1 } };
    const flagsOff = { needed: true, dismissed: false, done: 0, total: 5, steps: { "1": 0, "2": 0, "3": 0, "4": 0, "5": 0 } };
    function paint(extra) {
      window.renderState(extra);
      return { heading: heading(), lines: lines(), present: present() };
    }
    const emptyFlags = paint({});
    const partial = paint({
      docs: {
        bills: [],
        profile,
        vendors: [],
        logins: [],
        events: [],
      },
      team,
      me: {
        role: "owner",
        effective_role: "owner",
        wallet: team[0].wallet,
        spending_limit_cents: 0,
        approver_limit_cents: -1,
        rules: {},
        menu: {},
        pay_tested: [],
        models: {},
        idle_minutes: 15,
        idle_max: 60,
        setup: flagsOff,
      },
    });
    const noRegion = paint({
      docs: { bills: [], profile: { ...profile, region: "  " }, vendors: [], logins: [], events: [] },
      team,
      me: {
        role: "owner",
        effective_role: "owner",
        spending_limit_cents: 0,
        approver_limit_cents: -1,
        rules: { kiln_hold: { on: false, threshold: 2 } },
        menu: {},
        pay_tested: [],
        models: {},
        idle_minutes: 15,
        idle_max: 60,
        setup: flagsOn,
      },
    });
    const withLogin = paint({
      docs: {
        bills: [],
        profile,
        vendors: [{ id: "v-shelf", legal_name: "Shelf only", active: false }],
        logins: [{ id: "login-reed", site: "https://pay.kiln-reed.example/settle" }],
        events: [],
      },
      team: gone,
      autoRules: [{ id: "ar-reed", vendor_id: "v-reed", active: true, max_cents: 6400 }],
      me: {
        role: "owner",
        effective_role: "owner",
        spending_limit_cents: 0,
        approver_limit_cents: -1,
        rules: {},
        menu: {},
        pay_tested: [],
        models: {},
        idle_minutes: 15,
        idle_max: 60,
        setup: flagsOff,
      },
    });
    const limitOnly = paint({
      docs: { bills: [], profile, vendors: [{ id: "v-reed", legal_name: "Kiln Reed Works", active: true }], logins: [{ id: "login-lane" }], events: [] },
      team,
      me: {
        role: "owner",
        effective_role: "owner",
        spending_limit_cents: 18000,
        approver_limit_cents: -1,
        rules: { kiln_hold: { on: false, threshold: 4 } },
        menu: {},
        pay_tested: [],
        models: {},
        idle_minutes: 15,
        idle_max: 60,
        setup: flagsOff,
      },
    });
    const dismissed = paint({
      docs: { bills: [], profile: null, vendors: [], logins: [], events: [] },
      me: {
        role: "owner",
        effective_role: "owner",
        spending_limit_cents: 0,
        approver_limit_cents: -1,
        rules: {},
        menu: {},
        pay_tested: [],
        models: {},
        idle_minutes: 15,
        idle_max: 60,
        setup: { ...flagsOff, dismissed: true },
      },
    });
    const settings = paint({
      page: "settings",
      pageId: "business",
      docs: { bills: [], profile, vendors: [], logins: [], events: [] },
      team,
      me: {
        role: "owner",
        effective_role: "owner",
        spending_limit_cents: 0,
        approver_limit_cents: -1,
        rules: {},
        menu: {},
        pay_tested: [],
        models: {},
        idle_minutes: 15,
        idle_max: 60,
        setup: flagsOn,
      },
    });
    window.renderState({
      screen: "setup",
      setupStep: 1,
      setupKind: "owner",
      docs: { bills: [], profile, vendors: [], logins: [], events: [] },
      team,
      me: {
        role: "owner",
        effective_role: "owner",
        pin_set: true,
        spending_limit_cents: 0,
        approver_limit_cents: -1,
        rules: {},
        menu: {},
        pay_tested: [],
        models: {},
        idle_minutes: 15,
        idle_max: 60,
        setup: flagsOff,
      },
      busy: window.seedLine("bills", 4, 9),
    });
    const nav = [...document.querySelectorAll(".setup-nav")].map((button) => ({
      step: button.getAttribute("data-step"),
      className: button.className,
    }));
    const saving = () => [...document.querySelectorAll("p.fine")].map((el) => el.textContent.trim()).find((text) => text.startsWith("Saving the business")) || "";
    const busyText = saving();
    const saveDisabled = !!document.querySelector("[data-action='setup-save']") && document.querySelector("[data-action='setup-save']").disabled;
    window.renderState({
      screen: "pins",
      busy: window.seedLine("vendors", 2, 6),
      me: { role: "owner", effective_role: "owner", has_pubkey: true, pin_set: false },
    });
    const pinBusy = saving();
    const pinDisabled = document.querySelector("[data-action='save-pins']").disabled;
    return {
      emptyFlags,
      partial,
      noRegion,
      withLogin,
      limitOnly,
      dismissed,
      settings,
      nav,
      busyText,
      saveDisabled,
      pinBusy,
      pinDisabled,
      line: window.seedLine("", 0, 0),
      errors: [],
    };
  });
  if (errors.length) fail("render " + errors.join(" | "));

  const expectLines = (name, got, lines) => {
    if (!got.present) fail(name + " missing card");
    if (got.heading !== "Setup " + lines.filter((line) => line.endsWith("Done")).length + " of 5 done") {
      fail(name + " heading " + got.heading);
    }
    if (got.lines.join(" | ") !== lines.join(" | ")) fail(name + " lines " + got.lines.join(" | "));
  };
  expectLines("empty flags", read.emptyFlags, [
    "1. Company info Not yet",
    "2. Team, roles and permissions Not yet",
    "3. Logins Not yet",
    "4. Vendors Not yet",
    "5. Payment rules Not yet",
  ]);
  expectLines("partial", read.partial, [
    "1. Company info Done",
    "2. Team, roles and permissions Done",
    "3. Logins Not yet",
    "4. Vendors Not yet",
    "5. Payment rules Not yet",
  ]);
  if (!read.noRegion.lines[0] || !read.noRegion.lines[0].endsWith("Not yet")) fail("region " + read.noRegion.lines.join(" | "));
  if (!read.noRegion.lines[4] || !read.noRegion.lines[4].endsWith("Not yet")) fail("rules off " + read.noRegion.lines.join(" | "));
  if (!read.withLogin.lines[1] || !read.withLogin.lines[1].endsWith("Not yet")) fail("removed team " + read.withLogin.lines[1]);
  if (!read.withLogin.lines[2] || !read.withLogin.lines[2].endsWith("Done")) fail("login " + read.withLogin.lines[2]);
  if (!read.withLogin.lines[3] || !read.withLogin.lines[3].endsWith("Not yet")) fail("inactive vendor " + read.withLogin.lines[3]);
  if (!read.withLogin.lines[4] || !read.withLogin.lines[4].endsWith("Done")) fail("auto rule " + read.withLogin.lines[4]);
  if (read.limitOnly.present) fail("complete card still shown");
  if (read.dismissed.present) fail("dismissed card shown");
  expectLines("settings", read.settings, [
    "1. Company info Done",
    "2. Team, roles and permissions Done",
    "3. Logins Not yet",
    "4. Vendors Not yet",
    "5. Payment rules Not yet",
  ]);
  const step1 = read.nav.find((row) => row.step === "1");
  const step3 = read.nav.find((row) => row.step === "3");
  if (!step1 || !step1.className.includes("done")) fail("nav company " + JSON.stringify(read.nav));
  if (!step3 || step3.className.includes("done")) fail("nav login " + JSON.stringify(read.nav));
  if (read.busyText !== "Saving the business… bills 4 of 9") fail("busy " + read.busyText);
  if (!read.saveDisabled) fail("save stayed enabled");
  if (read.pinBusy !== "Saving the business… vendors 2 of 6") fail("pin busy " + read.pinBusy);
  if (!read.pinDisabled) fail("pin button stayed enabled");
  if (read.line !== "Saving the business… records") fail("blank progress " + read.line);
  if (!failed.length) console.log("PASS setup marks");
} finally {
  await browser.close();
  server.close();
}
if (failed.length) process.exit(1);
