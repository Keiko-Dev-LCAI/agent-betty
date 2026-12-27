"""An open invite is a join screen. One signature accepts, declines, or picks a named company."""

import importlib
import json
import socket
import threading
import time
from pathlib import Path

import httpx
from eth_account import Account
from eth_account.messages import encode_defunct

from tests.test_api import _agree_and_pin, _fresh

ROOT = Path(__file__).resolve().parents[1]
PIN = "628419"
FIRST = "Café Lümen"
SECOND = "Åker Sten"
CIPHER = {"iv": "iviviviviviviviv", "ciphertext": "Y2lwaGVydGV4dA=="}


def _port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _headers(token: str) -> dict:
    return {"Authorization": "Bearer " + token}


def _login(client, account, business_id=""):
    nonce = client.post("/api/auth/nonce", json={"wallet": account.address})
    assert nonce.status_code == 200, nonce.text
    message = nonce.json()["message"]
    signed = Account.sign_message(encode_defunct(text=message), account.key)
    body = {
        "wallet": account.address,
        "message": message,
        "signature": signed.signature.hex(),
        "device_id": "dh-api",
    }
    if business_id:
        body["business_id"] = business_id
    return client.post("/api/auth/verify", json=body)


def _owner_desk(client, account):
    opened = _login(client, account)
    assert opened.status_code == 200, opened.text
    token = opened.json()["token"]
    headers = _headers(token)
    _agree_and_pin(client, headers, PIN)
    return headers, opened.json()["business_id"]


def _name_company(client, headers, name):
    saved = client.post("/api/records", headers=headers, json={
        "kind": "profile",
        "id": "profile",
        "fields": ["legal_name"],
        "public_name": name,
        **CIPHER,
    })
    assert saved.status_code == 200, saved.text


def _invite(client, headers, wallet, role):
    invited = client.post("/api/members/invite", headers=headers, json={
        "wallet": wallet, "role": role, "payment_pin": PIN,
    })
    assert invited.status_code == 200, invited.text
    return invited.json()


def _act(client, account, verb):
    offered = _login(client, account)
    assert offered.status_code == 200, offered.text
    body = offered.json()
    assert "token" not in body
    offer = body["invites"][0]
    answered = client.post("/api/auth/verify", json={
        "wallet": account.address,
        "act": offer["act"],
        "verb": verb,
        "member_id": offer["member_id"],
        "device_id": "dh-api",
    })
    return offer, answered


def test_join_offer_names_the_company_and_one_act_is_spent(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="demo")
    owner = Account.create()
    headers, company = _owner_desk(client, owner)
    _name_company(client, headers, FIRST)
    guest = Account.create()
    invited = _invite(client, headers, guest.address, "approver")
    offer, joined = _act(client, guest, "join")
    assert offer["name"] == FIRST
    assert offer["role"] == "approver"
    assert offer["member_id"] == invited["id"]
    assert offer["business_id"] == company
    assert joined.status_code == 200, joined.text
    assert joined.json()["token"]
    assert joined.json()["business_id"] == company
    assert joined.json()["created_business"] is False
    again = client.post("/api/auth/verify", json={
        "wallet": guest.address,
        "act": offer["act"],
        "verb": "join",
        "member_id": offer["member_id"],
        "device_id": "dh-api",
    })
    assert again.status_code == 400
    assert again.json()["detail"] == "That invite reply was already used."


def test_a_spent_act_does_not_open_the_next_invite(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="demo")
    owner = Account.create()
    headers, company = _owner_desk(client, owner)
    guest = Account.create()
    invited = _invite(client, headers, guest.address, "approver")
    offer, joined = _act(client, guest, "join")
    assert joined.status_code == 200, joined.text
    client.app.state.box.db.update_member(invited["id"], status="removed")
    again = _invite(client, headers, guest.address, "owner")
    stolen = client.post("/api/auth/verify", json={
        "wallet": guest.address,
        "act": offer["act"],
        "verb": "join",
        "member_id": again["id"],
        "device_id": "dh-api",
    })
    assert stolen.status_code == 400
    waiting = client.app.state.box.db.waiting_invite(guest.address.lower(), company)
    assert waiting["id"] == again["id"]
    assert waiting["status"] == "waiting"
    assert waiting["role"] == "owner"


def test_an_accept_stamped_ahead_is_refused(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="demo")
    owner = Account.create()
    headers, company = _owner_desk(client, owner)
    guest = Account.create()
    _invite(client, headers, guest.address, "approver")
    nonce = client.post("/api/members/invites/nonce", json={
        "wallet": guest.address, "business_id": company, "verb": "join",
    })
    assert nonce.status_code == 200, nonce.text
    message = nonce.json()["message"]
    line = next(row for row in message.split("\n") if row.startswith("Expiration Time: "))
    future = message.replace(line, "Expiration Time: 2099-01-02T03:04:05Z", 1)
    signed = Account.sign_message(encode_defunct(text=future), guest.key)
    refused = client.post("/api/members/invites/accept", json={
        "wallet": guest.address,
        "message": future,
        "signature": signed.signature.hex(),
    })
    assert refused.status_code == 400
    assert refused.json()["detail"] == "That invite reply is not valid."
    assert client.app.state.box.db.waiting_invite(guest.address.lower(), company)["status"] == "waiting"
    original = Account.sign_message(encode_defunct(text=message), guest.key)
    opened = client.post("/api/members/invites/accept", json={
        "wallet": guest.address,
        "message": message,
        "signature": original.signature.hex(),
    })
    assert opened.status_code == 200, opened.text


def test_team_labels_and_a_keyless_owner_cannot_act(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="demo")
    owner = Account.create()
    headers, company = _owner_desk(client, owner)
    waiting = Account.create()
    _invite(client, headers, waiting.address, "approver")
    guest = Account.create()
    invited = _invite(client, headers, guest.address, "owner")
    _offer, joined = _act(client, guest, "join")
    assert joined.status_code == 200, joined.text
    guest_headers = _headers(joined.json()["token"])
    _agree_and_pin(client, guest_headers, PIN)
    for method, path, body in (
        ("POST", "/api/bills/desk-note/act", {"action": "approve", "base_rev": 1}),
        ("POST", "/api/runs", {"bill_id": "desk-note"}),
        ("POST", "/api/members/invite", {"wallet": waiting.address, "role": "approver", "payment_pin": PIN}),
    ):
        refused = client.request(method, path, headers=guest_headers, json=body)
        assert refused.status_code == 403, refused.text
        assert refused.json()["detail"] == "Not allowed"
    people = client.get("/api/team", headers=headers)
    assert people.status_code == 200, people.text
    labels = {row["wallet"]: row["status"] for row in people.json()["members"]}
    assert labels[owner.address.lower()] == "Active"
    assert labels[waiting.address.lower()] == "Invited, not accepted yet"
    assert labels[guest.address.lower()] == "Accepted, needs the key"
    shared = client.post("/api/members/wrap", headers=headers, json={
        "payment_pin": PIN,
        "wraps": [{"member_id": invited["id"], "wrapped_bdk": "wrapped-key-blob!!"}],
    })
    assert shared.status_code == 200, shared.text
    me = client.get("/api/me", headers=guest_headers)
    assert me.json()["status"] == "Active"
    other = Account.create()
    opened = client.post("/api/members/invite", headers=guest_headers, json={
        "wallet": other.address, "role": "approver", "payment_pin": PIN,
    })
    assert opened.status_code == 200, opened.text
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    assert "${esc(person.status)}" in view
    assert "Company ${index + 1}" not in view
    help_text = (ROOT / "static/help/help.md").read_text(encoding="utf-8")
    assert "one-time server nonce" in help_text
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    start = app.index("async function answerInvite(")
    end = app.index("async function chooseCompany(", start)
    answer = app[start:end]
    assert "personalSign" not in answer
    assert answer.count("personalSign") == 0
    sign = app[app.index("async function signIn("):app.index("async function answerInvite(")]
    assert sign.count("personalSign") == 1


def _sign_hex(account, payload: str) -> str:
    message = payload
    if payload.startswith("0x"):
        message = bytes.fromhex(payload[2:]).decode("utf-8")
    signed = Account.sign_message(encode_defunct(text=message), account.key)
    hex_sig = signed.signature.hex()
    return hex_sig if hex_sig.startswith("0x") else "0x" + hex_sig


def _serve(app, port: int) -> tuple:
    import uvicorn

    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", access_log=False)
    server = uvicorn.Server(config)
    server.install_signal_handlers = lambda: None
    thread = threading.Thread(target=server.run, name=f"ab-dh-{port}", daemon=True)
    thread.start()
    return server, thread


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
    raise RuntimeError(f"not up: {last}")


def _boot(monkeypatch, tmp_path):
    for name in (
        "SAMPLE_BILLER_HOST", "DEMO_CLOSED", "DEMO_PUBLIC", "BROWSER_URL", "BROWSER_TOKEN", "BETTY_AI",
        "OWNER_WALLET",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BETTY_MODE", "demo")
    monkeypatch.setenv("AB_NO_THREADS", "1")
    monkeypatch.setenv("SESSION_SECRET", "dh-session")
    monkeypatch.setenv("LIGHTCHAIN_API_KEY", "")
    import server
    return importlib.reload(server).app


def _open_wallet(browser, origin, account):
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    context.route("**/sw.js*", lambda route: route.abort())
    page = context.new_page()
    signs = []

    def remember(payload):
        signs.append(1)
        return _sign_hex(account, str(payload))

    page.expose_function("bettySign", remember)
    page.add_init_script(
        """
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
        % json.dumps(account.address)
    )
    page.goto(origin + "/")
    page.locator('[data-action="sign-in"]').wait_for(state="visible", timeout=20000)
    page.locator('[data-action="sign-in"]').click()
    return context, page, signs


def _snap(page) -> str:
    try:
        text = page.locator("body").inner_text(timeout=2000)
    except Exception as exc:
        return type(exc).__name__
    return " ".join(text.split())[:500]


def test_the_page_joins_declines_and_picks_by_name(monkeypatch, tmp_path):
    from playwright.sync_api import sync_playwright

    app = _boot(monkeypatch, tmp_path)
    port = _port()
    server, thread = _serve(app, port)
    origin = f"http://127.0.0.1:{port}"
    try:
        _wait_url(origin + "/api/health")
        http = httpx.Client(base_url=origin, timeout=10)
        owner = Account.create()
        headers, company = _owner_desk(http, owner)
        _name_company(http, headers, FIRST)
        assert app.state.box.db.business(company)["display_name"] == FIRST
        joiner = Account.create()
        decliner = Account.create()
        _invite(http, headers, joiner.address, "approver")
        _invite(http, headers, decliner.address, "approver")
        second_owner = Account.create()
        second_headers, second_company = _owner_desk(http, second_owner)
        _name_company(http, second_headers, SECOND)
        picker = Account.create()
        _invite(http, headers, picker.address, "approver")
        _invite(http, second_headers, picker.address, "approver")
        for desk in (company, second_company):
            nonce = http.post("/api/members/invites/nonce", json={
                "wallet": picker.address, "business_id": desk, "verb": "join",
            })
            assert nonce.status_code == 200, nonce.text
            message = nonce.json()["message"]
            signed = Account.sign_message(encode_defunct(text=message), picker.key)
            accepted = http.post("/api/members/invites/accept", json={
                "wallet": picker.address, "message": message, "signature": signed.signature.hex(),
            })
            assert accepted.status_code == 200, accepted.text
        with sync_playwright() as play:
            browser = None
            try:
                try:
                    browser = play.chromium.launch(
                        channel="chrome", headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"],
                    )
                except Exception:
                    browser = play.chromium.launch(
                        headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"],
                    )
                app.state.box.limits.rows.clear()
                join_context, join_page, join_signs = _open_wallet(browser, origin, joiner)
                join_page.get_by_role("heading", name=f"Join {FIRST} as Approver?").wait_for(timeout=20000)
                assert len(join_signs) == 1
                join_page.get_by_role("button", name="Join").click()
                join_page.get_by_role("heading", name="Before anything else").wait_for(timeout=20000)
                assert len(join_signs) == 1
                join_context.close()

                app.state.box.limits.rows.clear()
                decline_context, decline_page, decline_signs = _open_wallet(browser, origin, decliner)
                decline_page.get_by_role("heading", name=f"Join {FIRST} as Approver?").wait_for(timeout=20000)
                assert len(decline_signs) == 1
                decline_page.get_by_role("button", name="Decline").click()
                decline_page.get_by_role("heading", name="Agent Betty").wait_for(timeout=20000)
                assert len(decline_signs) == 1
                assert "Before anything else" not in _snap(decline_page)
                decline_context.close()

                app.state.box.limits.rows.clear()
                pick_context, pick_page, pick_signs = _open_wallet(browser, origin, picker)
                pick_page.get_by_role("heading", name="Which company?").wait_for(timeout=20000)
                assert len(pick_signs) == 1
                pick_page.get_by_role("button", name=f"{SECOND} · Approver").click()
                pick_page.get_by_role("heading", name="Before anything else").wait_for(timeout=20000)
                assert len(pick_signs) == 1
                token = pick_page.evaluate("sessionStorage.getItem('ab.token')")
                me = http.get("/api/me", headers=_headers(token))
                assert me.status_code == 200, me.text
                assert me.json()["business_id"] == second_company
                pick_context.close()
            finally:
                if browser is not None:
                    browser.close()
        assert app.state.box.db.accepted_members(decliner.address.lower()) == []
        left = [
            row["status"] for row in app.state.box.db.members(company)
            if row["wallet"] == decliner.address.lower()
        ]
        assert left == ["declined"]
        assert app.state.box.db.accepted_members(joiner.address.lower())[0]["business_id"] == company
    finally:
        server.should_exit = True
        thread.join(timeout=3)
