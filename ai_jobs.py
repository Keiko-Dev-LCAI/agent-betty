"""One path for every AI call. The web request returns at once. The model runs on a worker thread."""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from datetime import datetime, timezone

from concurrent.futures import ThreadPoolExecutor

import gateway
from lightchain import LightchainError

# Asks share eight workers. Pay steps have their own lane, so a full ask queue cannot hold them.
_GENERAL = ThreadPoolExecutor(max_workers=8, thread_name_prefix="betty-ai")
_PAY = ThreadPoolExecutor(max_workers=2, thread_name_prefix="betty-pay")
_COMPANY_MAX = 4
_DEFAULT_DEADLINE = 300.0
_LOCAL = threading.local()
_RESULT_MAX = 20000
_DONE = {}
_DONE_LOCK = threading.Lock()
_LANE = threading.Condition()
_QUEUE: list = []
_SLOT: dict[str, tuple[str, str]] = {}
_OUT: dict = {}
_GONE: set = set()
_DEADLINE: dict = {}
_FINISHED: set = set()
_STOP: set = set()
_DISPATCHED = False
_log = logging.getLogger("ai_jobs")


def _arm(job: str) -> None:
    with _DONE_LOCK:
        _DONE[job] = threading.Event()


def _wake(job: str) -> None:
    with _DONE_LOCK:
        ev = _DONE.pop(job, None)
    if ev is not None:
        ev.set()


def in_worker() -> bool:
    return bool(getattr(_LOCAL, "on", False))


def _stamp() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _keep_quota(result) -> bool:
    """Same rule as the budget gateway: a job id or a charge keeps the slots."""
    from budget import use_counts
    return use_counts(result)


def _pay_kind(kind: str) -> bool:
    text = str(kind or "")
    return text == "pay" or text == "check_payment" or text.startswith("autopay")


def _ensure_dispatch() -> None:
    global _DISPATCHED
    with _LANE:
        if _DISPATCHED:
            return
        _DISPATCHED = True
        threading.Thread(target=_dispatch, name="betty-ai-dispatch", daemon=True).start()


def _take_one():
    """Caller holds _LANE. Drop an expired job, or start one that has a free slot."""
    now = time.monotonic()
    for index, item in enumerate(list(_QUEUE)):
        job, db, fn, biz, kind = item
        if job in _GONE or now > _DEADLINE.get(job, now + 1):
            _QUEUE.pop(index)
            return ("drop", job, db, fn, biz, kind)
        pay = _pay_kind(kind)
        if pay or _OUT.get(biz, 0) < _COMPANY_MAX:
            _QUEUE.pop(index)
            if not pay:
                _OUT[biz] = _OUT.get(biz, 0) + 1
            return ("run", job, db, fn, biz, kind)
    return None


def _release_slot(biz: str, pay: bool) -> None:
    if pay:
        return
    with _LANE:
        _OUT[biz] = max(0, _OUT.get(biz, 0) - 1)
        _LANE.notify_all()


def _claim_finish(job: str) -> bool:
    with _LANE:
        if job in _FINISHED:
            return False
        _FINISHED.add(job)
        _GONE.discard(job)
        _DEADLINE.pop(job, None)
        return True


def _forget(job: str) -> None:
    """A finished job does not keep its id."""
    with _LANE:
        _FINISHED.discard(job)
        _GONE.discard(job)
        _STOP.discard(job)
        _DEADLINE.pop(job, None)
        _SLOT.pop(job, None)


def _drop(db, job: str) -> None:
    if not _claim_finish(job):
        return
    try:
        db.finish_ai_job(
            job,
            status="failed",
            result={
                "ok": False,
                "text": "The AI job did not finish.",
                "message": "The AI job did not finish.",
                "job_id": "",
                "dropped": True,
                "delivered": False,
            },
            lightchain_job="",
            model="",
            cost_milli=0,
            keep_quota=False,
        )
    finally:
        _wake(job)
        _forget(job)


def _dispatch() -> None:
    while True:
        with _LANE:
            item = _take_one()
            if item is None:
                _LANE.wait(timeout=0.2)
                continue
        action, job, db, fn, biz, kind = item
        if action == "drop":
            _drop(db, job)
            continue
        pool = _PAY if _pay_kind(kind) else _GENERAL
        pool.submit(_run, db, job, fn, biz, _pay_kind(kind))


def abandon(job: str) -> None:
    """The waiter left. A job that has not started never calls the model."""
    with _LANE:
        _GONE.add(job)
        _LANE.notify_all()


def request_stop(job: str) -> None:
    """Stop before the next step. A job that has not started never calls the model."""
    with _LANE:
        _STOP.add(job)
        _GONE.add(job)
        _LANE.notify_all()


def stopped(job: str) -> bool:
    with _LANE:
        return job in _STOP


def locked_note(note) -> str:
    """Only a company-locked note is kept. A readable copy is stored as nothing."""
    if not isinstance(note, dict):
        return ""
    iv = note.get("iv")
    cipher = note.get("ciphertext")
    if not isinstance(iv, str) or not isinstance(cipher, str):
        return ""
    iv = iv.strip()
    cipher = cipher.strip()
    if not iv or not cipher:
        return ""
    return json.dumps({"iv": iv, "ciphertext": cipher}, separators=(",", ":"))


def start(db, business_id: str, kind: str, fn, quota: dict | None = None, deadline_s: float | None = None, member: str = "", note: dict | None = None) -> str:
    dumped = locked_note(note)
    try:
        row = db.create_ai_job(
            business_id, str(kind or "chat")[:40], quota=quota,
            member_id=str(member or "")[:80], note_json=dumped,
        )
    except Exception:
        if quota:
            db.release_counted(
                str(quota.get("day") or ""),
                str(quota.get("wallet") or ""),
                str(quota.get("kind") or ""),
                str(quota.get("budget") or ""),
                str(quota.get("ip") or ""),
            )
        raise
    job = row["id"]
    _arm(job)
    window = _DEFAULT_DEADLINE if deadline_s is None else float(deadline_s)
    raw = os.environ.get("AI_JOB_DEADLINE_S")
    if deadline_s is None and raw:
        try:
            window = float(raw)
        except ValueError:
            window = _DEFAULT_DEADLINE
    _ensure_dispatch()
    with _LANE:
        _DEADLINE[job] = time.monotonic() + window
        if quota:
            _SLOT[job] = (str(quota.get("kind") or ""), str(quota.get("ip") or ""))
        _QUEUE.append((job, db, fn, business_id, str(kind or "chat")))
        _LANE.notify_all()
    return job


def _run(db, job: str, fn, biz: str = "", pay: bool = False) -> None:
    _LOCAL.on = True
    claimed = False
    try:
        with _LANE:
            drop = job in _GONE or time.monotonic() > _DEADLINE.get(job, time.monotonic() + 1)
        if drop:
            _drop(db, job)
            return
        if not _claim_finish(job):
            return
        claimed = True
        db.update_ai_job(job, status="running", started_at=_stamp())
        with _LANE:
            kind_ip = _SLOT.pop(job, ("", ""))
        with gateway.backup_slot(kind_ip[0], kind_ip[1]):
            result = fn()
        if not isinstance(result, dict):
            result = {"ok": False, "text": "The AI job returned nothing.", "delivered": False}
        status = "done" if result.get("ok", True) else "failed"
        db.finish_ai_job(
            job,
            status=status,
            result=result,
            lightchain_job=str(result.get("job_id") or "")[:80],
            model=str(result.get("model") or "")[:80],
            cost_milli=int(result.get("cost_milli") or 0),
            keep_quota=_keep_quota(result),
        )
    except LightchainError as exc:
        failed = {
            "ok": False,
            "text": exc.message,
            "message": exc.message,
            "job_id": exc.job_id or "",
            "job_ids": list(getattr(exc, "job_ids", None) or []),
            "model": str(getattr(exc, "model", "") or ""),
            "cost_milli": int(exc.cost_milli or 0),
            "dropped": bool(exc.dropped),
            "refused": bool(exc.refused),
            "status": int(exc.status or 0),
            "local_busy": bool(exc.local_busy),
            "delivered": False,
        }
        db.finish_ai_job(
            job,
            status="failed",
            result=failed,
            lightchain_job=str(exc.job_id or "")[:80],
            model=str(getattr(exc, "model", "") or "")[:80],
            cost_milli=int(exc.cost_milli or 0),
            keep_quota=_keep_quota(failed),
        )
    except Exception:
        db.finish_ai_job(
            job,
            status="failed",
            result={"ok": False, "text": "The AI job failed.", "message": "The AI job failed.", "job_id": "", "delivered": False},
            lightchain_job="",
            model="",
            cost_milli=0,
            keep_quota=False,
        )
    finally:
        _LOCAL.on = False
        _release_slot(biz, pay)
        _wake(job)
        if claimed:
            _forget(job)


def wait(db, business_id: str, job: str, timeout: float = 320.0) -> dict:
    """Block on the job event. The database row is read when the wait ends."""
    with _DONE_LOCK:
        ev = _DONE.get(job)
    if ev is not None and not ev.wait(float(timeout)):
        abandon(job)
    row = db.get_ai_job(business_id, job)
    reads = 1
    if row and row["status"] in {"done", "failed"}:
        _log.info("job wait database reads %s", reads)
        return row
    _log.info("job wait database reads %s", reads)
    return {
        "id": job,
        "status": "failed",
        "result": {"ok": False, "text": "The AI job did not finish.", "job_id": "", "dropped": True},
        "job_id": "",
        "model": "",
        "cost_milli": 0,
    }


def _release_quota(db, quota: dict | None) -> None:
    if not quota:
        return
    db.release_counted(
        str(quota.get("day") or ""),
        str(quota.get("wallet") or ""),
        str(quota.get("kind") or ""),
        str(quota.get("budget") or ""),
        str(quota.get("ip") or ""),
    )


def call(db, business_id: str, kind: str, fn, quota: dict | None = None) -> dict:
    """Run fn on the worker and wait. A worker already on this path runs fn itself."""
    if in_worker():
        try:
            with gateway.backup_slot(str((quota or {}).get("kind") or ""), str((quota or {}).get("ip") or "")):
                result = fn()
        except Exception:
            _release_quota(db, quota)
            raise
        if not isinstance(result, dict):
            result = {"ok": False, "text": "The AI job returned nothing.", "delivered": False}
        if quota and not _keep_quota(result):
            _release_quota(db, quota)
        status = "done" if result.get("ok", True) else "failed"
        return {"status": status, "result": result}
    job = start(db, business_id, kind, fn, quota=quota)
    return wait(db, business_id, job)


def job_ids_from(result) -> list[str]:
    """Every Lightchain job id on a result, answering id included."""
    found: list[str] = []
    if not isinstance(result, dict):
        return found
    for item in result.get("job_ids") or []:
        text = str(item or "").strip()
        if text and text not in found:
            found.append(text)
    one = str(result.get("job_id") or "").strip()
    if one and one not in found:
        found.append(one)
    return found


def public_row(row: dict) -> dict:
    started = row.get("started_at") or row.get("created_at") or ""
    elapsed = 0
    if started and row.get("status") in {"queued", "running"}:
        try:
            then = datetime.fromisoformat(str(started).replace("Z", "+00:00"))
            elapsed = max(0, int((datetime.now(timezone.utc) - then).total_seconds()))
        except ValueError:
            elapsed = 0
    done = row.get("status") in {"done", "failed"}
    stored = row.get("result") if done else None
    full = row.get("result") if isinstance(row.get("result"), dict) else None
    out = {
        "id": row.get("id") or "",
        "kind": row.get("kind") or "",
        "status": row.get("status") or "",
        "job_id": row.get("job_id") or "",
        "job_ids": job_ids_from(stored) if done else [],
        "model": row.get("model") or "",
        "cost_milli": int(row.get("cost_milli") or 0),
        "started_at": row.get("started_at") or "",
        "finished_at": row.get("finished_at") or "",
        "elapsed_s": elapsed,
        "result": stored,
    }
    if full and "pages_done" in full and not isinstance(full.get("pages_done"), bool):
        out["pages_done"] = int(full.get("pages_done") or 0)
        out["pages_total"] = int(full.get("pages_total") or 0)
    return out


def fit_result(result: dict) -> dict:
    """A long bill-id list must not replace a short answer."""
    if not isinstance(result, dict):
        return result
    if len(json.dumps(result, separators=(",", ":"))) <= _RESULT_MAX:
        return result
    used = result.get("bills_used")
    if not isinstance(used, list) or not used:
        return result
    trimmed = dict(result)
    low = 0
    high = len(used)
    best = 0
    while low <= high:
        mid = (low + high) // 2
        trimmed["bills_used"] = used[:mid]
        if len(json.dumps(trimmed, separators=(",", ":"))) <= _RESULT_MAX:
            best = mid
            low = mid + 1
        else:
            high = mid - 1
    trimmed["bills_used"] = used[:best]
    return trimmed


FAIL_CODES = (
    "rejected",
    "no worker",
    "time-out",
    "answer not readable",
    "budget",
)


def note_from(raw: str) -> dict:
    """The locked note. An empty row or an older readable row stays closed."""
    empty = {"iv": "", "ciphertext": ""}
    try:
        parsed = json.loads(raw or "")
    except json.JSONDecodeError:
        return empty
    if not isinstance(parsed, dict):
        return empty
    iv = parsed.get("iv")
    cipher = parsed.get("ciphertext")
    if isinstance(iv, str) and isinstance(cipher, str) and iv.strip() and cipher.strip():
        return {"iv": iv, "ciphertext": cipher}
    return empty


def result_taken(raw: str) -> bool:
    """A finished row whose answer was already handed to one page."""
    if not str(raw or "").strip():
        return True
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return False
    if not isinstance(parsed, dict):
        return True
    return list(parsed.keys()) == ["fail"]


def skipped_kind(kind: str) -> bool:
    return _pay_kind(kind) or str(kind or "") == "form"


def fail_leftover(raw: str) -> str:
    """After the answer is read, only a known fail code stays on the row."""
    try:
        parsed = json.loads(raw or "")
    except json.JSONDecodeError:
        return ""
    if not isinstance(parsed, dict):
        return ""
    code = parsed.get("fail")
    if code not in FAIL_CODES:
        return ""
    return json.dumps({"fail": code}, separators=(",", ":"))


def pack_result(result: dict) -> str:
    payload = json.dumps(result, separators=(",", ":"))
    if len(payload) <= _RESULT_MAX:
        return payload
    short = {
        "ok": False,
        "text": "The answer was too long to keep.",
        "job_id": str((result or {}).get("job_id") or ""),
    }
    return json.dumps(short, separators=(",", ":"))


class Tracked:
    """Pay and form threads record an AI job, then wait. HTTP stays off the event loop."""

    def __init__(self, inner, db, business_id: str):
        self.inner = inner
        self.db = db
        self.business_id = business_id

    def __getattr__(self, name):
        return getattr(self.inner, name)

    def chat(self, job_type: str, messages: list[dict], max_tokens: int = 256, require_json: bool = True) -> dict:
        def fn():
            return self.inner.chat(job_type, messages, max_tokens=max_tokens, require_json=require_json)

        row = call(self.db, self.business_id, job_type or "pay", fn)
        result = row.get("result") if isinstance(row.get("result"), dict) else {}
        if row.get("status") == "failed" or result.get("ok") is False:
            raise LightchainError(
                str(result.get("text") or result.get("message") or "The AI job failed."),
                job_id=str(result.get("job_id") or ""),
                cost_milli=int(result.get("cost_milli") or 0),
                refused=bool(result.get("refused")),
                dropped=bool(result.get("dropped")),
                status=int(result.get("status") or 0),
                local_busy=bool(result.get("local_busy")),
                model=str(result.get("model") or ""),
                job_ids=list(result.get("job_ids") or []),
            )
        return result
