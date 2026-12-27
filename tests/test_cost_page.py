"""The cost page and the developer guide use one list of dated prices.

The old setup line called a 2026-12-17 measurement "today's size" and showed
0.05 LCAI as a current about. Those sentences now carry the date they were
read. Today's Lightchain fee per job was not on the fee page, so it is left out.
"""

import html
from pathlib import Path

import costfacts
from demopolicy import DEMO_STAMP, STAMP_FEE
from lightchain import FEE_MILLI
from tests.test_api import _fresh

ROOT = Path(__file__).resolve().parents[1]
SHOWN = {
    "mistral-small:24b": 50,
    "qwen3.6:27b": 60,
    "gpt-oss:20b": 40,
    "qwen3-vl:30b": 80,
}


def test_cost_numbers_are_one_list():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    view = (ROOT / "static" / "js" / "view.js").read_text(encoding="utf-8")
    shared = (
        costfacts.AI_LINE,
        costfacts.SERVER_LINE,
        costfacts.MEASURE,
        costfacts.RATES,
        costfacts.FEES,
        costfacts.FEE_TODAY,
        costfacts.VISITOR,
        costfacts.NO_SUB,
        costfacts.MAKERS,
        DEMO_STAMP,
        STAMP_FEE,
    )
    for line in shared:
        assert line in readme
    for line in (costfacts.AI_LINE, costfacts.SERVER_LINE, costfacts.MEASURE):
        assert line in view
    assert "today's size" not in readme
    assert "today's size" not in view
    landing = view[view.index("function landing"):view.index("function demoTerms")]
    assert "Railway" not in landing
    for name, milli in SHOWN.items():
        assert FEE_MILLI[name] == milli
        assert name not in costfacts.FEES
    assert "0.05" in costfacts.FEES
    assert "2026-12-15" in costfacts.FEES
    assert "2026-12-17" in costfacts.MEASURE
    assert "2026-12-23" in costfacts.SERVER_LINE


def test_cost_page_states_the_stamp_fee(monkeypatch, tmp_path):
    demo = _fresh(monkeypatch, tmp_path, mode="demo", owner="")
    page = demo.get("/cost")
    assert page.status_code == 200
    raw = page.text
    text = html.unescape(raw)
    assert "<title>What it costs to run | Agent Betty</title>" in raw
    assert 'id="what-it-costs-to-run"' in text
    assert costfacts.VISITOR in text
    assert DEMO_STAMP in text
    assert STAMP_FEE in text
    demo_part, own_part = text.split("Running your own copy", 1)
    assert DEMO_STAMP in demo_part
    assert "real LCAI" not in demo_part
    assert STAMP_FEE in own_part
    assert costfacts.NO_SUB in text
    assert costfacts.MAKERS in text
    assert costfacts.FEE_TODAY in text
    assert "How Agent Betty uses your Lightchain key" not in text
    assert "The demo is free" not in text
    assert "completely free" not in text
    assert "https://docs.railway.com/pricing/plans" in raw
    assert "https://railway.com/pricing" in raw
    assert "https://lightscan.app/ai" in raw
    assert 'target="_blank"' in raw
    assert "Railway plan pages" in text
    assert "Lightchain fee list" in text
    assert "<h2>Trying this demo</h2>" in raw
    assert "<h2>Running your own copy</h2>" in raw
    assert "<h2>Betty's AI</h2>" in raw
    assert "<summary>Where these numbers come from</summary>" in raw
    assert "<details open" not in raw
    assert "If you turn the receipt stamp on." not in text
    assert text.count(costfacts.FEE_TODAY) == 1
    main = raw.split('<main class="public-text">', 1)[1].split("</main>", 1)[0]
    visible, _hidden = main.split("<details>", 1)
    assert "mistral-small" not in visible
    assert "549 MB" not in visible
    assert len(visible) < 1600
    assert len(main) < 4500
