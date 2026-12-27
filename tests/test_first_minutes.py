"""A new visitor's first look: whole button words, a real sample answer, and one pay-by line."""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from tests.bzutil import call_js, js_dir

ROOT = Path(__file__).resolve().parents[1]
LOST = "nobody can open the company's records if the wallet is lost"
PLAYWRIGHT = Path("/tmp/ab-guard-node/node_modules/playwright/index.js")  # noqa: S108  named scratch for this check
NODE = shutil.which("node") or "/usr/bin/node"


def _css():
    return (ROOT / "static/css/app.css").read_text(encoding="utf-8")


def _memory_mb():
    text = Path("/proc/meminfo").read_text(encoding="utf-8")
    line = next(row for row in text.splitlines() if row.startswith("MemAvailable:"))
    return int(line.split()[1]) // 1024


def test_a_button_keeps_its_word_and_the_phone_box_stays_small():
    css = _css()
    btn = css.split("\n.btn {", 1)[1].split("}", 1)[0]
    assert "overflow-wrap: normal" in btn
    assert "word-break: normal" in btn
    assert "white-space: nowrap" in btn
    assert "flex-shrink: 0" in btn
    assert "flex-wrap: wrap" in css.split(".morning-line {", 1)[1].split("}", 1)[0]
    phone = css.split("@media (max-width: 760px)", 1)[1]
    assert "min-width: 44px" in phone
    assert "min-height: 44px" in phone
    shared = phone.split('.check input, input[type="checkbox"], input[type="radio"]', 1)[1].split("}", 1)[0]
    assert "1.15rem" in shared
    assert "44px" not in shared
    assert phone.index("min-width: 44px") < phone.index('.check input, input[type="checkbox"]')
    tour = (ROOT / "static/js/tour.js").read_text(encoding="utf-8")
    steps = tour.split("export const TOUR_STEPS", 1)[1].split("export function tourStep", 1)[0]
    assert LOST not in steps


def test_pay_by_words_say_today_when_that_day_is_already_gone(tmp_path):
    folder = js_dir(tmp_path)
    script = r"""
import { payByWords } from "./calendar-math.js";
import { collectItems } from "./calendar.js";
import { buildBriefing } from "./briefing.js";
import { renderScreen } from "./view.js";
import { tourView } from "./tour.js";

const past = payByWords("2026-12-26", "2026-12-30", 3);
if (past !== "Pay today, due Dec 30") throw new Error("past " + past);
const ahead = payByWords("2026-12-20", "2026-12-30", 3, (iso) => "LISTED " + iso);
if (ahead !== "Pay by LISTED 2026-12-25") throw new Error("ahead " + ahead);
const overdue = payByWords("2026-12-26", "2026-12-12", 3, (iso) => "LISTED " + iso);
if (!overdue.startsWith("Pay by ")) throw new Error("overdue " + overdue);
if (overdue.startsWith("Pay today")) throw new Error("overdue became today");
if (payByWords("2026-12-26", "", 3) !== "") throw new Error("blank");

const docs = {
  vendors: [{ id: "v-1", legal_name: "North Mill", dba: "" }],
  bills: [{
    id: "b-1", vendor_id: "v-1", invoice_number: "NM-30", amount_cents: 1200,
    due_date: "2026-12-29", status: "Unpaid", payable: true,
    invoice_date: "2026-12-26", date_received: "2026-12-26",
  }],
  events: [], profile: { legal_name: "North Mill Co", timezone: "UTC" },
  logins: [], contacts: [], policies: [],
};
const desk = { today: "2026-12-26", docs, me: { pay_lead_days: 3, effective_role: "owner", role: "owner" } };
const item = collectItems(desk).find((row) => row.kind === "payby" && row.href === "#/bill/b-1");
if (!item || item.date !== "2026-12-26" || !item.label.startsWith("Pay today, due Dec 29")) {
  throw new Error("calendar " + JSON.stringify(item));
}
const morning = buildBriefing({
  role: "owner", today: "2026-12-26", vendors: docs.vendors, bills: docs.bills,
  events: [], payLead: 3, zone: "UTC", runsReady: true, calendarReady: true,
});
const labels = morning.morning.flatMap((section) => section.items.map((row) => row.label));
if (!labels.some((line) => line.includes("Pay today, due Dec 29"))) throw new Error(labels.join(" | "));

const seen = tourView({ today: "2026-12-26", config: { mode: "demo" } }, 0);
seen.docs = { ...seen.docs, ...docs, bills: docs.bills };
seen.page = "bill";
seen.pageId = "b-1";
seen.tour = null;
seen.me = { ...seen.me, pay_lead_days: 3 };
const html = renderScreen(seen);
if (!html.includes("Pay today, due Dec 29")) throw new Error("bill line missing");
process.stdout.write("ok");
"""
    ran = call_js(folder, script)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"


def test_the_tour_shows_the_sample_books_and_a_ready_bill(tmp_path):
    folder = js_dir(tmp_path)
    script = r"""
import { renderScreen } from "./view.js";
import { TOUR_STEPS, tourView, tourWaitingAnswer } from "./tour.js";

if (TOUR_STEPS[0].text.includes("wallet is lost")) throw new Error("step 1 still warns");
const ask = tourView({ today: "2026-12-26", config: { mode: "demo", ai_mode: "live" } }, 4);
if (ask.page !== "briefing" || !ask.tourAsk) throw new Error("step 5");
const answer = tourWaitingAnswer(ask.briefing);
if (!answer.includes("Sample company, pretend money")) throw new Error("unmarked " + answer);
if (answer.includes("Nothing was sent")) throw new Error("canned " + answer);
if (!answer.includes("·")) throw new Error("no book line " + answer);
const askHtml = renderScreen(ask);
if (!askHtml.includes("What is waiting today?")) throw new Error("question missing");
if (askHtml.includes("Nothing was sent")) throw new Error("canned on the page");
if (askHtml.includes('href="#/briefing">This morning')) throw new Error("morning button on its own page");
if (!askHtml.includes(">This morning<")) throw new Error("title missing");

const bill = tourView({ today: "2026-12-26", config: { mode: "demo", ai_mode: "live" } }, 1);
if (bill.page !== "bill" || bill.billRunsFor !== "b-nd5") throw new Error("runs " + bill.billRunsFor);
const billHtml = renderScreen(bill);
if (billHtml.includes("Checking this bill")) throw new Error("still checking");
if (!billHtml.includes("Pay now")) throw new Error("no pay");
if (!billHtml.includes("Pay site: sample biller")) throw new Error("site " + (billHtml.includes("Pay site:") ? "other" : "missing"));
if (billHtml.includes("Pay site: not set")) throw new Error("not set");
const home = renderScreen({ ...ask, screen: "landing", page: "dashboard", tour: null, tourAsk: false });
if (!home.includes("wallet is lost")) throw new Error("first page dropped the line");
process.stdout.write("ok");
"""
    ran = call_js(folder, script)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"


def test_phone_pages_and_the_tour_keep_every_button_word_whole(tmp_path):
    if not PLAYWRIGHT.is_file():
        raise AssertionError("playwright is not installed")
    if _memory_mb() < 5000:
        raise AssertionError("not enough memory for a browser")
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    body = view.split("function pageBody", 1)[1].split("function videoCard", 1)[0]
    pages = re.findall(r"^\s{4}([a-z]+):", body, re.M)
    assert len(pages) >= 28
    script = r"""
import { createRequire } from "module";
import { createServer } from "http";
import { readFileSync } from "fs";
import { extname, join } from "path";

const require = createRequire(process.env.PLAYWRIGHT_ENTRY);
const { chromium } = require(process.env.PLAYWRIGHT_ENTRY);
const root = process.env.STATIC_ROOT;
const pages = JSON.parse(process.env.FIT_PAGES);
const types = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".png": "image/png" };
const harness = `<!doctype html><html><head><meta charset="utf-8"><link rel="stylesheet" href="/css/app.css"></head><body><div id="app"></div>
<script type="module">
import { renderScreen } from "/js/view.js";
import { tourView } from "/js/tour.js";
window.__draw = (state) => { document.getElementById("app").innerHTML = renderScreen(state); };
window.__tour = (index) => tourView({ today: "2026-12-26", config: { mode: "demo", ai_mode: "live", pay_ready: false, stay_hours: 24 } }, index);
window.__ready = true;
</script></body></html>`;
const server = createServer((req, res) => {
  const name = decodeURIComponent((req.url || "/").split("?")[0]);
  if (name === "/layout.html") {
    res.setHeader("content-type", "text/html; charset=utf-8");
    res.end(harness);
    return;
  }
  if (name.includes("..")) { res.statusCode = 404; res.end(""); return; }
  const file = join(root, name === "/" ? "index.html" : name.replace(/^[/]+/, ""));
  try {
    res.setHeader("content-type", types[extname(file)] || "application/octet-stream");
    res.end(readFileSync(file));
  } catch {
    res.statusCode = 404;
    res.end("");
  }
});
await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
const origin = "http://127.0.0.1:" + server.address().port;
const browser = await chromium.launch({ headless: true, args: ["--no-sandbox", "--disable-dev-shm-usage"] });
const failed = [];
function fail(message) { failed.push(message); }
try {
  const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
  const errors = [];
  page.on("pageerror", (error) => errors.push(String(error)));
  await page.goto(origin + "/layout.html", { waitUntil: "networkidle" });
  await page.waitForFunction(() => window.__ready === true);
  const report = await page.evaluate((names) => {
    const broken = (root) => {
      const bad = [];
      for (const el of root.querySelectorAll(".btn")) {
        const style = getComputedStyle(el);
        if (style.display === "none" || style.visibility === "hidden") continue;
        const box = el.getBoundingClientRect();
        if (box.width < 1 || box.height < 1) continue;
        if (style.whiteSpace !== "nowrap" || style.overflowWrap === "anywhere" || style.wordBreak === "break-all") {
          bad.push((el.innerText || "").trim().slice(0, 40) || "empty");
          continue;
        }
        const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
        let node;
        while ((node = walker.nextNode())) {
          const text = node.textContent || "";
          const re = /\S+/g;
          let match;
          while ((match = re.exec(text))) {
            const range = document.createRange();
            range.setStart(node, match.index);
            range.setEnd(node, match.index + match[0].length);
            const rects = [...range.getClientRects()].filter((r) => r.width > 0.5 && r.height > 0.5);
            if (rects.length > 1) bad.push(match[0].slice(0, 40));
          }
        }
      }
      return bad;
    };
    const out = [];
    const base = window.__tour(0);
    const extras = {
      logFilter: { member: "", action: "", from: "", to: "" },
      terms: [],
      drawers: [],
      letterDraft: null,
      companies: [],
      invites: [],
      nextLines: [],
      sheetRows: [],
      sheetVendorRows: [],
      alertFilter: { severity: "", status: "", vendor: "" },
    };
    const paint = (label, state) => {
      try {
        window.__draw(state);
      } catch (error) {
        return label + " render " + String(error && error.message || error);
      }
      const words = broken(document);
      if (words.length) return label + " " + words.slice(0, 4).join(",");
      return "";
    };
    const landing = paint("landing", { ...base, ...extras, screen: "landing", tour: null, tourAsk: false });
    if (landing) out.push(landing);
    const box = document.querySelector("#stay-signed");
    if (!box) out.push("landing checkbox missing");
    else {
      const size = box.getBoundingClientRect();
      if (size.width > 28 || size.height > 28) out.push("landing checkbox " + Math.round(size.width));
    }
    for (const name of names) {
      const state = {
        ...base,
        ...extras,
        docs: { ...base.docs, history: base.docs.history || [] },
        tour: null,
        tourAsk: false,
        page: name,
        pageId: name === "bill" ? "b-nd5" : name === "vendor" ? "v-dairy" : name === "receipt" ? "rc-nd1" : "",
      };
      const row = paint(name, state);
      if (row) out.push(row);
    }
    for (let step = 0; step < 7; step += 1) {
      const row = paint("tour " + (step + 1), window.__tour(step));
      if (row) out.push(row);
    }
    window.__draw(window.__tour(1));
    const text = document.body.innerText;
    if (text.includes("Checking this bill")) out.push("tour bill still checking");
    if (!text.includes("Pay now")) out.push("tour bill has no Pay now");
    if (!text.includes("Pay site: sample biller")) out.push("tour bill site");
    const rows = [...document.querySelectorAll(".invoice-card .row")];
    if (rows.length >= 2) {
      const above = rows[0].getBoundingClientRect();
      const below = rows[1].getBoundingClientRect();
      if (below.top - above.bottom < 4) out.push("bill rows touch");
    }
    window.__draw(window.__tour(0));
    const pays = [...document.querySelectorAll(".morning-line .btn")];
    for (let i = 1; i < pays.length; i += 1) {
      const prev = pays[i - 1].getBoundingClientRect();
      const cur = pays[i].getBoundingClientRect();
      if (cur.top > prev.top && cur.top - prev.bottom < 4) out.push("morning pay buttons touch");
    }
    const bdi = document.querySelector(".invoice-card h2 bdi");
    if (bdi && getComputedStyle(bdi).display !== "inline") out.push("invoice name is a block");
    return out;
  }, pages);
  if (errors.length) fail(errors[0].slice(0, 300));
  for (const row of report) fail(row);
} finally {
  await browser.close();
  server.close();
}
if (failed.length) {
  console.log(failed.slice(0, 12).join("\n"));
  process.exit(1);
}
console.log("ok");
"""
    env = os.environ.copy()
    for key in ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "DBUS_SESSION_BUS_ADDRESS", "XDG_RUNTIME_DIR"):
        env.pop(key, None)
    env.update({
        "PLAYWRIGHT_ENTRY": str(PLAYWRIGHT),
        "STATIC_ROOT": str(ROOT / "static"),
        "FIT_PAGES": json.dumps(pages),
    })
    ran = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        [NODE, "--input-type=module", "--eval", script],
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        env=env,
        check=False,
        timeout=180,
    )
    assert ran.returncode == 0, ran.stdout or ran.stderr
    assert ran.stdout.strip() == "ok"
