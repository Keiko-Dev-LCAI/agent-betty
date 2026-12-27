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

const DAY = "2026-12-16";
const TITLES = ["Kiln door check", "North rack reel", "Side gate latch", "Spare belt"];

const harness = `<!doctype html>
<meta charset="utf-8">
<link rel="stylesheet" href="/css/app.css">
<body></body>
<script type="module">
import { renderScreen } from "/js/view.js";
const events = ${JSON.stringify(TITLES)}.map((title, index) => ({
  id: "ev-reed-" + index,
  title,
  date: ${JSON.stringify(DAY)},
  all_day: true,
  type: "appointment",
  shared: true,
}));
function state(extra) {
  return Object.assign({
    page: "calendar",
    today: "2026-12-19",
    calView: "month",
    calCursor: "2026-12-19",
    calFilters: { bills: false, appointments: true, reminders: true },
    docs: { bills: [], events, profile: { timezone: "America/New_York", legal_name: "Harbor Loom Kiln" }, vendors: [], calendar_links: [], logins: [], receipts: [], history: [], alerts: [], files: [], notes: [], contacts: [], policies: [] },
    activity: [],
    me: { role: "owner", effective_role: "owner", reminders: { event: true } },
    config: { mode: "demo", ai_mode: "mock" },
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
  return "application/octet-stream";
}

const server = http.createServer((req, res) => {
  const url = new URL(req.url || "/", "http://127.0.0.1");
  if (url.pathname === "/calendar-month.html") {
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
  await page.goto(`http://127.0.0.1:${port}/calendar-month.html`, { waitUntil: "networkidle" });
  await page.waitForSelector("body[data-ready]", { state: "attached" });
  if (errors.length) fail("boot " + errors[0]);
  const month = await page.evaluate((day) => {
    window.renderState({ page: "calendar" });
    const cell = document.querySelector(`[data-date="${day}"]`);
    return {
      heading: (document.querySelector(".cal-month") || {}).textContent || "",
      cell: cell ? cell.textContent : "",
      dots: document.querySelectorAll(".cal-dot").length,
    };
  }, DAY);
  if (month.heading !== "December 2026") fail("heading " + month.heading);
  for (const title of TITLES.slice(0, 3)) {
    if (!month.cell.includes(title)) fail("missing " + title + " in " + month.cell);
  }
  if (!month.cell.includes("+1 more")) fail("more " + month.cell);
  if (month.cell.includes(TITLES[3])) fail("fourth title shown in the cell");
  if (month.dots) fail("dots " + month.dots);
  if (!failed.length) console.log("PASS calendar month");
} finally {
  await browser.close();
  server.close();
}
if (failed.length) process.exit(1);
