"""Confirm, record ids, paid memory, and check payment. New inputs only."""

import re
import shutil
import socket
import subprocess
import threading
import time
from pathlib import Path

import httpx
import pytest
import uvicorn
from fastapi.testclient import TestClient

from limits import require_id
from sample_biller.site import SAMPLE_PASSWORD, SAMPLE_USERNAME
from tests.buildnum import strip_build
from tests.test_api import _agree_and_pin, _fresh, _sign_in, remember_desk_bills
from tests.test_build2 import _approve, _browser_open

ROOT = Path(__file__).resolve().parents[1]
PIN = "640275"
INVOICE = "QL-7731"
OTHER = "QL-8802"
CENTS = 4625
OTHER_CENTS = 3180
PAYEE = "Quill Harbor Supply"
BILL = "bill-quill-7731"
OTHER_BILL = "bill-quill-8802"
LOGIN = "door-quill-7731"
COMPANY_A = "a17c3e90b4d25f6810c9ab77e3d50814"
COMPANY_B = "b28d4fa1c5e3607921dab88f4e619025"
PAY_STEPS = {"Opening the payment", "Ready to confirm the payment"}


def _node(script: str) -> str:
    node = shutil.which("node")
    assert node
    folder = Path("/tmp/ab-e2e-js")  # noqa: S108  this path is the named scratch file for this check
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir()
    for path in (ROOT / "static" / "js").glob("*.js"):
        text = strip_build(path.read_text(encoding="utf-8"))
        (folder / path.name).write_text(text, encoding="utf-8")
    ran = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        [node, "--input-type=module", "--eval", script],
        cwd=folder,
        capture_output=True,
        text=True,
        check=False,
    )
    assert ran.returncode == 0, ran.stderr + ran.stdout
    return ran.stdout


def test_confirm_stays_off_until_the_sheet_and_the_pin_agree():
    script = r"""
import { paymentConfirmState } from "./payconfirm.js";
const short = paymentConfirmState(true, "64", "");
if (short.on) process.exit(1);
if (short.line !== "Type your payment PIN to turn on Confirm and pay.") process.exit(2);
const ready = paymentConfirmState(true, "6402", "ignored");
if (!ready.on) process.exit(3);
if (ready.line.toLowerCase().includes("type your payment pin to turn on")) process.exit(4);
const why = "The page does not match your bill: payee, amount.";
const blocked = paymentConfirmState(false, "64027531", why);
if (blocked.on) process.exit(5);
if (blocked.line !== why) process.exit(6);
if (blocked.line.toLowerCase().includes("pin")) process.exit(7);
console.log("confirm-ok");
"""
    assert "confirm-ok" in _node(script)
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    assert "paymentConfirmState(" in view
    assert 'data-action="pay-confirm"' in view
    assert "Confirm and pay" in view
    assert "paymentConfirmState(" in app
    hold = app.split("function holdPaymentPin", 1)[1].split("function fitDashRows", 1)[0]
    assert "pay-confirm" in hold and "autopay-confirm" in hold


def test_every_record_key_the_page_builds_is_accepted(monkeypatch, tmp_path):
    script = r"""
import { readFileSync } from "fs";
import { computeBillAlerts } from "./alerts.js";
import { recordStoreId, readableRecordId } from "./recordid.js";
import { watcherAlerts } from "./watchers.js";

const odd = "quill/" + "Z".repeat(50) + " 8802";
const bills = [];
const vendors = [];
for (let i = 0; i < 10; i += 1) {
  const id = `${odd}:${i}`;
  vendors.push({ id: `vendor ${i} ${odd}`, legal_name: "Quill Harbor Supply", is_new: true, payment_changed: true, payment_fp: "fp", approved_fp: "other" });
  bills.push({
    id,
    vendor_id: `vendor ${i} ${odd}`,
    status: i % 2 ? "Unpaid" : "Needs review",
    due_date: "2026-12-22",
    invoice_date: "2026-12-21",
    invoice_number: `QL-${8800 + i}`,
    amount_cents: 4625 + i,
    kind: "bill",
    reasons: ["Read this again."],
  });
}
bills.push({ ...bills[0], id: bills[0].id + ":pair", invoice_date: "2026-12-21" });
const alerts = [
  ...computeBillAlerts({ bills, vendors, rules: {}, limitCents: 100, today: "2026-12-21", activity: [] }),
  ...watcherAlerts({ bills, vendors, today: "2026-12-21", jumpPercent: 25 }),
];
const source = readFileSync("app.js", "utf8");
const templates = [...source.matchAll(/id:\s*`([^`]+)`/g)].map((match) => match[1]);
if (templates.length < 5) process.exit(2);
const made = templates.map((line) => line.replace(/\$\{[^}]+\}/g, odd));
const keys = [...alerts.map((row) => row.id), ...made, "profile", `h-${odd}`, `note-${Date.now()}`];
const seen = new Map();
for (const key of keys) {
  const stored = recordStoreId(key);
  if (!/^[A-Za-z0-9_-]{1,80}$/.test(stored)) process.exit(3);
  if (recordStoreId(key) !== stored) process.exit(4);
  if (readableRecordId(stored, key) !== key) process.exit(5);
  seen.set(key, stored);
}
if (alerts.some((row) => row.rule === "duplicate" || row.rule === "vendor_changed" || row.rule === "amount_off")) process.exit(6);
const shown = alerts.find((row) => String(row.id).startsWith("due_soon:"));
if (!shown) process.exit(6);
console.log(seen.get(shown.id));
"""
    stored = _node(script).strip().splitlines()[-1]
    assert require_id(stored) == stored
    client = _fresh(monkeypatch, tmp_path)
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    body_key = "duplicate:" + ":".join(f"quill-bill-{i}-{'z' * 24}" for i in range(10))
    folder = Path("/tmp/ab-e2e-js")  # noqa: S108  this path is the named scratch file for this check
    ran = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        ["node", "--input-type=module", "--eval", "import { recordStoreId } from './recordid.js'; console.log(recordStoreId(process.argv[1]));", body_key],  # noqa: S607  the program name is a fixed tool, not a request value
        cwd=folder,
        capture_output=True,
        text=True,
        check=False,
    )
    assert ran.returncode == 0, ran.stderr
    record_id = ran.stdout.strip()
    assert require_id(record_id) == record_id
    saved = client.post("/api/records", headers=headers, json={
        "kind": "alert",
        "id": record_id,
        "iv": "ivquill6402",
        "ciphertext": "cXVpbGwtaGFyYm9y",
    })
    assert saved.status_code == 200, saved.text
    again = client.post("/api/records", headers=headers, json={
        "kind": "alert",
        "id": record_id,
        "iv": "ivquill6402",
        "ciphertext": "cXVpbGwtaGFyYm9y",
    })
    assert again.status_code == 409, again.text
    listed = client.get("/api/records?kind=alert", headers=headers)
    assert listed.status_code == 200, listed.text
    ids = [row["id"] for row in listed.json()["records"]]
    assert ids == [record_id]
    reloaded = client.get("/api/records?kind=alert", headers=headers)
    assert [row["id"] for row in reloaded.json()["records"]] == ids


def test_starters_watch_a_run_in_one_place():
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    assert "payRunId =" not in app
    for name in ("checkPayment", "startPay", "launchAutopay"):
        body = app.split(f"function {name}", 1)[1].split("\nasync function ", 1)[0].split("\nfunction ", 1)[0]
        assert "watchRun(" in body, name
    script = r"""
import { assignRunWatch } from "./watchrun.js";
const state = { payRunId: "", payRun: null, autopayRun: null };
const started = assignRunWatch(state, { id: "run-quill-6402", status: "running", last_message: "Waking Betty up…" }, "");
if (!started.poll || state.payRunId !== "run-quill-6402" || state.payRun.status !== "running") process.exit(1);
const cleared = assignRunWatch(state, null, "");
if (cleared.poll || state.payRunId !== "" || state.payRun) process.exit(2);
const auto = assignRunWatch(state, { id: "auto-quill-6402", status: "running" }, "autopay");
if (!auto.poll || state.autopayRun.id !== "auto-quill-6402" || state.payRunId !== "") process.exit(3);
console.log("watch-ok");
"""
    assert "watch-ok" in _node(script)


def _extra_books():
    import sample_biller.site as site

    original = site._seed

    def wrapped():
        book = original()
        book[INVOICE] = {
            "invoice": INVOICE,
            "payee": PAYEE,
            "cents": CENTS,
            "due": "2026-12-28",
            "open": True,
            "conf": "",
            "paid_date": "",
        }
        book[OTHER] = {
            "invoice": OTHER,
            "payee": PAYEE,
            "cents": OTHER_CENTS,
            "due": "2026-12-29",
            "open": True,
            "conf": "",
            "paid_date": "",
        }
        return book

    return site, original, wrapped


def _headers(company: str) -> dict:
    return {"X-Betty-Browser": "test-browser-token", "X-Betty-Company": company}


def _pay_invoice(client, headers, invoice: str) -> str:
    opened = client.post("/sign-in", data={"username": SAMPLE_USERNAME, "password": SAMPLE_PASSWORD}, headers=headers)
    assert opened.status_code == 200, opened.text
    assert f'id="bill-{invoice}"' in opened.text
    review = client.post(f"/bills/{invoice}/review", headers=headers)
    assert review.status_code == 200, review.text
    paid = client.post(f"/bills/{invoice}/confirm", headers=headers)
    assert paid.status_code == 200, paid.text
    found = re.search(r"Confirmation number ([A-Za-z0-9][A-Za-z0-9._-]{3,39})", paid.text)
    assert found, paid.text
    return found.group(1)


def test_one_company_keeps_a_paid_bill_until_its_own_reset(monkeypatch):
    import sample_biller.site as site

    monkeypatch.setenv("BROWSER_TOKEN", "test-browser-token")
    _site, _original, wrapped = _extra_books()
    monkeypatch.setattr(site, "_seed", wrapped)
    site.reset_bills()
    try:
        first = TestClient(site.app)
        conf = _pay_invoice(first, _headers(COMPANY_A), INVOICE)
        second = TestClient(site.app)
        same = second.post("/sign-in", data={"username": SAMPLE_USERNAME, "password": SAMPLE_PASSWORD}, headers=_headers(COMPANY_A))
        assert same.status_code == 200, same.text
        assert f'id="bill-{INVOICE}"' not in same.text
        history = second.get("/payments")
        assert history.status_code == 200, history.text
        assert INVOICE in history.text
        assert conf in history.text
        assert "Payment history" in history.text
        other = TestClient(site.app)
        fresh = other.post("/sign-in", data={"username": SAMPLE_USERNAME, "password": SAMPLE_PASSWORD}, headers=_headers(COMPANY_B))
        assert f'id="bill-{INVOICE}"' in fresh.text
        other_conf = _pay_invoice(TestClient(site.app), _headers(COMPANY_B), INVOICE)
        site.reset_bills(COMPANY_A)
        reopened = TestClient(site.app).post(
            "/sign-in", data={"username": SAMPLE_USERNAME, "password": SAMPLE_PASSWORD}, headers=_headers(COMPANY_A),
        )
        assert f'id="bill-{INVOICE}"' in reopened.text
        kept = TestClient(site.app).post(
            "/sign-in", data={"username": SAMPLE_USERNAME, "password": SAMPLE_PASSWORD}, headers=_headers(COMPANY_B),
        )
        assert f'id="bill-{INVOICE}"' not in kept.text
        kept_history = TestClient(site.app).get("/payments", headers=_headers(COMPANY_B))
        # A new client has no cookie. Sign in, then read history on that same client.
        kept_client = TestClient(site.app)
        signed = kept_client.post(
            "/sign-in", data={"username": SAMPLE_USERNAME, "password": SAMPLE_PASSWORD}, headers=_headers(COMPANY_B),
        )
        assert f'id="bill-{INVOICE}"' not in signed.text
        page = kept_client.get("/payments")
        assert other_conf in page.text
        assert conf not in page.text or other_conf == conf
    finally:
        site.reset_bills()


def _port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _serve(app, port: int) -> uvicorn.Server:
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", access_log=False)
    server = uvicorn.Server(config)
    server.install_signal_handlers = lambda: None
    threading.Thread(target=server.run, name=f"ab-quill-{port}", daemon=True).start()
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
    raise RuntimeError(f"not up: {url} {last}")


@pytest.fixture(scope="module")
def stack():
    from betty_browser.server import app as browser_app
    from sample_biller.site import app as biller_app
    from sample_biller.site import reset_bills

    browser_port = _port()
    biller_port = _port()
    servers = [_serve(browser_app, browser_port), _serve(biller_app, biller_port)]
    _wait_url(f"http://127.0.0.1:{browser_port}/health")
    _wait_url(f"http://127.0.0.1:{biller_port}/health")
    yield {"browser": browser_port, "biller": biller_port, "reset": reset_bills}
    for server in servers:
        server.should_exit = True


@pytest.fixture(scope="module", autouse=True)
def _html_browser():
    import os

    import betty_browser.server as browser

    prior = {name: os.environ.get(name) for name in ("BROWSER_DRIVER", "BROWSER_TOKEN")}
    os.environ["BROWSER_DRIVER"] = "html"
    os.environ["BROWSER_TOKEN"] = "test-browser-token"  # noqa: S105  this stand-in is not a credential
    previous = browser._driver_name
    browser._driver_name = lambda: "html"
    yield
    browser._driver_name = previous
    for name, old in prior.items():
        if old is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = old


def _demo(monkeypatch, tmp_path, stack):
    stack["reset"]()
    return remember_desk_bills(_fresh(
        monkeypatch,
        tmp_path,
        mode="demo",
        BETTY_AI="mock",
        BROWSER_URL=f"http://127.0.0.1:{stack['browser']}",
        BROWSER_TOKEN="test-browser-token",  # noqa: S106  this stand-in is not a credential
        ALLOWED_HOSTS="127.0.0.1",
        SAMPLE_BILLER_HOST="127.0.0.1",
        SAMPLE_BILLER_ORIGIN=f"http://127.0.0.1:{stack['biller']}",
    ))


def _body(port: int, bill: str, invoice: str, cents: int, **over):
    body = {
        "bill_id": bill,
        "vendor_id": "vendor-quill-7731",
        "invoice_number": invoice,
        "amount_cents": cents,
        "payee": PAYEE,
        "payment_method": "",
        "vendor_site": f"http://127.0.0.1:{port}/",
        "status": "Approved, waiting for Betty",
        "login_id": LOGIN,
        "browser_mode": "server",
        "device_id": "",
        "login": {"username": SAMPLE_USERNAME, "password": SAMPLE_PASSWORD},
        "contact": {},
        "policy": "",
        "sign_in_hosts": [],
    }
    body.update(over)
    if "terms_digest" not in over:
        from tests.termseal import digest
        body["terms_digest"] = digest(
            body.get("payee") or "",
            body.get("invoice_number") or "",
            body.get("vendor_site") or "",
            body.get("account_number") or "",
        )
    return body


def _poll(client, headers, run_id, pin, confirm, seconds=40):
    end = time.time() + seconds
    last = {}
    while time.time() < end:
        response = client.get(f"/api/runs/{run_id}", headers=headers)
        assert response.status_code == 200, response.text
        last = response.json()
        status = last.get("status")
        if confirm and status == "confirm":
            done = client.post(f"/api/runs/{run_id}/confirm", headers=headers, json={"payment_pin": pin})
            assert done.status_code == 200, done.text
        elif status in {"paid", "failed", "needs_review", "cancelled", "timed_out", "expired", "interrupted"}:
            return last
        time.sleep(0.05)
    return last


def _quiet(stack):
    import payrun

    for _ in range(40):
        if not payrun.holding_secret(SAMPLE_PASSWORD) and _browser_open(stack) == 0:
            return
        time.sleep(0.05)


def _no_pay_click(row: dict):
    steps = row.get("steps") or []
    assert not PAY_STEPS.intersection(steps), steps
    assert row.get("submitted") in (0, None, "0")


def test_check_payment_confirms_a_paid_invoice_and_never_pays(monkeypatch, tmp_path, stack):
    import sample_biller.site as site

    _site, _original, wrapped = _extra_books()
    monkeypatch.setattr(site, "_seed", wrapped)
    client = _demo(monkeypatch, tmp_path, stack)
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    port = stack["biller"]
    _approve(client, headers, BILL, 1, port, amount_cents=CENTS, invoice_number=INVOICE, payee=PAYEE)
    started = client.post("/api/runs", headers=headers, json=_body(port, BILL, INVOICE, CENTS))
    assert started.status_code == 200, started.text
    run_id = started.json()["id"]
    paid = _poll(client, headers, run_id, PIN, True)
    assert paid.get("status") == "paid", {
        "status": paid.get("status"),
        "last_message": paid.get("last_message"),
        "steps": paid.get("steps"),
        "step_count": paid.get("step_count"),
    }
    conf = (paid.get("receipt") or {}).get("conf_number") or ""
    assert conf
    import server

    # A paid run cannot be moved to interrupted. Plant the stored maybe-paid row.
    database = server.app.state.box.db
    with database.lock:
        database.conn.execute(
            "UPDATE runs SET status=?, submitted=1 WHERE id=?",
            ("interrupted", run_id),
        )
        database.conn.commit()
    _quiet(stack)
    checked = client.post("/api/runs/check", headers=headers, json={
        **_body(port, BILL, INVOICE, CENTS),
        "payment_pin": PIN,
    })
    assert checked.status_code == 200, checked.text
    check_id = checked.json()["id"]
    found = _poll(client, headers, check_id, PIN, False)
    _quiet(stack)
    assert found.get("status") == "paid", found
    assert (found.get("receipt") or {}).get("conf_number") == conf
    _no_pay_click(found)
    assert "Opening payment history" in (found.get("steps") or [])


def test_check_payment_says_when_the_invoice_was_never_paid(monkeypatch, tmp_path, stack):
    import sample_biller.site as site

    _site, _original, wrapped = _extra_books()
    monkeypatch.setattr(site, "_seed", wrapped)
    client = _demo(monkeypatch, tmp_path, stack)
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    port = stack["biller"]
    _approve(client, headers, OTHER_BILL, 1, port, amount_cents=OTHER_CENTS, invoice_number=OTHER, payee=PAYEE)
    checked = client.post("/api/runs/check", headers=headers, json={
        **_body(port, OTHER_BILL, OTHER, OTHER_CENTS),
        "payment_pin": PIN,
    })
    assert checked.status_code == 200, checked.text
    found = _poll(client, headers, checked.json()["id"], PIN, False)
    _quiet(stack)
    assert found.get("status") == "needs_review", found
    assert found.get("last_message") == f"No payment for invoice {OTHER} was found on the site."
    _no_pay_click(found)
