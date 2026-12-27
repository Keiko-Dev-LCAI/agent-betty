"""Runs are built from stored rows. A request cannot invent a bill, a host, or today."""

import pytest

from autopay import judge_check
from tests.bzutil import call_js
from tests.test_api import _agree_and_pin, _bill as save_bill, _fresh, _sign_in
from tests.test_s5 import mark_finished

VENDOR = "v-kiln-harbor"
HOST = "https://pay.kiln-harbor.example/bills"
PAGE = "pay.kiln-harbor.example"
OTHER = "b-other-771"
MISSING = "missing-bill-77"
LOGIN = "login-kiln-door"


def _pin():
    return _agree_and_pin.__defaults__[0]


def _client(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    return client, headers


def _outline(blocks):
    lines = []
    for invoice, conf, amount, paid in blocks:
        lines.extend([
            f"Invoice {invoice}",
            f"Confirmation number {conf}",
            f"Amount paid {amount}",
            f"Payment date {paid}",
        ])
    return {
        "title": "Charge history",
        "host": PAGE,
        "text": lines,
        "headings": [{"text": "Charge history"}],
        "buttons": [],
        "fields": [],
    }


def _spec(bills):
    return {
        "vendor_id": VENDOR,
        "vendor_site": HOST,
        "today": "2026-11-06",
        "max_cents": 20000,
        "bills": bills,
    }


def _row(bill_id, invoice, cents, due):
    return {
        "id": bill_id,
        "invoice_number": invoice,
        "amount_cents": cents,
        "due_date": due,
        "vendor_id": VENDOR,
        "payee": "Kiln Harbor Clay",
    }


def test_one_charge_pays_one_bill_and_leaves_the_twin():
    result = judge_check(_spec([
        _row("b-kiln-paid", "KL-441", 4615, "2026-11-03"),
        _row("b-kiln-twin", "KL-442", 4615, "2026-11-06"),
        _row("b-kiln-left", "KL-900", 9033, "2026-11-06"),
    ]), _outline([
        ("KL-441", "SB-KILN-31", "$46.15", "November 3, 2026"),
    ]))
    assert result["status"] == "paid"
    assert result["message"] == "Paid."
    assert [row["bill_id"] for row in result["matches"]] == ["b-kiln-paid"]
    assert result["matches"][0]["conf_number"] == "SB-KILN-31"
    assert result["review"] == ["b-kiln-twin"]
    assert "b-kiln-left" not in result["review"]
    assert [row["rule"] for row in result["alerts"]] == []


def test_two_charges_pay_two_bills_with_their_own_confirmations():
    result = judge_check(_spec([
        _row("b-kiln-one", "KL-441", 4615, "2026-11-03"),
        _row("b-kiln-two", "KL-442", 2780, "2026-11-06"),
    ]), _outline([
        ("KL-441", "SB-KILN-31", "$46.15", "November 3, 2026"),
        ("KL-442", "SB-KILN-32", "$27.80", "November 6, 2026"),
    ]))
    assert result["status"] == "paid"
    paid = {row["bill_id"]: row["conf_number"] for row in result["matches"]}
    assert paid == {"b-kiln-one": "SB-KILN-31", "b-kiln-two": "SB-KILN-32"}
    assert result["review"] == []


def test_two_bills_on_one_invoice_key_are_not_paid():
    result = judge_check(_spec([
        _row("b-kiln-same-1", "KL-441", 4615, "2026-11-03"),
        _row("b-kiln-same-2", "KL-441", 4615, "2026-11-06"),
    ]), _outline([
        ("KL-441", "SB-KILN-31", "$46.15", "November 3, 2026"),
    ]))
    assert result["status"] == "needs_review"
    assert result["matches"] == []
    assert result["message"] == "The charge did not match the bill. Nothing was marked paid."
    assert set(result["review"]) == {"b-kiln-same-1", "b-kiln-same-2"}


def test_another_company_and_an_unknown_id_write_nothing(monkeypatch, tmp_path):
    client, headers = _client(monkeypatch, tmp_path)
    database = client.app.state.box.db
    me = client.get("/api/me", headers=headers).json()
    other = database.create_business("self-hosted", 100000, "{}", {})
    database.put_bill_terms(other, OTHER, 1, {
        "amount_cents": 4615,
        "terms_digest": "cd" * 32,
        "vendor_id": VENDOR,
        "due_date": "2026-11-03",
    })
    before = database.recent_runs(me["business_id"])
    refused = client.post("/api/autopay/check", headers=headers, json={
        "vendor_id": VENDOR,
        "vendor_site": HOST,
        "browser_mode": "server",
        "today": "2031-06-02",
        "bills": [
            {"id": OTHER, "amount_cents": 4615, "invoice_number": "KL-441", "due_date": "2026-11-03"},
            {"id": MISSING, "amount_cents": 2780, "invoice_number": "KL-442", "due_date": "2026-11-06"},
        ],
        "login": {"username": "kiln", "password": "stand-in"},
    })
    assert refused.status_code == 404, refused.text
    assert refused.json()["detail"] == "That bill is not on this business."
    assert database.recent_runs(me["business_id"]) == before


def test_body_today_amount_and_sign_in_host_are_ignored(monkeypatch, tmp_path):
    import clock
    import payrun

    client, headers = _client(monkeypatch, tmp_path)
    save_bill(
        client, headers, "b-kiln-31",
        amount_cents=4615,
        payee="Kiln Harbor Clay",
        invoice_number="KL-441",
        vendor_id=VENDOR,
        vendor_site=HOST,
        due_date="2026-11-03",
    )
    added = client.post(f"/api/logins/{VENDOR}/policy", headers=headers, json={
        "payment_pin": _pin(),
        "vendor_id": VENDOR,
        "sign_in_host": "https://login.kiln-harbor.example/start",
    })
    assert added.status_code == 200, added.text
    assert added.json()["sign_in_hosts"] == ["login.kiln-harbor.example"]
    captured = {}

    def grab(_db, spec):
        captured["today"] = spec.get("today")
        captured["zone"] = spec.get("zone")
        captured["hosts"] = list(spec.get("sign_in_hosts") or [])
        captured["bills"] = list(spec.get("bills") or [])
        raise payrun.PayError(409, "Waiting for your Chrome.")

    monkeypatch.setattr(payrun, "launch", grab)
    posted = client.post("/api/autopay/check", headers=headers, json={
        "vendor_id": VENDOR,
        "vendor_site": HOST,
        "browser_mode": "chrome",
        "device_id": "ab" * 8,
        "today": "2031-06-02",
        "sign_in_hosts": ["extra.kiln-harbor.example"],
        "login": {"username": "kiln", "password": "stand-in"},
        "bills": [{
            "id": "b-kiln-31",
            "amount_cents": 1,
            "invoice_number": "KL-441",
            "due_date": "2026-01-01",
            "payee": "Kiln Harbor Clay",
        }],
    })
    assert posted.status_code == 409, posted.text
    assert captured["today"] == clock.today_in_zone(captured["zone"]).isoformat()
    assert captured["today"] != "2031-06-02"
    assert captured["hosts"] == ["login.kiln-harbor.example"]
    assert captured["bills"][0]["amount_cents"] == 4615
    assert captured["bills"][0]["due_date"] == "2026-11-03"
    listed = client.get("/api/activity", headers=headers)
    assert any(row["action"] == "signin_host" and row["target"] == VENDOR for row in listed.json()["entries"])


def test_a_pay_test_id_is_not_a_missing_bill(monkeypatch, tmp_path):
    client, headers = _client(monkeypatch, tmp_path)
    body = {
        "bill_id": "pay-test-kiln",
        "vendor_site": HOST,
        "amount_cents": 4615,
        "payee": "Kiln Harbor Clay",
        "invoice_number": "KL-441",
        "status": "Approved, waiting for Betty",
        "browser_mode": "chrome",
        "device_id": "ab" * 8,
        "login": {"username": "kiln", "password": "stand-in"},
    }
    kept = client.post("/api/runs", headers=headers, json=body)
    assert kept.status_code == 400, kept.text
    assert kept.json()["detail"] == "A Chrome run keeps the login on this computer."
    unknown = client.post("/api/runs", headers=headers, json={**body, "bill_id": MISSING})
    assert unknown.status_code == 404, unknown.text
    assert unknown.json()["detail"] == "That bill is not on this business."


def test_a_check_counts_against_the_demo_cap(monkeypatch):
    import payrun

    monkeypatch.setattr(payrun, "_check", lambda *_args, **_kwargs: None)
    spec = {
        "intent": "check_payment",
        "mode": "demo",
        "business_id": "biz-kiln",
        "bill_id": "b-kiln-31",
        "wallet": "0x" + "ab" * 20,
        "max_runs": 1,
        "browser_cap": 0,
        "reserve_pay": lambda: ("wallet", None),
    }
    with pytest.raises(payrun.PayError) as refused:
        payrun.launch(object(), spec)
    assert refused.value.status == 429


def test_moving_a_pay_login_without_the_pin_clears_pay(monkeypatch, tmp_path):
    client, headers = _client(monkeypatch, tmp_path)
    made = client.post(f"/api/logins/{LOGIN}/policy", headers=headers, json={
        "host": "https://pay.kiln-harbor.example",
        "kind": "vendor",
    })
    assert made.status_code == 200, made.text
    mark_finished(client, headers)
    allowed = client.post(f"/api/logins/{LOGIN}/allow-pay", headers=headers, json={"payment_pin": _pin()})
    assert allowed.status_code == 200, allowed.text
    moved = client.post(f"/api/logins/{LOGIN}/policy", headers=headers, json={
        "host": "https://books.kiln-harbor.example",
        "kind": "vendor",
    })
    assert moved.status_code == 200, moved.text
    rows = client.get("/api/logins/policy", headers=headers).json()["policies"]
    row = next(item for item in rows if item["login_id"] == LOGIN)
    assert row["host"] == "books.kiln-harbor.example"
    assert row["pay_allowed"] == 0
    again = client.post(f"/api/logins/{LOGIN}/allow-pay", headers=headers, json={"payment_pin": _pin()})
    assert again.status_code == 200, again.text
    listed = client.get("/api/activity", headers=headers).json()["entries"]
    marks = [item for item in listed if item["action"] == "login_policy" and item["target"] == LOGIN]
    same = client.post(f"/api/logins/{LOGIN}/policy", headers=headers, json={
        "host": "https://books.kiln-harbor.example",
        "kind": "vendor",
    })
    assert same.status_code == 200, same.text
    kept = next(item for item in client.get("/api/logins/policy", headers=headers).json()["policies"] if item["login_id"] == LOGIN)
    assert kept["pay_allowed"] == 1
    later = client.get("/api/activity", headers=headers).json()["entries"]
    assert [item for item in later if item["action"] == "login_policy" and item["target"] == LOGIN] == marks


def test_a_vendor_with_no_login_is_named_skipped(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="demo")
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    skipped = client.post("/api/autopay/check", headers=headers, json={
        "vendor_id": VENDOR,
        "vendor_site": HOST,
        "browser_mode": "server",
        "bills": [],
    })
    assert skipped.status_code == 200, skipped.text
    assert skipped.json()["vendors"] == [{"vendor_id": VENDOR, "status": "skipped: no login"}]
    assert "id" not in skipped.json()


def test_an_agent_bill_refuses_another_payee_and_another_site(monkeypatch, tmp_path):
    import payrun
    from tests.termseal import digest

    client, headers = _client(monkeypatch, tmp_path)
    made = client.post("/api/agents/partners", headers=headers, json={
        "name": "Kiln Harbor Supply",
        "vendor_id": VENDOR,
        "vendor_name": "Kiln Harbor Clay",
        "saved_account": "KH-900",
        "login_id": "login-kiln-clay",
    })
    assert made.status_code == 200, made.text
    key = made.json()["key"]
    note = "INVOICE NO: KL-441\nFROM: Kiln Harbor Clay\nGlaze 46.15\nTotal 46.15"
    filed = client.post("/a2a", headers={"X-Agent-Key": key, "A2A-Version": "1.0"}, json={
        "jsonrpc": "2.0",
        "id": "1",
        "method": "SendMessage",
        "params": {"message": {"messageId": "m-kiln-1", "role": "ROLE_USER", "parts": [{"text": note}]}},
    })
    assert filed.status_code == 200, filed.text
    bill = client.get("/api/agents/inbox", headers=headers).json()["bills"][0]
    assert bill["invoice_number"] == "KL-441"
    assert bill["amount_cents"] == 4615
    site = "https://pay.kiln-harbor.example/bill"
    approved = client.post(f"/api/bills/{bill['id']}/act", headers=headers, json={
        "action": "approve",
        "payment_pin": _pin(),
        "amount_cents": bill["amount_cents"],
        "payee": "Kiln Harbor Clay",
        "invoice_number": bill["invoice_number"],
        "vendor_site": site,
        "base_rev": 1,
        "terms_digest": digest("Kiln Harbor Clay", bill["invoice_number"], site),
    })
    assert approved.status_code == 200, approved.text
    saved = client.post("/api/logins/login-kiln-clay/policy", headers=headers, json={
        "host": site,
        "kind": "vendor",
    })
    assert saved.status_code == 200, saved.text
    me = client.get("/api/me", headers=headers).json()
    spec = {
        "business_id": me["business_id"],
        "wallet": me["wallet"],
        "role": "owner",
        "mode": "self-hosted",
        "limit_cents": 100000,
        "approver_limit_cents": -1,
        "two_approval_cents": -1,
        "bill_id": bill["id"],
        "invoice_number": "KL-441",
        "amount_cents": 1,
        "payee": "Elsewhere Kiln Co",
        "vendor_site": "https://pay.elsewhere-kiln.example/bill",
        "terms_digest": digest("Kiln Harbor Clay", "KL-441", site),
        "bill_status": "Unpaid",
        "vendor_id": "v-other",
        "username": "kiln",
        "password": "stand-in",
        "browser_url": "http://browser.example",
        "browser_token": "browser-test-token",
        "browser_mode": "server",
    }
    database = client.app.state.box.db
    with pytest.raises(payrun.PayError) as wrong_payee:
        payrun._check(database, dict(spec))
    assert wrong_payee.value.status == 400
    assert wrong_payee.value.message == "This bill is paid to the vendor on file."
    moved = dict(spec)
    moved["payee"] = "Kiln Harbor Clay"
    with pytest.raises(payrun.PayError) as wrong_site:
        payrun._check(database, moved)
    assert wrong_site.value.status == 400
    assert wrong_site.value.message == "This bill is paid on the vendor's saved site."


def test_the_board_names_skipped_stopped_and_checked():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    script = r"""
import { autopayBoard, autopayContinues, autopayEndLabel } from "./static/js/autopay-queue.js";
const rows = autopayBoard([
  { vendor_id: "v-kiln-harbor", status: "skipped: no login" },
  { vendor_id: "v-reed-glass", status: "cancelled" },
  { vendor_id: "v-plume-glass", status: "paid" },
]);
const shown = rows.map((row) => `${row.vendor_id}: ${autopayEndLabel(row.status)}`);
if (shown.join("|") !== "v-kiln-harbor: skipped: no login|v-reed-glass: stopped|v-plume-glass: checked") {
  throw new Error(shown.join("|"));
}
for (const status of ["paid", "needs_review", "scheduled", "done", "failed", "cancelled", "timed_out", "expired", "interrupted"]) {
  if (!autopayContinues(status)) throw new Error(status);
}
if (autopayContinues("queued")) throw new Error("queued continues");
console.log("ok");
"""
    ran = call_js(root, script)
    assert ran.returncode == 0, ran.stderr
    assert ran.stdout.strip() == "ok"
    view = (root / "static/js/view.js").read_text(encoding="utf-8")
    assert 'class="autopay-status"' in view
    app = (root / "static/js/app.js").read_text(encoding="utf-8")
    settle = app[app.index("async function settleAutopay"):app.index("async function beginAutopay")]
    assert settle.index("S.autopayAdvanced = row.id") < settle.index("await ")
    cancel = app[app.index("async function autopayCancel"):app.index("async function payTest")]
    assert "S.autopayQueue = []" not in cancel
