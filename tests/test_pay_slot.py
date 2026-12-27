"""Demo pay slot: one run per business, a browser cap, and a five-minute confirm wait."""

import socket
import threading
import time

from browser_client import BrowserClient, BrowserError
from db import DB
import payrun
import runabort


def _db(tmp_path):
    return DB(tmp_path / "slot.db")


def _backdate(database, run_id, stamp):
    database.update_run(run_id, wait_at=stamp)


def test_confirm_wait_expires_at_the_limit_and_frees_the_slot(tmp_path):
    database = _db(tmp_path)
    run_id = database.create_run("biz-a", "bill-a", "0x" + "aa" * 20, 1, True, 3)
    database.update_run(run_id, status="confirm", last_message="Ready.")
    _backdate(database, run_id, "2026-12-19T00:00:00Z")
    assert database.expire_waiting(300, "2026-12-19T00:04:59Z") == []
    still = database.get_run("biz-a", run_id)
    assert still["status"] == "confirm"
    assert database.create_run("biz-a", "bill-b", "0x" + "aa" * 20, 1, True, 3) is None
    ended = database.expire_waiting(300, "2026-12-19T00:05:00Z")
    assert len(ended) == 1
    assert ended[0]["status"] == "expired"
    assert ended[0]["last_message"] == "Expired. Nothing was paid."
    row = database.get_run("biz-a", run_id)
    assert row["status"] == "expired"
    assert row["last_message"] == "Expired. Nothing was paid."
    assert database.create_run("biz-a", "bill-b", "0x" + "aa" * 20, 1, True, 3)


def test_a_code_wait_expires_the_same_way(tmp_path):
    database = _db(tmp_path)
    run_id = database.create_run("biz-a", "bill-a", "0x" + "aa" * 20, 1, True, 3)
    database.update_run(run_id, status="needs_you", last_message="Enter the code.")
    _backdate(database, run_id, "2026-12-19T00:00:00Z")
    ended = database.expire_waiting(300, "2026-12-19T00:05:00Z")
    assert ended[0]["last_message"] == "Expired. Nothing was paid."
    assert database.get_run("biz-a", run_id)["status"] == "expired"


def test_a_second_business_can_start_while_the_first_waits(tmp_path):
    database = _db(tmp_path)
    first = database.create_run("biz-a", "bill-a", "0x" + "aa" * 20, 1, True, 3)
    database.update_run(first, status="confirm", last_message="Ready.")
    second = database.create_run("biz-b", "bill-b", "0x" + "bb" * 20, 1, True, 3)
    assert second
    assert database.create_run("biz-a", "bill-c", "0x" + "aa" * 20, 1, True, 3) is None


def test_the_global_browser_cap_holds(tmp_path):
    database = _db(tmp_path)
    opened = []
    for name in ("biz-a", "biz-b", "biz-c"):
        opened.append(database.create_run(name, "bill", "0x" + "cc" * 20, 1, True, 3))
    assert all(opened)
    assert database.create_run("biz-d", "bill", "0x" + "dd" * 20, 1, True, 3) is None
    database.update_run(opened[0], status="expired", ended_at="2026-12-19T00:00:00Z", last_message="Expired. Nothing was paid.")
    assert database.create_run("biz-d", "bill", "0x" + "dd" * 20, 1, True, 3)


def test_submitted_run_never_expires_to_payable(tmp_path):
    database = _db(tmp_path)
    run_id = database.create_run("biz-a", "bill-a", "0x" + "aa" * 20, 1, True, 3)
    database.update_run(run_id, status="confirm", last_message="Ready.", submitted=1)
    _backdate(database, run_id, "2026-12-19T00:00:00Z")
    ended = database.expire_waiting(300, "2026-12-19T00:05:00Z")
    assert ended[0]["status"] == "interrupted"
    row = database.get_run("biz-a", run_id)
    assert row["status"] == "interrupted"
    assert row["status"] != "paid"
    assert "Needs review" in row["last_message"]
    assert database.blocking_interrupt("biz-a", "bill-a")
    assert database.create_run("biz-a", "bill-b", "0x" + "aa" * 20, 1, True, 3)


def test_owner_cancel_frees_a_confirm_wait_unless_the_click_went_out(tmp_path):
    database = _db(tmp_path)
    waiting = database.create_run("biz-a", "bill-a", "0x" + "aa" * 20, 1, True, 3)
    database.update_run(waiting, status="confirm", last_message="Ready.")
    control = payrun.Control()
    payrun._CONTROLS[waiting] = control
    try:
        body = payrun.cancel(database, "biz-a", waiting)
    finally:
        payrun._CONTROLS.pop(waiting, None)
    assert body["status"] == "cancelled"
    assert body["last_message"] == "Cancelled."
    assert control.cancel.is_set()
    assert database.create_run("biz-a", "bill-b", "0x" + "aa" * 20, 1, True, 3)
    clicked = database.create_run("biz-c", "bill-c", "0x" + "cc" * 20, 1, True, 3)
    database.update_run(clicked, status="running", submitted=1)
    held = payrun.cancel(database, "biz-c", clicked)
    assert held["status"] == "interrupted"
    assert database.blocking_interrupt("biz-c", "bill-c")


def test_confirm_is_counted_once_and_a_later_message_does_not_reset_the_clock(tmp_path):
    database = _db(tmp_path)
    run_id = database.create_run("biz-a", "bill-a", "0x" + "aa" * 20, 1, True, 3)
    payrun._ask_confirm(database, {"business_id": "biz-a"}, run_id, "Confirm this payment.")
    first = database.get_run("biz-a", run_id)
    assert first["approvals_asked"] == 1
    assert first["wait_at"]
    payrun._ask_confirm(database, {"business_id": "biz-a"}, run_id, "Confirm this payment.")
    again = database.get_run("biz-a", run_id)
    assert again["approvals_asked"] == 1
    assert again["wait_at"] == first["wait_at"]
    database.bump_run(run_id, "pins_checked")
    assert database.get_run("biz-a", run_id)["pins_checked"] == 1
    database.bump_run(run_id, "wallet")
    assert database.get_run("biz-a", run_id)["pins_checked"] == 1


def test_a_running_pay_is_not_expired_by_the_confirm_clock(tmp_path):
    database = _db(tmp_path)
    run_id = database.create_run("biz-a", "bill-a", "0x" + "aa" * 20, 1, True, 3)
    database.update_run(run_id, status="running", wait_at="2026-12-19T00:00:00Z")
    assert database.expire_waiting(300, "2026-12-19T01:00:00Z") == []
    assert database.get_run("biz-a", run_id)["status"] == "running"


def test_release_expired_closes_the_waiting_browser(tmp_path):
    database = _db(tmp_path)
    run_id = database.create_run("biz-a", "bill-a", "0x" + "aa" * 20, 1, True, 3)
    database.update_run(run_id, status="needs_you", last_message="Enter the code.")
    _backdate(database, run_id, "2026-12-19T00:00:00Z")
    control = payrun.Control()
    payrun._CONTROLS[run_id] = control
    try:
        rows = payrun.release_expired(database, 300, "2026-12-19T00:05:00Z")
    finally:
        payrun._CONTROLS.pop(run_id, None)
    assert rows[0]["status"] == "expired"
    assert control.cancel.is_set()
    assert control.stop_message == "Expired. Nothing was paid."


def test_cancel_closes_a_hung_browser_call():
    server = socket.socket()
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    port = server.getsockname()[1]
    held = []

    def accept():
        try:
            conn, _addr = server.accept()
            held.append(conn)
            time.sleep(30)
        except OSError:
            return

    threading.Thread(target=accept, daemon=True).start()
    control = payrun.Control()
    err = {}

    def call():
        token = runabort.use(control)
        try:
            BrowserClient(f"http://127.0.0.1:{port}", "token", timeout=30).outline("sid")
        except BrowserError as exc:
            err["message"] = exc.message
        finally:
            runabort.done(token)

    thread = threading.Thread(target=call)
    thread.start()
    deadline = time.time() + 2
    while time.time() < deadline and not control._clients:
        time.sleep(0.02)
    assert control._clients
    started = time.monotonic()
    control.abort()
    thread.join(3)
    elapsed = time.monotonic() - started
    server.close()
    for conn in held:
        conn.close()
    assert not thread.is_alive()
    assert elapsed < 2
    assert err.get("message") == "Stopped."


def test_cancel_closes_a_hung_model_call():
    server = socket.socket()
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    port = server.getsockname()[1]

    def accept():
        try:
            conn, _addr = server.accept()
            time.sleep(30)
            conn.close()
        except OSError:
            return

    threading.Thread(target=accept, daemon=True).start()
    from lightchain import Lightchain, LightchainError

    control = payrun.Control()
    err = {}

    def call():
        token = runabort.use(control)
        client = Lightchain(f"http://127.0.0.1:{port}/v1", "test-key", {"pay": "mistral-small:24b"}, timeout=30)
        try:
            client.chat("pay", [{"role": "user", "content": "hi"}])
        except LightchainError as exc:
            err["message"] = exc.message
        finally:
            runabort.done(token)

    thread = threading.Thread(target=call)
    thread.start()
    deadline = time.time() + 2
    while time.time() < deadline and not control._clients:
        time.sleep(0.02)
    assert control._clients
    started = time.monotonic()
    control.abort()
    thread.join(3)
    server.close()
    assert not thread.is_alive()
    assert time.monotonic() - started < 2
    assert err.get("message") == "Stopped."


def test_self_hosted_cap_stays_per_business(tmp_path):
    database = _db(tmp_path)
    first = database.create_run("biz-a", "bill-a", "0x" + "aa" * 20, 2, False, 0)
    second = database.create_run("biz-a", "bill-b", "0x" + "aa" * 20, 2, False, 0)
    assert first and second
    assert database.create_run("biz-a", "bill-c", "0x" + "aa" * 20, 2, False, 0) is None
    other = database.create_run("biz-b", "bill-d", "0x" + "bb" * 20, 2, False, 0)
    assert other
