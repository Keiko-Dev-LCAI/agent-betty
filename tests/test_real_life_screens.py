"""Situations 8, 10 and 11 for every job that already has a calm way.

The calm functions stay as they are. This file only calls them. A form is
measured while it is open, then the same function saves the record. Lock,
sign-out and a week later stay on that page: no reload and no new address.
"""

import json
import re
import time
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path

import pytest

from tests import real_life_kit as kit
from tests import real_life_w3 as w3
from tests import test_bill_read_page as bill_read
from tests import test_duplicate_page as harness
from tests import test_form_keep_page as form_keep
from playwright.sync_api import Locator, sync_playwright as real_sync_playwright

ROWS = Path("/tmp/ab-screens-rows.jsonl")
WIDTHS = ((390, 844), (1366, 768), (1920, 1080))
HOME = {"width": 1366, "height": 768}
WEEK_MS = 7 * 24 * 60 * 60 * 1000
LOCK_MS = 6 * 60 * 1000

MEASURE = r"""
(rootSelector) => {
  const root = rootSelector ? document.querySelector(rootSelector) : document.body;
  const scope = root || document.body;
  const faults = [];
  const seen = new Set();
  const add = (item) => {
    if (seen.has(item) || faults.length > 8) return;
    seen.add(item);
    faults.push(item);
  };
  const view = window.innerWidth;
  if (document.documentElement.scrollWidth > view + 2) add("the page is wider than the screen");
  const shown = (el) => {
    const style = getComputedStyle(el);
    if (style.display === "none" || style.visibility === "hidden") return false;
    const box = el.getBoundingClientRect();
    return box.width > 1 && box.height > 1;
  };
  const clipped = (el) => {
    let parent = el.parentElement;
    while (parent) {
      const style = getComputedStyle(parent);
      if ((style.overflowX === "auto" || style.overflowX === "scroll") && parent.scrollWidth > parent.clientWidth + 2) return true;
      parent = parent.parentElement;
    }
    return false;
  };
  for (const el of scope.querySelectorAll("button, a, input, select, textarea, label")) {
    if (!shown(el)) continue;
    const box = el.getBoundingClientRect();
    if ((box.right > view + 2 || box.left < -2) && !clipped(el)) {
      const name = (el.innerText || el.getAttribute("aria-label") || el.name || el.tagName || "").trim().slice(0, 40);
      add("over the edge: " + name);
    }
  }
  for (const el of scope.querySelectorAll("button, a.btn, .bottom-nav a")) {
    if (!shown(el)) continue;
    const style = getComputedStyle(el);
    const label = (el.innerText || "").trim().slice(0, 40);
    if (el.scrollWidth > el.clientWidth + 2 && style.overflowX !== "visible") add("a button clips a word: " + label);
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    let node;
    while ((node = walker.nextNode())) {
      const parts = node.textContent.split(/(\s+)/);
      let offset = 0;
      for (const part of parts) {
        if (part && !/^\s+$/.test(part)) {
          const range = document.createRange();
          range.setStart(node, offset);
          range.setEnd(node, offset + part.length);
          if (range.getClientRects().length > 1) add("a button breaks a word: " + part.slice(0, 40));
        }
        offset += part.length;
      }
    }
  }
  const boxes = [];
  for (const el of scope.querySelectorAll("button, a.btn, .bottom-nav a")) {
    if (!shown(el)) continue;
    boxes.push({ el, box: el.getBoundingClientRect(), name: (el.innerText || "").trim().slice(0, 24) });
  }
  for (let i = 0; i < boxes.length; i += 1) {
    for (let j = i + 1; j < boxes.length; j += 1) {
      const a = boxes[i];
      const b = boxes[j];
      if (a.el.contains(b.el) || b.el.contains(a.el)) continue;
      const overlapX = Math.min(a.box.right, b.box.right) - Math.max(a.box.left, b.box.left);
      const overlapY = Math.min(a.box.bottom, b.box.bottom) - Math.max(a.box.top, b.box.top);
      const gapX = Math.max(a.box.left, b.box.left) - Math.min(a.box.right, b.box.right);
      const gapY = Math.max(a.box.top, b.box.top) - Math.min(a.box.bottom, b.box.bottom);
      if (overlapY > 8 && gapX >= 0 && gapX < 1) add("buttons touch: " + a.name + " | " + b.name);
      if (overlapX > 8 && gapY >= 0 && gapY < 1) add("button rows touch: " + a.name + " | " + b.name);
    }
  }
  for (const input of scope.querySelectorAll('input[type="checkbox"], input[type="radio"]')) {
    if (!shown(input)) continue;
    const box = input.getBoundingClientRect();
    const label = input.closest("label");
    const font = label ? parseFloat(getComputedStyle(label).fontSize) || 16 : 16;
    if (box.width > 28 || box.height > 28 || box.height > font * 1.8) add("a check box is much bigger than its words");
  }
  return faults;
}
"""


def _safe(text) -> str:
    cleaned = harness._redact(str(text or ""))
    cleaned = re.sub(r'(value=")\d{4,12}(")', r"\1[pin]\2", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:700]


def _write(rows):
    with ROWS.open("a", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=True) + "\n")
            print(
                f"SCREEN {row['job']} | {row['situation']} | {row['result']} | {row.get('reason', '')}",
                flush=True,
            )


def _row(job, situation, result, reason=""):
    return {"job": job, "situation": situation, "result": result, "reason": _safe(reason)}


def _finish(rows):
    _write(rows)
    failed = [row for row in rows if row["result"] == "FAILED"]
    assert not failed, failed[0]["reason"]


@pytest.fixture(scope="session", autouse=True)
def _fresh_table():
    ROWS.write_text("", encoding="utf-8")
    yield


def _desk_pin():
    from tests.test_pay_e2e_page import LOGIN_PIN, PAY_PIN

    return LOGIN_PIN, PAY_PIN


def _field_values(page):
    try:
        return page.evaluate(
            """() => [...document.querySelectorAll("input, textarea, select")].map((el, index) => ({
              index, name: el.name || "", id: el.id || "", value: el.value || ""
            }))"""
        )
    except Exception:
        return []


def _restore_fields(page, rows):
    if not rows:
        return
    try:
        page.evaluate(
            """(rows) => {
              const fields = [...document.querySelectorAll("input, textarea, select")];
              for (const row of rows) {
                let el = row.id ? document.getElementById(row.id) : null;
                if (!el && row.name) el = document.querySelector(`[name="${CSS.escape(row.name)}"]`);
                if (!el) el = fields[row.index] || null;
                if (el && el.value !== row.value) el.value = row.value;
              }
            }""",
            rows,
        )
    except Exception:
        pass


def _measure(page, root=""):
    faults = []
    saved = _field_values(page)
    try:
        for width, height in WIDTHS:
            page.set_viewport_size({"width": width, "height": height})
            page.wait_for_timeout(150)
            found = page.evaluate(MEASURE, root)
            for item in found or []:
                labeled = f"{width}px: {item}"
                if labeled not in faults:
                    faults.append(labeled)
    except Exception as exc:
        faults.append("the measure failed: " + _safe(exc))
    finally:
        try:
            page.set_viewport_size(HOME)
            page.wait_for_timeout(200)
        except Exception:
            pass
        _restore_fields(page, saved)
    return faults


def _menu(page):
    return page.evaluate(
        """() => [...document.querySelectorAll('aside a[data-nav]')].map((a) => [
          a.getAttribute('data-nav') || '', (a.textContent || '').trim()
        ])"""
    )


def _kind(page):
    # A blank menu is still the desk. The links are checked by their text.
    if page.locator(".shell").count():
        return "desk"
    if page.locator("h1", has_text="Locked").count() and page.locator('[data-action="unlock"]').count():
        return "lock"
    if page.locator('[data-action="setup-save"], [data-action="setup-go"]').count():
        return "setup"
    if page.locator('[data-action="terms-continue"]').count():
        return "terms"
    if page.locator('[data-action="vault-sign"]').count():
        return "vault"
    if page.locator('[data-action="save-pins"]').count():
        return "pins"
    if page.locator('[data-action="pick-company"]').count():
        return "choose"
    if page.locator('[data-action="sign-in"]').count():
        return "landing"
    return "other"


def _place(page):
    try:
        return page.evaluate(
            """() => {
              const title = document.querySelector("h1");
              const buttons = [...document.querySelectorAll("button")]
                .map((btn) => (btn.innerText || "").trim())
                .filter(Boolean)
                .slice(0, 5);
              const problem = document.querySelector(".error, [role=alert]");
              const note = ((problem && problem.textContent) || "").trim().slice(0, 80);
              return (((title && title.textContent) || "").trim() + " | " + buttons.join(", ") + (note ? " | " + note : "")).slice(0, 220);
            }"""
        )
    except Exception as exc:
        return _safe(exc)


def _sign_here(page, login, pay):
    """Sign in on this document. No new load and no reload."""
    deadline = time.time() + 90
    sent_pin = False
    while time.time() < deadline:
        kind = _kind(page)
        if kind == "desk":
            return "desk"
        if kind == "setup":
            return "setup"
        if kind == "lock":
            if page.locator("text=Unlocking").count():
                page.wait_for_timeout(500)
                continue
            if not sent_pin:
                sent_pin = True
                page.locator('input[name="login_pin"]').fill(login)
                page.locator('[data-action="unlock"]').click()
                page.wait_for_timeout(800)
                continue
            sent_pin = False
            leave = page.locator('[data-action="log-off"]:visible')
            if leave.count():
                leave.first.evaluate("el => el.click()")
                page.locator('[data-action="sign-in"]').first.wait_for(timeout=20000)
            else:
                page.wait_for_timeout(500)
            continue
        if kind == "terms":
            count = page.locator('[data-action="terms-tick"]').count()
            for index in range(count):
                page.locator(f'[data-action="terms-tick"][data-i="{index}"]').click()
            page.locator('[data-action="terms-continue"]').click()
            page.wait_for_timeout(300)
            continue
        if kind == "vault":
            page.locator('[data-action="vault-sign"]').click()
            page.wait_for_timeout(300)
            continue
        if kind == "pins":
            page.locator('input[name="login_pin"]').fill(login)
            if pay and page.locator('input[name="pay_pin"]').count():
                page.locator('input[name="pay_pin"]').fill(pay)
            page.locator('[data-action="save-pins"]').click()
            page.wait_for_timeout(400)
            continue
        if kind == "choose":
            page.locator('[data-action="pick-company"]').first.click()
            page.wait_for_timeout(400)
            continue
        if kind == "landing":
            page.locator('[data-action="sign-in"]').first.click()
            page.wait_for_timeout(700)
            continue
        page.wait_for_timeout(400)
    return _kind(page)


def _saved(page, needle, nav, expect_bills, href=""):
    faults = []
    labels = _menu(page)
    if not labels:
        faults.append("the menu list is empty")
    elif any(not text for _name, text in labels):
        faults.append("a menu name is blank")
    link = page.locator(f'aside a[data-nav="{nav}"]')
    if link.count() and link.first.is_visible():
        link.first.click()
        page.wait_for_timeout(400)
    else:
        page.evaluate("(nav) => { location.hash = '#/' + nav; }", nav)
        page.wait_for_timeout(500)
    if href:
        kit.go(page, href)
    if isinstance(needle, _Person):
        try:
            page.wait_for_function(
                """(want) => [...document.querySelectorAll("#app [data-wallet]")].some((el) => {
                  return (el.getAttribute("data-wallet") || "").toLowerCase() === want;
                })""",
                arg=(needle.wallet or "").lower(),
                timeout=10000,
            )
        except Exception:
            faults.append("the saved record is not on the page")
    else:
        text = page.locator("#app").inner_text()
        needles = needle if isinstance(needle, (list, tuple)) else (needle,)
        if any(one not in text for one in needles) and "A draft is waiting" in text:
            review = page.get_by_role("link", name="Review")
            if review.count():
                review.first.click()
                page.wait_for_timeout(500)
                text = page.locator("#app").inner_text()
        for one in needles:
            if one not in text:
                faults.append("the saved record is not on the page")
    if expect_bills:
        here = page.evaluate("() => (location.hash || '').split('?')[0]")
        if here != "#/bills":
            bills = page.locator('aside a[data-nav="bills"]')
            if bills.count() and bills.first.is_visible():
                bills.first.click()
                page.wait_for_timeout(400)
            else:
                page.evaluate("() => { location.hash = '#/bills'; }")
                page.wait_for_timeout(500)
        heads = page.evaluate(
            """() => [...document.querySelectorAll("#app table.cards thead th")].map((th) => (th.textContent || "").trim())"""
        )
        if not heads or any(not item for item in heads):
            faults.append("a bill heading is blank")
        if page.locator("#app table.cards tbody tr").count() < 1:
            faults.append("the bill list has no rows")
    return faults


def _lock(page):
    page.clock.install()
    page.evaluate("() => window.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }))")
    page.clock.fast_forward(LOCK_MS)
    try:
        page.locator("h1", has_text="Locked").wait_for(timeout=20000)
        return ""
    except Exception:
        return "the screen did not lock after five quiet minutes | " + _place(page)


def _log_off(page):
    """Sign out on this document. Log off is in the Account menu, and on the lock screen."""
    button = page.locator('[data-action="log-off"]:visible')
    if not button.count():
        account = page.locator('[data-action="toggle-account"]:visible')
        if account.count():
            account.first.click()
            page.wait_for_timeout(300)
        button = page.locator('[data-action="log-off"]:visible')
    button.first.evaluate("el => el.click()")
    page.locator('[data-action="sign-in"]').first.wait_for(timeout=20000)


def _move_clock(days):
    import time_machine

    stack = time_machine.traveller_stack
    if not stack:
        raise AssertionError("the test clock is not running")
    stack[-1].shift(timedelta(days=days))


def _week(page, _clock):
    # A quiet week is not thousands of 20-second polls fired in one burst.
    page.evaluate(
        """() => {
          const real = window.fetch;
          window.__abFetch = real;
          window.fetch = () => Promise.reject(new Error("clock"));
        }"""
    )
    try:
        page.clock.fast_forward(WEEK_MS)
    finally:
        page.evaluate("() => { if (window.__abFetch) window.fetch = window.__abFetch; }")
    _move_clock(7)


def _shift_back(_clock, moved):
    if moved:
        _move_clock(-7)


def _after(page, job, needle, nav, expect_bills, login, pay, clock, href=""):
    """Situations 10 and 11. The page stays the same document."""
    rows = []
    moved = False
    try:
        try:
            before = _saved(page, needle, nav, expect_bills, href)
        except Exception as exc:
            before = ["the record was not there before the lock: " + _safe(exc)]
        lock_fault = _lock(page)
        opened = _sign_here(page, login, pay) if not lock_fault else ""
        try:
            after_lock = [] if lock_fault or opened != "desk" else _saved(page, needle, nav, expect_bills, href)
        except Exception as exc:
            after_lock = ["after the PIN the record could not be read: " + _safe(exc)]
        signed = ""
        after_out = []
        if not lock_fault and opened == "desk":
            try:
                _log_off(page)
                signed = _sign_here(page, login, pay)
                if signed == "desk":
                    after_out = _saved(page, needle, nav, expect_bills, href)
            except Exception as exc:
                signed = "error"
                after_out = [_safe(exc)]
        faults = []
        if before:
            faults.append("before the lock: " + "; ".join(before))
        if lock_fault:
            faults.append(lock_fault)
        elif opened == "setup":
            faults.append("Unlock opened Setup, not the desk")
        elif opened != "desk":
            faults.append("after the PIN the desk was not open | " + _place(page))
        elif after_lock:
            faults.append("after the PIN: " + "; ".join(after_lock))
        if not lock_fault and opened == "desk":
            if signed == "setup":
                faults.append("signing in again opened Setup, not the desk")
            elif signed != "desk":
                detail = _place(page)
                if after_out:
                    detail = detail + " | " + "; ".join(after_out)
                faults.append("signing in again did not open the desk | " + detail)
            elif after_out:
                faults.append("after signing in again: " + "; ".join(after_out))
        rows.append(_row(job, 10, "FAILED" if faults else "PASSED", "; ".join(faults)))
        if faults and (lock_fault or opened != "desk"):
            rows.append(_row(job, 11, "FAILED", "situation 10 did not leave the desk open"))
            return rows
        try:
            _week(page, clock)
            moved = True
            if _kind(page) == "desk":
                try:
                    _log_off(page)
                except Exception:
                    pass
            came = _sign_here(page, login, pay)
            later = _saved(page, needle, nav, expect_bills, href) if came == "desk" else []
            if came == "setup":
                reason = "a week later Unlock opened Setup, not the desk"
            elif came != "desk":
                reason = "a week later the desk was not open | " + _place(page)
            elif later:
                reason = "a week later: " + "; ".join(later)
            else:
                reason = ""
            rows.append(_row(job, 11, "FAILED" if reason else "PASSED", reason))
        except Exception as exc:
            rows.append(_row(job, 11, "FAILED", _safe(exc)))
    finally:
        _shift_back(clock, moved)
    return rows


def _skip_tour(page):
    try:
        page.locator('[data-action="tour-skip"]').first.wait_for(state="visible", timeout=1500)
        kit.press(page, '[data-action="tour-skip"]')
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


def _show(record, needle):
    if callable(needle):
        shown = needle(record)
        if not shown:
            raise AssertionError("the calm way returned a different record")
        return shown
    if needle not in json.dumps(record):
        raise AssertionError("the calm way returned a different record")
    return needle


def _open_desk(monkeypatch, tmp_path):
    servers, origin = kit.boot(monkeypatch, tmp_path)
    kit.wait_up(origin)
    choice = {"answer": "no"}
    play = kit.playwright().start()
    browser, _context, page = kit.open_browser(play, dialogs="leave", choice=choice)
    kit.prepare(page)
    page.goto(origin + "/", wait_until="domcontentloaded")
    _skip_tour(page)
    kit.sign_in(page, origin)
    return servers, play, browser, page, choice


def _reload_desk(page, login):
    """Drop an unsaved form. Situation 10 does not use this."""
    page.reload(wait_until="domcontentloaded")
    page.wait_for_function(
        """() => {
          const text = document.body ? document.body.innerText : "";
          if (text.includes("Connecting") || text.includes("reaching its server")) return false;
          return !!(document.querySelector('[data-action="unlock"]') || document.querySelector('aside a[data-nav="bills"]'));
        }""",
        timeout=20000,
    )
    if page.locator('[data-action="unlock"]').count() and not page.locator('aside a[data-nav="bills"]').count():
        page.locator('input[name="login_pin"]').fill(login)
        page.locator('[data-action="unlock"]').click()
        page.locator('aside a[data-nav="bills"]').first.wait_for(state="visible", timeout=60000)


def _fill_new_bill(page):
    kit.menu(page, "bills")
    kit.go(page, "#/bill/new")
    page.locator('input[name="invoice_number"]').first.wait_for(state="visible", timeout=10000)
    page.locator('select[name="vendor_id"]').select_option(label="Northpier Dairy Co-op")
    page.locator('input[name="invoice_number"]').fill("RL-4401")
    page.locator('input[name="amount"]').fill("40.00")
    for field, value in (("invoice_date", "2026-12-01"), ("date_received", "2026-12-02"), ("due_date", "2026-12-20")):
        box = page.locator(f'input[name="{field}"]')
        if box.count() and not box.input_value():
            box.fill(value)


def _close_desk(servers, play, browser):
    try:
        browser.close()
    finally:
        try:
            play.stop()
        finally:
            kit.stop(servers)


@contextmanager
def _watch_press(mark, holder):
    real = kit.press

    def wrapped(page, selector, timeout=20000):
        if mark in selector and not holder.get("done"):
            holder["faults"] = _measure(page)
            holder["done"] = True
        return real(page, selector, timeout)

    kit.press = wrapped
    try:
        yield
    finally:
        kit.press = real


@contextmanager
def _measure_save(mark, root, holder):
    """Measure the open form, then send the save without a locator click."""
    real = kit.press

    def wrapped(page, selector, timeout=20000):
        if mark in selector and not holder.get("done"):
            holder["faults"] = _measure(page, root)
            holder["done"] = True
        return real(page, selector, timeout)

    kit.press = wrapped
    try:
        yield
    finally:
        kit.press = real


@contextmanager
def _watch_confirm(mark, holder):
    real = kit.confirm_run_pin

    def wrapped(page, button, field, presses=1):
        if mark in button and not holder.get("done"):
            holder["faults"] = _measure(page)
            holder["done"] = True
        return real(page, button, field, presses)

    kit.confirm_run_pin = wrapped
    try:
        yield
    finally:
        kit.confirm_run_pin = real


def test_confirm_watcher_keeps_the_press_count():
    """Pay and autopay pass how many times the PIN is entered. The watcher must take that too."""
    seen = []

    def fake(page, button, field, presses=1):
        seen.append(presses)

    original = kit.confirm_run_pin
    kit.confirm_run_pin = fake
    try:
        with _watch_confirm("pay-confirm", {}):
            kit.confirm_run_pin(None, '[data-action="pay-confirm"]', "field", 2)
            kit.confirm_run_pin(None, '[data-action="autopay-confirm"]', "field", 3)
    finally:
        kit.confirm_run_pin = original
    assert seen == [2, 3]


class _Person:
    """A saved person. The address stays out of the result lines."""

    def __init__(self, wallet):
        self.wallet = wallet


class _Park:
    def __init__(self):
        self.page = None
        self.browsers = []
        self.play_cms = []
        self.servers = []
        self.person = None
        self.faults = None
        self.measured = False
        self.wallet = ""


def _release(park):
    for browser in park.browsers:
        try:
            browser._ab_close()
        except Exception:
            pass
    for cm in park.play_cms:
        try:
            cm.__exit__(None, None, None)
        except Exception:
            pass
    for server in park.servers:
        try:
            server.should_exit = True
        except Exception:
            pass
    real_stop = getattr(park, "real_stop", None)
    if real_stop is None:
        return
    for servers in getattr(park, "stop_lists", []):
        try:
            real_stop(servers)
        except Exception:
            pass


@contextmanager
def _hold_owned(park):
    """Keep a calm function's browser and server up after it returns."""
    real_launch = form_keep._launch
    real_open = kit.open_browser
    real_stop = kit.stop
    real_play = kit.playwright
    real_sync = real_sync_playwright
    real_person = harness._person
    real_serve = harness._serve
    real_draft = bill_read._open_draft
    real_files = Locator.set_input_files
    real_select = Locator.select_option
    real_eval = Locator.evaluate
    real_w3_sync = w3.sync_playwright
    real_w3_launch = w3._launch
    real_w3_draft = w3._open_draft

    def sync_hold():
        cm = real_sync()

        class _Hold:
            def __enter__(self):
                return cm.__enter__()

            def __exit__(self, exc_type, exc, tb):
                park.play_cms.append(cm)
                return False

            def start(self):
                # The desk's own browser calls start(). That browser has to launch.
                return real_sync().start()

        return _Hold()

    def launch(play):
        browser = real_launch(play)
        browser._ab_close = browser.close

        def close():
            if browser not in park.browsers:
                park.browsers.append(browser)

        browser.close = close
        real_context = browser.new_context

        def new_context(*args, **kwargs):
            context = real_context(*args, **kwargs)
            real_page = context.new_page

            def new_page(*page_args, **page_kwargs):
                page = real_page(*page_args, **page_kwargs)
                park.page = page
                return page

            context.new_page = new_page
            return context

        browser.new_context = new_context
        return browser

    def open_browser(*args, **kwargs):
        browser, context, page = real_open(*args, **kwargs)
        browser._ab_close = browser.close

        def close():
            if browser not in park.browsers:
                park.browsers.append(browser)

        browser.close = close
        park.page = page
        return browser, context, page

    def stop(servers):
        park.stop_lists.append(servers)

    def person():
        made = real_person()
        park.person = made
        return made

    def serve(app, port):
        server = real_serve(app, port)
        park.servers.append(server)

        class _HoldServer:
            def __setattr__(self, name, value):
                if name == "should_exit" and value:
                    return
                setattr(server, name, value)

            def __getattr__(self, name):
                return getattr(server, name)

        return _HoldServer()

    def open_draft(page, name):
        real_draft(page, name)
        if not park.measured:
            park.faults = _measure(page, 'form:has(input[name="invoice_number"])')
            park.measured = True

    def set_input_files(self, *args, **kwargs):
        result = real_files(self, *args, **kwargs)
        try:
            ident = self.evaluate("el => el.id")
        except Exception:
            ident = ""
        if ident == "reconcile-file" and not park.measured:
            self.page.locator('[data-action="reconcile-confirm"]').wait_for(timeout=20000)
            park.faults = _measure(self.page, "#app")
            park.measured = True
        return result

    def select_option(self, *args, **kwargs):
        result = real_select(self, *args, **kwargs)
        try:
            ident = self.evaluate("el => el.id")
        except Exception:
            ident = ""
        if ident == "paper-drawer" and not park.measured:
            park.faults = _measure(self.page, "#app")
            park.measured = True
        return result

    def evaluate(self, expression, arg=None):
        try:
            marker = real_eval(self, "el => el.getAttribute('data-action')")
        except Exception:
            marker = ""
        root = (getattr(park, "measure_on", None) or {}).get(marker or "")
        if root and not park.measured:
            if marker == "invite":
                park.wallet = real_eval(
                    self,
                    """el => {
                      const form = el.closest("form") || document;
                      const box = form.querySelector('input[name="wallet"]');
                      return box ? box.value : "";
                    }""",
                )
            park.faults = _measure(self.page, root)
            park.measured = True
        if arg is None:
            return real_eval(self, expression)
        return real_eval(self, expression, arg)

    park.stop_lists = []
    park.real_stop = real_stop
    import playwright.sync_api as sync_api

    kit.open_browser = open_browser
    kit.stop = stop
    kit.playwright = sync_hold
    form_keep._launch = launch
    harness._person = person
    harness._serve = serve
    bill_read._open_draft = open_draft
    Locator.set_input_files = set_input_files
    Locator.select_option = select_option
    Locator.evaluate = evaluate
    sync_api.sync_playwright = sync_hold
    # The picture calm way bound these names when its file loaded.
    w3.sync_playwright = sync_hold
    w3._launch = launch
    w3._open_draft = open_draft
    try:
        yield park
    finally:
        kit.open_browser = real_open
        kit.stop = real_stop
        kit.playwright = real_play
        form_keep._launch = real_launch
        harness._person = real_person
        harness._serve = real_serve
        bill_read._open_draft = real_draft
        w3.sync_playwright = real_w3_sync
        w3._launch = real_w3_launch
        w3._open_draft = real_w3_draft
        Locator.set_input_files = real_files
        Locator.select_option = real_select
        Locator.evaluate = real_eval
        sync_api.sync_playwright = real_sync


def _form_ready(record):
    if record.get("listed") and record.get("host") == "127.0.0.1" and int(record.get("fields") or 0) > 0:
        return "127.0.0.1"
    return ""


def test_screen_fill_form(monkeypatch, tmp_path, request):
    rows = _owned(
        monkeypatch,
        tmp_path,
        request,
        "Fill a form",
        w3.fill_form_to_the_end,
        _form_ready,
        "history",
        True,
        "",
        {"form-submit": 'form:has([data-action="form-submit"])'},
    )
    _finish(rows)


def test_screen_tour(monkeypatch, tmp_path):
    job = "First visit and tour"
    rows = []
    holder = {}
    real_eval = Locator.evaluate

    def evaluate(self, expression, arg=None):
        try:
            marker = real_eval(self, "el => el.getAttribute('data-action')")
        except Exception:
            marker = ""
        result = real_eval(self, expression) if arg is None else real_eval(self, expression, arg)
        if marker == "start-tour" and not holder.get("done"):
            self.page.locator(".tour-tip").first.wait_for(timeout=10000)
            holder["faults"] = _measure(self.page, ".tour-tip")
            holder["done"] = True
            self.page.reload(wait_until="domcontentloaded")
            self.page.locator(".tour-tip").first.wait_for(timeout=10000)
        return result

    Locator.evaluate = evaluate
    try:
        record = w3.take_the_first_visit(monkeypatch, tmp_path)
        if record.get("offer") != "Sign in to use your own company" or not record.get("finished"):
            raise AssertionError("the tour did not finish")
        faults = holder.get("faults")
        if faults is None:
            rows.append(_row(job, 8, "FAILED", "the tour tip was not open to measure"))
        else:
            rows.append(_row(job, 8, "FAILED" if faults else "PASSED", "; ".join(faults)))
    except Exception as exc:
        rows.append(_row(job, 8, "FAILED", _safe(exc)))
    finally:
        Locator.evaluate = real_eval
    rows.append(_row(job, 10, "NOT WALKED", "the tour ends before a company exists, so there is no desk to lock"))
    rows.append(_row(job, 11, "NOT WALKED", "the tour ends before a company exists, so there is no desk to lock"))
    _finish(rows)


def test_screen_approve(monkeypatch, tmp_path, request):
    job = "Approve"

    def call(page, choice):
        return kit.approve_bill(page, choice)

    rows = []
    login, pay = _desk_pin()
    servers = play = browser = None
    try:
        servers, play, browser, page, choice = _open_desk(monkeypatch, tmp_path)
        _fill_new_bill(page)
        faults = _measure(page, 'form:has(input[name="invoice_number"])')
        _reload_desk(page, login)
        record = call(page, choice)
        if record.get("invoice") != "RL-4401":
            raise AssertionError("approve did not store RL-4401")
        rows.append(_row(job, 8, "FAILED" if faults else "PASSED", "; ".join(faults or [])))
        rows.extend(_after(page, job, "RL-4401", "bills", True, login, pay, request.config._ab_clock))
    except Exception as exc:
        done = {row["situation"] for row in rows}
        for situation in (8, 10, 11):
            if situation not in done:
                rows.append(_row(job, situation, "FAILED", _safe(exc)))
    finally:
        if browser is not None:
            _close_desk(servers, play, browser)
    _finish(rows)


def test_screen_pay(monkeypatch, tmp_path, request):
    job = "Pay"
    holder = {}
    rows = []
    login, pay = _desk_pin()
    servers = play = browser = None
    try:
        servers, play, browser, page, _choice = _open_desk(monkeypatch, tmp_path)
        with _watch_confirm("pay-confirm", holder):
            record = kit.pay_to_stamp(page)
        if record.get("invoice") != "ND-1042" or record.get("status") != "Paid":
            raise AssertionError("pay did not stamp ND-1042")
        faults = holder.get("faults")
        rows.append(
            _row(job, 8, "FAILED" if faults else "PASSED", "; ".join(faults or []) if faults is not None else "the pay form was not open to measure")
        )
        if faults is None:
            rows[-1] = _row(job, 8, "FAILED", "the pay form was not open to measure")
        rows.extend(_after(page, job, "ND-1042", "bills", True, login, pay, request.config._ab_clock))
    except Exception as exc:
        done = {row["situation"] for row in rows}
        for situation in (8, 10, 11):
            if situation not in done:
                rows.append(_row(job, situation, "FAILED", _safe(exc)))
    finally:
        if browser is not None:
            _close_desk(servers, play, browser)
    _finish(rows)


def test_screen_autopay(monkeypatch, tmp_path, request):
    job = "Autopay on"
    holder = {}
    rows = []
    login, pay = _desk_pin()
    servers = play = browser = None
    try:
        servers, play, browser, page, _choice = _open_desk(monkeypatch, tmp_path)
        with _watch_confirm("autopay-confirm", holder):
            record = kit.turn_autopay_on(page)
        if record.get("autopay") != "on":
            raise AssertionError("autopay did not turn on")
        faults = holder.get("faults")
        rows.append(_row(job, 8, "FAILED" if faults else "PASSED", "; ".join(faults or [])))
        if faults is None:
            rows[-1] = _row(job, 8, "FAILED", "the autopay form was not open to measure")
        rows.extend(
            _after(
                page,
                job,
                "Biller autopay: on",
                "bills",
                True,
                login,
                pay,
                request.config._ab_clock,
                "#/vendor/v-dairy",
            )
        )
    except Exception as exc:
        done = {row["situation"] for row in rows}
        for situation in (8, 10, 11):
            if situation not in done:
                rows.append(_row(job, situation, "FAILED", _safe(exc)))
    finally:
        if browser is not None:
            _close_desk(servers, play, browser)
    _finish(rows)


def test_screen_ask(monkeypatch, tmp_path, request):
    job = "Ask"
    holder = {}
    rows = []
    login, pay = _desk_pin()
    question = "How many bills are still open?"
    servers = play = browser = None
    try:
        servers, play, browser, page, _choice = _open_desk(monkeypatch, tmp_path)
        kit.press(page, '[data-action="ask-open"]')
        page.locator('aside.ask-panel input[name="question"]').fill(question)
        faults = _measure(page, "aside.ask-panel")
        _reload_desk(page, login)
        record = kit.ask_betty(page, question)
        if record.get("question") != question:
            raise AssertionError("the question was not stored")
        rows.append(_row(job, 8, "FAILED" if faults else "PASSED", "; ".join(faults or [])))
        rows.extend(_after(page, job, "Asked Betty", "log", True, login, pay, request.config._ab_clock))
    except Exception as exc:
        done = {row["situation"] for row in rows}
        for situation in (8, 10, 11):
            if situation not in done:
                rows.append(_row(job, situation, "FAILED", _safe(exc)))
    finally:
        if browser is not None:
            _close_desk(servers, play, browser)
    _finish(rows)


def test_screen_helper(monkeypatch, tmp_path, request):
    job = "A helper makes a draft"
    holder = {}
    rows = []
    login, pay = _desk_pin()
    servers = play = browser = None
    try:
        servers, play, browser, page, _choice = _open_desk(monkeypatch, tmp_path)
        # Adding the template already saves the helper, so the calm way has to be the one that adds it.
        with _measure_save("helper-site-draft", "form:has(textarea[name='site_new'])", holder):
            record = kit.save_helper_draft(page)
        if record.get("words") != "Open until 6.":
            raise AssertionError("the helper draft was not stored")
        faults = holder.get("faults")
        rows.append(_row(job, 8, "FAILED" if faults else "PASSED", "; ".join(faults or [])))
        if faults is None:
            rows[-1] = _row(job, 8, "FAILED", "the helper form was not open to measure")
        rows.extend(_after(page, job, "Open until 6.", "helpers", True, login, pay, request.config._ab_clock))
    except Exception as exc:
        done = {row["situation"] for row in rows}
        for situation in (8, 10, 11):
            if situation not in done:
                rows.append(_row(job, situation, "FAILED", _safe(exc)))
    finally:
        if browser is not None:
            _close_desk(servers, play, browser)
    _finish(rows)


def _owned(monkeypatch, tmp_path, request, job, call, needle, nav, expect_bills, href="", measure_on=None):
    rows = []
    park = _Park()
    park.measure_on = measure_on or {}
    try:
        with _hold_owned(park):
            record = call(monkeypatch, tmp_path)
        shown = _show(record, needle)
        if getattr(park, "wallet", ""):
            shown = _Person(park.wallet)
        page = park.page
        if page is None:
            raise AssertionError("the page was closed before the situations")
        faults = park.faults
        rows.append(_row(job, 8, "FAILED" if faults else "PASSED", "; ".join(faults or [])))
        if faults is None:
            rows[-1] = _row(job, 8, "FAILED", "the form was not open to measure")
        login, pay = _desk_pin()
        if park.person:
            login = park.person["login"]
            pay = park.person["pay"]
        page.set_viewport_size(HOME)
        rows.extend(_after(page, job, shown, nav, expect_bills, login, pay, request.config._ab_clock, href))
    except Exception as exc:
        done = {row["situation"] for row in rows}
        for situation in (8, 10, 11):
            if situation not in done:
                rows.append(_row(job, situation, "FAILED", _safe(exc)))
    finally:
        _release(park)
    return rows


def test_screen_pdf(monkeypatch, tmp_path, request):
    rows = _owned(
        monkeypatch,
        tmp_path,
        request,
        "Read a bill from a PDF",
        kit.read_bill_from_pdf,
        "HS-1001",
        "bills",
        True,
    )
    _finish(rows)


def test_screen_picture(monkeypatch, tmp_path, request):
    rows = _owned(
        monkeypatch,
        tmp_path,
        request,
        "Read a bill from a picture",
        w3.read_bill_from_picture,
        "HS2202",
        "bills",
        True,
    )
    _finish(rows)


def test_screen_paper(monkeypatch, tmp_path, request):
    rows = _owned(
        monkeypatch,
        tmp_path,
        request,
        "A paper goes into a drawer",
        w3.put_paper_in_a_drawer,
        "Shop lease",
        "papers",
        False,
    )
    _finish(rows)


def _bank_needle(record):
    invoice = record.get("invoice") or ""
    if not record.get("listed") or not invoice:
        return ""
    return (invoice, "Confirmed")


def _desk_ready(record):
    if record.get("listed"):
        return "ND-1042"
    return ""


def test_screen_sign_in(monkeypatch, tmp_path, request):
    rows = _owned(
        monkeypatch,
        tmp_path,
        request,
        "Sign in and set up",
        w3.sign_in_to_the_desk,
        _desk_ready,
        "bills",
        True,
        "",
        {"save-pins": 'form:has(input[name="login_pin"])'},
    )
    _finish(rows)


def _invite_ready(record):
    if record.get("listed") and record.get("after") == record.get("before", 0) + 1:
        return "invite"
    return ""


def test_screen_invite(monkeypatch, tmp_path, request):
    rows = _owned(
        monkeypatch,
        tmp_path,
        request,
        "Invite a person",
        w3.invite_a_person,
        _invite_ready,
        "team",
        True,
        "",
        {"invite": 'form:has(input[name="wallet"])'},
    )
    _finish(rows)


def test_screen_vendor(monkeypatch, tmp_path, request):
    rows = _owned(
        monkeypatch,
        tmp_path,
        request,
        "Add a vendor",
        w3.add_a_vendor,
        "Harbor Reed Supply",
        "bills",
        True,
        "#/vendors",
        {"save-vendor": 'form:has(input[name="legal_name"])'},
    )
    _finish(rows)


def test_screen_hand_bill(monkeypatch, tmp_path, request):
    rows = _owned(
        monkeypatch,
        tmp_path,
        request,
        "Add a bill by hand",
        w3.add_a_bill,
        "GL-7711",
        "bills",
        True,
        "",
        {"save-bill": 'form:has(input[name="invoice_number"])'},
    )
    _finish(rows)


def test_screen_message(monkeypatch, tmp_path, request):
    rows = _owned(
        monkeypatch,
        tmp_path,
        request,
        "Write a message",
        w3.write_a_message,
        "The flour arrives Tuesday.",
        "messages",
        True,
        "",
        {"message-send": 'form:has(textarea[name="text"])'},
    )
    _finish(rows)


def test_screen_bank(monkeypatch, tmp_path, request):
    rows = _owned(
        monkeypatch,
        tmp_path,
        request,
        "Match a bank file",
        w3.match_bank_file,
        _bank_needle,
        "reconcile",
        True,
    )
    _finish(rows)
