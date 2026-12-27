"""Self-hosted morning scenes on a made-up company.

Wallets and PINs are created in memory and are not written down.
Paid and Needs review are not reachable from these forms.
"""

import importlib
import json
import os
import re
import secrets
import shutil
import socket
import threading
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
import pytest
import uvicorn
from eth_account import Account
from eth_account.messages import encode_defunct
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def _shot_root():
    raw = os.environ.get("MORNING_SHOTS", "").strip()
    if not raw:
        return None
    return Path(raw)
DEBUG = Path("/tmp/ab-m6-debug.txt")  # noqa: S108  this path is the named scratch file for this check
RESULT = Path("/tmp/ab-m6-result.json")  # noqa: S108  this path is the named scratch file for this check
NY = ZoneInfo("America/New_York")
COMPANY = "Harbor and Pine Co."

VENDORS = (
    ("Harbor Millwork", "555-0101"),
    ("North Glass", "555-0102"),
    ("Pine Fuel", "555-0103"),
    ("Cedar Paper", "555-0104"),
    ("Maple Linen", "555-0105"),
    ("Quarry Salt", "555-0106"),
    ("River Twine", "555-0107"),
    ("Lantern Electric", "555-0108"),
)

BILLS = (
    (0, "HP-3101", "40.00", "2026-01-02", ""),
    (1, "HP-3102", "22.00", "2026-01-06", ""),
    (2, "HP-3103", "18.00", "2026-01-05", ""),
    (3, "HP-3104", "30.00", "2026-01-07", ""),
    (4, "HP-3105", "15.00", "2026-01-13", ""),
    (5, "HP-3106", "12.00", "2026-01-20", ""),
    (6, "HP-3107", "27.00", "2026-01-21", ""),
    (7, "HP-3108", "33.00", "2026-01-22", ""),
    (0, "HP-3109", "44.00", "2026-01-09", "wait"),
    (1, "HP-3110", "55.00", "2026-01-09", "approve"),
    (2, "HP-3111", "19.00", "2026-01-10", "approve"),
    (3, "HP-3112", "28.00", "2026-01-28", ""),
    (4, "HP-3113", "16.00", "2026-01-29", ""),
    (5, "HP-3114", "21.00", "2026-02-02", ""),
    (6, "HP-3115", "24.00", "2026-02-03", ""),
)

SHIM = """
window.ethereum = {
  async request(args) {
    const method = args && args.method;
    const params = (args && args.params) || [];
    if (method === "eth_requestAccounts" || method === "eth_accounts") return [%s];
    if (method === "eth_chainId") return "0x23f0";
    if (method === "personal_sign") return await window.bettySign(String(params[0] || ""));
    const error = new Error("unsupported");
    error.code = 4001;
    throw error;
  }
};
"""


def _when(month, day, hour, minute=0):
    return datetime(2026, month, day, hour, minute, tzinfo=NY).timestamp()


def _stamp(unix):
    return datetime.fromtimestamp(unix, NY)


def _pin():
    while True:
        value = f"{secrets.randbelow(900000) + 100000:06d}"
        if len(set(value)) == 1:
            continue
        steps = [int(value[i + 1]) - int(value[i]) for i in range(5)]
        if all(step == 1 for step in steps) or all(step == -1 for step in steps):
            continue
        return value


SCENE = {"n": "0"}


def _note(line):
    if line.startswith("scene "):
        SCENE["n"] = line.split()[1]
    elif line == "sunday":
        SCENE["n"] = "0"
    DEBUG.parent.mkdir(parents=True, exist_ok=True)
    with DEBUG.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def _safe(text):
    cleaned = re.sub(r"0x[a-fA-F0-9]{3,}(?:[.…]+[a-fA-F0-9]{2,})?", "[wallet]", text or "")
    cleaned = re.sub(r"railway\.(app|com)", "[host]", cleaned, flags=re.I)
    cleaned = re.sub(r"\b\d{6}\b", "[pin]", cleaned)
    cleaned = re.sub(r":\d{2,5}\b", ":[port]", cleaned)
    return " ".join(cleaned.split())[:700]


def _fail(page, scene, why):
    body = ""
    try:
        body = page.locator("body").inner_text(timeout=2000)
    except Exception:
        body = ""
    _note(f"FAIL scene {scene} {why} :: {_safe(body)}")
    raise AssertionError(f"scene {scene}")


def _body(page):
    # A desk redraw makes inner_text time out even when the words are there.
    last = ""
    for _ in range(4):
        try:
            return page.locator("body").inner_text(timeout=8000)
        except Exception:
            time.sleep(1)
    return last


def _need(page, scene, phrase):
    if phrase not in _body(page):
        _fail(page, scene, "missing " + phrase)


def _forbid(page, scene, phrase):
    if phrase in _body(page):
        _fail(page, scene, "saw " + phrase)


def _sign_hex(account, payload):
    message = payload
    if payload.startswith("0x"):
        message = bytes.fromhex(payload[2:]).decode("utf-8")
    signed = Account.sign_message(encode_defunct(text=message), account.key)
    hex_sig = signed.signature.hex()
    return hex_sig if hex_sig.startswith("0x") else "0x" + hex_sig


def _port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _serve(app, port):
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", access_log=False)
    server = uvicorn.Server(config)
    server.install_signal_handlers = lambda: None
    threading.Thread(target=server.run, name="ab-morning", daemon=True).start()
    return server


def _wait_up(port):
    url = f"http://127.0.0.1:{port}/api/health"
    last = ""
    for _ in range(80):
        try:
            response = httpx.get(url, timeout=0.4)
            if response.status_code == 200:
                return
            last = str(response.status_code)
        except httpx.HTTPError as exc:
            last = type(exc).__name__
        threading.Event().wait(0.05)
    _note("health " + last)
    raise AssertionError("server did not start")


def _screen(page):
    return page.evaluate(
        """() => {
          const node = document.querySelector("h1");
          const text = node ? node.textContent.trim() : "";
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


def _redact(page):
    page.evaluate(
        """() => {
          const re = /0x[a-fA-F0-9]{3,}(?:[.…]+[a-fA-F0-9]{2,})?/g;
          const walk = (node) => {
            if (!node) return;
            if (node.nodeType === 3) {
              node.nodeValue = node.nodeValue.replace(re, "[wallet]").replace(/railway\\.(app|com)/gi, "[host]");
              return;
            }
            if (node.nodeType !== 1) return;
            if (node.getAttribute && node.getAttribute("data-wallet")) node.setAttribute("data-wallet", "");
            [...node.childNodes].forEach(walk);
          };
          walk(document.body);
          document.querySelectorAll("input").forEach((el) => {
            const name = (el.name || "") + (el.id || "");
            if (el.dataset.secret || /pin|wallet/i.test(name)) el.value = "";
          });
        }"""
    )


def _shoot(page, scene, role, label):
    root = _shot_root()
    if root is None:
        return
    kind = _screen(page)
    if kind in {"pins", "paypin", "vault", "profile", "wizard"}:
        _note(f"skip shot {scene} {role} {label}")
        return
    _redact(page)
    root.mkdir(parents=True, exist_ok=True)
    for width, height, tag in ((1821, 885, "1821"), (390, 844, "390")):
        page.set_viewport_size({"width": width, "height": height})
        page.screenshot(path=str(root / f"m6-s{scene}-{role}-{label}-{tag}.png"))
    page.set_viewport_size({"width": 1821, "height": 885})


def _accept_terms(page):
    ticks = page.locator('[data-action="terms-tick"]')
    count = ticks.count()
    if count < 9:
        _fail(page, "terms", "ticks")
    for index in range(count):
        ticks.nth(index).click()
    page.locator('[data-action="terms-continue"]').click()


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


def _unlock(page, person):
    page.evaluate(
        """(pin) => {
          const input = document.querySelector('input[name="login_pin"]');
          input.value = pin;
          input.dispatchEvent(new Event("input", { bubbles: true }));
          const button = document.querySelector('[data-action="unlock"]');
          button.disabled = false;
          button.click();
        }""",
        person["login"],
    )


def _pay(page, person):
    # A busy page can take more than 20 seconds to show the PIN sheet.
    page.locator('[data-action="submit-pin"]').wait_for(timeout=60000)
    page.evaluate(
        """(pin) => {
          const input = document.querySelector('.modal input[name="pin"]');
          input.value = pin;
          input.dispatchEvent(new Event("input", { bubbles: true }));
          const button = document.querySelector('[data-action="submit-pin"]');
          button.disabled = false;
          button.click();
        }""",
        person["pay"],
    )


def _boot(page, person, scene, stay=True, allow_wallet=True, allow_join=False, stop_at=""):
    clicked = False
    last = "other"
    for _ in range(80):
        kind = _screen(page)
        last = kind
        if stop_at and kind == stop_at:
            return kind
        if kind in {"morning", "desk"}:
            return kind
        if kind == "wait":
            return kind
        if kind == "paypin":
            _pay(page, person)
            page.locator(".modal-back").wait_for(state="hidden", timeout=180000)
        elif kind == "join":
            if not allow_join:
                _fail(page, scene, "join")
            page.locator('[data-action="answer-invite"][data-verb="join"]').click()
        elif kind == "terms":
            _accept_terms(page)
            page.locator('[data-action="terms-tick"]').first.wait_for(state="hidden", timeout=20000)
        elif kind == "vault":
            page.locator('[data-action="vault-sign"]').click()
            page.locator('[data-action="vault-sign"]').wait_for(state="hidden", timeout=30000)
        elif kind == "pins":
            title = page.locator("h1").first.inner_text()
            if "New login PIN" in title:
                person["new_device"] = True
            _save_pins(page, person)
            try:
                page.wait_for_function(
                    "() => !document.querySelector('[data-action=\"save-pins\"], [data-action=\"save-setup-pins\"]')",
                    timeout=90000,
                )
            except Exception:
                body = ""
                try:
                    body = page.locator("body").inner_text(timeout=2000)
                except Exception:
                    body = ""
                _fail(page, scene, "pin save")
        elif kind == "lock":
            _unlock(page, person)
            try:
                page.locator('[data-action="unlock"]').wait_for(state="hidden", timeout=60000)
            except Exception:
                body = ""
                try:
                    body = page.locator("body").inner_text(timeout=2000)
                except Exception:
                    body = ""
                _fail(page, scene, "unlock")
        elif kind == "wizard":
            _pace(page)
            page.locator('[data-action="setup-look"]').click()
            try:
                page.locator('[data-action="setup-look"]').wait_for(state="hidden", timeout=30000)
            except Exception:
                _pace(page)
                page.locator('[data-action="setup-look"]').click()
                page.locator('[data-action="setup-look"]').wait_for(state="hidden", timeout=45000)
        elif kind == "profile":
            _fill_profile(page)
            page.locator('[data-action="setup-next"]').click()
            page.locator('[data-action="setup-next"]').wait_for(state="hidden", timeout=30000)
        elif kind == "signin":
            try:
                body = page.locator("body").inner_text(timeout=2000)
            except Exception:
                body = ""
            if "not on the team" in body:
                return "refused"
            if not allow_wallet:
                _fail(page, scene, "asked for the wallet")
            if not clicked:
                box = page.locator("#stay-signed")
                if stay:
                    box.check()
                else:
                    box.uncheck()
                page.locator('[data-action="sign-in"]').click()
                clicked = True
        else:
            try:
                body = page.locator("body").inner_text(timeout=1000)
            except Exception:
                body = ""
            if "Too many requests" in body:
                _fail(page, scene, "too many requests")
            elif "not on the team" in body:
                return "refused"
        page.wait_for_timeout(250)
    _fail(page, scene, "did not finish sign-in " + last)
    return ""


def _fill_profile(page):
    fields = {
        "legal_name": COMPANY,
        "address1": "18 Dock Street",
        "city": "Millford",
        "region": "IL",
        "postal": "00000",
        "phone": "555-0100",
        "email": "desk@harbor-pine.example",
    }
    for name, value in fields.items():
        field = page.locator(f'input[name="{name}"]')
        if field.count():
            field.first.fill(value)


def _save_company(page, scene):
    page.evaluate("location.hash = '#/settings/business'")
    page.locator("#sec-profile input[name='legal_name']").wait_for(state="attached", timeout=20000)
    _fill_profile(page)
    page.locator("#sec-profile input[name='timezone']").fill("America/New_York")
    page.locator('#sec-profile [data-action="save-profile"]').click()
    page.wait_for_timeout(500)
    _raise_error(page, scene)
    saved = page.locator("#sec-profile input[name='timezone']").input_value()
    if saved != "America/New_York":
        _fail(page, scene, "timezone")


def _raise_error(page, scene):
    if page.locator(".error").count():
        text = page.locator(".error").first.inner_text()
        if text.strip():
            _fail(page, scene, "error")


def _bump(page):
    page.evaluate("() => window.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }))")


def _pace(page):
    _bump(page)


def _add_vendor(page, name, phone):
    _pace(page)
    page.evaluate("location.hash = '#/vendor/new'")
    page.locator('[data-action="save-vendor"]').wait_for(timeout=20000)
    form = page.locator("form").filter(has=page.locator('[data-action="save-vendor"]'))
    form.locator('input[name="legal_name"]').fill(name)
    form.locator('input[name="phone"]').fill(phone)
    if form.locator('input[name="legal_name"]').input_value().strip() != name:
        _fail(page, "setup", "vendor name")
    invalid = page.evaluate(
        """() => {
          const button = document.querySelector('[data-action="save-vendor"]');
          const form = button && button.form;
          if (!form) return ["no-form"];
          return [...form.elements].filter((el) => el.willValidate && !el.checkValidity()).map((el) => el.name || el.type);
        }"""
    )
    if invalid:
        _note("vendor invalid " + _safe(" ".join(invalid)))
    form.locator('[data-action="save-vendor"]').click()
    try:
        page.wait_for_function(
            "() => location.hash.startsWith('#/vendor/') && !location.hash.endsWith('/new')",
            timeout=60000,
        )
    except Exception:
        where = ""
        err = ""
        try:
            where = page.evaluate("() => location.hash")
        except Exception:
            where = ""
        try:
            if page.locator(".error").count():
                err = page.locator(".error").first.inner_text()
        except Exception:
            err = ""
        _note("vendor stayed " + _safe(where) + " " + _safe(err))
        _fail(page, "setup", "vendor")
    _bump(page)
    return page.evaluate("() => location.hash.split('/').pop()")


def _add_bill(page, vendor_id, number, amount, due):
    _pace(page)
    page.evaluate("location.hash = '#/bill/new'")
    page.locator('[data-action="save-bill"]').wait_for(timeout=20000)
    page.locator('select[name="vendor_id"]').select_option(vendor_id)
    page.locator('input[name="invoice_number"]').fill(number)
    page.locator('input[name="invoice_date"]').fill("2026-01-04")
    page.locator('input[name="date_received"]').fill("2026-01-04")
    page.locator('input[name="amount"]').fill(amount)
    page.locator('input[name="due_date"]').fill(due)
    page.locator('[data-action="save-bill"]').click()
    try:
        page.wait_for_function(
            "() => location.hash.startsWith('#/bill/') && !location.hash.endsWith('/new')",
            timeout=60000,
        )
    except Exception:
        _note("bill stayed " + _safe(number))
        _fail(page, "setup", "bill")
    _bump(page)
    return page.evaluate("() => location.hash.split('/').pop()")


def _request(page, scene):
    page.locator('[data-action="request-pay"]').click()
    page.get_by_text("Waiting approval").first.wait_for(timeout=20000)
    _raise_error(page, scene)


def _approve(page, person, bill_id, scene):
    page.evaluate("location.hash = '#/approvals'")
    page.locator(f'[data-action="approve"][data-id="{bill_id}"]').click()
    _pay(page, person)
    # An approved bill drops Approve and shows Pay now. A disabled button still counts.
    page.wait_for_function(
        """(id) => {
          const button = document.querySelector(`[data-action="approve"][data-id="${id}"]`);
          const pay = document.querySelector(`a[href="#/bill/${id}"]`);
          if (button && !button.disabled) return false;
          return !!pay || !!(button && button.disabled);
        }""",
        arg=bill_id,
        timeout=30000,
    )
    _raise_error(page, scene)


def _event(page, title, day):
    page.evaluate("location.hash = '#/calendar'")
    page.locator('[data-action="cal-add"]').click()
    page.locator('input[name="title"]').fill(title)
    page.locator('input[name="date"]').fill(day)
    page.locator('select[name="type"]').select_option("appointment")
    page.locator('[data-action="cal-save"]').click()
    page.locator('input[name="title"]').wait_for(state="hidden", timeout=20000)
    _bump(page)


def _offer_pin(page, person):
    try:
        page.locator('[data-action="submit-pin"]').wait_for(timeout=8000)
    except Exception:
        return False
    _pay(page, person)
    page.locator(".modal-back").wait_for(state="hidden", timeout=120000)
    return True


# Unlock is the restored stay session. A sign-in with no saved token is the
# real signed-out page. A sign-in that still has the token is still drawing.
_HOME_READY = """() => {
  if (document.querySelector('[data-action="unlock"]')) return true;
  const signin = document.querySelector('[data-action="sign-in"]');
  if (!signin) return false;
  let token = "";
  try {
    token = localStorage.getItem("ab.stay") === "1"
      ? (localStorage.getItem("ab.token") || "")
      : (sessionStorage.getItem("ab.token") || "");
  } catch (e) {
    token = "";
  }
  return !token;
}"""


def _home(page, origin):
    # A full reload asks for config before the desk draws. Give the read
    # allowance time to refill or the page shows the offline screen.
    _pace(page)
    page.goto(origin + "/", wait_until="domcontentloaded")
    page.wait_for_function(_HOME_READY, timeout=30000)


def _headline(page):
    try:
        return _safe(page.locator("h1").first.inner_text(timeout=2000))
    except Exception:
        return ""


def _log_off(page):
    menu = page.locator('[data-action="toggle-account"]')
    if menu.count():
        menu.first.click()
        page.locator('.account-pop button[data-action="log-off"]', has_text="Log off").click()
    else:
        page.locator('button[data-action="log-off"]', has_text="Log off").click()
    page.locator('[data-action="sign-in"]').wait_for(timeout=20000)


def _show_morning(page):
    page.evaluate(
        """() => {
          if (!location.hash.startsWith("#/briefing")) location.hash = "#/briefing";
        }"""
    )
    page.locator("h1.morning-hello").wait_for(timeout=20000)
    page.locator('[data-morning-ready="1"]').wait_for(timeout=20000)


def _fine(page):
    _show_morning(page)
    return page.locator("h1.morning-hello + p").inner_text()


class Desk:
    def __init__(self, play, person, folder, origin, clock):
        self.play = play
        self.person = person
        self.folder = folder
        self.origin = origin
        self.clock = clock
        self.context = None
        self.page = None

    def open(self):
        self.close()
        self.folder.mkdir(parents=True, exist_ok=True)
        self.context = self.play.chromium.launch_persistent_context(
            str(self.folder),
            channel="chrome",
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
            viewport={"width": 1821, "height": 885},
            timezone_id="America/Los_Angeles",
            locale="en-US",
            service_workers="block",
        )
        self.page = self.context.pages[0]
        self.page.expose_function(
            "bettySign",
            lambda payload: _sign_hex(self.person["account"], str(payload)),
        )
        self.page.add_init_script(SHIM % json.dumps(self.person["account"].address))
        self.context.clock.install(time=self.clock["now"])
        self.context.clock.resume()
        notes = []

        def _hear(kind, text):
            line = _safe(kind + " " + text)
            notes.append(line)
            if kind == "page":
                _note(line)

        self.page.on("pageerror", lambda err: _hear("page", str(err)))
        self.page.on("console", lambda msg: _hear(msg.type, msg.text))
        opened = False
        for _ in range(2):
            self.page.goto(self.origin + "/", wait_until="domcontentloaded")
            try:
                self.page.wait_for_function(_HOME_READY, timeout=30000)
                opened = True
                break
            except Exception:  # noqa: S112  one bad row must not stop the rest
                continue
        if not opened:
            body = ""
            try:
                body = self.page.locator("body").inner_text(timeout=2000)
            except Exception:
                body = ""
            _note("open :: " + _safe(body) + " :: " + _safe(" | ".join(notes[:8])))
            _fail(self.page, SCENE["n"], "open")
        return self.page

    def close(self):
        if self.context is not None:
            self.context.close()
        self.context = None
        self.page = None


def test_morning_scenes(monkeypatch, tmp_path):
    if not shutil.which("google-chrome"):
        pytest.skip("not run: no browser in the test env")
    time_machine = pytest.importorskip("time_machine")
    DEBUG.write_text("", encoding="utf-8")
    results = []
    baseline = __import__("os").environ.get("DATA_DIR", "")
    owner = {"account": Account.create(), "login": _pin(), "pay": _pin()}
    approver = {"account": Account.create(), "login": _pin(), "pay": _pin()}
    while approver["pay"] == approver["login"]:
        approver["pay"] = _pin()
    while owner["pay"] == owner["login"]:
        owner["pay"] = _pin()
    data = tmp_path / "betty-data"
    data.mkdir()
    monkeypatch.setenv("DATA_DIR", str(data))
    monkeypatch.setenv("BETTY_MODE", "self-hosted")
    monkeypatch.setenv("BETTY_AI", "mock")
    monkeypatch.setenv("AB_NO_THREADS", "1")
    monkeypatch.setenv("LIGHTCHAIN_API_KEY", "")
    monkeypatch.setenv("SESSION_SECRET", secrets.token_hex(16))
    monkeypatch.setenv("OWNER_WALLET", owner["account"].address)
    monkeypatch.setenv("DEFAULT_SPENDING_LIMIT_USD", "100")
    import server

    app = importlib.reload(server).app
    port = _port()
    origin = f"http://127.0.0.1:{port}"
    running = _serve(app, port)
    clock = {"now": _when(1, 4, 16)}
    cm = time_machine.travel(_stamp(clock["now"]), tick=True)
    mover = cm.start()
    desks = []

    def go(unix, contexts=(), fire=False):
        clock["now"] = unix
        mover.move_to(_stamp(unix), tick=True)
        for context in contexts:
            if context is None:
                continue
            if fire:
                context.clock.pause_at(unix)
                context.clock.resume()
            else:
                context.clock.set_system_time(unix)

    def record(scene, role, ok, note_line):
        results.append({"scene": scene, "role": role, "ok": ok, "note": note_line})
        _note(f"scene {scene} {role} {'ok' if ok else 'no'} {note_line}")

    try:
        _wait_up(port)
        manifest = json.loads((ROOT / "static" / "manifest.json").read_text(encoding="utf-8"))
        if manifest.get("start_url") != "/":
            raise AssertionError("scene 11")
        with sync_playwright() as play:
            owner_desk = Desk(play, owner, tmp_path / "owner", origin, clock)
            approver_desk = Desk(play, approver, tmp_path / "approver", origin, clock)
            shared = Desk(play, owner, tmp_path / "shared", origin, clock)
            desks.extend([owner_desk, approver_desk, shared])
            _note("sunday")
            page = owner_desk.open()
            _boot(page, owner, "setup", stay=True)
            _save_company(page, "setup")
            vendor_ids = []
            for name, phone in VENDORS:
                vendor_ids.append(_add_vendor(page, name, phone))
            waiting = []
            approved = []
            for index, number, amount, due, action in BILLS:
                bill_id = _add_bill(page, vendor_ids[index], number, amount, due)
                if action == "wait":
                    _request(page, "setup")
                    waiting.append(bill_id)
                elif action == "approve":
                    _request(page, "setup")
                    approved.append((bill_id, number))
            for bill_id, _number in approved:
                _approve(page, owner, bill_id, "setup")
            _event(page, "Dock walk", "2026-01-05")
            _event(page, "Glass check", "2026-01-05")
            page.evaluate("location.hash = '#/team'")
            page.locator('input[name="wallet"]').fill(approver["account"].address)
            page.locator('[data-action="invite"]').click()
            _pay(page, owner)
            page.locator(".modal-back").wait_for(state="hidden", timeout=30000)
            page.locator('input[name="wallet"]').fill("")
            approver_page = approver_desk.open()
            joined = _boot(approver_page, approver, "setup", stay=True, allow_join=True)
            if joined != "wait":
                _fail(approver_page, "setup", "approver did not wait")
            owner_desk.page.reload(wait_until="domcontentloaded")
            shared_kind = "wait"
            for _ in range(3):
                _boot(owner_desk.page, owner, "setup", stay=True)
                offered = _offer_pin(owner_desk.page, owner)
                _note("owner share " + _headline(owner_desk.page) + (" pin" if offered else ""))
                if approver_page.locator('[data-action="reload-me"]').count():
                    approver_page.locator('[data-action="reload-me"]').click()
                shared_kind = _boot(approver_page, approver, "setup", stay=True)
                _note("approver after share " + shared_kind)
                if shared_kind != "wait":
                    break
                owner_desk.page.reload(wait_until="domcontentloaded")
            if shared_kind == "wait":
                _fail(approver_page, "setup", "key was not shared")
            _log_off(approver_page)
            approver_desk.close()
            _log_off(owner_desk.page)
            owner_desk.close()
            record("0", "both", True, "company entered through the forms")

            _note("scene 8")
            shared.person = owner
            shared.open()
            _boot(shared.page, owner, "8", stay=False)
            _show_morning(shared.page)
            _need(shared.page, "8", "Waiting for approval")
            _need(shared.page, "8", "Ready to pay")
            _shoot(shared.page, "08", "owner", "morning")
            _log_off(shared.page)
            shared.close()
            shared.person = approver
            shared.open()
            _boot(shared.page, approver, "8", stay=False)
            _show_morning(shared.page)
            _need(shared.page, "8", "Waiting on you")
            _forbid(shared.page, "8", "Ready to pay")
            _log_off(shared.page)
            shared.close()
            shared.open()
            kind = _boot(shared.page, approver, "8", allow_wallet=True, stop_at="lock")
            if kind != "lock":
                _fail(shared.page, "8", "approver lock")
            _need(shared.page, "8", "Signed in as Approver")
            _shoot(shared.page, "08", "approver", "lock")
            _boot(shared.page, approver, "8", allow_wallet=False)
            _show_morning(shared.page)
            _need(shared.page, "8", "Waiting on you")
            _forbid(shared.page, "8", "Ready to pay")
            _shoot(shared.page, "08", "approver", "morning")
            _log_off(shared.page)
            shared.close()
            shared.person = owner
            shared.open()
            kind = _boot(shared.page, owner, "8", stop_at="lock")
            if kind != "lock":
                _fail(shared.page, "8", "owner lock")
            _need(shared.page, "8", "Signed in as Owner")
            _boot(shared.page, owner, "8", allow_wallet=False)
            _show_morning(shared.page)
            _need(shared.page, "8", "Ready to pay")
            _log_off(shared.page)
            shared.close()
            record("8", "both", True, "each PIN and list")

            def weekday(role, desk, person, scene, month, day, hour, minute, wallet, fire=False):
                go(_when(month, day, hour, minute))
                desk.open()
                if wallet:
                    kind = _boot(desk.page, person, scene, stay=True, stop_at="lock")
                    if kind != "lock":
                        _fail(desk.page, scene, "expected the PIN")
                    _forbid(desk.page, scene, "Set both PINs")
                    _forbid(desk.page, scene, "New login PIN")
                    if scene in {"4", "5", "7"} and role == "owner":
                        _shoot(desk.page, f"{int(scene):02d}", role, "lock")
                    _boot(desk.page, person, scene, allow_wallet=False)
                else:
                    kind = _boot(desk.page, person, scene, allow_wallet=False, stop_at="lock")
                    if kind != "lock":
                        _fail(desk.page, scene, "expected the PIN")
                    if scene == "2" and role == "owner":
                        _shoot(desk.page, "02", role, "lock")
                    _boot(desk.page, person, scene, allow_wallet=False)
                _show_morning(desk.page)
                return _fine(desk.page)

            _note("scene 1")
            go(_when(1, 5, 8))
            owner_desk.open()
            _boot(owner_desk.page, owner, "1", stay=True)
            _show_morning(owner_desk.page)
            fine = _fine(owner_desk.page)
            if "January 5" not in fine:
                _fail(owner_desk.page, "1", "monday date")
            _need(owner_desk.page, "1", f"Good morning, {COMPANY}.")
            _need(owner_desk.page, "1", "Dock walk")
            _need(owner_desk.page, "1", "Glass check")
            _need(owner_desk.page, "1", "Waiting for approval")
            _need(owner_desk.page, "1", "Ready to pay")
            _need(owner_desk.page, "1", "Harbor Millwork")
            owner_desk.page.evaluate("location.hash = '#/alerts'")
            owner_desk.page.get_by_text("is overdue").first.wait_for(timeout=20000)
            alerts = owner_desk.page.locator("body").inner_text()
            if alerts.count("is overdue") != 1:
                _fail(owner_desk.page, "1", "alert count")
            _show_morning(owner_desk.page)
            _shoot(owner_desk.page, "01", "owner", "morning")
            stay_on = owner_desk.page.evaluate("() => localStorage.getItem('ab.stay')")
            if stay_on != "1":
                _fail(owner_desk.page, "1", "stay box")
            _home(owner_desk.page, origin)
            seen = _screen(owner_desk.page)
            if seen != "lock":
                _fail(owner_desk.page, "11", "start " + seen)
            _boot(owner_desk.page, owner, "11", allow_wallet=False)
            owner_desk.close()
            go(_when(1, 5, 8))
            approver_desk.open()
            _boot(approver_desk.page, approver, "1", stay=True)
            _show_morning(approver_desk.page)
            _need(approver_desk.page, "1", "Waiting on you")
            _forbid(approver_desk.page, "1", "Ready to pay")
            _need(approver_desk.page, "1", "January 5")
            _shoot(approver_desk.page, "01", "approver", "morning")
            _home(approver_desk.page, origin)
            seen = _screen(approver_desk.page)
            if seen != "lock":
                _fail(approver_desk.page, "11", "start " + seen)
            approver_desk.close()
            record("1", "both", True, "stay on, morning list")
            record("11", "both", True, "start address opens the app")

            _note("scene 2")
            fine = weekday("owner", owner_desk, owner, "2", 1, 6, 7, 55, wallet=False)
            if "January 6" not in fine:
                _fail(owner_desk.page, "2", "tuesday date")
            _shoot(owner_desk.page, "02", "owner", "morning")
            go(_when(1, 6, 8, 5), [owner_desk.context], fire=True)
            owner_desk.page.locator("h1", has_text="Locked").wait_for(timeout=20000)
            _boot(owner_desk.page, owner, "2", allow_wallet=False)
            _show_morning(owner_desk.page)
            if "January 6" not in _fine(owner_desk.page):
                _fail(owner_desk.page, "2", "still tuesday")
            owner_desk.close()
            fine = weekday("approver", approver_desk, approver, "2", 1, 6, 7, 55, wallet=False)
            if "January 6" not in fine:
                _fail(approver_desk.page, "2", "tuesday date")
            go(_when(1, 6, 8, 5), [approver_desk.context], fire=True)
            approver_desk.page.locator("h1", has_text="Locked").wait_for(timeout=20000)
            _boot(approver_desk.page, approver, "2", allow_wallet=False)
            approver_desk.close()
            record("2", "both", True, "PIN only, still Tuesday after 8:05")

            _note("scene 3")
            for day in (7, 8, 9):
                fine = weekday("owner", owner_desk, owner, "3", 1, day, 8, 0, wallet=False)
                if f"January {day}" not in fine:
                    _fail(owner_desk.page, "3", "date")
                owner_desk.close()
                fine = weekday("approver", approver_desk, approver, "3", 1, day, 8, 0, wallet=False)
                if f"January {day}" not in fine:
                    _fail(approver_desk.page, "3", "date")
                approver_desk.close()
            record("3", "both", True, "Wednesday through Friday, PIN only")

            _note("scene 4")
            go(_when(1, 12, 8, 5))
            owner_desk.open()
            if _screen(owner_desk.page) == "lock":
                _fail(owner_desk.page, "4", "still locked")
            _shoot(owner_desk.page, "04", "owner", "signin")
            fine = weekday("owner", owner_desk, owner, "4", 1, 12, 8, 5, wallet=True)
            if "January 12" not in fine:
                _fail(owner_desk.page, "4", "date")
            owner_desk.close()
            fine = weekday("approver", approver_desk, approver, "4", 1, 12, 8, 5, wallet=True)
            if "January 12" not in fine:
                _fail(approver_desk.page, "4", "date")
            approver_desk.close()
            record("4", "both", True, "one wallet signature, then the PIN")

            _note("scene 5")
            go(_when(1, 12, 9))
            owner_desk.open()
            _boot(owner_desk.page, owner, "5", stay=True)
            _log_off(owner_desk.page)
            box = owner_desk.page.locator("#stay-signed")
            box.uncheck()
            _shoot(owner_desk.page, "05", "owner", "signin")
            owner_desk.page.locator('[data-action="sign-in"]').click()
            owner_desk.page.locator('[data-action="unlock"]').wait_for(timeout=30000)
            _boot(owner_desk.page, owner, "5", allow_wallet=False)
            owner_desk.close()
            go(_when(1, 13, 8))
            owner_desk.open()
            if _screen(owner_desk.page) == "lock":
                _fail(owner_desk.page, "5", "box off stayed")
            _boot(owner_desk.page, owner, "5", stay=False, stop_at="lock")
            _forbid(owner_desk.page, "5", "Set both PINs")
            owner_desk.close()
            go(_when(1, 12, 9))
            approver_desk.open()
            _boot(approver_desk.page, approver, "5", stay=True)
            _log_off(approver_desk.page)
            approver_desk.page.locator("#stay-signed").uncheck()
            approver_desk.page.locator('[data-action="sign-in"]').click()
            approver_desk.page.locator('[data-action="unlock"]').wait_for(timeout=30000)
            _boot(approver_desk.page, approver, "5", allow_wallet=False)
            approver_desk.close()
            go(_when(1, 13, 8))
            approver_desk.open()
            if _screen(approver_desk.page) == "lock":
                _fail(approver_desk.page, "5", "box off stayed")
            _boot(approver_desk.page, approver, "5", stay=False, stop_at="lock")
            _forbid(approver_desk.page, "5", "Set both PINs")
            approver_desk.close()
            record("5", "both", True, "box off does not last overnight")

            _note("scene 6")
            go(_when(1, 13, 8))
            owner_desk.open()
            _boot(owner_desk.page, owner, "6", stay=True)
            _show_morning(owner_desk.page)
            before = _fine(owner_desk.page)
            if "January 13" not in before:
                _fail(owner_desk.page, "6", "before")
            # HP-3105 is due this day. The row now writes "Jan 13, 2026", so the
            # old check for the bare ISO locked the display this change removed.
            _need(owner_desk.page, "6", "Jan 13, 2026")
            _shoot(owner_desk.page, "06", "owner", "before")
            go(_when(1, 14, 8), [owner_desk.context], fire=True)
            owner_desk.page.locator("h1", has_text="Locked").wait_for(timeout=20000)
            _boot(owner_desk.page, owner, "6", allow_wallet=False)
            _show_morning(owner_desk.page)
            after = _fine(owner_desk.page)
            if "January 14" not in after:
                _fail(owner_desk.page, "6", "after")
            _need(owner_desk.page, "6", "Jan 13, 2026")
            _shoot(owner_desk.page, "06", "owner", "after")
            owner_desk.close()
            go(_when(1, 13, 8))
            approver_desk.open()
            _boot(approver_desk.page, approver, "6", stay=True)
            before = _fine(approver_desk.page)
            go(_when(1, 14, 8), [approver_desk.context], fire=True)
            approver_desk.page.locator("h1", has_text="Locked").wait_for(timeout=20000)
            _boot(approver_desk.page, approver, "6", allow_wallet=False)
            after = _fine(approver_desk.page)
            if "January 13" not in before or "January 14" not in after:
                _fail(approver_desk.page, "6", "date")
            approver_desk.close()
            record("6", "both", True, "left open, next morning is the new list")

            _note("scene 7")
            go(_when(1, 14, 17))
            owner_desk.open()
            _boot(owner_desk.page, owner, "7", stay=True)
            _log_off(owner_desk.page)
            owner_desk.close()
            fine = weekday("owner", owner_desk, owner, "7", 1, 15, 8, 0, wallet=True)
            if "January 15" not in fine:
                _fail(owner_desk.page, "7", "date")
            owner_desk.close()
            go(_when(1, 14, 17))
            approver_desk.open()
            _boot(approver_desk.page, approver, "7", stay=True)
            _log_off(approver_desk.page)
            approver_desk.close()
            fine = weekday("approver", approver_desk, approver, "7", 1, 15, 8, 0, wallet=True)
            if "January 15" not in fine:
                _fail(approver_desk.page, "7", "date")
            approver_desk.close()
            record("7", "both", True, "log off, next morning one signature and the same PIN")

            _note("scene 12")
            go(_when(3, 9, 1, 30))
            owner_desk.open()
            _boot(owner_desk.page, owner, "12", stay=True)
            fine = _fine(owner_desk.page)
            if "March 9" not in fine or "March 8" in fine:
                _fail(owner_desk.page, "12", "company date")
            _shoot(owner_desk.page, "12", "owner", "morning")
            owner_desk.close()
            approver_desk.open()
            _boot(approver_desk.page, approver, "12", stay=True)
            fine = _fine(approver_desk.page)
            if "March 9" not in fine or "March 8" in fine:
                _fail(approver_desk.page, "12", "company date")
            approver_desk.close()
            record("12", "both", True, "company date after the clock change")

            _note("scene 9")
            owner["new_device"] = False
            go(_when(3, 9, 2))
            owner_desk.open()
            _boot(owner_desk.page, owner, "9", stay=True)
            owner_desk.page.locator('[data-action="toggle-account"]').click()
            owner_desk.page.locator('.account-pop [data-action="remove-computer"]').click()
            owner_desk.page.locator('.account-pop [data-action="remove-computer"]').wait_for()
            owner_desk.page.get_by_role("button", name="Yes, remove this computer").click()
            owner_desk.page.locator('[data-action="sign-in"]').wait_for(timeout=20000)
            _need(owner_desk.page, "9", "Sign in to your company's desk")
            _forbid(owner_desk.page, "9", COMPANY)
            _shoot(owner_desk.page, "09", "owner", "signin")
            _boot(owner_desk.page, owner, "9", stay=True)
            if not owner.get("new_device"):
                _fail(owner_desk.page, "9", "same computer")
            if owner_desk.page.locator("h1", has_text="New login PIN").count():
                _fail(owner_desk.page, "9", "still on a new PIN")
            owner_desk.close()
            record("9", "owner", True, "remove this computer, next sign-in is a new computer")

            _note("scene 10")
            owner_desk.open()
            _boot(owner_desk.page, owner, "10", stay=True)
            owner_desk.page.evaluate("location.hash = '#/team'")
            approver_row = owner_desk.page.locator("tbody tr").filter(
                has=owner_desk.page.locator("td", has_text=re.compile(r"^approver$", re.I))
            )
            approver_row.locator('[data-action="remove-member"]').click()
            _pay(owner_desk.page, owner)
            owner_desk.page.get_by_text("Removed", exact=True).first.wait_for(timeout=180000)
            owner_desk.close()
            approver_desk.open()
            approver_desk.page.wait_for_function("() => document.querySelector('h1')")
            if _screen(approver_desk.page) == "lock":
                _fail(approver_desk.page, "10", "PIN still offered")
            _need(approver_desk.page, "10", "Sign in again")
            _shoot(approver_desk.page, "10", "approver", "signin")
            approver_desk.page.locator('[data-action="sign-in"]').click()
            approver_desk.page.get_by_role("button", name="Open a new company").wait_for(timeout=20000)
            _shoot(approver_desk.page, "10", "approver", "refused")
            approver_desk.close()
            record("10", "approver", True, "removed member cannot use the PIN or the wallet")
            RESULT.write_text(json.dumps(results), encoding="utf-8")
    except Exception as exc:
        try:
            RESULT.write_text(json.dumps(results), encoding="utf-8")
        except Exception:  # noqa: S110  cleanup must not replace the result
            pass
        if isinstance(exc, AssertionError) and str(exc).startswith("scene "):
            raise
        _note("FAIL scene " + SCENE["n"] + " :: " + _safe(str(exc)))
        raise AssertionError("scene " + SCENE["n"]) from None
    finally:
        for desk in desks:
            try:
                desk.close()
            except Exception:  # noqa: S110  cleanup must not replace the result
                pass
        try:
            running.should_exit = True
        except Exception:  # noqa: S110  cleanup must not replace the result
            pass
        try:
            cm.stop()
        except Exception:  # noqa: S110  cleanup must not replace the result
            pass
        monkeypatch.setenv("DATA_DIR", baseline)
        monkeypatch.delenv("OWNER_WALLET", raising=False)
        importlib.reload(server)
