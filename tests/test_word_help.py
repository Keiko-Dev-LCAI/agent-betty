"""The ? opens one bubble. The line does not grow, and the bubble stays on screen."""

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


def test_every_word_opens_inside_the_screen(tmp_path):
    if shutil.which("google-chrome") is None and shutil.which("google-chrome-stable") is None:
        pytest.importorskip("playwright")
    page_dir = tmp_path / "page"
    (page_dir / "js").mkdir(parents=True)
    (page_dir / "css").mkdir()
    (page_dir / "js" / "words.js").symlink_to(ROOT / "static/js/words.js")
    (page_dir / "js" / "program.js").symlink_to(ROOT / "static/js/program.js")
    (page_dir / "css" / "app.css").symlink_to(ROOT / "static/css/app.css")
    (page_dir / "index.html").write_text(
        """<!doctype html><html><head><meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="stylesheet" href="/css/app.css"></head><body>
<div id="pad" style="height:24px"></div><div id="host"></div>
<script type="module">
import { say, wordTable, installWordHelp, openWordHelp } from "/js/words.js";
installWordHelp();
document.body.addEventListener("click", (event) => {
  const button = event.target.closest && event.target.closest("[data-action=word-help]");
  if (!button) return;
  openWordHelp(button);
});
const host = document.getElementById("host");
for (const row of wordTable()) {
  const p = document.createElement("p");
  p.dataset.term = row.term;
  p.innerHTML = say(row.term + " then " + row.term);
  host.appendChild(p);
}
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
                page.wait_for_selector("[data-action=word-help]")
                for width, height in ((1821, 885), (390, 844)):
                    page.set_viewport_size({"width": width, "height": height})
                    buttons = page.locator("[data-action=word-help]")
                    count = buttons.count()
                    assert count == 13
                    for index in range(count):
                        button = buttons.nth(index)
                        button.scroll_into_view_if_needed()
                        paragraph = button.locator("xpath=ancestor::p[1]")
                        before = paragraph.evaluate("el => el.getBoundingClientRect().height")
                        label = button.get_attribute("aria-label") or ""
                        assert label.startswith("What does ") and label.endswith(" mean?")
                        button.click()
                        open_help = page.locator(".word-help.open")
                        assert open_help.count() == 1
                        box = open_help.bounding_box()
                        assert box is not None
                        assert box["x"] >= -1
                        assert box["y"] >= -1
                        assert box["x"] + box["width"] <= width + 1
                        assert box["y"] + box["height"] <= height + 1
                        after = paragraph.evaluate("el => el.getBoundingClientRect().height")
                        assert abs(after - before) < 1
                        button.click()
                        assert page.locator(".word-help.open").count() == 0
                    first = buttons.nth(0)
                    first.scroll_into_view_if_needed()
                    first.click()
                    page.keyboard.press("Escape")
                    assert page.locator(".word-help.open").count() == 0
                    first.click()
                    page.locator("#pad").click()
                    assert page.locator(".word-help.open").count() == 0
            finally:
                browser.close()
    finally:
        httpd.shutdown()
