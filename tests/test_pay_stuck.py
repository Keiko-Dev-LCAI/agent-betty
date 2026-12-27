"""App-side sign-in and code handling. The model cannot loop on ask_user."""

import threading
import time

import pytest

import payrun
from payrun import Control, PayError, _CONTROLS, _LOCK, _PUBLIC, _SECRETS, _drive, submit_code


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
        if ref == "id:code":
            self.page = {
                "host": "biller.test",
                "title": "Bills",
                "fields": [],
                "buttons": [],
                "text": ["No confirmation on this page"],
            }

    def close(self, sid):
        return None

    def screenshot(self, sid):
        return b"png"


class Stub:
    def __init__(self, action):
        self.action = action
        self.calls = 0

    def chat(self, job_type, messages, max_tokens=256, require_json=True):
        self.calls += 1
        return {
            "parsed": {"action": self.action, "ref": "", "text": "", "why": "model"},
            "job_id": "chatcmpl-test",
        }


def _spec(stub):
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
        "timeout": 4,
        "browser_url": "http://browser",
        "browser_token": "browser-test-token",
        "client_factory": lambda: stub,
        "push": lambda: None,
    }


def _seed(run_id="run1"):
    control = Control()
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


SIGN_IN = {
    "host": "biller.test",
    "title": "Sign in",
    "fields": [
        {"ref": "id:username", "name": "username", "type": "text", "label": "Username", "autocomplete": "username"},
        {"ref": "id:password", "name": "password", "type": "password", "label": "Password", "autocomplete": "current-password"},
    ],
    "buttons": [{"ref": "id:sign-in", "text": "Sign in"}],
}

CODE_PAGE = {
    "host": "biller.test",
    "title": "Check your code",
    "fields": [{"ref": "id:code", "name": "code", "type": "text", "label": "Code", "autocomplete": "one-time-code"}],
    "buttons": [{"ref": "id:continue", "text": "Continue"}],
}


def test_signin_ask_user_never_asks_for_a_code(monkeypatch):
    browser = Browser(SIGN_IN)
    monkeypatch.setattr(payrun, "BrowserClient", lambda url, token: browser)
    mem = Mem()
    stub = Stub("ask_user")
    _seed()
    try:
        _drive(mem, "run1", _spec(stub))
    finally:
        _clear()
    assert "needs_you" not in mem.statuses
    assert mem.row["status"] == "needs_review"
    assert "Nothing was paid" in mem.row["last_message"]
    assert "Sign in" in mem.row["last_message"]
    assert mem.row["ai_jobs"] == 2
    assert browser.acts[:3] == [("type", "id:username"), ("type", "id:password"), ("click", "id:sign-in")]


def test_code_page_reaches_needs_you_and_types_the_code(monkeypatch):
    browser = Browser(CODE_PAGE)
    monkeypatch.setattr(payrun, "BrowserClient", lambda url, token: browser)
    mem = Mem()
    stub = Stub("fail")
    _seed()
    spec = _spec(stub)
    spec["timeout"] = 8
    try:
        thread = threading.Thread(target=_drive, args=(mem, "run1", spec), daemon=True)
        thread.start()
        for _ in range(50):
            if mem.row["status"] == "needs_you":
                break
            thread.join(0.05)
        assert mem.row["status"] == "needs_you"
        submit_code(mem, "biz", "run1", "123456")
        thread.join(4)
    finally:
        _clear()
    assert ("type", "id:code") in browser.acts
    assert mem.row["status"] == "needs_review"


def test_a_receipt_finishes_paid_before_another_click(monkeypatch):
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
    browser = Browser(review)

    def act(sid, action, ref, text):
        browser.acts.append((action, ref))
        if ref == "id:confirm":
            browser.page = receipt

    browser.act = act
    monkeypatch.setattr(payrun, "BrowserClient", lambda url, token: browser)
    mem = Mem()

    class ClickConfirm:
        def chat(self, job_type, messages, max_tokens=256, require_json=True):
            return {
                "parsed": {"action": "click", "ref": "id:confirm", "text": "", "why": "confirm"},
                "job_id": "chatcmpl-test",
            }

    _seed()
    spec = _spec(ClickConfirm())
    spec["bill_id"] = "b-nd5"
    spec["timeout"] = 8
    try:
        thread = threading.Thread(target=_drive, args=(mem, "run1", spec), daemon=True)
        thread.start()
        for _ in range(50):
            if mem.row["status"] == "confirm":
                break
            thread.join(0.05)
        assert mem.row["status"] == "confirm"
        payrun.submit_confirm(mem, "biz", "run1")
        thread.join(4)
    finally:
        _clear()
    assert mem.row["status"] == "paid"
    assert ("click", "id:sign-out") not in browser.acts
    assert mem.row["ai_jobs"] == 1


QUIET = {
    "host": "biller.test",
    "title": "Bills",
    "fields": [],
    "buttons": [{"ref": "id:go", "text": "Open bill"}],
    "text": ["Invoice ND-1042"],
}


def test_stops_after_submit_interrupt_and_block_pay(tmp_path, monkeypatch):
    from db import DB
    from guards import StepBlocked

    database = DB(tmp_path / "hold.db")
    business = database.create_business("self-hosted", 100000, "{}", {"pay": "mistral-small:24b"})

    class Boom(Browser):
        def act(self, sid, action, ref, text):
            raise StepBlocked("transfer")

    cases = (
        ("run-guard", "b-guard", Boom(QUIET), Stub("click"), None),
        ("run-fail", "b-fail", Browser(QUIET), Stub("fail"), None),
        ("run-late", "b-late", Browser(QUIET), Stub("fail"), "deadline"),
    )
    for run_id, bill_id, browser, stub, kind in cases:
        database.conn.execute(
            """INSERT INTO runs(id, business_id, bill_id, wallet, status, started_at, submitted)
               VALUES(?, ?, ?, '0xabc', 'running', '2026-12-17T00:00:00Z', 1)""",
            (run_id, business, bill_id),
        )
        database.conn.commit()
        monkeypatch.setattr(payrun, "BrowserClient", lambda url, token, browser=browser: browser)
        _seed(run_id)
        spec = _spec(stub)
        spec["business_id"] = business
        spec["bill_id"] = bill_id
        spec["mode"] = "self-hosted"
        spec["role"] = "owner"
        spec["limit_cents"] = 100000
        spec["bill_status"] = "Approved, waiting for Betty"
        spec["login_kind"] = "vendor"
        spec["bank_pay_allowed"] = False
        spec["bill_alerts"] = []
        spec["server_alerts"] = []
        spec["rev"] = 1
        if kind == "deadline":
            real = time.time
            seen = {"n": 0}

            def later():
                seen["n"] += 1
                return real() if seen["n"] <= 1 else real() + 100000

            monkeypatch.setattr(payrun.time, "time", later)
        try:
            _drive(database, run_id, spec)
        finally:
            _clear(run_id)
            if kind == "deadline":
                monkeypatch.undo()
        row = database.get_run(business, run_id)
        assert row["status"] == "interrupted"
        assert "may have gone through" in row["last_message"]
        assert database.blocking_interrupt(business, bill_id)
        with pytest.raises(PayError) as caught:
            payrun._check(database, spec)
        assert caught.value.status == 409


def test_submit_code_on_a_sign_in_page_is_refused():
    mem = Mem()
    mem.row["status"] = "needs_you"
    control = _seed()
    control.outline = SIGN_IN
    try:
        with pytest.raises(PayError) as caught:
            submit_code(mem, "biz", "run1", "123456")
        assert caught.value.status == 409
        assert "isn't asking for a code" in caught.value.message
        assert _SECRETS["run1"]["code"] == ""
    finally:
        _clear()
