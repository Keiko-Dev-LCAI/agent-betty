"""A redraw keeps what was typed until the person leaves, cancels, or logs off."""

import base64
import importlib
import importlib.util
import shutil
import time
from pathlib import Path

import pytest

HARNESS = Path(__file__).with_name("test_duplicate_page.py")
CHROME = shutil.which("google-chrome")
PLAYWRIGHT = Path("/tmp/ab-venv/lib/python3.14/site-packages/playwright/__init__.py")  # noqa: S108  this path is the named scratch file for this check
INVOICE = "LF-2291"
MARKER = "KEEP-4419"
VENDOR = "Lumen Fiber"
PHONE = "(312) 555-0148"


def _load():
    spec = importlib.util.spec_from_file_location("ab_form_harness", HARNESS)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _shape() -> str:
    return f"{0:03d}-{0:02d}-{0:04d}"


def _launch(play):
    args = ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
    try:
        return play.chromium.launch(channel="chrome", headless=True, args=args)
    except Exception:
        return play.chromium.launch(headless=True, args=args)


def _go(page, href: str):
    page.evaluate("(href) => { location.hash = href; }", href)


def _redraw(page):
    page.evaluate(
        """() => {
          const node = document.querySelector('[data-action="toggle-more"]');
          if (!node) throw new Error("missing more");
          node.click();
        }"""
    )


def _value(page, selector: str) -> str:
    return page.evaluate(
        """(selector) => {
          const el = document.querySelector(selector);
          return el ? el.value : "";
        }""",
        selector,
    )


def _checked(page, selector: str) -> bool:
    return bool(
        page.evaluate(
            """(selector) => {
              const el = document.querySelector(selector);
              return !!(el && el.checked);
            }""",
            selector,
        )
    )


def _fill_new_bill(page, amount: str):
    _go(page, "#/bill/new")
    page.locator('[data-action="save-bill"]').wait_for(timeout=30000)
    form = page.locator("form").filter(has=page.locator('[data-action="save-bill"]'))
    form.locator('select[name="vendor_id"]').select_option(label=VENDOR)
    form.locator('input[name="invoice_number"]').fill(INVOICE)
    form.locator('input[name="invoice_date"]').fill("2026-06-02")
    form.locator('input[name="date_received"]').fill("2026-06-02")
    form.locator('input[name="due_date"]').fill("2026-06-16")
    form.locator('input[name="amount"]').fill(amount)
    form.locator('textarea[name="notes"]').fill(MARKER)
    return form


def test_typed_text_stays_through_a_redraw(monkeypatch, tmp_path):
    if not CHROME and not PLAYWRIGHT.is_file():
        pytest.skip("not run: no browser in the test env")
    harness = _load()
    owner = harness._person()
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BETTY_MODE", "demo")
    monkeypatch.setenv("BETTY_AI", "mock")
    monkeypatch.setenv("AB_NO_THREADS", "1")
    monkeypatch.setenv("SESSION_SECRET", __import__("secrets").token_hex(16))
    monkeypatch.setenv("LIGHTCHAIN_API_KEY", "")
    monkeypatch.delenv("OWNER_WALLET", raising=False)
    import limits
    import server
    from playwright.sync_api import sync_playwright

    app = importlib.reload(server).app
    port = harness._port()
    origin = f"http://127.0.0.1:{port}"
    running = harness._serve(app, port)
    try:
        harness._wait_url(origin + "/api/health")
        with sync_playwright() as play:
            browser = _launch(play)
            try:
                context = browser.new_context(viewport={"width": 1280, "height": 900}, service_workers="block")
                page = context.new_page()
                # A refused bill is still unsaved, and so is a vendor form that was only typed.
                # Leaving accepts the question.
                page.on(
                    "dialog",
                    lambda dialog: dialog.accept()
                    if dialog.message == "Save your work. Unsaved changes will be lost."
                    else dialog.dismiss(),
                )
                harness._settle(page, owner["account"])
                harness._open(page, origin, owner)
                _add_vendor(page)
                _fill_new_bill(page, "nope")
                page.locator('[data-action="save-bill"]').click()
                page.locator(".error", has_text="Please write the amount like 1,234.50").wait_for(timeout=15000)
                assert _value(page, 'input[name="invoice_number"]') == INVOICE
                assert _value(page, 'input[name="amount"]') == "nope"
                assert _value(page, 'textarea[name="notes"]') == MARKER
                _redraw(page)
                assert _value(page, 'input[name="amount"]') == "nope"
                page.locator('input[name="amount"]').fill("18.40")
                page.locator('[data-action="save-bill"]').click()
                page.wait_for_function(
                    """(number) => (location.hash || "").startsWith("#/bill/") && !(location.hash || "").endsWith("/new")
                      && [...document.querySelectorAll("h2, input")].some((node) => (node.textContent || node.value || "").includes(number))""",
                    arg=INVOICE,
                    timeout=30000,
                )
                _fill_new_bill(page, "18.40")
                page.locator('[data-action="save-bill"]').click()
                page.locator("h2", has_text="Same invoice").wait_for(timeout=30000)
                page.locator('[data-action="separate-cancel"]').click()
                page.locator("h2", has_text="Same invoice").wait_for(state="hidden", timeout=15000)
                assert _value(page, 'input[name="invoice_number"]') == INVOICE
                assert _value(page, 'textarea[name="notes"]') == MARKER
                limits.PLAN["write"] = (0, 0.0)
                app.state.box.limits.rows.clear()
                try:
                    page.locator('[data-action="save-bill"]').click()
                    page.locator("#catching", has_text="Too many requests").wait_for(timeout=15000)
                    assert _value(page, 'input[name="invoice_number"]') == INVOICE
                    _redraw(page)
                    assert _value(page, 'input[name="invoice_number"]') == INVOICE
                    assert _value(page, 'textarea[name="notes"]') == MARKER
                finally:
                    limits.PLAN["write"] = (200, 5.0)
                    app.state.box.limits.rows.clear()
                # The bill was refused, so it is still unsaved. Leaving accepts the question.
                _go(page, "#/vendor/new")
                page.locator('[data-action="save-vendor"]').wait_for(timeout=30000)
                vendor = page.locator("form").filter(has=page.locator('[data-action="save-vendor"]'))
                vendor.locator('input[name="legal_name"]').fill("Lumen Yard")
                vendor.locator('select[name="terms"]').select_option(label="Net 45")
                vendor.locator('input[name="w9_on_file"]').check()
                vendor.locator('input[name="phone"]').fill(PHONE)
                _redraw(page)
                assert _value(page, 'form input[name="legal_name"]') == "Lumen Yard"
                assert _value(page, 'select[name="terms"]') == "Net 45"
                assert _checked(page, 'input[name="w9_on_file"]') is True
                assert _value(page, 'input[name="phone"]') == PHONE
                assert INVOICE not in _value(page, 'input[name="legal_name"]')
                _go(page, "#/notes")
                page.locator('[data-action="save-note"]').wait_for(timeout=30000)
                page.locator('input[name="title"]').fill("Morning note 4419")
                page.locator('textarea[name="body"]').fill("A made-up line")
                _redraw(page)
                assert _value(page, 'input[name="title"]') == "Morning note 4419"
                assert _value(page, 'textarea[name="body"]') == "A made-up line"
                _go(page, "#/settings/business")
                page.locator('[data-action="save-profile"]').wait_for(timeout=30000)
                page.locator('form input[name="dba"]').first.fill("North desk")
                _redraw(page)
                assert _value(page, 'form:has([data-action="save-profile"]) input[name="dba"]') == "North desk"
                _go(page, "#/contacts")
                page.locator('[data-action="save-contact"]').first.wait_for(timeout=30000)
                contact = page.locator("form").filter(has=page.locator('[data-action="save-contact"][data-group="employee"]'))
                contact.locator('input[name="name"]').fill("Ada North")
                contact.locator('textarea[name="notes"]').fill(_shape())
                contact.locator('[data-action="save-contact"]').click()
                page.locator(".error", has_text="Leave SSN, pay, and bank numbers out of contacts.").wait_for(timeout=15000)
                assert _value(page, 'textarea[name="notes"]') == _shape()
                _redraw(page)
                assert _value(page, 'input[name="name"]') == "Ada North"
                assert _value(page, 'textarea[name="notes"]') == _shape()
                _go(page, "#/bill/new")
                page.locator('input[name="invoice_number"]').wait_for(timeout=30000)
                # Leaving does not throw away a half-typed bill. It was sealed, so it is here.
                assert _value(page, 'input[name="invoice_number"]') == INVOICE
                assert _value(page, 'textarea[name="notes"]') == MARKER
                page.locator('textarea[name="notes"]').fill(MARKER)
                time.sleep(21)
                assert _value(page, 'textarea[name="notes"]') == MARKER
                _redraw(page)
                assert _value(page, 'textarea[name="notes"]') == MARKER
                sample = tmp_path / "slip.png"
                sample.write_bytes(base64.b64decode(
                    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
                ))
                page.locator('input[name="file"]').set_input_files(str(sample))
                page.locator("[data-bill-file]", has_text="File: slip.png").wait_for(timeout=15000)
                _redraw(page)
                assert "File: slip.png" in page.locator("[data-bill-file]").inner_text()
                assert _value(page, 'textarea[name="notes"]') == MARKER
                _go(page, "#/team")
                page.locator('[data-action="invite"]').wait_for(timeout=30000)
                page.locator('input[name="wallet"]').fill(harness._person()["account"].address)
                page.locator('[data-action="invite"]').click()
                page.locator("h2", has_text="Payment PIN").wait_for(timeout=15000)
                page.locator('.modal input[name="pin"]').fill("1357")
                page.evaluate("""() => document.querySelector('[data-action="toggle-account"]').click()""")
                assert _value(page, '.modal input[name="pin"]') == ""
                page.locator('[data-action="cancel-pin"]').click()
                page.locator(".modal-back").wait_for(state="hidden", timeout=15000)
                if page.locator('[data-action="log-off"]').count() == 0:
                    page.locator('[data-action="toggle-account"]').click()
                page.locator('[data-action="log-off"]', has_text="Log off").click()
                page.locator('[data-action="sign-in"]').wait_for(timeout=30000)
                harness._until(page, owner, want="desk")
                _go(page, "#/bill/new")
                page.locator('input[name="invoice_number"]').wait_for(timeout=30000)
                assert _value(page, 'input[name="invoice_number"]') == ""
                assert _value(page, 'textarea[name="notes"]') == ""
                assert MARKER not in page.locator("body").inner_text()
                context.close()
            finally:
                browser.close()
    finally:
        limits.PLAN["write"] = (200, 5.0)
        running.should_exit = True


LEAVE = "Save your work. Unsaved changes will be lost."
REFUSED = "22.15"


def _menu_bills(page):
    return page.locator('nav[aria-label="Main menu"] a[data-nav="bills"]')


def _answer_menu(page, leave: bool) -> str:
    with page.expect_event("dialog", timeout=10000) as caught:
        _menu_bills(page).click()
    dialog = caught.value
    message = dialog.message
    if leave:
        dialog.accept()
    else:
        dialog.dismiss()
    return message


def _bill_fields(page):
    return {
        "vendor": _value(page, 'select[name="vendor_id"]'),
        "invoice": _value(page, 'input[name="invoice_number"]'),
        "invoice_date": _value(page, 'input[name="invoice_date"]'),
        "received": _value(page, 'input[name="date_received"]'),
        "due": _value(page, 'input[name="due_date"]'),
        "amount": _value(page, 'input[name="amount"]'),
        "notes": _value(page, 'textarea[name="notes"]'),
    }


def test_a_refused_bill_asks_before_it_leaves(monkeypatch, tmp_path):
    """A refused bill is still unsaved. Another menu item asks. Stay keeps every typed field. Leave leaves."""
    if not CHROME and not PLAYWRIGHT.is_file():
        pytest.skip("not run: no browser in the test env")
    harness = _load()
    owner = harness._person()
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BETTY_MODE", "demo")
    monkeypatch.setenv("BETTY_AI", "mock")
    monkeypatch.setenv("AB_NO_THREADS", "1")
    monkeypatch.setenv("SESSION_SECRET", __import__("secrets").token_hex(16))
    monkeypatch.setenv("LIGHTCHAIN_API_KEY", "")
    monkeypatch.delenv("OWNER_WALLET", raising=False)
    import server
    from playwright.sync_api import sync_playwright

    app = importlib.reload(server).app
    port = harness._port()
    origin = f"http://127.0.0.1:{port}"
    running = harness._serve(app, port)
    try:
        harness._wait_url(origin + "/api/health")
        with sync_playwright() as play:
            browser = _launch(play)
            try:
                context = browser.new_context(viewport={"width": 1280, "height": 900}, service_workers="block")
                page = context.new_page()
                harness._settle(page, owner["account"])
                harness._open(page, origin, owner)
                _add_vendor(page)
                _fill_new_bill(page, "18.40")
                page.locator('[data-action="save-bill"]').click()
                page.wait_for_function(
                    """(number) => (location.hash || "").startsWith("#/bill/") && !(location.hash || "").endsWith("/new")
                      && [...document.querySelectorAll("h2, input")].some((node) => (node.textContent || node.value || "").includes(number))""",
                    arg=INVOICE,
                    timeout=30000,
                )
                _fill_new_bill(page, REFUSED)
                page.locator('[data-action="save-bill"]').click()
                page.locator("h2", has_text="Same invoice").wait_for(timeout=30000)
                page.locator('[data-action="separate-cancel"]').click()
                page.locator("h2", has_text="Same invoice").wait_for(state="hidden", timeout=15000)
                page.locator(".error", has_text="Not saved. It matches a bill already on file.").wait_for(timeout=15000)
                typed = _bill_fields(page)
                assert typed["vendor"]
                assert typed["invoice"] == INVOICE
                assert typed["invoice_date"] == "2026-06-02"
                assert typed["received"] == "2026-06-02"
                assert typed["due"] == "2026-06-16"
                assert typed["amount"] == REFUSED
                assert typed["notes"] == MARKER
                assert _answer_menu(page, False) == LEAVE
                page.wait_for_function("() => (location.hash || '') === '#/bill/new'", timeout=10000)
                assert _bill_fields(page) == typed
                assert _answer_menu(page, True) == LEAVE
                page.wait_for_function("() => (location.hash || '') === '#/bills'", timeout=15000)
                assert page.locator('input[name="invoice_number"]').count() == 0
                rows = page.locator("#app table.cards tbody tr").filter(has_text=INVOICE)
                assert rows.count() == 1
                assert REFUSED not in rows.inner_text()
                context.close()
            finally:
                browser.close()
    finally:
        running.should_exit = True


def _add_vendor(page):
    _go(page, "#/vendor/new")
    page.locator('[data-action="save-vendor"]').wait_for(timeout=30000)
    form = page.locator("form").filter(has=page.locator('[data-action="save-vendor"]'))
    form.locator('input[name="legal_name"]').fill(VENDOR)
    form.locator('input[name="phone"]').fill(PHONE)
    form.locator('[data-action="save-vendor"]').click()
    page.wait_for_function(
        "() => location.hash.startsWith('#/vendor/') && !location.hash.endsWith('/new')",
        timeout=30000,
    )


def test_a_redraw_keeps_the_paper_name(monkeypatch, tmp_path):
    """A paper field has an id and no name. A redraw must not copy the drawer id into the name."""
    if not CHROME and not PLAYWRIGHT.is_file():
        pytest.skip("not run: no browser in the test env")
    from eth_account import Account

    from tests.real_life_kit import boot, open_browser, playwright, prepare, stop, wait_up
    from tests.real_life_w3 import _open_company_desk

    account = Account.create()
    servers, origin = boot(
        monkeypatch,
        tmp_path,
        extra={"BETTY_MODE": "self-hosted", "OWNER_WALLET": account.address},
    )
    try:
        wait_up(origin)
        with playwright() as play:
            browser, _context, page = open_browser(play)
            try:
                prepare(page, account)
                _open_company_desk(page, origin)
                page.locator('aside a[data-nav="papers"]').click()
                page.locator("#new-drawer").fill("Lease")
                page.locator('[data-action="drawer-add"]').evaluate("el => el.click()")
                page.get_by_role("heading", name="Lease", exact=True).wait_for(timeout=20000)
                page.locator("#paper-name").fill("Loading dock")
                page.locator("#paper-drawer").select_option(label="Lease")
                drawer = _value(page, "#paper-drawer")
                assert drawer == "lease"
                _redraw(page)
                _redraw(page)
                assert _value(page, "#paper-name") == "Loading dock"
                assert _value(page, "#paper-drawer") == drawer
            finally:
                browser.close()
    finally:
        stop(servers)


def test_a_new_bill_stays_when_a_new_build_arrives(monkeypatch, tmp_path):
    """Typing a new bill does not set editing. A different build must show the banner and keep the text."""
    if not CHROME and not PLAYWRIGHT.is_file():
        pytest.skip("not run: no browser in the test env")
    harness = _load()
    owner = harness._person()
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BETTY_MODE", "demo")
    monkeypatch.setenv("BETTY_AI", "mock")
    monkeypatch.setenv("AB_NO_THREADS", "1")
    monkeypatch.setenv("SESSION_SECRET", __import__("secrets").token_hex(16))
    monkeypatch.setenv("LIGHTCHAIN_API_KEY", "")
    monkeypatch.delenv("OWNER_WALLET", raising=False)
    import server
    from playwright.sync_api import sync_playwright

    app = importlib.reload(server).app
    port = harness._port()
    origin = f"http://127.0.0.1:{port}"
    running = harness._serve(app, port)
    try:
        harness._wait_url(origin + "/api/health")
        with sync_playwright() as play:
            browser = _launch(play)
            try:
                context = browser.new_context(viewport={"width": 1280, "height": 900}, service_workers="block")
                page = context.new_page()
                page.on("dialog", lambda dialog: dialog.dismiss())
                harness._settle(page, owner["account"])
                harness._open(page, origin, owner)
                _go(page, "#/bill/new")
                page.locator('input[name="invoice_number"]').wait_for(timeout=30000)
                page.locator('input[name="invoice_number"]').fill(INVOICE)
                page.evaluate("() => { window.__abMark = 1; }")

                def health(route):
                    route.fulfill(
                        status=200,
                        content_type="application/json",
                        body='{"ok":true,"build":"other-build","browser":"up"}',
                    )

                page.route("**/api/health", health)
                page.evaluate("() => { window.dispatchEvent(new Event('focus')); }")
                page.locator('[data-action="reload-build"]').wait_for(timeout=10000)
                assert page.evaluate("() => window.__abMark") == 1
                assert _value(page, 'input[name="invoice_number"]') == INVOICE
            finally:
                browser.close()
    finally:
        running.should_exit = True
