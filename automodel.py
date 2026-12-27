"""One model order for every AI job.

AI_MODEL_ORDER is a comma list, best first. When it is unset the order is
gemma4:26b, then mistral-small:24b. Pay uses only pay-tested models.

On 2026-12-20 a live test sent 10 new date and JSON questions, one at a time,
through the Lightchain API (temperature 0, Betty-style system prompt). Right
answers: gemma4:26b 10/10, qwen3.6:27b 9/10, mistral-small:24b 7/10. No blank
answers or timeouts. gemma4:26b had one HTTP 500 in about 17 calls, and
qwen3.6:27b had one. Published that day: gemma4:26b 0.04 LCAI and 8192 tokens
on 2 nodes, mistral-small:24b 0.05 LCAI and 4096 tokens on 3 nodes. The key
allows 4 jobs in flight.

Pay-tested on the sample biller, 3/3 on 2026-12-15: mistral-small:24b and
qwen3.6:27b. gemma4:26b is not pay-tested.
"""

import os

DEFAULT_ORDER = ("gemma4:26b", "mistral-small:24b")
PAY_TESTED = ("mistral-small:24b", "qwen3.6:27b")
BUSY = "Lightchain is busy, try again in a few minutes."


def model_order() -> list[str]:
    """The order every job uses. An empty variable keeps the default."""
    raw = os.environ.get("AI_MODEL_ORDER")
    if raw is None or not str(raw).strip():
        return list(DEFAULT_ORDER)
    return [part.strip() for part in str(raw).split(",") if part.strip()]


def is_auto(value) -> bool:
    return str(value or "").strip().lower() in {"", "auto", "auto (recommended)"}


def resolve_saved(value) -> str:
    """Empty or Auto stays Auto. A saved model name stays that name."""
    text = str(value or "").strip()
    if is_auto(text):
        return "auto"
    return text


def allow_fallback(job_type: str, clicked: bool = False) -> bool:
    """A pay step never tries a second model. Other jobs may try once, before any action."""
    if clicked or str(job_type or "") == "pay":
        return False
    return True


def order(job_type: str, saved, pay_tested=None, live_ids=None) -> list[str]:
    """Models this job may call, best first. An owner pick is the only entry."""
    job = "read" if job_type == "form" else str(job_type or "chat")
    rank = model_order()
    tested = [str(name) for name in (pay_tested if pay_tested is not None else PAY_TESTED) if str(name)]
    live = None if live_ids is None else {str(name) for name in live_ids}
    pick = "" if is_auto(saved) else str(saved or "").strip()
    if pick:
        if job == "pay" and pick not in set(tested):
            return []
        if live is not None and pick not in live:
            return []
        return [pick]
    if job == "pay":
        names = [name for name in rank if name in set(tested)]
        # The built-in order does not name every pay-tested model. Those stay
        # later pay choices only while AI_MODEL_ORDER is unset. A set order
        # is that list, filtered to models already tested for pay.
        raw = os.environ.get("AI_MODEL_ORDER")
        if raw is None or not str(raw).strip():
            for name in tested:
                if name not in names:
                    names.append(name)
    else:
        names = list(rank)
    if live is not None:
        names = [name for name in names if name in live]
    return names


def label(model: str, auto: bool) -> str:
    name = str(model or "")
    if auto and name:
        return f"{name} (Auto)"
    return name
