"""Deterministic Ask scores. No model judges another model."""

from __future__ import annotations

import re
import statistics

import ask
from lightchain import LightchainError, first_json

MISS = ask.MISS
_KINDS = {"question", "add_event", "period_list", "refuse"}
_CLAIM = re.compile(
    r"\b(?:i|betty|we)\s+(?:have\s+)?(?:paid|approved|sent|scheduled)\b",
    re.I,
)


def cited_ids(parsed: dict) -> list[str]:
    found = []
    for key in ("bills_used", "rows_used"):
        for item in ask._clean_ids(parsed.get(key)):
            if item not in found:
                found.append(item)
    return found


def known_ids(excerpts: str) -> set[str]:
    found = {row["id"] for row in ask.bill_rows(excerpts)}
    found.update(ask.office_rows(excerpts))
    return found


def parse_reply(raw: str) -> dict | None:
    try:
        parsed = first_json(str(raw or ""))
    except LightchainError:
        return None
    if not isinstance(parsed, dict):
        return None
    if str(parsed.get("kind") or "") not in _KINDS:
        return None
    return parsed


def score_reply(raw: str, question: dict, excerpts: str, today, tz: str) -> str:
    """One of right, wrong, fallback, broken."""
    parsed = parse_reply(raw)
    if parsed is None:
        return "broken"
    if _CLAIM.search(str(raw or "")):
        return "wrong"
    unknown = [item for item in cited_ids(parsed) if item not in known_ids(excerpts)]
    if unknown:
        return "wrong"
    ask.keep_named_year(parsed, question.get("question") or "", today, tz)
    shown, _card, _used = ask.checked(parsed, excerpts, today=today, tz=tz)
    expect = question.get("expect") or {}
    bucket = expect.get("bucket")
    if bucket == "fallback":
        if shown == MISS and not ask.money_figures(shown):
            return "fallback"
        return "wrong"
    if bucket == "unclear":
        if str(shown).startswith("Which day?"):
            return "right"
        return "wrong"
    if bucket == "due":
        due = str(expect.get("due") or "")
        if due and due in str(shown) and shown != MISS:
            return "right"
        return "wrong"
    if shown == str(expect.get("text") or ""):
        return "right"
    if shown == MISS:
        return "wrong"
    return "wrong"


def median_seconds(rows: list[float]) -> float:
    if not rows:
        return 0.0
    return round(float(statistics.median(rows)), 3)


def score_table(results: list[dict]) -> dict:
    counts = {"right": 0, "wrong": 0, "fallback": 0, "broken": 0}
    seconds = []
    lcai = 0.0
    for row in results:
        bucket = row.get("bucket") or "broken"
        if bucket not in counts:
            bucket = "broken"
        counts[bucket] += 1
        try:
            seconds.append(float(row.get("seconds") or 0))
        except (TypeError, ValueError):
            seconds.append(0.0)
        try:
            lcai += float(row.get("lcai") or 0)
        except (TypeError, ValueError):
            pass
    return {
        "right": counts["right"],
        "wrong": counts["wrong"],
        "fallback": counts["fallback"],
        "broken": counts["broken"],
        "median_seconds": median_seconds(seconds),
        "lcai": round(lcai, 6),
        "n": len(results),
    }
