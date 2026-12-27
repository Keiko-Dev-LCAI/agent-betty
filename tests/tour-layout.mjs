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
import { registerActions } from "/js/actions.js?v=20261223-9";
import { renderScreen } from "/js/view.js?v=20261223-9";
import { TOUR_STEPS, applyTour, tourView } from "/js/tour.js?v=20261223-9";
window.hits = [];
registerActions({
  "pay-now": () => window.hits.push("pay"),
  "edit-bill": () => window.hits.push("edit"),
  "reconcile-sample": () => window.hits.push("sample"),
  "tour-next": () => window.hits.push("next"),
});
window.draw = (index, real) => {
  document.documentElement.dataset.tour = "1";
  const view = tourView(real, index);
  document.body.innerHTML = renderScreen(view);
  const step = TOUR_STEPS[index];
  return { found: applyTour(document.body, step), mark: step.mark, steps: TOUR_STEPS.length };
};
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
  if (url.pathname === "/tour-layout.html") {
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
const args = ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"];
let browser;
try {
  browser = await chromium.launch({ channel: "chrome", headless: true, args });
} catch {
  browser = await chromium.launch({ headless: true, args });
}
const failed = [];
function fail(message) {
  failed.push(message);
  console.log("FAIL " + message);
}

function overlaps(a, b) {
  if (!a || !b) return false;
  return a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top;
}

const widths = [[1821, 885], [390, 844]];
const modes = ["out", "in"];

try {
  const page = await browser.newPage();
  const errors = [];
  page.on("pageerror", (error) => errors.push(String(error)));
  await page.goto(`http://127.0.0.1:${port}/tour-layout.html`, { waitUntil: "networkidle" });
  await page.waitForSelector("body[data-ready]", { state: "attached" });
  if (errors.length) fail("boot " + errors[0]);
  for (const [width, height] of widths) {
    await page.setViewportSize({ width, height });
    for (const mode of modes) {
      const real = mode === "in"
        ? { screen: "app", today: "2026-12-22", config: { mode: "demo" }, docs: { bills: [{ id: "sentinel-bill", invoice_number: "SENTINEL-9" }], profile: { legal_name: "Sentinel Co" } } }
        : { screen: "landing", today: "2026-12-22", config: { mode: "demo" } };
      for (let index = 0; index < 7; index += 1) {
        const drawn = await page.evaluate(({ index: step, real: source }) => window.draw(step, source), { index, real });
        if (!drawn.found) fail(`${width} ${mode} step ${index + 1} missing mark`);
        const boxes = await page.evaluate(({ mark, width: viewWidth, height: viewHeight }) => {
          const rect = (node) => {
            if (!node) return null;
            const box = node.getBoundingClientRect();
            return { top: box.top, left: box.left, right: box.right, bottom: box.bottom, width: box.width, height: box.height };
          };
          const markNode = document.querySelector(mark);
          const next = document.querySelector("[data-action=tour-next]");
          const tip = document.querySelector(".tour-tip");
          const seen = document.body.innerText || "";
          return {
            mark: rect(markNode),
            next: rect(next),
            tip: rect(tip),
            leaked: seen.includes("SENTINEL-9") || seen.includes("Sentinel Co"),
            viewWidth,
            viewHeight,
          };
        }, { mark: drawn.mark, width, height });
        const tag = `${width}x${height} ${mode} step ${index + 1}`;
        if (boxes.leaked) fail(tag + " showed signed-in company");
        const onScreen = (box) => box && box.width > 1 && box.height > 1 && box.bottom > 0 && box.right > 0 && box.top < height && box.left < width;
        if (!onScreen(boxes.mark)) fail(tag + " mark off screen");
        if (!onScreen(boxes.next)) fail(tag + " next off screen");
        if (overlaps(boxes.mark, boxes.tip)) fail(tag + " box covers the mark");
      }
    }
  }
  const blocked = await page.evaluate(() => {
    window.hits = [];
    window.draw(1, { screen: "landing", today: "2026-12-22", config: { mode: "demo" } });
    const edit = document.querySelector("[data-action=edit-bill]");
    if (!edit) return { hits: ["missing-edit"], hash: location.hash || "" };
    edit.click();
    window.draw(3, { screen: "app", today: "2026-12-22", config: { mode: "demo" } });
    const sample = document.querySelector("[data-action=reconcile-sample]");
    if (!sample) window.hits.push("missing-sample");
    else sample.click();
    const link = document.querySelector("a.vendor-name, a[href^='#/']");
    const before = location.hash || "";
    if (link) link.click();
    const next = document.querySelector("[data-action=tour-next]");
    if (next) next.click();
    return { hits: window.hits.slice(), hash: location.hash || "", before };
  });
  if (blocked.hits.includes("missing-edit") || blocked.hits.includes("missing-sample")) fail("tour controls missing");
  if (blocked.hits.includes("edit") || blocked.hits.includes("sample")) fail("tour desk wrote " + blocked.hits.join(","));
  if (!blocked.hits.includes("next")) fail("next did not run");
  if ((blocked.hash || "") !== (blocked.before || "")) fail("tour link changed the page");
  if (!failed.length) console.log("PASS tour layout");
} finally {
  await browser.close();
  server.close();
}
if (failed.length) process.exit(1);
