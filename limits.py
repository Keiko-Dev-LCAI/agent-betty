"""One gate for body size, JSON shape, ids, whole numbers, and request rate.

The size check runs while the body streams, before a route parses JSON.
The visitor address walks back one trusted hop at a time. A forwarded
address counts only when the hop that wrote it is trusted.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import ipaddress
import json
import math
import os
import re
import threading
import time
from collections import deque
from pathlib import Path

from fastapi import HTTPException

ID_RE = re.compile(r"[A-Za-z0-9_-]{1,80}")
MAX_DEPTH = 32
# Container starts, including any that sit inside strings. A part over this
# is refused before json.loads builds an object per container.
MAX_NODES = 200_000
TEXT_CAP = 65_536
DEFAULT_BODY = 65_536
# Ask carries every bill line. The ledger field stops at 1_500_000
# characters, and a quote in that text takes two bytes in JSON.
# Other routes stay at DEFAULT_BODY.
ASK_BODY = 3_145_728
CALENDAR_BODY = 5_308_416
RECORD_BODY = 13_000_000
BACKUP_BODY = 22_020_096
OFFICE_BODY = 524_288
REKEY_BODY = 68_157_440
DRAWER_BODY = 4_194_304
WALLET_RE = re.compile(r"^0x[a-fA-F0-9]{40}$")
SIGNIN_PATHS = {
    "/api/auth/nonce",
    "/api/auth/verify",
    "/api/pin",
    "/api/pin/check",
    "/api/devices/pin",
    "/api/devices/secret",
}
BINARY_PATHS = {"/api/backup/preview", "/api/backup/restore"}
# How many device rows one wallet may keep. A new id past this is refused.
DEVICE_CAP = 8

# burst, refill per second. Sign-in and writes are tighter than reads.
# The agent route already answers "busy" after its own per-key limit, so its
# HTTP burst stays above that check and still stops a thousand-a-second flood.
PLAN = {
    "signin": (40, 1.0),
    "write": (200, 5.0),
    "read": (100, 2.0),
    "agent": (700, 5.0),
    "wallet": (200, 2.0),
    # One burst covers a parallel check. A slower refill stops a sustained flood.
    "pin": (80, 4.0),
    # New device rows for one wallet. The burst matches the stored cap.
    "device": (DEVICE_CAP, 0.2),
    # Shared ceilings. They do not raise the per-person read or write plan.
    "address": (2000, 40.0),
    "company": (8000, 160.0),
    # Wrong payment PINs for one company. The lock already stops one person
    # at five. Sixteen is above that and below four people at five each, so
    # extra wallets cannot multiply guesses. Correct checks do not spend it.
    "pin_company": (16, 1.0),
    # Ask. A person sends a few. Forty stops a tight loop. The daily demo
    # cap still stops a free wallet from using up the day.
    "ai": (40, 1.0),
    # Outbound calendar reads. Twenty across fifteen minutes is one desk
    # refreshing a handful of links. A fetch loop stops. This does not
    # replace the daily demo cap.
    "fetch": (20, 20 / 900),
}

# Address keys that still count. Signed-in keys are not in this bound.
KEY_CAP = 4096
# A request sweeps this many keys. Counting them is the only full walk.
SWEEP_BATCH = 48
# Sign-in has its own bound, so a full address table cannot lock the door.
SIGNIN_CAP = KEY_CAP
# Each signed-in class has a bound. It sits above a busy desk and still stops growth.
OPEN_CAP = 65536
_OPEN = ("who:", "co:", "wallet:", "device:", "net:")
_KINDS = ("anon", "signin", "who", "co", "wallet", "device", "net")

_NETS = None
_NET_LOCK = threading.Lock()


def monotonic_now() -> float:
    """Clock for the rate buckets. A test can replace it so a slow run does not refill mid-burst."""
    return time.monotonic()


def _nets():
    global _NETS
    if _NETS is not None:
        return _NETS
    with _NET_LOCK:
        if _NETS is None:
            found = []
            path = Path(__file__).resolve().parent / "lists" / "cloudflare_ips.txt"
            for line in path.read_text(encoding="utf-8").splitlines():
                text = line.split("#", 1)[0].strip()
                if text:
                    found.append(ipaddress.ip_network(text, strict=False))
            _NETS = tuple(found)
    return _NETS


def _bad_number(_text):
    raise ValueError("number")


def depth(value, level: int = 1) -> int:
    if level > MAX_DEPTH:
        return level
    if isinstance(value, dict):
        deepest = level
        for item in value.values():
            deepest = depth(item, level + 1)
            if deepest > MAX_DEPTH:
                return deepest
        return deepest
    if isinstance(value, list):
        deepest = level
        for item in value:
            deepest = depth(item, level + 1)
            if deepest > MAX_DEPTH:
                return deepest
        return deepest
    return level


def loads(raw: bytes):
    """Parse JSON. NaN, Infinity, deep nesting, and a huge container count are refused."""
    if not isinstance(raw, (bytes, bytearray)):
        raise ValueError("json")
    if raw.count(b"{") + raw.count(b"[") > MAX_NODES:
        raise ValueError("shape")
    try:
        value = json.loads(bytes(raw).decode("utf-8"), parse_constant=_bad_number)
    except RecursionError as exc:
        raise ValueError("depth") from exc
    except (UnicodeError, json.JSONDecodeError, ValueError) as exc:
        raise ValueError("json") from exc
    if depth(value) > MAX_DEPTH:
        raise ValueError("depth")
    return value


def require_id(value, message: str = "That id is not valid.") -> str:
    text = str(value if value is not None else "")
    if ID_RE.fullmatch(text) is None:
        raise HTTPException(400, message)
    return text


def require_whole(value, low: int, high: int, message: str) -> int:
    """An amount, limit, or threshold. Bools, floats, and strings are refused."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise HTTPException(400, message)
    if value < low or value > high:
        raise HTTPException(400, message)
    return value


def stored_whole(value, default: int, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        return default
    if value < low or value > high:
        return default
    return value


def body_cap(path: str) -> tuple[int, str]:
    if path == "/api/rekey":
        cap = REKEY_BODY
    elif path.startswith("/api/drawers/") and path.endswith("/access"):
        cap = DRAWER_BODY
    elif path.startswith("/api/records"):
        cap = RECORD_BODY
    elif path in BINARY_PATHS:
        cap = BACKUP_BODY
    elif path == "/api/office/map":
        cap = OFFICE_BODY
    elif path in {"/api/calendar/read", "/api/calendar/ics"}:
        cap = CALENDAR_BODY
    elif path == "/api/ask":
        cap = ASK_BODY
    elif path.startswith("/a2a"):
        from a2a_budget import BODY_MAX
        return BODY_MAX, "That message is too big."
    else:
        cap = DEFAULT_BODY
    return cap, f"That request is over {cap} bytes."


def _header(scope, name: str) -> str:
    want = name.lower().encode()
    for key, value in scope.get("headers") or []:
        if key.lower() == want:
            return value.decode("latin1")
    return ""


def _ip(text: str):
    try:
        return ipaddress.ip_address(str(text or "").strip())
    except ValueError:
        return None


def bucket_key(text: str) -> str:
    """IPv4 stays one address. IPv6 shares one bucket per /64."""
    ip = _ip(text)
    if ip is None:
        return "unknown"
    if isinstance(ip, ipaddress.IPv6Address):
        net = ipaddress.IPv6Network(f"{ip}/64", strict=False)
        return str(net.network_address) + "/64"
    return str(ip)


def count_key(text: str) -> str:
    """The bucket a demo cap counts. Empty when the address is not a real client."""
    raw = str(text or "").strip()
    if not raw:
        return ""
    if raw.endswith("/64"):
        return raw
    bucket = bucket_key(raw)
    return "" if bucket == "unknown" else bucket


def _cloudflare(peer: str) -> bool:
    return _in_nets(peer, _nets())


def hosting_nets():
    """Networks of a proxy this copy trusts. Empty means the setting is off."""
    found = []
    for part in (os.environ.get("HOSTING_PROXY_NETS") or "").split(","):
        text = part.strip()
        if not text:
            continue
        try:
            found.append(ipaddress.ip_network(text, strict=False))
        except ValueError:
            continue
    return tuple(found)


def hosting_edge() -> str:
    """Named public edge. Empty means the setting is off."""
    raw = (os.environ.get("HOSTING_EDGE") or "").strip().lower()
    return "railway" if raw == "railway" else ""


def _in_nets(peer: str, nets) -> bool:
    ip = _ip(peer)
    if ip is None:
        return False
    return any(ip in net for net in nets)


def _forwarded_ip(scope, name: str) -> str:
    text = _header(scope, name).split(",")[0].strip()
    if _ip(text) is None:
        return ""
    return text


def _trusted_peer(scope) -> bool:
    """Same trust as the visitor address: the named edge, or a peer in the proxy list."""
    client = scope.get("client")
    peer = str(client[0] or "") if client else ""
    return hosting_edge() == "railway" or _in_nets(peer, hosting_nets())


def opened_host(scope) -> str:
    """The address in the browser bar. A forwarded host counts only from a trusted proxy."""
    host = _header(scope, "host").split(",")[0].strip()
    if _trusted_peer(scope):
        forwarded = _header(scope, "x-forwarded-host").split(",")[0].strip()
        if forwarded:
            host = forwarded
    return host


def opened_scheme(scope) -> str:
    """http or https. A forwarded scheme counts only from a trusted proxy."""
    scheme = str(scope.get("scheme") or "").split(",")[0].strip().lower()
    if _trusted_peer(scope):
        proto = _header(scope, "x-forwarded-proto").split(",")[0].strip().lower()
        if proto in {"http", "https"}:
            scheme = proto
    if scheme not in {"http", "https"}:
        return "https"
    return scheme


def client_key(scope) -> str:
    """Walk the direct peer, then one trusted hop, then Cloudflare.

    HOSTING_EDGE=railway reads X-Real-IP from the peer. A missing or invalid
    value stays on the direct connection. HOSTING_PROXY_NETS reads X-Real-IP
    only from a peer in that list. CF-Connecting-IP counts only when the
    chosen address is Cloudflare. X-Forwarded-For is never the visitor.
    """
    client = scope.get("client")
    peer = str(client[0] or "") if client else ""
    chosen = peer
    if hosting_edge() == "railway" or _in_nets(peer, hosting_nets()):
        real = _forwarded_ip(scope, "x-real-ip")
        if real:
            chosen = real
    if _cloudflare(chosen):
        visitor = _forwarded_ip(scope, "cf-connecting-ip")
        if visitor:
            chosen = visitor
    return bucket_key(chosen)


def wallet_key(scope) -> str:
    header = _header(scope, "authorization")
    if not header.lower().startswith("bearer "):
        return ""
    token = header.split(" ", 1)[1].strip()
    part = token.split(".", 1)[0]
    pad = "=" * (-len(part) % 4)
    try:
        raw = base64.urlsafe_b64decode(part + pad).decode()
    except (UnicodeError, ValueError):
        return ""
    wallet = raw.split("|", 1)[0]
    if WALLET_RE.fullmatch(wallet) is None:
        return ""
    return wallet.lower()


def _b64_payload(text: str) -> str:
    pad = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + pad).decode()


def checked_actor(box, scope) -> dict | None:
    """A real signed-in person and the computer stored on that session.

    A missing token, a bad signature, or a token with no session is None.
    The decoded payload is never an allowance by itself.
    """
    db = getattr(box, "db", None)
    secret = str(getattr(box, "secret", "") or "")
    if db is None or not secret:
        return None
    header = _header(scope, "authorization")
    if not header.lower().startswith("bearer "):
        return None
    token = header.split(" ", 1)[1].strip()
    if token.count(".") != 1:
        return None
    payload_b64, sig = token.split(".", 1)
    try:
        payload = _b64_payload(payload_b64)
    except (UnicodeError, ValueError):
        return None
    expect = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
    try:
        if not hmac.compare_digest(expect, sig):
            return None
    except ValueError:
        return None
    parts = payload.split("|")
    if len(parts) != 4:
        return None
    wallet, business = parts[0], parts[1]
    try:
        exp = int(parts[2])
    except ValueError:
        return None
    if exp < time.time():
        return None
    try:
        row = db.session_by_hash(hashlib.sha256(token.encode()).hexdigest())
    except Exception:
        return None
    if not row or float(row["expires_at"]) < time.time():
        return None
    if row["wallet"] != wallet or row["business_id"] != business:
        return None
    try:
        people = [
            person for person in db.members(business)
            if person["wallet"] == wallet and person["status"] not in {"removed", "declined"}
        ]
    except Exception:
        return None
    if not people:
        return None
    member = next((person for person in people if person["status"] == "active"), people[0])
    device = str(row["device_id"] or "") or ("s:" + str(row["id"]))
    return {
        "member_id": str(member["id"]),
        "device_id": device,
        "business_id": str(business),
        "wallet": wallet.lower(),
    }


# Reads and writes of a checked sign-in. Sign-in and PIN stay on the address.
_COUNTED = {"read", "write", "agent", "ai"}


def rate_pairs(scope, box, kind: str) -> list[tuple[str, str]]:
    address = client_key(scope)
    if kind not in _COUNTED:
        return [("ip:" + address + ":" + kind, kind)]
    actor = checked_actor(box, scope)
    if not actor:
        return [("ip:" + address + ":" + kind, kind)]
    pairs = [
        ("who:" + actor["member_id"] + ":" + actor["device_id"] + ":" + kind, kind),
        ("co:" + actor["business_id"] + ":" + kind, "company"),
        ("net:" + address + ":" + kind, "address"),
    ]
    if kind in {"write", "ai"} and actor["wallet"]:
        pairs.append(("wallet:" + actor["wallet"], "wallet"))
    return pairs


def wait_message(seconds: int) -> str:
    n = max(1, int(seconds or 1))
    unit = "second" if n == 1 else "seconds"
    return f"Too many requests. Wait {n} {unit}."


_SHELL_PREFIXES = ("/js/", "/css/", "/icons/", "/brand/", "/fonts/", "/vendor/")
_SHELL_FILES = {
    "/", "/sw.js", "/manifest.json", "/favicon.ico", "/og-image.png",
    "/notice.html", "/notice-demo.html", "/addons.html",
    # The desk reads this list on every open. It is a page file, not an API read.
    "/lists/public_suffix_list.dat",
}


def _is_shell(path: str) -> bool:
    """Files the browser loads to draw the page. They are not API reads."""
    return path in _SHELL_FILES or path.startswith(_SHELL_PREFIXES)


def route_class(method: str, path: str) -> str:
    if path.startswith("/a2a"):
        return "agent"
    if path == "/api/ask":
        return "ai"
    if path in SIGNIN_PATHS:
        return "signin"
    if method in {"GET", "HEAD", "OPTIONS"} and _is_shell(path):
        return "shell"
    if method in {"POST", "PUT", "PATCH", "DELETE"}:
        return "write"
    return "read"


def device_room(held: int) -> bool:
    """True when this wallet may store one more device row."""
    if isinstance(held, bool) or not isinstance(held, int):
        return False
    return held < DEVICE_CAP


_LIB = None
_LIB_LOCK = threading.Lock()
_STORE = None


def _rate_lib():
    """The installed limits package. This file is also named limits."""
    global _LIB
    if _LIB is not None:
        return _LIB
    with _LIB_LOCK:
        if _LIB is not None:
            return _LIB
        import sys
        from importlib import import_module
        site = ""
        for entry in list(sys.path):
            if (Path(entry) / "limits" / "__init__.py").is_file():
                site = entry
                break
        if not site:
            raise ImportError("The limits library is not installed.")
        ours = sys.modules.get("limits")
        sys.modules.pop("limits", None)
        sys.path.insert(0, site)
        try:
            package = import_module("limits")
        finally:
            if sys.path and sys.path[0] == site:
                sys.path.pop(0)
            if ours is not None:
                sys.modules["limits"] = ours
        _LIB = package
        return package


def _window_seconds(amount: int, rate: float) -> int:
    """How long a spent burst takes to fill again at this rate.

    A cold start still allows that many at once. A spent hit comes back
    at `rate` per second.
    """
    if amount <= 0 or rate <= 0:
        return 60
    return max(1, math.ceil(amount / rate - 1e-6))


def _window(kind: str):
    burst, rate = PLAN[kind]
    amount = int(burst)
    if amount < 0:
        amount = 0
    return _rate_lib().parse(f"{amount}/{_window_seconds(amount, float(rate))} second")


def _store_type():
    global _STORE
    if _STORE is not None:
        return _STORE
    base = _rate_lib().storage.MemoryStorage

    class WindowStore(base):
        """Token bucket on monotonic_now. The library timer uses wall time, so it stays off."""

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self._bucket = {}
            self._orders = {kind: deque() for kind in _KINDS}
            self._counts = {kind: 0 for kind in _KINDS}
            self._dropped = []
            self._sweep_at = 0
            timer = getattr(self, "timer", None)
            if timer is not None:
                timer.cancel()

        def __expire_events(self):
            self._sweep(monotonic_now())

        def __schedule_expiry(self):
            return None

        def _class(self, key: str) -> str:
            text = str(key)
            if text.endswith(":signin"):
                return "signin"
            for mark in _OPEN:
                if mark in text:
                    return mark[:-1]
            return "anon"

        def _cap(self, kind: str) -> int:
            if kind == "signin":
                return SIGNIN_CAP
            if kind == "anon":
                return KEY_CAP
            return OPEN_CAP

        def _filled(self, key: str, burst: float, rate: float, now: float) -> float:
            row = self._bucket.get(key)
            if not row:
                return float(burst)
            tokens, stamp, _burst, _rate = row
            elapsed = now - stamp
            if elapsed < 0:
                elapsed = 0.0
            return min(float(burst), float(tokens) + elapsed * float(rate))

        def _idle(self, row, now: float) -> bool:
            tokens, stamp, burst, rate = row
            elapsed = now - stamp
            if elapsed < 0:
                elapsed = 0.0
            filled = min(float(burst), float(tokens) + elapsed * float(rate))
            return filled >= float(burst) - 1e-6

        def _forget(self, key: str) -> None:
            if self._bucket.pop(key, None) is None:
                return
            self.events.pop(key, None)
            self.locks.pop(key, None)
            kind = self._class(key)
            self._counts[kind] = max(0, self._counts.get(kind, 1) - 1)
            self._dropped.append(key)

        def _put(self, key: str, tokens: float, now: float, burst: float, rate: float) -> None:
            fresh = key not in self._bucket
            self._bucket[key] = (tokens, now, burst, rate)
            if not fresh:
                return
            kind = self._class(key)
            self._counts[kind] = self._counts.get(kind, 0) + 1
            self._orders[kind].append(key)

        def _sweep_kind(self, kind: str, now: float, limit) -> int:
            order = self._orders[kind]
            count = len(order) if limit is None else min(int(limit), len(order))
            for _ in range(count):
                key = order.popleft()
                row = self._bucket.get(key)
                if row is None:
                    continue
                if self._idle(row, now):
                    self._forget(key)
                else:
                    order.append(key)
            return count

        def _sweep(self, now: float, everything: bool = False) -> None:
            if everything:
                for kind in _KINDS:
                    self._sweep_kind(kind, now, None)
                return
            left = SWEEP_BATCH
            start = self._sweep_at
            self._sweep_at += 1
            for offset in range(len(_KINDS)):
                if left <= 0:
                    break
                kind = _KINDS[(start + offset) % len(_KINDS)]
                left -= self._sweep_kind(kind, now, left)

        def _evict_one(self, kind: str, now: float) -> None:
            """Drop one key of this class. An idle key in the batch wins, else the oldest."""
            order = self._orders[kind]
            held = []
            chosen = None
            for _ in range(min(SWEEP_BATCH, len(order))):
                key = order.popleft()
                row = self._bucket.get(key)
                if row is None:
                    continue
                if self._idle(row, now):
                    chosen = key
                    break
                held.append(key)
            if chosen is None and held:
                chosen = held.pop(0)
            if chosen is not None:
                self._forget(chosen)
            for key in held:
                order.append(key)

        def _over_anon(self, key: str) -> bool:
            """A new address key at the anonymous cap is refused. Other classes are not."""
            if key in self._bucket:
                return False
            kind = self._class(key)
            if self._counts.get(kind, 0) < self._cap(kind):
                return False
            return kind == "anon"

        def _make_room(self, key: str, now: float) -> None:
            if key in self._bucket:
                return
            kind = self._class(key)
            if kind == "anon":
                return
            if self._counts.get(kind, 0) >= self._cap(kind):
                self._evict_one(kind, now)

        def take(self, key: str, burst: float, rate: float) -> bool:
            now = monotonic_now()
            self._sweep(now)
            burst = float(burst)
            rate = float(rate)
            if burst < 1 or self._over_anon(key):
                return False
            self._make_room(key, now)
            tokens = self._filled(key, burst, rate, now)
            if tokens < 1:
                self._put(key, tokens, now, burst, rate)
                return False
            self._put(key, tokens - 1.0, now, burst, rate)
            return True

        def ready(self, key: str, burst: float, rate: float) -> bool:
            now = monotonic_now()
            self._sweep(now)
            burst = float(burst)
            rate = float(rate)
            if burst < 1 or self._over_anon(key):
                return False
            return self._filled(key, burst, rate, now) >= 1

        def wait_for(self, key: str, burst: float, rate: float) -> int:
            now = monotonic_now()
            self._sweep(now)
            burst = float(burst)
            rate = float(rate)
            if burst < 1 or rate <= 0 or self._over_anon(key):
                return 60
            tokens = self._filled(key, burst, rate, now)
            if tokens >= 1:
                return 0
            return max(1, math.ceil((1.0 - tokens) / rate - 1e-9))

        def acquire_entry(self, key: str, limit: int, expiry: int, amount: int = 1) -> bool:
            if amount > limit or int(limit) < 1:
                return False
            rate = float(limit) / float(expiry) if expiry else 0.0
            ok = True
            for _ in range(int(amount)):
                if not self.take(key, float(limit), rate):
                    ok = False
                    break
            return ok

        def get_moving_window(self, key: str, limit: int, expiry: int):
            now = monotonic_now()
            burst = float(limit)
            rate = burst / float(expiry) if expiry else 0.0
            self._sweep(now)
            if burst < 1:
                return now, int(limit)
            tokens = self._filled(key, burst, rate, now)
            if tokens >= 1:
                used = int(math.floor(burst - tokens + 1e-9))
                return now - int(expiry), used
            return now, int(limit)

    _STORE = WindowStore
    return _STORE


def _new_limiter():
    lib = _rate_lib()
    return lib.strategies.MovingWindowRateLimiter(_store_type()())


class _RowMap(dict):
    """The keys tests read. clear() also drops the buckets those keys count."""

    store = None

    def clear(self):
        super().clear()
        store = self.store
        if store is None:
            return
        store._bucket.clear()
        store.events.clear()
        store.locks.clear()
        for order in getattr(store, "_orders", {}).values():
            order.clear()
        for kind in getattr(store, "_counts", {}):
            store._counts[kind] = 0
        dropped = getattr(store, "_dropped", None)
        if dropped is not None:
            dropped.clear()


class Buckets:
    def __init__(self):
        self.lock = threading.Lock()
        self._limiter = _new_limiter()
        self._store = self._limiter.storage
        self.rows = _RowMap()
        self.rows.store = self._store

    def _mirror(self, key: str) -> None:
        dropped = self._store._dropped
        self._store._dropped = []
        for old in dropped:
            self.rows.pop(old, None)
        live = self._store._bucket
        if key in live:
            tokens, stamp, _burst, _rate = live[key]
            self.rows[key] = (tokens, stamp)

    def tracked(self) -> int:
        """How many keys still count. Idle buckets are dropped first."""
        with self.lock:
            self._store._sweep(monotonic_now(), everything=True)
            self._mirror("")
            return len(self._store._bucket)

    def admit_device_write(self, wallet: str, held: int) -> str:
        """'' when a new device row may be written. 'full' or 'rate' otherwise.

        The write spends one hit on this same gate. The cap is how many
        rows one wallet may keep.
        """
        if not device_room(held):
            return "full"
        if not self.allow("device:" + str(wallet or "").lower(), "device"):
            return "rate"
        return ""

    def _wait(self, key: str, kind: str) -> int:
        burst, rate = PLAN[kind]
        return self._store.wait_for(key, float(burst), float(rate))

    def allow(self, key: str, kind: str) -> bool:
        burst, rate = PLAN[kind]
        with self.lock:
            ok = self._store.take(str(key), float(burst), float(rate))
            self._mirror(str(key))
            return ok

    def retry_after(self, key: str, kind: str) -> int:
        with self.lock:
            return self._wait(key, kind)

    def take_all(self, pairs: list[tuple[str, str]]) -> int:
        """Take one hit from each pair. Return 0, or seconds to wait and take none."""
        return self.take_labeled([("", key, kind) for key, kind in pairs])[1]

    def take_labeled(self, pairs: list[tuple[str, str, str]]) -> tuple[str, int]:
        """Take one hit from each (label, key, kind). On a miss, take none."""
        with self.lock:
            self._store._sweep(monotonic_now())
            ready = []
            worst = 0
            label = ""
            for name, key, kind in pairs:
                burst, rate = PLAN[kind]
                if self._store.ready(str(key), float(burst), float(rate)):
                    ready.append((str(key), float(burst), float(rate)))
                    continue
                wait = self._store.wait_for(str(key), float(burst), float(rate))
                if wait > worst:
                    worst = wait
                    label = name
            if worst:
                return label, max(1, worst)
            for key, burst, rate in ready:
                self._store.take(key, burst, rate)
                self._mirror(key)
            return "", 0


def _wants_object(path: str, scope) -> bool:
    if path in BINARY_PATHS:
        return False
    if not (path.startswith("/api") or path.startswith("/a2a")):
        return False
    kind = _header(scope, "content-type").split(";", 1)[0].strip().lower()
    if kind in {"multipart/form-data", "application/zip", "application/x-www-form-urlencoded"}:
        return False
    return True


async def _reject(send, status: int, detail: str, retry_after: int = 0) -> None:
    body = json.dumps({"detail": detail}).encode()
    headers = [
        (b"content-type", b"application/json"),
        (b"content-length", str(len(body)).encode()),
        (b"cache-control", b"no-store"),
    ]
    if retry_after:
        headers.append((b"retry-after", str(int(retry_after)).encode()))
    await send({
        "type": "http.response.start",
        "status": status,
        "headers": headers,
    })
    await send({"type": "http.response.body", "body": body})


async def _collect(receive, cap: int):
    from a2a_budget import read_http_body
    return await read_http_body(receive, cap)


class RequestGate:
    """Outermost ASGI gate: rate, then size, then JSON shape."""

    def __init__(self, app, box):
        self.app = app
        self.box = box

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        method = str(scope.get("method") or "GET").upper()
        path = str(scope.get("path") or "")
        buckets = self.box.limits
        kind = route_class(method, path)
        if kind == "shell":
            await self.app(scope, receive, send)
            return
        wait = buckets.take_all(rate_pairs(scope, self.box, kind))
        if wait:
            await _reject(send, 429, wait_message(wait), wait)
            return
        if method in {"GET", "HEAD", "OPTIONS"}:
            await self.app(scope, receive, send)
            return
        cap, message = body_cap(path)
        declared = _header(scope, "content-length").strip()
        if declared.isdigit() and int(declared) > cap:
            await _reject(send, 413, message)
            return
        # Agent messages keep their own byte and part budget. This gate only
        # refuses a declared length. It does not read or parse the body.
        if path.startswith("/a2a"):
            await self.app(scope, receive, send)
            return
        from a2a_budget import BodyStopped, replay_http
        try:
            body = await _collect(receive, cap)
        except BodyStopped as exc:
            if exc.kind == "slow":
                await _reject(send, 408, "That message took too long.")
            return
        if body is None:
            await _reject(send, 413, message)
            return
        if body and _wants_object(path, scope):
            try:
                value = loads(body)
            except ValueError:
                await _reject(send, 400, "Send JSON.")
                return
            if not isinstance(value, dict):
                await _reject(send, 400, "Send JSON.")
                return
        await self.app(scope, replay_http(receive, body), send)
