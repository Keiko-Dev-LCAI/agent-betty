import pytest

from markpaid import mark_paid_check

INVOICE = {"amount_cents": 123450, "vendor_site": "https://vendor.com/pay"}


def _conf(**kwargs):
    base = {
        "conf_number": "AB12",
        "amount_text": "$1,234.50",
        "date_text": "2026-12-15",
        "page_host": "vendor.com",
        "screenshot_id": "shot-1",
    }
    base.update(kwargs)
    return base


def test_exact_match():
    result = mark_paid_check(INVOICE, _conf())
    assert result["status"] == "Paid"
    assert result["reasons"] == []
    assert result["paid_date"] == "2026-12-15"


def test_amount_formats():
    for text in ("$1,234.50", "1234.5", "USD 1,234.50"):
        result = mark_paid_check(INVOICE, _conf(amount_text=text))
        assert result["status"] == "Paid", text


def test_amount_off_by_one_cent():
    result = mark_paid_check(INVOICE, _conf(amount_text="$1,234.51"))
    assert result["status"] == "Needs review"
    assert any("1,234.51" in reason and "1,234.50" in reason for reason in result["reasons"])


def test_partial_payment():
    result = mark_paid_check(INVOICE, _conf(partial=True))
    assert result["status"] == "Needs review"
    assert "Partial payment." in result["reasons"]


def test_no_confirmation_number():
    result = mark_paid_check(INVOICE, _conf(conf_number="AB"))
    assert result["status"] == "Needs review"
    assert "No confirmation number was found." in result["reasons"]


def test_wrong_host():
    result = mark_paid_check(INVOICE, _conf(page_host="other.example"))
    assert result["status"] == "Needs review"
    assert any("other.example" in reason for reason in result["reasons"])


def test_lookalike_host():
    result = mark_paid_check(INVOICE, _conf(page_host="vendor.com.evil.net"))
    assert result["status"] == "Needs review"
    assert any("vendor.com.evil.net" in reason for reason in result["reasons"])


def test_real_subdomain_passes():
    result = mark_paid_check(INVOICE, _conf(page_host="pay.vendor.com"))
    assert result["status"] == "Paid"


@pytest.mark.parametrize("text", [
    "12/15/2026",
    "Dec 15, 2026",
    "December 15, 2026",
    "2026-12-15",
    "15 Dec 2026",
])
def test_date_formats(text):
    result = mark_paid_check(INVOICE, _conf(date_text=text))
    assert result["status"] == "Paid"
    assert result["paid_date"] == "2026-12-15"


def test_unparseable_date():
    result = mark_paid_check(INVOICE, _conf(date_text="tomorrow"))
    assert result["status"] == "Needs review"
    assert "The payment date could not be read." in result["reasons"]
    assert result["paid_date"] is None
