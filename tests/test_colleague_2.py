"""A file stays on its own form, compressed and locked PDFs, and a sealed half-typed bill."""

import json
import re
import zlib
from io import BytesIO

from tests.real_life_kit import boot, open_browser, playwright, prepare, sign_in, stop, unlock, wait_up
from tests.test_colleague_files import JPEG

LOCKED = "This PDF has a password. Save a copy without the password, then add that."
INVOICE = "W2-SEAL"
NOTE = "quay seven"
AMOUNT = "7.25"


def compressed_page_pdf() -> bytes:
    """One page dictionary, kept inside a compressed object stream."""
    page = b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] >>"
    raw = b"3 0 " + page
    packed = zlib.compress(raw)
    body = (
        b"<< /Type /ObjStm /N 1 /First 4 /Filter /FlateDecode /Length "
        + str(len(packed)).encode()
        + b" >>\nstream\n" + packed + b"\nendstream"
    )
    objects = {
        1: b"<< /Type /Catalog /Pages 2 0 R >>",
        2: b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        4: body,
    }
    out = bytearray(b"%PDF-1.5\n")
    offsets = {}
    for number in (1, 2, 4):
        offsets[number] = len(out)
        out += f"{number} 0 obj\n".encode() + objects[number] + b"\nendobj\n"
    xref_at = len(out)

    def entry(kind, left, right):
        return bytes([kind]) + int(left).to_bytes(2, "big") + int(right).to_bytes(2, "big")

    rows = b"".join([
        entry(0, 0, 65535),
        entry(1, offsets[1], 0),
        entry(1, offsets[2], 0),
        entry(2, 4, 0),
        entry(1, offsets[4], 0),
        entry(1, xref_at, 0),
    ])
    xref = zlib.compress(rows)
    xref_obj = (
        b"<< /Type /XRef /Size 6 /W [1 2 2] /Index [0 6] /Root 1 0 R "
        b"/Filter /FlateDecode /Length " + str(len(xref)).encode()
        + b" >>\nstream\n" + xref + b"\nendstream"
    )
    out += b"5 0 obj\n" + xref_obj + b"\nendobj\n"
    out += f"startxref\n{xref_at}\n%%EOF\n".encode()
    return bytes(out)


def locked_pdf() -> bytes:
    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.encrypt("locked-copy")
    buf = BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _skip_tour(page):
    skip = page.locator('[data-action="tour-skip"]')
    if skip.count() and skip.first.is_visible():
        skip.first.click()
        page.locator(".tour-tip").wait_for(state="hidden", timeout=10000)


def _hash(page, route):
    page.evaluate("(route) => { location.hash = route; }", route)


def _stored_text(page) -> str:
    return page.evaluate(
        """() => {
          const parts = [];
          for (const store of [localStorage, sessionStorage]) {
            for (let index = 0; index < store.length; index += 1) {
              parts.push(store.getItem(store.key(index)) || "");
            }
          }
          return parts.join("\\n");
        }"""
    )


def _wait_sealed(page):
    page.wait_for_function(
        """() => {
          try {
            const saved = JSON.parse(localStorage.getItem("ab.halfBill") || "null");
            return !!(saved && saved.ciphertext && saved.iv && saved.business && saved.person);
          } catch (error) {
            return false;
          }
        }""",
        timeout=10000,
    )


def _type_half(page):
    _hash(page, "#/bill/new")
    page.locator('input[name="invoice_number"]').first.wait_for(timeout=20000)
    page.locator('input[name="invoice_number"]').fill(INVOICE)
    page.locator('input[name="amount"]').fill(AMOUNT)
    page.locator('textarea[name="notes"]').fill(NOTE)
    _wait_sealed(page)


def _save_plain_bill(page):
    _hash(page, "#/bill/new")
    page.locator('input[name="invoice_number"]').first.wait_for(timeout=20000)
    page.locator('select[name="vendor_id"]').select_option("v-dairy")
    page.locator('input[name="invoice_number"]').fill("W2-KEEP")
    page.locator('input[name="invoice_date"]').fill("2026-12-16")
    page.locator('input[name="date_received"]').fill("2026-12-16")
    page.locator('input[name="amount"]').fill("9.00")
    page.locator('input[name="due_date"]').fill("2026-12-20")
    page.locator('[data-action="save-bill"]').click()
    page.wait_for_function(
        "() => (location.hash || '').startsWith('#/bill/') && !(location.hash || '').endsWith('/new')",
        timeout=20000,
    )
    return page.evaluate("() => location.hash || ''")


def _file_stays(page, folder):
    saved = _save_plain_bill(page)
    _hash(page, "#/bill/new")
    page.locator('input[name="file"]').first.wait_for(timeout=20000)
    path = folder / "w2-stray.jpg"
    path.write_bytes(JPEG)
    page.locator('input[name="file"]').set_input_files(str(path))
    page.locator("[data-bill-file]", has_text="File: w2-stray.jpg").first.wait_for(timeout=15000)
    page.locator('aside a[data-nav="bills"]').click()
    page.locator(".topbar h1", has_text="Bills").first.wait_for(timeout=20000)
    _hash(page, saved)
    page.locator('[data-action="edit-bill"]').first.wait_for(timeout=20000)
    page.locator('[data-action="edit-bill"]').first.click()
    page.locator('textarea[name="notes"]').fill("kept clean")
    page.locator('[data-action="save-bill"]').click()
    page.get_by_text("kept clean", exact=False).first.wait_for(timeout=20000)
    assert "w2-stray.jpg" not in page.locator("body").inner_text()


def _pdfs(page, folder):
    packed = compressed_page_pdf()
    assert re.search(br"/Type\s*/Page(?!s)", packed) is None
    _hash(page, "#/bill/new")
    page.locator('input[name="file"]').first.wait_for(timeout=20000)
    path = folder / "packed.pdf"
    path.write_bytes(packed)
    page.locator('input[name="file"]').set_input_files(str(path))
    page.locator("[data-bill-file]", has_text="File: packed.pdf").first.wait_for(timeout=20000)
    locked = folder / "locked.pdf"
    locked.write_bytes(locked_pdf())
    page.locator('input[name="file"]').set_input_files(str(locked))
    page.locator("[data-bill-file]", has_text=LOCKED).first.wait_for(timeout=20000)


def _half(page, context, origin):
    _type_half(page)
    stored = _stored_text(page)
    assert INVOICE not in stored
    assert NOTE not in stored
    assert AMOUNT not in stored
    page.reload(wait_until="domcontentloaded")
    page.locator('input[name="login_pin"], input[name="invoice_number"], aside a[data-nav="bills"]').first.wait_for(timeout=30000)
    if page.locator('input[name="login_pin"]').count() and page.locator('input[name="login_pin"]').first.is_visible():
        unlock(page)
    _hash(page, "#/bill/new")
    box = page.locator('input[name="invoice_number"]')
    box.first.wait_for(state="visible", timeout=20000)
    assert box.first.input_value() == INVOICE
    assert page.locator('textarea[name="notes"]').first.input_value() == NOTE
    copied = page.evaluate(
        """() => {
          const raw = localStorage.getItem("ab.halfBill");
          return raw ? { "ab.halfBill": raw } : {};
        }"""
    )
    browser = context.browser
    other = browser.new_context(viewport={"width": 1366, "height": 768})
    other.add_init_script(
        "const saved = " + json.dumps(copied)
        + "; for (const [key, value] of Object.entries(saved)) localStorage.setItem(key, value);"
    )
    person = other.new_page()
    person.on("dialog", lambda dialog: dialog.dismiss())
    try:
        prepare(person)
        sign_in(person, origin)
        _skip_tour(person)
        _hash(person, "#/bill/new")
        field = person.locator('input[name="invoice_number"]')
        field.first.wait_for(state="visible", timeout=20000)
        assert field.first.input_value() != INVOICE
        assert NOTE not in person.locator("body").inner_text()
    finally:
        other.close()
    page.bring_to_front()
    _hash(page, "#/bill/new")
    page.locator('[data-action="half-bill-clear"]').click()
    page.wait_for_function("() => !localStorage.getItem('ab.halfBill')", timeout=10000)
    assert page.locator('input[name="invoice_number"]').input_value() == ""
    _type_half(page)
    page.locator('[data-action="toggle-account"]').click()
    page.locator('.account-pop [data-action="log-off"]').click()
    page.locator('[data-action="sign-in"]').first.wait_for(timeout=20000)
    assert page.evaluate("() => localStorage.getItem('ab.halfBill')") in (None, "")
    assert INVOICE not in _stored_text(page)
    assert NOTE not in _stored_text(page)


def test_four_faults_through_the_page(monkeypatch, tmp_path):
    servers, origin = boot(monkeypatch, tmp_path)
    wait_up(origin)
    play = playwright().start()
    choice = {"answer": "yes"}
    browser, context, page = open_browser(play, choice=choice)
    try:
        prepare(page)
        sign_in(page, origin)
        page.locator('aside a[data-nav="bills"]').first.wait_for(state="visible", timeout=20000)
        _skip_tour(page)
        _file_stays(page, tmp_path)
        _pdfs(page, tmp_path)
        _half(page, context, origin)
    finally:
        browser.close()
        play.stop()
        stop(servers)
