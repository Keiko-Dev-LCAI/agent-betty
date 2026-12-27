"""Private browser API. Every call except /health needs BROWSER_TOKEN."""

from __future__ import annotations

import hmac
import logging
import os
import re
import secrets
import threading
import time
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as package_version

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

from betty_browser.drivers import (
    DriverError,
    HtmlSession,
    PlaywrightPool,
    PlaywrightSession,
    _site_host,
    clean_company_id,
    clean_seed_day,
    private_allowed,
)
from hosts import private_host

log = logging.getLogger("betty.browser")

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
_LOCK = threading.Lock()
_SESSIONS: dict[str, dict] = {}
_CLOSED: dict[str, float] = {}
_POOL = PlaywrightPool()
_CHROMIUM_ONCE = False
_MAX = 2
_CLOSED_KEEP = 180.0
_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


class OpenBody(BaseModel):
    allow_host: str
    pinned_hosts: list[str] = []
    business_id: str = ""
    seed_day: str = ""
    id: str = ""


class GotoBody(BaseModel):
    url: str


class ActBody(BaseModel):
    action: str
    ref: str = ""
    text: str = ""


def _token() -> str:
    return os.environ.get("BROWSER_TOKEN") or ""


def _auth(request: Request) -> None:
    expected = _token()
    header = request.headers.get("authorization") or ""
    if not expected or not header.startswith("Bearer "):
        raise HTTPException(401, "Not allowed")
    got = header[7:]
    if len(got) != len(expected) or not hmac.compare_digest(got, expected):
        raise HTTPException(401, "Not allowed")


def _driver_name() -> str:
    """The HTML driver is only the unit-test double. Every other mode uses Chromium."""
    asked = (os.environ.get("BROWSER_DRIVER") or "playwright").strip().lower()
    mode = (os.environ.get("BETTY_MODE") or "").strip().lower()
    if asked == "html" and mode == "test":
        return "html"
    return "playwright"


def _timeout() -> int:
    raw = os.environ.get("BROWSER_RUN_TIMEOUT_SECONDS") or ""
    try:
        return int(raw) if raw else 1800
    except ValueError:
        return 1800


def _allowed_hosts() -> set[str]:
    raw = os.environ.get("ALLOWED_HOSTS") or ""
    return {_site_host(part) for part in raw.split(",") if _site_host(part)}


def _demo_mode() -> bool:
    return (os.environ.get("BETTY_MODE") or "").strip().lower() == "demo"


def _fault_line(exc: BaseException) -> str:
    """Type and text only. No address and no token."""
    text = str(exc).replace("\n", " ")
    text = re.sub(r"(?i)bearer\s+\S+", "bearer [redacted]", text)
    text = re.sub(r"(?i)(token|password|secret)=\S+", r"\1=[redacted]", text)
    text = re.sub(r"https?://\S+", "[address]", text)
    text = re.sub(r"\b[\w.-]+\.(?:railway\.app|internal)\b", "[address]", text)
    return f"{type(exc).__name__}: {text[:300]}"


def _chromium_ready() -> bool:
    """True after Chromium has started once in this process. The HTML test double does not launch it."""
    global _CHROMIUM_ONCE
    if _driver_name() == "html":
        return True
    if _CHROMIUM_ONCE:
        return True
    try:
        _POOL.browser()
    except Exception as exc:
        log.warning("browser chromium did not start %s", _fault_line(exc))
        return False
    _CHROMIUM_ONCE = True
    return True


def _open_driver(allow_host: str, pinned, company_id: str = "", seed_day: str = ""):
    if _driver_name() == "html":
        return HtmlSession(allow_host, pinned, company_id, seed_day)
    def start():
        return PlaywrightSession(allow_host, _POOL._browser_here(), pinned, _POOL, company_id, seed_day)
    try:
        browser = _POOL.run(start)
    except DriverError:
        raise
    except Exception as exc:
        log.warning("browser open failed %s", _fault_line(exc))
        raise DriverError("Chromium is not installed on this copy.", 503) from exc
    global _CHROMIUM_ONCE
    _CHROMIUM_ONCE = True
    return browser


def _get(sid: str) -> dict:
    with _LOCK:
        row = _SESSIONS.get(sid)
    if not row:
        raise HTTPException(404, "That browser session is closed.")
    if time.time() - row["created"] > _timeout():
        _drop(sid)
        raise HTTPException(404, "That browser session is closed.")
    return row


def _sweep_expired() -> None:
    """Drop sessions a failed or expired run left open. The cap is 2, so a leftover fills the browser."""
    limit = _timeout()
    now = time.time()
    with _LOCK:
        stale = []
        for sid, row in list(_SESSIONS.items()):
            if now - float(row.get("created") or 0) > limit:
                stale.append(sid)
                continue
            driver = row.get("driver")
            ask = getattr(driver, "closed", None)
            if not callable(ask):
                continue
            try:
                closed = bool(ask())
            except Exception:
                closed = True
            if closed:
                stale.append(sid)
    for sid in stale:
        _drop(sid)


def _start_driver(allow_host: str, pinned, company_id: str = "", seed_day: str = ""):
    try:
        return _open_driver(allow_host, pinned, company_id, seed_day)
    except DriverError as exc:
        log.warning("browser start failed %s", _fault_line(exc))
        raise HTTPException(exc.status, exc.message) from None
    except Exception as exc:
        log.warning("browser start failed %s", _fault_line(exc))
        if _driver_name() == "html":
            raise HTTPException(503, "Betty's browser isn't ready. Try again in a minute.") from None
        _POOL.reset()
        try:
            return _open_driver(allow_host, pinned, company_id, seed_day)
        except DriverError as exc:
            log.warning("browser start failed %s", _fault_line(exc))
            raise HTTPException(exc.status, exc.message) from None
        except Exception as exc:
            log.warning("browser start failed %s", _fault_line(exc))
            raise HTTPException(503, "Betty's browser isn't ready. Try again in a minute.") from None


_SWEEPER = None


def _ensure_sweeper() -> None:
    global _SWEEPER
    with _LOCK:
        if _SWEEPER is not None and _SWEEPER.is_alive():
            return
        _SWEEPER = threading.Thread(target=_sweep_loop, name="betty-browser-sweep", daemon=True)
        _SWEEPER.start()


def _sweep_loop() -> None:
    while True:
        time.sleep(1)
        try:
            _sweep_expired()
        except Exception:
            log.warning("browser sweep failed")


def _clean_id(text: str) -> str:
    raw = str(text or "").strip()
    return raw if _ID_RE.fullmatch(raw) else ""


def _mark_closed(sid: str) -> None:
    """Remember a close that arrived before the session finished opening."""
    now = time.time()
    stale = [key for key, at in _CLOSED.items() if now - float(at) > _CLOSED_KEEP]
    for key in stale:
        _CLOSED.pop(key, None)
    if sid:
        _CLOSED[sid] = now


def _was_closed(sid: str) -> bool:
    at = _CLOSED.get(sid)
    if at is None:
        return False
    if time.time() - float(at) > _CLOSED_KEEP:
        _CLOSED.pop(sid, None)
        return False
    return True


def _drop(sid: str) -> None:
    with _LOCK:
        row = _SESSIONS.pop(sid, None)
    driver = row.get("driver") if row else None
    if not driver:
        return
    try:
        driver.close()
    except Exception:
        return


def _call(row: dict, fn):
    try:
        return fn(row["driver"])
    except DriverError as exc:
        raise HTTPException(exc.status, exc.message) from None
    except HTTPException:
        raise
    except Exception as exc:
        log.warning("browser step failed %s", type(exc).__name__)
        raise HTTPException(502, "The browser could not do that step.") from None


@app.middleware("http")
async def _access(request: Request, call_next):
    response = await call_next(request)
    if response.status_code >= 400:
        log.warning("browser %s %s", response.status_code, request.url.path)
    return response


@app.get("/health")
def health():
    missing = []
    if not (os.environ.get("BROWSER_TOKEN") or "").strip():
        missing.append("the browser token")
    if not _site_host(os.environ.get("SAMPLE_BILLER_HOST") or ""):
        missing.append("the sample host")
    if missing:
        line = "The sample site cannot remember a company's settings. Missing " + " and ".join(missing) + "."
    else:
        line = "The sample site can remember settings."
    try:
        installed = package_version("playwright")
    except PackageNotFoundError:
        installed = ""
    started = _chromium_ready()
    body = {"ok": started, "service": "betty-browser", "playwright": installed, "sample_settings": line}
    if not started:
        return JSONResponse(body, status_code=503)
    return body


@app.get("/sessions")
def list_sessions(request: Request):
    _auth(request)
    with _LOCK:
        open_count = len(_SESSIONS)
    return {"open": open_count}


@app.post("/sessions")
def open_session(body: OpenBody, request: Request):
    _auth(request)
    allow_host = _site_host(body.allow_host or "")
    raw_host = (body.allow_host or "").strip().lower()
    if not allow_host or "/" in raw_host or " " in raw_host or "@" in raw_host or "\\" in raw_host:
        raise HTTPException(400, "Set the vendor site host.")
    allowed = _allowed_hosts()
    # An empty list allows a public host on a real self-hosted copy. Demo must refuse every host until a list is set.
    if _demo_mode() and not allowed:
        raise HTTPException(403, "That site is not allowed on this copy.")
    if allowed and allow_host not in allowed:
        raise HTTPException(403, "That site is not allowed on this copy.")
    if private_host(allow_host) and not private_allowed(allow_host):
        raise HTTPException(403, "That site is not allowed on this copy.")
    pins = []
    for item in (body.pinned_hosts or [])[:8]:
        pin = _site_host(item)
        if not pin:
            raise HTTPException(400, "Set the vendor site host.")
        if private_host(pin) and not private_allowed(pin):
            raise HTTPException(403, "That site is not allowed on this copy.")
        if pin not in pins:
            pins.append(pin)
    _ensure_sweeper()
    _sweep_expired()
    company = ""
    seed_day = ""
    sample = _site_host(os.environ.get("SAMPLE_BILLER_HOST") or "")
    if sample and allow_host == sample:
        company = clean_company_id(body.business_id or "")
        if company:
            seed_day = clean_seed_day(body.seed_day or "")
    asked = _clean_id(body.id or "")
    driver = _start_driver(allow_host, pins, company, seed_day)
    sid = ""
    drop = False
    busy = False
    with _LOCK:
        if asked and _was_closed(asked):
            drop = True
        elif len(_SESSIONS) >= _MAX:
            drop = True
            busy = True
        else:
            sid = asked or secrets.token_urlsafe(18)
            if sid in _SESSIONS or _was_closed(sid):
                drop = True
                busy = sid in _SESSIONS
            else:
                _SESSIONS[sid] = {"driver": driver, "created": time.time(), "allow_host": allow_host}
    if drop:
        try:
            driver.close()
        except Exception:
            log.debug("session close failed", exc_info=True)
        if busy:
            raise HTTPException(429, "Betty's browser is busy.")
        return {"id": asked or sid, "closed": True}
    return {"id": sid}


@app.post("/sessions/{sid}/goto")
def goto(sid: str, body: GotoBody, request: Request):
    _auth(request)
    row = _get(sid)
    _call(row, lambda driver: driver.goto(body.url))
    return {"ok": True}


@app.get("/sessions/{sid}/outline")
def outline(sid: str, request: Request):
    _auth(request)
    row = _get(sid)
    return _call(row, lambda driver: driver.outline())


@app.post("/sessions/{sid}/act")
def act(sid: str, body: ActBody, request: Request):
    _auth(request)
    row = _get(sid)
    _call(row, lambda driver: driver.act(body.action, body.ref, body.text))
    return {"ok": True}


@app.get("/sessions/{sid}/screenshot")
def screenshot(sid: str, request: Request):
    _auth(request)
    row = _get(sid)
    png = _call(row, lambda driver: driver.screenshot())
    return Response(content=png, media_type="image/png")


@app.delete("/sessions/{sid}")
def close(sid: str, request: Request):
    _auth(request)
    clean = _clean_id(sid)
    if not clean:
        raise HTTPException(404, "That browser session is closed.")
    with _LOCK:
        _mark_closed(clean)
        found = clean in _SESSIONS
    if found:
        _drop(clean)
    return {"ok": True}
