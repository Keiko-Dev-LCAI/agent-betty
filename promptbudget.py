"""How much text one model call may send.

The live model list was not read while this was written. When a row does
include a context size, the first of these fields is the limit, and that
number covers the prompt plus the answer: max_model_len, context_length,
max_context_length.

When the list has no such field, the limit is Lightscan's published Max
tokens: gemma4:26b 8192, mistral-small:24b 4096. Any other model uses
4096, the smaller of those two, until its own number is known.

Counts use tiktoken cl100k_base (MIT). Gemma and Mistral do not share that
tokenizer, so a count is treated as 1.15 times the tiktoken count. That
15 percent is the safety factor.
"""

import math

SAFETY = 1.15
MARGIN = 64
UNKNOWN = 4096
# A schema miss is asked again with this note. The excerpt cap leaves room for it.
RETRY_NOTE = "That reply does not fit. " + ("x" * 240)
PUBLISHED = {
    "gemma4:26b": 8192,
    "mistral-small:24b": 4096,
}
FIELDS = ("max_model_len", "context_length", "max_context_length")
_encoder = None


def _encoder_for():
    global _encoder
    if _encoder is None:
        import tiktoken
        _encoder = tiktoken.get_encoding("cl100k_base")
    return _encoder


def counted(text: str) -> int:
    """Safety-adjusted tokens. A prompt fits when this is within the budget."""
    raw = len(_encoder_for().encode(str(text or "")))
    return math.ceil(raw * SAFETY)


def context_from_row(row) -> int | None:
    if not isinstance(row, dict):
        return None
    sources = [row]
    meta = row.get("meta")
    if isinstance(meta, dict):
        sources.append(meta)
    for source in sources:
        for key in FIELDS:
            try:
                number = int(source.get(key))
            except (TypeError, ValueError):
                continue
            if number > 0:
                return number
    return None


def limit_for(model: str, live=None) -> int:
    name = str(model or "")
    if isinstance(live, dict) and name in live:
        try:
            number = int(live[name])
        except (TypeError, ValueError):
            number = 0
        if number > 0:
            return number
    return PUBLISHED.get(name, UNKNOWN)


def smallest(models, live=None) -> int:
    names = [str(item) for item in (models or []) if str(item)]
    if not names:
        return min(PUBLISHED.values())
    return min(limit_for(name, live) for name in names)


def clamp_max_tokens(models, requested, live=None) -> int:
    """The answer size never exceeds the smaller model's limit."""
    room = max(1, smallest(models, live) - MARGIN)
    try:
        asked = int(requested)
    except (TypeError, ValueError):
        asked = 256
    if asked < 1:
        asked = 1
    return min(asked, room)


def input_budget(models, max_tokens, live=None) -> int:
    """Safety-adjusted tokens the prompt may use for these models."""
    cap = smallest(models, live)
    answer = clamp_max_tokens(models, max_tokens, live)
    return max(0, cap - answer - MARGIN)


def message_text(messages) -> str:
    parts = []
    for message in messages or []:
        content = message.get("content") if isinstance(message, dict) else ""
        if isinstance(content, str):
            parts.append(content)
        elif isinstance(content, list):
            for block in content:
                if isinstance(block, str):
                    parts.append(block)
                elif isinstance(block, dict) and isinstance(block.get("text"), str):
                    parts.append(block["text"])
    return "\n".join(parts)


def fits(messages, models, max_tokens, live=None) -> bool:
    budget = input_budget(models, max_tokens, live)
    return counted(message_text(messages)) <= budget


def fit_lines(lines, budget: int) -> str:
    """Keep whole lines from the front. Nothing is cut in the middle."""
    kept = []
    for line in lines or []:
        trial = "\n".join(kept + [str(line)]) if kept else str(line)
        if counted(trial) > budget:
            break
        kept.append(str(line))
    return "\n".join(kept)


def chars_that_fit(room: int) -> int:
    """How many digit characters fit in this many counted tokens.

    A digit is one token, and the safety factor makes it more than one
    counted token. Multiplying the room by three packed an excerpt past
    the budget, and the call was refused before any model ran.
    """
    if room < 1:
        return 0
    lo = 0
    hi = room
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if counted("0" * mid) <= room:
            lo = mid
        else:
            hi = mid - 1
    return lo


def excerpt_chars(reserve: str, models, max_tokens, live=None) -> int:
    """Characters the browser may pack after the reserved prompt text."""
    room = input_budget(models, max_tokens, live) - counted(reserve) - counted(RETRY_NOTE)
    if room < 1:
        return 0
    return min(12000, chars_that_fit(room))
