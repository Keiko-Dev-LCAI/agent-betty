"""Every signed-in page must fit, scroll, and stay readable."""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMPANY = "Fornaces Černý Hearth Łódź GmbH"
VENDOR = "Hearth Kiln of Černý Harbor GmbH"
NODE = shutil.which("node") or "/usr/bin/node"
PLAYWRIGHT = Path("/tmp/ab-guard-node/node_modules/playwright/index.js")  # noqa: S108  this path is the named scratch file for this check
VIEWPORTS = [(1821, 885), (1440, 900), (1280, 720), (390, 844), (360, 740)]


def test_signed_in_pages_fit(tmp_path):
    if not PLAYWRIGHT.is_file():
        raise AssertionError("playwright is not installed")
    app_js = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    known = re.findall(r'"([a-z]+)"', app_js.split("const KNOWN = new Set([", 1)[1].split("]);", 1)[0])
    assert "briefing" in known and "contacts" in known and "calendar" in known
    script = r"""
import { createRequire } from "module";
import { createServer } from "http";
import { readFileSync } from "fs";
import { extname, join } from "path";
import { pathToFileURL } from "url";

const require = createRequire(process.env.PLAYWRIGHT_ENTRY);
const { chromium } = require(process.env.PLAYWRIGHT_ENTRY);
const root = process.env.STATIC_ROOT;
const sampleMod = await import(pathToFileURL(join(root, "js/sample.js")).href);
const sample = sampleMod.sampleCompany("2026-12-21");
const pages = JSON.parse(process.env.FIT_PAGES);
const viewports = JSON.parse(process.env.FIT_SIZES);
const company = process.env.FIT_COMPANY;
const vendor = process.env.FIT_VENDOR;
const types = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".png": "image/png" };
const extra = new Map();
extra.set("/layout.html", `<!doctype html><html><head><meta charset="utf-8"><link rel="stylesheet" href="/css/app.css"></head><body><div id="app"></div>
<script type="module">
import { renderScreen, overlayHTML } from "/js/view.js";
window.__render = (state) => {
  document.getElementById("app").innerHTML = renderScreen(state) + overlayHTML(state);
};
window.__ready = true;
</script></body></html>`);
const server = createServer((req, res) => {
  const name = decodeURIComponent((req.url || "/").split("?")[0]);
  if (extra.has(name)) {
    res.setHeader("content-type", "text/html; charset=utf-8");
    res.end(extra.get(name));
    return;
  }
  if (name.includes("..")) { res.statusCode = 404; res.end(""); return; }
  const file = join(root, name === "/" ? "index.html" : name.replace(/^[/]+/, ""));
  try {
    const body = readFileSync(file);
    res.setHeader("content-type", types[extname(file)] || "application/octet-stream");
    res.end(body);
  } catch {
    res.statusCode = 404;
    res.end("");
  }
});
await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
const origin = "http://127.0.0.1:" + server.address().port;

function bill(n, status) {
  return {
    id: "b-hearth-" + n,
    vendor_id: "v-hearth-2218",
    invoice_number: "HK-" + n,
    amount_cents: 264018,
    due_date: "2026-12-28",
    invoice_date: "2026-12-01",
    date_received: "2026-12-02",
    status: status || "Unpaid",
    paid_date: "",
    login_id: "",
  };
}
function stateFor(page, role) {
  const bills = [1, 2, 3, 4, 5, 6].map((n) => bill(2200 + n, n === 1 ? "Waiting approval" : n === 2 ? "Approved, waiting for Betty" : "Unpaid"));
  return {
    screen: "app",
    page,
    pageId: page === "bill" ? bills[0].id : page === "vendor" ? "v-hearth-2218" : page === "receipt" ? "r-hearth-2218" : "",
    today: "2026-12-21",
    calView: page === "calendar" ? "month" : "",
    activity: [{ ts: "2026-12-21T15:04:00Z", wallet: "0x" + "ab".repeat(20), action: "profile_change", target: "legal_name,dba,address1" }],
    config: { mode: "demo", ai_mode: "mock", pay_ready: false },
    me: {
      effective_role: role, role, status: "active", member_id: "m-hearth",
      pay_lead_days: 2, idle_minutes: 15, spending_limit_cents: 500000,
      models: { chat: "mistral-small:24b", pay: "mistral-small:24b" },
      keep_awake: { mode: "off", days: [1, 2, 3, 4, 5], start: "09:00", end: "17:00", tz: "UTC" },
      message_mute: [], wallet: "0x" + "ab".repeat(20),
    },
    docs: {
      bills,
      vendors: [{ id: "v-hearth-2218", legal_name: vendor, dba: "", active: true, pay_site: "https://kiln-goods.example/pay" }],
      logins: sample.logins,
      contacts: sample.contacts,
      sites: sample.sites,
      policies: sample.policies,
      events: [],
      notes: [],
      history: sample.bills.filter((row) => row.status === "Paid").map((row) => ({
        id: "h-" + row.id,
        bill_id: row.id,
        vendor: (sample.vendors.find((vendor) => vendor.id === row.vendor_id) || {}).legal_name || "",
        paid_date: row.paid_date,
        amount_cents: row.amount_cents,
        conf_number: row.conf_number,
        approved_by: row.approved_by || "",
        status: "Paid",
        receipt_id: "r-" + row.id,
      })),
      alerts: [],
      forms: [],
      receipts: [{ id: "r-hearth-2218", vendor, conf_number: "HK-2218", amount_cents: 264018, date: "2026-12-21", host: "kiln-goods.example" }],
      profile: { legal_name: company, name: company, timezone: "America/New_York" },
      customize: null, calendar_links: [], files: [],
    },
    sheet: { tab: "bills", hidden: [], sort: [], view: "all", filters: { vendors: [], status: "", dueFrom: "", dueTo: "", paidFrom: "", paidTo: "", q: "" } },
    sheetRows: bills.map((row) => ({ id: row.id, vendor, invoice: row.invoice_number, amount: row.amount_cents, due: row.due_date, status: row.status })),
    sheetVendorRows: [],
    sheetTotals: { count: 6, amount: 264018, paid: 0, unpaid: 264018 },
    team: [{ id: "m-hearth", wallet: "0x" + "ab".repeat(20), role: "owner", added_by: "", added_at: "2026-12-01", last_signin: "2026-12-23T08:55:00Z", devices: 1, status: "Active" }],
    messages: [{ id: "m-ada", channel: "team", sender_id: "m-hearth", text: "Ada Crumb is on the morning shift.", deleted: false }],
    messageThread: "team", loginPolicies: [], runs: [], blocked: [],
    toasts: [], terms: [true, true, true, true, true, true, true, true, true],
    setupStep: 1, setupDraft: { legal_name: company, country: "United States" }, setupInvites: [],
    autoRules: [],
    alertRows: [
      { id: "new_vendor:v-cove", kind: "bill", severity: "info", status: "open", vendor_id: "v-cove", message: "A new vendor was added: Cold Cove Refrigeration." },
      { id: "overdue:b-harbor", kind: "bill", severity: "warning", status: "open", vendor_id: "v-harbor", message: "Harborline Flour Mills is overdue." },
    ],
    security: [], askOpen: false, fieldNote: null, noticeHtml: "",
    editing: false, revealId: "", lastChecked: "3:40 PM",
    logFilter: { member: "", action: "", from: "", to: "" },
    alertFilter: { severity: "", status: "", vendor: "" },
    officeNotes: {}, importedActivity: [],
    briefing: { morning: [], ready: true, runsReady: true, calendarReady: true, quiet: true },
  };
}

const result = { faults: [], errors: [] };
let browser;
try {
  browser = await chromium.launch({ headless: true, channel: "chrome", args: ["--no-sandbox"] });
  const page = await browser.newPage();
  page.on("pageerror", (error) => result.errors.push(String(error)));
  await page.goto(origin + "/layout.html");
  await page.waitForFunction(() => window.__ready === true, null, { timeout: 8000 });
  for (const role of ["owner", "approver"]) {
    for (const size of viewports) {
      await page.setViewportSize({ width: size[0], height: size[1] });
      for (const name of pages) {
        const fault = await page.evaluate((payload) => {
          try { window.__render(payload.state); }
          catch (error) { return "render " + String(error && error.message || error); }
          const faults = [];
          function add(text) { if (faults.length < 6) faults.push(text); }
          function shown(el) {
            if (!el || el.closest("[hidden]")) return false;
            for (let node = el; node && node !== document.body; node = node.parentElement) {
              const style = getComputedStyle(node);
              if (style.display === "none" || style.visibility === "hidden") return false;
            }
            const box = el.getBoundingClientRect();
            return box.width > 1 && box.height > 1;
          }
          function overlaps(a, b) {
            const x = Math.min(a.right, b.right) - Math.max(a.left, b.left);
            const y = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
            return x > 2 && y > 2;
          }
          function visibleBox(el) {
            const raw = el.getBoundingClientRect();
            let left = raw.left, right = raw.right, top = raw.top, bottom = raw.bottom;
            for (let node = el.parentElement; node && node !== document.body; node = node.parentElement) {
              const style = getComputedStyle(node);
              const clipX = style.overflowX !== "visible";
              const clipY = style.overflowY !== "visible";
              if (!clipX && !clipY) continue;
              const clip = node.getBoundingClientRect();
              if (clipX) { left = Math.max(left, clip.left); right = Math.min(right, clip.right); }
              if (clipY) { top = Math.max(top, clip.top); bottom = Math.min(bottom, clip.bottom); }
              if (right - left <= 0 || bottom - top <= 0) return null;
            }
            const view = {
              left: Math.max(left, 0),
              right: Math.min(right, window.innerWidth),
              top: Math.max(top, 0),
              bottom: Math.min(bottom, window.innerHeight),
            };
            if (view.right - view.left <= 2 || view.bottom - view.top <= 2) return null;
            return view;
          }
          function stickyOf(node) {
            for (let n = node; n && n !== document.body; n = n.parentElement) {
              if (getComputedStyle(n).position === "sticky") return n;
            }
            return null;
          }
          function scrollerOf(el) {
            for (let n = el.parentElement; n; n = n.parentElement) {
              const style = getComputedStyle(n);
              if (/(auto|scroll)/.test(style.overflowX) || /(auto|scroll)/.test(style.overflowY)) return n;
            }
            return document.scrollingElement;
          }
          function sees(el, x, y) {
            if (x < 1 || y < 1 || x > window.innerWidth - 2 || y > window.innerHeight - 2) return false;
            const hit = document.elementFromPoint(x, y);
            return !!(hit && (hit === el || el.contains(hit) || hit.contains(el)));
          }
          function canReachX(el) {
            const box = el.getBoundingClientRect();
            const style = getComputedStyle(el);
            const boxSpills = box.right > window.innerWidth + 2 || box.left < -2;
            const textSpills = style.textOverflow !== "ellipsis"
              && !/^(INPUT|SELECT|TEXTAREA)$/.test(el.tagName)
              && el.scrollWidth > el.clientWidth + 2;
            if (!boxSpills && !textSpills) return true;
            for (let node = el.parentElement; node && node !== document.documentElement; node = node.parentElement) {
              const parent = getComputedStyle(node);
              if (/(auto|scroll)/.test(parent.overflowX) && node.scrollWidth > node.clientWidth + 2) return true;
            }
            return false;
          }
          function coveredBy(el) {
            const box = el.getBoundingClientRect();
            const stage = document.querySelector(".stage");
            const inStage = !!(stage && stage.contains(el));
            const limit = inStage ? stage.getBoundingClientRect() : { top: 0, bottom: window.innerHeight };
            const top = Math.max(box.top, limit.top, 0);
            const bottom = Math.min(box.bottom, limit.bottom, window.innerHeight);
            const left = Math.max(box.left, 0);
            const right = Math.min(box.right, window.innerWidth);
            if (bottom - top < 4 || right - left < 4) return "cut off";
            const x = Math.min(Math.max(left + Math.min((right - left) / 2, 12), 1), window.innerWidth - 2);
            const y = Math.min(Math.max(top + Math.min((bottom - top) / 2, 12), 1), window.innerHeight - 2);
            if (sees(el, x, y)) return "";
            const hit = document.elementFromPoint(x, y);
            const sticky = hit && stickyOf(hit);
            if (sticky && !sticky.contains(el) && !el.contains(sticky)) {
              const sbox = sticky.getBoundingClientRect();
              const midY = Math.min(Math.max((box.top + box.bottom) / 2, 1), window.innerHeight - 2);
              const midX = Math.min(Math.max((box.left + box.right) / 2, 1), window.innerWidth - 2);
              const spots = [
                [Math.min(Math.max(sbox.right + 4, box.left + 2), box.right - 2), midY],
                [Math.max(Math.min(sbox.left - 4, box.right - 2), box.left + 2), midY],
                [midX, Math.min(Math.max(sbox.bottom + 4, box.top + 2), box.bottom - 2)],
                [midX, Math.max(Math.min(sbox.top - 4, box.bottom - 2), box.top + 2)],
              ];
              for (const spot of spots) {
                if (spot[0] < box.left || spot[0] > box.right || spot[1] < box.top || spot[1] > box.bottom) continue;
                if (sees(el, spot[0], spot[1])) return "";
              }
              const scroller = scrollerOf(el);
              if (scroller) {
                const oldLeft = scroller.scrollLeft;
                const oldTop = scroller.scrollTop;
                if (box.right > sbox.right + 8) scroller.scrollLeft += (sbox.right + 8 - box.left);
                if (box.bottom > sbox.bottom + 8 && box.top < sbox.bottom) scroller.scrollTop += (sbox.bottom + 8 - box.top);
                const moved = el.getBoundingClientRect();
                const clear = sees(el, Math.min(Math.max(moved.left + 8, 1), moved.right - 2), Math.min(Math.max(moved.top + 8, 1), moved.bottom - 2));
                scroller.scrollLeft = oldLeft;
                scroller.scrollTop = oldTop;
                if (clear) return "";
              }
            }
            const cover = hit ? ((hit.innerText || hit.getAttribute("aria-label") || hit.tagName) + "").replace(/\s+/g, " ").trim().slice(0, 24) : "nothing";
            return cover || (hit ? hit.tagName : "nothing");
          }
          if (document.documentElement.scrollWidth > window.innerWidth + 2) add("page wider");
          const controls = [...document.querySelectorAll("#app button, #app a, #app input, #app select, #app textarea, #app h1, #app h2, #app h3")].filter(shown);
          for (const el of controls) {
            el.scrollIntoView({ block: "center", inline: "nearest" });
            const name = ((el.innerText || el.getAttribute("aria-label") || el.tagName) + "").replace(/\s+/g, " ").trim().slice(0, 24);
            const cover = coveredBy(el);
            if (cover === "cut off") { add("cut off " + name); break; }
            if (cover) { add("covered " + name + " by " + cover); break; }
            if (!canReachX(el)) { add("cut off " + name); break; }
          }
          window.scrollTo(0, 0);
          if (document.scrollingElement) {
            document.scrollingElement.scrollTop = 0;
            document.scrollingElement.scrollLeft = 0;
          }
          for (const node of document.querySelectorAll("#app *")) {
            if (node.scrollTop) node.scrollTop = 0;
            if (node.scrollLeft) node.scrollLeft = 0;
          }
          const cells = [...document.querySelectorAll("#app td, #app th")].filter(shown);
          for (const cell of cells) {
            const label = (cell.innerText || "").replace(/\s+/g, " ").trim();
            const box = cell.getBoundingClientRect();
            if (label && label.length <= 40 && box.height > 64 && getComputedStyle(cell).whiteSpace.indexOf("nowrap") !== -1) { add("word broken"); break; }
            if (!canReachX(cell)) { add("word cut"); break; }
          }
          const blocks = [...document.querySelectorAll("#app h1, #app h2, #app h3, #app p, #app li, #app td, #app th, #app .cal-grid, #app .cal-daylist")].filter((el) => {
            if (!shown(el)) return false;
            const text = (el.innerText || "").replace(/\s+/g, " ").trim();
            return !!text || el.matches(".cal-grid, .cal-daylist");
          });
          const seen = blocks.map((el) => visibleBox(el));
          let crossed = false;
          for (let i = 0; i < blocks.length && !crossed; i += 1) {
            const box = seen[i];
            if (!box) continue;
            for (let j = i + 1; j < blocks.length; j += 1) {
              if (blocks[i].contains(blocks[j]) || blocks[j].contains(blocks[i])) continue;
              const pinned = (el) => {
                const cell = el.closest("td, th");
                return !!(cell && cell.matches(":last-child") && getComputedStyle(cell).position === "sticky");
              };
              if (pinned(blocks[i]) || pinned(blocks[j])) continue;
              const other = seen[j];
              if (!other || !overlaps(box, other)) continue;
              const one = (blocks[i].innerText || blocks[i].className || "").replace(/\s+/g, " ").trim().slice(0, 24);
              const two = (blocks[j].innerText || blocks[j].className || "").replace(/\s+/g, " ").trim().slice(0, 24);
              const wide = Math.round(Math.min(box.right, other.right) - Math.max(box.left, other.left));
              const tall = Math.round(Math.min(box.bottom, other.bottom) - Math.max(box.top, other.top));
              add("overlap " + one + " / " + two + " " + wide + "x" + tall);
              crossed = true;
              break;
            }
          }
          if (payload.name === "contacts" || payload.name === "policies" || payload.name === "messages") {
            const layout = document.querySelector(".contacts-layout");
            const wide = window.innerWidth >= 1280;
            if (wide && layout) {
              const cards = [...layout.children].filter((el) => el.getBoundingClientRect().width > 0);
              if (cards.length >= 2 && cards[0].getBoundingClientRect().width + 8 < cards[1].getBoundingClientRect().width) add("narrow first");
            }
          }
          const listNames = ["contacts", "logins", "messages", "history", "alerts"];
          if (listNames.includes(payload.name)) {
            const rows = [...document.querySelectorAll("#app tbody tr, #app .table-card li, #app article")].filter((el) => {
              if (!shown(el)) return false;
              const text = (el.innerText || "").replace(/\s+/g, " ").trim();
              return text && !/Nothing in this tab yet|No messages yet|No alerts in this filter|That's every bill/.test(text);
            });
            if (!rows.length) add("no rows");
          }
          function thumbSeen(node) {
            const style = getComputedStyle(node);
            if (style.scrollbarWidth === "none") return false;
            const thumb = ((style.scrollbarColor || "").trim().toLowerCase().split(/\s+/)[0]) || "";
            if (!thumb || thumb === "auto" || thumb === "transparent") return false;
            const hex = /^#([0-9a-f]{8})$/.exec(thumb);
            if (hex && Number.parseInt(hex[1].slice(6), 16) < 102) return false;
            const rgba = /^rgba\(\s*\d+\s*,\s*\d+\s*,\s*\d+\s*,\s*([0-9.]+)\s*\)$/.exec(thumb);
            if (rgba && Number(rgba[1]) < 0.4) return false;
            return true;
          }
          for (const table of document.querySelectorAll("#app table")) {
            const cell = table.querySelector("tbody tr td:last-child");
            if (!cell || !shown(cell)) continue;
            const action = cell.querySelector("button, a");
            if (!action || !shown(action)) continue;
            const box = action.getBoundingClientRect();
            if (box.right > window.innerWidth + 2 || box.left < -2) { add("action hidden"); break; }
            const scroller = scrollerOf(action);
            if (scroller && scroller !== document.scrollingElement && scroller.scrollWidth > scroller.clientWidth + 2 && !thumbSeen(scroller)) {
              add("scrollbar hidden");
              break;
            }
          }
          if (payload.name === "calendar") {
            const grid = document.querySelector(".cal-grid");
            const list = document.querySelector(".cal-daylist");
            const body = document.querySelector(".cal-body");
            if (body && getComputedStyle(body).overflowY === "hidden") add("calendar clipped");
            if (grid && list && overlaps(grid.getBoundingClientRect(), list.getBoundingClientRect())) add("day list over month");
          }
          return faults.join("; ");
        }, { state: stateFor(name, role), name });
        if (fault) result.faults.push(role + " " + size[0] + "x" + size[1] + " " + name + " " + fault);
      }
    }
  }
} catch (error) {
  result.errors.push(String(error && error.stack || error));
} finally {
  if (browser) await browser.close();
  await new Promise((resolve) => server.close(resolve));
}
process.stdout.write("FIT " + JSON.stringify(result));
"""
    env = os.environ.copy()
    for key in ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "DBUS_SESSION_BUS_ADDRESS", "XDG_RUNTIME_DIR"):
        env.pop(key, None)
    env.update({
        "PLAYWRIGHT_ENTRY": str(PLAYWRIGHT),
        "STATIC_ROOT": str(ROOT / "static"),
        "FIT_PAGES": json.dumps(known),
        "FIT_SIZES": json.dumps(VIEWPORTS),
        "FIT_COMPANY": COMPANY,
        "FIT_VENDOR": VENDOR,
    })
    done = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        [NODE, "--input-type=module", "--eval", script],
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        env=env,
        check=False,
        timeout=420,
    )
    text = done.stdout
    assert "FIT " in text, (done.stderr or "")[-2000:] + (text or "")[-2000:]
    body = json.loads(text.split("FIT ", 1)[1])
    Path("/tmp/ab-g7-faults.json").write_text(json.dumps(body, indent=2), encoding="utf-8")  # noqa: S108  scratch log for this run
    assert body["errors"] == [], body["errors"]
    assert body["faults"] == [], body["faults"]
