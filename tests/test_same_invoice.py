"""One comparison for a repeated invoice, on every desk save and on an agent file."""

from pathlib import Path

from fastapi import HTTPException

from tests.termseal import attach
from tests.test_api import _accept, _agree_and_pin, _fresh, _invite_approver, _share_vault, _sign_in

ROOT = Path(__file__).resolve().parents[1]
PIN = "482913"
SITE = "https://pay.linen-mill.example/bill"
PAYEE = "Linen Mill"


def _company(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _who, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    return client, headers


def _body(bill_id, invoice, vendor, cents=3308, due="", separate=False, pin="", rev=None):
    body = attach({
        "kind": "bill",
        "id": bill_id,
        "iv": "iviviviviviviviv",
        "ciphertext": "Y2lwaGVydGV4dA==",
        "amount_cents": cents,
        "payee": PAYEE,
        "invoice_number": invoice,
        "vendor_site": SITE,
        "pay_site": SITE,
        "vendor_id": vendor,
        "due_date": due,
    })
    if separate:
        body["separate"] = True
        body["payment_pin"] = pin
    if rev is not None:
        body["base_rev"] = int(rev)
    return body


def _post(client, headers, bill_id, invoice, vendor, **extra):
    return client.post("/api/records", headers=headers, json=_body(bill_id, invoice, vendor, **extra))


def _alerts(client, headers):
    rows = client.get("/api/alerts/security", headers=headers).json()["alerts"]
    return [row for row in rows if row["rule"] == "duplicate"]


def _ids(client, headers):
    rows = client.get("/api/records", headers=headers, params={"kind": "bill"}).json()["records"]
    return {row["id"] for row in rows}


def _fn(source, name):
    marker = f"function {name}("
    start = source.index(marker)
    ends = []
    for token in ("\nasync function ", "\nfunction "):
        found = source.find(token, start + len(marker))
        if found != -1:
            ends.append(found)
    return source[start:min(ends) if ends else len(source)]


def _py(source, name):
    marker = f"def {name}("
    start = source.index(marker)
    nxt = source.find("\n    def ", start + len(marker))
    return source[start:nxt if nxt != -1 else len(source)]


def test_hand_office_and_agent_use_one_comparison():
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    words = (ROOT / "static/js/words.js").read_text(encoding="utf-8")
    server = (ROOT / "server.py").read_text(encoding="utf-8")
    agent = (ROOT / "agents_a2a.py").read_text(encoding="utf-8")
    assert 'saveNew("bill"' in _fn(app, "saveBill")
    assert 'saveExisting("bill"' in _fn(app, "saveBill")
    assert 'saveNew("bill"' in _fn(app, "saveDraftInvoice")
    assert 'saveNew("bill"' in _fn(app, "saveIntakeDraft")
    assert 'saveNew("bill"' in _fn(app, "seedDemo")
    assert app.count('saveNew("bill"') == 4
    assert "commitRecord(" in _fn(app, "saveNew")
    assert "commitRecord(" in _fn(app, "saveExisting")
    assert 'error.detail.code === "same_invoice"' in _fn(app, "commitRecord")
    note = _fn(view, "separateNote")
    assert "Date " in note and "Amount " in note and "Status " in note
    assert "separate-confirm" in note
    assert "An Owner must confirm this." in note
    assert "bill_separate:" in words
    assert server.count("_require_separate(") >= 2
    assert "same_saved_bills(" in _py(agent, "_file")


def test_a_new_invoice_saves_and_a_repeat_waits_for_the_owner(monkeypatch, tmp_path):
    client, headers = _company(monkeypatch, tmp_path)
    vendor = "v-linen-3308"
    fresh = _post(client, headers, "b-linen-3308", "LN-3308", vendor)
    assert fresh.status_code == 200, fresh.text
    other = _post(client, headers, "b-linen-4419", "LN-4419", vendor)
    assert other.status_code == 200, other.text
    assert _alerts(client, headers) == []
    asked = _post(client, headers, "b-linen-3308b", "ln 3308", vendor)
    assert asked.status_code == 409, asked.text
    detail = asked.json()["detail"]
    assert detail["code"] == "same_invoice"
    assert detail["match"]["id"] == "b-linen-3308"
    assert detail["match"]["amount_cents"] == 3308
    assert detail["match"]["paid"] is False
    assert "b-linen-3308b" not in _ids(client, headers)
    wool = _post(client, headers, "b-wool-3308", "LN-3308", "v-wool-3308")
    assert wool.status_code == 200, wool.text
    assert _alerts(client, headers) == []
    empty = _post(client, headers, "b-linen-empty", "ln-3308", vendor, separate=True, pin="")
    assert empty.status_code == 400, empty.text
    assert empty.json()["detail"] == "Enter your payment PIN."
    assert "b-linen-empty" not in _ids(client, headers)
    wrong = _post(client, headers, "b-linen-wrong", "LN3308", vendor, separate=True, pin="000000")
    assert wrong.status_code == 403, wrong.text
    assert wrong.json()["detail"] == "Wrong payment PIN."
    assert "b-linen-wrong" not in _ids(client, headers)
    saved = _post(client, headers, "b-linen-3308b", "ln 3308", vendor, separate=True, pin=PIN)
    assert saved.status_code == 200, saved.text
    assert _alerts(client, headers) == []
    rows = client.get("/api/activity", headers=headers).json()["entries"]
    answer = [row for row in rows if row["action"] == "bill_separate" and row["target"] == "b-linen-3308b"]
    assert len(answer) == 1
    assert answer[0]["details_ct"] == "b-linen-3308"


def test_a_later_edit_asks_the_same_question(monkeypatch, tmp_path):
    client, headers = _company(monkeypatch, tmp_path)
    vendor = "v-flax-2201"
    base = _post(client, headers, "b-flax-base", "FL-BASE", vendor, due="2026-03-01")
    assert base.status_code == 200, base.text
    edited = _post(client, headers, "b-flax-edit", "FL-EDIT", vendor, due="2026-03-01")
    assert edited.status_code == 200, edited.text
    me = client.get("/api/me", headers=headers).json()
    import server

    box = client.app.state.box
    before = box.db.bill_terms(me["business_id"], "b-flax-edit")["terms_digest"]
    asked = client.put(
        "/api/records/b-flax-edit",
        headers=headers,
        json=_body("b-flax-edit", "fl-base", vendor, due="2026-03-01", rev=edited.json()["rev"]),
    )
    assert asked.status_code == 409, asked.text
    assert asked.json()["detail"]["code"] == "same_invoice"
    assert asked.json()["detail"]["match"]["id"] == "b-flax-base"
    assert box.db.bill_terms(me["business_id"], "b-flax-edit")["terms_digest"] == before
    confirmed = client.put(
        "/api/records/b-flax-edit",
        headers=headers,
        json=_body(
            "b-flax-edit", "fl-base", vendor, due="2026-03-01",
            separate=True, pin=PIN, rev=edited.json()["rev"],
        ),
    )
    assert confirmed.status_code == 200, confirmed.text
    assert _alerts(client, headers) == []
    rows = client.get("/api/activity", headers=headers).json()["entries"]
    answer = [row for row in rows if row["action"] == "bill_separate" and row["target"] == "b-flax-edit"]
    assert len(answer) == 1
    assert answer[0]["details_ct"] == "b-flax-base"


def test_the_same_number_outside_the_window_is_a_different_bill(monkeypatch, tmp_path):
    client, headers = _company(monkeypatch, tmp_path)
    vendor = "v-flax-2201"
    first = _post(client, headers, "b-flax-2201", "FL-2201", vendor, due="2026-03-01")
    assert first.status_code == 200, first.text
    later = _post(client, headers, "b-flax-2201b", "fl-2201", vendor, due="2026-03-09")
    assert later.status_code == 200, later.text
    assert _alerts(client, headers) == []


def test_an_approver_cannot_confirm(monkeypatch, tmp_path):
    from eth_account import Account

    client, headers = _company(monkeypatch, tmp_path)
    vendor = "v-linen-3308"
    made = _post(client, headers, "b-linen-3308", "LN-3308", vendor)
    assert made.status_code == 200, made.text
    approver = Account.from_key("0x" + "6d" * 32)
    invited = _invite_approver(client, headers, approver.address)
    _accept(client, approver.key, invited["business_id"])
    _share_vault(client, headers, invited["id"])
    _who, approver_headers = _sign_in(client, approver.key, invited["business_id"])
    _agree_and_pin(client, approver_headers, "135790")
    denied = _post(
        client, approver_headers, "b-linen-3308b", "ln 3308", vendor, separate=True, pin="135790",
    )
    assert denied.status_code == 403, denied.text
    assert denied.json()["detail"] == "Owner only"
    assert "b-linen-3308b" not in _ids(client, headers)
    import server

    me = client.get("/api/me", headers=headers).json()
    member = {
        "business_id": me["business_id"],
        "role": "approver",
        "wallet": approver.address,
        "id": invited["id"],
    }
    body = _body("b-linen-direct", "ln 3308", vendor, separate=True, pin="135790")
    try:
        server._require_separate(client.app.state.box, member, "b-linen-direct", body)
    except HTTPException as exc:
        assert exc.status_code == 403
        assert exc.detail == "Owner only"
    else:
        raise AssertionError("a non-owner confirm must be refused")
    assert "b-linen-direct" not in _ids(client, headers)
