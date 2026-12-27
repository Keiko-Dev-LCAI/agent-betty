"""A saved login is typed only on its own host, over valid TLS."""

import subprocess
from pathlib import Path

import pytest

from betty_browser.drivers import DriverError, PlaywrightSession, http_exempt
from hosts import credential_host, registrable, same_site
from payrun import _may_type_login, _on_vendor
from tests.test_api import _agree_and_pin, _bill as save_bill, _fresh, _sign_in
from tests.test_s5 import mark_finished

ROOT = Path(__file__).resolve().parents[1]
LOGIN = "login-kelp-73015"
SECRET = "kelp-door-4419"  # noqa: S105  this stand-in is not a credential
STORED = "https://pay.kelp-harbor.example"
LOOKALIKE = "https://pay.kelp-harbor.example.evil.test/login"
PINNED = "ledger.kelp-harbor.example"


def test_public_suffix_list_splits_shared_suffixes():
    assert same_site("shop.example.co.za", "other.co.za") is False
    assert registrable("shop.example.co.za") == "example.co.za"
    assert registrable("other.co.za") == "other.co.za"
    assert same_site("pay.kelp-harbor.example", "www.kelp-harbor.example") is True
    assert same_site("www.lakeside.example", "pay.lakeside.example") is True
    assert same_site("kelp.github.io", "other.github.io") is False
    assert same_site("kelp.myshopify.com", "other.myshopify.com") is False
    assert registrable("www.ck") == "www.ck"
    assert registrable("other.ck") == ""
    assert same_site("localhost", "localhost") is True
    assert same_site("127.0.0.1", "127.0.0.1") is True
    assert same_site("127.0.0.1", "127.0.0.2") is False
    assert credential_host("https://pay.kelp-harbor.example/login", STORED, []) is True
    assert credential_host("www.pay.kelp-harbor.example", "pay.kelp-harbor.example", []) is False
    assert credential_host(f"https://{PINNED}/in", STORED, [PINNED]) is True
    assert credential_host(LOOKALIKE, STORED, [PINNED]) is False


def test_saved_login_is_not_typed_on_a_same_site_host():
    outline = {"host": "other.kelp-harbor.example", "title": "Sign in"}
    spec = {
        "vendor_host": "pay.kelp-harbor.example",
        "login_host": "pay.kelp-harbor.example",
        "login_id": LOGIN,
        "username": "ada",
        "password": SECRET,
        "sign_in_hosts": [],
    }
    assert same_site(outline["host"], spec["vendor_host"]) is True
    assert _on_vendor(outline, spec) is True
    assert _may_type_login(outline, spec) is False
    pinned = {**spec, "sign_in_hosts": ["other.kelp-harbor.example"]}
    assert _may_type_login(outline, pinned) is True
    bare = {**spec, "login_id": "", "login_host": ""}
    assert _may_type_login(outline, bare) is True


def _owner(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _who, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    return client, headers


def _policy(client, headers, host=STORED):
    saved = client.post(f"/api/logins/{LOGIN}/policy", headers=headers, json={"host": host, "kind": "vendor"})
    assert saved.status_code == 200, saved.text


def test_form_refuses_a_login_for_a_lookalike_host(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    _policy(client, headers)
    started = client.post("/api/forms/start", headers=headers, json={
        "url": LOOKALIKE,
        "purpose": "Open the kelp account",
        "login_id": LOGIN,
        "login": {"username": "ada", "password": SECRET},
    })
    assert started.status_code == 403, started.text
    assert started.json()["detail"] == "That login is for a different site."
    assert SECRET not in started.text
    bare = client.post("/api/forms/start", headers=headers, json={
        "url": LOOKALIKE,
        "purpose": "Open the kelp account",
        "login": {"username": "ada", "password": SECRET},
    })
    assert bare.status_code == 400, bare.text
    assert bare.json()["detail"] == "Send the saved login, not a password."
    assert SECRET not in bare.text
    missing = client.post("/api/forms/start", headers=headers, json={
        "url": "https://pay.kelp-harbor.example/login",
        "purpose": "Open the kelp account",
        "login_id": "login-missing-4419",
        "login": {"username": "ada", "password": SECRET},
    })
    assert missing.status_code == 400, missing.text
    assert missing.json()["detail"] == "That login is not on this company."
    assert SECRET not in missing.text
    saved_host = client.post(f"/api/logins/{LOGIN}/policy", headers=headers, json={
        "payment_pin": "482913",
        "sign_in_host": PINNED,
    })
    assert saved_host.status_code == 200, saved_host.text
    pinned = client.post("/api/forms/start", headers=headers, json={
        "url": f"https://{PINNED}/login",
        "purpose": "Open the kelp account",
        "login_id": LOGIN,
        "login": {"username": "ada", "password": SECRET},
    })
    assert pinned.status_code == 400, pinned.text
    assert pinned.json()["detail"] == "Betty's browser is not set on this copy."
    assert SECRET not in pinned.text
    invented = client.post("/api/forms/start", headers=headers, json={
        "url": "https://other.kelp-harbor.example/login",
        "purpose": "Open the kelp account",
        "login_id": LOGIN,
        "sign_in_hosts": ["other.kelp-harbor.example"],
        "login": {"username": "ada", "password": SECRET},
    })
    assert invented.status_code == 403, invented.text
    assert invented.json()["detail"] == "That login is for a different site."
    assert SECRET not in invented.text


def test_pay_run_drops_a_login_for_a_different_host(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    _policy(client, headers)
    save_bill(
        client, headers, "b-kelp-4419",
        amount_cents=1200,
        payee="Kelp Harbor Supply",
        invoice_number="KH-4419",
        vendor_id="v-kelp",
        vendor_site="https://pay.kelp-harbor.example/bill",
        due_date="2026-11-03",
    )
    body = {
        "bill_id": "b-kelp-4419",
        "vendor_site": "https://pay.kelp-harbor.example.evil.test/bill",
        "amount_cents": 1200,
        "payee": "Kelp Harbor Supply",
        "invoice_number": "KH-4419",
        "status": "Approved, waiting for Betty",
        "browser_mode": "chrome",
        "device_id": "cd" * 8,
        "login_id": LOGIN,
        "login": {"username": "ada", "password": SECRET},
    }
    refused = client.post("/api/runs", headers=headers, json=body)
    assert refused.status_code == 409, refused.text
    assert refused.json()["detail"] == "Waiting for your Chrome."
    assert SECRET not in refused.text
    mark_finished(client, headers)
    allowed = client.post(f"/api/logins/{LOGIN}/allow-pay", headers=headers, json={"payment_pin": "482913"})
    assert allowed.status_code == 200, allowed.text
    matched = {**body, "vendor_site": "https://pay.kelp-harbor.example/bill"}
    kept = client.post("/api/runs", headers=headers, json=matched)
    assert kept.status_code == 400, kept.text
    assert kept.json()["detail"] == "A Chrome run keeps the login on this computer."
    assert SECRET not in kept.text


def test_import_matches_the_exact_host_and_username():
    script = r"""
import { sameLogin } from "./static/js/login-import.js";
const evil = { site: "https://mypay.example.org.evil.test/login", username: "ada" };
if (sameLogin(evil, { host: "pay.example.org", username: "ada" })) throw new Error("lookalike matched");
if (sameLogin({ site: "https://notbank.com", username: "ada" }, { host: "bank.com", username: "ada" })) throw new Error("substring matched");
if (!sameLogin({ site: "https://pay.example.org/a", username: "ada" }, { host: "pay.example.org", username: "ada" })) throw new Error("exact missed");
if (sameLogin({ site: "https://pay.example.org", username: "ada" }, { host: "pay.example.org", username: "bea" })) throw new Error("other user matched");
console.log("ok");
"""
    ran = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        ["node", "--input-type=module", "--eval", script],  # noqa: S607  the program name is a fixed tool, not a request value
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert ran.returncode == 0, ran.stderr
    assert ran.stdout.strip() == "ok"
    app = (ROOT / "static/js/app.js").read_text()
    fill = app[app.index("async function fillForm"):app.index("function syncFormPoll")]
    assert "login_id" in fill
    assert "hostOf(row.site) === hostOf(url)" not in fill
    save = app[app.index("async function saveImportedLogins"):app.index("async function reconcileSuggest")]
    assert "sameLogin" in save
    assert "includes(row.host)" not in save
    assert "That login's site was not saved." in save


class _Page:
    def __init__(self):
        self.calls = []
        self.boom = None

    def route(self, *_args, **_kwargs):
        return None

    def on(self, *_args, **_kwargs):
        return None

    def goto(self, url, **_kwargs):
        self.calls.append(url)
        if self.boom:
            raise self.boom


class _Browser:
    def __init__(self, page):
        self.page = page
        self.kwargs = {}

    def new_context(self, **kwargs):
        self.kwargs = kwargs
        return self

    def new_page(self):
        return self.page

    def on(self, *_args, **_kwargs):
        return None


def test_tls_errors_stop_and_http_is_only_the_sample_host(monkeypatch):
    page = _Page()
    page.boom = RuntimeError("net::ERR_CERT_AUTHORITY_INVALID")
    browser = _Browser(page)
    session = PlaywrightSession("pay.kelp-harbor.example", browser)
    assert browser.kwargs["ignore_https_errors"] is False
    with pytest.raises(DriverError, match="certificate is not trusted"):
        session.goto("https://pay.kelp-harbor.example/login")
    monkeypatch.setenv("SAMPLE_BILLER_HOST", "sample.kelp.test")
    page.calls.clear()
    page.boom = None
    look = PlaywrightSession("look.kelp-harbor.example", _Browser(page))
    with pytest.raises(DriverError, match="Only the sample biller can be opened over http."):
        look.goto("http://look.kelp-harbor.example/login")
    twin = PlaywrightSession("sample.kelp.test.evil.test", _Browser(page))
    with pytest.raises(DriverError, match="Only the sample biller can be opened over http."):
        twin.goto("http://sample.kelp.test.evil.test/login")
    assert page.calls == []
    sample_page = _Page()
    sample = PlaywrightSession("sample.kelp.test", _Browser(sample_page))
    sample.goto("http://sample.kelp.test/onboarding")
    assert sample_page.calls == ["http://sample.kelp.test/onboarding"]
    monkeypatch.delenv("SAMPLE_BILLER_HOST", raising=False)
    assert http_exempt("http://sample.kelp.test/onboarding", "") is False
    assert http_exempt("https://pay.kelp-harbor.example/login", "") is True
