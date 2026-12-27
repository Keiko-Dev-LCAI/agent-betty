"""A redraw must not drop a paper the person already chose.

The file can sit on the input before the change event copies it. A slow
cabinet load then draws the page and the name is gone, so the paper is never
stored. This puts the file on the input without the change event, lets that
load finish, and requires the name on the page.
"""

import time

from eth_account import Account

from tests.real_life_kit import boot, launch, playwright, prepare, stop, wait_up
from tests.test_setup_desk import _company_desk


def test_a_redraw_keeps_a_paper_the_person_already_chose(monkeypatch, tmp_path):
    account = Account.create()
    servers, origin = boot(
        monkeypatch,
        tmp_path,
        extra={"BETTY_MODE": "self-hosted", "OWNER_WALLET": account.address},
    )
    held = {"route": None, "hold": False}

    def handle(route):
        request = route.request
        path = request.url.split("?", 1)[0]
        if request.method == "GET" and path.endswith("/api/drawers") and held["hold"] and held["route"] is None:
            held["route"] = route
            return
        route.continue_()

    try:
        wait_up(origin)
        with playwright() as play:
            # The page worker fetches for the page, so a route on the page never sees it.
            browser = launch(play)
            context = browser.new_context(
                viewport={"width": 1366, "height": 768},
                service_workers="block",
            )
            page = context.new_page()
            page.on("dialog", lambda dialog: dialog.accept())
            try:
                prepare(page, account)
                _company_desk(page, origin)
                page.locator('aside a[data-nav="papers"]').click()
                page.locator("#paper-files").wait_for(timeout=20000)
                page.route("**/api/drawers", handle)
                held["hold"] = True
                page.locator("#new-drawer").fill("Lease")
                page.locator('[data-action="drawer-add"]').evaluate("el => el.click()")
                deadline = time.time() + 15
                while held["route"] is None and time.time() < deadline:
                    page.wait_for_timeout(50)
                assert held["route"] is not None, "the cabinet load was not still open"
                placed = page.evaluate(
                    """() => {
                      const input = document.querySelector("#paper-files");
                      if (!input) return "no input";
                      const data = new DataTransfer();
                      data.items.add(new File(["Shop lease\\n"], "shop-lease.txt", { type: "text/plain" }));
                      input.files = data.files;
                      return String(input.files.length);
                    }"""
                )
                assert placed == "1", placed
                held["hold"] = False
                held["route"].continue_()
                held["route"] = None
                page.get_by_role("heading", name="Lease", exact=True).wait_for(timeout=20000)
                name = page.locator("p.fine", has_text="shop-lease.txt")
                name.first.wait_for(timeout=5000)
                assert name.count() == 1
            finally:
                if held["route"] is not None:
                    try:
                        held["route"].continue_()
                    except Exception:
                        pass
                browser.close()
    finally:
        stop(servers)
