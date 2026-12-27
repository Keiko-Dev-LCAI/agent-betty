"""Team inbox. The server stores ciphertext, member ids, and Betty event ids."""

PUSH_TEXT = "Agent Betty: you have a new message."
EVENT_TYPES = ("approved", "paid", "needs_review", "policy", "autopay", "pin_locked", "setup")
POST_FIELDS = {"channel", "recipient_id", "iv", "ciphertext", "copy_iv", "copy_cipher"}


def event_ids(raw: dict) -> tuple[str, str, str]:
    """Keep type, bill id, and run id. Drop every other field."""
    kind = str((raw or {}).get("type") or "").strip()
    if kind not in EVENT_TYPES:
        raise ValueError("type")
    bill = str((raw or {}).get("bill_id") or "").strip()
    run = str((raw or {}).get("run_id") or "").strip()
    if bill and not _token(bill):
        raise ValueError("bill")
    if run and not _token(run):
        raise ValueError("run")
    return kind, bill, run


def mute_list(raw) -> list[str]:
    incoming = raw if isinstance(raw, list) else []
    out = []
    for item in incoming:
        kind = str(item or "").strip()
        if kind in EVENT_TYPES and kind not in out:
            out.append(kind)
    return out


def _token(value: str) -> bool:
    if len(value) < 1 or len(value) > 80:
        return False
    return all(ch.isalnum() or ch in "-_" for ch in value)
