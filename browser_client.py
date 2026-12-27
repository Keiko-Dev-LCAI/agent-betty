"""HTTP client for the private browser. Bodies are not logged."""

from __future__ import annotations

import logging
import re
import secrets
import threading
import time

import httpx

import runabort

logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
log = logging.getLogger("agentbetty.browser")


class BrowserError(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


def _short_detail(response) -> str:
    text = ""
    try:
        data = response.json()
    except Exception:
        data = None
    if isinstance(data, dict):
        text = data.get("detail") or ""
    return " ".join(str(text or "").split())[:180]


def _explain(step: str, status: int, detail: str) -> str:
    """A plain line for the person. The browser status and its short detail stay in the line."""
    name = step or "finish that step"
    low = (detail or "").lower()
    if status == 429 or "busy" in low or "full" in low:
        return "Betty couldn't open the vendor site (the browser is full)."
    if status in {502, 503, 504}:
        return f"Betty couldn't {name} (the browser isn't ready, try again in a minute)."
    if status == 403:
        return f"Betty couldn't {name} (this copy doesn't allow that site)."
    if status == 401:
        return "Betty's browser isn't signed in on this copy."
    if detail:
        return f"Betty couldn't {name} ({detail})."
    return f"Betty couldn't {name}. Try again in a minute."


_LINE_LOCK = threading.Lock()
_LINE: list = []


def open_in_line(client, allow_host: str, pinned=None, *, pause=None, limit: float = 300.0, tell=None, now=None) -> str:
    """Open a session. A full browser waits here. The place is told only after a full error."""
    pause = pause or time.sleep
    now = now or time.monotonic
    token = None
    started = None
    try:
        while True:
            try:
                if pinned:
                    return client.open(allow_host, pinned)
                return client.open(allow_host)
            except BrowserError as exc:
                low = str(exc.message or exc).lower()
                if "full" not in low and "busy" not in low:
                    raise
                if token is None:
                    token = object()
                    with _LINE_LOCK:
                        _LINE.append(token)
                    started = now()
                with _LINE_LOCK:
                    try:
                        place = _LINE.index(token) + 1
                    except ValueError:
                        place = 1
                if tell is not None:
                    try:
                        tell(place)
                    except Exception:
                        log.debug("browser line notice failed", exc_info=True)
                waited = now() - started
                if waited >= float(limit):
                    raise BrowserError(
                        f"Betty's browser stayed full. You were {place} in line. Nothing was started."
                    ) from None
                step = min(1.0, float(limit) - waited)
                if step > 0:
                    pause(step)
    finally:
        if token is not None:
            with _LINE_LOCK:
                try:
                    _LINE.remove(token)
                except ValueError:
                    pass


class BrowserClient:
    def __init__(self, base_url: str, token: str, timeout: float = 60):
        self.base = (base_url or "").rstrip("/")
        self.token = token or ""
        self.timeout = timeout
        self.company_id = ""
        self.seed_day = ""

    def wake(self, pause=None, limit: float = 120.0, opener=None) -> None:
        """GET /health until the browser answers. A cold start looks like a dropped connection or 502."""
        if not self.base or not self.token:
            raise BrowserError("Betty's browser is not set on this copy.")
        pause = pause or time.sleep
        opener = opener or self._health
        delay = 1.0
        started = time.monotonic()
        while True:
            holder = runabort.current()
            if holder is not None and holder.cancel.is_set():
                raise BrowserError("Stopped.")
            try:
                response = opener()
            except BrowserError:
                raise
            except httpx.TransportError:
                response = None
            if response is not None and response.status_code < 400:
                return
            if response is not None and response.status_code not in (502, 503, 504):
                raise BrowserError(_explain("wake the browser", response.status_code, _short_detail(response)))
            if time.monotonic() - started >= limit:
                raise BrowserError("Betty's browser is still waking up. Try Pay now again in a minute.") from None
            remaining = limit - (time.monotonic() - started)
            if remaining <= 0:
                raise BrowserError("Betty's browser is still waking up. Try Pay now again in a minute.") from None
            pause(min(delay, remaining))
            delay *= 2

    def _health(self):
        client = self._open_client(10)
        try:
            return client.get(
                self.base + "/health",
                headers={"Authorization": "Bearer " + self.token},
            )
        except httpx.HTTPError as exc:
            self._stopped(exc)
            raise
        finally:
            self._close_client(client)

    def open(self, allow_host: str, pinned=None) -> str:
        """Open a session whose id this app chose, and close it if the answer never arrives."""
        sid = secrets.token_urlsafe(18)
        body = {"allow_host": allow_host, "id": sid}
        if pinned:
            body["pinned_hosts"] = [str(item) for item in pinned][:8]
        company = str(self.company_id or "").strip().lower()
        if re.fullmatch(r"[a-f0-9]{32}", company):
            body["business_id"] = company
            day = str(self.seed_day or "").strip()
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
                body["seed_day"] = day
        kept = ""
        try:
            data = self._json("POST", "/sessions", body, timeout=90, step="open the vendor site")
            if data.get("closed"):
                raise BrowserError("Stopped.")
            returned = str(data.get("id") or "")
            if not returned:
                raise BrowserError("Betty's browser did not start a session.")
            kept = returned
            return returned
        finally:
            if kept != sid:
                self.close(sid)

    def goto(self, sid: str, url: str) -> None:
        self._json("POST", f"/sessions/{sid}/goto", {"url": url}, timeout=45, step="open the page")

    def outline(self, sid: str) -> dict:
        body = self._json("GET", f"/sessions/{sid}/outline", None, timeout=45, step="read the page")
        return body if isinstance(body, dict) else {}

    def act(self, sid: str, action: str, ref: str, text: str) -> None:
        self._json("POST", f"/sessions/{sid}/act", {"action": action, "ref": ref, "text": text}, timeout=45, step="use the page")

    def screenshot(self, sid: str) -> bytes:
        response = self._send("GET", f"/sessions/{sid}/screenshot", None, timeout=45, step="take a screenshot")
        if not response.content.startswith(b"\x89PNG"):
            raise BrowserError("Betty's browser did not return a screenshot.")
        return response.content

    def close(self, sid: str) -> None:
        """Close even when the run has been stopped. This call is not cancelled with the run."""
        if not sid or not self.base or not self.token:
            return
        client = httpx.Client(timeout=10)
        try:
            client.request(
                "DELETE",
                self.base + f"/sessions/{sid}",
                headers={"Authorization": "Bearer " + self.token},
            )
        except Exception:
            return
        finally:
            try:
                client.close()
            except Exception:
                log.debug("browser client close failed", exc_info=True)

    def open_count(self) -> int:
        body = self._json("GET", "/sessions", None, timeout=45, step="check the browser")
        try:
            return int(body.get("open") or 0)
        except (TypeError, ValueError):
            return 0

    def _json(self, method: str, path: str, payload, timeout: float | None = None, step: str = ""):
        response = self._send(method, path, payload, timeout=timeout, step=step)
        if not response.content:
            return {}
        try:
            data = response.json()
        except Exception as exc:
            raise BrowserError("Betty's browser returned an unexpected reply.") from exc
        return data if isinstance(data, dict) else {}

    def _open_client(self, timeout: float) -> httpx.Client:
        client = httpx.Client(timeout=timeout)
        holder = runabort.current()
        if holder is not None:
            holder.track(client)
        if holder is not None and holder.cancel.is_set():
            self._close_client(client)
            raise BrowserError("Stopped.")
        return client

    def _close_client(self, client) -> None:
        holder = runabort.current()
        if holder is not None:
            holder.untrack(client)
        try:
            client.close()
        except Exception:
            return

    def _stopped(self, exc: Exception) -> None:
        holder = runabort.current()
        if holder is not None and holder.cancel.is_set():
            raise BrowserError("Stopped.") from exc

    def _send(self, method: str, path: str, payload, timeout: float | None = None, step: str = "") -> httpx.Response:
        if not self.base or not self.token:
            raise BrowserError("Betty's browser is not set on this copy.")
        client = self._open_client(self.timeout if timeout is None else timeout)
        try:
            response = client.request(
                method,
                self.base + path,
                headers={"Authorization": "Bearer " + self.token},
                json=payload,
            )
        except BrowserError:
            raise
        except httpx.HTTPError as exc:
            self._stopped(exc)
            raise BrowserError("Betty's browser did not answer.") from exc
        finally:
            self._close_client(client)
        if response.status_code >= 400:
            detail = _short_detail(response)
            log.warning("browser %s %s %s %s", response.status_code, method, path, step or "step")
            raise BrowserError(_explain(step, response.status_code, detail))
        return response
