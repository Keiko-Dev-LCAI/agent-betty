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

const PAYEE = "Moth Glass Atelier";
const SHIFTED = "Moth Glas Atelier";
const INVOICE = "MG-7714";
const CENTS = 4480;
const SITE = "https://settle.moth-glass.example/desk";
const HOST = "settle.moth-glass.example";

const harness = `<!doctype html>
<meta charset="utf-8">
<link rel="stylesheet" href="/css/app.css">
<body></body>
<script type="module">
import { shell } from "/js/view.js";
const vendor = { id: "v-moth", legal_name: ${JSON.stringify(PAYEE)}, pay_site: ${JSON.stringify(SITE)}, category: "Glass", active: true };
const bill = { id: "b-moth", vendor_id: "v-moth", invoice_number: ${JSON.stringify(INVOICE)}, status: "Approved, waiting for Betty", amount_cents: ${CENTS}, due_date: "2026-12-18", invoice_date: "2026-12-01", date_received: "2026-12-02", category: "Glass", payable: true };
function state(extra) {
  return Object.assign({
    page: "bill",
    pageId: "b-moth",
    today: "2026-12-22",
    docs: { bills: [bill], profile: { dba: "Moth Desk" }, vendors: [vendor], logins: [], receipts: [], history: [], alerts: [], files: [], customize: null, notes: [], forms: [], reports: [], contacts: [], sites: [], policies: [], reconcile: null },
    activity: [],
    me: { role: "owner", effective_role: "owner", spending_limit_cents: 100000, rules: {}, menu: {}, pay_tested: [], models: {} },
    config: { mode: "demo", ai_mode: "mock", pay_ready: true, stay_hours: 24 },
    alertRows: [], toasts: [], autoRules: [], reportSchedules: [], runs: [], security: [], blocked: [],
    sheet: { tab: "bills", view: "all", hidden: [], sort: [], filters: {} },
    logFilter: {}, sheetRows: [], sheetVendorRows: [],
    alertFilter: { severity: "", status: "", vendor: "" },
  }, extra || {});
}
window.renderState = (extra) => { document.body.innerHTML = shell(state(extra)); };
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
  if (url.pathname === "/confirm-columns.html") {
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

function fail(message) {
  console.log("FAIL " + message);
  process.exitCode = 1;
}

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
try {
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  const port = server.address().port;
  await page.goto(`http://127.0.0.1:${port}/confirm-columns.html`);
  await page.waitForSelector("body[data-ready]");

  async function draw(review) {
    return page.evaluate((row) => {
      window.renderState({
        payRun: {
          id: "run-moth",
          bill_id: "b-moth",
          status: "confirm",
          last_message: "Check the page.",
          steps: ["Opened the glass bill"],
          review: row,
        },
      });
      const pageCol = document.querySelector(".page-says");
      const billCol = document.querySelector(".bill-says");
      const button = document.querySelector("[data-action=pay-confirm]");
      const hint = document.querySelector("[data-confirm-hint]");
      return {
        page: pageCol ? pageCol.textContent : "",
        bill: billCol ? billCol.textContent : "",
        disabled: button ? button.disabled : true,
        ready: button ? button.dataset.sheetReady || "" : "",
        hint: hint ? hint.textContent : "",
        block: (document.querySelector(".confirm-block") || {}).textContent || "",
      };
    }, review);
  }

  const amountOnly = await draw({ page_amount_cents: CENTS, page_amount_text: "$44.80" });
  if (!amountOnly.page.includes("$44.80")) fail("amount-only page hid the figure " + amountOnly.page);
  if (amountOnly.page.includes(PAYEE)) fail("amount-only page copied the bill payee");
  if (!amountOnly.page.includes("Not read from the page")) fail("amount-only page has no unread label");
  if (!amountOnly.disabled || !amountOnly.block.includes("payee")) fail("amount-only confirm stayed on " + amountOnly.block);
  if (!amountOnly.bill.includes(PAYEE) || !amountOnly.bill.includes(INVOICE)) fail("bill column " + amountOnly.bill);

  const shifted = await draw({
    payee: PAYEE,
    amount_cents: CENTS,
    invoice_number: INVOICE,
    page_payee: SHIFTED,
    page_amount_cents: CENTS,
    host: HOST,
  });
  if (!shifted.page.includes(SHIFTED)) fail("shifted payee hidden " + shifted.page);
  if (shifted.page.includes(PAYEE)) fail("shifted payee was replaced with the bill");
  if (!shifted.disabled || !shifted.block.includes("payee")) fail("one-letter payee still confirms " + shifted.block);

  const empty = await draw({});
  if (empty.page.includes(PAYEE) || empty.page.includes(INVOICE) || empty.page.includes("$44.80")) fail("empty page was filled " + empty.page);
  if (!empty.page.includes("Not read from the page")) fail("empty page has no label");
  if (!empty.disabled) fail("empty page left Confirm on");
  if (!empty.block.includes("payee") || !empty.block.includes("amount")) fail("empty reason " + empty.block);

  const full = await draw({
    page_payee: PAYEE,
    page_amount_cents: CENTS,
    host: HOST,
  });
  if (!full.page.includes(PAYEE) || !full.page.includes("$44.80")) fail("full page " + full.page);
  if (full.page.includes(INVOICE)) fail("full page copied the bill invoice");
  if (!full.page.includes("Not read from the page")) fail("unread invoice not labelled");
  if (full.block) fail("full page reported a mismatch " + full.block);
  if (full.ready !== "yes") fail("full page was not ready " + full.ready);
  if (!full.hint.includes("payment PIN")) fail("full page did not ask for the PIN " + full.hint);
  if (!full.bill.includes(HOST)) fail("bill site " + full.bill);
  if (shifted.ready !== "no") fail("a different payee stayed ready");
} finally {
  await browser.close();
  server.close();
}
if (process.exitCode) process.exit(process.exitCode);
console.log("PASS confirm columns");
