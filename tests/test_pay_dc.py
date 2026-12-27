"""The server writes duplicate, vendor-change, and amount-off stops. The run body cannot aim them elsewhere."""

import hashlib

from tests.test_api import _agree_and_pin, _fresh, _sign_in

PIN = "482913"
PAY_KEYS = ("pay_site", "website", "account_number", "street", "city", "region", "postal", "country")


def _company(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _who, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    return client, headers


def _detail(response):
    body = response.json()["detail"]
    if isinstance(body, dict):
        return str(body.get("message") or "")
    return str(body)


def _alerts(client, headers, rule):
    rows = client.get("/api/alerts/security", headers=headers).json()["alerts"]
    return [row for row in rows if row["rule"] == rule]


def _bill(client, headers, bill_id, invoice, cents, vendor, site, payee, separate=False):
    from tests.termseal import attach

    body = attach({
        "kind": "bill",
        "id": bill_id,
        "iv": "iviviviviviviviv",
        "ciphertext": "Y2lwaGVydGV4dA==",
        "amount_cents": cents,
        "payee": payee,
        "invoice_number": invoice,
        "vendor_site": site,
        "pay_site": site,
        "vendor_id": vendor,
    })
    if separate:
        body["separate"] = True
        body["payment_pin"] = PIN
    made = client.post("/api/records", headers=headers, json=body)
    assert made.status_code == 200, made.text
    return made.json()


def _run(client, headers, bill_id, vendor_id, invoice, cents, site, payee):
    return client.post("/api/runs", headers=headers, json={
        "bill_id": bill_id,
        "vendor_id": vendor_id,
        "vendor_site": site,
        "amount_cents": cents,
        "payee": payee,
        "invoice_number": invoice,
        "status": "Approved, waiting for Betty",
        "browser_mode": "chrome",
        "device_id": "ab" * 8,
    })


def _fp(fields):
    text = "\n".join(str((fields or {}).get(key) or "").strip().lower() for key in PAY_KEYS)
    return hashlib.sha256(text.encode()).hexdigest()


def _vendor(client, headers, vendor_id, fields, digest, rev=None, pin=None):
    body = {
        "kind": "vendor",
        "id": vendor_id,
        "iv": "iviviviviviviviv",
        "ciphertext": "Y2lwaGVydGV4dA==",
        "pay_site": fields["pay_site"],
        "payment_fingerprint": digest,
        "activity": {"action": "vendor_create" if rev is None else "vendor_change", "target": vendor_id},
    }
    if pin is not None:
        body["payment_pin"] = pin
    if rev is None:
        sent = client.post("/api/records", headers=headers, json=body)
    else:
        body["base_rev"] = int(rev)
        sent = client.put(f"/api/records/{vendor_id}", headers=headers, json=body)
    assert sent.status_code == 200, sent.text
    return sent.json()


def test_two_spellings_of_one_invoice_block_until_the_owner_checks(monkeypatch, tmp_path):
    client, headers = _company(monkeypatch, tmp_path)
    vendor = "v-reed-4417"
    site = "https://pay.reed-loom.example/bill"
    payee = "Reed Loom Mill"
    first = _bill(client, headers, "b-reed-4417", "reed 4417", 6620, vendor, site, payee)
    assert first["rev"] >= 1
    assert _alerts(client, headers, "duplicate") == []
    from tests.termseal import attach

    asked = client.post("/api/records", headers=headers, json=attach({
        "kind": "bill",
        "id": "b-reed-4417b",
        "iv": "iviviviviviviviv",
        "ciphertext": "Y2lwaGVydGV4dA==",
        "amount_cents": 6620,
        "payee": payee,
        "invoice_number": "REED-4417",
        "vendor_site": site,
        "pay_site": site,
        "vendor_id": vendor,
    }))
    assert asked.status_code == 409, asked.text
    detail = asked.json()["detail"]
    assert detail["code"] == "same_invoice"
    assert detail["match"]["id"] == "b-reed-4417"
    assert detail["match"]["amount_cents"] == 6620
    missing = client.get("/api/records", headers=headers, params={"kind": "bill"})
    assert all(row["id"] != "b-reed-4417b" for row in missing.json()["records"])
    _bill(client, headers, "b-other-reed", "reed 4417", 6620, "v-other-reed", site, "Other Reed")
    assert _alerts(client, headers, "duplicate") == []
    _bill(client, headers, "b-reed-4417b", "REED-4417", 6620, vendor, site, payee, separate=True)
    assert _alerts(client, headers, "duplicate") == []
    saved = client.get("/api/activity", headers=headers).json()["entries"]
    answer = [row for row in saved if row["action"] == "bill_separate" and row["target"] == "b-reed-4417b"]
    assert len(answer) == 1
    assert answer[0]["details_ct"] == "b-reed-4417"
    other = _run(client, headers, "b-other-reed", "v-reed-4417", "reed 4417", 6620, site, "Other Reed")
    assert "Same invoice" not in _detail(other)
    lifted = _run(client, headers, "b-reed-4417b", vendor, "REED-4417", 6620, site, payee)
    assert "Same invoice" not in _detail(lifted)


def test_a_new_pay_host_blocks_the_run(monkeypatch, tmp_path):
    client, headers = _company(monkeypatch, tmp_path)
    vendor = "v-birch-6621"
    first = {
        "pay_site": "https://pay.birch-loom.example/in",
        "website": "https://birch-loom.example",
        "account_number": "BL-3375",
        "street": "12 Loom Street",
        "city": "Birch",
        "region": "ME",
        "postal": "04611",
        "country": "US",
    }
    second = {**first, "pay_site": "https://pay.birch-dock.example/in"}
    made = _vendor(client, headers, vendor, first, _fp(first))
    _bill(client, headers, "b-birch-6621", "BR-3375", 3375, vendor, first["pay_site"], "Birch Loom Supply")
    changed = _vendor(client, headers, vendor, second, _fp(second), made["rev"], PIN)
    assert changed["rev"] > made["rev"]
    rows = _alerts(client, headers, "vendor_changed")
    assert len(rows) == 1
    assert rows[0]["status"] == "open"
    assert "BL-3375" not in rows[0]["message"]
    assert "birch-loom" not in rows[0]["message"]
    assert "birch-dock" not in rows[0]["message"]
    refused = _run(
        client, headers, "b-birch-6621", vendor, "BR-3375", 3375, second["pay_site"], "Birch Loom Supply",
    )
    assert refused.status_code == 403
    assert "pay site or account changed" in _detail(refused)


def test_a_body_vendor_cannot_skip_the_stored_vendor_alert(monkeypatch, tmp_path):
    client, headers = _company(monkeypatch, tmp_path)
    vendor = "v-birch-6621"
    first = {
        "pay_site": "https://pay.birch-loom.example/in",
        "website": "https://birch-loom.example",
        "account_number": "BL-3375",
        "street": "12 Loom Street",
        "city": "Birch",
        "region": "ME",
        "postal": "04611",
        "country": "US",
    }
    second = {**first, "pay_site": "https://pay.birch-dock.example/in"}
    made = _vendor(client, headers, vendor, first, _fp(first))
    _bill(client, headers, "b-birch-6621", "BR-3375", 3375, vendor, first["pay_site"], "Birch Loom Supply")
    _vendor(client, headers, vendor, second, _fp(second), made["rev"], PIN)
    refused = _run(
        client, headers, "b-birch-6621", "v-other-birch", "OTHER-3375", 10, second["pay_site"], "Other Birch",
    )
    assert refused.status_code == 403
    assert "pay site or account changed" in _detail(refused)


def test_four_times_the_usual_amount_blocks(monkeypatch, tmp_path):
    client, headers = _company(monkeypatch, tmp_path)
    vendor = "v-pylon-2210"
    site = "https://pay.pylon-reed.example/bill"
    payee = "Pylon Reed Co"
    import server

    usual = 2210
    me = client.get("/api/me", headers=headers).json()
    for number in (1, 2, 3):
        bill_id = f"b-pylon-221{number}"
        _bill(client, headers, bill_id, f"PY-221{number}", usual, vendor, site, payee)
        server.app.state.box.db.append_activity(me["business_id"], me["wallet"], "bill_paid", bill_id, "", "")
    assert _alerts(client, headers, "amount_off") == []
    _bill(client, headers, "b-pylon-8840", "PY-8840", usual * 4, vendor, site, payee)
    rows = _alerts(client, headers, "amount_off")
    assert len(rows) == 1
    assert rows[0]["status"] == "open"
    assert "b-pylon-8840" in rows[0]["bill_ids"]
    assert "8840" not in rows[0]["message"]
    refused = _run(client, headers, "b-pylon-8840", "v-other-pylon", "PY-8840", usual * 4, site, payee)
    assert refused.status_code == 403
    assert "Amount is off" in _detail(refused)
