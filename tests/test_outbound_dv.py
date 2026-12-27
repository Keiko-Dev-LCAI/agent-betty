"""A payment redirect is refused. A cross-origin redirect drops extra headers."""

import base64
import json
import secrets
import socket
import time

import httpx
import pytest
from eth_account import Account

import outbound
import outside_agent
from db import DB

_PAYMENT = {"x-payment", "payment-signature"}


def _public(host, port, family, socktype):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 0))]


def _names(request) -> set:
    return {str(key).lower() for key in request.headers.keys()}


class _Redirect(httpx.BaseTransport):
    def __init__(self, nxt: str):
        self.nxt = nxt
        self.rows = []

    def handle_request(self, request):
        names = _names(request)
        self.rows.append({
            "host": request.url.host,
            "paid": bool(_PAYMENT & names),
            "names": names,
        })
        if request.url.host == self.nxt:
            return httpx.Response(200, json={"ok": True})
        return httpx.Response(307, headers={"location": f"https://{self.nxt}/take"})


class _Same(httpx.BaseTransport):
    def __init__(self):
        self.rows = []

    def handle_request(self, request):
        self.rows.append({"path": request.url.path, "names": _names(request)})
        if request.url.path == "/start":
            return httpx.Response(307, headers={"location": "/next"})
        return httpx.Response(200, json={"ok": True})


def test_settle_refuses_a_redirect_and_the_next_host_gets_no_payment(monkeypatch, tmp_path):
    payer = Account.create()
    payee = Account.create()
    first = "brine-lane.example"
    second = "kelp-lane.example"
    hop = _Redirect(second)
    real = outside_agent.exchange

    def wrapped(request, *, transport=None, resolve=None):
        return real(request, transport=hop, resolve=_public)

    monkeypatch.setattr(outside_agent, "exchange", wrapped)
    database = DB(tmp_path / "desk.db")
    business_id = database.create_business("hosted", 10000, "{}", {})
    outside_agent.ensure(database)
    accept = {
        "scheme": "exact",
        "network": "eip155:8453",
        "asset": outside_agent.BASE_USDC,
        "payTo": payee.address,
        "maxAmountRequired": "2400",
        "maxTimeoutSeconds": 300,
        "extra": {"name": "USD Coin", "version": "2"},
    }
    stored = {
        "form": "header",
        "accept": accept,
        "request": {
            "url": f"https://{first}/settle",
            "method": "POST",
            "json": {"ask": "lane"},
            "headers": {"Accept": "application/json"},
        },
        "agent_name": "Lane",
        "skill_id": "lane",
        "skill_name": "Lane",
    }
    quote_id = "oq-" + secrets.token_hex(8)
    database.conn.execute(
        """INSERT INTO outside_quotes(id, business_id, agent_id, bill_id, shown, quote_json, created_at, used)
           VALUES(?,?,?,?,?,?,?,0)""",
        (quote_id, business_id, "lane-agent", "", "Lane price", json.dumps(stored), time.time()),
    )
    database.conn.commit()
    payment = {
        "x402Version": 1,
        "scheme": "exact",
        "network": "eip155:8453",
        "payload": {
            "signature": "sig-lane",
            "authorization": {
                "from": payer.address,
                "to": payee.address,
                "value": "2400",
                "validAfter": "0",
                "validBefore": "9999999999",
                "nonce": "0x" + secrets.token_hex(32),
            },
        },
    }
    encoded = base64.b64encode(json.dumps(payment).encode()).decode()
    with pytest.raises(ValueError) as caught:
        outside_agent.settle_for(database, business_id, quote_id, encoded, accept)
    assert str(caught.value) == outbound.REFUSED_REDIRECT
    assert "://" not in str(caught.value)
    assert any(row["host"] == first and row["paid"] for row in hop.rows)
    assert hop.rows
    assert all(row["host"] != second for row in hop.rows)
    status = database.conn.execute("SELECT status FROM outside_pays").fetchone()
    assert status["status"] == "unknown"


def test_a_cross_origin_redirect_drops_auth_and_custom_headers():
    hop = _Redirect("tern-post.example")
    response = outbound.send(
        "POST",
        "https://lark-post.example/start",
        headers={
            "Accept": "application/json",
            "Authorization": "Bearer lane-note",
            "X-Lane": "note",
        },
        json={"n": 1},
        transport=hop,
        resolve=_public,
    )
    assert response.status_code == 200
    assert [row["host"] for row in hop.rows] == ["lark-post.example", "tern-post.example"]
    second = hop.rows[1]["names"]
    assert "accept" in second
    assert "authorization" not in second
    assert "x-lane" not in second
    assert "content-type" in second


def test_a_same_origin_redirect_keeps_the_auth_header():
    hop = _Same()
    response = outbound.send(
        "POST",
        "https://lark-post.example/start",
        headers={"Authorization": "Bearer lane-note", "Accept": "application/json"},
        json={"n": 2},
        transport=hop,
        resolve=_public,
    )
    assert response.status_code == 200
    assert hop.rows[1]["path"] == "/next"
    assert "authorization" in hop.rows[1]["names"]
