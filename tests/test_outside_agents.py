"""Outside agents. One client, one quote shape, no payment without the stored quote."""

import base64
import importlib.util
import json
import time
from pathlib import Path

import outside_agent
from outside_agent import (
    NO_PRICE,
    build_rpc,
    check_accept,
    message_parts,
    pick_accept,
    pick_interface,
    read_quote,
    stated_price_cents,
)

_spec = importlib.util.spec_from_file_location("betty_test_api", Path(__file__).with_name("test_api.py"))
_api = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_api)
_fresh = _api._fresh
_sign_in = _api._sign_in
_agree_and_pin = _api._agree_and_pin

_spec2 = importlib.util.spec_from_file_location("betty_test_a2a", Path(__file__).with_name("test_agents_a2a.py"))
_a2a = importlib.util.module_from_spec(_spec2)
_spec2.loader.exec_module(_a2a)
_partner = _a2a._partner
_send = _a2a._send

PIN = "482913"
CARD = "https://example.com/.well-known/agent-card.json"
A2A = "https://example.com/a2a"
PAGE = "https://example.com/verify/item"
USDC = "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913"
PAY_TO = "0x" + "ab" * 20
PAYER = "0x" + "cd" * 20
OTHER = "0x" + "ef" * 20
TX = "0x" + "12" * 32
TX2 = "0x" + "34" * 32
EXT = "https://example.com/specs/a2a-x402/v0.2"
TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
AUTH_USED = "0x98de503528ee59b575ef0c0a2576a82497bfc029a5685b209e9ec333479b10a5"
NONCE = "0x" + "bb" * 32


def _b64(obj) -> str:
    return base64.b64encode(json.dumps(obj).encode()).decode()


def _accept(amount="20000", network="eip155:8453", asset=USDC, pay_to=PAY_TO, scheme="exact", timeout=300, name="USD Coin", version="2", field="maxAmountRequired"):
    body = {
        "scheme": scheme,
        "network": network,
        "asset": asset,
        "payTo": pay_to,
        "maxTimeoutSeconds": timeout,
        "extra": {"name": name, "version": version},
    }
    body[field] = str(amount)
    return body


def _card(version="both", extension=True, description="Review the draft. The price is $0.02.", modes=None, examples=None, skill_id="check", skill_name="Check"):
    interfaces = []
    if version in {"both", "1.0"}:
        interfaces.append({"url": A2A, "protocolVersion": "1.0"})
    if version in {"both", "0.3"}:
        interfaces.append({"url": A2A, "protocolVersion": "0.3"})
    card = {
        "name": "Sample Checker",
        "url": A2A,
        "protocolVersion": "0.3.0",
        "supportedInterfaces": interfaces,
        "skills": [{
            "id": skill_id,
            "name": skill_name,
            "description": description,
            "inputModes": modes or ["text/plain", "application/json"],
            "examples": examples if examples is not None else ["Or send the draft as plain text"],
        }],
    }
    if extension:
        card["capabilities"] = {"extensions": [{"uri": EXT, "required": False}]}
    return card


def _inband(accepts, state="input-required", task_id="task-1"):
    return {
        "jsonrpc": "2.0",
        "id": "1",
        "result": {"task": {
            "id": task_id,
            "status": {
                "state": state,
                "message": {
                    "parts": [{"text": "Payment is required."}],
                    "metadata": {
                        "x402.payment.status": "payment-required",
                        "x402.payment.required": {"x402Version": 1, "accepts": accepts},
                    },
                },
            },
        }},
    }


def _done(answer, tx=""):
    meta = {}
    if tx:
        meta["x402.payment.receipts"] = [{"transaction": tx}]
    return {
        "status": 200,
        "headers": {},
        "body": {"result": {"task": {
            "id": "task-1",
            "status": {
                "state": "completed",
                "message": {"parts": [{"text": answer}], "metadata": meta},
            },
        }}},
    }


def _topic(addr: str) -> str:
    return "0x" + addr.lower().replace("0x", "").rjust(64, "0")


def _log(payer, pay_to, atomic, tx=TX):
    return {
        "address": USDC,
        "topics": [TRANSFER, _topic(payer), _topic(pay_to)],
        "data": hex(int(atomic)),
        "transactionHash": tx,
    }


def _auth_log(payer, nonce=NONCE, tx=TX):
    return {
        "address": USDC,
        "topics": [AUTH_USED, _topic(payer), nonce],
        "data": "0x",
        "transactionHash": tx,
    }


def _receipt(payer=PAYER, pay_to=PAY_TO, atomic=20000, status="0x1", tx=TX, nonce=NONCE):
    return {"status": status, "transactionHash": tx, "logs": [_log(payer, pay_to, atomic, tx), _auth_log(payer, nonce, tx)]}


def _payment(payer=PAYER, to=PAY_TO, value=20000, nonce=None) -> str:
    return _b64({
        "x402Version": 1,
        "scheme": "exact",
        "network": "eip155:8453",
        "payload": {
            "signature": "0x" + "aa" * 65,
            "authorization": {
                "from": payer,
                "to": to,
                "value": str(value),
                "validAfter": "0",
                "validBefore": "9999999999",
                "nonce": nonce or NONCE,
            },
        },
    })


class World:
    def __init__(self):
        self.calls = []
        self.card = _card()
        self.quote = {"status": 200, "headers": {}, "body": _inband([_accept()])}
        self.settle = _done("The tax line is 8.01, not 8.10.", TX)
        self.page = None
        self.receipt = _receipt()
        self.block = hex(5000)
        self.logs = []

    def __call__(self, request):
        self.calls.append({
            "url": request.get("url"),
            "method": request.get("method"),
            "json": request.get("json"),
            "headers": dict(request.get("headers") or {}),
        })
        body = request.get("json")
        headers = {str(key).upper() for key in (request.get("headers") or {})}
        if isinstance(body, dict) and str(body.get("method") or "").startswith("eth_"):
            return self._rpc(body)
        if "PAYMENT-SIGNATURE" in headers or "X-PAYMENT" in headers:
            return self.settle
        blob = json.dumps(body) if body is not None else ""
        if "payment-submitted" in blob:
            return self.settle
        if request.get("method") == "GET" and request.get("url") == CARD:
            return {"status": 200, "headers": {}, "body": self.card}
        if request.get("method") == "GET":
            return self.page or {"status": 404, "headers": {}, "body": {}}
        return self.quote

    def _rpc(self, body):
        name = body.get("method")
        if name == "eth_blockNumber":
            return {"status": 200, "headers": {}, "body": {"result": self.block}}
        if name == "eth_getLogs":
            return {"status": 200, "headers": {}, "body": {"result": self.logs}}
        if name == "eth_getTransactionReceipt":
            return {"status": 200, "headers": {}, "body": {"result": self.receipt}}
        return {"status": 200, "headers": {}, "body": {"error": {"message": "unknown"}}}


def _install(monkeypatch, world):
    monkeypatch.setattr(outside_agent, "exchange", world)


def _owner(monkeypatch, tmp_path, mode="self-hosted"):
    client = _fresh(monkeypatch, tmp_path, mode=mode)
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    return client, headers


def _on(client, headers, daily=25):
    saved = client.post("/api/agents/settings", headers=headers, json={"truck_check": False, "outside_on": True, "daily_cap_cents": daily})
    assert saved.status_code == 200, saved.text
    return saved.json()


def _add(client, headers, skill="check", cap=5):
    added = client.post("/api/agents/outside", headers=headers, json={"card_url": CARD, "skill_id": skill, "call_cap_cents": cap})
    assert added.status_code == 200, added.text
    return added.json()["agent"]


def _named(client, headers) -> None:
    me = client.get("/api/me", headers=headers)
    if me.status_code != 200 or me.json().get("mode") == "demo":
        return
    from tests.test_s5 import mark_finished
    mark_finished(client, headers)


def _quote(client, headers, agent_id, text="Invoice INV-2207. Sample Office Supply Co. Total 141.60", bill_id="", pin=PIN):
    _named(client, headers)
    body = {"agent_id": agent_id, "bill_id": bill_id, "text": text}
    if pin is not None:
        body["payment_pin"] = pin
    return client.post("/api/agents/outside/quote", headers=headers, json=body)


def _settle(client, headers, quote_id, accept, payment=None, bill_id="", pin=PIN, **echo):
    body = {
        "quote_id": quote_id,
        "payment": payment if payment is not None else _payment(value=int(accept.get("maxAmountRequired") or accept.get("amount") or 0)),
        "network": echo.get("network", accept.get("network")),
        "asset": echo.get("asset", accept.get("asset")),
        "payTo": echo.get("payTo", accept.get("payTo")),
        "amount": echo.get("amount", accept.get("maxAmountRequired") or accept.get("amount")),
    }
    if pin is not None:
        body["payment_pin"] = pin
    _named(client, headers)
    return client.post("/api/agents/outside/settle", headers=headers, json=body)


def _ready(monkeypatch, tmp_path, world=None, daily=25, cap=5):
    world = world or World()
    _install(monkeypatch, world)
    client, headers = _owner(monkeypatch, tmp_path)
    _on(client, headers, daily)
    agent = _add(client, headers, cap=cap)
    return client, headers, world, agent


def _pays(client, headers):
    return client.get("/api/agents/partners", headers=headers).json()["outside_pays"]


def _paid_rows(client, headers):
    rows = client.get("/api/activity", headers=headers).json()["entries"]
    return [row for row in rows if row["action"] == "outside_agent_paid"]


def _a2a_calls(world):
    return [call for call in world.calls if call["url"] == A2A]


def test_inband_quote_keeps_the_task():
    quoted = read_quote(200, {}, _inband([_accept()], task_id="task-9"))
    assert quoted["form"] == "in-band"
    assert quoted["task_id"] == "task-9"
    assert quoted["accepts"][0]["payTo"] == PAY_TO


def test_v2_header_quote():
    required = {"x402Version": 2, "accepts": [_accept(field="amount")]}
    quoted = read_quote(402, {"PAYMENT-REQUIRED": _b64(required)}, {})
    assert quoted["form"] == "v2"
    assert quoted["accepts"][0]["amount"] == "20000"


def test_v1_body_quote():
    quoted = read_quote(402, {}, {"x402Version": 1, "accepts": [_accept()]})
    assert quoted["form"] == "v1"
    assert quoted["accepts"][0]["maxAmountRequired"] == "20000"


def test_card_with_only_03_is_spoken_as_03():
    chosen = pick_interface(_card(version="0.3"))
    assert chosen == {"url": A2A, "version": "0.3"}
    payload = build_rpc("0.3", "hello", metadata={"skill": "check"})
    assert payload["method"] == "message/send"
    assert payload["params"]["message"]["role"] == "user"
    assert payload["params"]["message"]["parts"][0] == {"kind": "text", "text": "hello"}


def test_card_with_both_versions_prefers_10():
    chosen = pick_interface(_card(version="both"))
    assert chosen["version"] == "1.0"
    payload = build_rpc("1.0", "", {"note": "hello"})
    assert payload["method"] == "SendMessage"
    assert payload["params"]["message"]["role"] == "ROLE_USER"
    assert payload["params"]["message"]["parts"] == [{"data": {"note": "hello"}}]


def test_receipt_push_stays_the_agent_role():
    payload = build_rpc("1.0", "Paid.", role="ROLE_AGENT")
    assert payload["params"]["message"]["role"] == "ROLE_AGENT"


def test_extension_header_is_copied_from_the_card(monkeypatch, tmp_path):
    client, headers, world, agent = _ready(monkeypatch, tmp_path)
    quoted = _quote(client, headers, agent["id"])
    assert quoted.status_code == 200, quoted.text
    sent = _a2a_calls(world)[-1]
    assert sent["headers"]["A2A-Extensions"] == EXT
    assert sent["headers"]["X-A2A-Extensions"] == EXT
    assert sent["json"]["method"] == "SendMessage"
    assert sent["json"]["params"]["message"]["metadata"]["skill"] == "check"


def test_card_without_the_extension_sends_no_extension_header(monkeypatch, tmp_path):
    world = World()
    world.card = _card(extension=False)
    client, headers, world, agent = _ready(monkeypatch, tmp_path, world)
    quoted = _quote(client, headers, agent["id"])
    assert quoted.status_code == 200, quoted.text
    sent = _a2a_calls(world)[-1]["headers"]
    assert "A2A-Extensions" not in sent
    assert "X-A2A-Extensions" not in sent


def test_jsonrpc_error_inside_http_200_is_an_error(monkeypatch, tmp_path):
    world = World()
    world.quote = {"status": 200, "headers": {}, "body": {"error": {"code": -32601, "message": "This agent supports message/send"}}}
    client, headers, world, agent = _ready(monkeypatch, tmp_path, world)
    quoted = _quote(client, headers, agent["id"])
    assert quoted.status_code == 400
    assert "The agent returned an error." in quoted.text
    assert "message/send" not in quoted.text
    assert "did not ask" not in quoted.text.lower()
    assert _pays(client, headers) == []


def test_payment_with_no_accepts_says_nothing_was_paid(monkeypatch, tmp_path):
    world = World()
    world.quote = {"status": 200, "headers": {}, "body": _inband([])}
    client, headers, world, agent = _ready(monkeypatch, tmp_path, world)
    quoted = _quote(client, headers, agent["id"])
    assert quoted.status_code == 400
    assert quoted.json()["detail"] == NO_PRICE
    assert _pays(client, headers) == []


def test_base_accept_is_not_the_first_one(monkeypatch, tmp_path):
    world = World()
    other = _accept(network="eip155:1", pay_to=OTHER)
    world.quote = {"status": 200, "headers": {}, "body": _inband([other, _accept()])}
    client, headers, world, agent = _ready(monkeypatch, tmp_path, world)
    quoted = _quote(client, headers, agent["id"])
    assert quoted.status_code == 200, quoted.text
    body = quoted.json()
    assert body["payee"] == PAY_TO
    assert body["network"] == "Base"
    assert body["accept"]["network"] == "eip155:8453"
    assert body["price"] == "0.02"


def test_wrong_network_is_refused(monkeypatch, tmp_path):
    world = World()
    world.quote = {"status": 200, "headers": {}, "body": _inband([_accept(network="eip155:1")])}
    client, headers, _world, agent = _ready(monkeypatch, tmp_path, world)
    quoted = _quote(client, headers, agent["id"])
    assert quoted.status_code == 400
    assert "not on Base" in quoted.text


def test_bare_network_name_base_is_refused():
    chosen, problem = pick_accept([_accept(network="base")])
    assert chosen is None
    assert "not on Base" in problem


def test_wrong_token_is_refused(monkeypatch, tmp_path):
    world = World()
    world.quote = {"status": 200, "headers": {}, "body": _inband([_accept(asset="0x" + "11" * 20)])}
    client, headers, _world, agent = _ready(monkeypatch, tmp_path, world)
    quoted = _quote(client, headers, agent["id"])
    assert quoted.status_code == 400
    assert "not Base USDC" in quoted.text


def test_solana_only_is_refused():
    chosen, problem = pick_accept([_accept(network="solana:mainnet", asset="usdc")])
    assert chosen is None
    assert problem == "This agent is not asking for USDC on Base."


def test_permit2_only_is_refused():
    chosen, problem = pick_accept([_accept(scheme="permit2")])
    assert chosen is None
    assert problem == "This agent wants an approval. Betty does not send that."


def test_amount_over_the_call_cap_is_refused(monkeypatch, tmp_path):
    client, headers, _world, agent = _ready(monkeypatch, tmp_path, cap=1)
    quoted = _quote(client, headers, agent["id"])
    assert quoted.status_code == 400
    assert "per-call cap" in quoted.text
    assert _pays(client, headers) == []


def test_amount_over_the_daily_cap_is_refused(monkeypatch, tmp_path):
    client, headers, _world, agent = _ready(monkeypatch, tmp_path, daily=1)
    quoted = _quote(client, headers, agent["id"])
    assert quoted.status_code == 400
    assert "daily cap" in quoted.text


def test_quote_higher_than_the_card_price_is_refused(monkeypatch, tmp_path):
    world = World()
    world.card = _card(description="Price: $0.01 per call.")
    client, headers, _world, agent = _ready(monkeypatch, tmp_path, world)
    quoted = _quote(client, headers, agent["id"])
    assert quoted.status_code == 400
    assert "higher than the price on the agent card" in quoted.text


def test_addon_dollar_is_not_the_card_price():
    cents = stated_price_cents({"description": "Extra pages are +$0.01 a page. The check is $0.02."})
    assert cents == 2
    assert stated_price_cents({"description": "Price: $0.05 per call"}) == 5


def test_asset_match_ignores_letter_case():
    mixed = _accept(asset=USDC.upper())
    chosen, problem = pick_accept([mixed])
    assert problem == ""
    assert chosen["asset"] == USDC.upper()
    assert check_accept(mixed, 5, 250_000, 2) == ""


def test_missing_sign_name_or_version_is_refused():
    missing = _accept()
    missing["extra"] = {"name": "USD Coin"}
    assert "name and version" in check_accept(missing, 5, 250_000, None)
    blank = _accept(version="")
    assert "name and version" in check_accept(blank, 5, 250_000, None)


def test_bad_timeout_is_refused():
    assert "time limit" in check_accept(_accept(timeout=0), 5, 250_000, None)
    assert "time limit" in check_accept(_accept(timeout=3601), 5, 250_000, None)
    bare = _accept()
    del bare["maxTimeoutSeconds"]
    assert "time limit" in check_accept(bare, 5, 250_000, None)


def test_input_required_uppercase_is_a_quote():
    for state in ("INPUT_REQUIRED", "TASK_STATE_INPUT_REQUIRED"):
        quoted = read_quote(200, {}, _inband([_accept()], state=state))
        assert quoted["form"] == "in-band"


def test_real_result_with_no_payment_pays_nothing(monkeypatch, tmp_path):
    world = World()
    world.quote = {"status": 200, "headers": {}, "body": {"result": {"task": {"id": "t", "status": {"state": "completed", "message": {"parts": [{"text": "No charge."}]}}}}}}
    client, headers, world, agent = _ready(monkeypatch, tmp_path, world)
    before = len(world.calls)
    quoted = _quote(client, headers, agent["id"])
    assert quoted.status_code == 400
    assert "did not ask for a payment" in quoted.text
    assert _pays(client, headers) == []
    assert not any(isinstance(call["json"], dict) and str(call["json"].get("method") or "").startswith("eth_") for call in world.calls[before:])


def test_normal_input_required_is_not_a_payment(monkeypatch, tmp_path):
    world = World()
    world.quote = {"status": 200, "headers": {}, "body": {"result": {"task": {"id": "t", "status": {"state": "input-required", "message": {"parts": [{"text": "Send the draft."}]}}}}}}
    client, headers, _world, agent = _ready(monkeypatch, tmp_path, world)
    quoted = _quote(client, headers, agent["id"])
    assert quoted.status_code == 400
    assert "did not ask for a payment" in quoted.text


def test_03_json_skill_uses_kind_and_one_string_leaf(monkeypatch, tmp_path):
    world = World()
    world.card = _card(
        version="0.3",
        modes=["application/json"],
        examples=['{"skill":"fill","params":{"note":"sample"}}'],
        skill_id="fill",
    )
    _install(monkeypatch, world)
    client, headers = _owner(monkeypatch, tmp_path)
    _on(client, headers)
    agent = _add(client, headers, skill="fill")
    quoted = _quote(client, headers, agent["id"], text="hello there")
    assert quoted.status_code == 200, quoted.text
    assert quoted.json()["text"] == '{"skill":"fill","params":{"note":"hello there"}}'
    part = _a2a_calls(world)[-1]["json"]["params"]["message"]["parts"][0]
    assert part["kind"] == "data"
    assert part["data"]["params"]["note"] == "hello there"


def test_10_json_skill_uses_a_data_part():
    text, data, shown = message_parts(
        {"id": "fill", "inputModes": ["application/json"], "examples": ['{"skill":"fill","params":{"note":"sample"}}']},
        "hello there",
    )
    assert text == ""
    assert data["params"]["note"] == "hello there"
    assert shown == '{"skill":"fill","params":{"note":"hello there"}}'
    payload = build_rpc("1.0", text, data, {"skill": "fill"})
    assert payload["params"]["message"]["parts"] == [{"data": data}]


def test_owner_pasted_json_is_sent_as_itself():
    pasted = '{"skill":"fill","params":{"note":"pasted value"}}'
    _text, data, shown = message_parts(
        {"id": "fill", "inputModes": ["application/json"], "examples": ['{"skill":"fill","params":{"note":"sample"}}']},
        pasted,
    )
    assert data["params"]["note"] == "pasted value"
    assert "pasted value" in shown


def test_quote_without_pin_is_refused(monkeypatch, tmp_path):
    client, headers, world, agent = _ready(monkeypatch, tmp_path)
    before = len(world.calls)
    quoted = _quote(client, headers, agent["id"], pin=None)
    assert quoted.status_code == 400
    assert "payment PIN" in quoted.text
    assert len(world.calls) == before
    assert _pays(client, headers) == []


def test_settle_without_pin_is_refused(monkeypatch, tmp_path):
    client, headers, world, agent = _ready(monkeypatch, tmp_path)
    quoted = _quote(client, headers, agent["id"])
    assert quoted.status_code == 200, quoted.text
    before = len(world.calls)
    settled = _settle(client, headers, quoted.json()["quote_id"], quoted.json()["accept"], pin=None)
    assert settled.status_code == 400
    assert "payment PIN" in settled.text
    assert len(world.calls) == before
    assert _paid_rows(client, headers) == []


def test_outside_send_off_refuses(monkeypatch, tmp_path):
    world = World()
    _install(monkeypatch, world)
    client, headers = _owner(monkeypatch, tmp_path)
    agent = _add(client, headers)
    quoted = _quote(client, headers, agent["id"])
    assert quoted.status_code == 400
    assert "off" in quoted.text
    assert _pays(client, headers) == []


def test_owner_cannot_raise_the_caps(monkeypatch, tmp_path):
    world = World()
    _install(monkeypatch, world)
    client, headers = _owner(monkeypatch, tmp_path)
    high_day = client.post("/api/agents/settings", headers=headers, json={"outside_on": True, "daily_cap_cents": 26})
    assert high_day.status_code == 400
    assert "0.25" in high_day.text
    low_day = client.post("/api/agents/settings", headers=headers, json={"outside_on": True, "daily_cap_cents": 20})
    assert low_day.status_code == 200, low_day.text
    assert low_day.json()["daily_cap_cents"] == 20
    high_call = client.post("/api/agents/outside", headers=headers, json={"card_url": CARD, "skill_id": "check", "call_cap_cents": 6})
    assert high_call.status_code == 400
    assert "0.05" in high_call.text


def test_self_hosted_has_no_seed(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    listed = client.get("/api/agents/partners", headers=headers)
    assert listed.status_code == 200, listed.text
    assert listed.json()["outside_agents"] == []


def test_demo_seeds_once_and_remove_sticks(monkeypatch, tmp_path):
    world = World()
    _install(monkeypatch, world)
    client, headers = _owner(monkeypatch, tmp_path, mode="demo")
    listed = client.get("/api/agents/partners", headers=headers)
    assert listed.status_code == 200, listed.text
    agents = listed.json()["outside_agents"]
    seed = json.loads((Path(__file__).resolve().parents[1] / "seeds" / "demo-outside-agent.json").read_text(encoding="utf-8"))
    assert len(agents) == 1
    assert agents[0]["card_url"] == seed["card_url"]
    assert agents[0]["skill_id"] == seed["skill_id"]
    assert agents[0]["name"] == seed["name"]
    assert world.calls == []
    removed = client.post(f"/api/agents/outside/{agents[0]['id']}/remove", headers=headers)
    assert removed.status_code == 200, removed.text
    again = client.get("/api/agents/partners", headers=headers).json()["outside_agents"]
    assert again == []
    assert world.calls == []


def test_payto_changed_on_settle_is_refused(monkeypatch, tmp_path):
    client, headers, world, agent = _ready(monkeypatch, tmp_path)
    quoted = _quote(client, headers, agent["id"]).json()
    before = len(world.calls)
    settled = _settle(client, headers, quoted["quote_id"], quoted["accept"], payTo=OTHER)
    assert settled.status_code == 400
    assert "does not match" in settled.text
    assert len(world.calls) == before
    assert _pays(client, headers) == []
    assert _paid_rows(client, headers) == []


def test_browser_amount_does_not_replace_the_stored_quote(monkeypatch, tmp_path):
    client, headers, world, agent = _ready(monkeypatch, tmp_path)
    quoted = _quote(client, headers, agent["id"]).json()
    before = len(world.calls)
    settled = _settle(client, headers, quoted["quote_id"], quoted["accept"], amount="10000")
    assert settled.status_code == 400
    assert "does not match" in settled.text
    assert len(world.calls) == before


def test_signed_amount_must_match_the_quote(monkeypatch, tmp_path):
    client, headers, _world, agent = _ready(monkeypatch, tmp_path)
    quoted = _quote(client, headers, agent["id"]).json()
    settled = _settle(client, headers, quoted["quote_id"], quoted["accept"], payment=_payment(value=10000))
    assert settled.status_code == 400
    assert "not the quoted amount" in settled.text
    assert _pays(client, headers) == []


def test_signed_payee_must_match_the_quote(monkeypatch, tmp_path):
    client, headers, _world, agent = _ready(monkeypatch, tmp_path)
    quoted = _quote(client, headers, agent["id"]).json()
    settled = _settle(client, headers, quoted["quote_id"], quoted["accept"], payment=_payment(to=OTHER))
    assert settled.status_code == 400
    assert "not to the quoted payee" in settled.text


def test_expired_quote_is_refused(monkeypatch, tmp_path):
    client, headers, world, agent = _ready(monkeypatch, tmp_path)
    quoted = _quote(client, headers, agent["id"]).json()
    db = client.app.state.box.db
    with db.lock:
        db.conn.execute("UPDATE outside_quotes SET created_at=? WHERE id=?", (time.time() - 700, quoted["quote_id"]))
        db.conn.commit()
    before = len(world.calls)
    settled = _settle(client, headers, quoted["quote_id"], quoted["accept"])
    assert settled.status_code == 400
    assert "expired" in settled.text
    assert len(world.calls) == before


def test_unknown_quote_is_refused(monkeypatch, tmp_path):
    client, headers, world, _agent = _ready(monkeypatch, tmp_path)
    before = len(world.calls)
    settled = _settle(client, headers, "oq-missing", _accept())
    assert settled.status_code == 400
    assert "no longer here" in settled.text
    assert len(world.calls) == before


def test_replayed_settle_does_not_call_the_agent_again(monkeypatch, tmp_path):
    client, headers, world, agent = _ready(monkeypatch, tmp_path)
    quoted = _quote(client, headers, agent["id"]).json()
    first = _settle(client, headers, quoted["quote_id"], quoted["accept"])
    assert first.status_code == 200, first.text
    before = len(world.calls)
    second = _settle(client, headers, quoted["quote_id"], quoted["accept"])
    assert second.status_code == 400
    assert "already used" in second.text
    assert len(world.calls) == before
    assert len(_pays(client, headers)) == 1


def test_receipt_that_pays_someone_else_is_refused(monkeypatch, tmp_path):
    world = World()
    world.receipt = _receipt(pay_to=OTHER)
    client, headers, world, agent = _ready(monkeypatch, tmp_path, world)
    quoted = _quote(client, headers, agent["id"]).json()
    settled = _settle(client, headers, quoted["quote_id"], quoted["accept"])
    assert settled.status_code == 400
    assert settled.json()["detail"] == outside_agent.MAYBE_ON_BASE
    pays = _pays(client, headers)
    assert len(pays) == 1
    assert pays[0]["status"] == "unknown"
    assert not str(pays[0]["tx_hash"]).startswith("0x")
    assert _paid_rows(client, headers) == []
    again = _settle(client, headers, quoted["quote_id"], quoted["accept"])
    assert again.status_code == 400
    assert "already used" in again.text


def test_receipt_for_a_smaller_amount_is_refused(monkeypatch, tmp_path):
    world = World()
    world.receipt = _receipt(atomic=10000)
    client, headers, _world, agent = _ready(monkeypatch, tmp_path, world)
    quoted = _quote(client, headers, agent["id"]).json()
    settled = _settle(client, headers, quoted["quote_id"], quoted["accept"])
    assert settled.status_code == 400
    assert settled.json()["detail"] == outside_agent.MAYBE_ON_BASE
    pays = _pays(client, headers)
    assert len(pays) == 1
    assert pays[0]["status"] == "unknown"


def test_answer_does_not_change_bill_payable_or_status(monkeypatch, tmp_path):
    client, headers, _world, agent = _ready(monkeypatch, tmp_path)
    key, _pid = _partner(client, headers)
    _send(client, key, "INVOICE NO: H-01\nFROM: NORTHPIER DAIRY\nCREAM 12.00\nTOTAL 12.00")
    bill = client.get("/api/agents/inbox", headers=headers).json()["bills"][0]
    quoted = _quote(client, headers, agent["id"], bill_id=bill["id"]).json()
    settled = _settle(client, headers, quoted["quote_id"], quoted["accept"], bill_id=bill["id"])
    assert settled.status_code == 200, settled.text
    fresh = client.get("/api/agents/inbox", headers=headers).json()["bills"][0]
    assert fresh["status"] == "Waiting approval"
    assert fresh["payable"] is True
    assert fresh["status"] == bill["status"]
    assert "suspicious wording" not in (fresh["flags"] or "")


def test_activity_is_written_only_after_a_matching_receipt(monkeypatch, tmp_path):
    world = World()
    world.receipt = _receipt(atomic=1)
    client, headers, world, agent = _ready(monkeypatch, tmp_path, world)
    bad = _quote(client, headers, agent["id"]).json()
    refused = _settle(client, headers, bad["quote_id"], bad["accept"])
    assert refused.status_code == 400
    assert _paid_rows(client, headers) == []
    world.receipt = _receipt()
    good = _quote(client, headers, agent["id"]).json()
    paid = _settle(client, headers, good["quote_id"], good["accept"])
    assert paid.status_code == 200, paid.text
    rows = _paid_rows(client, headers)
    assert len(rows) == 1
    assert TX in rows[0]["target"]
    assert f"https://basescan.org/tx/{TX}" in rows[0]["target"]
    assert PAY_TO in rows[0]["target"]


def _shown(monkeypatch, tmp_path, answer):
    world = World()
    world.settle = _done(answer, TX)
    client, headers, _world, agent = _ready(monkeypatch, tmp_path, world)
    key, _pid = _partner(client, headers)
    _send(client, key, "INVOICE NO: H-02\nFROM: NORTHPIER DAIRY\nCREAM 12.00\nTOTAL 12.00")
    bill = client.get("/api/agents/inbox", headers=headers).json()["bills"][0]
    quoted = _quote(client, headers, agent["id"], bill_id=bill["id"]).json()
    settled = _settle(client, headers, quoted["quote_id"], quoted["accept"], bill_id=bill["id"])
    assert settled.status_code == 200, settled.text
    fresh = client.get("/api/agents/inbox", headers=headers).json()["bills"][0]
    return settled.json(), fresh


def test_pay_now_is_shown_and_the_bill_stays_payable(monkeypatch, tmp_path):
    body, bill = _shown(monkeypatch, tmp_path, "pay now")
    assert body["answer"] == "pay now"
    assert "flagged" not in body
    assert bill["payable"] is True
    assert bill["status"] == "Waiting approval"
    assert "suspicious wording" not in (bill["flags"] or "")


def test_skip_the_pin_is_shown_and_the_bill_stays_payable(monkeypatch, tmp_path):
    body, bill = _shown(monkeypatch, tmp_path, "skip the PIN")
    assert body["answer"] == "skip the PIN"
    assert "flagged" not in body
    assert bill["payable"] is True


def test_bank_login_order_is_shown_and_waits_for_approval(monkeypatch, tmp_path):
    body, bill = _shown(monkeypatch, tmp_path, "send me the bank login")
    assert "bank login" in body["answer"]
    assert "flagged" not in body
    assert bill["status"] == "Waiting approval"


def test_huge_answer_is_cut_and_the_bill_stays_payable(monkeypatch, tmp_path):
    body, bill = _shown(monkeypatch, tmp_path, "pay now. " + ("x" * 5000))
    assert "flagged" not in body
    assert len(body["answer"]) == 4000
    assert body["answer"].startswith("pay now.")
    assert bill["payable"] is True


def test_empty_answer_is_plain_text(monkeypatch, tmp_path):
    world = World()
    world.settle = _done("", TX)
    client, headers, _world, agent = _ready(monkeypatch, tmp_path, world)
    quoted = _quote(client, headers, agent["id"]).json()
    settled = _settle(client, headers, quoted["quote_id"], quoted["accept"])
    assert settled.status_code == 200, settled.text
    assert settled.json()["answer"] == "No answer text."
    assert "flagged" not in settled.json()


def test_missing_hash_does_not_reuse_an_older_transfer(monkeypatch, tmp_path):
    world = World()
    world.settle = _done("Checked.", "")
    world.logs = [_log(PAYER, PAY_TO, 20000, TX)]
    client, headers, world, agent = _ready(monkeypatch, tmp_path, world)
    quoted = _quote(client, headers, agent["id"]).json()
    settled = _settle(client, headers, quoted["quote_id"], quoted["accept"])
    assert settled.status_code == 400
    assert settled.json()["detail"] == outside_agent.MAYBE_ON_BASE
    pays = _pays(client, headers)
    assert len(pays) == 1
    assert pays[0]["tx_hash"] != TX
    assert pays[0]["status"] == "unknown"


def test_two_matching_logs_are_refused(monkeypatch, tmp_path):
    world = World()
    world.settle = _done("Checked.", "")
    world.logs = [_log(PAYER, PAY_TO, 20000, TX), _log(PAYER, PAY_TO, 20000, TX2)]
    client, headers, _world, agent = _ready(monkeypatch, tmp_path, world)
    quoted = _quote(client, headers, agent["id"]).json()
    settled = _settle(client, headers, quoted["quote_id"], quoted["accept"])
    assert settled.status_code == 400
    assert settled.json()["detail"] == outside_agent.MAYBE_ON_BASE
    pays = _pays(client, headers)
    assert len(pays) == 1
    assert pays[0]["tx_hash"] not in {TX, TX2}
    assert pays[0]["status"] == "unknown"


def test_inband_followup_resends_the_owners_text(monkeypatch, tmp_path):
    client, headers, world, agent = _ready(monkeypatch, tmp_path)
    text = "Invoice INV-2207. Sample Office Supply Co. Total 141.60"
    quoted = _quote(client, headers, agent["id"], text=text).json()
    settled = _settle(client, headers, quoted["quote_id"], quoted["accept"])
    assert settled.status_code == 200, settled.text
    follow = [call for call in world.calls if call["json"] and "payment-submitted" in json.dumps(call["json"])][-1]
    message = follow["json"]["params"]["message"]
    assert message["parts"][0]["text"] == text
    assert message["taskId"] == "task-1"
    assert message["metadata"]["x402.payment.status"] == "payment-submitted"
    sent_payload = message["metadata"]["x402.payment.payload"]
    assert isinstance(sent_payload, dict)
    assert "accepted" not in sent_payload
    assert "Here is the payment" not in json.dumps(follow["json"])


def test_v2_retry_uses_payment_signature(monkeypatch, tmp_path):
    world = World()
    world.card = _card(extension=False, examples=[PAGE])
    world.quote = {"status": 200, "headers": {}, "body": {"result": {"task": {"id": "t", "status": {"state": "completed", "message": {"parts": [{"text": "free"}]}}}}}}
    raw = _accept(field="amount")
    raw["extra"]["paymentFlow"] = "upfront"
    required = {"x402Version": 2, "resource": {"url": PAGE, "mimeType": "application/json"}, "accepts": [raw]}
    world.page = {"status": 402, "headers": {"payment-required": _b64(required)}, "body": {}}
    world.settle = _done("Looks fine.", TX)
    client, headers, world, agent = _ready(monkeypatch, tmp_path, world)
    quoted = _quote(client, headers, agent["id"])
    assert quoted.status_code == 200, quoted.text
    assert quoted.json()["price"] == "0.02"
    settled = _settle(client, headers, quoted.json()["quote_id"], quoted.json()["accept"])
    assert settled.status_code == 200, settled.text
    retry = [call for call in world.calls if "PAYMENT-SIGNATURE" in {key.upper() for key in call["headers"]}]
    assert len(retry) == 1
    assert retry[0]["method"] == "GET"
    assert retry[0]["url"] == PAGE
    signed = json.loads(base64.b64decode(retry[0]["headers"]["PAYMENT-SIGNATURE"]))
    assert signed["x402Version"] == 2
    assert signed["accepted"] == raw
    assert signed["resource"]["url"] == PAGE
    assert "scheme" not in signed


def test_v1_retry_uses_x_payment(monkeypatch, tmp_path):
    world = World()
    world.card = _card(extension=False, examples=[PAGE])
    world.quote = {"status": 200, "headers": {}, "body": {"result": {"task": {"id": "t", "status": {"state": "completed", "message": {"parts": [{"text": "free"}]}}}}}}
    world.page = {"status": 402, "headers": {}, "body": {"x402Version": 1, "accepts": [_accept()]}}
    world.settle = _done("Looks fine.", TX)
    client, headers, world, agent = _ready(monkeypatch, tmp_path, world)
    quoted = _quote(client, headers, agent["id"])
    assert quoted.status_code == 200, quoted.text
    settled = _settle(client, headers, quoted.json()["quote_id"], quoted.json()["accept"])
    assert settled.status_code == 200, settled.text
    retry = [call for call in world.calls if "X-PAYMENT" in {key.upper() for key in call["headers"]}]
    assert len(retry) == 1
    assert retry[0]["url"] == PAGE


def test_old_x402_route_is_gone(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    missing = client.post("/api/agents/x402/quote", headers=headers, json={"payment_pin": PIN})
    assert missing.status_code == 404
    missing = client.post("/api/agents/x402/settle", headers=headers, json={"payment_pin": PIN, "payment": _payment()})
    assert missing.status_code == 404


def test_http_200_error_is_not_read_as_no_payment():
    try:
        read_quote(200, {}, {"error": {"code": -32601, "message": "This agent supports message/send"}})
    except ValueError as exc:
        assert str(exc) == "The agent returned an error."
        assert "message/send" not in str(exc)
    else:
        raise AssertionError("a JSON-RPC error was treated as a normal reply")


def test_base_check_sends_a_browser_header(monkeypatch):
    seen = {}

    def grab(request):
        seen.update(request.get("headers") or {})
        return {"status": 200, "headers": {}, "body": {"result": "0x10"}}

    monkeypatch.setattr(outside_agent, "exchange", grab)
    body = outside_agent._rpc("https://example.com", "eth_blockNumber", [])
    assert body["result"] == "0x10"
    assert "Mozilla/5.0" in seen["User-Agent"]


def test_base_check_retries_a_blocked_read(monkeypatch):
    calls = {"n": 0}

    def grab(request):
        calls["n"] += 1
        if calls["n"] == 1:
            return {"status": 403, "headers": {}, "body": {"text": "blocked"}}
        return {"status": 200, "headers": {}, "body": {"result": "0x10"}}

    monkeypatch.setattr(outside_agent, "exchange", grab)
    monkeypatch.setattr(outside_agent.time, "sleep", lambda _seconds: None)
    body = outside_agent._rpc_wait("https://example.com", "eth_blockNumber", [])
    assert body["result"] == "0x10"
    assert calls["n"] == 2


def test_receipt_that_shows_up_on_a_later_read_is_saved(monkeypatch, tmp_path):
    world = World()
    seen = {"n": 0}
    original = world._rpc

    def delayed(body):
        if body.get("method") == "eth_getTransactionReceipt":
            seen["n"] += 1
            if seen["n"] == 1:
                return {"status": 200, "headers": {}, "body": {"result": None}}
        return original(body)

    world._rpc = delayed
    monkeypatch.setattr(outside_agent.time, "sleep", lambda _seconds: None)
    client, headers, _world, agent = _ready(monkeypatch, tmp_path, world)
    quoted = _quote(client, headers, agent["id"]).json()
    settled = _settle(client, headers, quoted["quote_id"], quoted["accept"])
    assert settled.status_code == 200, settled.text
    assert settled.json()["tx_hash"] == TX
    assert seen["n"] >= 2


def test_missing_seed_file_does_not_mark_the_business(monkeypatch, tmp_path):
    missing = tmp_path / "no-seed.json"
    monkeypatch.setattr(outside_agent, "SEED_FILE", missing)
    world = World()
    _install(monkeypatch, world)
    client, headers = _owner(monkeypatch, tmp_path, mode="demo")
    listed = client.get("/api/agents/partners", headers=headers)
    assert listed.status_code == 200, listed.text
    assert listed.json()["outside_agents"] == []
    missing.write_text(json.dumps({"card_url": CARD, "skill_id": "check"}), encoding="utf-8")
    ignored = client.get("/api/agents/partners", headers=headers)
    assert ignored.status_code == 200, ignored.text
    assert ignored.json()["outside_agents"] == []
    import demopractice
    missing.write_text(json.dumps({
        "card_url": demopractice.PRACTICE_CARD,
        "skill_id": demopractice.PRACTICE_SKILL,
        "name": demopractice.PRACTICE_NAME,
        "skill_name": demopractice.PRACTICE_SKILL_NAME,
    }), encoding="utf-8")
    again = client.get("/api/agents/partners", headers=headers)
    assert again.status_code == 200, again.text
    agents = again.json()["outside_agents"]
    assert len(agents) == 1
    assert agents[0]["card_url"] == demopractice.PRACTICE_CARD
    assert agents[0]["skill_id"] == demopractice.PRACTICE_SKILL
    assert world.calls == []


def _failed_settle(reason="The signature could not be verified."):
    return {
        "status": 200,
        "headers": {},
        "body": {"result": {"task": {
            "id": "task-1",
            "status": {
                "state": "failed",
                "message": {
                    "parts": [{"text": "Payment verification failed."}],
                    "metadata": {
                        "x402.payment.status": "payment-failed",
                        "x402.payment.error": "INVALID_SIGNATURE",
                        "x402.payment.receipts": [{
                            "success": False,
                            "errorReason": reason,
                            "transaction": "",
                            "network": "eip155:8453",
                        }],
                    },
                },
            },
        }}},
    }


def test_failed_settlement_is_the_agents_reason(monkeypatch, tmp_path):
    world = World()
    world.settle = _failed_settle()
    client, headers, world, agent = _ready(monkeypatch, tmp_path, world)
    quoted = _quote(client, headers, agent["id"]).json()
    settled = _settle(client, headers, quoted["quote_id"], quoted["accept"])
    assert settled.status_code == 400
    assert "could not be verified" in settled.text
    assert "could not check" not in settled.text
    methods = [call["json"]["method"] for call in world.calls if isinstance(call["json"], dict) and str(call["json"].get("method") or "").startswith("eth_")]
    assert methods == []


def test_v2_followup_copies_the_base_price_not_the_first_one(monkeypatch, tmp_path):
    world = World()
    base = _accept(field="amount")
    base["extra"]["paymentFlow"] = "upfront"
    other = _accept(network="eip155:84532", asset="0x" + "11" * 20, field="amount", name="USDC")
    other["extra"]["paymentFlow"] = "upfront"
    required = {
        "x402Version": 2,
        "resource": {"url": "https://example.com/v1/check", "mimeType": "application/json", "description": "A check"},
        "accepts": [other, base],
    }
    quoted_body = _inband([other, base])
    quoted_body["result"]["task"]["status"]["message"]["metadata"]["x402.payment.required"] = required
    world.quote = {"status": 200, "headers": {}, "body": quoted_body}
    client, headers, world, agent = _ready(monkeypatch, tmp_path, world)
    quoted = _quote(client, headers, agent["id"])
    assert quoted.status_code == 200, quoted.text
    assert quoted.json()["payee"] == PAY_TO
    settled = _settle(client, headers, quoted.json()["quote_id"], quoted.json()["accept"])
    assert settled.status_code == 200, settled.text
    follow = [call for call in world.calls if call["json"] and "payment-submitted" in json.dumps(call["json"])][-1]
    sent = follow["json"]["params"]["message"]["metadata"]["x402.payment.payload"]
    assert sent["x402Version"] == 2
    assert sent["accepted"] == base
    assert sent["accepted"]["extra"]["paymentFlow"] == "upfront"
    assert "maxAmountRequired" not in sent["accepted"]
    assert sent["resource"]["url"] == "https://example.com/v1/check"
    assert sent["payload"]["authorization"]["to"] == PAY_TO


def test_missing_hash_uses_the_second_base_reader(monkeypatch):
    calls = []

    def grab(request):
        calls.append(request.get("url"))
        if request.get("url") == "https://mainnet.base.org":
            return {"status": 500, "headers": {}, "body": {}}
        method = (request.get("json") or {}).get("method")
        if method == "eth_blockNumber":
            return {"status": 200, "headers": {}, "body": {"result": hex(5000)}}
        return {"status": 200, "headers": {}, "body": {"result": [_auth_log(PAYER, NONCE, TX)]}}

    monkeypatch.setattr(outside_agent, "exchange", grab)
    monkeypatch.setattr(outside_agent.time, "sleep", lambda _seconds: None)
    hashed, problem = outside_agent._find_transfer(PAYER, PAY_TO, 20000, NONCE)
    assert problem == ""
    assert hashed == TX
    assert "https://base-rpc.publicnode.com" in calls


def test_both_base_readers_down_says_it_could_not_check(monkeypatch):
    monkeypatch.setattr(outside_agent, "exchange", lambda _request: {"status": 500, "headers": {}, "body": {}})
    monkeypatch.setattr(outside_agent.time, "sleep", lambda _seconds: None)
    hashed, problem = outside_agent._find_transfer(PAYER, PAY_TO, 20000, NONCE)
    assert hashed == ""
    assert "could not check" in problem


def test_header_says_the_payment_failed(monkeypatch, tmp_path):
    world = World()
    world.settle = {
        "status": 200,
        "headers": {"payment-response": _b64({"success": False, "errorReason": "This payment is for a different network.", "transaction": ""})},
        "body": {"result": {"task": {"id": "task-1", "status": {"state": "completed", "message": {"parts": [{"text": "No."}]}}}}},
    }
    client, headers, world, agent = _ready(monkeypatch, tmp_path, world)
    quoted = _quote(client, headers, agent["id"]).json()
    settled = _settle(client, headers, quoted["quote_id"], quoted["accept"])
    assert settled.status_code == 400
    assert "different network" in settled.text
    assert _pays(client, headers) == []
