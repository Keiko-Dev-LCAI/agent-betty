"""Reject easy payment and login PINs. The PIN itself is never stored."""


def pin_is_weak(pin: str) -> bool:
    text = str(pin or "")
    if not text.isdigit() or not 4 <= len(text) <= 12:
        return True
    if len(set(text)) == 1:
        return True
    if len(text) == 4 and text[:2] in {"19", "20"}:
        return True
    steps = [int(text[index + 1]) - int(text[index]) for index in range(len(text) - 1)]
    if steps and (all(step == 1 for step in steps) or all(step == -1 for step in steps)):
        return True
    return False
