"""One identity for a repeated invoice: same vendor, same invoice key, inside the window."""

from datetime import date


def day_gap(left, right):
    try:
        start = date.fromisoformat(str(left or "")[:10])
        end = date.fromisoformat(str(right or "")[:10])
    except ValueError:
        return None
    return abs((end - start).days)


def same_saved_bills(rows, *, vendor: str, identity: str, due: str, skip_id: str, window: int, identity_of, vendor_of, due_of, id_of) -> list:
    """Rows that are the same bill. A missing date does not hide a match."""
    if not vendor or not identity:
        return []
    found = []
    for other in rows:
        other_id = str(id_of(other) or "")
        if skip_id and other_id == skip_id:
            continue
        if str(vendor_of(other) or "") != vendor:
            continue
        other_identity = str(identity_of(other) or "")
        if not other_identity or other_identity != identity:
            continue
        gap = day_gap(due, due_of(other))
        if gap is not None and gap > window:
            continue
        found.append(other)
    return found
