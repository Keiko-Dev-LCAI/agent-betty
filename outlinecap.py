"""One size for a page outline. The add-on uses the same numbers in extension/page.js."""

from __future__ import annotations

BUTTONS = 200
FIELDS = 80
CELLS = 200
TEXT = 200
HEADINGS = 40
LINES = 200
FRAMES = 20
OPTIONS = 40
CHARS = 200

_LISTS = {
    "buttons": BUTTONS,
    "fields": FIELDS,
    "cells": CELLS,
    "text": TEXT,
    "headings": HEADINGS,
    "lines": LINES,
    "frames": FRAMES,
}
_STRINGS = ("text", "label", "value", "name", "aria", "href", "title")


def _clip(value: str, trimmed: list[bool]) -> str:
    text = str(value or "")
    if len(text) <= CHARS:
        return text
    trimmed[0] = True
    return text[:CHARS]


def bound_outline(data: dict) -> dict:
    """Cut lists and strings. A cut outline is marked trimmed."""
    if not isinstance(data, dict):
        return data
    trimmed = [False]
    for key, limit in _LISTS.items():
        rows = data.get(key)
        if not isinstance(rows, list):
            continue
        if len(rows) > limit:
            data[key] = rows[:limit]
            trimmed[0] = True
        for index, row in enumerate(data[key]):
            if isinstance(row, str):
                data[key][index] = _clip(row, trimmed)
            else:
                _clip_row(row, trimmed)
    if trimmed[0]:
        data["trimmed"] = True
    return data


def _clip_row(row, trimmed: list[bool]) -> None:
    if isinstance(row, str):
        return
    if not isinstance(row, dict):
        return
    for key in _STRINGS:
        if key in row and isinstance(row[key], str):
            row[key] = _clip(row[key], trimmed)
    options = row.get("options")
    if not isinstance(options, list):
        return
    if len(options) > OPTIONS:
        row["options"] = options[:OPTIONS]
        trimmed[0] = True
    row["options"] = [_clip(item, trimmed) if isinstance(item, str) else item for item in row["options"]]
