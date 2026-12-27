"""New inputs for the strict request models.

Payee, invoice, amount, bill id, host, and the other values in this file are
not copied from the task notes or from earlier tests.
"""

import socket
import threading
import time

import httpx
import uvicorn
from eth_account import Account

from sample_biller.site import SAMPLE_PASSWORD, SAMPLE_USERNAME
from tests.termseal import digest
from tests.test_api import _agree_and_pin, _fresh, _sign_in

PAYEE = "霜川乳業"
INVOICE = "SK 7719"
BILL = "b-sk7719"
CENTS = 1847
VENDOR = "v-shimo7719"
IV = "sk7719ivsk7719iv"
CIPHER = "U2tpbW8tNzcxOQ=="
PIN = _agree_and_pin.__defaults__[0]
PLAIN = "That request was not valid: "
LONG_PAYEE = "m" * 1200


def _desk(monkeypatch, tmp_path, **env):
    client = _fresh(monkeypatch, tmp_path, **env)
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    return client, headers


def _expect(response, field):
    detail = ""
    try:
        detail = str(response.json().get("detail") or "")
    except (ValueError, AttributeError):
        detail = ""
    assert response.status_code == 422 and detail == PLAIN + field, str(response.status_code) + " " + detail
    assert response.json().get("field") == field


def _empty(client, headers, path):
    sent = client.post(path, headers={**headers, "content-type": "application/json"}, content=b"")
    _expect(sent, "body")


def _record(site, **over):
    body = {
        "kind": "bill",
        "id": BILL,
        "iv": IV,
        "ciphertext": CIPHER,
        "amount_cents": CENTS,
        "payee": PAYEE,
        "invoice_number": INVOICE,
        "vendor_site": site,
        "terms_digest": digest(PAYEE, INVOICE, site),
        "activity": {"action": "bill_add", "target": BILL},
    }
    body.update(over)
    return body


def _act(site, **over):
    body = {
        "action": "approve",
        "payment_pin": PIN,
        "amount_cents": CENTS,
        "payee": PAYEE,
        "invoice_number": INVOICE,
        "vendor_site": site,
        "terms_digest": digest(PAYEE, INVOICE, site),
        "base_rev": 1,
    }
    body.update(over)
    return body


def _run(site, **over):
    body = {
        "bill_id": BILL,
        "browser_mode": "server",
        "payment_pin": PIN,
        "amount_cents": CENTS,
        "payee": PAYEE,
        "invoice_number": INVOICE,
        "vendor_site": site,
        "terms_digest": digest(PAYEE, INVOICE, site),
    }
    body.update(over)
    return body


def test_record_rejects_the_new_bad_shapes(monkeypatch, tmp_path):
    client, headers = _desk(monkeypatch, tmp_path)
    site = "https://pay.shimo.example/desk"
    _expect(client.post("/api/records", headers=headers, json=_record(site, amount_cents=True)), "amount_cents")
    _expect(client.post("/api/records", headers=headers, json=_record(site, spare_tag="lane")), "spare_tag")
    _expect(client.post("/api/records", headers=headers, json=_record(site, rev=3)), "rev")
    _expect(client.post("/api/records", headers=headers, json=_record(site, payee=LONG_PAYEE)), "payee")
    _expect(client.post("/api/records", headers=headers, json=_record(site, amount_cents=-3)), "amount_cents")
    _expect(client.post("/api/records", headers=headers, json=_record(site, amount_cents=18.473)), "amount_cents")
    _expect(client.post("/api/records", headers=headers, json=_record(site, due_date="Jan 14")), "due_date")
    _empty(client, headers, "/api/records")
    listed = client.get("/api/records", headers=headers).json()["records"]
    assert all(row["id"] != BILL for row in listed)


def test_record_saves_the_new_payee(monkeypatch, tmp_path):
    client, headers = _desk(monkeypatch, tmp_path)
    site = "https://pay.shimo.example/desk"
    saved = client.post("/api/records", headers=headers, json=_record(site))
    assert saved.status_code == 200, str(saved.status_code)
    assert saved.json()["id"] == BILL
    import server
    me = client.get("/api/me", headers=headers).json()
    terms = server.app.state.box.db.bill_terms(me["business_id"], BILL)
    assert terms["terms_digest"] == digest(PAYEE, INVOICE, site)
    assert int(terms["amount_cents"]) == CENTS
    listed = client.get("/api/records", headers=headers).json()["records"]
    assert any(row["id"] == BILL for row in listed)
    assert PAYEE.encode() not in (tmp_path / "agentbetty.db").read_bytes()


def test_act_rejects_the_new_bad_shapes(monkeypatch, tmp_path):
    client, headers = _desk(monkeypatch, tmp_path)
    site = "https://pay.shimo.example/desk"
    path = "/api/bills/" + BILL + "/act"
    _expect(client.post(path, headers=headers, json=_act(site, amount_cents=True)), "amount_cents")
    _expect(client.post(path, headers=headers, json=_act(site, spare_tag="lane")), "spare_tag")
    _expect(client.post(path, headers=headers, json=_act(site, writer="desk")), "writer")
    _expect(client.post(path, headers=headers, json=_act(site, payee=LONG_PAYEE)), "payee")
    _expect(client.post(path, headers=headers, json=_act(site, amount_cents=-3)), "amount_cents")
    _expect(client.post(path, headers=headers, json=_act(site, amount_cents=18.473)), "amount_cents")
    _empty(client, headers, path)


def test_act_approves_the_saved_bill(monkeypatch, tmp_path):
    client, headers = _desk(monkeypatch, tmp_path)
    site = "https://pay.shimo.example/desk"
    saved = client.post("/api/records", headers=headers, json=_record(site))
    assert saved.status_code == 200, str(saved.status_code)
    approved = client.post("/api/bills/" + BILL + "/act", headers=headers, json=_act(site))
    assert approved.status_code == 200, str(approved.status_code)
    assert approved.json()["ok"] is True
    import server
    me = client.get("/api/me", headers=headers).json()
    actions = [
        row["action"]
        for row in server.app.state.box.db.activity(me["business_id"])
        if row["target"] == BILL and row["action"] == "bill_approve"
    ]
    assert actions == ["bill_approve"]


def test_run_rejects_the_new_bad_shapes(monkeypatch, tmp_path):
    client, headers = _desk(monkeypatch, tmp_path)
    site = "https://pay.shimo.example/desk"
    _expect(client.post("/api/runs", headers=headers, json=_run(site, amount_cents=True)), "amount_cents")
    _expect(client.post("/api/runs", headers=headers, json=_run(site, spare_tag="lane")), "spare_tag")
    _expect(client.post("/api/runs", headers=headers, json=_run(site, rev=3)), "rev")
    _expect(client.post("/api/runs", headers=headers, json=_run(site, payee=LONG_PAYEE)), "payee")
    _expect(client.post("/api/runs", headers=headers, json=_run(site, amount_cents=-3)), "amount_cents")
    _expect(client.post("/api/runs", headers=headers, json=_run(site, amount_cents=18.473)), "amount_cents")
    _empty(client, headers, "/api/runs")


def _port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _serve(app, port):
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", access_log=False)
    server = uvicorn.Server(config)
    server.install_signal_handlers = lambda: None
    threading.Thread(target=server.run, name="ab-o2a-browser", daemon=True).start()
    return server


def _wait(url):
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
    raise RuntimeError("browser not up " + last)


def test_run_starts_for_the_new_bill(monkeypatch, tmp_path):
    from betty_browser.server import app as browser_app
    from sample_biller.site import app as biller_app

    monkeypatch.setenv("BROWSER_DRIVER", "html")
    monkeypatch.setenv("BROWSER_TOKEN", "test-browser-token")
    import betty_browser.server as browser_gate
    monkeypatch.setattr(browser_gate, "_driver_name", lambda: "html")
    browser_port = _port()
    biller_port = _port()
    servers = [_serve(browser_app, browser_port), _serve(biller_app, biller_port)]
    try:
        _wait(f"http://127.0.0.1:{browser_port}/health")
        site = f"http://127.0.0.1:{biller_port}/"
        client, headers = _desk(
            monkeypatch,
            tmp_path,
            mode="demo",
            BETTY_AI="mock",
            BROWSER_URL=f"http://127.0.0.1:{browser_port}",
            BROWSER_TOKEN="test-browser-token",  # noqa: S106  this stand-in is not a credential
            BROWSER_DRIVER="html",
            SAMPLE_BILLER_HOST="127.0.0.1",
            SAMPLE_BILLER_ORIGIN=f"http://127.0.0.1:{biller_port}",
            ALLOWED_HOSTS="127.0.0.1",
        )
        saved = client.post("/api/records", headers=headers, json=_record(site))
        assert saved.status_code == 200, str(saved.status_code)
        approved = client.post("/api/bills/" + BILL + "/act", headers=headers, json=_act(site))
        assert approved.status_code == 200, str(approved.status_code)
        started = client.post("/api/runs", headers=headers, json=_run(
            site,
            login={"username": SAMPLE_USERNAME, "password": SAMPLE_PASSWORD},
        ))
        if started.status_code != 200:
            detail = ""
            try:
                detail = str(started.json().get("detail") or "")
            except (ValueError, AttributeError):
                detail = ""
            raise AssertionError("run " + str(started.status_code) + " " + detail[:180])
        run_id = started.json()["id"]
        assert run_id
        rows = client.get("/api/runs", headers=headers).json()["runs"]
        assert any(row["id"] == run_id for row in rows)
        client.post("/api/runs/" + run_id + "/cancel", headers=headers)
    finally:
        for server in servers:
            server.should_exit = True


def test_invite_and_role_use_the_models(monkeypatch, tmp_path):
    client, headers = _desk(monkeypatch, tmp_path)
    person = Account.create()
    valid = {"wallet": person.address, "payment_pin": PIN, "role": "approver"}
    _expect(client.post("/api/members/invite", headers=headers, json={**valid, "wallet": 7}), "wallet")
    _expect(client.post("/api/members/invite", headers=headers, json={**valid, "spare_tag": "lane"}), "spare_tag")
    _expect(client.post("/api/members/invite", headers=headers, json={**valid, "rev": 3}), "rev")
    _expect(
        client.post("/api/members/invite", headers=headers, json={**valid, "wallet": "a" * 420}),
        "wallet",
    )
    _empty(client, headers, "/api/members/invite")
    invited = client.post("/api/members/invite", headers=headers, json=valid)
    if invited.status_code != 200:
        raise AssertionError("invite " + str(invited.status_code))
    member_id = invited.json()["id"]
    assert member_id and invited.json()["business_id"]
    role_path = "/api/members/" + member_id + "/role"
    _expect(client.post(role_path, headers=headers, json={"payment_pin": PIN, "role": 2}), "role")
    _expect(client.post(role_path, headers=headers, json={"payment_pin": PIN, "role": "owner", "spare_tag": "lane"}), "spare_tag")
    _expect(client.post(role_path, headers=headers, json={"payment_pin": PIN, "role": "owner", "writer": "desk"}), "writer")
    _empty(client, headers, role_path)
    changed = client.post(role_path, headers=headers, json={"payment_pin": PIN, "role": "owner"})
    assert changed.status_code == 200, str(changed.status_code)
    assert changed.json()["ok"] is True
    people = client.get("/api/team", headers=headers).json()["members"]
    role = next(person_row["role"] for person_row in people if person_row["id"] == member_id)
    assert role == "owner"


def test_partner_keeps_the_new_payee(monkeypatch, tmp_path):
    client, headers = _desk(monkeypatch, tmp_path)
    valid = {"name": PAYEE, "vendor_id": VENDOR, "vendor_name": PAYEE}
    _expect(client.post("/api/agents/partners", headers=headers, json={**valid, "name": 7}), "name")
    _expect(client.post("/api/agents/partners", headers=headers, json={**valid, "spare_tag": "lane"}), "spare_tag")
    _expect(client.post("/api/agents/partners", headers=headers, json={**valid, "rev": 3}), "rev")
    _expect(client.post("/api/agents/partners", headers=headers, json={**valid, "name": "n" * 1200}), "name")
    _empty(client, headers, "/api/agents/partners")
    saved = client.post("/api/agents/partners", headers=headers, json=valid)
    if saved.status_code != 200:
        raise AssertionError("partner " + str(saved.status_code))
    partner = saved.json()["partner"]
    assert partner["name"] == PAYEE
    assert partner["vendor_name"] == PAYEE
    assert partner["vendor_id"] == VENDOR
    assert isinstance(saved.json()["key"], str) and len(saved.json()["key"]) > 16


def test_agent_settings_reject_a_bad_cap(monkeypatch, tmp_path):
    client, headers = _desk(monkeypatch, tmp_path)
    path = "/api/agents/settings"
    valid = {"truck_check": False, "outside_on": True, "daily_cap_cents": 7}
    _expect(client.post(path, headers=headers, json={**valid, "daily_cap_cents": True}), "daily_cap_cents")
    _expect(client.post(path, headers=headers, json={**valid, "spare_tag": "lane"}), "spare_tag")
    _expect(client.post(path, headers=headers, json={**valid, "rev": 3}), "rev")
    _expect(client.post(path, headers=headers, json={**valid, "daily_cap_cents": -4}), "daily_cap_cents")
    _expect(client.post(path, headers=headers, json={**valid, "daily_cap_cents": 1.255}), "daily_cap_cents")
    _empty(client, headers, path)
    saved = client.post(path, headers=headers, json=valid)
    assert saved.status_code == 200, str(saved.status_code)
    assert saved.json()["daily_cap_cents"] == 7
    assert saved.json()["outside_on"] == 1


def test_calendar_limit_and_reminders(monkeypatch, tmp_path):
    client, headers = _desk(monkeypatch, tmp_path)
    calendar = {"pay_lead_days": 4, "payby": True, "due": False, "overdue": True, "event": False}
    _expect(client.post("/api/settings/calendar", headers=headers, json={**calendar, "pay_lead_days": "4"}), "pay_lead_days")
    _expect(client.post("/api/settings/calendar", headers=headers, json={**calendar, "spare_tag": "lane"}), "spare_tag")
    _expect(client.post("/api/settings/calendar", headers=headers, json={**calendar, "rev": 3}), "rev")
    _empty(client, headers, "/api/settings/calendar")
    saved_days = client.post("/api/settings/calendar", headers=headers, json=calendar)
    assert saved_days.status_code == 200, str(saved_days.status_code)
    assert saved_days.json()["pay_lead_days"] == 4
    assert saved_days.json()["reminders"]["due"] is False
    me = client.get("/api/me", headers=headers).json()
    assert me["pay_lead_days"] == 4

    limit = {"payment_pin": PIN, "cents": 6400}
    _expect(client.post("/api/settings/limit", headers=headers, json={**limit, "cents": True}), "cents")
    _expect(client.post("/api/settings/limit", headers=headers, json={**limit, "spare_tag": "lane"}), "spare_tag")
    _expect(client.post("/api/settings/limit", headers=headers, json={**limit, "writer": "desk"}), "writer")
    _expect(client.post("/api/settings/limit", headers=headers, json={**limit, "cents": -8}), "cents")
    _expect(client.post("/api/settings/limit", headers=headers, json={**limit, "cents": 6.125}), "cents")
    _empty(client, headers, "/api/settings/limit")
    saved_limit = client.post("/api/settings/limit", headers=headers, json=limit)
    assert saved_limit.status_code == 200, str(saved_limit.status_code)
    assert saved_limit.json()["cents"] == 6400
    assert client.get("/api/me", headers=headers).json()["spending_limit_cents"] == 6400

    when = time.time() + 3 * 86400
    reminder = {"items": [{"epoch": when, "kind": "event"}]}
    _expect(client.post("/api/reminders", headers=headers, json={"items": "nope"}), "items")
    _expect(client.post("/api/reminders", headers=headers, json={**reminder, "spare_tag": "lane"}), "spare_tag")
    _expect(client.post("/api/reminders", headers=headers, json={**reminder, "rev": 3}), "rev")
    _expect(client.post("/api/reminders", headers=headers, json={"epochs": [1] * 10000}), "epochs")
    _empty(client, headers, "/api/reminders")
    saved_reminders = client.post("/api/reminders", headers=headers, json=reminder)
    assert saved_reminders.status_code == 200, str(saved_reminders.status_code)
    assert saved_reminders.json()["ok"] is True
    assert saved_reminders.json()["saved"] == 1
