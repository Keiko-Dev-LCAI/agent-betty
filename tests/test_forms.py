"""Part D. Practice form fill, reports in the browser, and the review-model note."""

import json
import os
import shutil
import socket
import subprocess
import threading
import time
from pathlib import Path

import httpx
import pytest
import uvicorn

from tests.aiwait import finish
from betty_browser.drivers import DriverError, HtmlSession
from practice_ai import FILING_STOP, SENSITIVE_STOP, PracticeAI, next_action, plan_form
from sample_biller.site import FORM_POSTS
from tests.test_api import _agree_and_pin, _fresh, _sign_in

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
assert NODE
DECOY = "99-9999999"


@pytest.fixture(autouse=True)
def _html_browser(monkeypatch):
    monkeypatch.setenv("BROWSER_DRIVER", "html")
    monkeypatch.setenv("BROWSER_TOKEN", "test-browser-token")
    # The app under test is demo. This fixture pins the HTML double.
    import betty_browser.server as browser
    monkeypatch.setattr(browser, "_driver_name", lambda: "html")


def _port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _serve(app, port: int) -> uvicorn.Server:
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", access_log=False)
    server = uvicorn.Server(config)
    server.install_signal_handlers = lambda: None
    threading.Thread(target=server.run, name=f"ab-form-{port}", daemon=True).start()
    return server


def _wait_url(url: str):
    last = ""
    for _ in range(80):
        try:
            response = httpx.get(url, timeout=0.4)
            if response.status_code == 200:
                return
            last = str(response.status_code)
        except httpx.HTTPError as exc:
            last = type(exc).__name__
        time.sleep(0.05)
    raise RuntimeError(f"not up: {url} {last}")


@pytest.fixture(scope="module")
def stack():
    from betty_browser.server import app as browser_app
    from sample_biller.site import app as biller_app

    browser_port = _port()
    biller_port = _port()
    servers = [_serve(browser_app, browser_port), _serve(biller_app, biller_port)]
    _wait_url(f"http://127.0.0.1:{browser_port}/health")
    _wait_url(f"http://127.0.0.1:{biller_port}/health")
    yield {"browser": browser_port, "biller": biller_port}
    for server in servers:
        server.should_exit = True
    from betty_browser import server as browser_server
    for sid in list(browser_server._SESSIONS):
        browser_server._drop(sid)


def _app(monkeypatch, tmp_path, stack):
    return _fresh(
        monkeypatch,
        tmp_path,
        mode="demo",
        BETTY_AI="mock",
        BROWSER_URL=f"http://127.0.0.1:{stack['browser']}",
        BROWSER_TOKEN="test-browser-token",  # noqa: S106  this stand-in is not a credential
        ALLOWED_HOSTS="127.0.0.1",
        SAMPLE_BILLER_HOST="127.0.0.1",
        SAMPLE_BILLER_ORIGIN=f"http://127.0.0.1:{stack['biller']}",
    )


def _owner(client):
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers, "482913")
    return headers


def _profile():
    return {
        "name": "Sample Bakery",
        "address": "1 Dock Street",
        "phone": "555-0100",
        "email": "bakery@example.com",
        "w9": "yes",
    }


def _zero():
    FORM_POSTS["onboarding"] = 0
    FORM_POSTS["sensitive"] = 0


def test_plan_never_guesses_and_pay_path_stays():
    outline = {
        "title": "Supplier onboarding",
        "fields": [
            {"ref": "id:company", "label": "Company name", "name": "company", "type": "text"},
            {"ref": "id:w9", "label": "W-9 on file", "name": "w9", "type": "text"},
            {"ref": "id:notes", "label": "Notes", "name": "notes", "type": "text"},
        ],
    }
    plan = plan_form(outline, {"purpose": "New supplier account", "profile": {"name": "Sample Bakery"}})
    labels = {row["label"]: row for row in plan["fields"]}
    assert labels["Company name"]["value"] == "Sample Bakery"
    assert labels["Company name"]["source"] == "profile"
    assert labels["Notes"]["source"] == "you"
    assert all(row["label"] != "W-9 on file" for row in plan["fields"])
    assert any(row["label"] == "W-9 on file" for row in plan["needs"])
    sensitive = plan_form({
        "title": "Supplier onboarding",
        "fields": [{"ref": "id:ssn", "label": "SSN", "name": "ssn", "type": "text"}],
    }, {"profile": {"name": "Sample Bakery"}})
    assert sensitive["why"] == SENSITIVE_STOP
    assert sensitive["fields"] == []
    opened = plan_form({"title": "Form 1040", "fields": []}, {"purpose": "file the tax return"})
    assert opened["action"] == "fill"
    blocked = plan_form({
        "title": "Quarter packet",
        "fields": [{"ref": "id:packet", "label": "Packet", "name": "packet", "type": "file"}],
    }, {"purpose": "send the packet"})
    assert blocked["why"] == FILING_STOP
    pay = next_action(
        {"title": "Open bills", "text": [], "buttons": [{"ref": "id:bill", "text": "Invoice ND-1042"}]},
        {"invoice_number": "ND-1042"},
    )
    assert pay["action"] == "click"
    replied = PracticeAI().chat("pay", [{
        "role": "user",
        "content": json.dumps({
            "invoice_number": "ND-1042",
            "outline": {"title": "Open bills", "text": [], "buttons": [{"ref": "id:bill", "text": "Invoice ND-1042"}]},
        }),
    }])
    assert replied["parsed"]["action"] == "click"


def test_a_form_question_takes_its_kind_from_the_field():
    import forms

    outline = {
        "title": "Supplier onboarding",
        "fields": [
            {"ref": "id:w9", "label": "W-9 on file", "name": "w9", "type": "text"},
            {"ref": "id:born", "label": "W-9 on file", "name": "born", "type": "date"},
            {"ref": "id:ok", "label": "Start date", "name": "ok", "type": "checkbox"},
            {"ref": "id:color", "label": "Yes or no", "name": "color", "type": "radio", "options": ["Red", "Blue"]},
            {"ref": "id:when", "label": "A choice from its own list", "name": "when", "type": "time"},
            {"ref": "id:month", "label": "Opened", "name": "month", "type": "month"},
            {"ref": "id:week", "label": "Opened", "name": "week", "type": "week"},
            {"ref": "id:local", "label": "Opened", "name": "local", "type": "datetime-local"},
            {"ref": "id:pick", "label": "Desk", "name": "pick", "type": "select-one"},
            {"ref": "id:words", "label": "a date", "name": "words", "type": "text"},
        ],
    }
    plan = plan_form(outline, {})
    kinds = {row["ref"]: row for row in plan["needs"]}
    assert kinds["id:w9"]["kind"] == "words"
    assert "choices" not in kinds["id:w9"]
    assert kinds["id:born"]["kind"] == "a date"
    assert kinds["id:ok"]["kind"] == "yes or no"
    assert kinds["id:color"]["kind"] == "a choice from its own list"
    assert kinds["id:color"]["choices"] == ["Red", "Blue"]
    assert kinds["id:when"]["kind"] == "a date"
    assert kinds["id:month"]["kind"] == "a date"
    assert kinds["id:week"]["kind"] == "a date"
    assert kinds["id:local"]["kind"] == "a date"
    assert kinds["id:pick"]["kind"] == "a choice from its own list"
    assert "choices" not in kinds["id:pick"]
    assert kinds["id:words"]["kind"] == "words"
    trusted = forms._trusted(None, {}, outline)
    again = {row["ref"]: row["kind"] for row in trusted["needs"]}
    assert again["id:w9"] == "words"
    assert again["id:born"] == "a date"
    assert again["id:color"] == "a choice from its own list"


def test_the_form_page_names_the_site_the_label_and_the_kind(tmp_path):
    from tests.bzutil import call_js, js_dir

    folder = js_dir(tmp_path)
    script = r"""
import { renderScreen } from "./view.js";
const state = {
  screen: "app",
  page: "forms",
  config: { mode: "demo", ai_mode: "mock" },
  me: { effective_role: "owner", role: "owner", status: "active" },
  docs: { bills: [], vendors: [], profile: { legal_name: "Sample Bakery" } },
  formRun: {
    status: "needs_you",
    host: "pay.sample.test",
    message: "Betty needs this",
    needs: [
      { ref: "w9", label: "W-9 on file", kind: "words" },
      { ref: "when", label: "Opened", kind: "a date" },
      { ref: "ok", label: "Agreed", kind: "yes or no" },
      { ref: "color", label: "Color", kind: "a choice from its own list", choices: ["Red", "Blue"] },
    ],
  },
};
function block(html, ref) {
  const at = html.indexOf(`data-need="${ref}"`);
  if (at < 0) throw new Error("missing " + ref);
  const start = html.lastIndexOf("<label>", at);
  return html.slice(start, at);
}
const html = renderScreen(state);
for (const ref of ["w9", "when", "ok", "color"]) {
  const row = block(html, ref);
  if (!row.includes("pay.sample.test asks for this.")) throw new Error("site " + ref);
  if (!row.includes("Save answers goes on with the form.")) throw new Error("save " + ref);
}
const w9 = block(html, "w9");
if (!w9.includes("W-9 on file") || !w9.includes("This field takes words.")) throw new Error("words");
if (w9.includes("a date") || w9.includes("tax form")) throw new Error("glossary");
if (!block(html, "when").includes("Opened") || !block(html, "when").includes("This field takes a date.")) throw new Error("date");
if (!block(html, "ok").includes("This field takes yes or no.")) throw new Error("yes");
const color = block(html, "color");
if (!color.includes("This field takes a choice from its own list: Red, Blue.")) throw new Error("choice");
if (!html.includes('data-action="form-answers"') || !html.includes("Save answers")) throw new Error("button");
if (!html.includes("Betty needs this")) throw new Error("heading");
const quiet = renderScreen({ ...state, formRun: { ...state.formRun, host: "" } });
if (quiet.includes("asks for this")) throw new Error("empty host");
if (!block(quiet, "w9").includes("This field takes words.")) throw new Error("kind stays");
process.stdout.write("ok");
"""
    ran = call_js(folder, script)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"


def test_allowlist_refuses_another_host():
    session = HtmlSession("127.0.0.1")
    with pytest.raises(DriverError, match="outside this run"):
        session.goto("http://evil.example/nope")
    session.close()


def test_sample_form_waits_for_pin(monkeypatch, tmp_path, stack):
    _zero()
    seen = []

    class Spy(PracticeAI):
        def chat(self, job, messages, max_tokens=256, require_json=True):
            seen.append((job, json.dumps(messages)))
            return super().chat(job, messages, max_tokens)

    client = _app(monkeypatch, tmp_path, stack)
    import practice_ai
    monkeypatch.setattr(practice_ai, "PracticeAI", Spy)
    headers = _owner(client)
    started = client.post("/api/forms/start", headers=headers, json={
        "url": f"http://127.0.0.1:{stack['biller']}/onboarding",
        "purpose": "New supplier account",
        "profile": _profile(),
        "login": {"username": "someone", "password": "not-the-sample"},
    })
    assert started.status_code == 403, started.text
    assert "not-the-sample" not in started.text
    assert FORM_POSTS["onboarding"] == 0
    poisoned = client.post("/api/forms/start", headers=headers, json={
        "url": f"http://127.0.0.1:{stack['biller']}/onboarding",
        "purpose": "New supplier account",
        "profile": {**_profile(), "tax_id": DECOY},
    })
    assert poisoned.status_code == 422, poisoned.text
    assert poisoned.json()["detail"] == "That request was not valid: tax_id"
    opened = client.post("/api/forms/start", headers=headers, json={
        "url": f"http://127.0.0.1:{stack['biller']}/onboarding",
        "purpose": "New supplier account",
        "profile": _profile(),
    })
    assert opened.status_code == 200, opened.text
    body = opened.json()
    assert body["status"] == "confirm"
    assert FORM_POSTS["onboarding"] == 0
    values = {row["label"]: row["value"] for row in body["fields"]}
    assert values["Company name"] == "Sample Bakery"
    assert values["W-9 on file"] == "yes"
    assert DECOY not in opened.text
    assert seen and seen[0][0] == "form"
    assert DECOY not in seen[0][1]
    assert "not-the-sample" not in seen[0][1]
    bare = client.post(f"/api/forms/{body['id']}/submit", headers=headers, json={})
    assert bare.status_code == 400, bare.text
    assert bare.json()["detail"] == "Enter your payment PIN."
    assert FORM_POSTS["onboarding"] == 0
    done = client.post(f"/api/forms/{body['id']}/submit", headers=headers, json={"payment_pin": "482913"})
    assert done.status_code == 200, done.text
    submitted = done.json()
    assert submitted["status"] == "submitted"
    assert submitted["host"] == "127.0.0.1"
    assert FORM_POSTS["onboarding"] == 1
    assert DECOY not in done.text
    saved = client.post("/api/records", headers=headers, json={
        "kind": "form",
        "id": "form-1",
        "iv": "iviviviviviviviv",
        "ciphertext": "Y2lwaGVydGV4dA==",
        "title": "Vault door code",
    })
    assert saved.status_code == 200, saved.text
    assert "Vault door code" not in saved.text
    listed = client.get("/api/records?kind=form", headers=headers)
    assert listed.status_code == 200
    assert listed.json()["records"][0]["ciphertext"] == "Y2lwaGVydGV4dA=="
    assert "Vault door code" not in listed.text
    activity = client.get("/api/activity", headers=headers).json()["entries"]
    submits = [row for row in activity if row["action"] == "form_submit"]
    assert len(submits) == 1
    assert submits[0]["target"] == "127.0.0.1"
    blob = json.dumps(submits)
    assert "Sample Bakery" not in blob
    assert DECOY not in blob
    assert "bakery@example.com" not in blob


def test_sensitive_and_offsite_do_not_submit(monkeypatch, tmp_path, stack):
    _zero()
    client = _app(monkeypatch, tmp_path, stack)
    headers = _owner(client)
    stopped = client.post("/api/forms/start", headers=headers, json={
        "url": f"http://127.0.0.1:{stack['biller']}/onboarding-sensitive",
        "purpose": "Update the contact",
        "profile": _profile(),
    })
    assert stopped.status_code == 200, stopped.text
    assert stopped.json()["status"] == "stopped"
    assert stopped.json()["message"] == SENSITIVE_STOP
    assert stopped.json()["fields"] == []
    assert FORM_POSTS["sensitive"] == 0
    assert DECOY not in stopped.text
    filing = client.post("/api/forms/start", headers=headers, json={
        "url": f"http://127.0.0.1:{stack['biller']}/onboarding",
        "purpose": "File the payroll tax return",
        "profile": _profile(),
    })
    assert filing.status_code == 200, filing.text
    assert filing.json()["status"] == "confirm"
    assert FORM_POSTS["onboarding"] == 0
    client.post(f"/api/forms/{filing.json()['id']}/cancel", headers=headers, json={})
    off = client.post("/api/forms/start", headers=headers, json={
        "url": f"http://127.0.0.1:{stack['biller']}/offsite",
        "purpose": "A normal form",
        "profile": _profile(),
    })
    assert off.status_code == 200, off.text
    assert off.json()["status"] == "failed"
    assert DECOY not in off.text
    other = client.post("/api/forms/start", headers=headers, json={
        "url": "https://evil.example/form",
        "purpose": "A normal form",
        "profile": _profile(),
    })
    assert other.status_code == 400, other.text
    open_count = httpx.get(
        f"http://127.0.0.1:{stack['browser']}/sessions",
        headers={"Authorization": "Bearer test-browser-token"},
        timeout=2,
    )
    assert open_count.status_code == 200
    assert open_count.json()["open"] == 0
    closed = client.post(f"/api/forms/{off.json()['id']}/cancel", headers=headers, json={})
    assert closed.status_code == 200, closed.text
    assert closed.json()["ok"] is True
    assert "refused" not in off.json()["message"].lower()


def test_form_post_is_not_intercepted_with_continue():
    from betty_browser.drivers import PlaywrightSession

    class Request:
        def __init__(self, url, method, navigation):
            self.url = url
            self.method = method
            self._navigation = navigation

        def is_navigation_request(self):
            return self._navigation

    class Route:
        def __init__(self, request):
            self.request = request
            self.action = ""

        def abort(self):
            self.action = "abort"

        def continue_(self):
            self.action = "continue"

        def fallback(self):
            self.action = "fallback"

    session = PlaywrightSession.__new__(PlaywrightSession)
    session.allow_host = "biller.test"
    post = Route(Request("https://biller.test/onboarding", "POST", True))
    session._gate(post)
    assert post.action == "fallback"
    get = Route(Request("https://biller.test/onboarding", "GET", True))
    session._gate(get)
    assert get.action == "fallback"
    asset = Route(Request("https://biller.test/style.css", "GET", False))
    session._gate(asset)
    assert asset.action == "continue"
    blocked = Route(Request("https://evil.example/onboarding", "POST", True))
    session._gate(blocked)
    assert blocked.action == "abort"


def test_click_waits_until_the_document_is_loaded():
    from betty_browser.drivers import click_and_settle

    class Page:
        def __init__(self):
            self.events = []

        def click(self, selector, timeout=10000):
            self.events.append(("click", selector))

        def wait_for_load_state(self, state, timeout=10000):
            self.events.append((state, timeout))

    page = Page()
    click_and_settle(page, "#send-form")
    assert page.events[0][0] == "click"
    assert page.events[1][0] == "domcontentloaded"

    class Hung(Page):
        def wait_for_load_state(self, state, timeout=10000):
            raise TimeoutError("load hung")

    try:
        click_and_settle(Hung(), "#send-form")
    except TimeoutError:
        return
    raise AssertionError("load timeout")


def test_model_failure_still_fills_from_the_profile(monkeypatch, tmp_path, stack):
    from lightchain import LightchainError
    import ai_jobs

    _zero()

    def boom(self, job_type, messages, max_tokens=256, require_json=True):
        raise LightchainError("Lightchain could not run that job.")

    monkeypatch.setattr(ai_jobs.Tracked, "chat", boom)
    client = _app(monkeypatch, tmp_path, stack)
    headers = _owner(client)
    opened = client.post("/api/forms/start", headers=headers, json={
        "url": f"http://127.0.0.1:{stack['biller']}/onboarding",
        "purpose": "New supplier account",
        "profile": _profile(),
    })
    assert opened.status_code == 200, opened.text
    body = opened.json()
    assert body["status"] == "confirm"
    assert body["message"] == "Check every field, then submit."
    values = {row["label"]: row["value"] for row in body["fields"]}
    assert values["Company name"] == "Sample Bakery"
    assert values["Notes"] == "New supplier account"
    assert FORM_POSTS["onboarding"] == 0


def test_form_start_returns_while_the_browser_works(monkeypatch, tmp_path, stack):
    import forms

    _zero()
    client = _app(monkeypatch, tmp_path, stack)
    monkeypatch.delenv("AB_NO_THREADS", raising=False)
    headers = _owner(client)
    gate = threading.Event()
    original = forms.BrowserClient.wake

    def slow_wake(self, pause=None, limit=120.0, opener=None):
        gate.wait(2)
        return original(self, pause=pause, limit=limit, opener=opener)

    monkeypatch.setattr(forms.BrowserClient, "wake", slow_wake)
    started_at = time.monotonic()
    started = client.post("/api/forms/start", headers=headers, json={
        "url": f"http://127.0.0.1:{stack['biller']}/onboarding",
        "purpose": "New supplier account",
        "profile": _profile(),
    })
    elapsed = time.monotonic() - started_at
    assert started.status_code == 200, started.text
    assert started.json()["status"] == "running"
    assert elapsed < 0.8
    gate.set()
    body = started.json()
    for _ in range(80):
        if body.get("status") != "running":
            break
        time.sleep(0.05)
        polled = client.get(f"/api/forms/{body['id']}", headers=headers)
        assert polled.status_code == 200, polled.text
        body = polled.json()
    assert body["status"] == "confirm"
    client.post(f"/api/forms/{body['id']}/cancel", headers=headers, json={})


def test_submit_returns_while_the_browser_works_and_cancel_wins(monkeypatch, tmp_path, stack):
    import forms

    _zero()
    client = _app(monkeypatch, tmp_path, stack)
    headers = _owner(client)
    opened = client.post("/api/forms/start", headers=headers, json={
        "url": f"http://127.0.0.1:{stack['biller']}/onboarding",
        "purpose": "Harbor glass account",
        "profile": _profile(),
    })
    assert opened.status_code == 200, opened.text
    body = opened.json()
    assert body["status"] == "confirm"
    monkeypatch.delenv("AB_NO_THREADS", raising=False)
    gate = threading.Event()
    original = forms.BrowserClient.act

    def slow_act(self, sid, action, ref, text):
        gate.wait(2)
        return original(self, sid, action, ref, text)

    monkeypatch.setattr(forms.BrowserClient, "act", slow_act)
    started_at = time.monotonic()
    sent = client.post(
        f"/api/forms/{body['id']}/submit",
        headers=headers,
        json={"payment_pin": "482913"},
    )
    elapsed = time.monotonic() - started_at
    assert sent.status_code == 200, sent.text
    assert sent.json()["status"] == "running"
    assert elapsed < 0.8
    cancelled = client.post(f"/api/forms/{body['id']}/cancel", headers=headers, json={})
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "cancelled"
    gate.set()
    time.sleep(0.4)
    gone = client.get(f"/api/forms/{body['id']}", headers=headers)
    assert gone.status_code == 404
    assert FORM_POSTS["onboarding"] == 0
    activity = client.get("/api/activity", headers=headers).json()["entries"]
    assert all(row["action"] != "form_submit" for row in activity)


def test_reports_match_bills_and_one_review_call(monkeypatch, tmp_path):
    script = r"""
import { reportPack, reportRows, publicTake, reportsVisible } from "./static/js/reports.js";
const bills = [
  { id: "a", vendor_id: "v1", status: "Paid", paid_date: "2026-01-15", invoice_date: "2026-01-01", amount_cents: 1000, category: "Flour", due_date: "2026-01-20" },
  { id: "b", vendor_id: "v2", status: "Paid", paid_date: "2026-06-02", invoice_date: "2026-05-01", amount_cents: 5000, category: "Packaging", due_date: "2026-06-01" },
  { id: "c", vendor_id: "v1", status: "Paid", paid_date: "2026-11-02", invoice_date: "2026-10-01", amount_cents: 2000, category: "Flour", due_date: "2026-11-01", custom: { po: "PO-9" } },
  { id: "d", vendor_id: "v1", status: "Unpaid", amount_cents: 3000, category: "Flour", due_date: "2026-12-20", invoice_date: "2026-12-01" },
  { id: "e", vendor_id: "v2", status: "Unpaid", amount_cents: 4000, category: "Packaging", due_date: "2026-11-01", invoice_date: "2026-10-01" },
];
const vendors = [{ id: "v1", legal_name: "Mill" }, { id: "v2", legal_name: "Paperbox Packaging" }];
const pack = reportPack({
  bills, vendors, activity: [
    { action: "bill_approve", target: "b", wallet: "0xabc123456789abcd", ts: "2026-06-01T12:00:00Z" },
    { action: "bill_approve", target: "c", wallet: "0xabc123456789abcd", ts: "2026-11-01T12:00:00Z" },
    { action: "bill_paid", target: "a", ts: "2026-01-15T12:00:00Z" },
    { action: "bill_paid", target: "b", ts: "2026-06-02T12:00:00Z" },
    { action: "bill_paid", target: "c", ts: "2026-11-02T12:00:00Z" },
  ],
  runs: [{ status: "paid", step_count: 4 }, { status: "needs_review", step_count: 3 }, { status: "failed", step_count: 2 }],
  today: "2026-12-16", from: "2026-06-01", to: "2026-12-16",
});
if (pack.spend.total !== 7000) process.exit(2);
if (pack.spend.last_year !== 0) process.exit(3);
const flour = pack.spend.by_category.find((row) => row.name === "Flour");
const packaging = pack.spend.by_category.find((row) => row.name === "Packaging");
if (!flour || flour.cents !== 2000 || !packaging || packaging.cents !== 5000) process.exit(4);
if (pack.payables.ages.current !== 3000 || pack.payables.ages["31-60"] !== 4000) process.exit(5);
if (pack.payables.avg_days !== 32) process.exit(6);
if (pack.runs.passed !== 1 || pack.runs.needs_review !== 1 || pack.runs.failed !== 1 || pack.runs.avg_steps !== 3) process.exit(7);
const narrow = reportPack({ bills, vendors, activity: [{ action: "bill_paid", target: "c" }], runs: [], today: "2026-12-16", from: "2026-06-01", to: "2026-12-16", fieldId: "po", fieldValue: "PO-9" });
if (narrow.spend.total !== 2000) process.exit(8);
const rows = reportRows(pack);
const categorySum = rows.rows.filter((row) => row.section === "Category").reduce((n, row) => n + row.amount, 0);
if (categorySum !== pack.spend.total) process.exit(9);
const take = JSON.stringify(publicTake(pack));
if (take.includes("password") || take.includes("tax_id") || take.includes("PO-9")) process.exit(10);
if (reportsVisible("approver", { reports: false }) !== false) process.exit(11);
if (reportsVisible("owner", { reports: false }) !== true) process.exit(12);
if (pack.advice !== "Not financial or tax advice.") process.exit(13);
const mixed = [
  { id: "d1", vendor_id: "dairy", status: "Paid", paid_date: "2026-12-02", amount_cents: 18000, category: "" },
  { id: "d2", vendor_id: "flour", status: "Paid", paid_date: "2026-12-03", amount_cents: 5000, category: "" },
  { id: "d3", vendor_id: "pack", status: "Paid", paid_date: "2026-12-04", amount_cents: 4000, category: "" },
  { id: "d4", vendor_id: "none", status: "Paid", paid_date: "2026-12-05", amount_cents: 900, category: "" },
  { id: "d5", vendor_id: "flour", status: "Paid", paid_date: "2026-12-06", amount_cents: 100, category: "Dairy" },
];
const mixedVendors = [
  { id: "dairy", legal_name: "Northpier", category: "Dairy" },
  { id: "flour", legal_name: "Mill", category: "Flour" },
  { id: "pack", legal_name: "Paper", category: "Packaging" },
  { id: "none", legal_name: "Other", category: "" },
];
const spentActivity = ["d1", "d2", "d3", "d4", "d5"].map((id) => ({ action: "bill_paid", target: id }));
const spent = reportPack({ bills: mixed, vendors: mixedVendors, activity: spentActivity, runs: [], today: "2026-12-19", from: "2026-12-01", to: "2026-12-19" });
const named = (name) => (spent.spend.by_category.find((row) => row.name === name) || {}).cents;
if (named("Dairy") !== 18100 || named("Flour") !== 5000 || named("Packaging") !== 4000 || named("Uncategorized") !== 900) process.exit(14);
const only = reportPack({ bills: mixed, vendors: mixedVendors, activity: spentActivity, runs: [], today: "2026-12-19", from: "2026-12-01", to: "2026-12-19", category: "Dairy" });
if (only.spend.total !== 18100) process.exit(15);
console.log("ok");
"""
    ran = subprocess.run([NODE, "--input-type=module", "--eval", script], cwd=ROOT, capture_output=True, text=True, check=False)  # noqa: S603  argument list is written here; the shell is not used
    assert ran.returncode == 0, ran.stderr + ran.stdout
    calls = []

    class Spy:
        def chat(self, job, messages, max_tokens=256, require_json=True):
            calls.append((job, json.dumps(messages)))
            return {"ok": True, "content": "Packaging was the largest category.", "model": "practice", "job_type": job}

    client = _fresh(monkeypatch, tmp_path, mode="demo", BETTY_AI="mock")
    import server
    monkeypatch.setattr(server, "PracticeAI", Spy)
    headers = _owner(client)
    quiet = client.post("/api/reports/take", headers=headers, json={
        "totals": {"spend_cents": 7000, "open_cents": 100},
        "categories": [{"name": "Packaging", "cents": 5000}],
        "vendors": [{"name": "Mill", "cents": 2000}],
        "tax_id": DECOY,
        "login": {"password": "not-the-sample"},
    })
    assert quiet.status_code == 422, quiet.text
    assert quiet.json()["detail"] == "That request was not valid: tax_id"
    quiet = client.post("/api/reports/take", headers=headers, json={
        "totals": {"spend_cents": 7000, "open_cents": 100},
        "categories": [{"name": "Packaging", "cents": 5000}],
        "vendors": [{"name": "Mill", "cents": 2000}],
    })
    assert quiet.status_code == 200, quiet.text
    assert quiet.json()["called"] is False
    assert calls == []
    turned = client.post("/api/settings/report-take", headers=headers, json={"payment_pin": "482913", "take": True})
    assert turned.status_code == 200, turned.text
    assert turned.json()["report_take"] is True
    spoken = finish(client, client.post("/api/reports/take", headers=headers, json={
        "totals": {"spend_cents": 7000, "open_cents": 100},
        "categories": [{"name": "Packaging", "cents": 5000}, {"name": "ssn 999", "cents": 1}],
        "vendors": [{"name": "Mill", "cents": 2000}],
    }), headers)
    assert spoken.status_code == 200, spoken.text
    assert spoken.json()["called"] is True
    assert len(calls) == 1
    assert calls[0][0] == "review"
    assert DECOY not in calls[0][1]
    assert "not-the-sample" not in calls[0][1]
    assert "ssn" not in calls[0][1].lower()
    assert "Packaging" not in calls[0][1]
    assert "Mill" not in calls[0][1]
    assert "c0" in calls[0][1]
    assert "v0" in calls[0][1]
    client.post("/api/demo/preview", headers=headers, json={"role": "approver"})
    refused = client.post("/api/reports/take", headers=headers, json={"totals": {"spend_cents": 1}})
    assert refused.status_code == 403
    records = client.get("/api/records", headers=headers)
    assert records.status_code == 200
    client.post("/api/demo/preview", headers=headers, json={"role": "owner"})
    hidden = client.post("/api/settings/customize", headers=headers, json={
        "payment_pin": "482913",
        "approver_limit_cents": "",
        "two_approval_cents": "",
        "menu": {"reports": False},
    })
    assert hidden.status_code == 200, hidden.text
    assert hidden.json()["menu"]["reports"] is False
    client.post("/api/demo/preview", headers=headers, json={"role": "approver"})
    me = client.get("/api/me", headers=headers)
    assert me.json()["menu"]["reports"] is False
    assert me.json()["effective_role"] == "approver"
    guide = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "Add-on ideas (not built)" in guide
    assert "never auto-post" in guide.lower() or "Never auto-post" in guide
    assert "pages_manage_posts" in guide
    assert "events" in guide
