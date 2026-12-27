"""A bill is read from the Bills page, with a stand-in for the model, and then confirmed."""

import html
import importlib
import importlib.util
import json
import re
import shutil
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HARNESS = Path(__file__).with_name("test_duplicate_page.py")
FORM = Path(__file__).with_name("test_form_keep_page.py")
PLAYWRIGHT = Path("/tmp/ab-venv/lib/python3.14/site-packages/playwright/__init__.py")  # noqa: S108  this path is the named scratch file for this check
VENDOR = "Harbor Salt"
PHONE = "(312) 555-0148"
_KEYS = ("vendor", "invoice", "date", "due", "amount", "date_line", "due_line")


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _sheet(lines):
    body = "".join(f"<p>{html.escape(line)}</p>" for line in lines)
    return (
        "<style>body{font:32px/1.4 Arial,sans-serif;margin:48px;background:#fff;color:#000}</style>"
        + body
    )


def _user_text(messages):
    parts = []
    for row in messages or []:
        if isinstance(row, dict) and row.get("role") == "user":
            parts.append(str(row.get("content") or ""))
    return "\n".join(parts)


def _fields(text):
    invoice = ""
    for token in ("HS-1001", "HS2202", "HS-7701"):
        if token in text:
            invoice = token
            break
    date_m = re.search(r"Date\s+\d{4}-\d{2}-\d{2}", text)
    due_m = re.search(r"Due\s+\d{4}-\d{2}-\d{2}", text)
    amount_m = re.search(r"Amount\s+\$?\s*(\d+\.\d{2})", text)
    blank = {key: "" for key in _KEYS}
    if VENDOR not in text or not invoice or not date_m or not due_m or not amount_m:
        return blank
    date_line = date_m.group(0)
    due_line = due_m.group(0)
    return {
        "vendor": VENDOR,
        "invoice": invoice,
        "date": date_line.split()[-1],
        "due": due_line.split()[-1],
        "amount": amount_m.group(1),
        "date_line": date_line,
        "due_line": due_line,
    }


class _StandIn:
    def __init__(self, gate):
        self.gate = gate

    def chat(self, job, messages, max_tokens=256, require_json=True):
        text = _user_text(messages)
        if "REFUSE-READ" in text:
            return {"content": "nope", "job_id": "chatcmpl-refuse"}
        if "HOLD-READ" in text:
            self.gate.wait(90)
        return {"content": json.dumps(_fields(text)), "job_id": "chatcmpl-read"}


def _choose(page, files):
    page.locator("label.btn", has_text="Choose files").locator('input[type="file"]').set_input_files(files)


def _file(name, mime, data):
    return {"name": name, "mimeType": mime, "buffer": data}


def _bills(page, harness):
    page.evaluate("location.hash = '#/bills'")
    page.locator("label.btn", has_text="Choose files").wait_for(timeout=30000)


def _open_draft(page, name):
    row = page.locator(".drafts-to-check li", has_text=name)
    row.locator("a", has_text="Check").click()
    page.locator('input[name="invoice_number"]').wait_for(timeout=30000)


def _value(page, name):
    return page.locator(f'input[name="{name}"]').input_value()


def test_a_chosen_file_is_read_and_the_bill_can_be_confirmed(monkeypatch, tmp_path):
    if not shutil.which("google-chrome") and not PLAYWRIGHT.is_file():
        pytest.skip("not run: no browser in the test env")
    harness = _load(HARNESS, "ab_bill_read_harness")
    form = _load(FORM, "ab_bill_read_form")
    person = harness._person()
    gate = threading.Event()
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BETTY_MODE", "demo")
    monkeypatch.setenv("BETTY_AI", "live")
    monkeypatch.setenv("DEMO_PUBLIC", "1")
    monkeypatch.setenv("DEMO_ASK_PER_WALLET_PER_DAY", "40")
    monkeypatch.setenv("AB_NO_THREADS", "1")
    monkeypatch.setenv("SESSION_SECRET", __import__("secrets").token_hex(16))
    monkeypatch.setenv("LIGHTCHAIN_API_KEY", "test-key")
    monkeypatch.delenv("OWNER_WALLET", raising=False)
    import server
    from playwright.sync_api import sync_playwright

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
            browser = form._launch(play)
            try:
                maker = browser.new_page(viewport={"width": 900, "height": 1200}, device_scale_factor=2)
                maker.set_content(_sheet([
                    f"{VENDOR}.", "Invoice HS-1001.", "Date 2026-03-02.", "Due 2026-03-30.", "Amount $48.20",
                ]))
                bill_pdf = maker.pdf(format="Letter")
                maker.set_content(_sheet([
                    f"{VENDOR}.", "Invoice HS2202.", "Date 2026-04-02.", "Due 2026-04-16.", "Amount $19.40",
                ]))
                bill_png = maker.screenshot(type="png")
                maker.set_content(_sheet([
                    f"{VENDOR}.", "Invoice HS-7701.", "Date 2026-05-04.", "Due 2026-05-20.", "Amount $33.00", "HOLD-READ",
                ]))
                hold_pdf = maker.pdf(format="Letter")
                maker.close()
                context = browser.new_context(viewport={"width": 1280, "height": 900}, service_workers="block")
                page = context.new_page()
                harness._settle(page, person["account"])
                harness._open(page, origin, person)
                harness._add_vendor(page, VENDOR, PHONE)
                _bills(page, harness)
                assert page.locator("text=Choose files").count() >= 1

                _choose(page, [_file("bill-one.pdf", "application/pdf", bill_pdf)])
                page.locator(".drafts-to-check li", has_text="bill-one.pdf").filter(has_text="$48.20").wait_for(timeout=90000)
                _open_draft(page, "bill-one.pdf")
                assert _value(page, "invoice_number") == "HS-1001"
                assert _value(page, "due_date") == "2026-03-30"
                assert "48.20" in _value(page, "amount")
                page.locator('[data-action="confirm-draft"]').click()
                page.locator('.modal input[name="pin"]').wait_for(timeout=20000)
                page.locator('.modal input[name="pin"]').fill(person["pay"])
                page.locator('[data-action="submit-pin"]').click()
                page.locator(".modal-back").wait_for(state="hidden", timeout=30000)
                _bills(page, harness)
                row = page.locator("#app table.cards tbody tr", has_text="HS-1001")
                row.wait_for(timeout=30000)
                listed = row.inner_text()
                assert "Draft" not in listed
                assert "$48.20" in listed
                assert page.locator(".drafts-to-check", has_text="bill-one.pdf").count() == 0

                _choose(page, [_file("bill-picture.png", "image/png", bill_png)])
                page.locator(".drafts-to-check li", has_text="bill-picture.png").filter(has_text="$19.40").wait_for(timeout=120000)
                _open_draft(page, "bill-picture.png")
                assert _value(page, "invoice_number") == "HS2202"
                _bills(page, harness)

                _choose(page, [_file("morning-note.txt", "text/plain", b"Please file this note with the morning papers.\n")])
                page.locator('[data-action="intake-drawer"]', has_text="Send to a drawer").wait_for(timeout=30000)
                assert page.locator("text=morning-note.txt").count() >= 1

                _choose(page, [
                    _file("dock-note.txt", "text/plain", b"The side door stays shut after dusk.\n"),
                    _file("loft-note.txt", "text/plain", b"Leave the loft key on the hook.\n"),
                ])
                page.locator("text=dock-note.txt").wait_for(timeout=30000)
                page.locator("text=loft-note.txt").wait_for(timeout=30000)
                # The file name is on the draft while it still says Reading. The drawer button comes when that read settles.
                page.locator('[data-action="intake-drawer"]').nth(2).wait_for(timeout=30000)
                assert page.locator('[data-action="intake-drawer"]').count() >= 3

                _choose(page, [_file("refuse-note.txt", "text/plain", b"REFUSE-READ\n")])
                page.locator("text=The paper could not be read.").wait_for(timeout=30000)
                page.locator("text=Read it again").wait_for(timeout=30000)
                _bills(page, harness)

                _choose(page, [_file("hold-bill.pdf", "application/pdf", hold_pdf)])
                page.locator(".drafts-to-check li", has_text="hold-bill.pdf").filter(has_text="Reading").wait_for(timeout=30000)
                harness._reload(page, person)
                _bills(page, harness)
                page.locator(".drafts-to-check li", has_text="hold-bill.pdf").filter(has_text="Reading").wait_for(timeout=45000)
                gate.set()
                page.locator(".drafts-to-check li", has_text="hold-bill.pdf").filter(has_text="$33.00").wait_for(timeout=90000)
                _open_draft(page, "hold-bill.pdf")
                assert _value(page, "invoice_number") == "HS-7701"
                assert _value(page, "due_date") == "2026-05-20"
            finally:
                gate.set()
                browser.close()
    finally:
        gate.set()
        running.should_exit = True
