"""Plain setup flags for one business. No company content is stored here."""

from __future__ import annotations

import json

STEPS = (1, 2, 3, 4, 5)
OWNER_ONLY = (2, 3, 5)


def blank() -> dict:
    flags = {str(step): 0 for step in STEPS}
    flags["dismissed"] = 0
    flags["pays"] = 0
    return flags


def done_all() -> dict:
    flags = {str(step): 1 for step in STEPS}
    flags["dismissed"] = 0
    flags["pays"] = 0
    return flags


def parse(raw) -> dict:
    flags = blank()
    if not raw:
        return flags
    try:
        loaded = json.loads(raw) if isinstance(raw, str) else dict(raw)
    except (TypeError, ValueError):
        return flags
    if not isinstance(loaded, dict):
        return flags
    for step in STEPS:
        flags[str(step)] = 1 if loaded.get(str(step)) in (1, True, "1") else 0
    flags["dismissed"] = 1 if loaded.get("dismissed") in (1, True, "1") else 0
    flags["pays"] = 1 if loaded.get("pays") in (1, True, "1") else 0
    return flags


def dumps(flags: dict) -> str:
    return json.dumps(parse(flags), separators=(",", ":"))


def apply(raw, action: str, step: int | None) -> tuple[dict, str, str]:
    """Return the new flags, the log action, and the log target.

    Skip changes nothing and is not logged. A bad action raises ValueError.
    """
    flags = parse(raw)
    action = str(action or "")
    if action == "dismiss":
        flags["dismissed"] = 1
        return flags, "setup_dismissed", ""
    if action == "finish":
        for number in STEPS:
            flags[str(number)] = 1
        return flags, "setup_step_done", "all"
    if action == "pays":
        flags["pays"] = 1
        return flags, "setup_pays_ack", ""
    if action not in {"done", "skip"}:
        raise ValueError("bad action")
    if step not in STEPS:
        raise ValueError("bad step")
    if action == "skip":
        return flags, "", ""
    flags[str(step)] = 1
    return flags, "setup_step_done", str(step)


def public(raw, role: str) -> dict:
    flags = parse(raw)
    owner = role == "owner"
    visible = list(STEPS) if owner else [step for step in STEPS if step not in OWNER_ONLY]
    done = sum(flags[str(step)] for step in STEPS)
    dismissed = bool(flags["dismissed"])
    steps = {str(step): flags[str(step)] for step in visible} if owner else {}
    return {
        "needed": owner and not dismissed and done < len(STEPS),
        "steps": steps,
        "done": done,
        "total": len(STEPS),
        "dismissed": dismissed,
        "pays": bool(flags["pays"]),
        "owner_only": list(OWNER_ONLY),
    }
