import importlib
import json
import re
import subprocess
import time

import pytest
from eth_account import Account
from eth_account.messages import encode_defunct
from fastapi.testclient import TestClient

from chainlog import verify_chain
from tests.aiwait import finish
from tests.buildnum import build_number, strip_build


def _fresh(monkeypatch, tmp_path, mode="self-hosted", owner="default", key="", **env):
    for name in (
        "SAMPLE_BILLER_HOST", "DEMO_CLOSED", "DEMO_PUBLIC", "BROWSER_URL", "BROWSER_TOKEN", "BETTY_AI",
        "DEMO_ENDS_ON", "SAMPLE_BILLER_RESET_TOKEN", "SAMPLE_BILLER_ORIGIN", "BROWSER_RUN_TIMEOUT_SECONDS",
        "BETTY_VIDEO_URL", "PUBLIC_REPO_URL",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BETTY_MODE", mode)
    monkeypatch.setenv("AB_NO_THREADS", "1")
    monkeypatch.setenv("SESSION_SECRET", "test-session-secret")
    monkeypatch.setenv("LIGHTCHAIN_API_KEY", key)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    if owner == "default":
        monkeypatch.setenv("OWNER_WALLET", Account.from_key("0x" + "11" * 32).address)
    elif owner:
        monkeypatch.setenv("OWNER_WALLET", owner)
    else:
        monkeypatch.delenv("OWNER_WALLET", raising=False)
    import server
    return TestClient(importlib.reload(server).app)


@pytest.fixture()
def client(monkeypatch, tmp_path):
    return _fresh(monkeypatch, tmp_path)


def _verify(client, key=None, business_id=""):
    account = key if hasattr(key, "address") else Account.from_key(key or ("0x" + "11" * 32))
    nonce = client.post("/api/auth/nonce", json={"wallet": account.address})
    assert nonce.status_code == 200, nonce.text
    message = nonce.json()["message"]
    signed = Account.sign_message(encode_defunct(text=message), account.key)
    body = {
        "wallet": account.address,
        "message": message,
        "signature": signed.signature.hex(),
        "device_id": "device-1",
    }
    if business_id:
        body["business_id"] = business_id
    verified = client.post("/api/auth/verify", json=body)
    return account, verified


def _sign_in(client, key=None, business_id=""):
    account, verified = _verify(client, key, business_id)
    assert verified.status_code == 200, verified.text
    token = verified.json()["token"]
    return account, {"Authorization": "Bearer " + token}


def _invite_reply(client, key, business_id, verb="join"):
    account = key if hasattr(key, "address") else Account.from_key(key)
    nonce = client.post("/api/members/invites/nonce", json={
        "wallet": account.address,
        "business_id": business_id,
        "verb": verb,
    })
    if nonce.status_code != 200:
        return nonce
    message = nonce.json()["message"]
    signed = Account.sign_message(encode_defunct(text=message), account.key)
    path = "/api/members/invites/accept" if verb == "join" else "/api/members/invites/decline"
    return client.post(path, json={
        "wallet": account.address,
        "message": message,
        "signature": signed.signature.hex(),
    })


def _accept(client, key, business_id, verb="join"):
    response = _invite_reply(client, key, business_id, verb)
    assert response.status_code == 200, response.text
    return response.json()


def _share_vault(client, headers, member_id):
    shared = client.post("/api/members/wrap", headers=headers, json={
        "payment_pin": "482913",
        "wraps": [{"member_id": member_id, "wrapped_bdk": "wrapped-key-blob!!"}],
    })
    assert shared.status_code == 200, shared.text
    return shared.json()


def _invite_approver(client, headers, wallet):
    invited = client.post("/api/members/invite", headers=headers, json={
        "wallet": wallet, "payment_pin": "482913",
    })
    assert invited.status_code == 200, invited.text
    return invited.json()


def terms_payload():
    from demopolicy import is_demo
    count = 4 if is_demo() else 9
    return {"version": "2026-12-26-a", "accepted": [True] * count}


def _agree_and_pin(client, headers, pin="482913"):
    agreed = client.post("/api/terms", headers=headers, json=terms_payload())
    assert agreed.status_code == 200, agreed.text
    set_pin = client.post("/api/pin", headers=headers, json={"pin": pin})
    assert set_pin.status_code == 200, set_pin.text


def _bill(client, headers, bill_id, **terms):
    from tests.termseal import attach

    payload = attach({
        "kind": "bill", "id": bill_id, "iv": "iviviviviviviviv", "ciphertext": "Y2lwaGVydGV4dA==",
        "activity": {"action": "bill_add", "target": bill_id},
        **terms,
    })
    payload.pop("rev", None)
    made = client.post("/api/records", headers=headers, json=payload)
    assert made.status_code == 200, made.text
    return made.json()


def _ensure_bill(client, headers, bill_id):
    """A pay test that never stored a bill still has a kind=bill row and no terms."""
    bill_id = str(bill_id or "")
    if not bill_id or bill_id in {"autopay-check", "pay-test"} or bill_id.startswith("pay-test-"):
        return None
    me = client.get("/api/me", headers=headers)
    if me.status_code != 200:
        return None
    business_id = str((me.json() or {}).get("business_id") or "")
    if not business_id:
        return None
    from runspec import SpecMiss, load_run_spec

    try:
        load_run_spec(client.app.state.box.db, business_id, bill_id, "pay")
    except SpecMiss:
        return _bill(client, headers, bill_id)
    return None


def remember_desk_bills(client):
    """Seed a stored bill before a pay post. Never wraps the app factory itself."""
    original = client.post

    def post(url, *args, **kwargs):
        path = str(url)
        body = kwargs.get("json")
        headers = kwargs.get("headers")
        if path.startswith("/api/runs") and isinstance(body, dict) and headers:
            _ensure_bill(client, headers, body.get("bill_id"))
        return original(url, *args, **kwargs)

    client.post = post
    return client


def _loaded_rev(client, headers, bill_id):
    listed = client.get("/api/records", headers=headers)
    if listed.status_code != 200:
        return 1
    for row in listed.json().get("records") or []:
        if row.get("id") == bill_id:
            try:
                return int(row.get("rev") or 1)
            except (TypeError, ValueError):
                return 1
    return 1


def _act(client, headers, bill_id, **over):
    from tests.termseal import attach

    body = {
        "action": "approve",
        "iv": "iviviviviviv2222",
        "ciphertext": "bmV3Y2lwaGVy",
        "payment_pin": "482913",
        "amount_cents": 1200,
        "payee": "Sample Vendor",
        "invoice_number": "INV-100",
        "vendor_site": "https://pay.example.test/bill",
    }
    body.update(over)
    body.pop("rev", None)
    if "base_rev" not in body:
        body["base_rev"] = _loaded_rev(client, headers, bill_id)
    return client.post(f"/api/bills/{bill_id}/act", headers=headers, json=attach(body))


def _show_login(client, headers, login_id, **over):
    body = {"payment_pin": "482913"}
    body.update(over)
    return client.post(f"/api/logins/{login_id}/show", headers=headers, json=body)


def _approver_limit(client, headers, cents):
    saved = client.post("/api/settings/customize", headers=headers, json={
        "payment_pin": "482913",
        "approver_limit_cents": cents,
        "two_approval_cents": "",
        "menu": {},
    })
    assert saved.status_code == 200, saved.text
    return saved.json()


def test_health_build_and_hidden_files(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["build"] == build_number()
    assert client.get("/js/view.js").headers["cache-control"] == "no-cache"
    assert client.head("/js/view.js").headers["cache-control"] == "no-cache"
    assert client.get("/").headers["cache-control"] == "no-cache"
    assert client.head("/").headers["cache-control"] == "no-cache"
    assert client.get("/sw.js").headers["cache-control"] == "no-cache"
    icon = client.get("/icons/icon-192.png")
    assert icon.status_code == 200
    assert icon.headers.get("cache-control") != "no-cache"
    assert "script-src 'self'" in health.headers["content-security-policy"]
    assert "unsafe-inline" not in health.headers["content-security-policy"]
    for path in ("/server.py", "/.env", "/data/agentbetty.db", "/db.py"):
        response = client.get(path)
        assert response.status_code == 404, path


def test_unsigned_is_401(client):
    response = client.get("/api/me")
    assert response.status_code == 401
    assert response.json()["detail"] == "Sign in again"


def test_approver_cannot_set_limit_and_bad_pin_counts(client):
    _owner, owner_headers = _sign_in(client)
    _agree_and_pin(client, owner_headers, "2468")
    approver = Account.from_key("0x" + "22" * 32)
    invited = client.post("/api/members/invite", headers=owner_headers, json={
        "wallet": approver.address, "payment_pin": "2468",
    })
    assert invited.status_code == 200, invited.text
    _accept(client, "0x" + "22" * 32, invited.json()["business_id"])
    shared = client.post("/api/members/wrap", headers=owner_headers, json={
        "payment_pin": "2468",
        "wraps": [{"member_id": invited.json()["id"], "wrapped_bdk": "wrapped-key-blob!!"}],
    })
    assert shared.status_code == 200, shared.text
    _approver, approver_headers = _sign_in(client, "0x" + "22" * 32)
    forbidden = client.post("/api/settings/limit", headers=approver_headers, json={"cents": 5000, "payment_pin": "0000"})
    assert forbidden.status_code == 403

    _agree_and_pin(client, approver_headers, "1357")
    bill = client.post("/api/records", headers=owner_headers, json={
        "kind": "bill", "iv": "a" * 16, "ciphertext": "Y2lwaGVydGV4dA==",
    })
    assert bill.status_code == 200, bill.text
    missing = client.post(f"/api/bills/{bill.json()['id']}/act", headers=approver_headers, json={
        "action": "approve", "iv": "b" * 16, "ciphertext": "bmV3Y2lwaGVy",
        "base_rev": bill.json()["rev"],
    })
    assert missing.status_code == 400
    assert missing.json()["detail"] == "Enter your payment PIN."
    wrong = client.post(f"/api/bills/{bill.json()['id']}/act", headers=approver_headers, json={
        "action": "approve", "iv": "b" * 16, "ciphertext": "bmV3Y2lwaGVy", "payment_pin": "9999",
        "base_rev": bill.json()["rev"],
    })
    assert wrong.status_code == 403
    me = client.get("/api/me", headers=approver_headers)
    assert me.json()["pay_fails"] == 1


def test_records_are_ciphertext_only(client):
    from tests.bzutil import open_vendor, seal_vendor, stored_bytes

    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    marker = "Kiln ledger crumb 4419"
    sealed = seal_vendor({"note": marker})
    saved = client.post("/api/records", headers=headers, json={
        "kind": "vendor",
        "iv": sealed["iv"],
        "ciphertext": sealed["ciphertext"],
    })
    assert saved.status_code == 200, saved.text
    client.post("/api/records", headers=headers, json={
        "kind": "bill",
        "iv": "iviviviviviv2222",
        "ciphertext": "MTIzNDU2Nzg5MGFiY2RlZg==",
    })
    import server
    blob = stored_bytes(server.app.state.box.db.path, server.app.state.box.db.conn)
    assert marker.encode() not in blob
    rows = server.app.state.box.db.records(client.get("/api/me", headers=headers).json()["business_id"])
    blobs = {row["ciphertext"] for row in rows}
    assert sealed["ciphertext"] in blobs
    assert "MTIzNDU2Nzg5MGFiY2RlZg==" in blobs
    opened = open_vendor(sealed["key"], sealed["iv"], sealed["ciphertext"])
    assert opened["note"] == marker
    listed = client.get("/api/records", headers=headers)
    assert listed.status_code == 200, listed.text
    assert {row["ciphertext"] for row in listed.json()["records"]} == blobs
    assert all(row["kind"] in {"vendor", "bill"} for row in rows)


def test_activity_tamper_breaks_chain(client):
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    client.post("/api/activity", headers=headers, json={
        "action": "export", "target": "bills", "details_iv": "iv", "details_ct": "original-cipher",
    })
    import server
    business_id = client.get("/api/me", headers=headers).json()["business_id"]
    rows = [dict(row) for row in server.app.state.box.db.activity(business_id)]
    assert verify_chain(rows) is True
    server.app.state.box.db.conn.execute(
        "UPDATE activity SET details_ct=? WHERE business_id=? AND action='export'",
        ("tampered-cipher", business_id),
    )
    server.app.state.box.db.conn.commit()
    tampered = [dict(row) for row in server.app.state.box.db.activity(business_id)]
    assert verify_chain(tampered) is False


def test_demo_blocks_a_second_login(monkeypatch, tmp_path):
    demo = _fresh(monkeypatch, tmp_path, mode="demo")
    _owner, headers = _sign_in(demo)
    _agree_and_pin(demo, headers)
    first = demo.post("/api/records", headers=headers, json={
        "kind": "login", "iv": "sampleloginivvv", "ciphertext": "c2FtcGxlLWxvZ2lu", "payment_pin": "482913",
    })
    assert first.status_code == 403, first.text
    assert first.json()["detail"] == "Demo mode can't save real logins."
    second = demo.post("/api/records", headers=headers, json={
        "kind": "login", "iv": "realloginivvvvv", "ciphertext": "cmVhbC1wYXNzd29yZA==", "payment_pin": "482913",
    })
    assert second.status_code == 403


def _try_sign_in(client, key):
    account = Account.from_key(key)
    nonce = client.post("/api/auth/nonce", json={"wallet": account.address})
    assert nonce.status_code == 200, nonce.text
    message = nonce.json()["message"]
    signed = Account.sign_message(encode_defunct(text=message), account.key)
    return client.post("/api/auth/verify", json={
        "wallet": account.address,
        "message": message,
        "signature": signed.signature.hex(),
        "device_id": "device-1",
    })


def test_owner_wallet_gates_self_hosted_create(monkeypatch, tmp_path):
    empty = _fresh(monkeypatch, tmp_path / "empty", owner="")
    refused = _try_sign_in(empty, "0x" + "11" * 32)
    assert refused.status_code == 403
    assert refused.json()["detail"] == "Set OWNER_WALLET in your .env first"
    assert empty.get("/api/config").json()["owner_required"] is True

    owned = _fresh(monkeypatch, tmp_path / "owned", owner="default")
    stranger = _try_sign_in(owned, "0x" + "33" * 32)
    assert stranger.status_code == 403
    assert stranger.json()["detail"] == "This wallet is not on the team."
    allowed = _try_sign_in(owned, "0x" + "11" * 32)
    assert allowed.status_code == 200, allowed.text

    demo = _fresh(monkeypatch, tmp_path / "demo", mode="demo", owner="")
    created = _try_sign_in(demo, "0x" + "44" * 32)
    assert created.status_code == 200, created.text
    config = demo.get("/api/config").json()
    assert config["owner_required"] is False
    assert config["ai"] == "mock"
    assert config["ai_mode"] == "mock"


def test_share_card_urls_are_absolute(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path / "abs")
    page = client.get("/")
    assert page.status_code == 200
    assert "agentbetty.win" not in page.text
    number = build_number()
    assert f'property="og:image" content="http://testserver/og-image.png?v={number}"' in page.text
    assert f'name="twitter:image" content="http://testserver/og-image.png?v={number}"' in page.text
    assert 'property="og:url" content="http://testserver/"' in page.text
    monkeypatch.setenv("BETTY_PUBLIC_URL", "https://desk.example")
    custom = _fresh(monkeypatch, tmp_path / "custom")
    html = custom.get("/").text
    assert f'content="https://desk.example/og-image.png?v={build_number()}"' in html
    assert 'property="og:url" content="https://desk.example/"' in html
    origin = _fresh(
        monkeypatch, tmp_path / "origin",
        mode="demo",
        owner="",
        SAMPLE_BILLER_HOST="biller.test",
        SAMPLE_BILLER_ORIGIN="http://biller.test:8080",
    )
    assert origin.get("/api/config").json()["sample_biller_url"] == "http://biller.test:8080"
    quiet = _fresh(
        monkeypatch, tmp_path / "quiet",
        SAMPLE_BILLER_HOST="biller.test",
        SAMPLE_BILLER_ORIGIN="http://biller.test:8080",
    )
    assert quiet.get("/api/config").json()["sample_biller_url"] == ""
    readme = client.get("/README.md")
    assert readme.status_code == 200
    assert 'id="what-it-costs-to-run"' in readme.text


def test_demo_preview_is_owner_down_only(monkeypatch, tmp_path):
    self_hosted = _fresh(monkeypatch, tmp_path / "self")
    _owner, headers = _sign_in(self_hosted)
    missing = self_hosted.post("/api/demo/preview", headers=headers, json={"role": "approver"})
    assert missing.status_code == 404

    demo = _fresh(monkeypatch, tmp_path / "preview", mode="demo")
    owner, owner_headers = _sign_in(demo)
    _agree_and_pin(demo, owner_headers, "2468")
    approver = Account.from_key("0x" + "22" * 32)
    invited = demo.post("/api/members/invite", headers=owner_headers, json={
        "wallet": approver.address, "payment_pin": "2468",
    })
    assert invited.status_code == 200, invited.text
    _accept(demo, "0x" + "22" * 32, invited.json()["business_id"])
    _approver, approver_headers = _sign_in(demo, "0x" + "22" * 32)
    denied = demo.post("/api/demo/preview", headers=approver_headers, json={"role": "owner"})
    assert denied.status_code == 403
    bad = demo.post("/api/demo/preview", headers=owner_headers, json={"role": "member"})
    assert bad.status_code == 400
    down = demo.post("/api/demo/preview", headers=owner_headers, json={"role": "approver"})
    assert down.status_code == 200, down.text
    me = demo.get("/api/me", headers=owner_headers)
    assert me.json()["role"] == "owner"
    assert me.json()["effective_role"] == "approver"
    back = demo.post("/api/demo/preview", headers=owner_headers, json={"role": "owner"})
    assert back.status_code == 200, back.text
    assert demo.get("/api/me", headers=owner_headers).json()["effective_role"] == "owner"


def test_critical_alert_needs_owner_and_pin(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, owner_headers = _sign_in(client)
    _agree_and_pin(client, owner_headers, "2468")
    approver = Account.from_key("0x" + "22" * 32)
    invited = client.post("/api/members/invite", headers=owner_headers, json={
        "wallet": approver.address, "payment_pin": "2468",
    })
    assert invited.status_code == 200, invited.text
    _accept(client, "0x" + "22" * 32, invited.json()["business_id"])
    shared = client.post("/api/members/wrap", headers=owner_headers, json={
        "payment_pin": "2468",
        "wraps": [{"member_id": invited.json()["id"], "wrapped_bdk": "wrapped-key-blob!!"}],
    })
    assert shared.status_code == 200, shared.text
    _approver, approver_headers = _sign_in(client, "0x" + "22" * 32)
    _agree_and_pin(client, approver_headers, "1357")
    import server
    me = client.get("/api/me", headers=owner_headers).json()
    box = server.app.state.box
    critical = box.db.add_security_alert(me["business_id"], "critical", "pin_fail", "Payments are locked for 15 minutes.", me["wallet"])
    info = box.db.add_security_alert(me["business_id"], "info", "new_device", "New device sign-in.", me["wallet"])
    blocked = client.post(f"/api/alerts/security/{critical}", headers=approver_headers, json={"action": "dismiss"})
    assert blocked.status_code == 403
    no_pin = client.post(f"/api/alerts/security/{critical}", headers=owner_headers, json={"action": "checked"})
    assert no_pin.status_code == 400
    assert no_pin.json()["detail"] == "Enter your payment PIN."
    cleared = client.post(f"/api/alerts/security/{critical}", headers=owner_headers, json={
        "action": "checked", "payment_pin": "2468",
    })
    assert cleared.status_code == 200, cleared.text
    note = client.post(f"/api/alerts/security/{info}", headers=approver_headers, json={"action": "dismiss"})
    assert note.status_code == 200, note.text
    actions = [row["action"] for row in box.db.activity(me["business_id"])]
    assert "alert_checked" in actions
    assert "alert_dismiss" in actions


def test_rule_off_and_threshold_need_pin(client):
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers, "2468")
    me = client.get("/api/me", headers=headers).json()
    rules = me["rules"]
    off = {key: {"on": (key != "due_soon"), "threshold": rules[key]["threshold"]} for key in rules}
    refused = client.post("/api/settings/rules", headers=headers, json={"rules": off})
    assert refused.status_code == 400
    assert refused.json()["detail"] == "Enter your payment PIN."
    bare = client.post("/api/settings/rules", headers=headers, json={"rules": off, "payment_pin": "2468"})
    assert bare.status_code == 400
    saved = client.post("/api/settings/rules", headers=headers, json={
        "rules": off,
        "payment_pin": "2468",
        "details_iv": "iviviviviviviviv",
        "details_ct": "YmVmb3JlLWFmdGVy",
    })
    assert saved.status_code == 200, saved.text
    assert saved.json()["rules"]["due_soon"]["on"] is False
    shifted = {key: dict(value) for key, value in saved.json()["rules"].items()}
    shifted["overdue"]["threshold"] = 9
    no_pin = client.post("/api/settings/rules", headers=headers, json={"rules": shifted})
    assert no_pin.status_code == 400
    assert no_pin.json()["detail"] == "Enter your payment PIN."
    turned_on = {key: {"on": True, "threshold": saved.json()["rules"][key]["threshold"]} for key in rules}
    back = client.post("/api/settings/rules", headers=headers, json={"rules": turned_on})
    assert back.status_code == 200, back.text
    import server
    rows = [dict(row) for row in server.app.state.box.db.activity(me["business_id"]) if row["action"] == "rules_change"]
    assert len(rows) == 1
    assert rows[0]["details_iv"] == "iviviviviviviviv"
    assert rows[0]["details_ct"] == "YmVmb3JlLWFmdGVy"


def test_demo_lightchain_admin_and_caps(monkeypatch, tmp_path):
    owner = Account.from_key("0x" + "11" * 32)
    other = Account.from_key("0x" + "33" * 32)
    monkeypatch.setenv("DEMO_ADMIN_WALLETS", "")
    monkeypatch.setenv("DEMO_DAILY_JOB_CAP", "5")
    monkeypatch.setenv("DEMO_RUNS_PER_WALLET_PER_DAY", "3")
    calls = []

    def chat(self, job, messages, max_tokens=64, require_json=True):
        calls.append(job)
        return {"model": "mistral-small:24b", "seconds": 1, "job_id": "job-1"}

    locked = _fresh(monkeypatch, tmp_path / "locked", mode="demo", key="demo-test-key")
    import lightchain
    import server
    monkeypatch.setattr(lightchain.Lightchain, "chat", chat)
    _owner, headers = _sign_in(locked)
    nobody = locked.post("/api/lightchain/test", headers=headers, json={})
    assert nobody.status_code == 403
    assert calls == []

    monkeypatch.setenv("DEMO_ADMIN_WALLETS", owner.address)
    quiet = _fresh(monkeypatch, tmp_path / "quiet", mode="demo", key="")
    monkeypatch.setattr(lightchain.Lightchain, "chat", chat)
    _owner, quiet_headers = _sign_in(quiet)
    nokey = quiet.post("/api/lightchain/test", headers=quiet_headers, json={})
    assert nokey.status_code == 200
    assert "No Lightchain key" in nokey.json()["message"]
    assert calls == []
    assert server.app.state.box.db._one("SELECT COUNT(*) AS n FROM demo_jobs")["n"] == 0

    monkeypatch.setenv("DEMO_DAILY_JOB_CAP", "2")
    monkeypatch.setenv("DEMO_RUNS_PER_WALLET_PER_DAY", "1")
    monkeypatch.setenv("TESTER_DAILY_JOB_CAP", "1")
    monkeypatch.setenv("DEMO_ADMIN_WALLETS", owner.address + "," + other.address)

    def fail_chat(self, job, messages, max_tokens=64, require_json=True):
        calls.append("fail")
        from lightchain import LightchainError
        raise LightchainError("no workers")

    capped = _fresh(monkeypatch, tmp_path / "capped", mode="demo", key="demo-test-key")
    monkeypatch.setattr(lightchain.Lightchain, "chat", fail_chat)
    _owner, owner_headers = _sign_in(capped)
    _agree_and_pin(capped, owner_headers)
    first = finish(capped, capped.post("/api/lightchain/test", headers=owner_headers, json={}), owner_headers)
    assert first.status_code == 200, first.text
    assert first.json()["ok"] is False
    assert calls == ["fail"]
    # A failed check gives the slot back, so another attempt still runs.
    retry = finish(capped, capped.post("/api/lightchain/test", headers=owner_headers, json={}), owner_headers)
    assert retry.status_code == 200, retry.text
    assert calls == ["fail", "fail"]

    def ok_chat(self, job, messages, max_tokens=64, require_json=True):
        calls.append("ok")
        return {"model": "mistral-small:24b", "seconds": 1, "job_id": "job-1"}

    monkeypatch.setattr(lightchain.Lightchain, "chat", ok_chat)
    kept = finish(capped, capped.post("/api/lightchain/test", headers=owner_headers, json={}), owner_headers)
    assert kept.status_code == 200, kept.text
    assert kept.json()["ok"] is True
    wallet_cap = capped.post("/api/lightchain/test", headers=owner_headers, json={})
    assert wallet_cap.status_code == 429
    assert "This tester wallet has used its number of tries for today." in wallet_cap.text
    assert calls == ["fail", "fail", "ok"]
    # Owner and tester wallets share one allowance (073d101). The second admin does not get another job.
    _other, other_headers = _sign_in(capped, "0x" + "33" * 32)
    _agree_and_pin(capped, other_headers)
    second = capped.post("/api/lightchain/test", headers=other_headers, json={})
    assert second.status_code == 429
    assert "This tester wallet has used its number of tries for today." in second.text
    assert len(calls) == 3

    hosted = _fresh(monkeypatch, tmp_path / "hosted", key="demo-test-key")
    monkeypatch.setattr(lightchain.Lightchain, "chat", chat)
    _owner, hosted_headers = _sign_in(hosted)
    _agree_and_pin(hosted, hosted_headers)
    opened = finish(hosted, hosted.post("/api/lightchain/test", headers=hosted_headers, json={}), hosted_headers)
    assert opened.status_code == 200, opened.text
    assert opened.json()["ok"] is True


def test_client_cannot_write_paid_actions(client):
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers, "2468")
    for action in ("bill_paid", "bill_mark_hand"):
        denied = client.post("/api/activity", headers=headers, json={"action": action, "target": "b-hand"})
        assert denied.status_code == 400, denied.text
    import server
    business_id = client.get("/api/me", headers=headers).json()["business_id"]
    assert all(row["action"] not in {"bill_paid", "bill_mark_hand"} for row in server.app.state.box.db.activity(business_id))
    bill = client.post("/api/records", headers=headers, json={
        "kind": "bill", "id": "b-hand", "iv": "iviviviviviviviv", "ciphertext": "Y2lwaGVydGV4dA==",
        "activity": {"action": "bill_add", "target": "b-hand"},
    })
    assert bill.status_code == 200, bill.text
    marked = client.post("/api/bills/b-hand/act", headers=headers, json={
        "action": "mark_hand", "iv": "iviviviviviv2222", "ciphertext": "bmV3Y2lwaGVy",
        "payment_pin": "2468",
        "base_rev": bill.json()["rev"],
    })
    assert marked.status_code == 200, marked.text
    actions = [row["action"] for row in server.app.state.box.db.activity(business_id)]
    assert actions.count("bill_mark_hand") == 1
    assert "bill_paid" not in actions


def test_profile_change_is_server_written(client):
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers, "2468")
    approver = Account.from_key("0x" + "22" * 32)
    invited = client.post("/api/members/invite", headers=headers, json={
        "wallet": approver.address, "payment_pin": "2468",
    })
    assert invited.status_code == 200, invited.text
    _accept(client, "0x" + "22" * 32, invited.json()["business_id"])
    _person, approver_headers = _sign_in(client, "0x" + "22" * 32)
    _agree_and_pin(client, approver_headers, "1357")
    blocked = client.post("/api/records", headers=approver_headers, json={
        "kind": "profile", "id": "profile", "iv": "iviviviviviviviv", "ciphertext": "cHJvZmlsZQ==",
        "fields": ["legal_name"],
    })
    assert blocked.status_code == 403, blocked.text
    saved = client.post("/api/records", headers=headers, json={
        "kind": "profile", "id": "profile", "iv": "iviviviviviviviv", "ciphertext": "cHJvZmlsZQ==",
        "fields": ["legal_name", "phone"],
    })
    assert saved.status_code == 200, saved.text
    bad = client.put("/api/records/profile", headers=headers, json={
        "iv": "iviviviviviv3333", "ciphertext": "c2VjcmV0LXZhbHVl",
        "fields": ["12 Main Street"],
        "base_rev": saved.json()["rev"],
    })
    assert bad.status_code == 400, bad.text
    import server
    business_id = client.get("/api/me", headers=headers).json()["business_id"]
    row = server.app.state.box.db.record(business_id, "profile")
    assert row["ciphertext"] == "cHJvZmlsZQ=="
    changes = [dict(item) for item in server.app.state.box.db.activity(business_id) if item["action"] == "profile_change"]
    assert len(changes) == 1
    assert changes[0]["target"] == "legal_name,phone"
    assert changes[0]["details_iv"] == ""
    assert changes[0]["details_ct"] == ""


def test_export_file_names_are_safe():
    import json
    import subprocess
    from pathlib import Path
    script = """
import { exportFileName, safeExportName } from "./static/js/format.js";
const names = {
  demo: safeExportName("Sample Bakery Supply Co. (DEMO)"),
  empty: safeExportName("   "),
  slash: safeExportName("../../etc/passwd"),
  formula: safeExportName("=cmd"),
  file: exportFileName("Sample Bakery Supply Co. (DEMO)", "bills", "2026-12-16"),
  vendors: exportFileName("A/B", "vendors", "2026-12-16"),
  badDay: exportFileName("Bakery", "bills", "today"),
};
console.log(JSON.stringify(names));
"""
    root = Path(__file__).resolve().parents[1]
    result = subprocess.run(["node", "--input-type=module", "-e", script], cwd=root, check=True, capture_output=True, text=True)  # noqa: S603, S607  argument list is written here; the shell is not used; the program name is a fixed tool, not a request value
    names = json.loads(result.stdout)
    assert names["demo"] == "Sample-Bakery-Supply-Co-DEMO"
    assert names["empty"] == "business"
    assert names["slash"] == "etc-passwd"
    assert names["formula"] == "cmd"
    assert names["file"] == "Sample-Bakery-Supply-Co-DEMO-bills-2026-12-16"
    assert names["vendors"] == "A-B-vendors-2026-12-16"
    assert names["badDay"] == "Bakery-bills-day"
    for value in names.values():
        assert all(char.isalnum() or char == "-" for char in value)


def _cipher():
    return {"iv": "iviviviviviviviv", "ciphertext": "Y2lwaGVydGV4dA=="}


def test_client_rev_is_refused_and_the_server_rev_still_writes(client):
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers, "2468")
    from tests.termseal import attach
    made = client.post("/api/records", headers=headers, json=attach({
        "kind": "bill", "id": "b-rev", **_cipher(),
        "amount_cents": 1200, "payee": "Sample Vendor", "invoice_number": "INV-100",
        "vendor_site": "https://pay.example.test/bill",
    }))
    assert made.status_code == 200, made.text
    assert made.json()["rev"] == 1
    refused = client.put("/api/records/b-rev", headers=headers, json={
        **_cipher(), "ciphertext": "c3RhbGU=", "rev": 1, "base_rev": 1,
    })
    assert refused.status_code == 422, refused.text
    assert refused.json()["detail"] == "That request was not valid: rev"
    import server
    business_id = client.get("/api/me", headers=headers).json()["business_id"]
    row = server.app.state.box.db.record(business_id, "b-rev")
    assert row["ciphertext"] == _cipher()["ciphertext"]
    missing = client.put("/api/records/b-rev", headers=headers, json={**_cipher(), "ciphertext": "bmV3Y2lwaGVy"})
    assert missing.status_code == 422, missing.text
    assert missing.json()["detail"] == "That request was not valid: base_rev"
    first = client.put("/api/records/b-rev", headers=headers, json={
        **_cipher(), "ciphertext": "bmV3Y2lwaGVy", "base_rev": made.json()["rev"],
    })
    assert first.status_code == 200, first.text
    row = server.app.state.box.db.record(business_id, "b-rev")
    assert row["ciphertext"] == "bmV3Y2lwaGVy"
    assert int(row["rev"]) == 2
    stale = client.put("/api/records/b-rev", headers=headers, json={
        **_cipher(), "ciphertext": "c3RhbGU=", "base_rev": made.json()["rev"],
    })
    assert stale.status_code == 409, stale.text
    assert stale.json()["detail"] == "Someone else changed this bill. Here's the latest version."
    row = server.app.state.box.db.record(business_id, "b-rev")
    assert row["ciphertext"] == "bmV3Y2lwaGVy"
    assert int(row["rev"]) == 2
    terms = {
        "amount_cents": 1200,
        "payee": "Sample Vendor",
        "invoice_number": "INV-100",
        "vendor_site": "https://pay.example.test/bill",
    }
    denied = client.post("/api/bills/b-rev/act", headers=headers, json={
        "action": "approve", "iv": "iviviviviviv2222", "ciphertext": "YXBwcm92ZWQ=",
        "payment_pin": "2468", "rev": 1, "base_rev": int(row["rev"]), **terms,
    })
    assert denied.status_code == 422, denied.text
    assert denied.json()["detail"] == "That request was not valid: rev"
    old = client.post("/api/bills/b-rev/act", headers=headers, json=attach({
        "action": "approve", "iv": "iviviviviviv2222", "ciphertext": "YXBwcm92ZWQ=",
        "payment_pin": "2468", "base_rev": made.json()["rev"], **terms,
    }))
    assert old.status_code == 409, old.text
    actions = [item["action"] for item in server.app.state.box.db.activity(business_id)]
    assert "bill_approve" not in actions
    fresh = client.post("/api/bills/b-rev/act", headers=headers, json=attach({
        "action": "approve", "iv": "iviviviviviv2222", "ciphertext": "YXBwcm92ZWQ=",
        "payment_pin": "2468", "base_rev": int(row["rev"]), **terms,
    }))
    assert fresh.status_code == 200, fresh.text
    rows = [item for item in server.app.state.box.db.activity(business_id) if item["action"] == "bill_approve"]
    assert len(rows) == 1
    from payrun import promise_text, seal_terms
    from tests.termseal import digest
    assert rows[0]["promise"] == promise_text(seal_terms(1200, digest("Sample Vendor", "INV-100", terms["vendor_site"])))


def test_records_since_returns_only_newer_rows(client):
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    older = client.post("/api/records", headers=headers, json={"kind": "bill", "id": "b-old", **_cipher()})
    newer = client.post("/api/records", headers=headers, json={"kind": "vendor", "id": "v-new", **_cipher()})
    assert older.status_code == 200 and newer.status_code == 200
    import server
    business_id = client.get("/api/me", headers=headers).json()["business_id"]
    server.app.state.box.db.conn.execute(
        "UPDATE records SET updated_at=? WHERE id=?",
        ("2020-01-01T00:00:00Z", "b-old"),
    )
    server.app.state.box.db.conn.commit()
    listed = client.get("/api/records", headers=headers, params={"since": "2020-06-01T00:00:00Z"})
    assert listed.status_code == 200, listed.text
    ids = [row["id"] for row in listed.json()["records"]]
    assert ids == ["v-new"]
    assert "rev" in listed.json()["records"][0]


def test_stay_session_expires_and_payment_still_needs_a_pin(client):
    import hashlib
    account, headers = _sign_in(client)
    _agree_and_pin(client, headers, "2468")
    import server
    business_id = client.get("/api/me", headers=headers).json()["business_id"]
    plain = server.app.state.box.db._one(
        "SELECT stay FROM sessions WHERE business_id=? ORDER BY expires_at DESC LIMIT 1",
        (business_id,),
    )
    assert int(plain["stay"]) == 0
    nonce = client.post("/api/auth/nonce", json={"wallet": account.address})
    message = nonce.json()["message"]
    signed = Account.sign_message(encode_defunct(text=message), account.key)
    stayed = client.post("/api/auth/verify", json={
        "wallet": account.address,
        "message": message,
        "signature": signed.signature.hex(),
        "device_id": "device-stay",
        "stay": True,
    })
    assert stayed.status_code == 200, stayed.text
    body = stayed.json()
    assert body["stay"] is True
    cfg = client.get("/api/config").json()
    assert cfg["stay_hours"] > cfg["session_hours"]
    span = body["expires_at"] - time.time()
    assert cfg["stay_hours"] * 3600 - 30 < span < cfg["stay_hours"] * 3600 + 30
    stay_headers = {"Authorization": "Bearer " + body["token"]}
    me = client.get("/api/me", headers=stay_headers)
    assert me.status_code == 200
    assert me.json()["stay"] is True
    made = client.post("/api/records", headers=stay_headers, json={"kind": "bill", "id": "b-stay", **_cipher()})
    assert made.status_code == 200, made.text
    missing = client.post("/api/bills/b-stay/act", headers=stay_headers, json={
        "action": "approve", "iv": "iviviviviviv2222", "ciphertext": "bmV3Y2lwaGVy",
        "base_rev": made.json()["rev"],
    })
    assert missing.status_code == 400
    assert missing.json()["detail"] == "Enter your payment PIN."
    token_hash = hashlib.sha256(body["token"].encode()).hexdigest()
    server.app.state.box.db.conn.execute(
        "UPDATE sessions SET expires_at=? WHERE token_hash=?",
        (time.time() - 5, token_hash),
    )
    server.app.state.box.db.conn.commit()
    expired = client.get("/api/me", headers=stay_headers)
    assert expired.status_code == 401
    nonce = client.post("/api/auth/nonce", json={"wallet": account.address})
    message = nonce.json()["message"]
    signed = Account.sign_message(encode_defunct(text=message), account.key)
    stayed = client.post("/api/auth/verify", json={
        "wallet": account.address, "message": message, "signature": signed.signature.hex(),
        "device_id": "device-stay-2", "stay": True,
    })
    assert stayed.status_code == 200, stayed.text
    stay_headers = {"Authorization": "Bearer " + stayed.json()["token"]}
    token_hash = hashlib.sha256(stayed.json()["token"].encode()).hexdigest()
    logged = client.post("/api/auth/logout", headers=stay_headers)
    assert logged.status_code == 200, logged.text
    dead = client.get("/api/me", headers=stay_headers)
    assert dead.status_code == 401
    assert server.app.state.box.db.session_by_hash(token_hash) is None


def _paid_confirmed_js(bills, activity):
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    src = (root / "static/js/alerts.js").read_text(encoding="utf-8")
    src = re.sub(r'from "\./format\.js\?v=[^"]+"', 'from "./static/js/format.js"', src)
    runner = src + "\nconst bills = " + json.dumps(bills) + ";\nconst activity = " + json.dumps(activity) + ";\nconsole.log(JSON.stringify(bills.map((bill) => paidConfirmed(bill, activity))));\n"
    result = subprocess.run(["node", "--input-type=module", "-e", runner], cwd=root, check=True, capture_output=True, text=True)  # noqa: S603, S607  argument list is written here; the shell is not used; the program name is a fixed tool, not a request value
    return json.loads(result.stdout)


def test_demo_reset_keeps_members_and_reseeds_paid_confirmation(monkeypatch, tmp_path):
    hosted = _fresh(monkeypatch, tmp_path / "hosted")
    _owner, headers = _sign_in(hosted)
    _agree_and_pin(hosted, headers, "2468")
    blocked = hosted.post("/api/demo/reset", headers=headers, json={"payment_pin": "2468"})
    assert blocked.status_code == 403

    demo = _fresh(monkeypatch, tmp_path / "demo", mode="demo")
    _owner, owner_headers = _sign_in(demo)
    _agree_and_pin(demo, owner_headers, "2468")
    approver = Account.from_key("0x" + "22" * 32)
    invited = demo.post("/api/members/invite", headers=owner_headers, json={"wallet": approver.address, "payment_pin": "2468"})
    assert invited.status_code == 200, invited.text
    _accept(demo, "0x" + "22" * 32, invited.json()["business_id"])
    _person, approver_headers = _sign_in(demo, "0x" + "22" * 32)
    _agree_and_pin(demo, approver_headers, "1357")
    forbidden = demo.post("/api/demo/reset", headers=approver_headers, json={"payment_pin": "1357"})
    assert forbidden.status_code == 403
    wrong = demo.post("/api/demo/reset", headers=owner_headers, json={"payment_pin": "0000"})
    assert wrong.status_code == 403
    made = demo.post("/api/records", headers=owner_headers, json={"kind": "bill", "id": "b-old", **_cipher()})
    assert made.status_code == 200, made.text
    reset = demo.post("/api/demo/reset", headers=owner_headers, json={"payment_pin": "2468"})
    assert reset.status_code == 200, reset.text
    import server
    business_id = demo.get("/api/me", headers=owner_headers).json()["business_id"]
    assert server.app.state.box.db.records(business_id) == []
    members = server.app.state.box.db.members(business_id)
    assert len(members) == 2
    assert members[0]["pay_pin_hash"]
    actions = [row["action"] for row in server.app.state.box.db.activity(business_id)]
    assert actions == ["demo_reset"]
    sample = [("b-nd1", "ND-1001"), ("b-nd2", "ND-1002"), ("b-nd3", "ND-1003")]
    bills = []
    activity = [{"action": "demo_reset", "target": ""}]
    for bill_id, _number in sample:
        created = demo.post("/api/records", headers=owner_headers, json={"kind": "bill", "id": bill_id, **_cipher()})
        assert created.status_code == 200, created.text
        marked = demo.post(f"/api/bills/{bill_id}/act", headers=owner_headers, json={
            "action": "mark_hand", "iv": "iviviviviviv2222", "ciphertext": "cGFpZA==",
            "payment_pin": "2468",
            "base_rev": created.json()["rev"],
        })
        assert marked.status_code == 200, marked.text
        bills.append({"id": bill_id, "status": "Paid"})
        activity.append({"action": "bill_mark_hand", "target": bill_id})
    assert _paid_confirmed_js(bills, activity) == [True, True, True]


def test_demo_name_only_profile_passes_step_1_and_hosted_does_not():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    src = strip_build((root / "static/js/sample.js").read_text(encoding="utf-8"))
    src = src.replace('from "./program.js"', 'from "./static/js/program.js"').replace("export ", "")
    src += r'''
const sample = sampleCompany().profile;
if (sample.region !== "IL" || sample.phone !== "(217) 555-0100") throw new Error("sample phone or state");
if (sample.address1 !== "100 Example St" || sample.city !== "Springfield" || sample.postal !== "00000") throw new Error("sample address");
if (sample.country !== "United States" || sample.email !== "demo@example.com" || !String(sample.tax_id).endsWith("0000")) throw new Error("sample identity");
if (!phoneAccepted("(217) 555-0100")) throw new Error("phone format rejected");
const demo = applySetupProfile("demo", { legal_name: "Kept Bakery", name: "Kept Bakery" }, {});
if (demo.blocked || !demo.skipStep1) throw new Error("demo name-only still blocked");
if (demo.draft.legal_name !== "Kept Bakery" || demo.draft.address1 !== "100 Example St") throw new Error("demo fill");
if (demo.draft.region !== "IL" || demo.draft.phone !== "(217) 555-0100" || demo.draft.city !== "Springfield") throw new Error("demo fields");
const typed = applySetupProfile("demo", { legal_name: "Kept Bakery" }, { address1: "9 Kept Ave" });
if (typed.draft.address1 !== "9 Kept Ave" || typed.draft.city !== "Springfield") throw new Error("typed field overwritten");
const fresh = applySetupProfile("demo", {}, {});
if (fresh.blocked || fresh.skipStep1 || fresh.draft.phone !== "(217) 555-0100") throw new Error("new demo step 1");
const hosted = applySetupProfile("self-hosted", { legal_name: "Real Co" }, {});
if (!hosted.blocked || hosted.skipStep1 || hosted.draft.address1) throw new Error("hosted name-only must stop");
console.log("ok");
'''
    result = subprocess.run(["node", "--input-type=module", "-e", src], cwd=root, check=True, capture_output=True, text=True)  # noqa: S603, S607  argument list is written here; the shell is not used; the program name is a fixed tool, not a request value
    assert result.stdout.strip() == "ok"


def test_show_password_needs_the_payment_pin(client):
    """Show is allowed for an owner or an approver only after that person's PIN."""
    from pathlib import Path
    import server

    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    made = client.post("/api/records", headers=headers, json={
        "kind": "login", "id": "login-1", "iv": "iviviviviviviviv",
        "ciphertext": "c2FtcGxlLWxvZ2lu", "payment_pin": "482913",
    })
    assert made.status_code == 200, made.text
    bill = _bill(client, headers, "bill-1")
    missing = _show_login(client, headers, "no-such-login")
    assert missing.status_code == 404
    assert missing.json()["detail"] == "That login is not on this business."
    bad = _show_login(client, headers, "nope!")
    assert bad.status_code == 404
    other = _show_login(client, headers, bill["id"])
    assert other.status_code == 404
    me = client.get("/api/me", headers=headers)
    assert me.json()["pay_fails"] == 0

    wrong = _show_login(client, headers, "login-1", payment_pin="0000")
    assert wrong.status_code == 403
    assert wrong.json()["detail"] == "Wrong payment PIN."
    assert "ok" not in wrong.json()
    assert client.get("/api/me", headers=headers).json()["pay_fails"] == 1
    business_id = me.json()["business_id"]

    def shown(wallet):
        rows = server.app.state.box.db.activity(business_id)
        return [
            row for row in rows
            if row["action"] == "password shown" and row["wallet"] == wallet.lower()
        ]

    assert shown(_owner.address) == []
    listed = client.get("/api/records?kind=login", headers=headers)
    assert listed.status_code == 200, listed.text
    assert "c2FtcGxlLWxvZ2lu" not in listed.text
    for _ in range(8):
        ok = _show_login(client, headers, "login-1")
        assert ok.status_code == 200, ok.text
        assert ok.json()["ok"] is True
        assert ok.json()["part"] == "record"
        assert ok.json()["ciphertext"] == "c2FtcGxlLWxvZ2lu"
    assert client.get("/api/me", headers=headers).json()["pay_fails"] == 0
    assert len(shown(_owner.address)) == 8
    assert all(row["target"] == "login-1" for row in shown(_owner.address))
    ninth = _show_login(client, headers, "login-1")
    assert ninth.status_code == 429
    assert ninth.json()["detail"] == "Too many password views. Wait and try again."
    assert "c2FtcGxlLWxvZ2lu" not in ninth.text
    assert len(shown(_owner.address)) == 8

    approver = Account.from_key("0x" + "44" * 32)
    invited = client.post("/api/members/invite", headers=headers, json={
        "wallet": approver.address, "payment_pin": "482913",
    })
    assert invited.status_code == 200, invited.text
    _accept(client, "0x" + "44" * 32, invited.json()["business_id"])
    _share_vault(client, headers, invited.json()["id"])
    _person, approver_headers = _sign_in(client, "0x" + "44" * 32)
    _agree_and_pin(client, approver_headers, "1357")
    opened = _show_login(client, approver_headers, "login-1", payment_pin="1357")
    assert opened.status_code == 200, opened.text
    assert opened.json()["ciphertext"] == "c2FtcGxlLWxvZ2lu"
    assert len(shown(approver.address)) == 1
    people = client.get("/api/team", headers=headers).json()["members"]
    approver_id = next(person["id"] for person in people if person["wallet"] == approver.address.lower())
    server.app.state.box.db.update_member(approver_id, role="reader")
    blocked = _show_login(client, approver_headers, "login-1", payment_pin="1357")
    assert blocked.status_code == 403
    assert blocked.json()["detail"] == "Not allowed"
    assert "c2FtcGxlLWxvZ2lu" not in blocked.text
    assert len(shown(approver.address)) == 1

    app_js = (Path(__file__).resolve().parents[1] / "static/js/app.js").read_text()
    fn = app_js.split("async function revealLogin(el) {", 1)[1].split("\nasync function ", 1)[0]
    assert "/show" in fn
    assert fn.index("await askPin()") < fn.index("/show") < fn.index("S.revealId = id")


def test_each_business_can_keep_its_own_profile_record(tmp_path):
    import sqlite3
    from db import DB

    path = tmp_path / "old.db"
    conn = sqlite3.connect(path)
    conn.execute(
        """CREATE TABLE records (
          id TEXT PRIMARY KEY,
          business_id TEXT NOT NULL,
          kind TEXT NOT NULL,
          iv TEXT NOT NULL,
          ciphertext TEXT NOT NULL,
          created_at TEXT NOT NULL,
          updated_at TEXT NOT NULL,
          rev INTEGER NOT NULL DEFAULT 1
        )"""
    )
    conn.commit()
    conn.close()
    db = DB(path)
    one = db.create_business("demo", 100, "{}", {})
    two = db.create_business("demo", 100, "{}", {})
    db.put_record(one, "profile", "profile", "iv", "aa")
    db.put_record(two, "profile", "profile", "iv", "bb")
    assert db.record(one, "profile")["ciphertext"] == "aa"
    assert db.record(two, "profile")["ciphertext"] == "bb"
    db.close()
