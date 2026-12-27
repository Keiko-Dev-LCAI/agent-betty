"""A wrong type, a bad host, and a number that cannot be read stay client errors."""

from fastapi.testclient import TestClient

from hosts import page_host
from lightchain import job_milli
from markpaid import parse_amount_cents
from paygate import UNREAD_AMOUNT, cents_in, pay_gate
from tests.bzutil import call_js, js_dir
from tests.test_api import _agree_and_pin, _fresh, _sign_in

PIN = "482913"
CIPHER = "Y2lwaGVydGV4dA=="
IV = "iviviviviviviviv"
SITE = "Say which pay site this vendor uses."
USERINFO = "https://billing.example.test@pay.other.test/x"


def _quiet(monkeypatch, tmp_path):
    made = _fresh(monkeypatch, tmp_path)
    made.close()
    import server
    return TestClient(server.app, raise_server_exceptions=False)


def test_wrong_field_types_never_crash(monkeypatch, tmp_path):
    """The 13 matrix routes, plus a kind object, a true amount, and a vendor id list."""
    client = _quiet(monkeypatch, tmp_path)
    cases = [("/api/records", {"kind": kind, "vendor_id": ["v-1"]}) for kind in (
        "file", "vendor", "bill", "event", "login",
    )]
    cases.extend([
        ("/api/records", {"kind": {"bad": True}}),
        ("/api/records", {"kind": "bill", "amount_cents": True}),
        ("/api/records", {"kind": "vendor", "pay_site": ["["]}),
        ("/api/bills/b-fr/act", {"action": "request", "amount_cents": True}),
        ("/api/bills/b-fr/act", {"action": "approve", "vendor_id": ["v-1"]}),
        ("/api/bills/b-fr/act", {"action": "mark_hand", "pay_site": ["["]}),
        ("/api/alerts/security/a-fr", {"action": ["clear"]}),
        ("/api/settings/rules", {"rules": ["due_soon"]}),
        ("/api/autopay/check", {"vendor_id": ["v-1"]}),
        ("/api/logins/login-fr/policy", {"kind": {"bad": True}}),
        ("/api/runs", {"bill_id": ["b-fr"], "amount_cents": True}),
        ("/api/records/b-fr/restore", {"snapshot": ["1"], "base_rev": 1}),
    ])
    assert len(cases) >= 13
    for path, body in cases:
        sent = client.post(path, json=body)
        assert 400 <= sent.status_code < 500, (path, sent.status_code, sent.text)
    client.close()


def test_a_bad_pay_site_is_refused_when_saved(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _who, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    for site in ("https://[::1", "https://a\\b@c", USERINFO, "https://[x"):
        sent = client.post("/api/records", headers=headers, json={
            "kind": "vendor", "iv": IV, "ciphertext": CIPHER, "pay_site": site,
        })
        assert sent.status_code == 400, (site, sent.status_code, sent.text)
        assert sent.json()["detail"] == SITE
    made = client.post("/api/records", headers=headers, json={
        "kind": "vendor", "id": "v-fr", "iv": IV, "ciphertext": CIPHER,
        "pay_site": "https://pay.example/desk",
    })
    assert made.status_code == 200, made.text
    changed = client.put("/api/records/v-fr", headers=headers, json={
        "iv": IV, "ciphertext": CIPHER, "pay_site": USERINFO, "base_rev": made.json()["rev"],
    })
    assert changed.status_code == 400, changed.text
    assert changed.json()["detail"] == SITE
    client.close()


def test_restore_with_a_list_is_not_a_crash(monkeypatch, tmp_path):
    client = _quiet(monkeypatch, tmp_path)
    _who, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    sent = client.post("/api/backup/restore", headers=headers, json={"file": ["["]})
    assert sent.status_code < 500, sent.text
    client.close()


def test_page_host_is_empty_on_a_bad_address():
    assert page_host("https://[x") == ""
    assert page_host("https://[::1") == ""
    assert page_host("https://a\\b@c") == ""
    assert page_host(USERINFO) == ""
    assert page_host("https://pay.example/x") == "pay.example"


def test_an_old_userinfo_site_shows_the_real_host(tmp_path):
    done = call_js(js_dir(tmp_path), """
import { hostOf } from "./format.js";
const stored = "https://billing.example.test@pay.other.test/x";
const host = hostOf(stored);
const checks = {
  real: host === "pay.other.test",
  noAt: !host.includes("@"),
  slash: hostOf("https://a\\\\b@c") === "",
  bracket: hostOf("https://[::1") === "",
  www: hostOf("https://www.pay.example/x") === "pay.example",
  plain: hostOf("pay.example") === "pay.example",
};
if (Object.values(checks).some((ok) => !ok)) {
  process.stderr.write(host + " " + JSON.stringify(checks));
  process.exit(2);
}
process.stdout.write(host);
""")
    assert done.returncode == 0, done.stderr or done.stdout
    assert done.stdout.strip() == "pay.other.test"


def test_a_huge_euro_amount_stops_by_name():
    huge = "€" + ("9" * 6000)
    assert cents_in(huge) == []
    assert parse_amount_cents(huge) is None
    assert cents_in("$" + ("1" * 6000)) == []
    assert parse_amount_cents("$" + ("1" * 6000)) is None
    assert parse_amount_cents("$12.00") == 1200
    assert parse_amount_cents("1.234,56") == 123456
    assert parse_amount_cents("12,50") == 1250
    assert parse_amount_cents("12.5") == 1250
    assert parse_amount_cents("1.234") is None
    assert parse_amount_cents("1,234") == 123400
    assert parse_amount_cents("1,23.45") is None
    assert cents_in("1.234") == []
    assert cents_in("12,50") == [1250]
    assert cents_in("$1,234.56") == [123456]
    gate = pay_gate(
        {
            "host": "pay.example",
            "url": "https://pay.example/review",
            "title": "Review",
            "fields": [],
            "buttons": [{"ref": "pay", "text": "Pay now", "type": "submit"}],
            "text": ["Invoice FR-1", "Northpier Salt Co", huge],
        },
        {"intent": "pay", "payee": "Northpier Salt Co", "amount_cents": 1200, "invoice_number": "FR-1"},
        "pay",
        {"submitted": 0},
    )
    assert gate["kind"] == "stop"
    assert gate["message"] == UNREAD_AMOUNT


def test_an_infinite_receipt_cost_is_still_counted():
    assert job_milli("mistral-small:24b", {"usage": {"cost": "Infinity"}}) == 50
    assert job_milli("mistral-small:24b", {"usage": {"cost": "NaN"}}) == 50
    assert job_milli("mistral-small:24b", {"usage": {"cost": 0.05}}) == 50
