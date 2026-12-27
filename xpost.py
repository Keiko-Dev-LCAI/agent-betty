"""Post one reviewed draft to X. OAuth 2.0 with PKCE only.

The business uses its own X app and its own credits. This file does not
use OAuth 1.0a. Tokens are used for one call and are not logged.
A post counts as sent only on HTTP 201 with a post id.
X's price may change. The numbers below were read on 2026-12-25 from
https://docs.x.com/x-api/getting-started/pricing
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import re
import secrets
import sys
import time
import types
from pathlib import Path
from urllib.parse import parse_qsl, quote, urlencode, urlparse

import outbound
import socialdraft
from oauthlib.oauth2 import WebApplicationClient


def _read_beside_module(package: str, resource: str) -> bytes:
    """Read one file that sits next to a module. The name cannot be a path."""
    if not resource or any(mark in resource for mark in ("/", "\\", "..")):
        raise FileNotFoundError(resource)
    module = sys.modules.get(package)
    source = getattr(module, "__file__", None)
    if not source:
        raise FileNotFoundError(package)
    base = Path(source).resolve().parent
    path = (base / resource).resolve()
    if path.parent != base:
        raise FileNotFoundError(resource)
    return path.read_bytes()


def _emoji_list() -> None:
    """twitter-text reads its emoji list through pkg_resources.

    setuptools 81 removed that module. When it is missing, read the file
    beside the module. This does not install or download anything.
    """
    if "pkg_resources" in sys.modules:
        return
    try:
        import pkg_resources  # noqa: F401
    except ModuleNotFoundError:
        reader = types.ModuleType("pkg_resources")
        reader.resource_string = _read_beside_module
        sys.modules["pkg_resources"] = reader


_emoji_list()
from twitter_text import extract_urls, parse_tweet  # noqa: E402

PRICED_ON = "2026-12-25"
POST_USD = "0.015"
LINK_USD = "0.200"
USER_USD = "0.010"
MEDIA_USD = "0.005"
# Create-post scopes listed that day, plus offline.access and media for a picture.
SCOPES = ("tweet.read", "tweet.write", "users.read", "media", "offline.access")

AUTHORIZE = "https://x.com/i/oauth2/authorize"
EXCHANGE_URL = "https://api.x.com/2/oauth2/token"
REVOKE_URL = "https://api.x.com/2/oauth2/revoke"
TWEETS_URL = "https://api.x.com/2/tweets"
ME_URL = "https://api.x.com/2/users/me?user.fields=username"
MEDIA_INIT = "https://api.x.com/2/media/upload/initialize"

POSTED = "Posted."
NO_CREDITS = "X did not accept the post. The account has no credits."
DENIED = "X did not accept the post."
WAIT_PLAIN = "X asked to wait. Nothing was posted again."
UNKNOWN = "X didn't answer. Look at your account before you post again."
AGAIN = "That post was already sent. Nothing was posted again."
STARTED = "That post was already started. Nothing was posted again."
NOT_AGAIN = "That post was not accepted. Nothing was posted again."
CONNECT = "Connect X again."
STATE = "That sign-in did not match. Connect X again."
SAVE = "Save this connection, then post."
REFRESHING = "A refresh is already going."
USED = "That refresh was already used. Nothing was posted."
LONG = "This post is too long for a standard X account."
LIMIT = 280
NEED = "Type the post."
NEED_APP = "Use the client id and the client secret from the X app."
NEED_HTTPS = "Connect X needs the HTTPS address of this desk."
PICTURE = "That picture is too big."
PICTURE_NO = "The picture was not uploaded. Nothing was posted."
PICTURE_WAIT = "The picture is not ready. Nothing was posted."
NEED_REFRESH = "The X sign-in needs a refresh."
FRESH = "New. Not yet tried on a real X account."
NOTE = (
    f"X's price on {PRICED_ON} was ${POST_USD} for a post and ${LINK_USD} for a post with a link. "
    "X's price may change."
)
USER_NOTE = (
    f"Reading the account name is a user read. On {PRICED_ON} that was ${USER_USD}. "
    "X's price may change."
)
MEDIA_NOTE = (
    f"Uploading a picture uses media calls. On {PRICED_ON} media metadata was ${MEDIA_USD} per request. "
    "X's price may change."
)

_PRINTABLE = re.compile(r"^[!-~]+\Z")
_USER = re.compile(r"^[A-Za-z0-9_]{1,15}\Z")
_POST_ID = re.compile(r"^[0-9]{1,19}\Z")
_CHALLENGE = re.compile(r"^[A-Za-z0-9._~-]{43,128}\Z")
_REDIRECTS = {301, 302, 303, 307, 308}
_PICTURE_MAX = 30000
_MARGIN_MS = 120_000


class Miss(Exception):
    """A fixed sentence. It never includes a token."""

    def __init__(self, sentence: str, unknown: bool = False):
        super().__init__(sentence)
        self.unknown = unknown


class RedactConnect(logging.Filter):
    """Drop the OAuth code and state from the access log."""

    def filter(self, record: logging.LogRecord) -> bool:
        line = getattr(record, "request_line", None)
        if isinstance(line, str) and " /connect/x?" in line:
            verb = line.split(" ", 1)[0]
            record.request_line = f"{verb} /connect/x"
        msg = record.msg if isinstance(record.msg, str) else ""
        if "/connect/x?" in msg:
            record.msg = msg.split("/connect/x?", 1)[0] + "/connect/x"
            record.args = ()
        return True


_hidden = False


def hide_connect_code() -> None:
    global _hidden
    if _hidden:
        return
    _hidden = True
    logging.getLogger("uvicorn.access").addFilter(RedactConnect())
    logging.getLogger("uvicorn.error").addFilter(RedactConnect())


def weighted(text: str) -> int:
    """Weighted length. The X library counts a link as 23 and an emoji as 2."""
    return int(parse_tweet(str(text or "")).weightedLength)


def fits(text: str) -> bool:
    """True only when X would accept this text on a standard account."""
    return bool(parse_tweet(str(text or "")).valid)


def price_line(text: str) -> str:
    """The price for this exact post. The length library decides what a link is."""
    linked = bool(extract_urls(str(text or "")))
    amount = LINK_USD if linked else POST_USD
    why = " because it has a link" if linked else ""
    return f"X's price on {PRICED_ON}: ${amount} for this post{why}. X's price may change."


def account_target(body: dict) -> str:
    name = str((body or {}).get("account") or "")
    return name if _USER.fullmatch(name) else ""


def _text(body: dict, key: str) -> str:
    value = body.get(key) if isinstance(body, dict) else ""
    return value if isinstance(value, str) else ""


def _fit(value: str, low: int, high: int) -> bool:
    return low <= len(value) <= high and _PRINTABLE.fullmatch(value) is not None


def _redirect(value: str) -> str:
    parsed = urlparse(value.strip())
    if parsed.scheme != "https" or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise Miss(NEED_HTTPS)
    host = parsed.hostname or ""
    if not host or parsed.path != "/connect/x":
        raise Miss(NEED_HTTPS)
    port = f":{parsed.port}" if parsed.port else ""
    return f"https://{host}{port}/connect/x"


def _basic(client_id: str, client_secret: str) -> str:
    raw = f"{quote(client_id, safe='')}:{quote(client_secret, safe='')}".encode()
    return "Basic " + base64.b64encode(raw).decode("ascii")


def _client(client_id: str) -> WebApplicationClient:
    return WebApplicationClient(client_id)


def _form(body: str, extra: dict) -> str:
    pairs = dict(parse_qsl(body, keep_blank_values=True))
    pairs.update(extra)
    return urlencode(pairs)


def _call(send, method: str, url: str, headers: dict, content: bytes | None, payload, mode: str):
    try:
        return send(
            method,
            url,
            headers=headers,
            content=content,
            json=payload,
            allow_private=False,
            timeout=20,
            mode=mode,
        )
    except outbound.OutboundError as exc:
        if str(exc) == outbound.REFUSED_REDIRECT:
            raise Miss(DENIED) from None
        raise Miss(UNKNOWN, unknown=True) from None


def _json(response) -> dict | None:
    if response.status_code in _REDIRECTS:
        raise Miss(DENIED)
    try:
        data = response.json()
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def _wait(response) -> str:
    raw = ""
    headers = getattr(response, "headers", None)
    if headers is not None:
        raw = str(headers.get("Retry-After") or "")
    if raw.isdigit() and 0 <= int(raw) <= 86400:
        return f"X asked to wait {int(raw)} seconds. Nothing was posted again."
    return WAIT_PLAIN


def _fail_status(response) -> Miss:
    code = response.status_code
    if code == 401:
        return Miss(CONNECT)
    if code == 402:
        return Miss(NO_CREDITS)
    if code == 429:
        return Miss(_wait(response))
    return Miss(DENIED)


def _bearer(access: str) -> dict:
    return {"Authorization": "Bearer " + access, "Accept": "application/json"}


def _token_headers(client_id: str, client_secret: str) -> dict:
    return {
        "Authorization": _basic(client_id, client_secret),
        "Content-Type": "application/x-www-form-urlencoded",
        "Accept": "application/json",
    }


def _read_token(data: dict | None) -> tuple[str, str, int]:
    if not data:
        raise Miss(CONNECT)
    access = data.get("access_token") if isinstance(data.get("access_token"), str) else ""
    refresh = data.get("refresh_token") if isinstance(data.get("refresh_token"), str) else ""
    if not _fit(access, 8, 2000) or not _fit(refresh, 8, 2000):
        raise Miss(CONNECT)
    expires = data.get("expires_in")
    seconds = int(expires) if isinstance(expires, int) and not isinstance(expires, bool) else 7200
    if seconds < 60 or seconds > 86400:
        seconds = 7200
    return access, refresh, seconds


def _username(data: dict | None) -> str:
    row = data.get("data") if isinstance(data, dict) else None
    name = row.get("username") if isinstance(row, dict) else ""
    return name if isinstance(name, str) and _USER.fullmatch(name) else ""


def authorize_url(client_id: str, redirect_uri: str, state: str, challenge: str) -> str:
    if not _fit(client_id, 8, 200) or not _CHALLENGE.fullmatch(challenge) or not _fit(state, 16, 128):
        raise Miss(CONNECT)
    redirect = _redirect(redirect_uri)
    made = _client(client_id).prepare_authorization_request(
        AUTHORIZE,
        redirect_url=redirect,
        scope=list(SCOPES),
        state=state,
        code_challenge=challenge,
        code_challenge_method="S256",
    )
    url = made[0] if isinstance(made, tuple) else str(made)
    if not url.startswith(AUTHORIZE + "?"):
        raise Miss(CONNECT)
    return url


def _exchange(send, mode: str, client_id: str, client_secret: str, form: str) -> tuple[str, str, int]:
    response = _call(
        send, "POST", EXCHANGE_URL, _token_headers(client_id, client_secret), form.encode(), None, mode,
    )
    if response.status_code != 200:
        raise _fail_status(response)
    return _read_token(_json(response))


def _account(send, mode: str, access: str) -> str:
    response = _call(send, "GET", ME_URL, _bearer(access), None, None, mode)
    if response.status_code != 200:
        return ""
    return _username(_json(response))


def _refresh_key(refresh: str) -> str:
    return hashlib.sha256(b"x-refresh\n" + refresh.encode()).hexdigest()


def _closed(database, business_id: str, key: str, state: str) -> None:
    if database is not None and state in {"sent", "refused", "unknown"}:
        database.finish_post(business_id, key, state)


def _once_sentence(outcome: str, refreshing: bool) -> str:
    if refreshing:
        if outcome == "unknown":
            return REFRESHING
        if outcome == "sent":
            return USED
        return CONNECT
    if outcome == "unknown":
        return STARTED
    if outcome == "sent":
        return AGAIN
    return NOT_AGAIN


def _picture(raw: bytes, send, mode: str, access: str) -> str:
    opened = _call(
        send,
        "POST",
        MEDIA_INIT,
        {**_bearer(access), "Content-Type": "application/json"},
        None,
        {"media_type": "image/jpeg", "total_bytes": len(raw), "media_category": "tweet_image"},
        mode,
    )
    if opened.status_code not in {200, 201}:
        raise _fail_status(opened)
    media = _json(opened) or {}
    row = media.get("data") if isinstance(media.get("data"), dict) else {}
    media_id = row.get("id") if isinstance(row.get("id"), str) else ""
    if not _POST_ID.fullmatch(media_id):
        raise Miss(PICTURE_NO)
    boundary = "ab" + secrets.token_hex(8)
    chunk = (
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"segment_index\"\r\n\r\n0\r\n"
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"media\"; filename=\"picture.jpg\"\r\n"
        f"Content-Type: image/jpeg\r\n\r\n"
    ).encode() + raw + f"\r\n--{boundary}--\r\n".encode()
    appended = _call(
        send,
        "POST",
        f"https://api.x.com/2/media/upload/{media_id}/append",
        {**_bearer(access), "Content-Type": f"multipart/form-data; boundary={boundary}"},
        chunk,
        None,
        mode,
    )
    if appended.status_code not in {200, 201, 202, 204}:
        raise _fail_status(appended)
    closed = _call(
        send,
        "POST",
        f"https://api.x.com/2/media/upload/{media_id}/finalize",
        _bearer(access),
        None,
        None,
        mode,
    )
    if closed.status_code not in {200, 201}:
        raise _fail_status(closed)
    final = _json(closed) or {}
    data = final.get("data") if isinstance(final.get("data"), dict) else {}
    info = data.get("processing_info") if isinstance(data.get("processing_info"), dict) else None
    state = info.get("state") if isinstance(info, dict) else ""
    if state in {"", "succeeded"}:
        return media_id
    if state == "failed":
        raise Miss(PICTURE_NO)
    status = _call(
        send,
        "GET",
        f"https://api.x.com/2/media/upload?command=STATUS&media_id={media_id}",
        _bearer(access),
        None,
        None,
        mode,
    )
    if status.status_code != 200:
        raise Miss(PICTURE_WAIT)
    checked = _json(status) or {}
    row = checked.get("data") if isinstance(checked.get("data"), dict) else checked
    info = row.get("processing_info") if isinstance(row, dict) and isinstance(row.get("processing_info"), dict) else {}
    if info.get("state") not in {None, "", "succeeded"}:
        raise Miss(PICTURE_WAIT)
    return media_id


def _decode_picture(value: str) -> bytes:
    if not value:
        return b""
    try:
        raw = base64.b64decode(value, validate=True)
    except Exception as exc:
        raise Miss(PICTURE) from exc
    if len(raw) > _PICTURE_MAX or not raw.startswith(b"\xff\xd8"):
        raise Miss(PICTURE)
    return raw


def perform(body: dict, send, mode: str, database, business_id: str) -> dict:
    """One X step. Demo returns before any call. allow_private is never set."""
    if mode == "demo":
        return {"ok": False, "sentence": "Demo mode can't save a connection.", "published": False}
    action = _text(body, "action")
    if action == "info":
        return {
            "ok": True,
            "sentence": NOTE,
            "note": NOTE,
            "user_read": USER_NOTE,
            "media": MEDIA_NOTE,
            "fresh": FRESH,
            "published": False,
        }
    try:
        if action == "authorize":
            url = authorize_url(
                _text(body, "client_id"),
                _text(body, "redirect_uri"),
                _text(body, "state"),
                _text(body, "code_challenge"),
            )
            return {"ok": True, "sentence": FRESH, "url": url, "published": False}
        client_id = _text(body, "client_id")
        client_secret = _text(body, "client_secret")
        if action in {"connect", "refresh", "disconnect"} and (
            not _fit(client_id, 8, 200) or not _fit(client_secret, 8, 200)
        ):
            return {"ok": False, "sentence": NEED_APP, "published": False}
        if action == "connect":
            state = _text(body, "state")
            expect = _text(body, "expect")
            if not _fit(state, 16, 128) or not _fit(expect, 16, 128) or len(state) != len(expect) or not _same(state, expect):
                return {"ok": False, "sentence": STATE, "published": False}
            code = _text(body, "code")
            verifier = _text(body, "verifier")
            if not _fit(code, 8, 512) or not _CHALLENGE.fullmatch(verifier):
                return {"ok": False, "sentence": CONNECT, "published": False}
            redirect = _redirect(_text(body, "redirect_uri"))
            form = _client(client_id).prepare_request_body(
                code=code,
                redirect_uri=redirect,
                code_verifier=verifier,
                include_client_id=True,
            )
            access, refresh, seconds = _exchange(send, mode, client_id, client_secret, form)
            name = _account(send, mode, access)
            return {
                "ok": True,
                "sentence": SAVE,
                "save": True,
                "access_token": access,
                "refresh_token": refresh,
                "expires_in": seconds,
                "account": name,
                "published": False,
            }
        if action == "refresh":
            refresh = _text(body, "refresh_token")
            if not _fit(refresh, 8, 2000):
                return {"ok": False, "sentence": CONNECT, "published": False}
            key = _refresh_key(refresh)
            outcome = database.begin_post(business_id, key, "x")
            if outcome != "took":
                return {"ok": False, "sentence": _once_sentence(outcome, True), "published": False}
            try:
                form = _form(
                    _client(client_id).prepare_refresh_body(refresh_token=refresh),
                    {"client_id": client_id},
                )
                access, new_refresh, seconds = _exchange(send, mode, client_id, client_secret, form)
            except Miss as exc:
                _closed(database, business_id, key, "unknown" if exc.unknown else "refused")
                return {"ok": False, "sentence": str(exc), "published": False}
            _closed(database, business_id, key, "sent")
            return {
                "ok": True,
                "sentence": SAVE,
                "save": True,
                "access_token": access,
                "refresh_token": new_refresh,
                "expires_in": seconds,
                "published": False,
            }
        if action == "disconnect":
            refresh = _text(body, "refresh_token")
            if not _fit(refresh, 8, 2000):
                return {"ok": False, "sentence": CONNECT, "published": False}
            made = _client(client_id).prepare_token_revocation_request(
                REVOKE_URL, refresh, "refresh_token",
            )
            form = made[2] if isinstance(made, tuple) else ""
            response = _call(
                send, "POST", REVOKE_URL, _token_headers(client_id, client_secret),
                _form(form, {"client_id": client_id}).encode(), None, mode,
            )
            if response.status_code not in {200, 201}:
                raise _fail_status(response)
            return {"ok": True, "sentence": "X was disconnected. Remove the saved connection.", "published": False}
        if action != "publish":
            return {"ok": False, "sentence": DENIED, "published": False}
        text = _text(body, "text")
        if not text.strip():
            return {"ok": False, "sentence": NEED, "published": False}
        if not parse_tweet(text).valid:
            return {"ok": False, "sentence": LONG, "price": price_line(text), "published": False}
        key = _text(body, "key")
        expected = socialdraft.draft_key("x", text)
        if len(key) != 64 or not _same(expected, key):
            return {"ok": False, "sentence": socialdraft.CHANGED, "published": False}
        access = _text(body, "access_token")
        if not _fit(access, 8, 2000):
            return {"ok": False, "sentence": CONNECT, "need_refresh": True, "published": False}
        expires = body.get("expires_at")
        now_ms = int(time.time() * 1000)
        if not isinstance(expires, int) or isinstance(expires, bool) or expires < now_ms + _MARGIN_MS:
            return {"ok": False, "sentence": NEED_REFRESH, "need_refresh": True, "price": price_line(text), "published": False}
        raw = _decode_picture(_text(body, "picture"))
        media_id = _picture(raw, send, mode, access) if raw else ""
        outcome = database.begin_post(business_id, key, "x")
        if outcome != "took":
            return {"ok": False, "sentence": _once_sentence(outcome, False), "price": price_line(text), "published": False}
        payload = {"text": text}
        if media_id:
            payload["media"] = {"media_ids": [media_id]}
        try:
            response = _call(
                send,
                "POST",
                TWEETS_URL,
                {**_bearer(access), "Content-Type": "application/json", "Idempotency-Key": key},
                None,
                payload,
                mode,
            )
        except Miss as exc:
            _closed(database, business_id, key, "unknown" if exc.unknown else "refused")
            return {"ok": False, "sentence": str(exc), "price": price_line(text), "published": False}
        if response.status_code != 201:
            _closed(database, business_id, key, "refused")
            return {"ok": False, "sentence": str(_fail_status(response)), "price": price_line(text), "published": False}
        data = _json(response)
        if data is None:
            _closed(database, business_id, key, "unknown")
            return {"ok": False, "sentence": UNKNOWN, "price": price_line(text), "published": False}
        row = data.get("data") if isinstance(data.get("data"), dict) else {}
        post_id = row.get("id") if isinstance(row.get("id"), str) else ""
        if not _POST_ID.fullmatch(post_id):
            _closed(database, business_id, key, "unknown")
            return {"ok": False, "sentence": UNKNOWN, "price": price_line(text), "published": False}
        _closed(database, business_id, key, "sent")
        return {
            "ok": True,
            "sentence": POSTED,
            "published": True,
            "post_id": post_id,
            "price": price_line(text),
            "account": account_target(body),
        }
    except Miss as exc:
        return {"ok": False, "sentence": str(exc), "published": False}


def _same(left: str, right: str) -> bool:
    return hmac.compare_digest(left, right)
