"""A sale or a retirement. The server keeps the place and decides every step."""

from __future__ import annotations

OUTSIDE = (
    ("hosting", "The hosting account (Railway) and its payment card. The buyer needs the account that keeps this copy online."),
    ("chain", "A new Lightchain key from the new owner's own wallet, with LCAI added, and the old key cancelled. The old key can still spend if it is left on."),
    ("address", "The web address. People and vendors still open the old address until it moves."),
    ("cards", "Cards and bank accounts saved at vendors. Those stay with the old owner until you change them on each site."),
)

NORMAL_KINDS = frozenset({"profile", "vendor", "bill", "file", "receipt", "history", "contact"})

DONE_BACKUPS = "Backup files made before today can still be opened with the previous owner's wallet."
DONE_PASSWORDS = "The previous owner has seen the old passwords."
ASK_NEXT = "Name who takes over for you."
NOT_READY = "Finish the list and the three opens before you remove the previous owner."
SELLER_SEAL = "Open these with the new owner's own key."
NO_KEY = "The previous owner has not saved a key."


class HandoverError(Exception):
    def __init__(self, message: str, status: int = 403):
        self.message = message
        self.status = status


def login_sentence(host: str) -> str:
    name = str(host or "").strip() or "saved login"
    return f"Vendor login for {name}. Set a new password and the phone number that gets the codes."


def helper_sentence(kind: str) -> str:
    if str(kind or "") == "connection":
        return "A website or X connection saved here. The new owner connects it again."
    return "A helper account saved here. The new owner sets it up again."


def outside_items(logins, helpers=None) -> list[dict]:
    """Vendor names come from the saved login host. A password is never included."""
    items = [{"id": key, "sentence": sentence} for key, sentence in OUTSIDE]
    rows = list(logins or [])
    if not rows:
        items.append({"id": "logins-none", "sentence": "No vendor login is saved here."})
    else:
        for row in rows:
            login_id = str(row.get("login_id") or "").strip()
            if not login_id:
                continue
            items.append({"id": "login:" + login_id, "sentence": login_sentence(str(row.get("host") or ""))})
        if len(items) == len(OUTSIDE):
            items.append({"id": "logins-none", "sentence": "No vendor login is saved here."})
    for row in list(helpers or []):
        helper_id = str(row.get("id") or "").strip()
        if not helper_id:
            continue
        items.append({"id": "helper:" + helper_id, "sentence": helper_sentence(str(row.get("kind") or ""))})
    return items


def split_ticks(raw: str) -> list[str]:
    return [part for part in str(raw or "").split(",") if part]


def place(opened: bool, buyer_active: bool, ticks, item_ids, proved: bool, done: bool) -> str:
    if not opened:
        return "none"
    if done:
        return "done"
    if not buyer_active:
        return "join"
    needed = {str(item) for item in item_ids}
    have = {str(item) for item in ticks}
    if not needed or not needed.issubset(have):
        return "outside"
    if not proved:
        return "proof"
    return "finish"


def proof_sentence(record_kind: str, login_kind: str, note_kind: str, note_audience: str, sealer: str, buyer_key: str, seller_key: str) -> str:
    seller = str(seller_key or "").strip()
    buyer = str(buyer_key or "").strip()
    seal = str(sealer or "").strip()
    if not seller or not buyer:
        return NO_KEY
    if not seal or seal == seller or seal != buyer:
        return SELLER_SEAL
    if str(record_kind or "") not in NORMAL_KINDS:
        return "Open a normal record on this browser."
    if str(login_kind or "") != "login":
        return "Open a saved login on this browser."
    if str(note_kind or "") != "note" and str(note_audience or "") != "owner":
        return "Open an owner-only note on this browser."
    return ""
