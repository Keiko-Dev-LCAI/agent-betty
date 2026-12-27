"""A saved form stays on the desk list that History reads."""

from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "static" / "js" / "app.js"


def test_saved_form_is_on_the_desk_list():
    text = APP.read_text(encoding="utf-8")
    start = text.index("const DOC_LISTS = {")
    block = text[start:text.index("};", start)]
    assert text.count("const DOC_LISTS") == 1
    assert 'form: "forms"' in block
    assert 'report: "reports"' in block
    assert "const bucket = DOC_LISTS[row.kind]" in text
    assert "const bucket = DOC_LISTS[kind]" in text
    assert "const bucket = { vendor:" not in text
