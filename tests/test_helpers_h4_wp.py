"""WordPress publishing. The password is not logged, and a private address is not called.

The real site test is the only place that sets allow_private.
"""

import base64
import json
import socket
import subprocess
import time

import httpx
import pytest

import outbound
import sitedraft
import wordpress
from db import DB
from tests.test_api import _agree_and_pin, _fresh, _sign_in
from tests.test_helpers_h1 import PIN

APP = "wp-app-4419"
READER = "read-4419"
PAGE = (
    "<p>Open until 5.</p><!-- wp:paragraph --><p>Fresh bread.</p><!-- /wp:paragraph -->"
    "<table><tr><td>Rye</td></tr></table><p>Call [bakery_hours] today.</p>"
)


def _public(_host, _port, _family, _socktype):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 0))]


def _private(_host, _port, _family, _socktype):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.9.8.7", 0))]


def _basic(user: str, token: str) -> str:
    return "Basic " + base64.b64encode(f"{user}:{token}".encode()).decode("ascii")


class _Redirect(httpx.BaseTransport):
    def __init__(self):
        self.rows = []

    def handle_request(self, request):
        self.rows.append({
            "host": request.url.host,
            "authorization": request.headers.get("authorization"),
        })
        if request.url.host == "other.example":
            return httpx.Response(401, json={"code": "rest_forbidden"})
        return httpx.Response(302, headers={"location": "https://other.example/wp-json/wp/v2/pages"})


class _Desk(httpx.BaseTransport):
    def __init__(self):
        self.pages = {7: PAGE}
        self.posts = {}
        self.next_id = 40
        self.writes = 0
        self.hits = 0

    def handle_request(self, request):
        self.hits += 1
        auth = request.headers.get("authorization") or ""
        if auth == _basic("reader", READER):
            return httpx.Response(403, json={"code": "rest_cannot_edit"})
        if auth != _basic("editor", APP):
            return httpx.Response(401, json={"code": "rest_not_logged_in"})
        path = request.url.path
        if request.method == "GET" and path.endswith("/pages"):
            return httpx.Response(200, json=[self._row(7, "page", "Hours")])
        if request.method == "GET" and path.endswith("/posts"):
            return httpx.Response(200, json=[])
        if request.method == "GET" and "/pages/" in path:
            page_id = int(path.rsplit("/", 1)[-1])
            raw = self.pages.get(page_id)
            if raw is None:
                return httpx.Response(404, json={"code": "rest_post_invalid_id"})
            return httpx.Response(200, json=self._row(page_id, "page", "Hours", raw))
        if request.method == "POST" and path.endswith("/pages"):
            return httpx.Response(201, json={"id": 1})
        if request.method == "POST" and "/pages/" in path:
            page_id = int(path.rsplit("/", 1)[-1])
            payload = json.loads(request.content.decode())
            self.pages[page_id] = str(payload.get("content") or "")
            self.writes += 1
            return httpx.Response(200, json=self._row(page_id, "page", "Hours", self.pages[page_id]))
        if request.method == "POST" and path.endswith("/posts"):
            payload = json.loads(request.content.decode())
            page_id = self.next_id
            self.next_id += 1
            self.posts[page_id] = str(payload.get("content") or "")
            self.writes += 1
            return httpx.Response(201, json={"id": page_id, "link": f"https://shop.example/?p={page_id}"})
        if request.method == "GET" and "/posts/" in path:
            page_id = int(path.rsplit("/", 1)[-1])
            return httpx.Response(200, json=self._row(page_id, "post", "Note", self.posts.get(page_id, "")))
        return httpx.Response(404, json={"code": "rest_no_route"})

    def _row(self, page_id, kind, title, raw=None):
        body = {"id": page_id, "link": f"https://shop.example/{kind}/{page_id}", "title": {"raw": title}}
        if raw is not None:
            body["content"] = {"raw": raw, "rendered": raw}
        return body


def _send(transport):
    def send(method, url, **kwargs):
        return outbound.send(method, url, transport=transport, resolve=_public, **kwargs)

    return send


def _business(tmp_path):
    database = DB(tmp_path / "desk.db")
    business_id = database.create_business("self-hosted", 10000, "{}", {
        "pay": "auto", "read": "auto", "review": "auto", "chat": "auto",
    })
    return database, business_id


def _act(tmp_path, transport, body, company=None):
    if company is None:
        company = _business(tmp_path)
    database, business_id = company
    return wordpress.perform(
        body, send=_send(transport), mode="self-hosted", database=database,
        business_id=business_id, allow_private=False,
    ), transport


def test_plain_http_reaches_only_an_allowed_private_address():
    hop = _Desk()
    with pytest.raises(outbound.OutboundError):
        outbound.send(
            "GET", "http://10.9.8.7/wp-json", transport=hop, resolve=_private, mode="self-hosted",
        )
    assert hop.hits == 0
    got = outbound.send(
        "GET", "http://10.9.8.7/wp-json", transport=hop, resolve=_private,
        allow_private=True, mode="self-hosted",
    )
    assert got.status_code == 401
    assert hop.hits == 1
    with pytest.raises(outbound.OutboundError):
        outbound.send(
            "GET", "http://127.0.0.1/wp-json", transport=hop, allow_private=True, mode="self-hosted",
        )
    assert hop.hits == 1


def test_a_redirect_does_not_send_the_application_password():
    hop = _Redirect()
    with pytest.raises(wordpress.Miss) as caught:
        wordpress.list_titles(
            "https://shop.example", "editor", APP,
            send=_send(hop), allow_private=False, mode="self-hosted",
        )
    assert str(caught.value) == wordpress.REFUSED
    assert APP not in str(caught.value)
    assert hop.rows[0]["host"] == "shop.example"
    assert hop.rows[1]["host"] == "other.example"
    assert hop.rows[1]["authorization"] is None


def test_two_edits_publish_and_undo_on_a_stand_in(tmp_path):
    desk = _Desk()
    company = _business(tmp_path)
    drafted, _hop = _act(tmp_path, desk, {
        "action": "draft", "site": "https://shop.example", "user": "editor", "secret": APP,
        "page_id": 7, "kind": "page", "op": "replace", "old": "Open until 5.", "new": "Open until 6.",
        "also_op": "add_after", "also_old": "Fresh bread.", "also_new": "Rye loaf.",
    })
    assert drafted["ok"] is True, drafted
    assert APP not in json.dumps(drafted)
    assert "<!-- wp:paragraph -->" in drafted["prior"]
    published, _hop = _act(tmp_path, desk, {
        "action": "publish", "site": "https://shop.example", "user": "editor", "secret": APP,
        "page_id": 7, "kind": "page", "op": "replace", "old": "Open until 5.", "new": "Open until 6.",
        "also_op": "add_after", "also_old": "Fresh bread.", "also_new": "Rye loaf.",
        "mark": drafted["mark"], "base": drafted["base"],
    }, company)
    assert published["published"] is True, published
    assert "[bakery_hours]" in desk.pages[7]
    assert "<table>" in desk.pages[7]
    assert "Open until 6." in desk.pages[7]
    assert "Rye loaf." in desk.pages[7]
    again, _hop = _act(tmp_path, desk, {
        "action": "publish", "site": "https://shop.example", "user": "editor", "secret": APP,
        "page_id": 7, "kind": "page", "op": "replace", "old": "Open until 5.", "new": "Open until 6.",
        "mark": drafted["mark"], "base": drafted["base"],
    }, company)
    assert again["sentence"] == wordpress.ALREADY
    undone, _hop = _act(tmp_path, desk, {
        "action": "undo", "site": "https://shop.example", "user": "editor", "secret": APP,
        "page_id": 7, "kind": "page", "mark": published["mark"], "prior": published["prior"],
    }, company)
    assert undone["ok"] is True, undone
    assert desk.pages[7] == PAGE


def test_a_repeated_phrase_and_a_changed_page_are_not_written(tmp_path):
    desk = _Desk()
    desk.pages[7] = "<p>Open until 5.</p><p>Open until 5.</p>"
    drafted, _hop = _act(tmp_path, desk, {
        "action": "draft", "site": "https://shop.example", "user": "editor", "secret": APP,
        "page_id": 7, "kind": "page", "op": "replace", "old": "Open until 5.", "new": "Open until 6.",
    })
    assert drafted["sentence"] == sitedraft.ONCE
    assert desk.writes == 0
    desk.pages[7] = PAGE
    drafted, _hop = _act(tmp_path, desk, {
        "action": "draft", "site": "https://shop.example", "user": "editor", "secret": APP,
        "page_id": 7, "kind": "page", "op": "replace", "old": "Open until 5.", "new": "Open until 6.",
    })
    desk.pages[7] = PAGE.replace("Open until 5.", "Open until 4.")
    published, _hop = _act(tmp_path, desk, {
        "action": "publish", "site": "https://shop.example", "user": "editor", "secret": APP,
        "page_id": 7, "kind": "page", "op": "replace", "old": "Open until 5.", "new": "Open until 6.",
        "mark": drafted["mark"], "base": drafted["base"],
    })
    assert published["sentence"] == sitedraft.CHANGED
    assert "Open until 4." in desk.pages[7]
    assert desk.writes == 0


def test_a_wrong_password_and_a_reader_are_refused(tmp_path):
    desk = _Desk()
    with pytest.raises(wordpress.Miss) as caught:
        _act(tmp_path, desk, {
            "action": "read", "site": "https://shop.example", "user": "editor", "secret": "nope-4419",
        })
    assert str(caught.value) == wordpress.REFUSED
    assert "nope-4419" not in str(caught.value)
    with pytest.raises(wordpress.Miss) as caught:
        _act(tmp_path, desk, {
            "action": "read", "site": "https://shop.example", "user": "reader", "secret": READER,
        })
    assert str(caught.value) == wordpress.NO_RIGHT
    assert desk.writes == 0


def test_an_accent_and_an_emoji_round_trip(tmp_path):
    desk = _Desk()
    desk.pages[7] = "<p>Café 🍞</p>"
    drafted, _hop = _act(tmp_path, desk, {
        "action": "draft", "site": "https://shop.example", "user": "editor", "secret": APP,
        "page_id": 7, "kind": "page", "op": "replace", "old": "Café 🍞", "new": "Café 🥐",
    })
    published, _hop = _act(tmp_path, desk, {
        "action": "publish", "site": "https://shop.example", "user": "editor", "secret": APP,
        "page_id": 7, "kind": "page", "op": "replace", "old": "Café 🍞", "new": "Café 🥐",
        "mark": drafted["mark"], "base": drafted["base"],
    })
    assert published["published"] is True, published
    assert "Café 🥐" in desk.pages[7]


def _owner(monkeypatch, tmp_path, mode="self-hosted"):
    client = _fresh(monkeypatch, tmp_path, mode=mode)
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    return client, headers


def test_demo_and_a_private_address_send_nothing(monkeypatch, tmp_path):
    (tmp_path / "demo").mkdir()
    (tmp_path / "live").mkdir()
    demo, demo_headers = _owner(monkeypatch, tmp_path / "demo", mode="demo")
    blocked = demo.post("/api/helpers/site-live", headers=demo_headers, json={
        "action": "read", "site": "https://shop.example", "user": "editor", "secret": APP,
    })
    assert blocked.status_code == 403
    assert APP not in blocked.text
    client, headers = _owner(monkeypatch, tmp_path / "live")
    hop = _Desk()
    called = []
    real = outbound.send

    def wrapped(method, url, **kwargs):
        called.append(str(url))
        return real(method, url, transport=hop, resolve=_private, **kwargs)

    monkeypatch.setattr(outbound, "send", wrapped)
    made = client.post("/api/helpers/site-live", headers=headers, json={
        "action": "read", "site": "https://shop.example", "user": "editor", "secret": APP,
    })
    assert made.status_code == 200, made.text
    assert made.json()["ok"] is False
    assert APP not in made.text
    assert hop.hits == 0
    seen = len(called)
    plain = client.post("/api/helpers/site-live", headers=headers, json={
        "action": "read", "site": "http://127.0.0.1/wp", "user": "editor", "secret": APP,
    })
    assert plain.json()["ok"] is False
    assert len(called) == seen
    assert hop.hits == 0
    activity = client.get("/api/activity", headers=headers).text
    assert APP not in activity


def _run(args, timeout=180):
    return subprocess.run(  # noqa: S603, S607  argument list is written here; the shell is not used; the program is docker
        args, text=True, capture_output=True, timeout=timeout,
    )


def _docker(args, timeout=180):
    done = _run(args, timeout)
    if done.returncode != 0:
        tail = "\n".join((done.stderr or done.stdout or "").splitlines()[-20:])
        raise AssertionError(tail)
    return done.stdout.strip()


def test_real_wordpress_publishes_reads_back_and_undoes(tmp_path):
    """Official WordPress and MariaDB. allow_private is set only in this test."""
    net = "ab-wp-net"
    db_name = "ab-wp-db"
    app_name = "ab-wp-app"
    db_mark = "db-pass-4419"
    _run(["docker", "rm", "-f", "-v", app_name, db_name])
    _run(["docker", "network", "rm", net])
    try:
        _docker(["docker", "network", "create", net])
        _docker(["docker", "pull", "mariadb:11"], timeout=900)
        _docker(["docker", "pull", "wordpress:6"], timeout=900)
        _docker(["docker", "pull", "wordpress:cli"], timeout=900)
        _docker([
            "docker", "run", "-d", "--name", db_name, "--network", net,
            "-e", "MARIADB_DATABASE=wordpress",
            "-e", "MARIADB_USER=wp",
            "-e", f"MARIADB_PASSWORD={db_mark}",
            "-e", f"MARIADB_ROOT_PASSWORD={db_mark}",
            "mariadb:11",
        ])
        _docker([
            "docker", "run", "-d", "--name", app_name, "--network", net,
            "-e", f"WORDPRESS_DB_HOST={db_name}",
            "-e", "WORDPRESS_DB_USER=wp",
            "-e", f"WORDPRESS_DB_PASSWORD={db_mark}",
            "-e", "WORDPRESS_DB_NAME=wordpress",
            "-e", "WORDPRESS_CONFIG_EXTRA=define('WP_ENVIRONMENT_TYPE', 'local');",
            "wordpress:6",
        ])
        # Loopback stays blocked. The container's own private address is the one this test may call.
        ip = ""
        deadline = time.time() + 90
        while time.time() < deadline and not ip:
            done = _run([
                "docker", "inspect", "-f",
                "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}", app_name,
            ])
            found = (done.stdout or "").strip()
            if found and "." in found:
                ip = found
            else:
                time.sleep(1)
        if not ip:
            raise AssertionError("WordPress did not start")
        site = f"http://{ip}"
        deadline = time.time() + 180
        while time.time() < deadline:
            try:
                response = httpx.get(site + "/wp-login.php", timeout=3)
                if response.status_code < 500:
                    break
            except (httpx.HTTPError, OSError):
                time.sleep(2)
        else:
            raise AssertionError("WordPress did not start")
        cli = [
            "docker", "run", "--rm", "--network", net, "--volumes-from", app_name,
            "-e", f"WORDPRESS_DB_HOST={db_name}",
            "-e", "WORDPRESS_DB_USER=wp",
            "-e", f"WORDPRESS_DB_PASSWORD={db_mark}",
            "-e", "WORDPRESS_DB_NAME=wordpress",
            "wordpress:cli", "wp",
        ]
        installed = False
        deadline = time.time() + 180
        while time.time() < deadline and not installed:
            done = _run(cli + ["core", "is-installed"])
            if done.returncode == 0:
                installed = True
                break
            made = _run(cli + [
                "core", "install", f"--url={site}", "--title=Bakery",
                "--admin_user=admin", "--admin_password=admin-4419",
                "--admin_email=admin@example.com", "--skip-email",
            ])
            if made.returncode == 0:
                installed = True
                break
            time.sleep(3)
        if not installed:
            raise AssertionError("WordPress install did not finish")
        _docker(cli + ["rewrite", "structure", "/%postname%/", "--hard"])
        _docker(cli + ["rewrite", "flush", "--hard"])
        _docker(cli + ["user", "create", "editor", "editor@example.com", "--role=editor", "--user_pass=editor-4419"])
        _docker(cli + ["user", "create", "reader", "reader@example.com", "--role=subscriber", "--user_pass=reader-4419"])
        editor_token = _docker(cli + ["user", "application-password", "create", "editor", "Betty", "--porcelain"])
        reader_token = _docker(cli + ["user", "application-password", "create", "reader", "Betty", "--porcelain"])
        classic = _docker(cli + [
            "post", "create", "--post_type=page", "--post_status=publish", "--post_title=Hours",
            "--post_content=<p>Open until 5.</p><p>Fresh bread.</p>", "--porcelain",
        ])
        blocks = _docker(cli + [
            "post", "create", "--post_type=page", "--post_status=publish", "--post_title=Visit",
            "--post_content=<!-- wp:paragraph --><p>Café 🍞</p><!-- /wp:paragraph --><table><tr><td>Rye</td></tr></table><p>Call [bakery_hours] today.</p>",
            "--porcelain",
        ])
        repeated = _docker(cli + [
            "post", "create", "--post_type=page", "--post_status=publish", "--post_title=Twice",
            "--post_content=<p>Open until 5. Open until 5.</p>", "--porcelain",
        ])
        database, business_id = _business(tmp_path)

        def act(body):
            return wordpress.perform(
                body, send=outbound.send, mode="self-hosted", database=database,
                business_id=business_id, allow_private=True,
            )

        listed = act({
            "action": "read", "site": site, "user": "editor", "secret": editor_token,
        })
        assert listed["ok"] is True, listed["sentence"]
        assert any(row["id"] == int(classic) for row in listed["pages"])
        assert editor_token not in json.dumps(listed)
        with pytest.raises(wordpress.Miss) as caught:
            act({"action": "read", "site": site, "user": "editor", "secret": "nope-4419"})
        assert str(caught.value) == wordpress.REFUSED
        with pytest.raises(wordpress.Miss) as caught:
            act({"action": "read", "site": site, "user": "reader", "secret": reader_token})
        assert str(caught.value) == wordpress.NO_RIGHT
        drafted = act({
            "action": "draft", "site": site, "user": "editor", "secret": editor_token,
            "page_id": int(blocks), "kind": "page", "op": "replace", "old": "Café 🍞", "new": "Café 🥐",
        })
        assert drafted["ok"] is True, drafted
        assert "<!-- wp:paragraph -->" in drafted["prior"]
        _docker(cli + ["post", "update", blocks, "--post_content=<p>Changed in between.</p>"])
        missed = act({
            "action": "publish", "site": site, "user": "editor", "secret": editor_token,
            "page_id": int(blocks), "kind": "page", "op": "replace", "old": "Café 🍞", "new": "Café 🥐",
            "mark": drafted["mark"], "base": drafted["base"],
        })
        assert missed["sentence"] == sitedraft.CHANGED
        _docker(cli + ["post", "update", blocks, f"--post_content={drafted['prior']}"])
        published = act({
            "action": "publish", "site": site, "user": "editor", "secret": editor_token,
            "page_id": int(blocks), "kind": "page", "op": "replace", "old": "Café 🍞", "new": "Café 🥐",
            "mark": drafted["mark"], "base": drafted["base"],
        })
        assert published["published"] is True, published
        back = act({
            "action": "draft", "site": site, "user": "editor", "secret": editor_token,
            "page_id": int(blocks), "kind": "page", "op": "replace", "old": "Café 🥐", "new": "Café 🍞",
        })
        assert "[bakery_hours]" in back["prior"]
        assert "<table>" in back["prior"]
        undone = act({
            "action": "undo", "site": site, "user": "editor", "secret": editor_token,
            "page_id": int(blocks), "kind": "page", "mark": published["mark"], "prior": published["prior"],
        })
        assert undone["ok"] is True, undone
        twice = act({
            "action": "draft", "site": site, "user": "editor", "secret": editor_token,
            "page_id": int(repeated), "kind": "page", "op": "replace", "old": "Open until 5.", "new": "Open until 6.",
        })
        assert twice["sentence"] == sitedraft.ONCE
        both = act({
            "action": "draft", "site": site, "user": "editor", "secret": editor_token,
            "page_id": int(classic), "kind": "page", "op": "replace", "old": "Open until 5.", "new": "Open until 6.",
            "also_op": "add_after", "also_old": "Fresh bread.", "also_new": "Rye loaf.",
        })
        assert both["ok"] is True, both
        sent = act({
            "action": "publish", "site": site, "user": "editor", "secret": editor_token,
            "page_id": int(classic), "kind": "page", "op": "replace", "old": "Open until 5.", "new": "Open until 6.",
            "also_op": "add_after", "also_old": "Fresh bread.", "also_new": "Rye loaf.",
            "mark": both["mark"], "base": both["base"],
        })
        assert sent["published"] is True, sent
        second = act({
            "action": "publish", "site": site, "user": "editor", "secret": editor_token,
            "page_id": int(classic), "kind": "page", "op": "replace", "old": "Open until 5.", "new": "Open until 6.",
            "also_op": "add_after", "also_old": "Fresh bread.", "also_new": "Rye loaf.",
            "mark": both["mark"], "base": both["base"],
        })
        assert second["sentence"] == wordpress.ALREADY
        removed = editor_token
        _docker(cli + ["user", "application-password", "delete", "editor", "--all"])
        with pytest.raises(wordpress.Miss) as caught:
            act({"action": "read", "site": site, "user": "editor", "secret": removed})
        assert str(caught.value) == wordpress.REFUSED
    finally:
        _run(["docker", "rm", "-f", "-v", app_name, db_name])
        _run(["docker", "network", "rm", net])
