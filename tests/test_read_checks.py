"""A bill is checked against the paper, and a second tab can still read the answer.

The guess comes from the model's answer. The text comes from the paper.
A letter, a failed reading, and a reading with no amount leave "Reading".
Saved work keeps its answer for the other tab, then the sweep clears it.
An interrupt is a flag. Try again opens the helper before it presses the button.
"""

import json
import time
from pathlib import Path

from tests.test_duplicate_page import _person, _reload
from tests.test_place_work import (
    _Boot,
    _ask,
    _bills,
    _context,
    _launch,
    _result_text,
    _seal,
    _see,
    _skip_without_browser,
    _wait_queued,
)
from tests.test_still_running import _fresh_page


ROOT = Path(__file__).resolve().parents[1]
ANSWER = "The cedar tally is 771."
STOP_LINE = "The work stopped."
FAIL_LINE = "I couldn't read this paper."
HIGH = "high-880.txt"
NOTE = "note-880.txt"
GAP = "gap-881.txt"
FAIL = "fail-882.txt"


def _write(folder, name, text):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text(text, encoding="utf-8")
    return path


def _papers(folder):
    _write(folder, HIGH, "\n".join([
        "Invoice ALP-880",
        "Northpier Dairy Co-op",
        "Total $4.00",
        "December 1, 2026",
        "January 8, 2027",
    ]))
    _write(folder, NOTE, "\n".join([
        "Hello from the dock.",
        "Please file this note.",
        "dock note 880",
    ]))
    _write(folder, GAP, "\n".join([
        "Invoice ALP-881",
        "Northpier Dairy Co-op",
        "Total $7.13",
        "December 1, 2026",
        "January 8, 2027",
    ]))
    _write(folder, FAIL, "\n".join([
        "Invoice ALP-882",
        "Northpier Dairy Co-op",
        "Total $5.00",
        "December 1, 2026",
        "January 8, 2027",
    ]))
    return [folder / HIGH, folder / NOTE, folder / GAP, folder / FAIL]


def _guess(invoice, amount):
    return json.dumps({
        "vendor": "Northpier Dairy Co-op",
        "invoice": invoice,
        "amount": amount,
        "date": "2026-12-01",
        "due": "2027-01-08",
        "date_line": "December 1, 2026",
        "due_line": "January 8, 2027",
    })


def _queued_reads(box):
    rows = box.db.conn.execute(
        "SELECT id FROM ai_jobs WHERE kind='read' AND status='queued' ORDER BY rowid"
    ).fetchall()
    return [row["id"] for row in rows]


def _seal_reads(boot):
    jobs = _queued_reads(boot.box)
    assert len(jobs) >= 4
    results = (
        {"ok": True, "task": "bill", "text": _guess("ALP-880", "99.99")},
        {"ok": True, "task": "bill", "text": _guess("ZZ-880", "88.00")},
        {"ok": True, "task": "bill", "text": "The dairy note has no total."},
        {"ok": False, "task": "bill", "text": FAIL_LINE},
    )
    chosen = jobs[:4]
    for job, result in zip(chosen, results):
        _seal(boot.box, boot.hold, job, result)
    return chosen


def _done(box, jobs):
    if len(jobs) < 4:
        return False
    for job in jobs:
        row = box.db.conn.execute("SELECT status FROM ai_jobs WHERE id=?", (job,)).fetchone()
        if row is None or row["status"] not in {"done", "failed"}:
            return False
    return True


def _lines(page, names):
    page.evaluate("location.hash = '#/bills'")
    found = {}
    for name in names:
        row = page.locator(".drafts-to-check li", has_text=name)
        found[name] = row.inner_text() if row.count() else ""
    return found


def _wait_settled(page, box, jobs, names):
    deadline = time.time() + 30
    ready_at = 0
    lines = {}
    while time.time() < deadline:
        if _done(box, jobs) and not ready_at:
            ready_at = time.time()
        lines = _lines(page, names)
        reading = [name for name in names if "Reading" in lines.get(name, "")]
        if ready_at and not reading:
            return lines
        if ready_at and time.time() > ready_at + 12:
            return lines
        page.wait_for_timeout(400)
    return lines


def _check_ends(page, lines):
    high = lines.get(HIGH, "")
    gap = lines.get(GAP, "")
    fail = lines.get(FAIL, "")
    assert "$99.99" not in high
    assert "Reading" not in high
    assert "Draft" in high
    assert "$88.00" not in page.locator("#app").inner_text()
    assert _see(page, "This is not a bill.", timeout=8000)
    assert NOTE in page.locator("#app").inner_text()
    assert "Reading" not in lines.get(NOTE, "")
    assert "$7.13" not in gap
    assert "Reading" not in gap
    assert "Draft" in gap
    assert "Reading" not in fail
    assert "Draft" in fail
    page.locator(".drafts-to-check li", has_text=FAIL).locator("a", has_text="Check").click()
    assert _see(page, FAIL_LINE)
    assert _see(page, "Read it again")


def _run_reads(monkeypatch, tmp_path, reload_mid):
    _skip_without_browser()
    from playwright.sync_api import sync_playwright

    person = _person()
    papers = _papers(tmp_path / "papers")

    with _Boot(monkeypatch, tmp_path) as boot:
        with sync_playwright() as play:
            browser = _launch(play)
            context = _context(browser)
            page = context.new_page()
            try:
                from tests.test_duplicate_page import _open, _settle
                from tests.test_still_running import _stay

                _settle(page, person["account"])
                _open(page, boot.origin, person)
                _stay(page)
                _bills(page)
                # One change reads the first file and waits, so each file is chosen on its own.
                for index, path in enumerate(papers, start=1):
                    page.locator('input[data-action="intake-files"]').first.set_input_files(str(path))
                    page.locator(".drafts-to-check li", has_text=path.name).wait_for(timeout=20000)
                    _wait_queued(boot.box, "read", index)
                if reload_mid:
                    _reload(page, person)
                jobs = _seal_reads(boot)
                lines = _wait_settled(page, boot.box, jobs, (HIGH, NOTE, GAP, FAIL))
                _check_ends(page, lines)
            finally:
                page.close()
                context.close()
                browser.close()


def test_a_reading_uses_the_paper_while_the_page_is_open(monkeypatch, tmp_path):
    _run_reads(monkeypatch, tmp_path, False)


def test_a_reading_uses_the_paper_after_a_reload(monkeypatch, tmp_path):
    _run_reads(monkeypatch, tmp_path, True)


def _hold_gets(page, held):
    def stall(route):
        request = route.request
        path = request.url.split("?")[0]
        if request.method == "GET" and "/api/ai-jobs/aj-" in path:
            held.append(route)
            return
        route.continue_()

    page.route("**/api/ai-jobs/**", stall)
    return stall


def _release_gets(page, stall, held):
    page.unroute("**/api/ai-jobs/**", stall)
    for route in list(held):
        try:
            route.continue_()
        except Exception:
            pass
    held.clear()


def _saved(page, seen):
    def grab(request):
        path = request.url.split("?")[0]
        if request.method == "POST" and path.endswith("/saved"):
            seen.append(path)

    page.on("request", grab)


def _open_names(page, job):
    return page.evaluate(
        """async (id) => {
          const headers = {};
          const token = sessionStorage.getItem("ab.token") || localStorage.getItem("ab.token") || "";
          if (token) headers.Authorization = "Bearer " + token;
          const response = await fetch("/api/ai-jobs/open", { headers });
          const text = await response.text();
          return text.includes(id);
        }""",
        job,
    )


def _five_seconds(monkeypatch, tmp_path, asker_is_early):
    _skip_without_browser()
    from playwright.sync_api import sync_playwright

    person = _person()
    held = []
    saved = []
    with _Boot(monkeypatch, tmp_path) as boot:
        with sync_playwright() as play:
            browser = _launch(play)
            context = _context(browser)
            first = context.new_page()
            second = None
            third = None
            stall = None
            try:
                from tests.test_duplicate_page import _open, _settle
                from tests.test_still_running import _stay

                _settle(first, person["account"])
                _open(first, boot.origin, person)
                _stay(first)
                _ask(first, "Which bills are still open?")
                jobs = _wait_queued(boot.box, "ask", 1)
                second = _fresh_page(context, person, boot.origin)
                early = first if asker_is_early else second
                late = second if asker_is_early else first
                _saved(early, saved)
                stall = _hold_gets(late, held)
                _seal(boot.box, boot.hold, jobs[0], {"ok": True, "text": ANSWER, "practice": True})
                assert _see(early, ANSWER), "the first tab did not show the answer"
                deadline = time.time() + 20
                while time.time() < deadline and not saved:
                    early.wait_for_timeout(200)
                assert saved, "saved was not called"
                early.wait_for_timeout(5000)
                assert ANSWER in _result_text(boot.box, jobs[0]), "the answer was cleared before the other tab looked"
                assert _open_names(early, jobs[0]) is False
                _release_gets(late, stall, held)
                stall = None
                assert _see(late, ANSWER), "the later tab did not show the answer"
                third = _fresh_page(context, person, boot.origin)
                assert not _see(third, ANSWER, timeout=8000)
            finally:
                if stall is not None:
                    _release_gets(late, stall, held)
                for page in (third, second, first):
                    if page is not None:
                        page.close()
                context.close()
                browser.close()


def test_the_other_tab_still_has_the_answer_five_seconds_later(monkeypatch, tmp_path):
    _five_seconds(monkeypatch, tmp_path, True)


def test_the_asker_still_has_the_answer_five_seconds_later(monkeypatch, tmp_path):
    _five_seconds(monkeypatch, tmp_path, False)


def test_a_different_interrupt_sentence_can_be_tried_again(monkeypatch, tmp_path):
    _skip_without_browser()
    from playwright.sync_api import sync_playwright

    person = _person()
    with _Boot(monkeypatch, tmp_path) as boot:
        with sync_playwright() as play:
            browser = _launch(play)
            context = _context(browser)
            page = context.new_page()
            try:
                from tests.test_duplicate_page import _open, _settle
                from tests.test_still_running import _stay

                _settle(page, person["account"])
                _open(page, boot.origin, person)
                _stay(page)
                _ask(page, "What is still open on the desk?")
                jobs = _wait_queued(boot.box, "ask", 1)
                _seal(boot.box, boot.hold, jobs[0], {
                    "ok": False,
                    "text": STOP_LINE,
                    "interrupted": True,
                })
                page.locator('[data-open-job] [data-action="open-job-retry"]').wait_for(timeout=20000)
                assert _see(page, STOP_LINE)
            finally:
                page.close()
                context.close()
                browser.close()


def test_retry_opens_the_helper_before_its_button():
    text = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    body = text.split("async function retryHeldJob", 1)[1].split("async function billReadOpen", 1)[0]
    site = body.split('work.kind === "site"', 1)[1].split('work.kind === "post"', 1)[0]
    post = body.split('work.kind === "post"', 1)[1].split('work.kind === "briefing"', 1)[0]
    for branch, call in ((site, "makeSiteDraft"), (post, "makePostDraft")):
        assert "S.pageId = work.id" not in branch
        assert "#/helpers/" in branch
        assert branch.index("location.hash") < branch.index(call)
        assert branch.index("syncHash()") < branch.index(call)


def test_a_flag_decides_an_interrupt():
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    placed = app.split("async function placeFinished", 1)[1].split("async function openEntry", 1)[0]
    assert "INTERRUPT_LINE" not in placed
    assert "jobInterrupted" in placed
    server = (ROOT / "db.py").read_text(encoding="utf-8")
    release = server.split("def release_open_ai_jobs", 1)[1].split("def take_usdot_day", 1)[0]
    assert '"interrupted": True' in release
