"""Shared text scale, and landing cards read from the add-on lists."""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = ROOT / "static/css/app.css"
VIEW = ROOT / "static/js/view.js"


def test_one_scale_replaces_fixed_type():
    css = CSS.read_text(encoding="utf-8")
    assert "font-size:" in css
    assert not re.search(r"font-size:\s*\d", css)
    assert not re.search(r"font-size:\s*[\d.]+rem", css)
    floors = {"--text": 16, "--help": 14, "--read": 13}
    for name, floor in floors.items():
        found = re.search(rf"{name}:\s*clamp\((\d+)px", css)
        assert found, name
        assert int(found.group(1)) >= floor
    for name in ("--title", "--title-2", "--space", "--gap"):
        assert f"{name}:" in css
    assert "max-width: 760px;" not in css
    assert "width: min(1180px" not in css
    assert ".narrow" in css
    assert "max-width: none" in css
    assert ".sheet-wrap {\n    flex: none;\n    min-height: 0;\n    max-height: none;\n    height: auto;\n    max-width: 100%;\n    overflow: auto;\n  }" in css


def test_landing_shares_spare_height_and_shows_the_build_once():
    css = CSS.read_text(encoding="utf-8")
    view = VIEW.read_text(encoding="utf-8")
    landing = view[view.index("function landing"):view.index("function terms")]
    assert "Build ${BUILD}" not in landing
    # The badge already says "sample data only". The landing must not repeat it as its own line.
    assert "sample data only" not in landing
    assert "DEMO: sample data only" in view
    assert 'class="hero-title"' in landing
    assert "margin-top: 3px" not in css
    assert "width: 1em;" in css
    assert "margin-top: calc((1lh - 1em) / 2);" in css
    assert ".hero-title, .hero-actions, .fact-group { margin-top: auto; }" in css
    assert ".idea-card > :last-child { margin-top: auto; }" in css
    assert "grid-template-rows: minmax(min-content, 1fr);" in css


def test_landing_cards_come_from_the_add_on_lists():
    view = VIEW.read_text(encoding="utf-8")
    # Built cards are already in the app. The landing must pass the feature list or it counts them as ideas.
    assert "landingAddons(s.config && s.config.features)" in view
    assert "landingAddons()" not in view
    assert "Add-ons you can build →" not in view
    assert "Betty drafts a post" not in view
    assert "Kelp counter" not in view
    script = r"""
import { landingAddons, landingAddonsFrom, ADDONS, ADDON_GROUPS, ADDON_TAG } from "./static/js/addons.js";
function esc(text) {
  return String(text ?? "").replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[ch]));
}
const html = landingAddons();
if (!html.includes("See all " + ADDONS.length + " ideas")) throw new Error("count");
if (!html.includes(ADDON_TAG)) throw new Error("tag");
for (const [id, label] of ADDON_GROUPS) {
  const first = ADDONS.find((card) => card.group === id);
  if (!html.includes('href="/addons#addon-' + id + '"')) throw new Error("href");
  if (!html.includes(esc(label)) || !html.includes(esc(first.title)) || !html.includes(esc(first.does))) throw new Error("card");
}
const made = landingAddonsFrom(
  [["tide", "Tide desk"]],
  [{ group: "tide", title: "Kelp counter", does: "Counts the morning trays." }],
  "Sketch only. Build it in your copy."
);
const need = [
  "Tide desk",
  "Kelp counter",
  "Counts the morning trays.",
  "Sketch only. Build it in your copy.",
  'href="/addons#addon-tide"',
  "See all 1 ideas",
];
for (const item of need) {
  if (!made.includes(item)) throw new Error("made");
}
if (made.includes(ADDONS[0].title)) throw new Error("mixed");
const features = [
  { id: "alerts", name: "Alerts", href: "#/alerts" },
  { id: "companies", name: "Companies", href: "/" },
];
const live = landingAddons(features);
const built = ADDONS.filter((card) => card.feature === "alerts" || card.feature === "companies");
if (!live.includes("See all " + (ADDONS.length - built.length) + " ideas")) throw new Error("built counted");
for (const card of built) {
  if (live.includes(card.title)) throw new Error("built listed");
}
process.stdout.write("ok");
"""
    ran = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        ["node", "--input-type=module", "--eval", script],  # noqa: S607  the program name is a fixed tool, not a request value
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"
