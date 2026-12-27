"""A dropped pay step is asked again. Nothing submitted leaves the bill payable."""

import json
import threading

import httpx

import payrun
from actions import decide
from lightchain import PAY_TRIES, Lightchain, LightchainError
from paygate import UNREACHED
from payrun import _CONTROLS, _LOCK, _PUBLIC, _SECRETS, _drive
from tests.bzutil import call_js, js_dir


class Mem:
    def __init__(self):
        self.row = {
            "id": "run1",
            "business_id": "biz",
            "bill_id": "b-nd5",
            "started_at": "2026-12-17T00:00:00Z",
            "ended_at": "",
            "status": "starting",
            "step_count": 0,
            "ai_jobs": 0,
            "submitted": 0,
            "last_message": "",
        }
        self.statuses = []

    def get_run(self, business_id, run_id):
        return dict(self.row)

    def update_run(self, run_id, **fields):
        self.row.update(fields)
        if "status" in fields:
            self.statuses.append(fields["status"])

    def append_activity(self, *args, **kwargs):
        return None

    def note_paid(self, business_id, wallet, bill_id, action="bill_paid", **_extra):
        return None


class Browser:
    def __init__(self, outline):
        self.page = outline
        self.acts = []

    def wake(self, pause=None, limit: float = 120.0, opener=None):
        return None

    def open(self, host, pinned=None):
        return "sid"

    def goto(self, sid, url):
        return None

    def outline(self, sid):
        return self.page

    def act(self, sid, action, ref, text):
        self.acts.append((action, ref))

    def close(self, sid):
        return None

    def screenshot(self, sid):
        return b"iVBORpng"


QUIET = {
    "host": "biller.test",
    "title": "Bills",
    "fields": [],
    "buttons": [{"ref": "id:go", "text": "Open bill"}],
    "text": ["Invoice ND-1042"],
}


def _spec(client):
    return {
        "business_id": "biz",
        "wallet": "0xabc",
        "intent": "pay",
        "vendor_host": "biller.test",
        "vendor_site": "https://biller.test/sign-in",
        "username": "demo-bakery",
        "password": "pw-local",
        "invoice_number": "ND-1042",
        "payee": "Northpier Dairy Co-op",
        "amount_cents": 1200,
        "timeout": 8,
        "browser_url": "http://browser",
        "browser_token": "browser-test-token",
        "client_factory": lambda: client,
        "push": lambda: None,
    }


def _seed(run_id="run1", submitted=0):
    control = payrun.Control()
    with _LOCK:
        _SECRETS[run_id] = {"username": "demo-bakery", "password": "pw-local", "code": ""}
        _CONTROLS[run_id] = control
        _PUBLIC[run_id] = {"steps": []}
    return control


def _clear(run_id="run1"):
    with _LOCK:
        _SECRETS.pop(run_id, None)
        _CONTROLS.pop(run_id, None)
        _PUBLIC.pop(run_id, None)


def _down(status=503, job="job-down"):
    calls = {"n": 0, "models": []}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        calls["models"].append(json.loads(request.content)["model"])
        return httpx.Response(status, json={"id": f"{job}-{calls['n']}"})

    client = Lightchain(
        "https://chat.example/v1",
        "test-key",
        {"pay": "mistral-small:24b"},
        transport=httpx.MockTransport(handler),
        sleeper=lambda _seconds: None,
    )
    return client, calls


def test_the_second_try_pays_once(monkeypatch):
    review = {
        "host": "biller.test",
        "title": "Review payment",
        "fields": [],
        "buttons": [{"ref": "id:confirm", "text": "Confirm"}],
        "text": ["Pay $12.00 to Northpier Dairy Co-op?", "Card ending 4242"],
    }
    receipt = {
        "host": "biller.test",
        "title": "Payment received",
        "fields": [],
        "buttons": [{"ref": "id:sign-out", "text": "Sign out"}],
        "text": [
            "Confirmation number SB-AB12CD34",
            "Amount paid $12.00",
            "Payment date December 16, 2026",
        ],
    }
    calls = {"n": 0, "models": []}

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        calls["n"] += 1
        calls["models"].append(body["model"])
        if calls["n"] == 1:
            return httpx.Response(503, json={"id": "job-down"})
        return httpx.Response(200, json={
            "id": "job-ok",
            "choices": [{"message": {"content": json.dumps({
                "action": "click", "ref": "id:confirm", "text": "", "why": "confirm",
            })}}],
        })

    client = Lightchain(
        "https://chat.example/v1",
        "test-key",
        {"pay": "mistral-small:24b"},
        transport=httpx.MockTransport(handler),
        sleeper=lambda _seconds: None,
    )
    action = decide(client, [{"role": "user", "content": json.dumps({"outline": review})}])
    assert action["action"] == "click"
    assert action["ref"] == "id:confirm"
    assert calls["n"] == 2
    assert calls["models"] == ["mistral-small:24b", "mistral-small:24b"]

    browser = Browser(review)

    def act(sid, action_name, ref, text):
        browser.acts.append((action_name, ref))
        if ref == "id:confirm":
            browser.page = receipt

    browser.act = act
    monkeypatch.setattr(payrun, "BrowserClient", lambda url, token: browser)
    mem = Mem()
    _seed()
    spec = _spec(client)
    spec["bill_id"] = "b-nd5"
    calls["n"] = 0
    calls["models"] = []
    try:
        thread = threading.Thread(target=_drive, args=(mem, "run1", spec), daemon=True)
        thread.start()
        for _ in range(80):
            if mem.row["status"] == "confirm":
                break
            thread.join(0.05)
        assert mem.row["status"] == "confirm"
        payrun.submit_confirm(mem, "biz", "run1")
        thread.join(4)
    finally:
        _clear()
    assert mem.row["status"] == "paid", mem.row.get("last_message")
    assert browser.acts == [("click", "id:confirm")]
    assert calls["n"] == 2
    assert calls["models"] == ["mistral-small:24b", "mistral-small:24b"]


def test_every_try_fails_and_the_approval_stays(monkeypatch):
    client, calls = _down()
    browser = Browser(QUIET)
    monkeypatch.setattr(payrun, "BrowserClient", lambda url, token: browser)
    mem = Mem()
    _seed()
    try:
        _drive(mem, "run1", _spec(client))
    finally:
        _clear()
    assert calls["n"] == PAY_TRIES
    assert calls["models"] == ["mistral-small:24b"] * PAY_TRIES
    assert browser.acts == []
    assert mem.row["status"] == "failed"
    assert mem.row["submitted"] == 0
    assert mem.row["last_message"] == UNREACHED
    assert mem.row["fail_status"] == 503
    assert mem.row["fail_model"] == "mistral-small:24b"
    assert mem.row["fail_job"] == f"job-down-{PAY_TRIES}"
    shown = payrun.fetch(mem, "biz", "run1")
    assert shown["reached"] is False
    assert shown["fail_status"] == 503
    assert shown["fail_model"] == "mistral-small:24b"
    assert shown["fail_job"] == f"job-down-{PAY_TRIES}"
    packed = json.dumps(shown)
    assert "test-key" not in packed
    assert "Lightchain could not run that job" not in packed


def test_a_failure_after_a_press_does_not_start_again(monkeypatch):
    client, calls = _down(status=503, job="job-late")
    browser = Browser(QUIET)
    monkeypatch.setattr(payrun, "BrowserClient", lambda url, token: browser)
    mem = Mem()
    mem.row["submitted"] = 1
    _seed()
    try:
        _drive(mem, "run1", _spec(client))
    finally:
        _clear()
    assert calls["n"] == PAY_TRIES
    assert browser.acts == []
    assert mem.row["status"] == "interrupted"
    assert mem.row["submitted"] == 1
    assert "may have gone through" in mem.row["last_message"]
    assert mem.statuses.count("running") >= 1
    assert mem.statuses[-1:] != ["running"]


def test_pay_now_is_back_when_nothing_was_submitted(tmp_path):
    folder = js_dir(tmp_path)
    state = {
        "screen": "app",
        "page": "bill",
        "pageId": "b-nd5",
        "today": "2026-12-26",
        "activity": [],
        "config": {
            "mode": "demo",
            "ai_mode": "mock",
            "pay_ready": True,
            "features": [],
            "sample_biller_url": "https://biller.example",
        },
        "me": {
            "effective_role": "owner",
            "role": "owner",
            "status": "active",
            "spending_limit_cents": 100000,
            "pay_lead_days": 2,
        },
        "docs": {
            "bills": [{
                "id": "b-nd5",
                "vendor_id": "v-nd",
                "invoice_number": "ND-1042",
                "amount_cents": 1200,
                "status": "Approved, waiting for Betty",
                "payable": True,
                "due_date": "2026-12-30",
                "invoice_date": "2026-12-01",
                "date_received": "2026-12-02",
                "category": "Dairy",
            }],
            "vendors": [{
                "id": "v-nd",
                "legal_name": "Northpier Dairy Co-op",
                "pay_site": "https://biller.example/pay",
                "website": "",
                "category": "Dairy",
            }],
            "logins": [],
            "drafts": [],
            "profile": {"legal_name": "Sample Bakery"},
            "policies": [],
            "contacts": [],
        },
        "runs": [{
            "id": "run1",
            "bill_id": "b-nd5",
            "status": "failed",
            "submitted": 0,
            "reached": False,
            "last_message": UNREACHED,
        }],
        "billRunsFor": "b-nd5",
        "payRun": None,
        "holdPay": "",
        "blocked": [],
        "stoppedText": UNREACHED,
        "stoppedBill": "b-nd5",
        "team": [],
    }
    done = call_js(
        folder,
        """
import { renderScreen } from "./view.js";
const state = JSON.parse(process.env.AGAIN_STATE);
const html = renderScreen(state);
const stuck = renderScreen({
  ...state,
  payRun: state.runs[0],
  stoppedText: "",
  docs: { ...state.docs, bills: [{ ...state.docs.bills[0], status: "Needs review", reasons: ["Lightchain could not run that job."] }] },
});
process.stdout.write(JSON.stringify({ html, stuck }));
""",
        {"AGAIN_STATE": json.dumps(state)},
    )
    assert done.returncode == 0, done.stderr or done.stdout
    body = json.loads(done.stdout)
    assert "Pay now" in body["html"]
    assert "Nothing was paid" in body["html"]
    assert "reach Lightchain" in body["html"]
    assert "Needs review" not in body["html"]
    assert 'data-action="pay-now"' in body["html"]
    assert "Mark Paid by hand" not in body["html"]
    assert 'data-action="pay-now"' not in body["stuck"]
    assert "Mark Paid by hand" in body["stuck"]
