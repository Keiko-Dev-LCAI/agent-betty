"""The tour opens the sample desk for a signed-out visitor and a signed-in one.

The old test required a landing render with tour step 0 to include the title
"Dashboard" and the corner card. That was the bug: the box sat on the front
page and never opened a screen. The tour now draws the app's own screens from
a memory copy of the sample company.
"""

from tests.bzutil import call_js, js_dir


def test_the_tour_opens_sample_screens_without_a_wallet(tmp_path):
    folder = js_dir(tmp_path)
    script = r"""
const memory = () => {
  const data = new Map();
  return {
    getItem: (key) => (data.has(key) ? data.get(key) : null),
    setItem: (key, value) => data.set(key, String(value)),
    removeItem: (key) => data.delete(key),
    key: (index) => [...data.keys()][index] ?? null,
    get length() { return data.size; },
  };
};
globalThis.localStorage = memory();
globalThis.sessionStorage = memory();
const el = () => ({
  style: {},
  dataset: {},
  classList: { add() {}, remove() {} },
  setAttribute() {},
  addEventListener() {},
  append() {},
  querySelector() { return null; },
  querySelectorAll() { return []; },
});
const appNode = el();
Object.defineProperty(appNode, "innerHTML", {
  set(value) { this.html = String(value); },
  get() { return this.html || ""; },
});
globalThis.document = {
  getElementById: (id) => (id === "app" ? appNode : null),
  activeElement: null,
  createElement: () => el(),
  querySelector: () => null,
  querySelectorAll: () => [],
  addEventListener() {},
};
globalThis.window = globalThis;
globalThis.addEventListener ||= () => {};
globalThis.matchMedia = () => ({ matches: false });
const { tourOpen } = await import("./app.js");
const { renderScreen } = await import("./view.js");
const { TOUR_STEPS, tourView } = await import("./tour.js");
const closed = tourOpen("self-hosted");
if (closed.step !== null || !String(closed.error).includes("not the demo")) throw new Error(JSON.stringify(closed));
const opened = tourOpen("demo");
if (opened.step !== 0 || opened.error) throw new Error(JSON.stringify(opened));
const quiet = renderScreen({ screen: "landing", config: { mode: "demo" }, tour: null });
if (quiet.includes("Step 1 of 7") || !quiet.includes("Take the 2-minute tour")) throw new Error("quiet");
const boxed = renderScreen({ screen: "landing", config: { mode: "demo" }, tour: 0 });
if (boxed.includes("tour-tip") || boxed.includes("Step 1 of 7")) throw new Error("box on the front page");
const signedIn = {
  screen: "app",
  today: "2026-12-22",
  config: { mode: "demo" },
  docs: { bills: [{ id: "sentinel-bill", invoice_number: "SENTINEL-9" }], profile: { legal_name: "Sentinel Co" }, vendors: [], logins: [] },
};
const frozen = JSON.stringify(signedIn.docs);
if (TOUR_STEPS.length !== 7) throw new Error("steps");
for (let index = 0; index < TOUR_STEPS.length; index += 1) {
  const step = TOUR_STEPS[index];
  const html = renderScreen(tourView(signedIn, index));
  if (!html.includes("tour-tip") || !html.includes(`Step ${index + 1} of 7`) || !html.includes(step.title)) throw new Error("card " + index);
  if (!html.includes('data-action="tour-next"') || !html.includes('data-action="tour-back"') || !html.includes("Skip tour")) throw new Error("buttons " + index);
  const tipAt = html.indexOf('class="tour-tip"');
  const tip = html.slice(tipAt, html.indexOf("Skip tour", tipAt));
  if (!tip.includes("Sample company, pretend money")) throw new Error("sample line " + index);
  if (tip.includes("Pretend money. No real payment is made.")) throw new Error("tour box repeats the pretend line " + index);
  if (html.includes("live Lightchain jobs") || html.includes("lightscan") || html.includes("worker")) throw new Error("old words " + index);
  if (html.includes("SENTINEL-9") || html.includes("Sentinel Co")) throw new Error("read signed-in company " + index);
  if (index === 0 && (!html.includes("morning-hello") || html.includes("Still loading"))) throw new Error("morning");
  if (index === 1 && !html.includes("invoice-card")) throw new Error("bill");
  if (index === 2 && (!html.includes("stamp-on-card") || !html.includes(">Receipt<"))) throw new Error("paid");
  if (index === 3 && !html.includes('id="reconcile-file"')) throw new Error("reconcile");
  if (index === 4 && (!html.includes('data-tour-spot="ask"') || !html.includes("tour-tip"))) throw new Error("ask");
  if (index === 5 && !html.includes("vendor-name")) throw new Error("list");
  if (index === 6 && !html.includes("Agent inbox")) throw new Error("inbox");
  if (index === 0 && !html.includes('data-action="tour-back" disabled')) throw new Error("back");
  if (index === 6 && !html.includes(">Done<")) throw new Error("done");
}
if (JSON.stringify(signedIn.docs) !== frozen) throw new Error("wrote signed-in company");
const offered = renderScreen({ screen: "landing", config: { mode: "demo" }, tour: null, tourDoneOffer: true });
if (!offered.includes("Sign in to use your own company")) throw new Error("offer");
process.stdout.write("ok");
"""
    ran = call_js(folder, script, timeout=40)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"
