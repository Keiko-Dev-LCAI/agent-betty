"""Registrable host match. The suffix list is bundled. No network."""

from __future__ import annotations

import ipaddress
import re
from pathlib import Path
from urllib.parse import urlparse

_LIST = Path(__file__).resolve().parent / "lists" / "public_suffix_list.dat"


def _load_rules() -> tuple[set[str], set[str], set[str]]:
    exact: set[str] = set()
    wild: set[str] = set()
    exceptions: set[str] = set()
    for raw in _LIST.read_text(encoding="utf-8").splitlines():
        line = raw.split("//", 1)[0].strip().lower().strip(".")
        if not line or " " in line:
            continue
        if line.startswith("!"):
            name = line[1:].strip(".")
            if name:
                exceptions.add(name)
        elif line.startswith("*."):
            name = line[2:].strip(".")
            if name and "*" not in name:
                wild.add(name)
        elif "*" not in line:
            exact.add(line)
    return exact, wild, exceptions


_EXACT, _WILD, _EXCEPTIONS = _load_rules()


def https_page(value: str) -> str:
    """One public https URL, or empty. The path stays. The host is the policy key."""
    text = str(value or "").strip()
    if not text or "\\" in text or any(ord(ch) < 32 or ord(ch) == 127 for ch in text):
        return ""
    if "://" not in text:
        return ""
    parsed = urlparse(text)
    if parsed.scheme != "https":
        return ""
    if parsed.username is not None or parsed.password is not None:
        return ""
    host = page_host(text)
    if not host or private_host(host):
        return ""
    path = parsed.path or ""
    query = f"?{parsed.query}" if parsed.query else ""
    if path in {"", "/"} and not query:
        return f"https://{host}"
    if not path:
        path = "/"
    return f"https://{host}{path}{query}"


def page_host(value: str) -> str:
    """Host of one http(s) address. A backslash, a userinfo, or a control character is no host.

    www stays, so a credential match is exact. An address is parsed once here.
    """
    text = str(value or "").strip()
    if not text:
        return ""
    if "\\" in text or any(ord(ch) < 32 or ord(ch) == 127 for ch in text):
        return ""
    if "://" in text or "/" in text or "?" in text or "#" in text:
        if "://" not in text:
            text = "https://" + text
        try:
            parsed = urlparse(text)
            if parsed.scheme not in {"http", "https"}:
                return ""
            if parsed.username is not None or parsed.password is not None:
                return ""
            host = parsed.hostname or ""
        except ValueError:
            return ""
    else:
        if "@" in text:
            return ""
        host = text.strip("[]")
        if host.count(":") == 1:
            left, right = host.split(":", 1)
            if right.isdigit():
                host = left
    host = host.strip().lower().rstrip(".")
    if not host or ".." in host or any(not part for part in host.split(".")):
        return ""
    try:
        return str(ipaddress.ip_address(host))
    except ValueError:
        pass
    try:
        return ".".join(part.encode("idna").decode("ascii") for part in host.split("."))
    except (UnicodeError, ValueError):
        return ""


def _ascii_host(value: str) -> str:
    return page_host(value)


def private_host(value: str) -> bool:
    """Loopback, link-local, private, and other non-public addresses."""
    name = page_host(value)
    if not name:
        return False
    if name == "localhost" or name.endswith(".localhost") or name.endswith(".local"):
        return True
    try:
        ip = ipaddress.ip_address(name)
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    if ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved or ip.is_unspecified:
        return True
    return bool(ip.is_private or not ip.is_global)


def _ip(name: str) -> str:
    try:
        return str(ipaddress.ip_address(name))
    except ValueError:
        return ""


def _public_suffix(labels: list[str]) -> list[str]:
    exceptions: list[list[str]] = []
    normals: list[list[str]] = []
    for index in range(len(labels)):
        name = ".".join(labels[index:])
        if name in _EXCEPTIONS:
            exceptions.append(labels[index:])
        if name in _EXACT:
            normals.append(labels[index:])
        if index > 0 and name in _WILD:
            normals.append(labels[index - 1:])
    if exceptions:
        chosen = max(exceptions, key=len)
        return chosen[1:]
    if not normals:
        return labels[-1:]
    return max(normals, key=len)


def registrable(host: str) -> str:
    name = _ascii_host(host)
    if not name:
        return ""
    literal = _ip(name)
    if literal:
        return literal
    labels = name.split(".")
    if len(labels) == 1:
        if name in _EXACT or name in _WILD:
            return ""
        return name
    suffix = _public_suffix(labels)
    if not suffix or len(suffix) >= len(labels):
        return ""
    return ".".join(labels[-(len(suffix) + 1):])


def same_site(left: str, right: str) -> bool:
    a = registrable(left)
    b = registrable(right)
    return bool(a and b and a == b)


def chrome_host_list(vendor_host: str, sign_in_hosts) -> list[str]:
    """The hosts the server browser already accepts, as one list.

    The registrable site covers www and login on that site. Stored
    sign-in hosts are added whole. The add-on only checks membership.
    """
    hosts: list[str] = []

    def add(value: str) -> None:
        name = _ascii_host(value)
        if name and name not in hosts:
            hosts.append(name)

    add(vendor_host)
    add(registrable(vendor_host))
    for item in clean_sign_in_hosts(list(sign_in_hosts or [])):
        add(item)
        add(registrable(item))
    return hosts


def host_in_list(host: str, allowed) -> bool:
    name = _ascii_host(host)
    if not name:
        return False
    for item in allowed or []:
        site = _ascii_host(item)
        if not site:
            continue
        if name == site or name.endswith("." + site):
            return True
    return False


def credential_host(page: str, stored: str, pinned) -> bool:
    """A saved login matches its own host, or a host the owner pinned. Not the whole suffix."""
    page_host = _ascii_host(page)
    stored_host = _ascii_host(stored)
    if not page_host or not stored_host:
        return False
    if page_host == stored_host:
        return True
    for item in pinned or []:
        if _ascii_host(item) == page_host:
            return True
    return False


_HOST = re.compile(
    r"^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?)+$"
)


def clean_sign_in_host(value: str) -> str:
    """A sign-in host is a https name. http is refused here."""
    text = str(value or "").strip().lower()
    if not text or text.startswith("http://"):
        return ""
    if text.startswith("https://"):
        text = text[8:]
    text = text.split("/")[0].split("?")[0].split("#")[0].split(":")[0]
    if not text or ".." in text or not _HOST.match(text):
        return ""
    return text


def clean_sign_in_hosts(values, limit: int = 8) -> list[str]:
    if not isinstance(values, list):
        return []
    out: list[str] = []
    for item in values:
        host = clean_sign_in_host(item)
        if host and host not in out:
            out.append(host)
        if len(out) >= limit:
            break
    return out


def local_dev_host(host: str) -> bool:
    name = str(host or "").strip().lower().strip(".")
    if name in {"localhost", "127.0.0.1", "app", "host.docker.internal", "testserver", "biller.test"}:
        return True
    return name.endswith(".local")
