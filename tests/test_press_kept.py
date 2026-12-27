"""A press that is still down keeps the page until the click has run.

Real mouse, touch, Enter, and space. A redraw in the middle must not drop it.
"""

from eth_account import Account

from tests.real_life_kit import boot, launch, playwright, prepare, sign_in, stop, wait_up
from tests.real_life_w3 import _open_company_desk
from tests.test_pay_e2e_page import BILL_HREF

SAVE = '[data-action="paper-save"]'
PAY = '[data-action="pay-now"]'


def _toggle(page):
    return page.evaluate(
        """() => {
          const button = document.querySelector('[data-action="toggle-more"]');
          if (!button) return "missing";
          button.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true }));
          return document.querySelector(".more-pop") ? "open" : "held";
        }"""
    )


def _close_menu(page):
    if not page.locator(".more-pop").count():
        return
    _toggle(page)
    page.locator(".more-pop").wait_for(state="detached", timeout=2000)


def _center(page, selector):
    node = page.locator(selector).first
    node.evaluate("el => el.scrollIntoView({ block: 'center', inline: 'center' })")
    box = node.bounding_box()
    if not box:
        raise AssertionError("the control was not on the page")
    x = box["x"] + box["width"] / 2
    y = box["y"] + box["height"] / 2
    hit = page.evaluate(
        """([px, py, selector]) => {
          const el = document.elementFromPoint(px, py);
          return !!(el && el.closest(selector));
        }""",
        [x, y, selector],
    )
    if not hit:
        raise AssertionError("the press point is not the control")
    return x, y


def _watch(page, suffix):
    found = []

    def note(request):
        if request.method != "POST":
            return
        path = request.url.split("?", 1)[0].rstrip("/")
        if path.endswith(suffix):
            found.append(1)

    page.on("request", note)
    return found


def _touch(page, kind, x=0, y=0):
    session = getattr(page, "_cdp", None)
    if session is None:
        session = page.context.new_cdp_session(page)
        page._cdp = session
    points = [] if kind == "touchEnd" else [{"x": round(x), "y": round(y), "id": 1}]
    session.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": points})


def _fill_paper(page, sheet):
    page.locator("#paper-files").set_input_files(str(sheet))
    page.locator("p.fine", has_text=sheet.name).first.wait_for(timeout=10000)
    page.locator("#paper-name").fill("Shop lease")
    page.locator("#paper-drawer").select_option(label="Lease")
    page.locator(SAVE).wait_for(state="visible", timeout=10000)


def _rows(page):
    return page.locator("li.stack", has_text="Shop lease").count()


def _expect_kept(page, posts, before_posts, before_rows, label):
    page.locator(".more-pop").wait_for(state="attached", timeout=2000)
    page.locator("li.stack", has_text="Shop lease").nth(before_rows).wait_for(timeout=30000)
    if len(posts) != before_posts + 1:
        raise AssertionError(f"{label} stored {len(posts) - before_posts} times")
    if _rows(page) != before_rows + 1:
        raise AssertionError(f"{label} drew {_rows(page) - before_rows} rows")
    _close_menu(page)


def _expect_dropped(page, posts, before_posts, before_rows, label):
    page.wait_for_timeout(400)
    if len(posts) != before_posts or _rows(page) != before_rows:
        raise AssertionError(f"{label} stored a paper")
    _close_menu(page)


def _desk(monkeypatch, tmp_path):
    account = Account.create()
    company = tmp_path / "paper-co"
    company.mkdir()
    sheet = company / "shop-lease.txt"
    sheet.write_text("Shop lease\n", encoding="utf-8")
    servers, origin = boot(
        monkeypatch,
        company,
        extra={"BETTY_MODE": "self-hosted", "OWNER_WALLET": account.address},
    )
    wait_up(origin)
    play = playwright()
    started = play.__enter__()
    browser = launch(started)
    context = browser.new_context(
        viewport={"width": 1366, "height": 768},
        has_touch=True,
        service_workers="block",
    )
    page = context.new_page()
    page.on("dialog", lambda dialog: dialog.accept())
    prepare(page, account)
    _open_company_desk(page, origin)
    page.locator('aside a[data-nav="papers"]').click()
    page.locator("#new-drawer").wait_for(timeout=20000)
    page.locator("#new-drawer").fill("Lease")
    page.locator('[data-action="drawer-add"]').click()
    page.get_by_role("heading", name="Lease", exact=True).wait_for(timeout=20000)
    return servers, play, browser, page, sheet


def _stop_desk(servers, play, browser):
    browser.close()
    play.__exit__(None, None, None)
    stop(servers)


def test_a_press_keeps_save(monkeypatch, tmp_path):
    """Mouse, Enter, and space still store one paper when a redraw arrives mid-press."""
    servers, play, browser, page, sheet = _desk(monkeypatch, tmp_path)
    try:
        posts = _watch(page, "/api/papers")
        _fill_paper(page, sheet)
        before = len(posts)
        rows = _rows(page)
        x, y = _center(page, SAVE)
        page.mouse.move(x, y)
        page.mouse.down()
        if _toggle(page) != "held":
            raise AssertionError("mouse: the redraw ran while the button was down")
        page.mouse.up()
        _expect_kept(page, posts, before, rows, "mouse")

        _fill_paper(page, sheet)
        before = len(posts)
        rows = _rows(page)
        page.locator(SAVE).focus()
        page.keyboard.down("Space")
        if _toggle(page) != "held":
            raise AssertionError("space: the redraw ran while the key was down")
        if len(posts) != before:
            raise AssertionError("space stored the paper before the key was released")
        page.keyboard.up("Space")
        _expect_kept(page, posts, before, rows, "space")

        _fill_paper(page, sheet)
        before = len(posts)
        rows = _rows(page)
        page.locator(SAVE).focus()
        page.keyboard.down("Enter")
        # Enter has already clicked. Its hold ended with that click.
        if _toggle(page) != "open":
            raise AssertionError("enter: the redraw waited after the click")
        page.keyboard.up("Enter")
        _expect_kept(page, posts, before, rows, "enter")

        _fill_paper(page, sheet)
        before = len(posts)
        rows = _rows(page)
        x, y = _center(page, SAVE)
        page.mouse.move(x, y)
        page.mouse.down()
        if _toggle(page) != "held":
            raise AssertionError("cap: the redraw ran while the button was down")
        page.wait_for_timeout(1100)
        page.locator(".more-pop").wait_for(state="attached", timeout=1000)
        page.mouse.up()
        _expect_dropped(page, posts, before, rows, "cap")

        _fill_paper(page, sheet)
        before = len(posts)
        rows = _rows(page)
        x, y = _center(page, SAVE)
        page.mouse.move(x, y)
        page.mouse.down()
        if _toggle(page) != "held":
            raise AssertionError("cancel: the redraw ran while the button was down")
        page.evaluate("() => window.dispatchEvent(new PointerEvent('pointercancel', { bubbles: true }))")
        page.locator(".more-pop").wait_for(state="attached", timeout=1000)
        page.mouse.up()
        _expect_dropped(page, posts, before, rows, "cancel")

        _fill_paper(page, sheet)
        before = len(posts)
        rows = _rows(page)
        x, y = _center(page, SAVE)
        page.mouse.move(x, y)
        page.mouse.down()
        if _toggle(page) != "held":
            raise AssertionError("lost: the redraw ran while the button was down")
        page.evaluate("() => window.dispatchEvent(new Event('blur'))")
        page.locator(".more-pop").wait_for(state="attached", timeout=1000)
        page.mouse.up()
        _expect_dropped(page, posts, before, rows, "lost")
    finally:
        _stop_desk(servers, play, browser)


def test_a_press_keeps_save_on_a_phone(monkeypatch, tmp_path):
    """A finger press stores one paper. A finger scroll lets the redraw through."""
    servers, play, browser, page, sheet = _desk(monkeypatch, tmp_path)
    try:
        page.set_viewport_size({"width": 390, "height": 844})
        posts = _watch(page, "/api/papers")
        _fill_paper(page, sheet)
        before = len(posts)
        rows = _rows(page)
        x, y = _center(page, SAVE)
        _touch(page, "touchStart", x, y)
        if _toggle(page) != "held":
            raise AssertionError("phone: the redraw ran while the finger was down")
        _touch(page, "touchEnd", x, y)
        _expect_kept(page, posts, before, rows, "phone")

        _fill_paper(page, sheet)
        before = len(posts)
        rows = _rows(page)
        x, y = _center(page, SAVE)
        _touch(page, "touchStart", x, y)
        if _toggle(page) != "held":
            raise AssertionError("scroll: the redraw ran while the finger was down")
        _touch(page, "touchMove", x, y + 48)
        page.locator(".more-pop").wait_for(state="attached", timeout=1000)
        _touch(page, "touchEnd", x, y + 48)
        _expect_dropped(page, posts, before, rows, "scroll")
    finally:
        _stop_desk(servers, play, browser)


def _letters(page, selector):
    """Two hundred letters, each with a redraw while the key is down."""
    return page.evaluate(
        """(selector) => {
          const alphabet = "abcdefghijklmnopqrstuvwxyz";
          let word = "";
          let blocked = 0;
          const read = () => document.querySelector(selector);
          for (let i = 0; i < 200; i += 1) {
            const field = read();
            if (!field) return { blocked: 200, length: 0 };
            field.focus();
            const ch = alphabet[i % 26];
            field.dispatchEvent(new KeyboardEvent("keydown", { key: ch, bubbles: true, cancelable: true }));
            word += ch;
            field.value = word;
            field.setSelectionRange(word.length, word.length);
            field.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "insertText", data: ch }));
            const button = document.querySelector('[data-action="toggle-more"]');
            if (button) button.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true }));
            if (!document.querySelector(".more-pop")) blocked += 1;
            else {
              const again = document.querySelector('[data-action="toggle-more"]');
              if (again) again.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true }));
            }
            const typed = read();
            if (typed) typed.dispatchEvent(new KeyboardEvent("keyup", { key: ch, bubbles: true }));
          }
          const node = read();
          return { blocked, length: node ? node.value.length : 0 };
        }""",
        selector,
    )


def _cursor_after_press(page, selector):
    """A real press whose handler draws. The result is read before a later timer."""
    return page.evaluate(
        """(selector) => {
          const node = document.querySelector(selector);
          if (!node) return { missing: true };
          node.focus();
          const rect = node.getBoundingClientRect();
          const x = rect.x + rect.width / 2;
          const y = rect.y + rect.height / 2;
          const point = { bubbles: true, cancelable: true, button: 0, pointerId: 1, clientX: x, clientY: y, pointerType: "mouse" };
          node.dispatchEvent(new PointerEvent("pointerdown", point));
          node.dispatchEvent(new PointerEvent("pointerup", point));
          node.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, button: 0, clientX: x, clientY: y }));
          const active = document.activeElement;
          return {
            panel: !!document.querySelector(".ask-panel"),
            connected: !!(active && active.isConnected),
          };
        }""",
        selector,
    )


def test_a_press_keeps_the_sign_in_cursor(monkeypatch, tmp_path):
    """The sign-in PIN screen draws during the click that checks the fields."""
    account = Account.create()
    servers, origin = boot(monkeypatch, tmp_path)
    wait_up(origin)
    play = playwright()
    started = play.__enter__()
    browser = launch(started)
    try:
        context = browser.new_context(
            viewport={"width": 1280, "height": 900},
            has_touch=True,
            service_workers="block",
        )
        page = context.new_page()
        page.on("dialog", lambda dialog: dialog.accept())
        prepare(page, account)
        page.goto(origin + "/", wait_until="domcontentloaded")
        page.locator('[data-action="sign-in"]').click()
        page.locator('[data-action="terms-tick"]').first.wait_for(timeout=20000)
        count = page.locator('[data-action="terms-tick"]').count()
        for index in range(count):
            page.locator(f'[data-action="terms-tick"][data-i="{index}"]').click()
        page.locator('[data-action="terms-continue"]').click()
        page.locator('[data-action="setup-look"]').click()
        page.locator('[data-action="vault-sign"]').click()
        page.locator('input[name="login_pin"]').wait_for(state="visible", timeout=30000)
        drawn = page.evaluate(
            """() => {
              const login = document.querySelector('input[name="login_pin"]');
              const pay = document.querySelector('input[name="pay_pin"]');
              if (!login || !pay) return false;
              const weak = "1".repeat(4);
              login.value = weak;
              login.dispatchEvent(new Event("input", { bubbles: true }));
              pay.focus();
              pay.value = weak;
              pay.dispatchEvent(new Event("input", { bubbles: true }));
              const button = document.querySelector('[data-action="save-pins"]');
              if (!button || button.disabled) return false;
              const rect = button.getBoundingClientRect();
              const x = rect.x + rect.width / 2;
              const y = rect.y + rect.height / 2;
              const point = { bubbles: true, cancelable: true, button: 0, pointerId: 2, clientX: x, clientY: y, pointerType: "mouse" };
              button.dispatchEvent(new PointerEvent("pointerdown", point));
              button.dispatchEvent(new PointerEvent("pointerup", point));
              button.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, button: 0, clientX: x, clientY: y }));
              const active = document.activeElement;
              const text = document.body ? document.body.innerText : "";
              return text.includes("too easy to guess") && !!(active && active.isConnected);
            }"""
        )
        if not drawn:
            raise AssertionError("the sign-in pin screen did not draw during the click")
    finally:
        browser.close()
        play.__exit__(None, None, None)
        stop(servers)


def test_a_press_keeps_the_cursor(monkeypatch, tmp_path):
    """Ask, a bill, and paperwork still draw during the press, and letters do not hold."""
    servers, play, browser, page, _sheet = _desk(monkeypatch, tmp_path)
    try:
        page.locator('[data-action="ask-open"]').first.focus()
        page.keyboard.down("Enter")
        if not page.evaluate("() => !!document.querySelector('.ask-panel')"):
            raise AssertionError("enter: ask did not draw while the key was down")
        if _toggle(page) != "open":
            raise AssertionError("enter: a later redraw waited after the click")
        page.keyboard.up("Enter")
        page.locator(".more-pop").wait_for(state="attached", timeout=2000)
        _close_menu(page)
        page.locator('[data-action="ask-open"]').first.click()
        page.locator(".ask-panel").wait_for(state="detached", timeout=2000)

        asked = _cursor_after_press(page, '[data-action="ask-open"]')
        if asked.get("missing") or not asked.get("panel") or not asked.get("connected"):
            raise AssertionError("ask did not draw during the click")
        typed = _letters(page, '.ask-panel input[name="question"]')
        if typed["blocked"] or typed["length"] != 200:
            raise AssertionError("ask did not keep the letters")
        page.locator('.ask-panel input[name="question"]').focus()
        page.keyboard.press("c")
        if page.locator('.ask-panel input[name="question"]').input_value()[-1:] != "c":
            raise AssertionError("ask did not keep a typed letter")

        page.evaluate("() => { location.hash = '#/bill/new'; }")
        page.locator('textarea[name="notes"]').wait_for(timeout=20000)
        note = _letters(page, 'textarea[name="notes"]')
        if note["blocked"] or note["length"] != 200:
            raise AssertionError("the bill did not keep the letters")
        select = page.evaluate(
            """() => {
              const list = document.querySelector('select[name="vendor_id"]');
              if (!list) return "missing";
              list.dispatchEvent(new PointerEvent("pointerdown", { bubbles: true, cancelable: true, button: 0, pointerId: 4, pointerType: "mouse", clientX: 2, clientY: 2 }));
              const button = document.querySelector('[data-action="toggle-more"]');
              if (button) button.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true }));
              const open = !!document.querySelector(".more-pop");
              list.dispatchEvent(new PointerEvent("pointerup", { bubbles: true, cancelable: true, button: 0, pointerId: 4, pointerType: "mouse", clientX: 2, clientY: 2 }));
              return open ? "open" : "held";
            }"""
        )
        if select != "open":
            raise AssertionError("the bill list held a redraw")
        _close_menu(page)

        page.locator('aside a[data-nav="papers"]').click()
        page.locator("#paper-name").wait_for(timeout=20000)
        paper = page.evaluate(
            """() => {
              const field = document.querySelector("#paper-name");
              field.focus();
              field.value = "abc";
              field.setSelectionRange(1, 1);
              const button = document.querySelector('[data-action="toggle-more"]');
              const rect = button.getBoundingClientRect();
              const x = rect.x + rect.width / 2;
              const y = rect.y + rect.height / 2;
              const point = { bubbles: true, cancelable: true, button: 0, pointerId: 5, clientX: x, clientY: y, pointerType: "mouse" };
              button.dispatchEvent(new PointerEvent("pointerdown", point));
              button.dispatchEvent(new PointerEvent("pointerup", point));
              button.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, button: 0, clientX: x, clientY: y }));
              const again = document.querySelector("#paper-name");
              const active = document.activeElement;
              return {
                menu: !!document.querySelector(".more-pop"),
                value: again ? again.value : "",
                focused: active === again,
                cursor: again ? again.selectionStart : -1,
              };
            }"""
        )
        if not paper["menu"] or paper["value"] != "abc" or not paper["focused"] or paper["cursor"] != 1:
            raise AssertionError("paperwork did not keep the cursor")
    finally:
        _stop_desk(servers, play, browser)


def test_a_press_keeps_pay_now(monkeypatch, tmp_path):
    """Pay now still starts once when a redraw arrives between press and release."""
    account = Account.create()
    servers, origin = boot(monkeypatch, tmp_path)
    wait_up(origin)
    play = playwright()
    started = play.__enter__()
    browser = launch(started)
    try:
        context = browser.new_context(
            viewport={"width": 1280, "height": 900},
            has_touch=True,
            service_workers="block",
        )
        page = context.new_page()
        page.on("dialog", lambda dialog: dialog.accept())
        prepare(page, account)
        sign_in(page, origin)
        page.locator('a[data-nav="bills"]').first.click()
        page.locator(BILL_HREF).first.click()
        page.locator(PAY).wait_for(state="visible", timeout=20000)
        runs = _watch(page, "/api/runs")
        x, y = _center(page, PAY)
        page.mouse.move(x, y)
        page.mouse.down()
        if _toggle(page) != "held":
            raise AssertionError("pay: the redraw ran while the button was down")
        page.mouse.up()
        page.locator('[data-action="pay-confirm"]').wait_for(state="attached", timeout=30000)
        if len(runs) != 1:
            raise AssertionError(f"pay started {len(runs)} times")
        page.wait_for_timeout(500)
        if len(runs) != 1:
            raise AssertionError(f"pay started {len(runs)} times")
        paid = page.evaluate(
            """() => {
              const pin = document.querySelector('form[data-window="pay"] input[name="pin"]');
              const ask = document.querySelector('[data-action="ask-open"]');
              if (!pin || !ask) return false;
              pin.focus();
              const rect = ask.getBoundingClientRect();
              const x = rect.x + rect.width / 2;
              const y = rect.y + rect.height / 2;
              const point = { bubbles: true, cancelable: true, button: 0, pointerId: 3, clientX: x, clientY: y, pointerType: "mouse" };
              ask.dispatchEvent(new PointerEvent("pointerdown", point));
              ask.dispatchEvent(new PointerEvent("pointerup", point));
              ask.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, button: 0, clientX: x, clientY: y }));
              const active = document.activeElement;
              const fresh = document.querySelector('input[name="pin"]');
              return !!document.querySelector(".ask-panel") && !!(active && active.isConnected) && !!(fresh && fresh.isConnected);
            }"""
        )
        if not paid:
            raise AssertionError("the payment pin screen did not draw during the click")
    finally:
        browser.close()
        play.__exit__(None, None, None)
        stop(servers)


def test_a_held_enter_ends_with_its_own_click(monkeypatch, tmp_path):
    """Enter clicks when it goes down. The key may stay down while the button does its work."""
    servers, play, browser, page, _sheet = _desk(monkeypatch, tmp_path)
    try:
        page.evaluate(
            """() => {
              window.__clicks = 0;
              document.addEventListener("click", (event) => {
                if (event.target.closest && event.target.closest('[data-action="drawer-add"]')) window.__clicks += 1;
              }, true);
            }"""
        )
        page.locator("#new-drawer").fill("Permits")
        page.locator('[data-action="drawer-add"]').focus()
        page.keyboard.down("Enter")
        # The new drawer is drawn although the key is still down.
        page.get_by_role("heading", name="Permits", exact=True).wait_for(timeout=10000)
        assert _toggle(page) == "open"
        # The key repeats while it is down. That is still one press.
        page.locator('[data-action="drawer-add"]').focus()
        for _ in range(5):
            page.keyboard.down("Enter")
        page.keyboard.up("Enter")
        page.wait_for_timeout(400)
        assert page.evaluate("window.__clicks") == 1
        assert page.locator(".more-pop").count() == 1
        assert page.get_by_role("heading", name="Permits", exact=True).count() == 1
    finally:
        _stop_desk(servers, play, browser)
