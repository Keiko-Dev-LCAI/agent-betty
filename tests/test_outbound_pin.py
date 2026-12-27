"""A later DNS answer cannot move an outbound call onto a private address."""

import ipaddress
import socket

import httpcore
import pytest

import outbound

NAME = "reed-4418.example"
PUBLIC = "23.192.0.19"
OTHER = "lark-8830.example"
CAP_NAME = "cedar-2208.example"
CAP_IP = "1.0.0.1"


def _literal(host):
    try:
        ipaddress.ip_address(str(host))
    except ValueError:
        return None
    return str(host)


def test_a_second_public_answer_then_loopback_is_never_dialed(monkeypatch):
    answers = [PUBLIC, PUBLIC, "127.0.0.1"]
    looked = []
    dialed = []

    def getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
        looked.append(str(host))
        chosen = _literal(host)
        if chosen is None:
            chosen = answers.pop(0)
        fam = socket.AF_INET6 if ":" in chosen else socket.AF_INET
        sockaddr = (chosen, port or 0) if fam == socket.AF_INET else (chosen, port or 0, 0, 0)
        return [(fam, socket.SOCK_STREAM, 6, "", sockaddr)]

    def create_connection(address, timeout=None, source_address=None, *args, **kwargs):
        # The real helper resolves whatever address it was given before it dials.
        socket.getaddrinfo(address[0], address[1], 0, socket.SOCK_STREAM)
        dialed.append(str(address[0]))
        raise OSError("closed")

    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)
    monkeypatch.setattr(socket, "create_connection", create_connection)
    with pytest.raises(outbound.OutboundError) as caught:
        outbound.send("GET", f"https://{NAME}/feed.json")
    text = str(caught.value)
    assert NAME not in text
    assert "127.0.0.1" not in text
    assert dialed == [PUBLIC]
    assert looked == [NAME, PUBLIC]
    assert answers == [PUBLIC, "127.0.0.1"]


def test_a_lookup_that_also_returns_loopback_dials_nothing(monkeypatch):
    dialed = []

    def getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
        return [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("104.18.32.47", port or 0)),
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", port or 0)),
        ]

    def create_connection(address, timeout=None, source_address=None, *args, **kwargs):
        dialed.append(str(address[0]))
        raise OSError("closed")

    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)
    monkeypatch.setattr(socket, "create_connection", create_connection)
    with pytest.raises(outbound.OutboundError) as caught:
        outbound.send("GET", f"https://{OTHER}/feed.json")
    assert "127.0.0.1" not in str(caught.value)
    assert dialed == []


class _Announced(httpcore.NetworkStream):
    def __init__(self):
        self.body_reads = 0
        self.phase = 0

    def start_tls(self, ssl_context, server_hostname=None, timeout=None):
        return self

    def write(self, buffer, timeout=None):
        return None

    def close(self):
        return None

    def get_extra_info(self, info):
        return None

    def read(self, max_bytes, timeout=None):
        if self.phase == 0:
            self.phase = 1
            length = str(outbound.CARD_CAP + 1).encode()
            return (
                b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: "
                + length
                + b"\r\n\r\n"
            )
        self.body_reads += 1
        return b"q" * min(int(max_bytes), 1024)


def test_a_body_one_byte_over_the_cap_is_not_read():
    stream = _Announced()

    def connect(ip, port, timeout):
        assert ip == CAP_IP
        return stream

    def resolve(host, *_args, **_kwargs):
        assert host == CAP_NAME
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (CAP_IP, 0))]

    with pytest.raises(outbound.OutboundError) as caught:
        outbound.send(
            "GET",
            f"https://{CAP_NAME}/feed.json",
            resolve=resolve,
            connect=connect,
        )
    assert CAP_NAME not in str(caught.value)
    assert stream.body_reads == 0
