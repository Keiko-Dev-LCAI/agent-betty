"""One form fill. A saved login stays in memory for that run and is wiped at the end."""

from __future__ import annotations

import base64
import logging
import ipaddress
import json
import os
import socket
import threading
import time
import uuid
from urllib.parse import urlparse

import calendarfetch
import runabort
from browser_client import BrowserClient, BrowserError, open_in_line
from dates import cap_day
from guards import blocked
from hosts import page_host
from lightchain import LightchainError
from practice_ai import SENSITIVE_STOP, _is_user, _login_submit, answer_kind, need_from, plan_form
from sample_biller.site import SAMPLE_PASSWORD, SAMPLE_USERNAME

_LOCK = threading.RLock()
_RUNS: dict[str, dict] = {}
_OPEN_STATUSES = {"running", "needs_you", "confirm"}
_OPEN_LIMIT = 300
# A parked form keeps answers, not a browser. Thirty minutes is long enough
# to look something up. The cap is how many of those may sit at once.
FORM_WAIT_S = 1800.0
FORM_WAIT_CAP = 32
_WAIT_FULL = "Too many forms are waiting. Try again in a little while."
_SWEEPER = False


class _Stop:
    """Cancel closes the form thread's open browser call. Same shape the pay run uses."""

    def __init__(self):
        self.cancel = threading.Event()
        self._http_lock = threading.Lock()
        self._clients: set = set()

    def track(self, client) -> None:
        with self._http_lock:
            self._clients.add(client)

    def untrack(self, client) -> None:
        with self._http_lock:
            self._clients.discard(client)

    def abort(self) -> None:
        self.cancel.set()
        with self._http_lock:
            clients = list(self._clients)
        for client in clients:
            runabort.cut(client)


class FormError(Exception):
    def __init__(self, status: int, message: str, rule: str = "", host: str = ""):
        super().__init__(message)
        self.status = status
        self.message = message
        self.rule = rule
        self.host = host


def _cancelled(state: dict) -> bool:
    if state.get("cancel"):
        return True
    stop = state.get("stop")
    return bool(stop is not None and stop.cancel.is_set())


def _form_step(state: dict, outline: dict, step: str, ref: str, text: str) -> None:
    if _cancelled(state):
        raise BrowserError("Stopped.")
    rule = blocked(
        "form", step, ref, "" if step == "type" else text, outline or {},
        {"vendor_host": state.get("host") or "", "vendor_site": state.get("url") or ""},
    )
    if rule:
        raise FormError(409, "Betty stopped: this step isn't allowed", rule, state.get("host") or "")
    browser = state["browser"]
    if step == "goto":
        browser.goto(state["sid"], text)
    else:
        browser.act(state["sid"], step, ref, text)
    if _cancelled(state):
        raise BrowserError("Stopped.")


def start(spec: dict) -> dict:
    """Validate, then fill on a worker. The request returns while the browser is still working."""
    _ensure_sweeper()
    _reject_before_open(spec)
    _sweep_done()
    if _wait_full(None):
        raise FormError(429, _WAIT_FULL)
    run_id = uuid.uuid4().hex
    bag = {"username": str(spec.get("username") or ""), "password": str(spec.get("password") or "")}
    state = {
        "id": run_id,
        "business_id": spec["business_id"],
        "wallet": spec["wallet"],
        "url": spec["url"],
        "host": _host_of(spec["url"]),
        "purpose": str(spec.get("purpose") or "")[:200],
        "known": _known(spec),
        "status": "running",
        "message": "Filling the form…",
        "fields": [],
        "needs": [],
        "screenshot": "",
        "date": "",
        "submit_ref": "",
        "sid": "",
        "bag": bag,
        "done_at": 0,
        "opened_at": time.time(),
        "cancel": False,
        "stop": _Stop(),
    }
    with _LOCK:
        for row in _RUNS.values():
            if row["business_id"] == spec["business_id"] and row["status"] in _OPEN_STATUSES:
                raise FormError(409, "Finish the form that's open first.")
        _RUNS[run_id] = state
    try:
        return _later(state, lambda: _fill(state, spec))
    except Exception:
        _finish_open(state, "failed", "The form fill stopped.")
        raise


def fetch(business_id: str, run_id: str) -> dict:
    return _view(_get(business_id, run_id))


def open_for(business_id: str) -> dict:
    """The run still waiting, so a reloaded page can resume or cancel it."""
    _sweep_done()
    with _LOCK:
        rows = [
            row for row in _RUNS.values()
            if row["business_id"] == business_id and row["status"] in _OPEN_STATUSES
        ]
    if not rows:
        return {"open": None}
    return {"open": _view(rows[0])}


def sweep(now: float | None = None) -> None:
    _sweep_done(now)


def _fill(state: dict, spec: dict) -> None:
    browser = BrowserClient(spec.get("browser_url") or "", spec.get("browser_token") or "")
    browser.company_id = str(spec.get("business_id") or "")
    browser.seed_day = str(spec.get("seed_day") or "")
    state["browser"] = browser
    try:
        if _cancelled(state):
            return
        browser.wake()
        if _cancelled(state):
            return
        state["sid"] = open_in_line(
            browser, state["host"], tell=lambda place: _tell_place(state, place),
        )
        if _cancelled(state):
            return
        _form_step(state, {}, "goto", "", spec["url"])
        outline = browser.outline(state["sid"])
        outline = _sign_in_if_needed(browser, state, outline)
        state["outline"] = outline if isinstance(outline, dict) else {}
        stopped = plan_form(outline, state["known"])
        if stopped["action"] == "stop":
            _finish_open(state, "stopped", stopped["why"])
            return
        client = spec.get("client")
        plan = stopped
        if client is not None:
            # The model may only repeat values the profile already supplied.
            # A failed call must not throw that mapping away.
            parsed = None
            try:
                from checkedchat import complete
                from replymodels import FormPlan
                refs = [
                    str(field.get("ref") or "")
                    for field in (outline.get("fields") or [])
                    if isinstance(field, dict) and str(field.get("ref") or "")
                ]
                result = complete(
                    client,
                    "form",
                    _messages(state["known"], outline),
                    max_tokens=800,
                    require_json=False,
                    response_model=FormPlan,
                    context={"refs": refs, "allowed": _allowed_values(state["known"])},
                )
            except LightchainError:
                result = None
            if isinstance(result, dict) and result.get("validated"):
                parsed = result.get("parsed")
            plan = _trusted(parsed, state["known"], outline)
        if plan["action"] == "stop":
            _finish_open(state, "stopped", plan.get("why") or SENSITIVE_STOP)
            return
        _type_fields(state, plan["fields"])
        if not _publish(
            state,
            fields=plan["fields"],
            needs=plan["needs"],
            submit_ref=_submit_ref(outline),
        ):
            return
        if state["needs"]:
            _park_when_room(state, status="needs_you", message="Betty needs this")
            return
        if not state["submit_ref"]:
            _finish_open(state, "failed", "That page has no submit button.")
            return
        shot = _shot(browser, state["sid"])
        _park_when_room(state, screenshot=shot, status="confirm", message="Check every field, then submit.")
    except FormError as exc:
        hook = spec.get("on_block")
        if callable(hook):
            try:
                hook(exc)
            except Exception:
                logging.getLogger("agentbetty.forms").debug("block hook failed", exc_info=True)
        _finish_open(state, "failed", exc.message)
    except BrowserError as exc:
        _finish_open(state, "failed", _scrub(exc.message, state["bag"]))
    except Exception:
        _finish_open(state, "failed", "The form fill stopped.")
    finally:
        done = spec.get("on_done")
        if callable(done):
            try:
                done(_view(state))
            except Exception:
                logging.getLogger("agentbetty.forms").debug("done hook failed", exc_info=True)


def answer(business_id: str, run_id: str, values: list) -> dict:
    state = _get(business_id, run_id)
    if state["status"] != "needs_you":
        raise FormError(409, "This form is not waiting for an answer.")
    incoming = {}
    for row in values or []:
        if not isinstance(row, dict):
            continue
        ref = str(row.get("ref") or "")
        text = str(row.get("value") or "").strip()
        if ref and text:
            incoming[ref] = text[:500]
    missing = [row for row in state["needs"] if row["ref"] not in incoming]
    if missing:
        state["needs"] = missing
        state["message"] = "Betty needs this"
        return _view(state)
    added = []
    for row in state["needs"]:
        added.append({
            "ref": row["ref"],
            "label": row["label"],
            "value": incoming[row["ref"]],
            "source": "you",
        })
    state["status"] = "running"
    state["message"] = "Filling the form…"

    def work():
        browser = state["browser"]
        try:
            reopened = _ensure_browser(state)
            for row in added:
                row["ref"] = _live_ref(state, str(row.get("ref") or ""))
            if reopened:
                _type_fields(state, list(state.get("fields") or []))
            _type_fields(state, added)
        except FormError as exc:
            _finish_open(state, "failed", exc.message)
            return
        except BrowserError as exc:
            _finish_open(state, "failed", _scrub(exc.message, state["bag"]))
            return
        except Exception:
            _finish_open(state, "failed", "The form fill stopped.")
            raise
        if not state["submit_ref"]:
            _finish_open(state, "failed", "That page has no submit button.")
            return
        shot = _shot(browser, state["sid"])
        _park_when_room(
            state,
            fields=list(state["fields"]) + added,
            needs=[],
            screenshot=shot,
            status="confirm",
            message="Check every field, then submit.",
        )

    return _later(state, work)


def submit(business_id: str, run_id: str, fields: list | None = None, on_done=None) -> dict:
    state = _get(business_id, run_id)
    if state["status"] != "confirm":
        raise FormError(409, "This form is not waiting for a submit.")
    if not state["submit_ref"]:
        raise FormError(400, "That page has no submit button.")
    edited = _edits(state, fields)
    state["status"] = "running"
    state["message"] = "Sending the form…"

    def work():
        browser = state["browser"]
        try:
            _ensure_browser(state)
            for row in edited:
                if isinstance(row, dict):
                    row["ref"] = _live_ref(state, str(row.get("ref") or ""))
            _type_fields(state, edited)
            live = str(state.get("submit_ref") or "")
            _form_step(
                state,
                {"buttons": [{"ref": live, "text": "Submit"}]},
                "click", live, "",
            )
            shot = _shot(browser, state["sid"])
        except FormError as exc:
            _finish_open(state, "failed", exc.message)
            return
        except BrowserError as exc:
            _finish_open(state, "failed", _scrub(exc.message, state["bag"]))
            return
        except Exception:
            _finish_open(state, "failed", "The form fill stopped.")
            return
        if _cancelled(state):
            return
        if _publish(
            state,
            fields=edited,
            screenshot=shot,
            date=cap_day(),
            status="submitted",
            message="Submitted.",
            done_at=time.time(),
        ):
            _close_browser(state)
            if callable(on_done):
                try:
                    on_done(_view(state))
                except Exception:
                    logging.getLogger("agentbetty.forms").debug("done hook failed", exc_info=True)

    return _later(state, work)


def cancel(business_id: str, run_id: str) -> dict:
    state = _get(business_id, run_id)
    stop = state.get("stop")
    if stop is not None:
        stop.abort()
    with _LOCK:
        state["cancel"] = True
        if stop is not None:
            stop.cancel.set()
        busy = bool(state.get("busy"))
        if state["status"] not in {"submitted", "failed", "stopped", "cancelled"}:
            state["status"] = "cancelled"
            state["message"] = "Cancelled."
            state["done_at"] = time.time()
        view = _view(state)
    view["ok"] = True
    if not busy:
        _close_browser(state)
        _forget(state)
    return view


def _blocked_form_host(host: str, sample_host: str) -> bool:
    """Private and loopback addresses are refused. The configured sample host is the one exception."""
    host = host.rstrip(".").lower()
    sample = (sample_host or "").rstrip(".").lower()
    if sample and host == sample:
        return False
    literal = calendarfetch._literal_ip(host)
    if literal is not None:
        return calendarfetch._blocked_ip(literal, False)
    if host.endswith(".local"):
        return True
    try:
        infos = socket.getaddrinfo(host, None, socket.AF_UNSPEC, socket.SOCK_STREAM)
    except socket.gaierror:
        return False
    for info in infos:
        try:
            addr = ipaddress.ip_address(info[4][0])
        except (IndexError, ValueError):
            return True
        if calendarfetch._blocked_ip(addr, False):
            return True
    return False


def reject_before_open(spec: dict) -> None:
    _reject_before_open(spec)


def _reject_before_open(spec: dict) -> None:
    url = str(spec.get("url") or "").strip()
    parsed = urlparse(url)
    host = page_host(url)
    if parsed.scheme not in {"http", "https"} or not host:
        raise FormError(400, "Paste the form's web address.")
    if _blocked_form_host(host, str(spec.get("sample_host") or "")):
        raise FormError(400, "That address is not allowed.")
    import demopolicy
    if demopolicy.is_demo(spec.get("mode")) and host not in demopolicy.sample_pay_hosts(spec.get("sample_host") or ""):
        raise FormError(400, "The demo can only fill the sample form.")
    username = str(spec.get("username") or "")
    password = str(spec.get("password") or "")
    if demopolicy.is_demo(spec.get("mode")) and (username or password):
        if username not in {SAMPLE_USERNAME, "demo-2fa"} or not _same(password, SAMPLE_PASSWORD):
            raise FormError(403, "Demo mode can only use the sample login.")
    from payrun import browser_token_ok

    if not spec.get("browser_url") or not browser_token_ok(spec.get("browser_token")):
        raise FormError(400, "Betty's browser is not set on this copy.")


def _known(spec: dict) -> dict:
    profile = spec.get("profile") if isinstance(spec.get("profile"), dict) else {}
    vendor = spec.get("vendor") if isinstance(spec.get("vendor"), dict) else {}
    last4 = str(profile.get("tax_last4") or "")
    digits = "".join(ch for ch in last4 if ch.isdigit())[-4:]
    return {
        "purpose": str(spec.get("purpose") or "")[:200],
        "profile": {
            "name": str(profile.get("name") or "")[:200],
            "address": str(profile.get("address") or "")[:300],
            "phone": str(profile.get("phone") or "")[:40],
            "email": str(profile.get("email") or "")[:200],
            "w9": str(profile.get("w9") or "")[:20],
            "tax_last4": digits,
        },
        "vendor": {
            "name": str(vendor.get("name") or "")[:200],
            "w9": str(vendor.get("w9") or "")[:20],
        },
        "answers": {},
    }


def _messages(known: dict, outline: dict) -> list[dict]:
    safe_outline = {
        "title": outline.get("title") or "",
        "host": outline.get("host") or "",
        "fields": [
            {
                "ref": field.get("ref") or "",
                "type": field.get("type") or "",
                "name": field.get("name") or "",
                "label": field.get("label") or "",
            }
            for field in (outline.get("fields") or [])
            if isinstance(field, dict) and (field.get("type") or "") != "password"
        ],
    }
    fields = safe_outline["fields"]

    def build(kept) -> list[dict]:
        outline = dict(safe_outline)
        outline["fields"] = kept
        payload = {
            "purpose": known.get("purpose") or "",
            "profile": known.get("profile") or {},
            "vendor": known.get("vendor") or {},
            "outline": outline,
        }
        return [
            {
                "role": "system",
                "content": (
                    "Map each field to profile, vendor, or the one-line purpose. "
                    "Leave unknown fields empty. Never guess. Never invent a tax id, card, or bank number."
                ),
            },
            {"role": "user", "content": json.dumps(payload)},
        ]

    import automodel
    import promptbudget
    models = automodel.order("read", "auto")[:2]
    messages = build(fields)
    while fields and not promptbudget.fits(messages, models, 800):
        fields.pop()
        messages = build(fields)
    if not promptbudget.fits(messages, models, 800):
        messages = build([])
    return messages


def _trusted(parsed, known: dict, outline: dict) -> dict:
    local = plan_form(outline, known)
    if local["action"] == "stop":
        return local
    allowed = _allowed_values(known)
    by_outline = {}
    for field in outline.get("fields") or []:
        if not isinstance(field, dict) or str(field.get("type") or "") == "password":
            continue
        ref = str(field.get("ref") or "")
        if ref:
            by_outline[ref] = field
    merged = {row["ref"]: row for row in local.get("fields") or []}
    if isinstance(parsed, dict) and parsed.get("action") == "fill":
        for row in parsed.get("fields") or []:
            if not isinstance(row, dict):
                continue
            ref = str(row.get("ref") or "")
            value = str(row.get("value") or "").strip()
            source = row.get("source")
            if source not in {"profile", "vendor", "you"}:
                continue
            if ref not in by_outline or value not in allowed:
                continue
            label = str(by_outline[ref].get("label") or by_outline[ref].get("name") or "Field")
            merged[ref] = {"ref": ref, "label": label, "value": value[:500], "source": source}
    needs = []
    for ref, field in by_outline.items():
        if ref in merged:
            continue
        needs.append(need_from(field))
    return {"action": "fill", "fields": list(merged.values()), "needs": needs, "why": "Mapped the fields Betty knows."}


def _allowed_values(known: dict) -> set[str]:
    found = set()
    profile = known.get("profile") or {}
    vendor = known.get("vendor") or {}
    for value in (
        profile.get("name"), profile.get("address"), profile.get("phone"), profile.get("email"),
        profile.get("w9"), profile.get("tax_last4"), vendor.get("name"), vendor.get("w9"),
        known.get("purpose"),
    ):
        text = str(value or "").strip()
        if text:
            found.add(text)
    return found


def _sign_in_if_needed(browser: BrowserClient, state: dict, outline: dict) -> dict:
    username = state["bag"].get("username") or ""
    password = state["bag"].get("password") or ""
    if not username or not password:
        return outline
    user_ref = ""
    pass_ref = ""
    for field in outline.get("fields") or []:
        if (field.get("type") or "") == "password" and not pass_ref:
            pass_ref = field.get("ref") or ""
        elif _is_user(field) and not user_ref:
            user_ref = field.get("ref") or ""
    if not user_ref or not pass_ref:
        return outline
    _form_step(state, outline, "type", user_ref, username)
    _form_step(state, outline, "type", pass_ref, password)
    sign_in = _login_submit(outline)
    if sign_in:
        _form_step(state, outline, "click", sign_in.get("ref") or "", "")
    return state["browser"].outline(state["sid"])


def _type_fields(state: dict, fields: list) -> None:
    outline = state.get("outline") if isinstance(state.get("outline"), dict) else {}
    known = {
        str(field.get("ref") or ""): field
        for field in (outline.get("fields") or [])
        if isinstance(field, dict) and field.get("ref")
    }
    for field in fields:
        ref = _live_ref(state, str(field.get("ref") or ""))
        if ref and ref not in known:
            known[ref] = field
    page = dict(outline)
    page["fields"] = list(known.values())
    for field in fields:
        _form_step(state, page, "type", _live_ref(state, str(field.get("ref") or "")), str(field.get("value") or ""))


def _submit_ref(outline: dict) -> str:
    for button in outline.get("buttons") or []:
        if str(button.get("type") or "").lower() == "submit":
            return str(button.get("ref") or "")
    return ""


def _edits(state: dict, fields: list | None) -> list:
    current = {row["ref"]: dict(row) for row in state["fields"]}
    for row in fields or []:
        if not isinstance(row, dict):
            continue
        ref = str(row.get("ref") or "")
        if ref not in current:
            continue
        text = str(row.get("value") or "").strip()
        if text:
            current[ref]["value"] = text[:500]
            current[ref]["source"] = "you"
    return list(current.values())


def _shot(browser: BrowserClient, sid: str) -> str:
    if not sid:
        return ""
    return base64.b64encode(browser.screenshot(sid)).decode()


def _publish(state: dict, **changes) -> bool:
    """Apply a worker result only when cancel has not already won."""
    with _LOCK:
        if _cancelled(state):
            return False
        if changes.get("status") in {"needs_you", "confirm"}:
            changes["asked_at"] = time.time()
        state.update(changes)
        return True


def _ensure_stop(state: dict) -> _Stop:
    stop = state.get("stop")
    if not isinstance(stop, _Stop):
        stop = _Stop()
        state["stop"] = stop
    return stop


def _later(state: dict, work) -> dict:
    """Browser work leaves the request. Tests run it inline. The worker closes a cancelled run."""
    stop = _ensure_stop(state)

    def bound():
        token = runabort.use(stop)
        try:
            if not _cancelled(state):
                work()
        finally:
            runabort.done(token)
            if _cancelled(state):
                with _LOCK:
                    if state.get("status") not in {"submitted", "failed", "stopped", "cancelled", "expired"}:
                        state["status"] = "cancelled"
                        state["message"] = "Cancelled."
                        state["done_at"] = time.time()
                _close_browser(state)
                _forget(state)
            with _LOCK:
                state["busy"] = False

    with _LOCK:
        state["busy"] = True
    if os.environ.get("AB_NO_THREADS") == "1":
        bound()
        return _view(state)
    threading.Thread(target=bound, name=f"form-{state['id'][:8]}", daemon=True).start()
    return _view(state)


def _finish_open(state: dict, status: str, message: str) -> dict:
    with _LOCK:
        if _cancelled(state):
            return _view(state)
        state["status"] = status
        state["message"] = _scrub(message, state.get("bag") or {})
        state["done_at"] = time.time()
        if status in {"stopped", "failed"}:
            state["fields"] = []
            state["needs"] = []
            state["screenshot"] = ""
        view = _view(state)
    _close_browser(state)
    return view


def _tell_place(state: dict, place: int) -> None:
    _publish(state, message=f"You are {place} in line for a browser.")


def _ensure_sweeper() -> None:
    """Expire a form that nobody came back to, without waiting for the next form."""
    global _SWEEPER
    if os.environ.get("AB_NO_THREADS") == "1":
        return
    with _LOCK:
        if _SWEEPER:
            return
        _SWEEPER = True

    def loop() -> None:
        while True:
            time.sleep(5)
            try:
                _sweep_done()
            except Exception:
                logging.getLogger("agentbetty.forms").debug("form sweep failed", exc_info=True)

    threading.Thread(target=loop, name="form-sweep", daemon=True).start()


def _park_browser(state: dict) -> None:
    """Give the browser back while a person has the form. The answers stay."""
    with _LOCK:
        if state.get("status") not in {"needs_you", "confirm"}:
            return
        browser = state.get("browser")
        sid = state.get("sid") or ""
        state["sid"] = ""
    if browser is not None and sid:
        try:
            browser.close(sid)
        except Exception:
            logging.getLogger("agentbetty.forms").debug("browser park failed", exc_info=True)


def _release_sid(state: dict) -> None:
    browser = state.get("browser")
    sid = state.get("sid") or ""
    state["sid"] = ""
    if browser is not None and sid:
        try:
            browser.close(sid)
        except Exception:
            logging.getLogger("agentbetty.forms").debug("browser park failed", exc_info=True)


def _ensure_browser(state: dict) -> bool:
    """Reopen a parked form. A saved session is left as it is. Missing fields do not click."""
    if state.get("sid"):
        return False
    browser = state.get("browser")
    if browser is None:
        raise BrowserError("This form has to start again.")
    state["sid"] = open_in_line(
        browser, state.get("host") or "", tell=lambda place: _tell_place(state, place),
    )
    try:
        browser.goto(state["sid"], state.get("url") or "")
        outline = browser.outline(state["sid"])
        outline = _sign_in_if_needed(browser, state, outline if isinstance(outline, dict) else {})
    except Exception:
        _release_sid(state)
        raise
    if not isinstance(outline, dict):
        outline = {}
    previous = state.get("outline") if isinstance(state.get("outline"), dict) else {}
    state["outline"] = outline
    if _page_moved(previous, outline, state):
        _release_sid(state)
        raise BrowserError("This form has to start again.")
    return True


def _norm(text) -> str:
    return " ".join(str(text or "").split())


def _by_ref(rows) -> dict:
    found = {}
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        ref = str(row.get("ref") or "")
        if ref:
            found[ref] = row
    return found


def _field_face(field: dict) -> tuple:
    return (
        _norm(field.get("label") or field.get("name") or ""),
        answer_kind(field),
        str(field.get("type") or "").strip().lower(),
    )


def _live_ref(state: dict, ref: str) -> str:
    mapped = state.get("ref_map") if isinstance(state.get("ref_map"), dict) else {}
    found = mapped.get(str(ref or ""))
    return str(found or ref or "")


def _seen_ok(row: dict, after: dict) -> bool:
    shown = _norm(row.get("label") or "")
    if shown and shown != _field_face(after)[0]:
        return False
    shown_kind = str(row.get("kind") or "")
    return not shown_kind or shown_kind == answer_kind(after)


def _page_moved(previous: dict, outline: dict, state: dict) -> bool:
    """True when a saved answer would land on another label, kind, or submit button.

    A fresh page mints new refs. The same label and kind still name the same control.
    The same ref with a different label or kind is a different control, so the form stops.
    """
    fields = _by_ref(outline.get("fields"))
    buttons = _by_ref(outline.get("buttons"))
    old_fields = _by_ref(previous.get("fields")) if previous else {}
    old_buttons = _by_ref(previous.get("buttons")) if previous else {}
    ref_map: dict[str, str] = {}
    used: set[str] = set()
    rows = [
        row for row in list(state.get("fields") or []) + list(state.get("needs") or [])
        if isinstance(row, dict)
    ]
    for row in rows:
        ref = str(row.get("ref") or "")
        if not ref:
            continue
        before = old_fields.get(ref)
        after = fields.get(ref)
        if after is not None:
            if before is not None and _field_face(before) != _field_face(after):
                return True
            if before is None and previous and not _seen_ok(row, after):
                return True
            if before is not None and not _seen_ok(row, after):
                return True
            if ref in used:
                return True
            used.add(ref)
            continue
        if before is None:
            return True
        want = _field_face(before)
        hits = [
            item for item in fields.values()
            if _field_face(item) == want and str(item.get("ref") or "") not in used
        ]
        if len(hits) != 1 or not _seen_ok(row, hits[0]):
            return True
        new_ref = str(hits[0].get("ref") or "")
        if not new_ref:
            return True
        ref_map[ref] = new_ref
        used.add(new_ref)
    submit_ref = str(state.get("submit_ref") or "")
    if submit_ref:
        after = buttons.get(submit_ref)
        before = old_buttons.get(submit_ref)
        if after is not None:
            if before is not None and _norm(before.get("text")) != _norm(after.get("text")):
                return True
        else:
            if before is None:
                return True
            want = _norm(before.get("text"))
            hits = [item for item in buttons.values() if want and _norm(item.get("text")) == want]
            if len(hits) != 1:
                return True
            new_ref = str(hits[0].get("ref") or "")
            if not new_ref:
                return True
            ref_map[submit_ref] = new_ref
    if ref_map:
        state["ref_map"] = {**(state.get("ref_map") or {}), **ref_map}
        for row in rows:
            ref = str(row.get("ref") or "")
            if ref in ref_map:
                row["ref"] = ref_map[ref]
        if submit_ref in ref_map:
            state["submit_ref"] = ref_map[submit_ref]
    return False


def _wait_full(state: dict | None) -> bool:
    with _LOCK:
        waiting = 0
        for row in _RUNS.values():
            if state is not None and row is state:
                continue
            if row.get("status") in {"needs_you", "confirm"}:
                waiting += 1
        return waiting >= FORM_WAIT_CAP


def _park_when_room(state: dict, **changes) -> bool:
    """Park only when another form can wait. A full list stops this one."""
    if _wait_full(state):
        _finish_open(state, "failed", _WAIT_FULL)
        return False
    if not _publish(state, **changes):
        return False
    _park_browser(state)
    return True


def _close_browser(state: dict) -> None:
    with _LOCK:
        if state.get("status") in _OPEN_STATUSES and not state.get("cancel"):
            state["status"] = "failed"
            state["message"] = "The form fill stopped."
            state["done_at"] = time.time()
            state["fields"] = []
            state["needs"] = []
            state["screenshot"] = ""
        browser = state.get("browser")
        sid = state.get("sid") or ""
        state["sid"] = ""
        bag = state.get("bag") or {}
        for key in list(bag):
            bag[key] = ""
    if browser and sid:
        try:
            browser.close(sid)
        except Exception:
            logging.getLogger("agentbetty.forms").debug("browser close failed", exc_info=True)


def _forget(state: dict) -> None:
    with _LOCK:
        _RUNS.pop(state.get("id"), None)


def _person_limit(row: dict) -> float:
    if row.get("status") in {"needs_you", "confirm"}:
        return float(FORM_WAIT_S)
    return float(_OPEN_LIMIT)


def _sweep_done(now: float | None = None) -> None:
    moment = time.time() if now is None else float(now)
    with _LOCK:
        stale = []
        for row in _RUNS.values():
            if row.get("status") not in _OPEN_STATUSES:
                continue
            if row.get("status") in {"needs_you", "confirm"}:
                started = float(row.get("asked_at") or row.get("opened_at") or 0)
            else:
                started = float(row.get("opened_at") or 0)
            if started and moment - started > _person_limit(row):
                stale.append(row)
    for row in stale:
        row["status"] = "expired"
        row["message"] = "That form sat too long. Start it again."
        row["done_at"] = moment
        row["cancel"] = True
        row["fields"] = []
        row["needs"] = []
        row["screenshot"] = ""
        bag = row.get("bag") or {}
        for key in list(bag):
            bag[key] = ""
        stop = row.get("stop")
        if stop is not None:
            try:
                stop.abort()
            except Exception:
                logging.getLogger("agentbetty.forms").debug("form stop failed", exc_info=True)
        _close_browser(row)
    with _LOCK:
        old = [
            key for key, row in _RUNS.items()
            if row.get("done_at") and moment - float(row["done_at"]) > 3600
        ]
        for key in old:
            _RUNS.pop(key, None)


def _get(business_id: str, run_id: str) -> dict:
    with _LOCK:
        state = _RUNS.get(run_id)
    if not state or state["business_id"] != business_id:
        raise FormError(404, "That form is not on this business.")
    return state


def _view(state: dict) -> dict:
    fields = []
    for row in state.get("fields") or []:
        fields.append({
            "ref": row["ref"],
            "label": row["label"],
            "value": row["value"],
            "source": row["source"],
        })
    view = {
        "id": state["id"],
        "status": state["status"],
        "message": _scrub(state.get("message") or "", state.get("bag") or {}),
        "host": state.get("host") or "",
        "date": state.get("date") or "",
        "fields": fields,
        "needs": list(state.get("needs") or []),
        "screenshot": state.get("screenshot") or "",
    }
    if state.get("status") in {"needs_you", "confirm"}:
        view["wait_s"] = FORM_WAIT_S
    return view


def _host_of(url: str) -> str:
    return page_host(url)


def _filing(text: str) -> bool:
    from practice_ai import _filing as filing

    return filing(text)


def _scrub(text: str, bag: dict) -> str:
    raw = " ".join(str(text or "").split())
    for value in bag.values():
        secret = str(value or "")
        if len(secret) >= 3 and secret in raw:
            raw = raw.replace(secret, "•••")
    return raw[:200]


def _same(left: str, right: str) -> bool:
    import hmac

    a = str(left).encode()
    b = str(right).encode()
    if len(a) != len(b):
        return False
    return hmac.compare_digest(a, b)
