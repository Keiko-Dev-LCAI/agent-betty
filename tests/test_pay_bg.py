"""A vendor payment change raises a fresh alert until an owner checks that fingerprint."""

import hashlib
import json
import subprocess
from pathlib import Path

from tests.buildnum import build_number
from tests.test_api import _agree_and_pin, _fresh, _sign_in

ROOT = Path(__file__).resolve().parents[1]
VENDOR = "v-kelp-73015"
PIN = "482913"
CIPHER = "a2VscC1wYXktNzMwMTU="
KEYS = ("pay_site", "website", "account_number", "street", "city", "region", "postal", "country")
BASE = {
    "pay_site": "https://pay.kelp-harbor.example/bill",
    "website": "https://kelp-harbor.example",
    "account_number": "44190019",
    "street": "18 Moss Lane",
    "city": "Harbor",
    "region": "ME",
    "postal": "04609",
    "country": "US",
}
ACCOUNT = {**BASE, "account_number": "44190020"}
AS_SITE = {**ACCOUNT, "pay_site": ACCOUNT["website"]}


def _text(vendor):
    return "\n".join(str((vendor or {}).get(key) or "").strip().lower() for key in KEYS)


def _fp(vendor):
    return hashlib.sha256(_text(vendor).encode()).hexdigest()


def _owner(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _who, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    return client, headers


def _detail(response):
    body = response.json()["detail"]
    if isinstance(body, dict):
        return str(body.get("message") or "")
    return str(body)


def _changed(client, headers):
    rows = client.get("/api/alerts/security", headers=headers).json()["alerts"]
    return [row for row in rows if row["rule"] == "vendor_changed"]


def _stored(client, headers):
    import server
    business_id = client.get("/api/me", headers=headers).json()["business_id"]
    box = server.app.state.box.db
    return box.vendor_pay(business_id, VENDOR), box.record(business_id, VENDOR)["ciphertext"]


def _create(client, headers, digest):
    made = client.post("/api/records", headers=headers, json={
        "kind": "vendor",
        "id": VENDOR,
        "iv": "iviviviviviviviv",
        "ciphertext": CIPHER,
        "pay_site": BASE["pay_site"],
        "payment_fingerprint": digest,
        "activity": {"action": "vendor_create", "target": VENDOR},
    })
    assert made.status_code == 200, made.text
    return made.json()


def _put(client, headers, rev, digest, cipher, pin=None, fields=None):
    body = {
        "iv": "iviviviviviv2222",
        "ciphertext": cipher,
        "pay_site": (fields or BASE)["pay_site"],
        "payment_fingerprint": digest,
        "activity": {"action": "vendor_change", "target": VENDOR},
        "base_rev": int(rev),
    }
    if pin is not None:
        body["payment_pin"] = pin
    sent = client.put(f"/api/records/{VENDOR}", headers=headers, json=body)
    return sent


def _anchor_bill(client, headers):
    import server

    me = client.get("/api/me", headers=headers).json()
    from tests.termseal import digest

    server.app.state.box.db.put_bill_terms(me["business_id"], "b-kelp-73015", 1, {
        "amount_cents": 1200,
        "terms_digest": digest("Kelp Harbor Supply", "KH-73015", BASE["pay_site"]),
        "vendor_id": VENDOR,
        "due_date": "",
    })


def _run(client, headers, vendor_id=VENDOR):
    return client.post("/api/runs", headers=headers, json={
        "bill_id": "b-kelp-73015",
        "vendor_id": vendor_id,
        "vendor_site": "https://pay.kelp-harbor.example/bill",
        "amount_cents": 1200,
        "payee": "Kelp Harbor Supply",
        "invoice_number": "KH-73015",
        "status": "Approved, waiting for Betty",
        "browser_mode": "chrome",
        "device_id": "cd" * 8,
    })


def _silence(client, headers):
    saved = client.post("/api/settings/rules", headers=headers, json={
        "payment_pin": PIN,
        "rules": {"vendor_changed": {"on": False, "threshold": 0}},
        "details_iv": "iviviviviv",
        "details_ct": "cipher-ok",
    })
    assert saved.status_code == 200, saved.text


def test_account_digits_then_pay_site_each_raise_an_alert(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    _silence(client, headers)
    base, account, site = _fp(BASE), _fp(ACCOUNT), _fp(AS_SITE)
    assert base != account != site
    made = _create(client, headers, base)
    pay, _cipher = _stored(client, headers)
    assert pay == {"fingerprint": base, "pending": ""}
    assert _changed(client, headers) == []
    same = _put(client, headers, made["rev"], base, "c2FtZS1wYXktNzMwMTU=")
    assert same.status_code == 200, same.text
    pay, cipher = _stored(client, headers)
    assert pay["fingerprint"] == base and pay["pending"] == ""
    assert cipher == "c2FtZS1wYXktNzMwMTU="
    blocked = _put(client, headers, same.json()["rev"], account, "bm9waW4tNzMwMTU=")
    assert blocked.status_code == 400
    assert _detail(blocked) == "Enter your payment PIN."
    pay, cipher = _stored(client, headers)
    assert cipher == "c2FtZS1wYXktNzMwMTU="
    assert pay["pending"] == ""
    assert _changed(client, headers) == []
    wrong = _put(client, headers, same.json()["rev"], account, "d3JvbmctNzMwMTU=", "135790")
    assert wrong.status_code == 403
    assert _detail(wrong) == "Wrong payment PIN."
    pay, cipher = _stored(client, headers)
    assert cipher == "c2FtZS1wYXktNzMwMTU="
    assert _changed(client, headers) == []
    changed = _put(client, headers, same.json()["rev"], account, "YWNjb3VudC03MzAxNQ==", PIN, ACCOUNT)
    assert changed.status_code == 200, changed.text
    rows = _changed(client, headers)
    assert len(rows) == 1
    assert rows[0]["status"] == "open"
    assert rows[0]["severity"] == "critical"
    assert rows[0]["vendor_id"] == VENDOR
    assert rows[0]["message"] == "A vendor pay site or account changed. Payment is blocked until an Owner checks this."
    assert "44190019" not in rows[0]["message"]
    assert "44190020" not in rows[0]["message"]
    pay, cipher = _stored(client, headers)
    assert pay == {"fingerprint": base, "pending": account}
    assert cipher == "YWNjb3VudC03MzAxNQ=="
    _anchor_bill(client, headers)
    refused = _run(client, headers)
    assert refused.status_code == 403
    assert "pay site or account changed" in _detail(refused)
    other = _run(client, headers, "v-other-73015")
    assert other.status_code == 403
    assert "pay site or account changed" in _detail(other)
    missed = client.post(f"/api/alerts/security/{rows[0]['id']}", headers=headers, json={"action": "checked", "payment_pin": "135790"})
    assert missed.status_code == 403
    assert _changed(client, headers)[0]["status"] == "open"
    checked = client.post(f"/api/alerts/security/{rows[0]['id']}", headers=headers, json={"action": "checked", "payment_pin": PIN})
    assert checked.status_code == 200, checked.text
    pay, _cipher = _stored(client, headers)
    assert pay == {"fingerprint": account, "pending": ""}
    assert _changed(client, headers)[0]["status"] == "checked"
    lifted = _run(client, headers)
    assert "pay site or account changed" not in _detail(lifted)
    again = _put(client, headers, changed.json()["rev"], site, "c2l0ZS03MzAxNQ==", PIN, AS_SITE)
    assert again.status_code == 200, again.text
    rows = _changed(client, headers)
    assert len(rows) == 2
    assert {row["status"] for row in rows} == {"checked", "open"}
    assert rows[0]["id"] != rows[1]["id"]
    pay, _cipher = _stored(client, headers)
    assert pay == {"fingerprint": account, "pending": site}
    refused = _run(client, headers)
    assert refused.status_code == 403
    assert "pay site or account changed" in _detail(refused)
    for row in _changed(client, headers):
        assert "44190019" not in row["message"]
        assert "44190020" not in row["message"]


def test_two_changes_before_a_check_share_one_alert(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    base, account, site = _fp(BASE), _fp(ACCOUNT), _fp(AS_SITE)
    made = _create(client, headers, base)
    first = _put(client, headers, made["rev"], account, "Zmlyc3QtNzMwMTU=", PIN, ACCOUNT)
    assert first.status_code == 200, first.text
    opened = _changed(client, headers)
    assert len(opened) == 1
    second = _put(client, headers, first.json()["rev"], site, "c2Vjb25kLTczMDE1", PIN, AS_SITE)
    assert second.status_code == 200, second.text
    rows = _changed(client, headers)
    assert len(rows) == 1
    assert rows[0]["id"] == opened[0]["id"]
    assert rows[0]["status"] == "open"
    pay, _cipher = _stored(client, headers)
    assert pay == {"fingerprint": base, "pending": site}
    back = _put(client, headers, second.json()["rev"], base, "cmV2ZXJ0LTczMDE1")
    assert back.status_code == 200, back.text
    pay, _cipher = _stored(client, headers)
    assert pay == {"fingerprint": base, "pending": ""}
    assert _changed(client, headers)[0]["status"] == "open"
    checked = client.post(f"/api/alerts/security/{rows[0]['id']}", headers=headers, json={"action": "checked", "payment_pin": PIN})
    assert checked.status_code == 200, checked.text
    pay, _cipher = _stored(client, headers)
    assert pay == {"fingerprint": base, "pending": ""}


def test_a_blank_fingerprint_is_a_legacy_write(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    made = client.post("/api/records", headers=headers, json={
        "kind": "vendor",
        "id": VENDOR,
        "iv": "iviviviviviviviv",
        "ciphertext": CIPHER,
        "pay_site": BASE["pay_site"],
        "activity": {"action": "vendor_create", "target": VENDOR},
    })
    assert made.status_code == 200, made.text
    pay, cipher = _stored(client, headers)
    assert pay is None
    assert cipher == CIPHER
    kept = client.put(f"/api/records/{VENDOR}", headers=headers, json={
        "iv": "iviviviviviv2222",
        "ciphertext": "bGVnYWN5LTczMDE1",
        "activity": {"action": "vendor_change", "target": VENDOR},
        "base_rev": made.json()["rev"],
    })
    assert kept.status_code == 200, kept.text
    pay, cipher = _stored(client, headers)
    assert pay is None
    assert cipher == "bGVnYWN5LTczMDE1"
    assert _changed(client, headers) == []
    bad = client.put(f"/api/records/{VENDOR}", headers=headers, json={
        "iv": "iviviviviviv3333",
        "ciphertext": "YmFkLTczMDE1",
        "payment_fingerprint": "not-a-fingerprint",
        "activity": {"action": "vendor_change", "target": VENDOR},
        "base_rev": kept.json()["rev"],
    })
    assert bad.status_code == 400
    assert _detail(bad) == "That payment fingerprint is not valid."
    pay, cipher = _stored(client, headers)
    assert pay is None
    assert cipher == "bGVnYWN5LTczMDE1"


def test_payment_fingerprint_matches_the_page():
    messy = {
        "pay_site": " HTTPS://Pay.Kelp-Harbor.example/Bill ",
        "website": "https://kelp-harbor.example",
        "account_number": " 44190019 ",
        "street": "18 Moss Lane",
        "city": " Harbor ",
        "region": "me",
        "postal": "04609",
        "country": "US",
        "tax_id": "this-field-is-not-part-of-the-hash",
    }
    plain = {
        "pay_site": "https://pay.kelp-harbor.example/bill",
        "website": "https://kelp-harbor.example",
        "account_number": "44190019",
        "street": "18 moss lane",
        "city": "harbor",
        "region": "ME",
        "postal": "04609",
        "country": "us",
    }
    assert _fp(messy) == _fp(plain)
    ran = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        ["node", str(ROOT / "tests" / "vendor-fp-check.mjs"), json.dumps(messy)],  # noqa: S607  the program name is a fixed tool, not a request value
        capture_output=True,
        text=True,
        check=False,
    )
    assert ran.returncode == 0, ran.stderr
    heard = json.loads(ran.stdout)
    assert heard["text"] == _text(messy)
    assert heard["hash"] == _fp(messy)
    page = (ROOT / "static/js/app.js").read_text()
    assert f'import {{ paymentFingerprint }} from "./vendorpay.js?v={build_number()}";' in page
    assert "async function commitVendor(" in page
    assert 'await commitVendor(next, existing, { action: "vendor_change", target: next.id })' in page
    assert 'await commitVendor(vendor, null, { action: "vendor_create", target: id })' in page
    assert page.count("await commitVendor(vendor, prev,") == 2
    assert 'await commitVendor(next, prev.id ? prev : null,' in page
    assert "const watched = [" not in page
    assert "body.payment_fingerprint = obj.payment_fp" in page
    assert "vendor.payment_fp || await paymentFingerprint" not in page
    alerts = (ROOT / "static/js/alerts.js").read_text()
    assert "if (fp && approved && fp === approved) continue;" not in alerts
    assert "const stamp = fp ?" not in alerts
    assert 'row.rule === "amount_off"' in alerts


def test_old_fingerprint_and_new_account_stops_payment(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    base, account = _fp(BASE), _fp(ACCOUNT)
    assert base != account
    _create(client, headers, base)
    _anchor_bill(client, headers)
    sent = client.post("/api/runs", headers=headers, json={
        "bill_id": "b-kelp-73015",
        "vendor_id": VENDOR,
        "vendor_site": BASE["pay_site"],
        "amount_cents": 1200,
        "payee": "Kelp Harbor Supply",
        "invoice_number": "KH-73015",
        "status": "Approved, waiting for Betty",
        "browser_mode": "chrome",
        "device_id": "cd" * 8,
        "payment_fingerprint": account,
    })
    assert sent.status_code == 403
    assert "pay site or account changed" in _detail(sent)
    rows = _changed(client, headers)
    assert len(rows) == 1
    assert rows[0]["status"] == "open"
    assert rows[0]["vendor_id"] == VENDOR
    pay, cipher = _stored(client, headers)
    assert pay == {"fingerprint": base, "pending": account}
    assert cipher == CIPHER
    assert client.get("/api/runs", headers=headers).json()["runs"] == []


def test_approver_cannot_rewrite_a_vendor(monkeypatch, tmp_path):
    from tests.test_f2 import _approver

    client, headers = _owner(monkeypatch, tmp_path)
    base = _fp(BASE)
    made = _create(client, headers, base)
    biz = client.get("/api/me", headers=headers).json()["business_id"]
    _member, aheaders = _approver(client, headers, biz)
    sent = _put(client, aheaders, made["rev"], base, "bm90LW93bmVy", PIN)
    assert sent.status_code == 403
    assert _detail(sent) == "Owner only"
    pay, cipher = _stored(client, headers)
    assert pay == {"fingerprint": base, "pending": ""}
    assert cipher == CIPHER
    assert _changed(client, headers) == []
