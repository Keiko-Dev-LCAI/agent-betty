"""The duplicate question names the bill already on the list.

Save one invoice, reload, and see that invoice once. Saving it again names
that row's date, amount, and status. Cancel leaves one row. Confirming with
the payment PIN leaves two and writes the activity line. The same number at
another vendor does not ask. An Approver has no confirm button.
"""

import importlib
import re
import shutil
import threading
import time
from pathlib import Path

import httpx
import pytest
import uvicorn
from eth_account import Account
from eth_account.messages import encode_defunct
from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright

from tests.ports import free_port

INVOICE = "CB-8831"
VENDOR = "Cobalt Glass"
OTHER_VENDOR = "Amber Twine"
AMOUNT = "27.40"
DAY = "2026-04-12"
QUESTION = f"Date {DAY}. Amount $27.40. Status Unpaid."
LEAVE = "Save your work. Unsaved changes will be lost."


def _answer_leave(page):
    # A refused bill is still unsaved. Leaving accepts the question.
    def _on_dialog(dialog):
        if dialog.message == LEAVE:
            dialog.accept()
        else:
            dialog.dismiss()

    page.on("dialog", _on_dialog)


def _pin() -> str:
    import secrets

    while True:
        value = f"{secrets.randbelow(900000) + 100000:06d}"
        if len(set(value)) == 1:
            continue
        steps = [int(value[index + 1]) - int(value[index]) for index in range(5)]
        if all(step == 1 for step in steps) or all(step == -1 for step in steps):
            continue
        return value


def _person():
    login = _pin()
    pay = _pin()
    while pay == login:
        pay = _pin()
    return {"account": Account.create(), "login": login, "pay": pay}


def _port() -> int:
    return free_port()


def _serve(app, port: int) -> uvicorn.Server:
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", access_log=False)
    server = uvicorn.Server(config)
    server.install_signal_handlers = lambda: None
    threading.Thread(target=server.run, name=f"ab-dup-{port}", daemon=True).start()
    return server


def _wait_url(url: str):
    last = ""
    for _ in range(80):
        try:
            response = httpx.get(url, timeout=0.4)
            if response.status_code == 200:
                return
            last = str(response.status_code)
        except httpx.HTTPError as exc:
            last = type(exc).__name__
        time.sleep(0.05)
    raise RuntimeError(last or "down")


def _redact(text: str) -> str:
    cleaned = re.sub(r"0x[a-fA-F0-9]{4,}", "[wallet]", text or "")
    cleaned = re.sub(r"\b\d{6}\b", "[pin]", cleaned)
    cleaned = re.sub(r"railway\.(app|com)", "[host]", cleaned, flags=re.I)
    return " ".join(cleaned.split())[:700]


def _snap(page) -> str:
    try:
        text = page.locator("body").inner_text(timeout=2000)
    except Exception as exc:
        return type(exc).__name__
    return _redact(text)


def _raise_redacted(exc: Exception):
    raise AssertionError(_redact(str(exc))) from None


def _sign_hex(account, payload: str) -> str:
    message = payload
    if payload.startswith("0x"):
        message = bytes.fromhex(payload[2:]).decode("utf-8")
    signed = Account.sign_message(encode_defunct(text=message), account.key)
    hex_sig = signed.signature.hex()
    return hex_sig if hex_sig.startswith("0x") else "0x" + hex_sig


def _settle(page, account):
    page.expose_function("bettySign", lambda payload: _sign_hex(account, str(payload)))
    page.add_init_script(
        """
        window.ethereum = {
          async request(args) {
            const method = args && args.method;
            const params = (args && args.params) || [];
            if (method === "eth_requestAccounts" || method === "eth_accounts") return [%r];
            if (method === "eth_chainId") return "0x23f0";
            if (method === "personal_sign") return await window.bettySign(String(params[0] || ""));
            const error = new Error("unsupported");
            error.code = 4001;
            throw error;
          }
        };
        """
        % account.address
    )


def _screen(page) -> str:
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


def _type_pin(page, pin: str, button: str, field: str):
    try:
        page.locator(button).first.wait_for(state="visible", timeout=30000)
        deadline = time.time() + 20
        last = ""
        while time.time() < deadline:
            last = page.evaluate(
                """([pin, buttonSel, pinSel]) => {
                  const input = document.querySelector(pinSel);
                  const node = document.querySelector(buttonSel);
                  if (!input || !node) return "missing";
                  input.value = pin;
                  input.dispatchEvent(new Event("input", { bubbles: true }));
                  node.disabled = false;
                  node.click();
                  return "clicked";
                }""",
                [pin, button, field],
            )
            if last == "clicked":
                return
            page.wait_for_timeout(200)
        raise AssertionError("pin step " + last)
    except AssertionError:
        raise
    except Exception as exc:
        _raise_redacted(exc)


def _save_pins(page, person):
    try:
        page.evaluate(
            """([login, pay]) => {
              const loginInput = document.querySelector('input[name="login_pin"]');
              const payInput = document.querySelector('input[name="pay_pin"]');
              if (loginInput) {
                loginInput.value = login;
                loginInput.dispatchEvent(new Event("input", { bubbles: true }));
              }
              if (payInput) {
                payInput.value = pay;
                payInput.dispatchEvent(new Event("input", { bubbles: true }));
              }
              const button = document.querySelector('[data-action="save-pins"], [data-action="save-setup-pins"]');
              if (button) {
                button.disabled = false;
                button.click();
              }
            }""",
            [person["login"], person["pay"]],
        )
    except Exception as exc:
        _raise_redacted(exc)


def _leave(page, kind: str, seconds: float) -> str:
    deadline = time.time() + seconds
    while time.time() < deadline:
        now = _screen(page)
        if now != kind and now != "moving":
            return now
        time.sleep(0.2)
    return _screen(page)


def _until(page, person, allow_join=False, want="desk", wait_cap=0) -> str:
    deadline = time.time() + 180
    last = ""
    waited = None
    while time.time() < deadline:
        kind = _screen(page)
        last = kind
        if kind != "wait":
            waited = None
        if kind in {"morning", "desk"}:
            return kind
        if kind == "wait" and want == "wait":
            return kind
        if kind == "offline":
            time.sleep(12)
            page.reload(wait_until="domcontentloaded")
            continue
        if kind == "paypin":
            _type_pin(page, person["pay"], '[data-action="submit-pin"]', '.modal input[name="pin"]')
            try:
                page.locator(".modal-back").wait_for(state="hidden", timeout=60000)
            except PlaywrightTimeout:
                if "Too many requests" not in _snap(page):
                    raise AssertionError(_snap(page))
                time.sleep(12)
            continue
        if kind == "join":
            if not allow_join:
                raise AssertionError("join")
            page.locator('[data-action="answer-invite"][data-verb="join"]').click()
            _leave(page, "join", 30)
            continue
        if kind == "terms":
            count = page.locator('[data-action="terms-tick"]').count()
            for index in range(count):
                page.locator(f'[data-action="terms-tick"][data-i="{index}"]').click()
            page.locator('[data-action="terms-continue"]').click()
            _leave(page, "terms", 30)
            continue
        if kind == "vault":
            page.locator('[data-action="vault-sign"]').click()
            _leave(page, "vault", 40)
            continue
        if kind == "pins":
            _save_pins(page, person)
            now = _leave(page, "pins", 90)
            if now == "pins" and "Too many requests" in _snap(page):
                time.sleep(12)
            continue
        if kind == "lock":
            _type_pin(page, person["login"], '[data-action="unlock"]', 'input[name="login_pin"]')
            now = _leave(page, "lock", 90)
            if now == "lock" and "Too many requests" in _snap(page):
                time.sleep(12)
            continue
        if kind == "wizard":
            page.locator('[data-action="setup-look"]').click()
            _leave(page, "wizard", 30)
            continue
        if kind == "profile":
            raise AssertionError("profile")
        if kind == "signin":
            if "Too many requests" in _snap(page):
                time.sleep(12)
                continue
            page.locator('[data-action="sign-in"]').click()
            _leave(page, "signin", 30)
            continue
        if kind == "wait":
            if waited is None:
                waited = time.time()
            if wait_cap and time.time() - waited >= wait_cap:
                return "wait"
            time.sleep(0.4)
            continue
        if kind == "other" and "Too many requests" in _snap(page):
            time.sleep(12)
            continue
        time.sleep(0.3)
    raise AssertionError("stuck " + last + " " + _snap(page))


def _open(page, origin: str, person, allow_join=False, want="desk") -> str:
    page.goto(origin + "/", wait_until="domcontentloaded")
    return _until(page, person, allow_join=allow_join, want=want)


def _reload(page, person, want="desk") -> str:
    page.reload(wait_until="domcontentloaded")
    return _until(page, person, want=want)


def _invoice_count(page, person) -> int:
    for _attempt in range(4):
        if _screen(page) not in {"desk", "morning"}:
            _until(page, person, want="desk", wait_cap=20)
        page.evaluate("location.hash = '#/bills'")
        try:
            page.locator("#app table.cards tbody tr").first.wait_for(state="visible", timeout=20000)
        except PlaywrightTimeout:
            text = _snap(page)
            if "Too many requests" in text or "offline" in text.lower():
                time.sleep(15)
                page.reload(wait_until="domcontentloaded")
                continue
            raise AssertionError(text)
        if "Too many requests" in _snap(page):
            time.sleep(15)
            page.reload(wait_until="domcontentloaded")
            continue
        return page.locator("#app table.cards tbody tr").filter(has_text=INVOICE).count()
    raise AssertionError("bills list did not load")


def _add_vendor(page, name: str, phone: str):
    for _attempt in range(4):
        page.evaluate("location.hash = '#/vendor/new'")
        page.locator('[data-action="save-vendor"]').wait_for(timeout=30000)
        form = page.locator("form").filter(has=page.locator('[data-action="save-vendor"]'))
        form.locator('input[name="legal_name"]').fill(name)
        form.locator('input[name="phone"]').fill(phone)
        form.locator('[data-action="save-vendor"]').click()
        try:
            page.wait_for_function(
                "() => location.hash.startsWith('#/vendor/') && !location.hash.endsWith('/new')",
                timeout=30000,
            )
            return
        except PlaywrightTimeout:
            if "Too many requests" in _snap(page):
                time.sleep(12)
                continue
            raise AssertionError(_snap(page))
    raise AssertionError("vendor was not saved")


def _fill_bill(page, vendor: str):
    page.evaluate("location.hash = '#/bill/new'")
    page.locator('[data-action="save-bill"]').wait_for(timeout=30000)
    form = page.locator("form").filter(has=page.locator('[data-action="save-bill"]'))
    form.locator('select[name="vendor_id"]').select_option(label=vendor)
    form.locator('input[name="invoice_number"]').fill(INVOICE)
    form.locator('input[name="invoice_date"]').fill(DAY)
    form.locator('input[name="date_received"]').fill(DAY)
    form.locator('input[name="amount"]').fill(AMOUNT)
    form.locator('input[name="due_date"]').fill(DAY)
    form.locator('[data-action="save-bill"]').click()


def _wait_saved(page):
    for _attempt in range(3):
        try:
            page.wait_for_function(
                """(number) => {
                  const hash = location.hash || "";
                  if (!hash.startsWith("#/bill/") || hash.endsWith("/new")) return false;
                  return [...document.querySelectorAll("h2")].some((node) => (node.textContent || "").includes(number));
                }""",
                arg=INVOICE,
                timeout=40000,
            )
            return
        except PlaywrightTimeout:
            if "Too many requests" in _snap(page):
                time.sleep(12)
                continue
            if page.locator("h2", has_text="Same invoice").count():
                raise AssertionError("asked before the first bill was on file")
            raise AssertionError(_snap(page))
    raise AssertionError("bill was not saved")


def _wait_question(page) -> str:
    for _attempt in range(3):
        try:
            page.locator("h2", has_text="Same invoice").wait_for(timeout=30000)
            return _redact(page.locator(".modal").inner_text())
        except PlaywrightTimeout:
            if "Too many requests" in _snap(page):
                time.sleep(12)
                continue
            raise AssertionError(_snap(page))
    raise AssertionError("question did not open")


def _bill_outcome(page) -> str:
    return page.evaluate(
        """() => {
          if ([...document.querySelectorAll("h2")].some((node) => (node.textContent || "").trim() === "Same invoice")) return "asked";
          const hash = location.hash || "";
          if (hash.startsWith("#/bill/") && !hash.endsWith("/new")) return "saved";
          const err = document.querySelector(".error");
          if (err && /too many requests/i.test(err.textContent || "")) return "limited";
          return "";
        }"""
    )


def _submit_bill(page, person, vendor: str, already: int) -> str:
    """Save one new bill. Wait out a full read allowance instead of counting a limit as a missing bill."""
    for _attempt in range(4):
        if _screen(page) not in {"desk", "morning"}:
            _until(page, person, want="desk", wait_cap=20)
        _fill_bill(page, vendor)
        try:
            page.wait_for_function(
                """() => {
                  if ([...document.querySelectorAll("h2")].some((node) => (node.textContent || "").trim() === "Same invoice")) return "asked";
                  const hash = location.hash || "";
                  if (hash.startsWith("#/bill/") && !hash.endsWith("/new")) return "saved";
                  const err = document.querySelector(".error");
                  if (err && /too many requests/i.test(err.textContent || "")) return "limited";
                  return "";
                }""",
                timeout=25000,
            )
        except PlaywrightTimeout:
            text = _snap(page)
            if "Too many requests" not in text and "offline" not in text.lower():
                raise AssertionError(text)
        outcome = _bill_outcome(page)
        if outcome in {"saved", "asked"}:
            return outcome
        time.sleep(15)
        _reload(page, person)
        if _invoice_count(page, person) > already:
            return "saved"
    raise AssertionError("bill was not saved")


def test_saved_bill_is_listed_once_before_the_duplicate_question(monkeypatch, tmp_path):
    if not shutil.which("google-chrome"):
        pytest.skip("not run: no browser in the test env")
    if not Path("/tmp/ab-venv/lib/python3.14/site-packages/playwright/__init__.py").is_file():  # noqa: S108  this path is the named scratch file for this check
        pytest.importorskip("playwright")
    owner = _person()
    approver = _person()
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BETTY_MODE", "demo")
    monkeypatch.setenv("BETTY_AI", "mock")
    monkeypatch.setenv("AB_NO_THREADS", "1")
    monkeypatch.setenv("SESSION_SECRET", __import__("secrets").token_hex(16))
    monkeypatch.setenv("LIGHTCHAIN_API_KEY", "")
    monkeypatch.delenv("OWNER_WALLET", raising=False)
    import server

    app = importlib.reload(server).app
    port = _port()
    origin = f"http://127.0.0.1:{port}"
    running = _serve(app, port)
    try:
        _wait_url(origin + "/api/health")
        with sync_playwright() as play:
            try:
                browser = play.chromium.launch(
                    channel="chrome",
                    headless=True,
                    args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
                )
            except Exception:
                browser = play.chromium.launch(
                    headless=True,
                    args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
                )
            try:
                context = browser.new_context(viewport={"width": 1280, "height": 900}, service_workers="block")
                page = context.new_page()
                _answer_leave(page)
                _settle(page, owner["account"])
                _open(page, origin, owner)
                _add_vendor(page, VENDOR, "(217) 555-0194")
                _fill_bill(page, VENDOR)
                _wait_saved(page)
                assert _invoice_count(page, owner) == 1, "the first save was not in the list"
                _reload(page, owner)
                assert _invoice_count(page, owner) == 1, "the first bill was missing after reload"
                _fill_bill(page, VENDOR)
                note = _wait_question(page)
                assert QUESTION in note, note
                page.locator('[data-action="separate-cancel"]').click()
                page.locator("h2", has_text="Same invoice").wait_for(state="hidden", timeout=15000)
                assert _invoice_count(page, owner) == 1, "cancel stored a second bill"
                _fill_bill(page, VENDOR)
                note = _wait_question(page)
                assert QUESTION in note, note
                page.locator('[data-action="separate-confirm"]').click()
                _type_pin(page, owner["pay"], '[data-action="submit-pin"]', '.modal input[name="pin"]')
                _wait_saved(page)
                assert _invoice_count(page, owner) == 2, "the confirmed bill was not listed"
                page.evaluate("location.hash = '#/log'")
                page.locator("#log-action").wait_for(timeout=20000)
                log_text = page.locator("#app").inner_text()
                assert "Separate bill" in log_text, _redact(log_text)
                assert "The owner confirmed this invoice is a separate bill." in log_text
                _add_vendor(page, OTHER_VENDOR, "(217) 555-0195")
                time.sleep(12)
                outcome = _submit_bill(page, owner, OTHER_VENDOR, 2)
                assert outcome == "saved", outcome
                assert _invoice_count(page, owner) == 3
                page.evaluate("location.hash = '#/team'")
                page.locator('input[name="wallet"]').wait_for(timeout=20000)
                form = page.locator("form").filter(has=page.locator('[data-action="invite"]'))
                form.locator('input[name="wallet"]').fill(approver["account"].address)
                form.locator('[data-action="invite"]').click()
                _type_pin(page, owner["pay"], '[data-action="submit-pin"]', '.modal input[name="pin"]')
                page.locator(".modal-back").wait_for(state="hidden", timeout=30000)
                form.locator('input[name="wallet"]').fill("")
                other = browser.new_context(viewport={"width": 1280, "height": 900}, service_workers="block")
                approver_page = other.new_page()
                _answer_leave(approver_page)
                _settle(approver_page, approver["account"])
                _open(approver_page, origin, approver, allow_join=True, want="wait")
                shared = "wait"
                for _attempt in range(4):
                    _reload(page, owner)
                    if approver_page.locator('[data-action="reload-me"]').count():
                        approver_page.locator('[data-action="reload-me"]').click()
                    shared = _until(approver_page, approver, allow_join=True, want="desk", wait_cap=20)
                    if shared in {"desk", "morning"}:
                        break
                assert shared in {"desk", "morning"}, _snap(approver_page)
                time.sleep(12)
                _fill_bill(approver_page, VENDOR)
                try:
                    approver_page.wait_for_function(
                        """() => {
                          if ([...document.querySelectorAll("h2")].some((node) => (node.textContent || "").trim() === "Same invoice")) return "asked";
                          const err = document.querySelector(".error");
                          if (err && /owner only/i.test(err.textContent || "")) return "refused";
                          const hash = location.hash || "";
                          if (hash.startsWith("#/bill/") && !hash.endsWith("/new")) return "saved";
                          return "";
                        }""",
                        timeout=30000,
                    )
                except PlaywrightTimeout:
                    raise AssertionError(_snap(approver_page))
                approver_outcome = approver_page.evaluate(
                    """() => {
                      if ([...document.querySelectorAll("h2")].some((node) => (node.textContent || "").trim() === "Same invoice")) return "asked";
                      const err = document.querySelector(".error");
                      if (err && /owner only/i.test(err.textContent || "")) return "refused";
                      const hash = location.hash || "";
                      if (hash.startsWith("#/bill/") && !hash.endsWith("/new")) return "saved";
                      return "";
                    }"""
                )
                assert approver_outcome in {"asked", "refused"}, approver_outcome
                assert approver_page.locator('[data-action="separate-confirm"]').count() == 0
                if approver_outcome == "asked":
                    approver_note = _redact(approver_page.locator(".modal").inner_text())
                    assert "An Owner must confirm this." in approver_note, approver_note
                    approver_page.locator('[data-action="separate-cancel"]').click()
                    approver_page.locator("h2", has_text="Same invoice").wait_for(state="hidden", timeout=15000)
                assert _invoice_count(approver_page, approver) == 3, "an approver stored another bill"
                other.close()
                context.close()
            finally:
                browser.close()
    finally:
        running.should_exit = True
