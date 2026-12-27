"""Empty stock says where rows come from. Draft a reorder waits for a low row."""

import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node") or "/usr/bin/node"


def _function(text, name):
    marker = f"function {name}("
    start = text.index(marker)
    return text[start:text.index("\nfunction ", start + 1)]


def test_empty_stock_points_at_the_spreadsheet_and_hides_reorder():
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    page = _function(view, "stockPage")
    assert "Press Draft a reorder" not in page
    assert "The Owner adds stock." not in page
    assert "Stock comes from a connected office spreadsheet." in page
    assert 'href="#/settings/office"' in page
    assert "Settings, Office spreadsheets" in page
    assert "The Owner connects an office spreadsheet." in page
    assert "owner && needsReorder" in page
    assert "shortfallOf(row)" in page
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    assert "function shortfallOf(" not in app
    assert "shortfallOf" in app


def test_shortfall_is_the_reorder_count():
    script = r"""
import { shortfallOf } from "./static/js/office.js";
const cases = [
  [{ quantity_on_hand: "5", reorder_point: "2" }, 0],
  [{ quantity_on_hand: "1", reorder_point: "4" }, 3],
  [{ quantity_on_hand: "0", reorder_point: "" }, 1],
  [{ quantity_on_hand: "", reorder_point: "2" }, 0],
  [{ quantity_on_hand: "1", reorder_point: "4", quantity_on_order: "2" }, 1],
  [{ quantity_on_hand: "1", reorder_point: "4", quantity_on_order: "5" }, 0],
  [{ quantity_on_hand: "0", reorder_point: "", quantity_on_order: "2" }, 0],
];
const bad = cases.filter(([row, want]) => shortfallOf(row) !== want);
if (bad.length) throw new Error("shortfall");
process.stdout.write("ok");
"""
    done = subprocess.run(
        [NODE, "--input-type=module", "--eval", script],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout == "ok"
