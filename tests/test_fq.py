"""The activity hash covers the promise, and a saved backup is not a readable zip."""

import hashlib
import hmac
import io
import os
import subprocess
import zipfile
from pathlib import Path

from eth_account import Account

import backup
import server
from chainlog import GENESIS, entry_hash, entry_hash_v2, verify_chain
from db import DB
from tests.test_api import _agree_and_pin, _fresh, _sign_in

PIN = "482913"
ROOT = Path(__file__).resolve().parents[1]
CRYPTO = (ROOT / "static" / "js" / "crypto.js").as_uri()


def _v1(row):
    return entry_hash(
        row["prev"], row["ts"], row["wallet"], row["action"], row["target"],
        row["details"], row["rev"],
    )


def _v2(row):
    return entry_hash_v2(
        row["business_id"], row["ts"], row["wallet"], row["action"], row["target"], row["prev"],
        row["details_iv"], row["details"], row["rev"], row["promise"],
    )


def test_colliding_rows_differ_under_v2():
    common = {
        "prev": GENESIS,
        "ts": "2026-12-20T00:00:00Z",
        "wallet": "0x" + "ab" * 20,
        "action": "bill_approve",
        "business_id": "co-fq",
        "details_iv": "",
        "promise": "",
    }
    rows = [
        {**common, "target": "b-1", "details": "", "rev": "3"},
        {**common, "target": "b-1", "details": "\n3", "rev": ""},
        {**common, "target": "b-1\n", "details": "3", "rev": ""},
        {**common, "target": "b-1", "details": "", "rev": "3", "promise": "net 30"},
        {**common, "target": "b-1", "details": "", "rev": "3", "details_iv": "iv-line"},
    ]
    assert len({_v1(row) for row in rows}) == 1
    assert len({_v2(row) for row in rows}) == len(rows)


def test_a_changed_promise_fails_verify(tmp_path):
    database = DB(tmp_path / "fq.sqlite")
    business_id = database.create_business("self-hosted", 10000, "{}", {})
    row = database.append_activity(
        business_id, "0x" + "ab" * 20, "bill_approve", "b-1", "iv-1", "cipher", "3", "net 30",
    )
    assert verify_chain([dict(item) for item in database.activity(business_id)]) is True
    database.conn.execute(
        "UPDATE activity SET promise=? WHERE id=?",
        ("net 90", int(row["id"])),
    )
    database.conn.commit()
    assert verify_chain([dict(item) for item in database.activity(business_id)]) is False


def test_an_old_v1_row_still_verifies():
    prev = GENESIS
    fields = {
        "ts": "2026-12-20T00:00:00Z",
        "wallet": "0x" + "cd" * 20,
        "action": "bill_add",
        "target": "b-old",
        "details_ct": "cipher-old",
    }
    digest = entry_hash(prev, fields["ts"], fields["wallet"], fields["action"], fields["target"], fields["details_ct"])
    old = {**fields, "prev_hash": prev, "entry_hash": digest, "rev": "", "promise": "was-outside", "details_iv": ""}
    assert verify_chain([old]) is True
    fresh = {
        "business_id": "co-fq",
        "ts": "2026-12-20T00:01:00Z",
        "wallet": fields["wallet"],
        "action": "bill_approve",
        "target": "b-old",
        "prev_hash": digest,
        "details_iv": "iv",
        "details_ct": "cipher-new",
        "rev": "2",
        "promise": "net 30",
    }
    fresh["entry_hash"] = entry_hash_v2(
        fresh["business_id"], fresh["ts"], fresh["wallet"], fresh["action"], fresh["target"], digest,
        fresh["details_iv"], fresh["details_ct"], fresh["rev"], fresh["promise"],
    )
    assert verify_chain([old, fresh]) is True
    fresh["promise"] = "net 90"
    assert verify_chain([old, fresh]) is False


def test_mac_names_the_company_and_not_the_session_key():
    secret = "fq-server-secret"  # noqa: S105  this stand-in is not a credential
    head = "ab" * 32
    signed = backup._chain_mac(secret, head, "co-c")
    other = backup._chain_mac(secret, head, "co-d")
    assert signed != other
    raw = hmac.new(secret.encode(), f"backup-v1|co-c|{head}".encode(), hashlib.sha256).hexdigest()
    assert signed != raw
    salt = b"\x00" * 32
    prk = hmac.new(salt, secret.encode(), hashlib.sha256).digest()
    key = hmac.new(prk, b"backup-chain\x01", hashlib.sha256).digest()
    expect = hmac.new(key, f"backup-v1|co-c|{head}".encode(), hashlib.sha256).hexdigest()
    assert signed == expect


def test_company_c_does_not_call_company_d_signed(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="demo", owner="")
    _owner_c, headers_c = _sign_in(client, Account.create())
    _agree_and_pin(client, headers_c, PIN)
    _owner_d, headers_d = _sign_in(client, Account.create())
    _agree_and_pin(client, headers_d, PIN)
    downloaded = client.post("/api/backup", headers=headers_d, json={"payment_pin": PIN})
    assert downloaded.status_code == 200, downloaded.text
    preview = client.post(
        "/api/backup/preview",
        headers={**headers_c, "content-type": "application/zip"},
        content=downloaded.content,
    )
    assert preview.status_code == 200, preview.text
    summary = preview.json()["summary"]
    assert "log signed by this server" not in summary
    assert "from another company" in summary


def test_a_checked_anchor_head_shows_anchored(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    me = client.get("/api/me", headers=headers).json()
    database = server.app.state.box.db
    database.append_activity(me["business_id"], me["wallet"], "bill_paid", "b-fq-anchor", "", "", "", "net 30")
    activity = [dict(row) for row in database.activity(me["business_id"])]
    raw = backup.build_zip({"records": [], "members": [], "activity": activity, "rules": {}}, "test")
    copied = client.post(
        "/api/backup/preview",
        headers={**headers, "content-type": "application/zip"},
        content=raw,
    )
    assert copied.status_code == 200, copied.text
    assert "log copied from the file" in copied.json()["summary"]
    assert "log anchored on Lightchain" not in copied.json()["summary"]
    database.add_anchor(me["business_id"], "b-fq-anchor", "0x" + "ab" * 32, checked=1)
    anchored = client.post(
        "/api/backup/preview",
        headers={**headers, "content-type": "application/zip"},
        content=raw,
    )
    assert anchored.status_code == 200, anchored.text
    assert "log anchored on Lightchain" in anchored.json()["summary"]


def test_saved_backup_lists_no_readable_parts(tmp_path):
    raw = backup.build_zip({
        "records": [],
        "members": [{"wallet": "0x" + "11" * 20, "role": "owner"}],
        "activity": [{
            "ts": "2026-12-25T00:00:00Z", "wallet": "0x" + "11" * 20, "action": "note",
            "target": "b-1", "prev_hash": GENESIS, "entry_hash": "aa" * 32,
            "details_iv": "", "details_ct": "", "rev": "", "promise": "net 30",
        }],
        "rules": {},
    }, "test")
    names = zipfile.ZipFile(io.BytesIO(raw)).namelist()
    assert "members.json" in names
    assert "activity.json" in names
    zip_path = tmp_path / "plain.zip"
    sealed_path = tmp_path / "company.betty-backup"
    zip_path.write_bytes(raw)
    script = (
        "import { readFileSync, writeFileSync } from 'node:fs';\n"
        f"import {{ makeBdk, openBackup, sealBackup }} from '{CRYPTO}';\n"
        "const zip = readFileSync(process.env.FQ_ZIP);\n"
        "const bdk = await makeBdk();\n"
        "const sealed = await sealBackup(bdk, zip);\n"
        "writeFileSync(process.env.FQ_OUT, sealed);\n"
        "const opened = Buffer.from(await openBackup(bdk, sealed));\n"
        "if (!opened.equals(Buffer.from(zip))) throw new Error('roundtrip');\n"
    )
    ran = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        ["node", "--input-type=module", "--eval", script],
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "FQ_ZIP": str(zip_path), "FQ_OUT": str(sealed_path)},
    )
    assert ran.returncode == 0, ran.stderr
    assert zipfile.is_zipfile(sealed_path) is False
    listed = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        ["unzip", "-l", str(sealed_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    shown = listed.stdout + listed.stderr
    assert "members.json" not in shown
    assert "activity.json" not in shown
