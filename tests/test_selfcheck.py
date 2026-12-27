"""The nightly check names a clock gap and a daylight-saving day. It does not sync."""

from datetime import date, datetime, timedelta, timezone
from email.utils import format_datetime

from db import DB
import selfcheck


def _stamp(moment: datetime) -> str:
    return format_datetime(moment, usegmt=True)


def test_a_small_gap_passes_and_a_minute_does_not():
    now = datetime(2026, 8, 19, 15, 0, tzinfo=timezone.utc)
    close = selfcheck.judge(now, [_stamp(now + timedelta(seconds=12)), _stamp(now - timedelta(seconds=8))])
    assert close["ok"] is True
    assert close["note"] == "ok sync off"
    far = selfcheck.judge(now, [_stamp(now + timedelta(seconds=12)), _stamp(now + timedelta(seconds=95))])
    assert far["ok"] is False
    assert far["note"] == "clock sync off"
    assert selfcheck.clock_gap(now, [_stamp(now), ""]) is None


def test_auckland_has_a_change_and_tokyo_does_not():
    assert "2026-04-05" in selfcheck.dst_changes("Pacific/Auckland", date(2026, 4, 1), 14)
    assert selfcheck.dst_changes("Asia/Tokyo", date(2026, 4, 1), 14) == []


def test_the_saved_line_is_what_health_shows(tmp_path):
    path = tmp_path / "checks.db"
    DB(path)
    assert selfcheck.last_public(path) == {"ran": False, "ok": False, "at": "", "note": ""}
    selfcheck.save_result(path, "2026-08-19T15:00:00+00:00", True, "ok sync off")
    assert selfcheck.last_public(path) == {
        "ran": True,
        "ok": True,
        "at": "2026-08-19T15:00:00+00:00",
        "note": "ok sync off",
    }


def test_utc_and_zone_jobs_coalesce(tmp_path):
    import scheduler

    path = tmp_path / "jobs.db"
    DB(path)
    sched = scheduler.build(path, lambda: None)
    try:
        scheduler.add_self_checks(sched, lambda: None, lambda _zone: None, ["Asia/Tokyo"])
        utc = sched.get_job("betty-self-utc")
        assert utc.coalesce is True
        assert utc.misfire_grace_time == scheduler.GRACE
        zone_jobs = [job for job in sched.get_jobs() if job.id.startswith("betty-self-") and job.id != "betty-self-utc"]
        assert len(zone_jobs) == 1
        assert zone_jobs[0].coalesce is True
    finally:
        if sched.running:
            sched.shutdown(wait=False)


def test_a_zone_night_writes_one_activity_line(tmp_path):
    import server

    database = DB(tmp_path / "zone.db")
    biz = database.create_business("hosted", 10000, "{}", {})
    database.update_business(biz, briefing_tz="Asia/Tokyo")
    box = type("Box", (), {"db": database, "mode": "hosted"})()
    server._nightly_zone(box, "Asia/Tokyo")
    rows = database.conn.execute(
        "SELECT action, target FROM activity WHERE business_id=?",
        (biz,),
    ).fetchall()
    assert len(rows) == 1
    assert rows[0]["action"] == "self_check"
    assert str(rows[0]["target"]).startswith("dst ")
    assert "sync off" in rows[0]["target"]
