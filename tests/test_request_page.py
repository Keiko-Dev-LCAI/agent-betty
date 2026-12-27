"""Normal use stays on the desk. No pacing, and no offline page while the server is up."""

import importlib
import re
import shutil
import socket
import threading
import time
from pathlib import Path

import httpx
import pytest
import uvicorn
from eth_account import Account
from eth_account.messages import encode_defunct
from playwright.sync_api import sync_playwright

VENDOR = "Reed Glass"
PHONE = "(217) 555-0168"
NOTE = "Harbor note stays"
PEOPLE = 10
STAY_SECONDS = 600


class Count:
    def __init__(self, app):
        self.app = app
        self.lock = threading.Lock()
        self.reads = 0
        self.writes = 0

    async def __call__(self, scope, receive, send):
        if scope.get("type") == "http" and str(scope.get("path") or "").startswith("/api/"):
            method = str(scope.get("method") or "GET").upper()
            with self.lock:
                if method in {"GET", "HEAD"}:
                    self.reads += 1
                elif method in {"POST", "PUT", "PATCH", "DELETE"}:
                    self.writes += 1
        await self.app(scope, receive, send)

    def snapshot(self):
        with self.lock:
            return self.reads, self.writes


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
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _serve(app, port: int) -> uvicorn.Server:
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", access_log=False)
    server = uvicorn.Server(config)
    server.install_signal_handlers = lambda: None
    threading.Thread(target=server.run, name="ab-l5", daemon=True).start()
    return server


def _up(url: str) -> bool:
    try:
        return httpx.get(url, timeout=0.4).status_code == 200
    except httpx.HTTPError:
        return False


def _wait_up(url: str):
    for _ in range(80):
        if _up(url):
            return
        time.sleep(0.05)
    raise RuntimeError("down")


def _wait_down(url: str):
    for _ in range(80):
        if not _up(url):
            return
        time.sleep(0.05)
    raise RuntimeError("still up")


def _redact(text: str) -> str:
    cleaned = re.sub(r"0x[a-fA-F0-9]{4,}", "[wallet]", text or "")
    cleaned = re.sub(r"\b\d{6}\b", "[pin]", cleaned)
    cleaned = re.sub(r"railway\.(app|com)", "[host]", cleaned, flags=re.I)
    return " ".join(cleaned.split())[:700]


def _raise_redacted(exc: Exception):
    raise AssertionError(_redact(str(exc))) from None


def _sign_hex(account, payload: str) -> str:
    message = payload
    if payload.startswith("0x"):
        message = bytes.fromhex(payload[2:]).decode("utf-8")
    signed = Account.sign_message(encode_defunct(text=message), account.key)
    hex_sig = signed.signature.hex()
    return hex_sig if hex_sig.startswith("0x") else "0x" + hex_sig


def _launch(play):
    args = ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
    try:
        return play.chromium.launch(channel="chrome", headless=True, args=args)
    except Exception:
        return play.chromium.launch(headless=True, args=args)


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
              const banner = document.getElementById("offline-banner");
              if (banner) return "offline";
              const node = document.querySelector("#app h1");
              const text = node ? node.textContent.trim() : "";
              if (text === "You're offline") return "offline";
              if (document.querySelector("h1.morning-hello")) return "desk";
              if (document.querySelector('[data-action="submit-pin"]')) return "paypin";
              if (document.querySelector('[data-action="terms-tick"]')) return "terms";
              if (document.querySelector('[data-action="vault-sign"]')) return "vault";
              if (document.querySelector('[data-action="save-pins"], [data-action="save-setup-pins"]')) return "pins";
              if (document.querySelector('[data-action="unlock"]')) return "lock";
              if (document.querySelector('[data-action="setup-look"]')) return "wizard";
              if (document.querySelector('a[data-nav="dashboard"]') && !document.querySelector(".gate")) return "desk";
              if (document.querySelector('[data-action="sign-in"]')) return "signin";
              return "other";
            }"""
        )
    except Exception:
        return "moving"


def _leave(page, kind: str, seconds: float) -> str:
    deadline = time.time() + seconds
    while time.time() < deadline:
        now = _screen(page)
        if now == "offline":
            raise AssertionError("offline while the server is up")
        if now != kind and now != "moving":
            return now
        time.sleep(0.2)
    return _screen(page)


def _save_pins(page, person):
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


def _until(page, person) -> str:
    deadline = time.time() + 90
    last = ""
    while time.time() < deadline:
        kind = _screen(page)
        last = kind
        if kind == "offline":
            raise AssertionError("offline while the server is up")
        if kind in {"desk", "morning"}:
            return kind
        if kind == "paypin":
            page.evaluate(
                """(pin) => {
                  const input = document.querySelector('.modal input[name="pin"]');
                  const button = document.querySelector('[data-action="submit-pin"]');
                  if (!input || !button) return;
                  input.value = pin;
                  input.dispatchEvent(new Event("input", { bubbles: true }));
                  button.disabled = false;
                  button.click();
                }""",
                person["pay"],
            )
            _leave(page, "paypin", 30)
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
            _leave(page, "pins", 40)
            continue
        if kind == "lock":
            page.evaluate(
                """(pin) => {
                  const input = document.querySelector('input[name="login_pin"]');
                  const button = document.querySelector('[data-action="unlock"]');
                  if (!input || !button) return;
                  input.value = pin;
                  input.dispatchEvent(new Event("input", { bubbles: true }));
                  button.disabled = false;
                  button.click();
                }""",
                person["login"],
            )
            _leave(page, "lock", 40)
            continue
        if kind == "wizard":
            page.locator('[data-action="setup-look"]').click()
            _leave(page, "wizard", 30)
            continue
        if kind == "signin":
            page.locator('[data-action="sign-in"]').click()
            _leave(page, "signin", 30)
            continue
        time.sleep(0.2)
    raise AssertionError("stuck " + last)


def _open(page, origin, person) -> str:
    page.goto(origin + "/", wait_until="domcontentloaded")
    return _until(page, person)


def _write_counts(lines):
    Path("/tmp/ab-l5-counts.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")  # noqa: S108  this path is the named scratch file for this check


def test_normal_use_stays_on_the_desk(monkeypatch, tmp_path):
    if not shutil.which("google-chrome"):
        pytest.skip("not run: no browser in the test env")
    if not Path("/tmp/ab-venv/lib/python3.14/site-packages/playwright/__init__.py").is_file():  # noqa: S108  this path is the named scratch file for this check
        pytest.importorskip("playwright")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BETTY_MODE", "demo")
    monkeypatch.setenv("BETTY_AI", "mock")
    monkeypatch.setenv("DEMO_PUBLIC", "1")
    monkeypatch.setenv("AB_NO_THREADS", "1")
    monkeypatch.setenv("SESSION_SECRET", __import__("secrets").token_hex(16))
    monkeypatch.setenv("LIGHTCHAIN_API_KEY", "")
    monkeypatch.delenv("OWNER_WALLET", raising=False)
    monkeypatch.delenv("HOSTING_PROXY_NETS", raising=False)
    import server

    app = Count(importlib.reload(server).app)
    port = _port()
    origin = f"http://127.0.0.1:{port}"
    health = origin + "/api/health"
    running = _serve(app, port)
    lines = []
    try:
        _wait_up(health)
        person = _person()
        with sync_playwright() as play:
            browser = _launch(play)
            context = browser.new_context(viewport={"width": 1100, "height": 800}, service_workers="block")
            page = context.new_page()
            _settle(page, person["account"])
            _open(page, origin, person)
            before_reads, _before_writes = app.snapshot()
            for _ in range(10):
                page.reload(wait_until="domcontentloaded")
                _until(page, person)
                if page.locator("#offline-banner").count():
                    raise AssertionError("offline while the server is up")
            after_reads, _after_writes = app.snapshot()
            lines.append(f"reload_reads={after_reads - before_reads}")
            page.evaluate("location.hash = '#/vendor/new'")
            page.locator('[data-action="save-vendor"]').wait_for(timeout=20000)
            form = page.locator("form").filter(has=page.locator('[data-action="save-vendor"]'))
            form.locator('input[name="legal_name"]').fill(VENDOR)
            form.locator('input[name="phone"]').fill(PHONE)
            form.locator('[data-action="save-vendor"]').click()
            page.wait_for_function(
                "() => location.hash.startsWith('#/vendor/') && !location.hash.endsWith('/new')",
                timeout=30000,
            )
            _writes_before = app.snapshot()[1]
            for index in range(10):
                number = f"RG-71{index + 1:02d}"
                page.evaluate("location.hash = '#/bill/new'")
                page.locator('[data-action="save-bill"]').wait_for(timeout=20000)
                bill = page.locator("form").filter(has=page.locator('[data-action="save-bill"]'))
                bill.locator('select[name="vendor_id"]').select_option(label=VENDOR)
                bill.locator('input[name="invoice_number"]').fill(number)
                bill.locator('input[name="invoice_date"]').fill("2026-05-01")
                bill.locator('input[name="date_received"]').fill("2026-05-01")
                bill.locator('input[name="amount"]').fill("11.0" + str(index))
                bill.locator('input[name="due_date"]').fill("2026-05-20")
                bill.locator('[data-action="save-bill"]').click()
                page.wait_for_function(
                    """(number) => (location.hash || "").startsWith("#/bill/") && !(location.hash || "").endsWith("/new") && document.body.innerText.includes(number)""",
                    arg=number,
                    timeout=30000,
                )
            writes_after = app.snapshot()[1]
            lines.append(f"save_writes={writes_after - _writes_before}")
            page.evaluate("location.hash = '#/bills'")
            page.locator("#app table.cards tbody tr").first.wait_for(timeout=20000)
            listed = page.locator("#app table.cards tbody tr").filter(has_text="RG-71").count()
            if listed != 10:
                raise AssertionError(f"saved {listed}")
            page.evaluate("location.hash = '#/bill/new'")
            page.locator('textarea[name="notes"]').wait_for(timeout=20000)
            page.locator('textarea[name="notes"]').fill(NOTE)
            if page.locator('textarea[name="notes"]').input_value() != NOTE:
                raise AssertionError("fill did not stick")
            page.evaluate("() => { window.__kept = 1; }")
            running.should_exit = True
            _wait_down(health)
            page.locator("#offline-banner h1", has_text="You're offline").wait_for(timeout=20000)
            if page.locator('textarea[name="notes"]').input_value() != NOTE:
                raise AssertionError("typed text was cleared")
            if page.evaluate("() => window.__kept") != 1:
                raise AssertionError("the page reloaded")
            running = _serve(app, port)
            _wait_up(health)
            page.wait_for_function("() => !document.getElementById('offline-banner')", timeout=20000)
            if page.locator('textarea[name="notes"]').input_value() != NOTE:
                raise AssertionError("typed text was cleared")
            if page.evaluate("() => window.__kept") != 1:
                raise AssertionError("the page reloaded")
            lines.append("typed_kept=yes")
            browser.close()
        barrier = threading.Barrier(PEOPLE)
        out = [None] * PEOPLE

        def _one(index):
            who = _person()
            try:
                with sync_playwright() as play:
                    browser = _launch(play)
                    page = browser.new_context(
                        viewport={"width": 900, "height": 700},
                        service_workers="block",
                    ).new_page()
                    _settle(page, who["account"])
                    barrier.wait(timeout=120)
                    started = time.monotonic()
                    _open(page, origin, who)
                    seconds = time.monotonic() - started
                    out[index] = {"ok": True, "seconds": seconds, "offline": False}
                    deadline = time.monotonic() + STAY_SECONDS
                    while time.monotonic() < deadline:
                        if _screen(page) == "offline":
                            out[index]["offline"] = True
                            break
                        time.sleep(5)
                    browser.close()
            except Exception as exc:
                out[index] = {"ok": False, "seconds": 0, "offline": True, "error": _redact(str(exc))}

        threads = [threading.Thread(target=_one, args=(index,), name=f"ab-l5-{index}") for index in range(PEOPLE)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        opened = [row for row in out if row and row.get("ok")]
        slowest = max((row["seconds"] for row in opened), default=0)
        offline = any((not row) or row.get("offline") or not row.get("ok") for row in out)
        lines.append(f"people={len(opened)}")
        lines.append(f"minutes={STAY_SECONDS // 60}")
        lines.append(f"open_seconds={slowest:.1f}")
        lines.append("offline_while_up=" + ("yes" if offline else "no"))
        if len(opened) != PEOPLE or offline or slowest > 60:
            detail = " ".join(row.get("error", "") for row in out if row and row.get("error"))
            raise AssertionError(_redact(f"people {len(opened)} seconds {slowest:.1f} {detail}"))
    finally:
        running.should_exit = True
        if lines:
            _write_counts(lines)
