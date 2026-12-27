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

const pages = ["dashboard", "briefing", "bills", "reconcile", "approvals", "sheet", "history", "reports", "forms", "logins", "vendors", "team", "contacts", "policies", "messages", "log", "notes", "alerts", "settings", "agents", "addons", "easy"];

const harness = `<!doctype html>
<meta charset="utf-8">
<link rel="stylesheet" href="/css/app.css">
<body></body>
<script type="module">
import { shell } from "/js/view.js";
const vendor = { id: "v-paper", legal_name: "Paperbox Packaging", pay_site: "https://paper.example", category: "Packaging", active: true };
const dairy = { id: "v-dairy", legal_name: "Northpier Dairy Co-op", pay_site: "https://dairy.example", category: "Dairy", active: true };
const bill = { id: "b-nd5", vendor_id: "v-paper", invoice_number: "ND-1042", status: "Approved, waiting for Betty", amount_cents: 1200, due_date: "2026-12-20", invoice_date: "2026-12-01", date_received: "2026-12-02", category: "Packaging", payable: true };
const big = { id: "b-big", vendor_id: "v-dairy", invoice_number: "ND-9000", status: "Waiting approval", amount_cents: 150000, due_date: "2026-12-20", invoice_date: "2026-12-01", date_received: "2026-12-02", category: "Dairy", payable: true };
const alerts = [0, 1, 2, 3].map((n) => ({ id: "a" + n, severity: "critical", status: "open", vendor_id: "v-paper", kind: "bill", message: "Paperbox Packaging needs a check " + n }));
const policy = { id: "p-approval", title: "Approval policy", tags: ["approvals"], draft: true, body: "Edit me. This is not legal advice.\\n\\n## Approvals\\nAn Approver can approve a bill." };
function state(extra) {
  return Object.assign({
    page: "dashboard",
    pageId: "",
    today: "2026-12-18",
    docs: { bills: [bill, big], profile: { legal_name: "Sample Bakery" }, vendors: [vendor, dairy], logins: [], receipts: [], history: [], alerts: [], files: [], customize: null, notes: [], forms: [], reports: [], contacts: [], sites: [], policies: [policy], reconcile: null },
    activity: [],
    me: { role: "owner", effective_role: "owner", spending_limit_cents: 100000, rules: {}, menu: {}, pay_tested: [], models: {} },
    config: { mode: "demo", ai_mode: "mock", pay_ready: true },
    alertRows: alerts,
    toasts: alerts.map((row) => ({ id: row.id, severity: "critical", message: row.message })),
    autoRules: [],
    reportSchedules: [],
    runs: [],
    security: [],
    blocked: [],
    sheet: { tab: "bills", view: "all", hidden: [], sort: [{ key: "due", dir: "asc" }], filters: {} },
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
  if (url.pathname === "/pay-fit.html") {
    res.setHeader("content-type", "text/html; charset=utf-8");
    res.end(harness);
    return;
  }
  if (url.pathname === "/hidden-control.html") {
    res.setHeader("content-type", "text/html; charset=utf-8");
    res.end(`<!doctype html><meta charset="utf-8"><body style="margin:0"><div style="overflow:hidden;height:36px;width:160px"><div style="height:280px"></div><button type="button" id="pond">Pond note</button></div></body>`);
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

async function missedOn(page) {
  return page.evaluate(() => {
    function clipped(el, box) {
      let node = el.parentElement;
      while (node && node !== document.documentElement) {
        const style = getComputedStyle(node);
        const mode = `${style.overflow} ${style.overflowX} ${style.overflowY}`;
        if (mode.includes("hidden") || mode.includes("clip")) {
          const frame = node.getBoundingClientRect();
          if (box.bottom > frame.bottom + 1 || box.top < frame.top - 1 || box.right > frame.right + 1 || box.left < frame.left - 1) return true;
        }
        node = node.parentElement;
      }
      return false;
    }
    function concealed(el) {
      let node = el;
      while (node && node !== document.documentElement) {
        const style = getComputedStyle(node);
        if (style.display === "none" || style.visibility === "hidden") return true;
        node = node.parentElement;
      }
      return false;
    }
    const nodes = [...document.querySelectorAll("button, a[href], input, select, textarea")];
    const missed = [];
    for (const el of nodes) {
      if (concealed(el)) continue;
      if (String(el.getAttribute("type") || "").toLowerCase() === "hidden") continue;
      let node = el.parentElement;
      while (node) {
        const style = getComputedStyle(node);
        const canY = (style.overflowY === "auto" || style.overflowY === "scroll") && node.scrollHeight > node.clientHeight + 1;
        const canX = (style.overflowX === "auto" || style.overflowX === "scroll") && node.scrollWidth > node.clientWidth + 1;
        if (canY || canX) {
          const frame = node.getBoundingClientRect();
          const box = el.getBoundingClientRect();
          if (canY && box.top < frame.top) node.scrollTop -= frame.top - box.top;
          else if (canY && box.bottom > frame.bottom) node.scrollTop += box.bottom - frame.bottom;
          if (canX && box.left < frame.left) node.scrollLeft -= frame.left - box.left;
          else if (canX && box.right > frame.right) node.scrollLeft += box.right - frame.right;
        }
        node = node.parentElement;
      }
      const before = el.getBoundingClientRect();
      if (before.top < 0) window.scrollBy(0, before.top);
      else if (before.bottom > window.innerHeight) window.scrollBy(0, before.bottom - window.innerHeight);
      const box = el.getBoundingClientRect();
      const label = String(el.getAttribute("data-action") || el.getAttribute("name") || el.id || el.textContent || "control").trim().replace(/\s+/g, " ").slice(0, 40);
      const outside = box.width < 1 || box.height < 1 || box.bottom < 0 || box.top > window.innerHeight || box.right < 0 || box.left > window.innerWidth;
      if (outside || clipped(el, box)) {
        missed.push(label || "control");
        continue;
      }
      const x = Math.min(window.innerWidth - 1, Math.max(0, box.left + box.width / 2));
      const y = Math.min(window.innerHeight - 1, Math.max(0, box.top + box.height / 2));
      const hit = document.elementFromPoint(x, y);
      if (!hit || (hit !== el && !el.contains(hit) && !hit.contains(el))) missed.push(label || "control");
    }
    return missed;
  });
}

function failMissed(where, missed) {
  if (missed.length) fail(where + " " + missed.slice(0, 8).join(", "));
}

try {
  const page = await browser.newPage({ viewport: { width: 1821, height: 885 } });
  const errors = [];
  page.on("pageerror", (error) => errors.push(String(error)));
  await page.goto(`http://127.0.0.1:${port}/pay-fit.html`, { waitUntil: "networkidle" });
  await page.waitForSelector("body[data-ready]");
  if (errors.length) fail("boot " + errors[0]);

  const dash = await page.evaluate(() => {
    window.renderState({ page: "dashboard" });
    const line = document.querySelector(".alert-line");
    return {
      text: line ? line.textContent : "",
      critical: document.querySelectorAll(".toast.critical").length,
    };
  });
  if (dash.text !== "4 critical alerts: Paperbox Packaging. Open alerts") fail("dashboard line " + dash.text);
  if (dash.critical !== 0) fail("dashboard critical toasts " + dash.critical);
  failMissed("dashboard", await missedOn(page));

  const billFit = await page.evaluate(() => {
    const steps = Array.from({ length: 24 }, (_item, index) => "Checked the page " + index);
    window.renderState({
      page: "bill",
      pageId: "b-nd5",
      payRun: { id: "run-1", bill_id: "b-nd5", status: "confirm", last_message: "Check the payee and amount.", steps, review: { payee: "Paperbox Packaging", amount_cents: 1200, invoice_number: "ND-1042", host: "paper.example" }, screenshot: "" },
    });
    return {
      cards: document.querySelectorAll("aside.rest article.panel").length,
      line: !!document.querySelector(".alert-line"),
    };
  });
  if (billFit.cards < 4) fail("vendor bill cards " + billFit.cards);
  if (billFit.line) fail("vendor bill also shows the compact line");
  failMissed("desktop confirm", await missedOn(page));

  await page.evaluate(() => {
    window.renderState({
      page: "bill",
      pageId: "b-nd5",
      payRun: { id: "run-1", bill_id: "b-nd5", status: "running", last_message: "Signing in.", steps: ["Opened the bill"] },
    });
  });
  failMissed("desktop cancel", await missedOn(page));

  const approvals = await page.evaluate(() => {
    window.renderState({ page: "approvals" });
    const note = [...document.querySelectorAll("p.fine")].map((el) => el.textContent).find((text) => text.includes("Over your")) || "";
    return { note, error: !!document.querySelector("p.error") && document.body.textContent.includes("Over your limit. The Owner must raise") };
  });
  if (approvals.note !== "Over your $1,000 limit. Raise it in Settings > Approvals or pay by hand.") fail("owner note " + approvals.note);
  if (approvals.error) fail("approvals still uses a red over-limit error");
  failMissed("approvals", await missedOn(page));

  async function eachPage(label) {
    for (const name of pages) {
      const rendered = await page.evaluate((pageName) => {
        try {
          window.renderState({ page: pageName, pageId: pageName === "vendor" ? "v-paper" : "" });
          return "";
        } catch (error) {
          return String(error && error.message || error);
        }
      }, name);
      if (rendered) fail(label + " " + name + " render " + rendered);
      else failMissed(label + " " + name, await missedOn(page));
    }
  }
  await eachPage("desktop");

  await page.setViewportSize({ width: 390, height: 844 });
  await page.evaluate(() => {
    window.renderState({
      page: "bill",
      pageId: "b-nd5",
      payRun: { id: "run-1", bill_id: "b-nd5", status: "confirm", last_message: "Check the payee and amount.", steps: Array.from({ length: 24 }, (_item, index) => "Checked the page " + index), review: { payee: "Paperbox Packaging", amount_cents: 1200, host: "paper.example" } },
    });
  });
  failMissed("phone confirm", await missedOn(page));
  await page.evaluate(() => {
    window.renderState({
      page: "bill",
      pageId: "b-nd5",
      payRun: { id: "run-1", bill_id: "b-nd5", status: "running", last_message: "Signing in.", steps: ["Opened the bill"] },
    });
  });
  failMissed("phone cancel", await missedOn(page));
  await eachPage("phone");

  await page.setViewportSize({ width: 360, height: 640 });
  await page.goto(`http://127.0.0.1:${port}/hidden-control.html`, { waitUntil: "domcontentloaded" });
  const hidden = await missedOn(page);
  if (!hidden.length) fail("hidden control was reachable");
  if (!failed.length) console.log("PASS pay fit");
} finally {
  await browser.close();
  server.close();
}
if (failed.length) process.exit(1);
