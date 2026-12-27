"""Cards that point at a contact, a vendor, or a paper. Codes stay in their own rows.

The server never stores a readable name, phone, or code. A card is only a pointer.
A code's locked text is returned by the show route, after a PIN, and nowhere else.
"""

from __future__ import annotations

import base64
import re

from fastapi import HTTPException, Request

from paperstore import PaperError, _b64, _now, _paper_id, _wrap_item

DEMO_CODES = frozenset({"codedemoalarm", "codedemogate"})
DEMO_CODE = "The demo already has sample codes."
_GROUP = re.compile(r"^[A-Za-z0-9_-]{2,80}$")
_CARD = re.compile(r"^[A-Za-z0-9_-]{8,80}$")
_HOLDER = re.compile(r"^[A-Za-z0-9_-]{1,80}$")
_KINDS = frozenset({"contact", "vendor", "paper"})
_OWNER = "owner"
_DRAWER = "drawer"
_SHOWN = "code shown"
_SHOW_LIMIT = 8
_SHOW_WINDOW = 15 * 60


def ensure(db) -> None:
    db.conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS hurry_groups (
          business_id TEXT NOT NULL,
          id TEXT NOT NULL,
          position INTEGER NOT NULL DEFAULT 0,
          name_iv BLOB NOT NULL,
          name_ct BLOB NOT NULL,
          created_at TEXT NOT NULL,
          updated_at TEXT NOT NULL,
          PRIMARY KEY (business_id, id)
        );
        CREATE TABLE IF NOT EXISTS hurry_cards (
          business_id TEXT NOT NULL,
          id TEXT NOT NULL,
          group_id TEXT NOT NULL,
          position INTEGER NOT NULL DEFAULT 0,
          target_kind TEXT NOT NULL,
          target_id TEXT NOT NULL,
          everyone INTEGER NOT NULL DEFAULT 0,
          created_at TEXT NOT NULL,
          updated_at TEXT NOT NULL,
          PRIMARY KEY (business_id, id)
        );
        CREATE TABLE IF NOT EXISTS hurry_people (
          business_id TEXT NOT NULL,
          card_id TEXT NOT NULL,
          member_id TEXT NOT NULL,
          PRIMARY KEY (business_id, card_id, member_id)
        );
        CREATE TABLE IF NOT EXISTS hurry_codes (
          business_id TEXT NOT NULL,
          id TEXT NOT NULL,
          group_id TEXT NOT NULL,
          position INTEGER NOT NULL DEFAULT 0,
          everyone INTEGER NOT NULL DEFAULT 0,
          label_iv BLOB NOT NULL,
          label_ct BLOB NOT NULL,
          phone_iv BLOB NOT NULL,
          phone_ct BLOB NOT NULL,
          lock_iv BLOB NOT NULL,
          lock_ct BLOB NOT NULL,
          created_at TEXT NOT NULL,
          updated_at TEXT NOT NULL,
          PRIMARY KEY (business_id, id)
        );
        CREATE TABLE IF NOT EXISTS hurry_code_wraps (
          business_id TEXT NOT NULL,
          code_id TEXT NOT NULL,
          holder TEXT NOT NULL,
          iv BLOB NOT NULL,
          wrapped BLOB NOT NULL,
          PRIMARY KEY (business_id, code_id, holder)
        );
        CREATE TABLE IF NOT EXISTS hurry_code_people (
          business_id TEXT NOT NULL,
          code_id TEXT NOT NULL,
          member_id TEXT NOT NULL,
          PRIMARY KEY (business_id, code_id, member_id)
        );
        """
    )


def _group_id(value) -> str:
    text = str(value or "")
    if _GROUP.fullmatch(text) is None:
        raise PaperError(400, "That group is not valid.")
    return text


def _card_id(value, message: str) -> str:
    text = str(value or "")
    if _CARD.fullmatch(text) is None:
        raise PaperError(400, message)
    return text


def _pair(body: dict, iv_key: str, ct_key: str, message: str) -> tuple[bytes, bytes]:
    if not isinstance(body, dict):
        raise PaperError(400, message)
    try:
        iv = _b64(body.get(iv_key), 64)
        blob = _b64(body.get(ct_key), 4000)
    except PaperError:
        raise PaperError(400, message) from None
    if len(iv) < 8:
        raise PaperError(400, message)
    return iv, blob


def _active_ids(db, business_id: str) -> set[str]:
    rows = db.conn.execute(
        "SELECT id FROM members WHERE business_id=? AND status='active'",
        (business_id,),
    ).fetchall()
    return {str(row["id"]) for row in rows}


def _people(body: dict, active: set[str]) -> list[str]:
    raw = (body or {}).get("people") or []
    if not isinstance(raw, list) or len(raw) > 40:
        raise PaperError(400, "That person is not on this team.")
    people = []
    for item in raw:
        member_id = str(item or "")
        if _HOLDER.fullmatch(member_id) is None or member_id not in active:
            raise PaperError(400, "That person is not on this team.")
        if member_id not in people:
            people.append(member_id)
    return people


def _flag(body: dict) -> int:
    return 1 if (body or {}).get("everyone") else 0


def _b64_out(raw) -> str:
    return base64.b64encode(raw).decode("ascii")


def _card_people(db, business_id: str, card_id: str) -> list[str]:
    rows = db.conn.execute(
        "SELECT member_id FROM hurry_people WHERE business_id=? AND card_id=? ORDER BY member_id",
        (business_id, card_id),
    ).fetchall()
    return [str(row["member_id"]) for row in rows]


def _code_people(db, business_id: str, code_id: str) -> list[str]:
    rows = db.conn.execute(
        "SELECT member_id FROM hurry_code_people WHERE business_id=? AND code_id=? ORDER BY member_id",
        (business_id, code_id),
    ).fetchall()
    return [str(row["member_id"]) for row in rows]


def _card_visible(everyone: int, people: list[str], member_id: str) -> bool:
    if everyone:
        return True
    return member_id in people


def list_hurry(db, business_id: str, member_id: str, owner: bool) -> dict:
    groups = []
    cards = []
    with db.lock:
        group_rows = db.conn.execute(
            """SELECT id, position, name_iv, name_ct
               FROM hurry_groups WHERE business_id=? ORDER BY position, id""",
            (business_id,),
        ).fetchall()
        card_rows = db.conn.execute(
            """SELECT id, group_id, position, target_kind, target_id, everyone
               FROM hurry_cards WHERE business_id=? ORDER BY position, id""",
            (business_id,),
        ).fetchall()
        visible_groups = set()
        for row in card_rows:
            people = _card_people(db, business_id, str(row["id"]))
            if not owner and not _card_visible(int(row["everyone"] or 0), people, member_id):
                continue
            visible_groups.add(str(row["group_id"]))
            cards.append({
                "id": str(row["id"]),
                "group_id": str(row["group_id"]),
                "position": int(row["position"] or 0),
                "target_kind": str(row["target_kind"]),
                "target_id": str(row["target_id"]),
                "everyone": bool(row["everyone"]),
                "people": people,
            })
        for row in group_rows:
            group_id = str(row["id"])
            if not owner and group_id not in visible_groups:
                continue
            groups.append({
                "id": group_id,
                "position": int(row["position"] or 0),
                "name_iv": _b64_out(row["name_iv"]),
                "name_ct": _b64_out(row["name_ct"]),
            })
    return {"groups": groups, "cards": cards}


def create_group(db, business_id: str, body: dict) -> dict:
    group_id = _group_id((body or {}).get("id"))
    name_iv, name_ct = _pair(body, "name_iv", "name_ct", "That group is not valid.")
    ts = _now()
    with db.lock:
        try:
            if db.conn.execute(
                "SELECT id FROM hurry_groups WHERE business_id=? AND id=?",
                (business_id, group_id),
            ).fetchone():
                raise PaperError(409, "That group already exists.")
            top = db.conn.execute(
                "SELECT COALESCE(MAX(position), -1) AS n FROM hurry_groups WHERE business_id=?",
                (business_id,),
            ).fetchone()
            db.conn.execute(
                """INSERT INTO hurry_groups(business_id, id, position, name_iv, name_ct, created_at, updated_at)
                   VALUES(?,?,?,?,?,?,?)""",
                (business_id, group_id, int(top["n"]) + 1, name_iv, name_ct, ts, ts),
            )
            db.conn.commit()
        except Exception:
            db.conn.rollback()
            raise
    return {"ok": True, "id": group_id}


def rename_group(db, business_id: str, group_id: str, body: dict) -> dict:
    group_id = _group_id(group_id)
    name_iv, name_ct = _pair(body, "name_iv", "name_ct", "That group is not valid.")
    with db.lock:
        try:
            row = db.conn.execute(
                "SELECT id FROM hurry_groups WHERE business_id=? AND id=?",
                (business_id, group_id),
            ).fetchone()
            if row is None:
                raise PaperError(404, "That group is not in this company.")
            db.conn.execute(
                "UPDATE hurry_groups SET name_iv=?, name_ct=?, updated_at=? WHERE business_id=? AND id=?",
                (name_iv, name_ct, _now(), business_id, group_id),
            )
            db.conn.commit()
        except Exception:
            db.conn.rollback()
            raise
    return {"ok": True, "id": group_id}


def order_groups(db, business_id: str, ids) -> dict:
    if not isinstance(ids, list) or not ids or len(ids) > 40:
        raise PaperError(400, "Put the groups in order.")
    cleaned = [_group_id(item) for item in ids]
    if len(set(cleaned)) != len(cleaned):
        raise PaperError(400, "Put the groups in order.")
    with db.lock:
        try:
            rows = db.conn.execute(
                "SELECT id FROM hurry_groups WHERE business_id=?",
                (business_id,),
            ).fetchall()
            have = {str(row["id"]) for row in rows}
            if set(cleaned) != have:
                raise PaperError(400, "Put the groups in order.")
            for position, group_id in enumerate(cleaned):
                db.conn.execute(
                    "UPDATE hurry_groups SET position=?, updated_at=? WHERE business_id=? AND id=?",
                    (position, _now(), business_id, group_id),
                )
            db.conn.commit()
        except Exception:
            db.conn.rollback()
            raise
    return {"ok": True}


def remove_group(db, business_id: str, group_id: str) -> dict:
    group_id = _group_id(group_id)
    with db.lock:
        try:
            row = db.conn.execute(
                "SELECT id FROM hurry_groups WHERE business_id=? AND id=?",
                (business_id, group_id),
            ).fetchone()
            if row is None:
                raise PaperError(404, "That group is not in this company.")
            card = db.conn.execute(
                "SELECT id FROM hurry_cards WHERE business_id=? AND group_id=? LIMIT 1",
                (business_id, group_id),
            ).fetchone()
            code = db.conn.execute(
                "SELECT id FROM hurry_codes WHERE business_id=? AND group_id=? LIMIT 1",
                (business_id, group_id),
            ).fetchone()
            if card is not None or code is not None:
                raise PaperError(400, "Move the cards out of this group first.")
            db.conn.execute(
                "DELETE FROM hurry_groups WHERE business_id=? AND id=?",
                (business_id, group_id),
            )
            db.conn.commit()
        except Exception:
            db.conn.rollback()
            raise
    return {"ok": True}


def _require_group(db, business_id: str, group_id: str) -> None:
    row = db.conn.execute(
        "SELECT id FROM hurry_groups WHERE business_id=? AND id=?",
        (business_id, group_id),
    ).fetchone()
    if row is None:
        raise PaperError(404, "That group is not in this company.")


def _target(body: dict) -> tuple[str, str]:
    kind = str((body or {}).get("target_kind") or "")
    if kind not in _KINDS:
        raise PaperError(400, "That card is not valid.")
    target = str((body or {}).get("target_id") or "")
    if _HOLDER.fullmatch(target) is None:
        raise PaperError(400, "That card is not valid.")
    if kind == "paper":
        _paper_id(target)
    return kind, target


def _write_people(db, business_id: str, card_id: str, people: list[str]) -> None:
    db.conn.execute(
        "DELETE FROM hurry_people WHERE business_id=? AND card_id=?",
        (business_id, card_id),
    )
    for member_id in people:
        db.conn.execute(
            "INSERT INTO hurry_people(business_id, card_id, member_id) VALUES(?,?,?)",
            (business_id, card_id, member_id),
        )


def _drop_member_wraps(db, business_id: str, paper_id: str, keep: set[str] | None) -> None:
    rows = db.conn.execute(
        """SELECT holder FROM paper_wraps
           WHERE business_id=? AND paper_id=? AND holder!=? AND holder!=?""",
        (business_id, paper_id, _OWNER, _DRAWER),
    ).fetchall()
    for row in rows:
        holder = str(row["holder"])
        if keep is not None and holder in keep:
            continue
        db.conn.execute(
            "DELETE FROM paper_wraps WHERE business_id=? AND paper_id=? AND holder=?",
            (business_id, paper_id, holder),
        )


def save_card(db, business_id: str, body: dict) -> dict:
    card_id = _card_id((body or {}).get("id"), "That card is not valid.")
    group_id = _group_id((body or {}).get("group_id"))
    kind, target = _target(body)
    ts = _now()
    with db.lock:
        try:
            _require_group(db, business_id, group_id)
            active = _active_ids(db, business_id)
            people = _people(body, active)
            everyone = _flag(body)
            if db.conn.execute(
                "SELECT id FROM hurry_cards WHERE business_id=? AND id=?",
                (business_id, card_id),
            ).fetchone():
                raise PaperError(409, "That card already exists.")
            top = db.conn.execute(
                "SELECT COALESCE(MAX(position), -1) AS n FROM hurry_cards WHERE business_id=?",
                (business_id,),
            ).fetchone()
            db.conn.execute(
                """INSERT INTO hurry_cards(
                     business_id, id, group_id, position, target_kind, target_id, everyone, created_at, updated_at
                   ) VALUES(?,?,?,?,?,?,?,?,?)""",
                (business_id, card_id, group_id, int(top["n"]) + 1, kind, target, everyone, ts, ts),
            )
            _write_people(db, business_id, card_id, people)
            db.conn.commit()
        except Exception:
            db.conn.rollback()
            raise
    return {"ok": True, "id": card_id}


def update_card(db, business_id: str, card_id: str, body: dict) -> dict:
    card_id = _card_id(card_id, "That card is not valid.")
    body_id = str((body or {}).get("id") or "")
    if body_id and body_id != card_id:
        raise PaperError(400, "That card is not valid.")
    group_id = _group_id((body or {}).get("group_id"))
    kind, target = _target(body)
    with db.lock:
        try:
            row = db.conn.execute(
                "SELECT target_kind, target_id, everyone FROM hurry_cards WHERE business_id=? AND id=?",
                (business_id, card_id),
            ).fetchone()
            if row is None:
                raise PaperError(404, "That card is not in this company.")
            _require_group(db, business_id, group_id)
            active = _active_ids(db, business_id)
            people = _people(body, active)
            everyone = _flag(body)
            old_kind = str(row["target_kind"] or "")
            old_target = str(row["target_id"] or "")
            db.conn.execute(
                """UPDATE hurry_cards
                   SET group_id=?, target_kind=?, target_id=?, everyone=?, updated_at=?
                   WHERE business_id=? AND id=?""",
                (group_id, kind, target, everyone, _now(), business_id, card_id),
            )
            _write_people(db, business_id, card_id, people)
            if old_kind == "paper" and (kind != "paper" or old_target != target):
                _drop_member_wraps(db, business_id, old_target, None)
            if kind == "paper" and not everyone:
                _drop_member_wraps(db, business_id, target, set(people))
            db.conn.commit()
        except Exception:
            db.conn.rollback()
            raise
    return {"ok": True, "id": card_id}


def remove_card(db, business_id: str, card_id: str) -> dict:
    card_id = _card_id(card_id, "That card is not valid.")
    with db.lock:
        try:
            row = db.conn.execute(
                "SELECT target_kind, target_id FROM hurry_cards WHERE business_id=? AND id=?",
                (business_id, card_id),
            ).fetchone()
            if row is None:
                raise PaperError(404, "That card is not in this company.")
            if str(row["target_kind"] or "") == "paper":
                _drop_member_wraps(db, business_id, str(row["target_id"] or ""), None)
            db.conn.execute(
                "DELETE FROM hurry_people WHERE business_id=? AND card_id=?",
                (business_id, card_id),
            )
            db.conn.execute(
                "DELETE FROM hurry_cards WHERE business_id=? AND id=?",
                (business_id, card_id),
            )
            db.conn.commit()
        except Exception:
            db.conn.rollback()
            raise
    return {"ok": True}


def pin_paper(db, business_id: str, card_id: str, body: dict) -> dict:
    card_id = _card_id(card_id, "That card is not valid.")
    unpin = bool((body or {}).get("unpin"))
    raw = (body or {}).get("wraps") or []
    if not isinstance(raw, list) or len(raw) > 40:
        raise PaperError(400, "That paper key is not valid.")
    if not unpin and not raw:
        raise PaperError(400, "Seal this paper for each person.")
    parsed = []
    seen = set()
    for item in raw:
        holder, iv, wrapped = _wrap_item(item)
        if holder in {_OWNER, _DRAWER} or holder in seen:
            raise PaperError(400, "That paper key is not valid.")
        seen.add(holder)
        parsed.append((holder, iv, wrapped))
    with db.lock:
        try:
            card = db.conn.execute(
                "SELECT target_kind, target_id FROM hurry_cards WHERE business_id=? AND id=?",
                (business_id, card_id),
            ).fetchone()
            if card is None or str(card["target_kind"] or "") != "paper":
                raise PaperError(404, "That card is not in this company.")
            paper_id = _paper_id(card["target_id"])
            row = db.conn.execute(
                "SELECT status FROM papers WHERE business_id=? AND id=?",
                (business_id, paper_id),
            ).fetchone()
            if row is None or str(row["status"] or "") != "ready":
                raise PaperError(404, "That paper is not in this company.")
            _drop_member_wraps(db, business_id, paper_id, None)
            for holder, iv, wrapped in parsed:
                db.conn.execute(
                    """INSERT INTO paper_wraps(business_id, paper_id, holder, iv, wrapped)
                       VALUES(?,?,?,?,?)""",
                    (business_id, paper_id, holder, iv, wrapped),
                )
            db.conn.commit()
        except Exception:
            db.conn.rollback()
            raise
    return {"ok": True}


def _code_wraps(db, business_id: str, code_id: str) -> list[dict]:
    rows = db.conn.execute(
        """SELECT holder, iv, wrapped FROM hurry_code_wraps
           WHERE business_id=? AND code_id=? ORDER BY holder""",
        (business_id, code_id),
    ).fetchall()
    return [{
        "holder": str(row["holder"]),
        "iv": _b64_out(row["iv"]),
        "wrapped": _b64_out(row["wrapped"]),
    } for row in rows]


def _wraps_for(wraps: list[dict], member_id: str, owner: bool) -> list[dict]:
    kept = []
    for row in wraps:
        holder = row["holder"]
        if holder == _OWNER and owner:
            kept.append(row)
        elif holder == member_id:
            kept.append(row)
    return kept


def list_codes(db, business_id: str, member_id: str, owner: bool) -> dict:
    codes = []
    with db.lock:
        active = _active_ids(db, business_id)
        rows = db.conn.execute(
            """SELECT id, group_id, position, everyone, label_iv, label_ct, phone_iv, phone_ct
               FROM hurry_codes WHERE business_id=? ORDER BY position, id""",
            (business_id,),
        ).fetchall()
        for row in rows:
            code_id = str(row["id"])
            people = _code_people(db, business_id, code_id)
            wraps = _code_wraps(db, business_id, code_id)
            holders = {item["holder"] for item in wraps}
            if owner:
                visible = True
            elif member_id not in holders:
                visible = False
            else:
                visible = _card_visible(int(row["everyone"] or 0), people, member_id)
            if not visible:
                continue
            item = {
                "id": code_id,
                "group_id": str(row["group_id"]),
                "position": int(row["position"] or 0),
                "everyone": bool(row["everyone"]),
                "people": people,
                "label_iv": _b64_out(row["label_iv"]),
                "label_ct": _b64_out(row["label_ct"]),
                "phone_iv": _b64_out(row["phone_iv"]),
                "phone_ct": _b64_out(row["phone_ct"]),
                "wraps": _wraps_for(wraps, member_id, owner),
            }
            if owner:
                stale = sorted(holder for holder in holders if holder != _OWNER and holder not in active)
                item["stale"] = stale
            codes.append(item)
    return {"codes": codes}


def _parsed_code_wraps(raw) -> list[tuple[str, bytes, bytes]]:
    if not isinstance(raw, list) or len(raw) > 40:
        raise PaperError(400, "That code is not valid.")
    parsed = []
    seen = set()
    owners = 0
    for item in raw:
        holder, iv, wrapped = _wrap_item(item)
        if holder == _DRAWER or holder in seen:
            raise PaperError(400, "That code is not valid.")
        if holder == _OWNER:
            owners += 1
        seen.add(holder)
        parsed.append((holder, iv, wrapped))
    if owners != 1:
        raise PaperError(400, "That code is not valid.")
    return parsed


def _write_code_people(db, business_id: str, code_id: str, people: list[str]) -> None:
    db.conn.execute(
        "DELETE FROM hurry_code_people WHERE business_id=? AND code_id=?",
        (business_id, code_id),
    )
    for member_id in people:
        db.conn.execute(
            "INSERT INTO hurry_code_people(business_id, code_id, member_id) VALUES(?,?,?)",
            (business_id, code_id, member_id),
        )


def _write_code_wraps(db, business_id: str, code_id: str, wraps) -> None:
    db.conn.execute(
        "DELETE FROM hurry_code_wraps WHERE business_id=? AND code_id=?",
        (business_id, code_id),
    )
    for holder, iv, wrapped in wraps:
        db.conn.execute(
            """INSERT INTO hurry_code_wraps(business_id, code_id, holder, iv, wrapped)
               VALUES(?,?,?,?,?)""",
            (business_id, code_id, holder, iv, wrapped),
        )


def _code_fields(body: dict, active: set[str]):
    group_id = _group_id((body or {}).get("group_id"))
    label_iv, label_ct = _pair(body, "label_iv", "label_ct", "That code is not valid.")
    phone_iv, phone_ct = _pair(body, "phone_iv", "phone_ct", "That code is not valid.")
    lock_iv, lock_ct = _pair(body, "lock_iv", "lock_ct", "That code is not valid.")
    people = _people(body, active)
    wraps = _parsed_code_wraps((body or {}).get("wraps"))
    holders = {holder for holder, _iv, _wrapped in wraps}
    if _OWNER not in holders:
        raise PaperError(400, "That code is not valid.")
    for member_id in people:
        if member_id not in holders:
            raise PaperError(400, "Seal this code for each person.")
    return group_id, label_iv, label_ct, phone_iv, phone_ct, lock_iv, lock_ct, people, wraps


def save_code(db, business_id: str, body: dict, *, demo: bool = False) -> dict:
    code_id = _card_id((body or {}).get("id"), "That code is not valid.")
    if demo and code_id not in DEMO_CODES:
        raise PaperError(403, DEMO_CODE)
    ts = _now()
    with db.lock:
        try:
            if db.conn.execute(
                "SELECT id FROM hurry_codes WHERE business_id=? AND id=?",
                (business_id, code_id),
            ).fetchone():
                if demo:
                    raise PaperError(403, DEMO_CODE)
                raise PaperError(409, "That code already exists.")
            group_id = _group_id((body or {}).get("group_id"))
            _require_group(db, business_id, group_id)
            fields = _code_fields(body, _active_ids(db, business_id))
            group_id, label_iv, label_ct, phone_iv, phone_ct, lock_iv, lock_ct, people, wraps = fields
            top = db.conn.execute(
                "SELECT COALESCE(MAX(position), -1) AS n FROM hurry_codes WHERE business_id=?",
                (business_id,),
            ).fetchone()
            db.conn.execute(
                """INSERT INTO hurry_codes(
                     business_id, id, group_id, position, everyone, label_iv, label_ct,
                     phone_iv, phone_ct, lock_iv, lock_ct, created_at, updated_at
                   ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    business_id, code_id, group_id, int(top["n"]) + 1, _flag(body),
                    label_iv, label_ct, phone_iv, phone_ct, lock_iv, lock_ct, ts, ts,
                ),
            )
            _write_code_wraps(db, business_id, code_id, wraps)
            _write_code_people(db, business_id, code_id, people)
            db.conn.commit()
        except Exception:
            db.conn.rollback()
            raise
    return {"ok": True, "id": code_id}


def update_code(db, business_id: str, code_id: str, body: dict, *, demo: bool = False) -> dict:
    code_id = _card_id(code_id, "That code is not valid.")
    body_id = str((body or {}).get("id") or "")
    if body_id and body_id != code_id:
        raise PaperError(400, "That code is not valid.")
    if demo and code_id not in DEMO_CODES:
        raise PaperError(403, DEMO_CODE)
    with db.lock:
        try:
            row = db.conn.execute(
                "SELECT id FROM hurry_codes WHERE business_id=? AND id=?",
                (business_id, code_id),
            ).fetchone()
            if row is None:
                raise PaperError(404, "That code is not in this company.")
            group_id = _group_id((body or {}).get("group_id"))
            _require_group(db, business_id, group_id)
            fields = _code_fields(body, _active_ids(db, business_id))
            group_id, label_iv, label_ct, phone_iv, phone_ct, lock_iv, lock_ct, people, wraps = fields
            db.conn.execute(
                """UPDATE hurry_codes
                   SET group_id=?, everyone=?, label_iv=?, label_ct=?, phone_iv=?, phone_ct=?,
                       lock_iv=?, lock_ct=?, updated_at=?
                   WHERE business_id=? AND id=?""",
                (
                    group_id, _flag(body), label_iv, label_ct, phone_iv, phone_ct,
                    lock_iv, lock_ct, _now(), business_id, code_id,
                ),
            )
            _write_code_wraps(db, business_id, code_id, wraps)
            _write_code_people(db, business_id, code_id, people)
            db.conn.commit()
        except Exception:
            db.conn.rollback()
            raise
    return {"ok": True, "id": code_id}


def remove_code(db, business_id: str, code_id: str, *, demo: bool = False) -> dict:
    code_id = _card_id(code_id, "That code is not valid.")
    if demo and code_id not in DEMO_CODES:
        raise PaperError(403, DEMO_CODE)
    with db.lock:
        try:
            row = db.conn.execute(
                "SELECT id FROM hurry_codes WHERE business_id=? AND id=?",
                (business_id, code_id),
            ).fetchone()
            if row is None:
                raise PaperError(404, "That code is not in this company.")
            db.conn.execute(
                "DELETE FROM hurry_code_people WHERE business_id=? AND code_id=?",
                (business_id, code_id),
            )
            db.conn.execute(
                "DELETE FROM hurry_code_wraps WHERE business_id=? AND code_id=?",
                (business_id, code_id),
            )
            db.conn.execute(
                "DELETE FROM hurry_codes WHERE business_id=? AND id=?",
                (business_id, code_id),
            )
            db.conn.commit()
        except Exception:
            db.conn.rollback()
            raise
    return {"ok": True}


def code_lock(db, business_id: str, code_id: str, member_id: str, owner: bool) -> dict:
    code_id = _card_id(code_id, "That code is not valid.")
    with db.lock:
        row = db.conn.execute(
            "SELECT everyone, lock_iv, lock_ct FROM hurry_codes WHERE business_id=? AND id=?",
            (business_id, code_id),
        ).fetchone()
        if row is None:
            raise PaperError(404, "That code is not in this company.")
        people = _code_people(db, business_id, code_id)
        wraps = _code_wraps(db, business_id, code_id)
        holders = {item["holder"] for item in wraps}
        if owner:
            allowed = _OWNER in holders
        else:
            allowed = member_id in holders and _card_visible(int(row["everyone"] or 0), people, member_id)
        if not allowed:
            raise PaperError(404, "That code is not in this company.")
        return {"lock_iv": _b64_out(row["lock_iv"]), "lock_ct": _b64_out(row["lock_ct"])}


def backup_hurry(db, business_id: str) -> dict:
    with db.lock:
        groups = []
        rows = db.conn.execute(
            """SELECT id, position, name_iv, name_ct, created_at, updated_at
               FROM hurry_groups WHERE business_id=? ORDER BY position, id""",
            (business_id,),
        ).fetchall()
        for row in rows:
            groups.append({
                "id": str(row["id"]),
                "position": int(row["position"] or 0),
                "name_iv": _b64_out(row["name_iv"]),
                "name_ct": _b64_out(row["name_ct"]),
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            })
        cards = []
        card_rows = db.conn.execute(
            """SELECT id, group_id, position, target_kind, target_id, everyone, created_at, updated_at
               FROM hurry_cards WHERE business_id=? ORDER BY position, id""",
            (business_id,),
        ).fetchall()
        for row in card_rows:
            cards.append({
                "id": str(row["id"]),
                "group_id": str(row["group_id"]),
                "position": int(row["position"] or 0),
                "target_kind": str(row["target_kind"]),
                "target_id": str(row["target_id"]),
                "everyone": int(row["everyone"] or 0),
                "people": _card_people(db, business_id, str(row["id"])),
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            })
    return {"groups": groups, "cards": cards}


def backup_codes(db, business_id: str) -> list:
    codes = []
    with db.lock:
        rows = db.conn.execute(
            """SELECT id, group_id, position, everyone, label_iv, label_ct, phone_iv, phone_ct,
                      lock_iv, lock_ct, created_at, updated_at
               FROM hurry_codes WHERE business_id=? ORDER BY position, id""",
            (business_id,),
        ).fetchall()
        for row in rows:
            code_id = str(row["id"])
            codes.append({
                "id": code_id,
                "group_id": str(row["group_id"]),
                "position": int(row["position"] or 0),
                "everyone": int(row["everyone"] or 0),
                "label_iv": _b64_out(row["label_iv"]),
                "label_ct": _b64_out(row["label_ct"]),
                "phone_iv": _b64_out(row["phone_iv"]),
                "phone_ct": _b64_out(row["phone_ct"]),
                "lock_iv": _b64_out(row["lock_iv"]),
                "lock_ct": _b64_out(row["lock_ct"]),
                "people": _code_people(db, business_id, code_id),
                "wraps": _code_wraps(db, business_id, code_id),
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            })
    return codes


def clear_hurry(db, business_id: str) -> None:
    db.conn.execute("DELETE FROM hurry_people WHERE business_id=?", (business_id,))
    db.conn.execute("DELETE FROM hurry_cards WHERE business_id=?", (business_id,))
    db.conn.execute("DELETE FROM hurry_groups WHERE business_id=?", (business_id,))


def clear_codes(db, business_id: str) -> None:
    db.conn.execute("DELETE FROM hurry_code_people WHERE business_id=?", (business_id,))
    db.conn.execute("DELETE FROM hurry_code_wraps WHERE business_id=?", (business_id,))
    db.conn.execute("DELETE FROM hurry_codes WHERE business_id=?", (business_id,))


def restore_hurry(db, business_id: str, hurry) -> int:
    if not isinstance(hurry, dict):
        raise PaperError(400, "That backup is not readable.")
    groups = hurry.get("groups") or []
    cards = hurry.get("cards") or []
    if not isinstance(groups, list) or not isinstance(cards, list):
        raise PaperError(400, "That backup is not readable.")
    count = 0
    seen = set()
    for row in groups:
        if not isinstance(row, dict):
            raise PaperError(400, "That backup is not readable.")
        group_id = _group_id(row.get("id"))
        name_iv, name_ct = _pair(row, "name_iv", "name_ct", "That backup is not readable.")
        db.conn.execute(
            """INSERT INTO hurry_groups(business_id, id, position, name_iv, name_ct, created_at, updated_at)
               VALUES(?,?,?,?,?,?,?)""",
            (
                business_id, group_id, int(row.get("position") or 0), name_iv, name_ct,
                str(row.get("created_at") or _now()), str(row.get("updated_at") or _now()),
            ),
        )
        seen.add(group_id)
        count += 1
    for row in cards:
        if not isinstance(row, dict):
            raise PaperError(400, "That backup is not readable.")
        card_id = _card_id(row.get("id"), "That backup is not readable.")
        group_id = _group_id(row.get("group_id"))
        if group_id not in seen:
            raise PaperError(400, "That backup is not readable.")
        kind = str(row.get("target_kind") or "")
        target = str(row.get("target_id") or "")
        if kind not in _KINDS or _HOLDER.fullmatch(target) is None:
            raise PaperError(400, "That backup is not readable.")
        people = row.get("people") or []
        if not isinstance(people, list):
            raise PaperError(400, "That backup is not readable.")
        db.conn.execute(
            """INSERT INTO hurry_cards(
                 business_id, id, group_id, position, target_kind, target_id, everyone, created_at, updated_at
               ) VALUES(?,?,?,?,?,?,?,?,?)""",
            (
                business_id, card_id, group_id, int(row.get("position") or 0), kind, target,
                1 if row.get("everyone") else 0, str(row.get("created_at") or _now()),
                str(row.get("updated_at") or _now()),
            ),
        )
        for person in people:
            member_id = str(person or "")
            if _HOLDER.fullmatch(member_id) is None:
                raise PaperError(400, "That backup is not readable.")
            db.conn.execute(
                "INSERT INTO hurry_people(business_id, card_id, member_id) VALUES(?,?,?)",
                (business_id, card_id, member_id),
            )
        count += 1
    return count


def restore_codes(db, business_id: str, codes) -> int:
    if not isinstance(codes, list):
        raise PaperError(400, "That backup is not readable.")
    count = 0
    for row in codes:
        if not isinstance(row, dict):
            raise PaperError(400, "That backup is not readable.")
        code_id = _card_id(row.get("id"), "That backup is not readable.")
        group_id = _group_id(row.get("group_id"))
        label_iv, label_ct = _pair(row, "label_iv", "label_ct", "That backup is not readable.")
        phone_iv, phone_ct = _pair(row, "phone_iv", "phone_ct", "That backup is not readable.")
        lock_iv, lock_ct = _pair(row, "lock_iv", "lock_ct", "That backup is not readable.")
        wraps = _parsed_code_wraps(row.get("wraps") or [])
        people = row.get("people") or []
        if not isinstance(people, list):
            raise PaperError(400, "That backup is not readable.")
        db.conn.execute(
            """INSERT INTO hurry_codes(
                 business_id, id, group_id, position, everyone, label_iv, label_ct,
                 phone_iv, phone_ct, lock_iv, lock_ct, created_at, updated_at
               ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                business_id, code_id, group_id, int(row.get("position") or 0),
                1 if row.get("everyone") else 0, label_iv, label_ct, phone_iv, phone_ct,
                lock_iv, lock_ct, str(row.get("created_at") or _now()), str(row.get("updated_at") or _now()),
            ),
        )
        _write_code_wraps(db, business_id, code_id, wraps)
        for person in people:
            member_id = str(person or "")
            if _HOLDER.fullmatch(member_id) is None:
                raise PaperError(400, "That backup is not readable.")
            db.conn.execute(
                "INSERT INTO hurry_code_people(business_id, code_id, member_id) VALUES(?,?,?)",
                (business_id, code_id, member_id),
            )
        count += 1
    return count


def mount(app, box, current, require_terms, require_owner, read_json, check_pin, is_owner):
    """Pointers and locked codes. A person who was not picked receives nothing."""

    def _owner(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        return member

    def _desk(request: Request):
        member = current(request)
        require_terms(member)
        return member

    def _fail(exc: PaperError):
        raise HTTPException(exc.status, exc.message) from None

    def _who(member) -> dict:
        return {"member_id": str(member["id"] or ""), "owner": bool(is_owner(member))}

    def _demo() -> bool:
        return str(getattr(box, "mode", "") or "") == "demo"

    @app.get("/api/hurry")
    def hurry_list(request: Request):
        member = _desk(request)
        who = _who(member)
        return list_hurry(box.db, member["business_id"], who["member_id"], who["owner"])

    @app.post("/api/hurry/groups")
    def hurry_group_create(request: Request):
        member = _owner(request)
        try:
            return create_group(box.db, member["business_id"], read_json(request))
        except PaperError as exc:
            _fail(exc)

    @app.post("/api/hurry/groups/order")
    def hurry_group_order(request: Request):
        member = _owner(request)
        try:
            body = read_json(request)
            return order_groups(box.db, member["business_id"], (body or {}).get("ids"))
        except PaperError as exc:
            _fail(exc)

    @app.put("/api/hurry/groups/{group_id}")
    def hurry_group_rename(request: Request, group_id: str):
        member = _owner(request)
        try:
            return rename_group(box.db, member["business_id"], group_id, read_json(request))
        except PaperError as exc:
            _fail(exc)

    @app.delete("/api/hurry/groups/{group_id}")
    def hurry_group_remove(request: Request, group_id: str):
        member = _owner(request)
        try:
            return remove_group(box.db, member["business_id"], group_id)
        except PaperError as exc:
            _fail(exc)

    @app.post("/api/hurry/cards")
    def hurry_card_create(request: Request):
        member = _owner(request)
        try:
            return save_card(box.db, member["business_id"], read_json(request))
        except PaperError as exc:
            _fail(exc)

    @app.put("/api/hurry/cards/{card_id}")
    def hurry_card_update(request: Request, card_id: str):
        member = _owner(request)
        try:
            return update_card(box.db, member["business_id"], card_id, read_json(request))
        except PaperError as exc:
            _fail(exc)

    @app.delete("/api/hurry/cards/{card_id}")
    def hurry_card_remove(request: Request, card_id: str):
        member = _owner(request)
        try:
            return remove_card(box.db, member["business_id"], card_id)
        except PaperError as exc:
            _fail(exc)

    @app.post("/api/hurry/cards/{card_id}/pin")
    def hurry_card_pin(request: Request, card_id: str):
        member = _owner(request)
        try:
            return pin_paper(box.db, member["business_id"], card_id, read_json(request))
        except PaperError as exc:
            _fail(exc)

    @app.get("/api/codes")
    def code_list(request: Request):
        member = _desk(request)
        who = _who(member)
        return list_codes(box.db, member["business_id"], who["member_id"], who["owner"])

    @app.post("/api/codes")
    def code_create(request: Request):
        member = _owner(request)
        try:
            return save_code(box.db, member["business_id"], read_json(request), demo=_demo())
        except PaperError as exc:
            _fail(exc)

    @app.put("/api/codes/{code_id}")
    def code_update(request: Request, code_id: str):
        member = _owner(request)
        try:
            return update_code(box.db, member["business_id"], code_id, read_json(request), demo=_demo())
        except PaperError as exc:
            _fail(exc)

    @app.delete("/api/codes/{code_id}")
    def code_remove(request: Request, code_id: str):
        member = _owner(request)
        try:
            return remove_code(box.db, member["business_id"], code_id, demo=_demo())
        except PaperError as exc:
            _fail(exc)

    @app.post("/api/codes/{code_id}/show")
    def code_show(request: Request, code_id: str):
        member = _desk(request)
        who = _who(member)
        try:
            locked = code_lock(
                box.db, member["business_id"], code_id, who["member_id"], who["owner"],
            )
        except PaperError as exc:
            _fail(exc)
        if box.db.count_recent(member["business_id"], member["wallet"], _SHOWN, _SHOW_WINDOW) >= _SHOW_LIMIT:
            raise HTTPException(429, "Too many code views. Wait and try again.")
        body = read_json(request)
        check_pin(box, member, (body or {}).get("payment_pin"))
        box.db.append_activity(member["business_id"], member["wallet"], _SHOWN, code_id, "", "")
        return {"ok": True, "lock_iv": locked["lock_iv"], "lock_ct": locked["lock_ct"]}
