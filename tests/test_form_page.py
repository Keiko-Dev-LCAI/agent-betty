"""Fill the sample form through the page. The refs used are the page at submit time."""

from tests.real_life_kit import (
    boot,
    confirm_payment_pin,
    menu,
    open_browser,
    playwright,
    prepare,
    sign_in,
    stop,
    unlock,
    wait_up,
)


def _form_reply(page) -> dict:
    """Status and message from the submit call. Field values stay off this record."""
    sent = {}

    def note(response):
        url = response.url
        if response.request.method != "POST" or "/api/forms/" not in url:
            return
        if not url.rstrip("/").endswith("/submit"):
            return
        try:
            body = response.json()
        except Exception:
            body = {}
        sent["status"] = str(body.get("status") or "")
        sent["message"] = str(body.get("message") or "")[:180]

    page.on("response", note)
    return sent


def _answer_w9(page) -> None:
    """The sample form asks for W-9. That box is the one this repair is about."""
    page.locator("[data-need]").first.wait_for(timeout=90000)
    box = page.locator("label", has_text="W-9").locator("input[data-need]")
    if box.count() != 1:
        raise AssertionError("the sample form did not ask for W-9")
    box.fill("yes")
    for other in page.locator("[data-need]").all():
        if not other.input_value():
            other.fill("yes")
    page.locator('[data-action="form-answers"]').evaluate("el => el.click()")
    page.locator('[data-action="form-submit"]').wait_for(timeout=90000)


def _history_fields(page) -> int:
    row = page.locator("h2", has_text="Forms").locator("xpath=following::table[1]//tbody/tr")
    row.first.wait_for(timeout=20000)
    if row.count() != 1:
        raise AssertionError("the saved form was not one row")
    host = row.first.locator("td").nth(1).inner_text().strip()
    if host != "127.0.0.1":
        raise AssertionError("the saved form was not the sample host")
    return int(row.first.locator("td").nth(2).inner_text().strip() or "0")


def test_sample_form_submits_the_page_it_is_on(monkeypatch, tmp_path):
    """Answer W-9, submit with the payment PIN, and one stored row remains."""
    servers, origin = boot(monkeypatch, tmp_path)
    choice = {"answer": "yes"}
    try:
        wait_up(origin)
        with playwright() as play:
            browser, _context, page = open_browser(play, choice=choice)
            try:
                prepare(page)
                sign_in(page, origin)
                menu(page, "forms")
                page.locator('[data-action="use-sample-form"]').click()
                page.locator('input[name="purpose"]').fill("New supplier account")
                sent = _form_reply(page)
                page.locator('[data-action="fill-form"]').click()
                _answer_w9(page)
                page.locator('[data-action="form-submit"]').evaluate("el => el.click()")
                confirm_payment_pin(page)
                page.wait_for_function(
                    """() => {
                      const hash = location.hash || "";
                      if (hash.startsWith("#/history")) return true;
                      const card = document.querySelector("#app .table-card");
                      const text = card ? card.innerText : "";
                      return text.includes("This form has to start again.")
                        || text.includes("The form fill stopped.")
                        || text.includes("That page has no submit button.");
                    }""",
                    timeout=120000,
                )
                assert sent.get("status") == "submitted", sent.get("message") or "the form was not submitted"
                assert sent.get("message") != "This form has to start again."
                fields = _history_fields(page)
                assert fields > 0
                page.reload(wait_until="domcontentloaded")
                page.wait_for_function(
                    """() => {
                      const text = document.body ? document.body.innerText : "";
                      if (text.includes("Connecting") || text.includes("reaching its server")) return false;
                      return !!(document.querySelector('[data-action="unlock"]') || document.querySelector('a[data-nav="history"]'));
                    }""",
                    timeout=20000,
                )
                if page.locator('[data-action="unlock"]').count():
                    unlock(page)
                menu(page, "history")
                assert _history_fields(page) == fields
            finally:
                browser.close()
    finally:
        stop(servers)
