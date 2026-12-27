"""A dropped file is saved before it is read, under the same id."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _fn(source, name):
    marker = f"async function {name}("
    start = source.index(marker)
    nxt = source.find("\nasync function ", start + len(marker))
    return source[start:nxt if nxt != -1 else len(source)]


def test_the_same_id_is_saved_before_the_paper_is_read():
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    take = _fn(app, "takeIntakeFile")
    draft = _fn(app, "saveIntakeDraft")
    finish = _fn(app, "finishIntakeRead")
    settle = _fn(app, "settleIntake")
    resume = _fn(app, "resumeReadingDrafts")
    unread = _fn(app, "markIntakeUnread")
    again = _fn(app, "readDraftAgain")
    assert "bill_id: id" in take
    assert "saveIntakeDraft(file, null, id, sha)" in take
    assert take.index("saveIntakeDraft(") < take.index("finishIntakeRead(")
    assert "readPaper" not in take
    assert "/api/bills/seen" not in again
    assert "bytesFromKeptFile" in again
    assert "const billId = id ||" in draft
    assert 'status: "Draft"' in draft
    assert 'read_state: plan ? "" : "Reading"' in draft
    assert "file_sha" in draft
    assert 'saveNew("bill"' in draft
    assert "readPaper" in finish
    assert "readIntakeGuess" in finish
    assert "settleIntake(" in finish
    assert "markIntakeUnread" in finish
    assert 'saveExisting("bill"' in settle
    assert 'plan.kind === "drawer"' in settle
    assert "markIntakeUnread" in settle
    assert 'row.read_state === "Reading"' in resume
    assert "read_note" in unread
    assert "oneReadSentence" in unread
    assert "Read it again" in view
    assert 'data-action="read-again"' in view
    assert 'bill.read_state === "Reading" ? "Reading"' in view
    assert 'status: "Reading"' not in app
