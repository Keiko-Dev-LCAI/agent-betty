"""A file a person chose is never lost, and a missing record does not hide the work that still runs.

Betty redraws the page by herself. A redraw while the file window is open takes the field away.
"""

import base64
import re

from tests.test_duplicate_page import _open, _person, _reload, _settle
from tests.test_place_work import _Boot, _bills, _context, _launch, _paper, _seal, _skip_without_browser, _wait_queued
from tests.test_press_kept import _toggle
from tests.test_still_running import _banner, _post, _stay

INTAKE = 'input[data-action="intake-files"]'
DOT = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
MISSING = "That record is not on the desk."


def _desk(play, boot, person):
    browser = _launch(play)
    page = _context(browser).new_page()
    _settle(page, person["account"])
    _open(page, boot.origin, person)
    _stay(page)
    return browser, page


def _draft(page, name):
    return page.locator(".drafts-to-check li", has_text=name)


def _redraw(page, selector):
    """The page draws itself again. The field that was there is gone."""
    page.evaluate("(selector) => { window.__field = document.querySelector(selector); }", selector)
    assert _toggle(page) == "open"
    _toggle(page)
    assert page.evaluate("() => !!window.__field && !window.__field.isConnected")


def test_a_redraw_never_takes_a_chosen_file(monkeypatch, tmp_path):
    _skip_without_browser()
    from playwright.sync_api import sync_playwright

    person = _person()
    folder = tmp_path / "papers"
    first = _paper(folder, "first-901.txt", "ALP-901", "4.00")
    second = _paper(folder, "second-902.txt", "ALP-902", "5.00")
    invoice = folder / "invoice-903.png"
    invoice.write_bytes(base64.b64decode(DOT))
    with _Boot(monkeypatch, tmp_path) as boot, sync_playwright() as play:
        browser, page = _desk(play, boot, person)
        try:
            _bills(page)
            # The file window is open while the page is drawn again.
            with page.expect_file_chooser() as window:
                page.locator("label", has_text="Choose files").first.click()
            _redraw(page, INTAKE)
            window.value.set_files(str(first))
            _draft(page, first.name).wait_for(timeout=20000)
            _wait_queued(boot.box, "read", 1)

            # The field holds the file and the page is drawn before the field says so.
            page.evaluate(
                """([selector, name, text]) => {
                  const box = new DataTransfer();
                  box.items.add(new File([text], name, { type: "text/plain" }));
                  document.querySelector(selector).files = box.files;
                }""",
                [INTAKE, second.name, second.read_text(encoding="utf-8")],
            )
            _redraw(page, INTAKE)
            _draft(page, second.name).wait_for(timeout=20000)
            _wait_queued(boot.box, "read", 2)
            page.wait_for_timeout(1500)
            assert _draft(page, first.name).count() == 1
            assert _draft(page, second.name).count() == 1

            # The field left the page before it was ever pressed, and the file reaches it only then.
            third = _paper(folder, "third-904.txt", "ALP-904", "6.00")
            _redraw(page, INTAKE)
            page.evaluate(
                """([name, text]) => {
                  const box = new DataTransfer();
                  box.items.add(new File([text], name, { type: "text/plain" }));
                  window.__field.files = box.files;
                  for (let n = 0; n < 2; n += 1) window.__field.dispatchEvent(new Event("change", { bubbles: true }));
                }""",
                [third.name, third.read_text(encoding="utf-8")],
            )
            _draft(page, third.name).first.wait_for(timeout=20000)
            page.wait_for_timeout(1500)
            assert _draft(page, third.name).count() == 1

            # A file inside a form comes back to the same form.
            page.evaluate("location.hash = '#/bill/new'")
            field = page.locator('form input[type="file"][name="file"]')
            field.wait_for(timeout=20000)
            page.locator('form input[name="invoice_number"]').fill("ALP-903")
            with page.expect_file_chooser() as window:
                field.click()
            _redraw(page, 'form input[type="file"][name="file"]')
            window.value.set_files(str(invoice))
            page.locator("[data-bill-file]", has_text="File: invoice-903.png").wait_for(timeout=5000)
            assert page.locator('form input[name="invoice_number"]').input_value() == "ALP-903"
        finally:
            browser.close()


def test_every_file_of_one_choice_is_saved_before_the_first_is_read(monkeypatch, tmp_path):
    _skip_without_browser()
    from playwright.sync_api import sync_playwright

    person = _person()
    papers = [_paper(tmp_path / "papers", f"many-91{at}.txt", f"ALP-91{at}", f"{at}.50") for at in range(1, 4)]
    with _Boot(monkeypatch, tmp_path) as boot, sync_playwright() as play:
        browser, page = _desk(play, boot, person)
        try:
            _bills(page)
            page.locator(INTAKE).first.set_input_files([str(path) for path in papers])
            for path in papers:
                _draft(page, path.name).wait_for(timeout=20000)
            # Only one is being read, and none of its answers has come.
            assert len(_wait_queued(boot.box, "read", 1)) == 1
            _reload(page, person)
            _bills(page)
            for path in papers:
                _draft(page, path.name).wait_for(timeout=20000)
                assert _draft(page, path.name).count() == 1
            # The page that lined them up is gone. The others still get their turn, one at a time, each once.
            for left in range(3, 0, -1):
                jobs = _wait_queued(boot.box, "read", 1)
                assert len(jobs) == 1
                _seal(boot.box, boot.hold, jobs[0], {"ok": False, "task": "bill", "text": "The reading stopped."})
                page.locator(".drafts-to-check li", has_text="The reading stopped.").nth(3 - left).wait_for(timeout=30000)
            page.wait_for_timeout(7000)
            assert not page.locator(".drafts-to-check li", has_text="Reading Check").count()
            assert page.locator(".drafts-to-check li", has_text="The reading stopped.").count() == 3
        finally:
            browser.close()


def test_a_missing_record_stands_beside_the_open_work(monkeypatch, tmp_path):
    _skip_without_browser()
    from playwright.sync_api import sync_playwright

    person = _person()
    with _Boot(monkeypatch, tmp_path) as boot, sync_playwright() as play:
        browser, page = _desk(play, boot, person)
        try:
            gone = _post(page, "/api/read", {"task": "bill", "data": "cedar-bill-921"}, "bill", "bill-921", "cedar-bill-921")
            _post(page, "/api/read", {"task": "bank", "data": "cedar-bank-921"}, "bank", "bank", "cedar-bank-921")
            _reload(page, person)
            _banner(page, "cedar-bill-921")
            _seal(boot.box, boot.hold, gone, {"ok": True, "task": "bill", "text": "{}"})
            banner = page.locator("[data-open-job]")
            banner.filter(has_text=MISSING).wait_for(timeout=30000)
            words = banner.inner_text()
            assert "cedar-bank-921" in words
            assert not re.search("cedar-bill-921", words)
        finally:
            browser.close()


def test_a_paper_that_cannot_be_read_does_not_move_the_person(monkeypatch, tmp_path):
    _skip_without_browser()
    from playwright.sync_api import sync_playwright

    person = _person()
    paper = _paper(tmp_path / "papers", "lost-931.txt", "ALP-931", "7.00")
    with _Boot(monkeypatch, tmp_path) as boot, sync_playwright() as play:
        browser, page = _desk(play, boot, person)
        try:
            _bills(page)
            page.locator(INTAKE).first.set_input_files(str(paper))
            job = _wait_queued(boot.box, "read", 1)[0]
            page.evaluate("location.hash = '#/bill/new'")
            page.locator('textarea[name="notes"]').wait_for(timeout=20000)
            page.locator('textarea[name="notes"]').press_sequentially("Half a thought")
            _seal(boot.box, boot.hold, job, {"ok": False, "task": "bill", "text": "The reading stopped."})
            page.wait_for_timeout(6000)
            assert page.evaluate("location.hash") == "#/bill/new"
            # The cursor is still in the field, behind the last letter.
            page.keyboard.type(" goes on")
            assert page.locator('textarea[name="notes"]').input_value() == "Half a thought goes on"
            # Leaving a half-typed bill asks first.
            page.on("dialog", lambda dialog: dialog.accept())
            _bills(page)
            row = _draft(page, paper.name)
            row.filter(has_text="The reading stopped.").wait_for(timeout=10000)
            row.locator('[data-action="read-again"]').click()
            row.filter(has_text="Reading").wait_for(timeout=10000)
            assert len(_wait_queued(boot.box, "read", 1)) == 1
            assert page.evaluate("location.hash") == "#/bills"
            page.set_viewport_size({"width": 390, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        finally:
            browser.close()
