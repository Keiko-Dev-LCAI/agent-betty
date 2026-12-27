"""Reachable controls: Stock opens quietly, user text stays in order, a press shows a result."""

import re
import shutil
import tempfile
from pathlib import Path

import pytest
from tests.bzutil import call_js, js_dir

ROOT = Path(__file__).resolve().parents[1]
NAME = "Ωmega Ελληνικά ✓ مرحبا 一二三 " + ("N" * 380)
HEBREW = "ספק חשבונות"


def _css():
    return (ROOT / "static/css/app.css").read_text(encoding="utf-8")


def _app():
    return (ROOT / "static/js/app.js").read_text(encoding="utf-8")


def _view():
    return (ROOT / "static/js/view.js").read_text(encoding="utf-8")


def _fn(source, name):
    start = source.split(f"function {name}", 1)[1]
    return start.split("\nfunction ", 1)[0].split("\nasync function ", 1)[0]


def test_stock_open_is_quiet_and_refresh_speaks():
    app = _app()
    fn = _fn(app, "refreshOffice")
    assert 'if (pressed) told("Connect a folder first (Settings > Office)")' in fn
    assert "const pressed" in fn
    assert fn.index("const pressed") < fn.index("if (pressed) told")
    assert "refreshOffice(false)" in app
    assert '"office-refresh": guard(refreshOffice)' in app
    script = r"""
import { renderScreen } from "./view.js";
const base = {
  screen: "app", page: "stock", pageId: "", today: "2026-12-25",
  config: { mode: "self-hosted", ai_mode: "mock" },
  me: { effective_role: "owner", role: "owner", status: "active" },
  docs: { bills: [], vendors: [], profile: { legal_name: "Harbor" }, contacts: [], sites: [], policies: [] },
  officeSupported: true, officeLost: false, officeHits: [], officeFiles: [],
  toasts: [], alertRows: [], activity: [],
};
const html = renderScreen(base);
if (!html.includes("Nothing is here yet")) throw new Error("empty text missing");
if (!html.includes("Settings, Office")) throw new Error("empty text has no settings link");
if (html.includes("Connect a folder first")) throw new Error("opening stock says the refresh sentence");
process.stdout.write("ok");
"""
    done = call_js(js_dir(Path(tempfile.mkdtemp(prefix="fi-js-"))), script)
    assert done.returncode == 0, done.stderr or done.stdout


def test_phone_hit_area_and_stage_can_scroll():
    css = _css()
    stage = css.split("\n.stage {", 1)[1].split("}", 1)[0]
    assert "overflow-y: auto" in stage
    assert "overflow: hidden" not in stage
    for selector in ("html", "body", "#app", ".stage"):
        for match in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
            names = [part.strip() for part in match.group(1).split(",")]
            if selector in names:
                assert "overflow: hidden" not in match.group(2), selector
    phone = css.split("@media (max-width: 760px)", 1)[1]
    # The desktop column is clipped so the stage scrolls. The phone column is not.
    phone_main = phone.split(".main {", 1)[1].split("}", 1)[0]
    assert "overflow: visible" in phone_main
    assert "overflow: hidden" not in phone_main
    assert "min-width: 44px" in phone
    assert "min-height: 44px" in phone
    assert "overflow-wrap: anywhere" in css
    assert "dir=\"auto\"" not in css
    assert 'max-width: min(36rem, calc(100vw - 2rem))' in css


def test_user_text_keeps_order_and_wraps(tmp_path):
    script = r"""
import { renderScreen } from "./view.js";
import { userText } from "./format.js";
const word = process.env.FI_NAME;
const hebrew = process.env.FI_HEBREW;
const isolated = userText(hebrew + " <script>");
if (!isolated.startsWith('<bdi dir="auto">')) throw new Error("no bdi");
if (isolated.includes("<script>")) throw new Error("not escaped");
if (!isolated.includes("&lt;script&gt;")) throw new Error("escape missing");
const state = {
  screen: "app", page: "contacts", pageId: "", today: "2026-12-25",
  config: { mode: "self-hosted", ai_mode: "mock" },
  me: { effective_role: "owner", role: "owner", status: "active", spending_limit_cents: 500000 },
  docs: {
    bills: [],
    vendors: [],
    contacts: [{ id: "c-omega", name: word, role: "buyer", phone: "", email: "", group: "employee" }],
    sites: [], policies: [], profile: { legal_name: "Harbor" },
  },
  contactTab: "all", toasts: [], alertRows: [], activity: [],
};
const contacts = renderScreen(state);
if (!contacts.includes('<bdi dir="auto">' + word.replace(/&/g, "&amp;"))) throw new Error("contact name not isolated");
state.page = "approvals";
state.docs.vendors = [{ id: "v-heb", legal_name: hebrew, active: true }];
state.docs.bills = [{ id: "b-heb", vendor_id: "v-heb", status: "Waiting approval", amount_cents: 1250, invoice_number: "H-1" }];
const approvals = renderScreen(state);
const nameAt = approvals.indexOf('<bdi dir="auto">' + hebrew);
const moneyAt = approvals.indexOf("$12.50");
if (nameAt < 0 || moneyAt < 0 || nameAt > moneyAt) throw new Error("name and amount order " + nameAt + " " + moneyAt);
const close = approvals.indexOf("</bdi>", nameAt);
if (close < 0 || close > moneyAt) throw new Error("amount inside the name");
state.page = "forms";
state.formDraft = { url: "https://pay.example/form", purpose: "W-9", vendor: "v-heb" };
const forms = renderScreen(state);
if (!forms.includes('id="form-vendor-details"')) throw new Error("no vendor details");
if (!forms.includes(hebrew)) throw new Error("vendor name missing");
if (!forms.includes("Pay site")) throw new Error("pay site missing");
if (!forms.includes("https://pay.example/form")) throw new Error("address wiped");
process.stdout.write("ok");
"""
    done = call_js(js_dir(tmp_path), script, {"FI_NAME": NAME, "FI_HEBREW": HEBREW})
    assert done.returncode == 0, done.stderr or done.stdout


def test_named_controls_show_a_result():
    app = _app()
    view = _view()
    mute = _fn(app, "muteBriefing")
    assert "Morning briefing muted." in mute
    assert "Morning briefing on." in mute
    assert "told(" in mute
    key = _fn(app, "testKey")
    assert "S.keyMessage" in key
    assert "keyMessage" in view
    assert "function jumpTo" in app
    assert "jump-mark" in app and "jump-mark" in _css()
    assert "That section is not on this page." in app
    assert 'data-action="form-vendor"' in view
    assert 'class="section-tabs"' in view
    saved = view.split("function reportsPage", 1)[1].split("function missing", 1)[0]
    chunk = saved.split('return `<div class="stack">', 1)[1]
    assert chunk.index("section-tabs") < chunk.index("table-card")
    addons = (ROOT / "static/js/addons.js").read_text(encoding="utf-8")
    assert "Developer guide" in addons
    assert "Dev guide" not in addons
    assert "/README.md#" in addons


def test_dev_guide_anchors_exist():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    script = r"""
import { ADDONS, headingId } from "./addons.js";
for (const card of ADDONS) {
  process.stdout.write(headingId(card.title) + "\t" + card.title + "\n");
}
"""
    parent = Path(tempfile.mkdtemp(prefix="fi-guide-"))
    try:
        done = call_js(js_dir(parent), script)
    finally:
        shutil.rmtree(parent, ignore_errors=True)
    assert done.returncode == 0, done.stderr or done.stdout
    for line in done.stdout.splitlines():
        anchor, title = line.split("\t", 1)
        assert f"### {title}" in readme
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") or "section"
        assert slug == anchor


def test_wheel_pass_needs_a_real_browser():
    """A wheel and elementFromPoint pass needs a Chrome box. This window does not start one."""
    pytest.skip("not run: needs a real browser on a screen")
