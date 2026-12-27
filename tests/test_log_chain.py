"""The browser and the server read one log the same way, in both forms, and both see a change."""

import copy
import json
import subprocess
from pathlib import Path

import chainlog
from db import DB

ROOT = Path(__file__).resolve().parents[1]
WALLET = "0x" + "Ab" * 20


def _browser(cases: list) -> list:
    done = subprocess.run(
        ["node", "tests/log-chain.mjs"], cwd=ROOT, input=json.dumps(cases), capture_output=True, text=True, timeout=60, check=False,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _first_form(rows: int) -> list:
    made, prev = [], chainlog.GENESIS
    for at in range(rows):
        digest = chainlog.entry_hash(prev, f"2026-12-0{at + 1}T10:00:00Z", WALLET, "old", f"b-{at}", "ct", "3" if at else "")
        made.append({
            "ts": f"2026-12-0{at + 1}T10:00:00Z", "wallet": WALLET.lower(), "action": "old", "target": f"b-{at}",
            "details_iv": "", "details_ct": "ct", "rev": "3" if at else "", "promise": "", "prev_hash": prev, "entry_hash": digest,
        })
        prev = digest
    return made


def test_browser_and_server_agree_on_the_log(tmp_path):
    database = DB(tmp_path / "log.db")
    database.append_activity("biz", WALLET, "sign_in", "a", "", "")
    database.append_activity("biz", WALLET, "bill_paid", "b-1", "iv", "ct+/=", "4", "I promise to pay \"Café\" \u2028 \n on\ttime \\ 雪")
    database.append_activity("biz", WALLET, "note", "x\ny", "iv", "ct", "", "")
    rows = [dict(row) for row in database.conn.execute("SELECT * FROM activity ORDER BY id")]
    assert len(rows) == 3
    good = [rows, _first_form(3), []]
    bad = []
    for field, value in (("promise", "less"), ("target", "b-2"), ("details_ct", "other"), ("details_iv", "zz"), ("ts", "2020"), ("rev", "9"), ("entry_hash", "")):
        changed = copy.deepcopy(rows)
        changed[1][field] = value
        bad.append(changed)
    bad.append([rows[0], rows[2]])
    bad.append(rows[1:])
    for case in good:
        assert chainlog.verify_chain(case) is True
    for case in bad:
        assert chainlog.verify_chain(case) is False
    assert _browser(good) == [True] * len(good)
    assert _browser(bad) == [False] * len(bad)
