"""EIP-4361 sign-in text. eth-account checks the signature. The siwe package is not used.

The demo accepts agentbetty.win. A company's own copy accepts the address saved
at the first sign-in, the host of BETTY_PUBLIC_URL, and local names. testserver
is the test client's host and is not accepted in a real run.
"""

from __future__ import annotations

import os
import re
import secrets
from datetime import datetime, timezone
from urllib.parse import urlparse

from anchor import CHAIN_ID
from eth_utils import to_checksum_address

SIGN_BAD = "Sign-in message is not valid."
SIGN_EXPIRED = "That sign-in expired. Request a new one."
INVITE_BAD = "That invite reply is not valid."

TTL = 600
VERSION = "1"
LOGIN = "Sign in to Agent Betty."
JOIN = "Join this Agent Betty company."
DECLINE = "Decline this Agent Betty invite."
NEXT_ACCEPT = "Accept being next in line for this company."
NEXT_DECLINE = "Decline being next in line for this company."
NEXT_DOWN = "Step down from being next in line."
NEXT_SEE = "Show where I stand in line."
NEXT_TAKE = "I am allowed to act for this company."
_NEXT = {
    "next-accept": NEXT_ACCEPT,
    "next-decline": NEXT_DECLINE,
    "next-down": NEXT_DOWN,
    "next-see": NEXT_SEE,
    "next-take": NEXT_TAKE,
}
LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1"})
DEMO_HOST = "agentbetty.win"
TEST_HOST = "testserver"
_HTTP = frozenset({"localhost", "127.0.0.1", "testserver"})
_ADDRESS = re.compile(r"^0x[0-9a-fA-F]{40}$")
_NONCE = re.compile(r"^[A-Za-z0-9]{8,}$")
_STAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
_HEX_ID = re.compile(r"^[a-f0-9]{32}$")
_PREFIX = " wants you to sign in with your Ethereum account:"
_FIELDS = (
    "URI: ",
    "Version: ",
    "Chain ID: ",
    "Nonce: ",
    "Issued At: ",
    "Expiration Time: ",
)


class SignMsgError(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


def testing_client() -> bool:
    """The test client's host is allowed only while the tests are running."""
    return bool(os.environ.get("PYTEST_CURRENT_TEST"))


def normalize_domain(raw: str) -> str:
    text = str(raw or "").strip().lower().rstrip(".")
    if not text or any(mark in text for mark in " /\\@\t"):
        return ""
    if text.count(":") == 1:
        name, port = text.split(":")
        if not name or not port.isdigit():
            return ""
        number = int(port)
        if number < 1 or number > 65535:
            return ""
        if number in {80, 443}:
            text = name
        else:
            text = f"{name}:{number}"
    return text


def _hostname(domain: str) -> str:
    if domain.count(":") == 1:
        name, port = domain.split(":")
        if name and port.isdigit():
            return name
    return domain


def _labels_ok(host: str) -> bool:
    if not host or len(host) > 253 or ":" in host:
        return False
    labels = host.split(".")
    if any(not label or len(label) > 63 for label in labels):
        return False
    if all(label.isdigit() for label in labels):
        if len(labels) != 4:
            return False
        return all(0 <= int(label) <= 255 for label in labels)
    for label in labels:
        if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label):
            return False
    return True


def public_host(public_url: str) -> str:
    parsed = urlparse(public_url or "")
    name = (parsed.hostname or "").lower()
    if not name:
        return ""
    port = parsed.port
    if port and port not in {80, 443}:
        return f"{name}:{port}"
    return name


def host_refused(saved: str, public_url: str, mode: str) -> str:
    """Plain words for a refused address. Not the generic sign-in error."""
    names = []
    if mode == "demo":
        names.append(DEMO_HOST)
    saved_name = normalize_domain(saved)
    public = public_host(public_url)
    if saved_name and saved_name not in names:
        names.append(saved_name)
    if public and public not in names:
        names.append(public)
    if not names:
        return (
            "This copy has not saved a sign-in address yet. "
            "Open it at the address where you installed it and sign in once. "
            "That saves the address. Your own copy does not use agentbetty.win."
        )
    where = names[0] if len(names) == 1 else " or ".join(names)
    return (
        f"This copy signs in at {where}. Open that address. "
        "An owner can add another address in Settings. "
        "It works after the owner signs in there once."
    )


def _first_open(domain: str, testing: bool) -> bool:
    host = _hostname(domain)
    if host == DEMO_HOST:
        return False
    if host == TEST_HOST and not testing:
        return False
    return _labels_ok(host)


def keepable(domain: str) -> bool:
    """An address worth saving. The test client name is never one."""
    domain = normalize_domain(domain)
    host = _hostname(domain)
    if host in {DEMO_HOST, TEST_HOST}:
        return False
    return bool(domain) and _labels_ok(host)


def address_to_save(raw: str) -> str:
    domain = normalize_domain(raw)
    host = _hostname(domain)
    if not domain or not _labels_ok(host):
        raise SignMsgError("Enter the address as it looks in the browser bar.")
    if host in LOCAL_HOSTS:
        raise SignMsgError("This computer's own address already works. Enter the address other people open.")
    if host == DEMO_HOST:
        raise SignMsgError("Your own copy does not use the demo address.")
    if host == TEST_HOST:
        raise SignMsgError("That name is only for the test tool.")
    return domain


def allowed_hosts(
    mode: str,
    public_url: str,
    saved: str,
    pending: str,
    owner: bool,
    opened: str,
    *,
    testing: bool | None = None,
) -> frozenset[str]:
    """Hosts this copy will put in a sign-in message."""
    if testing is None:
        testing = testing_client()
    demo = mode == "demo"
    hosts = set(LOCAL_HOSTS)
    if testing:
        hosts.add(TEST_HOST)
    if demo:
        hosts.add(DEMO_HOST)
    public = public_host(public_url)
    if public:
        hosts.add(public)
    if demo:
        return frozenset(hosts)
    saved_name = normalize_domain(saved)
    pending_name = normalize_domain(pending)
    if saved_name:
        hosts.add(saved_name)
    if owner and pending_name:
        hosts.add(pending_name)
    opened_name = normalize_domain(opened)
    if not saved_name and opened_name and _first_open(opened_name, testing):
        hosts.add(opened_name)
    return frozenset(hosts)


def domain_allowed(domain: str, allowed: frozenset[str]) -> bool:
    domain = normalize_domain(domain)
    if domain in allowed:
        return True
    host = _hostname(domain)
    return host in LOCAL_HOSTS and host in allowed and host != domain


def request_domain(host_header: str, allowed: frozenset[str], refused: str = "") -> str:
    raw = normalize_domain(host_header)
    if not raw or not domain_allowed(raw, allowed):
        raise SignMsgError(refused or SIGN_BAD)
    return raw


def new_nonce() -> str:
    return secrets.token_hex(16)


def origin_for(domain: str, public_url: str = "", scheme: str = "") -> str:
    domain = normalize_domain(domain) or domain
    host = _hostname(domain)
    parsed = urlparse(public_url or "")
    public = public_host(public_url)
    if public and public == domain and parsed.scheme in {"http", "https"}:
        return f"{parsed.scheme}://{domain}"
    if scheme in {"http", "https"} and host not in _HTTP:
        return f"{scheme}://{domain}"
    if host in _HTTP:
        return "http://" + domain
    return "https://" + domain


def _stamp(when: int) -> str:
    return datetime.fromtimestamp(int(when), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _when(text: str) -> int:
    if not _STAMP.fullmatch(text or ""):
        raise SignMsgError(SIGN_BAD)
    return int(datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())


def build(domain: str, address: str, statement: str, nonce: str, issued: float, resource: str = "", public_url: str = "", scheme: str = "") -> str:
    """One EIP-4361 message. issued is seconds. It expires ten minutes later."""
    issued = int(issued)
    lines = [
        f"{domain}{_PREFIX}",
        to_checksum_address(address),
        "",
        statement,
        "",
        f"URI: {origin_for(domain, public_url, scheme)}/",
        f"Version: {VERSION}",
        f"Chain ID: {CHAIN_ID}",
        f"Nonce: {nonce}",
        f"Issued At: {_stamp(issued)}",
        f"Expiration Time: {_stamp(issued + TTL)}",
    ]
    if resource:
        lines.append("Resources:")
        lines.append(f"- {resource}")
    return "\n".join(lines)


def login_message(domain: str, address: str, nonce: str, issued: float, public_url: str = "", scheme: str = "") -> str:
    return build(domain, address, LOGIN, nonce, issued, public_url=public_url, scheme=scheme)


def invite_message(domain: str, address: str, verb: str, business_id: str, member_id: str, nonce: str, issued: float, public_url: str = "", scheme: str = "") -> str:
    statement = JOIN if verb == "join" else DECLINE
    resource = f"{origin_for(domain, public_url, scheme)}/companies/{business_id}/invites/{member_id}"
    return build(domain, address, statement, nonce, issued, resource, public_url, scheme)


def next_message(domain: str, address: str, purpose: str, nonce: str, issued: float, public_url: str = "", scheme: str = "", business_id: str = "", row_id: str = "") -> str:
    statement = _NEXT[purpose]
    origin = origin_for(domain, public_url, scheme)
    if purpose == "next-see":
        resource = f"{origin}/next"
    else:
        resource = f"{origin}/companies/{business_id}/next/{row_id}"
    return build(domain, address, statement, nonce, issued, resource, public_url, scheme)


def parse(text: str) -> dict:
    # EIP-4361 ends on the last field. A line break after it is not the message.
    if not isinstance(text, str) or "\r" in text or text.endswith("\n"):
        raise SignMsgError(SIGN_BAD)
    lines = text.split("\n")
    if len(lines) < 11 or not lines[0].endswith(_PREFIX):
        raise SignMsgError(SIGN_BAD)
    domain = lines[0][: -len(_PREFIX)]
    if not domain or domain != domain.lower() or any(mark in domain for mark in " /\t"):
        raise SignMsgError(SIGN_BAD)
    if not _ADDRESS.fullmatch(lines[1]) or lines[2] != "" or lines[4] != "" or not lines[3]:
        raise SignMsgError(SIGN_BAD)
    values = {}
    for index, head in enumerate(_FIELDS):
        row = lines[5 + index]
        if not row.startswith(head) or len(row) == len(head):
            raise SignMsgError(SIGN_BAD)
        values[head] = row[len(head):]
    tail = lines[11:]
    resource = ""
    if tail:
        if len(tail) != 2 or tail[0] != "Resources:" or not tail[1].startswith("- ") or len(tail[1]) == 2:
            raise SignMsgError(SIGN_BAD)
        resource = tail[1][2:]
    nonce = values["Nonce: "]
    if not _NONCE.fullmatch(nonce) or values["Version: "] != VERSION:
        raise SignMsgError(SIGN_BAD)
    if values["Chain ID: "] != str(CHAIN_ID):
        raise SignMsgError(SIGN_BAD)
    if " " in values["URI: "]:
        raise SignMsgError(SIGN_BAD)
    return {
        "domain": domain,
        "address": lines[1],
        "statement": lines[3],
        "uri": values["URI: "],
        "nonce": nonce,
        "issued": _when(values["Issued At: "]),
        "expires": _when(values["Expiration Time: "]),
        "resource": resource,
    }


def _refuse(purpose: str) -> str:
    if purpose == "login":
        return SIGN_BAD
    if purpose in _NEXT:
        return "That reply is not valid."
    return INVITE_BAD


def read_message(text: str, wallet: str, purpose: str, now: float, allowed: frozenset[str], public_url: str = "", scheme: str = "", refused: str = "") -> dict:
    """Check the words. The caller then spends the nonce and checks the signature."""
    try:
        parsed = parse(text)
    except SignMsgError:
        raise SignMsgError(_refuse(purpose)) from None
    bad = _refuse(purpose)
    if not domain_allowed(parsed["domain"], allowed):
        raise SignMsgError(refused or bad)
    if parsed["address"].lower() != str(wallet or "").lower():
        raise SignMsgError(bad)
    expected = {"login": LOGIN, "join": JOIN, "decline": DECLINE, **_NEXT}.get(purpose)
    if expected is None or parsed["statement"] != expected:
        raise SignMsgError(bad)
    if parsed["uri"] != origin_for(parsed["domain"], public_url, scheme) + "/":
        raise SignMsgError(bad)
    if purpose == "login" and parsed["resource"]:
        raise SignMsgError(bad)
    if purpose in {"join", "decline"}:
        _invite_ids(parsed)
    elif purpose in _NEXT:
        _next_ids(parsed, purpose)
    now = float(now)
    if parsed["expires"] <= now:
        raise SignMsgError(SIGN_EXPIRED if purpose == "login" else bad)
    if parsed["expires"] - parsed["issued"] != TTL or parsed["issued"] > now:
        raise SignMsgError(bad)
    return parsed


def invite_ids(text: str, wallet: str, verb: str, now: float, allowed: frozenset[str], public_url: str = "", scheme: str = "", refused: str = "") -> tuple[dict, str, str]:
    parsed = read_message(text, wallet, verb, now, allowed, public_url, scheme, refused)
    business_id, member_id = _invite_ids(parsed)
    return parsed, business_id, member_id


def _invite_ids(parsed: dict) -> tuple[str, str]:
    resource = parsed["resource"]
    origin = parsed["uri"][:-1] if parsed["uri"].endswith("/") else parsed["uri"]
    prefix = origin + "/companies/"
    if not resource.startswith(prefix):
        raise SignMsgError(INVITE_BAD)
    business_id, mark, member_id = resource[len(prefix):].partition("/invites/")
    if mark != "/invites/" or not _HEX_ID.fullmatch(business_id) or not _HEX_ID.fullmatch(member_id):
        raise SignMsgError(INVITE_BAD)
    return business_id, member_id


def _next_ids(parsed: dict, purpose: str) -> tuple[str, str]:
    resource = parsed["resource"]
    origin = parsed["uri"][:-1] if parsed["uri"].endswith("/") else parsed["uri"]
    if purpose == "next-see":
        if resource != origin + "/next":
            raise SignMsgError(INVITE_BAD)
        return "", ""
    prefix = origin + "/companies/"
    if not resource.startswith(prefix):
        raise SignMsgError(INVITE_BAD)
    business_id, mark, row_id = resource[len(prefix):].partition("/next/")
    if mark != "/next/" or not _HEX_ID.fullmatch(business_id) or not _HEX_ID.fullmatch(row_id):
        raise SignMsgError(INVITE_BAD)
    return business_id, row_id


def next_ids(text: str, wallet: str, purpose: str, now: float, allowed: frozenset[str], public_url: str = "", scheme: str = "", refused: str = "") -> tuple[dict, str, str]:
    parsed = read_message(text, wallet, purpose, now, allowed, public_url, scheme, refused)
    business_id, row_id = _next_ids(parsed, purpose)
    return parsed, business_id, row_id
