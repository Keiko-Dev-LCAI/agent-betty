"""A reminder is done only when a device got it."""

import threading
import time
from types import SimpleNamespace

import outbound
import server
from db import DB
from tests.test_push_host import _keys

OK = "https://fcm.googleapis.com/wp/desk-ok"
NO = "https://fcm.googleapis.com/wp/desk-no"
WHEN = 1_700_000_000.0
WALLET = "desk-owner"


class _Reply:
    def __init__(self, status):
        self.status_code = status
        self.text = ""
        self.headers = {}
        self.reason_phrase = ""


def _box(tmp_path):
    database = DB(tmp_path / "desk.db")
    biz = database.create_business("hosted", 10000, "{}", {})
    database.add_member(biz, WALLET, "owner", "active", WALLET)
    box = SimpleNamespace(
        db=database,
        confirm_wait=300,
        sample_host="",
        mode="hosted",
        sample_reset=False,
        vapid=None,
        vapid_public="",
        vapid_private="",
        data_dir=tmp_path,
        public_url_set=False,
        public_url="",
        request_origin="https://desk.example",
    )
    server._ensure_vapid(box)
    return database, biz, box


def _subscribe(database, biz, *urls):
    p256, auth = _keys()
    for url in urls:
        database.save_push(biz, WALLET, url, p256, auth)


def _reminder(database, bill_id):
    return database._one(
        "SELECT sent, tries, fire_at, sent_to FROM reminders WHERE bill_id=? ORDER BY sent",
        (bill_id,),
    )


def _fires(database) -> int:
    row = database._one("SELECT COUNT(*) AS n FROM money_fires")
    return int(row["n"])


def test_a_missed_push_is_retried_and_the_same_due_is_not_paid_twice(monkeypatch, tmp_path):
    database, biz, box = _box(tmp_path)
    _subscribe(database, biz, OK)
    mode = {"down": True}
    posts = []

    def send(_method, url, **_kwargs):
        posts.append(url)
        if mode["down"]:
            raise outbound.OutboundError(outbound.PUBLIC)
        return _Reply(201)

    monkeypatch.setattr(outbound, "send", send)
    database.set_ready_reminder(biz, WALLET, "kiln-2026-08-19", WHEN)
    server._worker_once(box, 1, "", now_stamp=WHEN + 10)
    missed = _reminder(database, "kiln-2026-08-19")
    assert missed["sent"] == 0
    assert missed["tries"] == 1
    assert missed["fire_at"] == WHEN + 130
    assert _fires(database) == 0
    assert posts == [OK]
    server._worker_once(box, 2, "", now_stamp=WHEN + 20)
    assert posts == [OK]
    assert _reminder(database, "kiln-2026-08-19")["sent"] == 0
    mode["down"] = False
    server._worker_once(box, 3, "", now_stamp=WHEN + 130)
    assert posts == [OK, OK]
    assert _reminder(database, "kiln-2026-08-19")["sent"] == 1
    assert _fires(database) == 1
    database.set_ready_reminder(biz, WALLET, "kiln-2026-08-19", WHEN)
    server._worker_once(box, 4, "", now_stamp=WHEN + 500)
    assert posts == [OK, OK]
    assert _fires(database) == 1
    database.set_ready_reminder(biz, WALLET, "kiln-2026-09-02", WHEN + 400)
    server._worker_once(box, 5, "", now_stamp=WHEN + 600)
    assert posts == [OK, OK, OK]
    assert _fires(database) == 2


def test_a_refused_device_is_not_sent_a_second_time(monkeypatch, tmp_path):
    database, biz, box = _box(tmp_path)
    _subscribe(database, biz, OK, NO)
    database.set_notice(biz, WALLET, "note-desk", WHEN, "bill")
    release = threading.Event()
    posts = []

    def send(_method, url, **_kwargs):
        posts.append(url)
        if url == NO:
            return _Reply(410)
        release.wait(5)
        return _Reply(201)

    monkeypatch.setattr(outbound, "send", send)
    server._worker_once(box, 1, "", now_stamp=WHEN + 1)
    assert sorted(posts) == [NO, OK]
    waiting = _reminder(database, "note-desk")
    assert waiting["sent"] == 0
    release.set()
    deadline = time.time() + 3
    while time.time() < deadline and not _reminder(database, "note-desk")["sent_to"]:
        time.sleep(0.05)
    assert outbound.drain(2)
    assert _reminder(database, "note-desk")["sent_to"]
    server._worker_once(box, 2, "", now_stamp=WHEN + 1 + server._PUSH_HOLD)
    done = _reminder(database, "note-desk")
    assert done["sent"] == 1
    assert posts.count(OK) == 1
    assert posts.count(NO) == 1


def test_a_slow_push_is_still_one_send(monkeypatch, tmp_path):
    database, biz, box = _box(tmp_path)
    _subscribe(database, biz, OK)
    database.set_notice(biz, WALLET, "note-slow", WHEN, "bill")
    posts = []

    def send(_method, url, **_kwargs):
        posts.append(url)
        time.sleep(0.3)
        return _Reply(201)

    monkeypatch.setattr(outbound, "send", send)
    started = time.perf_counter()
    server._worker_once(box, 1, "", now_stamp=WHEN + 1)
    elapsed = time.perf_counter() - started
    assert elapsed < 4
    assert posts == [OK]
    assert _reminder(database, "note-slow")["sent"] == 1
    server._worker_once(box, 2, "", now_stamp=WHEN + 500)
    assert posts == [OK]


def test_a_full_queue_leaves_the_reminder_for_later(monkeypatch, tmp_path):
    database, biz, box = _box(tmp_path)
    _subscribe(database, biz, OK)
    database.set_notice(biz, WALLET, "note-full", WHEN, "bill")
    posts = []

    def send(_method, url, **_kwargs):
        posts.append(url)
        return _Reply(201)

    monkeypatch.setattr(outbound, "send", send)
    held = 0
    while outbound._slots.acquire(blocking=False):
        held += 1
    try:
        assert held == outbound._DEPTH
        server._worker_once(box, 1, "", now_stamp=WHEN + 1)
    finally:
        for _ in range(held):
            outbound._slots.release()
    waiting = _reminder(database, "note-full")
    assert waiting["sent"] == 0
    assert waiting["tries"] == 1
    assert posts == []
    server._worker_once(box, 2, "", now_stamp=WHEN + 1 + server._REMINDER_GAPS[0])
    assert posts == [OK]
    assert _reminder(database, "note-full")["sent"] == 1


def test_no_device_is_finished_without_a_retry(monkeypatch, tmp_path):
    database, biz, box = _box(tmp_path)
    posts = []

    def send(_method, url, **_kwargs):
        posts.append(url)
        return _Reply(201)

    monkeypatch.setattr(outbound, "send", send)
    database.set_ready_reminder(biz, WALLET, "kiln-2026-08-19", WHEN)
    server._worker_once(box, 1, "", now_stamp=WHEN + 1)
    done = _reminder(database, "kiln-2026-08-19")
    assert done["sent"] == 1
    assert done["tries"] == 0
    assert posts == []
    assert _fires(database) == 1
    database.set_ready_reminder(biz, WALLET, "kiln-2026-08-19", WHEN)
    server._worker_once(box, 2, "", now_stamp=WHEN + 50)
    assert posts == []
    assert _fires(database) == 1


def test_retries_stop_and_the_claim_stays(monkeypatch, tmp_path):
    database, biz, box = _box(tmp_path)
    _subscribe(database, biz, OK)
    posts = []

    def send(_method, url, **_kwargs):
        posts.append(url)
        raise outbound.OutboundError(outbound.PUBLIC)

    monkeypatch.setattr(outbound, "send", send)
    database.set_ready_reminder(biz, WALLET, "kiln-2026-08-19", WHEN)
    with database.lock:
        database.conn.execute(
            "UPDATE reminders SET tries=? WHERE bill_id=?",
            (len(server._REMINDER_GAPS), "kiln-2026-08-19"),
        )
        database.conn.commit()
    server._worker_once(box, 1, "", now_stamp=WHEN + 1)
    done = _reminder(database, "kiln-2026-08-19")
    assert done["sent"] == 1
    assert posts == [OK]
    assert _fires(database) == 1
