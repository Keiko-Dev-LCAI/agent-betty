"""A checked sign-in is counted apart from the address. An approver's desk stays theirs."""

import limits
from eth_account import Account

from tests.test_api import _agree_and_pin, _fresh, _sign_in


def _scope(peer, headers):
    return {"client": (peer, 4000), "headers": headers}


def _header(name, value):
    return (name.encode(), value.encode())


def _buckets(app):
    for item in app.user_middleware:
        if getattr(item, "cls", None) is limits.RequestGate:
            return item.kwargs["box"].limits
    raise AssertionError("no gate")


def test_hosting_proxy_trusts_only_its_own_peer(monkeypatch):
    monkeypatch.setenv("HOSTING_PROXY_NETS", "203.0.113.0/24")
    trusted = _scope("203.0.113.10", [
        _header("x-real-ip", "198.51.100.20"),
        _header("x-forwarded-for", "198.51.100.99"),
        _header("cf-connecting-ip", "192.0.2.8"),
    ])
    assert limits.client_key(trusted) == limits.bucket_key("198.51.100.20")
    outside = _scope("198.51.100.1", [
        _header("x-real-ip", "203.0.113.50"),
        _header("x-forwarded-for", "192.0.2.9"),
    ])
    assert limits.client_key(outside) == limits.bucket_key("198.51.100.1")


def test_hosting_proxy_then_cloudflare(monkeypatch):
    monkeypatch.setenv("HOSTING_PROXY_NETS", "203.0.113.0/24")
    scope = _scope("203.0.113.10", [
        _header("x-real-ip", "173.245.48.9"),
        _header("cf-connecting-ip", "198.51.100.40"),
        _header("x-forwarded-for", "192.0.2.1"),
    ])
    assert limits.client_key(scope) == limits.bucket_key("198.51.100.40")


def test_missing_or_invalid_real_ip_stays_on_the_peer(monkeypatch):
    monkeypatch.setenv("HOSTING_PROXY_NETS", "203.0.113.0/24")
    missing = _scope("203.0.113.10", [_header("x-forwarded-for", "198.51.100.7")])
    assert limits.client_key(missing) == limits.bucket_key("203.0.113.10")
    invalid = _scope("203.0.113.10", [
        _header("x-real-ip", "not-an-ip"),
        _header("x-forwarded-for", "198.51.100.7"),
    ])
    assert limits.client_key(invalid) == limits.bucket_key("203.0.113.10")


def test_invalid_cidr_is_skipped(monkeypatch):
    monkeypatch.setenv("HOSTING_PROXY_NETS", "not-a-net, 192.0.2.0/24")
    nets = [str(net) for net in limits.hosting_nets()]
    assert nets == ["192.0.2.0/24"]
    scope = _scope("192.0.2.4", [_header("x-real-ip", "198.51.100.15")])
    assert limits.client_key(scope) == limits.bucket_key("198.51.100.15")


def test_empty_setting_ignores_forwarded_headers(monkeypatch):
    monkeypatch.delenv("HOSTING_PROXY_NETS", raising=False)
    scope = _scope("127.0.0.1", [
        _header("x-real-ip", "198.51.100.15"),
        _header("x-forwarded-for", "203.0.113.9"),
        _header("cf-connecting-ip", "203.0.113.50"),
    ])
    assert limits.client_key(scope) == limits.bucket_key("127.0.0.1")


def test_a_made_up_token_does_not_open_an_allowance(monkeypatch, tmp_path):
    # The read burst is 100 and refills at 2 per second. Hold the limiter clock
    # so the 101st call is refused even when asyncio debug makes the calls slow.
    monkeypatch.setattr(limits, "monotonic_now", lambda: 1_700_000_000.0)
    monkeypatch.delenv("HOSTING_PROXY_NETS", raising=False)
    first = Account.create()
    second = Account.create()
    client = _fresh(monkeypatch, tmp_path, mode="demo", owner=first.address, DEMO_PUBLIC="1")
    for _ in range(100):
        assert client.get("/api/config").status_code == 200
    blocked = client.get("/api/config")
    assert blocked.status_code == 429
    assert "Wait" in blocked.json()["detail"]
    assert blocked.headers.get("retry-after")
    fake = client.get("/api/config", headers={"Authorization": "Bearer made-up.token"})
    assert fake.status_code == 429
    buckets = _buckets(client.app)
    assert not any(str(key).startswith("who:") for key in buckets.rows)
    home = client.get("/")
    assert home.status_code == 200
    _account, headers = _sign_in(client, first)
    assert not any(str(key).startswith("who:") for key in buckets.rows)
    _agree_and_pin(client, headers)
    mine = client.get("/api/me", headers=headers)
    assert mine.status_code == 200
    assert any(str(key).startswith("who:") for key in buckets.rows)
    for _ in range(99):
        assert client.get("/api/me", headers=headers).status_code == 200
    assert client.get("/api/me", headers=headers).status_code == 429
    _other, other_headers = _sign_in(client, second)
    _agree_and_pin(client, other_headers)
    assert client.get("/api/me", headers=other_headers).status_code == 200


def test_an_approver_desk_has_no_owner_slice(monkeypatch, tmp_path):
    monkeypatch.delenv("HOSTING_PROXY_NETS", raising=False)
    owner = Account.create()
    client = _fresh(monkeypatch, tmp_path, mode="demo", owner=owner.address, DEMO_PUBLIC="1")
    _account, headers = _sign_in(client, owner)
    _agree_and_pin(client, headers)
    opened = client.get("/api/desk", headers=headers)
    assert opened.status_code == 200, opened.text
    body = opened.json()
    assert "records" in body
    assert isinstance(body["demo_caps"], dict)
    assert "partners" in body["agents"]
    preview = client.post("/api/demo/preview", headers=headers, json={"role": "approver"})
    assert preview.status_code == 200, preview.text
    limited = client.get("/api/desk", headers=headers)
    assert limited.status_code == 200, limited.text
    desk = limited.json()
    assert "records" in desk
    assert desk["demo_caps"] is None
    assert "partners" not in desk["agents"]
    assert "bills" in desk["agents"]
    changed = client.get("/api/desk/changes", headers=headers, params={"since": "2020-01-01T00:00:00Z"})
    assert changed.status_code == 200, changed.text
    assert "records" in changed.json()
    bad = client.get("/api/desk/changes", headers=headers, params={"since": "nope"})
    assert bad.status_code == 400
