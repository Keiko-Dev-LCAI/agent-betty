import { createRequire } from "node:module";
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { codeLabel } from "../static/js/words.js";
import { formatStamp } from "../static/js/dates.js";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "..");
const staticDir = path.join(root, "static");
const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const failed = [];
function fail(message) {
  failed.push(message);
  console.log("FAIL " + message);
}

const stamp = formatStamp("2026-12-19T22:14:28Z", "America/New_York");
if (stamp !== "Dec 19, 5:14 PM") fail("stamp " + stamp);
const known = codeLabel("sign_in");
if (known.plain !== "Signed in" || !known.meaning) fail("sign in label " + known.plain);
const unknown = codeLabel("kiln_door_latched");
if (unknown.plain !== "Other: kiln_door_latched" || unknown.meaning) fail("unknown " + unknown.plain);
const rule = codeLabel("amount_off");
if (rule.plain !== "Amount is off") fail("rule " + rule.plain);

const harness = `<!doctype html>
<meta charset="utf-8">
<link rel="stylesheet" href="/css/app.css">
<body></body>
<script type="module">
import { renderScreen } from "/js/view.js";
const bill = { id: "b-reed-5520", vendor_id: "v-reed", invoice_number: "KL-5520", status: "Approved, waiting for Betty", amount_cents: 2750, due_date: "2026-12-02", invoice_date: "2026-11-20", date_received: "2026-11-21", category: "Kiln", payable: true };
function state(extra) {
  return Object.assign({
    page: "log",
    pageId: "",
    today: "2026-12-19",
    docs: { bills: [bill], profile: { legal_name: "Harbor Loom Kiln", timezone: "America/New_York" }, vendors: [{ id: "v-reed", legal_name: "Kiln Reed Works", active: true }], logins: [], receipts: [], history: [], alerts: [], files: [], customize: null, notes: [], forms: [], reports: [], contacts: [], sites: [], policies: [], reconcile: null },
    activity: [
      { action: "sign_in", ts: "2026-12-19T22:14:28Z", wallet: "0x" + "ab".repeat(20), target: "member-reed" },
      { action: "kiln_door_latched", ts: "2026-12-19T22:14:28Z", wallet: "0x" + "ab".repeat(20), target: "b-reed-5520" },
      { action: "bill_stamp", ts: "2026-12-19T22:20:00Z", wallet: "0x" + "ab".repeat(20), target: "b-reed-5520" },
    ],
    me: { role: "owner", effective_role: "owner", spending_limit_cents: 100000, rules: { due_soon: { on: true, threshold: 3 }, amount_off: { on: true, threshold: 50 }, vendor_changed: { on: true, threshold: 0 } }, menu: {}, pay_tested: [], models: {}, idle_minutes: 15, idle_max: 60 },
    config: { mode: "demo", ai_mode: "mock", pay_ready: true, stay_hours: 24 },
    terms: [false, false, false, false, false, false, false, false, false],
    alertRows: [],
    toasts: [],
    autoRules: [],
    reportSchedules: [],
    runs: [],
    security: [],
    blocked: [],
    logFilter: {},
    sheet: { tab: "bills", view: "all", hidden: [], sort: [], filters: {} },
    outsideAgents: [
      { id: "oa-harbor", name: "Harbor Check", skill_id: "lane-check", skill_name: "Whether the kiln lane is open", call_cap_cents: 5 },
      { id: "oa-blank", name: "", skill_id: "check", skill_name: "", call_cap_cents: 5 },
    ],
  }, extra || {});
}
window.renderState = (extra) => { document.body.innerHTML = renderScreen(state(extra)); };
document.body.dataset.ready = "1";
</script>`;

function contentType(file) {
  const ext = path.extname(file);
  if (ext === ".js") return "text/javascript";
  if (ext === ".css") return "text/css";
  if (ext === ".svg") return "image/svg+xml";
  if (ext === ".png") return "image/png";
  if (ext === ".woff2") return "font/woff2";
  return "application/octet-stream";
}

const server = http.createServer((req, res) => {
  const url = new URL(req.url || "/", "http://127.0.0.1");
  if (url.pathname === "/plain-words.html") {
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

try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  const errors = [];
  page.on("pageerror", (error) => errors.push(String(error)));
  await page.goto(`http://127.0.0.1:${port}/plain-words.html`, { waitUntil: "networkidle" });
  await page.waitForSelector("body[data-ready]", { state: "attached" });
  if (errors.length) fail("boot " + errors[0]);

  const log = await page.evaluate(() => {
    window.renderState({ page: "log" });
    const text = document.body.textContent;
    const option = document.querySelector("#log-action option[value=sign_in]");
    return { text, option: option ? option.textContent : "", value: option ? option.value : "" };
  });
  if (!log.text.includes("Dec 19, 5:14 PM")) fail("log time " + log.text.slice(0, 400));
  if (log.text.includes("2026-12-19T22:14:28Z")) fail("raw time still shown");
  if (!log.text.includes("Signed in") || !log.text.includes("Someone opened this business.")) fail("sign in words missing");
  if (log.text.includes("sign_in")) fail("raw sign_in still shown");
  if (!log.text.includes("Other: kiln_door_latched")) fail("unknown key hidden");
  if (!log.text.includes("b-reed-5520")) fail("target hidden");
  if (log.option !== "Signed in" || log.value !== "sign_in") fail("filter " + log.option + " " + log.value);

  const rules = await page.evaluate(() => {
    window.renderState({ page: "settings", pageId: "security" });
    return document.body.textContent;
  });
  if (!rules.includes("Due soon") || !rules.includes("A bill is coming due.")) fail("due soon");
  if (!rules.includes("Amount is off") || !rules.includes("Vendor changed")) fail("rules " + rules.slice(0, 500));
  if (/\bdue_soon\b/.test(rules) || /\bamount_off\b/.test(rules)) fail("rule key still visible");

  const jobs = await page.evaluate(() => {
    window.renderState({ page: "settings", pageId: "betty" });
    return document.body.textContent;
  });
  if (!jobs.includes("Pay a bill") || !jobs.includes("Answer a question") || !jobs.includes("Read a page")) fail("jobs");

  const agents = await page.evaluate(() => {
    window.renderState({ page: "settings", pageId: "agents" });
    return document.body.textContent;
  });
  if (!agents.includes("Harbor Check") || !agents.includes("Whether the kiln lane is open")) fail("card row");
  if (agents.includes("check · check") || agents.includes("lane-check")) fail("skill id used as the name");
  if (!agents.includes("Agent · Check")) fail("blank card " + agents.slice(agents.indexOf("Agent"), agents.indexOf("Agent") + 40));

  const terms = await page.evaluate(() => {
    window.renderState({ screen: "terms" });
    return document.body.textContent;
  });
  if (!terms.includes("because I shared my login (Regulation E)")) fail("terms plain");
  if (terms.includes("may not refund a payment as fraud")) fail("old terms line");

  const timeline = await page.evaluate(() => {
    window.renderState({ page: "bill", pageId: "b-reed-5520" });
    return document.body.textContent;
  });
  if (!timeline.includes("Stamped paid")) fail("stamp label");
  if (timeline.includes("bill_stamp")) fail("raw stamp action");

  if (!failed.length) console.log("PASS plain words");
} finally {
  await browser.close();
  server.close();
}
if (failed.length) process.exit(1);
