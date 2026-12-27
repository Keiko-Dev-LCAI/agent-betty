import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "..");
const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const pageMod = await import(pathToFileURL(path.join(root, "extension", "page.js")).href);
const guard = await import(pathToFileURL(path.join(root, "extension", "guard.js")).href);
const { outlineInPage, actInPage } = pageMod;

function fail(message) {
  console.log("FAIL " + message);
  process.exitCode = 1;
}

const packedAct = new Function(
  "packed",
  `const act = ${actInPage.toString()}; return act(packed.action, packed.ref, packed.text);`,
);

async function act(action, ref, text) {
  return page.evaluate(packedAct, { action, ref: ref || "", text: text || "" });
}

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });

try {
  await page.setContent(`<!doctype html><title>Cedar hours</title>
    <h2>Notes</h2>
    <button type="button" id="save">Save draft</button>
    <h2>Hours</h2>
    <a href="#help">Help</a>
    <h2>Schedule</h2>
    <button type="submit" id="send">Send 18.40</button>
    <button type="button" role="switch" aria-checked="true" id="enrolled">Anslut</button>
    <label>Clerk <input type="email" autocomplete="username"></label>`);
  await page.evaluate(() => {
    window.__send = 0;
    document.getElementById("send").addEventListener("click", () => { window.__send += 1; });
  });
  const outline = await page.evaluate(outlineInPage);
  const schedule = (outline.headings || [])[2];
  const send = (outline.buttons || []).find((button) => button.text === "Send 18.40");
  if (!schedule || schedule.text !== "Schedule" || !send || !send.ref) fail("outline missed the schedule control");
  if (String(schedule.ref).startsWith("n:") || String(send.ref).startsWith("id:")) fail("outline used a positional ref");
  const missed = await act("click", schedule.ref, "");
  const sends = await page.evaluate(() => window.__send);
  if (!missed || missed.ok !== true || sends !== 0) fail("the schedule stamp clicked the send button");
  const indexed = await act("click", "n:3", "");
  if (!indexed || indexed.ok !== false) fail("an index ref was accepted");
  const hit = await act("click", send.ref, "");
  const after = await page.evaluate(() => window.__send);
  if (!hit || hit.ok !== true || after !== 1) fail("the send stamp did not click send");
  const again = await page.evaluate(outlineInPage);
  const stale = await act("click", send.ref, "");
  const fresh = (again.buttons || []).find((button) => button.text === "Send 18.40");
  const sendsAgain = await page.evaluate(() => window.__send);
  if (!stale || stale.ok !== true || sendsAgain !== 2) fail("a ref from the previous outline did not click");
  if (!fresh || fresh.ref !== send.ref) fail("a new outline did not reuse the stamp");
  const enrolled = (again.buttons || []).find((button) => button.text === "Anslut");
  if (!enrolled || enrolled.aria_checked !== "true") fail("the switch state was dropped");
  await page.evaluate(() => {
    const old = document.getElementById("send");
    const neu = old.cloneNode(true);
    neu.removeAttribute("data-ab-ref");
    old.replaceWith(neu);
    neu.addEventListener("click", () => { window.__send += 1; });
  });
  const rebuilt = await act("click", send.ref, "");
  const sendsRebuilt = await page.evaluate(() => window.__send);
  if (!rebuilt || rebuilt.ok !== true || sendsRebuilt !== 3) fail("a rebuilt control with one fingerprint did not keep its stamp");
  await page.evaluate(() => {
    const neu = document.getElementById("send");
    const twin = neu.cloneNode(true);
    twin.id = "send-twin";
    twin.removeAttribute("data-ab-ref");
    neu.removeAttribute("data-ab-ref");
    neu.parentElement.append(twin);
  });
  const ambiguous = await act("click", send.ref, "");
  const sendsAmbiguous = await page.evaluate(() => window.__send);
  if (!ambiguous || ambiguous.ok !== false || sendsAmbiguous !== 3) fail("a shared fingerprint was clicked");

  await page.setContent(`<!doctype html><title>Sign in</title>
    <label>Kennwort <input type="password" autocomplete="current-password" value="fjord-lamp-77"></label>
    <label>Copy <input type="text" value="fjord-lamp-77"></label>
    <label>Due <input type="number" inputmode="decimal" value="18.40"></label>
    <input type="hidden" name="shelf" value="shelf-tag-4419">`);
  const secretPage = await page.evaluate(outlineInPage);
  if (JSON.stringify(secretPage).includes("fjord-lamp-77")) fail("a secret reached the outline");
  const password = (secretPage.fields || []).find((field) => field.type === "password");
  const copy = (secretPage.fields || []).find((field) => field.label.startsWith("Copy"));
  const due = (secretPage.fields || []).find((field) => field.inputmode === "decimal");
  if (!password || password.value !== "••••" || !copy || copy.value !== "••••") fail("a copied secret stayed visible");
  if (!due || due.value !== "18.40") fail("the amount field was hidden");
  if (JSON.stringify(secretPage).includes("shelf-tag-4419")) fail("a hidden input reached the outline");
  if (guard.amountStop(secretPage, 1841) !== "amount") fail("a different amount was allowed");
  if (guard.amountStop({ fields: [{ type: "text", inputmode: "decimal", value: "18.41" }] }, 1841) !== "") {
    fail("the bill amount was stopped");
  }
  if (guard.amountStop({ fields: [{ type: "text", inputmode: "decimal", value: "4.10" }] }, 1841) !== "") {
    fail("inputmode was treated as an amount");
  }
  if (!guard.secretFits(password, "password")) fail("a password field was refused");
  if (guard.secretFits(due, "username") || guard.secretFits(due, "password")) fail("an amount field accepted a login");
  const typed = await act("type_secret", due.ref, "not-typed");
  if (!typed || typed.ok !== false) fail("a secret was typed into the amount field");
  await page.setContent(`<!doctype html><title>Sign in</title>
    <label>Kennwort <input id="pw" type="password" autocomplete="current-password"></label>`);
  const blank = await page.evaluate(outlineInPage);
  const pw = (blank.fields || []).find((field) => field.type === "password");
  if (!pw || !pw.ref) fail("the password field was missing");
  const wrote = await act("type_secret", pw.ref, "harbor-wick-2208");
  if (!wrote || wrote.ok !== true) fail("the password was not typed");
  await page.evaluate(() => { document.getElementById("pw").type = "text"; });
  const shown = await page.evaluate(outlineInPage);
  if (JSON.stringify(shown).includes("harbor-wick-2208")) fail("a shown secret reached the outline");
  const revealed = (shown.fields || []).find((field) => field.label.startsWith("Kennwort"));
  if (!revealed || revealed.value !== "••••") fail("a shown secret was left visible");

  const run = { runId: "run-cedar", amountCents: 1841 };
  const future = Date.now() / 1000 + 60;
  const stopped = guard.commandStale({
    op: "act",
    run_id: "run-cedar",
    expires_at: future,
    payload: { decision: { kind: "stop", rule: "bank_readonly" }, host: "harbor-ledger.example" },
  }, run);
  if (stopped !== "bank_readonly") fail("a server stop was ignored");
  const named = guard.commandStale({
    op: "act",
    run_id: "run-cedar",
    expires_at: future,
    payload: { decision: { kind: "allowed" } },
  }, { ...run, host: "north-bank.example" });
  if (named) fail("a host name was treated as a bank rule");
  const late = guard.commandStale({
    op: "act",
    run_id: "run-cedar",
    expires_at: Date.now() / 1000 - 120,
    payload: { decision: { kind: "allowed" } },
  }, run);
  if (late !== "expired") fail("a two minute old command was accepted");
  const other = guard.commandStale({
    op: "act",
    run_id: "run-other",
    expires_at: future,
    payload: { decision: { kind: "allowed" } },
  }, run);
  if (other !== "run") fail("a command for another run was accepted");
  const kept = guard.commandStale({
    op: "act",
    run_id: "run-cedar",
    expires_at: 1,
    ttl_s: 30,
    received_mono: 5000,
    payload: { decision: { kind: "pass" } },
  }, run, 8000);
  if (kept) fail("a fresh ttl was expired by the wall clock");
  const aged = guard.commandStale({
    op: "act",
    run_id: "run-cedar",
    expires_at: Date.now() / 1000 + 600,
    ttl_s: 30,
    received_mono: 5000,
    payload: { decision: { kind: "allowed" } },
  }, run, 5000 + 31000);
  if (aged !== "expired") fail("a command past its ttl ran");
  const closed = guard.commandStale({
    op: "close",
    run_id: "run-cedar",
    expires_at: 1,
    ttl_s: 30,
    received_mono: 5000,
    payload: { decision: { kind: "pass" } },
  }, null, 8000);
  if (closed) fail("close was refused after the run was gone");
  if (!process.exitCode) console.log("PASS extension guards");
} catch (error) {
  fail(String(error && error.message || error).slice(0, 300));
}
await browser.close();
