"""One pay run. The login lives in memory for that run and is wiped at the end."""

from __future__ import annotations

import base64
import json
import re
import asyncio
import logging
import threading
import time
import quota
import runabort
from actions import decide
from autopay import confirm_text, judge_check, reached
from browser_client import BrowserClient, BrowserError, open_in_line
from db import now_iso
from guards import STOP as GUARD_STOP
from guards import StepBlocked, blocked
from markpaid import mark_paid_check, parse_amount_cents
from hosts import credential_host, local_dev_host, page_host, private_host, same_site
from termsdigest import collapse, paid_terms_key, terms_digest
from betty_browser.drivers import private_allowed
from paygate import (
    CHECK_SITE,
    DID_NOT_PRESS,
    MAYBE_PAID,
    autopay_state,
    click_end,
    click_rule,
    job_end,
    page_fingerprint,
    pay_gate,
    pay_recovery_ref,
    read_confirmation,
    same_fingerprint,
)
from practice_ai import _page_sensitive, next_action, page_secret
from sample_biller.site import SAMPLE_CODE, SAMPLE_PASSWORD, SAMPLE_USERNAME, forget_paid

_DEMO_LOGINS = frozenset({SAMPLE_USERNAME, "demo-2fa"})
CHROME_SHOT_NOTE = "No screenshot in Chrome mode. Check the Chrome tab before you confirm."
CHROME_SHOT_NONE = "screenshot: none (Chrome mode)"

_LOCK = threading.RLock()
_PAY_TEST_BUSY: set[str] = set()
_SECRETS: dict[str, dict] = {}
_PUBLIC: dict[str, dict] = {}
_CONTROLS: dict[str, "Control"] = {}

ACTIVE = ("starting", "running", "needs_you", "confirm", "confirmed", "submitting", "submitted")


class PayError(Exception):
    def __init__(self, status: int, message: str, alerts=None, cap=None):
        super().__init__(message)
        self.status = status
        self.message = message
        self.alerts = alerts or []
        self.cap = cap

    def http_detail(self):
        """A string, unless this refusal carries a cap field or saved alerts."""
        if not self.cap and not self.alerts:
            return self.message
        body = {"message": self.message}
        if self.alerts:
            body["alerts"] = self.alerts
        if self.cap:
            body["cap"] = self.cap
        return body


class PageChanged(Exception):
    """The review page changed after Confirm was asked and before the click."""


class Control:
    def __init__(self):
        self.cancel = threading.Event()
        self.code_ready = threading.Event()
        self.confirmed = threading.Event()
        self.auto_confirm = False
        self.session_id = ""
        self.pending_ref = ""
        self.outline = None
        self.stop_status = ""
        self.stop_message = ""
        self.ask_count = 0
        self.signed_pages: set[tuple[str, str]] = set()
        self.named_pages: set[tuple[str, str]] = set()
        self.code_fails = 0
        self.code_tried = False
        self.extra_gates = 0
        self.review_facts: dict = {}
        self.drop_chrome = None
        self.submitted_now = 0
        self.clicking = False
        self.pay_mark = None
        self._http_lock = threading.Lock()
        self._clients: set = set()

    def track(self, client) -> None:
        with self._http_lock:
            self._clients.add(client)
        if self.cancel.is_set():
            runabort.cut(client)

    def untrack(self, client) -> None:
        with self._http_lock:
            self._clients.discard(client)

    def abort(self) -> None:
        """Stop the run and close the socket it is waiting on."""
        self.cancel.set()
        with self._http_lock:
            clients = list(self._clients)
        for client in clients:
            runabort.cut(client)


def holding_secret(needle: str) -> bool:
    if not needle:
        return False
    with _LOCK:
        bags = list(_SECRETS.values())
    for bag in bags:
        for value in bag.values():
            if value and needle in str(value):
                return True
    return False


def _demo_counts(spec: dict) -> bool:
    """Every demo run kind, including a payment check, uses the same pay cap."""
    return spec.get("mode") == "demo"


def launch(db, spec: dict) -> dict:
    _check(db, spec)
    checking = spec.get("intent") == "check_payment"
    hold = None
    if _demo_counts(spec):
        if spec.get("pay_test_covered"):
            holds = spec.get("pay_holds")
            if isinstance(holds, list) and holds:
                hold = holds.pop(0)
        else:
            take = spec.get("reserve_pay")
            if not callable(take):
                raise PayError(500, "Pay runs are not on the budget gateway.")
            reason, hold = take()
            if reason:
                detail = quota.cap_detail("pay", reason)
                raise PayError(429, detail["message"], cap=detail["cap"])
    run_id = db.create_run(
        spec["business_id"], spec["bill_id"], spec["wallet"],
        spec["max_runs"], spec["mode"] == "demo", int(spec.get("browser_cap") or 0),
    )
    if not run_id:
        if hold:
            db.release_counted(hold["day"], hold["wallet"], hold["kind"], hold["budget"], str(hold.get("ip") or ""))
        raise PayError(429, "A pay run is already going." if spec["mode"] == "demo" else "Betty's browser is busy.")
    bag = {"username": spec["username"], "password": spec["password"], "code": ""}
    control = Control()
    control.auto_confirm = bool(spec.get("auto_confirm"))
    control.spec = spec
    with _LOCK:
        _SECRETS[run_id] = bag
        _CONTROLS[run_id] = control
        _PUBLIC[run_id] = {
            "steps": [],
            "screenshot": "",
            "receipt": None,
            "review": None,
            "sample_code": SAMPLE_CODE if spec["mode"] == "demo" else "",
            "browser_mode": spec.get("browser_mode") or "server",
            "intent": str(spec.get("intent") or "pay"),
        }
    started = "check_payment" if checking else "pay_run_start"
    db.append_activity(spec["business_id"], spec["wallet"], started, run_id, "", "")
    _note_policy(spec, run_id)
    thread = threading.Thread(target=_drive, args=(db, run_id, spec), name="betty-pay", daemon=True)
    thread.start()
    return fetch(db, spec["business_id"], run_id)


def fetch(db, business_id: str, run_id: str) -> dict:
    row = db.get_run(business_id, run_id)
    if not row:
        raise PayError(404, "That pay run is not on this business.")
    with _LOCK:
        public = dict(_PUBLIC.get(run_id) or {})
        public["steps"] = list(public.get("steps") or [])
    return _view(row, public)


def submit_code(db, business_id: str, run_id: str, code: str) -> dict:
    with _LOCK:
        if (_PUBLIC.get(run_id) or {}).get("browser_mode") == "chrome":
            raise PayError(400, "Type the code in the Chrome tab. Betty does not take the code.")
    row = db.get_run(business_id, run_id)
    if not row or row["status"] != "needs_you":
        raise PayError(409, "This run is not waiting for a code.")
    cleaned = str(code or "").strip()
    if not re.fullmatch(r"\d{4,8}", cleaned):
        raise PayError(400, "Enter the code from the site.")
    with _LOCK:
        bag = _SECRETS.get(run_id)
        control = _CONTROLS.get(run_id)
        if bag is None or control is None:
            raise PayError(409, "This run is not waiting for a code.")
        if not _code_field(control.outline or {}):
            raise PayError(409, "This page isn't asking for a code.")
        bag["code"] = cleaned
        control.code_ready.set()
    return fetch(db, business_id, run_id)


def _page_was_read(review) -> bool:
    """Confirm needs the payee and the amount that were read from the page."""
    if not isinstance(review, dict):
        return False
    if not str(review.get("page_payee") or "").strip():
        return False
    raw = review.get("page_amount_cents")
    if raw is None or isinstance(raw, bool):
        return False
    try:
        int(raw)
    except (TypeError, ValueError):
        return False
    return True


def _claim(db, run_id: str, source: str, target: str, **fields) -> bool:
    """One conditional move. The real database matches the source status in SQL."""
    claim = getattr(db, "claim_run", None)
    if callable(claim):
        return bool(claim(run_id, source, target, **fields))
    row = getattr(db, "row", None)
    if not isinstance(row, dict) or str(row.get("id") or "") != str(run_id):
        return False
    if str(row.get("status") or "") != source:
        return False
    db.update_run(run_id, status=target, **fields)
    return str(row.get("status") or "") == target


def submit_confirm(db, business_id: str, run_id: str) -> dict:
    row = db.get_run(business_id, run_id)
    if not row or row["status"] != "confirm":
        raise PayError(409, "This run is not waiting for a confirmation.")
    with _LOCK:
        control = _CONTROLS.get(run_id)
        review = (_PUBLIC.get(run_id) or {}).get("review")
    if control is None:
        raise PayError(409, "This run is not waiting for a confirmation.")
    switching = isinstance(review, dict) and review.get("confirm") == "autopay"
    if not switching and not _page_was_read(review):
        raise PayError(400, "The page did not show the payee and the amount.")
    if not _claim(db, run_id, "confirm", "confirmed"):
        raise PayError(409, "This run is not waiting for a confirmation.")
    control.confirmed.set()
    return fetch(db, business_id, run_id)


def stop_result(reason: str, outline, clicking: bool = False) -> tuple[str, str]:
    """A lock or a drop ends the run. A vendor confirmation is never paid again in silence."""
    if clicking or _already_confirmed(outline):
        return (
            "needs_review",
            "Betty stopped: the vendor page already showed a confirmation. Check it before paying again.",
        )
    clean = " ".join(str(reason or "the screen locked").split())[:80] or "the screen locked"
    return "failed", f"Betty stopped: {clean}. Nothing was paid."


def _already_confirmed(outline) -> bool:
    if not isinstance(outline, dict):
        return False
    return bool(_confirmation(outline).get("conf_number"))


def _submit_landed(row: dict, spec: dict) -> bool:
    """A check is finished with no pay click. A pay is finished only after the click was sent."""
    submitted = int((row or {}).get("submitted") or 0)
    if str((spec or {}).get("intent") or "") == "check_payment":
        return submitted == 0
    return submitted == 1


def _click_on_the_way(control) -> bool:
    return bool(control and (control.clicking or int(control.submitted_now or 0)))


def stop_run(db, business_id: str, run_id: str, reason: str) -> dict:
    row = db.get_run(business_id, run_id)
    if not row:
        raise PayError(404, "That pay run is not on this business.")
    if row["status"] not in ACTIVE:
        return fetch(db, business_id, run_id)
    with _LOCK:
        control = _CONTROLS.get(run_id)
    clicking = _click_on_the_way(control)
    outline = control.outline if control else None
    submitted = int(row.get("submitted") or 0)
    if clicking and not submitted:
        db.update_run(run_id, submitted=1)
        submitted = 1
    if submitted or clicking:
        status, message = click_end("stop", submitted, clicking, reason, _control_change(control))
    else:
        status, message = stop_result(reason, outline, False)
    db.update_run(run_id, status=status, ended_at=now_iso(), last_message=_clip(message))
    if control:
        control.stop_status = status
        control.stop_message = message
        control.cancel.set()
        if control.drop_chrome:
            control.drop_chrome()
    else:
        db.append_activity(business_id, row["wallet"], "pay_run_end", f"{run_id}:{status}", "", "")
    return fetch(db, business_id, run_id)


def cancel(db, business_id: str, run_id: str) -> dict:
    row = db.get_run(business_id, run_id)
    if not row:
        raise PayError(404, "That pay run is not on this business.")
    if row["status"] not in ACTIVE:
        raise PayError(409, "That pay run has already finished.")
    with _LOCK:
        control = _CONTROLS.get(run_id)
    clicking = _click_on_the_way(control)
    submitted = int(row.get("submitted") or 0)
    if clicking and not submitted:
        db.update_run(run_id, submitted=1)
        submitted = 1
    pre_click = str(row.get("status") or "") in {"confirmed", "submitting"} and not submitted and not clicking
    if pre_click:
        status, message = "cancelled", "Cancelled. Nothing was paid."
    else:
        status, message = click_end("cancel", submitted, clicking, "", _control_change(control))
    db.update_run(run_id, status=status, ended_at=now_iso(), last_message=_clip(message))
    with _LOCK:
        control = _CONTROLS.get(run_id)
    if control:
        control.stop_status = status
        control.stop_message = message
        control.abort()
        if control.drop_chrome:
            control.drop_chrome()
    else:
        db.append_activity(business_id, row["wallet"], "pay_run_end", f"{run_id}:{status}", "", "")
    return fetch(db, business_id, run_id)


def _note_inflight(db) -> None:
    """A click on its way is a fact before a timeout or a restart decides the ending."""
    with _LOCK:
        ids = [run_id for run_id, control in _CONTROLS.items() if _click_on_the_way(control)]
    for run_id in ids:
        db.update_run(run_id, submitted=1)


def release_expired(db, seconds: int, now: str | None = None) -> list:
    """Free confirm and code waits. Closes the browser once the pay thread notices."""
    _note_inflight(db)
    rows = db.expire_waiting(int(seconds), now)
    _signal(rows)
    return rows


def clear_active(db, now: str | None = None) -> list:
    """End active runs through the expiry messages, then close any live browser."""
    _note_inflight(db)
    rows = db.clear_active(now)
    _signal(rows)
    return rows


def _signal(rows: list) -> None:
    for row in rows:
        with _LOCK:
            control = _CONTROLS.get(row["id"])
        if not control:
            continue
        control.stop_status = row["status"]
        control.stop_message = row["last_message"]
        control.abort()


def run_pay_test(db, spec: dict) -> dict:
    """Three sample runs. One company at a time, same as a pay run."""
    business_id = str(spec.get("business_id") or "")
    with _LOCK:
        if business_id in _PAY_TEST_BUSY:
            message = "A pay run is already going." if spec.get("mode") == "demo" else "Betty's browser is busy."
            raise PayError(429, message)
        _PAY_TEST_BUSY.add(business_id)
    try:
        return _finish_pay_test(db, spec)
    finally:
        with _LOCK:
            _PAY_TEST_BUSY.discard(business_id)


_PAY_TEST_STATUS = {
    "needs_review": "needs a person to look",
    "failed": "failed",
    "timed_out": "timed out",
    "cancelled": "was cancelled",
    "needs_you": "is waiting for a code",
    "confirm": "is waiting for a confirmation",
    "running": "was still going",
    "starting": "was still going",
    "interrupted": "was interrupted",
}


def _pay_test_limit(spec: dict) -> int:
    """The same limit the pay run already uses. Cutting it off earlier cancels a live run."""
    try:
        limit = int(spec.get("timeout") or 1800)
    except (TypeError, ValueError):
        limit = 1800
    return max(1, limit)


def _pay_test_reason(turn: int, status: str, detail: str) -> str:
    """Which run stopped, and the words already on that run."""
    where = _PAY_TEST_STATUS.get(status, "did not finish")
    note = " ".join(str(detail or "").split())
    lead = f"Run {turn} of {quota.PAY_TEST_RUNS} {where}."
    if note:
        return f"{lead} {note}"
    return lead


def _cover_pay_test(spec: dict) -> None:
    """Ask for every run before the first one. A refusal leaves the counters unchanged."""
    take = spec.get("reserve_pay_test")
    if not callable(take):
        return
    reason, holds = take()
    if reason:
        detail = quota.cap_detail("pay_test", reason)
        raise PayError(429, detail["message"], cap=detail["cap"])
    spec["pay_test_covered"] = True
    spec["pay_holds"] = list(holds or [])


def _release_holds(db, holds) -> None:
    if not isinstance(holds, list):
        return
    pending = list(holds)
    holds.clear()
    for hold in pending:
        if not isinstance(hold, dict) or not hold.get("kind"):
            continue
        db.release_counted(
            str(hold.get("day") or ""),
            str(hold.get("wallet") or ""),
            str(hold.get("kind") or ""),
            str(hold.get("budget") or ""),
            str(hold.get("ip") or ""),
        )


def _finish_pay_test(db, spec: dict) -> dict:
    """Three sample runs. Practice mode never unlocks a live model."""
    practice = spec["ai_mode"] != "live"
    practice_line = "Practice mode: this doesn't unlock real models" if practice else ""
    if not spec.get("browser_url") or not spec.get("sample_host"):
        return {"ok": True, "practice": practice, "passed": 0, "message": practice_line or "The sample biller is off."}
    try:
        sample_digest = terms_digest(
            _PAY_TEST_KEY, "Northpier Dairy Co-op", "ND-1042", spec.get("sample_origin") or "", "",
        )
        sealed = promise_text(seal_terms(1200, sample_digest))
    except ValueError:
        return {"ok": False, "practice": practice, "passed": 0, "message": practice_line or "Not tested for paying yet"}
    passed = 0
    stopped = ""
    limit = _pay_test_limit(spec)
    _cover_pay_test(spec)
    holds = spec.get("pay_holds")
    try:
        for turn in range(1, quota.PAY_TEST_RUNS + 1):
            forget_paid(spec.get("business_id"))
            bill_id = f"pay-test-{turn}"
            db.append_activity(spec["business_id"], spec["wallet"], "pay_test_approve", bill_id, "", "", "1", sealed)
            one = dict(spec)
            one["auto_confirm"] = True
            one["bill_id"] = bill_id
            one["rev"] = 1
            one["invoice_number"] = "ND-1042"
            one["amount_cents"] = 1200
            one["payee"] = "Northpier Dairy Co-op"
            one["terms_digest"] = sample_digest
            one["vendor_site"] = spec["sample_origin"]
            one["bill_status"] = "Approved, waiting for Betty"
            one["username"] = SAMPLE_USERNAME
            one["password"] = SAMPLE_PASSWORD
            one["critical_open"] = False
            try:
                started = launch(db, one)
            except PayError as exc:
                if exc.status == 429 and turn == 1:
                    raise
                stopped = _pay_test_reason(turn, "failed", exc.message)
                break
            row = _wait(db, one["business_id"], started["id"], limit)
            if row and row.get("status") in ACTIVE:
                try:
                    cancel(db, one["business_id"], started["id"])
                except PayError:
                    pass
                row = _wait(db, one["business_id"], started["id"], 5)
            status = str((row or {}).get("status") or "")
            if status == "paid":
                passed += 1
                continue
            stopped = _pay_test_reason(turn, status, (row or {}).get("last_message") or "")
            break
    finally:
        _release_holds(db, holds)
    runs = quota.PAY_TEST_RUNS
    if practice and passed == runs:
        return {"ok": True, "practice": True, "passed": runs, "message": practice_line}
    if practice:
        reason = stopped or "A run did not finish."
        return {"ok": True, "practice": True, "passed": passed, "message": f"{practice_line}. {reason}"}
    if passed == runs:
        return {"ok": True, "practice": False, "passed": runs, "message": f"{runs} of {runs} passed. This model can pay.", "model": spec.get("model") or ""}
    return {"ok": False, "practice": False, "passed": passed, "message": stopped or "A run did not finish."}


def _is_pay_test(bill_id: str) -> bool:
    """The practice pay test, including one id per sample run."""
    text = str(bill_id or "")
    return text == "pay-test" or text.startswith("pay-test-")


def _approval_action(bill_id: str) -> str:
    """The pay test is not a bill someone approved. Only that bill id may use it."""
    return "pay_test_approve" if _is_pay_test(bill_id) else "bill_approve"


def _rule_approval(wallet: str) -> bool:
    """A rule runs as the person named in the log. It is not a second approver."""
    return str(wallet or "").lower().startswith("approved by rule ")


def seal_terms(amount_cents, terms_digest_hex) -> dict:
    """The amount and the digest an approval promises. The pay words are not in it."""
    if isinstance(amount_cents, bool) or isinstance(amount_cents, float):
        raise ValueError("amount")
    try:
        cents = int(amount_cents)
    except (TypeError, ValueError):
        raise ValueError("amount")
    digest = str(terms_digest_hex or "").strip().lower()
    if cents < 0 or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("terms")
    return {"amount_cents": cents, "terms_digest": digest}


def promise_text(terms: dict) -> str:
    return json.dumps(terms, sort_keys=True, separators=(",", ":"))


def _promise_of(row) -> str:
    if isinstance(row, dict):
        return str(row.get("promise") or "")
    keys = row.keys() if hasattr(row, "keys") else ()
    if "promise" not in list(keys):
        return ""
    return str(row["promise"] or "")


def _removed_approver(db, business_id: str, wallet: str) -> bool:
    """A removed seat has no live approval. A wallet that is not on the team is left as stored."""
    listing = getattr(db, "members", None)
    if not callable(listing):
        return False
    wanted = str(wallet or "").lower()
    if not wanted:
        return False
    try:
        rows = list(listing(business_id))
    except Exception:
        return False
    removed = False
    active = False
    for row in rows:
        try:
            seat = str(row["wallet"] or "").lower()
            status = str(row["status"] or "")
        except Exception:
            continue
        if seat != wanted:
            continue
        if status == "removed":
            removed = True
        elif status == "active":
            active = True
    return removed and not active


def _rows_for(db, business_id: str, target: str, actions):
    """The approval and the pay-run start read one bill, not the whole log."""
    finder = getattr(db, "activity_for", None)
    if callable(finder):
        return finder(business_id, target, actions)
    wanted = set(actions)
    found = []
    for row in db.activity(business_id):
        if str(row["target"] or "") != str(target or "") or row["action"] not in wanted:
            continue
        found.append(row)
    return found


def current_promise(db, business_id: str, bill_id: str) -> str | None:
    """The sealed terms at the bill's current revision. None when an approval has no terms or the seals disagree.

    A log row cannot clear this. The revision comes from the saved bill.
    """
    action = _approval_action(str(bill_id or ""))
    saved = _record_rev(db, {"business_id": business_id}, str(bill_id or ""))
    texts = []
    for row in _rows_for(db, business_id, str(bill_id or ""), (action,)):
        if saved is not None and str(row["rev"] or "") != str(saved):
            continue
        text = _promise_of(row)
        if not text and _removed_approver(db, business_id, str(row["wallet"] or "")):
            continue
        texts.append(text)
    if not texts:
        return ""
    if any(not text for text in texts):
        return None
    first = texts[0]
    if any(text != first for text in texts):
        return None
    return first


def match_promise(db, spec: dict) -> None:
    """A pay run must be the approval. An approval that stored no terms does not match."""
    stored = current_promise(db, spec.get("business_id") or "", str(spec.get("bill_id") or ""))
    if stored == "":
        return
    try:
        fresh = promise_text(seal_terms(spec.get("amount_cents"), spec.get("terms_digest")))
    except ValueError:
        raise PayError(400, "This is not what was approved.")
    if stored is None or stored != fresh:
        raise PayError(400, "This is not what was approved.")


def _two_approvals(spec: dict) -> bool:
    """Pay-test stays one approval. A blank gate (-1) leaves the old one-approval rule."""
    if _is_pay_test(str(spec.get("bill_id") or "")):
        return False
    try:
        gate = int(spec.get("two_approval_cents", -1))
        cents = int(spec.get("amount_cents"))
    except (TypeError, ValueError):
        return False
    return gate >= 0 and cents > gate


def _bind_agent_bill(db, spec: dict) -> None:
    """The filed row is the amount, the vendor, and the revision. The browser cannot change them."""
    bill_id = str(spec.get("bill_id") or "")
    if not bill_id.startswith("ag-"):
        return
    row = db.agent_bill(spec.get("business_id") or "", bill_id)
    if not row:
        raise PayError(404, "That bill is not on this business.")
    spec["amount_cents"] = int(row.get("amount_cents") or 0)
    spec["vendor_id"] = str(row.get("vendor_id") or "")
    spec["invoice_number"] = str(row.get("invoice_number") or "")
    spec["bill_status"] = str(row.get("status") or "")
    if str(row.get("kind") or "") == "lcai":
        raise PayError(400, "This bill is paid in LCAI, not on a website.")
    flags = [part for part in str(row.get("flags") or "").split("|") if part]
    if "sample" in flags:
        import demopolicy
        if demopolicy.is_demo(spec.get("mode")):
            from demopractice import DEMO_NOTE
            raise PayError(400, DEMO_NOTE)
    if not int(row.get("payable") or 0) or spec["bill_status"] != "Approved, waiting for Betty":
        raise PayError(400, "This bill is not approved.")
    _bind_agent_payee(db, spec, row)
    spec["agent_bill"] = True
    spec["rev"] = 1


def _bind_agent_payee(db, spec: dict, row: dict) -> None:
    """The partner's saved name, and its saved login host when one exists, win over the request."""
    partner_id = str(row.get("partner_id") or "")
    if not partner_id:
        return
    getter = getattr(db, "agent_partner", None)
    if not callable(getter):
        return
    partner = getter(spec.get("business_id") or "", partner_id)
    if not partner:
        return
    stored_name = collapse(partner.get("vendor_name") or "")
    asked = collapse(spec.get("payee") or "")
    if asked and stored_name and asked != stored_name:
        raise PayError(400, "This bill is paid to the vendor on file.")
    if stored_name:
        spec["payee"] = stored_name
    login_id = str(partner.get("login_id") or "")
    if not login_id:
        return
    policy_get = getattr(db, "login_policy", None)
    if not callable(policy_get):
        return
    policy = policy_get(spec.get("business_id") or "", login_id)
    if not policy:
        return
    stored_host = page_host(str(policy.get("host") or ""))
    if not stored_host:
        return
    asked_host = page_host(str(spec.get("vendor_site") or ""))
    if asked_host and not same_site(asked_host, stored_host):
        raise PayError(400, "This bill is paid on the vendor's saved site.")
    if not asked_host:
        spec["vendor_site"] = "https://" + stored_host + "/"


def _record_rev(db, spec: dict, bill_id: str):
    """The saved bill's rev. None when this id was never stored (the pay test, older checks)."""
    if _is_pay_test(bill_id):
        return None
    getter = getattr(db, "record", None)
    if not callable(getter):
        return None
    try:
        row = getter(spec.get("business_id") or "", bill_id)
    except Exception:
        return None
    if not row:
        return None
    try:
        rev = int(row["rev"])
    except (TypeError, ValueError, KeyError):
        raise PayError(400, "This bill is not approved.")
    if rev < 1:
        raise PayError(400, "This bill is not approved.")
    return rev


def _counts_now(db, business_id: str, wallet: str) -> bool:
    """An approval counts only while that person is an Owner or Approver. A removed seat does not."""
    if not str(wallet or "").strip() or _rule_approval(wallet):
        return False
    listing = getattr(db, "members", None)
    if not callable(listing):
        return True
    try:
        rows = list(listing(business_id))
    except Exception:
        return True
    wanted = wallet.lower()
    found = False
    for row in rows:
        try:
            seat = str(row["wallet"] or "")
            status = str(row["status"] or "")
            role = str(row["role"] or "")
        except Exception:
            logging.getLogger("agentbetty.pay").exception("pay seat unreadable")
            continue
        if seat.lower() != wanted:
            continue
        found = True
        if status == "active" and role in {"owner", "approver"}:
            return True
    return not found


def _refuse_repeat_terms(db, spec: dict) -> None:
    """The same vendor, invoice, and amount are one payment, whatever the bill id."""
    finder = getattr(db, "payment_for_terms", None) if db is not None else None
    if not callable(finder):
        return
    key = paid_terms_key(spec.get("vendor_id"), spec.get("invoice_number"), spec.get("amount_cents"))
    if not key:
        return
    earlier = finder(str(spec.get("business_id") or ""), key)
    if not earlier:
        return
    earlier_id = str(earlier["bill_id"] or "")
    if not earlier_id or earlier_id == str(spec.get("bill_id") or ""):
        return
    named = str(spec.get("confirm_paid") or "")
    if spec.get("role") == "owner" and spec.get("pin_ok") and named == earlier_id:
        return
    raise PayError(
        409,
        f"Already paid on {earlier_id}. The owner confirms that payment with the PIN to pay it again.",
    )


def _approved(db, spec: dict) -> None:
    """The browser cannot invent an approval. A saved bill is approved only at its current rev."""
    bill_id = str(spec.get("bill_id") or "")
    saved = _record_rev(db, spec, bill_id)
    if saved is not None:
        rev = saved
    else:
        raw = spec.get("rev")
        if raw is None or raw == "":
            # No stored row and no internal rev. The approval log is the server's rev.
            rev = 1 if _is_pay_test(bill_id) else None
        else:
            try:
                rev = int(raw)
            except (TypeError, ValueError):
                raise PayError(400, "This bill is not approved.")
            if rev < 1:
                raise PayError(400, "This bill is not approved.")
    approvals = []
    last_write = 0
    action = _approval_action(bill_id)
    for row in _rows_for(db, spec["business_id"], bill_id, ("bill_add", "bill_edit", action)):
        row_id = int(row["id"])
        if row["action"] in {"bill_add", "bill_edit"} and row_id > last_write:
            last_write = row_id
        elif row["action"] == action and _promise_of(row):
            approvals.append((row_id, str(row["wallet"] or ""), str(row["rev"] or "")))
    if not approvals:
        raise PayError(400, "This bill is not approved.")
    latest_id, _wallet, latest_rev = max(approvals, key=lambda item: item[0])
    if rev is None:
        try:
            rev = int(latest_rev)
        except (TypeError, ValueError):
            raise PayError(400, "This bill is not approved.")
        if rev < 1:
            raise PayError(400, "This bill is not approved.")
    if saved is None and (latest_id < last_write or latest_rev != str(rev)):
        raise PayError(400, "This bill is not approved.")
    matched = [item for item in approvals if item[2] == str(rev) and item[0] > last_write]
    if not matched:
        raise PayError(400, "This bill is not approved.")
    if not _two_approvals(spec):
        return
    seen = set()
    for row_id, wallet, approved_rev in matched:
        if not _counts_now(db, spec.get("business_id") or "", wallet):
            continue
        seen.add(wallet.lower())
    if len(seen) < 2:
        raise PayError(400, "This bill needs a second approval.")


_BILL_RULES = {"duplicate", "vendor_changed", "amount_off", "paid_unconfirmed"}
_VENDOR_RULES = {"duplicate", "vendor_changed"}


def _payment_blocks(spec: dict) -> list:
    """Blocks come from alerts the server stored. Flags on the run body do not count."""
    hits = []
    for item in spec.get("server_alerts") or []:
        if isinstance(item, dict):
            hits.append(_public_alert(item))
    return hits


def _public_alert(item: dict) -> dict:
    name = " ".join(str(item.get("name") or item.get("rule") or "Alert").split())[:120]
    return {"id": str(item.get("id") or "")[:80], "rule": str(item.get("rule") or "")[:40], "name": name or "Alert"}


def _block_text(hits: list) -> str:
    name = str(hits[0].get("name") or "An open critical alert").rstrip(".")
    if name.lower().endswith("alert"):
        return name + ": check it first"
    return name + " alert: check it first"


def _login_is_locked(flags: dict) -> bool:
    """A saved login is locked until the owner marks it payable. Older specs still lock a bank."""
    if not isinstance(flags, dict):
        return False
    if "login_payable" in flags:
        return not bool(flags.get("login_payable"))
    return flags.get("login_kind") == "bank" and not flags.get("bank_pay_allowed")


def _bank_blocked(spec: dict) -> None:
    if _login_is_locked(spec):
        raise PayError(403, "This login is read-only. The owner can allow paying from it with the payment PIN.")


def _host_is_locked_bank(spec: dict, raw) -> bool:
    """A saved login follows the site, including a site the run opens later."""
    checker = spec.get("policy_for_host")
    if not callable(checker):
        return False
    try:
        flags = checker(raw) or {}
    except Exception:
        return False
    return _login_is_locked(flags)


def _refuse_locked_bank(spec: dict, raw) -> None:
    checker = spec.get("policy_for_host")
    if not callable(checker):
        return
    try:
        flags = checker(raw) or {}
    except Exception:
        return
    if not _login_is_locked(flags):
        return
    if "login_payable" in flags:
        spec["login_payable"] = False
    if flags.get("login_kind") == "bank" or "login_payable" not in flags:
        spec["login_kind"] = "bank"
        spec["bank_pay_allowed"] = False
    elif "login_kind" in flags:
        spec["login_kind"] = flags.get("login_kind") or ""
    _bank_blocked(spec)


def open_login_site(vendor_site: str, login_url: str) -> str:
    """Open the saved sign-in path when it is on the same host. A host-only login keeps the vendor page."""
    saved = str(login_url or "").strip()
    site = str(vendor_site or "").strip()
    if not saved or not page_host(saved):
        return site
    if page_host(site) and page_host(saved) != page_host(site):
        return site
    rest = saved.split("://", 1)[-1]
    slash = rest.find("/")
    path = rest[slash:] if slash >= 0 else ""
    if path in {"", "/"} and "?" not in rest:
        return site or saved
    return saved


def _first_open(spec: dict) -> str:
    return open_login_site(spec.get("vendor_site") or "", spec.get("login_url") or "")


def _chrome_ready(db, spec: dict) -> None:
    """A Chrome run keeps the login on the computer and needs a live paired browser."""
    if str(spec.get("username") or "").strip() or str(spec.get("password") or ""):
        raise PayError(400, "A Chrome run keeps the login on this computer.")
    device_id = str(spec.get("device_id") or "")
    row = db.extension_device(device_id) if device_id else None
    wallet = str(spec.get("wallet") or "").lower()
    if (
        not row
        or row.get("revoked")
        or float(row.get("expires") or 0) < time.time()
        or row.get("business_id") != spec.get("business_id")
        or str(row.get("wallet") or "") != wallet
    ):
        raise PayError(409, "Waiting for your Chrome.")
    hub = spec.get("extension_hub")
    if hub is None or not hub.online(device_id):
        raise PayError(409, "Waiting for your Chrome.")


def browser_token_ok(token: str) -> bool:
    from settingslist import BROWSER_TOKEN_MIN
    text = str(token or "").strip()
    return len(text) >= BROWSER_TOKEN_MIN and text != "local-browser-token"


def _browser_ready(spec: dict) -> None:
    if spec.get("browser_mode") == "chrome":
        return
    if not spec.get("browser_url") or not browser_token_ok(spec.get("browser_token")):
        raise PayError(400, "Set BROWSER_TOKEN before a pay run. The default token is refused.")


def _demo_pay_gate(spec: dict, host: str) -> None:
    """Demo pay runs ask the shared policy. The sample biller is still the only host."""
    import demopolicy
    blocked = demopolicy.demo_pay_block(spec.get("mode"), host, spec.get("sample_host"))
    if blocked:
        raise PayError(403, blocked)
    if demopolicy.is_demo(spec.get("mode")) and spec.get("browser_mode") != "chrome" and not _demo_sample_login(spec):
        raise PayError(403, "Demo mode can only use the sample login.")


def _succession_stop(db, spec: dict, host: str, checking: bool) -> None:
    """Ask the one payment rule after the older checks, so their answers stay first."""
    if db is None:
        return
    ask = getattr(type(db), "succession_pay", None)
    if not callable(ask):
        return
    sample_host = str(spec.get("sample_host") or "").strip().lower().rstrip(".")
    asked = str(host or "").strip().lower().rstrip(".")
    sample = bool(sample_host) and asked == sample_host
    bill_id = str(spec.get("bill_id") or "")
    if bill_id == "pay-test" or bill_id.startswith("pay-test-"):
        return
    sentence = db.succession_pay(
        str(spec.get("business_id") or ""), spec.get("mode"), sample_host, sample, checking,
    )
    if isinstance(sentence, str) and sentence:
        raise PayError(403, sentence)


def _check(db, spec: dict) -> None:
    if str(spec.get("intent") or "").startswith("autopay"):
        _check_autopay(db, spec)
        return
    _refuse_locked_bank(spec, spec.get("vendor_site") or "")
    _bank_blocked(spec)
    if spec["role"] not in {"owner", "approver"}:
        raise PayError(403, "Not allowed")
    _bind_agent_bill(db, spec)
    if spec.get("bill_known") is False:
        raise PayError(404, "That bill is not on this business.")
    blocks = _payment_blocks(spec)
    if blocks:
        raise PayError(403, _block_text(blocks), blocks)
    checking = spec.get("intent") == "check_payment"
    already = getattr(db, "paid_run_for_bill", None) if db is not None else None
    if not checking and callable(already) and already(str(spec.get("business_id") or ""), str(spec.get("bill_id") or "")):
        raise PayError(400, "This bill is already paid.")
    if not checking:
        _refuse_repeat_terms(db, spec)
    if not checking and spec.get("agent_bill") and spec.get("bill_status") != "Approved, waiting for Betty":
        raise PayError(400, "This bill is not approved.")
    try:
        cents = int(spec["amount_cents"])
    except (TypeError, ValueError):
        raise PayError(400, "This bill has no amount.")
    spec["amount_cents"] = cents
    if cents < 0 or cents > spec["limit_cents"]:
        raise PayError(403, "That bill is over the spending limit.")
    if spec.get("role") == "approver":
        try:
            cap = int(spec.get("approver_limit_cents", -1))
        except (TypeError, ValueError):
            cap = -1
        if cap >= 0 and cents > cap:
            raise PayError(403, "That bill is over your approval limit.")
    site = str(spec.get("vendor_site") or "").strip()
    host = _host_of(site)
    if not _site_allowed(site, host, spec):
        raise PayError(400, "This vendor has no site set.")
    spec["vendor_host"] = host
    _demo_pay_gate(spec, host)
    _browser_ready(spec)
    bill_id = str(spec.get("bill_id") or "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", bill_id):
        raise PayError(400, "That bill is not valid.")
    invoice = str(spec.get("invoice_number") or "").strip()
    payee = " ".join(str(spec.get("payee") or "").split())
    if not invoice or len(invoice) > 40 or not payee or len(payee) > 120:
        raise PayError(400, "This bill is missing a payee or an invoice number.")
    spec["invoice_number"] = invoice
    spec["payee"] = payee
    if not checking:
        match_promise(db, spec)
    if spec.get("browser_mode") == "chrome":
        _chrome_ready(db, spec)
    elif not str(spec.get("username") or "").strip() or not str(spec.get("password") or ""):
        raise PayError(400, "This bill has no saved login.")
    if not checking and db.blocking_interrupt(spec["business_id"], bill_id):
        raise PayError(409, MAYBE_PAID)
    if not checking:
        _approved(db, spec)
    if not checking:
        _succession_stop(db, spec, host, False)


def _check_autopay(db, spec: dict) -> None:
    """Setup and turn-off need the Owner. A check can be an Owner or an Approver. No bill approval."""
    _refuse_locked_bank(spec, spec.get("vendor_site") or "")
    _bank_blocked(spec)
    intent = str(spec.get("intent") or "")
    role = spec.get("role")
    if intent in {"autopay_on", "autopay_off"}:
        if role != "owner":
            raise PayError(403, "Owner only")
    elif role not in {"owner", "approver"}:
        raise PayError(403, "Not allowed")
    site = str(spec.get("vendor_site") or "").strip()
    host = _host_of(site)
    if not _site_allowed(site, host, spec):
        raise PayError(400, "This vendor has no site set.")
    spec["vendor_host"] = host
    _demo_pay_gate(spec, host)
    _browser_ready(spec)
    bill_id = str(spec.get("bill_id") or "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", bill_id):
        raise PayError(400, "That vendor is not valid.")
    if spec.get("browser_mode") == "chrome":
        _chrome_ready(db, spec)
    elif not str(spec.get("username") or "").strip() or not str(spec.get("password") or ""):
        raise PayError(400, "This vendor has no saved login.")
    _succession_stop(db, spec, host, intent == "autopay_check")


ASK_NOTE = "There is no code field on this page. Pick type, click, wait, done or fail."
STEP_CAP = 20
CARD_STOP = (
    "Needs review: this page asks for new card or bank details. "
    "Add the payment method on the site yourself, then try again."
)
_RULES = (
    "Return exactly one JSON object with action, ref, text, and why.\n"
    "type fills one field on this page. For a saved login use {\"secret\":\"username\"} or {\"secret\":\"password\"}. "
    "Never type a card, account, or routing number.\n"
    "click presses a button or link on this page. Copy ref from a ref in this outline. Never invent a ref.\n"
    "wait only while the page is loading.\n"
    "ask_user ONLY when the page asks for a code.\n"
    "done ONLY on the confirmation page.\n"
    "fail when the bill is not on this site.\n"
    "Example shape only: {\"action\":\"click\",\"ref\":\"<copy a ref from this outline>\",\"text\":\"\",\"why\":\"Open the invoice\"}"
)


def _stuck(outline: dict) -> str:
    title = " ".join(str((outline or {}).get("title") or "this page").split()) or "this page"
    return f"Betty got stuck on {title}. Nothing was paid."


_CODE_YES = re.compile(
    r"\b(code|otp|mfa|2fa|passcode|token|verification|one-time|security code sent)\b",
    re.I,
)
_CODE_NO = re.compile(
    r"\b(zip|postal|promo|discount|coupon|gift|area|country|routing|cvv|cvc|card security code)\b",
    re.I,
)
_LOGIN_BUTTON = re.compile(
    r"^(sign[\s-]?in|log[\s-]?in|sign[\s-]?on|continue|next|submit|verify)\b",
    re.I,
)


def _field_blob(field: dict) -> str:
    ref = str(field.get("ref") or "")
    ident = ref.split(":", 1)[1] if ":" in ref else ""
    return " ".join(
        str(field.get(key) or "")
        for key in ("name", "label", "autocomplete")
    ) + " " + ident


def _code_field(outline: dict) -> dict | None:
    for field in (outline or {}).get("fields") or []:
        blob = _field_blob(field)
        if _CODE_NO.search(blob):
            continue
        auto = str(field.get("autocomplete") or "").lower()
        if auto == "one-time-code" or _CODE_YES.search(blob):
            return field
    return None


def _login_fields(outline: dict) -> tuple[dict | None, dict | None]:
    user = None
    password = None
    for field in (outline or {}).get("fields") or []:
        kind = str(field.get("type") or "").lower()
        name = str(field.get("name") or "").lower()
        label = str(field.get("label") or "").lower()
        if kind == "password" and password is None:
            password = field
        elif user is None and (
            kind == "email"
            or name in {"username", "email", "user", "user_id", "login", "login_id"}
            or "user" in name or "email" in name or "login" in name
            or "user" in label or "email" in label
        ):
            user = field
    return user, password


def _login_button(outline: dict) -> dict | None:
    submit = None
    for button in (outline or {}).get("buttons") or []:
        text = str(button.get("text") or button.get("value") or "").strip()
        if _LOGIN_BUTTON.search(text):
            return button
        if str(button.get("type") or "").lower() == "submit" and submit is None:
            submit = button
    return submit


def _foreign_sign_in(outline: dict, spec: dict) -> str:
    host = str((outline or {}).get("host") or "").strip().lower()
    wanted = str((spec or {}).get("vendor_host") or "").strip().lower()
    if not host or not wanted or same_site(host, wanted):
        return ""
    extra = (spec or {}).get("sign_in_hosts") or []
    if any(same_site(host, str(item)) or host == str(item).strip().lower() for item in extra):
        return ""
    user, _password = _login_fields(outline)
    if not user and not _login_button(outline):
        return ""
    return f"Your turn: this site signs in on {host}. Add it to the vendor's sign-in hosts if you trust it."


def _on_vendor(outline: dict, spec: dict) -> bool:
    host = str((outline or {}).get("host") or "").strip().lower()
    wanted = str(spec.get("vendor_host") or "").strip().lower()
    if not host or not wanted:
        return False
    if host == wanted or same_site(host, wanted):
        return True
    extra = spec.get("sign_in_hosts") or []
    return any(same_site(host, str(item)) or host == str(item).strip().lower() for item in extra)


def _chrome_secret_role(outline: dict, ref: str) -> str:
    """The one login chooser. Chrome types that role, or it stops."""
    user, password = _login_fields(outline)
    if password and str(password.get("ref") or "") == str(ref or ""):
        return "password"
    if user and str(user.get("ref") or "") == str(ref or ""):
        return "username"
    return ""


def _ask_confirm(db, spec: dict, run_id: str, message: str) -> None:
    row = db.get_run(spec["business_id"], run_id) or {}
    db.update_run(run_id, status="confirm", last_message=message)
    if row.get("status") != "confirm" and hasattr(db, "bump_run"):
        db.bump_run(run_id, "approvals_asked")


def _act(browser, control: Control, spec: dict, action: str, ref: str, text: str) -> None:
    if control.cancel.is_set():
        raise BrowserError("Stopped.")
    send = action
    sent = text
    if spec.get("browser_mode") == "chrome" and action == "type":
        role = _chrome_secret_role(control.outline or {}, ref)
        if role:
            send = "type_secret"
            sent = role
            text = ""
        elif not str(text or "").strip():
            raise StepBlocked("secret_field")
    if action == "click":
        rule = click_rule(
            control.outline or {},
            spec,
            ref,
            confirmed_ref=str(control.pending_ref or ""),
            submitted=int(getattr(control, "submitted_now", 0) or 0),
            extra=control.extra_gates,
            mark=control.pay_mark,
        )
    else:
        rule = blocked(
            str(spec.get("intent") or "pay"),
            "type" if send == "type_secret" else action,
            ref,
            "" if send == "type_secret" or action == "type" else text,
            control.outline or {},
            spec,
        )
    if rule:
        raise StepBlocked(rule)
    if hasattr(browser, "set_decision"):
        browser.set_decision({"kind": "pass"})
    browser.act(control.session_id, send, ref, sent)


def _end_chrome(hub, device_id: str, run_id: str) -> None:
    """Tell the add-on to close and wipe before the run is dropped."""
    for op in ("close", "wipe"):
        try:
            hub.push(device_id, op, {"decision": {"kind": "pass"}}, run_id=run_id, ttl=30)
        except Exception:
            logging.getLogger("agentbetty.pay").debug("add-on close failed", exc_info=True)
    hub.drop_run(run_id)


def _arm_chrome(control: Control, spec: dict, run_id: str) -> None:
    if control is None:
        return
    hub = spec.get("extension_hub")
    if spec.get("browser_mode") != "chrome" or hub is None or not hasattr(hub, "drop_run"):
        return
    device_id = str(spec.get("device_id") or "")
    control.drop_chrome = lambda: _end_chrome(hub, device_id, run_id)


def _open_in_line(db, browser, spec: dict, run_id: str) -> str:
    def tell(place: int) -> None:
        db.update_run(run_id, last_message=f"You are {place} in line for a browser.")

    return open_in_line(
        browser,
        spec["vendor_host"],
        spec.get("sign_in_hosts"),
        tell=tell,
    )


def _open_browser(spec: dict, run_id: str):
    if spec.get("browser_mode") == "chrome":
        from chrome_browser import ChromeBrowser
        return ChromeBrowser(spec.get("extension_hub"), str(spec.get("device_id") or ""), spec, run_id)
    client = BrowserClient(spec["browser_url"], spec["browser_token"])
    client.company_id = str(spec.get("business_id") or "")
    client.seed_day = str(spec.get("seed_day") or "")
    return client


def _code_message(spec: dict) -> str:
    if spec.get("browser_mode") == "chrome":
        return "Type the code here"
    return "Enter the code the site just sent"


def _chrome_code(browser, control: Control, spec: dict) -> None:
    outline = control.outline or {}
    field = _code_field(outline) or {}
    browser.act(control.session_id, "wait_code", str(field.get("ref") or ""), "")
    button = _login_button(outline)
    if button:
        _act(browser, control, spec, "click", button["ref"], "")
    control.code_tried = True


def _goto(browser, control: Control, spec: dict, url: str) -> None:
    if _host_is_locked_bank(spec, url):
        raise StepBlocked("bank_readonly")
    rule = blocked(str(spec.get("intent") or "pay"), "goto", "", url, {}, spec)
    if rule:
        raise StepBlocked(rule)
    browser.goto(control.session_id, url)


MID_PAY = MAYBE_PAID
# A click with no proof. A page that was read (paid, done, needs review) is not in this set.
_UNPROVEN = frozenset({"cancelled", "timed_out", "expired", "failed"})


def _click_change(spec) -> str:
    """Which sentence fits the click. Only the words look at the intent."""
    intent = str((spec or {}).get("intent") or "")
    if intent in {"autopay_on", "autopay_off"}:
        return "autopay"
    return ""


def _control_change(control) -> str:
    spec = getattr(control, "spec", None) if control else None
    return _click_change(spec)


def _page_blank(outline) -> bool:
    """Nothing was read. A title, a line, a button, a field, or a cell is a page."""
    if not isinstance(outline, dict):
        return True
    if str(outline.get("title") or "").strip():
        return False
    for key in ("text", "buttons", "fields", "cells", "headings"):
        if outline.get(key):
            return False
    return True


def _hold_submitted(db, spec: dict, run_id: str, status: str, message: str) -> tuple[str, str]:
    """A sent click still matters when the page proved nothing.

    A result that was read stays as it is. Cancel, timeout, failure, and a
    restart do not. The words come from what was clicked.
    """
    text = str(message or "")
    if text.startswith("Scheduled for ") and text.endswith("Not paid yet."):
        return status, message
    if status not in _UNPROVEN:
        return status, message
    row = db.get_run(spec["business_id"], run_id) or {}
    with _LOCK:
        control = _CONTROLS.get(run_id)
    clicking = _click_on_the_way(control)
    submitted = int(row.get("submitted") or 0)
    if clicking and not submitted:
        db.update_run(run_id, submitted=1)
        submitted = 1
    if submitted or clicking:
        if status != "interrupted":
            db.append_activity(
                spec["business_id"], spec["wallet"], "pay_stopped", f"{run_id}:{status}"[:120], "", "",
            )
        return click_end("stop", submitted, clicking, "", _click_change(spec))
    return status, message


def _note_policy(spec: dict, run_id: str) -> None:
    """The server saw a policy excerpt on a run it accepted. The browser cannot post this."""
    if not str(spec.get("policy") or "").strip():
        return
    hook = spec.get("on_event")
    if not callable(hook):
        return
    try:
        hook("policy", str(spec.get("bill_id") or "")[:80], run_id)
    except Exception:
        return


def _note_betty(spec: dict, status: str, run_id: str) -> None:
    hook = spec.get("on_event")
    if not hook:
        return
    if status == "paid":
        kind = "paid"
    elif status == "needs_review":
        kind = "needs_review"
    elif status == "autopay":
        kind = "autopay"
    else:
        return
    try:
        hook(kind, str(spec.get("bill_id") or "")[:80], run_id)
    except Exception:
        return


YOUR_TURN = {
    "new_payment_method": "Your turn: review this page. Betty saw a request to add a payment method.",
    "different_account": "Your turn: review this page. Betty saw a different payment account.",
    "upsell": "Your turn: review this page. Betty saw an extra item or an enrollment box.",
}


def _blocked_stop(db, spec: dict, exc: StepBlocked, finish) -> None:
    host = str(spec.get("vendor_host") or "")[:80]
    db.append_activity(
        spec["business_id"], spec["wallet"], "step_blocked", f"{exc.rule}|{host}"[:120], "", "",
    )
    if exc.rule == "bank_readonly":
        finish("failed", "This login is read-only. The owner can allow paying from it with the payment PIN.")
        return
    message = str(getattr(exc, "message", "") or "") or YOUR_TURN.get(exc.rule)
    if message:
        finish("needs_review", message)
        return
    finish("failed", GUARD_STOP)


def _drop_browser(db, run_id: str, spec: dict, message: str, finish) -> None:
    row = db.get_run(spec["business_id"], run_id) or {}
    if int(row.get("submitted") or 0):
        finish("interrupted", MID_PAY)
        return
    finish("failed", message)


def _cancelled(run_id: str) -> tuple[str, str] | None:
    """A stop that lands while the receipt page is loading must not be marked paid."""
    with _LOCK:
        control = _CONTROLS.get(run_id)
    if not control or not control.cancel.is_set():
        return None
    return (control.stop_status or "failed", control.stop_message or MID_PAY)


def _stop_pair(control: Control) -> tuple[str, str]:
    return (control.stop_status or "cancelled", control.stop_message or "Cancelled.")


def _sweep_wait(db, spec: dict) -> None:
    seconds = int(spec.get("confirm_wait") or 300)
    if seconds > 0 and hasattr(db, "expire_waiting"):
        release_expired(db, seconds)


def _begin_confirm(db, run_id: str, spec: dict, browser, control: Control, outline: dict, ref: str, message: str, gate: dict | None = None) -> None:
    """Stop for the one Confirm. The browser has not clicked the pay button yet."""
    review = _review(outline, spec, gate)
    if str(spec.get("intent") or "") in {"autopay_on", "autopay_off"}:
        review["confirm"] = "autopay"
    shot = ""
    try:
        shot = base64.b64encode(browser.screenshot(control.session_id)).decode()
    except BrowserError:
        if spec.get("browser_mode") != "chrome":
            raise
        review["note"] = CHROME_SHOT_NOTE
    if spec.get("browser_mode") == "chrome" and not str(shot).startswith("iVBOR"):
        shot = ""
        review["note"] = CHROME_SHOT_NOTE
    with _LOCK:
        public = _PUBLIC.setdefault(run_id, {})
        public["review"] = review
        if shot:
            public["screenshot"] = shot
    control.pending_ref = ref
    control.review_facts = {
        "page_amount_cents": review.get("page_amount_cents"),
        "page_payee": review.get("page_payee") or "",
        "page_amounts": list(review.get("page_amounts") or []),
    }
    if control.auto_confirm:
        if _pay_click(db, run_id, spec, browser, control):
            db.update_run(run_id, status="running", last_message="Sending the payment…")
        return
    _ask_confirm(db, spec, run_id, message)


def _same_review(remembered: dict, gate: dict) -> bool:
    if not remembered:
        return True
    return (
        remembered.get("page_amount_cents") == gate.get("page_amount_cents")
        and (remembered.get("page_payee") or "") == (gate.get("page_payee") or "")
        and list(remembered.get("page_amounts") or []) == list(gate.get("page_amounts") or [])
    )


def _gate_body(control: Control, row: dict | None) -> dict:
    body = {
        "submitted": int((row or {}).get("submitted") or 0) or int(control.submitted_now or 0),
        "extra": control.extra_gates,
        "confirmed_ref": str(control.pending_ref or ""),
    }
    if control.pay_mark:
        body.update(control.pay_mark)
    return body


def _click_source(status: str, auto: bool) -> str:
    if status == "confirmed":
        return "confirmed"
    if auto and status == "running":
        return "running"
    return ""


def _same_page_wait(browser, control: Control, spec: dict) -> bool:
    """True when the page never changes within the step timeout."""
    try:
        window = float(spec.get("step_timeout") if spec.get("step_timeout") is not None else 15)
    except (TypeError, ValueError):
        window = 15.0
    if window < 0:
        window = 0.0
    started = time.monotonic()
    while time.monotonic() - started < window:
        if control.cancel.is_set():
            return True
        time.sleep(0.05 if window < 1 else 0.2)
        try:
            outline = browser.outline(control.session_id)
        except BrowserError:
            return True
        control.outline = outline
        if control.pay_mark and not same_fingerprint(outline, control.pay_mark):
            return False
    return True


def _pay_click(db, run_id: str, spec: dict, browser, control: Control, message: str = "Sending the payment…") -> bool:
    """Re-read, then claim the click. A lost claim sends nothing."""
    if control.cancel.is_set():
        return False
    outline = browser.outline(control.session_id)
    control.outline = outline
    if control.cancel.is_set():
        return False
    fresh = db.get_run(spec.get("business_id") or "", run_id) or {}
    source = _click_source(str(fresh.get("status") or ""), bool(control.auto_confirm))
    if not source:
        return False
    gate = pay_gate(
        outline, spec, control.pending_ref,
        {"submitted": 0, "extra": control.extra_gates},
    )
    if gate.get("kind") != "confirm" or not _same_review(control.review_facts, gate):
        raise PageChanged(gate.get("message") or "Needs review: the page changed before the payment.")
    if control.cancel.is_set():
        return False
    if not _claim(db, run_id, source, "submitting"):
        return False
    if control.cancel.is_set():
        return False
    control.submitted_now = 0
    if hasattr(browser, "sent"):
        browser.sent = False
    records = str(spec.get("intent") or "") != "check_payment"
    control.clicking = records
    sent = False
    try:
        _act(browser, control, spec, "click", control.pending_ref, "")
        sent = True
    except BrowserError:
        sent = bool(getattr(browser, "sent", False))
        if records and sent:
            control.submitted_now = 1
            control.pay_mark = page_fingerprint(outline)
            if not _claim(db, run_id, "submitting", "submitted", submitted=1, last_message=message):
                db.update_run(run_id, submitted=1, last_message=message)
        elif not control.cancel.is_set():
            control.clicking = False
        raise
    if not records:
        control.clicking = False
        try:
            db.update_run(run_id, status="running", last_message=message)
        except ValueError:
            return True
        return True
    control.submitted_now = 1
    control.pay_mark = page_fingerprint(outline)
    if not _claim(db, run_id, "submitting", "submitted", submitted=1, last_message=message):
        db.update_run(run_id, submitted=1, last_message=message)
    if control.cancel.is_set():
        return sent
    try:
        db.update_run(run_id, status="running", last_message=message)
    except ValueError:
        return True
    return True


def _may_type_login(outline: dict, spec: dict) -> bool:
    """Type a saved login only on its stored host or a pinned host. A run with no saved login stays on the vendor site."""
    if not _on_vendor(outline, spec):
        return False
    login_host = str((spec or {}).get("login_host") or "").strip()
    login_id = str((spec or {}).get("login_id") or "").strip()
    if not login_host and not login_id:
        return True
    return credential_host(
        str((outline or {}).get("host") or ""),
        login_host,
        (spec or {}).get("sign_in_hosts") or [],
    )


def _app_page(db, run_id: str, spec: dict, control: Control, outline: dict, act) -> bool:
    """Sign in, or ask for a code, without a model call. True means the loop should look again."""
    if not _may_type_login(outline, spec):
        return False
    chrome = spec.get("browser_mode") == "chrome"
    if not chrome and (not str(spec.get("username") or "").strip() or not str(spec.get("password") or "")):
        return False
    key = (str(outline.get("host") or ""), str(outline.get("title") or ""))
    user, password = _login_fields(outline)
    if user and not password and key not in control.named_pages:
        act("type", user.get("ref") or "", spec["username"])
        button = _login_button(outline)
        if button:
            act("click", button.get("ref") or "", "")
        control.named_pages.add(key)
        _step(db, run_id, spec, "running", "Signing in…")
        return True
    if user and password and key not in control.signed_pages:
        act("type", user.get("ref") or "", spec["username"])
        act("type", password.get("ref") or "", spec["password"])
        button = _login_button(outline)
        if button:
            act("click", button.get("ref") or "", "")
        control.signed_pages.add(key)
        _step(db, run_id, spec, "running", "Signing in…")
        return True
    if password and not user and key not in control.signed_pages:
        act("type", password.get("ref") or "", spec["password"])
        button = _login_button(outline)
        if button:
            act("click", button.get("ref") or "", "")
        control.signed_pages.add(key)
        _step(db, run_id, spec, "running", "Signing in…")
        return True
    if _code_field(outline):
        if control.code_tried:
            control.code_tried = False
            control.code_fails += 1
        if control.code_fails >= 2:
            control.stop_status = "needs_review"
            control.stop_message = "That code didn't work."
            return False
        row = db.get_run(spec["business_id"], run_id) or {}
        if row.get("status") != "needs_you":
            message = "That code didn't work." if control.code_fails else _code_message(spec)
            db.update_run(run_id, status="needs_you", last_message=message)
            _remember(run_id, message)
            try:
                (spec.get("push") or (lambda: None))()
            except Exception:
                logging.getLogger("agentbetty.pay").debug("pay notice failed", exc_info=True)
        return True
    return False


def _finish_model(db, run_id: str, spec: dict, control, row: dict, action: dict, finish) -> None:
    """One ending for a model step that failed. Pay and autopay share it."""
    _keep_cause(db, run_id, action)
    why = _safe(action.get("why"), _bag(run_id))
    status, message = job_end(
        int((row or {}).get("submitted") or 0),
        _click_on_the_way(control),
        action.get("reached", True),
        why,
    )
    finish(status, message)


def _keep_cause(db, run_id: str, action: dict) -> None:
    """The status number, model, and job id of a failed try. No reply text and no key."""
    if "status" not in (action or {}):
        return
    model = str((action or {}).get("model") or "").strip()
    job_id = str((action or {}).get("job_id") or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,80}", model):
        model = ""
    if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,80}", job_id):
        job_id = ""
    code = int((action or {}).get("status") or 0)
    db.update_run(run_id, fail_status=code, fail_model=model, fail_job=job_id)
    with _LOCK:
        public = _PUBLIC.setdefault(run_id, {})
        public["fail_status"] = code
        public["fail_model"] = model
        public["fail_job"] = job_id


def _count_model(db, run_id: str, spec: dict, action: dict) -> None:
    _note_job(run_id, action)
    row = db.get_run(spec["business_id"], run_id) or {}
    jobs = int(row.get("ai_jobs") or 0) + 1
    steps = int(row.get("step_count") or 0) + 1
    why = _safe(action.get("why"), _bag(run_id))
    _remember(run_id, why)
    db.update_run(run_id, step_count=steps, ai_jobs=jobs, last_message=why, status="running")


def _count_known(db, run_id: str, spec: dict, action: dict) -> None:
    """A control already on the page is a step. It is not a model job."""
    row = db.get_run(spec["business_id"], run_id) or {}
    steps = int(row.get("step_count") or 0) + 1
    why = _safe(action.get("why"), _bag(run_id))
    _remember(run_id, why)
    db.update_run(run_id, step_count=steps, last_message=why, status="running")


def autopay_navigation(spec: dict, outline: dict, model):
    """Use the control already on the page. Ask the model only when it is missing.

    A check reads the charge page. It must not stop on an open-bills list.
    """
    known = next_action(outline or {}, {"intent": str((spec or {}).get("intent") or "")})
    if str(known.get("action") or "") != "wait":
        return known
    return model()


def _take_ask(db, run_id: str, spec: dict, control: Control, outline: dict, build_messages, finish) -> dict | str:
    """An ask_user is a code request only. Returns wait, stop, or a replacement action."""
    control.ask_count += 1
    if not _code_field(outline):
        if control.ask_count >= 2:
            finish("needs_review", _stuck(outline))
            return "stop"
        action = decide(spec["client_factory"](), build_messages(ASK_NOTE))
        if control.cancel.is_set():
            finish(*_stop_pair(control))
            return "stop"
        _count_model(db, run_id, spec, action)
        if action.get("action") == "ask_user":
            control.ask_count += 1
            finish("needs_review", _stuck(outline))
            return "stop"
        return action
    if control.ask_count > 2:
        finish("needs_review", _stuck(outline))
        return "stop"
    message = _code_message(spec)
    db.update_run(run_id, status="needs_you", last_message=message)
    _remember(run_id, message)
    try:
        (spec.get("push") or (lambda: None))()
    except Exception:
        logging.getLogger("agentbetty.pay").debug("pay notice failed", exc_info=True)
    return "wait"


def _remember_gate(db, run_id: str, gate: dict) -> None:
    key = str((gate or {}).get("offer_check") or "").strip()
    if key:
        db.update_run(run_id, offer_check=key[:80])


def grant_site_check(run_id: str, key: str) -> None:
    """The live run uses the box the Owner just accepted."""
    with _LOCK:
        control = _CONTROLS.get(run_id)
    spec = getattr(control, "spec", None) if control else None
    if not isinstance(spec, dict):
        return
    held = [str(item) for item in (spec.get("site_checks") or []) if str(item)]
    if key not in held:
        held.append(key)
    spec["site_checks"] = held


def accept_check(db, business_id: str, run_id: str, vendor_id: str) -> dict:
    row = db.get_run(business_id, run_id)
    if not row:
        raise PayError(404, "That pay run is not on this business.")
    key = str(row.get("offer_check") or "").strip()
    if not key:
        raise PayError(400, "There is no box to accept.")
    vendor = str(vendor_id or "").strip()
    if not vendor:
        raise PayError(400, "That bill has no vendor.")
    db.add_site_check(business_id, vendor, key)
    grant_site_check(run_id, key)
    db.update_run(run_id, offer_check="")
    return fetch(db, business_id, run_id)


def _seal_paid(db, spec, run_id: str, receipt: dict) -> dict:
    """Store the receipt this run already has, and hand the same hash to the desk."""
    import anchor
    if not hasattr(db, "note_paid_receipt"):
        return receipt
    note = anchor.payment_note(spec.get("mode"), spec.get("ai_mode"))
    job = str((receipt or {}).get("job_id") or spec.get("job_id") or "practice")
    sealed = anchor.seal_from_payment(
        str(spec.get("bill_id") or (receipt or {}).get("bill_id") or ""),
        receipt,
        job,
        note,
    )
    if not sealed:
        return receipt
    try:
        db.note_paid_receipt(
            spec.get("business_id") or "",
            str(spec.get("bill_id") or (receipt or {}).get("bill_id") or ""),
            str(spec.get("wallet") or ""),
            run_id,
            sealed["inner"],
        )
    except Exception:
        return receipt
    return {**receipt, **sealed["public"]}


def _store_end(db, business_id: str, run_id: str, status: str, message: str) -> str:
    """Save the ending. A refused move must not leave the run, the browser, or the seat."""
    message = _clip(message)
    try:
        db.update_run(run_id, status=status, ended_at=now_iso(), last_message=message)
        return status
    except ValueError:
        row = db.get_run(business_id, run_id) or {}
        if row.get("status") not in ACTIVE:
            return str(row.get("status") or status)
        try:
            held = _clip(MAYBE_PAID)
            db.update_run(run_id, status="interrupted", ended_at=now_iso(), last_message=held)
            return "interrupted"
        except ValueError:
            fresh = db.get_run(business_id, run_id) or {}
            return str(fresh.get("status") or status)


def _drive(db, run_id: str, spec: dict) -> None:
    if str(spec.get("intent") or "").startswith("autopay"):
        _drive_autopay(db, run_id, spec)
        return
    control = _CONTROLS.get(run_id)
    if control is not None:
        control.spec = spec
    browser = _open_browser(spec, run_id)
    _arm_chrome(control, spec, run_id)
    ended = {"done": False}
    deadline = time.time() + max(1, int(spec.get("timeout") or 1800))
    waits = {"n": 0}

    def finish(status: str, message: str, receipt: dict | None = None) -> None:
        if ended["done"]:
            return
        ended["done"] = True
        original = status
        status, message = _hold_submitted(db, spec, run_id, status, message)
        if status == "paid" and receipt:
            receipt = _seal_paid(db, spec, run_id, receipt)
        if receipt:
            with _LOCK:
                public = _PUBLIC.setdefault(run_id, {})
                public["receipt"] = receipt
        status = _store_end(db, spec["business_id"], run_id, status, message)
        db.append_activity(spec["business_id"], spec["wallet"], "pay_run_end", f"{run_id}:{status}", "", "")
        if status == "paid" and receipt:
            try:
                import agents_a2a
                agents_a2a.on_browser_paid(db, spec, receipt)
            except Exception:
                logging.getLogger("agentbetty.pay").exception("paid notice failed")
        _note_betty(spec, original, run_id)

    token = None
    try:
        token = runabort.use(control)
        if control.cancel.is_set():
            finish(*_stop_pair(control))
            return
        _step(db, run_id, spec, "running", "Waking Betty up…")
        browser.wake()
        _step(db, run_id, spec, "running", "Starting the browser…")
        control.session_id = _open_in_line(db, browser, spec, run_id)
        _goto(browser, control, spec, _first_open(spec))
        while not ended["done"]:
            if time.time() > deadline:
                if _already_confirmed(control.outline):
                    finish(
                        "needs_review",
                        "Betty stopped: the vendor page already showed a confirmation. Check it before paying again.",
                    )
                else:
                    finish("timed_out", "The pay run timed out.")
                break
            if control.cancel.is_set():
                finish(*_stop_pair(control))
                break
            row = db.get_run(spec["business_id"], run_id) or {}
            if row.get("status") in {"needs_you", "confirm", "confirmed"}:
                _sweep_wait(db, spec)
                if control.cancel.is_set():
                    finish(*_stop_pair(control))
                    break
                row = db.get_run(spec["business_id"], run_id) or {}
            if row.get("status") and row.get("status") not in ACTIVE:
                finish(control.stop_status or row.get("status"), control.stop_message or row.get("last_message") or "Cancelled.")
                break
            if row and row["status"] == "needs_you":
                if spec.get("browser_mode") == "chrome":
                    _chrome_code(browser, control, spec)
                    db.update_run(run_id, status="running", last_message="The code was entered in the tab.")
                    continue
                if not control.code_ready.wait(0.2):
                    continue
                _type_code(browser, control, run_id, spec)
                db.update_run(run_id, status="running", last_message="Sending the code…")
                continue
            if row and row["status"] == "confirm":
                if not control.confirmed.wait(0.2):
                    continue
                continue
            if row and row["status"] == "confirmed":
                clicked = _pay_click(db, run_id, spec, browser, control)
                if control.cancel.is_set():
                    finish(*_stop_pair(control))
                    break
                if not clicked:
                    fresh = db.get_run(spec["business_id"], run_id) or {}
                    finish(
                        str(fresh.get("status") or "expired"),
                        str(fresh.get("last_message") or "Expired. Nothing was paid."),
                    )
                    break
                control.confirmed.clear()
                continue
            outline = browser.outline(control.session_id)
            control.outline = outline
            stopped = _cancelled(run_id)
            if stopped:
                finish(*stopped)
                break
            if str(spec.get("intent") or "pay") == "pay":
                foreign = _foreign_sign_in(outline, spec)
                if foreign:
                    finish("needs_review", foreign)
                    break
            if page_secret(outline):
                finish("needs_review", CARD_STOP)
                break
            paid_row = db.get_run(spec["business_id"], run_id) or {}
            control.submitted_now = int(paid_row.get("submitted") or 0)
            if _submit_landed(paid_row, spec) and _already_confirmed(outline):
                _finish_from_page(db, run_id, spec, outline, browser, finish)
                break
            if _app_page(
                db, run_id, spec, control, outline,
                lambda action, ref, text: _act(browser, control, spec, action, ref, text),
            ):
                continue
            if control.stop_message == "That code didn't work.":
                finish("needs_review", control.stop_message)
                break
            fresh = db.get_run(spec["business_id"], run_id) or {}
            if int(fresh.get("step_count") or 0) >= STEP_CAP:
                finish("needs_review", _stuck(outline))
                break
            tell = _check_messages if spec.get("intent") == "check_payment" else _messages
            action = decide(spec["client_factory"](), tell(spec, outline))
            if control.cancel.is_set():
                finish(*_stop_pair(control))
                break
            _count_model(db, run_id, spec, action)
            kind = action.get("action")
            if kind == "ask_user":
                taken = _take_ask(
                    db, run_id, spec, control, outline,
                    lambda note, tell=tell, outline=outline: tell(spec, outline, note), finish,
                )
                if taken == "stop":
                    break
                if taken == "wait":
                    continue
                if control.cancel.is_set():
                    finish(*_stop_pair(control))
                    break
                action = taken
                kind = action.get("action")
            if kind == "fail":
                if control.cancel.is_set():
                    finish(*_stop_pair(control))
                    break
                # The model stopped. That is not a result read from the page.
                fresh_fail = db.get_run(spec["business_id"], run_id) or {}
                _finish_model(db, run_id, spec, control, fresh_fail, action, finish)
                break
            if kind == "done":
                fresh_done = db.get_run(spec["business_id"], run_id) or {}
                if not _submit_landed(fresh_done, spec):
                    finish("needs_review", DID_NOT_PRESS)
                    break
                _finish_from_page(db, run_id, spec, outline, browser, finish)
                break
            if kind == "wait":
                waits["n"] += 1
                if waits["n"] > 2:
                    finish("needs_review", "The page did not move.")
                    break
                time.sleep(0.2)
                continue
            waits["n"] = 0
            if kind == "click" and str(spec.get("intent") or "pay") in {"pay", "check_payment"}:
                fresh_gate = db.get_run(spec["business_id"], run_id) or {}
                gate = pay_gate(outline, spec, action.get("ref") or "", _gate_body(control, fresh_gate))
                if gate["kind"] == "stop" and gate.get("rule") == "same_page":
                    if _same_page_wait(browser, control, spec) or control.cancel.is_set():
                        if control.cancel.is_set():
                            finish(*_stop_pair(control))
                        else:
                            finish("needs_review", gate.get("message") or CHECK_SITE)
                        break
                    continue
                if gate["kind"] == "stop":
                    _remember_gate(db, run_id, gate)
                    finish("needs_review", gate["message"])
                    break
                if gate.get("gated"):
                    control.extra_gates += 1
                if gate["kind"] == "confirm":
                    _begin_confirm(
                        db, run_id, spec, browser, control, outline,
                        action.get("ref") or "", gate["message"], gate,
                    )
                    continue
            if control.cancel.is_set():
                finish(*_stop_pair(control))
                break
            text = _resolve(action.get("text"), run_id)
            if str(spec.get("intent") or "pay") == "pay":
                fresh_step = db.get_run(spec["business_id"], run_id) or {}
                saved = pay_recovery_ref(
                    kind, action.get("ref") or "", text, outline, spec,
                    int(fresh_step.get("submitted") or 0),
                )
                if saved:
                    recovered = decision(
                        outline, spec, saved,
                        int(fresh_step.get("submitted") or 0),
                        control.extra_gates,
                    )
                    if recovered.get("kind") == "confirm":
                        _begin_confirm(
                            db, run_id, spec, browser, control, outline,
                            saved, recovered["message"],
                        )
                        continue
            _act(browser, control, spec, kind, action.get("ref") or "", text)
    except PageChanged as exc:
        finish("needs_review", str(exc) or "Needs review: the page changed before the payment.")
    except StepBlocked as exc:
        _blocked_stop(db, spec, exc, finish)
    except BrowserError as exc:
        if control.cancel.is_set():
            finish(*_stop_pair(control))
        else:
            _drop_browser(db, run_id, spec, exc.message, finish)
    except Exception:
        if control.cancel.is_set():
            finish(*_stop_pair(control))
        else:
            _drop_browser(db, run_id, spec, "The pay run stopped.", finish)
    finally:
        runabort.done(token)
        if control and control.session_id:
            browser.close(control.session_id)
            control.session_id = ""
        _wipe(run_id)
        if not ended["done"]:
            finish("failed", "The pay run stopped.")
        _forget_later(run_id)


def _finish_from_page(db, run_id, spec, outline, browser, finish) -> None:
    row = {}
    if db is not None:
        row = db.get_run(spec["business_id"], run_id) or {}
    stopped = _cancelled(run_id)
    if not _submit_landed(row, spec):
        if stopped:
            finish(*stopped)
            return
        finish("needs_review", DID_NOT_PRESS)
        return
    if stopped:
        finish("needs_review", MAYBE_PAID)
        return
    if _page_blank(outline):
        finish("failed", "The page showed nothing after the payment.")
        return
    found = _confirmation(outline)
    checked = mark_paid_check(
        {
            "amount_cents": spec["amount_cents"],
            "vendor_site": spec["vendor_site"],
            "today": spec.get("today") or "",
            "zone": spec.get("zone") or "",
        },
        found,
    )
    if checked["status"] == "scheduled":
        finish("scheduled", " ".join(checked["reasons"]))
        return
    if checked["status"] != "Paid":
        finish("needs_review", " ".join(checked["reasons"]) or "The confirmation did not match the bill.")
        return
    shot = ""
    try:
        with _LOCK:
            control = _CONTROLS.get(run_id)
        sid = control.session_id if control else ""
        if sid:
            shot = base64.b64encode(browser.screenshot(sid)).decode()
    except Exception:
        shot = ""
    if spec.get("browser_mode") == "chrome" and not str(shot).startswith("iVBOR"):
        shot = CHROME_SHOT_NONE
    stopped = _cancelled(run_id)
    if stopped:
        finish("needs_review", MAYBE_PAID)
        return
    paid_row = {
        "bill_id": spec.get("bill_id") or "",
        "vendor_id": spec.get("vendor_id") or "",
        "invoice_number": spec.get("invoice_number") or "",
        "amount_cents": spec.get("amount_cents"),
        "conf_number": found["conf_number"],
        "paid_date": checked["paid_date"],
        "page_host": found.get("page_host") or "",
        "terms_key": paid_terms_key(
            spec.get("vendor_id"), spec.get("invoice_number"), spec.get("amount_cents"),
        ),
    }
    if hasattr(db, "settle_matches"):
        db.settle_matches(spec["business_id"], spec["wallet"], run_id, [paid_row])
    else:
        db.note_paid(spec["business_id"], spec["wallet"], spec["bill_id"])
    receipt = {
        "conf_number": found["conf_number"],
        "paid_date": checked["paid_date"],
        "amount_cents": spec["amount_cents"],
        "page_host": found["page_host"],
        "screenshot": shot,
    }
    finish("paid", "Paid.", receipt)


def _type_code(browser: BrowserClient, control: Control, run_id: str, spec: dict) -> None:
    outline = control.outline or {}
    field = _code_field(outline) or {}
    ref = str(field.get("ref") or "")
    code = _bag(run_id).get("code") or ""
    if ref and code:
        _act(browser, control, spec, "type", ref, code)
    with _LOCK:
        bag = _SECRETS.get(run_id)
        if bag is not None:
            bag["code"] = ""
    button = _login_button(outline)
    if button:
        _act(browser, control, spec, "click", button["ref"], "")
    control.code_tried = True
    control.code_ready.clear()


def _drive_autopay(db, run_id: str, spec: dict) -> None:
    """Same browser rules as a pay run. The model only navigates. Matching is judge_check."""
    control = _CONTROLS.get(run_id)
    if control is not None:
        control.spec = spec
    browser = _open_browser(spec, run_id)
    _arm_chrome(control, spec, run_id)
    ended = {"done": False}
    deadline = time.time() + max(1, int(spec.get("timeout") or 1800))
    waits = {"n": 0}

    def finish(status: str, message: str) -> None:
        if ended["done"]:
            return
        ended["done"] = True
        status, message = _hold_submitted(db, spec, run_id, status, message)
        status = _store_end(db, spec["business_id"], run_id, status, message)
        db.append_activity(spec["business_id"], spec["wallet"], "pay_run_end", f"{run_id}:{status}", "", "")
        if str(spec.get("intent") or "").startswith("autopay"):
            _note_betty(spec, "autopay" if status in {"done", "needs_review"} else "", run_id)

    token = None
    try:
        token = runabort.use(control)
        if control.cancel.is_set():
            finish(*_stop_pair(control))
            return
        _step(db, run_id, spec, "running", "Waking Betty up…")
        browser.wake()
        _step(db, run_id, spec, "running", "Starting the browser…")
        control.session_id = _open_in_line(db, browser, spec, run_id)
        _goto(browser, control, spec, _first_open(spec))
        while not ended["done"]:
            if time.time() > deadline:
                finish("timed_out", "The pay run timed out.")
                break
            if control.cancel.is_set():
                finish(*_stop_pair(control))
                break
            row = db.get_run(spec["business_id"], run_id) or {}
            if row.get("status") in {"needs_you", "confirm", "confirmed"}:
                _sweep_wait(db, spec)
                if control.cancel.is_set():
                    finish(*_stop_pair(control))
                    break
                row = db.get_run(spec["business_id"], run_id) or {}
            if row.get("status") and row.get("status") not in ACTIVE:
                finish(control.stop_status or row.get("status"), control.stop_message or row.get("last_message") or "Cancelled.")
                break
            if row and row["status"] == "needs_you":
                if spec.get("browser_mode") == "chrome":
                    _chrome_code(browser, control, spec)
                    db.update_run(run_id, status="running", last_message="The code was entered in the tab.")
                    continue
                if not control.code_ready.wait(0.2):
                    continue
                _type_code(browser, control, run_id, spec)
                db.update_run(run_id, status="running", last_message="Sending the code…")
                continue
            if row and row["status"] == "confirm":
                if not control.confirmed.wait(0.2):
                    continue
                continue
            if row and row["status"] == "confirmed":
                clicked = _pay_click(
                    db, run_id, spec, browser, control, "Sending the autopay change…",
                )
                if control.cancel.is_set():
                    finish(*_stop_pair(control))
                    break
                if not clicked:
                    fresh = db.get_run(spec["business_id"], run_id) or {}
                    finish(
                        str(fresh.get("status") or "expired"),
                        str(fresh.get("last_message") or "Expired. Nothing was paid."),
                    )
                    break
                control.confirmed.clear()
                continue
            outline = browser.outline(control.session_id)
            control.outline = outline
            stopped = _cancelled(run_id)
            if stopped:
                finish(*stopped)
                break
            if _page_sensitive(outline):
                finish("needs_review", CARD_STOP)
                break
            if _app_page(
                db, run_id, spec, control, outline,
                lambda action, ref, text: _act(browser, control, spec, action, ref, text),
            ):
                continue
            if control.stop_message == "That code didn't work.":
                finish("needs_review", control.stop_message)
                break
            if reached(str(spec.get("intent") or ""), outline):
                _finish_autopay(db, run_id, spec, outline, browser, finish, forced="")
                break
            fresh = db.get_run(spec["business_id"], run_id) or {}
            if int(fresh.get("step_count") or 0) >= STEP_CAP:
                finish("needs_review", _stuck(outline))
                break
            action = autopay_navigation(
                spec, outline,
                lambda: decide(spec["client_factory"](), _autopay_messages(spec, outline)),
            )
            if control.cancel.is_set():
                finish(*_stop_pair(control))
                break
            if action.get("ai_job"):
                _count_model(db, run_id, spec, action)
            else:
                _count_known(db, run_id, spec, action)
            kind = action.get("action")
            if kind == "fail":
                fresh_fail = db.get_run(spec["business_id"], run_id) or {}
                _finish_model(db, run_id, spec, control, fresh_fail, action, finish)
                break
            if kind == "done":
                _finish_autopay(db, run_id, spec, outline, browser, finish, forced="")
                break
            if kind == "ask_user":
                taken = _take_ask(
                    db, run_id, spec, control, outline,
                    lambda note: _autopay_messages(spec, outline, note), finish,
                )
                if taken == "stop":
                    break
                if taken == "wait":
                    continue
                action = taken
                kind = action.get("action")
                if kind == "fail":
                    fresh_fail = db.get_run(spec["business_id"], run_id) or {}
                    _finish_model(db, run_id, spec, control, fresh_fail, action, finish)
                    break
                if kind == "done":
                    _finish_autopay(db, run_id, spec, outline, browser, finish, forced="")
                    break
            if kind == "wait":
                waits["n"] += 1
                if waits["n"] > 3:
                    finish("needs_review", "The page did not move.")
                    break
                time.sleep(0.2)
                continue
            waits["n"] = 0
            if kind == "click":
                fresh_gate = db.get_run(spec["business_id"], run_id) or {}
                gate = pay_gate(outline, spec, action.get("ref") or "", _gate_body(control, fresh_gate))
                if gate["kind"] == "stop" and gate.get("rule") == "same_page":
                    if _same_page_wait(browser, control, spec) or control.cancel.is_set():
                        if control.cancel.is_set():
                            finish(*_stop_pair(control))
                        else:
                            finish("needs_review", gate.get("message") or CHECK_SITE)
                        break
                    continue
                if gate["kind"] == "stop":
                    _remember_gate(db, run_id, gate)
                    finish("needs_review", gate["message"])
                    break
                if gate["kind"] == "confirm":
                    host = outline.get("host") or spec.get("vendor_host") or ""
                    note = confirm_text(host, spec.get("intent") == "autopay_on")
                    _begin_confirm(
                        db, run_id, spec, browser, control, outline,
                        action.get("ref") or "", note, gate,
                    )
                    continue
            if control.cancel.is_set():
                finish(*_stop_pair(control))
                break
            text = _resolve(action.get("text"), run_id)
            _act(browser, control, spec, kind, action.get("ref") or "", text)
    except PageChanged as exc:
        finish("needs_review", str(exc) or "Needs review: the page changed before the payment.")
    except StepBlocked as exc:
        _blocked_stop(db, spec, exc, finish)
    except BrowserError as exc:
        if control.cancel.is_set():
            finish(*_stop_pair(control))
        else:
            finish("failed", exc.message)
    except Exception:
        if control.cancel.is_set():
            finish(*_stop_pair(control))
        else:
            finish("failed", "The pay run stopped.")
    finally:
        runabort.done(token)
        if control and control.session_id:
            browser.close(control.session_id)
            control.session_id = ""
        _wipe(run_id)
        if not ended["done"]:
            finish("failed", "The pay run stopped.")
        _forget_later(run_id)


def _finish_autopay(db, run_id, spec, outline, browser, finish, forced: str) -> None:
    intent = str(spec.get("intent") or "")
    if forced and intent != "autopay_check":
        row = {}
        if db is not None and hasattr(db, "get_run"):
            row = db.get_run(spec["business_id"], run_id) or {}
        if int(row.get("submitted") or 0):
            finish("failed", forced)
        else:
            finish("needs_review", forced)
        return
    state = autopay_state(outline)
    if intent in {"autopay_on", "autopay_off"} and not state and _page_blank(outline):
        finish("failed", "The page showed nothing after the autopay change.")
        return
    if intent == "autopay_on":
        if state != "on":
            finish("needs_review", "The page did not show autopay on.")
            return
        _shot(run_id, browser)
        with _LOCK:
            _PUBLIC.setdefault(run_id, {})["autopay"] = {"state": "on", "vendor_id": spec.get("vendor_id") or ""}
        db.append_activity(spec["business_id"], spec["wallet"], "autopay_on", spec.get("vendor_id") or "", "", "")
        finish("done", "Biller autopay is on.")
        return
    if intent == "autopay_off":
        if state != "off":
            finish("needs_review", "The page did not show autopay off.")
            return
        _shot(run_id, browser)
        with _LOCK:
            _PUBLIC.setdefault(run_id, {})["autopay"] = {"state": "off", "vendor_id": spec.get("vendor_id") or ""}
        db.append_activity(spec["business_id"], spec["wallet"], "autopay_off", spec.get("vendor_id") or "", "", "")
        finish("done", "Biller autopay is off.")
        return
    live = list(spec.get("bills") or [])
    if hasattr(db, "paid_bill_ids"):
        done = db.paid_bill_ids(str(spec.get("business_id") or ""))
        live = [
            bill for bill in live
            if not (isinstance(bill, dict) and str(bill.get("id") or "") in done)
        ]
    result = judge_check({**spec, "bills": live}, outline)
    _shot(run_id, browser)
    shot = ""
    with _LOCK:
        public = _PUBLIC.setdefault(run_id, {})
        shot = public.get("screenshot") or ""
        public["matches"] = result["matches"]
        public["alerts"] = result["alerts"]
        if result["matches"]:
            public["receipt"] = {**result["matches"][0], "screenshot": shot}
    for alert in result["alerts"]:
        db.add_security_alert(
            spec["business_id"], alert["severity"], alert["rule"], alert["message"],
            spec["wallet"], alert.get("vendor_id") or "", alert.get("bill_ids") or "",
        )
    known = {
        str(bill.get("id") or ""): bill
        for bill in (spec.get("bills") or [])
        if isinstance(bill, dict)
    }
    rows = []
    for match in result["matches"]:
        bill = known.get(str(match.get("bill_id") or ""), {})
        invoice = str(bill.get("invoice_number") or spec.get("invoice_number") or "")
        vendor = str(match.get("vendor_id") or bill.get("vendor_id") or spec.get("vendor_id") or "")
        cents = match.get("amount_cents")
        rows.append({
            **match,
            "invoice_number": invoice,
            "vendor_id": vendor,
            "terms_key": paid_terms_key(vendor, invoice, cents),
        })
    tail = ("autopay_check", spec.get("vendor_id") or "autopay-check")
    if hasattr(db, "settle_matches"):
        db.settle_matches(spec["business_id"], spec["wallet"], run_id, rows, tail=tail)
    else:
        for match in result["matches"]:
            db.note_paid(spec["business_id"], spec["wallet"], match["bill_id"])
        db.append_activity(spec["business_id"], spec["wallet"], tail[0], tail[1], "", "")
    finish(result["status"], result["message"])


def _shot(run_id: str, browser: BrowserClient) -> None:
    try:
        with _LOCK:
            control = _CONTROLS.get(run_id)
        sid = control.session_id if control else ""
        if not sid:
            return
        shot = base64.b64encode(browser.screenshot(sid)).decode()
        with _LOCK:
            _PUBLIC.setdefault(run_id, {})["screenshot"] = shot
    except Exception:
        return


def _is_autopay_toggle(outline: dict, ref: str, spec: dict) -> bool:
    intent = str(spec.get("intent") or "")
    wanted = "turn autopay on" if intent == "autopay_on" else "turn autopay off" if intent == "autopay_off" else ""
    if not wanted:
        return False
    for button in outline.get("buttons") or []:
        if button.get("ref") == ref and str(button.get("text") or "").strip().lower() == wanted:
            return True
    return False


def _money(cents) -> str:
    try:
        return f"${int(cents) / 100:.2f}"
    except (TypeError, ValueError):
        return ""


def _autopay_goal(spec: dict) -> str:
    intent = str(spec.get("intent") or "")
    if intent == "autopay_off":
        return "Turn off autopay using the payment method already saved on this site. Stop on the autopay control."
    if intent == "autopay_check":
        return "Read the charge history. Do not pay and do not change autopay."
    return "Turn on autopay using the payment method already saved on this site. Stop on the autopay control."


def _autopay_messages(spec: dict, outline: dict, note: str = "") -> list[dict]:
    extra = ("\n" + note) if note else ""
    return [
        {"role": "system", "content": _autopay_goal(spec) + "\n" + _RULES + extra},
        {"role": "user", "content": json.dumps({"outline": outline, "intent": spec.get("intent") or ""})},
    ]


def _model_fields(spec: dict, outline: dict, intent: str = "") -> dict:
    """The structured fields both pay and check send. Check adds its intent."""
    payload = {
        "invoice_number": spec["invoice_number"],
        "payee": spec["payee"],
        "amount_cents": spec["amount_cents"],
        "outline": outline,
    }
    if intent:
        payload["intent"] = intent
    return payload


def _check_messages(spec: dict, outline: dict, note: str = "") -> list[dict]:
    goal = (
        f"Find the confirmation that invoice {spec.get('invoice_number')} to {spec.get('payee')} "
        f"for {_money(spec.get('amount_cents'))} is already paid. Do not start a new payment."
    )
    extra = ("\n" + note) if note else ""
    return [
        {"role": "system", "content": goal + "\n" + _RULES + extra},
        {"role": "user", "content": json.dumps(_model_fields(spec, outline, "check_payment"))},
    ]


def _messages(spec: dict, outline: dict, note: str = "") -> list[dict]:
    goal = (
        f"Pay invoice {spec.get('invoice_number')} to {spec.get('payee')} "
        f"for {_money(spec.get('amount_cents'))} using the payment method already saved on this site. "
        "Open that invoice first. A link is not the pay button. Stop at the review page."
    )
    extra = ("\n" + note) if note else ""
    return [
        {"role": "system", "content": goal + "\n" + _RULES + extra},
        {"role": "user", "content": json.dumps(_model_fields(spec, outline))},
    ]


def _confirmation(outline: dict) -> dict:
    found = read_confirmation(outline)
    found["page_host"] = outline.get("host") or ""
    return found


def _review(outline: dict, spec: dict, gate: dict | None = None) -> dict:
    gate = gate or {}
    return {
        "payee": spec.get("payee") or "",
        "amount_cents": spec.get("amount_cents"),
        "page_payee": gate.get("page_payee") or "",
        "page_amount_cents": gate.get("page_amount_cents"),
        "page_amount_text": gate.get("page_amount_text") or "",
        "page_amounts": list(gate.get("page_amounts") or []),
        "invoice_number": spec.get("invoice_number") or "",
        "host": str((outline or {}).get("host") or ""),
    }


def _blob(outline: dict) -> str:
    parts = [str(outline.get("title") or "")]
    parts.extend(str(line) for line in outline.get("text") or [])
    parts.extend(str(row.get("text") or "") for row in outline.get("headings") or [])
    return "\n".join(parts)


def _resolve(text, run_id: str) -> str:
    if isinstance(text, dict) and text.get("secret"):
        return str(_bag(run_id).get(text["secret"]) or "")
    return str(text or "")


def _bag(run_id: str) -> dict:
    with _LOCK:
        return dict(_SECRETS.get(run_id) or {})


def _safe(text, bag: dict) -> str:
    raw = " ".join(str(text or "").split())
    for value in bag.values():
        secret = str(value or "")
        if len(secret) >= 3 and secret in raw:
            raw = raw.replace(secret, "•••")
    return _clip(raw or "Working…")


def _clip(text: str) -> str:
    return " ".join(str(text or "").split())[:160]


def _note_job(run_id: str, action: dict) -> None:
    job_id = str((action or {}).get("job_id") or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,80}", job_id):
        return
    with _LOCK:
        public = _PUBLIC.setdefault(run_id, {})
        ids = public.setdefault("job_ids", [])
        if job_id not in ids:
            ids.append(job_id)
        model = str((action or {}).get("model") or "").strip()
        if model and re.fullmatch(r"[A-Za-z0-9_.:-]{1,80}", model):
            public["model"] = model
            public["auto"] = bool((action or {}).get("auto"))


def _remember(run_id: str, message: str) -> None:
    with _LOCK:
        public = _PUBLIC.setdefault(run_id, {"steps": []})
        steps = public.setdefault("steps", [])
        steps.append(message)
        del steps[:-30]


def _step(db, run_id: str, spec: dict, status: str, message: str) -> None:
    _remember(run_id, message)
    db.update_run(run_id, status=status, last_message=message)


def _wipe(run_id: str) -> None:
    with _LOCK:
        bag = _SECRETS.pop(run_id, None)
        _CONTROLS.pop(run_id, None)
    if not bag:
        return
    for key in list(bag):
        bag[key] = ""


_FORGET_AT: dict[str, float] = {}
FORGET_AFTER = 900.0


def _forget_later(run_id: str) -> None:
    """Remember when a finished run can be dropped. The tick sweeps it."""
    if not run_id:
        return
    with _LOCK:
        _FORGET_AT[run_id] = time.monotonic() + FORGET_AFTER


def sweep_forgotten(now: float | None = None) -> None:
    moment = time.monotonic() if now is None else float(now)
    with _LOCK:
        stale = [key for key, when in _FORGET_AT.items() if when <= moment]
        for key in stale:
            _FORGET_AT.pop(key, None)
            _PUBLIC.pop(key, None)


def _view(row, public: dict) -> dict:
    status = row["status"]
    out = {
        "id": row["id"],
        "bill_id": row["bill_id"],
        "status": status,
        "step_count": int(row["step_count"] or 0),
        "ai_jobs": int(row["ai_jobs"] or 0),
        "started_at": row["started_at"],
        "ended_at": row["ended_at"] or "",
        "last_message": row["last_message"] or "",
        "submitted": int(row.get("submitted") or 0),
        "approvals_asked": int(row.get("approvals_asked") or 0),
        "pins_checked": int(row.get("pins_checked") or 0),
        "wallet": str(row.get("wallet") or ""),
        "steps": public.get("steps") or [],
        "browser_mode": public.get("browser_mode") or "server",
    }
    intent = str(public.get("intent") or "")
    if intent:
        out["intent"] = intent
    offered = str(row.get("offer_check") or "")
    if offered:
        out["offer_check"] = offered
    if status == "needs_you":
        with _LOCK:
            control = _CONTROLS.get(row["id"])
        chrome = public.get("browser_mode") == "chrome"
        out["needs_code"] = False if chrome else bool(control and _code_field(control.outline or {}))
        out["prompt"] = "Type the code here" if chrome else "Enter the code the site just sent"
        if public.get("sample_code") and not chrome:
            out["sample_code"] = public["sample_code"]
    if status == "confirm":
        out["review"] = public.get("review") or {}
        if public.get("screenshot"):
            out["screenshot"] = public["screenshot"]
    if status == "paid" and public.get("receipt"):
        out["receipt"] = public["receipt"]
    if public.get("job_ids"):
        out["job_ids"] = list(public["job_ids"])
    if public.get("model"):
        out["model"] = public["model"]
        out["auto"] = bool(public.get("auto"))
    fail_model = str(row.get("fail_model") or public.get("fail_model") or "")
    fail_job = str(row.get("fail_job") or public.get("fail_job") or "")
    fail_status = int(row.get("fail_status") or public.get("fail_status") or 0)
    if fail_model or fail_job or fail_status:
        out["fail_status"] = fail_status
        out["fail_model"] = fail_model
        out["fail_job"] = fail_job
        if fail_status >= 500 or (fail_status == 0 and (fail_model or fail_job)):
            out["reached"] = False
    if public.get("autopay"):
        out["autopay"] = public["autopay"]
    if public.get("matches"):
        out["matches"] = public["matches"]
    if public.get("alerts"):
        out["alerts"] = public["alerts"]
    if status == "confirm" and (public.get("review") or {}).get("note"):
        out["note"] = public["review"]["note"]
    return out


def _wait(db, business_id: str, run_id: str, seconds: float) -> dict | None:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        pass
    else:
        raise RuntimeError("pay wait cannot sleep on the event loop")
    end = time.time() + seconds
    last = None
    while time.time() < end:
        try:
            last = fetch(db, business_id, run_id)
        except PayError:
            return None
        if last["status"] not in ACTIVE and last["status"] != "starting":
            return last
        time.sleep(0.05)
    return last


def _site_allowed(site: str, host: str, spec: dict) -> bool:
    if not host:
        return False
    sample = str((spec or {}).get("sample_host") or "").strip().lower()
    if private_host(host) and host != sample and not private_allowed(host):
        return False
    if site.startswith("https://"):
        return True
    if not site.startswith("http://"):
        return False
    sample = str((spec or {}).get("sample_host") or "").strip().lower()
    return host == sample and local_dev_host(host)


_PAY_TEST_KEY = b"betty-pay-test-vault-key-32b!!!!"


def _host_of(value: str) -> str:
    return page_host(value)


def _same(left: str, right: str) -> bool:
    a = str(left).encode()
    b = str(right).encode()
    if len(a) != len(b):
        return False
    import hmac
    return hmac.compare_digest(a, b)


def _demo_sample_login(spec: dict) -> bool:
    """Demo pays only the two sample-biller users, both with the sample password."""
    username = str(spec.get("username") or "")
    return username in _DEMO_LOGINS and _same(spec.get("password") or "", SAMPLE_PASSWORD)
