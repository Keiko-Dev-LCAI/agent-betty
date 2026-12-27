"""Calendar colours are classes. The rendered page has no style attributes."""

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_calendar_colours_are_classes_in_month_and_week():
    script = r"""
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { calendarPage, LINK_COLOURS } from "./static/js/calendar.js";

const css = fs.readFileSync("./static/css/app.css", "utf8");
for (let i = 0; i < LINK_COLOURS.length; i += 1) {
  const hex = LINK_COLOURS[i];
  if (!css.includes(`.cal-tone-${i} { border-left-color: ${hex};`)) throw new Error("missing border class");
  if (!css.includes(`.cal-swatch.cal-tone-${i} { background: ${hex};`)) throw new Error("missing swatch class");
}
function state(view) {
  return {
    today: "2026-12-22",
    calView: view,
    calCursor: "2026-12-22",
    calDay: "2026-12-22",
    calFilters: { bills: false, appointments: true, reminders: false },
    docs: {
      bills: [], events: [], profile: { timezone: "UTC" }, vendors: [],
      calendar_links: [
        { id: "glaze", name: "Glaze bench", color: LINK_COLOURS[2] },
        { id: "rack", name: "Rack bench", color: LINK_COLOURS[4] },
      ],
    },
    calFeeds: {
      glaze: { events: [{ title: "Glaze check", date: "2026-12-22", all_day: true }] },
      rack: { events: [{ title: "Rack count", date: "2026-12-22", all_day: true }] },
    },
    me: { role: "owner", effective_role: "owner" },
  };
}
function rgb(hex) {
  const n = parseInt(hex.slice(1), 16);
  return `rgb(${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255})`;
}
const month = calendarPage(state("month"));
const week = calendarPage(state("week"));
for (const html of [month, week]) {
  if (/style\s*=/i.test(html)) throw new Error("rendered calendar has a style attribute");
  if (!html.includes("cal-tone-2") || !html.includes("cal-tone-4")) throw new Error("colour class missing");
  if (!html.includes("Glaze check") || !html.includes("Rack count")) throw new Error("link text missing");
}
const require = createRequire("/tmp/ab-guard-node/node_modules/playwright/package.json");
const { chromium } = require("playwright");
const root = path.resolve("static");
const server = http.createServer((req, res) => {
  const url = new URL(req.url || "/", "http://127.0.0.1");
  if (url.pathname === "/month") {
    res.setHeader("content-type", "text/html; charset=utf-8");
    res.end(`<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="style-src 'self'"><link rel="stylesheet" href="/css/app.css"><body>${month}</body>`);
    return;
  }
  if (url.pathname === "/week") {
    res.setHeader("content-type", "text/html; charset=utf-8");
    res.end(`<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="style-src 'self'"><link rel="stylesheet" href="/css/app.css"><body>${week}</body>`);
    return;
  }
  const file = path.resolve(root, decodeURIComponent(url.pathname).replace(/^\/+/, ""));
  if (!file.startsWith(root + path.sep) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) {
    res.statusCode = 404;
    res.end("missing");
    return;
  }
  res.setHeader("content-type", "text/css");
  fs.createReadStream(file).pipe(res);
});
await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
const port = server.address().port;
const browser = await chromium.launch({ headless: true, args: ["--no-sandbox"] });
const violations = [];
try {
  for (const view of ["month", "week"]) {
    const page = await browser.newPage();
    page.on("console", (msg) => {
      if (/content security policy/i.test(msg.text())) violations.push(msg.text());
    });
    page.on("pageerror", (err) => violations.push(String(err)));
    await page.goto(`http://127.0.0.1:${port}/${view}`);
    const border = await page.locator("li.cal-tone-2").first().evaluate((el) => getComputedStyle(el).borderLeftColor);
    const dot = await page.locator(".cal-swatch.cal-tone-4").first().evaluate((el) => getComputedStyle(el).backgroundColor);
    if (border !== rgb(LINK_COLOURS[2])) throw new Error("border colour was not shown");
    if (dot !== rgb(LINK_COLOURS[4])) throw new Error("swatch colour was not shown");
    await page.close();
  }
} finally {
  await browser.close();
  server.close();
}
if (violations.length) throw new Error("csp");
"""
    ran = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        ["node", "--input-type=module", "--eval", script],  # noqa: S607  the program name is a fixed tool, not a request value
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert ran.returncode == 0, ran.stderr or ran.stdout
