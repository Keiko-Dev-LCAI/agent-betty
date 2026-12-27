"""One door for a Lightchain chat.

A typed reply is checked against its schema. The words sent are the caller's
words. A library must not add a schema essay or a second instruction: those
words made a sample pay name a control that was not on the page. A schema
miss is asked once more with the reason, then the caller gets an empty parse.
Practice clients and test fakes that are not a Lightchain client stay on one
chat() call. Prose calls pass through with no schema, so they are not asked
twice. Two JSON objects in one reply are cut to the first object.
"""

from __future__ import annotations

from pydantic import ValidationError

from lightchain import Lightchain, LightchainError, first_json


def _unwrap(client):
    seen = client
    for _ in range(6):
        if isinstance(seen, Lightchain):
            return seen
        inner = getattr(seen, "inner", None)
        if inner is None or inner is seen:
            return None
        seen = inner
    return None


def _text_only(messages) -> bool:
    if not isinstance(messages, list):
        return False
    for row in messages:
        if not isinstance(row, dict) or not isinstance(row.get("content"), str):
            return False
    return True


def _pack(result: dict, parsed, validated: bool, calls: int, had_text: bool) -> dict:
    out = dict(result)
    out["parsed"] = parsed
    out["validated"] = validated
    out["calls"] = calls
    out["had_text"] = had_text
    if not validated:
        out["content"] = ""
    return out


def _local_parse(result: dict, response_model, context) -> dict:
    content = str(result.get("content") or "")
    had_text = bool(content.strip())
    raw = result.get("parsed") if isinstance(result.get("parsed"), dict) else None
    if raw is None and content:
        try:
            raw = first_json(content)
        except LightchainError:
            raw = None
    if response_model is None:
        return _pack(result, raw, True, 1, had_text)
    try:
        if not isinstance(raw, dict):
            raise ValueError("no object")
        parsed = response_model.model_validate(raw, context=context or None).model_dump(by_alias=True)
    except (ValidationError, ValueError, TypeError):
        return _pack(result, None, False, 1, had_text)
    return _pack(result, parsed, True, 1, had_text)


def _short_reason(exc: BaseException) -> str:
    if isinstance(exc, ValidationError):
        bits = []
        for err in exc.errors():
            msg = str(err.get("msg") or "")
            if msg.startswith("Value error, "):
                msg = msg[len("Value error, "):]
            msg = " ".join(msg.split())
            if msg and msg not in bits:
                bits.append(msg)
        text = "; ".join(bits)
    else:
        text = " ".join(str(exc).split())
    return text[:240] or "The reply did not fit."


def _read_reply(result: dict):
    content = str(result.get("content") or "")
    raw = result.get("parsed") if isinstance(result.get("parsed"), dict) else None
    if raw is None and content.strip():
        try:
            raw = first_json(content)
        except LightchainError:
            raw = None
    return raw


def _retry_messages(messages: list, previous: str, reason: str) -> list:
    sent = [dict(row) for row in messages]
    if previous.strip():
        sent.append({"role": "assistant", "content": previous})
    sent.append({"role": "user", "content": "That reply does not fit. " + reason})
    return sent


def _instructor(client, job_type: str, messages: list, response_model, max_tokens: int, context, retry_model=None) -> dict:
    """Send the caller's words. A schema miss is asked once, with the reason.

    retry_model is the form for that second try. Callers that omit it keep the
    same form, then the next model. Ask passes the smallest form and stops there.
    """
    paid: list[dict] = []

    def once(sent: list) -> dict:
        result = client.chat(job_type, sent, max_tokens=max_tokens, require_json=False)
        if not isinstance(result, dict):
            result = {"content": "", "parsed": None, "job_id": "", "cost_milli": 0, "model": ""}
        paid.append(result)
        return result

    def once_or_skip(sent: list) -> dict | None:
        """A retry that does not fit is skipped. The first call's error still stands."""
        try:
            return once(sent)
        except LightchainError as exc:
            if "too big for the model" not in str(getattr(exc, "message", "") or ""):
                raise
            return None

    def accept(result: dict, model):
        raw = _read_reply(result)
        if not isinstance(raw, dict):
            return None, ValueError("no object")
        try:
            parsed = model.model_validate(raw, context=context or None).model_dump(by_alias=True)
        except (ValidationError, ValueError, TypeError) as exc:
            return None, exc
        return parsed, None

    first = once([dict(row) for row in messages])
    parsed, err = accept(first, response_model)
    if err is None:
        packed = _pack(first, parsed, True, 1, bool(str(first.get("content") or "").strip()))
        packed["cost_milli"] = int(first.get("cost_milli") or 0)
        packed["job_ids"] = _job_ids(paid)
        return packed
    reason = _short_reason(err)
    second = once_or_skip(_retry_messages(messages, str(first.get("content") or ""), reason))
    if second is None:
        second = once_or_skip(_retry_messages(messages, "", reason))
    if second is None:
        packed = _pack(first, None, False, 1, bool(str(first.get("content") or "").strip()))
        packed["cost_milli"] = int(first.get("cost_milli") or 0)
        packed["job_ids"] = _job_ids(paid)
        packed["model"] = str(first.get("model") or "")
        return packed
    second_model = retry_model or response_model
    parsed, err = accept(second, second_model)
    if err is not None and retry_model is None:
        third = _backup_call(client, job_type, messages, max_tokens, str(second.get("content") or ""), _short_reason(err))
        if third is not None:
            paid.append(third)
            parsed, err = accept(third, response_model)
            second = third
    had_text = any(str(row.get("content") or "").strip() for row in paid)
    packed = _pack(second, parsed if err is None else None, err is None, len(paid), had_text)
    packed["cost_milli"] = sum(int(row.get("cost_milli") or 0) for row in paid)
    packed["job_ids"] = _job_ids(paid)
    packed["model"] = str(second.get("model") or "")
    return packed


def _job_ids(rows: list[dict]) -> list[str]:
    found: list[str] = []
    for row in rows:
        for item in row.get("job_ids") or []:
            text = str(item or "").strip()
            if text and text not in found:
                found.append(text)
        one = str(row.get("job_id") or "").strip()
        if one and one not in found:
            found.append(one)
    return found


def _backup_call(client, job_type: str, messages: list, max_tokens: int, previous: str, reason: str):
    """After the schema retry still fails, ask the next model once. Pay never does."""
    import automodel

    live = _unwrap(client)
    if live is None or not automodel.allow_fallback(job_type, clicked=False):
        return None
    models = getattr(live, "models", None)
    if not isinstance(models, dict) or not models:
        return None
    key = "read" if job_type == "form" else job_type
    saved = models.get(key) or models.get("pay") or ""
    options = automodel.order(
        job_type, saved,
        pay_tested=getattr(live, "pay_tested", None),
        live_ids=getattr(live, "live_ids", None),
    )
    if len(options) < 2:
        return None
    live._only = options[1]
    try:
        try:
            result = client.chat(
                job_type,
                _retry_messages(messages, previous, reason),
                max_tokens=max_tokens,
                require_json=False,
            )
        except LightchainError as exc:
            if "too big for the model" not in str(getattr(exc, "message", "") or ""):
                raise
            return None
    finally:
        live._only = ""
    if not isinstance(result, dict):
        return {"content": "", "parsed": None, "job_id": "", "cost_milli": 0, "model": options[1]}
    return result


def complete(
    client,
    job_type: str,
    messages: list,
    max_tokens: int = 256,
    require_json: bool = False,
    response_model=None,
    context: dict | None = None,
    retry_model=None,
) -> dict:
    """Chat once, or once more after a schema error. Never more than two calls.

    retry_model defaults to none, so pay, review, and briefing keep today's retry.
    """
    live = _unwrap(client) is not None
    if response_model is None or not live or not _text_only(messages):
        result = client.chat(job_type, messages, max_tokens=max_tokens, require_json=require_json)
        if not isinstance(result, dict):
            result = {"content": "", "parsed": None, "job_id": "", "cost_milli": 0, "model": ""}
        if response_model is None:
            packed = dict(result)
            packed["calls"] = 1
            packed["validated"] = True
            packed["had_text"] = bool(str(result.get("content") or "").strip())
            return packed
        return _local_parse(result, response_model, context)
    return _instructor(client, job_type, messages, response_model, max_tokens, context, retry_model)
