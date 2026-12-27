import { createRequire } from "node:module";
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { askOutcome, pushAsk } from "../static/js/ask-outcome.js";

const cap = askOutcome({ message: "Demo daily AI cap reached.", status: 429 });
const stayed = askOutcome({ message: "It works again on December 24, 2026, Eastern Time. You can still open a paid bill.", status: 429 });
const changed = askOutcome({
  message: "The wording on this refusal was changed.",
  status: 429,
  cap: {
    reason: "This wallet has used its number of questions to Betty for today.",
    again: "Next opening is listed on the field.",
    still: "You can still open a paid bill, its receipt and its check, or run your own copy.",
  },
});
const slow = askOutcome({ message: "The model timed out.", status: 504 });
const plain = askOutcome({ message: "The request failed.", status: 500 });
const blank = askOutcome(null);
const kept = pushAsk(Array.from({ length: 40 }, (_, index) => ({ role: "you", text: "q" + index })), { role: "betty", text: "Kiln door is Thursday." });
if (cap !== "Demo daily AI cap reached. Try again tomorrow.") {
  console.log("FAIL cap " + cap);
  process.exit(1);
}
if (stayed !== "It works again on December 24, 2026, Eastern Time. You can still open a paid bill. Try again tomorrow.") {
  console.log("FAIL stayed " + stayed);
  process.exit(1);
}
if (changed !== "This wallet has used its number of questions to Betty for today. Next opening is listed on the field. You can still open a paid bill, its receipt and its check, or run your own copy.") {
  console.log("FAIL changed " + changed);
  process.exit(1);
}
if (changed.includes("The wording on this refusal was changed.")) {
  console.log("FAIL changed used the sentence");
  process.exit(1);
}
if (slow !== "The model timed out. Try again in a few minutes.") {
  console.log("FAIL slow " + slow);
  process.exit(1);
}
if (plain !== "The request failed. Try again.") {
  console.log("FAIL plain " + plain);
  process.exit(1);
}
if (blank !== "Ask did not finish. Try again.") {
  console.log("FAIL blank " + blank);
  process.exit(1);
}
if (kept.length !== 30 || kept[0].text !== "q11" || kept[29].text !== "Kiln door is Thursday.") {
  console.log("FAIL keep " + kept.length);
  process.exit(1);
}

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "..");
const staticDir = path.join(root, "static");
const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const question = "When is the kiln door due?";
const reply = cap;

const harness = `<!doctype html>
<meta charset="utf-8">
<link rel="stylesheet" href="/css/app.css">
<body></body>
<script type="module">
import { renderScreen } from "/js/view.js";
function state(extra) {
  return Object.assign({
    page: "settings",
    pageId: "business",
    askOpen: true,
    today: "2026-12-19",
    docs: { bills: [], profile: { legal_name: "Harbor Loom Kiln", timezone: "America/New_York" }, vendors: [], logins: [], contacts: [], policies: [], events: [], files: [] },
    activity: [],
    askHistory: [
      { role: "you", text: ${JSON.stringify(question)} },
      { role: "betty", text: ${JSON.stringify(reply)} },
    ],
    me: { role: "owner", effective_role: "owner", spending_limit_cents: 18000, rules: {}, menu: {}, pay_tested: [], models: {}, idle_minutes: 15, idle_max: 60, setup: { dismissed: true } },
    config: { mode: "demo", ai_mode: "mock", pay_ready: false },
    officeSupported: false,
    sheet: { tab: "bills", hidden: [] },
    autoRules: [],
    runs: [],
  }, extra || {});
}
window.renderState = (extra) => { document.body.innerHTML = renderScreen(state(extra)); };
document.body.dataset.ready = "1";
</script>`;

function contentType(file) {
  const ext = path.extname(file);
  if (ext === ".js") return "text/javascript";
  if (ext === ".css") return "text/css";
  return "application/octet-stream";
}

const server = http.createServer((req, res) => {
  const url = new URL(req.url || "/", "http://127.0.0.1");
  if (url.pathname === "/ask-chat.html") {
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
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  const errors = [];
  page.on("pageerror", (error) => errors.push(String(error)));
  await page.goto(`http://127.0.0.1:${port}/ask-chat.html`, { waitUntil: "networkidle" });
  await page.waitForSelector("body[data-ready]", { state: "attached" });
  const wide = await page.evaluate((pair) => {
    window.renderState();
    const log = document.querySelector(".ask-log").innerText;
    const input = document.querySelector("input[name='question']");
    const main = document.querySelector(".main").getBoundingClientRect();
    const panel = document.querySelector(".ask-panel").getBoundingClientRect();
    return {
      log,
      required: input.required,
      error: document.querySelectorAll("p.error").length,
      mainRight: main.right,
      panelLeft: panel.left,
      youAt: log.indexOf(pair[0]),
      bettyAt: log.indexOf(pair[1]),
    };
  }, [question, reply]);
  if (errors.length) fail(errors.join(" | "));
  if (wide.youAt < 0 || wide.bettyAt < 0 || wide.youAt > wide.bettyAt) fail("order " + wide.log);
  if (wide.required) fail("empty send blocked by required");
  if (wide.error) fail("banner " + wide.error);
  if (wide.panelLeft + 1 < wide.mainRight) fail("panel covers main " + wide.mainRight + " / " + wide.panelLeft);
  await page.setViewportSize({ width: 390, height: 664 });
  const phone = await page.evaluate(() => {
    window.renderState();
    const main = document.querySelector(".main").getBoundingClientRect();
    const panel = document.querySelector(".ask-panel").getBoundingClientRect();
    return { mainWidth: main.width, panelTop: panel.top, view: window.innerWidth };
  });
  if (phone.mainWidth < phone.view - 24) fail("phone squeezed " + phone.mainWidth);
  if (phone.panelTop < 80) fail("phone panel still a side rail " + phone.panelTop);
  if (!failed.length) console.log("PASS ask chat");
} finally {
  await browser.close();
  server.close();
}
if (failed.length) process.exit(1);
