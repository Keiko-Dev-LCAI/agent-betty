"""The desk still opens when the suffix list is blocked."""

import json
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node") or "/usr/bin/node"
PLAYWRIGHT = Path("/tmp/ab-guard-node/node_modules/playwright/index.js")  # noqa: S108  this path is the named scratch file for this check


def test_the_desk_opens_when_the_suffix_list_is_blocked(tmp_path):
    if not PLAYWRIGHT.is_file():
        raise AssertionError("playwright is not installed")
    script = r"""
import { createRequire } from "module";
import { createServer } from "http";
import { readFileSync } from "fs";
import { extname, join } from "path";

const require = createRequire(process.env.PLAYWRIGHT_ENTRY);
const { chromium } = require(process.env.PLAYWRIGHT_ENTRY);
const root = process.env.STATIC_ROOT;
const types = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".png": "image/png" };
const pageHtml = `<!doctype html><html><head><meta charset="utf-8"></head><body><div id="app"></div>
<script type="module">
import { renderScreen } from "/js/view.js";
import { planIntake } from "/js/intake.js";
const vendors = [{ id: "v1", legal_name: "Harbor", pay_site: "https://pay.marlowtiles.com" }];
const text = ["Harbor", "Invoice HS-1", "Amount $5.00", "Pay at other-billing.com"].join(String.fromCharCode(10));
document.getElementById("app").innerHTML = renderScreen({
  screen: "landing",
  config: { mode: "demo", stay_hours: 24 },
  terms: [],
  tour: null,
});
window.__plan = () => planIntake({
  guess: { vendor: "Harbor", invoice: "HS-1", amount: "5.00" },
  text,
  failed: false,
  vendors,
});
window.__ready = true;
</script></body></html>`;
const server = createServer((req, res) => {
  const name = decodeURIComponent((req.url || "/").split("?")[0]);
  if (name === "/desk.html") {
    res.setHeader("content-type", "text/html; charset=utf-8");
    res.end(pageHtml);
    return;
  }
  if (name.includes("..")) { res.statusCode = 404; res.end(""); return; }
  const file = join(root, name.replace(/^[/]+/, ""));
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
const result = { errors: [], loads: 0, shown: "", first: null, second: null };
let browser;
try {
  browser = await chromium.launch({ headless: true, channel: "chrome", args: ["--no-sandbox"] });
  const page = await browser.newPage();
  await page.route("**/lists/public_suffix_list.dat", async (route) => {
    result.loads += 1;
    await route.abort();
  });
  page.on("pageerror", (error) => result.errors.push(String(error)));
  await page.goto(origin + "/desk.html", { waitUntil: "domcontentloaded" });
  await page.waitForFunction(() => window.__ready === true, null, { timeout: 8000 });
  result.shown = await page.locator("#app").innerText();
  result.afterOpen = result.loads;
  result.first = await page.evaluate(async () => {
    const plan = await window.__plan();
    return { kind: plan && plan.kind, warn: !!(plan && plan.read && plan.read.vendorWarn), line: (plan && plan.read && plan.read.payLine) || "" };
  });
  result.afterFirst = result.loads;
  result.second = await page.evaluate(async () => {
    const plan = await window.__plan();
    return { kind: plan && plan.kind, warn: !!(plan && plan.read && plan.read.vendorWarn), line: (plan && plan.read && plan.read.payLine) || "" };
  });
  result.afterSecond = result.loads;
} catch (error) {
  result.errors.push(String(error && error.stack || error));
} finally {
  if (browser) await browser.close();
  await new Promise((resolve) => server.close(resolve));
}
process.stdout.write("DESK " + JSON.stringify(result));
"""
    env = os.environ.copy()
    for key in ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "DBUS_SESSION_BUS_ADDRESS", "XDG_RUNTIME_DIR"):
        env.pop(key, None)
    env.update({
        "PLAYWRIGHT_ENTRY": str(PLAYWRIGHT),
        "STATIC_ROOT": str(ROOT / "static"),
    })
    done = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        [NODE, "--input-type=module", "--eval", script],
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        env=env,
        check=False,
        timeout=120,
    )
    text = done.stdout
    assert "DESK " in text, (done.stderr or "")[-2000:] + (text or "")[-2000:]
    body = json.loads(text.split("DESK ", 1)[1])
    assert body["errors"] == [], body["errors"]
    assert "helps your business pay its bills" in body["shown"]
    assert body["afterOpen"] == 0, body
    assert body["first"]["kind"] == "draft", body["first"]
    assert body["first"]["warn"] is True, body["first"]
    assert "other-billing.com" in body["first"]["line"]
    assert body["afterFirst"] >= 1, body
    assert body["second"]["warn"] is True, body["second"]
    assert body["afterSecond"] > body["afterFirst"], body
