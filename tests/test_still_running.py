"""Work that is still running shows again after a refresh, a second tab, and a new open.

The page asks the server. The job id is not kept in this tab's session storage.
"""

import importlib
import json
import shutil
import threading
import time
from pathlib import Path

import pytest

from tests.test_duplicate_page import _open, _person, _port, _reload, _serve, _settle, _snap, _wait_url


def _skip_without_browser():
    if not shutil.which("google-chrome"):
        pytest.skip("not run: no browser in the test env")
    if not Path("/tmp/ab-venv/lib/python3.14/site-packages/playwright/__init__.py").is_file():
        pytest.importorskip("playwright")


def _post(page, path, body, kind, record, needle):
    sent = page.evaluate(
        """async ([path, body, kind, record, needle]) => {
          const entries = performance.getEntriesByType("resource").map((row) => row.name);
          let src = entries.find((name) => name.includes("/js/app.js"));
          if (!src) {
            const boot = document.querySelector('script[src*="boot.js"]');
            if (boot && boot.src) src = boot.src.replace("boot.js", "app.js");
          }
          if (!src) return { status: 0, job: "", called: "no-module" };
          const mod = await import(src);
          const note = await mod.sealWork(kind, record, needle);
          if (!note || !note.iv || !note.ciphertext) return { status: 0, job: "", called: "no-note" };
          const sentBody = Object.assign({}, body, { note: { iv: note.iv, ciphertext: note.ciphertext } });
          const headers = { "Content-Type": "application/json" };
          const token = sessionStorage.getItem("ab.token") || localStorage.getItem("ab.token") || "";
          if (token) headers.Authorization = "Bearer " + token;
          const response = await fetch(path, { method: "POST", headers, body: JSON.stringify(sentBody) });
          const text = await response.text();
          let data = {};
          try { data = JSON.parse(text); } catch (error) { data = {}; }
          return { status: response.status, job: data.ai_job || "", called: data.called, ok: data.ok };
        }""",
        [path, body, kind, record, needle],
    )
    if sent["status"] != 200 or not sent["job"]:
        raise AssertionError(f"post {path} status {sent['status']} called {sent['called']}")
    return sent["job"]


def _stay(page):
    page.evaluate(
        """() => {
          const token = sessionStorage.getItem("ab.token") || "";
          if (!token) return;
          localStorage.setItem("ab.token", token);
          localStorage.setItem("ab.stay", "1");
        }"""
    )


def _banner(page, needle):
    try:
        page.locator("[data-open-job]").filter(has_text=needle).wait_for(timeout=20000)
    except Exception:
        raise AssertionError("open job was not on the page: " + needle + " " + _snap(page)) from None


def _fresh_page(context, person, origin):
    page = context.new_page()
    _settle(page, person["account"])
    _open(page, origin, person)
    return page


class _Hold:
    """Stop the model worker before it runs, so a job stays queued and unpaid."""

    def __init__(self):
        self._lock = threading.Lock()
        self._waiting = {}
        self._released = set()

    def wrap(self, real):
        def held(db, job, fn, biz="", pay=False):
            event = threading.Event()
            with self._lock:
                go = job in self._released
                if not go:
                    self._waiting[job] = event
            if not go:
                event.wait(120)
            return real(db, job, fn, biz, pay)

        return held

    def release(self, job):
        with self._lock:
            self._released.add(job)
            event = self._waiting.pop(job, None)
        if event:
            event.set()


def test_open_work_is_on_a_new_page(monkeypatch, tmp_path):
    _skip_without_browser()
    from playwright.sync_api import sync_playwright

    person = _person()
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BETTY_MODE", "demo")
    monkeypatch.setenv("BETTY_AI", "mock")
    monkeypatch.setenv("AB_NO_THREADS", "1")
    monkeypatch.setenv("SESSION_SECRET", __import__("secrets").token_hex(16))
    monkeypatch.setenv("LIGHTCHAIN_API_KEY", "")
    monkeypatch.delenv("OWNER_WALLET", raising=False)
    import ai_jobs
    import rolegate
    import server

    app = importlib.reload(server).app
    assert rolegate.gaps(app.router.routes) == []
    hold = _Hold()
    monkeypatch.setattr(ai_jobs, "_run", hold.wrap(ai_jobs._run))
    port = _port()
    origin = f"http://127.0.0.1:{port}"
    running = _serve(app, port)
    box = app.state.box
    try:
        _wait_url(origin + "/api/health")
        with sync_playwright() as play:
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
            context = browser.new_context(viewport={"width": 1280, "height": 900}, service_workers="block")
            page = context.new_page()
            _settle(page, person["account"])
            _open(page, origin, person)
            me = page.evaluate(
                """async () => {
                  const headers = {};
                  const token = sessionStorage.getItem("ab.token") || localStorage.getItem("ab.token") || "";
                  if (token) headers.Authorization = "Bearer " + token;
                  const row = await fetch("/api/me", { headers }).then((response) => response.json());
                  return { member_id: row.member_id || "", business_id: row.business_id || "" };
                }"""
            )
            assert me["member_id"] and me["business_id"]
            box.db.update_business(me["business_id"], briefing_summary=1, report_take=1)
            _stay(page)
            kinds = [
                ("/api/ask", {"mode": "data", "question": "cedar-ask-771", "excerpts": "", "ledger": "", "bill_count": 0, "today": "2026-12-26", "tz": "UTC"}, "ask", "ask", "cedar-ask-771"),
                ("/api/read", {"task": "bill", "data": "cedar-bill-771"}, "bill", "bill-771", "cedar-bill-771"),
                ("/api/read", {"task": "bank", "data": "cedar-bank-771"}, "bank", "bank", "cedar-bank-771"),
                ("/api/helpers/post-draft", {"action": "write", "place": "x", "request": "cedar-helper-771"}, "post", "helper-771", "cedar-helper-771"),
                ("/api/briefing/summary", {"items": [{"vendor": "Cedar", "amount": "1.00", "due": "2026-12-26", "title": "cedar-brief-771"}]}, "briefing", "briefing", "cedar-brief-771"),
                ("/api/reports/take", {"totals": {"spend_cents": 100, "open_cents": 50}, "vendors": [{"name": "cedar-review-771", "cents": 100}]}, "review", "review", "cedar-review-771"),
                ("/api/office/map", {"file": "cedar-office-771", "sheet": "One", "grid": [["Item", "Qty"], ["Cedar", "1"]]}, "office", "office", "cedar-office-771"),
            ]
            try:
                for path, body, kind, record, needle in kinds:
                    job = _post(page, path, body, kind, record, needle)
                    _reload(page, person)
                    _banner(page, needle)
                    second = _fresh_page(context, person, origin)
                    try:
                        _banner(second, needle)
                    finally:
                        second.close()
                    page.close()
                    page = _fresh_page(context, person, origin)
                    _banner(page, needle)
                    hold.release(job)
                    _wait_settled(page, job)
                _stopped(page, box, hold, person)
                _closed_to_others(page, box, me)
                _form_still_open(page, person, me)
            finally:
                context.close()
                browser.close()
    finally:
        running.should_exit = True


def _wait_settled(page, job):
    deadline = time.time() + 30
    last = ""
    while time.time() < deadline:
        row = page.evaluate(
            """async (job) => {
              const headers = {};
              const token = sessionStorage.getItem("ab.token") || localStorage.getItem("ab.token") || "";
              if (token) headers.Authorization = "Bearer " + token;
              const response = await fetch("/api/ai-jobs/" + encodeURIComponent(job), { headers });
              if (response.status === 404) return { status: 404, state: "" };
              const data = await response.json();
              return { status: response.status, state: data.status || "" };
            }""",
            job,
        )
        last = str(row.get("state") or row.get("status"))
        if row.get("state") in {"done", "failed"}:
            return
        time.sleep(0.3)
    raise AssertionError("job did not settle " + last)


def _stopped(page, box, hold, person):
    job = _post(page, "/api/ask", {
        "mode": "data",
        "question": "cedar-stop-771",
        "excerpts": "",
        "ledger": "",
        "bill_count": 0,
        "today": "2026-12-26",
        "tz": "UTC",
    }, "ask", "ask", "cedar-stop-771")
    box.db.release_open_ai_jobs()
    _reload(page, person)
    _banner(page, "Interrupted. Nothing was answered.")
    _banner(page, "cedar-stop-771")
    try:
        page.locator('[data-open-job] [data-action="open-job-retry"]').wait_for(timeout=5000)
    except Exception:
        raise AssertionError("try again was not on the interrupted job") from None
    with box.db.lock:
        box.db.conn.execute("DELETE FROM ai_jobs WHERE id=?", (job,))
        box.db.conn.commit()
    import ai_jobs
    ai_jobs.abandon(job)
    hold.release(job)


def _closed_to_others(page, box, me):
    import ai_jobs
    own = box.db.create_ai_job(
        me["business_id"], "ask", member_id=me["member_id"],
        note_json=json.dumps({"path": "/api/ask", "body": {"question": "own-open-771"}}),
    )
    box.db.finish_ai_job(own["id"], "done", {"ok": True, "text": "own-open-771"}, "", "", 0)
    other = box.db.create_ai_job(
        me["business_id"], "ask", member_id="someone-else",
        note_json=json.dumps({"path": "/api/ask", "body": {"question": "other-person-771"}}),
    )
    box.db.finish_ai_job(other["id"], "done", {"ok": True, "text": "other-person-771"}, "", "", 0)
    paid = box.db.create_ai_job(
        me["business_id"], "pay", member_id=me["member_id"],
        note_json=json.dumps({"path": "/api/runs", "body": {"question": "pay-kind-771"}}),
    )
    box.db.finish_ai_job(paid["id"], "done", {"ok": True, "text": "pay-kind-771"}, "", "", 0)
    form = box.db.create_ai_job(
        me["business_id"], "form", member_id=me["member_id"],
        note_json=json.dumps({"path": "/api/forms/start", "body": {"question": "form-kind-771"}}),
    )
    hidden = page.evaluate(
        """async ([otherId, ownId]) => {
          const headers = {};
          const token = sessionStorage.getItem("ab.token") || localStorage.getItem("ab.token") || "";
          if (token) headers.Authorization = "Bearer " + token;
          const read = async (path) => {
            for (let attempt = 0; attempt < 6; attempt += 1) {
              const response = await fetch(path, { headers });
              if (response.status === 429 && attempt < 5) {
                const wait = Number(response.headers.get("retry-after")) || 1;
                await new Promise((resolve) => setTimeout(resolve, Math.min(wait, 3) * 1000));
                continue;
              }
              return { status: response.status, text: await response.text() };
            }
            return { status: 429, text: "" };
          };
          const opened = await read("/api/ai-jobs/open");
          const one = await read("/api/ai-jobs/" + encodeURIComponent(otherId));
          const first = await read("/api/ai-jobs/" + encodeURIComponent(ownId));
          const second = await read("/api/ai-jobs/" + encodeURIComponent(ownId));
          const savedResponse = await fetch("/api/ai-jobs/" + encodeURIComponent(ownId) + "/saved", {
            method: "POST",
            headers: Object.assign({ "Content-Type": "application/json" }, headers),
            body: "{}",
          });
          const third = await read("/api/ai-jobs/" + encodeURIComponent(ownId));
          let count = -1;
          try { count = (JSON.parse(opened.text).jobs || []).length; } catch (error) { count = -1; }
          return {
            openStatus: opened.status,
            count,
            ownId: opened.text.includes(ownId),
            ownWords: opened.text.includes("own-open-771"),
            other: opened.text.includes("other-person-771"),
            pay: opened.text.includes("pay-kind-771"),
            form: opened.text.includes("form-kind-771"),
            secret: opened.text.includes("note-secret-771"),
            otherStatus: one.status,
            firstKept: first.text.includes("own-open-771"),
            secondKept: second.text.includes("own-open-771"),
            saved: savedResponse.status,
            thirdKept: third.text.includes("own-open-771"),
          };
        }""",
        [other["id"], own["id"]],
    )
    assert hidden["openStatus"] == 200
    assert hidden["ownId"] is True, hidden["count"]
    assert hidden["ownWords"] is False
    assert hidden["other"] is False
    assert hidden["pay"] is False
    assert hidden["form"] is False
    assert hidden["secret"] is False
    assert hidden["otherStatus"] == 404
    assert hidden["firstKept"] is True
    assert hidden["secondKept"] is True
    assert hidden["saved"] == 200
    assert hidden["thirdKept"] is True
    opened = box.db.list_open_ai_jobs(me["business_id"], me["member_id"])
    assert own["id"] not in [row["id"] for row in opened]
    with box.db.lock:
        box.db.conn.execute(
            "UPDATE ai_jobs SET saved_at=? WHERE id=?",
            ("2000-01-01T00:00:00Z", own["id"]),
        )
        box.db.conn.commit()
    box.db.sweep_demo(7)
    fourth = page.evaluate(
        """async (id) => {
          const headers = {};
          const token = sessionStorage.getItem("ab.token") || localStorage.getItem("ab.token") || "";
          if (token) headers.Authorization = "Bearer " + token;
          const response = await fetch("/api/ai-jobs/" + encodeURIComponent(id), { headers });
          return (await response.text()).includes("own-open-771");
        }""",
        own["id"],
    )
    assert fourth is False
    plain = {
        "path": "/api/helpers/site-live",
        "body": {"change": "cedar", "secret": "note-secret-771"},
        "secret": "note-secret-771",
        "password": "note-secret-771",
    }
    assert ai_jobs.locked_note(plain) == ""
    kept = ai_jobs.locked_note({"iv": "abc", "ciphertext": "def", "secret": "note-secret-771"})
    assert "abc" in kept and "def" in kept
    assert "note-secret-771" not in kept
    empty = ai_jobs.note_from(json.dumps({
        "path": "/api/ask",
        "body": {"question": "own-open-771", "secret": "note-secret-771"},
    }))
    assert empty == {"iv": "", "ciphertext": ""}
    del form


def _form_still_open(page, person, me):
    import forms
    run_id = "cedarform771"
    forms._RUNS[run_id] = {
        "id": run_id,
        "business_id": me["business_id"],
        "wallet": "",
        "url": "https://example.test/form",
        "host": "example.test",
        "status": "running",
        "message": "Filling the cedar form.",
        "fields": [],
        "needs": [],
        "screenshot": "",
        "date": "",
        "opened_at": time.time(),
        "bag": {},
        "cancel": False,
        "done_at": 0,
        "stop": None,
    }
    try:
        _reload(page, person)
        page.locator("text=Filling the cedar form.").wait_for(timeout=20000)
    finally:
        forms._RUNS.pop(run_id, None)
