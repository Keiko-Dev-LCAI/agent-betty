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

const NAME = "Harbor Loom Kiln Desk North Works";
const PAYEE = "Kiln Reed Works";
const INVOICE = "KL-5520";
const CENTS = 2750;
const SITE = "https://pay.kiln-reed.example/settle";
const HOST = "pay.kiln-reed.example";

const harness = `<!doctype html>
<meta charset="utf-8">
<link rel="stylesheet" href="/css/app.css">
<body></body>
<script type="module">
import { shell } from "/js/view.js";
const vendor = { id: "v-reed", legal_name: ${JSON.stringify(PAYEE)}, pay_site: ${JSON.stringify(SITE)}, category: "Kiln", active: true };
const bill = { id: "b-reed", vendor_id: "v-reed", invoice_number: ${JSON.stringify(INVOICE)}, status: "Approved, waiting for Betty", amount_cents: ${CENTS}, due_date: "2026-12-02", invoice_date: "2026-11-20", date_received: "2026-11-21", category: "Kiln", payable: true, notes: ${JSON.stringify("Door check. ".repeat(80))} };
function state(extra) {
  return Object.assign({
    page: "dashboard",
    pageId: "",
    today: "2026-12-19",
    docs: { bills: [bill], profile: { dba: ${JSON.stringify(NAME)} }, vendors: [vendor], logins: [], receipts: [], history: [], alerts: [], files: [], customize: null, notes: [], forms: [], reports: [], contacts: [], sites: [], policies: [], reconcile: null },
    activity: [],
    me: { role: "owner", effective_role: "owner", spending_limit_cents: 100000, rules: {}, menu: {}, pay_tested: [], models: {} },
    config: { mode: "demo", ai_mode: "mock", pay_ready: true, stay_hours: 24 },
    alertRows: [],
    toasts: [],
    autoRules: [],
    reportSchedules: [],
    runs: [],
    security: [],
    blocked: [],
    sheet: { tab: "bills", view: "all", hidden: [], sort: [], filters: {} },
    logFilter: {},
    sheetRows: [],
    sheetVendorRows: [],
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
  if (ext === ".woff2") return "font/woff2";
  return "application/octet-stream";
}

const server = http.createServer((req, res) => {
  const url = new URL(req.url || "/", "http://127.0.0.1");
  if (url.pathname === "/phone-layout.html") {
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

function confirmRun(review) {
  return {
    page: "bill",
    pageId: "b-reed",
    payRun: {
      id: "run-reed",
      bill_id: "b-reed",
      status: "confirm",
      last_message: "Check the page.",
      steps: ["Opened the kiln bill"],
      review,
      screenshot: "",
    },
  };
}

try {
  const page = await browser.newPage({ viewport: { width: 390, height: 664 } });
  const errors = [];
  page.on("pageerror", (error) => errors.push(String(error)));
  await page.goto(`http://127.0.0.1:${port}/phone-layout.html`, { waitUntil: "networkidle" });
  await page.waitForSelector("body[data-ready]", { state: "attached" });
  if (errors.length) fail("boot " + errors[0]);

  const bar = await page.evaluate(() => {
    window.renderState({ page: "dashboard" });
    const box = (el) => el ? el.getBoundingClientRect().toJSON() : null;
    const h1 = document.querySelector(".topbar h1");
    return {
      name: h1 ? h1.textContent : "",
      h1: box(h1),
      whiteSpace: h1 ? getComputedStyle(h1).whiteSpace : "",
      bell: box(document.querySelector("[data-action=go-alerts]")),
      ask: box(document.querySelector("[data-action=ask-open]")),
      account: box(document.querySelector("[data-action=toggle-account]")),
    };
  });
  if (bar.name !== NAME) fail("phone name " + bar.name);
  if (bar.whiteSpace !== "nowrap") fail("phone name wraps " + bar.whiteSpace);
  for (const key of ["h1", "bell", "ask", "account"]) {
    const box = bar[key];
    if (!box || box.right > 391 || box.left < -1 || box.width < 1) fail("phone " + key + " off screen " + JSON.stringify(box));
  }

  const filled = await page.evaluate((review) => {
    window.renderState({
      page: "bill",
      pageId: "b-reed",
      payRun: { id: "run-reed", bill_id: "b-reed", status: "confirm", last_message: "Check the page.", steps: ["Opened the kiln bill"], review, screenshot: "" },
    });
    const pageCol = document.querySelector(".page-says");
    const billCol = document.querySelector(".bill-says");
    const button = document.querySelector("[data-action=pay-confirm]");
    const scroller = document.querySelector(".invoice-scroll");
    const hint = document.querySelector("[data-confirm-hint]");
    return {
      page: pageCol ? pageCol.textContent : "",
      bill: billCol ? billCol.textContent : "",
      disabled: button ? button.disabled : true,
      ready: button ? button.dataset.sheetReady : "",
      hint: hint ? hint.textContent : "",
      overflow: scroller ? getComputedStyle(scroller).overflowY : "",
      scroll: document.scrollingElement.scrollHeight,
      inner: window.innerHeight,
    };
  }, { payee: PAYEE, amount_cents: CENTS, invoice_number: INVOICE, host: HOST, page_payee: PAYEE, page_amount_cents: CENTS });
  if (!filled.page.includes("The page says") || !filled.page.includes(PAYEE) || !filled.page.includes("$27.50")) fail("page column " + filled.page);
  if (filled.page.includes(INVOICE)) fail("page column copied the bill invoice");
  if (!filled.page.includes("Not read from the page")) fail("missing page invoice not labelled");
  if (!filled.bill.includes(INVOICE) || !filled.bill.includes(PAYEE) || !filled.bill.includes(HOST)) fail("bill column " + filled.bill);
  if (filled.bill.includes("Not read from the page")) fail("bill column uses the page label");
  // Confirm stays off until a PIN is typed. A matching page only sets data-sheet-ready.
  // This page draws the shell and does not type a PIN, so the button starts off.
  if (filled.ready !== "yes" || !filled.disabled) fail("matching page read left the sheet unready");
  if (!filled.hint.includes("Type your payment PIN")) fail("confirm hint " + filled.hint);
  if (filled.overflow !== "visible") fail("phone invoice scroll " + filled.overflow);
  if (filled.scroll <= filled.inner) fail("phone page does not scroll " + filled.scroll + " " + filled.inner);

  const copied = await page.evaluate(() => {
    window.renderState({
      page: "bill",
      pageId: "b-reed",
      payRun: {
        id: "run-reed",
        bill_id: "b-reed",
        status: "confirm",
        last_message: "Check the page.",
        steps: ["Opened the kiln bill"],
        review: { payee: "Kiln Reed Works", amount_cents: 2750, invoice_number: "KL-5520", page_amount_cents: null },
        screenshot: "",
      },
    });
    const pageCol = document.querySelector(".page-says");
    const button = document.querySelector("[data-action=pay-confirm]");
    return {
      page: pageCol ? pageCol.textContent : "",
      disabled: button ? button.disabled : false,
      ready: button ? button.dataset.sheetReady : "",
      block: (document.querySelector(".confirm-block") || {}).textContent || "",
    };
  });
  if (copied.page.includes(INVOICE) || copied.page.includes(PAYEE) || copied.page.includes("$27.50") || copied.page.includes("$0.00")) fail("empty page read was filled " + copied.page);
  if (!copied.page.includes("Not read from the page")) fail("empty page read has no label");
  if (copied.ready !== "no" || !copied.disabled) fail("empty page read left Confirm on");
  if (!copied.block.includes("payee") || !copied.block.includes("amount")) fail("empty reason " + copied.block);

  const shifted = await page.evaluate(() => {
    window.renderState({
      page: "bill",
      pageId: "b-reed",
      payRun: {
        id: "run-reed",
        bill_id: "b-reed",
        status: "confirm",
        last_message: "Check the page.",
        steps: ["Opened the kiln bill"],
        review: { payee: "Kiln Reed Works", amount_cents: 2750, invoice_number: "KL-5520", page_payee: "Kiln Read Works", page_amount_cents: 2750, host: "pay.kiln-reed.example" },
        screenshot: "",
      },
    });
    const pageCol = document.querySelector(".page-says");
    const button = document.querySelector("[data-action=pay-confirm]");
    return {
      page: pageCol ? pageCol.textContent : "",
      disabled: button ? button.disabled : false,
      ready: button ? button.dataset.sheetReady : "",
      block: (document.querySelector(".confirm-block") || {}).textContent || "",
    };
  });
  if (!shifted.page.includes("Kiln Read Works")) fail("shifted payee hidden " + shifted.page);
  if (shifted.page.includes("Kiln Reed Works")) fail("shifted payee replaced with the bill");
  if (shifted.ready !== "no" || !shifted.disabled || !shifted.block.includes("payee")) fail("one-letter payee still confirms " + shifted.block);

  const covered = await page.evaluate(() => {
    window.renderState({ page: "dashboard", tour: 4, askOpen: true });
    const ask = !!document.querySelector(".ask-panel");
    const tip = !!document.querySelector(".tour-tip");
    window.renderState({ page: "dashboard", tour: 4, askOpen: false });
    const next = document.querySelector("[data-action=tour-next]");
    const nextBox = next ? next.getBoundingClientRect().toJSON() : null;
    window.renderState({
      page: "bill",
      pageId: "b-reed",
      tour: 6,
      payRun: { id: "run-reed", bill_id: "b-reed", status: "confirm", last_message: "Check the page.", steps: [], review: { page_payee: "Kiln Reed Works", page_amount_cents: 2750 }, screenshot: "" },
    });
    return { ask, tip, next: nextBox, pinTip: !!document.querySelector(".tour-tip"), pin: !!document.querySelector(".pay-actions input[name=pin]") };
  });
  // Ask used to hide the tour card, so step 5 had no Next. The card stays up.
  if (!covered.ask || !covered.tip) fail("ask hid the tour card");
  if (!covered.next || covered.next.top < -1 || covered.next.bottom > 665) fail("tour next hidden " + JSON.stringify(covered.next));
  if (covered.pinTip || !covered.pin) fail("pin sheet left the tour card up");

  await page.setViewportSize({ width: 1920, height: 1080 });
  const desk = await page.evaluate(() => {
    window.renderState({ page: "dashboard", tour: 0 });
    const box = (el) => el ? el.getBoundingClientRect().toJSON() : null;
    const h1 = document.querySelector(".topbar h1");
    const ask = document.querySelector("[data-action=ask-open]");
    const tip = document.querySelector(".tour-tip");
    window.renderState({
      page: "bill",
      pageId: "b-reed",
      payRun: {
        id: "run-reed",
        bill_id: "b-reed",
        status: "confirm",
        last_message: "Check the page.",
        steps: ["Opened the kiln bill"],
        review: { page_payee: "Kiln Reed Works", page_amount_cents: 2750, host: "pay.kiln-reed.example" },
        screenshot: "",
      },
    });
    const button = document.querySelector("[data-action=pay-confirm]");
    const columns = document.querySelector(".confirm-columns");
    return {
      h1: box(h1),
      ask: box(ask),
      tip: tip ? tip.getBoundingClientRect().toJSON() : null,
      button: box(button),
      columns: columns ? getComputedStyle(columns).gridTemplateColumns : "",
    };
  });
  for (const key of ["h1", "ask", "tip", "button"]) {
    const box = desk[key];
    if (!box || box.right > 1921 || box.left < -1 || box.bottom > 1081) fail("desk " + key + " off screen " + JSON.stringify(box));
  }
  if (!desk.columns.includes(" ")) fail("desk columns " + desk.columns);

  if (!failed.length) console.log("PASS phone layout");
} finally {
  await browser.close();
  server.close();
}
if (failed.length) process.exit(1);
