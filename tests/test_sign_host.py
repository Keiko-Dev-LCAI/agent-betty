"""A company's own copy signs in at the address it was opened at, then only that address."""

from eth_account import Account
from eth_account.messages import encode_defunct

import limits
import signmsg
from tests.test_api import _fresh, terms_payload

FIRST = "desk.northglass.example"
OTHER = "pay.cedar-mill.example"
PUBLIC = "https://ledger.holm.example"
LAN = "10.4.8.15:8088"
FORGED = "evil.not-trusted.example"
EDGE = "edge.holm.example"


def _real(monkeypatch):
    monkeypatch.setattr(signmsg, "testing_client", lambda: False)


def _signed(account, message):
    signed = Account.sign_message(encode_defunct(text=message), account.key)
    return signed.signature.hex()


def _nonce(client, account, host, extra=None):
    headers = {"host": host}
    if extra:
        headers.update(extra)
    return client.post("/api/auth/nonce", json={"wallet": account.address}, headers=headers)


def _sign(client, account, host):
    opened = _nonce(client, account, host)
    assert opened.status_code == 200, opened.text
    message = opened.json()["message"]
    assert message.startswith(host + " wants you to sign in")
    verified = client.post("/api/auth/verify", headers={"host": host}, json={
        "wallet": account.address,
        "message": message,
        "signature": _signed(account, message),
        "device_id": "northglass-desk",
    })
    assert verified.status_code == 200, verified.text
    return verified.json()["token"], message


def test_a_real_run_rejects_the_demo_name_and_the_test_client():
    allowed = signmsg.allowed_hosts("self-hosted", "", "", "", False, "testserver", testing=False)
    assert "testserver" not in allowed
    assert "agentbetty.win" not in allowed
    demo = signmsg.allowed_hosts("demo", "", "", "", False, "testserver", testing=False)
    assert "agentbetty.win" in demo
    assert "testserver" not in demo
    assert "localhost" in allowed


def test_a_forwarded_host_counts_only_from_a_trusted_proxy(monkeypatch):
    monkeypatch.delenv("HOSTING_EDGE", raising=False)
    monkeypatch.delenv("HOSTING_PROXY_NETS", raising=False)
    scope = {
        "client": ("203.0.113.8", 443),
        "scheme": "http",
        "headers": [
            (b"host", FIRST.encode()),
            (b"x-forwarded-host", FORGED.encode()),
            (b"x-forwarded-proto", b"https"),
        ],
    }
    assert limits.opened_host(scope) == FIRST
    assert limits.opened_scheme(scope) == "http"
    monkeypatch.setenv("HOSTING_EDGE", "railway")
    assert limits.opened_host(scope) == FORGED
    assert limits.opened_scheme(scope) == "https"


def test_the_first_sign_in_saves_the_opened_address_and_a_later_one_is_plain(monkeypatch, tmp_path):
    _real(monkeypatch)
    owner = Account.create()
    client = _fresh(monkeypatch, tmp_path, mode="self-hosted", owner=owner.address)
    refused = _nonce(client, owner, "agentbetty.win")
    assert refused.status_code == 400
    assert refused.json()["detail"] == signmsg.host_refused("", "", "self-hosted")
    assert "Sign-in message is not valid." not in refused.json()["detail"]
    tool = _nonce(client, owner, "testserver")
    assert tool.status_code == 400
    assert "testserver" not in tool.json()["detail"]
    lan = _nonce(client, owner, LAN)
    assert lan.status_code == 200, lan.text
    assert lan.json()["message"].startswith(LAN + " wants you to sign in")
    token, _message = _sign(client, owner, FIRST)
    saved = client.get("/api/config").json()
    assert saved["sign_host"] == FIRST
    assert saved["sign_host_pending"] == ""
    blocked = _nonce(client, owner, OTHER)
    assert blocked.status_code == 400
    assert FIRST in blocked.json()["detail"]
    assert "Sign-in message is not valid." not in blocked.json()["detail"]
    headers = {"Authorization": "Bearer " + token}
    agreed = client.post("/api/terms", headers=headers, json=terms_payload())
    assert agreed.status_code == 200, agreed.text
    asked = client.post("/api/settings/sign-host", headers=headers, json={"address": OTHER})
    assert asked.status_code == 200, asked.text
    assert asked.json()["sign_host"] == FIRST
    assert asked.json()["sign_host_pending"] == OTHER
    guest = Account.create()
    guest_try = _nonce(client, guest, OTHER)
    assert guest_try.status_code == 400
    assert FIRST in guest_try.json()["detail"]
    assert "Sign-in message is not valid." not in guest_try.json()["detail"]
    owner_try = _nonce(client, owner, OTHER)
    assert owner_try.status_code == 200, owner_try.text
    _sign(client, owner, OTHER)
    moved = client.get("/api/config").json()
    assert moved["sign_host"] == OTHER
    assert moved["sign_host_pending"] == ""
    again = _nonce(client, guest, OTHER)
    assert again.status_code == 200, again.text


def test_the_public_setting_still_signs_in_after_another_address_is_saved(monkeypatch, tmp_path):
    _real(monkeypatch)
    owner = Account.create()
    client = _fresh(
        monkeypatch, tmp_path, mode="self-hosted", owner=owner.address, BETTY_PUBLIC_URL=PUBLIC,
    )
    _sign(client, owner, FIRST)
    opened = _nonce(client, owner, "ledger.holm.example")
    assert opened.status_code == 200, opened.text
    assert opened.json()["message"].startswith("ledger.holm.example wants you to sign in")
    forged = _nonce(client, owner, FIRST, {"x-forwarded-host": EDGE})
    assert forged.status_code == 200, forged.text
    assert forged.json()["message"].startswith(FIRST + " wants you to sign in")
    edged = _fresh(
        monkeypatch, tmp_path / "edge", mode="self-hosted", owner=owner.address,
        HOSTING_EDGE="railway", BETTY_PUBLIC_URL="",
    )
    opened_edge = _nonce(edged, owner, "internal.holm.example", {"x-forwarded-host": EDGE})
    assert opened_edge.status_code == 200, opened_edge.text
    assert opened_edge.json()["message"].startswith(EDGE + " wants you to sign in")
