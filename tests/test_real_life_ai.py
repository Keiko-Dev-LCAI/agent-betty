"""Situations 1, 2, 3, 4, 5 and 9 for every real-life job.

Headless demo. The model is the local stand-in. Nothing is paid on the live page.
A failing field prints the job, the situation, and what was on the screen.
"""

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest
from eth_account import Account
from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright

from tests.real_life_model import StandIn
from tests.test_pay_e2e_page import (
    _browser_clear,
    _click,
    _open_desk,
    _port,
    _serve,
    _settle,
    _snap,
    _unlock,
    _wait_url,
)

ROOT = Path(__file__).resolve().parents[1]
_KEPT: list[dict] = []


def _rows_path() -> Path:
    picked = os.environ.get("AB_REAL_LIFE_SITUATION", "all").strip() or "all"
    slug = picked.replace(" ", "-")
    # Row notes stay in the temp directory. The source does not name a home folder.
    return Path(os.environ.get("TMPDIR") or "/tmp") / "ab5" / f"real-life-ai-rows-{slug}.json"
JOBS = (
    "first visit and tour",
    "sign in and set up",
    "add a vendor",
    "add a bill by hand",
    "read a bill from a PDF and from a picture",
    "approve",
    "pay",
    "autopay on",
    "ask",
    "fill a form",
    "a helper makes a draft",
    "a paper goes into a drawer",
    "match a bank file",
    "write a message",
    "invite a person",
)
SITUATIONS = (
    "three companies at once",
    "a slow model",
    "a model that fails once",
    "a model that always fails",
    "the server stopped and started",
    "the day's limit reached",
)
LABELS = ("North Store", "East Store", "West Store")
MODEL_JOBS = {
    "read a bill from a PDF and from a picture",
    "pay",
    "autopay on",
    "ask",
    "fill a form",
    "a helper makes a draft",
    "match a bank file",
}
WHEN = ("works again", "Try again tomorrow", "Eastern Time")
WORKING = ("Betty is working", "working", "Checking", "Opening the payment", "Waking")


def _clean(text: str) -> str:
    return re.sub(r"0x[a-fA-F0-9]{6,}", "wallet", " ".join(str(text or "").split()))[:1200]


def _browser(play):
    try:
        return play.chromium.launch(
            channel="chrome", headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
    except Exception:
        return play.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])


def _ready():
    if not (os.path.exists("/usr/bin/google-chrome") or os.path.exists("/usr/bin/chromium")):
        pytest.skip("not run: no browser in the test env")


def _env(tmp: Path, stand: StandIn, *, limited: bool) -> dict:
    env = os.environ.copy()
    for name in ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "DBUS_SESSION_BUS_ADDRESS", "XDG_RUNTIME_DIR"):
        env.pop(name, None)
    env.update({
        "DATA_DIR": str(tmp),
        "BETTY_MODE": "demo",
        "BETTY_AI": "live",
        "DEMO_PUBLIC": "1",
        "LIGHTCHAIN_API_KEY": "test-key",
        "LIGHTCHAIN_BASE_URL": stand.url,
        "BROWSER_TOKEN": "test-browser-token",
        "BROWSER_DRIVER": "playwright",
        "ALLOWED_HOSTS": "127.0.0.1",
        "AB_NO_THREADS": "1",
        "SESSION_SECRET": "test-session-secret",
        "DEMO_DAILY_JOB_CAP": "0" if limited else "400",
        "TESTER_DAILY_JOB_CAP": "0" if limited else "400",
        "DEMO_DAILY_LCAI_CAP": "0" if limited else "100",
        "TESTER_DAILY_LCAI_CAP": "0" if limited else "100",
        "DEMO_ASK_PER_WALLET_PER_DAY": "0" if limited else "50",
        "DEMO_FORM_FILLS_PER_WALLET_PER_DAY": "0" if limited else "20",
        "DEMO_PAY_RUNS_PER_WALLET_PER_DAY": "0" if limited else "20",
    })
    env.pop("OWNER_WALLET", None)
    return env


def _go(page, href: str):
    page.evaluate("(href) => { location.hash = href; }", href)
    page.wait_for_timeout(400)


def _has(page, selector: str) -> bool:
    try:
        return page.locator(selector).count() > 0
    except Exception:
        return False


def _main(page) -> str:
    """The page body, plus a banner. The side menu is the same on every screen."""
    chunks = []
    for selector in (".main", ".tour-tip", "[role=status]", ".error", ".banner-demo"):
        try:
            loc = page.locator(selector)
            count = min(loc.count(), 3)
            for index in range(count):
                chunks.append(loc.nth(index).inner_text(timeout=1000))
        except Exception:
            continue
    text = " ".join(" ".join(chunks).split())
    if not text:
        text = _snap(page)
    return text[:900]


def _fill(page, selector: str, value: str) -> bool:
    try:
        page.locator(selector).first.wait_for(state="visible", timeout=6000)
    except PlaywrightTimeout:
        return False
    page.locator(selector).first.fill(value)
    return True


def _press(page, selector: str) -> bool:
    try:
        page.locator(selector).first.wait_for(state="visible", timeout=6000)
    except PlaywrightTimeout:
        return False
    page.locator(selector).first.click(timeout=8000, no_wait_after=True)
    return True


def _wait_text(page, phrases, seconds: float) -> str:
    end = time.time() + seconds
    last = ""
    while time.time() < end:
        last = _snap(page)
        if any(phrase in last for phrase in phrases):
            return last
        page.wait_for_timeout(400)
    return last or _snap(page)


def _files(folder: Path) -> tuple[Path, Path]:
    pdf = folder / "bill.pdf"
    png = folder / "bill.png"
    if not pdf.exists():
        pdf.write_bytes(b"%PDF-1.1\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n")
    if not png.exists():
        png.write_bytes(
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
            b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xff\xff?"
            b"\x00\x05\xfe\x02\xfe\xdc\xccY\xe7\x00\x00\x00\x00IEND\xaeB`\x82"
        )
    return pdf, png


def _other_labels(screen: str, label: str) -> bool:
    return any(other != label and other in screen for other in LABELS)


def _wait_health(url: str, seconds: float = 40) -> None:
    end = time.time() + seconds
    last = ""
    while time.time() < end:
        try:
            response = httpx.get(url, timeout=0.5)
            if response.status_code == 200:
                return
            last = str(response.status_code)
        except httpx.HTTPError as exc:
            last = type(exc).__name__
        time.sleep(0.2)
    raise RuntimeError(f"not up: {url} {last}")


def _boot_process(tmp: Path, stand: StandIn, browser_port: int, biller_port: int, port: int, limited: bool):
    env = _env(tmp, stand, limited=limited)
    env["BROWSER_URL"] = f"http://127.0.0.1:{browser_port}"
    env["SAMPLE_BILLER_HOST"] = "127.0.0.1"
    env["SAMPLE_BILLER_ORIGIN"] = f"http://127.0.0.1:{biller_port}"
    log = open(tmp / "server.log", "ab")  # noqa: SIM115  closed when this process is stopped
    proc = subprocess.Popen(  # noqa: S603  the interpreter and the app are this worktree
        [sys.executable, "-m", "uvicorn", "server:app", "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"],
        cwd=str(ROOT),
        env=env,
        stdout=log,
        stderr=log,
    )
    proc._ab_log = log  # type: ignore[attr-defined]
    return proc


def _stop_proc(proc) -> None:
    if proc is None:
        return
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
    log = getattr(proc, "_ab_log", None)
    if log is not None:
        log.close()
        proc._ab_log = None  # type: ignore[attr-defined]


def _leave_tour(page, origin: str) -> None:
    """The tour keeps its step in this tab. Sign-in starts from the real landing."""
    page.goto(origin + "/", wait_until="domcontentloaded")
    page.evaluate(
        """() => {
          try {
            sessionStorage.removeItem("ab.tour");
            sessionStorage.removeItem("ab.tourFrom");
          } catch (e) { /* a fresh tab has no tour */ }
        }"""
    )
    page.reload(wait_until="domcontentloaded")


def _sign(pages, origin: str) -> str:
    notes = []
    for page, _label in pages:
        try:
            _leave_tour(page, origin)
            _open_desk(page, origin)
            notes.append("desk")
        except Exception as exc:
            notes.append(type(exc).__name__)
    return "; ".join(notes)


def _do(pages, situation: str, stand: StandIn, folder: Path, origin: str, restart) -> list[dict]:
    rows = []
    signed = ""
    for job in JOBS:
        before = stand.mark()
        stand.set_mode(_mode(situation))
        if situation == "three companies at once" and job == "pay":
            stand.set_mode("together")
        _drain(stand, 5)
        try:
            if job == "first visit and tour":
                result = _tour(pages, origin)
            elif job == "sign in and set up":
                signed = _sign(pages, origin)
                result = _signed_result(pages, signed)
            elif not signed.startswith("desk"):
                result = (False, _snap(pages[0][0]), "the desk never opened: " + signed)
            else:
                result = _job(job, pages, situation, stand, before, folder, origin, restart)
        except Exception as exc:
            result = (False, _main(pages[0][0]), type(exc).__name__ + " " + _clean(str(exc))[:80])
        ok, screen, note = result
        calls = stand.mark() - before
        if situation in {"a slow model", "a model that fails once", "a model that always fails"} and calls == 0 and ok:
            note = (note + " " if note else "") + "This job does not ask the model."
        if situation == "a slow model" and calls > 0:
            note = (note + " " if note else "") + "first answer held 60s; the rest of that job was not"
        row = {
            "job": job,
            "situation": situation,
            "result": "passed" if ok else "failed",
            "note": note,
            "screen": _clean(screen if " || " in str(screen) else str(screen)[-500:]),
            "calls": calls,
        }
        print(
            f"ROW {job} | {situation} | {row['result']} | {note} | {row['screen'][:300]}",
            flush=True,
        )
        rows.append(row)
        _KEPT.append(row)
        _save(_KEPT)
        if situation == "a slow model":
            _drain(stand, 90)
    return rows


def _mode(situation: str) -> str:
    if situation == "a slow model":
        return "slow"
    if situation == "a model that fails once":
        return "fail_once"
    if situation == "a model that always fails":
        return "fail_always"
    return "ok"


def _drain(stand: StandIn, seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end and not stand.idle():
        time.sleep(0.2)


def _save(rows: list[dict]) -> None:
    path = _rows_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rows), encoding="utf-8")


def _picked() -> tuple[str, ...]:
    picked = os.environ.get("AB_REAL_LIFE_SITUATION", "").strip()
    if not picked:
        return SITUATIONS
    return tuple(item for item in SITUATIONS if item == picked)


def _tour(pages, origin: str):
    screens = []
    opened = 0
    for page, _label in pages:
        page.goto(origin + "/", wait_until="domcontentloaded")
        try:
            page.locator('[data-action="start-tour"]').first.wait_for(state="visible", timeout=15000)
        except PlaywrightTimeout:
            screens.append(_snap(page))
            continue
        if _press(page, '[data-action="start-tour"]'):
            opened += 1
        page.wait_for_timeout(500)
        screens.append(_snap(page))
    shown = screens[0] if screens else ""
    ok = opened == len(pages) and all("Next" in text or "Skip tour" in text for text in screens)
    return ok, shown, f"tours opened {opened} of {len(pages)}"


def _signed_result(pages, signed: str):
    screen = _snap(pages[0][0])
    ok = signed.startswith("desk") and all(part == "desk" or part.startswith("desk") for part in signed.split("; "))
    desks = signed.count("desk")
    return desks == len(pages), screen, signed


def _during_slow(page, stand: StandIn, before: int):
    end = time.time() + 20
    while time.time() < end and stand.mark() == before:
        page.wait_for_timeout(200)
    if stand.mark() == before:
        return False, False
    page.wait_for_timeout(800)
    text = _main(page)
    working = any(phrase.lower() in text.lower() for phrase in WORKING)
    _go(page, "#/vendors")
    used = "Vendor" in _main(page) or "Add vendor" in _main(page)
    stand.set_mode("ok")
    return working, used


def _finish(page, phrases, seconds: float) -> str:
    return _wait_text(page, phrases, seconds)


def _isolated(pages) -> bool:
    for page, label in pages:
        if _other_labels(_main(page), label):
            return False
    return True


def _job(job, pages, situation, stand, before, folder, origin, restart):
    page = pages[0][0]
    label = pages[0][1]
    if situation == "a slow model":
        working, used = _during_slow_prepare(job, pages, stand, before, folder)
        _finish(page, ("Save", "Pay", "Ask", "Vendor", "Bill", "draft", "message", "Invite", "paper", "Match", "Approved", "error", "couldn't", "could not", "Nothing"), 80)
        screen = _main(page)
        ok = working and used and not _other_labels(screen, label)
        return ok, screen, f"working={working} rest_of_page={used}"
    if situation == "the server stopped and started":
        return _restart_job(job, pages, folder, origin, restart, stand, before)
    _run_job(job, pages, folder)
    if situation == "a model that fails once":
        if job == "pay":
            _settle_pay(pages, 30)
        else:
            _drain(stand, 20)
            page.wait_for_timeout(800)
        screen = _main(page)
        noticed = any(phrase in screen for phrase in ("could not", "couldn't", "Nothing was paid", "Needs review", "not readable"))
        return (not noticed) and _isolated(pages), screen, "noticed an error" if noticed else "no error sentence"
    if situation == "a model that always fails":
        if job == "pay":
            _settle_pay(pages, 30)
        else:
            _drain(stand, 20)
            page.wait_for_timeout(800)
        screen = _main(page)
        if stand.mark() == before:
            return _job_landed(job, pages) and _isolated(pages), screen, "no model call"
        plain = any(phrase in screen for phrase in ("could not", "couldn't", "Nothing was paid", "not readable", "Try again", "used up", "works again"))
        kept = label in screen or _has(page, '[data-action="pay-now"], [data-action="save-vendor"], [data-action="ask-send"], [data-action="save-bill"]')
        return plain and kept and _isolated(pages), screen, f"plain={plain} button_or_text={kept}"
    if situation == "the day's limit reached":
        _drain(stand, 8)
        _finish(page, WHEN, 6)
        screen = _main(page)
        told = any(phrase in screen for phrase in WHEN)
        kept = label in screen or _value_kept(page, label)
        calls = stand.mark() - before
        if calls == 0 and not told:
            return _isolated(pages) and (label in screen or job in {"approve", "autopay on", "match a bank file", "first visit and tour"}), screen, "This job does not use the day's limit."
        return told and kept and _isolated(pages), screen, f"when={told} kept={kept}"
    if job == "pay":
        _settle_pay(pages, 45)
    else:
        _finish(page, (label, "Pay now", "PAID", "Vendor", "Bill", "draft", "message", "Invite", "Approved", "tour", "could not"), 20)
    _drain(stand, 20)
    screen = _all_screens(pages) if len(pages) > 1 else _main(page)
    stuck = job == "pay" and _pay_stuck(pages)
    isolated = _isolated(pages)
    asked = stand.mark() > before
    if job in MODEL_JOBS and not asked and not stuck:
        return False, screen, "this job never asked the model"
    note = "Lightchain could not run that job" if stuck else ("own data only" if isolated else "another company's words were on the page")
    return (not stuck) and isolated and _job_landed(job, pages), screen, note


def _value_kept(page, label: str) -> bool:
    for selector in ('input[name="legal_name"]', 'input[name="invoice_number"]', 'textarea[name="text"]', 'textarea'):
        if _has(page, selector):
            try:
                if label in (page.locator(selector).first.input_value() or ""):
                    return True
            except Exception:
                continue
    return label in _snap(page)


def _during_slow_prepare(job, pages, stand, before, folder):
    _run_job(job, pages, folder)
    return _during_slow(pages[0][0], stand, before)


def _all_screens(pages) -> str:
    parts = []
    for page, label in pages:
        raw = _main(page)
        tail = raw[-320:] if len(raw) > 320 else raw
        parts.append(label + ": " + _clean(tail))
    return " || ".join(parts)


def _pay_stuck(pages) -> bool:
    for page, _label in pages:
        text = _main(page)
        if "could not run that job" in text or "Nothing was paid" in text:
            return True
    return False


def _settle_pay(pages, seconds: float) -> None:
    """Wait until each company has left the idle bill, or the stuck sentence appears."""
    end = time.time() + seconds
    while time.time() < end:
        texts = [_main(page) for page, _label in pages]
        if any("could not run that job" in text or "Nothing was paid" in text for text in texts):
            return
        moved = []
        for text in texts:
            moved.append(any(phrase in text for phrase in ("Confirm", "PAID IN FULL", "payment PIN", "could not run that job", "Nothing was paid")))
        if all(moved):
            pages[0][0].wait_for_timeout(1200)
            return
        pages[0][0].wait_for_timeout(400)


def _job_landed(job, pages) -> bool:
    screen = _main(pages[0][0])
    if job == "pay":
        return not _pay_stuck(pages)
    if job == "add a vendor":
        return all(name in _main(page) for page, name in pages)
    if job == "add a bill by hand":
        return all(("GL-" in _main(page) or name in _main(page)) for page, name in pages)
    if job == "write a message":
        return all(name in _main(page) for page, name in pages)
    if job == "invite a person":
        return "Invite" in screen or "wallet" in screen.lower() or "team" in screen.lower()
    if job == "approve":
        return all("could not run that job" not in _main(page) for page, _name in pages)
    if job in {"autopay on", "ask", "fill a form", "a helper makes a draft", "read a bill from a PDF and from a picture", "a paper goes into a drawer", "match a bank file"}:
        return all("could not run that job" not in _main(page) for page, _name in pages)
    return True


def _run_job(job, pages, folder: Path):
    if job == "add a vendor":
        _vendors(pages)
    elif job == "add a bill by hand":
        _bills(pages)
    elif job == "read a bill from a PDF and from a picture":
        _read(pages, folder)
    elif job == "approve":
        _approve(pages)
    elif job == "pay":
        _pay(pages)
    elif job == "autopay on":
        _each(pages, lambda page, label: (_go(page, "#/vendors"), _press(page, 'a[href^="#/vendor/"]'), _press(page, '[data-action="autopay-setup"]')))
    elif job == "ask":
        _ask(pages)
    elif job == "fill a form":
        _form(pages)
    elif job == "a helper makes a draft":
        _helper(pages)
    elif job == "a paper goes into a drawer":
        _paper(pages, folder)
    elif job == "match a bank file":
        _each(pages, lambda page, label: (_go(page, "#/reconcile"), _press(page, '[data-action="reconcile-sample"]'), _press(page, '[data-action="reconcile-suggest"]')))
    elif job == "write a message":
        _message(pages)
    elif job == "invite a person":
        _invite(pages)


def _each(pages, fn):
    for page, label in pages:
        fn(page, label)


def _approve(pages):
    for page, _label in pages:
        _go(page, "#/approvals")
        enabled = page.locator('[data-action="approve"]:not([disabled])')
        if enabled.count() > 0:
            enabled.first.click(timeout=8000, no_wait_after=True)
            continue
        text = _main(page)
        if "Over your" not in text and "must raise the limit" not in text and "Payment is blocked" not in text:
            raise RuntimeError("Approve was not offered")


def _pay(pages):
    missing = []
    for page, label in pages:
        _go(page, "#/bill/b-nd5")
        try:
            page.locator('[data-action="pay-now"]').first.wait_for(state="visible", timeout=8000)
        except PlaywrightTimeout:
            missing.append(label)
    if missing:
        raise RuntimeError("Pay now was not on the bill")
    for page, _label in pages:
        page.locator('[data-action="pay-now"]').first.click(timeout=8000, no_wait_after=True)


def _vendors(pages):
    for page, label in pages:
        _go(page, "#/vendor/new")
        page.locator('input[name="legal_name"]').wait_for(state="visible", timeout=8000)
        _fill(page, 'input[name="legal_name"]', label)
        _fill(page, 'input[name="pay_site"]', "https://pay.example")
    for page, _label in pages:
        _press(page, '[data-action="save-vendor"]')
    pages[0][0].wait_for_timeout(800)
    for page, _label in pages:
        _go(page, "#/vendors")


def _bills(pages):
    for page, label in pages:
        _go(page, "#/bill/new")
        page.locator('input[name="invoice_number"]').wait_for(state="visible", timeout=8000)
        _fill(page, 'input[name="invoice_number"]', "GL-" + label.split()[0])
    for page, _label in pages:
        _press(page, '[data-action="save-bill"]')
    pages[0][0].wait_for_timeout(800)


def _read(pages, folder: Path):
    pdf, png = _files(folder)
    for page, _label in pages:
        _go(page, "#/bills")
        if _has(page, 'input[data-action="intake-files"]'):
            page.locator('input[data-action="intake-files"]').nth(0).set_input_files(str(pdf))
            page.wait_for_timeout(300)
            if page.locator('input[data-action="intake-files"]').count() > 1:
                page.locator('input[data-action="intake-files"]').nth(1).set_input_files(str(png))


def _ask(pages):
    for page, label in pages:
        _press(page, '[data-action="ask-open"]')
        _fill(page, 'aside.ask-panel input[name="question"]', f"How many open bills does {label} have?")
    for page, _label in pages:
        _press(page, 'aside.ask-panel [data-action="ask-send"]')


def _form(pages):
    for page, label in pages:
        _go(page, "#/forms")
        if _has(page, '[data-action="use-sample-form"]'):
            _press(page, '[data-action="use-sample-form"]')
        _fill(page, 'input[name="purpose"]', label)
    for page, _label in pages:
        _press(page, '[data-action="fill-form"]')


def _helper(pages):
    for page, label in pages:
        _go(page, "#/helpers")
        _press(page, '[data-action="helper-offer"]')
        page.locator('[data-action="helper-add-template"]').first.wait_for(state="visible", timeout=6000)
        web = page.locator('[data-action="helper-add-template"][data-name="web"]')
        (web.first if web.count() else page.locator('[data-action="helper-add-template"]').first).click()
        page.locator('a[href^="#/helpers/"]').first.wait_for(state="visible", timeout=8000)
        page.locator('a[href^="#/helpers/"]').first.click()
        _fill(page, 'textarea[name="site_change"]', label)
    for page, _label in pages:
        _press(page, '[data-action="helper-site-draft"]')


def _paper(pages, folder: Path):
    pdf, _png = _files(folder)
    for page, label in pages:
        _go(page, "#/papers")
        if _has(page, "#paper-files"):
            page.locator("#paper-files").set_input_files(str(pdf))
        _fill(page, "#paper-name", label) if _has(page, "#paper-name") else None
    for page, _label in pages:
        _press(page, '[data-action="paper-save"]')


def _message(pages):
    for page, label in pages:
        _go(page, "#/messages")
        _fill(page, 'textarea[name="text"]', f"{label} closed Sunday")
    for page, _label in pages:
        _press(page, '[data-action="message-send"]')


def _invite(pages):
    for page, label in pages:
        _go(page, "#/team")
        _fill(page, 'input[name="wallet"]', label)
    for page, _label in pages:
        _press(page, '[data-action="invite"]')


def _restart_job(job, pages, folder, origin, restart, stand, before):
    page = pages[0][0]
    _run_job(job, pages, folder)
    # The pay run opens the vendor site before the model answers. Kill while that is in flight.
    end = time.time() + (12 if job == "pay" else 2)
    while time.time() < end and stand.mark() == before:
        page.wait_for_timeout(200)
    mid = _main(page)
    restart()
    try:
        page.goto(origin + "/", wait_until="domcontentloaded")
        page.wait_for_timeout(800)
    except Exception:
        pass
    if _has(page, 'input[name="login_pin"]'):
        try:
            _unlock(page)
        except Exception:
            pass
    if not _has(page, 'a[data-nav="bills"]'):
        try:
            _leave_tour(page, origin)
            _open_desk(page, origin)
        except Exception:
            pass
    if job == "pay":
        _go(page, "#/bill/b-nd5")
        page.wait_for_timeout(800)
    screen = _main(page)
    paid = screen.count("PAID IN FULL")
    again = _has(page, '[data-action="pay-now"], [data-action="save-vendor"], [data-action="ask-send"], [data-action="save-bill"], [data-action="start-tour"]') or "Bills" in screen
    ok = paid < 2 and (again or any(phrase in screen for phrase in ("Nothing was paid", "could not", "couldn't", "running", "Confirm")))
    return ok, screen, f"middle={_clean(mid)[:120]} paid_stamps={paid} can_start={again}"


def test_real_life_ai_fields(tmp_path):
    _ready()
    _KEPT.clear()
    # The browser service runs in this process. Betty's server sends it this same test token.
    os.environ["BROWSER_TOKEN"] = "test-browser-token"
    os.environ["BROWSER_DRIVER"] = "playwright"
    os.environ["ALLOWED_HOSTS"] = "127.0.0.1"
    os.environ["SAMPLE_BILLER_HOST"] = "127.0.0.1"
    stand = StandIn()
    stand.delay = 60.0
    stand.start()
    rows = []
    browser_port = _port()
    biller_port = _port()
    os.environ["SAMPLE_BILLER_ORIGIN"] = f"http://127.0.0.1:{biller_port}"
    from betty_browser.server import app as browser_app
    from sample_biller.site import app as biller_app
    from sample_biller.site import reset_bills

    reset_bills()
    side = [_serve(browser_app, browser_port), _serve(biller_app, biller_port)]
    _wait_health(f"http://127.0.0.1:{browser_port}/health")
    _wait_health(f"http://127.0.0.1:{biller_port}/health")
    try:
        with sync_playwright() as play:
            browser = _browser(play)
            try:
                for situation in _picked():
                    limited = situation == "the day's limit reached"
                    company = tmp_path / situation.replace(" ", "-")
                    company.mkdir(parents=True, exist_ok=True)
                    port = _port()
                    proc = _boot_process(company, stand, browser_port, biller_port, port, limited)
                    origin = f"http://localhost:{port}"
                    _wait_health(origin + "/api/health")
                    proc_box = [proc]

                    def restart(company=company, port=port, limited=limited):
                        _stop_proc(proc_box[0])
                        time.sleep(0.4)
                        fresh = _boot_process(company, stand, browser_port, biller_port, port, limited)
                        proc_box[0] = fresh
                        _wait_health(f"http://localhost:{port}/api/health")

                    restart_fn = restart if situation == "the server stopped and started" else (lambda: None)
                    count = 3 if situation == "three companies at once" else 1
                    contexts = []
                    pages = []
                    for index in range(count):
                        context = browser.new_context(viewport={"width": 1366, "height": 768})
                        page = context.new_page()
                        page.set_default_timeout(8000)
                        page.on("dialog", lambda dialog: dialog.accept())
                        _settle(page, Account.create())
                        contexts.append(context)
                        pages.append((page, LABELS[index]))
                    try:
                        rows.extend(_do(pages, situation, stand, company, origin, restart_fn))
                    finally:
                        for context in contexts:
                            context.close()
                        _stop_proc(proc_box[0])
            finally:
                browser.close()
    finally:
        for item in side:
            item.should_exit = True
        _browser_clear(browser_port)
        stand.stop()
    _save(_KEPT)
    assert len(rows) == len(JOBS) * len(_picked())
