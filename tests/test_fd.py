"""One confirm moves a pay run forward once."""

import subprocess
import threading
import time
from pathlib import Path

import payrun
from db import DB
from paygate import UNREAD_AMOUNT, page_fingerprint, pay_gate
from payrun import Control, _CONTROLS, _LOCK, _PUBLIC, _SECRETS, _drive

ROOT = Path(__file__).resolve().parents[1]
PAYEE = "Harbor Felt Co"
INVOICE = "HF-2291"
CENTS = 3740
HOST = "pay.harbor-felt.example"
REF = "id:felt"

SPEC = {
    "business_id": "biz-felt",
    "wallet": "felt-desk",
    "intent": "pay",
    "vendor_host": HOST,
    "vendor_site": "https://pay.harbor-felt.example/due",
    "username": "felt-clerk",
    "password": "local-felt",
    "invoice_number": INVOICE,
    "payee": PAYEE,
    "amount_cents": CENTS,
    "timeout": 20,
    "step_timeout": 3,
    "browser_url": "http://browser",
    "browser_token": "browser-test-token",
    "push": lambda: None,
}

PAGE = {
    "host": HOST,
    "url": "https://pay.harbor-felt.example/review",
    "title": "Review felt order",
    "fields": [],
    "buttons": [{"ref": REF, "text": "Pay now", "type": "submit"}],
    "text": [f"Invoice {INVOICE}", PAYEE, "Total $37.40"],
}


class Page:
    def __init__(self, database, run_id, mode):
        self.database = database
        self.run_id = run_id
        self.mode = mode
        self.page = dict(PAGE)
        self.reads = 0
        self.acts = []

    def wake(self, pause=None, limit: float = 120.0, opener=None):
        return None

    def open(self, host, pinned=None):
        return "sid"

    def goto(self, sid, url):
        return None

    def screenshot(self, sid):
        return b"png"

    def close(self, sid):
        return None

    def outline(self, sid):
        self.reads += 1
        if self.reads >= 2 and self.mode == "cancel":
            time.sleep(2)
        elif self.reads >= 2 and self.mode == "expire":
            time.sleep(0.2)
            self.database.update_run(self.run_id, wait_at="2020-01-01T00:00:00Z")
            self.database.expire_waiting(300, "2026-12-24T12:00:00Z")
            time.sleep(0.3)
        return self.page

    def act(self, sid, action, ref, text):
        self.acts.append((action, ref))


class ClickFelt:
    def chat(self, job_type, messages, max_tokens=256, require_json=True):
        return {
            "parsed": {"action": "click", "ref": REF, "text": "", "why": "pay the felt bill"},
            "job_id": "chatcmpl-felt",
        }


def _clear(run_id):
    with _LOCK:
        _SECRETS.pop(run_id, None)
        _CONTROLS.pop(run_id, None)
        _PUBLIC.pop(run_id, None)


def _arm(run_id):
    control = Control()
    with _LOCK:
        _SECRETS[run_id] = {"username": "felt-clerk", "password": "local-felt", "code": ""}
        _CONTROLS[run_id] = control
        _PUBLIC[run_id] = {"steps": []}
    return control


def _open(tmp_path):
    database = DB(tmp_path / "fd.db")
    business = database.create_business("self-hosted", 50000, "{}", {})
    run_id = database.create_run(business, "bill-felt-2291", "felt-desk", 4, False)
    spec = dict(SPEC)
    spec["business_id"] = business
    spec["client_factory"] = ClickFelt
    return database, business, run_id, spec


def test_one_click_when_the_page_stays(tmp_path, monkeypatch):
    database, business, run_id, spec = _open(tmp_path)
    browser = Page(database, run_id, "stay")
    monkeypatch.setattr(payrun, "BrowserClient", lambda url, token: browser)
    _arm(run_id)
    try:
        thread = threading.Thread(target=_drive, args=(database, run_id, spec), daemon=True)
        thread.start()
        deadline = time.time() + 8
        while time.time() < deadline:
            row = database.get_run(business, run_id)
            if row and row["status"] == "confirm":
                payrun.submit_confirm(database, business, run_id)
                break
            thread.join(0.05)
        else:
            raise AssertionError((database.get_run(business, run_id) or {}).get("status"))
        thread.join(8)
    finally:
        _clear(run_id)
    row = database.get_run(business, run_id)
    assert browser.acts == [("click", REF)]
    assert row["status"] == "needs_review"
    assert "Check the vendor site" in row["last_message"]
    assert int(row["submitted"] or 0) == 1


def test_cancel_during_the_reread_sends_nothing(tmp_path, monkeypatch):
    database, business, run_id, spec = _open(tmp_path)
    browser = Page(database, run_id, "cancel")
    monkeypatch.setattr(payrun, "BrowserClient", lambda url, token: browser)
    _arm(run_id)
    try:
        thread = threading.Thread(target=_drive, args=(database, run_id, spec), daemon=True)
        thread.start()
        deadline = time.time() + 8
        while time.time() < deadline:
            row = database.get_run(business, run_id)
            if row and row["status"] == "confirm":
                payrun.submit_confirm(database, business, run_id)
                time.sleep(0.8)
                payrun.cancel(database, business, run_id)
                break
            thread.join(0.05)
        else:
            raise AssertionError((database.get_run(business, run_id) or {}).get("status"))
        thread.join(6)
    finally:
        _clear(run_id)
    row = database.get_run(business, run_id)
    assert browser.acts == []
    assert row["status"] == "cancelled"
    assert "Nothing was paid" in row["last_message"]
    assert int(row["submitted"] or 0) == 0


def test_expiry_during_the_reread_is_not_overwritten(tmp_path, monkeypatch):
    database, business, run_id, spec = _open(tmp_path)
    browser = Page(database, run_id, "expire")
    monkeypatch.setattr(payrun, "BrowserClient", lambda url, token: browser)
    _arm(run_id)
    try:
        thread = threading.Thread(target=_drive, args=(database, run_id, spec), daemon=True)
        thread.start()
        deadline = time.time() + 8
        while time.time() < deadline:
            row = database.get_run(business, run_id)
            if row and row["status"] == "confirm":
                payrun.submit_confirm(database, business, run_id)
                break
            thread.join(0.05)
        else:
            raise AssertionError((database.get_run(business, run_id) or {}).get("status"))
        thread.join(6)
    finally:
        _clear(run_id)
    row = database.get_run(business, run_id)
    assert browser.acts == []
    assert row["status"] == "expired"
    assert row["last_message"] == "Expired. Nothing was paid."
    assert int(row["submitted"] or 0) == 0


def test_a_missing_amount_stops_and_the_box_stays_off():
    bare = {
        "host": HOST,
        "url": "https://pay.harbor-felt.example/review",
        "title": "Review felt order",
        "fields": [],
        "buttons": [{"ref": REF, "text": "Pay now", "type": "submit"}],
        "text": [f"Invoice {INVOICE}", PAYEE],
    }
    gate = pay_gate(bare, SPEC, REF, {"submitted": 0})
    assert gate["kind"] == "stop"
    assert gate["message"] == UNREAD_AMOUNT
    script = r"""
import { confirmSheet } from VIEW;
import { paymentConfirmState } from PAYCONFIRM;
const sheet = confirmSheet(
  { page_amount_cents: null, amount_cents: "", page_payee: "Harbor Felt Co", host: "pay.harbor-felt.example" },
  { amount_cents: 3740, invoice_number: "HF-2291", kind: "site" },
  { legal_name: "Harbor Felt Co", pay_site: "https://pay.harbor-felt.example" }
);
const state = paymentConfirmState(sheet.ready, "", sheet.why);
const page = sheet.facts.split("Your bill says")[0];
if (!page.includes("Betty could not read the amount on the page")) process.exit(2);
if (page.includes("$0.00")) process.exit(3);
if (sheet.ready) process.exit(4);
if (state.on) process.exit(5);
"""
    script = script.replace("VIEW", repr((ROOT / "static/js/view.js").as_posix()))
    script = script.replace("PAYCONFIRM", repr((ROOT / "static/js/payconfirm.js").as_posix()))
    ran = subprocess.run(
        ["node", "--input-type=module", "--eval", script],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert ran.returncode == 0, ran.stderr


def test_a_later_page_is_not_the_confirmed_click():
    mark = page_fingerprint(PAGE)
    later = {
        "host": HOST,
        "url": "https://pay.harbor-felt.example/receipt",
        "title": "Felt receipt",
        "fields": [],
        "buttons": [{"ref": "id:next", "text": "Pay now", "type": "submit"}],
        "text": [f"Invoice {INVOICE}", PAYEE, "Total $37.40"],
    }
    gate = pay_gate(later, SPEC, "id:next", {"submitted": 1, "confirmed_ref": REF, **mark})
    assert gate.get("rule") != "same_page"


def test_a_second_claim_leaves_the_first_move(tmp_path):
    database = DB(tmp_path / "claim.db")
    business = database.create_business("self-hosted", 50000, "{}", {})
    run_id = database.create_run(business, "bill-felt-claim", "felt-desk", 4, False)
    database.update_run(run_id, status="confirm")
    assert database.claim_run(run_id, "confirm", "confirmed") is True
    assert database.claim_run(run_id, "confirm", "confirmed") is False
    assert database.get_run(business, run_id)["status"] == "confirmed"
