"""Six situations for the five jobs that were not walked yet.

The ten jobs already walked stay in test_real_life_walk5.py and are not run here.
A bill and a bank suggestion go through the live stand-in. Nothing on the live page is paid.
"""

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import httpx
from eth_account import Account

from tests.real_life_kit import (
    _ask_rows,
    boot,
    confirm_payment_pin,
    menu,
    open_browser,
    playwright,
    prepare,
    press,
    sign_in,
    stop,
    unlock,
    wait_up,
)
from tests.real_life_model import StandIn
from tests.real_life_w3 import _open_company_desk, _paid_bill
from tests.test_bill_read_page import PHONE, VENDOR, _file, _sheet
from tests.test_pay_e2e_page import _pin_click, _port
from tests.test_real_life_ai import _boot_process, _stop_proc, _wait_health
from tests.test_real_life_walk5 import _arm, _back, _body, _in_parallel, _join, _live, _usable

# Row notes stay in the temp directory. The source does not name a home folder.
OUT = Path(os.environ.get("TMPDIR") or "/tmp") / "ab5" / "walk5-five.json"
_FILE = threading.Lock()
ROOT = Path(__file__).resolve().parents[1]
DATED = ("works again", "Eastern Time", "Try again tomorrow", "used its number")
UNREAD = ("could not be read", "No worker is free", "couldn't reach", "could not")
JOB_TOUR = "first visit and tour"
JOB_READ = "read a bill from a PDF and from a picture"
JOB_FORM = "fill a form"
JOB_PAPER = "a paper goes into a drawer"
JOB_BANK = "match a bank file"


def _clip(text, limit):
    import re

    cleaned = re.sub(r"0x[0-9a-fA-F]{4,}", "wallet", str(text or ""))
    cleaned = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "email", cleaned)
    cleaned = re.sub(r"\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}", "phone", cleaned)
    return " ".join(cleaned.split())[:limit]


def _note(situation, job, result, detail, screen=""):
    row = {
        "situation": situation,
        "job": job,
        "result": result,
        "detail": _clip(detail, 400),
        "screen": _clip(screen, 500),
    }
    print(f"ROW {job} | {situation} | {result} | {row['detail']}", flush=True)
    with _FILE:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        rows = []
        if OUT.exists():
            try:
                loaded = json.loads(OUT.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                loaded = []
            if isinstance(loaded, list):
                rows = loaded
        rows = [
            item
            for item in rows
            if not (item.get("situation") == situation and item.get("job") == job)
        ]
        rows.append(row)
        OUT.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    return row


def _extra(tmp_path, stand, limited=False):
    env = _live(tmp_path, stand, limited=limited)
    # A person sees a form run while it is going. Inline form work hides that.
    env["AB_NO_THREADS"] = "0"
    # Three companies on one machine share a connection. The day's limit is a separate situation.
    if not limited:
        env["DEMO_IP_JOBS_PER_DAY"] = "80"
    return env


def _known(text) -> bool:
    found = text or ""
    return any(phrase in found for phrase in DATED) or any(phrase in found for phrase in UNREAD)


def _tour_page(page, origin):
    page.goto(origin + "/", wait_until="domcontentloaded")
    page.locator("[data-action=start-tour]").click()
    for index in range(7):
        page.locator(f'.tour-tip[data-tour-step="{index}"]').wait_for(timeout=10000)
        page.locator("[data-action=tour-next]").click()
    page.locator("text=Sign in to use your own company").wait_for(timeout=10000)
    gone = page.evaluate(
        """() => {
          let tour = "1";
          try { tour = sessionStorage.getItem("ab.tour") || ""; } catch (e) { tour = "1"; }
          return { tour: tour, tip: !!document.querySelector(".tour-tip"), offer: (document.body && document.body.innerText || "").includes("Sign in to use your own company") };
        }"""
    )
    if gone["tour"] or gone["tip"] or not gone["offer"]:
        return "FAILED", "the tour did not finish on one offer", _body(page)
    # The offer is this page only. A refresh must not open the tour again.
    page.reload(wait_until="domcontentloaded")
    page.wait_for_timeout(400)
    again = page.evaluate(
        """() => {
          let tour = "1";
          try { tour = sessionStorage.getItem("ab.tour") || ""; } catch (e) { tour = "1"; }
          return { tour: tour, tip: !!document.querySelector(".tour-tip") };
        }"""
    )
    if again["tour"] or again["tip"]:
        return "FAILED", "the tour opened again after a refresh", _body(page)
    return "PASSED", "the tour finished", _body(page)


def _tour_parallel(origin):
    parts = [None, None, None]

    def work(index):
        play = playwright().start()
        browser = None
        page = None
        try:
            browser, _context, page = open_browser(play)
            parts[index] = _tour_page(page, origin)
        except Exception as exc:
            screen = _body(page) if page is not None else ""
            parts[index] = ("FAILED", _clip(exc, 180), screen)
        finally:
            if browser is not None:
                try:
                    browser.close()
                except Exception:
                    pass
            try:
                play.stop()
            except Exception:
                pass

    threads = [threading.Thread(target=work, args=(index,)) for index in range(3)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=120)
    for index, part in enumerate(parts):
        if part is None:
            parts[index] = ("FAILED", "the tour did not finish", "")
    return parts


def _form(page, choice, stand, mode, timeout):
    started = stand.mark()
    _arm(choice, True)
    try:
        menu(page, "forms")
        page.locator('[data-action="use-sample-form"]').click()
        page.locator('input[name="purpose"]').fill("New supplier account")
    finally:
        _arm(choice, False)
    press(page, '[data-action="fill-form"]')
    saw_working = False
    saw_usable = False
    end = time.time() + timeout
    while time.time() < end:
        text = _body(page)
        running = page.locator('[data-action="form-cancel"]').count() > 0 and page.locator("[data-need]").count() == 0
        if "Betty is working" in text or running or "in line for a browser" in text:
            saw_working = True
            if mode == "slow" and not saw_usable:
                saw_usable = _usable(page, choice)
                _arm(choice, True)
                try:
                    menu(page, "forms")
                finally:
                    _arm(choice, False)
        if page.locator("[data-need]").count():
            break
        if _known(text) and stand.idle():
            break
        page.wait_for_timeout(400)
    text = _body(page)
    calls = stand.mark() - started
    if page.locator("[data-need]").count() == 0:
        kept = ""
        field = page.locator('input[name="purpose"]')
        if field.count():
            kept = field.input_value()
        if mode == "limit" and _known(text) and kept == "New supplier account" and calls == 0:
            return "PASSED", "the day's limit was shown, the purpose stayed typed, nothing was submitted", text
        if mode == "always" and calls >= 2 and stand.idle() and _known(text):
            return "PASSED", f"the model failed and the page said so, calls={calls}", text
        return "FAILED", f"the form did not ask for the missing field; calls={calls} working={saw_working}", text
    box = page.locator("label", has_text="W-9").locator("input[data-need]")
    if box.count() != 1:
        return "FAILED", "the sample form did not ask for W-9", text
    box.fill("yes")
    for other in page.locator("[data-need]").all():
        if not other.input_value():
            other.fill("yes")
    page.locator('[data-action="form-answers"]').evaluate("el => el.click()")
    page.locator('[data-action="form-submit"]').wait_for(timeout=90000)
    # The filled form asks before the page may leave. Accept that leave.
    _arm(choice, True)
    page.locator('[data-action="form-submit"]').evaluate("el => el.click()")
    confirm_payment_pin(page)
    try:
        page.wait_for_function(
            """() => {
              const hash = location.hash || "";
              if (hash.startsWith("#/history")) return true;
              const card = document.querySelector("#app .table-card");
              const text = card ? card.innerText : "";
              return text.includes("This form has to start again.")
                || text.includes("The form fill stopped.")
                || text.includes("That page has no submit button.");
            }""",
            timeout=120000,
        )
    except Exception:
        return "FAILED", "the form did not reach its history row", _body(page)
    if not str(page.evaluate("() => location.hash || ''")).startswith("#/history"):
        return "FAILED", "the form did not stay submitted", _body(page)
    page.locator("h2", has_text="Forms").locator("xpath=following::table[1]//tbody/tr").first.wait_for(timeout=20000)
    row = page.locator("h2", has_text="Forms").locator("xpath=following::table[1]//tbody/tr")
    if row.count() != 1:
        return "FAILED", f"form rows={row.count()}", _body(page)
    host = row.first.locator("td").nth(1).inner_text().strip()
    if host != "127.0.0.1":
        return "FAILED", "the saved form was not the sample host", _body(page)
    page.reload(wait_until="domcontentloaded")
    page.wait_for_function(
        """() => {
          const text = document.body ? document.body.innerText : "";
          if (text.includes("Connecting") || text.includes("reaching its server")) return false;
          return !!(document.querySelector('[data-action="unlock"]') || document.querySelector('a[data-nav="history"]'));
        }""",
        timeout=20000,
    )
    pin = page.locator('input[name="login_pin"]')
    if pin.count() and pin.first.is_visible():
        unlock(page)
    elif page.locator('[data-action="unlock"]').count():
        unlock(page)
    _arm(choice, True)
    menu(page, "history")
    again = page.locator("h2", has_text="Forms").locator("xpath=following::table[1]//tbody/tr")
    again.first.wait_for(timeout=20000)
    if again.count() != 1:
        return "FAILED", f"after a reload form rows={again.count()}", _body(page)
    if mode == "slow" and not (saw_working and saw_usable):
        return "FAILED", f"one stored form; working={saw_working} usable={saw_usable} calls={calls}", _body(page)
    if mode == "once" and calls < 2:
        return "FAILED", f"one stored form but the model was not asked again; calls={calls}", _body(page)
    if mode == "always" and calls < 2:
        return "FAILED", f"one stored form but the failing model was not asked twice; calls={calls}", _body(page)
    if mode == "limit":
        return "FAILED", "a form was submitted after the day's limit", _body(page)
    return "PASSED", f"one stored form, calls={calls}", _body(page)


def _maker(page):
    maker = page.context.browser.new_page(viewport={"width": 900, "height": 1200}, device_scale_factor=2)
    maker.set_content(_sheet([
        f"{VENDOR}.", "Invoice HS-1001.", "Date 2026-03-02.", "Due 2026-03-30.", "Amount $48.20",
    ]))
    bill_pdf = maker.pdf(format="Letter")
    maker.set_content(_sheet([
        f"{VENDOR}.", "Invoice HS2202.", "Date 2026-04-02.", "Due 2026-04-16.", "Amount $19.40",
    ]))
    bill_png = maker.screenshot(type="png")
    maker.close()
    return bill_pdf, bill_png


def _bill_rows(page) -> int:
    return page.locator("#app table.cards tbody tr").count()


def _read_one(page, choice, stand, payload, filename, mode, timeout, want_amount):
    started = stand.mark()
    _arm(choice, True)
    # The browser was opened without a folder watch. Open the bills page. The file field is already drawn.
    landed = False
    for _try in range(6):
        place = str(page.evaluate("() => location.hash || ''"))
        chooser = page.locator("label.btn", has_text="Choose files").locator('input[type="file"]')
        if place.startswith("#/bills") and chooser.count():
            landed = True
            break
        page.evaluate("() => { location.hash = '#/bills'; }")
        page.wait_for_timeout(400)
    if not landed:
        return {
            "ok": False,
            "known": False,
            "working": False,
            "usable": False,
            "calls": 0,
            "why": "the bills page did not show the file field",
        }
    try:
        page.locator("#app table.cards tbody tr").first.wait_for(timeout=8000)
    except Exception:
        pass
    before = _bill_rows(page)
    chooser = page.locator("label.btn", has_text="Choose files").locator('input[type="file"]')
    chooser.first.wait_for(state="attached", timeout=20000)
    chooser.first.set_input_files([payload])
    saw_working = False
    saw_usable = False
    end = time.time() + timeout
    while time.time() < end:
        text = _body(page)
        row = page.locator(".drafts-to-check li", has_text=filename)
        # The bill list says Reading while the model is still on the paper. The working sentence is on Ask and Reconcile.
        reading = row.count() and "Reading" in row.first.inner_text()
        if reading or "Betty is working" in text or "Betty is still working" in text:
            saw_working = True
            if mode == "slow" and not saw_usable:
                saw_usable = _usable(page, choice)
                _arm(choice, True)
                page.evaluate("() => { location.hash = '#/bills'; }")
        if row.count() and want_amount in row.first.inner_text():
            break
        if _known(text) and stand.idle() and stand.mark() > started:
            break
        if mode == "limit" and _known(text):
            break
        page.wait_for_timeout(400)
    calls = stand.mark() - started
    text = _body(page)
    ready = page.locator(".drafts-to-check li", has_text=filename)
    if ready.count() and want_amount in ready.first.inner_text():
        ready.locator("a", has_text="Check").click()
        page.locator('[data-action="confirm-draft"]').wait_for(timeout=20000)
        page.locator('[data-action="confirm-draft"]').click()
        page.locator('.modal input[name="pin"]').wait_for(timeout=20000)
        _pin_click(page, '[data-action="submit-pin"]', '.modal input[name="pin"]')
        page.locator(".modal-back").wait_for(state="hidden", timeout=30000)
        menu(page, "bills")
        after = before
        still = 1
        end_rows = time.time() + 15
        while time.time() < end_rows:
            after = _bill_rows(page)
            still = page.locator(".drafts-to-check", has_text=filename).count()
            if after == before + 1 and not still:
                break
            page.wait_for_timeout(400)
        if after != before + 1 or still:
            # The list can lag behind the stored bill. A reload shows what was kept.
            page.reload(wait_until="domcontentloaded")
            page.wait_for_timeout(400)
            pin = page.locator('input[name="login_pin"]')
            if pin.count() and pin.first.is_visible():
                unlock(page)
            elif page.locator('[data-action="unlock"]').count():
                unlock(page)
            _arm(choice, True)
            page.evaluate("() => { location.hash = '#/bills'; }")
            page.locator("#app table.cards tbody tr").first.wait_for(timeout=20000)
            after = _bill_rows(page)
            still = page.locator(".drafts-to-check", has_text=filename).count()
        if after != before + 1 or still:
            return {
                "ok": False,
                "known": False,
                "working": saw_working,
                "usable": saw_usable,
                "calls": calls,
                "why": f"rows {before} then {after}, draft left={still}",
            }
        return {
            "ok": True,
            "known": True,
            "working": saw_working,
            "usable": saw_usable,
            "calls": calls,
            "why": "one confirmed bill",
        }
    known = _known(text)
    return {
        "ok": False,
        "known": known,
        "working": saw_working,
        "usable": saw_usable,
        "calls": calls,
        "why": "the read did not become a bill" if not known else "the page said the read did not finish",
    }


def _read_both(page, choice, stand, mode, timeout):
    from tests.test_duplicate_page import _add_vendor

    # A filled form is still on the page when the day's limit stops the fill.
    _arm(choice, True)
    _add_vendor(page, VENDOR, PHONE)
    bill_pdf, bill_png = _maker(page)
    first = _read_one(
        page, choice, stand,
        _file("bill-one.pdf", "application/pdf", bill_pdf),
        "bill-one.pdf", mode, timeout, "$48.20",
    )
    second = _read_one(
        page, choice, stand,
        _file("bill-picture.png", "image/png", bill_png),
        "bill-picture.png", mode, timeout, "$19.40",
    )
    calls = first["calls"] + second["calls"]
    text = _body(page)
    if mode == "limit":
        if first["ok"] or second["ok"] or first["calls"] or second["calls"]:
            return "FAILED", f"a bill was read after the day's limit; calls={calls}", text
        if first["known"] and second["known"]:
            return "PASSED", "both files stopped on the day's limit and nothing was confirmed", text
        return "FAILED", f"pdf={first['why']}; picture={second['why']}", text
    if mode == "always":
        if first["ok"] or second["ok"]:
            return "FAILED", "a bill was confirmed although the model failed every time", text
        if first["known"] and second["known"] and first["calls"] >= 2 and second["calls"] >= 2 and stand.idle():
            return "PASSED", f"both files showed a plain failure, calls={calls}", text
        return "FAILED", f"pdf calls={first['calls']} {first['why']}; picture calls={second['calls']} {second['why']}", text
    if not (first["ok"] and second["ok"]):
        return "FAILED", f"pdf={first['why']} calls={first['calls']}; picture={second['why']} calls={second['calls']}", text
    if mode == "slow" and not (first["working"] and second["working"] and first["usable"] and second["usable"]):
        return "FAILED", f"bills stored; working={first['working']}/{second['working']} usable={first['usable']}/{second['usable']}", text
    if mode == "once" and first["calls"] < 2:
        return "FAILED", f"the first read did not ask again; calls={first['calls']}+{second['calls']}", text
    return "PASSED", f"one bill from the PDF and one from the picture, calls={calls}", text


def _bank(page, choice, stand, mode, timeout, folder: Path):
    started = stand.mark()
    _arm(choice, True)
    paid = _paid_bill(page)
    folder.mkdir(parents=True, exist_ok=True)
    bank = folder / "bank.csv"
    bank.write_text(
        "date,description,amount\n"
        f"{paid['paid']},{paid['invoice']},-{paid['amount']}\n"
        "2020-01-01,northpier leftover,-0.07\n",
        encoding="utf-8",
    )
    _arm(choice, True)
    opened = False
    for _try in range(6):
        place = str(page.evaluate("() => location.hash || ''"))
        field = page.locator("#reconcile-file")
        if place.startswith("#/reconcile") and field.count():
            opened = True
            break
        page.evaluate("() => { location.hash = '#/reconcile'; }")
        page.wait_for_timeout(400)
    if not opened:
        return "FAILED", "the reconcile page did not show the file field", _body(page)
    page.locator("#reconcile-file").set_input_files(str(bank))
    page.locator('[data-action="reconcile-confirm"]').wait_for(timeout=20000)
    suggest = page.locator('[data-action="reconcile-suggest"]')
    if suggest.count() == 0:
        return "FAILED", "the bank file did not ask the model", _body(page)
    saw_working = False
    saw_usable = False
    suggest.click()
    end = time.time() + timeout
    while time.time() < end:
        text = _body(page)
        if "Betty is working" in text:
            saw_working = True
            if mode == "slow" and not saw_usable:
                saw_usable = _usable(page, choice)
                _arm(choice, True)
                try:
                    menu(page, "reconcile")
                finally:
                    _arm(choice, False)
        if "may match" in text or _known(text):
            if stand.idle() or mode == "limit":
                break
        page.wait_for_timeout(400)
    calls = stand.mark() - started
    text = _body(page)
    asked = "may match" in text or _known(text)
    if mode == "limit":
        if calls or "may match" in text:
            return "FAILED", f"the model answered after the day's limit; calls={calls}", text
        if not _known(text):
            return "FAILED", "the day's limit was not shown", text
    elif mode == "always":
        if "may match" in text or calls < 2 or not stand.idle() or not _known(text):
            return "FAILED", f"calls={calls} idle={stand.idle()} asked={asked}", text
    elif mode == "slow":
        if not saw_working or not saw_usable or "may match" not in text:
            return "FAILED", f"working={saw_working} usable={saw_usable} calls={calls}", text
    elif mode == "once":
        if calls < 2 or "may match" not in text:
            return "FAILED", f"calls={calls}", text
    elif "may match" not in text:
        return "FAILED", f"no suggestion, calls={calls}", text
    if not page.locator('[data-action="reconcile-confirm"]').count():
        menu(page, "reconcile")
    page.locator('[data-action="reconcile-confirm"]').click()
    save = page.locator('[data-action="reconcile-save"]:not([disabled])')
    save.wait_for(timeout=20000)
    save.click()
    page.locator("text=reconciled").first.wait_for(timeout=20000)
    page.reload(wait_until="domcontentloaded")
    page.wait_for_timeout(400)
    pin = page.locator('input[name="login_pin"]')
    if pin.count() and pin.first.is_visible():
        unlock(page)
    menu(page, "reconcile")
    saved = page.locator("#app table.cards tbody tr", has_text="Confirmed")
    saved.first.wait_for(timeout=20000)
    if saved.count() != 1:
        return "FAILED", f"confirmed bank rows={saved.count()}", _body(page)
    if mode == "limit":
        return "PASSED", "one confirmed bank row, and the suggestion stopped on the day's limit", _body(page)
    if mode == "always":
        return "PASSED", f"one confirmed bank row, and the suggestion failed in plain words, calls={calls}", _body(page)
    return "PASSED", f"one confirmed bank row after the model was asked, calls={calls}", _body(page)


def _press_on_page(page, selector: str) -> None:
    """Click the control that is on the page in this turn.

    A redraw removes the button a caller found earlier. Clicking that old
    button never reaches the page, so nothing is stored and nothing is said.
    """
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if page.evaluate(
            """(selector) => {
              const el = document.querySelector(selector);
              if (!el || !el.isConnected || el.disabled) return false;
              el.click();
              return true;
            }""",
            selector,
        ):
            return
        page.wait_for_timeout(50)
    raise AssertionError("the control was not on the page")


def _paper_on(page, origin, account, sheet: Path):
    prepare(page, account)
    _open_company_desk(page, origin)
    page.locator('aside a[data-nav="papers"]').click()
    page.locator("#new-drawer").fill("Lease")
    page.locator('[data-action="drawer-add"]').evaluate("el => el.click()")
    page.get_by_role("heading", name="Lease", exact=True).wait_for(timeout=20000)
    page.locator("#paper-files").set_input_files(str(sheet))
    page.locator("p.fine", has_text="shop-lease.txt").first.wait_for(timeout=10000)
    page.locator("#paper-name").fill("Shop lease")
    page.locator("#paper-drawer").select_option(label="Lease")
    _press_on_page(page, '[data-action="paper-save"]')
    try:
        page.locator("li.stack", has_text="Shop lease").first.wait_for(timeout=30000)
    except Exception as exc:
        err = page.locator(".error").first.inner_text() if page.locator(".error").count() else ""
        raise AssertionError(_clip(f"{exc} | {err}", 180)) from None
    page.reload(wait_until="domcontentloaded")
    page.wait_for_timeout(400)
    pin = page.locator('input[name="login_pin"]')
    if pin.count() and pin.first.is_visible():
        unlock(page)
    page.locator('aside a[data-nav="papers"]').click()
    again = page.locator("li.stack", has_text="Shop lease")
    again.first.wait_for(timeout=20000)
    if again.count() != 1:
        return "FAILED", f"paper rows={again.count()}", _body(page)
    return "PASSED", "one paper in its drawer", _body(page)


def _paper_demo_server(monkeypatch, tmp_path):
    account = Account.create()
    company = tmp_path / "paper-co"
    company.mkdir(parents=True, exist_ok=True)
    sheet = company / "shop-lease.txt"
    sheet.write_text("Shop lease\n", encoding="utf-8")
    servers, origin = boot(
        monkeypatch,
        company,
        extra={"BETTY_MODE": "self-hosted", "OWNER_WALLET": account.address},
    )
    try:
        wait_up(origin)
        with playwright() as play:
            choice = {"answer": "yes"}
            browser, _context, page = open_browser(play, choice=choice)
            try:
                return _paper_on(page, origin, account, sheet)
            except Exception as exc:
                return "FAILED", _clip(exc, 180), _body(page)
            finally:
                browser.close()
    finally:
        stop(servers)


def _walk_one(page, choice, stand, mode, timeout, folder, situation):
    """Form, both bills, and the bank file. The tour already finished, before sign-in."""
    try:
        result, detail, screen = _form(page, choice, stand, mode, timeout)
    except Exception as exc:
        result, detail, screen = "FAILED", _clip(exc, 180), _body(page)
    _note(situation, JOB_FORM, result, detail, screen)
    # The first failed call belongs to the form. Ask again for the bill and the bank file.
    if mode == "once":
        stand.set_mode("fail_once")
    try:
        result, detail, screen = _read_both(page, choice, stand, mode, timeout)
    except Exception as exc:
        result, detail, screen = "FAILED", _clip(exc, 180), _body(page)
    _note(situation, JOB_READ, result, detail, screen)
    if mode == "once":
        stand.set_mode("fail_once")
    try:
        result, detail, screen = _bank(page, choice, stand, mode, timeout, folder)
    except Exception as exc:
        result, detail, screen = "FAILED", _clip(exc, 180), _body(page)
    _note(situation, JOB_BANK, result, detail, screen)


def _model_case(monkeypatch, tmp_path, situation, mode, timeout):
    stand = StandIn()
    if mode == "slow":
        stand.delay = 60
    stand.start()
    stand.set_mode({"slow": "slow", "once": "fail_once", "always": "fail_always", "limit": "ok"}[mode])
    servers = None
    play = None
    browser = None
    try:
        servers, origin = boot(
            monkeypatch,
            tmp_path,
            extra=_extra(tmp_path, stand, limited=(mode == "limit")),
        )
        wait_up(origin)
        play = playwright().start()
        choice = {"answer": "yes"}
        browser, context, page = open_browser(play, dialogs="leave", choice=choice)
        prepare(page)
        try:
            result, detail, screen = _tour_page(page, origin)
        except Exception as exc:
            result, detail, screen = "FAILED", _clip(exc, 180), _body(page)
        _note(situation, JOB_TOUR, result, detail, screen)
        opened = True
        try:
            sign_in(page, origin)
        except Exception as exc:
            opened = False
            reason = _clip(exc, 180)
            screen = _body(page)
            for job in (JOB_FORM, JOB_READ, JOB_BANK):
                _note(situation, job, "FAILED", reason, screen)
        if opened:
            _walk_one(page, choice, stand, mode, timeout, tmp_path, situation)
    finally:
        if browser is not None:
            try:
                browser.close()
            except Exception:
                pass
        if play is not None:
            try:
                play.stop()
            except Exception:
                pass
        if servers is not None:
            stop(servers)
        stand.stop()
    # The paper company boots its own server after the demo servers are gone.
    try:
        result, detail, screen = _paper_separate(monkeypatch, tmp_path / "after-model")
    except Exception as exc:
        result, detail, screen = "FAILED", _clip(exc, 180), ""
    _note(situation, JOB_PAPER, result, detail, screen)


def _paper_separate(monkeypatch, tmp_path):
    tmp_path.mkdir(parents=True, exist_ok=True)
    return _paper_demo_server(monkeypatch, tmp_path)


def test_five_once(monkeypatch, tmp_path):
    _model_case(monkeypatch, tmp_path, "a model that fails once", "once", 180)


def test_save_uses_the_button_still_on_the_page(monkeypatch, tmp_path):
    """A redraw's old save button does not store a paper. The button still on the page does."""
    account = Account.create()
    company = tmp_path / "paper-co"
    company.mkdir()
    sheet = company / "shop-lease.txt"
    sheet.write_text("Shop lease\n", encoding="utf-8")
    servers, origin = boot(
        monkeypatch,
        company,
        extra={"BETTY_MODE": "self-hosted", "OWNER_WALLET": account.address},
    )
    try:
        wait_up(origin)
        with playwright() as play:
            browser, _context, page = open_browser(play, choice={"answer": "yes"})
            try:
                prepare(page, account)
                _open_company_desk(page, origin)
                page.locator('aside a[data-nav="papers"]').click()
                page.locator("#new-drawer").fill("Lease")
                page.locator('[data-action="drawer-add"]').evaluate("el => el.click()")
                page.get_by_role("heading", name="Lease", exact=True).wait_for(timeout=20000)
                page.locator("#paper-files").set_input_files(str(sheet))
                page.locator("p.fine", has_text="shop-lease.txt").first.wait_for(timeout=10000)
                page.locator("#paper-name").fill("Shop lease")
                page.locator("#paper-drawer").select_option(label="Lease")
                page.evaluate(
                    """() => {
                      const old = document.querySelector('[data-action="paper-save"]');
                      const live = old.cloneNode(true);
                      old.replaceWith(live);
                      old.click();
                    }"""
                )
                page.wait_for_timeout(1000)
                if page.locator("li.stack", has_text="Shop lease").count():
                    raise AssertionError("the removed button stored a paper")
                _press_on_page(page, '[data-action="paper-save"]')
                page.locator("li.stack", has_text="Shop lease").first.wait_for(timeout=30000)
            finally:
                browser.close()
    finally:
        stop(servers)


def test_five_always(monkeypatch, tmp_path):
    _model_case(monkeypatch, tmp_path, "a model that always fails", "always", 180)


def test_five_limit(monkeypatch, tmp_path):
    _model_case(monkeypatch, tmp_path, "the day's limit reached", "limit", 90)


def test_five_slow(monkeypatch, tmp_path):
    _model_case(monkeypatch, tmp_path, "a slow model", "slow", 200)


def test_five_three(monkeypatch, tmp_path):
    situation = "three companies at once"
    stand = StandIn()
    stand.start()
    stand.set_mode("ok")
    servers, origin = boot(monkeypatch, tmp_path, extra=_extra(tmp_path, stand))
    try:
        wait_up(origin)
        result, detail, screen = _join(_tour_parallel(origin))
        _note(situation, JOB_TOUR, result, detail, screen)

        def form(page, choice, label):
            try:
                found = _form(page, choice, stand, "ok", 180)
            except Exception as exc:
                found = ("FAILED", _clip(exc, 160), _body(page))
            return found[0], f"{label} {found[1]}", found[2]

        result, detail, screen = _join(_in_parallel(origin, form))
        _note(situation, JOB_FORM, result, detail, screen)

        def read(page, choice, label):
            try:
                found = _read_both(page, choice, stand, "ok", 180)
            except Exception as exc:
                found = ("FAILED", _clip(exc, 160), _body(page))
            return found[0], f"{label} {found[1]}", found[2]

        result, detail, screen = _join(_in_parallel(origin, read))
        _note(situation, JOB_READ, result, detail, screen)

        def bank(page, choice, label):
            try:
                found = _bank(page, choice, stand, "ok", 90, tmp_path / label)
            except Exception as exc:
                found = ("FAILED", _clip(exc, 160), _body(page))
            return found[0], f"{label} {found[1]}", found[2]

        result, detail, screen = _join(_in_parallel(origin, bank))
        _note(situation, JOB_BANK, result, detail, screen)
        result, detail, screen = _paper_three(tmp_path / "papers")
        _note(situation, JOB_PAPER, result, detail, screen)
    finally:
        stop(servers)
        stand.stop()


def _paper_proc(tmp: Path, wallet: str, port: int):
    env = os.environ.copy()
    for name in ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "DBUS_SESSION_BUS_ADDRESS", "XDG_RUNTIME_DIR"):
        env.pop(name, None)
    env.update({
        "DATA_DIR": str(tmp),
        "BETTY_MODE": "self-hosted",
        "OWNER_WALLET": wallet,
        "BETTY_AI": "mock",
        "AB_NO_THREADS": "1",
        "SESSION_SECRET": "test-session-secret",
        "BROWSER_TOKEN": "test-browser-token",
        "BROWSER_DRIVER": "playwright",
        "ALLOWED_HOSTS": "127.0.0.1",
        "PYTHONUNBUFFERED": "1",
    })
    log = open(tmp / "server.log", "ab")  # noqa: SIM115  closed with the process
    proc = subprocess.Popen(  # noqa: S603  this worktree's interpreter
        [sys.executable, "-m", "uvicorn", "server:app", "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"],
        cwd=str(ROOT),
        env=env,
        stdout=log,
        stderr=log,
    )
    proc._ab_log = log  # type: ignore[attr-defined]
    return proc


def _paper_three(folder: Path):
    folder.mkdir(parents=True, exist_ok=True)
    accounts = [Account.create() for _index in range(3)]
    ports = [_port() for _index in range(3)]
    procs = []
    parts = [None, None, None]
    try:
        for index, account in enumerate(accounts):
            company = folder / f"co-{index}"
            company.mkdir()
            procs.append(_paper_proc(company, account.address, ports[index]))
        for port in ports:
            _wait_health(f"http://localhost:{port}/api/health")

        def work(index):
            play = playwright().start()
            browser = None
            page = None
            try:
                choice = {"answer": "yes"}
                browser, _context, page = open_browser(play, choice=choice)
                company = folder / f"co-{index}"
                sheet = company / "shop-lease.txt"
                sheet.write_text("Shop lease\n", encoding="utf-8")
                parts[index] = _paper_on(page, f"http://localhost:{ports[index]}", accounts[index], sheet)
            except Exception as exc:
                screen = _body(page) if page is not None else ""
                parts[index] = ("FAILED", _clip(exc, 160), screen)
            finally:
                if browser is not None:
                    try:
                        browser.close()
                    except Exception:
                        pass
                try:
                    play.stop()
                except Exception:
                    pass

        threads = [threading.Thread(target=work, args=(index,)) for index in range(3)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=180)
        for index, part in enumerate(parts):
            if part is None:
                parts[index] = ("FAILED", "the paper did not finish", "")
        return _join(parts)
    finally:
        for proc in procs:
            _stop_proc(proc)


def test_five_restart(monkeypatch, tmp_path):
    """Stop the server after the records are stored, then look for each one."""
    situation = "the server stopped and started"
    from betty_browser.server import app as browser_app
    from sample_biller.site import app as biller_app
    from sample_biller.site import reset_bills
    from tests.test_pay_e2e_page import _serve

    stand = StandIn()
    stand.start()
    stand.set_mode("ok")
    reset_bills()
    browser_port = _port()
    biller_port = _port()
    betty_port = _port()
    monkeypatch.setenv("BROWSER_TOKEN", "test-browser-token")
    monkeypatch.setenv("BROWSER_DRIVER", "playwright")
    monkeypatch.setenv("ALLOWED_HOSTS", "127.0.0.1")
    monkeypatch.setenv("SAMPLE_BILLER_HOST", "127.0.0.1")
    monkeypatch.setenv("SAMPLE_BILLER_ORIGIN", f"http://127.0.0.1:{biller_port}")
    browser_srv = _serve(browser_app, browser_port)
    biller_srv = _serve(biller_app, biller_port)
    proc = _boot_process(tmp_path, stand, browser_port, biller_port, betty_port, False)
    origin = f"http://localhost:{betty_port}"
    play = None
    browser = None
    try:
        _wait_health(f"http://localhost:{betty_port}/api/health")
        play = playwright().start()
        choice = {"answer": "yes"}
        browser, context, page = open_browser(play, dialogs="leave", choice=choice)
        tour = _tour_page(page, origin)
        prepare(page)
        sign_in(page, origin)
        form = _form(page, choice, stand, "ok", 180)
        read = _read_both(page, choice, stand, "ok", 180)
        bank = _bank(page, choice, stand, "ok", 90, tmp_path)
        _stop_proc(proc)
        proc = _boot_process(tmp_path, stand, browser_port, biller_port, betty_port, False)
        _wait_health(f"http://localhost:{betty_port}/api/health")
        _back(page, origin)
        # The finished tour lives in this tab. The desk is open, and the tip is gone.
        tour_state = page.evaluate(
            """() => {
              let tour = "1";
              try { tour = sessionStorage.getItem("ab.tour") || ""; } catch (e) { tour = "1"; }
              return { tour: tour, tip: !!document.querySelector(".tour-tip") };
            }"""
        )
        if tour[0] == "PASSED" and not tour_state["tour"] and not tour_state["tip"]:
            _note(situation, JOB_TOUR, "PASSED", "after the restart the finished tour stayed finished", _body(page))
        else:
            _note(situation, JOB_TOUR, "FAILED", "the tour was not finished after the restart", _body(page))
        menu(page, "history")
        forms = page.locator("h2", has_text="Forms").locator("xpath=following::table[1]//tbody/tr").count()
        _note(
            situation,
            JOB_FORM,
            "PASSED" if form[0] == "PASSED" and forms == 1 else "FAILED",
            f"after the restart form rows={forms}",
            _body(page),
        )
        menu(page, "bills")
        drafts = page.locator(".drafts-to-check", has_text="bill-one.pdf").count() + page.locator(".drafts-to-check", has_text="bill-picture.png").count()
        _note(
            situation,
            JOB_READ,
            "PASSED" if read[0] == "PASSED" and drafts == 0 else "FAILED",
            "after the restart both files were stored and neither draft was still open" if drafts == 0 and read[0] == "PASSED" else f"drafts left={drafts}",
            _body(page),
        )
        menu(page, "reconcile")
        confirmed = page.locator("#app table.cards tbody tr", has_text="Confirmed").count()
        _note(
            situation,
            JOB_BANK,
            "PASSED" if bank[0] == "PASSED" and confirmed == 1 else "FAILED",
            f"after the restart confirmed bank rows={confirmed}",
            _body(page),
        )
    finally:
        _stop_proc(proc)
        for server in (browser_srv, biller_srv):
            server.should_exit = True
        if browser is not None:
            try:
                browser.close()
            except Exception:
                pass
        if play is not None:
            try:
                play.stop()
            except Exception:
                pass
        stand.stop()
    try:
        result, detail, screen = _paper_restart(tmp_path / "paper-restart")
    except Exception as exc:
        result, detail, screen = "FAILED", _clip(exc, 180), ""
    _note(situation, JOB_PAPER, result, detail, screen)


def _paper_restart(folder: Path):
    folder.mkdir(parents=True, exist_ok=True)
    account = Account.create()
    port = _port()
    proc = _paper_proc(folder, account.address, port)
    origin = f"http://localhost:{port}"
    play = None
    browser = None
    try:
        _wait_health(origin + "/api/health")
        play = playwright().start()
        choice = {"answer": "yes"}
        browser, _context, page = open_browser(play, choice=choice)
        sheet = folder / "shop-lease.txt"
        sheet.write_text("Shop lease\n", encoding="utf-8")
        try:
            saved = _paper_on(page, origin, account, sheet)
        except Exception as exc:
            return "FAILED", _clip(exc, 180), _body(page)
        _stop_proc(proc)
        proc = _paper_proc(folder, account.address, port)
        _wait_health(origin + "/api/health")
        page.reload(wait_until="domcontentloaded")
        page.wait_for_timeout(500)
        pin = page.locator('input[name="login_pin"]')
        if pin.count() and pin.first.is_visible():
            unlock(page)
        elif not page.locator('a[data-nav="papers"]').count():
            prepare(page, account)
            _open_company_desk(page, origin)
        page.locator('aside a[data-nav="papers"]').click()
        rows = page.locator("li.stack", has_text="Shop lease").count()
        if saved[0] == "PASSED" and rows == 1:
            return "PASSED", "after the restart one paper was in the drawer", _body(page)
        return "FAILED", f"paper rows after the restart={rows}", _body(page)
    finally:
        _stop_proc(proc)
        if browser is not None:
            try:
                browser.close()
            except Exception:
                pass
        if play is not None:
            try:
                play.stop()
            except Exception:
                pass


def _model_started(page, stand, started, seconds, marks):
    """The stand-in has the call, and the page shows that the job is still going."""
    end = time.time() + seconds
    while time.time() < end:
        text = _body(page)
        if stand.mark() > started and not stand.idle() and any(mark in text for mark in marks):
            return True
        page.wait_for_timeout(200)
    return False


def _seen(page, ready, seconds):
    """The interruption the person can use. The offline line appears on the first missed poll, which is too soon."""
    end = time.time() + seconds
    while time.time() < end:
        try:
            if ready():
                return True
        except Exception:
            pass
        page.wait_for_timeout(300)
    return False


def _boot_betty(folder, stand, browser_port, biller_port, betty_port):
    nxt = _boot_process(folder, stand, browser_port, biller_port, betty_port, False)
    _wait_health(f"http://localhost:{betty_port}/api/health")
    return nxt


def _restart_betty(proc, folder, stand, browser_port, biller_port, betty_port):
    _stop_proc(proc)
    return _boot_betty(folder, stand, browser_port, biller_port, betty_port)


def _cut_for_person(page, holder, folder, stand, ports, ready, seconds):
    """Stop the server first. The page must show the stop before the server is back."""
    browser_port, biller_port, betty_port = ports
    _stop_proc(holder["proc"])
    holder["proc"] = None
    showed = _seen(page, ready, seconds)
    holder["proc"] = _boot_betty(folder, stand, browser_port, biller_port, betty_port)
    return showed


def _mid_ask(page, stand, holder, folder, ports):
    """Stop Ask while the model is in the call. Try again stores one answer."""
    browser_port, biller_port, betty_port = ports
    stand.set_mode("slow")
    stand.delay = 60
    _arm({"answer": "yes"}, True)
    menu(page, "log")
    page.locator("#log-action").first.wait_for(state="visible", timeout=10000)
    before = _ask_rows(page)
    started = stand.mark()
    press(page, '[data-action="ask-open"]')
    page.locator('aside.ask-panel input[name="question"]').fill("How many bills are still open?")
    press(page, 'aside.ask-panel [data-action="ask-send"]')
    if not _model_started(page, stand, started, 40, ("Betty is still working", "Betty is working")):
        return "FAILED", "the model was not working on the question", _body(page)
    if not _cut_for_person(
        page, holder, folder, stand, ports,
        lambda: page.locator('[data-action="ask-retry"]').count() > 0,
        25,
    ):
        return "FAILED", "the question did not show that it was interrupted", _body(page)
    stand.delay = 1
    button = page.locator('[data-action="ask-retry"]')
    if button.count() == 0:
        return "FAILED", "Try again was not on the question", _body(page)
    held = stand.mark()
    button.last.click()
    end = time.time() + 50
    while time.time() < end:
        if "open bills" in _body(page) and stand.mark() > held:
            break
        page.wait_for_timeout(400)
    else:
        return "FAILED", "Try again did not store an answer", _body(page)
    page.reload(wait_until="domcontentloaded")
    page.wait_for_timeout(400)
    pin = page.locator('input[name="login_pin"]')
    if pin.count() and pin.first.is_visible():
        unlock(page)
    elif page.locator('[data-action="unlock"]').count():
        unlock(page)
    menu(page, "log")
    page.locator("#log-action").first.wait_for(state="visible", timeout=10000)
    after = before
    end = time.time() + 20
    while time.time() < end:
        after = _ask_rows(page)
        if after == before + 1:
            break
        page.wait_for_timeout(400)
    if after != before + 1:
        return "FAILED", f"question rows={after - before}", _body(page)
    return "PASSED", "the question was interrupted, Try again stored one answer", _body(page)


def _mid_read(page, choice, stand, holder, folder, ports):
    """Stop one bill reading while the model is in the call. Read it again stores one bill."""
    from tests.test_duplicate_page import _add_vendor

    browser_port, biller_port, betty_port = ports
    stand.set_mode("slow")
    stand.delay = 60
    _arm(choice, True)
    _add_vendor(page, VENDOR, PHONE)
    bill_pdf, _picture = _maker(page)
    started = stand.mark()
    landed = False
    for _try in range(6):
        place = str(page.evaluate("() => location.hash || ''"))
        chooser = page.locator("label.btn", has_text="Choose files").locator('input[type="file"]')
        if place.startswith("#/bills") and chooser.count():
            landed = True
            break
        page.evaluate("() => { location.hash = '#/bills'; }")
        page.wait_for_timeout(400)
    if not landed:
        return "FAILED", "the bills page did not show the file field", _body(page)
    try:
        page.locator("#app table.cards tbody tr").first.wait_for(timeout=8000)
    except Exception:
        pass
    before = _bill_rows(page)
    chooser = page.locator("label.btn", has_text="Choose files").locator('input[type="file"]')
    chooser.first.set_input_files([_file("bill-one.pdf", "application/pdf", bill_pdf)])
    if not _model_started(page, stand, started, 90, ("Reading",)):
        return "FAILED", "the model was not working on the paper", _body(page)
    if not _cut_for_person(
        page, holder, folder, stand, ports,
        lambda: page.locator('[data-action="read-again"]').count() > 0,
        25,
    ):
        return "FAILED", "the reading did not show that it was interrupted", _body(page)
    again = page.locator('[data-action="read-again"]')
    if again.count() == 0:
        return "FAILED", "Read it again was not on the paper", _body(page)
    stand.delay = 1
    again.first.click()
    page.wait_for_timeout(1000)
    if page.locator('[data-action="read-again"]').count():
        page.locator('[data-action="read-again"]').first.click()
    end = time.time() + 90
    ready = False
    while time.time() < end:
        amount = page.locator('input[name="amount"]')
        shown = amount.input_value() if amount.count() else ""
        if "48.20" in shown or "48.20" in _body(page):
            ready = True
            break
        page.wait_for_timeout(400)
    if not ready:
        note = ""
        box = page.locator('input[name="amount"]')
        if box.count():
            try:
                note = box.first.input_value()
            except Exception:
                note = ""
        line = ""
        node = page.locator('[data-action="read-again"]')
        if node.count():
            try:
                line = node.first.evaluate("el => (el.parentElement && el.parentElement.innerText) || ''")
            except Exception:
                line = ""
        return "FAILED", _clip(f"Read it again did not fill the paper | {note} | {line}", 180), _body(page)
    if not page.locator('[data-action="confirm-draft"]').count():
        page.locator(".drafts-to-check li", has_text="bill-one.pdf").locator("a", has_text="Check").click()
    page.locator('[data-action="confirm-draft"]').click()
    page.locator('.modal input[name="pin"]').wait_for(timeout=20000)
    _pin_click(page, '[data-action="submit-pin"]', '.modal input[name="pin"]')
    page.locator(".modal-back").wait_for(state="hidden", timeout=30000)
    _arm(choice, True)
    page.evaluate("() => { location.hash = '#/bills'; }")
    end_rows = time.time() + 20
    after = before
    still = 1
    while time.time() < end_rows:
        after = _bill_rows(page)
        still = page.locator(".drafts-to-check", has_text="bill-one.pdf").count()
        if after == before + 1 and not still:
            break
        page.wait_for_timeout(400)
    if after != before + 1 or still:
        return "FAILED", f"rows {before} then {after}, draft left={still}", _body(page)
    return "PASSED", "the reading was interrupted, Read it again stored one bill", _body(page)


def _mid_bank(page, choice, stand, holder, folder, ports):
    """Stop the bank suggestion while the model is in the call. Asking again stores one row."""
    browser_port, biller_port, betty_port = ports
    stand.set_mode("slow")
    stand.delay = 60
    started = stand.mark()
    _arm(choice, True)
    paid = _paid_bill(page)
    folder.mkdir(parents=True, exist_ok=True)
    bank = folder / "bank.csv"
    bank.write_text(
        "date,description,amount\n"
        f"{paid['paid']},{paid['invoice']},-{paid['amount']}\n"
        "2020-01-01,northpier leftover,-0.07\n",
        encoding="utf-8",
    )
    opened = False
    for _try in range(6):
        place = str(page.evaluate("() => location.hash || ''"))
        field = page.locator("#reconcile-file")
        if place.startswith("#/reconcile") and field.count():
            opened = True
            break
        page.evaluate("() => { location.hash = '#/reconcile'; }")
        page.wait_for_timeout(400)
    if not opened:
        return "FAILED", "the reconcile page did not show the file field", _body(page)
    page.locator("#reconcile-file").set_input_files(str(bank))
    page.locator('[data-action="reconcile-confirm"]').wait_for(timeout=20000)
    suggest = page.locator('[data-action="reconcile-suggest"]')
    if suggest.count() == 0:
        return "FAILED", "the bank file did not ask the model", _body(page)
    suggest.click()
    if not _model_started(page, stand, started, 40, ("Betty is working", "Betty is still working")):
        return "FAILED", "the model was not working on the bank file", _body(page)
    def bank_stopped():
        err = page.locator(".error")
        text = err.first.inner_text() if err.count() else ""
        return "server had a problem" in text and page.locator('[data-action="reconcile-suggest"]').count() > 0

    if not _cut_for_person(page, holder, folder, stand, ports, bank_stopped, 25):
        return "FAILED", "the bank file did not show that it was interrupted", _body(page)
    stand.delay = 1
    again = page.locator('[data-action="reconcile-suggest"]')
    if again.count() == 0:
        return "FAILED", "Try again was not on the bank file", _body(page)
    again.first.click()
    end = time.time() + 40
    while time.time() < end:
        if "may match" in _body(page):
            break
        page.wait_for_timeout(400)
    else:
        return "FAILED", "Try again did not bring a suggestion", _body(page)
    page.locator('[data-action="reconcile-confirm"]').click()
    save = page.locator('[data-action="reconcile-save"]:not([disabled])')
    save.wait_for(timeout=20000)
    save.click()
    page.locator("text=reconciled").first.wait_for(timeout=20000)
    page.reload(wait_until="domcontentloaded")
    page.wait_for_timeout(400)
    pin = page.locator('input[name="login_pin"]')
    if pin.count() and pin.first.is_visible():
        unlock(page)
    elif page.locator('[data-action="unlock"]').count():
        unlock(page)
    _arm(choice, True)
    page.evaluate("() => { location.hash = '#/reconcile'; }")
    saved = page.locator("#app table.cards tbody tr", has_text="Confirmed")
    saved.first.wait_for(timeout=20000)
    if saved.count() != 1:
        return "FAILED", f"confirmed bank rows={saved.count()}", _body(page)
    return "PASSED", "the suggestion was interrupted, Try again stored one confirmed bank row", _body(page)


def test_five_mid_model(monkeypatch, tmp_path):
    """Stop the server while the model is working. Try again leaves one record."""
    situation = "the server stopped while the model was working"
    from betty_browser.server import app as browser_app
    from sample_biller.site import app as biller_app
    from sample_biller.site import reset_bills
    from tests.test_pay_e2e_page import _serve

    stand = StandIn()
    stand.delay = 60
    stand.start()
    stand.set_mode("slow")
    reset_bills()
    browser_port = _port()
    biller_port = _port()
    betty_port = _port()
    monkeypatch.setenv("BROWSER_TOKEN", "test-browser-token")
    monkeypatch.setenv("BROWSER_DRIVER", "playwright")
    monkeypatch.setenv("ALLOWED_HOSTS", "127.0.0.1")
    monkeypatch.setenv("SAMPLE_BILLER_HOST", "127.0.0.1")
    monkeypatch.setenv("SAMPLE_BILLER_ORIGIN", f"http://127.0.0.1:{biller_port}")
    browser_srv = _serve(browser_app, browser_port)
    biller_srv = _serve(biller_app, biller_port)
    holder = {"proc": _boot_process(tmp_path, stand, browser_port, biller_port, betty_port, False)}
    origin = f"http://localhost:{betty_port}"
    ports = (browser_port, biller_port, betty_port)
    play = None
    browser = None
    try:
        _wait_health(f"http://localhost:{betty_port}/api/health")
        play = playwright().start()
        choice = {"answer": "yes"}
        browser, context, page = open_browser(play, dialogs="leave", choice=choice)
        prepare(page)
        sign_in(page, origin)
        jobs = (
            ("ask", lambda: _mid_ask(page, stand, holder, tmp_path, ports)),
            (JOB_READ, lambda: _mid_read(page, choice, stand, holder, tmp_path, ports)),
            (JOB_BANK, lambda: _mid_bank(page, choice, stand, holder, tmp_path, ports)),
        )
        for name, run in jobs:
            try:
                result, detail, screen = run()
            except Exception as exc:
                result, detail, screen = "FAILED", _clip(exc, 180), _body(page)
                try:
                    holder["proc"] = _restart_betty(
                        holder["proc"], tmp_path, stand, browser_port, biller_port, betty_port,
                    )
                except Exception:
                    pass
            _note(situation, name, result, detail, screen)
    except Exception as exc:
        reason = _clip(exc, 180)
        for name in ("ask", JOB_READ, JOB_BANK):
            _note(situation, name, "FAILED", reason, "")
    finally:
        _stop_proc(holder["proc"])
        for server in (browser_srv, biller_srv):
            server.should_exit = True
        if browser is not None:
            try:
                browser.close()
            except Exception:
                pass
        if play is not None:
            try:
                play.stop()
            except Exception:
                pass
        stand.stop()
