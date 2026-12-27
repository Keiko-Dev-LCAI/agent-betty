"""Pay-step actions shared by the practice model and the live model."""

from __future__ import annotations

import json

from pydantic import ValidationError

from lightchain import CALL_TIMEOUT, LightchainError
from replymodels import PageStep

ACTIONS = {"type", "click", "wait", "ask_user", "done", "fail"}
SECRETS = {"username", "password", "code"}


def validate_action(obj) -> tuple[dict | None, str]:
    """The page-step rules live on PageStep. This is the wrapper practice still calls."""
    if not isinstance(obj, dict):
        return None, "The model reply was not a pay action."
    try:
        row = PageStep.model_validate(obj)
    except ValidationError:
        return None, "The model reply was not a pay action."
    return row.model_dump(), ""


TIMEOUT_WHY = f"The AI worker didn't answer in {int(CALL_TIMEOUT)} s. Nothing was clicked."
EMPTY_WHY = "The AI worker sent an empty reply. Nothing was clicked."
UNCLEAR_WHY = "The AI worker's reply was not a clear answer. Nothing was clicked."


def plain_reason(message: str, job_id: str = "") -> tuple[str, bool]:
    """User-facing sentence. A timeout, a drop, or a job id is not tried again."""
    text = message or ""
    low = text.lower()
    if "slow right now" in low or "didn't answer" in low or "timed out" in low:
        sentence = TIMEOUT_WHY
    elif "json" in low or "pay action" in low:
        sentence = UNCLEAR_WHY
    elif "empty" in low or not text.strip():
        sentence = EMPTY_WHY
    else:
        return text, False
    if job_id:
        sentence = f"{sentence} Job {job_id}."
    return sentence, False


def _fail(why: str, job_id: str, *, status: int | None = None, model: str = "", reached: bool = True) -> dict:
    row = {"action": "fail", "ref": "", "text": "", "why": why, "ai_job": True, "job_id": job_id}
    if status is not None:
        row["status"] = int(status or 0)
        row["model"] = str(model or "")
        row["reached"] = bool(reached)
    return row


def _page_refs(messages: list) -> set[str] | None:
    """Refs in an outline the caller already put in the messages. None if none was sent."""
    found = None
    for row in messages or []:
        if not isinstance(row, dict):
            continue
        content = row.get("content")
        if not isinstance(content, str) or not content.strip():
            continue
        try:
            body = json.loads(content)
        except (json.JSONDecodeError, TypeError, ValueError):
            continue
        if not isinstance(body, dict) or "outline" not in body:
            continue
        outline = body.get("outline")
        if not isinstance(outline, dict):
            return None
        refs: set[str] = set()
        for key in ("buttons", "fields", "links"):
            for item in outline.get(key) or []:
                if not isinstance(item, dict):
                    continue
                ref = str(item.get("ref") or "").strip()
                if ref:
                    refs.add(ref)
        found = refs
    return found


def decide(client, messages: list[dict], job_type: str = "pay") -> dict:
    """A schema miss is asked once more. A timeout or a drop is not."""
    from checkedchat import complete

    refs = _page_refs(messages)
    context = {"refs": refs} if refs is not None else None
    try:
        result = complete(
            client,
            job_type,
            messages,
            max_tokens=256,
            require_json=False,
            response_model=PageStep,
            context=context,
        )
    except LightchainError as exc:
        if exc.message == "Stopped.":
            return _fail("Stopped.", "")
        why, _retry = plain_reason(exc.message, exc.job_id or "")
        # A dropped call or a 5xx may pass. A 4xx was answered and is not that case.
        reached = not (bool(exc.dropped) or int(exc.status or 0) >= 500)
        return _fail(why, exc.job_id or "", status=int(exc.status or 0), model=exc.model or "", reached=reached)
    job_id = str(result.get("job_id") or "")
    if result.get("validated") and isinstance(result.get("parsed"), dict):
        action = dict(result["parsed"])
        action["ai_job"] = True
        action["job_id"] = job_id
        action["model"] = str(result.get("model") or "")
        action["auto"] = bool(result.get("auto"))
        return action
    if result.get("had_text"):
        why, _retry = plain_reason("The model reply was not a pay action.", job_id)
    else:
        why, _retry = plain_reason("empty", job_id)
    return _fail(why, job_id)
