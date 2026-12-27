"""One checked fetch for every server call to an outside address.

The name is resolved once. The connection uses that address, with the
Host header and TLS name left as the name the caller asked for. A later
answer from DNS is not used. Redirects are checked the same way.
The body is streamed up to a cap, and the whole call shares one deadline.
A payment is not followed to another address. A redirect to another
origin keeps only ordinary headers.
"""

from __future__ import annotations

import logging
import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout
from urllib.parse import urljoin, urlparse

import httpx

import calendarfetch

log = logging.getLogger("outbound")

CARD_CAP = 256 * 1024
CARD_DEADLINE = 4.0
_HOPS = 3
_WORKERS = 4
_DEPTH = 8
_REDIRECTS = {301, 302, 303, 307, 308}
_PAYMENT_HEADERS = {"x-payment", "payment-signature"}
_ORDINARY_HEADERS = {
    "accept",
    "accept-encoding",
    "accept-language",
    "cache-control",
    "content-language",
    "content-type",
    "user-agent",
}
PUBLIC = "Betty could not reach that address."
REFUSED_REDIRECT = "Betty refused that redirect."

_pool = ThreadPoolExecutor(max_workers=_WORKERS, thread_name_prefix="betty-out")
_slots = threading.BoundedSemaphore(_DEPTH)
_lock = threading.Lock()
_flight: set[str] = set()
_latest: dict[str, object] = {}
_local = threading.local()


class OutboundError(Exception):
    """The address was refused or the call failed. The message has no address."""


def allowed(url: str, resolve=None) -> bool:
    """True when this https address resolves to a public host."""
    try:
        _accept(url, resolve or socket.getaddrinfo, False, {})
    except OutboundError:
        return False
    return True


def send(
    method: str,
    url: str,
    *,
    headers=None,
    json=None,
    content=None,
    timeout=None,
    deadline=None,
    max_bytes=None,
    allow_private: bool = False,
    transport=None,
    resolve=None,
    connect=None,
    verify: bool = True,
    mode=None,
) -> httpx.Response:
    """Fetch one outside address. Redirects are checked before they are followed.

    mode is the company's mode. A caller that omits it is refused on a demo deployment.
    """
    import demopolicy

    if not demopolicy.address_allowed(mode, url):
        raise OutboundError(demopolicy.REFUSE_ADDRESS)
    cap = CARD_CAP if max_bytes is None else int(max_bytes)
    if deadline is not None:
        overall = float(deadline)
    elif timeout is not None:
        overall = float(timeout)
    else:
        overall = CARD_DEADLINE
    deadline_at = time.monotonic() + overall
    resolve_fn = resolve or socket.getaddrinfo
    pins: dict[str, str] = {}
    current = _accept(url, resolve_fn, allow_private, pins)
    inner = transport or _real_transport(allow_private, resolve_fn, pins, connect, verify)
    hops = 0
    verb = str(method or "GET").upper()
    body_json = json
    body_raw = content
    hop_headers = dict(headers or {})
    try:
        with httpx.Client(transport=inner, follow_redirects=False, trust_env=False) as client:
            while True:
                left = deadline_at - time.monotonic()
                if left <= 0:
                    raise OutboundError(PUBLIC)
                host = _host_of(current)
                try:
                    request = client.build_request(
                        verb,
                        current,
                        headers=hop_headers,
                        json=None if body_raw is not None else body_json,
                        content=body_raw,
                        timeout=httpx.Timeout(left),
                    )
                    request.extensions["sni_hostname"] = host
                    response = client.send(request, stream=True)
                except OutboundError:
                    raise
                except (httpx.HTTPError, OSError, TimeoutError) as exc:
                    _note(exc)
                    raise OutboundError(PUBLIC) from None
                try:
                    if response.status_code in _REDIRECTS:
                        loc = (response.headers.get("location") or "").strip()
                        hops += 1
                        if hops > _HOPS:
                            raise OutboundError(PUBLIC)
                        nxt_url = urljoin(current, loc)
                        if not demopolicy.address_allowed(mode, nxt_url):
                            raise OutboundError(demopolicy.REFUSE_ADDRESS)
                        nxt = _accept(nxt_url, resolve_fn, allow_private, pins)
                        sent_json = None if body_raw is not None else body_json
                        if _payment_send(hop_headers, sent_json):
                            raise OutboundError(REFUSED_REDIRECT)
                        keep_body = True
                        if response.status_code in {301, 302, 303}:
                            verb = "GET"
                            body_json = None
                            body_raw = None
                            keep_body = False
                        if _origin(current) != _origin(nxt):
                            hop_headers = _ordinary_headers(hop_headers, keep_body)
                        current = nxt
                        continue
                    data = _read_capped(response, cap, deadline_at)
                    return httpx.Response(
                        response.status_code,
                        headers=_kept_headers(response.headers),
                        content=data,
                        request=response.request,
                    )
                finally:
                    response.close()
    except OutboundError:
        raise
    except calendarfetch.CalendarFetchError as exc:
        _note(exc)
        raise OutboundError(PUBLIC) from None
    except (httpx.HTTPError, OSError, TimeoutError) as exc:
        _note(exc)
        raise OutboundError(PUBLIC) from None


def run_bounded(fn, timeout: float):
    """Run fn on the outbound pool and wait at most timeout seconds."""
    if getattr(_local, "on", False):
        return fn()
    if not _slots.acquire(timeout=timeout):
        raise OutboundError(PUBLIC)
    def wrapped():
        _local.on = True
        try:
            return fn()
        finally:
            _local.on = False
            _slots.release()
    try:
        fut = _pool.submit(wrapped)
    except RuntimeError:
        _slots.release()
        raise OutboundError(PUBLIC) from None
    try:
        return fut.result(timeout=timeout)
    except FuturesTimeout:
        raise OutboundError(PUBLIC) from None


def enqueue(key: str, fn) -> bool:
    """Start fn, or keep it as the next call if this key is already running.

    Returns immediately. The caller does not wait on the outside host.
    A newer call for the same key replaces one that has not started.
    """
    with _lock:
        _latest[key] = fn
        if key in _flight:
            return True
        if not _slots.acquire(blocking=False):
            _latest.pop(key, None)
            log.info("outbound queue full")
            return False
        _flight.add(key)
    if not _submit_key(key):
        with _lock:
            _flight.discard(key)
            _latest.pop(key, None)
        _slots.release()
        return False
    return True


def _submit_key(key: str) -> bool:
    def wrapped():
        _local.on = True
        try:
            while True:
                with _lock:
                    fn = _latest.pop(key, None)
                if fn is None:
                    break
                try:
                    fn()
                except Exception as exc:
                    _note(exc)
        finally:
            _local.on = False
            resubmit = False
            with _lock:
                if key in _latest:
                    resubmit = True
                else:
                    _flight.discard(key)
                    _slots.release()
            if resubmit:
                _submit_key(key)

    try:
        _pool.submit(wrapped)
    except RuntimeError:
        return False
    return True


def drain(timeout: float = 2.0) -> bool:
    """Wait until queued outbound jobs have finished."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        with _lock:
            if not _flight:
                return True
        time.sleep(0.02)
    return False


def _accept(url: str, resolve, allow_private: bool, pins: dict) -> str:
    try:
        current = _private_http(url) if allow_private else ""
        if not current:
            current = calendarfetch._normalize(str(url or ""))
        host = _host_of(current)
        if host not in pins:
            pins[host] = calendarfetch._check_target(current, allow_private, resolve)
    except calendarfetch.CalendarFetchError as exc:
        _note(exc)
        raise OutboundError(PUBLIC) from None
    return current


def _private_http(url: str) -> str:
    """HTTP is only for a private address the caller explicitly allowed."""
    current = str(url or "").strip()
    parsed = urlparse(current)
    if parsed.scheme != "http" or not parsed.hostname or parsed.username or parsed.password:
        return ""
    if len(current) > 2000 or any(ord(ch) < 32 for ch in current):
        return ""
    try:
        if parsed.port == 0:
            return ""
    except ValueError:
        return ""
    return current


def _host_of(url: str) -> str:
    host = urlparse(url).hostname or ""
    return host.rstrip(".").lower()


def _origin(url: str) -> tuple:
    parsed = urlparse(url)
    scheme = (parsed.scheme or "").lower()
    host = (parsed.hostname or "").rstrip(".").lower()
    if parsed.port:
        port = parsed.port
    elif scheme == "https":
        port = 443
    elif scheme == "http":
        port = 80
    else:
        port = 0
    return (scheme, host, port)


def _payment_send(headers: dict, payload) -> bool:
    """A payment header or a payment body must not be forwarded."""
    for key in headers:
        if str(key).lower() in _PAYMENT_HEADERS:
            return True
    return _has_payment_body(payload)


def _has_payment_body(node) -> bool:
    if isinstance(node, dict):
        if "x402.payment.payload" in node:
            return True
        if node.get("x402.payment.status") == "payment-submitted":
            return True
        return any(_has_payment_body(value) for value in node.values())
    if isinstance(node, list):
        return any(_has_payment_body(value) for value in node)
    return False


def _ordinary_headers(headers: dict, keep_body: bool) -> dict:
    """Cross-origin redirects keep ordinary headers only."""
    allow = set(_ORDINARY_HEADERS)
    if not keep_body:
        allow.discard("content-type")
        allow.discard("content-language")
    kept = {}
    for key, value in headers.items():
        if str(key).lower() in allow:
            kept[key] = value
    return kept


_BODY_HEADERS = frozenset({"content-encoding", "content-length", "transfer-encoding"})


def _kept_headers(headers) -> list:
    """The read bytes are already unpacked, so packed-body headers must not stay."""
    return [
        (key, value)
        for key, value in headers.items()
        if str(key).lower() not in _BODY_HEADERS
    ]


def _read_capped(response: httpx.Response, cap: int, deadline_at: float) -> bytes:
    packed = str(response.headers.get("content-encoding") or "").strip().lower()
    length = None if packed not in {"", "identity"} else response.headers.get("content-length")
    if length not in (None, ""):
        try:
            announced = int(length)
        except ValueError:
            raise OutboundError(PUBLIC) from None
        if announced > cap:
            raise OutboundError(PUBLIC)
    chunks = []
    total = 0
    try:
        for chunk in response.iter_bytes():
            if time.monotonic() >= deadline_at:
                raise OutboundError(PUBLIC)
            total += len(chunk)
            if total > cap:
                raise OutboundError(PUBLIC)
            chunks.append(chunk)
    except OutboundError:
        raise
    except (httpx.HTTPError, OSError, TimeoutError) as exc:
        _note(exc)
        raise OutboundError(PUBLIC) from None
    return b"".join(chunks)


def _note(exc: BaseException) -> None:
    log.info("outbound failed: %s", type(exc).__name__)


class _PinBackend:
    """Connect to the address already checked for this name."""

    def __init__(self, allow_private: bool, resolve, pins: dict, connect):
        import httpcore

        self._inner = httpcore.SyncBackend()
        self.allow_private = allow_private
        self.resolve = resolve
        self.pins = pins
        self.connect = connect

    def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
        key = str(host).rstrip(".").lower()
        ip = self.pins.get(key)
        if ip is None:
            ip = calendarfetch._check_target(
                f"https://{key}/", self.allow_private, self.resolve,
            )
            self.pins[key] = ip
        if self.connect is not None:
            stream = self.connect(ip, int(port), timeout)
            if stream is None:
                raise OSError("closed")
            return stream
        return self._inner.connect_tcp(str(ip), int(port), timeout, local_address, socket_options)

    def connect_unix_socket(self, path, timeout=None, socket_options=None):
        raise OSError("closed")

    def sleep(self, seconds: float) -> None:
        time.sleep(seconds)


def _real_transport(allow_private: bool, resolve, pins: dict, connect, verify: bool):
    import httpcore

    transport = httpx.HTTPTransport(verify=verify, retries=0, trust_env=False)
    ssl_context = transport._pool._ssl_context
    transport._pool.close()
    transport._pool = httpcore.ConnectionPool(
        ssl_context=ssl_context,
        retries=0,
        max_connections=10,
        max_keepalive_connections=0,
        network_backend=_PinBackend(allow_private, resolve, pins, connect),
    )
    return transport
