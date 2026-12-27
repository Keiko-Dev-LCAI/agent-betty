"""Demo terms are on the page. A swept company takes its sample-biller notes with it."""

import time
import uuid
from pathlib import Path

from eth_account import Account

from tests.test_api import _fresh, _sign_in

ROOT = Path(__file__).resolve().parents[1]
VERSION = "2026-12-26-a"
OLD = "2026-12-23-a"
TICKS = (
    "This is a demo. The money is pretend, and Betty makes no real payment for me.",
    "I won't enter real passwords, bank or card details, tax numbers, or private details about a real person or business.",
    "The demo is provided as is, with no warranty. I use it at my own risk, and its authors are not liable for loss from using it, as far as the law allows.",
    "I've read the demo terms and the MIT License.",
)
STAMP = "The receipt stamp is practice here. Nothing is written to Lightchain and nothing is paid."


def _function(text, name):
    marker = f"function {name}("
    start = text.index(marker)
    return text[start:text.index("\nfunction ", start + 1)]


def _post(client, headers, version, count):
    return client.post("/api/terms", headers=headers, json={"version": version, "accepted": [True] * count})


def test_a_demo_accepts_four_boxes_and_refuses_the_old_notice(monkeypatch, tmp_path):
    demo = _fresh(monkeypatch, tmp_path / "demo", mode="demo", owner="")
    _who, headers = _sign_in(demo, Account.create())
    old = _post(demo, headers, OLD, 4)
    assert old.status_code == 400
    assert old.json()["detail"] == "This notice changed. Read it again."
    nine = _post(demo, headers, VERSION, 9)
    assert nine.status_code == 400
    assert nine.json()["detail"] == "Tick every box to continue."
    four = _post(demo, headers, VERSION, 4)
    assert four.status_code == 200, four.text
    assert four.json()["terms_version"] == VERSION


def test_a_self_hosted_copy_still_wants_nine_boxes(monkeypatch, tmp_path):
    hosted = _fresh(monkeypatch, tmp_path / "hosted", mode="self-hosted")
    _who, headers = _sign_in(hosted)
    four = _post(hosted, headers, VERSION, 4)
    assert four.status_code == 400
    assert four.json()["detail"] == "Tick every box to continue."
    nine = _post(hosted, headers, VERSION, 9)
    assert nine.status_code == 200, nine.text
    assert nine.json()["terms_version"] == VERSION


def test_the_demo_page_states_the_four_boxes_and_the_self_hosted_page_stays():
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    demo = _function(view, "demoTerms")
    hosted = _function(view, "terms")
    for line in TICKS:
        assert line in demo
        assert line not in hosted
    # The sentence is one shared line. The demo page prints that line.
    wallet = (ROOT / "static/js/walletmoney.js").read_text(encoding="utf-8")
    policy = (ROOT / "demopolicy.py").read_text(encoding="utf-8")
    assert "${esc(DEMO_STAMP_LINE)}" in demo
    assert STAMP not in hosted
    assert "DEMO_STAMP_LINE" not in hosted
    assert f'DEMO_STAMP_LINE = "{STAMP}";' in wallet
    assert f'DEMO_STAMP = "{STAMP}"' in policy
    assert "not a bank, a payment service" in demo
    assert "Do not use it to run a business." in demo
    assert "Betty never asks for a recovery phrase." in demo
    assert "A new, empty wallet is a good choice." in demo
    assert "The AI is real." in demo
    assert "runs on Lightchain and can be wrong." in demo
    assert "Text you type for the AI is sent to it." in demo
    assert "nobody uses for 7 days is deleted" in demo
    assert "not keeping a server backup" in demo
    assert "daily backup for 6 days" in demo
    assert "weekly one for 27 days" in demo
    assert "monthly one for 89 days" in demo
    assert "The demo can change, reset, or stop at any time." in demo
    assert "lawyer" not in demo.lower()
    assert "I am 18 or older." in hosted
    assert "authorized to bind this business" in hosted
    notice = (ROOT / "static/notice.html").read_text(encoding="utf-8")
    kept = (ROOT / "NOTICE.md").read_text(encoding="utf-8")
    assert TICKS[0] not in notice
    assert TICKS[0] not in kept
    assert f"Version {VERSION}." in kept
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    server = (ROOT / "server.py").read_text(encoding="utf-8")
    assert f'version: "{VERSION}"' in app
    assert f'TERMS_VERSION = "{VERSION}"' in server
    assert OLD not in app
    assert "termsCount" in app
    assert "need = 4 if demopolicy.is_demo(box.mode) else 9" in server


def test_a_sweep_drops_the_company_file_the_agent_invoice_and_the_sample_notes(monkeypatch, tmp_path):
    monkeypatch.setenv("SAMPLE_STATE_PATH", str(tmp_path / "sample-state.json"))
    import sample_biller.site as site
    from db import DB

    site.drop_memory()
    database = DB(tmp_path / "desk.db")
    gone = database.create_business("demo", 0, "{}", {})
    stay = database.create_business("demo", 0, "{}", {})
    hosted = database.create_business("self-hosted", 0, "{}", {})
    old = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 8 * 86400))
    database.conn.execute("UPDATE businesses SET last_use=? WHERE id=?", (old, gone))
    database.conn.execute("UPDATE businesses SET last_use=? WHERE id=?", (old, hosted))
    database.conn.execute(
        """INSERT INTO records(business_id, id, kind, iv, ciphertext, created_at, updated_at)
           VALUES(?,?,?,?,?,?,?)""",
        (gone, "file-1", "file", "iviviviviviviviv", "Y2lwaGVy", old, old),
    )
    database.conn.execute(
        """INSERT INTO agent_bills(
             id, business_id, partner_id, vendor_id, invoice_number, amount_cents, kind, status, created_at, payable)
           VALUES(?,?,?,?,?,?,?,?,?,0)""",
        ("bill-1", gone, "partner-1", "vendor-1", "P-1", 100, "site", "filed", old),
    )
    today = time.strftime("%Y-%m-%d", time.gmtime())
    database.conn.execute("INSERT INTO demo_pay_runs(day, wallet, n) VALUES(?,?,?)", (today, "cap-row", 2))
    database.conn.commit()
    site.AUTOPAY[gone] = True
    site.PAID[gone] = {"bill-1": {"ok": True}}
    site.SEED_DAYS[gone] = "2026-12-20"
    site.AUTOPAY[stay] = True
    site.SEED_DAYS[stay] = "2026-12-21"
    site.SEED_DAYS[hosted] = "2026-12-18"
    site._STATE_LOADED = True
    with site._LOCK:
        site._save_state_locked()
    assert database.sweep_demo(7) == 1
    assert database.business(gone) is None
    assert database.business(stay) is not None
    assert database.business(hosted) is not None
    assert database.conn.execute("SELECT COUNT(*) AS n FROM records WHERE business_id=?", (gone,)).fetchone()["n"] == 0
    assert database.conn.execute("SELECT COUNT(*) AS n FROM agent_bills WHERE business_id=?", (gone,)).fetchone()["n"] == 0
    assert database.conn.execute("SELECT n FROM demo_pay_runs WHERE day=? AND wallet=?", (today, "cap-row")).fetchone()["n"] == 2
    site.drop_memory()
    site.reset_bills(uuid.uuid4().hex)
    assert gone not in site.AUTOPAY
    assert gone not in site.PAID
    assert gone not in site.SEED_DAYS
    assert site.AUTOPAY[stay] is True
    assert site.SEED_DAYS[stay] == "2026-12-21"
    assert site.SEED_DAYS[hosted] == "2026-12-18"
    kept = uuid.uuid4().hex
    site.AUTOPAY[kept] = True
    site.PAID[kept] = {"bill-2": {"ok": True}}
    site.SEED_DAYS[kept] = "2026-12-19"
    site.reset_bills(kept)
    assert kept not in site.AUTOPAY
    assert kept not in site.PAID
    assert site.SEED_DAYS[kept] == "2026-12-19"
