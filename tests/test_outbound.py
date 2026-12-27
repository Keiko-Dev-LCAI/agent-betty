"""Outside fetches refuse a private address before anything is sent there."""

import socket

import httpx
import pytest

import agents_a2a
import outbound
import outside_agent


class _Sent(httpx.BaseTransport):
    def __init__(self):
        self.urls = []

    def handle_request(self, request):
        self.urls.append(str(request.url))
        if request.url.path == "/start":
            return httpx.Response(302, headers={"location": "https://127.0.0.1/hidden"})
        return httpx.Response(200, json={"ok": True})


def _public(host, port, family, socktype):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 0))]


def _ten(host, port, family, socktype):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.1.2.3", 0))]


def _mapped(host, port, family, socktype):
    return [(socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("::ffff:10.0.0.8", 0, 0, 0))]


def test_a_public_reply_stays_readable():
    sent = _Sent()
    response = outbound.send("GET", "https://agent.example/card", transport=sent, resolve=_public)
    assert response.json()["ok"] is True
    assert sent.urls == ["https://agent.example/card"]


def test_card_interface_on_localhost_sends_nothing(monkeypatch):
    sent = _Sent()
    real = outside_agent.exchange

    def wrapped(request, *, transport=None, resolve=None):
        return real(request, transport=sent, resolve=resolve or _public)

    monkeypatch.setattr(outside_agent, "exchange", wrapped)
    card = {
        "supportedInterfaces": [{"url": "http://127.0.0.1/a2a", "protocolVersion": "1.0"}],
        "skills": [{"id": "check", "name": "Check", "inputModes": ["text/plain"], "examples": ["plain text"]}],
    }
    with pytest.raises(ValueError, match="could not reach"):
        outside_agent.fetch_price(card, card["skills"][0], "hello", 1000, 100000)
    assert sent.urls == []


def test_a_hostname_that_resolves_to_a_private_network_sends_nothing():
    sent = _Sent()
    with pytest.raises(outbound.OutboundError):
        outbound.send("GET", "https://agent.example/card", transport=sent, resolve=_ten)
    assert sent.urls == []


def test_an_ipv6_mapped_private_address_sends_nothing():
    sent = _Sent()
    with pytest.raises(outbound.OutboundError):
        outbound.send("GET", "https://agent.example/card", transport=sent, resolve=_mapped)
    assert sent.urls == []
    with pytest.raises(outbound.OutboundError):
        outbound.send("GET", "https://[::ffff:10.0.0.8]/card", transport=sent, resolve=_public)
    assert sent.urls == []


def test_a_redirect_to_a_private_address_sends_nothing_there():
    sent = _Sent()
    with pytest.raises(outbound.OutboundError):
        outbound.send("GET", "https://agent.example/start", transport=sent, resolve=_public)
    assert sent.urls == ["https://agent.example/start"]
    assert all("127.0.0.1" not in url for url in sent.urls)


def test_reply_to_the_browser_host_sends_nothing(monkeypatch):
    sent = _Sent()
    real = outside_agent.send_a2a

    def wrapped(url, payload, version="1.0", extension="", transport=None, resolve=None, mode=None):
        return real(url, payload, version, extension, transport=sent, resolve=resolve or _public, mode=mode)

    monkeypatch.setattr(outside_agent, "send_a2a", wrapped)
    agents_a2a._push_receipt(None, {
        "id": "ag-1",
        "reply_to": "http://betty-browser:3000",
        "invoice_number": "INV-1",
        "amount_cents": 100,
    })
    assert sent.urls == []
