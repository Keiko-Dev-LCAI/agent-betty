"""Chrome mode: pairing, the login stays off the server, and a late stop is not paid."""

import importlib
import json
import threading
import time
from pathlib import Path

import pytest
from eth_account import Account
from eth_account.messages import encode_defunct
from fastapi.testclient import TestClient

import payrun
from tests.termseal import digest as bill_digest
from tests.test_api import _accept, terms_payload
from betty_browser.drivers import tiny_png
from db import DB
from tests.test_s5 import mark_finished_db
from extension_hub import Hub
from payrun import Control, PayError, _CONTROLS, _LOCK, _PUBLIC, _SECRETS, _act, _check, _drive, _finish_from_page
from practice_ai import PracticeAI

ROOT = Path(__file__).resolve().parents[1]
SENTINEL = "sentinel-login-should-stay-on-the-device"


def _promise(site="https://pay.example.test/bills/ND-1042"):
    from tests.termseal import digest

    return payrun.promise_text(payrun.seal_terms(1200, digest("Northpier Dairy Co-op", "ND-1042", site)))


def _fresh(monkeypatch, tmp_path, mode="self-hosted"):
    for name in (
        "SAMPLE_BILLER_HOST", "DEMO_CLOSED", "BROWSER_URL", "BROWSER_TOKEN", "BETTY_AI",
        "DEMO_ENDS_ON", "SAMPLE_BILLER_RESET_TOKEN", "SAMPLE_BILLER_ORIGIN",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BETTY_MODE", mode)
    monkeypatch.setenv("AB_NO_THREADS", "1")
    monkeypatch.setenv("SESSION_SECRET", "test-session-secret")
    monkeypatch.setenv("LIGHTCHAIN_API_KEY", "")
    monkeypatch.setenv("OWNER_WALLET", Account.from_key("0x" + "11" * 32).address)
    import server
    return TestClient(importlib.reload(server).app)


def _sign_in(client, key=None):
    account = Account.from_key(key or ("0x" + "11" * 32))
    nonce = client.post("/api/auth/nonce", json={"wallet": account.address})
    assert nonce.status_code == 200, nonce.text
    message = nonce.json()["message"]
    signed = Account.sign_message(encode_defunct(text=message), account.key)
    verified = client.post("/api/auth/verify", json={
        "wallet": account.address,
        "message": message,
        "signature": signed.signature.hex(),
        "device_id": "device-ext",
    })
    assert verified.status_code == 200, verified.text
    return account, {"Authorization": "Bearer " + verified.json()["token"]}


def _agree_and_pin(client, headers, pin="482913"):
    agreed = client.post("/api/terms", headers=headers, json=terms_payload())
    assert agreed.status_code == 200, agreed.text
    set_pin = client.post("/api/pin", headers=headers, json={"pin": pin})
    assert set_pin.status_code == 200, set_pin.text


def test_extension_token_is_scoped_and_revocable(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    approver = Account.from_key("0x" + "22" * 32)
    invited = client.post("/api/members/invite", headers=headers, json={
        "wallet": approver.address, "payment_pin": "482913",
    })
    assert invited.status_code == 200, invited.text
    _accept(client, "0x" + "22" * 32, invited.json()["business_id"])
    _person, approver_headers = _sign_in(client, "0x" + "22" * 32)
    agreed = client.post("/api/terms", headers=approver_headers, json=terms_payload())
    assert agreed.status_code == 200, agreed.text
    denied = client.post("/api/extension/pair", headers=approver_headers, json={"pin": "482913"})
    assert denied.status_code == 403

    paired = client.post("/api/extension/pair", headers=headers, json={"pin": "482913"})
    assert paired.status_code == 200, paired.text
    body = paired.json()
    assert len(body["device_id"]) == 16
    assert body["token"]
    listed = client.get("/api/extension/browsers", headers=headers)
    assert listed.status_code == 200
    dumped = json.dumps(listed.json())
    assert body["token"] not in dumped
    assert body["device_id"] in dumped

    hub = client.app.state.box.hub
    command = hub.push(body["device_id"], "outline", {})
    nxt = client.get("/api/extension/next", headers={"Authorization": "Bearer " + body["token"]})
    assert nxt.status_code == 200
    assert nxt.json()["id"] == command
    assert nxt.json()["op"] == "outline"

    other = hub.push("deadbeefdeadbeef", "goto", {"url": "https://evil.test"})
    stolen = client.post("/api/extension/reply", headers={"Authorization": "Bearer " + body["token"]}, json={
        "id": other, "ok": True,
    })
    assert stolen.status_code == 404

    client.app.state.box.db.conn.execute(
        "UPDATE extension_devices SET expires=? WHERE id=?",
        (time.time() - 10, body["device_id"]),
    )
    client.app.state.box.db.conn.commit()
    expired = client.get("/api/extension/next", headers={"Authorization": "Bearer " + body["token"]})
    assert expired.status_code == 401

    again = client.post("/api/extension/pair", headers=headers, json={"pin": "482913"})
    fresh = again.json()
    run_id = client.app.state.box.db.create_run(
        client.app.state.box.db.businesses()[0]["id"], "b-stop", _owner.address, 4, False,
    )
    stopped = client.post(
        "/api/extension/stop",
        headers={"Authorization": "Bearer " + fresh["token"]},
        json={"run_id": run_id, "reason": "banner"},
    )
    assert stopped.status_code == 200, stopped.text
    assert stopped.json()["status"] == "failed"
    assert "Nothing was paid" in stopped.json()["last_message"]
    revoked = client.post("/api/extension/revoke", headers=headers, json={"device_id": fresh["device_id"], "pin": "482913"})
    assert revoked.status_code == 200
    gone = client.get("/api/extension/next", headers={"Authorization": "Bearer " + fresh["token"]})
    assert gone.status_code == 401
    hidden = json.dumps(client.get("/api/extension/browsers", headers=headers).json())
    assert fresh["token"] not in hidden


def test_hub_isolates_devices():
    hub = Hub()
    hub.push("a" * 16, "outline", {})
    assert hub.poll("b" * 16, timeout=0) is None
    found = hub.poll("a" * 16, timeout=0)
    assert found["op"] == "outline"


def test_chrome_check_keeps_the_login_and_a_dead_browser(tmp_path):
    database = DB(tmp_path / "betty.db")
    business_id = database.create_business("self-hosted", 100000, "{}", {"pay": "mistral-small:24b"})
    wallet = "0x" + "ab" * 20
    database.add_member(business_id, wallet, "owner", "active", "")
    device_id, _token, _expires = database.pair_extension(business_id, wallet)
    hub = Hub()
    hub.poll(device_id, timeout=0)
    spec = {
        "business_id": business_id,
        "wallet": wallet,
        "role": "owner",
        "mode": "demo",
        "login_kind": "vendor",
        "bank_pay_allowed": False,
        "bill_status": "Approved, waiting for Betty",
        "amount_cents": 1200,
        "limit_cents": 100000,
        "two_approval_cents": -1,
        "vendor_site": "https://pay.example.test/bills/ND-1042",
        "sample_host": "pay.example.test",
        "bill_id": "b-nd5",
        "invoice_number": "ND-1042",
        "payee": "Northpier Dairy Co-op",
        "terms_digest": bill_digest("Northpier Dairy Co-op", "ND-1042", "https://pay.example.test/bills/ND-1042"),
        "username": "",
        "password": "",
        "browser_mode": "chrome",
        "device_id": device_id,
        "extension_hub": hub,
        "browser_url": "",
        "browser_token": "",
    }
    database.append_activity(business_id, wallet, "bill_approve", "b-nd5", "", "", "1", _promise())
    _check(database, spec)

    leaked = dict(spec)
    leaked["password"] = SENTINEL
    with pytest.raises(PayError) as password_error:
        _check(database, leaked)
    assert password_error.value.status == 400
    assert "on this computer" in password_error.value.message

    foreign = dict(spec)
    foreign["vendor_site"] = "https://evil.test/pay"
    with pytest.raises(PayError) as host_error:
        _check(database, foreign)
    assert host_error.value.status == 403

    dead = dict(spec)
    dead["device_id"] = "c" * 16
    dead["day"] = "2026-12-17"
    dead["demo_pay_cap"] = 3
    dead["max_runs"] = 1
    with pytest.raises(PayError) as waiting:
        payrun.launch(database, dead)
    assert waiting.value.status == 409
    assert "Waiting for your Chrome" in waiting.value.message
    counted = database._one("SELECT n FROM demo_pay_runs WHERE wallet=?", (wallet.lower(),))
    assert counted is None


def test_type_secret_does_not_forward_the_password():
    control = Control()
    control.session_id = "sid"
    control.outline = {
        "fields": [{"ref": "id:pw", "type": "password", "name": "password", "label": "Password", "value": ""}],
    }
    seen = []

    class Recorder:
        def act(self, sid, action, ref, text):
            seen.append((action, ref, text))

    spec = {"browser_mode": "chrome", "intent": "pay"}
    _act(Recorder(), control, spec, "type", "id:pw", SENTINEL)
    assert seen == [("type_secret", "id:pw", "password")]
    assert SENTINEL not in json.dumps(seen)


def test_prompt_uses_an_outline_ref():
    sent = payrun._messages(
        {"invoice_number": "HK-4419", "payee": "Hearth Kiln", "amount_cents": 2640},
        {"title": "Review", "buttons": [{"ref": "id:confirm", "text": "Confirm"}]},
    )
    system = sent[0]["content"]
    assert "this outline" in system
    assert "id:pay" not in system


def test_review_shot_uses_the_run_tab(tmp_path):
    import subprocess
    from tests.bzutil import node

    folder = tmp_path / "ext"
    folder.mkdir()
    for name in ("background.js", "page.js", "guard.js"):
        (folder / name).write_text((ROOT / "extension" / name).read_text(encoding="utf-8"), encoding="utf-8")
    background = folder / "background.js"
    background.write_text(
        background.read_text(encoding="utf-8") + "\nexport { handle };\nexport function openedFacts() {\n"
        "  return run ? { paymentMethod: run.paymentMethod || \"\", siteChecks: run.siteChecks || [], bettyChecks: run.bettyChecks || [] } : null;\n"
        "}\n",
        encoding="utf-8",
    )
    (folder / "install-chrome.mjs").write_text(
        """
export const shots = [];
globalThis.chrome = {
  storage: {
    session: { get: async () => ({}), set: async () => {}, remove: async () => {} },
    local: { get: async () => ({}), set: async () => {} },
  },
  runtime: {
    onMessage: { addListener() {}, removeListener() {} },
    onConnectExternal: { addListener() {} },
    onMessageExternal: { addListener() {} },
    onInstalled: { addListener() {} },
    getURL: (path) => "chrome-extension://local/" + path,
  },
  sidePanel: { setPanelBehavior: () => ({ catch() {} }) },
  tabs: {
    create: async () => ({ id: 3, windowId: 7 }),
    group: async () => { throw new Error("no groups"); },
    update: async () => ({ id: 3, windowId: 7 }),
    get: async () => ({ id: 3, windowId: 7, url: "about:blank", status: "complete" }),
    remove: () => ({ catch() {} }),
    captureVisibleTab: async (windowId) => { shots.push(windowId); return "data:image/png;base64,aGk="; },
  },
  tabGroups: { update: async () => {} },
  scripting: { executeScript: async () => [{ result: "" }] },
  permissions: { contains: async () => true },
};
""",
        encoding="utf-8",
    )
    script = r"""
import "./install-chrome.mjs";
import { shots } from "./install-chrome.mjs";
import { handle, openedFacts } from "./background.js";
const future = Math.floor(Date.now() / 1000) + 120;
await handle({
  id: "c-open", op: "open", run_id: "run-kiln", expires_at: future,
  payload: {
    decision: { kind: "allowed" }, host: "hearth.example", payee: "Hearth Kiln",
    payment_method: "card saved on site", site_checks: ["delivery-note"], betty_checks: ["terms-box"],
  },
});
const facts = openedFacts();
if (!facts || facts.paymentMethod !== "card saved on site" || facts.siteChecks[0] !== "delivery-note" || facts.bettyChecks[0] !== "terms-box") {
  throw new Error("facts " + JSON.stringify(facts));
}
await handle({
  id: "c-shot", op: "shot", run_id: "run-kiln", expires_at: future,
  payload: { decision: { kind: "allowed" } },
});
await handle({
  id: "c-stop", op: "shot", run_id: "run-kiln", expires_at: future,
  payload: { decision: { kind: "stop", rule: "amount" } },
});
if (shots.length !== 1 || shots[0] !== 7) throw new Error("shot " + JSON.stringify(shots));
console.log("ok");
process.exit(0);
"""
    ran = subprocess.run([node(), "--input-type=module", "--eval", script], cwd=folder, capture_output=True, text=True, check=False)  # noqa: S603  argument list is written here; the shell is not used
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"


def test_manifest_keeps_per_site_permissions(tmp_path):
    import base64
    from chrome_browser import ChromeBrowser
    from tests.bzutil import screen_html

    text = (ROOT / "extension" / "manifest.json").read_text(encoding="utf-8")
    data = json.loads(text)
    assert "activeTab" not in data["permissions"]
    assert "<all_urls>" not in text
    assert data["host_permissions"] == ["https://agentbetty.win/*"]
    assert "https://*/*" not in data["host_permissions"]
    assert data["optional_host_permissions"] == ["https://*/*"]
    assert "http://*/*" not in text

    class Hub:
        def __init__(self):
            self.timeout = None

        def online(self, device_id):
            return True

        def push(self, device_id, op, payload, run_id="", ttl=120.0):
            return "cmd-kiln"

        def wait_result(self, command_id, timeout):
            self.timeout = timeout
            return {"ok": True, "png": base64.b64encode(b"\x89PNG\r\n\x1a\n").decode()}

    hub = Hub()
    ChromeBrowser(hub, "device-kiln", {}, "run-kiln").screenshot("sid")
    assert hub.timeout == 5
    card = screen_html(tmp_path, {
        "screen": "app",
        "page": "bill",
        "pageId": "b-kiln",
        "today": "2026-12-20",
        "activity": [],
        "runs": [],
        "docs": {
            "bills": [{
                "id": "b-kiln",
                "invoice_number": "HK-4419",
                "amount_cents": 2640,
                "status": "Approved, waiting for Betty",
                "due_date": "2026-12-28",
                "vendor_id": "v-kiln",
                "payable": True,
            }],
            "vendors": [{"id": "v-kiln", "legal_name": "Hearth Kiln", "pay_site": "https://hearth.example"}],
            "logins": [],
        },
        "me": {"effective_role": "owner", "role": "owner", "spending_limit_cents": 100000},
        "config": {"mode": "self-hosted", "ai_mode": "live"},
        "payRun": {
            "id": "run-kiln",
            "bill_id": "b-kiln",
            "status": "confirm",
            "browser_mode": "chrome",
            "steps": [],
            "review": {
                "invoice_number": "HK-4419",
                "amount_cents": 2640,
                "page_amount_cents": 2640,
                "page_payee": "Hearth Kiln",
                "payee": "Hearth Kiln",
                "host": "hearth.example",
            },
        },
    })
    html = card["html"]
    assert "No screenshot in Chrome mode. Check the Chrome tab before you confirm." in html
    assert "The page says" in html
    assert "Payee Hearth Kiln" in html
    assert "Amount $26.40" in html
    assert "Your bill says" in html
    assert "Invoice HK-4419" in html
    assert "Site hearth.example" in html
    assert 'name="pin"' in html
    assert html.index("Payee Hearth Kiln") < html.index('name="pin"')
    assert html.index("Amount $26.40") < html.index('name="pin"')


def test_a_closed_ask_ends_the_pay_without_a_chrome_box(tmp_path):
    import subprocess
    from tests.bzutil import node

    background = (ROOT / "extension" / "background.js").read_text(encoding="utf-8")
    ask = (ROOT / "extension" / "ask.js").read_text(encoding="utf-8")
    page = (ROOT / "extension" / "ask.html").read_text(encoding="utf-8")
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    assert background.count("chrome.permissions.request") == 0
    assert ask.count("chrome.permissions.request") == 1
    assert 'origins: [origin + "/*"]' in ask
    assert "https://*/*" not in ask
    assert "let asked = false" in ask
    pump = background.split("async function pump()", 1)[1].split("function askPage", 1)[0]
    assert "ensureHost" not in pump
    assert "permissions.request" not in pump
    assert "tabs.onRemoved" in background
    assert "Nothing was paid. This bill was not changed." in background
    assert "Chrome will show its own box" in page
    assert "nothing is paid" in page
    assert "Allow this desk" in view
    assert '"ask-desk": guard(askDesk)' in app
    folder = tmp_path / "ask-close"
    folder.mkdir()
    for name in ("background.js", "page.js", "guard.js"):
        (folder / name).write_text((ROOT / "extension" / name).read_text(encoding="utf-8"), encoding="utf-8")
    (folder / "background.js").write_text(
        (folder / "background.js").read_text(encoding="utf-8") + "\nexport { handle };\n",
        encoding="utf-8",
    )
    (folder / "install-chrome.mjs").write_text(
        """
export const created = [];
export const replies = [];
const removed = [];
globalThis.fetch = async (url, opts) => {
  replies.push(String((opts && opts.body) || ""));
  return { status: 200, json: async () => ({ wait: true }) };
};
globalThis.chrome = {
  storage: {
    session: { get: async () => ({}), set: async () => {}, remove: async () => {} },
    local: {
      get: async () => ({ token: "tok", origin: "https://agentbetty.win", device_id: "abcdabcdabcdabcd" }),
      set: async () => {},
      remove: async () => {},
    },
  },
  runtime: {
    onMessage: { addListener() {}, removeListener() {} },
    onConnectExternal: { addListener() {} },
    onMessageExternal: { addListener() {} },
    onInstalled: { addListener() {} },
    getURL: (path) => "chrome-extension://local/" + path,
  },
  sidePanel: { setPanelBehavior: () => ({ catch() {} }) },
  tabs: {
    create: async (opts) => {
      created.push(String((opts && opts.url) || ""));
      return { id: created.length, windowId: 7 };
    },
    group: async () => { throw new Error("no groups"); },
    update: async () => ({ id: 1, windowId: 7, url: "about:blank", status: "complete" }),
    get: async () => ({ id: 1, windowId: 7, url: "about:blank", status: "complete" }),
    remove: () => ({ catch() {} }),
    onRemoved: {
      addListener(fn) { removed.push(fn); },
      removeListener(fn) {
        const at = removed.indexOf(fn);
        if (at >= 0) removed.splice(at, 1);
      },
    },
    captureVisibleTab: async () => "data:image/png;base64,aGk=",
  },
  tabGroups: { update: async () => {} },
  scripting: { executeScript: async () => [{ result: "" }] },
  permissions: { contains: async () => false },
};
export function closeAsk() {
  removed.slice().forEach((fn) => fn(2));
}
""",
        encoding="utf-8",
    )
    script = r"""
import "./install-chrome.mjs";
import { created, replies, closeAsk } from "./install-chrome.mjs";
import { handle } from "./background.js";
const future = Math.floor(Date.now() / 1000) + 180;
await handle({
  id: "c-open", op: "open", run_id: "run-kiln", expires_at: future,
  payload: { decision: { kind: "allowed" }, host: "vendor.example", payee: "Vendor" },
});
const pending = handle({
  id: "c-go", op: "goto", run_id: "run-kiln", expires_at: future,
  payload: { decision: { kind: "pass" }, url: "https://vendor.example/pay" },
});
await new Promise((resolve) => setTimeout(resolve, 30));
closeAsk();
await pending;
const ask = created.filter((url) => url.includes("ask.html"));
if (ask.length !== 1) throw new Error("ask " + JSON.stringify(created));
if (!ask[0].includes("vendor.example")) throw new Error("host " + ask[0]);
if (!ask[0].includes("why=pay")) throw new Error("why " + ask[0]);
if (ask[0].includes("https%3A%2F%2F*")) throw new Error("wide " + ask[0]);
if (!replies.some((body) => body.includes("Nothing was paid. This bill was not changed."))) {
  throw new Error("reply " + JSON.stringify(replies));
}
console.log("ok");
process.exit(0);
"""
    ran = subprocess.run([node(), "--input-type=module", "--eval", script], cwd=folder, capture_output=True, text=True, check=False)  # noqa: S603  argument list is written here; the shell is not used
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"


def test_extension_obeys_the_server_decision(tmp_path):
    import subprocess
    from tests.bzutil import node

    folder = tmp_path / "guard"
    folder.mkdir()
    (folder / "guard.js").write_text((ROOT / "extension" / "guard.js").read_text(encoding="utf-8"), encoding="utf-8")
    script = r"""
import { commandStale, hostLocked } from "./guard.js";
const future = Math.floor(Date.now() / 1000) + 120;
const run = { runId: "run-kiln" };
const base = { expires_at: future, op: "shot", run_id: "run-kiln" };
if (commandStale({ ...base, payload: { decision: { kind: "stop", rule: "amount" } } }, run) !== "amount") process.exit(2);
if (commandStale({ ...base, payload: { decision: { kind: "stop" } } }, run) !== "stop") process.exit(3);
if (commandStale({ ...base, payload: { decision: { kind: "allowed" } } }, run) !== "") process.exit(4);
if (commandStale({ ...base, payload: { decision: { kind: "pass" } } }, run) !== "") process.exit(5);
if (commandStale({ ...base, payload: { decision: { kind: "maybe" } } }, run) !== "decision") process.exit(6);
if (commandStale({ ...base, expires_at: 1, ttl_s: 30, received_mono: 5000, payload: { decision: { kind: "pass" } } }, run, 8000) !== "") process.exit(9);
if (commandStale({ ...base, ttl_s: 30, received_mono: 5000, payload: { decision: { kind: "pass" } } }, run, 5000 + 31000) !== "expired") process.exit(10);
if (hostLocked({ host: "hearth.example" }, "https://other.example/pay") !== "vendor_host") process.exit(7);
if (hostLocked({ host: "hearth.example" }, "https://hearth.example/pay") !== "") process.exit(8);
console.log("ok");
"""
    ran = subprocess.run([node(), "--input-type=module", "--eval", script], cwd=folder, capture_output=True, text=True, check=False)  # noqa: S603  argument list is written here; the shell is not used
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"


def test_page_sends_an_empty_login_in_chrome_mode():
    source = (ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")
    start = source.index("async function prepareLogin")
    chunk = source[start:source.index("async function pingChrome")]
    assert 'return { browser_mode: "chrome", device_id: S.chromeDevice || "", login: {} };' in chunk


def test_stop_during_receipt_outline_does_not_mark_paid(monkeypatch):
    database = Mem()
    control = Control()
    browser = ReceiptBrowser(control)
    monkeypatch.setattr(payrun, "BrowserClient", lambda url, token: browser)
    stub = Stub("id:go")
    spec = {
        "business_id": "biz",
        "wallet": "0xabc",
        "intent": "pay",
        "vendor_host": "biller.test",
        "vendor_site": "https://biller.test/pay",
        "username": "demo-bakery",
        "password": "pw-local",
        "invoice_number": "ND-1042",
        "payee": "Northpier Dairy Co-op",
        "amount_cents": 1200,
        "timeout": 8,
        "browser_url": "http://browser",
        "browser_token": "browser-test-token",
        "client_factory": lambda: stub,
        "push": lambda: None,
    }
    with _LOCK:
        _SECRETS["run1"] = {"username": "demo-bakery", "password": "pw-local", "code": ""}
        _CONTROLS["run1"] = control
        _PUBLIC["run1"] = {"steps": []}
    thread = threading.Thread(target=_drive, args=(database, "run1", spec), daemon=True)
    thread.start()
    try:
        deadline = time.time() + 5
        while time.time() < deadline and database.row["status"] != "confirm":
            time.sleep(0.02)
        assert database.row["status"] == "confirm"
        database.update_run("run1", status="confirmed")
        control.confirmed.set()
        thread.join(5)
        assert not thread.is_alive()
        assert database.row["status"] == "interrupted"
        assert "may have gone through" in database.row["last_message"]
        assert "paid" not in database.statuses
    finally:
        with _LOCK:
            _SECRETS.pop("run1", None)
            _CONTROLS.pop("run1", None)
            _PUBLIC.pop("run1", None)


def test_chrome_close_after_the_pay_click_needs_review(tmp_path):
    database = DB(tmp_path / "chrome.db")
    business_id = database.create_business("self-hosted", 100000, "{}", {"pay": "mistral-small:24b"})
    mark_finished_db(database, business_id)
    wallet = "0x" + "cd" * 20
    database.add_member(business_id, wallet, "owner", "active", "")
    database.append_activity(business_id, wallet, "bill_approve", "b-nd5", "", "", "1", _promise())
    device_id, _token, _expires = database.pair_extension(business_id, wallet)
    hub = Hub()
    hub.poll(device_id, timeout=0)
    seen = []
    stop = threading.Event()
    state = {"phase": "user"}

    def serve():
        while not stop.is_set():
            command = hub.poll(device_id, timeout=0.4)
            if not command:
                continue
            seen.append(command)
            hub.reply(device_id, command["id"], answer(command, state))

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    spec = {
        "business_id": business_id,
        "wallet": wallet,
        "role": "owner",
        "mode": "self-hosted",
        "login_kind": "vendor",
        "bank_pay_allowed": False,
        "bill_status": "Approved, waiting for Betty",
        "amount_cents": 1200,
        "limit_cents": 100000,
        "two_approval_cents": -1,
        "vendor_site": "https://pay.example.test/bills/ND-1042",
        "sample_host": "",
        "bill_id": "b-nd5",
        "invoice_number": "ND-1042",
        "payee": "Northpier Dairy Co-op",
        "terms_digest": bill_digest("Northpier Dairy Co-op", "ND-1042", "https://pay.example.test/bills/ND-1042"),
        "username": "",
        "password": "",
        "browser_mode": "chrome",
        "device_id": device_id,
        "extension_hub": hub,
        "browser_url": "",
        "browser_token": "",
        "timeout": 12,
        "max_runs": 2,
        "client_factory": PracticeAI,
        "push": lambda: None,
    }
    try:
        started = payrun.launch(database, spec)
        deadline = time.time() + 8
        while time.time() < deadline:
            row = database.get_run(business_id, started["id"])
            if row and row["status"] == "confirm":
                payrun.submit_confirm(database, business_id, started["id"])
                break
            time.sleep(0.05)
        else:
            raise AssertionError(row["status"] if row else "missing")
        deadline = time.time() + 8
        while time.time() < deadline:
            row = database.get_run(business_id, started["id"])
            if row and row["status"] not in {"starting", "running", "confirm", "confirmed", "submitting", "submitted", "needs_you"}:
                break
            time.sleep(0.05)
        assert row["status"] == "interrupted"
        assert int(row["submitted"]) == 1
        assert "may have gone through" in row["last_message"]
        blob = json.dumps(seen)
        assert SENTINEL not in blob
        opened = [item for item in seen if item["op"] == "open"]
        assert opened and opened[0]["payload"].get("invoice_number") == "ND-1042"
        secrets = [item for item in seen if item["op"] == "type_secret"]
        assert secrets
        for item in secrets:
            assert set(item["payload"]) == {"ref", "role", "decision", "wait_s"}
            assert item["payload"]["decision"]["kind"] == "pass"
            assert item["payload"]["role"] in {"username", "password"}
        with pytest.raises(PayError) as blocked:
            _check(database, spec)
        assert blocked.value.status == 409
    finally:
        stop.set()
        thread.join(2)


def test_chrome_shot_failure_still_reaches_paid(tmp_path):
    database = DB(tmp_path / "chrome-shot.db")
    business_id = database.create_business("self-hosted", 100000, "{}", {"pay": "mistral-small:24b"})
    mark_finished_db(database, business_id)
    wallet = "0x" + "ab" * 20
    database.add_member(business_id, wallet, "owner", "active", "")
    database.append_activity(business_id, wallet, "bill_approve", "b-nd5", "", "", "1", _promise())
    device_id, _token, _expires = database.pair_extension(business_id, wallet)
    hub = Hub()
    hub.poll(device_id, timeout=0)
    stop = threading.Event()
    state = {"phase": "user"}

    def serve():
        while not stop.is_set():
            command = hub.poll(device_id, timeout=0.4)
            if not command:
                continue
            hub.reply(device_id, command["id"], _shot_miss(command, state))

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    spec = {
        "business_id": business_id,
        "wallet": wallet,
        "role": "owner",
        "mode": "self-hosted",
        "login_kind": "vendor",
        "bank_pay_allowed": False,
        "bill_status": "Approved, waiting for Betty",
        "amount_cents": 1200,
        "limit_cents": 100000,
        "two_approval_cents": -1,
        "vendor_site": "https://pay.example.test/bills/ND-1042",
        "sample_host": "",
        "bill_id": "b-nd5",
        "invoice_number": "ND-1042",
        "payee": "Northpier Dairy Co-op",
        "terms_digest": bill_digest("Northpier Dairy Co-op", "ND-1042", "https://pay.example.test/bills/ND-1042"),
        "username": "",
        "password": "",
        "browser_mode": "chrome",
        "device_id": device_id,
        "extension_hub": hub,
        "browser_url": "",
        "browser_token": "",
        "timeout": 12,
        "max_runs": 2,
        "client_factory": PracticeAI,
        "push": lambda: None,
    }
    try:
        started = payrun.launch(database, spec)
        deadline = time.time() + 8
        view = None
        while time.time() < deadline:
            row = database.get_run(business_id, started["id"])
            if row and row["status"] == "confirm":
                view = payrun.fetch(database, business_id, started["id"])
                payrun.submit_confirm(database, business_id, started["id"])
                break
            time.sleep(0.05)
        else:
            raise AssertionError(row["status"] if row else "missing")
        assert view["review"]["payee"] == "Northpier Dairy Co-op"
        assert view["review"]["amount_cents"] == 1200
        assert view["review"]["invoice_number"] == "ND-1042"
        assert view["review"]["host"] == "pay.example.test"
        assert view["note"] == "No screenshot in Chrome mode. Check the Chrome tab before you confirm."
        assert not str(view.get("screenshot") or "").startswith("iVBOR")
        deadline = time.time() + 8
        while time.time() < deadline:
            row = database.get_run(business_id, started["id"])
            if row and row["status"] not in {"starting", "running", "confirm", "confirmed", "submitting", "submitted", "needs_you"}:
                break
            time.sleep(0.05)
        done = payrun.fetch(database, business_id, started["id"])
        assert done["status"] == "paid"
        assert done["last_message"] == "Paid."
        assert done["receipt"]["screenshot"] == "screenshot: none (Chrome mode)"
        assert done["receipt"]["conf_number"] == "SB-4A4EDD72"
        assert "BrowserError" not in done["last_message"]
    finally:
        stop.set()
        thread.join(2)


def _shot_miss(command, state):
    op = command["op"]
    payload = command.get("payload") or {}
    if op == "type_secret":
        if payload.get("role") == "username":
            state["phase"] = "password"
        elif payload.get("role") == "password":
            state["phase"] = "signin"
        return {"ok": True}
    if op == "act" and payload.get("action") == "click":
        if payload.get("ref") == "id:signin":
            state["phase"] = "invoice"
        elif payload.get("ref") == "id:bill":
            state["phase"] = "review"
        elif payload.get("ref") == "id:go":
            state["phase"] = "paid"
        return {"ok": True}
    if op == "outline":
        if state["phase"] == "paid":
            return {"ok": True, "outline": {
                "url": "https://pay.example.test/receipt",
                "host": "pay.example.test",
                "title": "Paid",
                "headings": [],
                "text": [
                    "Confirmation number SB-4A4EDD72",
                    "Amount paid $12.00",
                    "Payment date December 17, 2026",
                ],
                "fields": [],
                "buttons": [],
                "error": False,
            }}
        return {"ok": True, "outline": page_for(state["phase"])}
    if op == "shot":
        return {"ok": False, "error": "Either the '<all_urls>' or 'activeTab' permission is required."}
    return {"ok": True}


def answer(command, state):
    op = command["op"]
    payload = command.get("payload") or {}
    if op == "type_secret":
        if payload.get("role") == "username":
            state["phase"] = "password"
        elif payload.get("role") == "password":
            state["phase"] = "signin"
        return {"ok": True}
    if op == "act" and payload.get("action") == "click":
        if payload.get("ref") == "id:signin":
            state["phase"] = "invoice"
            return {"ok": True}
        if payload.get("ref") == "id:bill":
            state["phase"] = "review"
            return {"ok": True}
        if payload.get("ref") == "id:go":
            return {"ok": False, "error": "closed"}
        return {"ok": True}
    if op == "outline":
        return {"ok": True, "outline": page_for(state["phase"])}
    if op == "shot":
        import base64
        return {"ok": True, "png": base64.b64encode(tiny_png()).decode()}
    return {"ok": True}


def page_for(phase):
    host = "pay.example.test"
    if phase == "user":
        return _signin("", "")
    if phase == "password":
        return _signin("filled", "")
    if phase == "signin":
        return _signin("filled", "••••")
    if phase == "invoice":
        return {
            "url": f"https://{host}/bills",
            "host": host,
            "title": "Bills",
            "headings": [],
            "text": ["Open bills"],
            "fields": [],
            "buttons": [{"ref": "id:bill", "text": "Invoice ND-1042"}],
            "error": False,
        }
    return {
        "url": f"https://{host}/review",
        "host": host,
        "title": "Review",
        "headings": [],
        "text": ["Pay $12.00 to Northpier Dairy Co-op?"],
        "fields": [],
        "buttons": [{"ref": "id:go", "text": "Confirm"}],
        "error": False,
    }


def _signin(user_value, password_value):
    return {
        "url": "https://pay.example.test/sign-in",
        "host": "pay.example.test",
        "title": "Sign in",
        "headings": [{"ref": "id:h", "text": "Sign in"}],
        "text": ["Sign in"],
        "fields": [
            {"ref": "id:user", "type": "text", "name": "username", "label": "Username", "autocomplete": "username", "value": user_value},
            {"ref": "id:pw", "type": "password", "name": "password", "label": "Password", "autocomplete": "current-password", "value": password_value},
        ],
        "buttons": [{"ref": "id:signin", "text": "Sign in"}],
        "error": False,
    }


def test_submit_code_rejects_a_chrome_run():
    with _LOCK:
        _PUBLIC["chrome-run"] = {"browser_mode": "chrome", "steps": []}
    try:
        with pytest.raises(PayError) as caught:
            payrun.submit_code(None, "biz", "chrome-run", "000000")
        assert caught.value.status == 400
        assert "does not take the code" in caught.value.message
    finally:
        with _LOCK:
            _PUBLIC.pop("chrome-run", None)


def test_finish_from_page_honors_a_cancel():
    control = Control()
    control.cancel.set()
    control.stop_status = "failed"
    control.stop_message = "Betty stopped: screen locked. Nothing was paid."
    finished = {}

    def finish(status, message, receipt=None):
        finished["status"] = status
        finished["message"] = message

    with _LOCK:
        _CONTROLS["held"] = control
    try:
        _finish_from_page(None, "held", {"amount_cents": 1200, "vendor_site": "https://biller.test"}, {
            "text": ["Confirmation number SB-1"],
        }, None, finish)
    finally:
        with _LOCK:
            _CONTROLS.pop("held", None)
    assert finished["status"] == "failed"
    assert "Confirmation" not in finished["message"]


class Mem:
    def __init__(self):
        self.row = {
            "id": "run1",
            "business_id": "biz",
            "bill_id": "b-nd5",
            "started_at": "2026-12-17T00:00:00Z",
            "ended_at": "",
            "status": "starting",
            "step_count": 0,
            "ai_jobs": 0,
            "submitted": 0,
            "last_message": "",
        }
        self.statuses = []

    def get_run(self, business_id, run_id):
        return dict(self.row)

    def update_run(self, run_id, **fields):
        self.row.update(fields)
        if "status" in fields:
            self.statuses.append(fields["status"])

    def append_activity(self, *args, **kwargs):
        return None


class ReceiptBrowser:
    def __init__(self, control):
        self.control = control
        self.n = 0

    def wake(self):
        return None

    def open(self, host, hosts=None):
        return "sid"

    def goto(self, sid, url):
        return None

    def outline(self, sid):
        self.n += 1
        if self.n <= 2:
            return {
                "host": "biller.test",
                "title": "Review",
                "text": ["Pay $12.00 to Northpier Dairy Co-op?"],
                "fields": [],
                "buttons": [{"ref": "id:go", "text": "Confirm"}],
                "headings": [],
            }
        self.control.cancel.set()
        self.control.stop_status = "failed"
        self.control.stop_message = "Betty stopped: screen locked. Nothing was paid."
        return {
            "host": "biller.test",
            "title": "Receipt",
            "text": ["Confirmation number SB-1", "Amount $12.00"],
            "fields": [],
            "buttons": [],
            "headings": [],
        }

    def act(self, sid, action, ref, text):
        return None

    def close(self, sid):
        return None

    def screenshot(self, sid):
        return tiny_png()


class Stub:
    def __init__(self, ref):
        self.ref = ref

    def chat(self, job_type, messages, max_tokens=256, require_json=True):
        return {
            "parsed": {"action": "click", "ref": self.ref, "text": "", "why": "Ready to confirm the payment"},
            "job_id": "chatcmpl-test",
        }
