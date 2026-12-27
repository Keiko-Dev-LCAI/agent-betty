"""An auto-approve rule asks for the payment PIN, and says why when it does not approve."""

import subprocess
from pathlib import Path

from eth_account import Account

import pytest

from tests.real_life_kit import (
    boot,
    confirm_payment_pin,
    go,
    open_browser,
    playwright,
    prepare,
    sign_in,
    stop,
    wait_up,
)

WRONG_PIN = "918273"
VENDOR = "Harborline Flour Mills"
DUE = "2027-01-20"
WHEN = "2026-12-26"


def _main(page) -> str:
    box = page.locator(".main")
    if box.count():
        return box.first.inner_text()
    return page.locator("body").inner_text()


def _pin_text(page) -> str:
    form = page.locator('form[data-window="pin"]')
    form.wait_for(state="visible", timeout=20000)
    return form.inner_text()


def _enter(page):
    confirm_payment_pin(page)
    page.locator('form[data-window="pin"]').wait_for(state="hidden", timeout=20000)


def _enter_until(page, amount):
    """The first PIN stays on screen until the next one replaces it."""
    confirm_payment_pin(page)
    page.wait_for_function(
        """(amount) => {
          const form = document.querySelector('form[data-window="pin"]');
          if (!form) return false;
          const text = form.innerText || "";
          return text.includes(amount) && text.includes("within");
        }""",
        arg=amount,
        timeout=20000,
    )


def _save_fields(page, invoice, amount, repeats=False):
    go(page, "#/bill/new")
    page.locator('input[name="invoice_number"]').first.wait_for(state="visible", timeout=20000)
    page.locator('select[name="vendor_id"]').select_option(label=VENDOR)
    page.locator('input[name="invoice_number"]').fill(invoice)
    page.locator('input[name="amount"]').fill(amount)
    page.locator('input[name="invoice_date"]').fill(WHEN)
    received = page.locator('input[name="date_received"]')
    if received.count() and not received.input_value():
        received.fill(WHEN)
    page.locator('input[name="due_date"]').fill(DUE)
    if repeats:
        page.locator('input[name="repeats"]').check()
        page.locator('input[name="auto_max"]').fill("80.00")
    page.locator('[data-action="save-bill"]').click()


def _expect_ask(page, amount):
    text = _pin_text(page)
    assert VENDOR in text, text
    assert amount in text, text
    assert "$80.00" in text, text
    assert "within the $80.00 limit" in text, text
    return text


def _expect_note(page, invoice, *bits):
    page.locator("[data-rule-note]").wait_for(state="visible", timeout=20000)
    text = page.locator("[data-rule-note]").inner_text()
    assert "still needs approval" in text, text
    for bit in bits:
        assert bit in text, text
    main = _main(page)
    assert invoice in main, main
    assert "Unpaid" in main, main
    return text


def _expect_approved(page, invoice, amount):
    page.wait_for_function(
        """([invoice, amount]) => {
          const text = (document.querySelector(".main") || document.body).innerText || "";
          return text.includes(invoice) && text.includes(amount) && text.includes("Approved");
        }""",
        arg=[invoice, amount],
        timeout=20000,
    )


def _offer(page, target, photo, invoice, amount):
    go(page, "#/bills")
    selector = 'input[data-action="intake-files"][accept="image/*"]' if photo else 'input[data-action="intake-files"]:not([accept])'
    box = page.locator(selector)
    box.first.wait_for(state="attached", timeout=20000)
    name = Path(target).name
    box.first.set_input_files(str(target))
    try:
        box.first.dispatch_event("change")
    except Exception:
        pass
    page.wait_for_function(
        """(name) => {
          const items = [...document.querySelectorAll(".drafts-to-check li")];
          const row = items.find((li) => (li.innerText || "").toLowerCase().includes(String(name).toLowerCase()));
          if (!row) return false;
          return !row.innerText.includes("Reading");
        }""",
        arg=name,
        timeout=90000,
    )
    draft = page.locator(".drafts-to-check li", has_text=name)
    draft.first.locator("a", has_text="Check").click()
    page.locator('input[name="invoice_number"]').wait_for(timeout=20000)
    page.locator('select[name="vendor_id"]').select_option(label=VENDOR)
    page.locator('input[name="invoice_number"]').fill(invoice)
    page.locator('input[name="amount"]').fill(amount)
    page.locator('input[name="invoice_date"]').fill(WHEN)
    received = page.locator('input[name="date_received"]')
    if received.count() and not received.input_value():
        received.fill(WHEN)
    page.locator('input[name="due_date"]').fill(DUE)
    page.locator('[data-action="confirm-draft"]').click()
    shown = amount if str(amount).startswith("$") else f"${amount}"
    _enter_until(page, shown)


def _picture(path: Path):
    script = (
        "from PIL import Image, ImageDraw, ImageFont\n"
        "import sys\n"
        "image = Image.new('RGB', (1200, 400), 'white')\n"
        "draw = ImageDraw.Draw(image)\n"
        "font = ImageFont.truetype('/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf', 42)\n"
        "draw.text((48, 48), 'Harborline Flour Mills', fill='black', font=font)\n"
        "draw.text((48, 140), 'Invoice RL-3001', fill='black', font=font)\n"
        "draw.text((48, 230), 'Total $19.75', fill='black', font=font)\n"
        "image.save(sys.argv[1], 'PNG')\n"
    )
    done = subprocess.run(["python3", "-c", script, str(path)], capture_output=True, text=True)
    if done.returncode != 0:
        raise RuntimeError(done.stderr[-300:])


@pytest.fixture()
def desk(monkeypatch, tmp_path):
    servers, origin = boot(monkeypatch, tmp_path)
    wait_up(origin)
    choice = {"answer": "yes"}
    with playwright() as play:
        browser, context, page = open_browser(play, choice=choice)
        try:
            prepare(page)
            sign_in(page, origin)
            yield page, context, tmp_path
        finally:
            browser.close()
            stop(servers)


def test_rule_asks_on_four_bills_and_says_why(desk):
    page, context, tmp_path = desk
    go(page, "#/vendor/v-harbor")
    page.locator('input[name="auto_max"]').first.wait_for(state="visible", timeout=20000)
    page.locator('input[name="auto_max"]').first.fill("80.00")
    page.locator('[data-action="save-auto"]').click()
    _enter(page)

    _save_fields(page, "RL-1201", "12.00")
    _expect_ask(page, "$12.00")
    _enter(page)
    _expect_approved(page, "RL-1201", "$12.00")

    _save_fields(page, "RL-9001", "90.00")
    _expect_note(page, "RL-9001", VENDOR, "$90.00", "$80.00", "over")

    _save_fields(page, "RL-1101", "11.00")
    _expect_ask(page, "$11.00")
    page.locator('[data-action="cancel-pin"]').click()
    _expect_note(page, "RL-1101", "payment PIN was not entered", "$11.00", "$80.00")

    _save_fields(page, "RL-1501", "15.00", repeats=True)
    _enter(page)
    page.locator('form[data-window="pin"]').wait_for(state="hidden", timeout=20000)
    _expect_approved(page, "RL-1501", "$15.00")

    maker = context.new_page()
    maker.set_content("<p>Harborline Flour Mills. Invoice RL-2901. Total $22.40</p>")
    pdf = tmp_path / "rl-2901.pdf"
    pdf.write_bytes(maker.pdf())
    maker.close()
    _offer(page, pdf, False, "RL-2901", "22.40")
    _expect_ask(page, "$22.40")
    _enter(page)
    _expect_approved(page, "RL-2901", "$22.40")

    picture = tmp_path / "rl-3001.png"
    _picture(picture)
    _offer(page, picture, True, "RL-3001", "19.75")
    _expect_ask(page, "$19.75")
    _enter(page)
    _expect_approved(page, "RL-3001", "$19.75")

    _save_fields(page, "RL-1301", "13.00")
    _expect_ask(page, "$13.00")
    page.locator('form[data-window="pin"] input[name="pin"]').fill(WRONG_PIN)
    page.locator('[data-action="submit-pin"]').click()
    _expect_note(page, "RL-1301", "Wrong payment PIN", VENDOR, "$13.00", "$80.00")


def test_a_bookkeeper_is_not_asked_for_a_pin(desk):
    page, _context, _tmp = desk
    go(page, "#/vendor/v-harbor")
    page.locator('input[name="auto_max"]').first.wait_for(state="visible", timeout=20000)
    page.locator('input[name="auto_max"]').first.fill("80.00")
    page.locator('[data-action="save-auto"]').click()
    _enter(page)

    page.locator('aside a[data-nav="team"]').click()
    keeper = Account.create().address
    page.locator('input[name="wallet"]').first.fill(keeper)
    page.locator('[data-action="invite"]').click()
    _enter(page)
    tail = keeper[-4:]
    page.locator("table.cards tbody tr", has_text=tail).first.wait_for(timeout=20000)
    form = page.locator("form", has_text=tail).first
    form.locator('select[name="starting"]').select_option("bookkeeper")
    form.locator('[data-action="switch-save"]').click()
    _enter(page)
    form = page.locator("form", has_text=tail).first
    form.locator('[data-action="see-as"]').click()
    page.locator("[data-see-as]").wait_for(timeout=20000)

    _save_fields(page, "RL-1601", "16.00")
    page.locator("[data-rule-note]").wait_for(state="visible", timeout=20000)
    assert page.locator('form[data-window="pin"]').count() == 0
    text = page.locator("[data-rule-note]").inner_text()
    assert text.startswith("This bill still needs approval by"), text
    assert "the Owner" in text, text
    assert "within the $80.00 limit" in text, text
    assert "$16.00" in text, text
    main = _main(page)
    assert "Added by" in main, main
    assert "Approved" not in main, main
