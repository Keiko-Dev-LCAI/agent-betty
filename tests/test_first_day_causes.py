"""The first day's shared causes, each through the page.

The sign-in PIN stays in tests/test_pay_e2e_page.py. This file does not copy it.
"""

from tests.real_life_kit import (
    boot,
    confirm_payment_pin,
    go,
    menu,
    open_browser,
    playwright,
    prepare,
    sign_in,
    stop,
    wait_up,
)
from tests.test_pay_e2e_page import LOGIN_PIN, PAY_PIN


def _mem_kb() -> int:
    try:
        with open("/proc/meminfo", encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1])
    except OSError:
        return 0
    return 0


def _body(page) -> str:
    main = page.locator(".main")
    if main.count():
        return main.first.inner_text()
    return page.locator("body").inner_text()


def _reach_company(page, origin):
    page.goto(origin + "/", wait_until="domcontentloaded")
    page.locator('[data-action="sign-in"]').click()
    page.locator('[data-action="terms-tick"]').first.wait_for(timeout=20000)
    count = page.locator('[data-action="terms-tick"]').count()
    assert count == 4, _body(page)[:240]
    for index in range(count):
        page.locator(f'[data-action="terms-tick"][data-i="{index}"]').click()
    page.locator('[data-action="terms-continue"]').click()
    page.locator('[data-action="setup-save"]').wait_for(timeout=20000)


def _fill_bill(page, invoice, amount, due):
    page.locator('select[name="vendor_id"]').select_option(index=1)
    page.wait_for_timeout(600)
    page.locator('input[name="invoice_number"]').fill(invoice)
    page.locator('input[name="invoice_date"]').fill("2026-12-01")
    page.locator('input[name="due_date"]').fill(due)
    page.locator('input[name="amount"]').fill(amount)
    page.locator('[data-action="save-bill"]').click()


def test_setup_says_why_and_keeps_the_tick(monkeypatch, tmp_path):
    """An empty PIN says why Save stays off, and Got it is kept when it is ticked."""
    if _mem_kb() < 5000000:
        import pytest
        pytest.skip("not run: less than 5000 MB available")
    servers, origin = boot(monkeypatch, tmp_path)
    try:
        wait_up(origin)
        with playwright() as play:
            browser, _context, page = open_browser(play)
            try:
                prepare(page)
                _reach_company(page, origin)
                page.wait_for_function(
                    """() => {
                      const button = document.querySelector('[data-action="setup-save"]');
                      const text = (document.body && document.body.innerText) || "";
                      return !!(button && button.disabled && text.includes("4 digits"));
                    }""",
                    timeout=15000,
                )
                page.locator('[data-action="pays-ack"]').click()
                page.wait_for_function(
                    """() => {
                      const box = document.querySelector('[data-action="pays-ack"]');
                      const text = (document.body && document.body.innerText) || "";
                      return !!(box && box.checked && !text.includes("Tick Got it before you save"));
                    }""",
                    timeout=10000,
                )
                page.locator('input[name="login_pin"]').fill(LOGIN_PIN)
                page.locator('input[name="pay_pin"]').fill(PAY_PIN)
                page.locator('[data-action="setup-save"]').click()
                page.locator('[data-action="vault-sign"]').wait_for(timeout=20000)
                page.locator('[data-action="vault-sign"]').click()
                page.locator('[data-action="setup-save"]').wait_for(timeout=30000)
                page.locator('input[name="login_pin"]').fill(LOGIN_PIN)
                page.locator('input[name="pay_pin"]').fill(PAY_PIN)
                page.locator('[data-action="setup-save"]').click()
                page.wait_for_function(
                    """() => {
                      const node = document.querySelector("h1");
                      const skip = document.querySelector('[data-action="setup-skip"]');
                      const text = (document.body && document.body.innerText) || "";
                      return !!(node && node.textContent.trim().startsWith("Team") && skip && !skip.disabled)
                        && !text.includes("Tick Got it before you save");
                    }""",
                    timeout=120000,
                )
            finally:
                browser.close()
    finally:
        stop(servers)


def test_amount_date_menu_and_approval(monkeypatch, tmp_path):
    """One amount reader, one date note, Vendors in the side menu, and a late approval stays visible."""
    if _mem_kb() < 5000000:
        import pytest
        pytest.skip("not run: less than 5000 MB available")
    servers, origin = boot(monkeypatch, tmp_path)
    try:
        wait_up(origin)
        with playwright() as play:
            browser, _context, page = open_browser(play, choice={"answer": "yes"})
            try:
                prepare(page)
                sign_in(page, origin)
                assert page.locator('aside a[data-nav="vendors"]').count() == 1
                menu(page, "vendors")
                page.locator("h1").first.wait_for(timeout=15000)
                assert "Vendors" in page.locator("h1").first.inner_text()

                go(page, "#/bill/new")
                page.locator('select[name="vendor_id"]').wait_for(timeout=15000)
                _fill_bill(page, "EU-1", "1.234,50", "2026-12-20")
                page.wait_for_function(
                    """() => {
                      const text = (document.querySelector(".main") || document.body).innerText || "";
                      return text.includes("EU-1") && text.includes("$1,234.50");
                    }""",
                    timeout=20000,
                )
                assert "$1.23" not in _body(page)

                go(page, "#/bill/new")
                page.locator('input[name="amount"]').wait_for(timeout=15000)
                _fill_bill(page, "C50-1", "12,50", "2026-12-20")
                page.wait_for_function(
                    """() => {
                      const text = (document.querySelector(".main") || document.body).innerText || "";
                      return text.includes("C50-1") && text.includes("$12.50") && !text.includes("$1,250.00");
                    }""",
                    timeout=20000,
                )

                go(page, "#/bill/new")
                page.locator('input[name="amount"]').wait_for(timeout=15000)
                _fill_bill(page, "AMB-1", "1.234", "2026-12-20")
                page.wait_for_function(
                    """() => {
                      const text = (document.body && document.body.innerText) || "";
                      const amount = document.querySelector('input[name="amount"]');
                      const invoice = document.querySelector('input[name="invoice_number"]');
                      return text.includes("Please write the amount like 1,234.50")
                        && location.hash.includes("/bill/new")
                        && amount && amount.value === "1.234"
                        && invoice && invoice.value === "AMB-1";
                    }""",
                    timeout=15000,
                )
                go(page, "#/bills")
                page.locator("table").first.wait_for(timeout=15000)
                assert "AMB-1" not in _body(page)

                go(page, "#/bill/new")
                page.locator('input[name="amount"]').wait_for(timeout=15000)
                page.locator('select[name="vendor_id"]').select_option(index=1)
                page.wait_for_timeout(600)
                page.locator('input[name="invoice_number"]').fill("DATE-1")
                page.locator('input[name="invoice_date"]').fill("2026-12-01")
                page.locator('input[name="due_date"]').fill("")
                page.locator('input[name="amount"]').fill("12.00")
                page.locator('[data-action="save-bill"]').click()
                page.wait_for_function(
                    """() => {
                      const text = (document.body && document.body.innerText) || "";
                      const amount = document.querySelector('input[name="amount"]');
                      const invoice = document.querySelector('input[name="invoice_number"]');
                      return text.includes("Please pick the date, or type month, day, year")
                        && location.hash.includes("/bill/new")
                        && amount && amount.value === "12.00"
                        && invoice && invoice.value === "DATE-1";
                    }""",
                    timeout=15000,
                )
                page.locator("#due-date").click()
                page.locator("#due-date").press_sequentially("29022028", delay=30)
                page.locator('[data-action="save-bill"]').click()
                page.wait_for_function(
                    """() => {
                      const text = (document.body && document.body.innerText) || "";
                      const invoice = document.querySelector('input[name="invoice_number"]');
                      return text.includes("Please pick the date, or type month, day, year")
                        && location.hash.includes("/bill/new")
                        && invoice && invoice.value === "DATE-1";
                    }""",
                    timeout=15000,
                )
                page.locator('input[name="due_date"]').fill("2028-02-29")
                page.locator('[data-action="save-bill"]').click()
                page.wait_for_function(
                    """() => {
                      const text = (document.querySelector(".main") || document.body).innerText || "";
                      return text.includes("DATE-1") && text.includes("Feb 29, 2028");
                    }""",
                    timeout=20000,
                )

                go(page, "#/bill/new")
                page.locator('input[name="amount"]').wait_for(timeout=15000)
                _fill_bill(page, "NEG-1", "-5", "2026-12-20")
                page.wait_for_function(
                    """() => ((document.body && document.body.innerText) || "").includes("Check Amount")""",
                    timeout=20000,
                )
                go(page, "#/bills")
                page.locator("table").first.wait_for(timeout=15000)
                assert "NEG-1" not in _body(page)

                go(page, "#/bill/new")
                page.locator('input[name="amount"]').wait_for(timeout=15000)
                _fill_bill(page, "LATE-1", "12.00", "2020-01-15")
                request = page.locator('[data-action="request-pay"]')
                request.wait_for(timeout=20000)
                bill_id = request.get_attribute("data-id") or ""
                assert bill_id
                request.click()
                page.wait_for_timeout(800)
                go(page, "#/approvals")
                approve = page.locator(f'[data-action="approve"][data-id="{bill_id}"]')
                approve.wait_for(timeout=20000)
                approve.click()
                confirm_payment_pin(page)
                page.wait_for_timeout(800)
                go(page, f"#/bill/{bill_id}")
                page.wait_for_function(
                    """() => {
                      const text = (document.querySelector(".invoice-card") || document.body).innerText || "";
                      return text.includes("Approved") && text.includes("Overdue") && text.includes("$12.00");
                    }""",
                    timeout=20000,
                )
            finally:
                browser.close()
    finally:
        stop(servers)
