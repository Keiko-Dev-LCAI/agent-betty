"""X stand-in. No real account and no local server."""

import base64
import hashlib
import logging
import subprocess
import sys
import textwrap
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import outbound
import rolegate
import server
import socialdraft
import xpost
from tests.bzutil import call_js, js_dir
from tests.test_api import _agree_and_pin, _fresh, _sign_in
from tests.test_helpers_h1 import _approver

PIN = "482913"
ROOT = Path(__file__).resolve().parents[1]
APP_ID = "app-client-4419"
APP_MARK = "app-mark-4419"
HELD_ACCESS = "held-access-4419"
HELD_REFRESH = "held-refresh-4419"
NEXT_ACCESS = "next-access-4419"
NEXT_REFRESH = "next-refresh-4419"
POST_TEXT = "Rye loaves are out this morning."
REDIRECT = "https://desk.example/connect/x"
CHALLENGE = "a" * 43
STATE = "b" * 22
OTHER = "c" * 22
VERIFIER = "d" * 43
CODE = "code-4419xx"


class Reply:
    def __init__(self, status, payload=None, headers=None):
        self.status_code = status
        self._payload = {} if payload is None else payload
        self.headers = headers or {}

    def json(self):
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


def _owner(monkeypatch, tmp_path, mode="self-hosted"):
    client = _fresh(monkeypatch, tmp_path, mode=mode)
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    return client, headers


def _business(client, headers):
    return client.get("/api/me", headers=headers).json()["business_id"]


def _live(client, headers, body):
    return client.post("/api/helpers/post-live", headers=headers, json=body)


def _install(monkeypatch, answer):
    seen = []

    def fake_send(method, url, **kwargs):
        assert kwargs.get("allow_private") is False
        assert str(url).startswith("https://api.x.com/")
        assert "127.0.0.1" not in str(url)
        seen.append({
            "method": method,
            "url": url,
            "json": kwargs.get("json"),
            "content": kwargs.get("content"),
            "headers": kwargs.get("headers") or {},
        })
        reply = answer(method, url, kwargs)
        if isinstance(reply, BaseException):
            raise reply
        return reply

    monkeypatch.setattr(outbound, "send", fake_send)
    return seen


def _tokens(access, refresh, expires=7200):
    body = {"access_token": access, "refresh_token": refresh}
    if expires is not None:
        body["expires_in"] = expires
    return Reply(200, body)


def _publish(text=POST_TEXT, **extra):
    body = {
        "action": "publish",
        "text": text,
        "key": socialdraft.draft_key("x", text),
        "access_token": HELD_ACCESS,
        "expires_at": int(time.time() * 1000) + 3_600_000,
        "account": "bakerydesk",
    }
    body.update(extra)
    return body


def _quiet(client, headers, needle):
    logged = client.get("/api/activity", headers=headers).text
    assert needle not in logged
    assert POST_TEXT not in logged


def test_the_length_library_loads_without_pkg_resources():
    code = textwrap.dedent("""
    import importlib.abc
    import sys

    class Hide(importlib.abc.MetaPathFinder):
        def find_spec(self, fullname, path, target=None):
            if fullname == "pkg_resources" or fullname.startswith("pkg_resources."):
                raise ModuleNotFoundError(fullname)
            return None

    sys.meta_path.insert(0, Hide())
    import xpost
    line = xpost.price_line("See https://shop.example.com/rye today.")
    if "0.200" not in line:
        raise SystemExit(line)
    if not xpost.parse_tweet("Rye loaves are out this morning.").valid:
        raise SystemExit("short")
    if xpost.parse_tweet("a" * 281).valid:
        raise SystemExit("long")
    """)
    done = subprocess.run(  # noqa: S603  the interpreter and this string are fixed
        [sys.executable, "-c", code],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr or done.stdout


def test_the_return_page_hides_the_code(monkeypatch, tmp_path):
    client, _headers = _owner(monkeypatch, tmp_path)
    assert rolegate.gaps(client.app.router.routes) == []
    assert rolegate.TABLE[("POST", "/api/helpers/post-live")] == "owner"
    assert rolegate.TABLE[("GET", "/connect/x")] == "public"
    assert "/connect/x" not in server.SITEMAP_PATHS
    page = client.get("/connect/x?code=abc&state=def")
    assert page.status_code == 200
    assert "abc" not in page.text
    assert "def" not in page.text
    assert "no-store" in page.headers["cache-control"].lower()
    assert page.headers["x-robots-tag"] == "noindex"
    record = logging.LogRecord("uvicorn.access", logging.INFO, __file__, 1, "GET /connect/x?code=abc&state=def", (), None)
    record.request_line = "GET /connect/x?code=abc&state=def HTTP/1.1"
    assert xpost.RedactConnect().filter(record) is True
    assert record.request_line == "GET /connect/x"
    assert "abc" not in str(record.msg)
    source = (ROOT / "xpost.py").read_text(encoding="utf-8")
    assert "allow_private=True" not in source
    assert "allow_private=False" in source
    folder = js_dir(tmp_path)
    script = r"""
import { handoff, connectForm } from "./xconnect.js";
const result = handoff("?code=abc&state=def");
if (result.path !== "/connect/x") throw new Error("path");
if (result.sentence.includes("abc") || result.path.includes("abc")) throw new Error("leaked");
if (result.message.code !== "abc" || result.message.state !== "def") throw new Error("message");
const form = connectForm({ xNote: "X's price may change." });
const field = form.split('name="x_secret"')[1].split(">")[0];
if (!field.includes('type="password"') || field.includes("data-live") || field.includes("value=")) throw new Error("field");
if (form.includes("goes out")) throw new Error("goes out");
console.log("ok");
"""
    done = call_js(folder, script)
    assert done.returncode == 0, done.stderr or done.stdout
    app = (ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")
    for name in ("function loadXNote", "async function connectX", "async function postToX", "async function disconnectX", "async function attachXPicture"):
        assert name in app
    kept = app.split("function rememberPostDraft", 1)[1].split("\nfunction ", 1)[0]
    assert "price:" in kept
    connect = app.split("async function connectX", 1)[1].split("\nasync function ", 1)[0]
    post = app.split("async function postToX", 1)[1].split("\nasync function ", 1)[0]
    assert "sessionStorage" not in connect
    assert "sessionStorage" not in post
    assert "openSignIn" in connect
    assert "need_refresh" in post


def test_info_and_the_draft_name_the_price(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    seen = _install(monkeypatch, lambda *_args: (_ for _ in ()).throw(AssertionError("called")))
    info = _live(client, headers, {"action": "info"})
    assert info.status_code == 200, info.text
    note = info.json()["note"]
    assert "2026-12-25" in note
    assert "0.015" in note and "0.200" in note
    assert info.json()["fresh"] == xpost.FRESH
    assert seen == []
    plain = client.post("/api/helpers/post-draft", headers=headers, json={
        "action": "draft", "place": "x", "text": POST_TEXT, "name": "North Bakery",
    })
    assert plain.status_code == 200
    assert "0.015" in plain.json()["price"]
    linked = client.post("/api/helpers/post-draft", headers=headers, json={
        "action": "draft", "place": "x", "text": "See https://shop.example.com/rye today.", "name": "North Bakery",
    })
    assert "0.200" in linked.json()["price"]
    demo_dir = tmp_path / "demo"
    demo_dir.mkdir()
    demo, demo_headers = _owner(monkeypatch, demo_dir, mode="demo")
    demo_draft = demo.post("/api/helpers/post-draft", headers=demo_headers, json={
        "action": "draft", "place": "x", "text": POST_TEXT, "name": "North Bakery",
    })
    assert demo_draft.json()["price"] == ""
    refused = _live(demo, demo_headers, _publish())
    assert refused.status_code == 403
    assert seen == []


def test_authorize_stays_on_x_and_a_wrong_state_does_not_call(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    seen = _install(monkeypatch, lambda *_args: (_ for _ in ()).throw(AssertionError("called")))
    opened = _live(client, headers, {
        "action": "authorize",
        "client_id": APP_ID,
        "redirect_uri": REDIRECT,
        "state": STATE,
        "code_challenge": CHALLENGE,
    })
    assert opened.status_code == 200, opened.text
    url = opened.json()["url"]
    parsed = urlparse(url)
    assert parsed.scheme == "https"
    assert parsed.netloc == "x.com"
    assert parsed.path == "/i/oauth2/authorize"
    query = parse_qs(parsed.query)
    assert query["code_challenge_method"] == ["S256"]
    assert query["code_challenge"] == [CHALLENGE]
    assert APP_MARK not in url
    assert "client_secret" not in url
    scope = query["scope"][0]
    for name in ("tweet.read", "tweet.write", "users.read", "media", "offline.access"):
        assert name in scope
    for banned in ("like.read", "follows.write", "dm.read", "tweet.moderate.write", "users.email"):
        assert banned not in scope
    blocked = _live(client, headers, {
        "action": "authorize",
        "client_id": APP_ID,
        "redirect_uri": "http://desk.example/connect/x",
        "state": STATE,
        "code_challenge": CHALLENGE,
    })
    assert blocked.json()["sentence"] == xpost.NEED_HTTPS
    missed = _live(client, headers, {
        "action": "connect",
        "client_id": APP_ID,
        "client_secret": APP_MARK,
        "redirect_uri": REDIRECT,
        "state": STATE,
        "expect": OTHER,
        "code": CODE,
        "verifier": VERIFIER,
    })
    assert missed.json()["sentence"] == xpost.STATE
    assert seen == []
    denied = client.post("/api/helpers/post-live", json={"action": "info"})
    assert denied.status_code == 401
    approver = _approver(client, headers)
    assert client.post("/api/helpers/post-live", headers=approver, json={"action": "info"}).status_code == 403
    extra = _live(client, headers, {"action": "info", "note": "no"})
    assert extra.status_code == 422
    floated = _publish()
    floated["expires_at"] = 1.5
    assert _live(client, headers, floated).status_code == 422


def test_a_post_is_sent_once_on_201(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    business = _business(client, headers)

    def answer(_method, url, _kwargs):
        if url == xpost.TWEETS_URL:
            return Reply(201, {"data": {"id": "1789"}})
        raise AssertionError(url)

    seen = _install(monkeypatch, answer)
    body = _publish()
    made = _live(client, headers, body)
    assert made.status_code == 200, made.text
    assert made.json()["sentence"] == xpost.POSTED
    assert made.json()["published"] is True
    assert made.json()["post_id"] == "1789"
    assert HELD_ACCESS not in made.text
    key = body["key"]
    assert client.app.state.box.db.post_state(business, key) == "sent"
    assert seen[0]["headers"]["Idempotency-Key"] == key
    assert seen[0]["json"] == {"text": POST_TEXT}
    again = _live(client, headers, body)
    assert again.json()["sentence"] == xpost.AGAIN
    assert again.json()["published"] is False
    assert len(seen) == 1
    _quiet(client, headers, HELD_ACCESS)
    entries = client.get("/api/activity", headers=headers).json()["entries"]
    assert any(row["action"] == "helper_publish" and row["target"] == "bakerydesk" for row in entries)


def test_x_refusals_do_not_send_again(monkeypatch, tmp_path):
    cases = (
        (401, {}, xpost.CONNECT),
        (402, {}, xpost.NO_CREDITS),
        (403, {}, xpost.DENIED),
        (429, {"Retry-After": "12"}, "X asked to wait 12 seconds. Nothing was posted again."),
        (302, {"location": "https://api.x.com/2/tweets"}, xpost.DENIED),
    )
    for index, (status, headers_in, sentence) in enumerate(cases):
        desk = tmp_path / f"desk-{index}"
        desk.mkdir()
        client, headers = _owner(monkeypatch, desk)

        def answer(_method, url, _kwargs, status=status, headers_in=headers_in):
            if url == xpost.TWEETS_URL:
                return Reply(status, {}, headers_in)
            raise AssertionError(url)

        seen = _install(monkeypatch, answer)
        body = _publish()
        made = _live(client, headers, body)
        assert made.json()["sentence"] == sentence
        assert made.json()["published"] is False
        assert HELD_ACCESS not in made.text
        assert client.app.state.box.db.post_state(_business(client, headers), body["key"]) == "refused"
        second = _live(client, headers, body)
        assert second.json()["published"] is False
        assert len(seen) == 1
        _quiet(client, headers, HELD_ACCESS)


def test_a_missed_answer_is_unknown_and_is_not_retried(monkeypatch, tmp_path):
    for index, message in enumerate(("timed out", "The connection was cut")):
        desk = tmp_path / f"miss-{index}"
        desk.mkdir()
        client, headers = _owner(monkeypatch, desk)

        def answer(_method, url, _kwargs, message=message):
            if url == xpost.TWEETS_URL:
                raise outbound.OutboundError(message)
            raise AssertionError(url)

        seen = _install(monkeypatch, answer)
        body = _publish()
        made = _live(client, headers, body)
        assert made.json()["sentence"] == xpost.UNKNOWN
        assert made.json()["published"] is False
        assert client.app.state.box.db.post_state(_business(client, headers), body["key"]) == "unknown"
        second = _live(client, headers, body)
        assert second.json()["sentence"] == xpost.STARTED
        assert len(seen) == 1
        _quiet(client, headers, HELD_ACCESS)
    blank_dir = tmp_path / "blank"
    blank_dir.mkdir()
    client, headers = _owner(monkeypatch, blank_dir)

    def blank(_method, url, _kwargs):
        if url == xpost.TWEETS_URL:
            return Reply(201, {"data": {}})
        raise AssertionError(url)

    _install(monkeypatch, blank)
    body = _publish()
    made = _live(client, headers, body)
    assert made.json()["sentence"] == xpost.UNKNOWN
    assert client.app.state.box.db.post_state(_business(client, headers), body["key"]) == "unknown"


def test_refresh_is_one_at_a_time(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    business = _business(client, headers)

    def answer(_method, url, _kwargs):
        if url == xpost.EXCHANGE_URL:
            return _tokens(NEXT_ACCESS, NEXT_REFRESH)
        raise AssertionError(url)

    seen = _install(monkeypatch, answer)
    body = {
        "action": "refresh",
        "client_id": APP_ID,
        "client_secret": APP_MARK,
        "refresh_token": HELD_REFRESH,
    }
    first = _live(client, headers, body)
    assert first.json()["save"] is True
    assert first.json()["access_token"] == NEXT_ACCESS
    assert first.json()["refresh_token"] == NEXT_REFRESH
    assert HELD_REFRESH not in first.json()["sentence"]
    second = _live(client, headers, body)
    assert second.json()["sentence"] == xpost.USED
    assert "access_token" not in second.json()
    assert len(seen) == 1
    key = hashlib.sha256(b"x-refresh\n" + HELD_REFRESH.encode()).hexdigest()
    assert client.app.state.box.db.post_state(business, key) == "sent"
    other_dir = tmp_path / "other"
    other_dir.mkdir()
    other, other_headers = _owner(monkeypatch, other_dir)
    other_business = _business(other, other_headers)
    waiting = hashlib.sha256(b"x-refresh\n" + NEXT_REFRESH.encode()).hexdigest()
    assert other.app.state.box.db.begin_post(other_business, waiting, "x") == "took"
    inflight = _live(other, other_headers, {
        "action": "refresh",
        "client_id": APP_ID,
        "client_secret": APP_MARK,
        "refresh_token": NEXT_REFRESH,
    })
    assert inflight.json()["sentence"] == xpost.REFRESHING
    assert len(seen) == 1
    assert other.app.state.box.db.post_state(other_business, waiting) == "unknown"


def test_a_refresh_without_a_new_token_is_refused(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)

    def answer(_method, url, _kwargs):
        if url == xpost.EXCHANGE_URL:
            return Reply(200, {"access_token": NEXT_ACCESS})
        raise AssertionError(url)

    _install(monkeypatch, answer)
    made = _live(client, headers, {
        "action": "refresh",
        "client_id": APP_ID,
        "client_secret": APP_MARK,
        "refresh_token": HELD_REFRESH,
    })
    assert made.json()["ok"] is False
    assert made.json()["sentence"] == xpost.CONNECT
    assert "access_token" not in made.json()
    key = hashlib.sha256(b"x-refresh\n" + HELD_REFRESH.encode()).hexdigest()
    assert client.app.state.box.db.post_state(_business(client, headers), key) == "refused"


def test_connect_saves_a_nameless_account_when_the_read_fails(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)

    def answer(_method, url, _kwargs):
        if url == xpost.EXCHANGE_URL:
            return _tokens(HELD_ACCESS, HELD_REFRESH, None)
        if url.startswith("https://api.x.com/2/users/me"):
            return Reply(500, {})
        raise AssertionError(url)

    seen = _install(monkeypatch, answer)
    made = _live(client, headers, {
        "action": "connect",
        "client_id": APP_ID,
        "client_secret": APP_MARK,
        "redirect_uri": REDIRECT,
        "state": STATE,
        "expect": STATE,
        "code": CODE,
        "verifier": VERIFIER,
    })
    body = made.json()
    assert body["save"] is True
    assert body["account"] == ""
    assert body["expires_in"] == 7200
    assert body["access_token"] == HELD_ACCESS
    assert HELD_ACCESS not in body["sentence"]
    assert [row["url"] for row in seen] == [xpost.EXCHANGE_URL, xpost.ME_URL]
    _quiet(client, headers, HELD_ACCESS)
    _quiet(client, headers, APP_MARK)


def test_a_picture_is_uploaded_before_the_post(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    raw = b"\xff\xd8" + b"\x00" * 20
    picture = base64.b64encode(raw).decode("ascii")

    def answer(_method, url, _kwargs):
        if url == xpost.MEDIA_INIT:
            return Reply(201, {"data": {"id": "42"}})
        if url.endswith("/append"):
            return Reply(204, {})
        if url.endswith("/finalize"):
            return Reply(200, {"data": {}})
        if url == xpost.TWEETS_URL:
            return Reply(201, {"data": {"id": "99"}})
        raise AssertionError(url)

    seen = _install(monkeypatch, answer)
    body = _publish(picture=picture)
    made = _live(client, headers, body)
    assert made.json()["published"] is True
    assert made.json()["post_id"] == "99"
    urls = [row["url"] for row in seen]
    assert urls == [
        xpost.MEDIA_INIT,
        "https://api.x.com/2/media/upload/42/append",
        "https://api.x.com/2/media/upload/42/finalize",
        xpost.TWEETS_URL,
    ]
    assert seen[3]["json"] == {"text": POST_TEXT, "media": {"media_ids": ["42"]}}
    assert raw in seen[1]["content"]
    assert picture not in client.get("/api/activity", headers=headers).text
    failed_dir = tmp_path / "failed"
    failed_dir.mkdir()
    failed, failed_headers = _owner(monkeypatch, failed_dir)

    def reject(_method, url, _kwargs):
        if url == xpost.MEDIA_INIT:
            return Reply(400, {})
        raise AssertionError(url)

    _install(monkeypatch, reject)
    missed = _live(failed, failed_headers, _publish(picture=picture))
    assert missed.json()["published"] is False
    assert missed.json()["sentence"] == xpost.PICTURE_NO or missed.json()["sentence"] == xpost.DENIED
    assert failed.app.state.box.db.post_state(_business(failed, failed_headers), socialdraft.draft_key("x", POST_TEXT)) == ""
