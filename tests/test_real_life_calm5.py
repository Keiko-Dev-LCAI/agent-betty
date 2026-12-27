"""Window 5. Each calm job finishes, then the saved record is read back."""

from tests.real_life_kit import (
    approve_bill,
    boot,
    open_browser,
    pay_to_stamp,
    save_helper_draft,
    ask_betty,
    turn_autopay_on,
    playwright,
    prepare,
    press,
    sign_in,
    stop,
)


def _signed_in(monkeypatch, tmp_path):
    servers, origin = boot(monkeypatch, tmp_path)
    return servers, origin


def test_approve_bill_is_stored(monkeypatch, tmp_path):
    servers, origin = _signed_in(monkeypatch, tmp_path)
    choice = {"answer": "no"}
    try:
        with playwright() as play:
            browser, _context, page = open_browser(play, dialogs="leave", choice=choice)
            try:
                prepare(page)
                page.goto(origin + "/", wait_until="domcontentloaded")
                try:
                    page.locator('[data-action="tour-skip"]').first.wait_for(state="visible", timeout=1500)
                    press(page, '[data-action="tour-skip"]')
                except Exception:
                    pass
                page.evaluate(
                    """() => {
                      try {
                        sessionStorage.removeItem("ab.tour");
                        sessionStorage.removeItem("ab.tourFrom");
                      } catch (error) {}
                    }"""
                )
                sign_in(page, origin)
                record = approve_bill(page, choice)
            finally:
                browser.close()
    finally:
        stop(servers)
    assert record["status"] == "Approved, waiting for Betty"
    assert record["invoice"] == "RL-4401"
    assert record["rows"] == 1
    assert record["id"]


def _open_desk(monkeypatch, tmp_path):
    servers, origin = boot(monkeypatch, tmp_path)
    choice = {"answer": "no"}
    holder = {}

    def start():
        play = playwright().start()
        browser, _context, page = open_browser(play, dialogs="leave", choice=choice)
        holder.update(play=play, browser=browser, page=page)
        prepare(page)
        page.goto(origin + "/", wait_until="domcontentloaded")
        try:
            page.locator('[data-action="tour-skip"]').first.wait_for(state="visible", timeout=1500)
            press(page, '[data-action="tour-skip"]')
        except Exception:
            pass
        page.evaluate(
            """() => {
              try {
                sessionStorage.removeItem("ab.tour");
                sessionStorage.removeItem("ab.tourFrom");
              } catch (error) {}
            }"""
        )
        sign_in(page, origin)
        return page

    def close():
        browser = holder.get("browser")
        play = holder.get("play")
        if browser:
            browser.close()
        if play:
            play.stop()
        stop(servers)

    return start, close, choice


def test_pay_reaches_the_paid_stamp(monkeypatch, tmp_path):
    start, close, _choice = _open_desk(monkeypatch, tmp_path)
    try:
        page = start()
        record = pay_to_stamp(page)
    finally:
        close()
    assert record["status"] == "Paid"
    assert record["stamp"] is True
    assert record["invoice"] == "ND-1042"
    assert record["id"] == "b-nd5"


def test_autopay_is_stored_on(monkeypatch, tmp_path):
    start, close, _choice = _open_desk(monkeypatch, tmp_path)
    try:
        page = start()
        record = turn_autopay_on(page)
    finally:
        close()
    assert record["autopay"] == "on"
    assert record["id"] == "v-dairy"
    assert record["name"] == "Northpier Dairy Co-op"


def test_ask_is_stored(monkeypatch, tmp_path):
    start, close, _choice = _open_desk(monkeypatch, tmp_path)
    try:
        page = start()
        record = ask_betty(page)
    finally:
        close()
    assert record["activity"] == "Asked Betty"
    assert record["rows"] == 1
    assert record["question"] == "How many bills are still open?"


def test_helper_draft_is_stored(monkeypatch, tmp_path):
    start, close, _choice = _open_desk(monkeypatch, tmp_path)
    try:
        page = start()
        record = save_helper_draft(page)
    finally:
        close()
    assert record["state"] == "draft"
    assert record["words"] == "Open until 6."
    assert record["request"] == "Website change"
