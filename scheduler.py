"""One scheduler for the whole app.

The job store and the leader lock use the existing database file.
A second process does not fire jobs while the leader's heartbeat is fresh.
A missed interval catches up once: coalesce is on, and the grace window is 14 days.
"""

from __future__ import annotations

import logging
import sqlite3
import threading
import time
from pathlib import Path

STALE = 90
INTERVAL = 30
GRACE = 14 * 24 * 3600
TICK_LIMIT = 20
QUIET = 5 * 60
_BUSY = threading.Lock()


def _connect(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path), timeout=5, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


def _ensure(conn: sqlite3.Connection) -> None:
    conn.execute(
        """CREATE TABLE IF NOT EXISTS scheduler_leader (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            holder TEXT NOT NULL,
            beat REAL NOT NULL
        )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS money_fires (
            business_id TEXT NOT NULL,
            bill_id TEXT NOT NULL,
            due_date TEXT NOT NULL,
            kind TEXT NOT NULL,
            fired_at REAL NOT NULL,
            PRIMARY KEY (business_id, bill_id, due_date, kind)
        )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS scheduler_tick (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            beat REAL NOT NULL
        )"""
    )


def claim_leader(path, holder: str, now: float, stale: float = STALE) -> bool:
    """Take the single leader row, or refresh it when this holder already has it."""
    name = str(holder or "")
    if not name or len(name) > 40:
        return False
    conn = _connect(Path(path))
    try:
        conn.execute("BEGIN IMMEDIATE")
        _ensure(conn)
        updated = conn.execute(
            """UPDATE scheduler_leader SET holder=?, beat=?
               WHERE id=1 AND (holder=? OR ? - beat > ?)""",
            (name, float(now), name, float(now), float(stale)),
        )
        if updated.rowcount:
            conn.execute("COMMIT")
            return True
        conn.execute(
            """INSERT INTO scheduler_leader(id, holder, beat)
               SELECT 1, ?, ?
               WHERE NOT EXISTS (SELECT 1 FROM scheduler_leader WHERE id=1)""",
            (name, float(now)),
        )
        row = conn.execute("SELECT holder FROM scheduler_leader WHERE id=1").fetchone()
        conn.execute("COMMIT")
        return bool(row and row["holder"] == name)
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        raise
    finally:
        conn.close()


def beat(path, holder: str, now: float) -> bool:
    """Refresh the heartbeat. False when this process is no longer the leader."""
    conn = _connect(Path(path))
    try:
        conn.execute("BEGIN IMMEDIATE")
        _ensure(conn)
        updated = conn.execute(
            "UPDATE scheduler_leader SET beat=? WHERE id=1 AND holder=?",
            (float(now), str(holder or "")),
        )
        conn.execute("COMMIT")
        return updated.rowcount == 1
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        raise
    finally:
        conn.close()


def leader_public(path, now: float | None = None) -> dict:
    """What admin health shows. The id is the leader label, never a wallet."""
    moment = time.time() if now is None else float(now)
    conn = _connect(Path(path))
    try:
        conn.execute("BEGIN IMMEDIATE")
        _ensure(conn)
        row = conn.execute("SELECT holder, beat FROM scheduler_leader WHERE id=1").fetchone()
        conn.execute("COMMIT")
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        raise
    finally:
        conn.close()
    if row is None or moment - float(row["beat"]) > STALE:
        return {"one": False, "id": ""}
    return {"one": True, "id": str(row["holder"])[:8]}


def claim_money(path, business_id: str, bill_id: str, due: str, kind: str, now: float) -> bool:
    """Write the unique money key before the fire. A second write does nothing."""
    business = str(business_id or "")[:80]
    bill = str(bill_id or "")[:80]
    day = str(due or "")[:10]
    name = str(kind or "")[:40]
    if not business or not name:
        return False
    conn = _connect(Path(path))
    try:
        conn.execute("BEGIN IMMEDIATE")
        _ensure(conn)
        inserted = conn.execute(
            """INSERT INTO money_fires(business_id, bill_id, due_date, kind, fired_at)
               VALUES(?,?,?,?,?)
               ON CONFLICT(business_id, bill_id, due_date, kind) DO NOTHING""",
            (business, bill, day, name, float(now)),
        )
        conn.execute("COMMIT")
        return inserted.rowcount == 1
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        raise
    finally:
        conn.close()


def release_money(path, business_id: str, bill_id: str, due: str, kind: str) -> None:
    """Drop a claim when the message did not go out. A sent claim stays, so the payment stays once."""
    business = str(business_id or "")[:80]
    bill = str(bill_id or "")[:80]
    day = str(due or "")[:10]
    name = str(kind or "")[:40]
    if not business or not name:
        return
    conn = _connect(Path(path))
    try:
        conn.execute("BEGIN IMMEDIATE")
        _ensure(conn)
        conn.execute(
            """DELETE FROM money_fires
               WHERE business_id=? AND bill_id=? AND due_date=? AND kind=?""",
            (business, bill, day, name),
        )
        conn.execute("COMMIT")
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        raise
    finally:
        conn.close()


def note_tick(path, now: float) -> None:
    """Remember a finished tick so health can say when the worker went quiet."""
    conn = _connect(Path(path))
    try:
        conn.execute("BEGIN IMMEDIATE")
        _ensure(conn)
        conn.execute(
            """INSERT INTO scheduler_tick(id, beat) VALUES(1, ?)
               ON CONFLICT(id) DO UPDATE SET beat=excluded.beat""",
            (float(now),),
        )
        conn.execute("COMMIT")
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        raise
    finally:
        conn.close()


def worker_public(path, now: float | None = None) -> dict:
    """What admin health shows when the worker has not ticked for some minutes."""
    moment = time.time() if now is None else float(now)
    conn = _connect(Path(path))
    try:
        conn.execute("BEGIN IMMEDIATE")
        _ensure(conn)
        row = conn.execute("SELECT beat FROM scheduler_tick WHERE id=1").fetchone()
        conn.execute("COMMIT")
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        raise
    finally:
        conn.close()
    if row is None:
        return {"ok": False, "note": "The worker has not ticked yet."}
    age = moment - float(row["beat"])
    if age <= QUIET:
        return {"ok": True, "note": ""}
    minutes = max(1, int(age // 60))
    return {"ok": False, "note": f"The worker has not ticked for {minutes} minutes."}


def run_bounded(fn, seconds: float = TICK_LIMIT) -> None:
    """Run one tick off the scheduler thread. Wait when another tick is already running."""
    _BUSY.acquire()

    def work():
        try:
            fn()
        finally:
            _BUSY.release()

    threading.Thread(target=work, name="betty-tick", daemon=True).start()
    time.sleep(0)  # let the worker take the lock before a tight test observes it
    deadline = time.time() + float(seconds)
    while _BUSY.locked() and time.time() < deadline:
        time.sleep(0.01)


# The SQLAlchemy job store pickles a module function. A lambda cannot be stored.
_TICK = None
_NIGHTLY = None
_ZONE = None


def _call_tick() -> None:
    fn = _TICK
    if fn is not None:
        run_bounded(fn, TICK_LIMIT)


def _call_nightly() -> None:
    fn = _NIGHTLY
    if fn is not None:
        run_bounded(fn, TICK_LIMIT)


def _call_zone(name: str) -> None:
    fn = _ZONE
    if fn is not None:
        run_bounded(lambda: fn(name), TICK_LIMIT)


def build(path, tick):
    """The one interval job, stored in the existing database."""
    global _TICK
    from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
    from apscheduler.schedulers.background import BackgroundScheduler
    from sqlalchemy.engine.url import URL

    _TICK = tick
    url = URL.create("sqlite", database=str(Path(path)))
    sched = BackgroundScheduler(
        jobstores={"default": SQLAlchemyJobStore(url=url)},
        job_defaults={"coalesce": True, "misfire_grace_time": GRACE, "max_instances": 1},
    )
    sched.add_job(
        _call_tick,
        "interval",
        seconds=INTERVAL,
        id="betty-tick",
        replace_existing=True,
        coalesce=True,
        misfire_grace_time=GRACE,
        max_instances=1,
    )
    return sched


def add_self_checks(sched, nightly, zone_job, zones) -> None:
    """One UTC job, plus one local-night job for each business zone."""
    global _NIGHTLY, _ZONE
    import hashlib

    _NIGHTLY = nightly
    _ZONE = zone_job
    sched.add_job(
        _call_nightly,
        "cron",
        hour=3,
        minute=17,
        timezone="UTC",
        id="betty-self-utc",
        replace_existing=True,
        coalesce=True,
        misfire_grace_time=GRACE,
        max_instances=1,
    )
    seen = []
    wanted = {"betty-self-utc"}
    for raw in zones or []:
        name = str(raw or "").strip()
        if not name or name in seen:
            continue
        seen.append(name)
        label = hashlib.sha256(name.encode("utf-8")).hexdigest()[:12]
        job_id = f"betty-self-{label}"
        wanted.add(job_id)
        sched.add_job(
            _call_zone,
            "cron",
            args=[name],
            hour=3,
            minute=17,
            timezone=name,
            id=job_id,
            replace_existing=True,
            coalesce=True,
            misfire_grace_time=GRACE,
            max_instances=1,
        )
    try:
        current = list(sched.get_jobs())
    except Exception:
        current = []
    for job in current:
        job_id = str(job.id)
        if job_id.startswith("betty-self-") and job_id not in wanted:
            sched.remove_job(job_id)


def _zone_names(zones) -> tuple:
    raw = zones() if callable(zones) else zones
    names = []
    for item in raw or []:
        name = str(item or "").strip()
        if name and name not in names:
            names.append(name)
    return tuple(names)


def serve(path, tick, nightly=None, zone_job=None, zones=()) -> None:
    """Stay leader. A locked database is retried. Zone jobs follow companies that sign up later."""
    import secrets

    holder = secrets.token_hex(8)
    while True:
        sched = None
        try:
            if not claim_leader(path, holder, time.time()):
                time.sleep(15)
                continue
            sched = build(path, tick)
            sched.start()
            seen = None
            while beat(path, holder, time.time()):
                if nightly is not None and zone_job is not None:
                    names = _zone_names(zones)
                    if names != seen:
                        add_self_checks(sched, nightly, zone_job, names)
                        seen = names
                time.sleep(15)
        except Exception:
            logging.getLogger("scheduler").exception("scheduler step failed")
            time.sleep(15)
        finally:
            if sched is not None:
                try:
                    if sched.running:
                        sched.shutdown(wait=False)
                except Exception:
                    logging.getLogger("scheduler").exception("scheduler stop failed")
