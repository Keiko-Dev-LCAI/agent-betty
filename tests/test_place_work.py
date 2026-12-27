"""The page keeps which record a job belongs to.

The server must not keep a readable copy of a question or a bill.
A later page puts each result on the record the first page named.
Try again sends the full desk, not a cut copy of the first request.
"""

import importlib
import json
import logging
import shutil
import time
from pathlib import Path

import pytest

from tests.test_duplicate_page import _open, _person, _port, _reload, _serve, _settle, _snap, _wait_url
from tests.test_still_running import _Hold, _fresh_page, _stay


QUESTION_WORD = "quorble771xq"
BILL_WORD = "zindle771xq"
ANSWER = "The cedar tally is 771."
KEPT = "The cedar tally stayed 771."
SITE_WORDS = "SITEWORDS771"
POST_WORDS = "POSTWORDS771"
INVOICES = (
    "ND-1001", "ND-1002", "ND-1003", "ND-1004", "ND-1042", "LP-2044", "2FA-100",
    "88-1102", "INV-20931", "PB-7781", "PB-7782", "CC-4471", "SW-0912",
)


def _skip_without_browser():
    if not shutil.which("google-chrome"):
        pytest.skip("not run: no browser in the test env")
    if not Path("/tmp/ab-venv/lib/python3.14/site-packages/playwright/__init__.py").is_file():
        pytest.importorskip("playwright")


def _launch(play):
    args = ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
    try:
        return play.chromium.launch(channel="chrome", headless=True, args=args)
    except Exception:
        return play.chromium.launch(headless=True, args=args)


def _context(browser):
    context = browser.new_context(viewport={"width": 1280, "height": 900}, service_workers="block")
    return context


class _Boot:
    def __init__(self, monkeypatch, tmp_path):
        self.monkeypatch = monkeypatch
        self.tmp_path = tmp_path
        self.log_path = tmp_path / "server.log"
        self.running = None
        self.box = None
        self.hold = None
        self.origin = ""

    def __enter__(self):
        self.monkeypatch.setenv("DATA_DIR", str(self.tmp_path))
        self.monkeypatch.setenv("BETTY_MODE", "demo")
        self.monkeypatch.setenv("BETTY_AI", "mock")
        self.monkeypatch.setenv("AB_NO_THREADS", "1")
        self.monkeypatch.setenv("SESSION_SECRET", __import__("secrets").token_hex(16))
        self.monkeypatch.setenv("LIGHTCHAIN_API_KEY", "")
        self.monkeypatch.delenv("OWNER_WALLET", raising=False)
        import ai_jobs
        import rolegate
        import server

        app = importlib.reload(server).app
        assert rolegate.gaps(app.router.routes) == []
        self.hold = _Hold()
        self.monkeypatch.setattr(ai_jobs, "_run", self.hold.wrap(ai_jobs._run))
        handler = logging.FileHandler(self.log_path)
        logging.getLogger().addHandler(handler)
        self._handler = handler
        port = _port()
        self.origin = f"http://127.0.0.1:{port}"
        self.running = _serve(app, port)
        self.box = app.state.box
        _wait_url(self.origin + "/api/health")
        return self

    def __exit__(self, exc_type, exc, tb):
        if self.running is not None:
            self.running.should_exit = True
        logging.getLogger().removeHandler(self._handler)
        self._handler.close()
        return False


def _paper(folder, name, invoice, amount):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text(
        "\n".join([
            f"Invoice {invoice}",
            "Northpier Dairy Co-op",
            f"Total ${amount}",
            "December 1, 2026",
            "January 8, 2027",
        ]),
        encoding="utf-8",
    )
    return path


def _queued(box, kind):
    rows = box.db.conn.execute(
        "SELECT id FROM ai_jobs WHERE kind=? AND status='queued' ORDER BY created_at",
        (kind,),
    ).fetchall()
    return [row["id"] for row in rows]


def _wait_queued(box, kind, count, timeout=40):
    deadline = time.time() + timeout
    found = []
    while time.time() < deadline:
        found = _queued(box, kind)
        if len(found) >= count:
            return found
        time.sleep(0.25)
    raise AssertionError(f"waiting for {count} queued {kind} jobs, saw {len(found)}")


def _seal(box, hold, job, result):
    import ai_jobs

    box.db.finish_ai_job(job, "done", result, "", "", 0)
    with ai_jobs._LANE:
        ai_jobs._FINISHED.add(job)
    hold.release(job)


def _result_text(box, job):
    row = box.db.conn.execute("SELECT result_json FROM ai_jobs WHERE id=?", (job,)).fetchone()
    return "" if row is None else (row["result_json"] or "")


def _stored(word, folder, log_path):
    blob = b""
    root = Path(folder)
    for path in root.rglob("*"):
        if path.is_file() and path.name != "server.log":
            blob += path.read_bytes()
    wal = root / "agentbetty.db-wal"
    if wal.is_file() and wal.read_bytes() not in blob:
        blob += wal.read_bytes()
    if Path(log_path).is_file():
        blob += Path(log_path).read_bytes()
    return word.encode() in blob


def _see(page, text, timeout=25000):
    try:
        page.get_by_text(text, exact=False).first.wait_for(timeout=timeout)
        return True
    except Exception:
        return False


def _bills(page):
    page.evaluate("location.hash = '#/bills'")
    page.locator('input[data-action="intake-files"]').first.wait_for(state="attached", timeout=20000)


def _ask(page, question):
    page.locator('[data-action="ask-open"]').first.click()
    box = page.locator('input[name="question"]')
    box.wait_for(timeout=15000)
    box.fill(question)
    page.locator('[data-action="ask-send"]').click()


def _stall_saved(page, held):
    def stall(route):
        if route.request.method == "POST":
            held.append(route)
            return
        route.continue_()

    page.route("**/api/ai-jobs/*/saved", stall)


def test_two_bills_keep_their_own_amounts(monkeypatch, tmp_path):
    _skip_without_browser()
    from playwright.sync_api import sync_playwright

    person = _person()
    papers = Path("/tmp/ab-place-papers")
    alpha = _paper(papers, "alpha-771.txt", "ALP-771", "18.40")
    bravo = _paper(papers, "bravo-771.txt", "BRV-771", "62.15")
    reads = []

    def grab(response):
        if response.request.method != "POST" or not response.url.endswith("/api/read"):
            return
        try:
            posted = json.loads(response.request.post_data or "{}")
            body = response.json()
        except Exception:
            return
        reads.append({"job": body.get("ai_job") or "", "data": posted.get("data") or ""})

    with _Boot(monkeypatch, tmp_path) as boot:
        with sync_playwright() as play:
            browser = _launch(play)
            context = _context(browser)
            first = context.new_page()
            second = None
            later = None
            try:
                _settle(first, person["account"])
                _open(first, boot.origin, person)
                _stay(first)
                first.on("response", grab)
                _bills(first)
                first.locator('input[data-action="intake-files"]').first.set_input_files(str(alpha))
                second = _fresh_page(context, person, boot.origin)
                second.on("response", grab)
                _bills(second)
                second.locator('input[data-action="intake-files"]').first.set_input_files(str(bravo))
                _wait_queued(boot.box, "read", 2)
                _reload(first, person)
                _reload(second, person)
                by_job = {row["job"]: row["data"] for row in reads if row["job"]}
                assert len(by_job) >= 2
                for job, data in by_job.items():
                    if "ALP-771" in data:
                        amount, invoice = "18.40", "ALP-771"
                    elif "BRV-771" in data:
                        amount, invoice = "62.15", "BRV-771"
                    else:
                        continue
                    _seal(boot.box, boot.hold, job, {
                        "ok": True,
                        "task": "bill",
                        "text": json.dumps({
                            "vendor": "Northpier Dairy Co-op",
                            "invoice": invoice,
                            "amount": amount,
                            "date": "2026-12-01",
                            "due": "2027-01-08",
                            "date_line": "December 1, 2026",
                            "due_line": "January 8, 2027",
                        }),
                    })
                later = _fresh_page(context, person, boot.origin)
                _bills(later)
                later.locator(".drafts-to-check").wait_for(timeout=20000)
                deadline = time.time() + 30
                text = ""
                while time.time() < deadline:
                    text = later.locator(".drafts-to-check").inner_text()
                    if "$18.40" in text and "$62.15" in text:
                        break
                    time.sleep(0.4)
                alpha_line = ""
                bravo_line = ""
                for line in text.splitlines():
                    if "alpha-771" in line:
                        alpha_line = line
                    if "bravo-771" in line:
                        bravo_line = line
                assert "$18.40" in alpha_line and "$62.15" not in alpha_line
                assert "$62.15" in bravo_line and "$18.40" not in bravo_line
            finally:
                for page in (later, second, first):
                    if page is not None:
                        page.close()
                context.close()
                browser.close()


def test_two_tabs_show_one_saved_answer(monkeypatch, tmp_path):
    _skip_without_browser()
    from playwright.sync_api import sync_playwright

    person = _person()
    held = []
    with _Boot(monkeypatch, tmp_path) as boot:
        with sync_playwright() as play:
            browser = _launch(play)
            context = _context(browser)
            first = context.new_page()
            second = None
            third = None
            try:
                _settle(first, person["account"])
                _open(first, boot.origin, person)
                _stay(first)
                _stall_saved(first, held)
                _ask(first, "What is still open on the desk?")
                jobs = _wait_queued(boot.box, "ask", 1)
                second = _fresh_page(context, person, boot.origin)
                _stall_saved(second, held)
                _seal(boot.box, boot.hold, jobs[0], {"ok": True, "text": ANSWER, "practice": True})
                assert _see(first, ANSWER) and _see(second, ANSWER), "both tabs did not show the answer"
                deadline = time.time() + 20
                while time.time() < deadline and len(held) < 1:
                    first.wait_for_timeout(200)
                for route in list(held):
                    route.continue_()
                clear = time.time() + 15
                named = True
                while time.time() < clear:
                    named = first.evaluate(
                        """async (id) => {
                          const headers = {};
                          const token = sessionStorage.getItem("ab.token") || localStorage.getItem("ab.token") || "";
                          if (token) headers.Authorization = "Bearer " + token;
                          const response = await fetch("/api/ai-jobs/open", { headers });
                          const text = await response.text();
                          return text.includes(id);
                        }""",
                        jobs[0],
                    )
                    if named is False:
                        break
                    first.wait_for_timeout(200)
                assert ANSWER in _result_text(boot.box, jobs[0])
                assert named is False
                third = _fresh_page(context, person, boot.origin)
                assert not _see(third, ANSWER, timeout=8000)
            finally:
                for page in (third, second, first):
                    if page is not None:
                        page.close()
                context.close()
                browser.close()


def test_a_closed_page_does_not_drop_the_answer(monkeypatch, tmp_path):
    _skip_without_browser()
    from playwright.sync_api import sync_playwright

    person = _person()
    held = []
    with _Boot(monkeypatch, tmp_path) as boot:
        with sync_playwright() as play:
            browser = _launch(play)
            context = _context(browser)
            page = context.new_page()
            again = None
            try:
                _settle(page, person["account"])
                _open(page, boot.origin, person)
                _stay(page)
                _stall_saved(page, held)
                _ask(page, "What is still open on the desk?")
                jobs = _wait_queued(boot.box, "ask", 1)
                _seal(boot.box, boot.hold, jobs[0], {"ok": True, "text": KEPT, "practice": True})
                assert _see(page, KEPT), "the answer was not on the page"
                deadline = time.time() + 5
                while time.time() < deadline and not held:
                    page.wait_for_timeout(100)
                for route in list(held):
                    route.abort()
                page.close()
                page = None
                assert KEPT in _result_text(boot.box, jobs[0])
                again = _fresh_page(context, person, boot.origin)
                assert _see(again, KEPT), "the answer was gone after the page closed"
            finally:
                for item in (again, page):
                    if item is not None:
                        item.close()
                context.close()
                browser.close()


def test_try_again_sends_every_desk_record(monkeypatch, tmp_path):
    _skip_without_browser()
    from playwright.sync_api import sync_playwright

    person = _person()
    posts = []
    with _Boot(monkeypatch, tmp_path) as boot:
        with sync_playwright() as play:
            browser = _launch(play)
            context = _context(browser)
            page = context.new_page()
            later = None
            try:
                _settle(page, person["account"])
                _open(page, boot.origin, person)
                _stay(page)
                _ask(page, "What is still open on the whole desk?")
                jobs = _wait_queued(boot.box, "ask", 1)
                # The open page would take the result. Close it before the restart.
                page.close()
                page = None
                boot.box.db.release_open_ai_jobs()
                import ai_jobs
                with ai_jobs._LANE:
                    ai_jobs._FINISHED.add(jobs[0])
                boot.hold.release(jobs[0])
                later = _fresh_page(context, person, boot.origin)

                def grab(request):
                    if request.method == "POST" and "/api/ask" in request.url.split("?")[0]:
                        posts.append(request.post_data or "")

                later.on("request", grab)
                later.locator('[data-open-job] [data-action="open-job-retry"]').wait_for(timeout=20000)
                later.locator('[data-open-job] [data-action="open-job-retry"]').click()
                deadline = time.time() + 20
                while time.time() < deadline and not posts:
                    later.wait_for_timeout(200)
                assert posts, "Try again did not send the question"
                sent = posts[-1]
                missing = [invoice for invoice in INVOICES if invoice not in sent]
                assert not missing, "Try again left out " + str(len(missing)) + " records"
            finally:
                for item in (later, page):
                    if item is not None:
                        item.close()
                context.close()
                browser.close()


def test_private_words_are_not_stored(monkeypatch, tmp_path):
    _skip_without_browser()
    from playwright.sync_api import sync_playwright

    person = _person()
    papers = Path("/tmp/ab-place-papers")
    bill = _paper(papers, "quiet-771.txt", "ZZ-771", "4.00")
    bill.write_text(bill.read_text(encoding="utf-8") + "\n" + BILL_WORD + "\n", encoding="utf-8")
    with _Boot(monkeypatch, tmp_path) as boot:
        with sync_playwright() as play:
            browser = _launch(play)
            context = _context(browser)
            page = context.new_page()
            try:
                _settle(page, person["account"])
                _open(page, boot.origin, person)
                _stay(page)
                _ask(page, "What does " + QUESTION_WORD + " mean for this desk?")
                _wait_queued(boot.box, "ask", 1)
                _bills(page)
                page.locator('input[data-action="intake-files"]').first.set_input_files(str(bill))
                _wait_queued(boot.box, "read", 1)
                while_running = {
                    "question": _stored(QUESTION_WORD, tmp_path, boot.log_path),
                    "bill": _stored(BILL_WORD, tmp_path, boot.log_path),
                }
                for kind in ("ask", "read"):
                    for job in _queued(boot.box, kind):
                        _seal(boot.box, boot.hold, job, {"ok": True, "text": "Practice AI. Nothing private.", "practice": True})
                page.wait_for_timeout(500)
                afterwards = {
                    "question": _stored(QUESTION_WORD, tmp_path, boot.log_path),
                    "bill": _stored(BILL_WORD, tmp_path, boot.log_path),
                }
                assert not while_running["question"] and not afterwards["question"]
                assert not while_running["bill"] and not afterwards["bill"]
            finally:
                page.close()
                context.close()
                browser.close()


def test_a_website_draft_and_a_post_draft_land_apart(monkeypatch, tmp_path):
    _skip_without_browser()
    from playwright.sync_api import sync_playwright

    person = _person()
    started = []

    def grab(response):
        request = response.request
        if request.method != "POST":
            return
        kind = ""
        path = request.url.split("?")[0]
        if path.endswith("/api/helpers/site-edit") or path.endswith("/api/helpers/site-live"):
            kind = "site"
        elif path.endswith("/api/helpers/post-draft"):
            kind = "post"
        if not kind:
            return
        try:
            body = response.json()
        except Exception:
            return
        if body.get("ai_job"):
            started.append({"kind": kind, "job": body["ai_job"]})

    with _Boot(monkeypatch, tmp_path) as boot:
        with sync_playwright() as play:
            browser = _launch(play)
            context = _context(browser)
            first = context.new_page()
            second = None
            later = None
            try:
                _settle(first, person["account"])
                _open(first, boot.origin, person)
                _stay(first)
                first.on("response", grab)
                first.evaluate("location.hash = '#/helpers'")
                first.locator('[data-action="helper-offer"]').click()
                first.locator('[data-action="helper-add-template"][data-name="web"]').click()
                first.wait_for_function("() => location.hash.indexOf('#/helpers/helper-') === 0", timeout=20000)
                web_id = first.evaluate("() => location.hash.split('/')[2]")
                first.evaluate("location.hash = '#/helpers'")
                first.locator('[data-action="helper-offer"]').click()
                first.locator('[data-action="helper-add-template"][data-name="social"]').click()
                first.wait_for_function("() => location.hash.indexOf('#/helpers/helper-') === 0", timeout=20000)
                social_id = first.evaluate("() => location.hash.split('/')[2]")
                assert web_id and social_id and web_id != social_id
                first.evaluate("(id) => { location.hash = '#/helpers/' + id; }", web_id)
                first.locator('textarea[name="site_change"]').wait_for(timeout=15000)
                first.locator('textarea[name="site_change"]').fill("Change the hours line")
                first.locator('[data-action="helper-site-draft"]').click()
                second = _fresh_page(context, person, boot.origin)
                second.on("response", grab)
                second.evaluate("(id) => { location.hash = '#/helpers/' + id; }", social_id)
                second.locator('textarea[name="post_request"]').wait_for(timeout=20000)
                second.locator('textarea[name="post_request"]').fill("A short note about the dairy")
                second.locator('[data-action="helper-post-draft"]').click()
                _wait_queued(boot.box, "helper_draft", 2)
                deadline = time.time() + 20
                while time.time() < deadline:
                    kinds = {row["job"]: row["kind"] for row in started if row.get("job")}
                    if "site" in kinds.values() and "post" in kinds.values():
                        break
                    second.wait_for_timeout(200)
                else:
                    kinds = {row["job"]: row["kind"] for row in started if row.get("job")}
                assert "site" in kinds.values() and "post" in kinds.values()
                first.close()
                first = None
                second.close()
                second = None
                for job, kind in kinds.items():
                    if kind == "site":
                        _seal(boot.box, boot.hold, job, {
                            "ok": True,
                            "text": SITE_WORDS,
                            "new_words": SITE_WORDS,
                            "old_words": "Hours 9 to 5",
                            "path": "/about",
                            "mark": "mark771",
                            "op": "replace",
                            "title": "About",
                        })
                    else:
                        _seal(boot.box, boot.hold, job, {
                            "ok": True,
                            "text": POST_WORDS,
                            "key": "key771",
                            "place": "x",
                        })
                later = _fresh_page(context, person, boot.origin)
                later.evaluate("(id) => { location.hash = '#/helpers/' + id; }", web_id)
                site = later.locator('textarea[name="site_new"]')
                site.wait_for(timeout=20000)
                deadline = time.time() + 25
                site_value = ""
                while time.time() < deadline:
                    site_value = site.input_value()
                    if SITE_WORDS in site_value:
                        break
                    time.sleep(0.4)
                later.evaluate("(id) => { location.hash = '#/helpers/' + id; }", social_id)
                post = later.locator('textarea[name="post_text"]')
                post.wait_for(timeout=15000)
                deadline = time.time() + 15
                post_value = ""
                while time.time() < deadline:
                    post_value = post.input_value()
                    if POST_WORDS in post_value:
                        break
                    time.sleep(0.4)
                assert SITE_WORDS in site_value
                assert POST_WORDS in post_value
                assert SITE_WORDS not in post_value
            finally:
                for page in (later, second, first):
                    if page is not None:
                        page.close()
                context.close()
                browser.close()
