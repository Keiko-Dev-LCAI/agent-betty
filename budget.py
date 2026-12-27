"""Demo AI budget. The Lightchain key never enters this module."""

from __future__ import annotations

import automodel
from dates import cap_day
from lightchain import LightchainError, job_milli

BUDGET_MESSAGE = "The demo's daily AI budget is used up. Try again tomorrow, or run your own copy."


def use_counts(result) -> bool:
    """Wallet and day slots stay once a job id came back or LCAI was spent.

    Slots return only when no job ran: refused before sending, a server error
    before sending, or a worker refund with no job id. A local practice answer
    still counts. The words in the answer do not.
    """
    if not isinstance(result, dict):
        return False
    job_id = str(result.get("job_id") or "").strip()
    try:
        cost = int(result.get("cost_milli") or 0)
    except (TypeError, ValueError):
        cost = 0
    if job_id or cost > 0:
        return True
    if result.get("ok") is False or result.get("delivered") is False:
        return False
    return True


def utc_day() -> str:
    """LCAI uses the same day boundary as the other demo caps."""
    return cap_day()


class DemoBudget:
    """Counts each live demo job. A failed call that never ran is not counted."""

    def __init__(self, inner, db, cap_lcai: int, table: str = "demo_lcai"):
        self.inner = inner
        self.db = db
        self.table = table
        self.cap_milli = max(0, int(cap_lcai)) * 1000

    def __getattr__(self, name):
        return getattr(self.inner, name)

    def chat(self, job_type: str, messages: list[dict], max_tokens: int = 256, require_json: bool = True) -> dict:
        model = self.inner.model_for(job_type)
        fees = getattr(self.inner, "live_fees", None)
        estimate = job_milli(model, None, fees)
        day = utc_day()
        if not self.db.reserve_lcai(day, estimate, self.cap_milli, self.table):
            raise LightchainError(BUDGET_MESSAGE)
        held = estimate

        def before_backup(backup: str) -> None:
            nonlocal held
            fee = job_milli(backup, None, fees)
            if not self.db.reserve_lcai(day, fee, self.cap_milli, self.table):
                raise LightchainError(automodel.BUSY)
            gate = getattr(self, "take_slot", None)
            if gate is not None and not gate():
                self.db.release_lcai(day, fee, self.table)
                raise LightchainError(automodel.BUSY)
            held += fee

        previous = getattr(self.inner, "before_backup", None)
        self.inner.before_backup = before_backup
        try:
            result = self.inner.chat(job_type, messages, max_tokens, require_json=require_json)
        except LightchainError as exc:
            # A job id with no receipt keeps the reserved fee. A real cost replaces it.
            # No job id and no cost means the call never ran.
            billed = int(exc.cost_milli or 0)
            if exc.job_id:
                if billed and billed != held:
                    self.db.adjust_lcai(day, billed - held, self.table)
            elif billed:
                if billed != held:
                    self.db.adjust_lcai(day, billed - held, self.table)
            else:
                self.db.release_lcai(day, held, self.table)
            raise
        finally:
            self.inner.before_backup = previous
        actual = int(result.get("cost_milli") or held)
        if actual != held:
            self.db.adjust_lcai(day, actual - held, self.table)
        return result


class LocalSpend:
    """Records LCAI spent today on a self-hosted copy. It does not enforce a cap."""

    def __init__(self, inner, db):
        self.inner = inner
        self.db = db

    def __getattr__(self, name):
        return getattr(self.inner, name)

    def chat(self, job_type: str, messages: list[dict], max_tokens: int = 256, require_json: bool = True) -> dict:
        result = self.inner.chat(job_type, messages, max_tokens, require_json=require_json)
        rows = result.get("jobs") if isinstance(result.get("jobs"), list) else []
        billed = [row for row in rows if isinstance(row, dict) and int(row.get("cost_milli") or 0) > 0]
        if len(billed) > 1:
            for row in billed:
                self.db.add_lcai(utc_day(), int(row.get("cost_milli") or 0))
            return result
        milli = int(result.get("cost_milli") or 0)
        if milli:
            self.db.add_lcai(utc_day(), milli)
        return result
