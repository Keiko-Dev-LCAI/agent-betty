"""Read and write one WordPress site. The password is used for one call and not kept.

Only HTTPS. A test of a local site may pass allow_private. The desk route does not.
The password is an Authorization header, never part of the address.
"""

from __future__ import annotations

import base64
from urllib.parse import urlparse

import outbound
import sitedraft

HTTPS = "Use HTTPS for the WordPress site."
NEED = "Use HTTPS, the WordPress user, and the application password."
REFUSED = "WordPress refused that sign-in. Nothing was published."
NO_RIGHT = "That user cannot edit this page. Nothing was published."
UNREAD = "Betty could not read that page. Nothing was published."
MISSED = "WordPress didn't answer. Look at the page before you publish again."
READ = "Betty read the site. Nothing was published."
ALREADY = "That change was already sent. Nothing was published again."
CHOOSE = "Choose a page."
TOO_BIG = "Betty can't change this page herself. Here's the text to paste."
CAP = 20000


class Miss(Exception):
    """A fixed sentence. It never includes the password or the page body."""


def _origin(site: str, allow_private: bool) -> str:
    parsed = urlparse(str(site or "").strip())
    host = parsed.hostname or ""
    if not host or parsed.username or parsed.password:
        raise Miss(HTTPS)
    scheme = parsed.scheme.lower()
    if scheme == "https" or (allow_private and scheme == "http"):
        port = f":{parsed.port}" if parsed.port else ""
        return f"{scheme}://{host}{port}"
    raise Miss(HTTPS)


def _header(user: str, secret: str) -> dict:
    token = base64.b64encode(f"{user}:{secret}".encode()).decode("ascii")
    return {"Authorization": "Basic " + token, "Accept": "application/json"}


def _call(send, method: str, url: str, headers: dict, payload, allow_private: bool, mode: str):
    try:
        return send(
            method,
            url,
            headers=headers,
            json=payload,
            allow_private=allow_private,
            timeout=20,
            mode=mode,
        )
    except outbound.OutboundError as exc:
        if str(exc) == outbound.REFUSED_REDIRECT:
            raise Miss(REFUSED) from None
        raise Miss(MISSED) from None


def _json(response) -> object:
    if response.status_code in {401, 403}:
        raise Miss(REFUSED if response.status_code == 401 else NO_RIGHT)
    if response.status_code not in {200, 201}:
        raise Miss(UNREAD)
    try:
        return response.json()
    except Exception as exc:
        raise Miss(UNREAD) from exc


def _title(row: dict) -> str:
    title = row.get("title")
    if isinstance(title, dict):
        raw = title.get("raw")
        if isinstance(raw, str) and raw.strip():
            return " ".join(raw.split())
        shown = title.get("rendered")
        if isinstance(shown, str):
            return " ".join(sitedraft.visible_text(shown).split())
    if isinstance(title, str):
        return " ".join(title.split())
    return ""


def _raw(row: dict) -> str:
    content = row.get("content")
    if isinstance(content, dict):
        raw = content.get("raw")
        if isinstance(raw, str):
            return raw
    if isinstance(content, str):
        return content
    return ""


def _kind(kind: str) -> str:
    if kind == "post":
        return "posts"
    if kind == "page":
        return "pages"
    raise Miss(CHOOSE)


def list_titles(site: str, user: str, secret: str, *, send, allow_private: bool, mode: str) -> dict:
    """GET the titles. This does not write a page."""
    if not user or not secret:
        raise Miss(NEED)
    base = _origin(site, allow_private)
    headers = _header(user, secret)
    found = []
    for kind, plural in (("page", "pages"), ("post", "posts")):
        url = f"{base}/wp-json/wp/v2/{plural}?context=edit&per_page=20&_fields=id,title,link,status"
        body = _json(_call(send, "GET", url, headers, None, allow_private, mode))
        if not isinstance(body, list):
            raise Miss(UNREAD)
        for row in body:
            if not isinstance(row, dict) or not isinstance(row.get("id"), int):
                continue
            found.append({
                "id": row["id"],
                "kind": kind,
                "title": _title(row)[:120],
                "link": str(row.get("link") or "")[:300],
            })
    return {"ok": True, "sentence": READ, "pages": found, "published": False}


def read_raw(site: str, user: str, secret: str, kind: str, page_id: int, *, send, allow_private: bool, mode: str) -> dict:
    if not user or not secret or page_id < 1:
        raise Miss(NEED if not user or not secret else CHOOSE)
    base = _origin(site, allow_private)
    plural = _kind(kind)
    url = f"{base}/wp-json/wp/v2/{plural}/{int(page_id)}?context=edit"
    body = _json(_call(send, "GET", url, _header(user, secret), None, allow_private, mode))
    if not isinstance(body, dict):
        raise Miss(UNREAD)
    raw = _raw(body)
    if len(raw) > CAP:
        raise Miss(TOO_BIG)
    return {
        "raw": raw,
        "title": _title(body)[:120],
        "link": str(body.get("link") or "")[:300],
        "base": sitedraft.mark_of(raw),
    }


def write_content(site: str, user: str, secret: str, kind: str, page_id: int, content: str, *, send, allow_private: bool, mode: str, title: str = "") -> dict:
    """Write the content field only. A new post is created only when page_id is 0."""
    if not user or not secret:
        raise Miss(NEED)
    base = _origin(site, allow_private)
    plural = _kind(kind)
    headers = _header(user, secret)
    if page_id < 1:
        payload = {"title": title, "content": content, "status": "publish"}
        url = f"{base}/wp-json/wp/v2/{plural}"
    else:
        payload = {"content": content}
        url = f"{base}/wp-json/wp/v2/{plural}/{int(page_id)}"
    body = _json(_call(send, "POST", url, headers, payload, allow_private, mode))
    if not isinstance(body, dict) or not isinstance(body.get("id"), int):
        raise Miss(UNREAD)
    return {"id": body["id"], "link": str(body.get("link") or "")[:300]}


def apply_edits(raw: str, edits: list[tuple[str, str, str]]) -> dict:
    page = str(raw or "")
    olds = []
    news = []
    if not edits:
        return {
            "ok": False, "sentence": sitedraft.NEED_WORDS, "page": "",
            "old_words": "", "new_words": "", "parts": [], "mark": "", "base": "",
        }
    for op, old, new in edits:
        made = sitedraft.prepare(page, op, old, new, "")
        if not made.get("ok"):
            return made
        page = str(made.get("page") or "")
        olds.append(str(made.get("old_words") or ""))
        news.append(str(made.get("new_words") or ""))
    return {
        "ok": True,
        "sentence": sitedraft.READY,
        "page": page,
        "old_words": " ".join(part for part in olds if part),
        "new_words": " ".join(part for part in news if part),
        "parts": news,
        "mark": sitedraft.mark_of(page),
        "base": sitedraft.mark_of(raw),
    }


def _edits(body: dict) -> list[tuple[str, str, str]]:
    op = str(body.get("op") or "")
    if op == "post":
        return []
    found = []
    if op in {"replace", "add_after"}:
        found.append((op, str(body.get("old") or ""), str(body.get("new") or "")))
    also = str(body.get("also_op") or "")
    if also in {"replace", "add_after"}:
        found.append((also, str(body.get("also_old") or ""), str(body.get("also_new") or "")))
    return found


def _view(made: dict, held: dict, *, published: bool = False) -> dict:
    return {
        "ok": bool(made.get("ok")),
        "sentence": str(made.get("sentence") or ""),
        "old_words": str(made.get("old_words") or ""),
        "new_words": str(made.get("new_words") or ""),
        "title": str(held.get("title") or ""),
        "address": str(held.get("link") or ""),
        "path": str(held.get("link") or ""),
        "mark": str(made.get("mark") or ""),
        "base": str(held.get("base") or made.get("base") or ""),
        "page_id": int(held.get("id") or 0),
        "kind": str(held.get("kind") or "page"),
        "published": published,
        "prior": str(held.get("raw") or ""),
    }


def draft_pages(site: str, user: str, secret: str, *, send, allow_private: bool, mode: str) -> tuple[list[dict], dict]:
    """The pages a draft may choose from. The text of a page is read only when it is chosen."""
    held = {}

    def load(row):
        def read():
            got = read_raw(site, user, secret, row["kind"], row["id"], send=send, allow_private=allow_private, mode=mode)
            got["id"] = row["id"]
            got["kind"] = row["kind"]
            held[str(row["id"])] = got
            return got["raw"]
        return read

    found = list_titles(site, user, secret, send=send, allow_private=allow_private, mode=mode)["pages"]
    return [{"title": row["title"], "path": str(row["id"]), "load": load(row)} for row in found], held


def written_view(made: dict, held: dict) -> dict:
    """The draft Betty wrote, in the same shape as a draft typed by hand."""
    op = str(made.get("op") or "")
    if op == "post":
        kept = {
            "title": made.get("title") or "", "link": made.get("address") or "",
            "raw": "", "base": sitedraft.mark_of(""), "id": 0, "kind": "post",
        }
    else:
        kept = held.get(str(made.get("path") or "")) or {}
    shown = _view(made, kept)
    for key in ("op", "check", "note"):
        shown[key] = str(made.get(key) or "")
    shown["marks"] = list(made.get("marks") or [])
    return shown


def _once(database, business_id: str, key: str) -> dict | None:
    """A taken draft is not written again. A row still marked sending becomes unknown."""
    state = database.post_state(business_id, key)
    if not state:
        return None
    if state == "sending":
        state = database.begin_post(business_id, key, "wordpress")
    sentence = MISSED if state == "unknown" else ALREADY
    return {"ok": False, "sentence": sentence, "published": False}


def perform(body: dict, *, send, mode: str, database, business_id: str, allow_private: bool = False) -> dict:
    """One action. The caller drops the password. This result does not include it."""
    action = str(body.get("action") or "")
    site = str(body.get("site") or "")
    user = str(body.get("user") or "")
    secret = str(body.get("secret") or "")
    kind = str(body.get("kind") or "page")
    page_id = body.get("page_id") if isinstance(body.get("page_id"), int) else 0
    if action == "read":
        return list_titles(site, user, secret, send=send, allow_private=allow_private, mode=mode)
    if action == "draft":
        if str(body.get("op") or "") == "post":
            made = sitedraft.prepare("", "post", "", str(body.get("new") or ""), str(body.get("title") or ""))
            if not made.get("ok"):
                return _view(made, {"title": str(body.get("title") or ""), "kind": "post", "id": 0, "raw": ""})
            held = {
                "title": made.get("title") or "",
                "link": made.get("address") or "",
                "raw": "",
                "base": sitedraft.mark_of(""),
                "id": 0,
                "kind": "post",
            }
            return _view(made, held)
        held = read_raw(site, user, secret, kind, page_id, send=send, allow_private=allow_private, mode=mode)
        held["id"] = page_id
        held["kind"] = kind
        made = apply_edits(held["raw"], _edits(body))
        return _view(made, held)
    if action == "publish":
        mark = str(body.get("mark") or "")
        base = str(body.get("base") or "")
        if len(mark) != 64 or len(base) != 64:
            raise Miss(sitedraft.DRAFT_CHANGED)
        taken = _once(database, business_id, mark)
        if taken:
            return taken
        if str(body.get("op") or "") == "post":
            made = sitedraft.prepare("", "post", "", str(body.get("new") or ""), str(body.get("title") or ""))
            if not made.get("ok") or made.get("mark") != mark:
                return {"ok": False, "sentence": made.get("sentence") or sitedraft.DRAFT_CHANGED, "published": False}
            outcome = database.begin_post(business_id, mark, "wordpress")
            if outcome != "took":
                return {"ok": False, "sentence": MISSED if outcome == "unknown" else ALREADY, "published": False}
            try:
                wrote = write_content(
                    site, user, secret, "post", 0, str(made.get("page") or ""),
                    send=send, allow_private=allow_private, mode=mode, title=str(made.get("title") or ""),
                )
                back = read_raw(
                    site, user, secret, "post", int(wrote["id"]),
                    send=send, allow_private=allow_private, mode=mode,
                )
            except Miss:
                database.finish_post(business_id, mark, "unknown")
                raise
            if not sitedraft.published_words(back["raw"], str(made.get("new_words") or "")):
                database.finish_post(business_id, mark, "refused")
                return {"ok": False, "sentence": sitedraft.NOT_THERE, "published": False, "address": wrote.get("link") or ""}
            database.finish_post(business_id, mark, "sent")
            return {
                "ok": True, "sentence": sitedraft.PUBLISHED, "published": True,
                "page_id": wrote["id"], "address": back.get("link") or wrote.get("link") or "",
                "mark": mark, "kind": "post", "title": made.get("title") or "",
                "new_words": made.get("new_words") or "",
            }
        held = read_raw(site, user, secret, kind, page_id, send=send, allow_private=allow_private, mode=mode)
        if held["base"] != base:
            return {"ok": False, "sentence": sitedraft.CHANGED, "published": False, "mark": mark}
        made = apply_edits(held["raw"], _edits(body))
        if not made.get("ok") or made.get("mark") != mark:
            return {"ok": False, "sentence": made.get("sentence") or sitedraft.DRAFT_CHANGED, "published": False}
        outcome = database.begin_post(business_id, mark, "wordpress")
        if outcome != "took":
            return {"ok": False, "sentence": MISSED if outcome == "unknown" else ALREADY, "published": False}
        try:
            write_content(
                site, user, secret, kind, page_id, str(made.get("page") or ""),
                send=send, allow_private=allow_private, mode=mode,
            )
            back = read_raw(site, user, secret, kind, page_id, send=send, allow_private=allow_private, mode=mode)
        except Miss:
            database.finish_post(business_id, mark, "unknown")
            raise
        parts = made.get("parts") or [str(made.get("new_words") or "")]
        if not all(sitedraft.published_words(back["raw"], part) for part in parts if part):
            database.finish_post(business_id, mark, "refused")
            return {"ok": False, "sentence": sitedraft.NOT_THERE, "published": False, "address": back.get("link") or ""}
        database.finish_post(business_id, mark, "sent")
        shown = _view(made, {**held, "raw": held["raw"], "base": back["base"]}, published=True)
        shown["sentence"] = sitedraft.PUBLISHED
        shown["prior"] = held["raw"]
        return shown
    if action == "undo":
        mark = str(body.get("mark") or "")
        prior = str(body.get("prior") or "")
        if len(mark) != 64 or page_id < 1:
            raise Miss(sitedraft.UNDO_NO)
        held = read_raw(site, user, secret, kind, page_id, send=send, allow_private=allow_private, mode=mode)
        if held["base"] != mark:
            return {"ok": False, "sentence": sitedraft.UNDO_NO, "published": False}
        key = sitedraft.mark_of("undo\n" + mark)
        outcome = database.begin_post(business_id, key, "wordpress")
        if outcome != "took":
            return {"ok": False, "sentence": ALREADY if outcome != "unknown" else MISSED, "published": False}
        try:
            write_content(
                site, user, secret, kind, page_id, prior,
                send=send, allow_private=allow_private, mode=mode,
            )
            back = read_raw(site, user, secret, kind, page_id, send=send, allow_private=allow_private, mode=mode)
        except Miss:
            database.finish_post(business_id, key, "unknown")
            raise
        if back["base"] != sitedraft.mark_of(prior):
            database.finish_post(business_id, key, "refused")
            return {"ok": False, "sentence": sitedraft.NOT_THERE, "published": False}
        database.finish_post(business_id, key, "sent")
        return {"ok": True, "sentence": sitedraft.UNDO_OK, "published": False, "page_id": page_id}
    raise Miss(CHOOSE)
