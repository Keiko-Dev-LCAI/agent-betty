"""Bill terms are a vault digest. The server does not keep the pay words."""

import json
import subprocess
from pathlib import Path

from db import DB
from payrun import promise_text, seal_terms
from plainseen import BILL_TERMS_COLUMNS, render_plaintext
from termsdigest import invoice_key, terms_digest
from tests.termseal import VAULT, attach, digest
from tests.test_api import _agree_and_pin, _fresh, _sign_in

ROOT = Path(__file__).resolve().parents[1]
PAYEE = "Café Sève"
INVOICE = "mill 8821"
INVOICE_KEY = "MILL8821"
SITE = "https://pay.seve-loom.example/bill"
ACCOUNT = "918273645501"
VENDOR = "v-seve-loom"
BILL = "b-seve-8821"
CENTS = 8821
DUE = "2026-08-19"
CIPHER = "Y2lwaGVydGV4dA=="


def _node_digest(payee, invoice, site, account) -> str:
    fields = json.dumps({"payee": payee, "invoice": invoice, "site": site, "account": account})
    ran = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        ["node", "tests/terms-digest.mjs", VAULT.hex(), fields],  # noqa: S607  the program name is a fixed tool, not a request value
        cwd=ROOT,
        check=True,
        capture_output=True,
    )
    return ran.stdout.decode()


def _bytes(path: Path) -> bytes:
    blob = path.read_bytes() if path.exists() else b""
    for suffix in ("-wal", "-shm"):
        extra = Path(str(path) + suffix)
        if extra.exists():
            blob += extra.read_bytes()
    return blob


def _absent(blob: bytes):
    for needle in (PAYEE, PAYEE[:-1] + "f", ACCOUNT, INVOICE, INVOICE_KEY, "MILL-8821"):
        assert needle.encode() not in blob, needle


def test_browser_and_python_digests_match_and_invoice_spellings_share_one():
    alerts = (ROOT / "static/js/alerts.js").read_text(encoding="utf-8")
    browser = (ROOT / "static/js/termsdigest.js").read_text(encoding="utf-8")
    rule = 'replace(/[^A-Za-z0-9]/g, "").toUpperCase()'
    assert rule in alerts
    assert rule in browser
    assert invoice_key(INVOICE) == INVOICE_KEY
    assert invoice_key("MILL-8821") == INVOICE_KEY
    first = digest(PAYEE, INVOICE, SITE, ACCOUNT)
    second = digest(PAYEE, "MILL-8821", SITE, ACCOUNT)
    assert first == second
    assert len(first) == 64
    assert first == _node_digest(PAYEE, INVOICE, SITE, ACCOUNT)
    assert second == _node_digest(PAYEE, "MILL-8821", SITE, ACCOUNT)
    changed = digest(PAYEE[:-1] + "f", INVOICE, SITE, ACCOUNT)
    assert changed != first
    assert changed == _node_digest(PAYEE[:-1] + "f", INVOICE, SITE, ACCOUNT)
    assert terms_digest(VAULT, PAYEE, INVOICE, SITE, ACCOUNT) == first


def test_save_approve_and_pay_keep_the_pay_words_out_of_the_file(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    made = client.post("/api/records", headers=headers, json=attach({
        "kind": "bill",
        "id": BILL,
        "iv": "iviviviviviviviv",
        "ciphertext": CIPHER,
        "amount_cents": CENTS,
        "payee": PAYEE,
        "invoice_number": INVOICE,
        "vendor_site": SITE,
        "pay_site": SITE,
        "account_number": ACCOUNT,
        "vendor_id": VENDOR,
        "due_date": DUE,
    }))
    assert made.status_code == 200, made.text
    import server

    database = server.app.state.box.db
    me = client.get("/api/me", headers=headers).json()
    stored = database.bill_terms(me["business_id"], BILL)
    sealed = digest(PAYEE, INVOICE, SITE, ACCOUNT)
    assert stored["terms_digest"] == sealed
    assert int(stored["amount_cents"]) == CENTS
    assert stored["vendor_id"] == VENDOR
    assert stored["due_date"] == DUE
    assert "payee" not in stored.keys()
    assert CIPHER.encode() in _bytes(database.path)
    _absent(_bytes(database.path))
    approved = client.post(f"/api/bills/{BILL}/act", headers=headers, json=attach({
        "action": "approve",
        "iv": "iviviviviviv2222",
        "ciphertext": CIPHER,
        "payment_pin": "482913",
        "amount_cents": CENTS,
        "payee": PAYEE,
        "invoice_number": INVOICE,
        "vendor_site": SITE,
        "pay_site": SITE,
        "account_number": ACCOUNT,
        "base_rev": made.json()["rev"],
    }))
    assert approved.status_code == 200, approved.text
    promise = promise_text(seal_terms(CENTS, sealed))
    assert PAYEE not in promise and ACCOUNT not in promise and INVOICE_KEY not in promise
    rows = [
        row["promise"]
        for row in database.activity(me["business_id"])
        if row["action"] == "bill_approve"
    ]
    assert rows == [promise]
    started = client.post("/api/runs", headers=headers, json={
        "bill_id": BILL,
        "amount_cents": CENTS,
        "invoice_number": INVOICE,
        "payee": PAYEE,
        "vendor_site": SITE,
        "terms_digest": sealed,
        "status": "Approved, waiting for Betty",
        "browser_mode": "chrome",
        "device_id": "ab" * 8,
    })
    assert started.status_code == 409, started.text
    assert started.json()["detail"] == "Waiting for your Chrome."
    refused = client.post("/api/runs", headers=headers, json={
        "bill_id": BILL,
        "amount_cents": CENTS,
        "invoice_number": INVOICE,
        "payee": PAYEE,
        "vendor_site": SITE,
        "terms_digest": digest(PAYEE[:-1] + "f", INVOICE, SITE, ACCOUNT),
        "status": "Approved, waiting for Betty",
        "browser_mode": "chrome",
        "device_id": "ab" * 8,
    })
    assert refused.status_code == 400, refused.text
    assert refused.json()["detail"] == "This is not what was approved."
    _absent(_bytes(database.path))
    activity_blob = "\n".join(
        " ".join(str(row[name] or "") for name in row.keys())
        for row in database.activity(me["business_id"])
    )
    _absent(activity_blob.encode())
    backup = client.post("/api/backup", headers=headers, json={"payment_pin": "482913"})
    assert backup.status_code == 200, backup.text
    _absent(backup.content)


def test_old_plaintext_rows_are_wiped_without_a_replacement_digest(tmp_path):
    path = tmp_path / "old.db"
    database = DB(path)
    business_id = database.create_business("self-hosted", 100000, "{}", {})
    planted = "OldLoomName"
    database.conn.execute("DROP TABLE bill_terms")
    database.conn.execute(
        """CREATE TABLE bill_terms (
          business_id TEXT NOT NULL,
          bill_id TEXT NOT NULL,
          rev INTEGER NOT NULL,
          amount_cents INTEGER NOT NULL,
          payee TEXT,
          invoice_number TEXT,
          account_number TEXT,
          pay_site TEXT,
          vendor_host TEXT,
          vendor_id TEXT,
          due_date TEXT,
          PRIMARY KEY (business_id, bill_id)
        )"""
    )
    database.conn.execute(
        "INSERT INTO bill_terms VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (
            business_id, "b-old-loom", 1, 4400, planted, "OLD-19", "440019",
            "https://pay.old-loom.example/bill", "old-loom.example", "v-old", "2026-04-19",
        ),
    )
    database.conn.commit()
    database.append_activity(
        business_id, "0x" + "ab" * 20, "bill_approve", "b-old-loom", "", "", "1",
        json.dumps({"payee": planted, "amount_cents": 4400}),
    )
    with database.lock:
        database._migrate_bill_terms()
    database.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    row = database.bill_terms(business_id, "b-old-loom")
    assert row["terms_digest"] == ""
    assert int(row["amount_cents"]) == 4400
    assert row["vendor_id"] == "v-old"
    assert row["due_date"] == "2026-04-19"
    assert "payee" not in row.keys()
    promise = database.conn.execute(
        "SELECT promise FROM activity WHERE business_id=?",
        (business_id,),
    ).fetchone()[0]
    assert promise == ""
    raw = _bytes(path)
    assert planted.encode() not in raw
    assert b"440019" not in raw
    assert b"OLD-19" not in raw
    assert b"payee" not in raw


def test_sweep_and_reset_delete_bill_terms(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    import server

    database = server.app.state.box.db
    me = client.get("/api/me", headers=headers).json()
    database.put_bill_terms(me["business_id"], "b-reset-loom", 1, {
        "amount_cents": 1200,
        "terms_digest": "cd" * 32,
        "vendor_id": "v-reset",
        "due_date": DUE,
    })
    database.reset_demo_business(me["business_id"])
    assert database.bill_terms(me["business_id"], "b-reset-loom") is None
    assert database.business(me["business_id"]) is not None
    demo_id = database.create_business("demo", 100000, "{}", {})
    database.conn.execute(
        "UPDATE businesses SET last_use=? WHERE id=?",
        ("2000-01-01T00:00:00Z", demo_id),
    )
    database.conn.commit()
    database.put_bill_terms(demo_id, "b-sweep-loom", 1, {
        "amount_cents": 1200,
        "terms_digest": "ef" * 32,
        "vendor_id": "v-sweep",
        "due_date": DUE,
    })
    assert database.sweep_demo(7) >= 1
    assert database.bill_terms(demo_id, "b-sweep-loom") is None


def test_the_docs_list_the_bill_terms_columns(tmp_path):
    database = DB(tmp_path / "cols.db")
    cols = tuple(row[1] for row in database.conn.execute("PRAGMA table_info(bill_terms)"))
    assert cols == BILL_TERMS_COLUMNS
    paragraph = render_plaintext()
    for name in ("SECURITY.md", "README.md", "NOTICE.md", "static/notice.html"):
        assert paragraph in (ROOT / name).read_text(encoding="utf-8")
    assert "duplicate-bill window" in paragraph
    assert "auto-approve reminder" in paragraph
