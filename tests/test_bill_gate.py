"""Bill routes refuse a wrong role, an old approval, a missing PIN, and a bill already paid."""

from eth_account import Account

from tests.termseal import attach
from tests.test_api import _act, _agree_and_pin, _bill, _fresh, _sign_in

PIN = "903156"
BILL = "b-rowan-5518"
AGENT = "ag-holm-7734"
PAYEE = "Rowan Glassworks"
INVOICE = "RG-5518"
SITE = "https://pay.rowan-glass.example/bill"
AMOUNT = 5518


def _desk(monkeypatch, tmp_path):
    key = "0x" + "91" * 32
    client = _fresh(monkeypatch, tmp_path, mode="self-hosted", owner=Account.from_key(key).address)
    _account, headers = _sign_in(client, key)
    _agree_and_pin(client, headers, PIN)
    made = _bill(
        client, headers, BILL,
        amount_cents=AMOUNT, payee=PAYEE, invoice_number=INVOICE, vendor_site=SITE,
    )
    me = client.get("/api/me", headers=headers).json()
    return client, headers, me, made


def _agent(database, business_id, status="Waiting approval"):
    with database.lock:
        database.conn.execute(
            """INSERT INTO agent_bills(
                   id, business_id, partner_id, vendor_id, invoice_number,
                   amount_cents, kind, status, reply_to, created_at, payable
               ) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
            (
                AGENT, business_id, "partner-holm", "vendor-holm", "HG-7734",
                7734, "site", status, "https://holm.example/a2a",
                "2026-12-23T00:00:00Z", 1,
            ),
        )
        database.conn.commit()


def _agent_act(client, headers, **over):
    from tests.termseal import digest
    body = {
        "action": "approve",
        "payment_pin": PIN,
        "amount_cents": 7734,
        "payee": "Holm Cedar",
        "invoice_number": "HG-7734",
        "vendor_site": "https://pay.holm-cedar.example/bill",
        "base_rev": 1,
    }
    body.update(over)
    if not str(body.get("terms_digest") or "").strip():
        body["terms_digest"] = digest(
            str(body.get("payee") or ""),
            str(body.get("invoice_number") or ""),
            str(body.get("vendor_site") or ""),
        )
    return client.post(f"/api/bills/{AGENT}/act", headers=headers, json=body)


def test_a_reader_cannot_approve(monkeypatch, tmp_path):
    client, headers, me, _made = _desk(monkeypatch, tmp_path)
    database = client.app.state.box.db
    database.conn.execute(
        "UPDATE members SET role='reader' WHERE business_id=? AND lower(wallet)=lower(?)",
        (me["business_id"], me["wallet"]),
    )
    database.conn.commit()
    refused = _act(
        client, headers, BILL, payment_pin=PIN, amount_cents=AMOUNT,
        payee=PAYEE, invoice_number=INVOICE, vendor_site=SITE,
    )
    assert refused.status_code == 403, refused.text
    assert refused.json()["detail"] == "Not allowed"
    assert database.conn.execute(
        "SELECT COUNT(*) AS n FROM activity WHERE action='bill_approve' AND target=?",
        (BILL,),
    ).fetchone()["n"] == 0


def test_an_old_approval_is_refused(monkeypatch, tmp_path):
    client, headers, _me, made = _desk(monkeypatch, tmp_path)
    changed = client.put(f"/api/records/{BILL}", headers=headers, json=attach({
        "iv": "rwiv5518rwiv5518",
        "ciphertext": "cm93YW4tZ2xhc3M=",
        "base_rev": made["rev"],
        "amount_cents": AMOUNT,
        "payee": PAYEE,
        "invoice_number": INVOICE,
        "vendor_site": SITE,
    }))
    assert changed.status_code == 200, changed.text
    restored = client.post(f"/api/records/{BILL}/restore", headers=headers, json={
        "snapshot": made["rev"], "payment_pin": PIN, "base_rev": changed.json()["rev"],
    })
    assert restored.status_code == 200, restored.text
    refused = _act(
        client, headers, BILL, payment_pin=PIN, amount_cents=AMOUNT,
        payee=PAYEE, invoice_number=INVOICE, vendor_site=SITE,
        base_rev=restored.json()["rev"],
    )
    assert refused.status_code == 400, refused.text
    assert refused.json()["detail"] == "This is not what was approved."


def test_a_missing_pin_is_refused(monkeypatch, tmp_path):
    client, headers, _me, _made = _desk(monkeypatch, tmp_path)
    refused = _act(
        client, headers, BILL, payment_pin="", amount_cents=AMOUNT,
        payee=PAYEE, invoice_number=INVOICE, vendor_site=SITE,
    )
    assert refused.status_code == 400, refused.text
    assert refused.json()["detail"] == "Enter your payment PIN."
    database = client.app.state.box.db
    assert database.conn.execute(
        "SELECT COUNT(*) AS n FROM activity WHERE action='bill_approve' AND target=?",
        (BILL,),
    ).fetchone()["n"] == 0


def test_a_paid_bill_cannot_be_approved_again(monkeypatch, tmp_path):
    client, headers, me, made = _desk(monkeypatch, tmp_path)
    database = client.app.state.box.db
    run_id = database.create_run(me["business_id"], BILL, me["wallet"], made["rev"], False)
    assert run_id
    database.update_run(run_id, status="paid")
    refused = _act(
        client, headers, BILL, payment_pin=PIN, amount_cents=AMOUNT,
        payee=PAYEE, invoice_number=INVOICE, vendor_site=SITE,
    )
    assert refused.status_code == 400, refused.text
    assert refused.json()["detail"] == "This bill is already paid."
    assert database.conn.execute(
        "SELECT COUNT(*) AS n FROM activity WHERE action='bill_approve' AND target=?",
        (BILL,),
    ).fetchone()["n"] == 0


def test_an_agent_bill_uses_the_real_facts(monkeypatch, tmp_path):
    client, headers, me, _made = _desk(monkeypatch, tmp_path)
    database = client.app.state.box.db
    _agent(database, me["business_id"])
    held = database.set_agent_bill_status(
        me["business_id"], AGENT, "Approved, waiting for Betty",
        role="reader", pin_ok=False, rev=1, approved_rev=4,
    )
    assert held == ""
    assert database.agent_bill(me["business_id"], AGENT)["status"] == "Waiting approval"
    stale = _agent_act(client, headers, base_rev=4)
    assert stale.status_code == 409, stale.text
    assert database.agent_bill(me["business_id"], AGENT)["status"] == "Waiting approval"
    missing = _agent_act(client, headers, payment_pin="")
    assert missing.status_code == 400, missing.text
    assert missing.json()["detail"] == "Enter your payment PIN."
    assert database.agent_bill(me["business_id"], AGENT)["status"] == "Waiting approval"
    approved = _agent_act(client, headers)
    assert approved.status_code == 200, approved.text
    assert database.agent_bill(me["business_id"], AGENT)["status"] == "Approved, waiting for Betty"
    import agents_a2a
    agents_a2a.on_browser_paid(
        database,
        {"bill_id": AGENT, "business_id": me["business_id"], "role": "owner", "rev": 1},
        {"paid_date": "2026-12-23", "conf_number": "HG-7734"},
    )
    assert database.agent_bill(me["business_id"], AGENT)["status"] == "Paid"
    again = _agent_act(client, headers)
    assert again.status_code == 400, again.text
    assert again.json()["detail"] == "This bill is already paid."
    assert database.agent_bill(me["business_id"], AGENT)["status"] == "Paid"
