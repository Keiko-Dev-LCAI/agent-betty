"""Practice can pay the sample bill. A bill a person types is told before Pay now.

A colleague invited before a restart, who joins after it, reaches the desk when
the owner shares access.
"""

import importlib
import json
import re
import time
from pathlib import Path

import httpx
import server
from eth_account import Account

from sample_biller.site import open_page_rows
from tests.aiwait import finish
from tests.bzutil import call_js, js_dir
from tests.test_api import _agree_and_pin, _fresh, _sign_in
from tests.real_life_kit import (
    boot,
    confirm_payment_pin,
    confirm_run_pin,
    fill_pins,
    go,
    menu,
    open_browser,
    pay_to_stamp,
    playwright,
    prepare,
    press,
    sign_in,
    stop,
    unlock,
)
from tests.test_pay_e2e_page import _serve, _wait_url

ROOT = Path(__file__).resolve().parents[1]
SENTENCE = "Practice mode can only pay the sample bill."


def _bill_state(page_id, bill, vendor):
    return {
        "screen": "app",
        "page": "bill",
        "pageId": page_id,
        "today": "2026-12-26",
        "activity": [],
        "config": {
            "mode": "demo",
            "ai_mode": "mock",
            "pay_ready": True,
            "features": [],
            "sample_biller_url": "https://biller.example",
            "sample_open": open_page_rows(),
        },
        "me": {
            "effective_role": "owner",
            "role": "owner",
            "status": "active",
            "spending_limit_cents": 100000,
            "pay_lead_days": 2,
        },
        "docs": {
            "bills": [
                {
                    "id": "b-nd5",
                    "vendor_id": "v-nd",
                    "invoice_number": "ND-1042",
                    "amount_cents": 1200,
                    "status": "Approved, waiting for Betty",
                    "payable": True,
                    "due_date": "2026-12-30",
                    "invoice_date": "2026-12-01",
                    "date_received": "2026-12-02",
                    "category": "Dairy",
                },
                bill,
            ],
            "vendors": [
                {
                    "id": "v-nd",
                    "legal_name": "Northpier Dairy Co-op",
                    "pay_site": "https://biller.example/pay",
                    "website": "",
                    "category": "Dairy",
                },
                vendor,
            ],
            "logins": [],
            "drafts": [],
            "profile": {"legal_name": "Sample Bakery"},
            "policies": [],
            "contacts": [],
        },
        "runs": [],
        "billRunsFor": page_id,
        "payRun": None,
        "holdPay": "",
        "blocked": [],
        "team": [],
        "chromeOnline": False,
    }


def _offer_href(state) -> str:
    rows = state["config"]["sample_open"]
    limit = int(state["me"]["spending_limit_cents"])
    vendors = {row["id"]: row for row in state["docs"]["vendors"]}
    matches = []
    for bill in state["docs"]["bills"]:
        vendor = vendors.get(bill["vendor_id"], {})
        for row in rows:
            if (
                str(row["invoice"]) == str(bill["invoice_number"])
                and str(row["payee"]) == str(vendor.get("legal_name") or "")
                and int(row["cents"]) == int(bill["amount_cents"])
            ):
                matches.append(bill)
                break
    ready = [bill for bill in matches if bill["status"] == "Approved, waiting for Betty"]
    under = next((bill for bill in ready if int(bill["amount_cents"]) <= limit), None)
    picked = under or (ready[0] if ready else (matches[0] if matches else None))
    return f'#/bill/{picked["id"]}' if picked else ""


def test_a_typed_bill_offers_the_sample_before_pay_now(tmp_path):
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    practice = (ROOT / "static/js/practicepay.js").read_text(encoding="utf-8")
    detail = view.split("function billDetail", 1)[1].split("function chromePanel", 1)[0]
    assert "b-nd5" not in detail
    assert "ND-1042" not in detail
    assert "function samplePageInvoice" not in view
    assert SENTENCE in practice
    assert SENTENCE not in view
    for banned in ("b-nd5", "ND-1042", "2FA-100", "samplePageInvoice"):
        assert banned not in practice
    assert detail.index('data-action="pay-now"') < detail.index('capNoteHtml(s, "pay")')
    folder = js_dir(tmp_path)
    hand = {
        "id": "b-hand",
        "vendor_id": "v-hand",
        "invoice_number": "HW-5101",
        "amount_cents": 1800,
        "status": "Approved, waiting for Betty",
        "payable": True,
        "due_date": "2026-12-20",
        "invoice_date": "2026-12-01",
        "date_received": "2026-12-02",
        "category": "Supplies",
    }
    vendor = {
        "id": "v-hand",
        "legal_name": "Corner Hardware",
        "pay_site": "https://biller.example/pay",
        "website": "",
        "category": "Supplies",
    }
    done = call_js(
        folder,
        """
import { renderScreen } from "./view.js";
const sample = JSON.parse(process.env.SAMPLE_STATE);
const typed = JSON.parse(process.env.TYPED_STATE);
process.stdout.write(JSON.stringify({
  sample: renderScreen(sample),
  typed: renderScreen(typed),
}));
""",
        {
            "SAMPLE_STATE": json.dumps(_bill_state("b-nd5", hand, vendor)),
            "TYPED_STATE": json.dumps(_bill_state("b-hand", hand, vendor)),
        },
    )
    assert done.returncode == 0, done.stderr or done.stdout
    body = json.loads(done.stdout)
    assert 'data-action="pay-now"' in body["sample"]
    assert "data-practice-pay" not in body["sample"]
    assert SENTENCE in body["typed"]
    assert 'data-practice-sample' in body["typed"]
    assert f'href="{_offer_href(_bill_state("b-hand", hand, vendor))}"' in body["typed"]
    assert 'data-action="pay-now"' not in body["typed"]


def _awake(page):
    pin = page.locator('input[name="login_pin"]')
    nav = page.locator('a[data-nav="bills"]')
    locked = pin.count() and pin.first.is_visible()
    desk = nav.count() and nav.first.is_visible()
    if locked and not desk:
        unlock(page)


def _sample_pay_site(page, choice) -> str:
    choice["answer"] = "no"
    go(page, "#/vendor/v-dairy")
    press(page, '[data-action="edit-vendor"]')
    box = page.locator('input[name="pay_site"]')
    box.wait_for(state="visible", timeout=10000)
    site = box.input_value().strip()
    if not site:
        site = page.evaluate("() => (window.S && S.config && S.config.sample_biller_url) || ''")
    go(page, "#/vendors")
    choice["answer"] = "no"
    return str(site or "").strip()


def _save_vendor(page, choice, name, pay_site) -> str:
    choice["answer"] = "yes"
    go(page, "#/vendor/new")
    page.locator('input[name="legal_name"]').first.wait_for(state="visible", timeout=10000)
    page.locator('input[name="legal_name"]').first.fill(name)
    page.locator('input[name="pay_site"]').first.fill(pay_site)
    press(page, '[data-action="save-vendor"]')
    page.wait_for_function(
        """(name) => {
          const hash = location.hash || "";
          const text = (document.body && document.body.innerText) || "";
          return text.includes(name) && hash.startsWith("#/vendor/") && !hash.endsWith("/new");
        }""",
        arg=name,
        timeout=20000,
    )
    choice["answer"] = "no"
    return page.evaluate("() => (location.hash || '').split('/')[2].split('?')[0]")


def _rename(page, choice, vendor_id, name):
    choice["answer"] = "no"
    go(page, f"#/vendor/{vendor_id}")
    press(page, '[data-action="edit-vendor"]')
    page.locator('input[name="legal_name"]').first.wait_for(state="visible", timeout=10000)
    page.locator('input[name="legal_name"]').first.fill(name)
    choice["answer"] = "yes"
    press(page, '[data-action="save-vendor"]')
    page.wait_for_function(
        """(name) => {
          const text = (document.body && document.body.innerText) || "";
          return text.includes(name) && !(document.querySelector('input[name="legal_name"]'));
        }""",
        arg=name,
        timeout=20000,
    )
    choice["answer"] = "no"


def _approve_new(page, choice, vendor, invoice) -> str:
    menu(page, "bills")
    go(page, "#/bill/new")
    page.locator('input[name="invoice_number"]').first.wait_for(state="visible", timeout=10000)
    page.locator('select[name="vendor_id"]').select_option(label=vendor)
    page.locator('select[name="login_id"]').select_option(label="Sample site")
    page.locator('input[name="invoice_number"]').fill(invoice)
    page.locator('input[name="amount"]').fill("18.00")
    for field, value in (("invoice_date", "2026-12-01"), ("date_received", "2026-12-02"), ("due_date", "2026-12-20")):
        box = page.locator(f'input[name="{field}"]')
        if box.count():
            box.fill(value)
    choice["answer"] = "yes"
    press(page, '[data-action="save-bill"]')
    page.wait_for_function(
        """(invoice) => {
          const hash = location.hash || "";
          const text = (document.body && document.body.innerText) || "";
          return text.includes(invoice) && hash.startsWith("#/bill/") && !hash.endsWith("/new");
        }""",
        arg=invoice,
        timeout=20000,
    )
    choice["answer"] = "no"
    bill_id = page.evaluate("() => (location.hash || '').split('/')[2].split('?')[0]")
    press(page, f'[data-action="request-pay"][data-id="{bill_id}"]')
    page.wait_for_function(
        """(invoice) => {
          const text = (document.body && document.body.innerText) || "";
          return text.includes(invoice) && text.includes("Waiting approval");
        }""",
        arg=invoice,
        timeout=20000,
    )
    go(page, "#/approvals")
    press(page, f'[data-action="approve"][data-id="{bill_id}"]:not([disabled])')
    confirm_payment_pin(page)
    go(page, f"#/bill/{bill_id}")
    page.wait_for_function(
        """(invoice) => {
          const text = (document.body && document.body.innerText) || "";
          return text.includes(invoice) && text.includes("Approved, waiting for Betty");
        }""",
        arg=invoice,
        timeout=20000,
    )
    return bill_id


def _short(text) -> str:
    return re.sub(r"0x[0-9a-fA-F]{4,}", "wallet", " ".join(str(text or "").split()))[:180]


def _sample_bill(page, href) -> str:
    here = page.evaluate("() => location.hash || ''")
    assert here == href, _short(here)
    deadline = time.time() + 20
    while time.time() < deadline:
        if page.locator('.invoice-card [data-action="pay-now"]').count() >= 1:
            break
        page.wait_for_timeout(400)
    else:
        card = page.locator(".invoice-card")
        shown = _short(card.first.inner_text()) if card.count() else ""
        raise AssertionError(shown or "pay now did not appear")
    assert page.locator(".invoice-card [data-practice-pay]").count() == 0
    heading = " ".join(page.locator(".invoice-card h2").first.inner_text().split())
    for row in open_page_rows():
        payee = str(row["payee"])
        invoice = str(row["invoice"])
        if payee in heading and invoice in heading:
            return invoice
    raise AssertionError(_short(heading))


def _told(page, bill_id):
    note = page.locator("[data-practice-pay]")
    note.first.wait_for(state="visible", timeout=15000)
    text = " ".join(note.first.inner_text().split())
    assert SENTENCE in text, text
    assert page.locator(f'[data-action="pay-now"][data-id="{bill_id}"]').count() == 0
    main = _short(page.locator(".main").inner_text())
    assert "Waking Betty up" not in main
    assert "Starting the browser" not in main
    link = page.locator("[data-practice-sample]")
    assert link.count() >= 1
    href = link.first.get_attribute("href") or ""
    assert href.startswith("#/bill/") and not href.endswith("/" + bill_id)
    back = page.evaluate("() => location.hash || ''")
    link.first.click()
    page.wait_for_function(
        """(want) => (location.hash || "") === want""",
        arg=href,
        timeout=10000,
    )
    _sample_bill(page, href)
    go(page, back)


def test_typed_edited_and_autopay_are_told_before_pay(monkeypatch, tmp_path):
    servers, origin = boot(monkeypatch, tmp_path)
    choice = {"answer": "no"}
    try:
        with playwright() as play:
            browser, _context, page = open_browser(play, choice=choice)
            try:
                prepare(page)
                sign_in(page, origin)
                go(page, "#/bill/b-nd5")
                page.locator('[data-action="pay-now"]').first.wait_for(state="visible", timeout=20000)
                assert page.locator("[data-practice-pay]").count() == 0
                pay_to_stamp(page)
                _awake(page)
                site = _sample_pay_site(page, choice)
                assert site, "the sample vendor showed no pay site"
                name = "Corner Hardware"
                _save_vendor(page, choice, name, site)
                bill_id = _approve_new(page, choice, name, "HW-5101")
                _told(page, bill_id)
                made = "Mill Supply"
                edited = "Mill Supply Shop"
                vendor_id = _save_vendor(page, choice, made, site)
                _rename(page, choice, vendor_id, edited)
                bill_id = _approve_new(page, choice, edited, "MS-5201")
                _told(page, bill_id)
                fuel = "Lane Fuel"
                vendor_id = _save_vendor(page, choice, fuel, site)
                go(page, f"#/vendor/{vendor_id}")
                fuel_note = page.locator("[data-practice-pay]")
                fuel_note.first.wait_for(state="visible", timeout=15000)
                assert SENTENCE in " ".join(fuel_note.first.inner_text().split())
                assert page.locator(f'[data-action="autopay-setup"][data-id="{vendor_id}"]').count() == 0
                fuel_text = _short(page.locator(".main").inner_text())
                assert "Biller autopay: on" not in fuel_text
                assert "Waking Betty up" not in fuel_text
                assert "Starting the browser" not in fuel_text
                bill_id = _approve_new(page, choice, fuel, "LF-5301")
                _told(page, bill_id)
                link = page.locator("[data-practice-sample]").first
                href = link.get_attribute("href") or ""
                link.click()
                page.wait_for_function(
                    """(href) => (location.hash || "") === href""",
                    arg=href,
                    timeout=10000,
                )
                _sample_bill(page, href)
            finally:
                browser.close()
    finally:
        stop(servers)


def _restart_desk(servers, origin):
    servers[2].should_exit = True
    deadline = time.time() + 15
    while time.time() < deadline:
        try:
            httpx.get(origin + "/api/health", timeout=0.3)
        except httpx.HTTPError:
            break
        time.sleep(0.1)
    else:
        raise AssertionError("the desk did not stop")
    time.sleep(0.4)
    import server

    app = importlib.reload(server).app
    port = int(origin.rsplit(":", 1)[-1])
    last = "down"
    for _try in range(20):
        try:
            servers[2] = _serve(app, port)
            _wait_url(origin + "/api/health")
            return
        except Exception as exc:
            last = type(exc).__name__
            time.sleep(0.3)
    raise AssertionError("the desk did not come back " + last)


def _kind(page) -> str:
    try:
        return page.evaluate(
            """() => {
              const node = document.querySelector("h1");
              const text = node ? node.textContent.trim() : "";
              if (text === "You're offline") return "offline";
              if (document.querySelector('[data-action="submit-pin"]')) return "paypin";
              if (document.querySelector('[data-action="answer-invite"]')) return "join";
              if (document.querySelector('[data-action="terms-tick"]')) return "terms";
              if (document.querySelector('[data-action="vault-sign"]')) return "vault";
              if (document.querySelector('[data-action="save-pins"], [data-action="save-setup-pins"]')) return "pins";
              if (document.querySelector('[data-action="unlock"]')) return "lock";
              if (document.querySelector('[data-action="setup-look"]')) return "wizard";
              if (document.querySelector('[data-action="setup-next"]')) return "profile";
              if (text.startsWith("Waiting for the Owner")) return "wait";
              if (document.querySelector("h1.morning-hello")) return "morning";
              if (document.querySelector('a[data-nav="dashboard"]') && !document.querySelector(".gate")) return "desk";
              if (document.querySelector('[data-action="sign-in"]')) return "signin";
              return "other";
            }"""
        )
    except Exception:
        return "moving"


def _walk(page, goal, seconds=90) -> str:
    deadline = time.time() + seconds
    continued = False
    last = ""
    while time.time() < deadline:
        kind = _kind(page)
        last = kind
        if kind in {"desk", "morning"}:
            return kind
        if kind == "wait" and goal == "wait":
            return kind
        if kind == "offline":
            page.reload(wait_until="domcontentloaded")
        elif kind == "join":
            page.locator('[data-action="answer-invite"][data-verb="join"]').click()
        elif kind == "terms":
            count = page.locator('[data-action="terms-tick"]').count()
            for index in range(count):
                page.locator(f'[data-action="terms-tick"][data-i="{index}"]').click()
            page.locator('[data-action="terms-continue"]').click()
        elif kind == "vault":
            page.locator('[data-action="vault-sign"]').click()
        elif kind == "pins":
            fill_pins(page)
            page.locator('[data-action="save-pins"], [data-action="save-setup-pins"]').first.click()
        elif kind == "lock":
            unlock(page)
        elif kind == "wizard":
            page.locator('[data-action="setup-look"]').click()
        elif kind == "profile":
            heading = page.locator("h1", has_text="You're an Approver")
            if heading.count() and heading.first.is_visible() and not continued:
                page.locator('[data-action="setup-next"]').click()
                continued = True
        elif kind == "signin":
            page.locator('[data-action="sign-in"]').click()
        elif kind == "paypin":
            confirm_payment_pin(page)
        elif kind == "wait":
            page.wait_for_timeout(400)
            continue
        skip = page.locator('[data-action="tour-skip"]')
        if skip.count() and skip.first.is_visible():
            skip.first.click()
        page.wait_for_timeout(400)
    raise AssertionError("stuck " + last)


def _owner_shares(page):
    deadline = time.time() + 45
    while time.time() < deadline:
        title = page.locator("h2", has_text="Share access with the new approver.")
        if title.count() and title.first.is_visible():
            confirm_payment_pin(page)
            title.first.wait_for(state="hidden", timeout=30000)
            return
        button = page.locator('[data-action="share-now"]')
        if button.count() and button.first.is_visible():
            button.first.click()
            page.wait_for_timeout(400)
            continue
        page.wait_for_timeout(400)
    raise AssertionError("the owner was not asked to share access")


def test_colleague_joins_after_restart_and_reaches_the_desk(monkeypatch, tmp_path):
    servers, origin = boot(monkeypatch, tmp_path)
    colleague = Account.create()
    try:
        with playwright() as play:
            browser, _context, page = open_browser(play, choice={"answer": "no"})
            try:
                prepare(page)
                sign_in(page, origin)
                go(page, "#/team")
                form = page.locator("form").filter(has=page.locator('[data-action="invite"]'))
                form.locator('input[name="wallet"]').wait_for(timeout=20000)
                form.locator('input[name="wallet"]').fill(colleague.address)
                form.locator('[data-action="invite"]').click()
                confirm_payment_pin(page)
                page.locator(".modal-back").wait_for(state="hidden", timeout=20000)
                page.wait_for_function(
                    """(addr) => {
                      const want = String(addr || "").toLowerCase();
                      return [...document.querySelectorAll("[data-wallet]")].some((node) => {
                        return String(node.getAttribute("data-wallet") || "").toLowerCase() === want;
                      });
                    }""",
                    arg=colleague.address,
                    timeout=20000,
                )
                _restart_desk(servers, origin)
                page.reload(wait_until="domcontentloaded")
                back = time.time() + 45
                while time.time() < back:
                    _awake(page)
                    nav = page.locator('a[data-nav="bills"]')
                    if nav.count() and nav.first.is_visible():
                        break
                    kind = _kind(page)
                    if kind == "signin":
                        page.locator('[data-action="sign-in"]').click()
                    elif kind == "lock":
                        unlock(page)
                    page.wait_for_timeout(400)
                else:
                    raise AssertionError("the owner did not get back to the desk " + _kind(page))
                other = browser.new_context(viewport={"width": 1366, "height": 768})
                joined = other.new_page()
                joined.on(
                    "dialog",
                    lambda dialog: dialog.accept() if dialog.type == "beforeunload" else dialog.dismiss(),
                )
                try:
                    prepare(joined, colleague)
                    joined.goto(origin + "/", wait_until="domcontentloaded")
                    assert _walk(joined, "wait") == "wait"
                    _owner_shares(page)
                    landed = _walk(joined, "desk", seconds=60)
                    assert landed in {"desk", "morning"}
                    assert joined.locator("h1", has_text="Waiting for the Owner").count() == 0
                finally:
                    other.close()
            finally:
                browser.close()
    finally:
        stop(servers)


def _between(text, start, end):
    return text[text.index(start):text.index(end)]


def _next_fn(text, start):
    marks = []
    for token in ("\nasync function ", "\nfunction "):
        at = text.find(token, start + 1)
        if at >= 0:
            marks.append(at)
    return min(marks)


def test_one_sentence_guards_every_door():
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    calendar = (ROOT / "static/js/calendar.js").read_text(encoding="utf-8")
    server = (ROOT / "server.py").read_text(encoding="utf-8")
    number = (ROOT / "build.txt").read_text(encoding="utf-8").strip()
    assert f'from "./practicepay.js?v={number}"' in app
    assert f'from "./practicepay.js?v={number}"' in view
    assert f'from "./practicepay.js?v={number}"' in calendar
    assert "open_page_rows()" in server
    assert SENTENCE not in app
    assert SENTENCE not in calendar
    check = _between(app, "async function checkPayment", "async function resolveHold")
    assert check.index("practiceCanFinish") < check.index('"/api/runs/check"')
    assert check.index("practicePayText") < check.index("askPin(")
    pay = _between(app, "async function startPay", "async function payNow")
    assert pay.index("practiceSentenceDue") < pay.index("prepareLogin")
    begin = _between(app, "async function beginAutopay", "async function autopaySetup")
    assert begin.index("practiceVendorBlocked") < begin.index("askPin(")
    assert begin.index("practiceVendorBlocked") < begin.index('"/api/autopay/setup"')
    auto = _between(app, "async function autopayCheck", "async function autopayConfirm")
    assert auto.index("if (!split.bills.length) continue;") < auto.index('"/api/autopay/check"')
    assert "S.practiceHeld = named;" in auto
    assert "askedPracticeBill" not in app
    assert "pay now|please pay|pay the" not in app
    ask_at = app.index("async function sendAsk")
    ask = app[ask_at:_next_fn(app, ask_at)]
    assert "practicePayText" not in ask
    assert "practiceOnAskPay" not in ask
    assert '"/api/ask"' in ask
    stored = _between(app, "function storeAskAnswer", "async function sendAsk")
    assert "practiceOnAskPay(S, text, saved && saved.bills_used)" in stored
    assert "practicePay:" not in stored


REFUSAL = "Chat can't pay bills. Open the bill and use Pay now."
ORDINARY_PAY = (
    ("When do I have to pay the Harborline bill?", "The Harborline bill is due on Friday."),
    ("Did we pay the rent invoice?", "The rent invoice is still open."),
    ("How often do we pay Harborline?", "Harborline is paid once a month."),
    ("Who has to pay the rent invoice?", "The owner pays the rent invoice."),
    ("Which week do we pay Harborline?", "Harborline is paid in the third week."),
)
WISH_PAY = (
    ("Pay the Harborline bill now", "HL-220"),
    ("Please pay the rent invoice", ""),
)


def _ask_line(bill_id, invoice, vendor, cents):
    return "\t".join([
        "bill", bill_id, invoice, vendor, "Supplies",
        "Unpaid", "Unpaid", "1", "0",
        "2026-12-20", "2026-12-01", "", str(cents),
    ])


def test_pay_words_keep_the_answer_and_a_wish_is_refused(monkeypatch, tmp_path):
    """Ordinary questions that say pay reach Ask. A wish is the chat refusal, and the practice sentence is added only when that result names a bill practice cannot finish."""
    ledger = "\n".join([
        _ask_line("b-harbor", "HL-220", "Harborline", 2500),
        _ask_line("b-rent", "RN-18", "Rent", 6400),
        _ask_line("b-nd5", "ND-1042", "Northpier Dairy Co-op", 1200),
    ])
    answers = dict(ORDINARY_PAY)
    records = dict(WISH_PAY)
    calls = []

    class Stub:
        def chat(self, job, messages, max_tokens=256, require_json=True):
            assert job == "chat"
            question = messages[1]["content"].split("Question: ", 1)[1]
            calls.append(question)
            if question in records:
                body = {"kind": "refuse", "action": "pay", "record": records[question], "answer": ""}
            else:
                body = {"kind": "question", "answer": answers[question]}
            return {"content": json.dumps(body), "job_id": "job-" + str(len(calls)), "cost_milli": 0}

    live = _fresh(monkeypatch, tmp_path, key="test-key")
    _person, headers = _sign_in(live)
    _agree_and_pin(live, headers)
    monkeypatch.setattr(server, "_client", lambda *args, **kwargs: Stub())
    seen = []
    for question, _answer in ORDINARY_PAY + WISH_PAY:
        got = finish(live, live.post("/api/ask", headers=headers, json={
            "mode": "data",
            "question": question,
            "excerpts": "",
            "ledger": ledger,
            "today": "2026-12-27",
            "tz": "UTC",
        }), headers)
        assert got.status_code == 200, got.text
        body = got.json()
        assert SENTENCE not in body["text"]
        assert not str(body["text"]).startswith("Practice AI")
        seen.append(body)
    assert calls == [question for question, _answer in ORDINARY_PAY + WISH_PAY]
    for body, (question, answer) in zip(seen, ORDINARY_PAY):
        assert body["text"] == answer, question
        assert body["bills_used"] == []
    harbor, rent = seen[5], seen[6]
    assert harbor["text"] == REFUSAL
    assert harbor["bills_used"] == ["b-harbor"]
    assert rent["text"] == REFUSAL
    assert rent["bills_used"] == []
    hand = {
        "id": "b-harbor",
        "vendor_id": "v-harbor",
        "invoice_number": "HL-220",
        "amount_cents": 2500,
        "status": "Approved, waiting for Betty",
        "payable": True,
        "due_date": "2026-12-20",
        "invoice_date": "2026-12-01",
        "date_received": "2026-12-02",
        "category": "Supplies",
    }
    vendor = {
        "id": "v-harbor",
        "legal_name": "Harborline",
        "pay_site": "https://biller.example/pay",
        "website": "",
        "category": "Supplies",
    }
    state = _bill_state("b-harbor", hand, vendor)
    state["docs"]["bills"].append({
        "id": "b-rent",
        "vendor_id": "v-rent",
        "invoice_number": "RN-18",
        "amount_cents": 6400,
        "status": "Approved, waiting for Betty",
        "payable": True,
        "due_date": "2026-12-20",
        "invoice_date": "2026-12-01",
        "date_received": "2026-12-02",
        "category": "Supplies",
    })
    state["docs"]["vendors"].append({
        "id": "v-rent",
        "legal_name": "Rent",
        "pay_site": "https://biller.example/pay",
        "website": "",
        "category": "Supplies",
    })
    cases = []
    for body, (question, answer) in zip(seen, ORDINARY_PAY):
        cases.append({"question": question, "text": body["text"], "used": ["b-harbor"], "sentence": False, "expect": answer})
    cases.append({"question": WISH_PAY[0][0], "text": harbor["text"], "used": harbor["bills_used"], "sentence": True, "expect": REFUSAL + " " + SENTENCE})
    cases.append({"question": WISH_PAY[1][0], "text": rent["text"], "used": rent["bills_used"], "sentence": False, "expect": REFUSAL})
    cases.append({"question": "Pay the sample bill now", "text": REFUSAL, "used": ["b-nd5"], "sentence": False, "expect": REFUSAL})
    cases.append({"question": "Pay both bills now", "text": REFUSAL, "used": ["b-harbor", "b-rent"], "sentence": False, "expect": REFUSAL})
    folder = js_dir(tmp_path)
    done = call_js(
        folder,
        """
import { practiceOnAskPay } from "./practicepay.js";
import { renderScreen } from "./view.js";
const state = JSON.parse(process.env.STATE);
const cases = JSON.parse(process.env.CASES);
const out = cases.map((row) => {
  const text = practiceOnAskPay(state, row.text, row.used);
  const asked = practiceOnAskPay(state, row.question, row.used);
  const html = renderScreen(Object.assign({}, state, {
    page: "bills",
    askOpen: true,
    askHistory: [{ role: "betty", text, links: [] }],
  }));
  const at = html.indexOf('class="ask-log"');
  const log = html.slice(at, html.indexOf("</aside>", at));
  return { text, asked, log };
});
process.stdout.write(JSON.stringify(out));
""",
        {"STATE": json.dumps(state), "CASES": json.dumps(cases)},
    )
    assert done.returncode == 0, done.stderr or done.stdout
    painted = json.loads(done.stdout)
    assert len(painted) == len(cases)
    for row, case in zip(painted, cases):
        assert row["asked"] == case["question"]
        assert row["text"] == case["expect"]
        shown = row["log"].replace("&#39;", "'")
        assert case["expect"] in shown
        assert (SENTENCE in shown) is case["sentence"]
        if case["text"] == REFUSAL:
            assert REFUSAL in shown


def _hand_vendor():
    hand = {
        "id": "b-hand",
        "vendor_id": "v-hand",
        "invoice_number": "HW-5101",
        "amount_cents": 1800,
        "status": "Approved, waiting for Betty",
        "payable": True,
        "due_date": "2026-12-20",
        "invoice_date": "2026-12-01",
        "date_received": "2026-12-02",
        "category": "Supplies",
    }
    vendor = {
        "id": "v-hand",
        "legal_name": "Corner Hardware",
        "pay_site": "https://biller.example/pay",
        "website": "",
        "category": "Supplies",
    }
    return hand, vendor


def test_every_door_reads_the_open_rows(tmp_path):
    hand, vendor = _hand_vendor()
    base = _bill_state("b-hand", hand, vendor)
    drift = _bill_state("b-nd5", hand, vendor)
    sample_invoice = next(row["invoice_number"] for row in drift["docs"]["bills"] if row["id"] == drift["pageId"])
    drift["config"]["sample_open"] = [
        row for row in drift["config"]["sample_open"] if row["invoice"] != sample_invoice
    ]
    folder = js_dir(tmp_path)
    done = call_js(
        folder,
        """
import { renderScreen } from "./view.js";
import { buildBriefing } from "./briefing.js";
const base = JSON.parse(process.env.BASE_STATE);
const drift = JSON.parse(process.env.DRIFT_STATE);
function copy() { return JSON.parse(JSON.stringify(base)); }
function paint(state) { return renderScreen(state); }
const pages = {};
const morning = copy();
morning.page = "briefing";
morning.today = "2026-12-20";
morning.briefing = buildBriefing({
  role: "owner",
  today: "2026-12-20",
  vendors: morning.docs.vendors,
  bills: morning.docs.bills,
  payLead: 2,
  zone: "UTC",
  runsReady: true,
  calendarReady: true,
});
pages.morning = paint(morning);
const approvals = copy();
approvals.page = "approvals";
pages.approvals = paint(approvals);
const bills = copy();
bills.page = "bills";
pages.bills = paint(bills);
const helpers = copy();
helpers.page = "helpers";
pages.helpers = paint(helpers);
const calendar = copy();
calendar.page = "calendar";
calendar.today = "2026-12-20";
calendar.calDay = "2026-12-20";
calendar.calCursor = "2026-12-20";
calendar.calView = "day";
calendar.docs.events = [];
calendar.docs.calendar_links = [];
pages.calendar = paint(calendar);
const vendorPage = copy();
vendorPage.page = "vendor";
vendorPage.pageId = "v-hand";
pages.vendor = paint(vendorPage);
const sheet = copy();
sheet.page = "sheet";
sheet.sheet = {
  tab: "bills", hidden: [], sort: [], view: "all",
  filters: { vendors: [], status: "", dueFrom: "", dueTo: "", paidFrom: "", paidTo: "", q: "" },
};
sheet.sheetRows = sheet.docs.bills.map((row) => Object.assign({}, row));
sheet.sheetTotals = { count: 2, amount: 0, paid: 0, unpaid: 0 };
pages.sheet = paint(sheet);
const held = copy();
held.page = "bill";
held.pageId = "b-hand";
held.runs = [{ id: "run-held", bill_id: "b-hand", status: "interrupted", submitted: 1, last_message: "Needs a look" }];
pages.held = paint(held);
const sampleHeld = copy();
sampleHeld.page = "bill";
sampleHeld.pageId = "b-nd5";
sampleHeld.runs = [{ id: "run-sample", bill_id: "b-nd5", status: "interrupted", submitted: 1, last_message: "Needs a look" }];
pages.sampleHeld = paint(sampleHeld);
const ask = copy();
ask.askOpen = true;
ask.askHistory = [{ role: "betty", text: "held", practicePay: "b-hand", links: [] }];
pages.ask = paint(ask);
pages.drift = paint(drift);
process.stdout.write(JSON.stringify(pages));
""",
        {
            "BASE_STATE": json.dumps(base),
            "DRIFT_STATE": json.dumps(drift),
        },
    )
    assert done.returncode == 0, done.stderr or done.stdout
    pages = json.loads(done.stdout)
    for name in ("morning", "approvals", "bills", "helpers", "calendar", "vendor", "sheet", "held", "ask"):
        assert SENTENCE in pages[name], name
        assert 'data-practice-bill="b-hand"' in pages[name], name
    assert SENTENCE in pages["drift"]
    assert 'data-action="pay-now"' not in pages["drift"]
    assert 'href="#/bill/b-hand">Pay now</a>' not in pages["approvals"]
    assert 'data-action="check-payment"' not in pages["held"]
    assert 'data-action="check-payment"' in pages["sampleHeld"]
    assert 'data-action="autopay-setup"' not in pages["vendor"]


def _note_posts(page, bag):
    def _catch(request):
        if request.method != "POST":
            return
        url = request.url
        if "/api/runs" not in url and "/api/autopay/" not in url and "/api/ask" not in url:
            return
        try:
            body = request.post_data or ""
        except Exception:
            body = ""
        bag.append({"url": url, "body": body})

    page.on("request", _catch)


def _sentence_names(page, invoice):
    page.wait_for_function(
        """(invoice) => {
          const nodes = [...document.querySelectorAll("[data-practice-pay]")];
          return nodes.some((node) => {
            const text = node.innerText || "";
            return text.includes(invoice) && text.includes("Practice mode can only pay the sample bill.");
          });
        }""",
        arg=invoice,
        timeout=15000,
    )


def _paid_open_invoice(page) -> str:
    invoices = [str(row["invoice"]) for row in open_page_rows()]
    return str(page.evaluate(
        """(invoices) => {
          for (const tr of document.querySelectorAll("table.cards tbody tr")) {
            const text = tr.innerText || "";
            const paid = text.includes("PAID IN FULL") || /(^|\\s)Paid(\\s|$)/.test(text);
            if (!paid) continue;
            const hit = invoices.find((invoice) => text.includes(invoice));
            if (hit) return hit;
          }
          return "";
        }""",
        invoices,
    ) or "")


def _turn_sample_autopay(page, vendor_id="v-dairy"):
    """Turn biller autopay on for the sample vendor. The kit's wait is too short while the browser wakes."""
    menu(page, "bills")
    press(page, 'a[href="#/vendors"]')
    press(page, f'a[href="#/vendor/{vendor_id}"]')
    press(page, f'[data-action="autopay-setup"][data-id="{vendor_id}"]')
    confirm_payment_pin(page)
    confirmed = False
    turned = False
    for _step in range(100):
        text = page.locator(".main").inner_text()
        if "Biller autopay: on" in text or ("Biller autopay is on" in text and "Biller autopay: off" not in text):
            turned = True
            break
        button = page.locator('[data-action="autopay-confirm"]')
        if not confirmed and button.count() and button.first.is_visible():
            confirm_run_pin(
                page,
                '[data-action="autopay-confirm"]',
                'form[data-window="autopay"] input[name="pin"]',
            )
            confirmed = True
            continue
        page.wait_for_timeout(2000)
    if not turned:
        panel = page.locator(".autopay-panel")
        shown = _short(panel.first.inner_text()) if panel.count() else _short(page.locator(".main").inner_text())
        raise AssertionError("autopay did not turn on: " + shown)
    go(page, f"#/vendor/{vendor_id}")
    page.wait_for_function(
        """() => ((document.querySelector(".main") || document.body).innerText || "").includes("Biller autopay: on")""",
        timeout=20000,
    )


def _wait_sample_paid(page) -> str:
    confirmed = False
    go(page, "#/bills")
    for _step in range(150):
        paid = _paid_open_invoice(page)
        if paid:
            return paid
        button = page.locator('[data-action="autopay-confirm"]')
        if not confirmed and button.count() and button.first.is_visible():
            confirm_run_pin(
                page,
                '[data-action="autopay-confirm"]',
                'form[data-window="autopay"] input[name="pin"]',
            )
            confirmed = True
            continue
        page.wait_for_timeout(2000)
    raise AssertionError("the sample bill was not paid: " + _short(page.locator(".main").inner_text()))


def test_other_doors_name_the_typed_bill(monkeypatch, tmp_path):
    servers, origin = boot(monkeypatch, tmp_path)
    choice = {"answer": "no"}
    invoice = "HW-6101"
    bag = []
    try:
        with playwright() as play:
            browser, _context, page = open_browser(play, choice=choice)
            try:
                prepare(page)
                sign_in(page, origin)
                _note_posts(page, bag)
                site = _sample_pay_site(page, choice)
                assert site, "the sample vendor showed no pay site"
                name = "Corner Hardware"
                vendor_id = _save_vendor(page, choice, name, site)
                bill_id = _approve_new(page, choice, name, invoice)
                for href in ("#/briefing", "#/approvals", "#/bills", "#/helpers"):
                    go(page, href)
                    _sentence_names(page, invoice)
                    assert page.locator(f'[data-action="pay-now"][data-id="{bill_id}"]').count() == 0
                go(page, "#/calendar")
                page.locator('[data-action="cal-day"][data-date="2026-12-20"]').click()
                page.wait_for_function(
                    """(invoice) => {
                      const list = document.querySelector(".cal-daylist");
                      const text = (list && list.innerText) || "";
                      return text.includes(invoice) && text.includes("Practice mode can only pay the sample bill.");
                    }""",
                    arg=invoice,
                    timeout=15000,
                )
                before = len(bag)
                press(page, '[data-action="ask-open"]')
                page.locator('aside.ask-panel input[name="question"]').fill(f"please pay {invoice}")
                press(page, 'aside.ask-panel [data-action="ask-send"]')
                page.wait_for_function(
                    """() => {
                      const panel = document.querySelector("aside.ask-panel");
                      const text = (panel && panel.innerText) || "";
                      return text.includes("Practice AI.") && !text.includes("Practice mode can only pay the sample bill.");
                    }""",
                    timeout=15000,
                )
                posts = [row for row in bag[before:] if "/api/ask" in row["url"]]
                assert posts, "ask did not post"
                body = json.loads(posts[0]["body"] or "{}")
                assert invoice in str(body.get("question") or "")
                press(page, '[data-action="ask-open"]')
                page.locator("aside.ask-panel").wait_for(state="hidden", timeout=10000)
                go(page, f"#/vendor/{vendor_id}")
                _sentence_names(page, invoice)
                assert page.locator(f'[data-action="autopay-setup"][data-id="{vendor_id}"]').count() == 0
                _turn_sample_autopay(page)
                _awake(page)
                go(page, "#/briefing")
                press(page, '[data-action="autopay-check"]')
                paid = _wait_sample_paid(page)
                checks = [row for row in bag if row["url"].rstrip("/").endswith("/api/autopay/check")]
                assert checks, "autopay check did not post"
                payload = json.loads(checks[0]["body"] or "{}")
                posted = [str(item.get("invoice_number") or "") for item in (payload.get("bills") or [])]
                assert invoice not in posted
                assert paid in posted
                go(page, f"#/bill/{bill_id}")
                page.wait_for_function(
                    """(invoice) => {
                      const text = (document.querySelector(".invoice-card") || document.body).innerText || "";
                      return text.includes(invoice) && !text.includes("PAID IN FULL");
                    }""",
                    arg=invoice,
                    timeout=15000,
                )
                assert not [row for row in bag if "/api/runs" in row["url"] and invoice in row["body"]]
                _sentence_names(page, invoice)
            finally:
                browser.close()
    finally:
        stop(servers)
