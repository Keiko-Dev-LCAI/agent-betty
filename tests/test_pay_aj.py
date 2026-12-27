"""A pay and an auto-approve read the saved bill, not the vendor in the request."""

from eth_account import Account

from tests.test_api import _agree_and_pin, _fresh, _sign_in

PIN = "482913"
VENDOR = "v-quarry"
OTHER = "v-slate-kiln"
SITE = "https://pay.quarry-glass.example/in"
ACCOUNT = "QG-4418"
PAYEE = "Quarry Glass Co"


def _owner(monkeypatch, tmp_path):
    key = "0x" + "b4" * 32
    client = _fresh(monkeypatch, tmp_path, mode="self-hosted", owner=Account.from_key(key).address)
    _who, headers = _sign_in(client, key)
    _agree_and_pin(client, headers, PIN)
    return client, headers


def _save(client, headers, bill_id, invoice, cents, vendor=VENDOR, due="2026-11-18"):
    from tests.termseal import attach

    return client.post("/api/records", headers=headers, json=attach({
        "kind": "bill",
        "id": bill_id,
        "iv": "iviviviviviviviv",
        "ciphertext": "Y2lwaGVydGV4dA==",
        "activity": {"action": "bill_add", "target": bill_id},
        "terms": {
            "amount_cents": cents,
            "payee": PAYEE,
            "invoice_number": invoice,
            "pay_site": SITE,
            "vendor_site": SITE,
            "account_number": ACCOUNT,
            "vendor_id": vendor,
            "due_date": due,
        },
    }))


def _duplicate_rule(client, headers, on):
    saved = client.post("/api/settings/rules", headers=headers, json={
        "payment_pin": PIN,
        "rules": {"duplicate": {"on": on, "threshold": 7}},
        "details_iv": "iviviviviv",
        "details_ct": "cipher-ok",
    })
    assert saved.status_code == 200, saved.text


def test_same_invoice_blocks_a_pay_when_the_body_names_another_invoice(monkeypatch, tmp_path):
    """A pair already on file still blocks pay from the saved invoice, not the request."""
    client, headers = _owner(monkeypatch, tmp_path)
    _duplicate_rule(client, headers, False)
    first = _save(client, headers, "bill-quarry-7731", "QG-7731", 18440)
    assert first.status_code == 200, first.text
    second = _save(client, headers, "bill-slate-2290", "qg-7731", 22150)
    assert second.status_code == 200, second.text
    _duplicate_rule(client, headers, True)
    started = client.post("/api/runs", headers=headers, json={
        "bill_id": "bill-slate-2290",
        "vendor_id": OTHER,
        "amount_cents": 960,
        "invoice_number": "QG-8804",
        "payee": "Slate Kiln",
        "status": "Approved, waiting for Betty",
    })
    assert started.status_code == 403, started.text
    assert "Same invoice" in started.text


def test_an_open_vendor_alert_follows_the_saved_vendor(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    me = client.get("/api/me", headers=headers).json()
    made = _save(client, headers, "bill-quarry-8804", "QG-8804", 960)
    assert made.status_code == 200, made.text
    client.app.state.box.db.add_security_alert(
        me["business_id"], "critical", "vendor_changed",
        "A vendor pay site or account changed.",
        me["wallet"], VENDOR, "",
    )
    started = client.post("/api/runs", headers=headers, json={
        "bill_id": "bill-quarry-8804",
        "vendor_id": OTHER,
        "amount_cents": 960,
        "invoice_number": "QG-8804",
        "payee": PAYEE,
        "status": "Approved, waiting for Betty",
    })
    assert started.status_code == 403, started.text
    assert "pay site or account changed" in started.text


def test_auto_uses_the_saved_vendor_not_the_request(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    made = _save(client, headers, "bill-quarry-4418", "QG-4418", 18440)
    assert made.status_code == 200, made.text
    rule = client.post("/api/autoapprove", headers=headers, json={
        "vendor_id": OTHER,
        "max_cents": 500000,
        "lead_days": 1,
        "pay_site": SITE,
        "account_number": ACCOUNT,
        "payee": PAYEE,
        "payment_pin": PIN,
        "on": True,
    })
    assert rule.status_code == 200, rule.text
    applied = client.post("/api/bills/bill-quarry-4418/auto", headers=headers, json={
        "vendor_id": OTHER,
        "payment_pin": PIN,
        "amount_cents": 1,
        "pay_site": "https://pay.slate-kiln.example/in",
        "account_number": "SK-2290",
        "payee": "Slate Kiln",
        "invoice_number": "SK-2290",
    })
    assert applied.status_code == 422, applied.text
    assert applied.json()["detail"] == "That request was not valid: vendor_id"
    clean = client.post("/api/bills/bill-quarry-4418/auto", headers=headers, json={"payment_pin": PIN})
    assert clean.status_code == 200, clean.text
    body = clean.json()
    assert body["applied"] is False
    assert body["reason"] == "inactive"
