"""The invited colleague, the next morning, bill files, a bank spreadsheet, and a half-typed bill."""

import importlib
import importlib.util
import json
import shutil
import subprocess
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HARNESS = Path(__file__).with_name("test_duplicate_page.py")
XLSX_LIB = ROOT / "static" / "vendor" / "xlsx.full.min.js"
CHROME = shutil.which("google-chrome")
PLAYWRIGHT = Path("/tmp/ab-venv/lib/python3.14/site-packages/playwright/__init__.py")
JPEG = bytes.fromhex(
    "ffd8ffe000104a46494600010100000100010000ffdb004300080606070605080707070909080a0c140d0c0b0b0c1912130f141d1a1f1e1d1a1c1c20242e2720222c231c1c2837292c30313434341f27393d38323c2e333432ffc0000b080001000101011100ffc4001f0000010501010101010100000000000000000102030405060708090a0bffc400b5100002010303020403050504040000017d01020300041105122131410613516107227114328191a1082342b1c11552d1f02433627282090a161718191a25262728292a3435363738393a434445464748494a535455565758595a636465666768696a737475767778797a838485868788898a92939495969798999aa2a3a4a5a6a7a8a9aab2b3b4b5b6b7b8b9bac2c3c4c5c6c7c8c9cad3d4d5d6d7d8d9dae2e3e4e5e6e7e8e9eaf2f3f4f5f6f7f8f9faffda00080001000100003f00fbffd9"
)


def _load():
    spec = importlib.util.spec_from_file_location("ab_colleague_harness", HARNESS)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _launch(play):
    args = ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
    try:
        return play.chromium.launch(channel="chrome", headless=True, args=args)
    except Exception:
        return play.chromium.launch(headless=True, args=args)


def _pdf(pages: int) -> bytes:
    kids = " ".join(f"{index + 3} 0 R" for index in range(pages))
    chunks = [
        "1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n",
        f"2 0 obj<< /Type /Pages /Kids [{kids}] /Count {pages} >>endobj\n",
    ]
    for index in range(pages):
        chunks.append(
            f"{index + 3} 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] >>endobj\n"
        )
    return ("%PDF-1.4\n" + "".join(chunks) + "trailer<< /Root 1 0 R >>\n%%EOF\n").encode("latin1")


def _write(folder: Path, name: str, data: bytes) -> str:
    path = folder / name
    path.write_bytes(data)
    return str(path)


def _xlsx(folder: Path, name: str, rows) -> str:
    node = shutil.which("node")
    if not node:
        raise AssertionError("the spreadsheet writer is not on this machine")
    out = folder / name
    script = r"""
import { createRequire } from "module";
import { writeFileSync } from "node:fs";
const require = createRequire(import.meta.url);
const XLSX = require(process.env.XLSX_LIB);
const book = XLSX.utils.book_new();
XLSX.utils.book_append_sheet(book, XLSX.utils.aoa_to_sheet(JSON.parse(process.env.XLSX_ROWS)), "Sheet1");
writeFileSync(process.env.XLSX_OUT, XLSX.write(book, { type: "buffer", bookType: "xlsx" }));
"""
    ran = subprocess.run(
        [node, "--input-type=module", "--eval", script],
        cwd=folder,
        capture_output=True,
        text=True,
        check=False,
        env={
            "XLSX_LIB": str(XLSX_LIB),
            "XLSX_ROWS": json.dumps(rows),
            "XLSX_OUT": str(out),
            "PATH": "/usr/bin:/bin",
        },
    )
    if ran.returncode != 0 or not out.is_file():
        raise AssertionError("the spreadsheet was not written")
    return str(out)


def _invite(page, harness, owner, address: str):
    page.evaluate("location.hash = '#/team'")
    page.locator('input[name="wallet"]').first.wait_for(timeout=30000)
    form = page.locator("form").filter(has=page.locator('[data-action="invite"]'))
    form.locator('input[name="wallet"]').fill(address)
    form.locator('[data-action="invite"]').click()
    harness._type_pin(page, owner["pay"], '[data-action="submit-pin"]', '.modal input[name="pin"]')
    page.locator(".modal-back").wait_for(state="hidden", timeout=30000)


def _notice(page, harness):
    page.bring_to_front()
    try:
        page.wait_for_function(
            """() => {
              const hash = location.hash || "";
              if (hash.indexOf("#/bills") !== 0) return false;
              const note = document.querySelector("[data-share-note]");
              const sheet = [...document.querySelectorAll("h2")].some((node) => (node.textContent || "").includes("Share access with the new approver."));
              return !!(note || sheet);
            }""",
            timeout=40000,
        )
    except Exception:
        raise AssertionError("the owner was not told that someone is waiting " + harness._snap(page)) from None
    note = page.locator("[data-share-note]")
    if note.count():
        text = note.first.inner_text()
        assert "Share access" in text or "waiting" in text.lower()


def _lock_notice(page, harness, owner, origin):
    page.goto(origin + "/", wait_until="domcontentloaded")
    try:
        page.locator("[data-lock-share]").wait_for(timeout=30000)
    except Exception:
        raise AssertionError("the lock screen did not say someone is waiting " + harness._snap(page)) from None
    assert "Share access" in page.locator("[data-lock-share]").inner_text()
    harness._type_pin(page, owner["login"], '[data-action="unlock"]', 'input[name="login_pin"]')


def _share(page, harness, owner):
    deadline = time.time() + 45
    while time.time() < deadline:
        title = page.locator("h2", has_text="Share access with the new approver.")
        if title.count() and title.first.is_visible():
            harness._type_pin(page, owner["pay"], '[data-action="submit-pin"]', '.modal input[name="pin"]')
            title.first.wait_for(state="hidden", timeout=30000)
            return
        button = page.locator('[data-action="share-now"]')
        if button.count() and button.first.is_visible():
            button.first.click()
            page.wait_for_timeout(400)
            continue
        page.wait_for_timeout(300)
    raise AssertionError("the owner was not asked to share access " + harness._snap(page))


def _skip_tour(page):
    button = page.locator('[data-action="tour-skip"]')
    if button.count() and button.first.is_visible():
        button.first.click()
        page.wait_for_timeout(300)


def _colleague_desk(page, harness, person):
    """The waiting page moves on by itself. Check again is never pressed."""
    continued = False
    deadline = time.time() + 45
    while time.time() < deadline:
        if page.locator('[data-action="reload-me"]').count() and page.locator("h1", has_text="Waiting for the Owner").count():
            page.wait_for_timeout(400)
            continue
        _skip_tour(page)
        kind = harness._screen(page)
        if kind in {"desk", "morning"}:
            assert page.locator('[data-action="reload-me"]').count() == 0 or not page.locator("h1", has_text="Waiting for the Owner").count()
            return
        if kind == "lock":
            harness._type_pin(page, person["login"], '[data-action="unlock"]', 'input[name="login_pin"]')
            continue
        card = page.locator("h1", has_text="You're an Approver")
        if card.count() and card.first.is_visible() and not continued:
            page.locator('[data-action="setup-next"]').click()
            continued = True
            page.wait_for_timeout(600)
            continue
        page.wait_for_timeout(400)
    raise AssertionError("the colleague was still waiting " + harness._snap(page))


def _see(page, text, timeout=28000):
    page.bring_to_front()
    try:
        page.get_by_text(text, exact=False).first.wait_for(state="visible", timeout=timeout)
    except Exception:
        raise AssertionError("the other person's change was not on the page") from None


def _vendor_note(page, harness, person, note: str):
    page.evaluate("location.hash = '#/vendor/v-dairy'")
    page.locator('[data-action="edit-vendor"]').first.wait_for(timeout=20000)
    page.locator('[data-action="edit-vendor"]').first.click()
    form = page.locator("form").filter(has=page.locator('[data-action="save-vendor"]'))
    form.locator('textarea[name="notes"]').wait_for(timeout=15000)
    form.locator('textarea[name="notes"]').fill(note)
    form.locator('[data-action="save-vendor"]').click()
    deadline = time.time() + 20
    while time.time() < deadline:
        pin = page.locator('[data-action="submit-pin"]')
        if pin.count() and pin.first.is_visible():
            harness._type_pin(page, person["pay"], '[data-action="submit-pin"]', '.modal input[name="pin"]')
        shown = page.locator("[data-vendor-notes]", has_text=note)
        if shown.count() and shown.first.is_visible():
            return
        page.wait_for_timeout(300)
    raise AssertionError("the vendor note was not saved " + harness._snap(page))


def _bill(page, folder, invoice, amount, file_name, data, note):
    page.evaluate("location.hash = '#/bill/new'")
    page.locator('input[name="invoice_number"]').first.wait_for(timeout=20000)
    page.locator('select[name="vendor_id"]').select_option("v-dairy")
    page.locator('input[name="invoice_number"]').fill(invoice)
    page.locator('input[name="invoice_date"]').fill("2026-12-16")
    page.locator('input[name="date_received"]').fill("2026-12-16")
    page.locator('input[name="amount"]').fill(amount)
    page.locator('input[name="due_date"]').fill("2026-12-20")
    path = _write(folder, file_name, data)
    page.locator('input[name="file"]').set_input_files(path)
    page.locator("[data-bill-file]", has_text=note).first.wait_for(timeout=15000)
    page.locator('[data-action="save-bill"]').click()
    page.wait_for_function(
        "() => (location.hash || '').startsWith('#/bill/') && !(location.hash || '').endsWith('/new')",
        timeout=20000,
    )
    page.locator("[data-bill-file]").first.wait_for(timeout=15000)
    return page.locator("[data-bill-file]").first.inner_text()


def _reject(page, folder, name, data, sentence):
    page.evaluate("location.hash = '#/bill/new'")
    page.locator('input[name="file"]').first.wait_for(timeout=20000)
    page.locator('input[name="file"]').set_input_files(_write(folder, name, data))
    page.locator("[data-bill-file]", has_text=sentence).first.wait_for(timeout=15000)


def _zoom(page, width, height):
    page.set_viewport_size({"width": width, "height": height})
    page.evaluate("location.hash = '#/bill/new'")
    button = page.locator('[data-action="save-bill"]').first
    button.wait_for(timeout=15000)
    button.evaluate("el => el.scrollIntoView({ block: 'center', inline: 'nearest' })")
    page.wait_for_timeout(200)
    reached = page.evaluate(
        """(selector) => {
          const el = document.querySelector(selector);
          if (!el) return { ok: false, why: "missing" };
          const rect = el.getBoundingClientRect();
          const x = Math.min(window.innerWidth - 2, Math.max(2, rect.left + rect.width / 2));
          const y = Math.min(window.innerHeight - 2, Math.max(2, rect.top + rect.height / 2));
          const hit = document.elementFromPoint(x, y);
          const wide = Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) > window.innerWidth + 1;
          const onScreen = rect.bottom > 0 && rect.top < window.innerHeight && rect.width > 0;
          return { ok: onScreen && !wide && !!hit && (hit === el || el.contains(hit)), wide, onScreen };
        }""",
        '[data-action="save-bill"]',
    )
    assert reached["ok"], f"Save was not reachable at {width}x{height}"


def _half(context, page, harness, owner, origin):
    page.set_viewport_size({"width": 1366, "height": 768})
    page.evaluate("location.hash = '#/bill/new'")
    page.locator('input[name="invoice_number"]').first.wait_for(timeout=20000)
    page.locator('input[name="invoice_number"]').fill("CF-HALF")
    page.locator('input[name="amount"]').fill("12.50")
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
    stored = page.evaluate(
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
    assert "CF-HALF" not in stored
    assert "12.50" not in stored
    saved = page.evaluate(
        """() => {
          const out = {};
          for (let index = 0; index < sessionStorage.length; index += 1) {
            const key = sessionStorage.key(index);
            out[key] = sessionStorage.getItem(key);
          }
          return out;
        }"""
    )
    other = context.new_page()
    other.add_init_script(
        "const saved = "
        + json.dumps(saved)
        + "; for (const [key, value] of Object.entries(saved)) sessionStorage.setItem(key, value);"
    )
    other.goto(origin + "/#/bill/new", wait_until="domcontentloaded")
    deadline = time.time() + 45
    while time.time() < deadline:
        kind = harness._screen(other)
        box = other.locator('input[name="invoice_number"]')
        if box.count() and box.first.is_visible():
            break
        pin_box = other.locator('input[name="login_pin"]')
        if kind == "lock" and pin_box.count() and pin_box.first.is_visible():
            try:
                harness._type_pin(other, owner["login"], '[data-action="unlock"]', 'input[name="login_pin"]')
            except AssertionError:
                pass
            break
        other.wait_for_timeout(300)
    box = other.locator('input[name="invoice_number"]')
    try:
        box.first.wait_for(state="visible", timeout=40000)
    except Exception:
        raise AssertionError("the half-typed bill was not in the other tab " + harness._snap(other)) from None
    assert box.first.input_value() == "CF-HALF", harness._snap(other)
    assert other.locator('input[name="amount"]').first.input_value() == "12.50"
    other.close()


def _bank(page, harness, folder):
    page.evaluate("location.hash = '#/reconcile'")
    page.locator("#reconcile-file").wait_for(state="attached", timeout=20000)
    good = _xlsx(folder, "bank.xlsx", [
        ["Date", "Description", "Amount"],
        ["2026-12-20", "Northpier Dairy", "-12.00"],
    ])
    page.locator("#reconcile-file").set_input_files(good)
    try:
        page.get_by_text("Northpier Dairy", exact=False).first.wait_for(timeout=20000)
    except Exception:
        raise AssertionError("the spreadsheet was not read " + harness._snap(page)) from None
    body = page.locator("body").inner_text()
    assert "no bank rows" not in body.lower()
    assert "upload CSV or OFX" not in body
    bad = _xlsx(folder, "office.xlsx", [
        ["Color", "Size"],
        ["Blue", "Large"],
    ])
    page.locator("#reconcile-file").set_input_files(bad)
    try:
        page.locator(".error", has_text="missing").first.wait_for(timeout=20000)
    except Exception:
        raise AssertionError("the spreadsheet did not say what is missing " + harness._snap(page)) from None
    said = page.locator(".error").first.inner_text()
    assert "date" in said.lower()
    assert "amount" in said.lower()
    assert "no bank rows" not in said.lower()


def _next_morning():
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo

    zone = ZoneInfo("America/New_York")
    now = datetime.now(zone)
    morning = (now + timedelta(days=1)).replace(hour=8, minute=0, second=0, microsecond=0)
    # This walk signs in for 36 hours. Tomorrow at 8:00 is inside that, even early in the day.
    if morning <= now or morning - now > timedelta(hours=35):
        morning = now + timedelta(hours=8)
        if morning.date() == now.date():
            morning = (now + timedelta(days=1)).replace(hour=0, minute=10, second=0, microsecond=0)
        if morning - now > timedelta(hours=35):
            morning = now + timedelta(hours=35)
    if morning.date() == now.date():
        raise AssertionError("the next morning is outside this sign-in")
    return morning


def _morning(page, harness, owner, origin):
    import time_machine

    morning = _next_morning()
    day = f"{morning.strftime('%B')} {morning.day}"
    page.set_viewport_size({"width": 1366, "height": 768})
    page.set_default_navigation_timeout(20000)
    page.set_default_timeout(20000)
    # Tick stays on. A frozen clock makes the page's own waits never finish.
    # The jump stays inside the sign-in, so the lock is still there in the morning.
    traveller = time_machine.travel(morning, tick=True)
    traveller.start()
    try:
        page.goto(origin + "/", wait_until="domcontentloaded")
        try:
            page.locator('[data-action="unlock"]').first.wait_for(timeout=20000)
        except Exception:
            raise AssertionError("the morning lock did not open " + harness._snap(page)) from None
        page.clock.install(time=morning.isoformat(timespec="seconds"))
        clicked = page.evaluate(
            """(pin) => {
              const input = document.querySelector('input[name="login_pin"]');
              const button = document.querySelector('[data-action="unlock"]');
              if (!input || !button) return "missing";
              input.value = pin;
              input.dispatchEvent(new Event("input", { bubbles: true }));
              button.disabled = false;
              button.click();
              return "clicked";
            }""",
            owner["login"],
        )
        if clicked != "clicked":
            raise AssertionError("the morning lock did not open " + harness._snap(page))
        page.clock.fast_forward(5000)
        try:
            page.locator("h1.morning-hello").first.wait_for(timeout=20000)
        except Exception:
            raise AssertionError("the morning page did not open " + harness._snap(page)) from None
        text = page.locator(".morning-page").first.inner_text()
        assert day in text
        assert "Overdue" in text or "due soon" in text.lower()
        assert "Ready to pay" in text or "ND-1042" in text or "Needs review" in text or "Waiting" in text
        assert page.locator("h2", has_text="Share access with the new approver.").count() == 0
    finally:
        traveller.stop()


def test_colleague_and_files(monkeypatch, tmp_path):
    if not CHROME and not PLAYWRIGHT.is_file():
        pytest.skip("not run: no browser in the test env")
    harness = _load()
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BETTY_MODE", "demo")
    monkeypatch.setenv("BETTY_AI", "mock")
    monkeypatch.setenv("AB_NO_THREADS", "1")
    monkeypatch.setenv("SESSION_SECRET", __import__("secrets").token_hex(16))
    monkeypatch.setenv("LIGHTCHAIN_API_KEY", "")
    monkeypatch.setenv("SESSION_HOURS", "36")
    monkeypatch.delenv("OWNER_WALLET", raising=False)
    import server

    app = importlib.reload(server).app
    port = harness._port()
    origin = f"http://127.0.0.1:{port}"
    running = harness._serve(app, port)
    files = tmp_path / "files"
    files.mkdir()
    try:
        harness._wait_url(origin + "/api/health")
        from playwright.sync_api import sync_playwright

        with sync_playwright() as play:
            browser = _launch(play)
            try:
                owner = harness._person()
                colleague = harness._person()
                context = browser.new_context(viewport={"width": 1366, "height": 768}, service_workers="block")
                context.on("dialog", lambda dialog: dialog.accept())
                page = context.new_page()
                harness._settle(page, owner["account"])
                harness._open(page, origin, owner)
                _invite(page, harness, owner, colleague["account"].address)
                page.evaluate("location.hash = '#/bills'")
                page.locator('a[data-nav="bills"]').first.wait_for(timeout=20000)
                other = browser.new_context(viewport={"width": 1280, "height": 900}, service_workers="block")
                other.on("dialog", lambda dialog: dialog.accept())
                approver = other.new_page()
                harness._settle(approver, colleague["account"])
                harness._open(approver, origin, colleague, allow_join=True, want="wait")
                assert approver.locator("h1", has_text="Waiting for the Owner").count()
                _notice(page, harness)
                _lock_notice(page, harness, owner, origin)
                _share(page, harness, owner)
                _colleague_desk(approver, harness, colleague)
                _skip_tour(page)
                _skip_tour(approver)
                page.evaluate("location.hash = '#/vendor/v-dairy'")
                approver.evaluate("location.hash = '#/vendor/v-dairy'")
                page.locator("h2", has_text="Northpier Dairy Co-op").first.wait_for(timeout=20000)
                approver.locator("h2", has_text="Northpier Dairy Co-op").first.wait_for(timeout=20000)
                _vendor_note(page, harness, owner, "Dock note from the owner")
                _see(approver, "Dock note from the owner")
                assert approver.locator('[data-action="edit-vendor"]').count() == 0
                saved = _bill(page, files, "CF-4402", "18.00", "phone.jpg", JPEG, "File: phone.jpg")
                assert "phone.jpg" in saved
                assert page.locator("img.bill-file").count() == 1
                page.locator('[data-action="request-pay"]').click()
                page.get_by_text("Waiting approval", exact=False).first.wait_for(timeout=20000)
                approver.evaluate("location.hash = '#/approvals'")
                _see(approver, "$18.00")
                card = approver.locator("article.panel", has_text="$18.00")
                button = card.locator('[data-action="approve"]')
                button.wait_for(timeout=20000)
                if not button.is_enabled():
                    raise AssertionError("Approve stayed off " + harness._redact(card.first.inner_text()))
                button.click()
                harness._type_pin(approver, colleague["pay"], '[data-action="submit-pin"]', '.modal input[name="pin"]')
                _see(page, "Approved")
                scan = _bill(page, files, "CF-4410", "10.00", "scan.pdf", _pdf(10), "File: scan.pdf")
                assert "scan.pdf" in scan
                assert "10 pages" in scan
                _reject(page, files, "empty.jpg", b"", "This file is empty.")
                _reject(page, files, "notes.txt", b"not a bill", "Betty can't use that kind of file.")
                _bank(page, harness, files)
                _half(context, page, harness, owner, origin)
                _zoom(page, 911, 512)
                _zoom(page, 683, 384)
                _morning(page, harness, owner, origin)
            finally:
                browser.close()
    finally:
        running.should_exit = True
