"""One route table. A closed desk stays closed. A revoked agent key learns nothing."""

import hashlib
import importlib.util
import json
import subprocess
from pathlib import Path

from eth_account import Account

_spec = importlib.util.spec_from_file_location("betty_test_api", Path(__file__).with_name("test_api.py"))
_api = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_api)
_fresh = _api._fresh
_sign_in = _api._sign_in
_agree_and_pin = _api._agree_and_pin
_accept = _api._accept
_share_vault = _api._share_vault

_PIN = _agree_and_pin.__defaults__[0]
_ROOT = Path(__file__).resolve().parents[1]
_INVOICE = "INVOICE NO: LARK-440\nFROM: Northpier Dairy Co-op\nCream 27.65\nTOTAL 27.65"


def _owner(monkeypatch, tmp_path, **env):
    client = _fresh(monkeypatch, tmp_path, **env)
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers, _PIN)
    return client, headers


def _mint(client, wallet: str, business_id: str) -> dict:
    import server
    box = client.app.state.box
    token, exp = server._make_token(box.secret, wallet, business_id, 2)
    box.db.create_session(
        hashlib.sha256(token.encode()).hexdigest(),
        wallet, business_id, exp, "device-bd",
    )
    return {"Authorization": "Bearer " + token}


def _closed(response):
    assert response.status_code == 403, response.text
    assert response.json()["detail"] == "Not allowed"


def test_every_route_is_in_the_table(monkeypatch, tmp_path):
    import rolegate
    import server
    client = _fresh(monkeypatch, tmp_path)
    missing = rolegate.gaps(client.app.router.routes)
    assert missing == [], missing
    assert rolegate.kind_for(server.app.router.routes, "HEAD", "/api/health") == rolegate.PUBLIC
    assert rolegate.kind_for(server.app.router.routes, "GET", "/api/me") == rolegate.ONBOARD
    assert rolegate.kind_for(
        server.app.router.routes, "POST", "/api/runs/{run_id}/accept-check",
    ) == rolegate.OWNER
    for method, path in rolegate.JOIN:
        kind = rolegate.TABLE[(method, path)]
        assert kind in {rolegate.PUBLIC, rolegate.ONBOARD}, (method, path, kind)


_JOIN_PIN = "739154"
_OWN = "join-own-device"
_THEIRS = "join-owner-device"
_VERIFIER = "verifier-join-0001"


def _join_body(method, path, device):
    if method == "GET":
        return None
    if path == "/api/terms":
        return _api.terms_payload()
    if path == "/api/keys":
        return {"public_key": "k" * 48, "wrapped_private": "w" * 24}
    if path == "/api/pin":
        return {"pin": _JOIN_PIN}
    if path == "/api/devices/secret":
        return {"device_id": device, "verifier": _VERIFIER, "reset": True}
    if path == "/api/devices/pin":
        return {"device_id": device, "has_pin": True}
    return {}


def _join_call(client, method, path, headers, device):
    body = _join_body(method, path, device)
    if method == "GET":
        return client.get(path, headers=headers)
    return client.request(method, path, headers=headers, json=body)


def test_join_routes_open_for_an_accepted_member_without_the_key(monkeypatch, tmp_path):
    import rolegate
    client, headers = _owner(monkeypatch, tmp_path)
    company = client.get("/api/me", headers=headers).json()["business_id"]
    owner_secret = client.post("/api/devices/secret", headers=headers, json={
        "device_id": _THEIRS, "verifier": _VERIFIER, "reset": True,
    })
    assert owner_secret.status_code == 200, owner_secret.text
    held = owner_secret.json()["secret"]
    guest = Account.create()
    invited = client.post("/api/members/invite", headers=headers, json={
        "wallet": guest.address, "role": "approver", "payment_pin": _PIN,
    })
    assert invited.status_code == 200, invited.text
    _accept(client, guest.key, company)
    _person, guest_headers = _sign_in(client, guest.key, company)
    me = client.get("/api/me", headers=guest_headers)
    assert me.status_code == 200, me.text
    assert me.json()["status"] == "Accepted, needs the key"
    assert me.json()["has_bdk"] is False
    gated = [row for row in rolegate.JOIN if rolegate.TABLE[row] == rolegate.ONBOARD]
    opened = {}
    for method, path in gated:
        response = _join_call(client, method, path, guest_headers, _OWN)
        assert response.status_code == 200, (method, path, response.text)
        opened[(method, path)] = response
        assert "records" not in response.json()
    assert held not in opened[("POST", "/api/devices/secret")].text
    for method, path in (
        ("GET", "/api/records"),
        ("GET", "/api/team"),
        ("GET", "/api/runs"),
        ("POST", "/api/ask"),
    ):
        _closed(client.request(method, path, headers=guest_headers, json={}))
    stolen = _join_call(client, "POST", "/api/devices/secret", guest_headers, _THEIRS)
    assert stolen.status_code == 403, stolen.text
    assert stolen.json()["detail"] == "Not allowed"
    assert held not in stolen.text
    stolen_pin = _join_call(client, "POST", "/api/devices/pin", guest_headers, _THEIRS)
    assert stolen_pin.status_code == 403, stolen_pin.text
    member_id = me.json()["member_id"]
    client.app.state.box.db.update_member(member_id, status="removed")
    for method, path in gated:
        refused = _join_call(client, method, path, guest_headers, _OWN)
        assert refused.status_code in {401, 403}, (method, path, refused.text)
        assert held not in refused.text
    for method, path in gated:
        stranger = _join_call(client, method, path, {}, _OWN)
        assert stranger.status_code == 401, (method, path, stranger.text)


def test_waiting_and_unwrapped_owners_stay_on_onboarding(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    company = client.get("/api/me", headers=headers).json()["business_id"]
    waiting = Account.create()
    invited = client.post("/api/members/invite", headers=headers, json={
        "wallet": waiting.address, "role": "owner", "payment_pin": _PIN,
    })
    assert invited.status_code == 200, invited.text
    minted = _mint(client, waiting.address.lower(), company)
    opened = client.get("/api/me", headers=minted)
    assert opened.status_code == 200, opened.text
    assert opened.json()["status"] == "Invited, not accepted yet"
    for method, path in (
        ("GET", "/api/records"),
        ("GET", "/api/team"),
        ("POST", "/api/ask"),
        ("GET", "/api/runs"),
        ("POST", "/api/setup"),
    ):
        _closed(client.request(method, path, headers=minted, json={}))

    guest = Account.create()
    second = client.post("/api/members/invite", headers=headers, json={
        "wallet": guest.address, "role": "owner", "payment_pin": _PIN,
    })
    assert second.status_code == 200, second.text
    _accept(client, guest.key, company)
    _person, guest_headers = _sign_in(client, guest.key, company)
    me = client.get("/api/me", headers=guest_headers)
    assert me.status_code == 200, me.text
    assert me.json()["status"] == "Accepted, needs the key"
    assert me.json()["has_bdk"] is False
    for method, path in (
        ("GET", "/api/records"),
        ("GET", "/api/team"),
        ("POST", "/api/ask"),
        ("GET", "/api/runs"),
        ("POST", "/api/setup"),
    ):
        _closed(client.request(method, path, headers=guest_headers, json={}))
    assert client.get("/api/records", headers=headers).status_code == 200


def test_revoked_key_cannot_read_a_task(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    made = client.post("/api/agents/partners", headers=headers, json={
        "name": "Lark Goods",
        "vendor_id": "v-lark",
        "vendor_name": "Northpier Dairy Co-op",
    })
    assert made.status_code == 200, made.text
    key = made.json()["key"]
    partner_id = made.json()["partner"]["id"]
    other = client.post("/api/agents/partners", headers=headers, json={
        "name": "Other Desk",
        "vendor_id": "v-other-desk",
        "vendor_name": "Other Desk Co",
    })
    assert other.status_code == 200, other.text
    live_key = other.json()["key"]
    sent = client.post(
        "/a2a",
        json={"jsonrpc": "2.0", "id": "s1", "method": "SendMessage", "params": {
            "message": {"messageId": "m-lark", "role": "ROLE_USER", "parts": [{"text": _INVOICE}]},
        }},
        headers={"X-Agent-Key": key, "A2A-Version": "1.0"},
    )
    assert sent.status_code == 200, sent.text
    body = sent.json()
    task_id = ((body.get("result") or {}).get("task") or {}).get("id")
    assert task_id
    assert "LARK-440" in sent.text
    before = client.post(
        "/a2a",
        json={"jsonrpc": "2.0", "id": "g0", "method": "GetTask", "params": {"id": task_id}},
        headers={"X-Agent-Key": key, "A2A-Version": "1.0"},
    )
    assert before.status_code == 200, before.text
    assert "LARK-440" in before.text
    assert client.post(f"/api/agents/partners/{partner_id}/revoke", headers=headers).status_code == 200
    fetched = client.post(
        "/a2a",
        json={"jsonrpc": "2.0", "id": "g1", "method": "GetTask", "params": {"id": task_id}},
        headers={"X-Agent-Key": key, "A2A-Version": "1.0"},
    )
    listed = client.post(
        "/a2a",
        json={"jsonrpc": "2.0", "id": "g2", "method": "ListTasks", "params": {}},
        headers={"X-Agent-Key": key, "A2A-Version": "1.0"},
    )
    assert "LARK-440" not in fetched.text
    assert "LARK-440" not in listed.text
    assert "error" in fetched.json()
    tasks = ((listed.json().get("result") or {}).get("tasks")) or []
    assert tasks == []
    cancelled = client.post(
        "/a2a",
        json={"jsonrpc": "2.0", "id": "g3", "method": "CancelTask", "params": {"id": task_id}},
        headers={"X-Agent-Key": live_key, "A2A-Version": "1.0"},
    )
    revoked_cancel = client.post(
        "/a2a",
        json={"jsonrpc": "2.0", "id": "g4", "method": "CancelTask", "params": {"id": task_id}},
        headers={"X-Agent-Key": key, "A2A-Version": "1.0"},
    )
    assert cancelled.status_code == 200
    assert "LARK-440" not in cancelled.text
    assert cancelled.json().get("error") != revoked_cancel.json().get("error")  


def test_private_form_is_refused_before_the_browser(monkeypatch, tmp_path):
    import server
    client, headers = _owner(
        monkeypatch, tmp_path,
        BROWSER_URL="http://127.0.0.1:9",
        BROWSER_TOKEN="test-browser-token",  # noqa: S106  this stand-in is not a credential
        SAMPLE_BILLER_HOST="vendor-sample.test",
    )
    opened = []

    def _fake(spec):
        opened.append(spec["url"])
        return {"ok": True, "id": "form-bd", "status": "running"}

    monkeypatch.setattr(server.forms, "start", _fake)
    private = client.post("/api/forms/start", headers=headers, json={
        "url": "http://192.168.44.19/join",
        "purpose": "Join the vendor list",
    })
    assert private.status_code == 400, private.text
    assert private.json()["detail"] == "That address is not allowed."
    assert "192.168" not in private.text
    loopback = client.post("/api/forms/start", headers=headers, json={
        "url": "http://127.0.0.1/join",
        "purpose": "Join the vendor list",
    })
    assert loopback.status_code == 400, loopback.text
    assert loopback.json()["detail"] == "That address is not allowed."
    assert opened == []
    sample = client.post("/api/forms/start", headers=headers, json={
        "url": "https://vendor-sample.test/join",
        "purpose": "Join the vendor list",
    })
    assert sample.status_code == 200, sample.text
    assert opened == ["https://vendor-sample.test/join"]


def test_demo_form_fill_counts_in_every_ai_mode(monkeypatch, tmp_path):
    import server
    client, headers = _owner(
        monkeypatch, tmp_path,
        mode="demo",
        owner="",
        BETTY_AI="mock",
        BROWSER_URL="http://127.0.0.1:9",
        BROWSER_TOKEN="test-browser-token",  # noqa: S106  this stand-in is not a credential
        SAMPLE_BILLER_HOST="127.0.0.1",
    )
    assert client.app.state.box.demo_form_cap == 3

    def _fake(_spec):
        return {"ok": True, "id": "form-cap", "status": "running"}

    monkeypatch.setattr(server.forms, "start", _fake)
    body = {"url": "http://127.0.0.1/join", "purpose": "Join the vendor list"}
    for _ in range(3):
        started = client.post("/api/forms/start", headers=headers, json=body)
        assert started.status_code == 200, started.text
    capped = client.post("/api/forms/start", headers=headers, json=body)
    assert capped.status_code == 429, capped.text
    detail = capped.json()["detail"]
    assert detail["message"].startswith("This wallet has used its number of form fills for today.")
    assert "It works again on" in detail["message"]
    assert detail["cap"]["reason"].startswith("This wallet has used its number of form fills for today.")
    assert detail["cap"]["again"].startswith("It works again on")
    assert "It works again on" not in detail["cap"]["reason"]
    assert detail["cap"]["still"]
    assert client.app.state.box.demo_form_cap == 3


def test_approver_office_and_export_stay_with_the_owner(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    approver = Account.create()
    invited = client.post("/api/members/invite", headers=headers, json={
        "wallet": approver.address, "payment_pin": _PIN,
    })
    assert invited.status_code == 200, invited.text
    company = invited.json()["business_id"]
    _accept(client, approver.key, company)
    _share_vault(client, headers, invited.json()["id"])
    _person, approver_headers = _sign_in(client, approver.key, company)
    office = client.post("/api/office/map", headers=approver_headers, json={})
    exported = client.post("/api/contacts/export", headers=approver_headers, json={})
    assert office.status_code == 403, office.text
    assert office.json()["detail"] == "Owner only"
    assert exported.status_code == 403, exported.text
    assert exported.json()["detail"] == "Owner only"


def test_who_line_uses_the_access_label(monkeypatch, tmp_path):
    del monkeypatch, tmp_path
    src = (_ROOT / "static/js/view.js").read_text(encoding="utf-8")
    start = src.index("function whoLine(")
    end = src.index("\nfunction ", start + 1)
    waiting = Account.create().address
    owner = Account.create().address
    approver = Account.create().address
    script = """
function shortWallet(wallet) {
  const text = String(wallet || "");
  if (text.length < 12) return text;
  return text.slice(0, 6) + "…" + text.slice(-4);
}
""" + src[start:end] + """
const rows = [
  whoLine({me: {status: "Accepted, needs the key", effective_role: "owner", wallet: %s}}),
  whoLine({me: {status: "Active", effective_role: "owner", wallet: %s}}),
  whoLine({me: {status: "Active", effective_role: "approver", wallet: %s}}),
  whoLine({me: {status: "Active", effective_role: "reader", wallet: %s}}),
];
console.log(JSON.stringify(rows));
""" % (json.dumps(waiting), json.dumps(owner), json.dumps(approver), json.dumps(owner))
    result = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        ["node", "--input-type=module", "-e", script],  # noqa: S607  the program name is a fixed tool, not a request value
        cwd=_ROOT, check=True, capture_output=True, text=True,
    )
    rows = json.loads(result.stdout)

    def short(wallet):
        return wallet if len(wallet) < 12 else f"{wallet[:6]}…{wallet[-4:]}"

    assert rows[0] == f"Signed in as Accepted, needs the key · {short(waiting)}"
    assert rows[1] == f"Signed in as Owner · {short(owner)}"
    assert rows[2] == f"Signed in as Approver · {short(approver)}"
    assert rows[3] == f"Signed in as Member · {short(owner)}"
    assert "Owner" not in rows[0]
