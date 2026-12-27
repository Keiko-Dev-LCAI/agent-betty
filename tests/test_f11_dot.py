"""An unknown browser and the tour show no dot. Down has words."""

from pathlib import Path

from tests.bzutil import call_js, js_dir

ROOT = Path(__file__).resolve().parents[1]


def test_browser_dot_is_quiet_until_the_state_is_known(tmp_path):
    folder = js_dir(tmp_path)
    script = r"""
const { renderScreen } = await import("./view.js");
const { tourView } = await import("./tour.js");

function must(ok, label) {
  if (!ok) throw new Error(label);
}

const touring = renderScreen(tourView({ config: { mode: "demo", ai_mode: "live" }, browserHealth: "down" }, 0));
must(!touring.includes("browser-dot"), "tour dot");
must(!touring.includes("Browser down"), "tour words");

const unknown = tourView({ config: { mode: "demo" } }, 0);
unknown.tour = null;
unknown.browserHealth = "";
const quiet = renderScreen(unknown);
must(!quiet.includes("browser-dot"), "unknown dot");

const down = tourView({ config: { mode: "demo" } }, 0);
down.tour = null;
down.browserHealth = "down";
const shown = renderScreen(down);
must(shown.includes("browser-dot down"), "down dot");
must(shown.includes("Browser down"), "down words");

const up = tourView({ config: { mode: "demo" } }, 0);
up.tour = null;
up.browserHealth = "up";
const fine = renderScreen(up);
must(fine.includes("browser-dot up"), "up dot");
must(!fine.includes("Browser down"), "up words");
process.stdout.write("ok");
"""
    ran = call_js(folder, script, timeout=40)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"
    assert "browser-dot" in (ROOT / "static/js/view.js").read_text(encoding="utf-8")
