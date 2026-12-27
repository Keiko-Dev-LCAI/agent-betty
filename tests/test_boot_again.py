"""One file that doesn't arrive must not leave an empty page."""

import pytest

from tests.real_life_kit import boot, launch, playwright, stop, wait_up

LATE = "Betty didn't load."


@pytest.mark.parametrize("width", [1366, 390])
def test_a_file_that_does_not_arrive(monkeypatch, tmp_path, width):
    servers, origin = boot(monkeypatch, tmp_path)
    wait_up(origin)
    lost = {"left": 0, "name": ""}

    def pass_or_drop(route):
        if lost["left"] and lost["name"] in route.request.url:
            lost["left"] -= 1
            route.abort("connectionreset")
        else:
            route.continue_()

    try:
        with playwright() as play:
            browser = launch(play)
            context = browser.new_context(viewport={"width": width, "height": 800}, service_workers="block")
            page = context.new_page()
            page.route("**/js/*", pass_or_drop)
            sign_in = page.locator('[data-action="sign-in"]').first
            # Once: the page comes back by itself, whichever file it was.
            for name in ("view.js", "permits.js", "app.js", "boot.js"):
                lost.update(left=1, name=name)
                page.goto(origin + "/", wait_until="domcontentloaded")
                sign_in.wait_for(timeout=20000)
                assert lost["left"] == 0, name
            # Again and again: it says so, and Try again works. It does not reload for ever.
            lost.update(left=1000, name="view.js")
            page.goto(origin + "/", wait_until="domcontentloaded")
            page.get_by_text(LATE).wait_for(timeout=20000)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert not sign_in.count()
            assert lost["left"] > 900
            lost["left"] = 0
            page.get_by_role("button", name="Try again").click()
            sign_in.wait_for(timeout=20000)
            # The script that watches is lost: the page itself still opens.
            lost.update(left=1, name="boot-watch.js")
            page.goto(origin + "/", wait_until="domcontentloaded")
            sign_in.wait_for(timeout=20000)
            assert lost["left"] == 0
            # Both are lost. The page still says something.
            lost.update(left=2, name="/js/boot")
            page.goto(origin + "/", wait_until="domcontentloaded")
            wait = page.locator(".boot-wait")
            assert not wait.is_visible()
            wait.wait_for(state="visible", timeout=12000)
            page.reload()
            sign_in.wait_for(timeout=20000)
            assert not page.get_by_text(LATE).count()
            browser.close()
    finally:
        stop(servers)
