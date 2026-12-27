"""A page that was read stays. A sent click with no proof still matters, in words that fit it."""

from db import DB
from paygate import AUTOPAY_MAYBE, MAYBE_PAID
import payrun

BIZ = "biz-cedar"
WALLET = "0x" + "cd" * 20
BILL = "bill-cedar-8821"
ON_PAGE = {
    "title": "Autopay",
    "buttons": [{"ref": "b1", "text": "Turn autopay off", "role": "switch", "aria_pressed": "true"}],
}
OFF_PAGE = {
    "title": "Autopay",
    "buttons": [{"ref": "b1", "text": "Turn autopay on", "role": "switch", "aria_pressed": "false"}],
}
BLANK = {"buttons": []}


def _db(tmp_path):
    return DB(tmp_path / "hold.db")


def _run(database, status="running"):
    run_id = database.create_run(BIZ, BILL, WALLET, 1, True, 3)
    database.update_run(run_id, status=status, last_message="Ready.")
    return run_id


def _spec(intent):
    return {
        "intent": intent,
        "amount_cents": 4188,
        "payee": "Cedar hinge",
        "invoice_number": "CH-4188",
        "vendor_host": "hinge.example",
        "vendor_site": "https://hinge.example/due",
        "vendor_id": "v-hinge",
        "business_id": BIZ,
        "bill_id": BILL,
        "wallet": WALLET,
    }


def _arm(run_id, spec, clicking=False):
    control = payrun.Control()
    control.clicking = clicking
    control.spec = spec
    payrun._CONTROLS[run_id] = control
    return control


def _through(database, spec, run_id):
    seen = {}

    def finish(status, message, receipt=None):
        status, message = payrun._hold_submitted(database, spec, run_id, status, message)
        database.update_run(run_id, status=status, last_message=message)
        seen["status"] = status
        seen["message"] = message

    return seen, finish


def _sent(database, run_id):
    database.update_run(run_id, submitted=1, last_message="Sending the payment…")


def test_a_proven_autopay_on_result_stays(tmp_path):
    database = _db(tmp_path)
    run_id = _run(database)
    spec = _spec("autopay_on")
    _sent(database, run_id)
    seen, finish = _through(database, spec, run_id)
    payrun._finish_autopay(database, run_id, spec, ON_PAGE, None, finish, "")
    assert seen == {"status": "done", "message": "Biller autopay is on."}
    row = database.get_run(BIZ, run_id)
    assert row["status"] == "done"
    assert int(row["submitted"] or 0) == 1
    assert database.blocking_interrupt(BIZ, BILL) is None


def test_a_proven_autopay_off_result_stays(tmp_path):
    database = _db(tmp_path)
    run_id = _run(database)
    spec = _spec("autopay_off")
    _sent(database, run_id)
    seen, finish = _through(database, spec, run_id)
    payrun._finish_autopay(database, run_id, spec, OFF_PAGE, None, finish, "")
    assert seen == {"status": "done", "message": "Biller autopay is off."}


def test_a_page_that_shows_the_other_autopay_state_stays_a_reading(tmp_path):
    database = _db(tmp_path)
    run_id = _run(database)
    spec = _spec("autopay_on")
    _sent(database, run_id)
    seen, finish = _through(database, spec, run_id)
    payrun._finish_autopay(database, run_id, spec, OFF_PAGE, None, finish, "")
    assert seen["status"] == "needs_review"
    assert seen["message"] == "The page did not show autopay on."


def test_a_proven_payment_stays_paid(tmp_path):
    database = _db(tmp_path)
    run_id = _run(database)
    spec = _spec("pay")
    _sent(database, run_id)
    status, message = payrun._hold_submitted(database, spec, run_id, "paid", "Paid.")
    assert (status, message) == ("paid", "Paid.")
    database.update_run(run_id, status=status, last_message=message)
    assert database.get_run(BIZ, run_id)["status"] == "paid"


def test_cancel_during_an_autopay_click_names_the_change(tmp_path):
    database = _db(tmp_path)
    for intent in ("autopay_on", "autopay_off"):
        run_id = _run(database, "confirm")
        spec = _spec(intent)
        _arm(run_id, spec, clicking=True)
        try:
            body = payrun.cancel(database, BIZ, run_id)
        finally:
            payrun._CONTROLS.pop(run_id, None)
        assert body["status"] == "interrupted"
        assert body["last_message"] == AUTOPAY_MAYBE
        assert int(body["submitted"] or 0) == 1
        assert database.blocking_interrupt(BIZ, BILL)


def test_cancel_during_a_payment_click_names_the_payment(tmp_path):
    database = _db(tmp_path)
    run_id = _run(database, "confirm")
    _arm(run_id, _spec("pay"), clicking=True)
    try:
        body = payrun.cancel(database, BIZ, run_id)
    finally:
        payrun._CONTROLS.pop(run_id, None)
    assert body["status"] == "interrupted"
    assert body["last_message"] == MAYBE_PAID
    assert int(body["submitted"] or 0) == 1


def test_a_timeout_after_an_autopay_click_names_the_change(tmp_path):
    database = _db(tmp_path)
    for intent in ("autopay_on", "autopay_off"):
        run_id = _run(database)
        spec = _spec(intent)
        _sent(database, run_id)
        status, message = payrun._hold_submitted(
            database, spec, run_id, "timed_out", "The pay run timed out.",
        )
        assert (status, message) == ("interrupted", AUTOPAY_MAYBE)
        database.update_run(run_id, status=status, last_message=message)
        assert database.blocking_interrupt(BIZ, BILL)


def test_a_timeout_after_a_payment_names_the_payment(tmp_path):
    database = _db(tmp_path)
    run_id = _run(database)
    spec = _spec("pay")
    _sent(database, run_id)
    status, message = payrun._hold_submitted(
        database, spec, run_id, "timed_out", "The pay run timed out.",
    )
    assert (status, message) == ("interrupted", MAYBE_PAID)


def test_a_blank_page_after_an_autopay_click_names_the_change(tmp_path):
    database = _db(tmp_path)
    for intent in ("autopay_on", "autopay_off"):
        run_id = _run(database)
        spec = _spec(intent)
        _sent(database, run_id)
        seen, finish = _through(database, spec, run_id)
        payrun._finish_autopay(database, run_id, spec, BLANK, None, finish, "")
        assert seen == {"status": "interrupted", "message": AUTOPAY_MAYBE}


def test_a_blank_page_after_a_payment_names_the_payment(tmp_path):
    database = _db(tmp_path)
    run_id = _run(database)
    spec = _spec("pay")
    _sent(database, run_id)
    seen, finish = _through(database, spec, run_id)
    payrun._finish_from_page(database, run_id, spec, BLANK, None, finish)
    assert seen == {"status": "interrupted", "message": MAYBE_PAID}


def test_a_payment_page_with_no_confirmation_stays_a_reading(tmp_path):
    database = _db(tmp_path)
    run_id = _run(database)
    spec = _spec("pay")
    _sent(database, run_id)
    page = {"title": "Cedar hinge", "text": ["Invoice CH-4188"], "buttons": [], "fields": []}
    seen, finish = _through(database, spec, run_id)
    payrun._finish_from_page(database, run_id, spec, page, None, finish)
    assert seen["status"] == "needs_review"
    assert "may have gone through" not in seen["message"]
