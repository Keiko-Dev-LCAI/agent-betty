"""Record a self-hosted morning. Headless. Wallets and PINs stay in memory.

The video directory is MORNING_VIDEO. This file does not name a home folder.
"""

from __future__ import annotations

import importlib
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from eth_account import Account  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

import tests.test_morning_start as morning  # noqa: E402

LOG = Path("/tmp/ab-m7-record.txt")  # noqa: S108  this path is the named scratch file for this check
HOLD_MS = 2500


def log(line):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def launch(play, person, folder, origin, unix, video_dir):
    folder.mkdir(parents=True, exist_ok=True)
    kwargs = {
        "channel": "chrome",
        "headless": True,
        "args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
        "viewport": {"width": 1920, "height": 1080},
        "timezone_id": "America/Los_Angeles",
        "locale": "en-US",
        "service_workers": "block",
    }
    if video_dir is not None:
        video_dir.mkdir(parents=True, exist_ok=True)
        kwargs["record_video_dir"] = str(video_dir)
        kwargs["record_video_size"] = {"width": 1920, "height": 1080}
    context = play.chromium.launch_persistent_context(str(folder), **kwargs)
    page = context.pages[0]
    page.expose_function(
        "bettySign",
        lambda payload: morning._sign_hex(person["account"], str(payload)),
    )
    page.add_init_script(morning.SHIM % __import__("json").dumps(person["account"].address))
    context.clock.install(time=unix)
    context.clock.resume()
    return context, page


def settle(page, origin):
    time.sleep(12)
    page.goto(origin + "/", wait_until="domcontentloaded")
    page.wait_for_function(
        """() => {
          if (document.querySelector('[data-action="unlock"]')) return true;
          if (document.querySelector('[data-action="sign-in"]')) return true;
          if (document.querySelector('h1')) return true;
          return false;
        }""",
        timeout=30000,
    )


def hold(page, dest):
    morning._redact(page)
    page.screenshot(path=str(dest))
    page.wait_for_timeout(HOLD_MS)


def save_clip(context, dest, raw):
    try:
        context.close()
    except Exception:
        logging.getLogger("agentbetty.record").debug("clip close failed", exc_info=True)
    clips = sorted(raw.glob("*.webm"))
    if not clips:
        raise RuntimeError("clip missing")
    clips[-1].replace(dest)


def signin_clip(play, person, folder, origin, unix, out, role):
    raw = out / f"_raw-{role}-signin"
    context, page = launch(play, person, folder, origin, unix, raw)
    try:
        settle(page, origin)
        page.locator('[data-action="sign-in"]').wait_for(timeout=20000)
        hold(page, out / f"{role}-signin.png")
        log(role + " sign-in")
    finally:
        save_clip(context, out / f"{role}-signin.webm", raw)
    shutil.rmtree(raw, ignore_errors=True)


def reach_lock(play, person, folder, origin, unix):
    context, page = launch(play, person, folder, origin, unix, None)
    try:
        settle(page, origin)
        kind = morning._boot(page, person, "rec", stay=True, stop_at="lock")
        if kind != "lock":
            raise RuntimeError("lock was not shown")
        morning._unlock(page, person)
        page.wait_for_function(
            """() => document.querySelector('h1.morning-hello')
              || document.querySelector('[data-action="setup-look"]')
              || document.querySelector('[data-action="setup-dismiss"]')""",
            timeout=30000,
        )
        if page.locator('[data-action="setup-look"]').count():
            time.sleep(12)
            page.locator('[data-action="setup-look"]').click()
            page.locator("h1.morning-hello").wait_for(timeout=45000)
        if person.get("role") == "owner":
            page.evaluate("location.hash = '#/dashboard'")
            page.locator('[data-action="setup-dismiss"]').first.wait_for(timeout=20000)
            page.locator('[data-action="setup-dismiss"]').first.click()
            page.locator('[data-action="setup-dismiss"]').wait_for(state="hidden", timeout=20000)
        page.evaluate("() => localStorage.removeItem('ab.morning')")
        log(person_role(person) + " locked off camera")
    finally:
        context.close()


def person_role(person):
    return person.get("role") or "person"


def morning_clip(play, person, folder, origin, unix, out, role):
    raw = out / f"_raw-{role}-morning"
    context, page = launch(play, person, folder, origin, unix, raw)
    try:
        settle(page, origin)
        page.locator('[data-action="unlock"]').wait_for(timeout=20000)
        hold(page, out / f"{role}-lock.png")
        morning._unlock(page, person)
        try:
            page.locator("h1.morning-hello").wait_for(timeout=15000)
        except Exception:
            page.evaluate("location.hash = '#/briefing'")
            page.locator("h1.morning-hello").wait_for(timeout=20000)
        morning._show_morning(page)
        hold(page, out / f"{role}-morning.png")
        page.locator(".morning-block a.btn").first.click()
        page.wait_for_function(
            """() => {
              const node = document.querySelector("h1");
              const text = node ? node.textContent.trim() : "";
              return text && !text.startsWith("Good morning");
            }""",
            timeout=20000,
        )
        page.wait_for_timeout(600)
        hold(page, out / f"{role}-item.png")
        log(role + " morning")
    finally:
        save_clip(context, out / f"{role}-morning.webm", raw)
    shutil.rmtree(raw, ignore_errors=True)


def last_frame(clip, dest):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return False
    subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        [ffmpeg, "-y", "-sseof", "-0.4", "-i", str(clip), "-frames:v", "1", str(dest)],
        check=False,
        capture_output=True,
    )
    return dest.is_file()


def build_company(play, owner, approver, origin, clock, folder):
    owner_desk = morning.Desk(play, owner, folder / "owner", origin, clock)
    approver_desk = morning.Desk(play, approver, folder / "approver", origin, clock)
    page = owner_desk.open()
    morning._boot(page, owner, "setup", stay=True)
    morning._save_company(page, "setup")
    vendor_ids = []
    for name, phone in morning.VENDORS:
        vendor_ids.append(morning._add_vendor(page, name, phone))
    approved = []
    for index, _number, amount, due, action in morning.BILLS:
        bill_id = morning._add_bill(page, vendor_ids[index], _number, amount, due)
        if action == "wait":
            morning._request(page, "setup")
        elif action == "approve":
            morning._request(page, "setup")
            approved.append(bill_id)
    for bill_id in approved:
        morning._approve(page, owner, bill_id, "setup")
    morning._event(page, "Dock walk", "2026-01-05")
    morning._event(page, "Glass check", "2026-01-05")
    page.evaluate("location.hash = '#/team'")
    page.locator('input[name="wallet"]').fill(approver["account"].address)
    page.locator('[data-action="invite"]').click()
    morning._pay(page, owner)
    page.locator(".modal-back").wait_for(state="hidden", timeout=30000)
    page.locator('input[name="wallet"]').fill("")
    approver_page = approver_desk.open()
    joined = morning._boot(approver_page, approver, "setup", stay=True, allow_join=True)
    if joined != "wait":
        raise RuntimeError("approver did not wait")
    owner_desk.page.reload(wait_until="domcontentloaded")
    shared_kind = "wait"
    for _ in range(3):
        morning._boot(owner_desk.page, owner, "setup", stay=True)
        morning._offer_pin(owner_desk.page, owner)
        if approver_page.locator('[data-action="reload-me"]').count():
            approver_page.locator('[data-action="reload-me"]').click()
        shared_kind = morning._boot(approver_page, approver, "setup", stay=True)
        if shared_kind != "wait":
            break
        owner_desk.page.reload(wait_until="domcontentloaded")
    if shared_kind == "wait":
        raise RuntimeError("key was not shared")
    morning._log_off(approver_page)
    approver_desk.close()
    morning._log_off(owner_desk.page)
    owner_desk.close()
    log("company ready")


def main():
    raw = os.environ.get("MORNING_VIDEO", "").strip()
    if not raw:
        log("FAIL no video directory")
        return 1
    if not shutil.which("google-chrome"):
        log("FAIL no browser")
        return 1
    out = Path(raw)
    out.mkdir(parents=True, exist_ok=True)
    morning.DEBUG = Path("/tmp/ab-m7-debug.txt")  # noqa: S108  this path is the named scratch file for this check
    morning.DEBUG.write_text("", encoding="utf-8")
    LOG.write_text("", encoding="utf-8")
    time_machine = importlib.import_module("time_machine")
    owner = {"account": Account.create(), "login": morning._pin(), "pay": morning._pin(), "role": "owner"}
    approver = {"account": Account.create(), "login": morning._pin(), "pay": morning._pin(), "role": "approver"}
    while approver["pay"] == approver["login"]:
        approver["pay"] = morning._pin()
    while owner["pay"] == owner["login"]:
        owner["pay"] = morning._pin()
    scratch = tempfile.TemporaryDirectory(prefix="ab-m7-")
    data = Path(scratch.name) / "betty-data"
    data.mkdir()
    os.environ["DATA_DIR"] = str(data)
    os.environ["BETTY_MODE"] = "self-hosted"
    os.environ["BETTY_AI"] = "mock"
    os.environ["AB_NO_THREADS"] = "1"
    os.environ["LIGHTCHAIN_API_KEY"] = ""
    os.environ["SESSION_SECRET"] = __import__("secrets").token_hex(16)
    os.environ["OWNER_WALLET"] = owner["account"].address
    os.environ["DEFAULT_SPENDING_LIMIT_USD"] = "100"
    import server

    app = importlib.reload(server).app
    port = morning._port()
    origin = f"http://127.0.0.1:{port}"
    running = morning._serve(app, port)
    clock = {"now": morning._when(1, 4, 16)}
    cm = time_machine.travel(morning._stamp(clock["now"]), tick=True)
    mover = cm.start()

    def go(unix):
        clock["now"] = unix
        mover.move_to(morning._stamp(unix), tick=True)

    try:
        morning._wait_up(port)
        with sync_playwright() as play:
            build_company(play, owner, approver, origin, clock, Path(scratch.name))
            go(morning._when(1, 5, 8))
            unix = clock["now"]
            for person, role in ((owner, "owner"), (approver, "approver")):
                folder = Path(scratch.name) / role
                signin_clip(play, person, folder, origin, unix, out, role)
                reach_lock(play, person, folder, origin, unix)
                morning_clip(play, person, folder, origin, unix, out, role)
        for role in ("owner", "approver"):
            for name in ("signin", "morning"):
                last_frame(out / f"{role}-{name}.webm", out / f"{role}-{name}-frame.png")
        log("done")
        return 0
    except Exception as exc:
        kind = type(exc).__name__
        text = str(exc)
        if text.startswith("scene "):
            log("FAIL " + text.split()[1])
        else:
            log("FAIL " + kind + " " + morning._safe(text)[:160])
        return 1
    finally:
        try:
            running.should_exit = True
        except Exception:
            logging.getLogger("agentbetty.record").debug("stop flag failed", exc_info=True)
        try:
            cm.stop()
        except Exception:
            logging.getLogger("agentbetty.record").debug("clock stop failed", exc_info=True)
        os.environ.pop("OWNER_WALLET", None)
        try:
            scratch.cleanup()
        except Exception:
            logging.getLogger("agentbetty.record").debug("scratch cleanup failed", exc_info=True)


if __name__ == "__main__":
    raise SystemExit(main())
