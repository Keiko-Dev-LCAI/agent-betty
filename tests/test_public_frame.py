"""Public text pages share one frame, and a section link stays put.

The old readme page scrolled inside the text, so a reload of the same
address jumped back to the top. Handoff is an internal note and is not a
page. The raw notice file stays for the in-app window.
"""

import importlib
import shutil
import urllib.parse

import pytest
from playwright.sync_api import sync_playwright

from tests.test_api import _fresh
from tests.test_duplicate_page import _port, _serve, _wait_url

ROOT_MARKS = ("viewport", "public-home", "Back to Agent Betty", "/js/public-page.js")
ASSETS = (".css", ".js", ".png", ".svg", ".woff2", ".ico", ".json", ".webmanifest")


def _marks(text: str) -> None:
    for mark in ROOT_MARKS:
        assert mark in text


def test_public_pages_share_one_frame(monkeypatch, tmp_path):
    demo = _fresh(monkeypatch, tmp_path / "demo", mode="demo", owner="")
    guide = demo.get("/README.md")
    assert guide.status_code == 200
    _marks(guide.text)
    assert 'data-demo="1"' in guide.text
    assert "<title>Developer guide | Agent Betty</title>" in guide.text
    assert 'id="what-it-costs-to-run"' in guide.text
    assert "HANDOFF" not in guide.text
    assert 'href="/SECURITY.md"' in guide.text
    closed = demo.get("/HANDOFF.md")
    assert closed.status_code == 404
    security = demo.get("/SECURITY.md")
    assert security.status_code == 200
    _marks(security.text)
    assert 'id="what-the-server-can-see"' in security.text
    cost = demo.get("/cost")
    assert cost.status_code == 200
    _marks(cost.text)
    assert 'id="what-it-costs-to-run"' in cost.text
    assert "No subscription" in cost.text
    assert "How Agent Betty uses your Lightchain key" not in cost.text
    notice = demo.get("/notice")
    assert notice.status_code == 200
    _marks(notice.text)
    assert "developer guide" in notice.text
    assert "Pretend money" in notice.text
    raw = demo.get("/notice.html")
    assert raw.status_code == 200
    assert raw.text.lstrip().startswith("<article>")
    assert "Back to Agent Betty" not in raw.text
    hosted = _fresh(monkeypatch, tmp_path / "hosted", mode="self-hosted", owner="")
    own = hosted.get("/notice")
    assert own.status_code == 200
    _marks(own.text)
    assert 'data-demo="1"' not in own.text
    assert "What Agent Betty is" in own.text
    assert "Demo site" not in own.text


def _chrome(play):
    args = ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
    try:
        return play.chromium.launch(channel="chrome", headless=True, args=args)
    except Exception:
        return play.chromium.launch(headless=True, args=args)


def _same_site(href: str, origin: str):
    url = urllib.parse.urlparse(href)
    base = urllib.parse.urlparse(origin)
    if url.scheme not in {"http", "https"} or url.netloc != base.netloc:
        return None
    if url.path.startswith("/api/") or url.path.endswith(ASSETS):
        return None
    fragment = urllib.parse.unquote(url.fragment)
    if fragment.startswith("/"):
        return None
    return url.path or "/", fragment


def test_section_links_stay_after_reload(monkeypatch, tmp_path):
    if shutil.which("google-chrome") is None and shutil.which("google-chrome-stable") is None:
        pytest.importorskip("playwright")
    monkeypatch.setenv("BETTY_MODE", "demo")
    monkeypatch.setenv("BETTY_AI", "mock")
    monkeypatch.setenv("AB_NO_THREADS", "1")
    monkeypatch.setenv("SESSION_SECRET", "frame-secret-frame-secret")
    monkeypatch.setenv("LIGHTCHAIN_API_KEY", "")
    monkeypatch.delenv("OWNER_WALLET", raising=False)
    import server

    app = importlib.reload(server).app
    port = _port()
    origin = f"http://127.0.0.1:{port}"
    running = _serve(app, port)
    try:
        _wait_url(origin + "/api/health")
        with sync_playwright() as play:
            browser = _chrome(play)
            try:
                for width, height in ((1821, 885), (390, 844)):
                    context = browser.new_context(
                        viewport={"width": width, "height": height},
                        service_workers="block",
                    )
                    page = context.new_page()
                    _walk(page, origin, width)
                    context.close()
            finally:
                browser.close()
    finally:
        running.should_exit = True


def _walk(page, origin: str, width: int) -> None:
    seen = set()
    queue = [("/", "")]
    checked_history = False
    while queue:
        path, fragment = queue.pop(0)
        if (path, fragment) in seen or len(seen) > 40:
            continue
        seen.add((path, fragment))
        address = origin + path + (("#" + urllib.parse.quote(fragment)) if fragment else "")
        page.goto(address, wait_until="domcontentloaded")
        if path == "/":
            page.locator('a[href="/cost#what-it-costs-to-run"]').wait_for(timeout=15000)
        elif path == "/addons":
            page.locator('a[href^="/README.md#"]').first.wait_for(timeout=15000)
        if path != "/":
            for mark in ("public-home", "public-back"):
                if page.locator("." + mark).count() != 1:
                    raise AssertionError("frame " + path)
            home = page.locator(".public-home")
            if home.get_attribute("href") != "/" or home.inner_text() != "Agent Betty":
                raise AssertionError("home " + path)
            if "Back to Agent Betty" not in page.locator(".public-back").inner_text():
                raise AssertionError("back " + path)
            if page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth + 1"):
                raise AssertionError("wide " + path + " " + str(width))
        if fragment:
            # An id may start with a digit (1099-…). A hash selector is invalid CSS.
            target = page.locator('[id="' + fragment + '"]')
            target.wait_for(timeout=15000)
            if target.count() != 1:
                raise AssertionError("missing " + path + "#" + fragment)
            page.reload(wait_until="domcontentloaded")
            target.wait_for(timeout=15000)
            if not _in_view(page, fragment):
                raise AssertionError("reload " + path + "#" + fragment)
            if not checked_history and path == "/README.md":
                page.goto(origin + "/addons", wait_until="domcontentloaded")
                page.go_back(wait_until="domcontentloaded")
                target.wait_for(timeout=15000)
                if not _in_view(page, fragment):
                    raise AssertionError("back " + fragment)
                page.go_forward(wait_until="domcontentloaded")
                if "/addons" not in page.url:
                    raise AssertionError("forward")
                checked_history = True
                page.goto(address, wait_until="domcontentloaded")
                target.wait_for(timeout=15000)
        for href in page.eval_on_selector_all("a[href]", "els => els.map(el => el.href)"):
            found = _same_site(href, origin)
            if found and found not in seen:
                queue.append(found)


def _in_view(page, fragment: str) -> bool:
    return page.evaluate(
        """(id) => {
          const el = document.getElementById(id);
          if (!el) return false;
          const box = el.getBoundingClientRect();
          return box.top >= -4 && box.top < window.innerHeight * 0.6 && box.bottom > 0;
        }""",
        fragment,
    )
