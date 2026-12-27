"""A demo keeps the payment screens and stores a practice result.

No wallet request and no request that leaves the server, except the sample
supplier receipt, which is named and passed an explicit demo mode.
"""

import importlib.util
import io
import socket
import zipfile
from pathlib import Path

import pytest

import backup
import demopractice
import outbound
import payrun
from agents_a2a import build_card, lookup_usdot

ROOT = Path(__file__).resolve().parents[1]

_spec = importlib.util.spec_from_file_location("betty_practice_api", Path(__file__).with_name("test_api.py"))
_api = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_api)
_fresh = _api._fresh
_sign_in = _api._sign_in
_agree_and_pin = _api._agree_and_pin


def _owner(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="demo")
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    return client, headers


def _pin():
    return _agree_and_pin.__defaults__[0]


def _detail(response):
    body = response.json()
    return str(body.get("detail") or "")


def test_the_practice_agent_is_quoted_and_settled_without_leaving(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    pin = _pin()
    turned = client.post(
        "/api/agents/settings",
        headers=headers,
        json={"outside_on": True, "daily_cap_cents": 5},
    )
    assert turned.status_code == 200, turned.status_code
    agents = client.get("/api/agents/partners", headers=headers).json()["outside_agents"]
    assert len(agents) == 1
    assert agents[0]["card_url"] == demopractice.PRACTICE_CARD
    assert agents[0]["name"] == demopractice.PRACTICE_NAME
    left = []

    def boom(*_args, **_kwargs):
        left.append("send")
        raise AssertionError("left the server")

    monkeypatch.setattr(outbound, "send", boom)
    quoted = client.post(
        "/api/agents/outside/quote",
        headers=headers,
        json={"agent_id": agents[0]["id"], "bill_id": "b-sample", "text": "Count the sample crates.", "payment_pin": pin},
    )
    assert quoted.status_code == 200, quoted.text
    quote = quoted.json()
    assert quote["practice"] is True
    assert quote["price"] == "Practice"
    assert quote["payee"] == ""
    assert quote["network"] == ""
    assert "accept" not in quote
    assert quote["answer"].startswith("Practice")
    assert demopractice.DEMO_NOTE in quote["answer"]
    assert "0x" not in quoted.text
    settled = client.post(
        "/api/agents/outside/settle",
        headers=headers,
        json={"quote_id": quote["quote_id"], "payment_pin": pin},
    )
    assert settled.status_code == 200, settled.text
    result = settled.json()
    assert result["practice"] is True
    assert result["price"] == "Practice"
    assert result["tx_hash"] == ""
    assert result["basescan"] == ""
    assert result["link_tx"] == ""
    assert result["payee"] == ""
    assert result["answer"].startswith("Practice")
    assert "0x" not in settled.text
    pays = client.get("/api/agents/partners", headers=headers).json()["outside_pays"]
    assert len(pays) == 1
    assert pays[0]["status"] == "Practice"
    assert pays[0]["amount"] == "Practice"
    assert pays[0]["tx_hash"] == ""
    assert pays[0]["basescan"] == ""
    assert pays[0]["answer"].startswith("Practice")
    assert left == []
    import server
    business_id = client.get("/api/me", headers=headers).json()["business_id"]
    targets = [str(row["target"] or "") for row in server.app.state.box.db.activity(business_id)]
    assert any(item.startswith("Practice") for item in targets)
    downloaded = client.post("/api/backup", headers=headers, json={"payment_pin": pin})
    assert downloaded.status_code == 200, downloaded.status_code
    archive = zipfile.ZipFile(io.BytesIO(downloaded.content))
    assert b"Practice" in archive.read("activity.json")
    assert b'"mode":"demo"' in archive.read("manifest.json")


def test_a_real_agent_already_on_a_demo_company_becomes_the_practice_agent(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    import outside_agent
    import server
    from db import now_iso
    database = server.app.state.box.db
    outside_agent.ensure(database)
    business_id = client.get("/api/me", headers=headers).json()["business_id"]
    with database.lock:
        database.conn.execute(
            """INSERT INTO outside_agents(id, business_id, card_url, name, skill_id, skill_name, call_cap_cents, created_at)
               VALUES(?,?,?,?,?,?,?,?)""",
            ("oa-old", business_id, "https://already.example/card.json", "Already", "check", "Check", 5, now_iso()),
        )
        database.conn.execute("INSERT INTO outside_seed(business_id) VALUES(?)", (business_id,))
        database.conn.commit()
    listed = client.get("/api/agents/partners", headers=headers).json()["outside_agents"]
    assert len(listed) == 1
    assert listed[0]["id"] == "oa-old"
    assert listed[0]["card_url"] == demopractice.PRACTICE_CARD
    assert listed[0]["name"] == demopractice.PRACTICE_NAME
    assert "already.example" not in client.get("/api/agents/partners", headers=headers).text
    removed = client.post("/api/agents/outside/oa-old/remove", headers=headers)
    assert removed.status_code == 200, removed.text
    assert client.get("/api/agents/partners", headers=headers).json()["outside_agents"] == []


def test_the_truck_check_answers_from_the_sample_carrier_only():
    seen = []

    def transport(payload):
        seen.append(payload)
        return {}

    sample = lookup_usdot(demopractice.sample_carrier_number(), transport=transport, mode="demo")
    other = lookup_usdot("1002003", transport=transport, mode="demo")
    assert seen == []
    assert sample["display"].startswith("Practice")
    assert demopractice.DEMO_NOTE in sample["display"]
    assert other["display"] == "The demo checks only the sample carrier."
    assert demopractice.sample_carrier_number() not in other["display"]


def test_a_demo_restore_accepts_only_a_demo_backup(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    pin = _pin()
    import server
    database = server.app.state.box.db
    business_id = client.get("/api/me", headers=headers).json()["business_id"]
    with database.lock:
        before = database.conn.execute(
            "SELECT COUNT(*) AS n FROM records WHERE business_id=?", (business_id,),
        ).fetchone()["n"]
    empty = {"records": [], "members": [], "activity": [], "rules": {}}
    hosted = backup.build_zip(empty, "practice")
    refused = client.post(
        "/api/backup/restore",
        headers=headers,
        files={"file": ("company.betty-backup", hosted, "application/zip")},
        data={"payment_pin": pin},
    )
    assert refused.status_code == 400
    assert _detail(refused) == demopractice.RESTORE_REFUSAL
    with database.lock:
        after = database.conn.execute(
            "SELECT COUNT(*) AS n FROM records WHERE business_id=?", (business_id,),
        ).fetchone()["n"]
    assert after == before
    demo_zip = backup.build_zip({
        "records": [{
            "id": "b-practice", "kind": "bill", "iv": "iviviviviviviviv", "ciphertext": "Y2lwaGVydGV4dA==",
        }],
        "members": [], "activity": [], "rules": {},
    }, "practice", mode="demo")
    accepted = client.post(
        "/api/backup/restore",
        headers=headers,
        files={"file": ("company.betty-backup", demo_zip, "application/zip")},
        data={"payment_pin": pin},
    )
    assert accepted.status_code == 200, accepted.status_code
    with database.lock:
        count = database.conn.execute(
            "SELECT COUNT(*) AS n FROM records WHERE business_id=?", (business_id,),
        ).fetchone()["n"]
    assert count == 1


def test_a_demo_receipt_reaches_only_the_sample_supplier(monkeypatch):
    monkeypatch.setenv("SUPPLIER_PUBLIC_URL", "https://supplier.test/desk")
    monkeypatch.setattr(outbound, "allowed", lambda url, resolve=None: True)
    sent = []

    def grab(url, payload, version="1.0", mode=None):
        sent.append((url, mode))

    monkeypatch.setattr("outside_agent.send_a2a", grab)
    from agents_a2a import _push_receipt
    bill = {"id": "ag-1", "reply_to": "https://supplier.test/a2a", "invoice_number": "INV-1", "amount_cents": 100}
    _push_receipt(None, bill, "demo")
    assert outbound.drain()
    assert sent == [("https://supplier.test/a2a", "demo")]
    _push_receipt(None, dict(bill, reply_to="https://partner.example/a2a"), "demo")
    assert outbound.drain()
    assert sent == [("https://supplier.test/a2a", "demo")]


def test_the_demo_card_says_no_invoice_will_be_paid():
    demo = build_card("https://agentbetty.win", "demo")
    hosted = build_card("https://agentbetty.win", "self-hosted")
    assert demo.description == demopractice.DEMO_NOTE
    assert "Confirm" in hosted.description
    assert demopractice.DEMO_NOTE not in hosted.description


def test_a_sample_agent_invoice_is_not_paid_on_a_website(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    import server
    from db import now_iso
    database = server.app.state.box.db
    business_id = client.get("/api/me", headers=headers).json()["business_id"]
    with database.lock:
        database.conn.execute(
            """INSERT INTO agent_bills(id, business_id, partner_id, vendor_id, invoice_number, amount_cents, kind, status, flags, reply_to, created_at, payable)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                "ag-sample", business_id, "p1", "v1", "SAMPLE-1", 100, "site",
                "Approved, waiting for Betty", "sample", "", now_iso(), 1,
            ),
        )
        database.conn.commit()
    with pytest.raises(payrun.PayError) as caught:
        payrun._bind_agent_bill(database, {"bill_id": "ag-sample", "business_id": business_id, "mode": "demo"})
    assert caught.value.message == demopractice.DEMO_NOTE


def test_the_wallet_opens_only_when_the_result_is_not_practice():
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    outside = app.split("async function outsidePay", 1)[1].split("async function payAgentLcai", 1)[0]
    lcai = app.split("async function payAgentLcai", 1)[1].split("async function refreshAlerts", 1)[0]
    assert outside.index("if (!quote.practice)") < outside.index("signBaseUsdc")
    practice_lcai = lcai.split("if (prepared.practice)", 1)[1].split("const tx = await sendValueTransaction", 1)[0]
    assert "sendValueTransaction" not in practice_lcai
    assert "finishAgentAnchor" not in practice_lcai
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    money = view.split("const practice = quote.practice === true;", 1)[1].split("panel =", 1)[0]
    shown = money.split("?", 1)[1].split(":", 1)[0]
    assert "Practice" in shown
    assert "Payee" not in shown
    reply = (ROOT / "static/js/agent-reply.js").read_text(encoding="utf-8")
    assert 'price === "Practice"' in reply


def test_a_demo_calendar_does_not_resolve_the_pasted_link(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)

    def boom(*_args, **_kwargs):
        raise AssertionError("name lookup")

    monkeypatch.setattr(socket, "getaddrinfo", boom)
    fetched = client.post(
        "/api/calendar/fetch",
        headers=headers,
        json={"url": "https://calendar.example/feed.ics", "zone": "UTC"},
    )
    assert fetched.status_code == 200, fetched.text
    body = fetched.json()
    assert body["practice"] is True
    assert body["events"][0]["title"].startswith("Practice")
    assert "calendar.example" not in fetched.text
