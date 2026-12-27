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
import { shell } from "/js/view.js";
const state = {
  page: "dashboard",
  today: "2026-12-18",
  docs: { bills: [], profile: { legal_name: "Sample Bakery" }, vendors: [], reports: [], files: [] },
  activity: [],
  me: { role: "owner", effective_role: "owner" },
  config: { mode: "demo", ai_mode: "mock", pay_ready: true },
};
document.body.innerHTML = shell(state);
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
  if (url.pathname === "/nav-check.html") {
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
let failed = false;
function fail(message) {
  failed = true;
  console.log("FAIL " + message);
}

try {
  const page = await browser.newPage({ viewport: { width: 1821, height: 885 } });
  const errors = [];
  page.on("pageerror", (error) => errors.push(String(error)));
  await page.goto(`http://127.0.0.1:${port}/nav-check.html`, { waitUntil: "networkidle" });
  await page.waitForSelector("body[data-ready]");
  if (errors.length) fail("page error " + errors[0]);
  const deskVisible = await page.locator('nav[aria-label="Main menu"] a[data-nav="dashboard"]').count();
  const deskShown = await page.locator('nav[aria-label="Main menu"] a[data-nav="dashboard"]').locator("visible=true").count();
  const anyShown = await page.locator('a[data-nav="dashboard"]').locator("visible=true").count();
  if (deskVisible !== 1) fail("main menu dashboard count " + deskVisible);
  if (deskShown !== 1 || anyShown !== 1) fail("desktop visible dashboard " + anyShown);
  const phoneHidden = await page.locator('nav[aria-label="Phone menu"]').isVisible();
  if (phoneHidden) fail("phone menu visible on desktop");

  await page.setViewportSize({ width: 390, height: 844 });
  const phoneShown = await page.locator('nav[aria-label="Phone menu"]').isVisible();
  const sideShown = await page.locator("aside.side").isVisible();
  if (!phoneShown) fail("phone menu hidden at 390px");
  if (sideShown) fail("sidebar visible at 390px");
  if (!failed) console.log("PASS nav visible");
} finally {
  await browser.close();
  server.close();
}
if (failed) process.exit(1);
