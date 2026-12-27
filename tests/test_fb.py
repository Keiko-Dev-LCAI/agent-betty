"""Removing a teammate is one database transaction. New inputs, not the task's sample amount."""

import subprocess
from pathlib import Path

from eth_account import Account
from eth_account.messages import encode_defunct

from chainlog import verify_chain
from payrun import PayError, _check
from tests.test_api import (
    _accept,
    _act,
    _agree_and_pin,
    _approver_limit,
    _bill,
    _fresh,
    _invite_approver,
    _share_vault,
    _sign_in,
)

ROOT = Path(__file__).resolve().parents[1]
PAYEE = "Reed Glass Works"
SITE = "https://pay.reed-glass.example/desk"
BIG = "b-reed-8125"
SMALL = "b-reed-0640"
PUB = "R" * 48
PRIV = "W" * 24
BLOB = "B" * 16


def _pin():
    return _agree_and_pin.__defaults__[0]


def _me(client, headers):
    me = client.get("/api/me", headers=headers)
    assert me.status_code == 200, me.text
    return me.json()


def _owner_id(client, headers):
    team = client.get("/api/team", headers=headers)
    assert team.status_code == 200, team.text
    wallet = _me(client, headers)["wallet"]
    for person in team.json()["members"]:
        if person["wallet"] == wallet and person["role"] == "owner":
            return person["id"]
    raise AssertionError("owner id")


def _pack(client, headers, changed=None):
    changed = changed or {}
    records = client.get("/api/records", headers=headers).json()["records"]
    messages = client.get("/api/messages", headers=headers).json()["messages"]
    activity = client.get("/api/activity", headers=headers).json()["entries"]
    recs = []
    for row in records:
        iv, ciphertext = changed.get(row["id"], (row["iv"], row["ciphertext"]))
        recs.append({
            "id": row["id"], "iv": iv, "ciphertext": ciphertext, "base_rev": int(row["rev"]),
        })
    msgs = []
    for row in messages:
        msgs.append({
            "id": row["id"],
            "iv": row.get("iv") or "",
            "ciphertext": row.get("ciphertext") or "",
            "copy_iv": row.get("copy_iv") or "",
            "copy_cipher": row.get("copy_cipher") or "",
            "base_rev": int(row.get("rev") or 1),
        })
    acts = [{"id": row["id"], "details_iv": row.get("details_iv") or "", "details_ct": row.get("details_ct") or ""} for row in activity]
    return recs, msgs, acts


def _rekey(client, headers, wraps, remove_id="", changed=None):
    records, messages, activity = _pack(client, headers, changed)
    body = {
        "payment_pin": _pin(),
        "records": records,
        "messages": messages,
        "activity": activity,
        "wraps": wraps,
    }
    if remove_id:
        body["remove_member_id"] = remove_id
    return client.post("/api/rekey", headers=headers, json=body)


def _keys(client, headers):
    saved = client.post("/api/keys", headers=headers, json={"public_key": PUB, "wrapped_private": PRIV})
    assert saved.status_code == 200, saved.text


def _person(client, headers):
    account = Account.create()
    invited = _invite_approver(client, headers, account.address)
    _accept(client, account, invited["business_id"])
    _share_vault(client, headers, invited["id"])
    _approver, approver_headers = _sign_in(client, account)
    _agree_and_pin(client, approver_headers)
    return account, approver_headers, invited


def _spec(business_id, bill_id, amount, invoice):
    from tests.termseal import digest

    return {
        "role": "owner",
        "bill_status": "Approved, waiting for Betty",
        "amount_cents": amount,
        "limit_cents": 100000,
        "approver_limit_cents": -1,
        "two_approval_cents": -1,
        "business_id": business_id,
        "bill_id": bill_id,
        "vendor_site": SITE,
        "invoice_number": invoice,
        "payee": PAYEE,
        "mode": "self-hosted",
        "intent": "pay",
        "username": "reed",
        "password": "stand-in",
        "browser_url": "http://127.0.0.1:9",
        "browser_token": "reed-browser-token",
        "terms_digest": digest(PAYEE, invoice, SITE),
    }


def _saved(database, business_id, bill_id):
    return database.record(business_id, bill_id)


def test_a_wrap_that_is_not_an_object_writes_nothing(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    _keys(client, headers)
    made = _bill(
        client, headers, BIG, amount_cents=8125, payee=PAYEE,
        invoice_number="RG-8125", vendor_site=SITE,
    )
    import server
    database = server.app.state.box.db
    business_id = _me(client, headers)["business_id"]
    before = _saved(database, business_id, BIG)
    bad = _rekey(client, headers, [7])
    assert bad.status_code == 400, bad.text
    assert bad.json()["detail"] == "That key wrap is not valid."
    after = _saved(database, business_id, BIG)
    assert after["ciphertext"] == before["ciphertext"]
    assert after["rev"] == before["rev"] == made["rev"]
    assert database.bill_terms(business_id, BIG)["amount_cents"] == 8125
    owner_id = _owner_id(client, headers)
    short = _rekey(client, headers, [{"member_id": owner_id, "wrapped_bdk": "short"}])
    assert short.status_code == 400, short.text
    assert short.json()["detail"] == "That key wrap is not valid."
    empty = _rekey(client, headers, [{"member_id": owner_id, "wrapped_bdk": ""}])
    assert empty.status_code == 400, empty.text
    assert empty.json()["detail"] == "That key wrap is not valid."
    stayed = _saved(database, business_id, BIG)
    assert stayed["ciphertext"] == before["ciphertext"]
    assert stayed["rev"] == before["rev"]
    assert database.bill_terms(business_id, BIG) is not None


def test_a_missing_wrap_changes_nothing_and_the_retry_includes_the_new_key(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    _bill(client, headers, BIG, amount_cents=8125, payee=PAYEE, invoice_number="RG-8125", vendor_site=SITE)
    leaving, _leaving_headers, leaving_row = _person(client, headers)
    clerk = Account.create()
    invited = _invite_approver(client, headers, clerk.address)
    _accept(client, clerk, invited["business_id"])
    _clerk, clerk_headers = _sign_in(client, clerk)
    _agree_and_pin(client, clerk_headers)
    _keys(client, clerk_headers)
    import server
    database = server.app.state.box.db
    business_id = _me(client, headers)["business_id"]
    before = _saved(database, business_id, BIG)
    stale = _rekey(client, headers, [], leaving_row["id"])
    assert stale.status_code == 409, stale.text
    assert stale.json()["detail"] == "Record set changed. Reload and try the remove again."
    assert _saved(database, business_id, BIG)["ciphertext"] == before["ciphertext"]
    assert _saved(database, business_id, BIG)["rev"] == before["rev"]
    assert database.bill_terms(business_id, BIG)["amount_cents"] == 8125
    assert database.member_by_id(leaving_row["id"])["status"] != "removed"
    nxt = "reed-next-8125"
    saved = _rekey(
        client, headers,
        [{"member_id": invited["id"], "wrapped_bdk": BLOB}],
        leaving_row["id"],
        {BIG: ("reed-iv-01", nxt)},
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["wrapped"] == 1
    assert _saved(database, business_id, BIG)["ciphertext"] == nxt
    assert database.member_by_id(leaving_row["id"])["status"] == "removed"
    kept = database.member_by_id(invited["id"])
    assert kept["status"] == "active"
    assert kept["wrapped_bdk"] == BLOB
    assert leaving.address.startswith("0x")


def test_remove_keeps_the_bill_and_drops_only_that_person(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    _approver_limit(client, headers, 1000)
    approver, approver_headers, invited = _person(client, headers)
    business_id = _me(client, headers)["business_id"]
    made = _bill(client, headers, BIG, amount_cents=8125, payee=PAYEE, invoice_number="RG-8125", vendor_site=SITE)
    small = _bill(client, headers, SMALL, amount_cents=640, payee=PAYEE, invoice_number="RG-0640", vendor_site=SITE)
    owned = _act(
        client, headers, BIG, amount_cents=8125, payee=PAYEE,
        invoice_number="RG-8125", vendor_site=SITE,
    )
    assert owned.status_code == 200, owned.text
    theirs = _act(
        client, approver_headers, SMALL, amount_cents=640, payee=PAYEE,
        invoice_number="RG-0640", vendor_site=SITE,
    )
    assert theirs.status_code == 200, theirs.text
    import server
    database = server.app.state.box.db
    before = _saved(database, business_id, BIG)
    wallet = database.member_by_id(invited["id"])["wallet"]
    database.conn.execute(
        """INSERT INTO push_subs(id, business_id, wallet, endpoint, p256dh, auth)
           VALUES(?,?,?,?,?,?)""",
        ("sub-reed-1", business_id, wallet, "https://push.reed-glass.example/desk", "p256dh-reed", "auth-reed"),
    )
    database.conn.execute(
        """INSERT INTO reminders(id, business_id, wallet, fire_at, sent, kind, bill_id)
           VALUES(?,?,?,?,0,'bill',?)""",
        ("rem-reed-open", business_id, wallet, 2_000_000_000, SMALL),
    )
    database.conn.execute(
        """INSERT INTO reminders(id, business_id, wallet, fire_at, sent, kind, bill_id)
           VALUES(?,?,?,?,1,'bill',?)""",
        ("rem-reed-sent", business_id, wallet, 1_900_000_000, SMALL),
    )
    database.conn.execute(
        """INSERT INTO report_schedules(id, business_id, wallet, kind, hhmm, weekday, month_day, tz, last_sent)
           VALUES(?,?,?,?,?,?,?,?,?)""",
        ("sched-reed", business_id, wallet, "day", "09:00", -1, 0, "America/New_York", ""),
    )
    database.conn.commit()
    nxt = "reed-kept-8125"
    saved = _rekey(client, headers, [], invited["id"], {BIG: ("reed-iv-02", nxt)})
    assert saved.status_code == 200, saved.text
    after = _saved(database, business_id, BIG)
    assert after["ciphertext"] == nxt
    assert after["rev"] == before["rev"]
    assert after["created_at"] == before["created_at"]
    assert after["writer"] == before["writer"]
    assert database.bill_terms(business_id, BIG)["amount_cents"] == 8125
    assert database.bill_terms(business_id, SMALL)["amount_cents"] == 640
    removed = database.member_by_id(invited["id"])
    assert removed["status"] == "removed"
    assert removed["wrapped_bdk"] in (None, "")
    entries = client.get("/api/activity", headers=headers).json()["entries"]
    assert verify_chain(entries)
    big_promises = [row["promise"] for row in entries if row["action"] == "bill_approve" and row["target"] == BIG]
    small_promises = [row["promise"] for row in entries if row["action"] == "bill_approve" and row["target"] == SMALL]
    assert big_promises and all(big_promises)
    assert small_promises and all(item == "" for item in small_promises)
    from tests.test_s5 import mark_finished
    mark_finished(client, headers)
    _check(database, _spec(business_id, BIG, 8125, "RG-8125"))
    try:
        _check(database, _spec(business_id, SMALL, 640, "RG-0640"))
    except PayError as exc:
        assert exc.message == "This bill is not approved."
    else:
        raise AssertionError("a removed approval was allowed")
    blocked = client.get("/api/me", headers=approver_headers)
    assert blocked.status_code == 403, blocked.text
    assert blocked.json()["detail"] == "removed"
    assert database.conn.execute(
        "SELECT COUNT(*) FROM sessions WHERE business_id=? AND lower(wallet)=lower(?)",
        (business_id, wallet),
    ).fetchone()[0] == 0
    assert database.conn.execute(
        "SELECT COUNT(*) FROM push_subs WHERE business_id=? AND wallet=?",
        (business_id, wallet),
    ).fetchone()[0] == 0
    assert database.conn.execute(
        "SELECT COUNT(*) FROM reminders WHERE id=?",
        ("rem-reed-open",),
    ).fetchone()[0] == 0
    assert database.conn.execute(
        "SELECT COUNT(*) FROM reminders WHERE id=?",
        ("rem-reed-sent",),
    ).fetchone()[0] == 1
    assert database.conn.execute(
        "SELECT COUNT(*) FROM report_schedules WHERE id=?",
        ("sched-reed",),
    ).fetchone()[0] == 0
    database.conn.execute(
        """INSERT INTO push_subs(id, business_id, wallet, endpoint, p256dh, auth)
           VALUES(?,?,?,?,?,?)""",
        ("sub-reed-left", business_id, wallet, "https://push.reed-glass.example/left", "p256dh-left", "auth-left"),
    )
    database.conn.commit()
    import outbound
    calls = []
    monkeypatch.setattr(outbound, "enqueue", lambda *args, **kwargs: calls.append(args))
    server._push(server.app.state.box, business_id, wallet, "Reed Glass has a bill.", "reminder")
    assert calls == []
    out = client.post("/api/auth/logout", headers=headers)
    assert out.status_code == 200, out.text
    again = client.get("/api/me", headers=headers)
    assert again.status_code == 401
    assert again.json()["detail"] == "Sign in again"
    assert approver.address.startswith("0x")
    assert made["rev"] >= 1 and small["rev"] >= 1


def test_a_crash_between_the_record_and_the_wrap_rolls_back(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    _keys(client, headers)
    _bill(client, headers, BIG, amount_cents=8125, payee=PAYEE, invoice_number="RG-8125", vendor_site=SITE)
    import server
    database = server.app.state.box.db
    business_id = _me(client, headers)["business_id"]
    before = _saved(database, business_id, BIG)
    owner_id = _owner_id(client, headers)

    def boom(self, business_id, _parsed):
        row = self._one(
            "SELECT ciphertext FROM records WHERE business_id=? AND id=?",
            (business_id, BIG),
        )
        if not row or row["ciphertext"] != "reed-crash-8125":
            raise RuntimeError("wrap ran before the record rewrite")
        raise RuntimeError("crash between the record and the wrap")

    monkeypatch.setattr(database, "_store_wraps", boom.__get__(database, type(database)))
    crashed = _rekey(
        client, headers,
        [{"member_id": owner_id, "wrapped_bdk": BLOB}],
        changed={BIG: ("reed-iv-03", "reed-crash-8125")},
    )
    assert crashed.status_code == 500
    assert "between the record" not in crashed.text
    assert "reed-crash" not in crashed.text
    after = _saved(database, business_id, BIG)
    assert after["ciphertext"] == before["ciphertext"]
    assert after["rev"] == before["rev"]
    assert database.bill_terms(business_id, BIG)["amount_cents"] == 8125
    owner = database.member_by_id(owner_id)
    assert owner["status"] == "active"
    assert owner["wrapped_bdk"] != BLOB


def test_a_removed_wallet_does_not_open_a_company_until_asked(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path / "demo", mode="demo")
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    approver, _approver_headers, invited = _person(client, headers)
    import server
    database = server.app.state.box.db
    business_id = _me(client, headers)["business_id"]
    database.update_business(business_id, display_name="Reed Glass Works")
    removed = _rekey(client, headers, [], invited["id"])
    assert removed.status_code == 200, removed.text
    before = database.business_count()

    def signed(**extra):
        nonce = client.post("/api/auth/nonce", json={"wallet": approver.address})
        assert nonce.status_code == 200, nonce.text
        message = nonce.json()["message"]
        signature = Account.sign_message(encode_defunct(text=message), approver.key)
        body = {
            "wallet": approver.address,
            "message": message,
            "signature": signature.signature.hex(),
            "device_id": "reed-desk-7",
        }
        body.update(extra)
        return client.post("/api/auth/verify", json=body)

    first = signed()
    assert first.status_code == 200, first.text
    body = first.json()
    assert body["removed"] is True
    assert body["message"] == "You were removed from Reed Glass Works."
    assert body["companies"][0]["name"] == "Reed Glass Works"
    assert body["companies"][0]["business_id"] == business_id
    assert "token" not in body
    assert "wallet" not in body
    assert database.business_count() == before
    second = signed(open_company=True)
    assert second.status_code == 200, second.text
    opened = second.json()
    assert opened["created_business"] is True
    assert opened["token"]
    assert database.business_count() == before + 1


def test_briefing_skips_a_removed_status_and_keeps_a_row_with_no_status():
    from datetime import datetime, timezone
    from zoneinfo import ZoneInfo

    from briefing import BODY, briefing_plan

    zone = ZoneInfo("America/New_York")
    now = datetime(2026, 12, 16, 13, 2, tzinfo=timezone.utc)
    assert now.astimezone(zone).weekday() == 2
    biz = {
        "briefing_on": 1,
        "briefing_tz": "America/New_York",
        "briefing_time": "08:00",
        "briefing_days": "weekdays",
        "briefing_last": "",
    }
    members = [
        {"wallet": "0xaaa", "briefing_mute": 0},
        {"wallet": "0xccc", "briefing_mute": 0, "status": "removed"},
    ]
    subs = [{"wallet": "0xAAA"}, {"wallet": "0xCCC"}]
    plan = briefing_plan(biz, members, subs, now)
    assert plan["body"] == BODY
    assert plan["wallets"] == ["0xaaa"]


def test_the_screen_drops_a_removed_approval_and_the_client_names_the_company():
    src = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    start = src.index("export function applyActivityStatus")
    end = src.index("function reconcileApprovedBill")
    script = src[start:end] + """
const removed = [{ wallet: "0xout", status: "Removed" }];
const only = { id: "b-reed-8125", rev: 2, status: "Approved, waiting for Betty" };
applyActivityStatus(only, [{ action: "bill_approve", target: "b-reed-8125", rev: "2", wallet: "0xout" }], removed);
if (only.status !== "Waiting approval") process.exit(1);
const both = { id: "b-reed-8125", rev: 2, status: "Unpaid" };
applyActivityStatus(both, [
  { action: "bill_approve", target: "b-reed-8125", rev: "2", wallet: "0xout" },
  { action: "bill_approve", target: "b-reed-8125", rev: "2", wallet: "0xstay" },
], [{ wallet: "0xout", status: "Removed" }, { wallet: "0xstay", status: "Active" }]);
if (both.status !== "Approved, waiting for Betty") process.exit(2);
const review = { id: "b-reed-8125", rev: 2, status: "Needs review" };
applyActivityStatus(review, [{ action: "bill_approve", target: "b-reed-8125", rev: "2", wallet: "0xout" }], removed);
if (review.status !== "Needs review") process.exit(3);
const rule = { id: "b-reed-0640", rev: 3, status: "Unpaid" };
applyActivityStatus(rule, [{ action: "bill_approve", target: "b-reed-0640", rev: "3", wallet: "approved by rule 1" }], [{ wallet: "approved by rule 1", status: "Removed" }]);
if (rule.status !== "Approved, waiting for Betty" || rule.approved_by !== "Auto") process.exit(4);
const paid = { id: "b-reed-8125", rev: 2, status: "Paid" };
applyActivityStatus(paid, [{ action: "bill_approve", target: "b-reed-8125", rev: "2", wallet: "0xout" }], removed);
if (paid.status !== "Paid") process.exit(5);
"""
    ran = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        check=False, capture_output=True, text=True,
    )
    assert ran.returncode == 0, ran.stderr
    body_start = src.index("async function removeMember")
    body_end = src.index("async function putBill")
    body = src[body_start:body_end]
    loop = body.index("for (let attempt")
    assert body.index('call("/api/team")') > loop
    assert body.index("wrapBdk") > loop
    assert 'detail === "removed"' in src
    assert "You were removed from " in src
    assert "error.removed" in src
    assert "removedFrom: []" in src
    assert "open_company: true" in src
    assert "20261224-6" not in src
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    assert view.count('data-action="open-company"') >= 1
    assert "removedFrom" in view
    assert "20261224-6" not in view
    assert "applyActivityStatus(bill, S.activity, S.team)" in src
