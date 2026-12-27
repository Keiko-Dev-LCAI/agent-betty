"""Shared desk for the real-life check.

Window 5 may add names to this file. Do not change the names that are already here.
The sign-in PIN stays in tests/test_pay_e2e_page.py. This file does not copy it.
"""

import importlib
import re
import shutil
from pathlib import Path

import pytest
from eth_account import Account
from playwright.sync_api import sync_playwright

from tests.test_pay_e2e_page import (
    _click,
    _fill_pins,
    _open_desk,
    _pin_click,
    _port,
    _serve,
    _settle,
    _snap,
    _unlock,
    _wait_url,
)


def browsers_ready():
    if not (shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")):
        pytest.skip("not run: no browser in the test env")
    if not Path("/tmp/ab-venv/lib/python3.14/site-packages/playwright/__init__.py").is_file() and shutil.which("playwright") is None:
        try:
            import playwright  # noqa: F401
        except ImportError:
            pytest.skip("not run: no browser in the test env")


def boot(monkeypatch, tmp_path, extra=None):
    """Demo server on a local port, practice model unless extra says otherwise."""
    browsers_ready()
    from betty_browser.server import app as browser_app
    from sample_biller.site import app as biller_app
    from sample_biller.site import reset_bills

    reset_bills()
    browser_port = _port()
    biller_port = _port()
    betty_port = _port()
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BETTY_MODE", "demo")
    monkeypatch.setenv("BETTY_AI", "mock")
    monkeypatch.setenv("BROWSER_URL", f"http://127.0.0.1:{browser_port}")
    monkeypatch.setenv("BROWSER_TOKEN", "test-browser-token")
    monkeypatch.setenv("BROWSER_DRIVER", "playwright")
    monkeypatch.setenv("ALLOWED_HOSTS", "127.0.0.1")
    monkeypatch.setenv("SAMPLE_BILLER_HOST", "127.0.0.1")
    monkeypatch.setenv("SAMPLE_BILLER_ORIGIN", f"http://127.0.0.1:{biller_port}")
    monkeypatch.setenv("AB_NO_THREADS", "1")
    monkeypatch.setenv("SESSION_SECRET", "test-session-secret")
    monkeypatch.setenv("LIGHTCHAIN_API_KEY", "")
    monkeypatch.delenv("OWNER_WALLET", raising=False)
    for key, value in (extra or {}).items():
        monkeypatch.setenv(str(key), str(value))
    import server

    app = importlib.reload(server).app
    servers = [
        _serve(browser_app, browser_port),
        _serve(biller_app, biller_port),
        _serve(app, betty_port),
    ]
    origin = f"http://localhost:{betty_port}"
    return servers, origin


def stop(servers):
    for item in servers:
        item.should_exit = True


def launch(play):
    try:
        return play.chromium.launch(
            channel="chrome",
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
    except Exception:
        return play.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])


def open_browser(play, width=1366, height=768, dialogs="dismiss", notes=None, choice=None):
    """dialogs='dismiss' stays. 'leave' accepts a refresh warning and dismisses other questions.

    choice['answer'] is 'yes' or 'no' when the test is in the middle of a step.
    With no choice, the old dismiss and leave behavior is unchanged.
    """
    browser = launch(play)
    context = browser.new_context(viewport={"width": width, "height": height})
    page = context.new_page()

    def _on_dialog(dialog):
        if notes is not None:
            notes.append(dialog.message)
        answer = (choice or {}).get("answer")
        if answer == "yes":
            dialog.accept()
        elif answer == "no":
            if dialog.type == "beforeunload":
                dialog.accept()
            else:
                dialog.dismiss()
        elif dialogs == "leave" and dialog.type == "beforeunload":
            dialog.accept()
        else:
            dialog.dismiss()

    page.on("dialog", _on_dialog)
    return browser, context, page


def prepare(page, account=None):
    account = account or Account.create()
    _settle(page, account)
    return account


def sign_in(page, origin):
    _open_desk(page, origin)


def fill_pins(page):
    _fill_pins(page)


def unlock(page):
    _unlock(page)


def confirm_payment_pin(page):
    """Enter the payment PIN the desk test already uses. The digits stay in that file."""
    _pin_click(page, '[data-action="submit-pin"]', 'form[data-window="pin"] input[name="pin"]')


def read_screen(page) -> str:
    return _snap(page)


def press(page, selector, timeout=20000):
    _click(page, selector, timeout)


def wait_up(origin):
    _wait_url(origin + "/api/health")


def playwright():
    return sync_playwright()


def _plain(text) -> str:
    return re.sub(r"0x[0-9a-fA-F]{4,}", "wallet", " ".join(str(text or "").split()))[:240]


def _main_text(page) -> str:
    box = page.locator(".main")
    if box.count():
        return box.first.inner_text()
    return page.locator("body").inner_text()


def _fail(page, reason):
    where = ""
    try:
        where = page.evaluate("() => location.hash || ''")
    except Exception:
        where = ""
    raise AssertionError(f"{reason} at {where}. {_plain(_main_text(page))}")


def _act_response(bill_id, action):
    def match(response):
        if response.request.method != "POST":
            return False
        if f"/api/bills/{bill_id}/act" not in response.url:
            return False
        return f'"action":"{action}"' in (response.request.post_data or "").replace(" ", "")
    return match


def _hash_id(page) -> str:
    return page.evaluate(
        """() => {
          const parts = String(location.hash || "").split("/");
          return parts.length > 2 ? parts[2].split("?")[0] : "";
        }"""
    )


def go(page, href):
    page.evaluate("(href) => { location.hash = href; }", href)
    page.wait_for_timeout(500)


def menu(page, nav):
    page.locator(f'aside a[data-nav="{nav}"]').first.click()
    page.wait_for_timeout(400)


def open_again(page, href=""):
    """Reload, sign in again when the desk locked, then open the same page."""
    page.reload(wait_until="domcontentloaded")
    try:
        page.wait_for_function(
            """() => {
              const text = (document.body && document.body.innerText) || "";
              if (text.includes("Connecting") || text.includes("reaching its server")) return false;
              return !!(document.querySelector('a[data-nav="bills"]') || document.querySelector('input[name="login_pin"]'));
            }""",
            timeout=20000,
        )
    except Exception:
        pass
    pin = page.locator('input[name="login_pin"]')
    nav = page.locator('a[data-nav="bills"]')
    locked = pin.count() and pin.first.is_visible()
    open_desk = nav.count() and nav.first.is_visible()
    if locked and not open_desk:
        unlock(page)
    if not href:
        return
    try:
        page.wait_for_function(
            """(href) => {
              const text = (document.body && document.body.innerText) || "";
              if (text.includes("Connecting") || text.includes("reaching its server")) return false;
              if ((location.hash || "") !== href) location.hash = href;
              return (location.hash || "") === href;
            }""",
            arg=href,
            timeout=20000,
        )
    except Exception:
        _fail(page, "the page did not open again")
    page.wait_for_timeout(800)


def confirm_run_pin(page, button, field, presses=1):
    """Enter the payment PIN on a pay or autopay confirm. The digits stay in the desk test."""
    _pin_click(page, button, field, presses)


def approve_bill(page, choice, invoice="RL-4401", vendor="Northpier Dairy Co-op", amount="12.00", presses=1):
    """Save a usual bill, ask for payment, approve it, and return the stored bill."""
    menu(page, "bills")
    go(page, "#/bill/new")
    page.locator('input[name="invoice_number"]').first.wait_for(state="visible", timeout=10000)
    page.locator('select[name="vendor_id"]').select_option(label=vendor)
    page.locator('input[name="invoice_number"]').fill(invoice)
    page.locator('input[name="amount"]').fill(amount)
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
        _fail(page, "save did not open the bill")
    choice["answer"] = "no"
    bill_id = _hash_id(page)
    if not bill_id:
        _fail(page, "the saved bill has no id")
    with page.expect_response(_act_response(bill_id, "request"), timeout=20000) as requested:
        press(page, f'[data-action="request-pay"][data-id="{bill_id}"]')
    if requested.value.status != 200:
        _fail(page, f"the request was not stored ({requested.value.status})")
    try:
        page.wait_for_function(
            """(invoice) => {
              const text = (document.body && document.body.innerText) || "";
              return text.includes(invoice) && text.includes("Waiting approval");
            }""",
            arg=invoice,
            timeout=20000,
        )
    except Exception:
        _fail(page, "the bill did not start waiting")
    go(page, "#/approvals")
    press(page, f'[data-action="approve"][data-id="{bill_id}"]:not([disabled])')
    for _extra in range(max(0, int(presses) - 1)):
        again = page.locator(f'[data-action="approve"][data-id="{bill_id}"]')
        if not again.count() or not again.first.is_visible():
            break
        try:
            again.first.click(timeout=1000)
        except Exception:
            break
    with page.expect_response(_act_response(bill_id, "approve"), timeout=20000) as saved:
        confirm_payment_pin(page)
    reply = saved.value
    if reply.status != 200:
        detail = ""
        try:
            detail = _plain(reply.text())
        except Exception:
            detail = ""
        _fail(page, f"approve was not stored ({reply.status}) {detail}")
    go(page, f"#/bill/{bill_id}")
    try:
        page.wait_for_function(
            """(invoice) => {
              const text = (document.body && document.body.innerText) || "";
              return text.includes(invoice) && text.includes("Approved, waiting for Betty");
            }""",
            arg=invoice,
            timeout=20000,
        )
    except Exception:
        _fail(page, "approve did not show the waiting status")
    open_again(page, f"#/bill/{bill_id}")
    try:
        page.wait_for_function(
            """(invoice) => {
              const text = (document.querySelector(".main") || document.body).innerText || "";
              return text.includes(invoice) && text.includes("Approved, waiting for Betty");
            }""",
            arg=invoice,
            timeout=20000,
        )
    except Exception:
        _fail(page, "the stored bill is not approved")
    text = _plain(_main_text(page))
    menu(page, "bills")
    go(page, "#/bills")
    rows = page.locator("table.cards tbody tr").filter(has_text=invoice).count()
    return {
        "kind": "bill",
        "id": bill_id,
        "invoice": invoice,
        "status": "Approved, waiting for Betty",
        "rows": rows,
    }


HALF = "How much did we pay Northp"


def ask_beside(page):
    """Open Ask Betty and leave half a question in it. The person goes on with the page."""
    press(page, '[data-action="ask-open"]')
    page.locator('.ask-panel input[name="question"]').press_sequentially(HALF)


def ask_kept(page):
    """The half question is still there. Then the panel closes."""
    if page.locator('.ask-panel input[name="question"]').input_value() != HALF:
        _fail(page, "the half question was lost")
    page.locator('.ask-panel input[name="question"]').fill("")
    page.locator('.ask-panel [data-action="ask-open"]').first.click()


def pay_to_stamp(page, bill_id="b-nd5", invoice="ND-1042", presses=1, ask=False):
    """Pay the approved sample bill through its PIN and return the stored paid bill."""
    menu(page, "bills")
    press(page, f'a[href="#/bill/{bill_id}"]')
    if ask:
        ask_beside(page)
    press(page, '[data-action="pay-now"]')
    if ask:
        # The person looks at another page. That page says when Betty waits.
        go(page, "#/vendors")
        waits = page.locator("[data-pay-running] a", has_text="A payment waits for you")
        waits.wait_for(state="visible", timeout=90000)
        waits.click()
    confirm_run_pin(page, '[data-action="pay-confirm"]', 'form.stack input[name="pin"]', presses)
    page.locator(".motion-paid").first.wait_for(state="visible", timeout=90000)
    if ask:
        ask_kept(page)
    open_again(page, f"#/bill/{bill_id}")
    try:
        page.wait_for_function(
            """(invoice) => {
              const text = (document.querySelector(".main") || document.body).innerText || "";
              return text.includes(invoice) && (text.includes("PAID IN FULL") || text.includes("Paid"));
            }""",
            arg=invoice,
            timeout=20000,
        )
    except Exception:
        _fail(page, "the stored bill is not paid")
    menu(page, "history")
    go(page, "#/history")
    try:
        page.locator("text=PAID IN FULL").first.wait_for(state="visible", timeout=20000)
    except Exception:
        _fail(page, "the paid stamp is not in the history")
    return {"kind": "bill", "id": bill_id, "invoice": invoice, "status": "Paid", "stamp": True}


def turn_autopay_on(page, vendor_id="v-dairy", name="Northpier Dairy Co-op", presses=1):
    """Turn biller autopay on for the sample vendor and return that stored vendor."""
    menu(page, "bills")
    press(page, 'a[href="#/vendors"]')
    press(page, f'a[href="#/vendor/{vendor_id}"]')
    press(page, f'[data-action="autopay-setup"][data-id="{vendor_id}"]')
    confirm_payment_pin(page)
    confirmed = False
    turned = False
    for _step in range(45):
        text = _main_text(page)
        if "Biller autopay: on" in text or "Biller autopay is on" in text:
            turned = True
            break
        button = page.locator('[data-action="autopay-confirm"]')
        if not confirmed and button.count() and button.first.is_visible():
            confirm_run_pin(page, '[data-action="autopay-confirm"]', 'form[data-window="autopay"] input[name="pin"]', presses)
            confirmed = True
            continue
        page.wait_for_timeout(2000)
    if not turned:
        _fail(page, "autopay did not turn on")
    open_again(page, f"#/vendor/{vendor_id}")
    try:
        page.wait_for_function(
            """(name) => {
              const text = (document.querySelector(".main") || document.body).innerText || "";
              return text.includes(name) && text.includes("Biller autopay: on");
            }""",
            arg=name,
            timeout=20000,
        )
    except Exception:
        _fail(page, "the stored vendor does not have autopay on")
    return {"kind": "vendor", "id": vendor_id, "name": name, "autopay": "on"}


def _ask_rows(page) -> int:
    option = page.locator('#log-action option[value="ask_betty"]')
    if not option.count():
        return 0
    page.locator("#log-action").select_option("ask_betty")
    page.wait_for_timeout(400)
    return page.locator("table.cards").first.locator("tbody tr").count()


def ask_betty(page, question="How many bills are still open?", presses=1):
    """Ask one question and return the stored activity row."""
    menu(page, "log")
    go(page, "#/log")
    page.locator("#log-action").wait_for(state="visible", timeout=10000)
    before = _ask_rows(page)
    press(page, '[data-action="ask-open"]')
    page.locator('aside.ask-panel input[name="question"]').fill(question)
    if presses == 1:
        press(page, 'aside.ask-panel [data-action="ask-send"]')
    else:
        page.locator('aside.ask-panel [data-action="ask-send"]').first.evaluate(
            "(el, times) => { for (let n = 0; n < times; n += 1) el.click(); }",
            presses,
        )
    try:
        page.wait_for_function(
            """() => {
              const text = (document.body && document.body.innerText) || "";
              return text.includes("Practice AI. From your company data") && !text.includes("Betty is working");
            }""",
            timeout=40000,
        )
    except Exception:
        _fail(page, "the answer did not arrive")
    open_again(page, "#/log")
    page.locator("#log-action").wait_for(state="visible", timeout=10000)
    after = _ask_rows(page)
    if after != before + 1:
        _fail(page, f"the question was not stored ({before} then {after})")
    return {"kind": "ask", "question": question, "activity": "Asked Betty", "rows": after - before}


def _open_site_form(page):
    """Open the website helper and its practice page. The words are filled by the caller."""
    menu(page, "helpers")
    press(page, '[data-action="helper-offer"]')
    press(page, '[data-action="helper-add-template"][data-name="web"]')
    page.locator('textarea[name="site_old"]').first.wait_for(state="visible", timeout=15000)
    press(page, '[data-action="helper-practice-pages"]')
    page.locator('select[name="site_path"] option[value="/"]').wait_for(state="attached", timeout=15000)
    page.locator('select[name="site_path"]').select_option("/")


def save_helper_draft(page, old="Open until 5.", new="Open until 6.", presses=1, refresh_before_save=False, notes=None):
    """Save one website draft and return that stored job."""
    _open_site_form(page)
    page.locator('textarea[name="site_old"]').fill(old)
    page.locator('textarea[name="site_new"]').fill(new)
    held = None
    if refresh_before_save:
        page.reload(wait_until="domcontentloaded")
        try:
            page.wait_for_function(
                """() => {
                  const text = (document.body && document.body.innerText) || "";
                  if (text.includes("Connecting") || text.includes("reaching its server")) return false;
                  return !!(document.querySelector('[data-action="unlock"]') || document.querySelector('a[data-nav="helpers"]') || document.querySelector('textarea[name="site_new"]'));
                }""",
                timeout=20000,
            )
        except Exception:
            _fail(page, "the page did not come back")
        pin = page.locator('input[name="login_pin"]')
        if pin.count() and pin.first.is_visible() and not page.locator('a[data-nav="helpers"]').count():
            unlock(page)
        if not page.locator('textarea[name="site_new"]').count():
            menu(page, "helpers")
            opened = page.get_by_role("link", name="Open")
            if opened.count():
                opened.first.click()
                page.locator('textarea[name="site_old"]').first.wait_for(state="visible", timeout=15000)
                press(page, '[data-action="helper-practice-pages"]')
                page.locator('select[name="site_path"] option[value="/"]').wait_for(state="attached", timeout=15000)
                page.locator('select[name="site_path"]').select_option("/")
            else:
                _open_site_form(page)
        field = page.locator('textarea[name="site_new"]')
        held = bool(field.count() and field.input_value() == new)
        asked = bool(notes)
        if not held and not asked:
            _fail(page, "typed words were lost and the page did not ask")
        # The practice page list is loaded by a button. A reload does not keep it.
        if not page.locator('select[name="site_path"] option[value="/"]').count():
            press(page, '[data-action="helper-practice-pages"]')
            page.locator('select[name="site_path"] option[value="/"]').wait_for(state="attached", timeout=15000)
        page.locator('select[name="site_path"]').select_option("/")
        if page.locator('textarea[name="site_new"]').input_value() != new:
            page.locator('textarea[name="site_old"]').fill(old)
            page.locator('textarea[name="site_new"]').fill(new)
    if presses == 1:
        press(page, '[data-action="helper-site-draft"]')
    else:
        page.locator('[data-action="helper-site-draft"]').first.click(click_count=presses)
    try:
        page.wait_for_function(
            """(words) => {
              const text = (document.body && document.body.innerText) || "";
              return text.includes(words) && text.includes("Nothing is published");
            }""",
            arg=new,
            timeout=20000,
        )
    except Exception:
        _fail(page, "the draft was not written")
    page.evaluate("""() => { try { sessionStorage.removeItem("ab.siteDraft"); } catch (error) {} }""")
    open_again(page, "#/helpers")
    try:
        page.get_by_text("A draft is waiting for a yes").first.wait_for(state="visible", timeout=20000)
    except Exception:
        _fail(page, "the stored draft is not on the helpers page")
    page.get_by_role("link", name="Review").first.click()
    cards = page.locator("article.card", has_text="Waiting for a yes").filter(has_text=new)
    try:
        cards.first.wait_for(state="visible", timeout=15000)
    except Exception:
        _fail(page, "the stored draft does not keep the new words")
    if cards.count() != 1:
        _fail(page, f"waiting drafts {cards.count()}")
    return {
        "kind": "helper_job",
        "request": "Website change",
        "state": "draft",
        "words": new,
        "waiting": cards.count(),
        "held": held,
        "dialogs": len(notes or []),
    }


def read_bill_from_pdf(monkeypatch, tmp_path, presses=1, refresh_before_confirm=False, second_tab=False, close_and_open=False):
    """Read one PDF on a fresh company, confirm it, and return the saved bill."""
    import importlib
    import secrets
    import threading

    from playwright.sync_api import sync_playwright

    from tests import test_duplicate_page as harness
    from tests.test_bill_read_page import PHONE, VENDOR, _StandIn, _bills, _choose, _file, _open_draft, _sheet, _value
    from tests.test_form_keep_page import _launch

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
                return _read_pdf_bill(
                    browser, harness, origin, person, VENDOR, PHONE, _bills, _choose, _file, _open_draft, _sheet, _value,
                    presses, refresh_before_confirm, second_tab, close_and_open,
                )
            finally:
                browser.close()
    finally:
        gate.set()
        running.should_exit = True


def _read_pdf_bill(browser, harness, origin, person, vendor, phone, bills, choose, file_of, open_draft, sheet, value, presses=1, refresh_before_confirm=False, second_tab=False, close_and_open=False):
    maker = browser.new_page(viewport={"width": 900, "height": 1200}, device_scale_factor=2)
    maker.set_content(sheet([
        f"{vendor}.", "Invoice HS-1001.", "Date 2026-03-02.", "Due 2026-03-30.", "Amount $48.20",
    ]))
    bill_pdf = maker.pdf(format="Letter")
    maker.close()
    context = browser.new_context(viewport={"width": 1280, "height": 900}, service_workers="block")
    page = context.new_page()

    def _leave(dialog):
        # The save is already stored. The form is still dirty, so Betty asks before the page changes.
        if dialog.type == "beforeunload" or dialog.message == "Save your work. Unsaved changes will be lost.":
            dialog.accept()
            return
        dialog.dismiss()

    page.on("dialog", _leave)
    harness._settle(page, person["account"])
    harness._open(page, origin, person)
    harness._add_vendor(page, vendor, phone)
    bills(page, harness)
    choose(page, [file_of("bill-one.pdf", "application/pdf", bill_pdf)])
    page.locator(".drafts-to-check li", has_text="bill-one.pdf").filter(has_text="$48.20").wait_for(timeout=90000)
    open_draft(page, "bill-one.pdf")
    invoice = value(page, "invoice_number")
    due = value(page, "due_date")
    amount = value(page, "amount")
    if refresh_before_confirm:
        harness._reload(page, person, want="desk")
        if not page.locator('[data-action="confirm-draft"]').count():
            bills(page, harness)
            page.locator(".drafts-to-check li", has_text="bill-one.pdf").first.wait_for(timeout=20000)
            open_draft(page, "bill-one.pdf")
            again = value(page, "invoice_number")
            if again != invoice:
                raise AssertionError(harness._redact(f"the draft invoice changed | {again}"))
    page.locator('[data-action="confirm-draft"]').evaluate(
        "(el, times) => { for (let n = 0; n < times; n += 1) el.click(); }",
        presses,
    )
    page.locator('.modal input[name="pin"]').wait_for(timeout=20000)
    page.locator('.modal input[name="pin"]').fill(person["pay"])
    page.locator('[data-action="submit-pin"]').click()
    page.locator(".modal-back").wait_for(state="hidden", timeout=30000)
    bills(page, harness)
    row = page.locator("#app table.cards tbody tr", has_text=invoice)
    row.first.wait_for(timeout=30000)
    if row.count() != 1:
        raise AssertionError("the pdf bill was not one row")
    listed = row.first.inner_text()
    if "Draft" in listed or "$48.20" not in listed:
        raise AssertionError(harness._redact(listed))
    if page.locator(".drafts-to-check", has_text="bill-one.pdf").count() != 0:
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
            raise AssertionError(harness._redact(f"the opened page had no pdf bill | {place}")) from None
        if tab_rows.count() != 1:
            raise AssertionError("the opened page did not show one pdf bill")
    return {
        "invoice_number": invoice,
        "due_date": due,
        "amount": amount,
        "vendor": vendor,
        "file_name": "bill-one.pdf",
        "listed": True,
    }
