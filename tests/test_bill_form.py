"""Start empty clears this page, and saving an old bill keeps the half-typed new one."""

from tests.real_life_kit import boot, open_browser, playwright, prepare, sign_in, stop, wait_up
from tests.test_colleague_2 import _hash, _save_plain_bill, _skip_tour, _wait_sealed
from tests.test_colleague_files import JPEG

INVOICE = "W2-AFTER"
AMOUNT = "8.00"
NOTE = "same page words"
HALF_INVOICE = "W2-HALF"
HALF_AMOUNT = "3.25"
HALF_NOTE = "keep the new bill"
FILE_NAME = "w2-live.jpg"


def _open(page):
    _hash(page, "#/bill/new")
    page.locator('input[name="invoice_number"]').first.wait_for(timeout=20000)


def _desk(monkeypatch, tmp_path):
    servers, origin = boot(monkeypatch, tmp_path)
    wait_up(origin)
    play = playwright().start()
    browser, _context, page = open_browser(play, choice={"answer": "yes"})
    prepare(page)
    sign_in(page, origin)
    page.locator('aside a[data-nav="bills"]').first.wait_for(state="visible", timeout=20000)
    _skip_tour(page)
    return servers, play, browser, page


def test_start_empty_clears_this_page(monkeypatch, tmp_path):
    servers, play, browser, page = _desk(monkeypatch, tmp_path)
    try:
        _open(page)
        page.locator('input[name="invoice_number"]').fill(INVOICE)
        page.locator('input[name="amount"]').fill("4.50")
        page.locator('textarea[name="notes"]').fill("before the file")
        path = tmp_path / FILE_NAME
        path.write_bytes(JPEG)
        page.locator('input[name="file"]').set_input_files(str(path))
        page.locator("[data-bill-file]", has_text=f"File: {FILE_NAME}").first.wait_for(timeout=15000)
        page.locator('input[name="invoice_number"]').fill(INVOICE)
        page.locator('input[name="amount"]').fill(AMOUNT)
        page.locator('textarea[name="notes"]').fill(NOTE)
        page.locator('[data-action="half-bill-clear"]').click()
        page.wait_for_function("() => !localStorage.getItem('ab.halfBill')", timeout=10000)
        assert page.locator('input[name="invoice_number"]').input_value() == ""
        assert page.locator('input[name="amount"]').input_value() == ""
        assert page.locator('textarea[name="notes"]').input_value() == ""
        form = page.locator("form").first.inner_text()
        assert FILE_NAME not in form
        assert "Choose the file again" not in form
    finally:
        browser.close()
        play.stop()
        stop(servers)


def test_old_bill_save_keeps_the_new_one(monkeypatch, tmp_path):
    servers, play, browser, page = _desk(monkeypatch, tmp_path)
    try:
        old = _save_plain_bill(page)
        _open(page)
        page.locator('input[name="invoice_number"]').fill(HALF_INVOICE)
        page.locator('input[name="amount"]').fill(HALF_AMOUNT)
        page.locator('textarea[name="notes"]').fill(HALF_NOTE)
        _wait_sealed(page)
        _hash(page, old)
        page.locator('[data-action="edit-bill"]').first.wait_for(timeout=20000)
        page.locator('[data-action="edit-bill"]').first.click()
        page.locator('textarea[name="notes"]').first.fill("old bill changed")
        page.locator('[data-action="save-bill"]').click()
        page.get_by_text("old bill changed", exact=False).first.wait_for(timeout=20000)
        _open(page)
        assert page.locator('input[name="invoice_number"]').input_value() == HALF_INVOICE
        assert page.locator('input[name="amount"]').input_value() == HALF_AMOUNT
        assert page.locator('textarea[name="notes"]').input_value() == HALF_NOTE
        assert page.evaluate(
            """() => {
              try {
                const saved = JSON.parse(localStorage.getItem("ab.halfBill") || "null");
                return !!(saved && saved.ciphertext && saved.iv);
              } catch (error) {
                return false;
              }
            }"""
        )
    finally:
        browser.close()
        play.stop()
        stop(servers)
