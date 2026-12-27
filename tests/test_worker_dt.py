"""One bad company does not stop the tick. A job wait does not poll the database."""

import logging
import threading
import time
from types import SimpleNamespace

import ai_jobs
from db import DB

BOUND = 40


def test_bad_rules_are_logged_once_and_the_other_reminder_arrives(monkeypatch, caplog, tmp_path):
    import server

    database = DB(tmp_path / "desk.db")
    bad = database.create_business("hosted", 10000, "[]", {})
    good = database.create_business("hosted", 10000, "{}", {})
    base = 1_800_000_000.0
    database.set_ready_reminder(good, "reef-desk", "note-min-1", base + 60)
    pushed = []

    def record(box, business_id, wallet, body, kind):
        pushed.append({"business_id": business_id, "wallet": wallet, "kind": kind})

    monkeypatch.setattr(server, "_push", record)
    box = SimpleNamespace(
        db=database,
        confirm_wait=300,
        sample_host="",
        mode="hosted",
        sample_reset=False,
    )
    with caplog.at_level(logging.ERROR, logger="server"):
        server._worker_once(box, 1, "", now_stamp=base + 60)
    failed = [record.getMessage() for record in caplog.records if record.name == "server" and record.getMessage().startswith("worker step failed")]
    assert failed == ["worker step failed: rules"]
    sent = database.conn.execute(
        "SELECT wallet, sent FROM reminders WHERE business_id=?",
        (good,),
    ).fetchall()
    assert [(row["wallet"], row["sent"]) for row in sent] == [("reef-desk", 1)]
    assert pushed == [{"business_id": good, "wallet": "reef-desk", "kind": "reminder"}]
    assert bad != good


def test_job_waits_block_on_an_event_and_stay_under_the_lock_bound(caplog, tmp_path):
    caplog.set_level(logging.INFO, logger="ai_jobs")
    database = DB(tmp_path / "jobs.db")
    business = database.create_business("hosted", 10000, "{}", {})
    gate = threading.Event()

    def work():
        if not gate.wait(3):
            return {"ok": False, "text": "The AI job did not finish."}
        time.sleep(0.45)
        return {"ok": True, "text": "ready"}

    class CountingLock:
        def __init__(self, inner):
            self.inner = inner
            self.n = 0
            self.gate = threading.Lock()

        def __enter__(self):
            with self.gate:
                self.n += 1
            return self.inner.__enter__()

        def __exit__(self, exc_type, exc, tb):
            return self.inner.__exit__(exc_type, exc, tb)

        def count(self):
            with self.gate:
                return self.n

    counted = CountingLock(database.lock)
    database.lock = counted
    asks = [ai_jobs.start(database, business, "ask", work) for _ in range(5)]
    found = []

    def one_run():
        job = ai_jobs.start(database, business, "run", work)
        found.append(ai_jobs.wait(database, business, job, timeout=5))

    threads = [threading.Thread(target=one_run) for _ in range(2)]
    for thread in threads:
        thread.start()
    time.sleep(0.25)
    before = counted.count()
    moment = time.monotonic()
    gate.set()
    time.sleep(0.3)
    elapsed = time.monotonic() - moment
    rate = (counted.count() - before) / elapsed
    assert rate < BOUND, rate
    for thread in threads:
        thread.join(5)
    for job in asks:
        found.append(ai_jobs.wait(database, business, job, timeout=5))
    assert len(found) == 7
    assert all(row["status"] == "done" for row in found)
    lines = [record.getMessage() for record in caplog.records if record.name == "ai_jobs" and record.getMessage().startswith("job wait database reads")]
    assert lines
    assert all(line in {"job wait database reads 1", "job wait database reads 2"} for line in lines)
    wait_src = (ai_jobs.__file__)
    text = open(wait_src, encoding="utf-8").read().split("def wait", 1)[1].split("def _release_quota", 1)[0]
    assert "time.sleep" not in text
