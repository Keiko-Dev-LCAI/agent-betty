"""Shared causes from the every-page look: narrow desk, covered fields, raw words, repeated headings, Escape, and focus after a save."""

from eth_account import Account

import succession
from tests.real_life_kit import boot, open_browser, playwright, prepare, sign_in, stop, wait_up
from tests.test_setup_desk import _company_desk


def _go(page, route, title):
    page.evaluate("(route) => { location.hash = route; }", route)
    page.locator(".topbar h1", has_text=title).first.wait_for(state="visible", timeout=20000)
    page.locator(".topbar h1", has_text=title).first.wait_for(timeout=20000)


def _skip_tour(page):
    skip = page.locator('[data-action="tour-skip"]')
    if skip.count() and skip.first.is_visible():
        skip.first.click()
        page.locator(".tour-tip").wait_for(state="hidden", timeout=10000)


def test_every_page_shared_causes(monkeypatch, tmp_path):
    servers, origin = boot(monkeypatch, tmp_path)
    wait_up(origin)
    play = playwright().start()
    browser, _context, page = open_browser(play, width=768, height=1024)
    try:
        prepare(page)
        sign_in(page, origin)
        page.locator('aside a[data-nav="bills"]').first.wait_for(state="visible", timeout=20000)
        _skip_tour(page)
        page.set_viewport_size({"width": 768, "height": 1024})
        _go(page, "#/bills", "Bills")
        narrow = page.evaluate(
            """() => {
              const named = (node) => node ? {
                tag: node.tagName,
                className: String(node.className || '').slice(0, 80),
                action: node.getAttribute && node.getAttribute('data-action'),
                text: (node.textContent || '').trim().slice(0, 40),
              } : null;
              const ask = document.querySelector('.topbar [data-action="ask-open"]');
              const title = document.querySelector('.topbar h1');
              const rest = document.querySelector('.rest');
              const restHidden = !rest || getComputedStyle(rest).display === 'none';
              const askBox = ask.getBoundingClientRect();
              const askHit = document.elementFromPoint(askBox.x + askBox.width / 2, askBox.y + askBox.height / 2);
              const titleBox = title.getBoundingClientRect();
              const titleHit = document.elementFromPoint(titleBox.x + Math.min(8, titleBox.width / 2), titleBox.y + titleBox.height / 2);
              const shell = document.querySelector('.shell');
              return {
                restHidden,
                askHit: !!(askHit && (askHit === ask || ask.contains(askHit))),
                titleHit: !!(titleHit && (titleHit === title || title.contains(titleHit))),
                title: title.textContent,
                askBox: { x: askBox.x, y: askBox.y, w: askBox.width, h: askBox.height },
                titleBox: { x: titleBox.x, y: titleBox.y, w: titleBox.width, h: titleBox.height },
                askOn: named(askHit),
                titleOn: named(titleHit),
                columns: shell ? getComputedStyle(shell).gridTemplateColumns : '',
                wrap: getComputedStyle(document.querySelector('.topbar')).flexWrap,
              };
            }"""
        )
        assert narrow["restHidden"], narrow
        assert narrow["askHit"], narrow
        assert narrow["titleHit"], narrow
        assert narrow["title"] == "Bills"

        page.set_viewport_size({"width": 1366, "height": 768})
        _go(page, "#/bills", "Bills")
        due = page.evaluate(
            """() => {
              const scroller = document.querySelector('.bill-scroll');
              const due = [...document.querySelectorAll('.bill-scroll th')].find((cell) => cell.textContent.trim() === 'Due date');
              if (!scroller || !due) return { found: false };
              due.scrollIntoView({ inline: "center", block: "nearest" });
              const box = due.getBoundingClientRect();
              const port = scroller.getBoundingClientRect();
              const money = (document.body.innerText.match(/Pretend money\\. No real payment is made\\./g) || []).length;
              return {
                found: true,
                visible: box.right <= port.right + 2 && box.left >= port.left - 2 && box.width > 40,
                box: { left: box.left, right: box.right, width: box.width },
                port: { left: port.left, right: port.right },
                money,
              };
            }"""
        )
        assert due["found"] and due["visible"], due
        assert due["money"] == 1, due

        _go(page, "#/sheet", "Spreadsheet")
        covered = page.evaluate(
            """() => {
              const vendors = document.querySelector('#sheet-vendors');
              const paid = document.querySelector('#paid-from');
              const label = paid && paid.closest('label');
              if (!vendors || !label) return { missing: true };
              const a = vendors.getBoundingClientRect();
              const b = label.getBoundingClientRect();
              const overlap = a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top;
              return { overlap, vendorBottom: a.bottom, paidTop: b.top };
            }"""
        )
        assert not covered.get("missing") and not covered["overlap"], covered

        _go(page, "#/alerts", "Alerts")
        words = page.evaluate(
            """() => {
              const bolds = [...document.querySelectorAll('article.panel b')].map((node) => node.textContent.trim());
              const fines = [...document.querySelectorAll('article.panel p.fine')].map((node) => node.textContent.trim());
              const options = [...document.querySelectorAll('#alert-sev option, #alert-status option')].map((node) => node.textContent.trim());
              return { bolds, fines, options };
            }"""
        )
        assert words["bolds"], words
        assert all(item in {"Info", "Warning", "Critical"} for item in words["bolds"]), words
        assert all(item.split("·")[0].strip() in {"Open", "Snoozed", "Dismissed", "Checked"} for item in words["fines"]), words
        assert "info" not in words["options"] and "open" not in words["options"], words
        assert "Info" in words["options"] and "Open" in words["options"], words

        _go(page, "#/setup", "Setup")
        page.locator('[data-action="setup-go"][data-step="5"]').click()
        page.locator("h1", has_text="Payment rules").wait_for(timeout=20000)
        rules = page.locator(".setup-main").inner_text()
        assert "Due soon" in rules and "Overdue" in rules, rules
        assert "due_soon" not in rules and "overdue" not in rules, rules
        auto_heads = page.evaluate(
            """() => [...document.querySelectorAll('.setup-main h2')].filter((node) => node.textContent.trim() === 'Auto-approve').length"""
        )
        assert auto_heads == 1, auto_heads

        for route, title in (("#/companies", "Companies"), ("#/agents", "Agent inbox"), ("#/customize", "Customize")):
            _go(page, route, title)
            count = page.evaluate(
                """(title) => [...document.querySelectorAll('h1, h2')].filter((node) => node.textContent.trim() === title).length""",
                title,
            )
            assert count == 1, (route, count)

        _go(page, "#/bills", "Bills")
        page.locator('.topbar [data-action="ask-open"]').click()
        page.locator(".ask-panel").wait_for(state="visible", timeout=10000)
        page.keyboard.press("Escape")
        page.locator(".ask-panel").wait_for(state="hidden", timeout=10000)
        focused = page.evaluate("() => document.activeElement && document.activeElement.getAttribute('data-action')")
        assert focused == "ask-open", focused
        ring = page.evaluate(
            """() => {
              const node = document.activeElement;
              if (node && node.focus) node.focus({ focusVisible: true });
              const style = getComputedStyle(document.activeElement);
              return { outline: style.outlineStyle, width: style.outlineWidth };
            }"""
        )
        assert ring["outline"] not in ("none", "hidden") and ring["width"] not in ("0px", ""), ring

        _go(page, "#/vendor/v-dairy", "Vendor")
        page.evaluate("""() => document.querySelectorAll('[data-action="toast-close"]').forEach((node) => node.click())""")
        page.locator('[data-action="edit-vendor"]').click()
        page.locator('textarea[name="notes"]').fill("Dock bell")
        page.locator('[data-action="save-vendor"]').click()
        page.locator("[data-vendor-notes]", has_text="Dock bell").wait_for(timeout=20000)
        where = page.evaluate(
            """() => {
              const node = document.activeElement;
              return {
                tag: node ? node.tagName : "",
                action: node && node.getAttribute ? node.getAttribute('data-action') : '',
                body: node === document.body,
              };
            }"""
        )
        assert not where["body"], where
        assert where["action"] == "save-vendor" or where["tag"] == "H1", where

        _go(page, "#/approvals", "Approvals")
        dairy = page.evaluate(
            """() => [...document.querySelectorAll('article.panel h2')]
              .map((node) => node.textContent.trim())
              .filter((text) => text.includes('Northpier') && text.includes('$12.00'))"""
        )
        assert len(dairy) >= 2 and len(set(dairy)) == len(dairy), dairy
        assert any("ND-1042" in item for item in dairy) and any("2FA-100" in item for item in dairy), dairy

        _go(page, "#/reports", "Reports")
        payables = page.locator("#report-payables").inner_text()
        assert "ND-1042" in payables and "2FA-100" in payables

        page.set_viewport_size({"width": 768, "height": 1024})
        _go(page, "#/dashboard", "Sample Bakery")
        name = page.evaluate(
            """() => {
              const title = document.querySelector('.topbar h1');
              return {
                text: title ? title.textContent : '',
                cut: !!(title && title.scrollWidth > title.clientWidth + 2),
              };
            }"""
        )
        assert name["text"] == "Sample Bakery Supply Co. (DEMO)", name
        assert not name["cut"], name

        _go(page, "#/calendar", "Calendar")
        cal = page.evaluate(
            """() => {
              const nodes = [...document.querySelectorAll('.cal-title, .cal-more')];
              const cut = nodes
                .filter((node) => node.scrollWidth > node.clientWidth + 2)
                .map((node) => node.textContent.trim().slice(0, 40));
              return { count: nodes.length, cut };
            }"""
        )
        assert cal["count"] > 0 and not cal["cut"], cal

        page.set_viewport_size({"width": 1366, "height": 768})
        _go(page, "#/calendar", "Calendar")
        stack = page.evaluate(
            """() => {
              const stage = document.querySelector('.stage');
              const foot = document.querySelector('.kit');
              if (!stage || !foot) return { missing: true };
              return { footTop: foot.getBoundingClientRect().top, stageBottom: stage.getBoundingClientRect().bottom };
            }"""
        )
        assert not stack.get("missing") and stack["footTop"] >= stack["stageBottom"] - 1, stack

        _go(page, "#/bills", "Bills")
        cells = page.evaluate(
            """() => {
              const nodes = [...document.querySelectorAll('.bill-scroll th, .bill-scroll td')];
              const cut = nodes.filter((node) => {
                const style = getComputedStyle(node);
                const clips = style.overflowX === 'hidden' || style.textOverflow === 'ellipsis';
                return clips && node.scrollWidth > node.clientWidth + 6;
              }).map((node) => node.textContent.trim().slice(0, 24));
              return { count: nodes.length, cut: cut.slice(0, 8) };
            }"""
        )
        assert cells["count"] > 0 and not cells["cut"], cells
    finally:
        try:
            browser.close()
        finally:
            play.stop()
            stop(servers)


def test_who_takes_over_is_said_once_on_its_step(monkeypatch, tmp_path):
    account = Account.create()
    servers, origin = boot(
        monkeypatch,
        tmp_path,
        extra={"BETTY_MODE": "self-hosted", "OWNER_WALLET": account.address},
    )
    wait_up(origin)
    play = playwright().start()
    browser, _context, page = open_browser(play, choice={"answer": "yes"})
    try:
        prepare(page, account)
        _company_desk(page, origin)
        page.evaluate("() => { location.hash = '#/setup'; }")
        page.locator('[data-action="setup-go"][data-step="6"]').click()
        page.locator(".setup-main h1", has_text="Who takes over").wait_for(timeout=20000)
        count = page.evaluate(
            """(sentence) => {
              const main = document.querySelector('.main');
              const text = main ? main.innerText : '';
              let found = 0;
              let from = 0;
              while (from <= text.length) {
                const at = text.indexOf(sentence, from);
                if (at < 0) return found;
                found += 1;
                from = at + sentence.length;
              }
              return found;
            }""",
            succession.PAY_WAIT,
        )
        assert page.locator("[data-pay-wait]").count() == 0
        assert count == 1, count
    finally:
        try:
            browser.close()
        finally:
            play.stop()
            stop(servers)
