"""One database connection serves everybody. Each use of it waits for its turn."""

import threading
import time

import db as db_module
import paperstore


def _together(jobs, seconds=4.0):
    faults = []
    end = time.time() + seconds
    gate = threading.Barrier(len(jobs))

    def work(job):
        gate.wait()
        while time.time() < end and not faults:
            try:
                job()
            except Exception as exc:  # any fault here is a failed request for a person
                faults.append(f"{type(exc).__name__}: {exc}")

    threads = [threading.Thread(target=work, args=(job,)) for job in jobs]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return faults


def test_people_who_start_at_the_same_instant_all_get_an_answer(tmp_path):
    base = db_module.DB(str(tmp_path / "turns.db"))
    names = [f"company-{n}" for n in range(6)]
    reads = []
    for name in names:
        reads.append(lambda who=name: base.site_checks(who, "v-dairy"))
        reads.append(lambda who=name: paperstore.w9_vendor_ids(base, who))
        reads.append(lambda who=name: base.practice_post_list(who))
        reads.append(lambda who=name: base.practice_post(who, "none"))
    writes = [lambda: base.save_nonce(f"n{time.time_ns()}", "0x0", "m", time.time() + 60)]
    try:
        assert _together(reads + writes * 2) == []
    finally:
        base.close()
