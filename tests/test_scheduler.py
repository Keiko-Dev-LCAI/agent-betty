"""One leader fires jobs. A second money key does not push again."""

from __future__ import annotations

import hashlib
import sqlite3
import threading
import time
from types import SimpleNamespace

from db import DB
import scheduler


def test_a_fresh_leader_blocks_the_other_process(tmp_path):
    path = tmp_path / "north desk" / "betty.db"
    path.parent.mkdir()
    assert scheduler.claim_leader(path, "leader-a", 1_700_000_000.0) is True
    assert scheduler.claim_leader(path, "leader-b", 1_700_000_010.0) is False
    shown = scheduler.leader_public(path, 1_700_000_020.0)
    assert shown == {"one": True, "id": "leader-a"}
    assert scheduler.claim_leader(path, "leader-b", 1_700_000_000.0 + scheduler.STALE + 1) is True
    assert scheduler.leader_public(path, 1_700_000_000.0 + scheduler.STALE + 5)["id"] == "leader-b"


def test_the_same_money_key_fires_once(tmp_path):
    path = tmp_path / "fires.db"
    DB(path)
    assert scheduler.claim_money(path, "biz-kiln", "kiln-2026-08-19", "2026-08-19", "autopay", 10.0) is True
    assert scheduler.claim_money(path, "biz-kiln", "kiln-2026-08-19", "2026-08-19", "autopay", 40.0) is False
    assert scheduler.claim_money(path, "biz-kiln", "kiln-2026-08-19", "2026-09-02", "autopay", 40.0) is True


def test_the_stored_job_names_a_module_function(tmp_path):
    path = tmp_path / "stored.db"
    DB(path)
    fired = []
    sched = scheduler.build(path, lambda: fired.append("tick"))
    scheduler.add_self_checks(
        sched,
        lambda: fired.append("night"),
        lambda name: fired.append(name),
        ["America/New_York"],
    )
    try:
        sched.start(paused=True)
        assert sched.get_job("betty-tick").func is scheduler._call_tick
        assert sched.get_job("betty-self-utc").func is scheduler._call_nightly
        zone_job = next(job for job in sched.get_jobs() if str(job.id).startswith("betty-self-") and job.id != "betty-self-utc")
        assert zone_job.func is scheduler._call_zone
        assert zone_job.args == ("America/New_York",)
    finally:
        if sched.running:
            sched.shutdown(wait=False)


def test_the_job_coalesces_and_uses_the_database(tmp_path):
    path = tmp_path / "jobs.db"
    DB(path)
    fired = []
    sched = scheduler.build(path, lambda: fired.append("tick"))
    try:
        job = sched.get_job("betty-tick")
        assert job.coalesce is True
        assert job.misfire_grace_time == scheduler.GRACE
        assert sched._jobstores["default"].__class__.__name__ == "SQLAlchemyJobStore"
    finally:
        if sched.running:
            sched.shutdown(wait=False)


def test_a_second_ready_fire_does_not_push(monkeypatch, tmp_path):
    import server

    database = DB(tmp_path / "ready.db")
    biz = database.create_business("hosted", 10000, "{}", {})
    pushed = []
    monkeypatch.setattr(server, "_push", lambda *_args, **_kw: pushed.append("sent"))
    box = SimpleNamespace(
        db=database,
        confirm_wait=300,
        sample_host="",
        mode="hosted",
        sample_reset=False,
    )
    database.set_ready_reminder(biz, "kiln-desk", "kiln-2026-08-19", 1_700_000_000.0)
    server._worker_once(box, 1, "", now_stamp=1_700_000_100.0)
    database.set_ready_reminder(biz, "kiln-desk", "kiln-2026-08-19", 1_700_000_000.0)
    server._worker_once(box, 2, "", now_stamp=1_700_000_200.0)
    assert pushed == ["sent"]


def test_health_names_one_leader(monkeypatch, tmp_path):
    from tests.test_api import _fresh

    client = _fresh(monkeypatch, tmp_path)
    health = client.get("/api/health").json()
    assert health["leader"] == {"one": False, "id": ""}
    path = client.app.state.box.db.path
    assert scheduler.claim_leader(path, "leader-c", 1_900_000_000.0) is True
    again = client.get("/api/health").json()
    assert again["leader"]["one"] is True
    assert again["leader"]["id"] == "leader-c"


def test_a_locked_database_does_not_stop_the_worker(monkeypatch, tmp_path):
    path = tmp_path / "locked.db"
    locker = sqlite3.connect(path)
    locker.execute("BEGIN IMMEDIATE")
    errors = {"n": 0}
    unlocked = threading.Event()
    released = threading.Event()
    real_claim = scheduler.claim_leader

    def claim(db_path, holder, now, stale=scheduler.STALE):
        try:
            return real_claim(db_path, holder, now, stale)
        except sqlite3.OperationalError:
            errors["n"] += 1
            if errors["n"] == 1:
                unlocked.set()
            raise

    naps = {"n": 0}

    def nap(_seconds):
        naps["n"] += 1
        if naps["n"] == 1:
            assert released.wait(5)
            return
        raise SystemExit

    def run():
        try:
            scheduler.serve(path, lambda: None)
        except SystemExit:
            return

    monkeypatch.setattr(scheduler, "claim_leader", claim)
    monkeypatch.setattr(scheduler.time, "sleep", nap)
    thread = threading.Thread(target=run, name="betty-serve-test", daemon=True)
    thread.start()
    assert unlocked.wait(5)
    locker.rollback()
    locker.close()
    released.set()
    thread.join(5)
    assert errors["n"] >= 1
    assert naps["n"] >= 2
    assert thread.is_alive() is False
    assert scheduler.leader_public(path, time.time())["one"] is True


def test_a_second_tick_waits_and_then_runs():
    order = []
    gate = threading.Event()

    def first():
        order.append("first")
        gate.wait(3)

    def second():
        order.append("second")

    one = threading.Thread(target=lambda: scheduler.run_bounded(first, 3))
    one.start()
    for _ in range(50):
        if order:
            break
        time.sleep(0.01)
    assert order == ["first"]
    two = threading.Thread(target=lambda: scheduler.run_bounded(second, 3))
    two.start()
    time.sleep(0.05)
    assert order == ["first"]
    gate.set()
    one.join(3)
    two.join(3)
    assert order == ["first", "second"]
    assert one.is_alive() is False
    assert two.is_alive() is False


def test_a_new_company_zone_is_checked_without_a_restart(monkeypatch, tmp_path):
    path = tmp_path / "zones.db"
    DB(path)
    zones = {"names": []}
    beats = {"n": 0}

    def beat(_path, _holder, _now):
        beats["n"] += 1
        if beats["n"] > 2:
            raise SystemExit
        return True

    def nap(_seconds):
        if beats["n"] == 1:
            zones["names"] = ["Australia/Sydney"]

    def run():
        try:
            scheduler.serve(path, lambda: None, lambda: None, lambda _zone: None, lambda: list(zones["names"]))
        except SystemExit:
            return

    monkeypatch.setattr(scheduler, "beat", beat)
    monkeypatch.setattr(scheduler.time, "sleep", nap)
    thread = threading.Thread(target=run, name="betty-zone-test", daemon=True)
    thread.start()
    thread.join(5)
    assert thread.is_alive() is False
    label = hashlib.sha256(b"Australia/Sydney").hexdigest()[:12]
    sched = scheduler.build(path, lambda: None)
    try:
        sched.start(paused=True)
        ids = {job.id for job in sched.get_jobs()}
    finally:
        if sched.running:
            sched.shutdown(wait=False)
    assert "betty-self-utc" in ids
    assert f"betty-self-{label}" in ids


def test_a_failed_push_is_sent_later_and_a_new_due_date_is_reminded(monkeypatch, tmp_path):
    import server

    database = DB(tmp_path / "push.db")
    biz = database.create_business("hosted", 10000, "{}", {})
    calls = {"n": 0}

    def push(*_args, **_kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("push down")

    monkeypatch.setattr(server, "_push", push)
    box = SimpleNamespace(
        db=database,
        confirm_wait=300,
        sample_host="",
        mode="hosted",
        sample_reset=False,
    )
    database.set_ready_reminder(biz, "kiln-desk", "kiln-2026-08-19", 1_700_000_000.0)
    server._worker_once(box, 1, "", now_stamp=1_700_000_100.0)
    waiting = database.conn.execute("SELECT sent FROM reminders WHERE bill_id=?", ("kiln-2026-08-19",)).fetchall()
    assert [row["sent"] for row in waiting] == [0]
    assert calls["n"] == 1
    server._worker_once(box, 2, "", now_stamp=1_700_000_200.0)
    sent = database.conn.execute("SELECT sent FROM reminders WHERE bill_id=?", ("kiln-2026-08-19",)).fetchall()
    assert [row["sent"] for row in sent] == [1]
    assert calls["n"] == 2
    database.set_ready_reminder(biz, "kiln-desk", "kiln-2026-08-19", 1_700_000_000.0)
    server._worker_once(box, 3, "", now_stamp=1_700_000_300.0)
    assert calls["n"] == 2
    database.set_ready_reminder(biz, "kiln-desk", "kiln-2026-09-02", 1_700_000_400.0)
    server._worker_once(box, 4, "", now_stamp=1_700_000_500.0)
    assert calls["n"] == 3
    database.set_ready_reminder(biz, "kiln-desk", "kiln-2026-09-02", 1_700_000_400.0)
    server._worker_once(box, 5, "", now_stamp=1_700_000_600.0)
    assert calls["n"] == 3


def test_health_says_when_the_worker_has_not_ticked(monkeypatch, tmp_path):
    from tests.test_api import _fresh

    client = _fresh(monkeypatch, tmp_path)
    health = client.get("/api/health").json()
    assert health["worker"] == {"ok": False, "note": "The worker has not ticked yet."}
    path = client.app.state.box.db.path
    scheduler.note_tick(path, time.time())
    assert client.get("/api/health").json()["worker"] == {"ok": True, "note": ""}
    scheduler.note_tick(path, time.time() - scheduler.QUIET - 90)
    quiet = client.get("/api/health").json()["worker"]
    assert quiet["ok"] is False
    assert quiet["note"] == "The worker has not ticked for 6 minutes."
