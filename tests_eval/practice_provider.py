"""Promptfoo provider for the practice AI. It never calls the network."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import ask


def call_api(prompt, options, context):
    del prompt, options
    variables = (context or {}).get("vars") or {}
    text = ask.practice_answer("data", variables.get("excerpts") or "")
    return {
        "output": text,
        "cost": 0,
        "tokenUsage": {"total": 0, "prompt": 0, "completion": 0},
    }
