"""The browser client keeps the step and the browser's own detail."""

import pytest
from fastapi.testclient import TestClient

from browser_client import BrowserClient, BrowserError


class _Response:
    def __init__(self, status, detail):
        self.status_code = status
        self.content = b"{}"
        self._detail = detail

    def json(self):
        return {"detail": self._detail}


class _Client:
    def __init__(self, response):
        self.response = response

    def request(self, method, url, headers=None, json=None):
        return self.response

    def close(self):
        return None


def _client(status, detail):
    browser = BrowserClient("http://browser.test", "token")
    browser._open_client = lambda timeout: _Client(_Response(status, detail))
    browser.close = lambda sid: None
    return browser


def test_a_full_browser_is_a_plain_line():
    browser = _client(429, "Betty's browser is busy.")
    with pytest.raises(BrowserError) as caught:
        browser.open("vendor.test")
    message = caught.value.message
    assert "full" in message
    assert "refused" not in message.lower()
    assert "open the vendor site" in message or "vendor site" in message


def test_a_full_browser_waits_in_line_and_then_opens():
    from browser_client import open_in_line

    clock = {"t": 0.0}
    pauses = []
    places = []
    tries = {"n": 0}

    class Full:
        def open(self, host, pinned=None):
            tries["n"] += 1
            if tries["n"] < 3:
                raise BrowserError("Betty couldn't open the vendor site (the browser is full).")
            return "sid-ok"

    def pause(seconds):
        pauses.append(seconds)
        clock["t"] += seconds

    sid = open_in_line(
        Full(),
        "vendor.test",
        pause=pause,
        limit=300,
        now=lambda: clock["t"],
        tell=places.append,
    )
    assert sid == "sid-ok"
    assert places == [1, 1]
    assert pauses == [1.0, 1.0]
    assert tries["n"] == 3


def test_a_full_browser_stops_with_a_true_sentence():
    from browser_client import open_in_line

    clock = {"t": 0.0}

    class Full:
        def open(self, host, pinned=None):
            raise BrowserError("Betty couldn't open the vendor site (the browser is full).")

    def pause(seconds):
        clock["t"] += seconds

    with pytest.raises(BrowserError) as caught:
        open_in_line(
            Full(),
            "vendor.test",
            pause=pause,
            limit=2,
            now=lambda: clock["t"],
            tell=lambda place: None,
        )
    message = caught.value.message
    assert message == "Betty's browser stayed full. You were 1 in line. Nothing was started."
    assert "in a minute" not in message
    assert "refused" not in message.lower()


def test_a_free_browser_does_not_say_it_is_in_line():
    from browser_client import open_in_line

    told = []

    class Ready:
        def open(self, host, pinned=None):
            return "sid-ready"

    sid = open_in_line(Ready(), "vendor.test", pause=lambda _seconds: None, tell=told.append)
    assert sid == "sid-ready"
    assert told == []


def test_pay_and_forms_share_the_line():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    pay = (root / "payrun.py").read_text(encoding="utf-8")
    forms_src = (root / "forms.py").read_text(encoding="utf-8")
    view = (root / "static/js/view.js").read_text(encoding="utf-8")
    assert pay.count("_open_in_line(") >= 3
    assert "You are {place} in line for a browser." in pay
    assert "open_in_line(" in forms_src
    detail = view.split("function billDetail", 1)[1].split("function chromePanel", 1)[0]
    panel = view.split("function payPanel", 1)[1].split("function autopayCheckButton", 1)[0]
    assert "!pay.again" in detail
    assert 'data-action="pay-now"' in detail
    assert 'run.browser_mode === "chrome" ? "pay-chrome" : "pay-now"' in panel


def test_a_blocked_host_names_the_step():
    browser = _client(403, "That site is not allowed on this copy.")
    with pytest.raises(BrowserError) as caught:
        browser.goto("sid", "https://vendor.test/onboarding")
    message = caught.value.message
    assert "open the page" in message
    assert "refused" not in message.lower()


def test_expired_sessions_do_not_keep_the_cap(monkeypatch):
    monkeypatch.setenv("ALLOWED_HOSTS", "pay.sample.test")
    monkeypatch.setenv("BROWSER_TOKEN", "browser-test-token")
    monkeypatch.setenv("BROWSER_DRIVER", "html")
    monkeypatch.setenv("BETTY_MODE", "test")
    import betty_browser.server as browser

    client = TestClient(browser.app)
    headers = {"Authorization": "Bearer browser-test-token"}
    opened = []
    try:
        for _ in range(2):
            row = client.post("/sessions", headers=headers, json={"allow_host": "pay.sample.test"})
            assert row.status_code == 200, row.text
            opened.append(row.json()["id"])
        full = client.post("/sessions", headers=headers, json={"allow_host": "pay.sample.test"})
        assert full.status_code == 429, full.text
        for sid in opened:
            browser._SESSIONS[sid]["created"] = 0
        again = client.post("/sessions", headers=headers, json={"allow_host": "pay.sample.test"})
        assert again.status_code == 200, again.text
        opened.append(again.json()["id"])
        listed = client.get("/sessions", headers=headers)
        assert listed.json()["open"] == 1
    finally:
        for sid in list(browser._SESSIONS):
            browser._drop(sid)
