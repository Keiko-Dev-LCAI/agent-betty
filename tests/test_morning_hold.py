"""This morning draws the desk lists before runs and calendars answer.

The two answers are held. The page must already show the desk list and
"Still loading", and it must not say the morning is empty. After the answers
arrive, the page's own finished mark is what the test waits for.
"""

import importlib
import importlib.util
import json
import shutil
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

HARNESS = Path(__file__).with_name("test_duplicate_page.py")
LINK = "https://calendar.example/hold.ics"
TITLE = "Kiln door check"


def _load():
    spec = importlib.util.spec_from_file_location("ab_morning_harness", HARNESS)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _events():
    start = date.today() - timedelta(days=2)
    rows = []
    for offset in range(12):
        rows.append({
            "title": TITLE,
            "date": (start + timedelta(days=offset)).isoformat(),
            "all_day": True,
            "repeat": "none",
        })
    return rows


def _runs(request):
    path = request.url.split("?", 1)[0]
    return request.method == "GET" and path.endswith("/api/runs")


def test_morning_lists_draw_while_runs_and_calendar_are_held(monkeypatch, tmp_path):
    if not shutil.which("google-chrome"):
        pytest.skip("not run: no browser in the test env")
    if not Path("/tmp/ab-venv/lib/python3.14/site-packages/playwright/__init__.py").is_file():  # noqa: S108  this path is the named scratch file for this check
        pytest.importorskip("playwright")
    from playwright.sync_api import sync_playwright

    harness = _load()
    owner = harness._person()
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BETTY_MODE", "demo")
    monkeypatch.setenv("BETTY_AI", "mock")
    monkeypatch.setenv("AB_NO_THREADS", "1")
    monkeypatch.setenv("SESSION_SECRET", __import__("secrets").token_hex(16))
    monkeypatch.setenv("LIGHTCHAIN_API_KEY", "")
    monkeypatch.delenv("OWNER_WALLET", raising=False)
    import server

    app = importlib.reload(server).app
    port = harness._port()
    origin = f"http://127.0.0.1:{port}"
    running = harness._serve(app, port)
    state = {"cal": None, "runs": None}
    held_cal = []
    held_runs = []
    runs_body = {"status": 200, "content_type": "application/json", "body": '{"runs":[]}'}
    cal_ok = {
        "status": 200,
        "content_type": "application/json",
        "body": json.dumps({"events": _events()}),
    }
    cal_miss = {
        "status": 400,
        "content_type": "application/json",
        "body": json.dumps({"detail": "Could not read that calendar."}),
    }

    def take(route, bucket, key):
        ready = state[key]
        if ready is None:
            bucket.append(route)
            return
        route.fulfill(**ready)

    def release():
        for route in list(held_cal):
            route.fulfill(**state["cal"])
        held_cal.clear()
        for route in list(held_runs):
            route.fulfill(**state["runs"])
        held_runs.clear()

    try:
        harness._wait_url(origin + "/api/health")
        with sync_playwright() as play:
            browser = harness._launch(play) if hasattr(harness, "_launch") else None
            if browser is None:
                try:
                    browser = play.chromium.launch(
                        channel="chrome",
                        headless=True,
                        args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
                    )
                except Exception:
                    browser = play.chromium.launch(
                        headless=True,
                        args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
                    )
            try:
                context = browser.new_context(viewport={"width": 1280, "height": 900}, service_workers="block")
                # The morning date is the browser's day. Keep it on the suite clock.
                context.clock.install(time=datetime.now(timezone.utc).timestamp())
                context.clock.resume()
                page = context.new_page()
                harness._settle(page, owner["account"])
                harness._open(page, origin, owner)
                page.route("**/api/calendar/fetch", lambda route: take(route, held_cal, "cal"))
                page.route("**/api/runs", lambda route: take(route, held_runs, "runs") if _runs(route.request) else route.fallback())
                page.evaluate("() => { location.hash = '#/calendar'; }")
                page.locator('[data-action="cal-link-add"]').wait_for(timeout=30000)
                page.locator('[data-action="cal-link-add"]').click()
                page.locator('input[name="name"]').fill("Shop floor")
                page.locator('input[name="url"]').fill(LINK)
                with page.expect_request("**/api/calendar/fetch", timeout=30000):
                    page.locator('[data-action="cal-link-save"]').click()
                with page.expect_request(_runs, timeout=30000):
                    page.evaluate("() => { location.hash = '#/briefing'; }")
                page.locator('[data-morning-ready="0"]').wait_for(timeout=20000)
                early = page.locator(".morning-page").inner_text()
                assert "Waiting for approval" in early, harness._redact(early)
                assert "Still loading" in early, harness._redact(early)
                assert "Nothing needs you this morning" not in early, harness._redact(early)
                state["cal"] = cal_ok
                state["runs"] = runs_body
                release()
                page.locator('[data-morning-ready="1"]').wait_for(timeout=20000)
                arrived = page.locator(".morning-page").inner_text()
                assert TITLE in arrived, harness._redact(arrived)
                assert "Still loading" not in arrived, harness._redact(arrived)
                assert "Nothing needs you this morning" not in arrived, harness._redact(arrived)
                page.evaluate("() => { location.hash = '#/calendar'; }")
                page.locator('[data-action="cal-link-refresh"]').wait_for(timeout=20000)
                state["cal"] = cal_miss
                with page.expect_response("**/api/calendar/fetch", timeout=20000):
                    page.locator('[data-action="cal-link-refresh"]').click()
                # The reply can arrive before the page stores it. Wait for that
                # store, then open the morning page.
                page.locator(".cal-links .fine", has_text="Could not read that calendar.").wait_for(timeout=20000)
                state["runs"] = None
                with page.expect_request(_runs, timeout=30000):
                    page.evaluate("() => { location.hash = '#/briefing'; }")
                page.locator('[data-morning-ready="0"]').wait_for(timeout=20000)
                missed = page.locator(".morning-page").inner_text()
                assert "Couldn't load your calendar" in missed, harness._redact(missed)
                assert "Still loading" in missed, harness._redact(missed)
                assert "Waiting for approval" in missed, harness._redact(missed)
                assert "Nothing needs you this morning" not in missed, harness._redact(missed)
                state["runs"] = runs_body
                release()
                page.locator('[data-morning-ready="1"]').wait_for(timeout=20000)
                done = page.locator(".morning-page").inner_text()
                assert "Couldn't load your calendar" in done, harness._redact(done)
                assert "Still loading" not in done, harness._redact(done)
                assert "Nothing needs you this morning" not in done, harness._redact(done)
                assert TITLE in done, harness._redact(done)
                context.close()
            finally:
                browser.close()
    finally:
        running.should_exit = True
