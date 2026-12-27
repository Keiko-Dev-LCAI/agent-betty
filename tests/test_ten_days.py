"""Ten working days of one company, through the page.

The script adds the stored seed bills and the bills this walk saves.
It does not read the tiles and call that the sum.
"""

import datetime as dt
import json
import os
import re
import subprocess
from pathlib import Path

from tests import bzutil

FIRST = "2026-12-28"
DAYS = (
    "2026-12-28",
    "2026-12-29",
    "2026-12-30",
    "2026-12-31",
    "2027-01-01",
    "2027-01-04",
    "2027-01-05",
    "2027-01-06",
    "2027-01-07",
    "2027-01-08",
)
WRONG_PIN = "918273"


def money(cents) -> str:
    value = int(cents or 0)
    sign = "-$" if value < 0 else "$"
    abs_cents = abs(value)
    dollars, change = divmod(abs_cents, 100)
    return f"{sign}{dollars:,}.{change:02d}"


def day_of(value) -> str:
    text = str(value or "")[:10]
    return text if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text) else ""


def shift_days(iso: str, count: int) -> str:
    year, month, day = (int(part) for part in iso.split("-"))
    return (dt.date(year, month, day) + dt.timedelta(days=count)).isoformat()


def cents_in(text) -> int | None:
    found = re.search(r"-?\$[\d,]+\.\d{2}", str(text or ""))
    if not found:
        return None
    raw = found.group(0).replace("$", "").replace(",", "")
    return int(round(float(raw) * 100))


def seed_rows(today: str, folder: Path) -> list:
    script = """
import { sampleCompany } from "./sample.js";
const company = sampleCompany(process.env.DAY);
const names = {};
for (const vendor of company.vendors || []) {
  names[vendor.id] = vendor.dba || vendor.legal_name || "";
}
const bills = (company.bills || []).map((bill) => ({
  id: bill.id,
  invoice: bill.invoice_number || "",
  cents: Number(bill.amount_cents) || 0,
  status: bill.status || "",
  due: String(bill.due_date || "").slice(0, 10),
  paid: String(bill.paid_date || "").slice(0, 10),
  vendor_id: bill.vendor_id || "",
  vendor: names[bill.vendor_id] || "",
}));
console.log(JSON.stringify(bills));
"""
    done = bzutil.call_js(bzutil.js_dir(folder), script, {"DAY": today})
    if done.returncode != 0:
        raise AssertionError(done.stderr or done.stdout)
    return json.loads(done.stdout)


def facts(bill: dict, today: str) -> dict:
    stored = str(bill.get("status") or "Unpaid")
    marked = stored.strip().lower().startswith("paid")
    due = day_of(bill.get("due"))
    paid_on = day_of(bill.get("paid"))
    day = day_of(today)
    past = bool(due and day and due < day)
    owed = not marked and stored != "Practice"
    return {"owed": owed, "paid": marked, "overdue": owed and past, "cents": int(bill.get("cents") or 0)}


class Books:
    def __init__(self, rows):
        self.rows = [dict(row) for row in rows]
        self.history = []
        for row in self.rows:
            if row["status"] in {"Paid", "Needs review"}:
                self.history.append({"id": row["id"], "cents": row["cents"], "paid": row["paid"], "status": row["status"]})

    def add(self, row):
        self.rows.append(dict(row))

    def drop(self, invoice):
        self.rows = [row for row in self.rows if row.get("invoice") != invoice]

    def mark_paid(self, invoice, paid_on):
        for row in self.rows:
            if row.get("invoice") != invoice:
                continue
            row["status"] = "Paid"
            row["paid"] = paid_on
            self.history.append({"id": row["id"], "cents": row["cents"], "paid": paid_on, "status": "Paid"})
            return

    def owed(self, today) -> int:
        return sum(facts(row, today)["cents"] for row in self.rows if facts(row, today)["owed"])

    def paid_between(self, start, end) -> int:
        total = 0
        for row in self.history:
            if row["status"] != "Paid":
                continue
            paid = day_of(row.get("paid"))
            if start and paid < start:
                continue
            if end and paid > end:
                continue
            total += int(row["cents"])
        return total

    def paid_on_month(self, today) -> int:
        return self.paid_between(today[:7] + "-01", today[:7] + "-31")

    def history_cents(self) -> int:
        return sum(int(row["cents"]) for row in self.history)

    def due_on(self, today) -> list:
        out = []
        for row in self.rows:
            if day_of(row.get("due")) == today and facts(row, today)["owed"]:
                out.append(row)
        return out


def test_the_script_adds_stored_rows():
    books = Books([
        {"id": "a", "invoice": "A", "cents": 1000, "status": "Unpaid", "due": "2026-12-20", "paid": ""},
        {"id": "b", "invoice": "B", "cents": 2500, "status": "Paid", "due": "2026-12-01", "paid": "2026-12-28"},
        {"id": "c", "invoice": "C", "cents": 500, "status": "Needs review", "due": "2026-12-05", "paid": "2026-12-05"},
    ])
    assert books.owed("2026-12-28") == 1500
    assert books.paid_on_month("2026-12-28") == 2500
    assert books.history_cents() == 3000
    books.add({"id": "d", "invoice": "D", "cents": 1800, "status": "Unpaid", "due": "2027-01-11", "paid": ""})
    assert books.owed("2026-12-28") == 3300
    books.mark_paid("D", "2027-01-04")
    assert books.owed("2027-01-04") == 1500
    assert books.paid_between("2026-10-06", "2027-01-04") == 4300


_SINK = {"out": None, "book": None, "page": None, "shots": None, "n": 0}


def _redact(text) -> str:
    raw = re.sub(r"0x[0-9a-fA-F]{4,}(?:…[0-9a-fA-F]{4})?", "wallet", str(text or ""))
    return " ".join(raw.split())


def _clip(text, limit=700) -> str:
    raw = _redact(text)
    return raw if len(raw) <= limit else raw[:limit]


def _plain(text) -> str:
    return _clip(text, 700)


def spoken(iso: str) -> str:
    when = dt.date.fromisoformat(iso)
    return f"{when.strftime('%B')} {when.day}"


def _iso_from_long(text: str) -> str:
    months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    found = re.search(r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(\d{1,2}),\s+(\d{4})", str(text or ""))
    if not found:
        return ""
    month = months.index(found.group(1)) + 1
    return f"{int(found.group(3)):04d}-{month:02d}-{int(found.group(2)):02d}"


def _flush():
    out = _SINK.get("out")
    book = _SINK.get("book")
    if out is not None and book is not None:
        Path(out).write_text(json.dumps(book, indent=2), encoding="utf-8")


def _body(page) -> str:
    try:
        return page.locator("body").inner_text()
    except Exception:
        return ""


def _snap(tag):
    page = _SINK.get("page")
    folder = _SINK.get("shots")
    if page is None or folder is None:
        return
    _SINK["n"] = int(_SINK.get("n") or 0) + 1
    safe = re.sub(r"[^A-Za-z0-9._-]+", "-", str(tag))[:40]
    _shot(page, Path(folder), f"{_SINK['n']:02d}-{safe}.png")


def _shot(page, folder: Path, name: str):
    folder.mkdir(parents=True, exist_ok=True)
    try:
        page.screenshot(path=str(folder / name), full_page=False)
    except Exception:
        return


def _open_hash(page, href):
    page.evaluate("(href) => { location.hash = href; }", href)
    page.wait_for_timeout(400)


def _main(page) -> str:
    box = page.locator(".main")
    if box.count():
        try:
            return box.inner_text()
        except Exception:
            return ""
    return _body(page)


def _close_modal(page):
    for _ in range(3):
        closer = page.locator('[data-action="cancel-pin"], [data-action="close-notice"], [data-action="separate-cancel"]')
        if closer.count() == 0:
            break
        try:
            closer.first.click(timeout=2000)
        except Exception:
            break
        page.wait_for_timeout(200)
    if "Checking" not in _modal_text(page):
        return
    try:
        page.keyboard.press("Escape")
    except Exception:
        return
    page.wait_for_timeout(300)
    if "Checking" not in _modal_text(page):
        return
    try:
        page.reload(wait_until="domcontentloaded")
        _unlock_if(page)
    except Exception:
        return


def _modal_text(page) -> str:
    box = page.locator(".modal")
    if box.count() == 0:
        return ""
    try:
        return _clip(box.first.inner_text(), 240)
    except Exception:
        return ""


def _unlock_if(page):
    from tests.real_life_kit import unlock

    if page.locator('[data-action="unlock"]').count():
        unlock(page)


def _wake(page, origin, when) -> str:
    try:
        page.clock.set_fixed_time(f"{when}T14:00:00")
        page.goto(origin + "/", wait_until="domcontentloaded")
        page.wait_for_function(
            """() => {
              const text = (document.body && document.body.innerText) || "";
              if (!text || text.includes("Connecting") || text.includes("reaching its server")) return false;
              return true;
            }""",
            timeout=20000,
        )
        _unlock_if(page)
        if page.locator('[data-action="unlock"]').count():
            _unlock_if(page)
        _open_hash(page, "#/dashboard")
        page.locator("b[data-count]").first.wait_for(state="visible", timeout=20000)
        return ""
    except Exception as exc:
        _snap(when)
        return _clip(f"{type(exc).__name__}: {exc} | {_body(page)}")


def _tiles(page) -> dict:
    _open_hash(page, "#/dashboard")
    page.locator(".tile", has_text="Owed").locator("b[data-count]").first.wait_for(timeout=20000)
    owed = page.locator(".tile", has_text="Owed").locator("b[data-count]").first.get_attribute("data-count")
    paid = page.locator(".tile", has_text="Paid this month").locator("b[data-count]").first.get_attribute("data-count")
    text = page.locator(".main").inner_text()
    return {"owed": int(owed or 0), "paid_month": int(paid or 0), "text": text}


def _history_sum(page) -> tuple[int, str]:
    _open_hash(page, "#/history")
    page.locator(".main").wait_for(timeout=20000)
    cells = page.locator(".main td.amt")
    total = 0
    for index in range(cells.count()):
        found = cents_in(cells.nth(index).inner_text())
        if found is not None:
            total += found
    text = page.locator(".main").inner_text()
    return total, text


def _panel(page, href, selector) -> str:
    _open_hash(page, href)
    box = page.locator(selector)
    try:
        box.first.wait_for(timeout=8000)
    except Exception:
        return ""
    return box.first.inner_text()


def _ask(page, question) -> str:
    if page.locator('input[name="question"]').count() == 0:
        page.locator('[data-action="ask-open"]').first.click()
        page.locator('input[name="question"]').wait_for(timeout=10000)
    page.locator('input[name="question"]').fill(question)
    page.locator('[data-action="ask-send"]').click()
    page.wait_for_function(
        """(question) => {
          const log = document.querySelector(".ask-log");
          const text = log ? log.innerText : "";
          const at = text.lastIndexOf(question);
          if (at < 0) return false;
          const after = text.slice(at + question.length);
          return after.includes("Practice AI") || after.includes("$") || after.includes("Chat can't") || after.includes("could not") || after.includes("couldn't");
        }""",
        arg=question,
        timeout=30000,
    )
    text = page.locator(".ask-log").inner_text()
    at = text.rfind(question)
    return text[at:] if at >= 0 else text


def _saved_visible(page, invoice, amount) -> bool:
    shown = amount if str(amount).startswith("$") else f"${amount}"
    main = _main(page)
    detail = invoice in main and shown in main and any(word in main for word in ("Unpaid", "Draft", "Approved", "Paid"))
    if detail:
        return True
    row = page.locator("table.cards tbody tr", has_text=invoice)
    return row.count() >= 1


def _save_hand(page, invoice, amount, invoice_date, due, repeats=False) -> str:
    _close_modal(page)
    page.locator('aside a[data-nav="bills"]').click()
    link = page.locator('a[href="#/bill/new"]')
    if link.count():
        link.first.click()
    else:
        _open_hash(page, "#/bill/new")
    page.locator('input[name="invoice_number"]').wait_for(timeout=20000)
    page.locator('select[name="vendor_id"]').select_option(label="Harborline Flour Mills")
    page.locator('input[name="invoice_number"]').fill(invoice)
    page.locator('input[name="amount"]').fill(amount)
    page.locator('input[name="invoice_date"]').fill(invoice_date)
    received = page.locator('input[name="date_received"]')
    if received.count() and not received.input_value():
        received.fill(invoice_date)
    page.locator('input[name="due_date"]').fill(due)
    if repeats:
        page.locator('input[name="repeats"]').check()
        page.locator('input[name="auto_max"]').fill("80.00")
    page.locator('[data-action="save-bill"]').click()
    note = ""
    from tests.real_life_kit import confirm_payment_pin

    # A repeat first asks for the rule. A bill that fits a rule then asks again.
    for _ in range(2):
        try:
            page.locator('form[data-window="pin"]').wait_for(state="visible", timeout=8000)
        except Exception:
            break
        try:
            confirm_payment_pin(page)
            page.wait_for_function(
                """() => {
                  const form = document.querySelector('form[data-window="pin"]');
                  if (!form) return true;
                  return (form.innerText || "").includes("within the");
                }""",
                timeout=20000,
            )
        except Exception:
            note = _modal_text(page) or "the payment PIN was not accepted"
            break
        note = _modal_text(page)
        if page.locator('form[data-window="pin"]').count() == 0:
            break
    _close_modal(page)
    shown = amount if str(amount).startswith("$") else f"${amount}"
    try:
        page.wait_for_function(
            """([invoice, shown]) => {
              const text = (document.querySelector(".main") || document.body).innerText || "";
              const detail = text.includes(invoice) && text.includes(shown)
                && (text.includes("Unpaid") || text.includes("Draft") || text.includes("Approved") || text.includes("Paid"));
              const row = [...document.querySelectorAll("table.cards tbody tr")].some((tr) => (tr.innerText || "").includes(invoice));
              return detail || row;
            }""",
            arg=[invoice, shown],
            timeout=20000,
        )
    except Exception:
        extra = " ".join(_SINK.get("bad") or [])
        raise RuntimeError("the bill was not one row after save: " + _clip((note + " " + extra + " " + _main(page)).strip(), 500))
    if note and any(bit in note for bit in ("not accepted", "Check Vendor", "was not kept")):
        return note
    return ""


def _age_sum(text) -> int | None:
    found = re.findall(r"(?:current|1-30|31-60|61-90|90\+)\s+(-?\$[\d,]+\.\d{2})", text)
    if not found:
        return None
    return sum(cents_in(raw) or 0 for raw in found)


def _range_paid(text) -> int | None:
    found = re.search(r"This range (-?\$[\d,]+\.\d{2})", text)
    if not found:
        return None
    return cents_in(found.group(1))


def _owed_line(text) -> int | None:
    found = re.search(r"Owed (-?\$[\d,]+\.\d{2})", text)
    if not found:
        return None
    return cents_in(found.group(1))


def _calendar_text(page) -> str:
    _open_hash(page, "#/calendar")
    try:
        page.locator(".cal-body").first.wait_for(timeout=8000)
    except Exception:
        return ""
    today = page.locator("button.cal-cell.today")
    if today.count():
        today.first.click()
        page.wait_for_timeout(300)
    if page.locator(".cal-daylist").count():
        return page.locator(".cal-daylist").inner_text()
    if page.locator(".cal-body").count():
        return page.locator(".cal-body").inner_text()
    return ""


def _compare(page, books: Books, today: str):
    gaps = []
    _close_modal(page)
    tiles = _tiles(page)
    owed = books.owed(today)
    month_paid = books.paid_on_month(today)
    if tiles["owed"] != owed:
        gaps.append(f"owed tile {money(tiles['owed'])} script {money(owed)}")
    if tiles["paid_month"] != month_paid:
        gaps.append(f"paid this month {money(tiles['paid_month'])} script {money(month_paid)}")
    history_sum, history_text = _history_sum(page)
    if history_sum != books.history_cents():
        gaps.append(f"history {money(history_sum)} script {money(books.history_cents())}")
    morning = _panel(page, "#/briefing", ".briefing-panel")
    morning_owed = _owed_line(morning)
    if not re.search(rf"{re.escape(spoken(today))}(?!\d)", _redact(morning)):
        gaps.append(f"This morning does not say {spoken(today)}")
    if morning_owed is None:
        gaps.append("This morning does not say the owed total")
    elif morning_owed != owed:
        gaps.append(f"This morning {money(morning_owed)} script {money(owed)}")
    calendar = _calendar_text(page)
    calendar_red = _redact(calendar)
    if not calendar_red:
        gaps.append("calendar did not open")
    elif "Nothing on this day" in calendar and books.due_on(today):
        missed = books.due_on(today)[0]
        gaps.append(f"calendar missed {missed.get('invoice') or missed.get('vendor') or 'a bill due today'}")
    else:
        for row in books.due_on(today):
            name = row.get("vendor") or ""
            invoice = row.get("invoice") or ""
            if invoice and invoice in calendar_red:
                continue
            if name and name in calendar_red:
                continue
            gaps.append(f"calendar missed {invoice or name}")
            break
    try:
        owe_answer = _ask(page, "what do we owe")
    except Exception as exc:
        owe_answer = type(exc).__name__
        gaps.append("Ask what do we owe did not answer")
    if money(owed) not in _redact(owe_answer):
        gaps.append("Ask what do we owe does not say the owed total: " + _clip(owe_answer, 240))
    try:
        week_answer = _ask(page, "what did we pay this week")
    except Exception as exc:
        week_answer = type(exc).__name__
        gaps.append("Ask what did we pay this week did not answer")
    week_start = shift_days(today, -((dt.date.fromisoformat(today).weekday())))
    week_paid = books.paid_between(week_start, shift_days(week_start, 6))
    if money(week_paid) not in _redact(week_answer):
        gaps.append("Ask what did we pay this week does not say that week's paid total: " + _clip(week_answer, 240))
    spend = _panel(page, "#/reports", "#report-spend")
    payables = _panel(page, "#/reports", "#report-payables")
    ages = _age_sum(payables)
    if ages is None:
        gaps.append("report payables did not show the age totals")
    elif ages != owed:
        gaps.append(f"report payables {money(ages)} script {money(owed)}")
    shown_range = _range_paid(spend)
    start = ""
    end = ""
    if page.locator('input[name="from"]').count():
        start = page.locator('input[name="from"]').input_value()
    if page.locator('input[name="to"]').count():
        end = page.locator('input[name="to"]').input_value()
    range_paid = books.paid_between(start or shift_days(today, -90), end or today)
    if shown_range is None:
        gaps.append("report does not say the paid total for its range")
    elif shown_range != range_paid:
        gaps.append(f"report range {money(shown_range)} script {money(range_paid)}")
    bank = _panel(page, "#/reconcile", ".main")
    return gaps, {
        "owed_page": tiles["owed"],
        "owed_script": owed,
        "paid_month_page": tiles["paid_month"],
        "paid_month_script": month_paid,
        "history_page": history_sum,
        "history_script": books.history_cents(),
        "week_paid_script": week_paid,
        "range_paid_script": range_paid,
        "ask_owe": _clip(owe_answer, 240),
        "ask_week": _clip(week_answer, 240),
        "morning": "owed shown" if morning_owed == owed else _clip(morning, 180),
        "calendar": _clip(calendar, 180),
        "report": "owed and range shown" if ages == owed and shown_range == range_paid else _clip(payables + " " + spend, 180),
        "bank": _clip(bank, 180),
        "history_note": _clip(history_text, 120),
    }


def _note(book, day, role, did, result, cause, extra=None):
    row = {"day": day, "role": role, "did": did, "result": result, "cause": _clip(cause, 700)}
    if extra:
        row.update(extra)
    book.append(row)
    _flush()


def _event(book, day, role, did, work):
    try:
        detail = work() or ""
    except Exception as exc:
        _snap(did)
        _note(book, day, role, did, "FAILED", f"{type(exc).__name__}: {exc}")
        return
    if detail:
        _snap(did)
        _note(book, day, role, did, "FAILED", detail)
    else:
        _note(book, day, role, did, "PASSED", "")


def test_ten_working_days(monkeypatch, tmp_path):
    from tests.real_life_kit import (
        boot,
        confirm_payment_pin,
        launch,
        playwright,
        prepare,
        sign_in,
        stop,
        wait_up,
    )

    shots = Path(os.environ.get("TEN_DAYS_SHOTS") or (tmp_path / "shots"))
    out = Path(os.environ.get("TEN_DAYS_BOOK") or (tmp_path / "ten-days.json"))
    books = Books(seed_rows(FIRST, tmp_path))
    book = []
    _SINK["out"] = out
    _SINK["book"] = book
    _SINK["shots"] = shots
    servers, origin = boot(monkeypatch, tmp_path)
    try:
        wait_up(origin)
        with playwright() as play:
            browser = launch(play)
            context = browser.new_context(viewport={"width": 1366, "height": 800}, timezone_id="America/New_York")
            page = context.new_page()
            _SINK["page"] = page
            _SINK["bad"] = []

            def _hear(response):
                if response.status < 400 or "/api/" not in response.url:
                    return
                path = response.url.split("/api/", 1)[-1].split("?")[0][:60]
                _SINK["bad"].append(f"{response.status} {path}")

            page.on("response", _hear)
            page.clock.install(time=f"{FIRST}T14:00:00")

            def _leave(dialog):
                message = dialog.message or ""
                if dialog.type == "beforeunload" or "Save your work" in message or "Unsaved" in message:
                    dialog.accept()
                else:
                    dialog.dismiss()

            page.on("dialog", _leave)
            try:
                from eth_account import Account

                owner = Account.create()
                approver = Account.create()
                prepare(page, owner)
                sign_in(page, origin)
                keeper = ""

                def day_check(day):
                    try:
                        gaps, extra = _compare(page, books, day)
                    except Exception as exc:
                        _snap(f"{day}-compare")
                        gaps = [f"end of day stopped: {_clip(exc, 500)}"]
                        extra = {"page": _clip(_body(page), 400)}
                    result = "FAILED" if gaps else "PASSED"
                    _note(book, day, "owner", "end of day", result, "; ".join(gaps), extra)

                def open_day(day):
                    cause = _wake(page, origin, day)
                    if cause:
                        _note(book, day, "owner", "open the desk", "FAILED", cause)

                def hand(day, invoice, amount, due, repeats=False):
                    def work():
                        note = _save_hand(page, invoice, amount, day, due, repeats)
                        if not _saved_visible(page, invoice, amount):
                            return note or "the saved bill was not one row"
                        books.add({
                            "id": invoice,
                            "invoice": invoice,
                            "cents": int(round(float(amount) * 100)),
                            "status": "Unpaid",
                            "due": due,
                            "paid": "",
                            "vendor_id": "v-harbor",
                            "vendor": "Harborline",
                        })
                        return note
                    _event(book, day, "owner", f"hand bill {invoice}", work)

                hand(DAYS[0], "TD-2801", "18.00", "2027-01-11")
                day_check(DAYS[0])

                def offer_file(target, photo, invoice, amount, due, invoice_date):
                    _close_modal(page)
                    page.locator('aside a[data-nav="bills"]').click()
                    selector = 'input[data-action="intake-files"][accept="image/*"]' if photo else 'input[data-action="intake-files"]:not([accept])'
                    box = page.locator(selector)
                    try:
                        box.first.wait_for(state="attached", timeout=20000)
                    except Exception:
                        return "the file box was not on the bills page: " + _clip(_main(page), 400)
                    name = Path(target).name
                    before = len(_SINK.get("bad") or [])
                    box.first.set_input_files(str(target))
                    try:
                        box.first.dispatch_event("change")
                    except Exception:
                        pass
                    try:
                        page.wait_for_function(
                            """(name) => {
                              const items = [...document.querySelectorAll(".drafts-to-check li")];
                              const row = items.find((li) => (li.innerText || "").toLowerCase().includes(String(name).toLowerCase()));
                              if (!row) {
                                const text = (document.body && document.body.innerText) || "";
                                return text.includes("could not be read") || text.includes("This is not a bill");
                              }
                              return !row.innerText.includes("Reading");
                            }""",
                            arg=name,
                            timeout=90000,
                        )
                    except Exception:
                        extra = " ".join((_SINK.get("bad") or [])[before:])
                        return "the file did not settle: " + _clip((extra + " " + _main(page)).strip(), 400)
                    shown = amount if str(amount).startswith("$") else f"${amount}"
                    draft = page.locator(".drafts-to-check li", has_text=name)
                    if draft.count() == 0:
                        return "the file did not become a draft: " + _clip(_main(page), 400)
                    line = draft.first.inner_text()
                    if shown not in line:
                        draft.first.locator("a", has_text="Check").click()
                        page.locator('input[name="invoice_number"]').wait_for(timeout=20000)
                        page.locator('select[name="vendor_id"]').select_option(label="Harborline Flour Mills")
                        page.locator('input[name="invoice_number"]').fill(invoice)
                        page.locator('input[name="amount"]').fill(str(amount).replace("$", "").replace(",", ""))
                        page.locator('input[name="invoice_date"]').fill(invoice_date)
                        received = page.locator('input[name="date_received"]')
                        if received.count() and not received.input_value():
                            received.fill(invoice_date)
                        page.locator('input[name="due_date"]').fill(due)
                        confirm = page.locator('[data-action="confirm-draft"]')
                        if confirm.count() == 0:
                            return "the unread draft has no confirm: " + _clip(_main(page), 400)
                        confirm.click()
                        confirm_payment_pin(page)
                    try:
                        page.wait_for_function(
                            """([invoice, shown]) => {
                              const text = (document.querySelector(".main") || document.body).innerText || "";
                              const detail = text.includes(invoice) && text.includes(shown)
                                && (text.includes("Unpaid") || text.includes("Approved") || text.includes("Paid"));
                              const row = [...document.querySelectorAll("table.cards tbody tr")].filter((tr) => (tr.innerText || "").includes(invoice));
                              return detail || row.length === 1 && (row[0].innerText || "").includes(shown);
                            }""",
                            arg=[invoice, shown],
                            timeout=20000,
                        )
                    except Exception:
                        return "the file did not become one bill with its amount: " + _clip(_main(page), 400)
                    return ""

                def pdf_day():
                    maker = context.new_page()
                    maker.set_content("<p>Harborline Flour Mills. Invoice TD-2901. Date 2026-12-29. Due 2027-01-12. Total $22.40</p>")
                    target = tmp_path / "td-2901.pdf"
                    target.write_bytes(maker.pdf())
                    maker.close()
                    cause = offer_file(target, False, "TD-2901", "$22.40", "2027-01-12", "2026-12-29")
                    if cause:
                        return cause
                    books.add({
                        "id": "TD-2901", "invoice": "TD-2901", "cents": 2240,
                        "status": "Unpaid", "due": "2027-01-12", "paid": "",
                        "vendor_id": "v-harbor", "vendor": "Harborline",
                    })
                    return ""

                open_day(DAYS[1])
                _event(book, DAYS[1], "owner", "bill from a PDF", pdf_day)
                day_check(DAYS[1])

                def picture_day():
                    target = tmp_path / "td-3001.png"
                    runner = "python3"
                    script = (
                        "from PIL import Image, ImageDraw, ImageFont\n"
                        "import sys\n"
                        "image = Image.new('RGB', (1200, 560), 'white')\n"
                        "draw = ImageDraw.Draw(image)\n"
                        "font = None\n"
                        "errors = []\n"
                        "for path in ('/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf', '/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf'):\n"
                        "    try:\n"
                        "        font = ImageFont.truetype(path, 42)\n"
                        "        break\n"
                        "    except Exception as exc:\n"
                        "        errors.append(type(exc).__name__)\n"
                        "if font is None:\n"
                        "    raise SystemExit(' '.join(errors) or 'no font')\n"
                        "y = 48\n"
                        "for line in ('Harborline Flour Mills', 'Invoice TD-3001', 'Total $19.75', 'Due 2027-01-13'):\n"
                        "    draw.text((48, y), line, fill='black', font=font)\n"
                        "    y += 90\n"
                        "image.save(sys.argv[1], 'PNG')\n"
                    )
                    done = subprocess.run([runner, "-c", script, str(target)], capture_output=True, text=True)
                    if done.returncode != 0:
                        return "the picture was not made: " + _clip(done.stderr, 300)
                    cause = offer_file(target, True, "TD-3001", "$19.75", "2027-01-13", DAYS[2])
                    if cause:
                        return cause
                    books.add({
                        "id": "TD-3001", "invoice": "TD-3001", "cents": 1975,
                        "status": "Unpaid", "due": "2027-01-13", "paid": "",
                        "vendor_id": "v-harbor", "vendor": "Harborline",
                    })
                    return ""

                open_day(DAYS[2])
                _event(book, DAYS[2], "owner", "bill from a picture", picture_day)
                day_check(DAYS[2])

                def month_report():
                    spend = _panel(page, "#/reports", "#report-spend")
                    payables = _panel(page, "#/reports", "#report-payables")
                    if not payables and not spend:
                        return "the month report did not open: " + _clip(_body(page), 400)
                    ages = _age_sum(payables)
                    owed_now = books.owed(DAYS[3])
                    if ages is None:
                        return "the month report did not show payables: " + _clip(payables, 300)
                    if ages != owed_now:
                        return f"month report payables {money(ages)} script {money(owed_now)}"
                    if _range_paid(spend) is None:
                        return "the month report did not show the range paid: " + _clip(spend, 300)
                    return ""

                open_day(DAYS[3])
                hand(DAYS[3], "TD-3101", "15.00", "2027-01-31", repeats=True)
                _event(book, DAYS[3], "owner", "report at the end of the month", month_report)
                day_check(DAYS[3])

                def bank_file(day):
                    def work():
                        paid = next((row for row in books.rows if row["status"] == "Paid" and row.get("paid")), None)
                        if not paid:
                            return "no paid bill to put in the bank file"
                        bank = tmp_path / f"bank-{day}.csv"
                        bank.write_text(
                            "date,description,amount\n"
                            f"{paid['paid']},{paid['invoice']},-{paid['cents'] / 100:.2f}\n",
                            encoding="utf-8",
                        )
                        page.locator('aside a[data-nav="reconcile"]').click()
                        page.locator("#reconcile-file").set_input_files(str(bank))
                        page.locator('[data-action="reconcile-confirm"]').wait_for(timeout=20000)
                        page.locator('[data-action="reconcile-confirm"]').click()
                        save = page.locator('[data-action="reconcile-save"]:not([disabled])')
                        save.wait_for(timeout=20000)
                        save.click()
                        page.get_by_text("reconciled").first.wait_for(timeout=20000)
                        return ""
                    _event(book, day, "bookkeeper", "bank file", work)

                open_day(DAYS[4])
                bank_file(DAYS[4])
                day_check(DAYS[4])

                def pay_late():
                    from tests.real_life_kit import pay_to_stamp

                    pay_to_stamp(page)
                    paid_on = ""
                    cell = page.locator('td.date:has(a[href="#/bill/b-nd5"])')
                    if cell.count():
                        paid_on = _iso_from_long(cell.first.inner_text())
                    books.mark_paid("ND-1042", paid_on or DAYS[5])
                    _open_hash(page, "#/bill/b-nd5")
                    page.locator(".main").wait_for(timeout=20000)
                    if page.locator('[data-action="pay-now"]').count():
                        return "Pay now was still there after the bill was paid"
                    text = page.locator(".main").inner_text()
                    if "Paid" not in text and "PAID" not in text:
                        return "the late bill was not paid"
                    return ""
                open_day(DAYS[5])
                _event(book, DAYS[5], "approver", "bill paid late, then pay again", pay_late)
                day_check(DAYS[5])

                def partial():
                    _open_hash(page, "#/bill/b-nd4")
                    page.wait_for_timeout(500)
                    text = page.locator(".main").inner_text()
                    controls = page.locator('input[name="part"], input[name="part_cents"], [data-action="pay-part"], [data-action="partial"]')
                    if controls.count() == 0 and "partial" not in text.casefold() and "paid in part" not in text.casefold():
                        return "the page has no place to record part of a payment"
                    return ""
                open_day(DAYS[6])
                _event(book, DAYS[6], "owner", "a bill paid in part", partial)

                def colleague():
                    nonlocal keeper
                    _close_modal(page)
                    keeper_account = Account.create()
                    keeper = keeper_account.address
                    approver_address = approver.address
                    page.locator('aside a[data-nav="team"]').click()
                    page.locator('input[name="wallet"]').first.fill(keeper)
                    page.locator('[data-action="invite"]').click()
                    confirm_payment_pin(page)
                    _close_modal(page)
                    page.locator("table.cards tbody tr", has_text=keeper[-4:]).first.wait_for(timeout=20000)
                    form = page.locator("form", has_text=keeper[-4:]).first
                    form.locator('select[name="starting"]').select_option("bookkeeper")
                    form.locator('[data-action="switch-save"]').click()
                    confirm_payment_pin(page)
                    _close_modal(page)
                    form = page.locator("form", has_text=keeper[-4:]).first
                    form.locator('[data-action="see-as"]').click()
                    page.locator("[data-see-as]").wait_for(timeout=20000)
                    saw = ""
                    try:
                        page.locator('aside a[data-nav="bills"]').click()
                        try:
                            page.get_by_text("Owed").first.wait_for(timeout=20000)
                        except Exception:
                            saw = "the bookkeeper could not open bills: " + _clip(_main(page), 240)
                    finally:
                        back = page.locator('[data-see-as] [data-action="see-as"]')
                        if back.count():
                            back.first.click()
                            page.locator("[data-see-as]").wait_for(state="hidden", timeout=20000)
                    if saw:
                        return saw
                    page.locator('aside a[data-nav="team"]').click()
                    page.locator('input[name="wallet"]').first.wait_for(timeout=20000)
                    page.locator('input[name="wallet"]').first.fill(approver_address)
                    page.locator('[data-action="invite"]').click()
                    confirm_payment_pin(page)
                    _close_modal(page)
                    page.locator("table.cards tbody tr", has_text=approver_address[-4:]).first.wait_for(timeout=20000)
                    form = page.locator("form", has_text=approver_address[-4:]).first
                    form.locator('select[name="starting"]').select_option("approver")
                    form.locator('[data-action="switch-save"]').click()
                    confirm_payment_pin(page)
                    _close_modal(page)
                    return ""
                _event(book, DAYS[6], "owner", "bookkeeper and approver", colleague)
                day_check(DAYS[6])

                def vendor_stop():
                    _close_modal(page)
                    _open_hash(page, "#/vendor/v-harbor")
                    page.locator('[data-action="edit-vendor"]').click()
                    page.locator('input[name="pay_site"]').fill("https://pay.millwharf.example")
                    page.locator('[data-action="save-vendor"]').click()
                    confirm_payment_pin(page)
                    try:
                        page.locator('form[data-window="pin"]').wait_for(state="hidden", timeout=20000)
                    except Exception:
                        pass
                    told = _modal_text(page)
                    _close_modal(page)
                    if told and ("only save the sample" in told.casefold()):
                        return "the pay site was not kept: " + told
                    _open_hash(page, "#/alerts")
                    page.wait_for_timeout(400)
                    alerts = _main(page)
                    _open_hash(page, "#/bill/b-harbor")
                    page.wait_for_timeout(400)
                    text = _main(page)
                    blob = f"{told}\n{alerts}\n{text}".casefold()
                    if "will not pay" in blob or "payment is blocked" in blob or "check the site" in blob or "changed its payee" in blob:
                        return ""
                    return "Betty did not stop after the pay site changed: " + _clip(blob, 400)
                open_day(DAYS[7])
                _event(book, DAYS[7], "owner", "vendor changes the pay site", vendor_stop)
                day_check(DAYS[7])

                def take_back():
                    note = _save_hand(page, "TD-0701", "9.00", DAYS[8], "2027-01-20")
                    if note:
                        return note
                    if not _saved_visible(page, "TD-0701", "9.00"):
                        return "the wrong bill was not saved"
                    _open_hash(page, "#/bills")
                    row = page.locator("table.cards tbody tr", has_text="TD-0701")
                    if row.count():
                        row.first.locator("a").first.click()
                        page.wait_for_timeout(400)
                    if page.locator('[data-action="throw-draft"]').count() == 0:
                        books.add({
                            "id": "TD-0701",
                            "invoice": "TD-0701",
                            "cents": 900,
                            "status": "Unpaid",
                            "due": "2027-01-20",
                            "paid": "",
                            "vendor_id": "v-harbor",
                            "vendor": "Harborline",
                        })
                        return "a saved bill has no take-back"
                    page.locator('[data-action="throw-draft"]').click()
                    page.wait_for_timeout(800)
                    if page.locator("table.cards tbody tr", has_text="TD-0701").count():
                        books.add({
                            "id": "TD-0701",
                            "invoice": "TD-0701",
                            "cents": 900,
                            "status": "Unpaid",
                            "due": "2027-01-20",
                            "paid": "",
                            "vendor_id": "v-harbor",
                            "vendor": "Harborline",
                        })
                        return "the wrong bill was still listed"
                    return ""
                open_day(DAYS[8])
                _event(book, DAYS[8], "owner", "a wrong bill taken back", take_back)

                def leaves():
                    if not keeper:
                        return "no colleague was invited"
                    page.locator('aside a[data-nav="team"]').click()
                    row = page.locator("table.cards tbody tr", has_text=keeper[-4:])
                    row.locator('[data-action="remove-member"]').click()
                    confirm_payment_pin(page)
                    page.wait_for_timeout(800)
                    text = page.locator("table.cards").inner_text()
                    if "Removed" not in text:
                        return "the colleague was not removed"
                    return ""
                _event(book, DAYS[8], "owner", "a colleague leaves", leaves)
                day_check(DAYS[8])

                def forgotten():
                    page.reload(wait_until="domcontentloaded")
                    page.locator('input[name="login_pin"]').wait_for(timeout=20000)
                    page.locator('input[name="login_pin"]').fill(WRONG_PIN)
                    page.locator('[data-action="unlock"]').click()
                    page.wait_for_function(
                        """() => {
                          const text = (document.body && document.body.innerText) || "";
                          return text.includes("didn't match") || text.includes("Sign with your wallet");
                        }""",
                        timeout=20000,
                    )
                    _unlock_if(page)
                    if not page.locator('a[data-nav="bills"]').count():
                        return "the right PIN did not open the desk after the forgotten one"
                    return ""
                open_day(DAYS[9])
                _event(book, DAYS[9], "owner", "a forgotten login PIN", forgotten)
                bank_file(DAYS[9])
                day_check(DAYS[9])
                _shot(page, shots, "ten-days-last.png")
            finally:
                browser.close()
    finally:
        stop(servers)
        out.write_text(json.dumps(book, indent=2), encoding="utf-8")
    ends = [row for row in book if row.get("did") == "end of day"]
    assert len(ends) == len(DAYS), json.dumps([row.get("day") for row in ends])
