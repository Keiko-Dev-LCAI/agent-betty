"""Every letter stays, with its own line, including after a reload."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _fn(source, name):
    marker = f"async function {name}("
    start = source.index(marker)
    nxt = source.find("\nasync function ", start + len(marker))
    return source[start:nxt if nxt != -1 else len(source)]


def test_every_letter_keeps_its_own_line():
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    finish = _fn(app, "finishIntakeRead")
    settle = _fn(app, "settleIntake")
    send = _fn(app, "sendIntakeLetter")
    lines = view.split("function intakeLetterLines", 1)[1].split("function intakeBar", 1)[0]
    assert "settleIntake(" in finish
    assert "bill.letter = true" in settle
    assert "keepLetter(bill)" in settle
    assert "throwReadingDraft" not in finish
    assert "throwReadingDraft" not in settle
    assert "S.intakeLetter =" not in app
    assert "S.intakeLetters = []" in app
    assert "if (obj.letter) keepLetter(obj);" in app
    assert "intakeLetters" in lines
    assert 'data-action="intake-drawer"' in lines
    assert "data-id=" in lines
    assert "Send to a drawer" in lines
    assert "el.dataset.id" in send
    assert "letterFile(letter)" in send
    assert "S.paperLetterId = letter.id" in send
    assert "forgetLetter(sentLetter)" in app
