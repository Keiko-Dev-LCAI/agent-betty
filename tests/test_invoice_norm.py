"""Invoice ids compare as the same thing. The display keeps what the vendor wrote."""

from agents_parse import invoice_key, parse_invoice, possible_duplicate, read_invoice_id
from tests.test_agents_a2a import _owner, _partner, _reply, _send


CASES = [
    ("Invoice no. inv 2207", "inv 2207", "INV2207"),
    ("Invoice Number: INV_2207", "INV_2207", "INV2207"),
    ("Invoice # INV-2207", "INV-2207", "INV2207"),
    ("Invoice #: INV2207", "INV2207", "INV2207"),
    ("Bill no. ab 12", "ab 12", "AB12"),
    ("Invoice number: po-4401.a", "po-4401.a", "PO4401A"),
    ("INV: 88.12", "88.12", "8812"),
    ("Bill # Q9", "Q9", "Q9"),
    ("invoice #: zx_15", "zx_15", "ZX15"),
]


def test_the_same_id_reads_one_way_and_a_word_with_no_digit_does_not():
    for text, display, key in CASES:
        got, norm = read_invoice_id(text)
        assert got == display, text
        assert norm == key
        assert invoice_key(display) == invoice_key(key)
    assert read_invoice_id("Invoice no. hello") == ("", "")
    assert read_invoice_id("INVOICE NO: H-PDF") == ("H-PDF", "HPDF")
    assert read_invoice_id("From: Mill\nTotal 4.00") == ("", "")
    assert read_invoice_id("Invoice date: 2026-12-18") == ("", "")
    assert read_invoice_id("Please quote invoice KX-4418 today") == ("KX-4418", "KX4418")
    assert read_invoice_id("Ref bill MB 77 received") == ("MB 77", "MB77")
    assert read_invoice_id("Ship to the billing office on pier 4") == ("", "")
    asked = parse_invoice(
        "Please quote invoice KX-4418 today\nFROM: Mill\nCream 4.00\nTotal 4.00",
        "Mill", "", "",
    )
    assert asked["invoice_number"] == "KX-4418"
    assert asked["invoice_key"] == "KX4418"
    parsed = parse_invoice("Invoice # INV-2207\nFROM: Mill\nCream 4.00\nTotal 4.00", "Mill", "", "")
    assert parsed["invoice_number"] == "INV-2207"
    assert parsed["invoice_key"] == "INV2207"


def test_a_second_spelling_is_refused_and_a_near_amount_needs_review(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENT_RATE_PER_MIN", "200")
    client, headers = _owner(monkeypatch, tmp_path)
    key, _pid = _partner(client, headers)
    first = (
        "Invoice # INV-2207\nFROM: NORTHPIER DAIRY\nInvoice date: 2026-12-01\n"
        "CREAM 12.00\nTOTAL 12.00"
    )
    filed = _reply(_send(client, key, first))
    assert "filed invoice" in filed.lower(), filed
    assert "already on file" not in filed.lower()
    twin = (
        "Invoice #: INV2207\nFROM: NORTHPIER DAIRY\nInvoice date: 2026-12-02\n"
        "CREAM 12.00\nTOTAL 12.00"
    )
    again = _reply(_send(client, key, twin))
    assert "already on file" in again.lower(), again
    near = (
        "Invoice # QX-15\nFROM: NORTHPIER DAIRY\nInvoice date: 2026-12-10\n"
        "CREAM 12.00\nTOTAL 12.00"
    )
    held = _reply(_send(client, key, near))
    assert "possible duplicate" in held.lower(), held
    inbox = client.get("/api/agents/inbox", headers=headers).json()["bills"]
    saved = [row for row in inbox if row["invoice_number"] == "QX-15"]
    assert len(saved) == 1
    assert saved[0]["status"] == "Waiting approval"
    assert int(saved[0]["payable"]) == 0
    stranger = (
        "Invoice # QX-16\nFROM: NORTHPIER DAIRY\nInvoice date: 2026-09-01\n"
        "CREAM 12.00\nTOTAL 12.00"
    )
    assert possible_duplicate(1200, "2026-12-01", [{"amount_cents": 1200, "invoice_date": "2026-09-01"}]) is False
    clear = _reply(_send(client, key, stranger))
    assert "possible duplicate" not in clear.lower(), clear
