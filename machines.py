"""Bill and pay-run moves. A move that is not in the machine is refused.

The state value is the label a screen shows. Graphviz is not used; the same
states are listed in docs/STATE-MACHINES.md.
"""

from __future__ import annotations

from statemachine import State, StateMachine
from statemachine.exceptions import TransitionNotAllowed


class MachineRefuse(Exception):
    def __init__(self, message: str = "That move is not allowed."):
        super().__init__(message)
        self.message = message


def _label(machine: StateMachine) -> str:
    state = next(iter(machine.configuration))
    return str(state.value)


def browser_label(machine: StateMachine) -> str:
    """The words on the screen. They are the machine's current state."""
    state = next(iter(machine.configuration))
    text = str(state.value)
    if text != BILL_LABELS.get(state.id, text) and state.id in BILL_LABELS:
        raise MachineRefuse("That move is not allowed.")
    return text


class BillMachine(StateMachine):
    """One bill. Paid is final. Paying needs an approval at this revision.

    A draft starts as Draft. Nothing on the unpaid path moves into it.
    """

    validate_disconnected_states = False

    unpaid = State("Unpaid", initial=True, value="Unpaid")
    draft = State("Draft", value="Draft")
    waiting = State("Waiting approval", value="Waiting approval")
    approved = State("Approved, waiting for Betty", value="Approved, waiting for Betty")
    paying = State("Paying", value="Paying")
    unconfirmed = State("Paid, unconfirmed", value="Paid, unconfirmed")
    review = State("Needs review", value="Needs review")
    paid = State("Paid", final=True, value="Paid")
    cancelled = State("Cancelled", final=True, value="Cancelled")
    # Agent bills store these labels in a column. A desk bill does not.
    waiting_sign = State("Waiting to sign", value="Waiting to sign")
    sent_chain = State("Sent, waiting for the chain", value="Sent, waiting for the chain")
    released = State("Not paid, check your wallet", value="Not paid, check your wallet")
    practice = State("Practice", final=True, value="Practice")

    submit = (
        unpaid.to(waiting, cond="can_write")
        | review.to(waiting, cond="can_write")
    )
    approve = waiting.to(approved, cond="can_approve")
    pay = approved.to(paying, cond="can_pay")
    settle = paying.to(paid, cond="can_settle")
    settle_open = paying.to(unconfirmed, cond="can_settle")
    confirm_receipt = unconfirmed.to(paid, cond="can_write")
    edit = (
        unpaid.to(unpaid, cond="can_write")
        | waiting.to(waiting, cond="can_write")
        | approved.to(waiting, cond="can_write")
        | review.to(waiting, cond="can_write")
    )
    review_bill = (
        unpaid.to(review, cond="can_write")
        | waiting.to(review, cond="can_write")
        | approved.to(review, cond="can_write")
        | paying.to(review, cond="can_write")
        | unconfirmed.to(review, cond="can_write")
    )
    cancel = (
        unpaid.to(cancelled, cond="can_write")
        | waiting.to(cancelled, cond="can_write")
        | approved.to(cancelled, cond="can_write")
        | paying.to(cancelled, cond="can_write")
        | review.to(cancelled, cond="can_write")
        | unconfirmed.to(cancelled, cond="can_write")
    )
    stop = paying.to(review, cond="can_write")
    hold_intent = (
        approved.to(waiting_sign, cond="can_pay")
        | released.to(waiting_sign, cond="can_pay")
    )
    send_chain = (
        waiting_sign.to(sent_chain, cond="may_send")
        | approved.to(sent_chain, cond="may_send")
        | released.to(sent_chain, cond="may_send")
    )
    release_intent = waiting_sign.to(released, cond="window_elapsed")
    chain_paid = sent_chain.to(paid, cond="chain_agreed")
    chain_review = sent_chain.to(review, cond="chain_disagreed")
    receipt_paid = approved.to(paid, cond="receipt_landed")
    practice_close = approved.to(practice, cond="can_pay")
    confirm_draft = draft.to(unpaid, cond="can_confirm_draft")
    throw_draft = draft.to(cancelled, cond="can_throw_draft")

    def __init__(self, role: str = "reader", pin_ok: bool = False, rev: int = 1,
                 approved_rev: int = 0, submitted: bool = False, window_done: bool = False,
                 chain_says_paid: bool = False, chain_says_review: bool = False,
                 may_throw: bool = False, **kwargs):
        self.role = role
        self.pin_ok = pin_ok
        self.rev = rev
        self.approved_rev = approved_rev
        self.submitted = submitted
        self.window_done = window_done
        self.chain_says_paid = chain_says_paid
        self.chain_says_review = chain_says_review
        self.may_throw = bool(may_throw)
        super().__init__(**kwargs)

    def can_write(self) -> bool:
        return self.role in {"owner", "approver"}

    def can_confirm_draft(self) -> bool:
        return self.role == "owner"

    def can_throw_draft(self) -> bool:
        return self.role == "owner" or self.may_throw

    def can_approve(self) -> bool:
        return self.can_write() and self.pin_ok

    def can_pay(self) -> bool:
        return self.can_write() and self.pin_ok and self.approved_rev == self.rev and self.approved_rev > 0

    def can_settle(self) -> bool:
        return self.submitted and self.can_pay()

    def may_send(self) -> bool:
        """A matching transfer, or the owner recording the hash after the PIN."""
        return bool(self.submitted) or self.can_pay()

    def window_elapsed(self) -> bool:
        return bool(self.window_done)

    def chain_agreed(self) -> bool:
        return bool(self.chain_says_paid)

    def chain_disagreed(self) -> bool:
        return bool(self.chain_says_review)

    def receipt_landed(self) -> bool:
        return bool(self.submitted)


BILL_LABELS = {
    "unpaid": "Unpaid",
    "draft": "Draft",
    "waiting": "Waiting approval",
    "approved": "Approved, waiting for Betty",
    "paying": "Paying",
    "unconfirmed": "Paid, unconfirmed",
    "review": "Needs review",
    "paid": "Paid",
    "cancelled": "Cancelled",
    "waiting_sign": "Waiting to sign",
    "sent_chain": "Sent, waiting for the chain",
    "released": "Not paid, check your wallet",
    "practice": "Practice",
}

BILL_MOVES = {
    ("Draft", "Unpaid"): "confirm_draft",
    ("Draft", "Cancelled"): "throw_draft",
    ("Waiting approval", "Approved, waiting for Betty"): "approve",
    ("Approved, waiting for Betty", "Waiting to sign"): "hold_intent",
    ("Not paid, check your wallet", "Waiting to sign"): "hold_intent",
    ("Waiting to sign", "Sent, waiting for the chain"): "send_chain",
    ("Approved, waiting for Betty", "Sent, waiting for the chain"): "send_chain",
    ("Not paid, check your wallet", "Sent, waiting for the chain"): "send_chain",
    ("Waiting to sign", "Not paid, check your wallet"): "release_intent",
    ("Sent, waiting for the chain", "Paid"): "chain_paid",
    ("Sent, waiting for the chain", "Needs review"): "chain_review",
    ("Approved, waiting for Betty", "Paid"): "receipt_paid",
    ("Approved, waiting for Betty", "Practice"): "practice_close",
}


def move_bill(current: str, target: str, **facts) -> str:
    """Move one bill. The caller writes the returned label."""
    current = str(current or "")
    target = str(target or "")
    if current == target:
        return target
    event = BILL_MOVES.get((current, target))
    if event is None:
        raise MachineRefuse("That move is not allowed.")
    machine = BillMachine(start_value=current, **facts)
    try:
        getattr(machine, event)()
    except TransitionNotAllowed as exc:
        raise MachineRefuse("That move is not allowed.") from exc
    if browser_label(machine) != target:
        raise MachineRefuse("That move is not allowed.")
    return target


def gate_desk(action: str, *, role: str, pin_ok: bool, rev: int, approved_rev: int, already_paid: bool) -> None:
    """Facts the server can check on a desk bill. The label stays in the encrypted record."""
    machine = BillMachine(
        role=str(role or ""),
        pin_ok=bool(pin_ok),
        rev=int(rev or 0),
        approved_rev=int(approved_rev or 0),
        submitted=False,
    )
    action = str(action or "")
    if action == "paid_stamp":
        if not machine.can_write():
            raise MachineRefuse("Not allowed")
        if not already_paid:
            raise MachineRefuse("That bill is not paid yet.")
        return
    if already_paid and action in {"approve", "mark_hand"}:
        raise MachineRefuse("This bill is already paid.")
    if action == "mark_hand":
        if machine.role != "owner":
            raise MachineRefuse("Owner only" if machine.role == "approver" else "Not allowed")
        if not machine.pin_ok:
            raise MachineRefuse("Enter your payment PIN.")
        return
    if action == "approve":
        if not machine.can_approve():
            if machine.can_write():
                raise MachineRefuse("Enter your payment PIN.")
            raise MachineRefuse("Not allowed")
        if machine.approved_rev != machine.rev or machine.approved_rev < 1:
            raise MachineRefuse("This is not what was approved.")
        return
    if action in {"request", "needs_review"}:
        if not machine.can_write():
            raise MachineRefuse("Not allowed")
        return
    raise MachineRefuse("That move is not allowed.")


def paid_mark(*, already_paid: bool) -> None:
    """A payment row is written once. This does not read the label inside an encrypted bill."""
    if already_paid:
        raise MachineRefuse("This bill is already paid.")


# A paid run may be marked needs review by a later check on that same run.
# It has no other way out. move_run still refuses every other exit from a
# finished run. The library refuses any edge out of a state it calls final,
# so the four that a click fact may pull back are final only in move_run.
_RUN_FINAL = frozenset({
    "failed", "stopped", "cancelled", "expired",
    "done", "scheduled", "timed_out",
})
# These say the click was not sent. A click fact may pull them back.
_CLICK_BACK = frozenset({"cancelled", "expired", "timed_out", "failed"})
_RUN_OPEN = (
    "starting", "running", "needs_you", "confirm", "confirmed", "submitting",
    "submitted", "interrupted", "needs_review",
)
_RUN_PAID_EXIT = "needs_review"
_RUN_ALL = _RUN_OPEN + tuple(sorted(_RUN_FINAL)) + ("paid",)


def _run_machine():
    states = {}
    for name in _RUN_ALL:
        states[name] = State(
            name,
            initial=name == "starting",
            final=name in _RUN_FINAL and name not in _CLICK_BACK,
            value=name,
        )
    attrs = dict(states)

    def want(target: str):
        def check(self) -> bool:
            return self.dest == target
        return check

    parts = []
    for src in _RUN_OPEN:
        for dst in _RUN_ALL:
            if src == dst:
                continue
            attrs.setdefault(f"want_{dst}", want(dst))
            parts.append(states[src].to(states[dst], cond=f"want_{dst}"))
    attrs.setdefault(f"want_{_RUN_PAID_EXIT}", want(_RUN_PAID_EXIT))
    parts.append(states["paid"].to(states[_RUN_PAID_EXIT], cond=f"want_{_RUN_PAID_EXIT}"))
    # A click that lands after "nothing was sent" is not that ending any more.
    attrs.setdefault("want_interrupted", want("interrupted"))
    for src in _CLICK_BACK:
        parts.append(states[src].to(states["interrupted"], cond="want_interrupted"))
    move = parts[0]
    for part in parts[1:]:
        move = move | part
    attrs["move"] = move

    def init(self, dest: str = "", **kwargs):
        self.dest = dest
        StateMachine.__init__(self, **kwargs)

    attrs["__init__"] = init
    return type("RunMachine", (StateMachine,), attrs)


RunMachine = _run_machine()


def move_run(current: str, target: str) -> str:
    """Move one pay run. Paid may go only to needs review. Other finished runs stay put."""
    current = str(current or "")
    target = str(target or "")
    if not target:
        raise MachineRefuse("That move is not allowed.")
    if current == target:
        return target
    click_landed = current in _CLICK_BACK and target == "interrupted"
    if current not in _RUN_ALL or target not in _RUN_ALL or (current in _RUN_FINAL and not click_landed):
        raise MachineRefuse("That move is not allowed.")
    if current == "paid" and target != _RUN_PAID_EXIT:
        raise MachineRefuse("That move is not allowed.")
    machine = RunMachine(start_value=current, dest=target)
    try:
        machine.move()
    except TransitionNotAllowed as exc:
        raise MachineRefuse("That move is not allowed.") from exc
    if _label(machine) != target:
        raise MachineRefuse("That move is not allowed.")
    return target


def note_click(current: str) -> str:
    """A stored click pulls 'nothing was sent' back to check-before-paying-again."""
    current = str(current or "")
    if current in _CLICK_BACK:
        return move_run(current, "interrupted")
    return current
