"""A demo company cannot get a real payee or open an outside address."""

import ast
import importlib.util
import socket
from pathlib import Path

import httpx
import pytest
from eth_account import Account

import demopolicy
import demopractice
import outbound
from agents_a2a import lookup_usdot
from db import now_iso

ROOT = Path(__file__).resolve().parents[1]
_SKIP = {"tests", "__pycache__", ".git"}
_MONEY = {
    "prepare_lcai",
    "quote_for",
    "settle_for",
    "claim_lcai",
    "apply_lcai_verdict",
    "read_card",
    "add_agent",
}
_ROUTES = {
    "/api/agents/lcai/prepare": "prepare_lcai",
    "/api/agents/lcai/record": "claim_lcai",
    "/api/agents/outside/card": "read_card",
    "/api/agents/outside": "add_agent",
    "/api/agents/outside/quote": "quote_for",
    "/api/agents/outside/settle": "settle_for",
}

_spec = importlib.util.spec_from_file_location("betty_policy_api", Path(__file__).with_name("test_api.py"))
_api = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_api)
_fresh = _api._fresh
_sign_in = _api._sign_in
_agree_and_pin = _api._agree_and_pin

_spec2 = importlib.util.spec_from_file_location("betty_policy_a2a", Path(__file__).with_name("test_agents_a2a.py"))
_a2a = importlib.util.module_from_spec(_spec2)
_spec2.loader.exec_module(_a2a)


class _Sent(httpx.BaseTransport):
    def __init__(self):
        self.urls = []

    def handle_request(self, request):
        self.urls.append(str(request.url))
        if request.url.path == "/start":
            return httpx.Response(302, headers={"location": "https://other.example/gone"})
        return httpx.Response(200, json={"ok": True})


def _public(host, port, family, socktype):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 0))]


def _py_files():
    for path in ROOT.rglob("*.py"):
        if any(part in _SKIP for part in path.parts):
            continue
        yield path


def _functions(tree):
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            yield node


def _called(fn):
    names = set()
    for node in ast.walk(fn):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Name):
            names.add(func.id)
        elif isinstance(func, ast.Attribute):
            names.add(func.attr)
    return names


def _send_calls(tree):
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        if node.func.attr != "send" or not isinstance(node.func.value, ast.Name):
            continue
        if node.func.value.id == "outbound":
            found.append(node)
    return found


def _mode_keyword(call):
    for keyword in call.keywords:
        if keyword.arg == "mode" and not isinstance(keyword.value, ast.Constant):
            return True
    return False


def _route_path(fn):
    for dec in fn.decorator_list:
        if not isinstance(dec, ast.Call) or not dec.args:
            continue
        if not isinstance(dec.args[0], ast.Constant) or not isinstance(dec.args[0].value, str):
            continue
        target = dec.func
        if isinstance(target, ast.Attribute) and target.attr in {"get", "post", "put", "delete", "patch"}:
            return dec.args[0].value
    return ""


def test_a_demo_refuses_real_money_and_outside_addresses(monkeypatch):
    with pytest.raises(demopolicy.PolicyError):
        demopolicy.require_real_money("demo")
    demopolicy.require_real_money("self-hosted")
    assert demopolicy.money_is_real("self-hosted") is True
    assert demopolicy.money_is_real("demo") is False
    monkeypatch.setenv("BETTY_MODE", "demo")
    assert demopolicy.money_is_real(None) is False
    assert demopolicy.address_allowed(None, "https://biller.test/bill") is False
    monkeypatch.setenv("SAMPLE_BILLER_HOST", "biller.test")
    monkeypatch.setenv("SAMPLE_BILLER_ORIGIN", "https://origin.test")
    monkeypatch.setenv("SUPPLIER_PUBLIC_URL", "https://supplier.test/desk")
    assert demopolicy.address_allowed(None, "https://biller.test/bill") is False
    assert demopolicy.address_allowed("demo", "https://biller.test/bill") is True
    assert demopolicy.address_allowed("demo", "https://origin.test/onboarding") is True
    assert demopolicy.address_allowed("demo", "https://supplier.test/a2a") is True
    assert demopolicy.address_allowed("demo", "https://rpc.mainnet.lightchain.ai/") is True
    assert demopolicy.address_allowed("demo", "https://lightscan.app/api/v2/transactions/abc") is True
    assert demopolicy.address_allowed("demo", "https://fcm.googleapis.com/fcm/send/abc") is True
    assert demopolicy.address_allowed("demo", "https://updates.push.services.mozilla.com/wpush/abc") is True
    assert demopolicy.address_allowed("demo", "https://web.push.apple.com/a") is True
    assert demopolicy.address_allowed("demo", "https://desk.notify.windows.com/a") is True
    assert demopolicy.address_allowed("demo", "https://note.push.apple.com/a") is True
    assert demopolicy.address_allowed("demo", "https://notify.windows.com/a") is False
    assert demopolicy.address_allowed("demo", "https://push.apple.com/a") is False
    assert demopolicy.address_allowed("demo", "https://other.example/card") is False
    assert demopolicy.address_allowed("self-hosted", "https://other.example/card") is True
    assert demopolicy.demo_pay_block("demo", "biller.test", "biller.test") == ""
    assert demopolicy.demo_pay_block("demo", "other.example", "biller.test") == "Demo mode can only pay the sample biller."
    assert demopolicy.demo_pay_block("demo", "other.example", "") == "The sample biller is off."
    assert demopolicy.demo_pay_block("self-hosted", "other.example", "") == ""


def test_an_earlier_sample_site_can_still_be_paid(monkeypatch):
    import forms

    monkeypatch.setenv("SAMPLE_BILLER_HOST", "pay.agentbetty.win")
    monkeypatch.setenv("SAMPLE_BILLER_ALSO", "earlier-sample.test")
    assert demopolicy.demo_pay_block("demo", "earlier-sample.test", "pay.agentbetty.win") == ""
    assert demopolicy.demo_pay_block("demo", "pay.agentbetty.win", "pay.agentbetty.win") == ""
    assert demopolicy.demo_pay_block("demo", "agentbetty.win", "pay.agentbetty.win") == "Demo mode can only pay the sample biller."
    assert demopolicy.address_allowed("demo", "https://earlier-sample.test/onboarding") is True
    assert demopolicy.address_allowed("demo", "https://agentbetty.win/onboarding") is False
    with pytest.raises(forms.FormError) as kept:
        forms._reject_before_open({
            "url": "https://earlier-sample.test/onboarding",
            "mode": "demo",
            "sample_host": "pay.agentbetty.win",
        })
    assert "sample form" not in kept.value.message
    with pytest.raises(forms.FormError) as refused:
        forms._reject_before_open({
            "url": "https://agentbetty.win/onboarding",
            "mode": "demo",
            "sample_host": "pay.agentbetty.win",
        })
    assert refused.value.message == "The demo can only fill the sample form."


def test_send_checks_the_address_again_after_a_redirect(monkeypatch):
    monkeypatch.setenv("SAMPLE_BILLER_HOST", "biller.test")
    sent = _Sent()
    with pytest.raises(outbound.OutboundError):
        outbound.send("GET", "https://other.example/card", transport=sent, resolve=_public, mode="demo")
    assert sent.urls == []
    hopped = _Sent()
    with pytest.raises(outbound.OutboundError):
        outbound.send("GET", "https://biller.test/start", transport=hopped, resolve=_public, mode="demo")
    assert hopped.urls == ["https://biller.test/start"]
    assert all("other.example" not in url for url in hopped.urls)
    monkeypatch.setenv("BETTY_MODE", "demo")
    missed = _Sent()
    with pytest.raises(outbound.OutboundError):
        outbound.send("GET", "https://biller.test/card", transport=missed, resolve=_public)
    assert missed.urls == []
    opened = _Sent()
    response = outbound.send(
        "GET", "https://agent.example/card", transport=opened, resolve=_public, mode="self-hosted",
    )
    assert response.status_code == 200
    assert opened.urls == ["https://agent.example/card"]


def test_a_demo_does_not_push_a_receipt_to_an_outside_address(monkeypatch):
    sent = []
    monkeypatch.setattr("outside_agent.send_a2a", lambda url, payload, version, mode=None: sent.append(url))
    from agents_a2a import _push_receipt

    _push_receipt(
        None,
        {"id": "ag-1", "reply_to": "https://supplier.example/a2a", "invoice_number": "INV-1", "amount_cents": 100},
        "demo",
    )
    assert sent == []


def test_the_truck_check_does_not_call_out_in_a_demo():
    seen = []

    def transport(payload):
        seen.append(payload)
        return {}

    refused = lookup_usdot("1002003", transport=transport, mode="demo")
    assert seen == []
    assert refused.get("display") == demopractice.SAMPLE_CARRIER_OTHER
    assert refused.get("failed") is not True
    allowed = lookup_usdot("1002003", transport=transport, mode="self-hosted")
    assert seen


def test_code_lists_every_route_and_every_send(monkeypatch):
    del monkeypatch
    sends = []
    routes = {}
    guarded = set()
    mode_passed = set()
    for path in _py_files():
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for call in _send_calls(tree):
            sends.append((path.name, call.lineno))
            assert _mode_keyword(call), f"{path.name}:{call.lineno} reaches an address without the policy"
        for fn in _functions(tree):
            names = _called(fn)
            if "require_real_money" in names:
                guarded.add(fn.name)
            if "address_allowed" in names:
                guarded.add(fn.name)
            route = _route_path(fn)
            if route:
                routes[route] = names
            for node in ast.walk(fn):
                if not isinstance(node, ast.Call):
                    continue
                func = node.func
                called = ""
                if isinstance(func, ast.Name):
                    called = func.id
                elif isinstance(func, ast.Attribute):
                    called = func.attr
                if called in {"fetch_calendar", "lookup_usdot"} and _mode_keyword(node):
                    mode_passed.add(fn.name)
    assert len(sends) >= 6
    assert len(routes) >= 20
    missing = _MONEY - guarded
    assert not missing, sorted(missing)
    for path, name in _ROUTES.items():
        assert path in routes, path
        assert name in routes[path], path
        assert name in guarded, name
    assert "calendar_fetch" in mode_passed
    assert "_maybe_truck" in mode_passed
    assert "lookup_usdot" in guarded
    assert "_push_receipt" in guarded
    source = (ROOT / "extension" / "guard.js").read_text(encoding="utf-8")
    assert "ctx.demo" in source
    assert "sampleHost" in source
    assert "demo_host" in source


def _demo(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="demo")
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    return client, headers


def _detail(response):
    body = response.json()
    return str(body.get("detail") or "")


def test_demo_routes_refuse_even_when_the_company_already_turned_them_on(monkeypatch, tmp_path):
    client, headers = _demo(monkeypatch, tmp_path)
    pin = _agree_and_pin.__defaults__[0]
    import server

    database = server.app.state.box.db
    business_id = client.get("/api/me", headers=headers).json()["business_id"]
    saved = client.post(
        "/api/agents/settings",
        headers=headers,
        json={"truck_check": True, "outside_on": True, "daily_cap_cents": 5},
    )
    assert saved.status_code == 200, saved.status_code
    with database.lock:
        database.conn.execute(
            """INSERT INTO outside_agents(id, business_id, card_url, name, skill_id, skill_name, call_cap_cents, created_at)
               VALUES(?,?,?,?,?,?,?,?)""",
            ("oa-already", business_id, "https://already.example/card.json", "Already", "check", "Check", 5, now_iso()),
        )
        database.conn.commit()
    card = client.post(
        "/api/agents/outside/card",
        headers=headers,
        json={"card_url": "https://already.example/card.json"},
    )
    added = client.post(
        "/api/agents/outside",
        headers=headers,
        json={"card_url": "https://already.example/card.json", "skill_id": "check", "call_cap_cents": 2},
    )
    quoted = client.post(
        "/api/agents/outside/quote",
        headers=headers,
        json={"agent_id": "oa-already", "bill_id": "", "text": "Count the sample crates.", "payment_pin": pin},
    )
    settled = client.post(
        "/api/agents/outside/settle",
        headers=headers,
        json={"quote_id": "oq-already", "payment": "practice-payment-body", "payment_pin": pin},
    )
    for response in (card, added):
        assert response.status_code == 400
        assert _detail(response) == demopractice.ADD_REFUSAL
        assert "already.example" not in response.text
        assert "payTo" not in response.text
        assert "value_wei" not in response.text
    assert quoted.status_code == 200, quoted.text
    quoted_body = quoted.json()
    assert quoted_body.get("practice") is True
    assert quoted_body.get("price") == "Practice"
    assert quoted_body.get("payee") == ""
    assert "accept" not in quoted_body
    assert "Practice" in str(quoted_body.get("answer") or "")
    assert "already.example" not in quoted.text
    assert "payTo" not in quoted.text
    assert "value_wei" not in quoted.text
    assert settled.status_code == 400
    assert "no longer here" in _detail(settled)
    assert "already.example" not in settled.text
    assert "payTo" not in settled.text
    assert "value_wei" not in settled.text

    address = Account.create().address
    key, _partner_id = _a2a._partner(client, headers, lcai_address=address)
    note = (
        f"INVOICE NO: CEDAR-77\nFROM: Northpier Dairy Co-op\nPay to: {address}\n"
        "Amount due 2 LCAI"
    )
    reply = _a2a._reply(_a2a._send(client, key, note))
    assert "filed" in reply.lower()
    assert demopractice.DEMO_NOTE in reply
    bill = client.get("/api/agents/inbox", headers=headers).json()["bills"][0]
    assert "sample" in bill["flags"]
    approved = _a2a._approve_agent(client, headers, bill)
    assert approved.status_code == 200, approved.status_code
    prepared = client.post(
        "/api/agents/lcai/prepare",
        headers=headers,
        json={"bill_id": bill["id"], "payment_pin": pin},
    )
    recorded = client.post(
        "/api/agents/lcai/record",
        headers=headers,
        json={"bill_id": bill["id"], "payment_pin": pin, "tx_hash": "0x" + "e3" * 32},
    )
    for response in (prepared, recorded):
        assert response.status_code == 200, response.text
        assert response.json().get("practice") is True
        assert "value_wei" not in response.text
        assert "payTo" not in response.text
        assert address.lower() not in response.text.lower()
    assert prepared.json().get("to") is None
    assert recorded.json().get("status") == "Practice"
    assert recorded.json().get("tx_hash") == ""
    stored_bill = database._one("SELECT status, tx_hash FROM agent_bills WHERE id=?", (bill["id"],))
    assert stored_bill["status"] == "Practice"
    assert stored_bill["tx_hash"] == ""

    def boom(*_args, **_kwargs):
        raise AssertionError("name lookup")

    monkeypatch.setattr(socket, "getaddrinfo", boom)
    fetched = client.post(
        "/api/calendar/fetch",
        headers=headers,
        json={"url": "https://calendar.example/feed.ics"},
    )
    assert fetched.status_code == 200, fetched.text
    fetched_body = fetched.json()
    assert fetched_body.get("practice") is True
    assert any("Practice" in str(event.get("title") or "") for event in fetched_body.get("events") or [])
    assert "calendar.example" not in fetched.text
