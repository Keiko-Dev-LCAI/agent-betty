"""A payment date that has not come is not Paid.

The old check accepted any readable date, and the autopay match accepted
seven days either side of the due date. A charge dated four days ahead was
marked Paid. Yesterday, today, and one day ahead still count. Two time zones
see a different today from the same clock.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

from autopay import judge_check
from markpaid import mark_paid_check, scheduled_sentence
from payrun import _finish_from_page

NOW = datetime(2026, 12, 23, 20, 0, tzinfo=ZoneInfo("UTC"))
INVOICE = {"amount_cents": 1200, "vendor_site": "https://vendor.com/pay"}
SENTENCE = "Scheduled for Dec 27, 2026. Not paid yet."


def _conf(text):
    return {
        "conf_number": "AB12CD",
        "amount_text": "$12.00",
        "date_text": text,
        "page_host": "vendor.com",
    }


def _check(zone, text):
    invoice = {**INVOICE, "zone": zone, "now": NOW}
    return mark_paid_check(invoice, _conf(text))


def test_a_future_day_is_not_paid_in_two_zones():
    expect = {
        "America/New_York": {
            "Dec 22, 2026": "Paid",
            "Dec 23, 2026": "Paid",
            "Dec 24, 2026": "Paid",
            "Dec 27, 2026": "scheduled",
        },
        "Pacific/Auckland": {
            "Dec 23, 2026": "Paid",
            "Dec 24, 2026": "Paid",
            "Dec 25, 2026": "Paid",
            "Dec 27, 2026": "scheduled",
        },
    }
    for zone, rows in expect.items():
        for text, status in rows.items():
            result = _check(zone, text)
            assert result["status"] == status, (zone, text, result)
            if status == "scheduled":
                assert result["reasons"] == [SENTENCE]


def test_check_autopay_leaves_a_future_charge_unpaid():
    spec = {
        "vendor_id": "v-dairy",
        "vendor_site": "https://vendor.com/pay",
        "today": "2026-12-23",
        "zone": "America/New_York",
        "max_cents": 5000,
        "bills": [{
            "id": "b-nd5",
            "invoice_number": "ND-1042",
            "amount_cents": 1200,
            "due_date": "2026-12-27",
            "vendor_id": "v-dairy",
            "payee": "Northpier Dairy Co-op",
        }],
    }
    outline = {
        "title": "Charge history",
        "host": "vendor.com",
        "text": [
            "Invoice ND-1042",
            "Confirmation number SB-AUTO42",
            "Amount paid $12.00",
            "Payment date December 27, 2026",
        ],
        "headings": [],
        "buttons": [],
        "fields": [],
    }
    checked = judge_check(spec, outline)
    assert checked["status"] == "scheduled"
    assert checked["message"] == SENTENCE
    assert checked["matches"] == []


def _finish(intent, submitted, date_text, today, zone="America/New_York"):
    calls = []

    class DB:
        def get_run(self, _business, _run):
            return {"submitted": submitted}

        def update_run(self, *_args, **_kwargs):
            return None

        def append_activity(self, *_args):
            return None

        def note_paid(self, *_args, **_kwargs):
            return None

    def finish(status, message, receipt=None):
        calls.append((status, message, receipt))

    spec = {
        "intent": intent,
        "business_id": "biz",
        "wallet": "desk",
        "amount_cents": 1200,
        "vendor_site": "https://vendor.com/pay",
        "today": today,
        "zone": zone,
        "bill_id": "b-nd5",
    }
    outline = {
        "host": "vendor.com",
        "title": "Receipt",
        "text": [
            "Confirmation number AB12CD",
            "Amount paid $12.00",
            f"Payment date {date_text}",
        ],
    }
    _finish_from_page(DB(), "run-f11", spec, outline, None, finish)
    return calls


def test_pay_now_and_check_payment_reject_a_future_date():
    for intent, submitted in (("", 1), ("check_payment", 0)):
        future = _finish(intent, submitted, "December 27, 2026", "2026-12-23")
        assert future == [("scheduled", SENTENCE, None)], (intent, future)
        today = _finish(intent, submitted, "December 23, 2026", "2026-12-23")
        assert today[0][0] == "paid", (intent, today)


# Yesterday, today, one day ahead, and four days ahead. Auckland is a day later
# than New York on the same UTC clock, so its "today" is 2026-12-24.
PATHS = {
    "America/New_York": (
        "2026-12-23",
        (
            ("2026-12-22", "December 22, 2026", "paid"),
            ("2026-12-23", "December 23, 2026", "paid"),
            ("2026-12-24", "December 24, 2026", "paid"),
            ("2026-12-27", "December 27, 2026", "scheduled"),
        ),
    ),
    "Pacific/Auckland": (
        "2026-12-24",
        (
            ("2026-12-23", "December 23, 2026", "paid"),
            ("2026-12-24", "December 24, 2026", "paid"),
            ("2026-12-25", "December 25, 2026", "paid"),
            ("2026-12-28", "December 28, 2026", "scheduled"),
        ),
    ),
}


def _autopay(zone, today, iso, written):
    spec = {
        "vendor_id": "v-dairy",
        "vendor_site": "https://vendor.com/pay",
        "today": today,
        "zone": zone,
        "max_cents": 5000,
        "bills": [{
            "id": "b-nd5",
            "invoice_number": "ND-1042",
            "amount_cents": 1200,
            "due_date": iso,
            "vendor_id": "v-dairy",
            "payee": "Northpier Dairy Co-op",
        }],
    }
    outline = {
        "title": "Charge history",
        "host": "vendor.com",
        "text": [
            "Invoice ND-1042",
            "Confirmation number SB-AUTO42",
            "Amount paid $12.00",
            f"Payment date {written}",
        ],
        "headings": [],
        "buttons": [],
        "fields": [],
    }
    return judge_check(spec, outline)


def test_each_path_four_days_two_zones():
    for zone, (today, rows) in PATHS.items():
        for iso, written, status in rows:
            for intent, submitted in (("", 1), ("check_payment", 0)):
                calls = _finish(intent, submitted, written, today, zone)
                assert calls[0][0] == status, (zone, intent, written, calls)
                if status == "scheduled":
                    assert calls == [("scheduled", scheduled_sentence(iso), None)]
            checked = _autopay(zone, today, iso, written)
            assert checked["status"] == status, (zone, written, checked)
            if status == "scheduled":
                assert checked["message"] == scheduled_sentence(iso)
                assert checked["matches"] == []
