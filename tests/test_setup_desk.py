"""A company that already has a desk opens on the desk in a new tab."""

import time

from eth_account import Account

from tests.real_life_kit import (
    boot,
    open_browser,
    playwright,
    prepare,
    stop,
    wait_up,
)
from tests.test_pay_e2e_page import LOGIN_PIN, _click, _enabled, _reach_desk


def _place(page) -> str:
    return page.evaluate(
        """() => {
          if (document.querySelector(".setup-layout")) return "setup";
          if (document.querySelector('[data-action="unlock"]')) return "lock";
          if (document.querySelector('[data-action="terms-tick"]')) return "terms";
          if (document.querySelector('[data-action="vault-sign"]')) return "vault";
          if (document.querySelector('input[name="login_pin"]') && document.querySelector('[data-action="save-pins"]')) return "pins";
          if (document.querySelector('[data-action="sign-in"]')) return "signin";
          if (document.querySelector('a[data-nav="papers"]') && !document.querySelector(".gate")) return "desk";
          return "other";
        }"""
    )


def _company_desk(page, origin) -> None:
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


def _save_paper(page, tmp_path) -> None:
    sheet = tmp_path / "shop-lease.txt"
    sheet.write_text("Shop lease\n", encoding="utf-8")
    _click(page, 'aside a[data-nav="papers"]')
    page.locator("#new-drawer").fill("Lease")
    page.locator('[data-action="drawer-add"]').evaluate("el => el.click()")
    page.get_by_role("heading", name="Lease", exact=True).wait_for(timeout=20000)
    page.locator("#paper-files").set_input_files(str(sheet))
    page.locator("#paper-name").fill("Shop lease")
    page.locator("#paper-drawer").select_option(label="Lease")
    page.locator('[data-action="paper-save"]').evaluate("el => el.click()")
    page.locator("li.stack", has_text="Shop lease").first.wait_for(timeout=30000)


def _unlock_only(page) -> None:
    page.locator('input[name="login_pin"]').wait_for(state="visible", timeout=20000)
    page.locator('input[name="login_pin"]').fill(LOGIN_PIN)
    _enabled(page, '[data-action="unlock"]')
    _click(page, '[data-action="unlock"]')


def _second_tab(context, origin, account) -> str:
    other = context.new_page()
    prepare(other, account)
    other.goto(origin + "/", wait_until="domcontentloaded")
    other.wait_for_function(
        """() => {
          const text = document.body ? document.body.innerText : "";
          if (!text || text.includes("Connecting") || text.includes("reaching its server")) return false;
          return true;
        }""",
        timeout=20000,
    )
    started = time.time()
    while time.time() - started < 90:
        place = _place(other)
        if place == "signin":
            _click(other, '[data-action="sign-in"]')
            other.wait_for_timeout(400)
            continue
        if place == "terms":
            count = other.locator('[data-action="terms-tick"]').count()
            for index in range(count):
                _click(other, f'[data-action="terms-tick"][data-i="{index}"]')
            _click(other, '[data-action="terms-continue"]')
            continue
        if place == "vault":
            _click(other, '[data-action="vault-sign"]')
            continue
        if place == "lock":
            _unlock_only(other)
            other.wait_for_function(
                """() => !!(document.querySelector(".setup-layout") || (document.querySelector('a[data-nav="papers"]') && !document.querySelector(".gate")))""",
                timeout=60000,
            )
            return _place(other)
        if place == "setup":
            return "setup"
        if place == "desk":
            return "desk"
        other.wait_for_timeout(300)
    return _place(other)


def test_a_set_up_company_opens_on_the_desk(monkeypatch, tmp_path):
    """After a paper is saved, a new tab unlocks onto the desk, not Setup."""
    account = Account.create()
    servers, origin = boot(
        monkeypatch,
        tmp_path,
        extra={"BETTY_MODE": "self-hosted", "OWNER_WALLET": account.address},
    )
    try:
        wait_up(origin)
        with playwright() as play:
            browser, context, page = open_browser(play, choice={"answer": "yes"})
            try:
                prepare(page, account)
                _company_desk(page, origin)
                _save_paper(page, tmp_path)
                place = _second_tab(context, origin, account)
                assert place == "desk", place
                other = context.pages[-1]
                other.locator('aside a[data-nav="papers"]').click()
                row = other.locator("li.stack", has_text="Shop lease")
                row.first.wait_for(timeout=20000)
                assert row.count() == 1
            finally:
                browser.close()
    finally:
        stop(servers)
