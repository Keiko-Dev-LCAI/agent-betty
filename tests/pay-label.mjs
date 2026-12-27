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
const kiln = { id: "v-reed", legal_name: "Kiln Reed Works", pay_site: "https://pay.kiln-reed.example/settle", sample_site: true };
const sample = { id: "v-door", legal_name: "Door Latch Supply", pay_site: "https://biller.kiln-reed.example/door" };
const blank = { id: "v-open", legal_name: "Open Rack Co", pay_site: "" };
function bill(id, vendorId) {
  return {
    id, vendor_id: vendorId, invoice_number: "KR-7731", status: "Unpaid",
    amount_cents: 6400, due_date: "2027-03-04", invoice_date: "2027-02-02",
    date_received: "2027-02-03", category: "Kiln", payable: true,
  };
}
function state(extra) {
  return Object.assign({
    page: "bill",
    pageId: "b-reed-7731",
    today: "2026-12-19",
    docs: {
      bills: [bill("b-reed-7731", "v-reed"), bill("b-door-7731", "v-door"), bill("b-open-7731", "v-open")],
      vendors: [kiln, sample, blank],
      profile: { legal_name: "Harbor Loom Kiln", timezone: "America/New_York" },
      logins: [], contacts: [], policies: [], events: [], files: [],
    },
    activity: [],
    team: [{ id: "m-reed", wallet: "0x" + "cd".repeat(20), role: "owner", status: "Active", added_by: "", added_at: "", last_signin: "", devices: 1 }],
    invites: [],
    me: { role: "owner", effective_role: "owner", spending_limit_cents: 25000, rules: {}, menu: {}, pay_tested: [], models: {} },
    config: { mode: "demo", ai_mode: "mock", pay_ready: false, sample_biller_url: "https://biller.kiln-reed.example", sample_supplier_url: "https://supply.kiln-reed.example" },
    runs: [],
    blocked: [],
    autoRules: [],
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
  if (url.pathname === "/pay-label.html") {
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
  await page.goto(`http://127.0.0.1:${port}/pay-label.html`, { waitUntil: "networkidle" });
  await page.waitForSelector("body[data-ready]", { state: "attached" });
  const read = await page.evaluate(() => {
    const text = () => document.body.innerText;
    window.renderState({ pageId: "b-reed-7731" });
    const kiln = text();
    window.renderState({ pageId: "b-door-7731" });
    const sample = text();
    window.renderState({ pageId: "b-open-7731" });
    const open = text();
    window.renderState({ page: "team", me: { role: "approver", effective_role: "approver", spending_limit_cents: 25000, rules: {}, menu: {} } });
    const approver = { text: text(), buttons: document.querySelectorAll("[data-action='preview-role']").length };
    window.renderState({ page: "team", me: { role: "owner", effective_role: "approver", spending_limit_cents: 25000, rules: {}, menu: {} } });
    const previewing = { text: text(), buttons: document.querySelectorAll("[data-action='preview-role']").length };
    window.renderState({ page: "team", config: { mode: "self-hosted", ai_mode: "mock", sample_biller_url: "https://biller.kiln-reed.example" }, me: { role: "owner", effective_role: "owner", spending_limit_cents: 25000, rules: {}, menu: {} } });
    const hosted = { text: text(), buttons: document.querySelectorAll("[data-action='preview-role']").length };
    return { kiln, sample, open, approver, previewing, hosted };
  });
  if (errors.length) fail(errors.join(" | "));
  if (!read.kiln.includes("Pay site: pay.kiln-reed.example")) fail("kiln host " + read.kiln);
  if (read.kiln.includes("sample site") || read.kiln.includes("Sample biller")) fail("kiln marked sample");
  if (!read.sample.includes("Pay site: biller.kiln-reed.example (sample site)")) fail("sample host " + read.sample);
  if (read.sample.includes("Sample biller")) fail("sample renamed");
  if (!read.open.includes("Pay site: not set")) fail("blank " + read.open);
  if (read.open.includes("sample site")) fail("blank marked sample");
  if (read.approver.buttons) fail("approver buttons " + read.approver.buttons);
  if (!read.approver.text.includes("Preview role is for the Owner.")) fail("approver reason");
  if (read.previewing.buttons !== 2) fail("owner preview buttons " + read.previewing.buttons);
  if (read.previewing.text.includes("Preview role is for the Owner.")) fail("owner saw the refusal");
  if (read.hosted.buttons) fail("hosted buttons");
  if (read.hosted.text.includes("Preview role")) fail("hosted copy");
  if (!failed.length) console.log("PASS pay label");
} finally {
  await browser.close();
  server.close();
}
if (failed.length) process.exit(1);
