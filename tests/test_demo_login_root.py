"""Demo pay keeps the sample biller as the stored host. Real mode still requires a saved row."""

import socket
import threading
import time

import httpx
import pytest
import uvicorn

from sample_biller.site import SAMPLE_PASSWORD, SAMPLE_USERNAME
from tests.test_api import _agree_and_pin, _bill as save_bill, _fresh, _sign_in, remember_desk_bills
from tests.test_build2 import _approve, _browser_open

LOGIN = "door-maple-6621"
BILL = "bill-maple-6621"
INVOICE = "MP-6621"
PAYEE = "Maple Door Supply"
CENTS = 1840
OTHER_SITE = "https://pay.maple-door.example/in"
PINNED_NAME = "pay.maple-door.example"
REAL_LOGIN = "door-cedar-8844"
DOOR_WORD = "cedar-lane-door-8844"
STORED_SITE = "https://pay.maple-door.example"
OTHER_PAGE = "https://billing.cedar-lane.example/bill"
REAL_PIN = "signin.cedar-lane.example"
DEVICE = "c0ffee6621abcd01"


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


def _port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _serve(app, port: int) -> uvicorn.Server:
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", access_log=False)
    server = uvicorn.Server(config)
    server.install_signal_handlers = lambda: None
    threading.Thread(target=server.run, name=f"ab-door-{port}", daemon=True).start()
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
    from betty_browser import server as browser_server
    for sid in list(browser_server._SESSIONS):
        browser_server._drop(sid)


def _owner(client):
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers, "482913")
    return headers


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


def _real(monkeypatch, tmp_path):
    return _fresh(monkeypatch, tmp_path, mode="self-hosted", BETTY_AI="mock")


def _site(port: int) -> str:
    return f"http://127.0.0.1:{port}/"


def _login():
    return {"username": SAMPLE_USERNAME, "password": SAMPLE_PASSWORD}


def _pay_body(port: int, **over):
    body = {
        "bill_id": BILL,
        "vendor_id": "vendor-maple-6621",
        "invoice_number": INVOICE,
        "amount_cents": CENTS,
        "payee": PAYEE,
        "payment_method": "",
        "vendor_site": _site(port),
        "status": "Approved, waiting for Betty",
        "login_id": LOGIN,
        "browser_mode": "server",
        "device_id": "",
        "login": _login(),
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


def _check_body(port: int, **over):
    body = _pay_body(port)
    body["payment_pin"] = "482913"
    body.update(over)
    return body


def _reached_sign_in(client, headers, run_id, seconds=20):
    end = time.time() + seconds
    last = {}
    while time.time() < end:
        response = client.get(f"/api/runs/{run_id}", headers=headers)
        assert response.status_code == 200, response.text
        last = response.json()
        if "Signing in…" in (last.get("steps") or []):
            return last
        if last.get("status") in {"failed", "cancelled", "needs_review", "timed_out", "paid", "done"}:
            break
        time.sleep(0.05)
    return last


def _stop(client, headers, run_id, stack):
    import payrun

    client.post(f"/api/runs/{run_id}/cancel", headers=headers, json={})
    end = time.time() + 15
    while time.time() < end:
        row = client.get(f"/api/runs/{run_id}", headers=headers)
        if row.status_code == 200 and row.json().get("status") not in {"starting", "running", "needs_you", "confirm", "confirmed", "submitting", "submitted"}:
            break
        time.sleep(0.05)
    for _ in range(40):
        if not payrun.holding_secret(SAMPLE_PASSWORD) and _browser_open(stack) == 0:
            return
        time.sleep(0.05)


def test_demo_login_id_reaches_the_sample_sign_in(monkeypatch, tmp_path, stack):
    client = _demo(monkeypatch, tmp_path, stack)
    headers = _owner(client)
    port = stack["biller"]
    _approve(client, headers, BILL, 1, port, amount_cents=CENTS, invoice_number=INVOICE, payee=PAYEE)
    started = client.post("/api/runs", headers=headers, json=_pay_body(port))
    assert started.status_code == 200, started.text
    run_id = started.json()["id"]
    try:
        seen = _reached_sign_in(client, headers, run_id)
        assert "Signing in…" in (seen.get("steps") or []), seen
        assert SAMPLE_PASSWORD not in started.text
    finally:
        _stop(client, headers, run_id, stack)

    checked = client.post("/api/runs/check", headers=headers, json=_check_body(port))
    assert checked.status_code == 200, checked.text
    check_id = checked.json()["id"]
    try:
        seen = _reached_sign_in(client, headers, check_id)
        assert "Signing in…" in (seen.get("steps") or []), seen
        assert DOOR_WORD not in checked.text
        assert SAMPLE_PASSWORD not in checked.text
    finally:
        _stop(client, headers, check_id, stack)

    autopay = client.post("/api/autopay/setup", headers=headers, json={
        "on": True,
        "payment_pin": "482913",
        "vendor_id": "vendor-maple-6621",
        "vendor_site": _site(port),
        "login_id": LOGIN,
        "login": _login(),
        "today": "2026-12-21",
        "max_cents": 5000,
        "bills": [],
        "sign_in_hosts": [],
        "browser_mode": "server",
        "device_id": "",
    })
    assert autopay.status_code == 200, autopay.text
    auto_id = autopay.json()["id"]
    try:
        seen = _reached_sign_in(client, headers, auto_id)
        assert "Signing in…" in (seen.get("steps") or []), seen
        assert SAMPLE_PASSWORD not in autopay.text
    finally:
        _stop(client, headers, auto_id, stack)


def test_demo_refuses_a_login_id_for_any_other_host(monkeypatch, tmp_path, stack):
    client = _demo(monkeypatch, tmp_path, stack)
    headers = _owner(client)
    body = _pay_body(
        stack["biller"],
        vendor_site=OTHER_SITE,
        sign_in_hosts=[PINNED_NAME],
    )
    refused = client.post("/api/runs", headers=headers, json=body)
    assert refused.status_code == 403, refused.text
    assert refused.json()["detail"] == "Demo mode can only pay the sample biller."
    assert SAMPLE_PASSWORD not in refused.text


def _real_check(client, headers, **over):
    body = {
        "payment_pin": "482913",
        "bill_id": "bill-cedar-8844",
        "vendor_id": "vendor-cedar-8844",
        "invoice_number": "CD-8844",
        "amount_cents": 960,
        "payee": "Cedar Lane Mill",
        "vendor_site": OTHER_PAGE,
        "status": "Paid",
        "login_id": REAL_LOGIN,
        "browser_mode": "chrome",
        "device_id": DEVICE,
        "login": {"username": "maple.clerk", "password": DOOR_WORD},
        "sign_in_hosts": [],
    }
    body.update(over)
    return client.post("/api/runs/check", headers=headers, json=body)


def test_real_mode_still_clears_a_login_with_no_matching_host(monkeypatch, tmp_path):
    client = _real(monkeypatch, tmp_path)
    headers = _owner(client)
    save_bill(
        client, headers, "bill-cedar-8844",
        amount_cents=960,
        payee="Cedar Lane Mill",
        invoice_number="CD-8844",
        vendor_id="vendor-cedar-8844",
        vendor_site=OTHER_PAGE,
        due_date="2026-11-06",
    )
    missing = _real_check(client, headers)
    assert missing.status_code == 409, missing.text
    assert missing.json()["detail"] == "Waiting for your Chrome."
    assert DOOR_WORD not in missing.text
    saved = client.post(
        f"/api/logins/{REAL_LOGIN}/policy",
        headers=headers,
        json={"host": STORED_SITE, "kind": "vendor"},
    )
    assert saved.status_code == 200, saved.text
    other = _real_check(client, headers)
    assert other.status_code == 409, other.text
    assert other.json()["detail"] == "Waiting for your Chrome."
    assert DOOR_WORD not in other.text
    stored = client.post(
        f"/api/logins/{REAL_LOGIN}/policy",
        headers=headers,
        json={"payment_pin": _agree_and_pin.__defaults__[0], "sign_in_host": f"https://{REAL_PIN}/in"},
    )
    assert stored.status_code == 200, stored.text
    pinned = _real_check(client, headers, vendor_site=f"https://{REAL_PIN}/in")
    assert pinned.status_code == 400, pinned.text
    assert pinned.json()["detail"] == "A Chrome run keeps the login on this computer."
    assert DOOR_WORD not in pinned.text
