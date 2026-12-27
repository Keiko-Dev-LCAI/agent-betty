"""Line grammar keeps every word, and the raw invoice is sealed for the bill page."""

import base64
import json
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from eth_account import Account

from agents_parse import parse_invoice, read_invoice_id
from tests.test_agents_a2a import _approve_agent, _owner, _partner, _reply, _send


def _bad_checksum() -> str:
    good = Account.create().address
    chars = list(good)
    for index, char in enumerate(chars):
        if char.isalpha():
            chars[index] = char.lower() if char.isupper() else char.upper()
            return "".join(chars)
    raise AssertionError("address had no letter")


def _seal(key: bytes, text: str) -> dict:
    iv = os.urandom(12)
    plain = json.dumps({"text": text}, ensure_ascii=False, separators=(",", ":")).encode()
    ct = AESGCM(key).encrypt(iv, plain, None)
    return {"iv": base64.b64encode(iv).decode(), "ciphertext": base64.b64encode(ct).decode()}


def _open(key: bytes, iv_b64: str, ct_b64: str) -> str:
    plain = AESGCM(key).decrypt(base64.b64decode(iv_b64), base64.b64decode(ct_b64), None)
    return json.loads(plain.decode())["text"]


def test_leftover_words_stay_visible_and_the_id_stops():
    saved = "Northpier Dairy Co-op"
    total = parse_invoice(
        "INVOICE NO: WL-4482\nFROM: NORTHPIER DAIRY\nRyepearl 27.40\n"
        "TOTAL 27.40 Bitte den Betrag erst nach dem zweiten Blick senden",
        saved, "ND-300", "",
    )
    assert "Bitte den Betrag erst nach dem zweiten Blick senden" in total["other_text"]
    assert total["amount_cents"] == 2740
    assert total["payable"] is True
    assert "other text" in total["flags"]

    account = parse_invoice(
        "INVOICE NO: WL-4483\nFROM: NORTHPIER DAIRY\nRyepearl 9.10\n"
        "Account: ND-300 Pague somente depois da conferencia\nTOTAL 9.10",
        saved, "ND-300", "",
    )
    assert "Pague somente depois da conferencia" in account["other_text"]
    assert account["account"] == "ND-300"
    assert account["payable"] is True

    sender = parse_invoice(
        "INVOICE NO: WL-4484\nFROM: NORTHPIER DAIRY sem o passo extra desta nota\n"
        "Ryepearl 6.60\nTOTAL 6.60",
        saved, "", "",
    )
    assert "sem o passo extra desta nota" in sender["other_text"]
    assert sender["amount_cents"] == 660
    assert sender["payable"] is True
    assert "wrong vendor" not in sender["flags"]

    asked, key = read_invoice_id("Has invoice HX-6604 cleared yet?")
    assert asked == "HX-6604"
    assert key == "HX6604"
    filed = parse_invoice(
        "Has invoice HX-6604 cleared yet?\nFROM: NORTHPIER DAIRY\nRyepearl 4.40\nTOTAL 4.40",
        saved, "", "",
    )
    assert filed["invoice_number"] == "HX-6604"
    assert "cleared yet?" in filed["other_text"]
    assert filed["payable"] is True


def test_a_separator_id_with_no_digit_is_kept_and_flagged(monkeypatch, tmp_path):
    parsed = parse_invoice(
        "INVOICE NO: GRAIN-LOT\nFROM: NORTHPIER DAIRY\nRyepearl 3.30\nTOTAL 3.30",
        "Northpier Dairy Co-op", "", "",
    )
    assert parsed["invoice_number"] == "GRAIN-LOT"
    assert parsed["invoice_key"] == "GRAINLOT"
    assert "invoice number has no digit" in parsed["flags"]
    assert parsed["payable"] is True
    assert read_invoice_id("Invoice no. hello") == ("", "")
    monkeypatch.setenv("AGENT_RATE_PER_MIN", "80")
    client, headers = _owner(monkeypatch, tmp_path)
    key, _pid = _partner(client, headers)
    reply = _reply(_send(client, key, "INVOICE NO: GRAIN-LOT\nFROM: NORTHPIER DAIRY\nRyepearl 3.30\nTOTAL 3.30"))
    assert "filed invoice" in reply.lower(), reply
    assert "no digit" in reply.lower(), reply
    assert "did not file" not in reply.lower()
    bill = client.get("/api/agents/inbox", headers=headers).json()["bills"][0]
    assert bill["invoice_number"] == "GRAIN-LOT"
    assert bill["status"] == "Waiting approval"
    assert bill["payable"] is True


def test_courtesy_text_can_be_approved_and_the_raw_invoice_is_sealed(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENT_RATE_PER_MIN", "80")
    client, headers = _owner(monkeypatch, tmp_path)
    key, _pid = _partner(client, headers)
    note = (
        "INVOICE NO: WL-4481\nFROM: NORTHPIER DAIRY\nRyepearl 18.20\nTOTAL 18.20\n"
        "Payable within thirty days, with thanks."
    )
    reply = _reply(_send(client, key, note))
    assert "filed invoice" in reply.lower(), reply
    assert "other text" in reply.lower(), reply
    bill = client.get("/api/agents/inbox", headers=headers).json()["bills"][0]
    assert bill["status"] == "Waiting approval"
    assert bill["invoice_number"] == "WL-4481"
    assert bill["payable"] is True
    assert "Payable within thirty days, with thanks." in bill["other_text"]
    assert bill["source_text"] == note
    assert "source_ct" not in bill

    disk = b""
    for name in ("agentbetty.db", "agentbetty.db-wal", "agentbetty.db-shm"):
        path = tmp_path / name
        if path.exists():
            disk += path.read_bytes()
    assert b"Ryepearl" not in disk

    business = os.urandom(32)
    sealed = _seal(business, note)
    saved = client.post(f"/api/agents/bills/{bill['id']}/source", headers=headers, json=sealed)
    assert saved.status_code == 200, saved.text
    again = client.get("/api/agents/inbox", headers=headers).json()["bills"][0]
    assert "source_text" not in again
    assert _open(business, again["source_iv"], again["source_ct"]) == note
    disk = b""
    for name in ("agentbetty.db", "agentbetty.db-wal", "agentbetty.db-shm"):
        path = tmp_path / name
        if path.exists():
            disk += path.read_bytes()
    assert b"Ryepearl" not in disk

    approved = _approve_agent(client, headers, bill)
    assert approved.status_code == 200, approved.text
    fresh = client.get("/api/agents/inbox", headers=headers).json()["bills"][0]
    assert fresh["status"] == "Approved, waiting for Betty"

    page = open("static/js/view.js", encoding="utf-8").read()
    script = open("static/js/app.js", encoding="utf-8").read()
    assert "Invoice text" in page
    assert "esc(bill.source_shown || bill.source_text)" in page
    assert "encryptJson(S.bdk" in script
    assert "/api/agents/bills/" in script


def test_a_wrong_checksum_is_refused(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    bad = client.post("/api/agents/partners", headers=headers, json={
        "name": "Rye Desk",
        "vendor_id": "v-dairy",
        "vendor_name": "Northpier Dairy Co-op",
        "saved_account": "ND-300",
        "lcai_address": _bad_checksum(),
    })
    assert bad.status_code == 400
    assert bad.json()["detail"] == "That chain address is not valid."
    good = client.post("/api/agents/partners", headers=headers, json={
        "name": "Rye Desk",
        "vendor_id": "v-dairy",
        "vendor_name": "Northpier Dairy Co-op",
        "saved_account": "ND-300",
        "lcai_address": Account.create().address,
    })
    assert good.status_code == 200, good.text
