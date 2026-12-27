"""Random bill moves stay paid once. A finished pay run does not start again."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from statemachine.exceptions import TransitionNotAllowed

from db import DB
from machines import (
    BillMachine,
    MachineRefuse,
    browser_label,
    move_bill,
    move_run,
)

BILL = "b-fir-36"
AGENT = "ag-fir-36"
START_REV = 4
STEPS = 36
ROLES = ("owner", "approver", "member", "reader")
ACTIONS = (
    "submit",
    "approve",
    "pay",
    "settle",
    "settle_open",
    "confirm_receipt",
    "edit",
    "review_bill",
    "cancel",
    "stop",
    "hold_pin",
    "release_pin",
    "hold_submit",
    "release_submit",
)
HELD = {"Paid", "Paid, unconfirmed", "Paying"}


class Desk:
    """One local bill. Facts change only after a move the machine accepts."""

    def __init__(self):
        self.rev = START_REV
        self.approved_rev = 0
        self.pin_ok = True
        self.submitted = True
        self.paid_entries = 0
        self.machine = BillMachine(
            role="owner",
            pin_ok=True,
            rev=START_REV,
            approved_rev=0,
            submitted=True,
            start_value="Unpaid",
        )

    def act(self, role: str, action: str) -> None:
        self.machine.role = role
        before = browser_label(self.machine)
        if action == "hold_pin":
            self.machine.pin_ok = False
            self.pin_ok = False
        elif action == "release_pin":
            self.machine.pin_ok = True
            self.pin_ok = True
        elif action == "hold_submit":
            self.machine.submitted = False
            self.submitted = False
        elif action == "release_submit":
            self.machine.submitted = True
            self.submitted = True
        else:
            try:
                getattr(self.machine, action)()
            except TransitionNotAllowed:
                assert browser_label(self.machine) == before
                return
            if action == "approve" and browser_label(self.machine) == "Approved, waiting for Betty":
                self.machine.approved_rev = self.machine.rev
                self.approved_rev = self.rev
            elif action == "edit":
                self.machine.rev += 1
                self.rev += 1
                self.machine.approved_rev = 0
                self.approved_rev = 0
        after = browser_label(self.machine)
        assert after == str(next(iter(self.machine.configuration)).value)
        if before == "Paid":
            assert after == "Paid"
        if after == "Paid" and before != "Paid":
            self.paid_entries += 1
            assert self.machine.approved_rev == self.machine.rev
            assert self.machine.approved_rev > 0
        assert self.paid_entries <= 1
        if after in HELD:
            assert self.machine.approved_rev == self.machine.rev
            assert self.machine.approved_rev > 0


@given(
    st.lists(
        st.tuples(st.sampled_from(ROLES), st.sampled_from(ACTIONS)),
        min_size=STEPS,
        max_size=STEPS,
    )
)
@settings(max_examples=20, deadline=None)
def test_random_moves_never_pay_twice_or_leave_paid(actions):
    desk = Desk()
    for role, action in actions:
        desk.act(role, action)
    assert browser_label(desk.machine) == str(next(iter(desk.machine.configuration)).value)


def test_a_reader_cannot_approve_and_an_unlisted_jump_is_refused():
    waiting = BillMachine(role="reader", start_value="Waiting approval")
    with pytest.raises(TransitionNotAllowed):
        waiting.approve()
    assert browser_label(waiting) == "Waiting approval"
    with pytest.raises(MachineRefuse, match="That move is not allowed."):
        move_bill("Unpaid", "Paid", role="owner", pin_ok=True, rev=START_REV, approved_rev=START_REV, submitted=True)
    assert move_run("starting", "confirm") == "confirm"
    assert move_run("paid", "needs_review") == "needs_review"
    with pytest.raises(MachineRefuse, match="That move is not allowed."):
        move_run("paid", "running")


def test_a_paid_run_stays_paid_and_a_waiting_bill_can_be_approved(tmp_path):
    database = DB(tmp_path / "fir.db")
    run_id = database.create_run("biz-fir", BILL, "0x" + "cd" * 20, START_REV, False)
    assert run_id
    database.update_run(run_id, status="confirm")
    assert database._one("SELECT status FROM runs WHERE id=?", (run_id,))["status"] == "confirm"
    database.update_run(run_id, status="paid")
    with pytest.raises(ValueError, match="That move is not allowed."):
        database.update_run(run_id, status="running")
    assert database._one("SELECT status FROM runs WHERE id=?", (run_id,))["status"] == "paid"
    with database.lock:
        database.conn.execute(
            """INSERT INTO agent_bills(
                   id, business_id, partner_id, vendor_id, invoice_number,
                   amount_cents, kind, status, reply_to, created_at, payable
               ) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
            (
                AGENT, "biz-fir", "partner-fir", "vendor-fir", "FIR-36",
                3600, "site", "Waiting approval", "https://fir.example/a2a",
                "2026-12-24T00:00:00Z", 1,
            ),
        )
        database.conn.commit()
    approved = database.set_agent_bill_status(
        "biz-fir", AGENT, "Approved, waiting for Betty",
        role="owner", pin_ok=True, rev=1, approved_rev=1,
    )
    assert approved == "Approved, waiting for Betty"
    assert database.set_agent_bill_status(
        "biz-fir", AGENT, "Paid",
        role="owner", pin_ok=True, rev=1, approved_rev=1,
    ) == ""
    stored = database._one("SELECT status FROM agent_bills WHERE id=?", (AGENT,))
    assert stored["status"] == "Approved, waiting for Betty"
