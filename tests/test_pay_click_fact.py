"""A pay click is a fact. Cancel, a lock, a timeout, a restart, or a lost add-on cannot drop it."""

from browser_client import BrowserError
from db import DB
from paygate import pay_gate
import payrun


def _db(tmp_path):
    return DB(tmp_path / "click.db")


def _run(database, bill, status="confirm"):
    run_id = database.create_run("biz-glass", bill, "0x" + "ab" * 20, 1, True, 3)
    database.update_run(run_id, status=status, last_message="Ready.")
    return run_id


def _backdate(database, run_id):
    database.update_run(run_id, wait_at="2026-08-02T00:00:00Z")


def _page():
    return {
        "title": "Review",
        "host": "glass.example",
        "text": ["Marrow Glass", "Total $67.30"],
        "cells": [],
        "fields": [],
        "buttons": [{"ref": "pay-glass", "text": "Pagar ahora", "type": "submit"}],
    }


def _spec():
    return {
        "intent": "pay",
        "amount_cents": 6730,
        "payee": "Marrow Glass",
        "invoice_number": "MG-4417",
        "vendor_host": "glass.example",
        "vendor_site": "https://glass.example/due",
        "business_id": "biz-glass",
        "bill_id": "bill-marrow-4417",
        "wallet": "0x" + "ab" * 20,
    }


def _arm(run_id, clicking=False):
    control = payrun.Control()
    control.clicking = clicking
    payrun._CONTROLS[run_id] = control
    return control


def _held(database, run_id, bill):
    row = database.get_run("biz-glass", run_id)
    assert row["status"] == "interrupted"
    assert int(row["submitted"] or 0) == 1
    assert row["last_message"].startswith("Needs review:")
    assert database.blocking_interrupt("biz-glass", bill)
    assert row["status"] != "cancelled"


def test_a_refused_move_keeps_the_other_field(tmp_path):
    database = _db(tmp_path)
    run_id = _run(database, "bill-kept-4417", "confirm")
    database.update_run(run_id, status="paid", last_message="Paid.")
    try:
        database.update_run(run_id, status="running", last_message="The note stays.")
        raised = False
    except ValueError:
        raised = True
    assert raised
    row = database.get_run("biz-glass", run_id)
    assert row["status"] == "paid"
    assert row["last_message"] == "The note stays."


def test_a_click_written_after_cancel_is_not_dropped(tmp_path):
    database = _db(tmp_path)
    run_id = _run(database, "bill-race-4417")
    database.update_run(run_id, status="cancelled", ended_at="2026-08-02T01:00:00Z", last_message="Cancelled.")
    database.update_run(run_id, submitted=1, status="running", last_message="Sending the payment…")
    _held(database, run_id, "bill-race-4417")


def test_cancel_before_the_click_can_be_paid_again(tmp_path):
    database = _db(tmp_path)
    run_id = _run(database, "bill-before-4417")
    control = _arm(run_id, clicking=False)
    try:
        body = payrun.cancel(database, "biz-glass", run_id)
    finally:
        payrun._CONTROLS.pop(run_id, None)
    assert body["status"] == "cancelled"
    assert body["last_message"] == "Cancelled."
    assert int(body["submitted"] or 0) == 0
    assert database.blocking_interrupt("biz-glass", "bill-before-4417") is None
    assert control.cancel.is_set()
    assert database.create_run("biz-glass", "bill-next-4417", "0x" + "ab" * 20, 1, True, 3)


def test_cancel_during_and_after_the_click_blocks_a_second_pay(tmp_path):
    database = _db(tmp_path)
    during = _run(database, "bill-during-4417")
    _arm(during, clicking=True)
    try:
        body = payrun.cancel(database, "biz-glass", during)
    finally:
        payrun._CONTROLS.pop(during, None)
    assert body["last_message"].startswith("Needs review:")
    _held(database, during, "bill-during-4417")

    after = _run(database, "bill-after-4417", "running")
    database.update_run(after, submitted=1, last_message="Sending the payment…")
    held = payrun.cancel(database, "biz-glass", after)
    assert held["status"] == "interrupted"
    _held(database, after, "bill-after-4417")


def test_a_lock_a_timeout_and_a_restart_use_the_same_rule(tmp_path):
    database = _db(tmp_path)
    before = _run(database, "bill-lock-before")
    _arm(before, clicking=False)
    try:
        locked = payrun.stop_run(database, "biz-glass", before, "the screen locked")
    finally:
        payrun._CONTROLS.pop(before, None)
    assert locked["status"] == "failed"
    assert "Nothing was paid." in locked["last_message"]
    assert database.blocking_interrupt("biz-glass", "bill-lock-before") is None

    during = _run(database, "bill-lock-during")
    _arm(during, clicking=True)
    try:
        locked = payrun.stop_run(database, "biz-glass", during, "the screen locked")
    finally:
        payrun._CONTROLS.pop(during, None)
    _held(database, during, "bill-lock-during")

    after = _run(database, "bill-lock-after", "running")
    database.update_run(after, submitted=1)
    locked = payrun.stop_run(database, "biz-glass", after, "the screen locked")
    _held(database, after, "bill-lock-after")

    wait = _run(database, "bill-time-before")
    _backdate(database, wait)
    ended = database.expire_waiting(300, "2026-08-02T00:06:00Z")
    assert ended[0]["status"] == "expired"
    assert ended[0]["last_message"] == "Expired. Nothing was paid."
    assert database.blocking_interrupt("biz-glass", "bill-time-before") is None

    mid = _run(database, "bill-time-during")
    _arm(mid, clicking=True)
    _backdate(database, mid)
    try:
        ended = payrun.release_expired(database, 300, "2026-08-02T00:06:00Z")
    finally:
        payrun._CONTROLS.pop(mid, None)
    assert ended[0]["id"] == mid
    _held(database, mid, "bill-time-during")

    late = _run(database, "bill-time-after", "confirm")
    database.update_run(late, submitted=1)
    _backdate(database, late)
    ended = database.expire_waiting(300, "2026-08-02T00:06:00Z")
    assert ended[0]["status"] == "interrupted"
    _held(database, late, "bill-time-after")

    fresh = _run(database, "bill-boot-before", "running")
    rows = payrun.clear_active(database, "2026-08-02T02:00:00Z")
    assert any(row["id"] == fresh and row["status"] == "expired" for row in rows)
    assert database.blocking_interrupt("biz-glass", "bill-boot-before") is None

    flying = _run(database, "bill-boot-during", "running")
    _arm(flying, clicking=True)
    try:
        payrun.clear_active(database, "2026-08-02T02:00:00Z")
    finally:
        payrun._CONTROLS.pop(flying, None)
    _held(database, flying, "bill-boot-during")

    sent = _run(database, "bill-boot-after", "running")
    database.update_run(sent, submitted=1)
    payrun.clear_active(database, "2026-08-02T02:00:00Z")
    _held(database, sent, "bill-boot-after")


def test_a_landed_click_and_a_cut_connection_and_a_lost_add_on(tmp_path):
    database = _db(tmp_path)
    page = _page()
    spec = _spec()
    gate = pay_gate(page, spec, "pay-glass", {"submitted": 0})
    assert gate["kind"] == "confirm"

    class Land:
        def outline(self, _sid):
            return page

        def act(self, _sid, _action, _ref, _text):
            self.sent = True

    class Cut:
        def __init__(self):
            self.sent = False

        def outline(self, _sid):
            return page

        def act(self, _sid, _action, _ref, _text):
            self.sent = True
            raise BrowserError("The connection was cut.")

    class Lost:
        def __init__(self):
            self.sent = False

        def outline(self, _sid):
            return page

        def act(self, _sid, _action, _ref, _text):
            self.sent = True
            raise BrowserError("Waiting for your Chrome.")

    def click(run_id, browser):
        control = payrun.Control()
        control.session_id = "sid"
        control.pending_ref = "pay-glass"
        control.review_facts = {
            "page_amount_cents": gate["page_amount_cents"],
            "page_payee": gate["page_payee"],
            "page_amounts": list(gate["page_amounts"] or []),
        }
        payrun._CONTROLS[run_id] = control
        try:
            payrun._pay_click(database, run_id, spec, browser, control)
        finally:
            payrun._CONTROLS.pop(run_id, None)

    parked = _run(database, "bill-marrow-4417")
    database.update_run(parked, status="cancelled", last_message="Cancelled.")
    click(parked, Land())
    parked_row = database.get_run("biz-glass", parked)
    assert parked_row["status"] == "cancelled"
    assert int(parked_row["submitted"] or 0) == 0

    cut = _run(database, "bill-cut-4417")
    database.update_run(cut, status="confirmed")
    try:
        click(cut, Cut())
        raised = False
    except BrowserError:
        raised = True
    assert raised
    cut_row = database.get_run("biz-glass", cut)
    assert int(cut_row["submitted"] or 0) == 1
    assert cut_row["status"] in {"submitted", "running", "interrupted"}
    assert "Nothing was paid" not in (cut_row["last_message"] or "")
    database.update_run(cut, status="interrupted")

    lost = _run(database, "bill-lost-4417")
    database.update_run(lost, status="confirmed")
    try:
        click(lost, Lost())
        raised = False
    except BrowserError:
        raised = True
    assert raised
    lost_row = database.get_run("biz-glass", lost)
    assert int(lost_row["submitted"] or 0) == 1
    assert "Nothing was paid" not in (lost_row["last_message"] or "")
