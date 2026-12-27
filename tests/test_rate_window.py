"""Moving-window limits: one address, one company, and device rows."""

from eth_account import Account
from fastapi.testclient import TestClient

import limits
from limits import DEVICE_CAP
from tests.test_api import _accept, _agree_and_pin, _fresh, _sign_in
from tests.test_login_dq import _secret

# Not the fixture PIN. The report does not copy these digits.
PIN = "739164"
WRONG = "258014"
NONCES = 48
DEVICES = 14


def _client(app, host):
    return TestClient(app, client=(host, 4400))


def test_a_spent_burst_refills_one_hit_at_the_plan_rate(monkeypatch):
    clock = {"now": 1_000_000.0}
    monkeypatch.setattr(limits, "monotonic_now", lambda: clock["now"])
    buckets = limits.Buckets()
    amount, rate = limits.PLAN["signin"]
    for _ in range(amount):
        assert buckets.allow("probe", "signin")
    assert buckets.allow("probe", "signin") is False
    clock["now"] += 0.2
    assert buckets.allow("probe", "signin") is False
    clock["now"] += 0.8
    assert buckets.allow("probe", "signin") is True
    assert buckets.allow("probe", "signin") is False


def test_one_address_nonce_flood_is_limited(monkeypatch, tmp_path):
    home = _fresh(monkeypatch, tmp_path, mode="demo", owner="", DEMO_PUBLIC="1")
    flood = _client(home.app, "192.0.2.40")
    wallet = "0x" + "ab" * 20
    statuses = []
    for _ in range(NONCES):
        got = flood.post("/api/auth/nonce", json={"wallet": wallet})
        statuses.append(got.status_code)
        if got.status_code == 429:
            assert "Too many requests" in got.json()["detail"]
            assert got.headers.get("retry-after")
    assert statuses.count(200) == limits.PLAN["signin"][0]
    assert 429 in statuses
    assert statuses[-1] == 429


def test_two_companies_keep_reading_while_one_address_floods_sign_in(monkeypatch, tmp_path):
    home = _fresh(monkeypatch, tmp_path, mode="demo", owner="", DEMO_PUBLIC="1")
    app = home.app
    people = []
    for host in ("192.0.2.41", "192.0.2.42"):
        client = _client(app, host)
        _account, headers = _sign_in(client, Account.create())
        _agree_and_pin(client, headers, PIN)
        people.append((client, headers))
    flood = _client(app, "192.0.2.77")
    wallet = "0x" + "cd" * 20
    limited = False
    for _ in range(NONCES):
        got = flood.post("/api/auth/nonce", json={"wallet": wallet})
        if got.status_code == 429:
            limited = True
            assert "Too many requests" in got.json()["detail"]
    assert limited
    for client, headers in people:
        mine = client.get("/api/me", headers=headers)
        assert mine.status_code == 200, mine.text


def test_wrong_pins_from_several_wallets_share_one_company_window(monkeypatch, tmp_path):
    home = _fresh(monkeypatch, tmp_path, mode="demo", owner="", DEMO_PUBLIC="1")
    app = home.app
    owner = _client(app, "192.0.2.51")
    _account, headers = _sign_in(owner, Account.create())
    _agree_and_pin(owner, headers, PIN)
    business = owner.get("/api/me", headers=headers).json()["business_id"]
    seats = [(owner, headers)]
    for host in ("192.0.2.52", "192.0.2.53", "192.0.2.54"):
        key = Account.create()
        invited = owner.post("/api/members/invite", headers=headers, json={
            "wallet": key.address, "payment_pin": PIN,
        })
        assert invited.status_code == 200, invited.text
        person = _client(app, host)
        _accept(person, key, business)
        _who, person_headers = _sign_in(person, key, business)
        _agree_and_pin(person, person_headers, PIN)
        seats.append((person, person_headers))
    assert len(seats) == 4
    codes = []
    for client, seat_headers in seats:
        for _ in range(5):
            got = client.post("/api/pin/check", headers=seat_headers, json={"pin": WRONG})
            codes.append(got.status_code)
            if got.status_code == 429:
                assert "Too many requests" in got.json()["detail"]
                assert got.headers.get("retry-after")
    assert 429 in codes
    assert codes.count(403) >= 5
    other = _client(app, "192.0.2.61")
    _other, other_headers = _sign_in(other, Account.create())
    _agree_and_pin(other, other_headers, PIN)
    for _ in range(2):
        got = other.post("/api/pin/check", headers=other_headers, json={"pin": WRONG})
        assert got.status_code == 403, got.text
        assert got.json()["detail"] == "Wrong payment PIN."


def test_fourteen_device_rows_name_the_older_ones(monkeypatch, tmp_path):
    assert DEVICES != 30
    assert DEVICES > DEVICE_CAP
    client = _fresh(monkeypatch, tmp_path)
    _account, headers = _sign_in(client)
    stored = []
    for index in range(1, DEVICES + 1):
        device = f"cedar-lane-14-{index:02d}"
        response = _secret(client, headers, {
            "device_id": device, "verifier": "cedar-seal-14-rows", "reset": True,
        })
        if response.status_code == 200:
            stored.append(device)
            continue
        assert response.status_code == 403, response.text
        detail = response.json()["detail"]
        assert "older" in detail.lower()
        assert device not in detail
        assert "secret" not in response.json()
        for prior in stored:
            assert prior in detail
    assert len(stored) == DEVICE_CAP
    assert len(stored) < DEVICES
