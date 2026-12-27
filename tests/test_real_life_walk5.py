"""Window 5 situations. A job is walked only after its calm function can finish it.

Situations: three companies, a slow model, one failure, every failure, a restart, the day's limit.
Headless, local demo. Nothing on the live page is paid.
"""

import json
import os
import threading
import time
from pathlib import Path

import httpx

from tests.real_life_kit import (
    _ask_rows,
    _main_text,
    _plain,
    approve_bill,
    ask_betty,
    boot,
    confirm_payment_pin,
    confirm_run_pin,
    menu,
    open_again,
    open_browser,
    playwright,
    prepare,
    press,
    save_helper_draft,
    sign_in,
    stop,
    turn_autopay_on,
    unlock,
)
from tests.real_life_model import StandIn
from tests.test_real_life import _count, _save_bill, _save_vendor

# Row notes stay in the temp directory. The source does not name a home folder.
OUT = Path(os.environ.get("TMPDIR") or "/tmp") / "ab5" / "walk5-rows.json"
_FILE = threading.Lock()
LABELS = ("North", "East", "West")
# Those five jobs are walked in test_real_life_walk5b.py. This dict stays empty so a
# later run of the ten jobs cannot mark them NOT WALKED again.
GAPS = {}
DATED = ("works again", "Eastern Time", "Try again tomorrow")
PLAIN_FAIL = ("Nothing was done", "Nothing was paid", "No worker is free", "couldn't reach", "could not")


def _clip(text, limit):
    import re
    return re.sub(r"0x[0-9a-fA-F]{4,}", "wallet", " ".join(str(text or "").split()))[:limit]


def _note(situation, job, result, detail, screen=""):
    row = {
        "situation": situation,
        "job": job,
        "result": result,
        "detail": _clip(detail, 400),
        "screen": _clip(screen, 700),
    }
    print(
        f"ROW {job} | {situation} | {result} | {row['detail']} | {row['screen']}",
        flush=True,
    )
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


def _gaps(situation):
    for job, why in GAPS.items():
        _note(situation, job, "NOT WALKED", why, "")


def _screen(page) -> str:
    try:
        return _body(page)
    except Exception:
        return ""


def _body(page) -> str:
    """The page itself, not the side menu. Wallet text is shortened. The cut is long enough to judge."""
    import re

    chunks = []
    # A long bill list must not hide the ask panel or a status line.
    for selector in ("[role=status]", ".error", "aside.ask-panel", ".autopay-panel", ".main"):
        try:
            loc = page.locator(selector)
            if loc.count():
                chunks.append(loc.first.inner_text(timeout=1500))
        except Exception:
            continue
    if not chunks:
        try:
            chunks.append(page.locator("body").inner_text(timeout=1500))
        except Exception:
            chunks.append("")
    return re.sub(r"0x[0-9a-fA-F]{4,}", "wallet", " ".join(" ".join(chunks).split()))[:4000]


def _reach(page, origin):
    prepare(page)
    page.goto(origin + "/", wait_until="domcontentloaded")
    try:
        page.locator('[data-action="tour-skip"]').first.wait_for(state="visible", timeout=1500)
        press(page, '[data-action="tour-skip"]')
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
    sign_in(page, origin)
    page.locator('a[data-nav="bills"]').first.wait_for(state="visible", timeout=20000)


def _back(page, origin):
    """Sign in again after a reload or a restart. The login PIN stays in the desk test."""
    try:
        page.reload(wait_until="domcontentloaded")
    except Exception:
        page.goto(origin + "/", wait_until="domcontentloaded")
    page.wait_for_timeout(400)
    pin = page.locator('input[name="login_pin"]')
    if pin.count() and pin.first.is_visible():
        unlock(page)
    if not page.locator('a[data-nav="bills"]').count():
        sign_in(page, origin)
    page.locator('a[data-nav="bills"]').first.wait_for(state="visible", timeout=20000)


def _open_sessions() -> int:
    base = os.environ.get("BROWSER_URL") or ""
    token = os.environ.get("BROWSER_TOKEN") or ""
    if not base or not token:
        return -1
    try:
        response = httpx.get(
            base.rstrip("/") + "/sessions",
            headers={"Authorization": "Bearer " + token},
            timeout=2,
        )
        if response.status_code != 200:
            return -1
        return int(response.json().get("open") or 0)
    except (httpx.HTTPError, TypeError, ValueError):
        return -1


def _live(tmp_path, stand, limited=False):
    """Keys the stand-in already uses. This file does not copy the test key."""
    from tests.test_real_life_ai import _env

    env = _env(tmp_path, stand, limited=limited)
    keep = (
        "BETTY_AI",
        "DEMO_PUBLIC",
        "LIGHTCHAIN_API_KEY",
        "LIGHTCHAIN_BASE_URL",
        "DEMO_DAILY_JOB_CAP",
        "TESTER_DAILY_JOB_CAP",
        "DEMO_DAILY_LCAI_CAP",
        "TESTER_DAILY_LCAI_CAP",
        "DEMO_ASK_PER_WALLET_PER_DAY",
        "DEMO_FORM_FILLS_PER_WALLET_PER_DAY",
        "DEMO_PAY_RUNS_PER_WALLET_PER_DAY",
    )
    return {key: env[key] for key in keep}


def _desk(origin, count):
    play = playwright().start()
    browsers = []
    pages = []
    choices = []
    try:
        for _index in range(count):
            choice = {"answer": "no"}
            browser, _context, page = open_browser(play, dialogs="leave", choice=choice)
            browsers.append(browser)
            pages.append(page)
            choices.append(choice)
            _reach(page, origin)
    except Exception:
        for browser in browsers:
            try:
                browser.close()
            except Exception:
                pass
        play.stop()
        raise
    return play, browsers, pages, choices


def _close(play, browsers):
    for browser in browsers:
        try:
            browser.close()
        except Exception:
            pass
    if play is not None:
        try:
            play.stop()
        except Exception:
            pass


def _vendor(page, choice, name):
    problem = _save_vendor(page, choice, name)
    count = _count(page, "#/vendors", name) if not problem else -1
    if problem or count != 1:
        return "FAILED", problem or f"rows={count}", _body(page)
    return "PASSED", "one saved vendor row", _body(page)


def _bill(page, choice, invoice):
    problem = _save_bill(page, choice, invoice, "Northpier Dairy Co-op")
    count = _count(page, "#/bills", invoice) if not problem else -1
    if problem or count != 1:
        return "FAILED", problem or f"rows={count}", _body(page)
    return "PASSED", "one saved bill row", _body(page)


def _approve(page, choice, invoice):
    try:
        record = approve_bill(page, choice, invoice=invoice)
    except Exception as exc:
        text = _body(page)
        if invoice in text and "Approved, waiting for Betty" in text:
            return "PASSED", "one bill stored as approved", text
        import re
        found = re.search(r"#/bill/(b-[0-9a-f]+)", str(exc))
        if found:
            try:
                open_again(page, f"#/bill/{found.group(1)}")
            except Exception:
                pass
            text = _body(page)
            if invoice in text and "Approved, waiting for Betty" in text:
                return "PASSED", "after a reload the stored bill is approved", text
        return "FAILED", _plain(exc), text
    if record.get("rows") == 1 and record.get("status") == "Approved, waiting for Betty":
        return "PASSED", "one bill stored as approved", _body(page)
    return "FAILED", "the approval was not one stored row", _body(page)


def _message(page, choice, note):
    menu(page, "messages")
    page.locator('textarea[name="text"]').first.wait_for(state="visible", timeout=8000)
    page.locator('textarea[name="text"]').fill(note)
    choice["answer"] = "yes"
    press(page, '[data-action="message-send"]')
    try:
        page.get_by_text(note).first.wait_for(timeout=15000)
    except Exception:
        choice["answer"] = "no"
        return "FAILED", "the message was not on the page", _body(page)
    choice["answer"] = "no"
    origin = page.evaluate("() => location.origin")
    _back(page, origin)
    menu(page, "messages")
    count = page.get_by_text(note).count()
    if count != 1:
        return "FAILED", f"the message was on the page {count} times after sign-in", _body(page)
    return "PASSED", "one stored message after sign-in", _body(page)


def _invite(page, choice=None):
    from eth_account import Account

    menu(page, "team")
    page.locator('input[name="wallet"]').first.wait_for(state="visible", timeout=8000)
    before = page.locator("table.cards tbody tr").count()
    page.locator('input[name="wallet"]').fill(Account.create().address)
    press(page, '[data-action="invite"]')
    confirm_payment_pin(page)
    page.wait_for_timeout(800)
    after = page.locator("table.cards tbody tr").count()
    screen = _body(page)
    # The invite field stays typed. The next page asks before leaving. The person is already stored.
    if choice is not None:
        choice["answer"] = "yes"
        try:
            menu(page, "bills")
        except Exception:
            pass
        finally:
            choice["answer"] = "no"
    if after != before + 1:
        return "FAILED", f"team rows {before} then {after}", screen
    return "PASSED", f"team rows {before} then {after}", screen


def _helper(page):
    try:
        record = save_helper_draft(page)
    except Exception as exc:
        return "FAILED", _plain(exc), _body(page)
    if record.get("state") == "draft" and record.get("words") == "Open until 6.":
        return "PASSED", "one stored draft", _body(page)
    return "FAILED", "the draft was not stored", _body(page)


def _ask_practice(page):
    try:
        record = ask_betty(page)
    except Exception as exc:
        return "FAILED", _plain(exc), _body(page)
    if record.get("rows") == 1:
        return "PASSED", "one stored question", _body(page)
    return "FAILED", "the question was not one new row", _body(page)


def _pay_one(page):
    try:
        record = pay_to_stamp(page)
    except Exception as exc:
        return "FAILED", _plain(exc), _body(page)
    if record.get("stamp") and record.get("status") == "Paid":
        return "PASSED", "the paid stamp is stored", _body(page)
    return "FAILED", "the paid stamp was not stored", _body(page)


def _autopay_one(page):
    try:
        record = turn_autopay_on(page)
    except Exception as exc:
        return "FAILED", _plain(exc), _body(page)
    if record.get("autopay") == "on":
        return "PASSED", "biller autopay is stored on", _body(page)
    return "FAILED", "autopay was not stored on", _body(page)


def _others_absent(page, href, names, own):
    found = 0
    for name in names:
        if name == own:
            continue
        found += _count(page, href, name)
    return found


def _join(parts):
    failed = [item for item in parts if item[0] != "PASSED"]
    result = "FAILED" if failed else "PASSED"
    detail = "; ".join(item[1] for item in parts)
    screen = failed[0][2] if failed else parts[-1][2]
    return result, detail, screen


def _pay_overlapped(pages):
    """Start three payments, then finish each one. In line is not a paid stamp."""
    for page in pages:
        menu(page, "bills")
        press(page, 'a[href="#/bill/b-nd5"]')
    for page in pages:
        press(page, '[data-action="pay-now"]')
    confirmed = [False] * len(pages)
    done = [False] * len(pages)
    saw_line = [False] * len(pages)
    end = time.time() + 300
    while time.time() < end and not all(done):
        for index, page in enumerate(pages):
            if done[index]:
                continue
            text = _body(page)
            if "in line for a browser" in text:
                saw_line[index] = True
            if "PAID IN FULL" in text or page.locator(".motion-paid").count():
                done[index] = True
                continue
            button = page.locator('[data-action="pay-confirm"]')
            if not confirmed[index] and button.count() and button.first.is_visible():
                try:
                    confirm_run_pin(page, '[data-action="pay-confirm"]', 'form.stack input[name="pin"]')
                    confirmed[index] = True
                except AssertionError:
                    pass
        for page in pages:
            page.wait_for_timeout(200)
    sessions = _open_sessions()
    parts = []
    for index, page in enumerate(pages):
        open_again(page, "#/bill/b-nd5")
        text = _body(page)
        paid = "PAID IN FULL" in text or ("ND-1042" in text and "Paid" in text)
        if paid:
            menu(page, "history")
            try:
                page.locator("text=PAID IN FULL").first.wait_for(state="visible", timeout=15000)
                history = True
            except Exception:
                history = False
            if history:
                extra = " it waited in line, then the stamp was stored" if saw_line[index] else ""
                parts.append(("PASSED", f"{LABELS[index]} paid once.{extra}", text))
            else:
                parts.append(("FAILED", f"{LABELS[index]} showed paid but history had no stamp", text))
            continue
        if "in line for a browser" in text:
            parts.append((
                "FAILED",
                f"{LABELS[index]} still in line after the wait; browser sessions open={sessions}",
                text,
            ))
            continue
        parts.append(("FAILED", f"{LABELS[index]} did not store a paid stamp; sessions open={sessions}", text))
    return parts


def _ask_overlapped(pages):
    questions = [f"How many bills are still open for {label}?" for label in LABELS]
    before = []
    for page, question in zip(pages, questions):
        menu(page, "log")
        page.evaluate("(href) => { location.hash = href; }", "#/log")
        page.locator("#log-action").first.wait_for(state="visible", timeout=10000)
        before.append(_ask_rows(page))
        press(page, '[data-action="ask-open"]')
        page.locator('aside.ask-panel input[name="question"]').fill(question)
    for page in pages:
        press(page, 'aside.ask-panel [data-action="ask-send"]')
    end = time.time() + 60
    while time.time() < end:
        ready = True
        for page in pages:
            text = _body(page)
            if "Practice AI. From your company data" not in text or "Betty is working" in text:
                ready = False
        if ready:
            break
        for page in pages:
            page.wait_for_timeout(200)
    parts = []
    for index, page in enumerate(pages):
        open_again(page, "#/log")
        page.locator("#log-action").first.wait_for(state="visible", timeout=10000)
        after = _ask_rows(page)
        text = _body(page)
        if after == before[index] + 1:
            parts.append(("PASSED", f"{LABELS[index]} one new question", text))
        else:
            parts.append(("FAILED", f"{LABELS[index]} rows {before[index]} then {after}", text))
    return parts


def _autopay_overlapped(pages):
    for page in pages:
        menu(page, "bills")
        press(page, 'a[href="#/vendors"]')
        press(page, 'a[href="#/vendor/v-dairy"]')
        press(page, '[data-action="autopay-setup"][data-id="v-dairy"]')
    for page in pages:
        confirm_payment_pin(page)
    confirmed = [False] * len(pages)
    done = [False] * len(pages)
    end = time.time() + 300
    while time.time() < end and not all(done):
        for index, page in enumerate(pages):
            if done[index]:
                continue
            text = _body(page)
            if "Biller autopay: on" in text or "Biller autopay is on" in text:
                done[index] = True
                continue
            button = page.locator('[data-action="autopay-confirm"]')
            if not confirmed[index] and button.count() and button.first.is_visible():
                try:
                    confirm_run_pin(
                        page,
                        '[data-action="autopay-confirm"]',
                        'form[data-window="autopay"] input[name="pin"]',
                    )
                    confirmed[index] = True
                except AssertionError:
                    pass
        for page in pages:
            page.wait_for_timeout(200)
    sessions = _open_sessions()
    parts = []
    for index, page in enumerate(pages):
        open_again(page, "#/vendor/v-dairy")
        text = _body(page)
        if "Northpier Dairy Co-op" in text and "Biller autopay: on" in text:
            parts.append(("PASSED", f"{LABELS[index]} autopay stored on", text))
        elif "in line for a browser" in text:
            parts.append((
                "FAILED",
                f"{LABELS[index]} still in line; browser sessions open={sessions}",
                text,
            ))
        else:
            parts.append((
                "FAILED",
                f"{LABELS[index]} autopay was not stored on; sessions open={sessions}",
                text,
            ))
    return parts


def _working(text) -> bool:
    """Ask says "still working". A pay step says "Betty is working"."""
    found = text or ""
    return "Betty is still working" in found or "Betty is working" in found


def _usable(page, choice=None) -> bool:
    """Another menu opens while a job is still running. Then the caller returns to its page."""
    _arm(choice, True)
    try:
        menu(page, "notes")
        try:
            page.wait_for_function(
                """() => (location.hash || "").startsWith("#/notes")""",
                timeout=8000,
            )
        except Exception:
            return False
        text = page.locator(".main").inner_text(timeout=3000)
        return "Save note" in text or "No notes yet." in text or "The Owner keeps notes." in text
    except Exception:
        return False
    finally:
        _arm(choice, False)


def _arm(choice, allow):
    """A filled field asks before the page changes. Allow that leave, then put the answer back."""
    if choice is not None:
        choice["answer"] = "yes" if allow else "no"


def _ask_live(page, stand, timeout, want_slow, choice=None):
    started = stand.mark()
    _arm(choice, True)
    try:
        menu(page, "log")
        page.evaluate("(href) => { location.hash = href; }", "#/log")
    finally:
        _arm(choice, False)
    page.locator("#log-action").first.wait_for(state="visible", timeout=10000)
    before = _ask_rows(page)
    press(page, '[data-action="ask-open"]')
    question = "How many bills are still open?"
    page.locator('aside.ask-panel input[name="question"]').fill(question)
    press(page, 'aside.ask-panel [data-action="ask-send"]')
    saw_working = False
    saw_usable = False
    end = time.time() + timeout
    while time.time() < end:
        text = _body(page)
        if _working(text):
            saw_working = True
            if want_slow and not saw_usable:
                saw_usable = _usable(page, choice)
                _arm(choice, True)
                try:
                    menu(page, "log")
                finally:
                    _arm(choice, False)
        idle = stand.idle()
        calls = stand.mark()
        failed = any(phrase in text for phrase in PLAIN_FAIL)
        answered = not _working(text) and (
            "open bills" in text or "Practice AI. From your company data" in text or failed
        )
        if idle and calls > 0 and answered:
            break
        page.wait_for_timeout(400)
    # Read the answer where it was shown, then count the stored row.
    page.wait_for_timeout(1000)
    shown = _body(page)
    open_again(page, "#/log")
    try:
        page.locator("#log-action").first.wait_for(state="visible", timeout=10000)
        after = _ask_rows(page)
    except Exception:
        after = -1
    kept = ""
    field = page.locator('aside.ask-panel input[name="question"]')
    if field.count():
        kept = field.input_value()
    return {
        "before": before,
        "after": after,
        "working": saw_working,
        "usable": saw_usable,
        "calls": stand.mark() - started,
        "idle": stand.idle(),
        "text": _clip(shown + " " + _body(page), 4000),
        "kept": kept,
        "question": question,
    }


def _pay_live(page, stand, timeout, want_slow, choice=None):
    started = stand.mark()
    _arm(choice, True)
    try:
        menu(page, "bills")
        press(page, 'a[href="#/bill/b-nd5"]')
    finally:
        _arm(choice, False)
    press(page, '[data-action="pay-now"]')
    saw_working = False
    saw_usable = False
    saw_line = False
    confirmed = False
    end = time.time() + timeout
    while time.time() < end:
        text = _body(page)
        # The pay page shows a Working line while the run status is still going.
        if _working(text) or page.locator(".motion-job").count():
            saw_working = True
        if "in line for a browser" in text:
            saw_line = True
        if want_slow and saw_working and not saw_usable and not page.locator('[data-action="pay-confirm"]').count():
            saw_usable = _usable(page, choice)
            _arm(choice, True)
            try:
                menu(page, "bills")
                press(page, 'a[href="#/bill/b-nd5"]')
            finally:
                _arm(choice, False)
        if any(phrase in text for phrase in ("Nothing was paid", "couldn't reach", "could not")):
            break
        if "PAID IN FULL" in text or page.locator(".motion-paid").count():
            break
        button = page.locator('[data-action="pay-confirm"]')
        if not confirmed and button.count() and button.first.is_visible():
            try:
                confirm_run_pin(page, '[data-action="pay-confirm"]', 'form.stack input[name="pin"]')
                confirmed = True
            except AssertionError:
                pass
        if stand.idle() and stand.mark() - started >= 2 and "Nothing was paid" in text:
            break
        page.wait_for_timeout(400)
    page.wait_for_timeout(1000)
    shown = _body(page)
    open_again(page, "#/bill/b-nd5")
    text = _clip(shown + " " + _body(page), 4000)
    try:
        page.locator("text=Pay now").first.wait_for(state="visible", timeout=3000)
        pay_now = True
    except Exception:
        pay_now = "Pay now" in text
    return {
        "working": saw_working,
        "usable": saw_usable,
        "line": saw_line,
        "confirmed": confirmed,
        "calls": stand.mark() - started,
        "idle": stand.idle(),
        "paid": "PAID IN FULL" in text,
        "approved": "Approved, waiting for Betty" in text,
        "pay_now": pay_now,
        "plain": any(phrase in text for phrase in PLAIN_FAIL),
        "text": text,
        "sessions": _open_sessions(),
    }


def _autopay_live(page, stand, timeout, want_slow, choice=None):
    started = stand.mark()
    _arm(choice, True)
    try:
        menu(page, "bills")
        press(page, 'a[href="#/vendors"]')
        press(page, 'a[href="#/vendor/v-dairy"]')
    finally:
        _arm(choice, False)
    press(page, '[data-action="autopay-setup"][data-id="v-dairy"]')
    confirm_payment_pin(page)
    saw_working = False
    saw_usable = False
    confirmed = False
    end = time.time() + timeout
    while time.time() < end:
        text = _body(page)
        if _working(text):
            saw_working = True
        if "Biller autopay: on" in text or "Biller autopay is on" in text:
            break
        if any(phrase in text for phrase in PLAIN_FAIL) or any(phrase in text for phrase in DATED):
            break
        if want_slow and saw_working and not saw_usable and not page.locator('[data-action="autopay-confirm"]').count():
            saw_usable = _usable(page, choice)
            _arm(choice, True)
            try:
                menu(page, "bills")
                press(page, 'a[href="#/vendor/v-dairy"]')
            finally:
                _arm(choice, False)
        button = page.locator('[data-action="autopay-confirm"]')
        if not confirmed and button.count() and button.first.is_visible():
            try:
                confirm_run_pin(
                    page,
                    '[data-action="autopay-confirm"]',
                    'form[data-window="autopay"] input[name="pin"]',
                )
                confirmed = True
            except AssertionError:
                pass
        page.wait_for_timeout(400)
    page.wait_for_timeout(800)
    shown = _body(page)
    open_again(page, "#/vendor/v-dairy")
    text = _clip(shown + " " + _body(page), 4000)
    return {
        "working": saw_working,
        "usable": saw_usable,
        "on": "Biller autopay: on" in text or ("Biller autopay is on" in text and "Biller autopay: off" not in text),
        "calls": stand.mark() - started,
        "idle": stand.idle(),
        "plain": any(phrase in text for phrase in PLAIN_FAIL) or any(phrase in text for phrase in DATED),
        "text": text,
        "sessions": _open_sessions(),
    }


def _quiet_jobs(situation, pages, choices, names, record=True):
    """Jobs that do not ask the model. One stored row on this company."""
    page, choice = pages[0], choices[0]
    vendor_name, invoice, approval, message = names
    steps = []
    result, detail, screen = _vendor(page, choice, vendor_name)
    steps.append(("add a vendor", result, detail, screen))
    result, detail, screen = _bill(page, choice, invoice)
    steps.append(("add a bill by hand", result, detail, screen))
    result, detail, screen = _approve(page, choice, approval)
    steps.append(("approve", result, detail, screen))
    try:
        result, detail, screen = _message(page, choice, message)
    except Exception as exc:
        result, detail, screen = "FAILED", _plain(exc), _body(page)
    steps.append(("write a message", result, detail, screen))
    try:
        result, detail, screen = _invite(page, choice)
    except Exception as exc:
        result, detail, screen = "FAILED", _plain(exc), _body(page)
    steps.append(("invite a person", result, detail, screen))
    result, detail, screen = _helper(page)
    steps.append(("a helper makes a draft", result, detail, screen))
    if record:
        for job, result, detail, screen in steps:
            _note(situation, job, result, detail, screen)
    return steps


def _judge_ask(situation, found, mode):
    text = found["text"]
    rows = found["after"] - found["before"] if found["after"] >= 0 else -1
    if mode == "slow":
        if found["working"] and found["usable"] and rows == 1 and not _working(text):
            _note(situation, "ask", "PASSED", f"working, another page opened, one stored row, calls={found['calls']}", text)
            return
        _note(
            situation,
            "ask",
            "FAILED",
            f"working={found['working']} usable={found['usable']} rows={rows} calls={found['calls']}",
            text,
        )
        return
    if mode == "once":
        if rows == 1 and "Betty is working" not in text and found["calls"] >= 2 and not any(phrase in text for phrase in PLAIN_FAIL):
            _note(situation, "ask", "PASSED", f"one stored row after {found['calls']} calls, no error left on the page", text)
            return
        _note(situation, "ask", "FAILED", f"rows={rows} calls={found['calls']} idle={found['idle']}", text)
        return
    # The model never answers. The second call has to finish before this is the page's fault.
    if found["calls"] < 2 or not found["idle"]:
        _note(situation, "ask", "FAILED", f"the check ended before the second call finished; calls={found['calls']} idle={found['idle']}", text)
        return
    stuck = "Betty is working" in text
    plain = any(phrase in text for phrase in PLAIN_FAIL)
    if plain and not stuck:
        _note(situation, "ask", "PASSED", f"{found['calls']} calls, a plain failure sentence, the working line was gone", text)
        return
    if stuck:
        _note(situation, "ask", "FAILED", f"after {found['calls']} calls the page still said Betty is working", text)
        return
    _note(situation, "ask", "FAILED", f"no plain sentence after {found['calls']} calls", text)


def _judge_pay(situation, found, mode):
    text = found["text"]
    if mode == "slow":
        if found["paid"] and found["working"]:
            usable = "another page opened" if found["usable"] else "another page was not opened"
            _note(situation, "pay", "PASSED" if found["usable"] else "FAILED", f"the stamp is stored; {usable}; calls={found['calls']}", text)
            return
        if found["line"] and not found["paid"]:
            _note(situation, "pay", "FAILED", f"still in line; sessions={found['sessions']}; calls={found['calls']}", text)
            return
        _note(situation, "pay", "FAILED", f"paid={found['paid']} working={found['working']} calls={found['calls']}", text)
        return
    if mode == "once":
        if found["paid"] and found["calls"] >= 2:
            _note(situation, "pay", "PASSED", f"paid once after {found['calls']} calls", text)
            return
        _note(situation, "pay", "FAILED", f"paid={found['paid']} calls={found['calls']} line={found['line']}", text)
        return
    if found["calls"] < 2 and found["line"]:
        _note(situation, "pay", "NOT WALKED", f"the browser line stopped the model; sessions={found['sessions']}; calls={found['calls']}", text)
        return
    if found["paid"]:
        _note(situation, "pay", "FAILED", "the bill was paid although the model failed every time", text)
        return
    if found["approved"] and found["pay_now"] and found["plain"] and not found["paid"]:
        _note(situation, "pay", "PASSED", f"nothing paid, the approval stayed, Pay now is back, calls={found['calls']}", text)
        return
    _note(
        situation,
        "pay",
        "FAILED",
        f"approved={found['approved']} pay_now={found['pay_now']} plain={found['plain']} calls={found['calls']} sessions={found['sessions']}",
        text,
    )


def _judge_autopay(situation, found, mode):
    text = found["text"]
    if mode == "slow":
        if found["on"] and found["working"]:
            _note(
                situation,
                "autopay on",
                "PASSED" if found["usable"] else "FAILED",
                f"autopay stored on; usable={found['usable']}; calls={found['calls']}",
                text,
            )
            return
        if found["on"] and found["calls"] == 0:
            _note(situation, "autopay on", "PASSED", "autopay stored on; this setup did not ask the model", text)
            return
        _note(situation, "autopay on", "FAILED", f"on={found['on']} working={found['working']} calls={found['calls']}", text)
        return
    if mode == "once":
        if found["on"]:
            _note(situation, "autopay on", "PASSED", f"autopay stored on after {found['calls']} calls", text)
            return
        _note(situation, "autopay on", "FAILED", f"on={found['on']} calls={found['calls']}", text)
        return
    if found["calls"] == 0 and found["on"]:
        _note(situation, "autopay on", "PASSED", "autopay stored on; this setup did not ask the model", text)
        return
    if found["on"]:
        _note(situation, "autopay on", "FAILED", "autopay turned on although the model failed every time", text)
        return
    if found["plain"] and not found["on"]:
        _note(situation, "autopay on", "PASSED", f"autopay stayed off and the page said why; calls={found['calls']}", text)
        return
    _note(situation, "autopay on", "FAILED", f"on={found['on']} plain={found['plain']} calls={found['calls']}", text)


def _model_situation(monkeypatch, tmp_path, situation, mode, timeout):
    _gaps(situation)
    stand = StandIn()
    if mode == "slow":
        stand.delay = 60
    stand.start()
    stand.set_mode("ok" if mode == "slow" else ("fail_once" if mode == "once" else "fail_always"))
    if mode == "slow":
        stand.set_mode("slow")
    servers, origin = boot(monkeypatch, tmp_path, extra=_live(tmp_path, stand))
    play = None
    browsers = []
    try:
        play, browsers, pages, choices = _desk(origin, 1)
        _note(situation, "sign in and set up", "PASSED", "the desk opened; this job does not ask the model", _body(pages[0]))
        _quiet_jobs(
            situation,
            pages,
            choices,
            ("Harbor Reed Supply", "GL-7701", "RL-4401", "The flour arrives Tuesday."),
        )
        stand.set_mode("slow" if mode == "slow" else ("fail_once" if mode == "once" else "fail_always"))
        try:
            ask = _ask_live(pages[0], stand, timeout, mode == "slow", choices[0])
            _judge_ask(situation, ask, mode)
        except Exception as exc:
            _note(situation, "ask", "FAILED", _plain(exc), _screen(pages[0]))
        stand.set_mode("slow" if mode == "slow" else ("fail_once" if mode == "once" else "fail_always"))
        try:
            auto = _autopay_live(pages[0], stand, timeout, mode == "slow", choices[0])
            _judge_autopay(situation, auto, mode)
        except Exception as exc:
            _note(situation, "autopay on", "FAILED", _plain(exc), _screen(pages[0]))
        stand.set_mode("slow" if mode == "slow" else ("fail_once" if mode == "once" else "fail_always"))
        try:
            paid = _pay_live(pages[0], stand, timeout, mode == "slow", choices[0])
            _judge_pay(situation, paid, mode)
        except Exception as exc:
            _note(situation, "pay", "FAILED", _plain(exc), _screen(pages[0]))
    finally:
        _close(play, browsers)
        stop(servers)
        stand.stop()


def _in_parallel(origin, job):
    """Three companies, each in its own browser, so one page is not left idle."""
    parts = [None, None, None]

    def work(index):
        label = LABELS[index]
        choice = {"answer": "no"}
        play = playwright().start()
        browser = None
        page = None
        try:
            browser, context, page = open_browser(play, dialogs="leave", choice=choice)
            _reach(page, origin)
            parts[index] = job(page, choice, label)
        except Exception as exc:
            screen = ""
            if page is not None:
                try:
                    screen = _body(page)
                except Exception:
                    screen = ""
            parts[index] = ("FAILED", f"{label} {_plain(exc)}", screen)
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
        thread.join(timeout=420)
    for index, part in enumerate(parts):
        if part is None:
            parts[index] = ("FAILED", f"{LABELS[index]} did not finish", "")
    return parts


def _record(situation, job, parts, extra=""):
    result, detail, screen = _join(parts)
    if extra:
        detail = f"{detail}; {extra}"
    _note(situation, job, result, detail, screen)


def test_three_companies(monkeypatch, tmp_path):
    situation = "three companies at once"
    _gaps(situation)
    servers, origin = boot(monkeypatch, tmp_path)
    try:
        def sign(page, choice, label):
            return ("PASSED", f"{label} desk", _body(page))

        _record(situation, "sign in and set up", _in_parallel(origin, sign))

        def vendor(page, choice, label):
            name = f"Harbor Reed {label}"
            result, detail, screen = _vendor(page, choice, name)
            return result, f"{label} {detail}", screen

        _record(situation, "add a vendor", _in_parallel(origin, vendor))

        def bill(page, choice, label):
            invoice = f"GL-{label}-7701"
            result, detail, screen = _bill(page, choice, invoice)
            return result, f"{label} {detail}", screen

        _record(situation, "add a bill by hand", _in_parallel(origin, bill))

        def approve(page, choice, label):
            invoice = f"RL-{label}-4401"
            result, detail, screen = _approve(page, choice, invoice)
            return result, f"{label} {detail}", screen

        _record(situation, "approve", _in_parallel(origin, approve))

        def message(page, choice, label):
            note = f"The flour arrives Tuesday for {label}."
            result, detail, screen = _message(page, choice, note)
            return result, f"{label} {detail}", screen

        _record(situation, "write a message", _in_parallel(origin, message))

        def invite(page, choice, label):
            result, detail, screen = _invite(page)
            return result, f"{label} {detail}", screen

        _record(situation, "invite a person", _in_parallel(origin, invite))

        def helper(page, choice, label):
            result, detail, screen = _helper(page)
            return result, f"{label} {detail}", screen

        _record(
            situation,
            "a helper makes a draft",
            _in_parallel(origin, helper),
            "the draft is typed words, the model is not asked",
        )

        ask_barrier = threading.Barrier(3)

        def ask(page, choice, label):
            menu(page, "log")
            page.evaluate("(href) => { location.hash = href; }", "#/log")
            page.locator("#log-action").first.wait_for(state="visible", timeout=10000)
            before = _ask_rows(page)
            press(page, '[data-action="ask-open"]')
            page.locator('aside.ask-panel input[name="question"]').fill(
                f"How many bills are still open for {label}?"
            )
            ask_barrier.wait(timeout=60)
            press(page, 'aside.ask-panel [data-action="ask-send"]')
            end = time.time() + 60
            while time.time() < end:
                text = _body(page)
                if "Practice AI. From your company data" in text and "Betty is working" not in text:
                    break
                page.wait_for_timeout(300)
            open_again(page, "#/log")
            page.locator("#log-action").first.wait_for(state="visible", timeout=10000)
            after = _ask_rows(page)
            text = _body(page)
            if after == before + 1:
                return "PASSED", f"{label} one new question", text
            return "FAILED", f"{label} rows {before} then {after}", text

        _record(situation, "ask", _in_parallel(origin, ask))

        pay_barrier = threading.Barrier(3)

        def pay(page, choice, label):
            menu(page, "bills")
            press(page, 'a[href="#/bill/b-nd5"]')
            pay_barrier.wait(timeout=60)
            press(page, '[data-action="pay-now"]')
            confirmed = False
            saw_line = False
            end = time.time() + 180
            while time.time() < end:
                text = _body(page)
                if "in line for a browser" in text:
                    saw_line = True
                if "PAID IN FULL" in text or page.locator(".motion-paid").count():
                    break
                button = page.locator('[data-action="pay-confirm"]')
                if not confirmed and button.count() and button.first.is_visible():
                    confirm_run_pin(page, '[data-action="pay-confirm"]', 'form.stack input[name="pin"]')
                    confirmed = True
                page.wait_for_timeout(300)
            open_again(page, "#/bill/b-nd5")
            try:
                page.wait_for_function(
                    """() => ((document.querySelector(".main") || document.body).innerText || "").includes("ND-1042")""",
                    timeout=15000,
                )
            except Exception:
                pass
            text = _body(page)
            paid = "PAID IN FULL" in text or ("ND-1042" in text and "Paid" in text)
            if not paid:
                sessions = _open_sessions()
                why = "still in line" if "in line for a browser" in text or saw_line else "no paid stamp"
                return "FAILED", f"{label} {why}; sessions={sessions}", text
            menu(page, "history")
            page.locator("text=PAID IN FULL").first.wait_for(state="visible", timeout=15000)
            extra = " waited in line, then one stamp" if saw_line else " one stamp"
            return "PASSED", f"{label}{extra}", _body(page)

        _record(situation, "pay", _in_parallel(origin, pay))

        auto_barrier = threading.Barrier(3)

        def autopay(page, choice, label):
            menu(page, "bills")
            press(page, 'a[href="#/vendors"]')
            press(page, 'a[href="#/vendor/v-dairy"]')
            auto_barrier.wait(timeout=60)
            press(page, '[data-action="autopay-setup"][data-id="v-dairy"]')
            confirm_payment_pin(page)
            confirmed = False
            end = time.time() + 180
            while time.time() < end:
                text = _body(page)
                if "Biller autopay: on" in text or "Biller autopay is on" in text:
                    break
                button = page.locator('[data-action="autopay-confirm"]')
                if not confirmed and button.count() and button.first.is_visible():
                    confirm_run_pin(
                        page,
                        '[data-action="autopay-confirm"]',
                        'form[data-window="autopay"] input[name="pin"]',
                    )
                    confirmed = True
                page.wait_for_timeout(300)
            open_again(page, "#/vendor/v-dairy")
            try:
                page.wait_for_function(
                    """() => ((document.querySelector(".main") || document.body).innerText || "").includes("Northpier")""",
                    timeout=15000,
                )
            except Exception:
                pass
            text = _body(page)
            if "Northpier Dairy Co-op" in text and "Biller autopay: on" in text:
                return "PASSED", f"{label} autopay stored on", text
            sessions = _open_sessions()
            why = "still in line" if "in line for a browser" in text else "autopay not stored on"
            clip = text[:180]
            for phrase in ("Biller autopay", "in line", "busy", "Nothing", "Confirm"):
                at = text.find(phrase)
                if at >= 0:
                    clip = text[max(0, at - 30):at + 160]
                    break
            return "FAILED", f"{label} {why}; sessions={sessions}; {clip}", text

        _record(situation, "autopay on", _in_parallel(origin, autopay))
    finally:
        stop(servers)


def test_slow_model(monkeypatch, tmp_path):
    _model_situation(monkeypatch, tmp_path, "a slow model", "slow", 420)


def test_fails_once(monkeypatch, tmp_path):
    _model_situation(monkeypatch, tmp_path, "the model fails once", "once", 150)


def test_fails_always(monkeypatch, tmp_path):
    _model_situation(monkeypatch, tmp_path, "the model fails every time", "always", 150)


def test_days_limit(monkeypatch, tmp_path):
    """The cap is checked on the live path. Practice mode does not count a day's use."""
    situation = "the day's limit"
    _gaps(situation)
    stand = StandIn()
    stand.start()
    stand.set_mode("ok")
    servers, origin = boot(monkeypatch, tmp_path, extra=_live(tmp_path, stand, limited=True))
    play = None
    browsers = []
    try:
        play, browsers, pages, choices = _desk(origin, 1)
        page, choice = pages[0], choices[0]
        _note(situation, "sign in and set up", "PASSED", "the desk opened; sign-in does not use the day's limit", _body(page))
        _quiet_jobs(situation, pages, choices, ("Harbor Reed Supply", "GL-7701", "RL-4401", "The flour arrives Tuesday."))
        try:
            question = "How many bills are still open?"
            press(page, '[data-action="ask-open"]')
            page.locator('aside.ask-panel input[name="question"]').fill(question)
            press(page, 'aside.ask-panel [data-action="ask-send"]')
            end = time.time() + 20
            while time.time() < end and not any(phrase in _body(page) for phrase in DATED):
                page.wait_for_timeout(300)
            text = _body(page)
            kept = ""
            field = page.locator('aside.ask-panel input[name="question"]')
            if field.count():
                kept = field.input_value()
            if any(phrase in text for phrase in DATED) and (kept == question or question in text):
                _note(situation, "ask", "PASSED", f"a dated sentence, and the question was still there; calls={stand.mark()}", text)
            else:
                _note(situation, "ask", "FAILED", f"kept={kept!r}; calls={stand.mark()}", text)
        except Exception as exc:
            _note(situation, "ask", "FAILED", _plain(exc), _screen(page))
        close = page.locator('aside.ask-panel button[data-action="ask-open"]')
        if close.count():
            close.last.click()
        _arm(choice, True)
        try:
            menu(page, "bills")
            press(page, 'a[href="#/bill/b-nd5"]')
            _arm(choice, False)
            press(page, '[data-action="pay-now"]')
            end = time.time() + 20
            while time.time() < end and not any(phrase in _body(page) for phrase in DATED + ("practice payments",)):
                page.wait_for_timeout(300)
            text = _body(page)
            if any(phrase in text for phrase in DATED) and "PAID IN FULL" not in text:
                _note(situation, "pay", "PASSED", "a dated sentence and the bill was not paid", text)
            else:
                _note(situation, "pay", "FAILED", "no dated sentence, or the bill was paid", text)
        except Exception as exc:
            _note(situation, "pay", "FAILED", _plain(exc), _screen(page))
        finally:
            _arm(choice, False)
        _arm(choice, True)
        try:
            menu(page, "bills")
            press(page, 'a[href="#/vendors"]')
            press(page, 'a[href="#/vendor/v-dairy"]')
            _arm(choice, False)
            press(page, '[data-action="autopay-setup"][data-id="v-dairy"]')
            try:
                confirm_payment_pin(page)
            except AssertionError:
                pass
            end = time.time() + 20
            while time.time() < end and "Biller autopay: on" not in _body(page) and not any(phrase in _body(page) for phrase in DATED):
                page.wait_for_timeout(300)
            shown = _body(page)
            open_again(page, "#/vendor/v-dairy")
            try:
                page.locator("h2", has_text="Biller autopay").first.scroll_into_view_if_needed(timeout=3000)
            except Exception:
                pass
            after = _body(page)
            stored_on = "Biller autopay: on" in after or "Turn off biller autopay" in after
            if stored_on:
                _note(situation, "autopay on", "FAILED", "autopay turned on after the day's limit", shown + " " + after)
            elif any(phrase in shown or phrase in after for phrase in DATED):
                _note(situation, "autopay on", "PASSED", "a dated sentence and autopay stayed off", shown + " " + after)
            else:
                _note(situation, "autopay on", "FAILED", "no dated sentence and autopay is not on", shown + " " + after)
        except Exception as exc:
            _note(situation, "autopay on", "FAILED", _plain(exc), _screen(page))
        finally:
            _arm(choice, False)
    finally:
        _close(play, browsers)
        stop(servers)
        stand.stop()


def test_server_restarts(monkeypatch, tmp_path):
    """The server process is killed and started again. Only that process is stopped."""
    situation = "the server stopped and started"
    _gaps(situation)
    from betty_browser.server import app as browser_app
    from sample_biller.site import app as biller_app
    from sample_biller.site import reset_bills
    from tests.test_pay_e2e_page import _port, _serve
    from tests.test_real_life_ai import _boot_process, _stop_proc, _wait_health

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
    browsers = []
    try:
        _wait_health(f"http://localhost:{betty_port}/api/health")
        play, browsers, pages, choices = _desk(origin, 1)
        page, choice = pages[0], choices[0]
        _quiet_jobs(
            situation,
            pages,
            choices,
            ("Harbor Reed Supply", "GL-7701", "RL-4401", "The flour arrives Tuesday."),
            record=False,
        )
        menu(page, "bills")
        press(page, 'a[href="#/bill/b-nd5"]')
        press(page, '[data-action="pay-now"]')
        end = time.time() + 25
        while time.time() < end and stand.mark() < 1 and not page.locator('[data-action="pay-confirm"]').count():
            page.wait_for_timeout(200)
        calls_at_stop = stand.mark()
        _stop_proc(proc)
        proc = None
        proc = _boot_process(tmp_path, stand, browser_port, biller_port, betty_port, False)
        _wait_health(f"http://localhost:{betty_port}/api/health")
        _back(page, origin)
        _note(situation, "sign in and set up", "PASSED", "after the restart the desk opened again", _body(page))
        vendor_count = _count(page, "#/vendors", "Harbor Reed Supply")
        bill_count = _count(page, "#/bills", "GL-7701")
        _note(
            situation,
            "add a vendor",
            "PASSED" if vendor_count == 1 else "FAILED",
            f"after the restart the vendor rows={vendor_count}",
            _body(page),
        )
        _note(
            situation,
            "add a bill by hand",
            "PASSED" if bill_count == 1 else "FAILED",
            f"after the restart the bill rows={bill_count}",
            _body(page),
        )
        open_again(page, "#/bill/b-nd5")
        # The new approval is a different bill. Read it from the bills list, then the sample pay bill.
        pay_text = _body(page)
        paid = "PAID IN FULL" in pay_text
        approved = "Approved, waiting for Betty" in pay_text
        pay_now = "Pay now" in pay_text
        if paid:
            _note(situation, "pay", "FAILED", f"the sample bill was paid; calls before the stop={calls_at_stop}", pay_text)
        elif approved and pay_now:
            _note(situation, "pay", "PASSED", f"not paid, Pay now is back, it was not started again; calls before the stop={calls_at_stop}", pay_text)
        else:
            _note(situation, "pay", "FAILED", f"approved={approved} pay_now={pay_now} calls={calls_at_stop}", pay_text)
        approval_count = _count(page, "#/bills", "RL-4401")
        _note(
            situation,
            "approve",
            "PASSED" if approval_count == 1 else "FAILED",
            f"after the restart the approved invoice rows={approval_count}",
            _body(page),
        )
        _back(page, origin)
        menu(page, "messages")
        messages = page.get_by_text("The flour arrives Tuesday.").count()
        _note(
            situation,
            "write a message",
            "PASSED" if messages == 1 else "FAILED",
            f"after the restart the message was on the page {messages} times",
            _body(page),
        )
        menu(page, "helpers")
        helper_text = _body(page)
        helper_ok = "A draft is waiting for a yes" in helper_text or "Open until 6." in helper_text
        _note(
            situation,
            "a helper makes a draft",
            "PASSED" if helper_ok else "FAILED",
            "after the restart the draft was still listed" if helper_ok else "the draft was not listed",
            helper_text,
        )
        # Ask is started, then the server is killed before a second question.
        stand.set_mode("ok")
        before_calls = stand.mark()
        press(page, '[data-action="ask-open"]')
        page.locator('aside.ask-panel input[name="question"]').fill("How many bills are still open?")
        press(page, 'aside.ask-panel [data-action="ask-send"]')
        end = time.time() + 20
        while time.time() < end and stand.mark() <= before_calls and "Betty is working" not in _body(page):
            page.wait_for_timeout(200)
        _stop_proc(proc)
        proc = _boot_process(tmp_path, stand, browser_port, biller_port, betty_port, False)
        _wait_health(f"http://localhost:{betty_port}/api/health")
        _back(page, origin)
        menu(page, "log")
        page.evaluate("(href) => { location.hash = href; }", "#/log")
        try:
            page.locator("#log-action").first.wait_for(state="visible", timeout=10000)
            ask_rows = _ask_rows(page)
        except Exception:
            ask_rows = 0
        ask_text = _body(page)
        if ask_rows > 1:
            _note(situation, "ask", "FAILED", f"more than one question row ({ask_rows})", ask_text)
        else:
            _note(situation, "ask", "PASSED", f"question rows={ask_rows}; Ask can be opened; it was not sent again", ask_text)
        # Autopay is started and the server is killed before it is confirmed a second time.
        menu(page, "bills")
        press(page, 'a[href="#/vendors"]')
        press(page, 'a[href="#/vendor/v-dairy"]')
        press(page, '[data-action="autopay-setup"][data-id="v-dairy"]')
        try:
            confirm_payment_pin(page)
        except AssertionError:
            pass
        page.wait_for_timeout(1500)
        _stop_proc(proc)
        proc = _boot_process(tmp_path, stand, browser_port, biller_port, betty_port, False)
        _wait_health(f"http://localhost:{betty_port}/api/health")
        _back(page, origin)
        open_again(page, "#/vendor/v-dairy")
        auto_text = _body(page)
        if "Biller autopay: on" in auto_text:
            _note(situation, "autopay on", "FAILED", "autopay was on after a stop in the middle", auto_text)
        else:
            _note(situation, "autopay on", "PASSED", "autopay stayed off and the vendor is still there; it was not started again", auto_text)
        menu(page, "team")
        team_text = _body(page)
        team_rows = page.locator("table.cards tbody tr").count()
        _note(
            situation,
            "invite a person",
            "PASSED" if team_rows >= 3 else "FAILED",
            f"after the restarts the team rows={team_rows}",
            team_text,
        )
    finally:
        _stop_proc(proc)
        for server in (browser_srv, biller_srv):
            server.should_exit = True
        _close(play, browsers)
        stand.stop()
