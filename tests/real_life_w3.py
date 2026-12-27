"""Calm ways that belong to this window, until they can move into the shared kit.

Each function finishes one job on a fresh company and returns the saved record.
"""

import importlib
import secrets
import threading

from playwright.sync_api import sync_playwright

from tests import test_duplicate_page as harness
from tests.test_bill_read_page import PHONE, VENDOR, _StandIn, _bills, _choose, _file, _open_draft, _sheet, _value
from tests.test_form_keep_page import _launch


def _press(node, times=1):
    """Press the control that is on the page now. A redraw can take away the one that was found first."""
    for _ in range(100):
        if node.evaluate(
            "(el, times) => { if (!el.isConnected) return false; for (let n = 0; n < times; n += 1) el.click(); return true; }",
            times,
        ):
            return
    raise AssertionError("the control left the page")


def read_bill_from_picture(monkeypatch, tmp_path, presses=1, refresh_before_confirm=False, second_tab=False, close_and_open=False):
    """Read one picture on a fresh company, confirm it, and return the saved bill."""
    person = harness._person()
    gate = threading.Event()
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BETTY_MODE", "demo")
    monkeypatch.setenv("BETTY_AI", "live")
    monkeypatch.setenv("DEMO_PUBLIC", "1")
    monkeypatch.setenv("DEMO_ASK_PER_WALLET_PER_DAY", "40")
    monkeypatch.setenv("AB_NO_THREADS", "1")
    monkeypatch.setenv("SESSION_SECRET", secrets.token_hex(16))
    monkeypatch.setenv("LIGHTCHAIN_API_KEY", "test-key")
    monkeypatch.delenv("OWNER_WALLET", raising=False)
    import server

    stand_in = _StandIn(gate)
    monkeypatch.setattr(server, "_client", lambda *_args, **_kwargs: stand_in)
    app = importlib.reload(server).app
    monkeypatch.setattr(server, "_client", lambda *_args, **_kwargs: stand_in)
    port = harness._port()
    origin = f"http://127.0.0.1:{port}"
    running = harness._serve(app, port)
    try:
        harness._wait_url(origin + "/api/health")
        with sync_playwright() as play:
            browser = _launch(play)
            try:
                return _read_picture_bill(
                    browser, origin, person, VENDOR, PHONE, _bills, _choose, _file, _open_draft, _sheet, _value,
                    presses, refresh_before_confirm, second_tab, close_and_open,
                )
            finally:
                browser.close()
    finally:
        gate.set()
        running.should_exit = True


def _read_picture_bill(browser, origin, person, vendor, phone, bills, choose, file_of, open_draft, sheet, value, presses=1, refresh_before_confirm=False, second_tab=False, close_and_open=False):
    maker = browser.new_page(viewport={"width": 900, "height": 1200}, device_scale_factor=2)
    maker.set_content(sheet([
        f"{vendor}.", "Invoice HS2202.", "Date 2026-04-02.", "Due 2026-04-16.", "Amount $19.40",
    ]))
    bill_png = maker.screenshot(type="png")
    maker.close()
    context = browser.new_context(viewport={"width": 1280, "height": 900}, service_workers="block")
    page = context.new_page()
    faults = []
    page.on("pageerror", lambda exc: faults.append(str(exc)))

    def _on_dialog(dialog):
        # Saving sets the next page while the form is still dirty. Staying would hide the saved row.
        if dialog.message.startswith("Save your work") or (refresh_before_confirm and dialog.type == "beforeunload"):
            dialog.accept()
        else:
            dialog.dismiss()

    page.on("dialog", _on_dialog)
    harness._settle(page, person["account"])
    harness._open(page, origin, person)
    try:
        harness._add_vendor(page, vendor, phone)
    except AssertionError:
        detail = page.evaluate(
            """() => {
              const button = document.querySelector('[data-action="save-vendor"]');
              const form = button && button.form;
              const bad = form ? [...form.elements].filter((el) => el.willValidate && !el.checkValidity()).map((el) => el.name) : [];
              return {
                hash: location.hash,
                bad,
                busy: button ? button.getAttribute("aria-busy") : "",
                error: (document.querySelector(".error, .banner-bad, [role=alert]") || {}).textContent || "",
              };
            }"""
        )
        raise AssertionError(harness._redact(str(detail) + " " + " | ".join(faults))) from None
    bills(page, harness)
    choose(page, [file_of("bill-picture.png", "image/png", bill_png)])
    page.locator(".drafts-to-check li", has_text="bill-picture.png").filter(has_text="$19.40").wait_for(timeout=120000)
    open_draft(page, "bill-picture.png")
    invoice = value(page, "invoice_number")
    due = value(page, "due_date")
    amount = value(page, "amount")
    if refresh_before_confirm:
        harness._reload(page, person, want="desk")
        if not page.locator('[data-action="confirm-draft"]').count():
            bills(page, harness)
            page.locator(".drafts-to-check li", has_text="bill-picture.png").first.wait_for(timeout=20000)
            open_draft(page, "bill-picture.png")
            again = value(page, "invoice_number")
            if again != invoice:
                raise AssertionError(harness._redact(f"the draft invoice changed | {again}"))
    _press(page.locator('[data-action="confirm-draft"]'), presses)
    page.locator('.modal input[name="pin"]').wait_for(timeout=20000)
    page.locator('.modal input[name="pin"]').fill(person["pay"])
    page.locator('[data-action="submit-pin"]').click()
    page.locator(".modal-back").wait_for(state="hidden", timeout=30000)
    bills(page, harness)
    row = page.locator("#app table.cards tbody tr", has_text=invoice)
    row.first.wait_for(timeout=30000)
    if row.count() != 1:
        raise AssertionError("the picture bill was not one row")
    listed = row.first.inner_text()
    if "Draft" in listed or "$19.40" not in listed:
        raise AssertionError(harness._redact(listed))
    if page.locator(".drafts-to-check", has_text="bill-picture.png").count() != 0:
        raise AssertionError("the draft was still open")
    if second_tab or close_and_open:
        if close_and_open:
            import time
            page.close()
            time.sleep(60)
        other = context.new_page()

        def _hear(dialog):
            if dialog.type == "beforeunload" or dialog.message.startswith("Save your work"):
                dialog.accept()
            else:
                dialog.dismiss()

        other.on("dialog", _hear)
        harness._settle(other, person["account"])
        harness._open(other, origin, person)
        bills(other, harness)
        tab_rows = other.locator("#app table.cards tbody tr", has_text=invoice)
        try:
            tab_rows.first.wait_for(timeout=20000)
        except Exception:
            place = other.evaluate("() => ((document.body && document.body.innerText) || '').slice(0, 300)")
            raise AssertionError(harness._redact(f"second tab had no picture bill | {place}")) from None
        if tab_rows.count() != 1:
            raise AssertionError("the second tab did not show one picture bill")
    return {
        "invoice_number": invoice,
        "due_date": due,
        "amount": amount,
        "vendor": vendor,
        "file_name": "bill-picture.png",
        "listed": True,
    }


_MONTHS = {
    "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
    "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12,
}


def _iso_day(text):
    import re
    match = re.search(r"\b([A-Za-z]{3}) (\d{1,2}), (\d{4})\b", text or "")
    if not match:
        return ""
    month = _MONTHS.get(match.group(1).title())
    if not month:
        return ""
    return f"{match.group(3)}-{month:02d}-{int(match.group(2)):02d}"


def _paid_bill(page):
    import re
    page.locator('aside a[data-nav="bills"]').click()
    page.wait_for_function("() => (location.hash || '').startsWith('#/bills')", timeout=20000)
    table = page.locator("#app table.cards").first
    table.locator("tbody tr").first.wait_for(timeout=20000)
    headers = [text.strip().casefold() for text in table.locator("thead th").all_inner_texts()]
    wanted = {"invoice #": "invoice", "amount": "amount", "status": "status", "paid date": "paid"}
    index = {wanted[name]: headers.index(name) for name in wanted if name in headers}
    if set(index) != set(wanted.values()):
        raise AssertionError("the bill list is missing a column: " + " | ".join(headers[:16]))
    rows = table.locator("tbody tr")
    for row in rows.all():
        cells = [text.strip() for text in row.locator("td").all_inner_texts()]
        if index["status"] >= len(cells) or cells[index["status"]].casefold() != "paid":
            continue
        invoice = cells[index["invoice"]]
        amount = cells[index["amount"]]
        paid = _iso_day(cells[index["paid"]])
        number = re.search(r"\d+\.\d{2}", amount)
        if invoice and paid and number:
            return {"invoice": invoice, "amount": number.group(0), "paid": paid}
    raise AssertionError("no paid bill to match")


def match_bank_file(monkeypatch, tmp_path, presses=1, refresh_before_save=False, second_tab=False, close_and_open=False):
    """Upload one bank file on a fresh company, confirm the match, and return the saved row."""
    from tests.real_life_kit import boot, open_browser, playwright, prepare, sign_in, stop, unlock, wait_up

    servers, origin = boot(monkeypatch, tmp_path)
    notes = []
    # "no" accepts the browser's leave warning so a refresh actually happens.
    choice = {"answer": "no"} if refresh_before_save else {"answer": "yes"}
    try:
        wait_up(origin)
        with playwright() as play:
            browser, context, page = open_browser(play, choice=choice, notes=notes)
            try:
                account = prepare(page)
                sign_in(page, origin)
                paid = _paid_bill(page)
                bank = tmp_path / "bank.csv"
                bank.write_text(
                    "date,description,amount\n"
                    f"{paid['paid']},{paid['invoice']},-{paid['amount']}\n",
                    encoding="utf-8",
                )
                page.locator('aside a[data-nav="reconcile"]').click()
                page.locator("#reconcile-file").set_input_files(str(bank))
                page.locator('[data-action="reconcile-confirm"]').wait_for(timeout=20000)
                if refresh_before_save:
                    page.reload(wait_until="domcontentloaded")
                    page.wait_for_function(
                        """() => {
                          const text = document.body ? document.body.innerText : "";
                          if (text.includes("Connecting") || text.includes("reaching its server")) return false;
                          return !!(document.querySelector('[data-action="unlock"]') || document.querySelector('a[data-nav="reconcile"]') || document.querySelector('[data-action="reconcile-confirm"]'));
                        }""",
                        timeout=20000,
                    )
                    if page.locator('[data-action="unlock"]').count():
                        unlock(page)
                    if not page.locator('[data-action="reconcile-confirm"]').count():
                        page.locator('aside a[data-nav="reconcile"]').click()
                        page.locator("#reconcile-file").set_input_files(str(bank))
                        page.locator('[data-action="reconcile-confirm"]').wait_for(timeout=20000)
                page.locator('[data-action="reconcile-confirm"]').click()
                save = page.locator('[data-action="reconcile-save"]:not([disabled])')
                save.wait_for(timeout=20000)
                _press(save, presses)
                page.locator("text=reconciled").first.wait_for(timeout=20000)
                page.reload(wait_until="domcontentloaded")
                page.wait_for_function(
                    """() => {
                      const text = document.body ? document.body.innerText : "";
                      if (text.includes("Connecting") || text.includes("reaching its server")) return false;
                      return !!(document.querySelector('[data-action="unlock"]') || document.querySelector('a[data-nav="bills"]'));
                    }""",
                    timeout=20000,
                )
                if page.locator('[data-action="unlock"]').count():
                    unlock(page)
                page.locator('aside a[data-nav="reconcile"]').wait_for(timeout=20000)
                page.locator('aside a[data-nav="reconcile"]').click()
                saved = page.locator("#app table.cards tbody tr", has_text=paid["invoice"])
                saved.first.wait_for(timeout=20000)
                if saved.count() != 1:
                    raise AssertionError("the bank match was not one row")
                listed = saved.first.inner_text()
                if "confirmed" not in listed.casefold():
                    raise AssertionError(harness._redact(listed))
                if second_tab or close_and_open:
                    if close_and_open:
                        import time
                        page.close()
                        time.sleep(60)
                        other = context.new_page()
                    else:
                        other = page.context.new_page()

                    def _on_dialog(dialog):
                        dialog.accept()

                    other.on("dialog", _on_dialog)
                    prepare(other, account)
                    other.goto(origin + "/", wait_until="domcontentloaded")
                    other.locator('[data-action="unlock"], [data-action="sign-in"], a[data-nav="reconcile"]').first.wait_for(timeout=20000)
                    if other.locator('[data-action="sign-in"]').count() and not other.locator('[data-action="unlock"]').count():
                        _press(other.locator('[data-action="sign-in"]').first)
                        other.locator('[data-action="unlock"]').wait_for(timeout=20000)
                    if other.locator('[data-action="unlock"]').count():
                        unlock(other)
                    other.locator('aside a[data-nav="reconcile"]').click()
                    tab_rows = other.locator("#app table.cards tbody tr", has_text=paid["invoice"])
                    try:
                        tab_rows.first.wait_for(timeout=20000)
                    except Exception:
                        place = other.evaluate("() => ((document.body && document.body.innerText) || '').slice(0, 300)")
                        raise AssertionError(harness._redact(f"the opened page had no bank row | {place}")) from None
                    if tab_rows.count() != 1:
                        raise AssertionError("the opened page did not show one bank row")
                return {
                    "invoice": paid["invoice"],
                    "amount": paid["amount"],
                    "paid": paid["paid"],
                    "listed": True,
                    "dialogs": len(notes),
                }
            finally:
                browser.close()
    finally:
        stop(servers)


def _reach_form_submit(page):
    """Answer what the form asks, then wait until Submit is on the page."""
    for _step in range(4):
        if page.locator('[data-action="form-submit"]').count():
            return
        try:
            page.locator('[data-action="form-answers"]:not([disabled]), [data-action="form-submit"]').first.wait_for(timeout=90000)
        except Exception:
            break
        if page.locator('[data-action="form-submit"]').count():
            return
        boxes = page.locator("[data-need]")
        if not boxes.count():
            break
        for box in boxes.all():
            if not box.input_value():
                box.fill("yes")
        _press(page.locator('[data-action="form-answers"]:not([disabled])'))
        page.wait_for_function(
            """() => {
              if (document.querySelector('[data-action="form-submit"]')) return true;
              const answers = document.querySelector('[data-action="form-answers"]');
              return !!(answers && !answers.disabled && answers.getAttribute("data-busy") !== "1");
            }""",
            timeout=90000,
        )
    if page.locator('[data-action="form-submit"]').count():
        return
    place = page.evaluate("() => location.hash")
    card = page.locator(".table-card").inner_text()[:700]
    raise AssertionError(harness._redact(place + " | " + card))


def fill_form_to_the_end(monkeypatch, tmp_path, presses=1, refresh_before_submit=False, second_tab=False, close_and_open=False):
    """Fill the sample form, submit it, and return the saved history row."""
    from tests.real_life_kit import (
        boot, confirm_payment_pin, open_browser, playwright, prepare, sign_in, stop, unlock, wait_up,
    )

    servers, origin = boot(monkeypatch, tmp_path)
    choice = {"answer": "no"} if refresh_before_submit else {"answer": "yes"}
    notes = []
    try:
        wait_up(origin)
        with playwright() as play:
            browser, context, page = open_browser(play, choice=choice, notes=notes, dialogs="leave")
            try:
                account = prepare(page)
                sign_in(page, origin)
                page.locator('aside a[data-nav="forms"]').click()
                page.locator('[data-action="use-sample-form"]').click()
                page.locator('input[name="purpose"]').fill("New supplier account")
                page.locator('[data-action="fill-form"]').click()
                _reach_form_submit(page)
                held_submit = None
                if refresh_before_submit:
                    page.reload(wait_until="domcontentloaded")
                    page.wait_for_function(
                        """() => {
                          const text = document.body ? document.body.innerText : "";
                          if (text.includes("Connecting") || text.includes("reaching its server")) return false;
                          return !!(document.querySelector('[data-action="unlock"]') || document.querySelector('[data-action="form-submit"]') || document.querySelector('a[data-nav="forms"]'));
                        }""",
                        timeout=20000,
                    )
                    if page.locator('[data-action="unlock"]').count():
                        unlock(page)
                    held_submit = page.locator('[data-action="form-submit"]').count() > 0
                    if not held_submit:
                        if not page.locator('input[name="purpose"]').count():
                            page.locator('aside a[data-nav="forms"]').click()
                        if not page.locator('input[name="purpose"]').count() and page.locator('[data-action="use-sample-form"]').count():
                            page.locator('[data-action="use-sample-form"]').click()
                        purpose = page.locator('input[name="purpose"]')
                        if purpose.count() and not purpose.input_value():
                            purpose.fill("New supplier account")
                        if not page.locator('[data-action="form-submit"]').count() and page.locator('[data-action="fill-form"]').count():
                            page.locator('[data-action="fill-form"]').click()
                        _reach_form_submit(page)
                sent = {}

                def _note_submit(response):
                    url = response.url
                    if response.request.method != "POST" or not url.rstrip("/").endswith("/submit"):
                        return
                    if "/api/forms/" not in url:
                        return
                    try:
                        body = response.json()
                    except Exception:
                        body = {}
                    sent["code"] = response.status
                    sent["run"] = str(body.get("status") or "")
                    sent["message"] = str(body.get("message") or "")[:180]
                    sent["host"] = str(body.get("host") or "")

                page.on("response", _note_submit)
                _press(page.locator('[data-action="form-submit"]'), presses)
                confirm_payment_pin(page)
                try:
                    page.wait_for_function(
                        """() => {
                          const hash = location.hash || "";
                          if (hash.startsWith("#/history")) return true;
                          const card = document.querySelector("#app .table-card");
                          const text = card ? card.innerText : "";
                          const done = [
                            "Submitted.",
                            "The form fill stopped.",
                            "Betty stopped",
                            "Something went wrong.",
                            "not waiting for a submit",
                            "no submit button",
                            "That request was not valid",
                          ];
                          return done.some((line) => text.includes(line));
                        }""",
                        timeout=120000,
                    )
                except Exception:
                    place = page.evaluate("() => location.hash")
                    card = page.locator("#app .table-card").inner_text()
                    tail = card[-800:]
                    note = f"{sent.get('code', '')} {sent.get('run', '')} {sent.get('host', '')} {sent.get('message', '')}"
                    raise AssertionError(harness._redact(place + " | " + note + " | " + tail)) from None
                if not page.evaluate("() => (location.hash || '').startsWith('#/history')"):
                    card = page.locator("#app .table-card").inner_text()
                    note = f"{sent.get('code', '')} {sent.get('run', '')} {sent.get('host', '')} {sent.get('message', '')}"
                    raise AssertionError(harness._redact(note + " | " + card[-800:]))
                row = page.locator("table.cards tbody tr", has_text="127.0.0.1")
                try:
                    row.first.wait_for(timeout=20000)
                except Exception:
                    place = page.evaluate("() => location.hash")
                    card = page.locator("#app .table-card").inner_text()
                    note = f"{sent.get('host', '')} {sent.get('run', '')}"
                    raise AssertionError(harness._redact(place + " | " + note + " | " + card[-800:])) from None
                fields = row.first.locator("td").nth(2).inner_text().strip()
                page.reload(wait_until="domcontentloaded")
                page.wait_for_function(
                    """() => {
                      const text = document.body ? document.body.innerText : "";
                      if (text.includes("Connecting") || text.includes("reaching its server")) return false;
                      return !!(document.querySelector('[data-action="unlock"]') || document.querySelector('a[data-nav="history"]'));
                    }""",
                    timeout=20000,
                )
                if page.locator('[data-action="unlock"]').count():
                    unlock(page)
                page.locator('aside a[data-nav="history"]').click()
                again = page.locator("table.cards tbody tr", has_text="127.0.0.1")
                again.first.wait_for(timeout=20000)
                if again.count() != 1:
                    raise AssertionError("the saved form was not one row")
                if second_tab or close_and_open:
                    if close_and_open:
                        import time
                        page.close()
                        time.sleep(60)
                    other = context.new_page()

                    def _on_dialog(dialog):
                        dialog.accept()

                    other.on("dialog", _on_dialog)
                    prepare(other, account)
                    other.goto(origin + "/", wait_until="domcontentloaded")
                    other.locator('[data-action="unlock"], [data-action="sign-in"], a[data-nav="history"]').first.wait_for(timeout=20000)
                    if other.locator('[data-action="unlock"]').count():
                        unlock(other)
                    elif not other.locator('a[data-nav="history"]').count():
                        _press(other.locator('[data-action="sign-in"]').first)
                        other.locator('[data-action="unlock"]').wait_for(timeout=20000)
                        unlock(other)
                    other.locator('aside a[data-nav="history"]').click()
                    tab_rows = other.locator("table.cards tbody tr", has_text="127.0.0.1")
                    try:
                        tab_rows.first.wait_for(timeout=20000)
                    except Exception:
                        place = other.evaluate("() => ((document.body && document.body.innerText) || '').slice(0, 240)")
                        raise AssertionError(harness._redact(f"the opened page had no form row | {place}")) from None
                    if tab_rows.count() != 1:
                        raise AssertionError("the opened page did not show one form")
                return {
                    "host": "127.0.0.1",
                    "fields": fields,
                    "listed": True,
                    "held": held_submit,
                    "dialogs": len(notes),
                }
            finally:
                browser.close()
    finally:
        stop(servers)


def test_calm_fill_form(monkeypatch, tmp_path):
    record = fill_form_to_the_end(monkeypatch, tmp_path)
    assert record["host"] == "127.0.0.1"
    assert int(record["fields"]) > 0
    assert record["listed"] is True


def test_form_submit_pressed_twice(monkeypatch, tmp_path):
    record = fill_form_to_the_end(monkeypatch, tmp_path, presses=2)
    assert int(record["fields"]) > 0
    assert record["listed"] is True


def test_form_refresh_then_one_row(monkeypatch, tmp_path):
    record = fill_form_to_the_end(monkeypatch, tmp_path, refresh_before_submit=True)
    assert int(record["fields"]) > 0
    assert record["listed"] is True


def test_form_second_tab_shows_one(monkeypatch, tmp_path):
    record = fill_form_to_the_end(monkeypatch, tmp_path, second_tab=True)
    assert record["listed"] is True


def test_form_close_and_open_after_a_minute(monkeypatch, tmp_path):
    record = fill_form_to_the_end(monkeypatch, tmp_path, close_and_open=True)
    assert record["listed"] is True


def _open_company_desk(page, origin):
    """Tick every terms box, then open the desk. A company shows more boxes than the demo."""
    from tests.test_pay_e2e_page import _click, _enabled, _reach_desk

    page.goto(origin + "/", wait_until="domcontentloaded")
    _click(page, '[data-action="sign-in"]')
    page.locator('[data-action="terms-tick"]').first.wait_for(timeout=20000)
    count = page.locator('[data-action="terms-tick"]').count()
    if count < 1:
        raise AssertionError("the terms were not on the page")
    for index in range(count):
        _click(page, f'[data-action="terms-tick"][data-i="{index}"]')
    _enabled(page, '[data-action="terms-continue"]')
    _click(page, '[data-action="terms-continue"]')
    _click(page, '[data-action="setup-look"]')
    _click(page, '[data-action="vault-sign"]')
    _reach_desk(page)


def put_paper_in_a_drawer(monkeypatch, tmp_path, presses=1, refresh_before_save=False, second_tab=False, close_and_open=False):
    """Save one paper in a new drawer on a signed-in company, and return it."""
    from eth_account import Account

    from tests.real_life_kit import (
        boot, open_browser, playwright, prepare, stop, unlock, wait_up,
    )

    account = Account.create()
    servers, origin = boot(
        monkeypatch,
        tmp_path,
        extra={"BETTY_MODE": "self-hosted", "OWNER_WALLET": account.address},
    )
    notes = []
    # "no" accepts the browser's leave warning so a refresh actually happens, and dismisses other questions.
    choice = {"answer": "no"} if refresh_before_save else {"answer": "yes"}
    sheet = tmp_path / "shop-lease.txt"
    sheet.write_text("Shop lease\n", encoding="utf-8")
    try:
        wait_up(origin)
        with playwright() as play:
            browser, context, page = open_browser(play, choice=choice, notes=notes)
            try:
                prepare(page, account)
                _open_company_desk(page, origin)
                page.locator('aside a[data-nav="papers"]').click()
                page.locator("#new-drawer").fill("Lease")
                _press(page.locator('[data-action="drawer-add"]'))
                page.get_by_role("heading", name="Lease", exact=True).wait_for(timeout=20000)
                page.locator("#paper-files").set_input_files(str(sheet))
                page.locator("#paper-name").fill("Shop lease")
                page.locator("#paper-drawer").select_option(label="Lease")
                held_name = None
                if refresh_before_save:
                    page.reload(wait_until="domcontentloaded")
                    page.wait_for_function(
                        """() => {
                          const text = document.body ? document.body.innerText : "";
                          if (text.includes("Connecting") || text.includes("reaching its server")) return false;
                          return !!(document.querySelector('[data-action="unlock"]') || document.querySelector('a[data-nav="papers"]') || document.querySelector("#paper-name"));
                        }""",
                        timeout=20000,
                    )
                    if page.locator('[data-action="unlock"]').count():
                        unlock(page)
                    if not page.locator("#paper-name").count():
                        page.locator('aside a[data-nav="papers"]').click()
                    held = page.locator("#paper-name").count() and page.locator("#paper-name").input_value() == "Shop lease"
                    held_name = bool(held)
                    if not notes and not held:
                        place = page.evaluate("() => (location.hash || '') + ' ' + ((document.body && document.body.innerText) || '').slice(0, 240)")
                        raise AssertionError(harness._redact(f"typed name was lost and the page did not ask | dialogs={len(notes)} | {place}"))
                    # A reload drops the chosen file. Put that file back, then the name if the page dropped it.
                    page.locator("#paper-files").set_input_files(str(sheet))
                    page.locator("p.fine", has_text="shop-lease.txt").first.wait_for(timeout=10000)
                    if not held:
                        page.locator("#paper-name").fill("Shop lease")
                    page.locator("#paper-drawer").select_option(label="Lease")
                _press(page.locator('[data-action="paper-save"]'), presses)
                saved = page.locator("li.stack", has_text="Shop lease")
                try:
                    saved.first.wait_for(timeout=30000)
                except Exception:
                    err = page.locator(".error").first.inner_text() if page.locator(".error").count() else ""
                    card = page.locator("#app").inner_text()[-800:]
                    raise AssertionError(harness._redact(f"held={held_name} dialogs={len(notes)} | " + err + " | " + card)) from None
                page.reload(wait_until="domcontentloaded")
                page.wait_for_function(
                    """() => {
                      const text = document.body ? document.body.innerText : "";
                      if (text.includes("Connecting") || text.includes("reaching its server")) return false;
                      return !!(document.querySelector('[data-action="unlock"]') || document.querySelector('a[data-nav="papers"]'));
                    }""",
                    timeout=20000,
                )
                if page.locator('[data-action="unlock"]').count():
                    unlock(page)
                page.locator('aside a[data-nav="papers"]').click()
                again = page.locator("li.stack", has_text="Shop lease")
                again.first.wait_for(timeout=20000)
                if again.count() != 1:
                    raise AssertionError("the saved paper was not one row")
                if second_tab or close_and_open:
                    if close_and_open:
                        import time
                        page.close()
                        time.sleep(60)
                    other = context.new_page()

                    def _on_dialog(dialog):
                        dialog.accept()

                    other.on("dialog", _on_dialog)
                    prepare(other, account)
                    other.goto(origin + "/", wait_until="domcontentloaded")
                    other.locator('[data-action="unlock"], [data-action="sign-in"], a[data-nav="papers"]').first.wait_for(timeout=20000)
                    if other.locator('[data-action="unlock"]').count():
                        unlock(other)
                    elif not other.locator('a[data-nav="papers"]').count():
                        _press(other.locator('[data-action="sign-in"]').first)
                        other.locator('[data-action="unlock"]').wait_for(timeout=20000)
                        unlock(other)
                    other.locator('aside a[data-nav="papers"]').click()
                    tab_rows = other.locator("li.stack", has_text="Shop lease")
                    try:
                        tab_rows.first.wait_for(timeout=20000)
                    except Exception:
                        place = other.evaluate("() => ((document.body && document.body.innerText) || '').slice(0, 240)")
                        raise AssertionError(harness._redact(f"the opened page had no paper | {place}")) from None
                    if tab_rows.count() != 1:
                        raise AssertionError("the opened page did not show one paper")
                return {
                    "name": "Shop lease",
                    "drawer": "Lease",
                    "listed": True,
                    "held": held_name,
                    "dialogs": len(notes),
                }
            finally:
                browser.close()
    finally:
        stop(servers)


def test_calm_put_paper_in_a_drawer(monkeypatch, tmp_path):
    record = put_paper_in_a_drawer(monkeypatch, tmp_path)
    assert record["name"] == "Shop lease"
    assert record["drawer"] == "Lease"
    assert record["listed"] is True


def test_paper_save_pressed_twice(monkeypatch, tmp_path):
    record = put_paper_in_a_drawer(monkeypatch, tmp_path, presses=2)
    assert record["name"] == "Shop lease"
    assert record["listed"] is True


def test_paper_refresh_asks_then_saves_one(monkeypatch, tmp_path):
    record = put_paper_in_a_drawer(monkeypatch, tmp_path, refresh_before_save=True)
    assert record["name"] == "Shop lease"
    assert record["listed"] is True
    assert record["held"] or record["dialogs"] >= 1


def test_paper_second_tab_shows_one(monkeypatch, tmp_path):
    record = put_paper_in_a_drawer(monkeypatch, tmp_path, second_tab=True)
    assert record["name"] == "Shop lease"
    assert record["listed"] is True


def test_paper_close_and_open_after_a_minute(monkeypatch, tmp_path):
    record = put_paper_in_a_drawer(monkeypatch, tmp_path, close_and_open=True)
    assert record["name"] == "Shop lease"
    assert record["listed"] is True


def take_the_first_visit(monkeypatch, tmp_path, presses=1, refresh_midway=False, second_tab=False, close_and_open=False):
    """Walk the demo tour to the last step and return the offer that follows it."""
    from tests.real_life_kit import boot, open_browser, playwright, stop, wait_up

    servers, origin = boot(monkeypatch, tmp_path)
    try:
        wait_up(origin)
        with playwright() as play:
            browser, context, page = open_browser(play)
            try:
                page.goto(origin + "/", wait_until="domcontentloaded")
                _press(page.locator("[data-action=start-tour]"), presses)
                kept = None
                if second_tab:
                    page.locator('.tour-tip[data-tour-step="0"]').wait_for(timeout=10000)
                    other = page.context.new_page()
                    other.goto(origin + "/", wait_until="domcontentloaded")
                    other.wait_for_function(
                        """() => {
                          const text = document.body ? document.body.innerText : "";
                          return text && !text.includes("Connecting") && !text.includes("reaching its server");
                        }""",
                        timeout=20000,
                    )
                    if other.locator(".tour-tip").count():
                        raise AssertionError("the second tab opened the tour")
                    if not other.locator("[data-action=start-tour]").count():
                        place = other.evaluate("() => ((document.body && document.body.innerText) || '').slice(0, 240)")
                        raise AssertionError(harness._redact(f"the second tab was not the first page | {place}"))
                if close_and_open:
                    import time
                    page.locator('.tour-tip[data-tour-step="0"]').wait_for(timeout=10000)
                    page.close()
                    time.sleep(60)
                    page = context.new_page()
                    page.goto(origin + "/", wait_until="domcontentloaded")
                    page.wait_for_function(
                        """() => {
                          const text = document.body ? document.body.innerText : "";
                          return text && !text.includes("Connecting") && !text.includes("reaching its server");
                        }""",
                        timeout=20000,
                    )
                    if page.locator(".tour-tip").count():
                        raise AssertionError("the closed tour was still open")
                    page.locator("[data-action=start-tour]").click()
                if refresh_midway:
                    page.locator('.tour-tip[data-tour-step="0"]').wait_for(timeout=10000)
                    page.reload(wait_until="domcontentloaded")
                    page.wait_for_function(
                        """() => {
                          const text = document.body ? document.body.innerText : "";
                          return text && !text.includes("Connecting") && !text.includes("reaching its server");
                        }""",
                        timeout=20000,
                    )
                    kept = page.locator('.tour-tip[data-tour-step="0"]').count() > 0
                    if not kept:
                        place = page.evaluate("() => ((document.body && document.body.innerText) || '').slice(0, 300)")
                        raise AssertionError(harness._redact(f"the tour step was gone after a refresh | {place}"))
                for index in range(7):
                    page.locator(f'.tour-tip[data-tour-step="{index}"]').wait_for(timeout=10000)
                    page.locator("[data-action=tour-next]").click()
                page.locator("text=Sign in to use your own company").wait_for(timeout=10000)
                gone = page.evaluate(
                    """() => {
                      let tour = "1";
                      try { tour = sessionStorage.getItem("ab.tour") || ""; } catch (e) { tour = "1"; }
                      return { tour: tour, tip: !!document.querySelector(".tour-tip") };
                    }"""
                )
                if gone["tour"] or gone["tip"]:
                    raise AssertionError("the tour was still open")
                return {"offer": "Sign in to use your own company", "finished": True, "kept": kept}
            finally:
                browser.close()
    finally:
        stop(servers)


def test_tour_start_pressed_twice(monkeypatch, tmp_path):
    record = take_the_first_visit(monkeypatch, tmp_path, presses=2)
    assert record["offer"] == "Sign in to use your own company"
    assert record["finished"] is True


def test_tour_close_and_open_after_a_minute(monkeypatch, tmp_path):
    record = take_the_first_visit(monkeypatch, tmp_path, close_and_open=True)
    assert record["finished"] is True


def test_tour_second_tab_stays_on_the_first_page(monkeypatch, tmp_path):
    record = take_the_first_visit(monkeypatch, tmp_path, second_tab=True)
    assert record["finished"] is True


def test_tour_refresh_keeps_the_step(monkeypatch, tmp_path):
    record = take_the_first_visit(monkeypatch, tmp_path, refresh_midway=True)
    assert record["finished"] is True
    assert record["kept"] is True


def test_calm_first_visit(monkeypatch, tmp_path):
    record = take_the_first_visit(monkeypatch, tmp_path)
    assert record["offer"] == "Sign in to use your own company"
    assert record["finished"] is True


def test_bank_close_and_open_after_a_minute(monkeypatch, tmp_path):
    record = match_bank_file(monkeypatch, tmp_path, close_and_open=True)
    assert record["listed"] is True


def test_bank_second_tab_shows_one(monkeypatch, tmp_path):
    record = match_bank_file(monkeypatch, tmp_path, second_tab=True)
    assert record["listed"] is True


def test_bank_refresh_then_one_match(monkeypatch, tmp_path):
    record = match_bank_file(monkeypatch, tmp_path, refresh_before_save=True)
    assert record["listed"] is True


def test_bank_save_pressed_twice(monkeypatch, tmp_path):
    record = match_bank_file(monkeypatch, tmp_path, presses=2)
    assert record["listed"] is True


def test_calm_match_bank_file(monkeypatch, tmp_path):
    record = match_bank_file(monkeypatch, tmp_path)
    assert record["invoice"]
    assert record["amount"]
    assert record["paid"]
    assert record["listed"] is True


def test_picture_close_and_open_after_a_minute(monkeypatch, tmp_path):
    record = read_bill_from_picture(monkeypatch, tmp_path, close_and_open=True)
    assert record["invoice_number"] == "HS2202"
    assert record["listed"] is True


def test_picture_second_tab_shows_one(monkeypatch, tmp_path):
    record = read_bill_from_picture(monkeypatch, tmp_path, second_tab=True)
    assert record["invoice_number"] == "HS2202"
    assert record["listed"] is True


def test_picture_refresh_then_one_bill(monkeypatch, tmp_path):
    record = read_bill_from_picture(monkeypatch, tmp_path, refresh_before_confirm=True)
    assert record["invoice_number"] == "HS2202"
    assert record["listed"] is True


def test_picture_confirm_pressed_twice(monkeypatch, tmp_path):
    record = read_bill_from_picture(monkeypatch, tmp_path, presses=2)
    assert record["invoice_number"] == "HS2202"
    assert record["listed"] is True


def test_calm_read_bill_from_picture(monkeypatch, tmp_path):
    record = read_bill_from_picture(monkeypatch, tmp_path)
    assert record["invoice_number"] == "HS2202"
    assert record["due_date"] == "2026-04-16"
    assert "19.40" in record["amount"]
    assert record["vendor"] == "Harbor Salt"
    assert record["file_name"] == "bill-picture.png"
    assert record["listed"] is True


VENDOR_HAND = "Harbor Reed Supply"


def _open_new_vendor(page):
    page.locator('aside a[data-nav="bills"]').click()
    link = page.locator('a[href="#/vendor/new"]')
    if link.count():
        link.first.click()
    else:
        page.evaluate("() => { location.hash = '#/vendor/new'; }")
    page.locator('input[name="legal_name"]').first.wait_for(timeout=20000)


def _vendor_rows(page, name):
    page.evaluate("() => { location.hash = '#/vendors'; }")
    page.wait_for_function("() => (location.hash || '').startsWith('#/vendors')", timeout=20000)
    return page.locator("#app table.cards tbody tr", has_text=name)


def add_a_vendor(monkeypatch, tmp_path, presses=1, refresh_before_save=False, second_tab=False, close_and_open=False):
    """Save one vendor on the demo, and return the saved row."""
    from tests.real_life_kit import boot, open_browser, playwright, prepare, sign_in, stop, unlock, wait_up

    name = VENDOR_HAND
    servers, origin = boot(monkeypatch, tmp_path)
    notes = []
    choice = {"answer": "no"} if refresh_before_save else {"answer": "yes"}
    try:
        wait_up(origin)
        with playwright() as play:
            browser, context, page = open_browser(play, choice=choice, notes=notes)
            try:
                account = prepare(page)
                sign_in(page, origin)
                _open_new_vendor(page)
                page.locator('input[name="legal_name"]').fill(name)
                held_name = None
                if refresh_before_save:
                    page.reload(wait_until="domcontentloaded")
                    page.wait_for_function(
                        """() => {
                          const text = document.body ? document.body.innerText : "";
                          if (text.includes("Connecting") || text.includes("reaching its server")) return false;
                          return !!(document.querySelector('[data-action="unlock"]') || document.querySelector('a[data-nav="bills"]') || document.querySelector('input[name="legal_name"]'));
                        }""",
                        timeout=20000,
                    )
                    if page.locator('[data-action="unlock"]').count():
                        unlock(page)
                    if not page.locator('input[name="legal_name"]').count():
                        _open_new_vendor(page)
                    held = page.locator('input[name="legal_name"]').input_value() == name
                    held_name = bool(held)
                    if not notes and not held:
                        place = page.evaluate("() => (location.hash || '') + ' ' + ((document.body && document.body.innerText) || '').slice(0, 240)")
                        raise AssertionError(harness._redact(f"typed name was lost and the page did not ask | dialogs={len(notes)} | {place}"))
                    if not held:
                        page.locator('input[name="legal_name"]').fill(name)
                    # The refresh is done. Saving moves to the vendor page, and that question has to be accepted.
                    choice["answer"] = "yes"
                _press(page.locator('[data-action="save-vendor"]'), presses)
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
                    place = page.evaluate("() => (location.hash || '') + ' ' + ((document.body && document.body.innerText) || '').slice(0, 400)")
                    raise AssertionError(harness._redact(f"save did not open the vendor | held={held_name} dialogs={len(notes)} | {place}")) from None
                page.reload(wait_until="domcontentloaded")
                page.wait_for_function(
                    """() => {
                      const text = document.body ? document.body.innerText : "";
                      if (text.includes("Connecting") || text.includes("reaching its server")) return false;
                      return !!(document.querySelector('[data-action="unlock"]') || document.querySelector('a[data-nav="bills"]'));
                    }""",
                    timeout=20000,
                )
                if page.locator('[data-action="unlock"]').count():
                    unlock(page)
                saved = _vendor_rows(page, name)
                saved.first.wait_for(timeout=20000)
                if saved.count() != 1:
                    raise AssertionError("the saved vendor was not one row")
                if second_tab or close_and_open:
                    if close_and_open:
                        import time
                        page.close()
                        time.sleep(60)
                        other = context.new_page()
                    else:
                        other = context.new_page()

                    def _on_dialog(dialog):
                        dialog.accept()

                    other.on("dialog", _on_dialog)
                    prepare(other, account)
                    other.goto(origin + "/", wait_until="domcontentloaded")
                    other.locator('[data-action="unlock"], [data-action="sign-in"], a[data-nav="bills"]').first.wait_for(timeout=20000)
                    if other.locator('[data-action="sign-in"]').count() and not other.locator('[data-action="unlock"]').count():
                        _press(other.locator('[data-action="sign-in"]').first)
                        other.locator('[data-action="unlock"]').wait_for(timeout=20000)
                    if other.locator('[data-action="unlock"]').count():
                        unlock(other)
                    tab_rows = _vendor_rows(other, name)
                    try:
                        tab_rows.first.wait_for(timeout=20000)
                    except Exception:
                        place = other.evaluate("() => ((document.body && document.body.innerText) || '').slice(0, 300)")
                        raise AssertionError(harness._redact(f"the opened page had no vendor row | {place}")) from None
                    if tab_rows.count() != 1:
                        raise AssertionError("the opened page did not show one vendor")
                return {
                    "name": name,
                    "listed": True,
                    "held": held_name,
                    "dialogs": len(notes),
                }
            finally:
                browser.close()
    finally:
        stop(servers)


def test_vendor_refresh_asks_then_saves_one(monkeypatch, tmp_path):
    record = add_a_vendor(monkeypatch, tmp_path, refresh_before_save=True)
    assert record["name"] == VENDOR_HAND
    assert record["listed"] is True
    assert record["held"] is True or record["dialogs"] >= 1


def test_vendor_second_tab_shows_one(monkeypatch, tmp_path):
    record = add_a_vendor(monkeypatch, tmp_path, second_tab=True)
    assert record["name"] == VENDOR_HAND
    assert record["listed"] is True


def test_vendor_close_and_open_after_a_minute(monkeypatch, tmp_path):
    record = add_a_vendor(monkeypatch, tmp_path, close_and_open=True)
    assert record["name"] == VENDOR_HAND
    assert record["listed"] is True


BILL_HAND = "GL-7711"
BILL_VENDOR = "Harborline Flour Mills"


def _open_new_bill(page):
    page.locator('aside a[data-nav="bills"]').click()
    link = page.locator('a[href="#/bill/new"]')
    if link.count():
        link.first.click()
    else:
        page.evaluate("() => { location.hash = '#/bill/new'; }")
    page.locator('input[name="invoice_number"]').first.wait_for(timeout=20000)


def _fill_new_bill(page):
    page.locator('select[name="vendor_id"]').select_option(label=BILL_VENDOR)
    page.locator('input[name="invoice_number"]').fill(BILL_HAND)
    page.locator('input[name="amount"]').fill("12.50")
    for field, value in (("invoice_date", "2026-12-01"), ("date_received", "2026-12-02"), ("due_date", "2026-12-20")):
        box = page.locator(f'input[name="{field}"]')
        if box.count() and not box.input_value():
            box.fill(value)


def _bill_rows(page, invoice):
    page.evaluate("() => { location.hash = '#/bills'; }")
    page.wait_for_function("() => (location.hash || '').startsWith('#/bills')", timeout=20000)
    return page.locator("#app table.cards tbody tr", has_text=invoice)


def add_a_bill(monkeypatch, tmp_path, presses=1, refresh_before_save=False, second_tab=False, close_and_open=False):
    """Save one bill by hand on the demo, and return the saved row."""
    from tests.real_life_kit import boot, open_browser, playwright, prepare, sign_in, stop, unlock, wait_up

    invoice = BILL_HAND
    servers, origin = boot(monkeypatch, tmp_path)
    notes = []
    choice = {"answer": "no"} if refresh_before_save else {"answer": "yes"}
    try:
        wait_up(origin)
        with playwright() as play:
            browser, context, page = open_browser(play, choice=choice, notes=notes)
            try:
                account = prepare(page)
                sign_in(page, origin)
                _open_new_bill(page)
                _fill_new_bill(page)
                held_name = None
                if refresh_before_save:
                    page.reload(wait_until="domcontentloaded")
                    page.wait_for_function(
                        """() => {
                          const text = document.body ? document.body.innerText : "";
                          if (text.includes("Connecting") || text.includes("reaching its server")) return false;
                          return !!(document.querySelector('[data-action="unlock"]') || document.querySelector('a[data-nav="bills"]') || document.querySelector('input[name="invoice_number"]'));
                        }""",
                        timeout=20000,
                    )
                    if page.locator('[data-action="unlock"]').count():
                        unlock(page)
                    if not page.locator('input[name="invoice_number"]').count():
                        _open_new_bill(page)
                    typed = page.locator('input[name="invoice_number"]').input_value()
                    amount = page.locator('input[name="amount"]').input_value() if page.locator('input[name="amount"]').count() else ""
                    money = "".join(ch for ch in amount if ch.isdigit() or ch == ".")
                    held = typed == invoice and money in ("12.50", "12.5")
                    held_name = bool(held)
                    if not notes and not held:
                        place = page.evaluate("() => (location.hash || '') + ' ' + ((document.body && document.body.innerText) || '').slice(0, 240)")
                        raise AssertionError(harness._redact(f"typed bill was lost and the page did not ask | dialogs={len(notes)} | {place}"))
                    if not held:
                        _fill_new_bill(page)
                    choice["answer"] = "yes"
                _press(page.locator('[data-action="save-bill"]'), presses)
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
                    place = page.evaluate("() => (location.hash || '') + ' ' + ((document.body && document.body.innerText) || '').slice(0, 400)")
                    raise AssertionError(harness._redact(f"save did not open the bill | held={held_name} dialogs={len(notes)} | {place}")) from None
                page.reload(wait_until="domcontentloaded")
                page.wait_for_function(
                    """() => {
                      const text = document.body ? document.body.innerText : "";
                      if (text.includes("Connecting") || text.includes("reaching its server")) return false;
                      return !!(document.querySelector('[data-action="unlock"]') || document.querySelector('a[data-nav="bills"]'));
                    }""",
                    timeout=20000,
                )
                if page.locator('[data-action="unlock"]').count():
                    unlock(page)
                saved = _bill_rows(page, invoice)
                saved.first.wait_for(timeout=20000)
                if saved.count() != 1:
                    raise AssertionError("the saved bill was not one row")
                if second_tab or close_and_open:
                    if close_and_open:
                        import time
                        page.close()
                        time.sleep(60)
                        other = context.new_page()
                    else:
                        other = context.new_page()

                    def _on_dialog(dialog):
                        dialog.accept()

                    other.on("dialog", _on_dialog)
                    prepare(other, account)
                    other.goto(origin + "/", wait_until="domcontentloaded")
                    other.locator('[data-action="unlock"], [data-action="sign-in"], a[data-nav="bills"]').first.wait_for(timeout=20000)
                    if other.locator('[data-action="sign-in"]').count() and not other.locator('[data-action="unlock"]').count():
                        _press(other.locator('[data-action="sign-in"]').first)
                        other.locator('[data-action="unlock"]').wait_for(timeout=20000)
                    if other.locator('[data-action="unlock"]').count():
                        unlock(other)
                    tab_rows = _bill_rows(other, invoice)
                    try:
                        tab_rows.first.wait_for(timeout=20000)
                    except Exception:
                        place = other.evaluate("() => ((document.body && document.body.innerText) || '').slice(0, 300)")
                        raise AssertionError(harness._redact(f"the opened page had no bill row | {place}")) from None
                    if tab_rows.count() != 1:
                        raise AssertionError("the opened page did not show one bill")
                return {
                    "invoice": invoice,
                    "listed": True,
                    "held": held_name,
                    "dialogs": len(notes),
                }
            finally:
                browser.close()
    finally:
        stop(servers)


def test_bill_refresh_asks_then_saves_one(monkeypatch, tmp_path):
    record = add_a_bill(monkeypatch, tmp_path, refresh_before_save=True)
    assert record["invoice"] == BILL_HAND
    assert record["listed"] is True
    assert record["held"] is True or record["dialogs"] >= 1


def test_bill_second_tab_shows_one(monkeypatch, tmp_path):
    record = add_a_bill(monkeypatch, tmp_path, second_tab=True)
    assert record["invoice"] == BILL_HAND
    assert record["listed"] is True


def test_bill_close_and_open_after_a_minute(monkeypatch, tmp_path):
    record = add_a_bill(monkeypatch, tmp_path, close_and_open=True)
    assert record["invoice"] == BILL_HAND
    assert record["listed"] is True


MESSAGE_HAND = "The flour arrives Tuesday."


def _open_messages(page):
    page.locator('aside a[data-nav="messages"]').click()
    page.locator('textarea[name="text"]').first.wait_for(timeout=20000)


def _message_count(page, note):
    return page.get_by_text(note).count()


def write_a_message(monkeypatch, tmp_path, presses=1, refresh_before_send=False, second_tab=False, close_and_open=False):
    """Send one team message on the demo, and return it."""
    from tests.real_life_kit import boot, open_browser, playwright, prepare, sign_in, stop, unlock, wait_up

    note = MESSAGE_HAND
    servers, origin = boot(monkeypatch, tmp_path)
    notes = []
    choice = {"answer": "no"} if refresh_before_send else {"answer": "yes"}
    try:
        wait_up(origin)
        with playwright() as play:
            browser, context, page = open_browser(play, choice=choice, notes=notes)
            try:
                account = prepare(page)
                sign_in(page, origin)
                _open_messages(page)
                page.locator('textarea[name="text"]').fill(note)
                held_name = None
                if refresh_before_send:
                    page.reload(wait_until="domcontentloaded")
                    page.wait_for_function(
                        """() => {
                          const text = document.body ? document.body.innerText : "";
                          if (text.includes("Connecting") || text.includes("reaching its server")) return false;
                          return !!(document.querySelector('[data-action="unlock"]') || document.querySelector('a[data-nav="messages"]') || document.querySelector('textarea[name="text"]'));
                        }""",
                        timeout=20000,
                    )
                    if page.locator('[data-action="unlock"]').count():
                        unlock(page)
                    if not page.locator('textarea[name="text"]').count():
                        _open_messages(page)
                    held = page.locator('textarea[name="text"]').input_value() == note
                    held_name = bool(held)
                    if not notes and not held:
                        place = page.evaluate("() => (location.hash || '') + ' ' + ((document.body && document.body.innerText) || '').slice(0, 240)")
                        raise AssertionError(harness._redact(f"typed message was lost and the page did not ask | dialogs={len(notes)} | {place}"))
                    if not held:
                        page.locator('textarea[name="text"]').fill(note)
                    choice["answer"] = "yes"
                _press(page.locator('[data-action="message-send"]'), presses)
                try:
                    page.get_by_text(note).first.wait_for(timeout=20000)
                except Exception:
                    place = page.evaluate("() => (location.hash || '') + ' ' + ((document.body && document.body.innerText) || '').slice(0, 400)")
                    raise AssertionError(harness._redact(f"the message was not on the page | held={held_name} dialogs={len(notes)} | {place}")) from None
                page.reload(wait_until="domcontentloaded")
                page.wait_for_function(
                    """() => {
                      const text = document.body ? document.body.innerText : "";
                      if (text.includes("Connecting") || text.includes("reaching its server")) return false;
                      return !!(document.querySelector('[data-action="unlock"]') || document.querySelector('a[data-nav="messages"]'));
                    }""",
                    timeout=20000,
                )
                if page.locator('[data-action="unlock"]').count():
                    unlock(page)
                _open_messages(page)
                saved = _message_count(page, note)
                if saved != 1:
                    raise AssertionError(f"the saved message was not one row ({saved})")
                if second_tab or close_and_open:
                    if close_and_open:
                        import time
                        page.close()
                        time.sleep(60)
                        other = context.new_page()
                    else:
                        other = context.new_page()

                    def _on_dialog(dialog):
                        dialog.accept()

                    other.on("dialog", _on_dialog)
                    prepare(other, account)
                    other.goto(origin + "/", wait_until="domcontentloaded")
                    other.locator('[data-action="unlock"], [data-action="sign-in"], a[data-nav="messages"]').first.wait_for(timeout=20000)
                    if other.locator('[data-action="sign-in"]').count() and not other.locator('[data-action="unlock"]').count():
                        _press(other.locator('[data-action="sign-in"]').first)
                        other.locator('[data-action="unlock"]').wait_for(timeout=20000)
                    if other.locator('[data-action="unlock"]').count():
                        unlock(other)
                    _open_messages(other)
                    tab_count = _message_count(other, note)
                    if tab_count != 1:
                        place = other.evaluate("() => ((document.body && document.body.innerText) || '').slice(0, 300)")
                        raise AssertionError(harness._redact(f"the opened page did not show one message ({tab_count}) | {place}"))
                return {
                    "note": note,
                    "listed": True,
                    "held": held_name,
                    "dialogs": len(notes),
                }
            finally:
                browser.close()
    finally:
        stop(servers)


def test_message_refresh_asks_then_sends_one(monkeypatch, tmp_path):
    record = write_a_message(monkeypatch, tmp_path, refresh_before_send=True)
    assert record["note"] == MESSAGE_HAND
    assert record["listed"] is True
    assert record["held"] is True or record["dialogs"] >= 1


def test_message_send_pressed_twice(monkeypatch, tmp_path):
    record = write_a_message(monkeypatch, tmp_path, presses=2)
    assert record["note"] == MESSAGE_HAND
    assert record["listed"] is True


def test_message_second_tab_shows_one(monkeypatch, tmp_path):
    record = write_a_message(monkeypatch, tmp_path, second_tab=True)
    assert record["note"] == MESSAGE_HAND
    assert record["listed"] is True


def test_message_close_and_open_after_a_minute(monkeypatch, tmp_path):
    record = write_a_message(monkeypatch, tmp_path, close_and_open=True)
    assert record["note"] == MESSAGE_HAND
    assert record["listed"] is True


def _open_team(page):
    page.locator('aside a[data-nav="team"]').click()
    page.locator('input[name="wallet"]').first.wait_for(timeout=20000)


def _team_count(page):
    return page.locator("#app table.cards tbody tr").count()


def invite_a_person(monkeypatch, tmp_path, presses=1, refresh_before_invite=False, second_tab=False, close_and_open=False):
    """Invite one person on the demo, and return the row count."""
    from eth_account import Account

    from tests.real_life_kit import (
        boot, confirm_payment_pin, open_browser, playwright, prepare, sign_in, stop, unlock, wait_up,
    )

    address = Account.create().address
    servers, origin = boot(monkeypatch, tmp_path)
    notes = []
    choice = {"answer": "no"} if refresh_before_invite else {"answer": "yes"}
    try:
        wait_up(origin)
        with playwright() as play:
            browser, context, page = open_browser(play, choice=choice, notes=notes)
            try:
                account = prepare(page)
                sign_in(page, origin)
                _open_team(page)
                before = _team_count(page)
                page.locator('input[name="wallet"]').fill(address)
                held_name = None
                if refresh_before_invite:
                    page.reload(wait_until="domcontentloaded")
                    page.wait_for_function(
                        """() => {
                          const text = document.body ? document.body.innerText : "";
                          if (text.includes("Connecting") || text.includes("reaching its server")) return false;
                          return !!(document.querySelector('[data-action="unlock"]') || document.querySelector('a[data-nav="team"]') || document.querySelector('input[name="wallet"]'));
                        }""",
                        timeout=20000,
                    )
                    if page.locator('[data-action="unlock"]').count():
                        unlock(page)
                    if not page.locator('input[name="wallet"]').count():
                        _open_team(page)
                    held = page.locator('input[name="wallet"]').input_value() == address
                    held_name = bool(held)
                    if not notes and not held:
                        place = page.evaluate("() => (location.hash || '') + ' ' + ((document.body && document.body.innerText) || '').slice(0, 240)")
                        raise AssertionError(harness._redact(f"typed invite was lost and the page did not ask | dialogs={len(notes)} | {place}"))
                    if not held:
                        page.locator('input[name="wallet"]').fill(address)
                    choice["answer"] = "yes"
                _press(page.locator('[data-action="invite"]'), presses)
                confirm_payment_pin(page)
                try:
                    page.wait_for_function(
                        """(want) => document.querySelectorAll('#app table.cards tbody tr').length === want""",
                        arg=before + 1,
                        timeout=20000,
                    )
                except Exception:
                    place = page.evaluate("() => (location.hash || '') + ' ' + ((document.body && document.body.innerText) || '').slice(0, 300)")
                    raise AssertionError(harness._redact(f"invite did not add one person | rows={_team_count(page)} before={before} held={held_name} dialogs={len(notes)} | {place}")) from None
                page.reload(wait_until="domcontentloaded")
                page.wait_for_function(
                    """() => {
                      const text = document.body ? document.body.innerText : "";
                      if (text.includes("Connecting") || text.includes("reaching its server")) return false;
                      return !!(document.querySelector('[data-action="unlock"]') || document.querySelector('a[data-nav="team"]'));
                    }""",
                    timeout=20000,
                )
                if page.locator('[data-action="unlock"]').count():
                    unlock(page)
                _open_team(page)
                saved = _team_count(page)
                if saved != before + 1:
                    raise AssertionError(f"the invite was not one new row ({before} then {saved})")
                if second_tab or close_and_open:
                    if close_and_open:
                        import time
                        page.close()
                        time.sleep(60)
                        other = context.new_page()
                    else:
                        other = context.new_page()

                    def _on_dialog(dialog):
                        dialog.accept()

                    other.on("dialog", _on_dialog)
                    prepare(other, account)
                    other.goto(origin + "/", wait_until="domcontentloaded")
                    other.locator('[data-action="unlock"], [data-action="sign-in"], a[data-nav="team"]').first.wait_for(timeout=20000)
                    if other.locator('[data-action="sign-in"]').count() and not other.locator('[data-action="unlock"]').count():
                        _press(other.locator('[data-action="sign-in"]').first)
                        other.locator('[data-action="unlock"]').wait_for(timeout=20000)
                    if other.locator('[data-action="unlock"]').count():
                        unlock(other)
                    _open_team(other)
                    tab_count = _team_count(other)
                    if tab_count != before + 1:
                        place = other.evaluate("() => ((document.body && document.body.innerText) || '').slice(0, 300)")
                        raise AssertionError(harness._redact(f"the opened page did not show one new person ({before} then {tab_count}) | {place}"))
                return {
                    "before": before,
                    "after": saved,
                    "listed": True,
                    "held": held_name,
                    "dialogs": len(notes),
                }
            finally:
                browser.close()
    finally:
        stop(servers)


def test_invite_refresh_asks_then_adds_one(monkeypatch, tmp_path):
    record = invite_a_person(monkeypatch, tmp_path, refresh_before_invite=True)
    assert record["after"] == record["before"] + 1
    assert record["listed"] is True
    assert record["held"] is True or record["dialogs"] >= 1


def test_invite_pressed_twice(monkeypatch, tmp_path):
    record = invite_a_person(monkeypatch, tmp_path, presses=2)
    assert record["after"] == record["before"] + 1
    assert record["listed"] is True


def test_invite_second_tab_shows_one(monkeypatch, tmp_path):
    record = invite_a_person(monkeypatch, tmp_path, second_tab=True)
    assert record["after"] == record["before"] + 1
    assert record["listed"] is True


def test_invite_close_and_open_after_a_minute(monkeypatch, tmp_path):
    record = invite_a_person(monkeypatch, tmp_path, close_and_open=True)
    assert record["after"] == record["before"] + 1
    assert record["listed"] is True


def _finish_from_terms(page):
    """The terms page is already open. Finish it once and land on the desk."""
    from tests.real_life_kit import fill_pins

    ticks = page.locator('[data-action="terms-tick"]')
    if ticks.count() != 4:
        raise AssertionError("terms were not one page")
    for index in range(4):
        _press(page.locator(f'[data-action="terms-tick"][data-i="{index}"]'))
    _press(page.locator('[data-action="terms-continue"]'))
    page.locator('[data-action="setup-look"]').click()
    page.locator('[data-action="vault-sign"]').click()
    page.locator('input[name="login_pin"]').first.wait_for(state="visible", timeout=20000)
    fill_pins(page)
    save = page.locator('[data-action="save-pins"]')
    save.wait_for(timeout=20000)
    if save.get_attribute("disabled") is not None:
        page.wait_for_timeout(15000)
        fill_pins(page)
    _press(save)
    page.locator('aside a[data-nav="bills"]').first.wait_for(timeout=120000)


def _one_desk(page, origin):
    from tests.real_life_kit import sign_in

    if page.locator('[data-action="terms-tick"]:visible').count() == 4:
        _finish_from_terms(page)
    elif not page.locator('aside a[data-nav="bills"]').count():
        sign_in(page, origin)
    if not page.locator('aside a[data-nav="bills"]').count():
        place = page.evaluate("() => ((document.body && document.body.innerText) || '').slice(0, 240)")
        raise AssertionError(harness._redact(f"sign-in did not open one desk | {place}"))


def sign_in_to_the_desk(monkeypatch, tmp_path, presses=1, refresh_before_desk=False, second_tab=False, close_and_open=False):
    """Open the demo desk once. A refresh or a second press happens on the terms page."""
    from tests.real_life_kit import boot, open_browser, playwright, prepare, stop, unlock, wait_up

    servers, origin = boot(monkeypatch, tmp_path)
    notes = []
    choice = {"answer": "no"} if refresh_before_desk else {"answer": "yes"}
    try:
        wait_up(origin)
        with playwright() as play:
            browser, context, page = open_browser(play, choice=choice, notes=notes)
            try:
                prepare(page)
                page.goto(origin + "/", wait_until="domcontentloaded")
                button = page.locator('[data-action="sign-in"]').first
                button.wait_for(timeout=20000)
                _press(button, presses)
                page.locator('[data-action="terms-tick"]').first.wait_for(timeout=20000)
                if page.locator('[data-action="terms-tick"]').count() != 4:
                    raise AssertionError("sign-in did not open one terms page")
                if refresh_before_desk:
                    page.reload(wait_until="domcontentloaded")
                    page.wait_for_function(
                        """() => {
                          const text = document.body ? document.body.innerText : "";
                          if (text.includes("Connecting") || text.includes("reaching its server")) return false;
                          return !!(document.querySelector('[data-action="unlock"]') || document.querySelector('[data-action="sign-in"]') || document.querySelector('[data-action="terms-tick"]') || document.querySelector('a[data-nav="bills"]'));
                        }""",
                        timeout=20000,
                    )
                    if page.locator('[data-action="unlock"]').count() and not page.locator('a[data-nav="bills"]').count():
                        unlock(page)
                finish = page
                if second_tab or close_and_open:
                    if close_and_open:
                        import time
                        page.close()
                        time.sleep(60)
                        finish = context.new_page()
                    else:
                        other = context.new_page()

                        def _on_dialog(dialog):
                            dialog.accept()

                        other.on("dialog", _on_dialog)
                        other.goto(origin + "/", wait_until="domcontentloaded")
                        other.locator('[data-action="sign-in"], [data-action="terms-tick"], a[data-nav="bills"]').first.wait_for(timeout=20000)
                        if other.locator('[data-action="terms-tick"]').count() and not other.locator('[data-action="sign-in"]').count():
                            raise AssertionError("the second tab opened the same terms page")
                        finish = page
                if close_and_open:
                    def _hear(dialog):
                        dialog.accept()

                    finish.on("dialog", _hear)
                    prepare(finish)
                _one_desk(finish, origin)
                return {"listed": True, "dialogs": len(notes)}
            finally:
                browser.close()
    finally:
        stop(servers)


def test_sign_in_refresh_then_one_desk(monkeypatch, tmp_path):
    record = sign_in_to_the_desk(monkeypatch, tmp_path, refresh_before_desk=True)
    assert record["listed"] is True


def test_sign_in_pressed_twice(monkeypatch, tmp_path):
    record = sign_in_to_the_desk(monkeypatch, tmp_path, presses=2)
    assert record["listed"] is True


def test_sign_in_second_tab_stays_on_the_first_page(monkeypatch, tmp_path):
    record = sign_in_to_the_desk(monkeypatch, tmp_path, second_tab=True)
    assert record["listed"] is True


def test_sign_in_close_and_open_after_a_minute(monkeypatch, tmp_path):
    record = sign_in_to_the_desk(monkeypatch, tmp_path, close_and_open=True)
    assert record["listed"] is True


def test_pdf_refresh_then_one_bill(monkeypatch, tmp_path):
    from tests.real_life_kit import read_bill_from_pdf

    record = read_bill_from_pdf(monkeypatch, tmp_path, refresh_before_confirm=True)
    assert record["invoice_number"] == "HS-1001"
    assert record["listed"] is True


def test_pdf_confirm_pressed_twice(monkeypatch, tmp_path):
    from tests.real_life_kit import read_bill_from_pdf

    record = read_bill_from_pdf(monkeypatch, tmp_path, presses=2)
    assert record["invoice_number"] == "HS-1001"
    assert record["listed"] is True


def test_pdf_second_tab_shows_one(monkeypatch, tmp_path):
    from tests.real_life_kit import read_bill_from_pdf

    record = read_bill_from_pdf(monkeypatch, tmp_path, second_tab=True)
    assert record["invoice_number"] == "HS-1001"
    assert record["listed"] is True


def test_pdf_close_and_open_after_a_minute(monkeypatch, tmp_path):
    from tests.real_life_kit import read_bill_from_pdf

    record = read_bill_from_pdf(monkeypatch, tmp_path, close_and_open=True)
    assert record["invoice_number"] == "HS-1001"
    assert record["listed"] is True


def pay_to_the_end(monkeypatch, tmp_path, presses=1, second_tab=False, close_and_open=False, ask=False):
    """Pay the sample bill on the demo, then look again when the situation asks."""
    from tests.real_life_kit import boot, go, menu, open_browser, pay_to_stamp, playwright, prepare, sign_in, stop, unlock

    invoice = "ND-1042"
    bill_id = "b-nd5"
    servers, origin = boot(monkeypatch, tmp_path)
    choice = {"answer": "no"}
    try:
        with playwright() as play:
            browser, context, page = open_browser(play, dialogs="leave", choice=choice)
            try:
                account = prepare(page)
                page.goto(origin + "/", wait_until="domcontentloaded")
                try:
                    page.locator('[data-action="tour-skip"]').first.wait_for(state="visible", timeout=1500)
                    page.locator('[data-action="tour-skip"]').first.click()
                except Exception:
                    pass
                page.evaluate(
                    """() => {
                      try {
                        sessionStorage.removeItem("ab.tour");
                        sessionStorage.removeItem("ab.tourFrom");
                      } catch (error) {}
                    }"""
                )
                sign_in(page, origin)
                record = pay_to_stamp(page, presses=presses, ask=ask)
                if second_tab or close_and_open:
                    if close_and_open:
                        import time
                        page.close()
                        time.sleep(60)
                    other = context.new_page()

                    def _on_dialog(dialog):
                        dialog.accept()

                    other.on("dialog", _on_dialog)
                    prepare(other, account)
                    other.goto(origin + "/", wait_until="domcontentloaded")
                    other.locator('[data-action="unlock"], [data-action="sign-in"], a[data-nav="bills"]').first.wait_for(timeout=20000)
                    if other.locator('[data-action="sign-in"]').count() and not other.locator('[data-action="unlock"]').count():
                        _press(other.locator('[data-action="sign-in"]').first)
                        other.locator('[data-action="unlock"]').wait_for(timeout=20000)
                    if other.locator('[data-action="unlock"]').count():
                        unlock(other)
                    menu(other, "bills")
                    go(other, "#/bills")
                    rows = other.locator("table.cards tbody tr").filter(has_text=invoice)
                    try:
                        rows.first.wait_for(timeout=20000)
                    except Exception:
                        place = other.evaluate("() => ((document.body && document.body.innerText) || '').slice(0, 300)")
                        raise AssertionError(harness._redact(f"the opened page had no paid bill | {place}")) from None
                    if rows.count() != 1:
                        raise AssertionError("the opened page did not show one paid bill")
                    go(other, f"#/bill/{bill_id}")
                    try:
                        other.wait_for_function(
                            """(invoice) => {
                              const text = (document.querySelector(".main") || document.body).innerText || "";
                              return text.includes(invoice) && (text.includes("PAID IN FULL") || text.includes("Paid"));
                            }""",
                            arg=invoice,
                            timeout=20000,
                        )
                    except Exception:
                        place = other.evaluate("() => ((document.body && document.body.innerText) || '').slice(0, 300)")
                        raise AssertionError(harness._redact(f"the opened bill is not paid | {place}")) from None
                return record
            finally:
                browser.close()
    finally:
        stop(servers)


def test_pay_pressed_twice(monkeypatch, tmp_path):
    record = pay_to_the_end(monkeypatch, tmp_path, presses=2)
    assert record["invoice"] == "ND-1042"
    assert record["status"] == "Paid"
    assert record["stamp"] is True


def test_pay_second_tab_shows_one(monkeypatch, tmp_path):
    record = pay_to_the_end(monkeypatch, tmp_path, second_tab=True, ask=True)
    assert record["invoice"] == "ND-1042"
    assert record["status"] == "Paid"
    assert record["stamp"] is True


def test_pay_close_and_open_after_a_minute(monkeypatch, tmp_path):
    record = pay_to_the_end(monkeypatch, tmp_path, close_and_open=True)
    assert record["invoice"] == "ND-1042"
    assert record["status"] == "Paid"
    assert record["stamp"] is True


def _pay_snapshot(page):
    """The run list the server returns, and whether the bill page shows that run."""
    return page.evaluate(
        """async () => {
          const headers = {};
          const token = sessionStorage.getItem("ab.token") || "";
          if (token) headers.Authorization = "Bearer " + token;
          const slim = (rows) => (rows || []).map((row) => ({
            bill_id: String((row && row.bill_id) || ""),
            status: String((row && row.status) || ""),
            message: String((row && row.last_message) || "").slice(0, 80),
            intent: String((row && row.intent) || ""),
          }));
          const read = async (path) => {
            const response = await fetch(path, { headers });
            let data = {};
            try { data = await response.json(); } catch (error) { data = {}; }
            let rows = [];
            if (data && data.runs && Array.isArray(data.runs.runs)) rows = data.runs.runs;
            else if (data && Array.isArray(data.runs)) rows = data.runs;
            return { http: response.status, runs: slim(rows) };
          };
          const text = ((document.querySelector(".main") || document.body).innerText || "");
          const lines = text.split(String.fromCharCode(10)).map((line) => line.trim()).filter((line) => {
            const low = line.toLowerCase();
            return low.includes("working") || low.includes("waking") || low.includes("confirm")
              || low.includes("pay now") || low.includes("approved") || low.includes("paid")
              || low.includes("betty");
          }).slice(0, 12);
          const atInvoice = text.indexOf("ND-1042");
          const atPaid = text.indexOf("Paid");
          const at = atInvoice >= 0 ? atInvoice : atPaid;
          return {
            hash: location.hash || "",
            list: await read("/api/runs"),
            lines: lines,
            main: text.slice(0, 400),
            mark: at < 0 ? "" : text.slice(Math.max(0, at - 40), at + 80),
            hasInvoice: atInvoice >= 0,
            hasPaidLine: text.includes("Paid! Receipt saved.") || text.includes("PAID IN FULL"),
            payNow: document.querySelectorAll('[data-action="pay-now"]').length,
            working: document.querySelectorAll(".motion-job").length,
            confirm: document.querySelectorAll('[data-action="pay-confirm"]').length,
          };
        }"""
    )


_PAY_OPEN = {"starting", "running", "needs_you", "confirm", "confirmed", "submitting", "submitted"}


def _pay_detail(snap, stage):
    import json
    import re

    main = re.sub(r"0x[0-9a-fA-F]{4,}", "wallet", " ".join(str(snap.get("main") or "").split()))[:240]
    body = {
        "stage": stage,
        "hash": snap.get("hash") or "",
        "http": (snap.get("list") or {}).get("http"),
        "runs": (snap.get("list") or {}).get("runs") or [],
        "payNow": snap.get("payNow"),
        "working": snap.get("working"),
        "confirm": snap.get("confirm"),
        "hasInvoice": snap.get("hasInvoice"),
        "hasPaidLine": snap.get("hasPaidLine"),
        "mark": re.sub(r"0x[0-9a-fA-F]{4,}", "wallet", " ".join(str(snap.get("mark") or "").split()))[:160],
        "main": main,
    }
    return json.dumps(body)


def _require_pay(page, stage):
    """The server still has this payment, the page shows it, and Pay now is not there."""
    snap = _pay_snapshot(page)
    detail = _pay_detail(snap, stage)
    rows = [row for row in (snap.get("list") or {}).get("runs") or [] if row.get("bill_id") == "b-nd5"]
    if (snap.get("list") or {}).get("http") != 200:
        raise AssertionError("the runs were not asked " + detail)
    if snap.get("payNow") != 0:
        raise AssertionError("Pay now could still be pressed " + detail)
    if stage == "running":
        if len(rows) != 1 or rows[0].get("status") not in _PAY_OPEN:
            raise AssertionError("the running payment was not stored " + detail)
        if snap.get("working", 0) < 1:
            raise AssertionError("the page did not show the running payment " + detail)
    elif stage == "confirm":
        if len(rows) != 1 or rows[0].get("status") != "confirm":
            raise AssertionError("the confirmation was not stored " + detail)
        if snap.get("confirm", 0) < 1:
            raise AssertionError("the page did not show the confirmation " + detail)
    elif stage == "paid":
        if len(rows) != 1 or rows[0].get("status") != "paid":
            raise AssertionError("the payment was not stored " + detail)
        if not snap.get("hasInvoice") or not snap.get("hasPaidLine"):
            raise AssertionError("the paid bill was not on the page " + detail)
    else:
        raise AssertionError("unknown stage " + stage)
    return snap


def _wait_pay(page, stage, seconds):
    import time

    end = time.time() + seconds
    last = "the payment did not reach " + stage
    while time.time() < end:
        try:
            return _require_pay(page, stage)
        except AssertionError as exc:
            last = str(exc)
        page.wait_for_timeout(2000)
    raise AssertionError(last)


def _shown(page, selector):
    box = page.locator(selector)
    return bool(box.count() and box.first.is_visible())


def _page_line(page):
    import re

    text = page.evaluate("() => ((document.body && document.body.innerText) || '').slice(0, 240)")
    return re.sub(r"0x[0-9a-fA-F]{4,}", "wallet", " ".join(str(text or "").split()))


def _press_visible_pin(page, action):
    """Type the desk PIN into the visible field and press that button once it is on.

    A redraw drops a secret field, and the button stays off until the input event.
    The digits stay in the pay page test.
    """
    import time

    from tests.test_pay_e2e_page import LOGIN_PIN, PAY_PIN

    deadline = time.time() + 30
    last = "missing"
    while time.time() < deadline:
        if _shown(page, 'a[data-nav="bills"]'):
            return
        last = page.evaluate(
            """([login, pay, action]) => {
              const text = (document.body && document.body.innerText) || "";
              if (text.includes("Unlocking") || text.includes("Locking this device")) return "busy";
              const seen = (sel) => [...document.querySelectorAll(sel)].find((node) => node.getClientRects().length) || null;
              const input = seen('input[name="login_pin"]');
              const payInput = seen('input[name="pay_pin"]');
              const button = seen('[data-action="' + action + '"]');
              if (!input || !button) return "missing";
              const put = (node, value) => {
                node.value = value;
                node.dispatchEvent(new Event("input", { bubbles: true }));
              };
              put(input, login);
              if (payInput) put(payInput, pay);
              if (button.disabled) return "held";
              button.click();
              return "clicked";
            }""",
            [LOGIN_PIN, PAY_PIN, action],
        )
        if last == "clicked":
            end = time.time() + 45
            while time.time() < end:
                if _shown(page, 'a[data-nav="bills"]'):
                    return
                line = _page_line(page)
                if "Unlocking" not in line and "Locking this device" not in line:
                    return
                page.wait_for_timeout(300)
            return
        page.wait_for_timeout(300)
    raise AssertionError("the PIN button stayed off | " + last + " | " + _page_line(page))


def _open_pay_bill(context, origin, account):
    """Sign in on a new page, the way a second tab or another device would, and open the bill."""
    from tests.real_life_kit import go, menu, prepare

    page = context.new_page()

    def _on_dialog(dialog):
        if dialog.type == "beforeunload":
            dialog.accept()
        else:
            dialog.dismiss()

    page.on("dialog", _on_dialog)
    prepare(page, account)
    page.goto(origin + "/", wait_until="domcontentloaded")
    page.locator(
        '[data-action="unlock"], [data-action="sign-in"], [data-action="vault-sign"], [data-action="terms-tick"], [data-action="save-pins"], a[data-nav="bills"]'
    ).first.wait_for(state="visible", timeout=20000)
    for _step in range(12):
        if _shown(page, 'a[data-nav="bills"]'):
            break
        if _shown(page, '[data-action="save-pins"]'):
            _press_visible_pin(page, "save-pins")
            continue
        if _shown(page, '[data-action="unlock"]'):
            _press_visible_pin(page, "unlock")
            continue
        if _shown(page, '[data-action="terms-tick"]'):
            count = page.locator('[data-action="terms-tick"]').count()
            for index in range(count):
                page.locator(f'[data-action="terms-tick"][data-i="{index}"]').click()
            page.locator('[data-action="terms-continue"]').click()
            page.wait_for_timeout(400)
            continue
        if _shown(page, '[data-action="setup-look"]'):
            page.locator('[data-action="setup-look"]').click()
            page.wait_for_timeout(400)
            continue
        if _shown(page, '[data-action="vault-sign"]'):
            page.locator('[data-action="vault-sign"]').click()
            page.locator(
                '[data-action="unlock"], input[name="login_pin"], a[data-nav="bills"], [data-action="save-pins"]'
            ).first.wait_for(state="visible", timeout=20000)
            continue
        if _shown(page, '[data-action="sign-in"]'):
            page.locator('[data-action="sign-in"]').click()
            page.locator(
                '[data-action="unlock"], [data-action="vault-sign"], [data-action="terms-tick"], [data-action="setup-look"], a[data-nav="bills"], input[name="login_pin"], [data-action="save-pins"]'
            ).first.wait_for(state="visible", timeout=20000)
            continue
        page.wait_for_timeout(400)
    if not _shown(page, 'a[data-nav="bills"]'):
        raise AssertionError("the other page did not open the desk | " + _page_line(page))
    menu(page, "bills")
    go(page, "#/bill/b-nd5")
    return page


def test_pay_stays_on_every_page(monkeypatch, tmp_path):
    """One payment stays on a refresh, a second tab, and another device, through confirm and the result."""
    import time

    from tests.real_life_kit import boot, confirm_run_pin, go, menu, open_again, open_browser, playwright, press, stop
    from tests.real_life_model import StandIn
    from tests.test_real_life_walk5 import _live

    stand = StandIn()
    stand.delay = 150
    stand.start()
    stand.set_mode("slow")
    servers, origin = boot(monkeypatch, tmp_path, extra=_live(tmp_path, stand))
    choice = {"answer": "no"}
    try:
        with playwright() as play:
            browser, context, page = open_browser(play, dialogs="leave", choice=choice)
            try:
                account = _desk_ready(page, origin)
                menu(page, "bills")
                press(page, 'a[href="#/bill/b-nd5"]')
                press(page, '[data-action="pay-now"]')
                deadline = time.time() + 50
                while time.time() < deadline:
                    if not stand.idle() and page.locator(".motion-job").count():
                        break
                    page.wait_for_timeout(400)
                else:
                    raise AssertionError("the model was not working " + _pay_detail(_pay_snapshot(page), "running"))
                _require_pay(page, "running")
                open_again(page, "#/bill/b-nd5")
                _wait_pay(page, "running", 20)
                second = _open_pay_bill(context, origin, account)
                try:
                    _wait_pay(second, "running", 20)
                finally:
                    second.close()
                device_context = browser.new_context(viewport={"width": 1366, "height": 768})
                try:
                    device = _open_pay_bill(device_context, origin, account)
                    _wait_pay(device, "running", 20)
                finally:
                    device_context.close()
                # The running checks used the slow stand-in. Later steps should not each wait that long.
                stand.delay = 0
                _wait_pay(page, "confirm", 220)
                open_again(page, "#/bill/b-nd5")
                _wait_pay(page, "confirm", 20)
                second = _open_pay_bill(context, origin, account)
                try:
                    _wait_pay(second, "confirm", 20)
                finally:
                    second.close()
                device_context = browser.new_context(viewport={"width": 1366, "height": 768})
                try:
                    device = _open_pay_bill(device_context, origin, account)
                    _wait_pay(device, "confirm", 20)
                finally:
                    device_context.close()
                confirm_run_pin(page, '[data-action="pay-confirm"]', 'form.stack input[name="pin"]')
                _wait_pay(page, "paid", 90)
                open_again(page, "#/bill/b-nd5")
                _wait_pay(page, "paid", 20)
                second = _open_pay_bill(context, origin, account)
                try:
                    _wait_pay(second, "paid", 20)
                finally:
                    second.close()
                device_context = browser.new_context(viewport={"width": 1366, "height": 768})
                try:
                    device = _open_pay_bill(device_context, origin, account)
                    _wait_pay(device, "paid", 20)
                finally:
                    device_context.close()
                menu(page, "bills")
                go(page, "#/bills")
                rows = page.locator("table.cards tbody tr").filter(has_text="ND-1042")
                rows.first.wait_for(timeout=20000)
                if rows.count() != 1:
                    raise AssertionError(f"paid bills {rows.count()}")
            finally:
                browser.close()
    finally:
        stop(servers)
        stand.stop()


def _body_has(page, needle):
    return page.evaluate(
        "(needle) => ((document.body && document.body.innerText) || '').includes(needle)",
        needle,
    )


def test_approve_usual_holds_and_far_bill_says_why(monkeypatch, tmp_path):
    """A usual bill stays approved. A far bill says why Approve is off, then holds after the check."""
    import time

    from tests.real_life_kit import (
        approve_bill,
        boot,
        confirm_payment_pin,
        go,
        menu,
        open_again,
        open_browser,
        playwright,
        press,
        stop,
    )

    servers, origin = boot(monkeypatch, tmp_path)
    choice = {"answer": "no"}
    try:
        with playwright() as play:
            browser, _context, page = open_browser(play, dialogs="leave", choice=choice)
            try:
                _desk_ready(page, origin)
                usual = approve_bill(page, choice, invoice="RL-1201", amount="12.00")
                if usual["invoice"] != "RL-1201" or usual["rows"] != 1:
                    raise AssertionError("the usual bill was not stored once")
                menu(page, "bills")
                go(page, "#/bill/new")
                page.locator('input[name="invoice_number"]').first.wait_for(state="visible", timeout=10000)
                page.locator('select[name="vendor_id"]').select_option(label="Northpier Dairy Co-op")
                page.locator('input[name="invoice_number"]').fill("RL-4402")
                page.locator('input[name="amount"]').fill("40.00")
                for field, value in (
                    ("invoice_date", "2026-12-01"),
                    ("date_received", "2026-12-02"),
                    ("due_date", "2026-12-20"),
                ):
                    box = page.locator(f'input[name="{field}"]')
                    if box.count() and not box.input_value():
                        box.fill(value)
                choice["answer"] = "yes"
                press(page, '[data-action="save-bill"]')
                page.wait_for_function(
                    """() => {
                      const hash = location.hash || "";
                      const text = (document.body && document.body.innerText) || "";
                      return text.includes("RL-4402") && hash.startsWith("#/bill/") && !hash.endsWith("/new");
                    }""",
                    timeout=20000,
                )
                choice["answer"] = "no"
                bill_id = page.evaluate(
                    """() => {
                      const parts = String(location.hash || "").split("/");
                      return parts.length > 2 ? parts[2].split("?")[0] : "";
                    }"""
                )
                press(page, f'[data-action="request-pay"][data-id="{bill_id}"]')
                page.wait_for_function(
                    """() => ((document.body && document.body.innerText) || '').includes("Waiting approval")""",
                    timeout=20000,
                )
                go(page, "#/approvals")
                button = page.locator(f'[data-action="approve"][data-id="{bill_id}"]')
                button.wait_for(state="visible", timeout=20000)
                end = time.time() + 20
                while time.time() < end:
                    if button.is_disabled() and _body_has(page, "Amount is off") and _body_has(page, "Open the alert and check it with your payment PIN"):
                        break
                    page.wait_for_timeout(400)
                else:
                    raise AssertionError("the far bill did not say why Approve is off | " + _page_line(page))
                button.locator("xpath=ancestor::article[1]").locator('[data-action="show-alert"]').click()
                checked = page.locator("article", has_text="Amount is off").locator('[data-action="alert-checked"]')
                checked.first.wait_for(state="visible", timeout=20000)
                checked.first.click()
                confirm_payment_pin(page)
                go(page, "#/approvals")
                button = page.locator(f'[data-action="approve"][data-id="{bill_id}"]:not([disabled])')
                button.wait_for(state="visible", timeout=20000)
                press(page, f'[data-action="approve"][data-id="{bill_id}"]:not([disabled])')
                confirm_payment_pin(page)
                go(page, f"#/bill/{bill_id}")
                page.wait_for_function(
                    """() => {
                      const text = (document.body && document.body.innerText) || "";
                      return text.includes("RL-4402") && text.includes("Approved, waiting for Betty");
                    }""",
                    timeout=20000,
                )
                open_again(page, f"#/bill/{bill_id}")
                page.wait_for_function(
                    """() => {
                      const text = ((document.querySelector(".main") || document.body).innerText) || "";
                      return text.includes("RL-4402") && text.includes("Approved, waiting for Betty");
                    }""",
                    timeout=20000,
                )
            finally:
                browser.close()
    finally:
        stop(servers)


def approve_then_look(monkeypatch, tmp_path, presses=1, second_tab=False, close_and_open=False, refresh=False):
    """Approve one usual bill, then look again when the situation asks."""
    from tests.real_life_kit import approve_bill, boot, go, menu, open_again, open_browser, playwright, prepare, stop, unlock

    invoice = "RL-1201"
    servers, origin = boot(monkeypatch, tmp_path)
    choice = {"answer": "no"}
    try:
        with playwright() as play:
            browser, context, page = open_browser(play, dialogs="leave", choice=choice)
            try:
                account = _desk_ready(page, origin)
                record = approve_bill(page, choice, invoice=invoice, amount="12.00", presses=presses)
                if record["invoice"] != invoice or record["rows"] != 1:
                    raise AssertionError("the usual bill was not stored once")
                if refresh:
                    open_again(page, f"#/bill/{record['id']}")
                    page.wait_for_function(
                        """(invoice) => {
                          const text = ((document.querySelector(".main") || document.body).innerText) || "";
                          return text.includes(invoice) && text.includes("Approved, waiting for Betty");
                        }""",
                        arg=invoice,
                        timeout=20000,
                    )
                if second_tab or close_and_open:
                    if close_and_open:
                        import time
                        page.close()
                        time.sleep(60)
                    other = context.new_page()

                    def _on_dialog(dialog):
                        dialog.accept()

                    other.on("dialog", _on_dialog)
                    prepare(other, account)
                    other.goto(origin + "/", wait_until="domcontentloaded")
                    other.locator('[data-action="unlock"], [data-action="sign-in"], a[data-nav="bills"]').first.wait_for(timeout=20000)
                    if other.locator('[data-action="sign-in"]').count() and not other.locator('[data-action="unlock"]').count():
                        _press(other.locator('[data-action="sign-in"]').first)
                        other.locator('[data-action="unlock"]').wait_for(timeout=20000)
                    if other.locator('[data-action="unlock"]').count():
                        unlock(other)
                    menu(other, "bills")
                    go(other, "#/bills")
                    rows = other.locator("table.cards tbody tr").filter(has_text=invoice)
                    try:
                        rows.first.wait_for(timeout=20000)
                    except Exception:
                        place = other.evaluate("() => ((document.body && document.body.innerText) || '').slice(0, 240)")
                        raise AssertionError(_page_line_text(f"the opened page had no approved bill | {place}")) from None
                    if rows.count() != 1:
                        raise AssertionError("the opened page did not show one approved bill")
                    go(other, f"#/bill/{record['id']}")
                    try:
                        other.wait_for_function(
                            """(invoice) => {
                              const text = (document.querySelector(".main") || document.body).innerText || "";
                              return text.includes(invoice) && text.includes("Approved, waiting for Betty");
                            }""",
                            arg=invoice,
                            timeout=20000,
                        )
                    except Exception:
                        place = other.evaluate("() => ((document.body && document.body.innerText) || '').slice(0, 240)")
                        raise AssertionError(_page_line_text(f"the opened bill is not approved | {place}")) from None
                return record
            finally:
                browser.close()
    finally:
        stop(servers)


def _page_line_text(text):
    import re
    return re.sub(r"0x[0-9a-fA-F]{4,}", "wallet", " ".join(str(text or "").split()))[:240]


def test_approve_refresh_shows_one(monkeypatch, tmp_path):
    record = approve_then_look(monkeypatch, tmp_path, refresh=True)
    assert record["invoice"] == "RL-1201"
    assert record["rows"] == 1
    assert record["status"] == "Approved, waiting for Betty"


def test_approve_pressed_twice(monkeypatch, tmp_path):
    record = approve_then_look(monkeypatch, tmp_path, presses=2)
    assert record["invoice"] == "RL-1201"
    assert record["rows"] == 1
    assert record["status"] == "Approved, waiting for Betty"


def test_approve_second_tab_shows_one(monkeypatch, tmp_path):
    record = approve_then_look(monkeypatch, tmp_path, second_tab=True)
    assert record["invoice"] == "RL-1201"
    assert record["rows"] == 1


def test_approve_close_and_open_after_a_minute(monkeypatch, tmp_path):
    record = approve_then_look(monkeypatch, tmp_path, close_and_open=True)
    assert record["invoice"] == "RL-1201"
    assert record["rows"] == 1


def autopay_to_the_end(monkeypatch, tmp_path, presses=1, second_tab=False, close_and_open=False):
    """Turn autopay on, then look again when the situation asks."""
    from tests.real_life_kit import boot, go, menu, open_browser, playwright, prepare, sign_in, stop, turn_autopay_on, unlock

    name = "Northpier Dairy Co-op"
    vendor_id = "v-dairy"
    servers, origin = boot(monkeypatch, tmp_path)
    choice = {"answer": "no"}
    try:
        with playwright() as play:
            browser, context, page = open_browser(play, dialogs="leave", choice=choice)
            try:
                account = prepare(page)
                page.goto(origin + "/", wait_until="domcontentloaded")
                try:
                    page.locator('[data-action="tour-skip"]').first.wait_for(state="visible", timeout=1500)
                    page.locator('[data-action="tour-skip"]').first.click()
                except Exception:
                    pass
                page.evaluate(
                    """() => {
                      try {
                        sessionStorage.removeItem("ab.tour");
                        sessionStorage.removeItem("ab.tourFrom");
                      } catch (error) {}
                    }"""
                )
                sign_in(page, origin)
                record = turn_autopay_on(page, presses=presses)
                if second_tab or close_and_open:
                    if close_and_open:
                        import time
                        page.close()
                        time.sleep(60)
                    other = context.new_page()

                    def _on_dialog(dialog):
                        dialog.accept()

                    other.on("dialog", _on_dialog)
                    prepare(other, account)
                    other.goto(origin + "/", wait_until="domcontentloaded")
                    other.locator('[data-action="unlock"], [data-action="sign-in"], a[data-nav="bills"]').first.wait_for(timeout=20000)
                    if other.locator('[data-action="sign-in"]').count() and not other.locator('[data-action="unlock"]').count():
                        _press(other.locator('[data-action="sign-in"]').first)
                        other.locator('[data-action="unlock"]').wait_for(timeout=20000)
                    if other.locator('[data-action="unlock"]').count():
                        unlock(other)
                    menu(other, "bills")
                    go(other, f"#/vendor/{vendor_id}")
                    try:
                        other.wait_for_function(
                            """(name) => {
                              const text = (document.querySelector(".main") || document.body).innerText || "";
                              return text.includes(name) && text.includes("Biller autopay: on");
                            }""",
                            arg=name,
                            timeout=20000,
                        )
                    except Exception:
                        place = other.evaluate("() => ((document.body && document.body.innerText) || '').slice(0, 300)")
                        raise AssertionError(harness._redact(f"the opened vendor does not have autopay on | {place}")) from None
                return record
            finally:
                browser.close()
    finally:
        stop(servers)


def test_autopay_pressed_twice(monkeypatch, tmp_path):
    record = autopay_to_the_end(monkeypatch, tmp_path, presses=2)
    assert record["autopay"] == "on"
    assert record["id"] == "v-dairy"
    assert record["name"] == "Northpier Dairy Co-op"


def test_autopay_second_tab_shows_one(monkeypatch, tmp_path):
    record = autopay_to_the_end(monkeypatch, tmp_path, second_tab=True)
    assert record["autopay"] == "on"
    assert record["id"] == "v-dairy"


def test_autopay_close_and_open_after_a_minute(monkeypatch, tmp_path):
    record = autopay_to_the_end(monkeypatch, tmp_path, close_and_open=True)
    assert record["autopay"] == "on"
    assert record["id"] == "v-dairy"


def _running_lines(page):
    """Keep only the lines that say whether the autopay job is on the page."""
    text = page.evaluate("() => ((document.querySelector('.main') || document.body).innerText || '')")
    keep = []
    for line in str(text or "").splitlines():
        low = line.lower()
        if any(word in low for word in ("waking", "betty", "autopay", "confirm", "cancel", "working", "stopped", "could not")):
            keep.append(" ".join(line.split()))
    return harness._redact(" | ".join(keep)[:500])


def test_autopay_refresh_while_working(monkeypatch, tmp_path):
    """Refresh while the slow stand-in is still working, then one stored on flag."""
    import time

    from tests.real_life_kit import (
        boot,
        confirm_payment_pin,
        confirm_run_pin,
        menu,
        open_again,
        open_browser,
        playwright,
        prepare,
        press,
        sign_in,
        stop,
    )
    from tests.real_life_model import StandIn
    from tests.test_real_life_walk5 import _live

    stand = StandIn()
    stand.delay = 60
    stand.start()
    stand.set_mode("slow")
    servers, origin = boot(monkeypatch, tmp_path, extra=_live(tmp_path, stand))
    choice = {"answer": "no"}
    try:
        with playwright() as play:
            browser, _context, page = open_browser(play, dialogs="leave", choice=choice)
            try:
                prepare(page)
                page.goto(origin + "/", wait_until="domcontentloaded")
                try:
                    page.locator('[data-action="tour-skip"]').first.wait_for(state="visible", timeout=1500)
                    page.locator('[data-action="tour-skip"]').first.click()
                except Exception:
                    pass
                page.evaluate(
                    """() => {
                      try {
                        sessionStorage.removeItem("ab.tour");
                        sessionStorage.removeItem("ab.tourFrom");
                      } catch (error) {}
                    }"""
                )
                sign_in(page, origin)
                menu(page, "bills")
                press(page, 'a[href="#/vendors"]')
                press(page, 'a[href="#/vendor/v-dairy"]')
                press(page, '[data-action="autopay-setup"][data-id="v-dairy"]')
                confirm_payment_pin(page)
                deadline = time.time() + 40
                while time.time() < deadline:
                    if "Waking Betty up" in _running_lines(page) or "Betty is working" in _running_lines(page):
                        break
                    page.wait_for_timeout(400)
                else:
                    raise AssertionError("no running autopay before refresh | " + _running_lines(page))
                open_again(page, "#/vendor/v-dairy")
                back = time.time() + 25
                came_back = False
                while time.time() < back:
                    shown = _running_lines(page)
                    if "Waking Betty up" in shown or "Betty is working" in shown or "Biller autopay: on" in shown:
                        came_back = True
                        break
                    if page.locator('[data-action="autopay-confirm"]').count():
                        came_back = True
                        break
                    page.wait_for_timeout(400)
                if not came_back:
                    raise AssertionError("running autopay did not stay after refresh | " + _running_lines(page))
                end = time.time() + 90
                confirmed = False
                turned = False
                while time.time() < end:
                    shown = _running_lines(page)
                    if "Biller autopay: on" in shown or "Biller autopay is on" in shown:
                        turned = True
                        break
                    button = page.locator('[data-action="autopay-confirm"]')
                    if not confirmed and button.count() and button.first.is_visible():
                        confirm_run_pin(
                            page,
                            '[data-action="autopay-confirm"]',
                            'form[data-window="autopay"] input[name="pin"]',
                        )
                        confirmed = True
                        continue
                    page.wait_for_timeout(500)
                if not turned:
                    raise AssertionError("autopay did not turn on after refresh | " + _running_lines(page))
                open_again(page, "#/vendor/v-dairy")
                page.wait_for_function(
                    """(name) => {
                      const text = (document.querySelector(".main") || document.body).innerText || "";
                      return text.includes(name) && text.includes("Biller autopay: on");
                    }""",
                    arg="Northpier Dairy Co-op",
                    timeout=20000,
                )
            finally:
                browser.close()
    finally:
        stop(servers)
        stand.stop()


def _desk_ready(page, origin, account=None):
    """Open the demo desk the same way the other situation checks do."""
    from tests.real_life_kit import prepare, sign_in

    account = prepare(page, account)
    page.goto(origin + "/", wait_until="domcontentloaded")
    try:
        page.locator('[data-action="tour-skip"]').first.wait_for(state="visible", timeout=1500)
        page.locator('[data-action="tour-skip"]').first.click()
    except Exception:
        pass
    page.evaluate(
        """() => {
          try {
            sessionStorage.removeItem("ab.tour");
            sessionStorage.removeItem("ab.tourFrom");
          } catch (error) {}
        }"""
    )
    sign_in(page, origin)
    return account


def test_ask_refresh_while_working(monkeypatch, tmp_path):
    """Refresh while the slow stand-in is still answering, then one stored ask."""
    import time

    from tests.real_life_kit import _ask_rows, boot, menu, open_again, open_browser, playwright, press, stop
    from tests.real_life_model import StandIn
    from tests.test_real_life_walk5 import _live

    question = "How many bills are still open?"
    answer = "The open bills are on the Bills page."
    stand = StandIn()
    stand.delay = 60
    stand.start()
    stand.set_mode("slow")
    servers, origin = boot(monkeypatch, tmp_path, extra=_live(tmp_path, stand))
    choice = {"answer": "no"}
    try:
        with playwright() as play:
            browser, _context, page = open_browser(play, dialogs="leave", choice=choice)
            try:
                _desk_ready(page, origin)
                menu(page, "log")
                page.locator("#log-action").wait_for(state="visible", timeout=10000)
                before = _ask_rows(page)
                press(page, '[data-action="ask-open"]')
                page.locator('aside.ask-panel input[name="question"]').fill(question)
                press(page, 'aside.ask-panel [data-action="ask-send"]')
                deadline = time.time() + 40
                while time.time() < deadline:
                    pending = page.evaluate("() => { try { return sessionStorage.getItem('ab.askPending') || ''; } catch (error) { return ''; } }")
                    text = page.evaluate("() => (document.body && document.body.innerText) || ''")
                    if pending and ("Betty is still working" in text or "Betty is working" in text):
                        break
                    page.wait_for_timeout(400)
                else:
                    raise AssertionError("no running ask before refresh")
                open_again(page, "#/log")
                back = time.time() + 25
                came_back = False
                while time.time() < back:
                    text = page.evaluate("() => (document.body && document.body.innerText) || ''")
                    if "Betty is still working" in text or "Betty is working" in text or answer in text:
                        came_back = True
                        break
                    page.wait_for_timeout(400)
                if not came_back:
                    raise AssertionError("running ask did not stay after refresh")
                end = time.time() + 90
                while time.time() < end:
                    text = page.evaluate("() => (document.body && document.body.innerText) || ''")
                    if answer in text and "Betty is still working" not in text and "Betty is working" not in text:
                        break
                    page.wait_for_timeout(500)
                else:
                    raise AssertionError("the answer did not arrive after refresh")
                if question not in page.evaluate("() => (document.body && document.body.innerText) || ''"):
                    raise AssertionError("the question was not still on the page")
                page.locator("#log-action").wait_for(state="visible", timeout=10000)
                # The answer is on the page about a second before the page fetches the new log row.
                row_by = time.time() + 15
                after = _ask_rows(page)
                while after == before and time.time() < row_by:
                    page.wait_for_timeout(300)
                    after = _ask_rows(page)
                page.wait_for_timeout(2000)
                after = _ask_rows(page)
                if after != before + 1:
                    raise AssertionError(f"ask rows {before} then {after}")
            finally:
                browser.close()
    finally:
        stop(servers)
        stand.stop()


def ask_to_the_end(monkeypatch, tmp_path, presses=1, second_tab=False, close_and_open=False):
    """Ask one question, then look again when the situation asks."""
    from tests.real_life_kit import _ask_rows, ask_betty, boot, go, menu, open_browser, playwright, prepare, stop, unlock

    question = "How many bills are still open?"
    servers, origin = boot(monkeypatch, tmp_path)
    choice = {"answer": "no"}
    try:
        with playwright() as play:
            browser, context, page = open_browser(play, dialogs="leave", choice=choice)
            try:
                account = _desk_ready(page, origin)
                record = ask_betty(page, presses=presses)
                if second_tab or close_and_open:
                    if close_and_open:
                        import time
                        page.close()
                        time.sleep(60)
                    other = context.new_page()

                    def _on_dialog(dialog):
                        dialog.accept()

                    other.on("dialog", _on_dialog)
                    prepare(other, account)
                    other.goto(origin + "/", wait_until="domcontentloaded")
                    other.locator('[data-action="unlock"], [data-action="sign-in"], a[data-nav="bills"]').first.wait_for(timeout=20000)
                    if other.locator('[data-action="sign-in"]').count() and not other.locator('[data-action="unlock"]').count():
                        _press(other.locator('[data-action="sign-in"]').first)
                        other.locator('[data-action="unlock"]').wait_for(timeout=20000)
                    if other.locator('[data-action="unlock"]').count():
                        unlock(other)
                    menu(other, "log")
                    go(other, "#/log")
                    other.locator("#log-action").wait_for(state="visible", timeout=10000)
                    rows = _ask_rows(other)
                    if rows != 1:
                        place = other.evaluate("() => ((document.querySelector('.main') || document.body).innerText || '').slice(0, 240)")
                        raise AssertionError(harness._redact(f"ask rows {rows} | {place}"))
                    if question not in other.evaluate("() => (document.body && document.body.innerText) || ''") and "Asked Betty" not in other.evaluate("() => (document.body && document.body.innerText) || ''"):
                        raise AssertionError("the opened page did not show the ask")
                return record
            finally:
                browser.close()
    finally:
        stop(servers)


def test_ask_pressed_twice(monkeypatch, tmp_path):
    record = ask_to_the_end(monkeypatch, tmp_path, presses=2)
    assert record["rows"] == 1
    assert record["question"] == "How many bills are still open?"


def test_ask_second_tab_shows_one(monkeypatch, tmp_path):
    record = ask_to_the_end(monkeypatch, tmp_path, second_tab=True)
    assert record["rows"] == 1
    assert record["question"] == "How many bills are still open?"


def test_ask_close_and_open_after_a_minute(monkeypatch, tmp_path):
    record = ask_to_the_end(monkeypatch, tmp_path, close_and_open=True)
    assert record["rows"] == 1
    assert record["question"] == "How many bills are still open?"


def test_helper_refresh_before_save(monkeypatch, tmp_path):
    from tests.real_life_kit import boot, open_browser, playwright, save_helper_draft, stop

    words = "Open until 6."
    servers, origin = boot(monkeypatch, tmp_path)
    notes = []
    choice = {"answer": "no"}
    try:
        with playwright() as play:
            browser, _context, page = open_browser(play, dialogs="leave", choice=choice, notes=notes)
            try:
                _desk_ready(page, origin)
                record = save_helper_draft(page, refresh_before_save=True, notes=notes)
            finally:
                browser.close()
    finally:
        stop(servers)
    assert record["words"] == words
    assert record["waiting"] == 1
    assert record["held"] is True or record["dialogs"] >= 1


def helper_to_the_end(monkeypatch, tmp_path, presses=1, second_tab=False, close_and_open=False):
    """Save one helper draft, then look again when the situation asks."""
    from tests.real_life_kit import boot, menu, open_browser, playwright, prepare, save_helper_draft, stop, unlock

    words = "Open until 6."
    servers, origin = boot(monkeypatch, tmp_path)
    choice = {"answer": "yes"}
    try:
        with playwright() as play:
            browser, context, page = open_browser(play, dialogs="leave", choice=choice)
            try:
                account = _desk_ready(page, origin)
                record = save_helper_draft(page, presses=presses)
                if second_tab or close_and_open:
                    if close_and_open:
                        import time
                        page.close()
                        time.sleep(60)
                    other = context.new_page()

                    def _on_dialog(dialog):
                        dialog.accept()

                    other.on("dialog", _on_dialog)
                    prepare(other, account)
                    other.goto(origin + "/", wait_until="domcontentloaded")
                    other.locator('[data-action="unlock"], [data-action="sign-in"], a[data-nav="bills"]').first.wait_for(timeout=20000)
                    if other.locator('[data-action="sign-in"]').count() and not other.locator('[data-action="unlock"]').count():
                        _press(other.locator('[data-action="sign-in"]').first)
                        other.locator('[data-action="unlock"]').wait_for(timeout=20000)
                    if other.locator('[data-action="unlock"]').count():
                        unlock(other)
                    menu(other, "helpers")
                    try:
                        other.get_by_text("A draft is waiting for a yes").first.wait_for(state="visible", timeout=20000)
                    except Exception:
                        place = other.evaluate("() => ((document.body && document.body.innerText) || '').slice(0, 240)")
                        raise AssertionError(harness._redact(f"the opened page had no draft | {place}")) from None
                    other.get_by_role("link", name="Review").first.click()
                    cards = other.locator("article.card", has_text="Waiting for a yes").filter(has_text=words)
                    cards.first.wait_for(state="visible", timeout=15000)
                    if cards.count() != 1:
                        raise AssertionError(f"waiting drafts {cards.count()}")
                return record
            finally:
                browser.close()
    finally:
        stop(servers)


def test_helper_pressed_twice(monkeypatch, tmp_path):
    record = helper_to_the_end(monkeypatch, tmp_path, presses=2)
    assert record["words"] == "Open until 6."
    assert record["waiting"] == 1


def test_helper_second_tab_shows_one(monkeypatch, tmp_path):
    record = helper_to_the_end(monkeypatch, tmp_path, second_tab=True)
    assert record["words"] == "Open until 6."
    assert record["waiting"] == 1


def test_helper_close_and_open_after_a_minute(monkeypatch, tmp_path):
    record = helper_to_the_end(monkeypatch, tmp_path, close_and_open=True)
    assert record["words"] == "Open until 6."
    assert record["waiting"] == 1
