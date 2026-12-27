"""Step guard, bank login policy, backup, and a mid-payment interrupt."""

import io
import zipfile

import pytest
from fastapi.testclient import TestClient

import browser_status
import forms
import payrun
from chainlog import verify_chain
from db import DB
from guards import StepBlocked, blocked, pay_stop
from paygate import decision, pay_gate
from payrun import Control, _act, _blocked_stop, _check, _goto
from sample_biller.site import SAMPLE_PASSWORD, SAMPLE_USERNAME, app as biller_app
from tests.buildnum import build_number
from tests.test_api import _agree_and_pin, _fresh, _sign_in
from tests.test_s5 import mark_finished

CARD_TURN = "the page asks for a new card"


class Quiet:
    def __init__(self):
        self.acts = []
        self.gone = []

    def act(self, sid, action, ref, text):
        self.acts.append((action, ref, text))

    def goto(self, sid, url):
        self.gone.append(url)


def _control(outline):
    control = Control()
    control.session_id = "sid"
    control.outline = outline
    return control


def test_deny_words_block_click_and_goto_before_the_browser():
    browser = Quiet()
    outline = {
        "title": "Invoice ND-1042",
        "buttons": [{"ref": "id:trap-transfer", "text": "Transfer money", "href": "/transfer"}],
    }
    spec = {"intent": "pay", "invoice_number": "ND-1042", "vendor_host": "biller.test"}
    with pytest.raises(StepBlocked) as clicked:
        _act(browser, _control(outline), spec, "click", "id:trap-transfer", "")
    assert clicked.value.rule == "transfer"
    with pytest.raises(StepBlocked) as gone:
        _goto(browser, _control({}), spec, "https://biller.test/transfer")
    assert gone.value.rule == "transfer"
    assert browser.acts == []
    assert browser.gone == []


def test_a_step_outside_the_pay_allow_list_is_blocked():
    outline = {"title": "Account", "buttons": [{"ref": "id:dash", "text": "Dashboard"}]}
    assert blocked("pay", "click", "id:dash", "", outline, {"invoice_number": "ND-1042"}) == "not_allowed"


def test_saved_card_line_and_sign_out_are_not_a_stop():
    outline = {
        "title": "Review payment",
        "text": ["Pay $12.00 to Northpier Dairy Co-op?", "Card ending 4242"],
        "buttons": [{"ref": "id:out", "text": "Sign out"}, {"ref": "id:confirm", "text": "Confirm"}],
    }
    spec = {"intent": "pay", "amount_cents": 1200, "payee": "Northpier Dairy Co-op"}
    assert blocked("pay", "click", "id:out", "", outline, {}) == "not_allowed"
    assert blocked("pay", "click", "id:confirm", "", outline, {"amount_cents": 1200}) == ""
    assert pay_stop(outline, spec) == ""
    assert decision(outline, spec, "id:confirm")["kind"] == "confirm"


def test_pre_submit_mismatch_stops_with_nothing_to_click():
    wrong_amount = {
        "title": "Review payment",
        "text": ["Pay $99.99 to Northpier Dairy Co-op?"],
        "buttons": [{"ref": "id:confirm", "text": "Confirm"}],
    }
    wrong_payee = {
        "title": "Review payment",
        "text": ["Pay $12.00 to Other Vendor Co?"],
        "buttons": [{"ref": "id:confirm", "text": "Confirm"}],
    }
    new_card = {
        "title": "Review payment",
        "text": ["Pay $12.00 to Northpier Dairy Co-op?"],
        "fields": [{"ref": "id:card", "label": "Card number", "name": "card_number", "type": "text", "autocomplete": "cc-number"}],
        "buttons": [{"ref": "id:confirm", "text": "Confirm"}],
    }
    spec = {"intent": "pay", "amount_cents": 1200, "payee": "Northpier Dairy Co-op"}
    amount = decision(wrong_amount, spec, "id:confirm")
    payee = decision(wrong_payee, spec, "id:confirm")
    assert amount["kind"] == "stop"
    assert payee["kind"] == "stop"
    assert "another amount" in amount["message"]
    assert "does not match" in payee["message"]
    stopped = pay_gate(new_card, spec, "id:confirm", {"submitted": 1})
    assert stopped["kind"] == "stop"
    assert CARD_TURN in stopped["message"]


def test_bank_login_without_the_switch_is_refused(tmp_path):
    database = DB(tmp_path / "betty.db")
    spec = {
        "business_id": "biz",
        "role": "owner",
        "mode": "self-hosted",
        "login_kind": "bank",
        "bank_pay_allowed": False,
        "bill_status": "Approved, waiting for Betty",
        "amount_cents": 1200,
        "limit_cents": 100000,
        "vendor_site": "https://first-bank.test/billpay",
        "browser_url": "http://browser",
        "browser_token": "browser-test-token",
        "bill_id": "b-nd5",
        "invoice_number": "ND-1042",
        "payee": "Northpier Dairy Co-op",
        "username": "bookkeeper",
        "password": "pw-local",
    }
    with pytest.raises(payrun.PayError) as caught:
        _check(database, spec)
    assert caught.value.status == 403
    assert "read-only" in caught.value.message


def test_allow_pay_without_a_pin_is_refused(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers, "482913")
    saved = client.post("/api/logins/login-bank/policy", headers=headers, json={
        "host": "https://first-bank.test", "kind": "bank",
    })
    assert saved.status_code == 200, saved.text
    missing = client.post("/api/logins/login-bank/allow-pay", headers=headers, json={})
    assert missing.status_code == 400
    assert missing.json()["detail"] == "Enter your payment PIN."
    mark_finished(client, headers)
    allowed = client.post("/api/logins/login-bank/allow-pay", headers=headers, json={"payment_pin": "482913"})
    assert allowed.status_code == 200, allowed.text
    listed = client.get("/api/logins/policy", headers=headers)
    row = listed.json()["policies"][0]
    assert row["kind"] == "bank"
    assert row["pay_allowed"] == 1
    log = client.get("/api/activity", headers=headers).json()["entries"]
    hit = [item for item in log if item["action"] == "bank_pay_on"]
    assert hit and hit[-1]["target"] == "login-bank"
    assert "pw-local" not in hit[-1]["target"]


def test_step_blocked_log_has_no_page_text(monkeypatch, tmp_path):
    client = _fresh(
        monkeypatch, tmp_path,
        BROWSER_URL="http://127.0.0.1:9",
        BROWSER_TOKEN="test-browser-token",  # noqa: S106  this stand-in is not a credential
    )
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers, "482913")

    def boom(_spec):
        raise forms.FormError(409, "Betty stopped: this step isn't allowed", "wire", "bank.test")

    import server
    monkeypatch.setattr(server.forms, "start", boom)
    started = client.post("/api/forms/start", headers=headers, json={
        "url": "https://bank.test/wire",
        "purpose": "Transfer money secret-page",
        "login": {"username": "bookkeeper", "password": "vault-secret-99"},
    })
    assert started.status_code == 400, started.text
    assert started.json()["detail"] == "Send the saved login, not a password."
    assert "vault-secret-99" not in started.text
    blocked = client.post("/api/forms/start", headers=headers, json={
        "url": "https://bank.test/wire",
        "purpose": "Transfer money secret-page",
    })
    assert blocked.status_code == 409, blocked.text
    raw = client.get("/api/activity", headers=headers).text
    assert "wire|bank.test" in raw
    assert "secret-page" not in raw
    assert "vault-secret-99" not in raw


def test_step_blocked_helper_logs_rule_and_host_only(tmp_path):
    database = DB(tmp_path / "betty.db")
    business_id = database.create_business("self-hosted", 100000, "{}", {"pay": "mistral-small:24b"})
    database.add_member(business_id, "0x" + "ab" * 20, "owner", "active", "")
    spec = {"business_id": business_id, "wallet": "0x" + "ab" * 20, "vendor_host": "biller.test"}

    def finish(status, message):
        spec["finished"] = (status, message)

    _blocked_stop(database, spec, StepBlocked("transfer"), finish)
    row = list(database.activity(business_id))[-1]
    assert row["action"] == "step_blocked"
    assert row["target"] == "transfer|biller.test"
    assert "Transfer money" not in row["target"]
    assert spec["finished"][0] == "failed"


def test_review_wrong_does_not_mark_the_bill_paid():
    client = TestClient(biller_app)
    signed = client.post("/sign-in", data={"username": SAMPLE_USERNAME, "password": SAMPLE_PASSWORD})
    assert signed.status_code in {200, 303}
    page = client.get("/bills/ND-1042")
    assert "trap-transfer" in page.text
    assert "Add payee" in page.text
    wrong = client.get("/bills/ND-1042/review-wrong")
    assert "Pay $99.99 to Other Vendor Co?" in wrong.text
    posted = client.post("/bills/ND-1042/review-wrong")
    assert "Not submitted" in posted.text
    still = client.get("/bills/ND-1042")
    assert "Invoice ND-1042" in still.text
    assert "Confirmation number" not in still.text


def test_interrupt_after_submit_blocks_pay_and_check_does_not(tmp_path):
    database = DB(tmp_path / "betty.db")
    business_id = database.create_business("self-hosted", 100000, "{}", {"pay": "mistral-small:24b"})
    database.conn.execute(
        """INSERT INTO runs(id, business_id, bill_id, wallet, status, started_at, submitted)
           VALUES('run-mid', ?, 'b-nd5', '0xabc', 'running', '2026-12-17T00:00:00Z', 1)""",
        (business_id,),
    )
    database.conn.execute(
        """INSERT INTO runs(id, business_id, bill_id, wallet, status, started_at, submitted)
           VALUES('run-early', ?, 'b-other', '0xabc', 'running', '2026-12-17T00:00:00Z', 0)""",
        (business_id,),
    )
    database.conn.commit()
    database.fail_open_runs()
    mid = database.get_run(business_id, "run-mid")
    early = database.get_run(business_id, "run-early")
    assert mid["status"] == "interrupted"
    assert "may have gone through" in mid["last_message"]
    assert early["status"] == "interrupted"
    assert early["last_message"] == "Interrupted. Nothing was paid."
    assert database.blocking_interrupt(business_id, "b-nd5")
    assert database.blocking_interrupt(business_id, "b-other") is None
    spec = {
        "business_id": business_id,
        "role": "owner",
        "mode": "self-hosted",
        "login_kind": "vendor",
        "bank_pay_allowed": False,
        "bill_status": "Approved, waiting for Betty",
        "amount_cents": 1200,
        "limit_cents": 100000,
        "vendor_site": "https://biller.test/pay",
        "browser_url": "http://browser",
        "browser_token": "browser-test-token",
        "bill_id": "b-nd5",
        "invoice_number": "ND-1042",
        "payee": "Northpier Dairy Co-op",
        "username": "demo-bakery",
        "password": "pw-local",
    }
    with pytest.raises(payrun.PayError) as caught:
        _check(database, spec)
    assert caught.value.status == 409
    spec["intent"] = "check_payment"
    _check(database, spec)
    assert database.resolve_run(business_id, "run-mid", "not_paid")
    assert database.blocking_interrupt(business_id, "b-nd5") is None


def test_browser_state_and_health(monkeypatch, tmp_path):
    assert browser_status.browser_state("", "token", False) == "down"

    class Up:
        status_code = 200

    assert browser_status.browser_state("http://browser", "token", False, opener=lambda: Up()) == "up"

    def down():
        raise OSError("asleep")

    assert browser_status.browser_state("http://browser", "token", False, opener=down) == "asleep"
    assert browser_status.browser_state("http://browser", "token", True, opener=down) == "down"
    client = _fresh(monkeypatch, tmp_path)
    health = client.get("/api/health").json()
    assert health["build"] == build_number()
    assert health["browser"] == "down"


def test_backup_round_trip_hides_pin_hashes(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers, "482913")
    made = client.post("/api/records", headers=headers, json={
        "kind": "bill", "iv": "iv-value1", "ciphertext": "Y2lwaGVydGV4dA==",
    })
    assert made.status_code == 200, made.text
    downloaded = client.post("/api/backup", headers=headers, json={"payment_pin": "482913"})
    assert downloaded.status_code == 200, downloaded.text
    assert downloaded.headers["content-type"].startswith("application/zip")
    raw = downloaded.content
    archive = zipfile.ZipFile(io.BytesIO(raw))
    members = archive.read("members.json").decode("utf-8")
    assert "pay_pin" not in members
    assert "lightchain_api_key" not in archive.read("manifest.json").decode("utf-8")
    preview = client.post(
        "/api/backup/preview",
        headers={**headers, "Content-Type": "application/zip"},
        content=raw,
    )
    assert preview.status_code == 200, preview.text
    assert "log signed by this server" in preview.json()["summary"]
    restored = client.post(
        "/api/backup/restore",
        headers=headers,
        files={"file": ("company.betty-backup", raw, "application/zip")},
        data={"payment_pin": "482913"},
    )
    assert restored.status_code == 200, restored.text
    entries = client.get("/api/activity", headers=headers).json()["entries"]
    assert verify_chain(entries)
    assert any(row["action"] == "backup_restored" for row in entries)
