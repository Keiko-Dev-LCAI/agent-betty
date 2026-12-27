"""Window 3. The calm way through a job comes before any situation.

A calm job is finished the way a person finishes it, and the check counts
the saved row. A situation runs only after that count is right.
"""

import re

from eth_account import Account

from tests.real_life_kit import (
    boot,
    confirm_payment_pin,
    open_browser,
    playwright,
    prepare,
    press,
    read_bill_from_pdf,
    read_screen,
    sign_in,
    stop,
    unlock,
)

VENDOR = "Harbor Reed Supply"
VENDOR_TWICE = "Harbor Reed Twice"
VENDOR_LEFT = "Harbor Reed Left"
BILL = "GL-7701"
BILL_TWICE = "GL-7702"
BILL_LEFT = "GL-7703"


def _line(rows, job, situation, result, detail, page):
    screen = re.sub(r"0x[0-9a-fA-F]+", "a wallet", " ".join(read_screen(page).split()))[:180]
    text = f"CALM {job} | {situation} | {result} | {detail} | {screen}"
    print(text, flush=True)
    rows.append(text)


def _see(page, selector, timeout=8000):
    try:
        page.locator(selector).first.wait_for(state="visible", timeout=timeout)
        return True
    except Exception:
        return False


def _desk(page):
    try:
        page.wait_for_function(
            """() => {
              const text = (document.body && document.body.innerText) || "";
              if (text.includes("Connecting") || text.includes("reaching its server")) return false;
              return !!(document.querySelector('a[data-nav="bills"]') || document.querySelector('[data-action="unlock"]') || document.querySelector('[data-action="sign-in"]'));
            }""",
            timeout=20000,
        )
    except Exception:
        pass
    page.wait_for_timeout(400)
    if _see(page, '[data-action="unlock"]', 1000) and not _see(page, 'a[data-nav="bills"]', 400):
        try:
            unlock(page)
        except Exception:
            return False
    return _see(page, 'a[data-nav="bills"]', 8000)


def _menu(page, nav):
    page.locator(f'aside a[data-nav="{nav}"]').first.click()
    page.wait_for_timeout(400)


def _open_link(page, href):
    link = page.locator(f'a[href="{href}"]')
    if link.count():
        link.first.click()
    else:
        page.evaluate("(href) => { location.hash = href; }", href)
    page.wait_for_timeout(500)


def _count(page, href, name):
    _open_link(page, href)
    page.wait_for_timeout(700)
    return page.locator("table.cards tbody tr").filter(has_text=name).count()


def _save_vendor(page, choice, name):
    _menu(page, "bills")
    _open_link(page, "#/vendor/new")
    if not _see(page, 'input[name="legal_name"]', 10000):
        return "the vendor form did not open"
    page.locator('input[name="legal_name"]').fill(name)
    choice["answer"] = "yes"
    press(page, '[data-action="save-vendor"]')
    try:
        page.wait_for_function(
            """(name) => {
              const hash = location.hash || "";
              const text = (document.body && document.body.innerText) || "";
              return text.includes(name) && hash.startsWith("#/vendor/") && !hash.endsWith("/new");
            }""",
            arg=name,
            timeout=20000,
        )
    except Exception:
        choice["answer"] = "no"
        return "save did not open the saved vendor"
    choice["answer"] = "no"
    return ""


def _save_bill(page, choice, invoice, vendor):
    _menu(page, "bills")
    _open_link(page, "#/bill/new")
    if not _see(page, 'input[name="invoice_number"]', 10000):
        return "the bill form did not open"
    select = page.locator('select[name="vendor_id"]')
    if select.count():
        try:
            select.select_option(label=vendor)
        except Exception:
            return "the saved vendor is not on the bill"
    page.locator('input[name="invoice_number"]').fill(invoice)
    page.locator('input[name="amount"]').fill("12.50")
    for field, value in (("invoice_date", "2026-12-01"), ("date_received", "2026-12-02"), ("due_date", "2026-12-20")):
        box = page.locator(f'input[name="{field}"]')
        if box.count() and not box.input_value():
            box.fill(value)
    choice["answer"] = "yes"
    press(page, '[data-action="save-bill"]')
    try:
        page.wait_for_function(
            """(invoice) => {
              const hash = location.hash || "";
              const text = (document.body && document.body.innerText) || "";
              return text.includes(invoice) && hash.startsWith("#/bill/") && !hash.endsWith("/new");
            }""",
            arg=invoice,
            timeout=20000,
        )
    except Exception:
        choice["answer"] = "no"
        return "save did not open the saved bill"
    choice["answer"] = "no"
    return ""


def _press_twice(page, choice, selector):
    button = page.locator(selector).first
    opened = button.get_attribute("data-id") or "empty"
    choice["answer"] = "yes"
    button.click(no_wait_after=True, timeout=8000)
    try:
        button.click(no_wait_after=True, timeout=2000)
    except Exception:
        pass
    return opened


def test_calm_vendor_and_bill(monkeypatch, tmp_path):
    servers, origin = boot(monkeypatch, tmp_path)
    rows = []
    choice = {"answer": "no"}
    try:
        with playwright() as play:
            notes = []
            browser, _context, page = open_browser(play, dialogs="leave", notes=notes, choice=choice)
            try:
                prepare(page)
                page.goto(origin + "/", wait_until="domcontentloaded")
                _see(page, '[data-action="sign-in"]', 15000)
                if _see(page, '[data-action="tour-skip"]', 1500):
                    press(page, '[data-action="tour-skip"]')
                page.evaluate(
                    """() => {
                      try {
                        sessionStorage.removeItem("ab.tour");
                        sessionStorage.removeItem("ab.tourFrom");
                      } catch (error) {}
                    }"""
                )
                sign_in(page, origin)
                if not _desk(page):
                    _line(rows, "sign in", "calm", "FAILED", "the desk did not open", page)
                    return
                _line(rows, "sign in", "calm", "PASSED", "the desk is open", page)

                problem = _save_vendor(page, choice, VENDOR)
                count = _count(page, "#/vendors", VENDOR) if not problem else -1
                if problem or count != 1:
                    _line(rows, "add a vendor", "calm", "FAILED", problem or f"rows={count}", page)
                else:
                    _line(rows, "add a vendor", "calm", "PASSED", "one saved row", page)
                    _menu(page, "bills")
                    _open_link(page, "#/vendor/new")
                    page.locator('input[name="legal_name"]').fill(VENDOR_TWICE)
                    opened = _press_twice(page, choice, '[data-action="save-vendor"]')
                    try:
                        page.get_by_text(VENDOR_TWICE).first.wait_for(timeout=20000)
                    except Exception:
                        pass
                    choice["answer"] = "no"
                    twice = _count(page, "#/vendors", VENDOR_TWICE)
                    result = "PASSED" if twice == 1 else "FAILED"
                    _line(rows, "add a vendor", "button pressed twice", result, f"rows={twice} opened-id={opened}", page)

                    _menu(page, "bills")
                    _open_link(page, "#/vendor/new")
                    page.locator('input[name="legal_name"]').fill(VENDOR_LEFT)
                    start = len(notes)
                    choice["answer"] = "no"
                    _menu(page, "dashboard")
                    asked = notes[start:]
                    kept = ""
                    field = page.locator('input[name="legal_name"]')
                    if field.count():
                        kept = field.input_value()
                    if asked and kept == VENDOR_LEFT:
                        choice["answer"] = "yes"
                        _menu(page, "dashboard")
                        choice["answer"] = "no"
                        left = _count(page, "#/vendors", VENDOR_LEFT)
                        result = "PASSED" if left == 0 else "FAILED"
                        _line(rows, "add a vendor", "leave the page", result, f"asked and kept the name; rows after leaving={left}", page)
                    else:
                        _line(rows, "add a vendor", "leave the page", "FAILED", f"asked={asked!r} kept={kept!r}", page)

                problem = _save_bill(page, choice, BILL, VENDOR)
                count = _count(page, "#/bills", BILL) if not problem else -1
                if problem or count != 1:
                    _line(rows, "add a bill by hand", "calm", "FAILED", problem or f"rows={count}", page)
                else:
                    _line(rows, "add a bill by hand", "calm", "PASSED", "one saved row", page)
                    _menu(page, "bills")
                    _open_link(page, "#/bill/new")
                    page.locator('select[name="vendor_id"]').select_option(label=VENDOR)
                    page.locator('input[name="invoice_number"]').fill(BILL_TWICE)
                    page.locator('input[name="amount"]').fill("12.50")
                    for field, value in (("invoice_date", "2026-12-01"), ("date_received", "2026-12-02"), ("due_date", "2026-12-20")):
                        box = page.locator(f'input[name="{field}"]')
                        if box.count() and not box.input_value():
                            box.fill(value)
                    opened = _press_twice(page, choice, '[data-action="save-bill"]')
                    try:
                        page.get_by_text(BILL_TWICE).first.wait_for(timeout=20000)
                    except Exception:
                        pass
                    choice["answer"] = "no"
                    twice = _count(page, "#/bills", BILL_TWICE)
                    result = "PASSED" if twice == 1 else "FAILED"
                    _line(rows, "add a bill by hand", "button pressed twice", result, f"rows={twice} opened-id={opened}", page)

                    _menu(page, "bills")
                    _open_link(page, "#/bill/new")
                    page.locator('input[name="invoice_number"]').fill(BILL_LEFT)
                    start = len(notes)
                    choice["answer"] = "no"
                    _menu(page, "dashboard")
                    asked = notes[start:]
                    kept = ""
                    field = page.locator('input[name="invoice_number"]')
                    if field.count():
                        kept = field.input_value()
                    if asked and kept == BILL_LEFT:
                        choice["answer"] = "yes"
                        _menu(page, "dashboard")
                        choice["answer"] = "no"
                        _line(rows, "add a bill by hand", "leave the page", "PASSED", "asked and kept the invoice", page)
                    else:
                        _line(rows, "add a bill by hand", "leave the page", "FAILED", f"asked={asked!r} kept={kept!r}", page)

                note = "The flour arrives Tuesday."
                _menu(page, "messages")
                if not _see(page, 'textarea[name="text"]', 8000):
                    _line(rows, "write a message", "calm", "FAILED", "the message box did not open", page)
                else:
                    page.locator('textarea[name="text"]').fill(note)
                    choice["answer"] = "yes"
                    press(page, '[data-action="message-send"]')
                    try:
                        page.get_by_text(note).first.wait_for(timeout=15000)
                    except Exception:
                        _line(rows, "write a message", "calm", "FAILED", "the message was not on the page", page)
                    else:
                        page.reload(wait_until="domcontentloaded")
                        _desk(page)
                        _menu(page, "messages")
                        still = page.get_by_text(note).count()
                        result = "PASSED" if still == 1 else "FAILED"
                        _line(rows, "write a message", "calm", result, f"on the page after a refresh: {still}", page)

                _menu(page, "team")
                if not _see(page, 'input[name="wallet"]', 8000):
                    _line(rows, "invite a person", "calm", "FAILED", "the invite box did not open", page)
                else:
                    before = page.locator("table.cards tbody tr").count()
                    page.locator('input[name="wallet"]').fill(Account.create().address)
                    press(page, '[data-action="invite"]')
                    try:
                        confirm_payment_pin(page)
                        page.wait_for_timeout(800)
                        after = page.locator("table.cards tbody tr").count()
                        result = "PASSED" if after == before + 1 else "FAILED"
                        _line(rows, "invite a person", "calm", result, f"rows {before} then {after}", page)
                    except Exception as exc:
                        _line(rows, "invite a person", "calm", "FAILED", type(exc).__name__, page)

                for job, why in (
                    ("read a bill from a file", "the calm read is next; a file is not dropped in this run"),
                    ("approve", "the calm approval is next; it needs a bill that is waiting"),
                    ("pay", "the calm payment is next; the pay PIN is not entered in this run"),
                    ("autopay on", "the calm setup is next; it needs the vendor saved above and its own confirm"),
                    ("ask", "the calm question is next"),
                    ("fill a form", "Submit is only after a form is filled; the calm fill is next"),
                    ("a helper makes a draft", "the calm draft is next"),
                    ("a paper goes into a drawer", "the demo does not save a paper; a local company is next"),
                    ("match a bank file", "the calm bank file is next"),
                    ("screen lock", "not walked until the calm jobs above are passed"),
                    ("a week later", "not walked until the calm jobs above are passed"),
                ):
                    _line(rows, job, "calm", "NOT WALKED", why, page)
                print(f"CALM ROWS {len(rows)}", flush=True)
            finally:
                browser.close()
    finally:
        stop(servers)


def test_calm_read_bill_from_pdf(monkeypatch, tmp_path):
    record = read_bill_from_pdf(monkeypatch, tmp_path)
    assert record["invoice_number"] == "HS-1001"
    assert record["due_date"] == "2026-03-30"
    assert "48.20" in record["amount"]
    assert record["vendor"] == "Harbor Salt"
    assert record["file_name"] == "bill-one.pdf"
    assert record["listed"] is True
