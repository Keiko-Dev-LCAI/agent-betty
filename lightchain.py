"""Lightchain text client. The key stays on the server and is never logged."""

from __future__ import annotations

import json
import math
import threading
import time
from typing import Callable

import httpx

import automodel
import runabort


# Flat fee per job, in thousandths of an LCAI, when the live list and the
# receipt are both silent. gemma4 was read on 2026-12-20. The others were
# read on 2026-12-15. An unknown model is not given one of these prices.
FEE_MILLI = {
    "gemma4:26b": 40,
    "mistral-small:24b": 50,
    "qwen3.6:27b": 60,
    "gpt-oss:20b": 40,
    "qwen3-vl:30b": 80,
}


# One HTTP limit for every Lightchain call. AIVM jobs often finish in a minute
# and run long when the network is busy. Cloudflare closes the browser request
# sooner, so the browser never waits on this call.
CALL_TIMEOUT = 300.0
# The first model stops at this. The backup uses what is left of CALL_TIMEOUT.
FIRST_MODEL_S = 150.0
# A 429 is the key's in-flight limit, not a bad model. Wait, then try that model again.
BUSY_WAITS = 3
# A dropped or 5xx pay step asks that same model again. It never picks another model.
PAY_WAIT = 2.0
PAY_TRIES = 3
# Four jobs may talk at once. A later job waits its turn inside the time
# this call already has. One company cannot hold every place while another
# company is waiting or running.
IN_FLIGHT = 4
_WAIT_POLL = 0.25


class LightchainError(Exception):
    def __init__(
        self,
        message: str,
        job_id: str = "",
        cost_milli: int = 0,
        refused: bool = False,
        dropped: bool = False,
        status: int = 0,
        retry_after: float = 0.0,
        local_busy: bool = False,
        job_ids: list | None = None,
        model: str = "",
    ):
        super().__init__(message)
        self.message = message
        self.job_id = job_id or ""
        self.cost_milli = int(cost_milli or 0)
        self.refused = bool(refused)
        self.dropped = bool(dropped)
        self.status = int(status or 0)
        self.retry_after = float(retry_after or 0)
        self.local_busy = bool(local_busy)
        self.job_ids = [str(item) for item in (job_ids or []) if str(item or "").strip()]
        self.model = str(model or "")


class _Flight:
    """A fair line for the in-flight jobs. The lock is held only while the line is checked."""

    def __init__(self, places: int = IN_FLIGHT):
        self.places = places
        self._cv = threading.Condition()
        self._held = 0
        self._running: dict[str, int] = {}
        self._line: list[dict] = []
        self._seq = 0

    def acquire(self, company: str, cancel, deadline: float, now: Callable[[], float]) -> None:
        """Wait for a place. Stop or a spent time limit leaves the line with no place held."""
        company = str(company or "")
        with self._cv:
            self._seq += 1
            me = {"seq": self._seq, "company": company, "granted": False}
            self._line.append(me)
            try:
                while not me["granted"]:
                    if cancel is not None and cancel.is_set():
                        raise LightchainError("Stopped.")
                    if now() >= deadline:
                        raise LightchainError("Lightchain is slow right now", dropped=True)
                    if self._next_eligible() is me:
                        self._grant(me)
                        self._cv.notify_all()
                        break
                    left = deadline - now()
                    self._cv.wait(timeout=_WAIT_POLL if left > _WAIT_POLL else max(0.0, left))
            except BaseException:
                if not me["granted"]:
                    self._drop(me)
                    self._cv.notify_all()
                raise

    def release(self, company: str) -> None:
        company = str(company or "")
        with self._cv:
            if self._held > 0:
                self._held -= 1
            count = self._running.get(company, 0) - 1
            if count > 0:
                self._running[company] = count
            else:
                self._running.pop(company, None)
            self._cv.notify_all()

    def _drop(self, me: dict) -> None:
        try:
            self._line.remove(me)
        except ValueError:
            return

    def _grant(self, me: dict) -> None:
        self._drop(me)
        me["granted"] = True
        self._held += 1
        company = me["company"]
        self._running[company] = self._running.get(company, 0) + 1

    def _next_eligible(self):
        for me in self._line:
            if self._room_for(me["company"]):
                return me
        return None

    def _room_for(self, company: str) -> bool:
        if self._held >= self.places:
            return False
        if not self._others(company):
            return True
        mine = self._running.get(company, 0)
        return mine + 1 < self.places

    def _others(self, company: str) -> bool:
        for other, count in self._running.items():
            if other != company and count > 0:
                return True
        for me in self._line:
            if me["company"] != company:
                return True
        return False


_FLIGHT = _Flight()


# Receipt numbers are LCAI unless the payload names thousandths.
_LCAI_UNITS = {"lcai"}
_MILLI_UNITS = {"milli", "millilcai", "thousandth", "thousandths"}


def price_milli(model: str, live_fees: dict | None = None) -> int:
    """The live list's fee, otherwise this model's table fee. Never another model's."""
    if isinstance(live_fees, dict) and model in live_fees:
        raw = live_fees.get(model)
        if raw not in (None, ""):
            parsed = _milli(raw, "")
            if parsed is not None:
                return parsed
    if model in FEE_MILLI:
        return FEE_MILLI[model]
    raise LightchainError("That model has no published fee.")


def job_milli(model: str, data: dict | None, live_fees: dict | None = None) -> int:
    """Receipt cost first, then the live fee, then this model's table fee."""
    found = _usage_milli(data)
    if found is not None:
        return found
    return price_milli(model, live_fees)


def _usage_milli(data: dict | None) -> int | None:
    if not isinstance(data, dict):
        return None
    found = _pair_milli(data)
    if found is not None:
        return found
    usage = data.get("usage")
    if isinstance(usage, dict):
        return _pair_milli(usage)
    return None


def _pair_milli(container: dict) -> int | None:
    unit = _cost_unit(container)
    for key in ("cost", "fee", "total_cost"):
        if container.get(key) in (None, ""):
            continue
        parsed = _milli(container.get(key), unit)
        if parsed is not None:
            return parsed
    return None


def _cost_unit(container: dict) -> str:
    for key in ("cost_unit", "fee_unit", "unit"):
        text = str(container.get(key) or "").strip().lower().replace("-", "").replace("_", "").replace(" ", "")
        if text:
            return text
    return ""


def _milli(value, unit: str = "") -> int | None:
    token = str(unit or "").strip().lower().replace("-", "").replace("_", "").replace(" ", "")
    if token in _MILLI_UNITS:
        return _milli_count(value, 1_000_000)
    if token in _LCAI_UNITS or not token:
        return _milli_wide(value, 1000)
    return None


def _milli_count(value, ceiling: float) -> int | None:
    if isinstance(value, bool) or value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if _cost_unread(number) or number > ceiling:
        return None
    return int(round(number))


def _milli_wide(value, ceiling: float) -> int | None:
    if isinstance(value, bool) or value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if _cost_unread(number) or number > ceiling:
        return None
    return int(round(number * 1000))


def _cost_unread(number: float) -> bool:
    """NaN, Infinity, and more than 12 integer digits are not a receipt cost."""
    if not math.isfinite(number) or number < 0:
        return True
    whole = format(number, "f").split(".", 1)[0]
    return len(whole) > 12


def account_from_body(body: dict | None) -> dict:
    """Spend, cap, or prepaid when the models payload includes them. Empty when it does not."""
    if not isinstance(body, dict):
        return {}
    sources = [body]
    for key in ("usage", "account", "billing"):
        extra = body.get(key)
        if isinstance(extra, dict):
            sources.append(extra)
    spend = cap = prepaid = None
    for src in sources:
        if spend is None:
            for key in ("spend", "spent", "spent_today", "cost", "total_cost"):
                spend = _milli_wide(src.get(key), 1_000_000)
                if spend is not None:
                    break
        if cap is None:
            for key in ("cap", "spend_cap", "limit", "daily_limit", "daily_cap"):
                cap = _milli_wide(src.get(key), 1_000_000)
                if cap is not None:
                    break
        if prepaid is None:
            for key in ("prepaid", "prepaid_balance", "balance"):
                prepaid = _milli_wide(src.get(key), 1_000_000)
                if prepaid is not None:
                    break
    out = {}
    if spend is not None:
        out["spend_milli"] = spend
    if cap is not None:
        out["cap_milli"] = cap
    if prepaid is not None:
        out["prepaid_milli"] = prepaid
    return out


class Lightchain:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        models: dict,
        timeout: float = CALL_TIMEOUT,
        transport: httpx.BaseTransport | None = None,
        sleeper: Callable[[float], None] = time.sleep,
    ):
        self.base_url = (base_url or "").rstrip("/")
        self.api_key = api_key or ""
        self.models = dict(models or {})
        self.timeout = timeout
        self.sleeper = sleeper
        self._transport = transport
        self.now = time.monotonic
        self.last_account: dict = {}
        self.pay_tested: list[str] | None = None
        self.live_ids = None
        self.live_fees: dict | None = None
        self.before_backup: Callable[[str], None] | None = None
        self._only = ""
        self.company = ""

    def model_for(self, job_type: str) -> str:
        key = "read" if job_type == "form" else job_type
        saved = self.models.get(key) or self.models.get("pay") or "auto"
        picked = automodel.order(job_type, saved, pay_tested=self.pay_tested, live_ids=self.live_ids)
        if picked:
            return picked[0]
        fallback = automodel.order(job_type, "auto", pay_tested=self.pay_tested, live_ids=self.live_ids)
        return fallback[0] if fallback else ""

    def chat(self, job_type: str, messages: list[dict], max_tokens: int = 256, require_json: bool = True) -> dict:
        if not self.api_key:
            raise LightchainError("No Lightchain key set yet. Add LIGHTCHAIN_API_KEY to your .env")
        key = "read" if job_type == "form" else job_type
        saved = self.models.get(key) or self.models.get("pay") or ""
        auto = automodel.is_auto(saved) or automodel.is_auto(self.models.get(key))
        forced = str(getattr(self, "_only", "") or "").strip()
        if forced:
            options = [forced]
        else:
            options = automodel.order(job_type, saved, pay_tested=self.pay_tested, live_ids=self.live_ids)
        if not options:
            if self.live_ids is not None:
                raise LightchainError(automodel.BUSY)
            if str(job_type) == "pay":
                raise LightchainError("Not tested for paying yet")
            raise LightchainError(automodel.BUSY)
        allow = automodel.allow_fallback(job_type, clicked=False)
        if not allow or forced:
            options = options[:1]
        else:
            options = options[:2]
        import promptbudget
        live_limits = getattr(self, "live_limits", None)
        max_tokens = promptbudget.clamp_max_tokens(options, max_tokens, live_limits)
        if not promptbudget.fits(messages, options, max_tokens, live_limits):
            raise LightchainError("That request is too big for the model.")
        spent = 0
        ids: list[str] = []
        jobs: list[dict] = []
        started = time.perf_counter()
        deadline = self.now() + float(self.timeout)
        for index, model in enumerate(options):
            if self.now() >= deadline:
                raise self._carry(LightchainError("Lightchain is slow right now", dropped=True), spent, ids, jobs)
            can_backup = allow and index == 0 and len(options) > 1
            if index:
                price_milli(model, self.live_fees)
                self._reserve_backup(model, spent, ids, jobs)
            else:
                price_milli(model, self.live_fees)
            model_deadline = deadline if index else min(deadline, self.now() + FIRST_MODEL_S)
            same_left = (PAY_TRIES - 1) if str(job_type) == "pay" else 0
            outcome = self._model(
                model, messages, max_tokens, require_json, deadline, model_deadline,
                can_backup, allow and len(options) == 1, allow and index == 0, spent, ids, jobs,
                same_left,
            )
            if outcome[0] == "backup":
                spent, ids, jobs = outcome[1], outcome[2], outcome[3]
                continue
            one = outcome[1]
            one["cost_milli"] = int(one.get("cost_milli") or 0)
            one["job_ids"] = _id_list(ids, one.get("job_id"))
            one["jobs"] = list(jobs)
            one["seconds"] = round(time.perf_counter() - started, 3)
            one["auto"] = auto
            one["job_type"] = job_type
            return one
        raise self._carry(LightchainError(automodel.BUSY), spent, ids, jobs)

    def _reserve_backup(self, model: str, spent: int, ids: list[str], jobs: list[dict]) -> None:
        hook = self.before_backup
        if hook is None:
            return
        try:
            hook(model)
        except LightchainError as exc:
            raise self._carry(exc, spent, ids, jobs) from exc

    def _carry(self, exc: LightchainError, spent: int, ids: list[str], jobs: list[dict]) -> LightchainError:
        if not int(exc.cost_milli or 0):
            exc.cost_milli = int(spent or 0)
        elif int(spent or 0) and int(exc.cost_milli or 0) < int(spent or 0):
            exc.cost_milli = int(spent or 0)
        merged = _id_list(ids, exc.job_id)
        exc.job_ids = merged
        if not exc.job_id and merged:
            exc.job_id = merged[-1]
        if jobs and not exc.model:
            exc.model = str(jobs[-1].get("model") or "")
        return exc

    def _note(self, jobs: list[dict], ids: list[str], model: str, job_id: str, cost: int) -> None:
        text = str(job_id or "").strip()
        billed = int(cost or 0)
        if not text and billed <= 0:
            return
        if text and text not in ids:
            ids.append(text)
        jobs.append({"model": model, "job_id": text, "cost_milli": billed})

    def _model(
        self,
        model: str,
        messages: list[dict],
        max_tokens: int,
        require_json: bool,
        deadline: float,
        model_deadline: float,
        can_backup: bool,
        retry_same: bool,
        json_retry: bool,
        spent: int,
        ids: list[str],
        jobs: list[dict],
        same_left: int = 0,
    ):
        """One model. 'ok' returns the answer. 'backup' means the next model may run."""
        json_tried = False
        server_tried = False
        waits = 0
        while True:
            if self.now() >= deadline or self.now() >= model_deadline:
                raise self._carry(LightchainError("Lightchain is slow right now", dropped=True, model=model), spent, ids, jobs)
            try:
                remaining = min(model_deadline, deadline) - self.now()
                one = self._one(model, messages, max_tokens, require_json, timeout=remaining)
            except LightchainError as exc:
                exc.model = exc.model or model
                cost = int(exc.cost_milli or 0)
                self._note(jobs, ids, model, exc.job_id, cost)
                spent += cost
                exc = self._carry(exc, spent, ids, jobs)
                if exc.local_busy or exc.message in {"Your Lightchain key is missing or wrong", "Fund your key"}:
                    raise exc
                if exc.status == 429:
                    if waits >= BUSY_WAITS:
                        raise self._carry(
                            LightchainError(
                                "Lightchain is busy. Wait a moment and try again.",
                                refused=True,
                                status=429,
                                model=model,
                            ),
                            spent, ids, jobs,
                        )
                    waits += 1
                    delay = max(0.0, float(exc.retry_after or 0))
                    if self.now() + delay >= min(model_deadline, deadline):
                        raise self._carry(
                            LightchainError(
                                "Lightchain is busy. Wait a moment and try again.",
                                refused=True,
                                status=429,
                                model=model,
                            ),
                            spent, ids, jobs,
                        )
                    self.sleeper(delay)
                    continue
                if self.now() >= deadline:
                    raise self._carry(LightchainError("Lightchain is slow right now", dropped=True, model=model), spent, ids, jobs)
                unusable = exc.dropped or exc.status >= 500
                bad_json = exc.message == "The model did not return JSON."
                if bad_json and require_json and json_retry and not json_tried and self.now() < model_deadline:
                    json_tried = True
                    continue
                if (unusable or bad_json) and can_backup and self.now() < deadline:
                    return ("backup", spent, ids, jobs)
                if unusable and retry_same and not server_tried and self.now() < model_deadline:
                    server_tried = True
                    continue
                if unusable and same_left > 0 and self.now() < model_deadline:
                    delay = PAY_WAIT
                    if self.now() + delay >= min(model_deadline, deadline):
                        raise exc
                    same_left -= 1
                    self._pause(delay, spent, ids, jobs, model)
                    continue
                raise exc
            content = str(one.get("content") or "").strip()
            cost = int(one.get("cost_milli") or 0)
            if content:
                self._note(jobs, ids, model, str(one.get("job_id") or ""), cost)
                one["cost_milli"] = cost + spent
                return ("ok", one)
            self._note(jobs, ids, model, str(one.get("job_id") or ""), cost)
            spent += cost
            if can_backup and self.now() < deadline:
                return ("backup", spent, ids, jobs)
            one["cost_milli"] = spent
            return ("ok", one)

    def _pause(self, delay: float, spent: int, ids: list[str], jobs: list[dict], model: str) -> None:
        """The short wait between two asks of the same pay model. Stop ends it."""
        holder = runabort.current()
        if holder is not None and holder.cancel.is_set():
            raise self._carry(LightchainError("Stopped.", model=model), spent, ids, jobs)
        self.sleeper(delay)
        if holder is not None and holder.cancel.is_set():
            raise self._carry(LightchainError("Stopped.", model=model), spent, ids, jobs)

    def _one(self, model: str, messages: list[dict], max_tokens: int, require_json: bool, timeout: float | None = None) -> dict:
        try:
            response = self._post(model, messages, max_tokens, timeout=timeout)
            try:
                data = response.json()
            except json.JSONDecodeError as exc:
                raise LightchainError("Lightchain returned something that was not JSON.") from exc
        except LightchainError:
            raise
        except Exception as exc:
            raise LightchainError("Lightchain is slow right now", dropped=True) from exc
        if not isinstance(data, dict):
            raise LightchainError("Lightchain returned something that was not JSON.")
        content = ""
        try:
            content = data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError):
            content = ""
        job_id = str(data.get("id") or data.get("job_id") or "")
        cost_milli = job_milli(model, data, self.live_fees)
        parsed = None
        if content:
            try:
                parsed = first_json(content)
            except LightchainError as exc:
                if require_json:
                    exc.job_id = job_id
                    exc.cost_milli = cost_milli
                    raise
        return {
            "ok": True,
            "model": model,
            "seconds": 0,
            "job_id": job_id,
            "cost_milli": cost_milli,
            "parsed": parsed,
            "content": content,
        }

    def models_list(self) -> list[dict]:
        if not self.api_key:
            raise LightchainError("No Lightchain key set yet. Add LIGHTCHAIN_API_KEY to your .env")
        url = self.base_url + "/models"
        headers = {"Authorization": "Bearer " + self.api_key}
        try:
            with httpx.Client(transport=self._transport, timeout=self.timeout) as client:
                response = client.get(url, headers=headers)
            self._raise_for_status(response)
            try:
                body = response.json()
            except json.JSONDecodeError as exc:
                raise LightchainError("Lightchain returned something that was not JSON.") from exc
        except LightchainError:
            raise
        except Exception as exc:
            raise LightchainError("Lightchain is slow right now", dropped=True) from exc
        if isinstance(body, list):
            rows = body
            body = {}
        elif not isinstance(body, dict):
            raise LightchainError("Lightchain returned something that was not JSON.")
        else:
            rows = body.get("data")
        self.last_account = account_from_body(body)
        import promptbudget
        out = []
        for row in rows or []:
            if not isinstance(row, dict):
                continue
            fee = row.get("fee")
            if fee is None and isinstance(row.get("pricing"), dict):
                fee = row["pricing"].get("fee") or row["pricing"].get("prompt")
            item = {"id": row.get("id") or "", "fee": fee}
            context = promptbudget.context_from_row(row)
            if context:
                item["context"] = context
            out.append(item)
        self.live_limits = {
            item["id"]: item["context"]
            for item in out
            if item.get("id") and item.get("context")
        }
        return out

    def _post(self, model: str, messages: list, max_tokens: int, timeout: float | None = None) -> httpx.Response:
        url = self.base_url + "/chat/completions"
        payload = {
            "model": model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": 0,
        }
        headers = {
            "Authorization": "Bearer " + self.api_key,
            "Content-Type": "application/json",
        }
        holder = runabort.current()
        cancel = holder.cancel if holder is not None else None
        limit = self.timeout if timeout is None else max(0.01, float(timeout))
        deadline = self.now() + limit
        company = str(self.company or "")
        _FLIGHT.acquire(company, cancel, deadline, self.now)
        client = None
        try:
            left = deadline - self.now()
            if left <= 0:
                raise LightchainError("Lightchain is slow right now", dropped=True, model=model)
            client = httpx.Client(transport=self._transport, timeout=left)
            if holder is not None:
                holder.track(client)
            if cancel is not None and cancel.is_set():
                raise LightchainError("Stopped.")
            response = client.post(url, headers=headers, json=payload)
        except LightchainError:
            raise
        except httpx.HTTPError as exc:
            if cancel is not None and cancel.is_set():
                raise LightchainError("Stopped.") from exc
            raise LightchainError("Lightchain is slow right now", dropped=True, model=model) from exc
        finally:
            if client is not None:
                if holder is not None:
                    holder.untrack(client)
                client.close()
            _FLIGHT.release(company)
        self._raise_for_status(response, model)
        return response

    def _raise_for_status(self, response: httpx.Response, model: str = "") -> None:
        code = response.status_code
        if code < 400:
            return
        text = response.text or ""
        job_id = _body_job(response)
        refused = 400 <= code < 500
        if code == 401:
            message = "Your Lightchain key is missing or wrong"
        elif code == 402 or "insufficient" in text.lower():
            message = "Fund your key"
        elif code == 429:
            message = "Lightchain is busy. Wait a moment and try again."
        else:
            message = "Lightchain could not run that job."
        cost = _error_cost(self, model, response, job_id)
        raise LightchainError(
            message,
            job_id=job_id,
            cost_milli=cost,
            refused=refused,
            status=code,
            retry_after=_retry_seconds(response) if code == 429 else 0.0,
            model=model,
        )


def _id_list(ids: list[str], extra) -> list[str]:
    found = [str(item) for item in ids if str(item or "").strip()]
    text = str(extra or "").strip()
    if text and text not in found:
        found.append(text)
    return found


def _retry_seconds(response: httpx.Response) -> float:
    raw = response.headers.get("retry-after", "")
    try:
        seconds = float(str(raw).strip())
    except (TypeError, ValueError):
        return 0.0
    if seconds < 0:
        return 0.0
    if seconds > 60:
        return 60.0
    return seconds


def _error_cost(client: Lightchain, model: str, response: httpx.Response, job_id: str) -> int:
    """Receipt cost when the body has one. A job id with no receipt uses that model's fee."""
    data = None
    try:
        body = response.json()
        if isinstance(body, dict):
            data = body
    except Exception:
        data = None
    found = _usage_milli(data)
    if found is not None:
        return found
    if not str(job_id or "").strip() or not model:
        return 0
    try:
        return price_milli(model, client.live_fees)
    except LightchainError:
        return 0


def _body_job(response: httpx.Response) -> str:
    try:
        data = response.json()
    except Exception:
        return ""
    if not isinstance(data, dict):
        return ""
    nested = data.get("error")
    if isinstance(nested, dict):
        found = nested.get("id") or nested.get("job_id")
        if found:
            return str(found)
    return str(data.get("id") or data.get("job_id") or "")


def _reject_number(_text):
    raise ValueError("number")


def first_json(text: str):
    """Workers sometimes double-send. Keep the first JSON object only."""
    start = text.find("{")
    if start < 0:
        raise LightchainError("The model did not return JSON.")
    try:
        obj, _end = json.JSONDecoder(parse_constant=_reject_number).raw_decode(text[start:])
    except (json.JSONDecodeError, ValueError) as exc:
        raise LightchainError("The model did not return JSON.") from exc
    if not isinstance(obj, dict):
        raise LightchainError("The model did not return JSON.")
    return obj
