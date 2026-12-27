"""Companies saved before the sign-in host table still open on the new code."""

import payrun
from tests.bzutil import call_js, js_dir
from tests.test_api import _agree_and_pin, _bill as save_bill, _fresh, _sign_in

VENDOR = "v-old-harbor"
HOST = "https://pay.old-harbor.example/bills"
PINNED = "login.old-harbor.example"
GOOD = "b-old-good"
HIGH = "b-old-high"
BARE = "b-old-bare"


def _pin():
    return _agree_and_pin.__defaults__[0]


def _client(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    return client, headers


def _save(client, headers, bill_id, cents, invoice, due):
    save_bill(
        client, headers, bill_id,
        amount_cents=cents,
        payee="Old Harbor Supply",
        invoice_number=invoice,
        vendor_id=VENDOR,
        vendor_site=HOST,
        due_date=due,
    )


def _check(client, headers):
    return client.post("/api/autopay/check", headers=headers, json={
        "vendor_id": VENDOR,
        "vendor_site": HOST,
        "browser_mode": "chrome",
        "device_id": "ab" * 8,
        "today": "2031-06-02",
        "sign_in_hosts": [PINNED],
        "login": {"username": "harbor", "password": "stand-in"},
        "bills": [
            {"id": GOOD, "amount_cents": 1, "amount_off": False, "invoice_number": "OH-510", "due_date": "2026-01-01"},
            {"id": HIGH, "amount_cents": 1, "amount_off": False, "invoice_number": "OH-880", "due_date": "2026-01-01"},
            {"id": BARE, "amount_cents": 1, "amount_off": False, "invoice_number": "OH-000", "due_date": "2026-01-01"},
        ],
    })


def test_an_old_company_keeps_the_other_bills_when_one_has_no_terms(monkeypatch, tmp_path):
    client, headers = _client(monkeypatch, tmp_path)
    database = client.app.state.box.db
    me = client.get("/api/me", headers=headers).json()
    for number, bill_id in enumerate(("b-old-paid-1", "b-old-paid-2", "b-old-paid-3"), start=1):
        _save(client, headers, bill_id, 4000, f"OH-40{number}", f"2026-08-0{number}")
        database.append_activity(me["business_id"], me["wallet"], "bill_paid", bill_id, "", "")
    _save(client, headers, GOOD, 4200, "OH-510", "2026-11-03")
    _save(client, headers, HIGH, 20000, "OH-880", "2026-11-06")
    _save(client, headers, BARE, 4200, "OH-000", "2026-11-09")
    database.clear_bill_terms(me["business_id"], BARE)
    assert database.bill_terms(me["business_id"], BARE) is None
    assert database.record(me["business_id"], BARE)["kind"] == "bill"
    listed = client.get("/api/logins/policy", headers=headers).json()["sign_in_hosts"]
    assert PINNED not in [row["host"] for row in listed]
    captured = {}

    def grab(_db, spec):
        captured["hosts"] = list(spec.get("sign_in_hosts") or [])
        captured["bills"] = [
            {"id": bill["id"], "amount_off": bill["amount_off"], "amount_cents": bill["amount_cents"]}
            for bill in spec.get("bills") or []
        ]
        return {"id": "run-old-harbor", "status": "queued", "steps": []}

    monkeypatch.setattr(payrun, "launch", grab)
    posted = _check(client, headers)
    assert posted.status_code == 200, posted.text
    body = posted.json()
    assert body["vendors"] == [{"vendor_id": VENDOR, "status": "queued"}]
    assert body["not_checked"] == [{
        "id": BARE,
        "status": "not checked",
        "reason": "This bill has no stored amount.",
        "what_to_do": "Open the bill and save the amount, then check this vendor again.",
    }]
    assert captured["hosts"] == []
    by_id = {row["id"]: row for row in captured["bills"]}
    assert set(by_id) == {GOOD, HIGH}
    assert by_id[GOOD]["amount_off"] is False
    assert by_id[GOOD]["amount_cents"] == 4200
    assert by_id[HIGH]["amount_off"] is True
    assert by_id[HIGH]["amount_cents"] == 20000
    handed = client.post(f"/api/logins/{VENDOR}/policy", headers=headers, json={
        "payment_pin": _pin(),
        "vendor_id": VENDOR,
        "sign_in_host": f"https://{PINNED}/start",
    })
    assert handed.status_code == 200, handed.text
    assert handed.json()["sign_in_hosts"] == [PINNED]
    again = _check(client, headers)
    assert again.status_code == 200, again.text
    assert captured["hosts"] == [PINNED]
    hosts = client.get("/api/logins/policy", headers=headers).json()["sign_in_hosts"]
    assert {"subject_kind": "vendor", "subject_id": VENDOR, "host": PINNED} in [
        {"subject_kind": row["subject_kind"], "subject_id": row["subject_id"], "host": row["host"]}
        for row in hosts
    ]


def test_a_saved_host_waits_until_the_server_lists_it(tmp_path):
    script = r"""
import { signInHosts } from "./view.js";
const vendor = { id: "v-old-harbor", sign_in_hosts: ["https://login.old-harbor.example/start"] };
const waiting = signInHosts({ me: { effective_role: "owner" }, serverSignInHosts: [] }, vendor);
if (!waiting.includes("login.old-harbor.example")) throw new Error("missing host");
if (!waiting.includes("Not allowed yet")) throw new Error("not marked waiting");
if (waiting.includes("remove-sign-host")) throw new Error("shown as allowed");
if (!waiting.includes("hand-over-sign-host")) throw new Error("no handover");
const allowed = signInHosts({
  me: { effective_role: "owner" },
  serverSignInHosts: [{ subject_kind: "vendor", subject_id: "v-old-harbor", host: "login.old-harbor.example" }],
}, vendor);
if (!allowed.includes("remove-sign-host")) throw new Error("server host not allowed");
if (allowed.includes("Not allowed yet")) throw new Error("still waiting");
if (allowed.includes("hand-over-sign-host")) throw new Error("handover after the server has it");
const hidden = signInHosts({ me: { effective_role: "approver" }, serverSignInHosts: [] }, vendor);
if (hidden) throw new Error("approver sees hosts");
process.stdout.write("ok");
"""
    done = call_js(js_dir(tmp_path), script)
    assert done.returncode == 0, done.stderr or done.stdout
    assert done.stdout == "ok"
