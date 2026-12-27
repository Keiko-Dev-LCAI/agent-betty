"""Install is shown only when the browser can install Betty.

A desktop with no offer used to toast a title of "info" and phone steps.
The kind comes from what the browser can do, not from a browser name.
"""

import functools
import http.server
import shutil
import threading
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

from tests.test_duplicate_page import _port

ROOT = Path(__file__).resolve().parents[1]


def _chrome(play):
    args = ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
    try:
        return play.chromium.launch(channel="chrome", headless=True, args=args)
    except Exception:
        return play.chromium.launch(headless=True, args=args)


def test_install_handler_opens_the_browser_question_and_drops_the_info_toast():
    app_js = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    handler = app_js.split('"pwa-install": async () => {', 1)[1].split("},", 1)[0]
    assert "prompt.prompt()" in handler
    assert "pushToast" not in handler
    assert "info" not in handler
    footer = (ROOT / "static/js/footer.js").read_text(encoding="utf-8")
    assert "Add Betty to your home screen" in footer
    assert "Tap Share, then Add to Home Screen." in footer
    assert "Open the browser menu, then Add to Home Screen." in footer
    assert "Chrome" not in footer and "Safari" not in footer and "Firefox" not in footer


def test_install_follows_the_device_at_both_widths(tmp_path):
    if shutil.which("google-chrome") is None and shutil.which("google-chrome-stable") is None:
        pytest.importorskip("playwright")
    page_dir = tmp_path / "page"
    (page_dir / "js").mkdir(parents=True)
    (page_dir / "js" / "footer.js").symlink_to(ROOT / "static/js/footer.js")
    (page_dir / "index.html").write_text(
        """<!doctype html><html><head><meta name="viewport" content="width=device-width, initial-scale=1"></head>
<body><div id="host"></div><script type="module">
import { footerHTML, installKind } from "/js/footer.js";
window.paint = (options) => {
  const opts = options || {};
  document.getElementById("host").innerHTML = footerHTML("", opts);
  document.body.dataset.kind = installKind(opts);
};
window.paint({});
</script></body></html>""",
        encoding="utf-8",
    )

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *_args):
            return

    port = _port()
    handler = functools.partial(Quiet, directory=str(page_dir))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as play:
            browser = _chrome(play)
            try:
                page = browser.new_page()
                page.goto(f"http://127.0.0.1:{port}/", wait_until="networkidle")
                page.wait_for_function("() => window.paint")
                for width, height in ((1821, 885), (390, 844)):
                    page.set_viewport_size({"width": width, "height": height})
                    page.evaluate("() => { delete navigator.standalone; window.matchMedia = (query) => ({ matches: false, media: query }); window.paint({}); }")
                    assert page.locator("[data-action=pwa-install]").count() == 0
                    assert page.locator(".install-steps").count() == 0
                    assert page.locator("body").get_attribute("data-kind") == "none"

                    page.evaluate("() => { Object.defineProperty(navigator, 'standalone', { value: false, configurable: true }); window.paint({}); }")
                    assert page.locator("[data-action=pwa-install]").count() == 0
                    title = page.locator(".install-steps b").inner_text()
                    assert title == "Add Betty to your home screen"
                    assert "Tap Share, then Add to Home Screen." in page.locator(".install-steps").inner_text()
                    assert page.locator("body").get_attribute("data-kind") == "home-share"

                    page.evaluate("""() => {
                      delete navigator.standalone;
                      window.matchMedia = (query) => ({ matches: query === "(pointer: coarse)", media: query });
                      window.paint({});
                    }""")
                    assert page.locator("[data-action=pwa-install]").count() == 0
                    assert page.locator(".install-steps b").inner_text() == "Add Betty to your home screen"
                    assert "Open the browser menu, then Add to Home Screen." in page.locator(".install-steps").inner_text()

                    page.evaluate("() => { window.matchMedia = (query) => ({ matches: false, media: query }); window.paint({ installPrompt: {} }); }")
                    assert page.locator("[data-action=pwa-install]").inner_text() == "Install"
                    assert page.locator(".install-steps").count() == 0

                    page.evaluate("() => window.paint({ install: false, installPrompt: {} })")
                    assert page.locator("[data-action=pwa-install]").count() == 0

                    page.evaluate("""() => {
                      window.matchMedia = (query) => ({ matches: query === "(display-mode: standalone)", media: query });
                      window.paint({ installPrompt: {} });
                    }""")
                    assert page.locator("[data-action=pwa-install]").count() == 0
                    assert page.locator(".install-steps").count() == 0
                    assert page.locator("body").get_attribute("data-kind") == "installed"
            finally:
                browser.close()
    finally:
        httpd.shutdown()
