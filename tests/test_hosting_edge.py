"""HOSTING_EDGE names the public edge. It stays off unless the setting says railway."""

import ipaddress
import secrets
from pathlib import Path

import gateway
import limits
import quota
from db import DB

ROOT = Path(__file__).resolve().parents[1]
CAP = 8


class Box:
    def __init__(self, database):
        self.db = database
        self.mode = "demo"
        self.ai_mode = "live"
        self.owner_wallet = ""
        self.demo_admins = set()
        self.demo_job_cap = 400
        self.demo_ask_cap = 10
        self.demo_lcai_cap = 8
        self.tester_job_cap = 5
        self.tester_lcai_cap = 20
        self.demo_summary_cap = 2
        self.demo_form_cap = 3
        self.demo_pay_cap = 3
        self.demo_runs_cap = 1
        self.demo_ip_cap = CAP
        self.demo_reserved = 0


def _wallet() -> str:
    return "0x" + secrets.token_hex(20)


def _v4(index: int) -> str:
    return str(ipaddress.IPv4Address(0x5A000001 + index))


def _scope(peer: str, **headers):
    raw = [(name.lower().encode(), value.encode()) for name, value in headers.items()]
    return {"client": (peer, 443), "headers": raw}


def _cloudflare_peer() -> str:
    text = (ROOT / "lists" / "cloudflare_ips.txt").read_text(encoding="utf-8")
    for line in text.splitlines():
        row = line.strip()
        if not row or row.startswith("#"):
            continue
        net = ipaddress.ip_network(row, strict=False)
        if isinstance(net, ipaddress.IPv4Network):
            return str(next(net.hosts()))
    raise AssertionError("no cloudflare range on file")


def _jobs(database, day: str, ip: str) -> int:
    row = database._one("SELECT n FROM demo_ip_jobs WHERE day=? AND ip=?", (day, ip))
    return int(row["n"]) if row else 0


def test_edge_off_ignores_a_made_up_header(monkeypatch):
    monkeypatch.delenv("HOSTING_EDGE", raising=False)
    monkeypatch.delenv("HOSTING_PROXY_NETS", raising=False)
    peer = _v4(1)
    other = _v4(2)
    scope = _scope(peer, **{"X-Real-IP": other, "X-Forwarded-For": _v4(3), "CF-Connecting-IP": _v4(4)})
    assert limits.client_key(scope) == peer
    assert limits.hosting_edge() == ""


def test_two_visitors_on_one_proxy_have_separate_counts(monkeypatch, tmp_path):
    monkeypatch.setenv("HOSTING_EDGE", "railway")
    monkeypatch.delenv("HOSTING_PROXY_NETS", raising=False)
    database = DB(tmp_path / "edge.db")
    box = Box(database)
    day = quota.pay_day()
    peer = _v4(10)
    first = _v4(11)
    second = _v4(12)
    for _ in range(CAP):
        reason, hold = gateway.take(box, _wallet(), "office", limits.client_key(_scope(peer, **{"X-Real-IP": first})))
        assert reason == ""
        assert hold["ip"] == first
    reason, hold = gateway.take(box, _wallet(), "office", limits.client_key(_scope(peer, **{"X-Real-IP": second})))
    assert reason == ""
    assert hold["ip"] == second
    assert _jobs(database, day, first) == CAP
    assert _jobs(database, day, second) == 1


def test_one_visitor_across_forty_four_proxies_stops_at_the_cap(monkeypatch, tmp_path):
    monkeypatch.setenv("HOSTING_EDGE", "Railway")
    monkeypatch.delenv("HOSTING_PROXY_NETS", raising=False)
    database = DB(tmp_path / "edge.db")
    box = Box(database)
    day = quota.pay_day()
    visitor = _v4(20)
    opened = 0
    for index in range(44):
        peer = _v4(100 + index)
        scope = _scope(
            peer,
            **{"X-Real-IP": visitor, "X-Forwarded-For": _v4(300 + index)},
        )
        reason, _hold = gateway.take(box, _wallet(), "office", limits.client_key(scope))
        if reason == "":
            opened += 1
        else:
            assert reason == "ip"
    assert opened == CAP
    assert _jobs(database, day, visitor) == CAP
    other = _v4(21)
    reason, hold = gateway.take(box, _wallet(), "office", limits.client_key(_scope(_v4(90), **{"X-Real-IP": other})))
    assert reason == ""
    assert hold["ip"] == other


def test_a_cloudflare_edge_address_continues_to_the_visitor(monkeypatch):
    monkeypatch.setenv("HOSTING_EDGE", "railway")
    monkeypatch.delenv("HOSTING_PROXY_NETS", raising=False)
    peer = _cloudflare_peer()
    visitor = _v4(30)
    scope = _scope(peer, **{"X-Real-IP": peer, "CF-Connecting-IP": visitor, "X-Forwarded-For": _v4(31)})
    assert limits.client_key(scope) == visitor


def test_a_private_peer_still_uses_the_edge_header(monkeypatch):
    monkeypatch.setenv("HOSTING_EDGE", "railway")
    monkeypatch.delenv("HOSTING_PROXY_NETS", raising=False)
    visitor = _v4(40)
    scope = _scope(str(ipaddress.IPv4Address(0x0A010203)), **{"X-Real-IP": visitor})
    assert limits.client_key(scope) == visitor


def test_a_missing_edge_header_stays_on_the_peer(monkeypatch):
    monkeypatch.setenv("HOSTING_EDGE", "railway")
    peer = _v4(50)
    scope = _scope(peer, **{"X-Real-IP": "not-an-address", "X-Forwarded-For": _v4(51)})
    assert limits.client_key(scope) == peer


def test_another_word_leaves_the_edge_off(monkeypatch):
    monkeypatch.setenv("HOSTING_EDGE", "other")
    peer = _v4(60)
    scope = _scope(peer, **{"X-Real-IP": _v4(61)})
    assert limits.hosting_edge() == ""
    assert limits.client_key(scope) == peer
