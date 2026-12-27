"""Invoice totals come from the labelled line. Model amounts are dollars."""

from agents_a2a import _cents_of, _cross_flags
from agents_parse import parse_invoice
from tests.test_agents_a2a import _owner, _partner, _reply, _send


def test_the_total_line_is_the_lcai_amount():
    text = "INVOICE NO: PK-64\nFROM: Plover Malt\nShipping 2.5 LCAI / Amount due 64 LCAI"
    parsed = parse_invoice(text, "Plover Malt", "", "")
    assert parsed["lcai"] == "64"
    assert parsed["lcai"] != "2.5"
    assert parsed["payable"] is True
    assert "needs review" not in parsed["flags"]


def test_a_dollar_invoice_stays_dollars_when_it_mentions_lcai():
    text = "INVOICE NO: PK-14\nFROM: Plover Malt\nMalt 18.40\nTOTAL 18.40\nWe also accept LCAI"
    parsed = parse_invoice(text, "Plover Malt", "", "")
    assert parsed["lcai"] == ""
    assert parsed["amount_cents"] == 1840
    assert parsed["payable"] is True
    assert "other text" in parsed["flags"]


def test_a_fee_in_another_currency_does_not_replace_the_total():
    text = "INVOICE NO: PK-13\nFROM: Plover Malt\nMalt 18.40\nHandling 0.05 LCAI\nTOTAL 18.40"
    parsed = parse_invoice(text, "Plover Malt", "", "")
    assert parsed["lcai"] == ""
    assert parsed["amount_cents"] == 1840
    assert parsed["payable"] is False
    assert "needs review" in parsed["flags"]


def test_two_totals_need_review():
    text = "INVOICE NO: PK-2\nFROM: Plover Malt\nMalt 10.00\nTotal 10.00\nAmount due 12.00"
    parsed = parse_invoice(text, "Plover Malt", "", "")
    assert parsed["payable"] is False
    assert parsed["lcai"] == ""
    assert parsed["amount_cents"] == 0
    assert "needs review" in parsed["flags"]


def test_two_currencies_on_one_total_need_review():
    text = "INVOICE NO: PK-3\nFROM: Plover Malt\nMalt 40.00\nAmount due $40.00 or 3 LCAI"
    parsed = parse_invoice(text, "Plover Malt", "", "")
    assert parsed["payable"] is False
    assert parsed["lcai"] == ""
    assert "needs review" in parsed["flags"]


def test_model_amounts_are_dollars():
    text = "INVOICE NO: PK-48\nFROM: Plover Malt\nMalt 48.00\nTOTAL 48.00"
    for total in (48, "48.00", 48.0):
        assert _cents_of(total) == 4800
        flags = _cross_flags(
            text,
            {
                "total": total,
                "invoice_number": "PK-48",
                "vendor": "Plover Malt",
                "line_items": [{"description": "Malt", "amount": total}],
            },
        )
        assert "needs review" not in flags, total
        assert "wrong total" not in flags, total
    assert _cents_of(4800) == _cents_of("4800") == 480000
    coined = _cross_flags(
        "INVOICE NO: PK-64\nFROM: Plover Malt\nShipping 2.5 LCAI / Amount due 64 LCAI",
        {"total": "64 LCAI", "invoice_number": "PK-64", "vendor": "Plover Malt"},
    )
    assert "needs review" not in coined
    bare = _cross_flags(
        "INVOICE NO: PK-64\nFROM: Plover Malt\nShipping 2.5 LCAI / Amount due 64 LCAI",
        {"total": 2.5, "invoice_number": "PK-64", "vendor": "Plover Malt"},
    )
    assert "needs review" in bare


def test_a_partner_needs_a_vendor_name(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    missing = client.post(
        "/api/agents/partners",
        headers=headers,
        json={"name": "Plover Desk", "vendor_id": "v-plover", "vendor_name": ""},
    )
    assert missing.status_code == 400
    assert "vendor" in missing.json()["detail"].lower()
    omitted = client.post(
        "/api/agents/partners",
        headers=headers,
        json={"name": "Plover Desk", "vendor_id": "v-plover"},
    )
    assert omitted.status_code == 400
    key, _pid = _partner(
        client,
        headers,
        name="Plover Desk",
        vendor_id="v-plover",
        vendor_name="Plover Malt",
        saved_account="PM-19",
    )
    reply = _reply(_send(client, key, "INVOICE NO: PK-64\nFROM: Plover Malt\nShipping 2.5 LCAI / Amount due 64 LCAI"))
    assert "filed" in reply.lower(), reply
    bill = client.get("/api/agents/inbox", headers=headers).json()["bills"][0]
    assert bill["lcai"] == "64"
    assert bill["kind"] == "lcai"
    assert bill["title"] == "Pay an AI agent in LCAI"
    usd = _reply(_send(client, key, "INVOICE NO: PK-14\nFROM: Plover Malt\nMalt 18.40\nTOTAL 18.40\nWe also accept LCAI"))
    assert "filed" in usd.lower(), usd
    rows = client.get("/api/agents/inbox", headers=headers).json()["bills"]
    dollar = next(row for row in rows if row["invoice_number"] == "PK-14")
    assert dollar["kind"] == "site"
    assert dollar["lcai"] == ""
    assert dollar["amount_cents"] == 1840
