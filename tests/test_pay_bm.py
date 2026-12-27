"""Browser hosts, leaked sessions, one Playwright thread, and stamped controls."""

import threading
import time
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from fastapi.testclient import TestClient

from betty_browser.drivers import DriverError, HtmlSession, PlaywrightPool, PlaywrightSession
from hosts import page_host

HOST = "moss-4418.example"
PIN = "sso-7721.example"
PAGE = """<html><title>Sign in</title><body>
<form method="post" action="/enter">
<label>Username <input name="user" autocomplete="username"></label>
<button id=":r7:" type="submit">Sign in</button>
</form></body></html>"""


def _mock(session, handler):
    session.client = httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=False)


def test_backslash_userinfo_and_control_addresses_are_refused():
    session = HtmlSession(HOST)
    calls = []

    def handler(request):
        calls.append(str(request.url))
        return httpx.Response(200, text="no")

    _mock(session, handler)
    try:
        with pytest.raises(DriverError, match="outside this run"):
            session.goto(f"https://x.example\\@{HOST}/")
        with pytest.raises(DriverError, match="outside this run"):
            session.goto(f"https://{HOST}@10.0.0.5/")
        assert page_host(f"https://{HOST}/\nstart") == ""
        assert calls == []
    finally:
        session.close()


def test_a_private_landing_is_refused_after_navigation():
    class Page:
        def __init__(self):
            self.url = ""

        def route(self, *_args, **_kwargs):
            return None

        def on(self, *_args, **_kwargs):
            return None

        def goto(self, url, **_kwargs):
            self.url = "https://10.4.4.4/landed"

    class Browser:
        def __init__(self, page):
            self.page = page

        def new_context(self, **_kwargs):
            return self

        def new_page(self):
            return self.page

        def on(self, *_args, **_kwargs):
            return None

    session = PlaywrightSession(HOST, Browser(Page()))
    with pytest.raises(DriverError, match="outside this run"):
        session.goto(f"https://{HOST}/start")


def test_subdomain_login_clicks_the_stamped_control():
    seen = []

    def handler(request):
        seen.append(request.method)
        if request.method == "GET":
            return httpx.Response(200, text=PAGE)
        return httpx.Response(200, text="<html><title>In</title><body><p>Ready</p></body></html>")

    session = HtmlSession(HOST, [PIN])
    _mock(session, handler)
    try:
        session.goto(f"https://login.{HOST}/sign-in")
        outline = session.outline()
        button = next(row for row in outline["buttons"] if row["text"] == "Sign in")
        assert button["ref"]
        assert not button["ref"].startswith("id:")
        assert ":r7:" not in button["ref"]
        session.act("click", button["ref"], "")
        assert "POST" in seen
        session.goto(f"https://{PIN}/start")
        with pytest.raises(DriverError, match="outside this run"):
            session.goto("https://other-7721.example/start")
    finally:
        session.close()


def test_self_hosted_refuses_a_private_host_until_the_switch_is_on(monkeypatch):
    monkeypatch.setenv("ALLOWED_HOSTS", "")
    monkeypatch.setenv("BETTY_MODE", "self-hosted")
    monkeypatch.setenv("BROWSER_TOKEN", "browser-test-token")
    monkeypatch.setenv("BROWSER_DRIVER", "html")
    monkeypatch.delenv("BROWSER_ALLOW_PRIVATE", raising=False)
    import betty_browser.server as browser_gate
    monkeypatch.setattr(browser_gate, "_driver_name", lambda: "html")
    monkeypatch.delenv("SAMPLE_BILLER_HOST", raising=False)
    import betty_browser.server as browser

    client = TestClient(browser.app)
    headers = {"Authorization": "Bearer browser-test-token"}
    try:
        refused = client.post("/sessions", headers=headers, json={"allow_host": "10.9.8.7"})
        assert refused.status_code == 403
        opened = client.post("/sessions", headers=headers, json={"allow_host": HOST})
        assert opened.status_code == 200, opened.text
        monkeypatch.setenv("BROWSER_ALLOW_PRIVATE", "1")
        private = client.post("/sessions", headers=headers, json={"allow_host": "10.9.8.7"})
        assert private.status_code == 200, private.text
    finally:
        for sid in list(browser._SESSIONS):
            browser._drop(sid)


def test_leaked_sessions_close_on_the_timer(monkeypatch):
    monkeypatch.setenv("ALLOWED_HOSTS", HOST)
    monkeypatch.setenv("BROWSER_TOKEN", "browser-test-token")
    monkeypatch.setenv("BROWSER_DRIVER", "html")
    monkeypatch.setenv("BROWSER_RUN_TIMEOUT_SECONDS", "1")
    monkeypatch.setenv("BETTY_MODE", "test")
    import betty_browser.server as browser

    client = TestClient(browser.app)
    headers = {"Authorization": "Bearer browser-test-token"}
    opened = []
    drivers = []
    try:
        for _ in range(2):
            row = client.post("/sessions", headers=headers, json={"allow_host": HOST})
            assert row.status_code == 200, row.text
            sid = row.json()["id"]
            opened.append(sid)
            driver = browser._SESSIONS[sid]["driver"]
            driver.typed["field"] = "moss-secret-4418"
            drivers.append(driver)
        time.sleep(3.2)
        for sid in opened:
            assert sid not in browser._SESSIONS
        for driver in drivers:
            assert driver.typed == {}
            assert driver.closed()
        third = client.post("/sessions", headers=headers, json={"allow_host": HOST})
        assert third.status_code == 200, third.text
    finally:
        for sid in list(browser._SESSIONS):
            browser._drop(sid)


class _Request:
    def __init__(self, url, method, navigation):
        self.url = url
        self.method = method
        self._navigation = navigation

    def is_navigation_request(self):
        return self._navigation


class _Route:
    def __init__(self, request):
        self.request = request
        self.action = ""

    def abort(self):
        self.action = "abort"

    def continue_(self):
        self.action = "continue"

    def fallback(self):
        self.action = "fallback"


def test_vendor_subresources_and_a_pinned_host_load():
    session = PlaywrightSession.__new__(PlaywrightSession)
    session.allow_host = HOST
    session.pinned = [PIN]
    session.sample_host = ""
    asset = _Route(_Request(f"https://cdn.{HOST}/app.js", "GET", False))
    session._gate(asset)
    assert asset.action == "continue"
    pinned = _Route(_Request(f"https://{PIN}/start", "GET", True))
    session._gate(pinned)
    assert pinned.action == "fallback"
    stranger = _Route(_Request("https://other-7721.example/app.js", "GET", False))
    session._gate(stranger)
    assert stranger.action == "abort"


def test_two_runs_at_once_finish_on_one_playwright_thread():
    pool = PlaywrightPool()

    class Page:
        def __init__(self):
            self.names = []

        def route(self, *_args, **_kwargs):
            return None

        def on(self, *_args, **_kwargs):
            return None

        def goto(self, _url, **_kwargs):
            self.names.append(threading.current_thread().name)
            time.sleep(0.05)

    class Browser:
        def __init__(self, page):
            self.page = page

        def new_context(self, **_kwargs):
            return self

        def new_page(self):
            return self.page

        def on(self, *_args, **_kwargs):
            return None

    pages = [Page(), Page()]
    sessions = [PlaywrightSession(HOST, Browser(page), pool=pool) for page in pages]

    def go(session):
        session.goto(f"https://login.{HOST}/pay")

    with ThreadPoolExecutor(max_workers=2) as pool_threads:
        list(pool_threads.map(go, sessions))
    assert pages[0].names == ["betty-playwright"]
    assert pages[1].names == ["betty-playwright"]
