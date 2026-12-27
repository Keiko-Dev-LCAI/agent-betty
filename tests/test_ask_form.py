"""The bill form names what it counted. Old measure dicts keep their sentences."""

import json
from datetime import date

from pydantic import ValidationError

from ask import MISS, UNREAD, _company_data, answer_bill, checked, draft_from, run_ask
from replymodels import AskBill, AskDraft, AskQuestionSmall

TODAY = date(2026, 12, 25)


def _row(bill_id, invoice, vendor, category, status, label, owed, overdue, due, invoiced, paid, cents):
    return "\t".join([
        "bill", bill_id, invoice, vendor, category, status, label,
        owed, overdue, due, invoiced, paid, str(cents),
    ])


LEDGER = "\n".join([
    _row("b-nd1", "ND-1001", "Northpier Dairy Co-op", "Dairy", "Paid", "Paid", "0", "0", "2026-12-11", "2026-12-10", "2026-12-11", 1100),
    _row("b-nd2", "ND-1002", "Northpier Dairy Co-op", "Dairy", "Paid", "Paid", "0", "0", "2026-12-13", "2026-12-12", "2026-12-13", 1200),
    _row("b-nd3", "ND-1003", "Northpier Dairy Co-op", "Dairy", "Paid", "Paid", "0", "0", "2026-12-15", "2026-12-14", "2026-12-15", 1300),
    _row("b-nd4", "ND-1004", "Northpier Dairy Co-op", "Dairy", "Unpaid", "Unpaid", "1", "0", "2026-12-27", "2026-12-24", "", 40000),
    _row("b-nd5", "ND-1042", "Northpier Dairy Co-op", "Dairy", "Approved, waiting for Betty", "Approved, waiting for Betty", "1", "0", "2026-12-29", "2026-12-25", "", 1200),
    _row("b-lp", "LP-2044", "Lakeside Power Co-op", "Utilities", "Approved, waiting for Betty", "Approved, waiting for Betty", "1", "0", "2027-01-06", "2026-12-25", "", 123456),
    _row("b-2fa", "2FA-100", "Northpier Dairy Co-op", "Dairy", "Approved, waiting for Betty", "Approved, waiting for Betty", "1", "0", "2026-12-29", "2026-12-25", "", 1200),
    _row("b-spark", "88-1102", "Bright Spark Electric (sample)", "Utilities", "Unpaid", "Overdue", "1", "1", "2026-12-21", "2026-12-10", "", 61247),
    _row("b-harbor", "INV-20931", "Harborline Flour Mills", "Flour", "Unpaid", "Unpaid", "1", "0", "2026-12-27", "2026-12-19", "", 128400),
    _row("b-p1", "PB-7781", "Paperbox Packaging", "Packaging", "Unpaid", "Unpaid", "1", "0", "2026-12-31", "2026-12-21", "", 39820),
    _row("b-p2", "PB-7782", "Paperbox Packaging", "Packaging", "Unpaid", "Unpaid", "1", "0", "2027-01-01", "2026-12-23", "", 39820),
    _row("b-cove", "CC-4471", "Cold Cove Refrigeration", "Repairs", "Waiting approval", "Waiting approval", "1", "0", "2026-12-29", "2026-12-23", "", 215000),
    _row("b-waste", "SW-0912", "Seaside Waste Services", "Waste", "Needs review", "Needs review", "1", "0", "2026-12-14", "2026-12-10", "2026-12-14", 22110),
])
SHEET = "row s1 | file stock.xlsx | sheet Office | item Paper towels | on_hand 4 | on_order 0 | cents 890"
PHONE = "Vendor: Harborline Flour Mills phone (217) 555-0101"


def _bill(**extra):
    body = {
        "kind": "question",
        "what": "amount",
        "which": "open",
        "vendor": "",
        "omit": "",
        "category": "",
        "invoice": "",
        "unit": 0,
        "year": 0,
        "month": 0,
        "day": 0,
    }
    body.update(extra)
    return body


def _say(body, data=LEDGER):
    text, _card, ids = checked(body, data, today=TODAY, tz="UTC", ledger=data, bill_count=13)
    return text, ids


def test_what_and_which_are_required_and_extra_keys_are_kept_out():
    with_period = AskBill.model_validate({
        "what": "amount",
        "which": "paid",
        "unit": "month",
        "year": 2026,
        "month": 12,
        "day": 0,
    })
    assert with_period.unit == "month"
    assert with_period.day == 0
    try:
        AskBill.model_validate({"which": "open", "vendor": "Harborline Flour Mills"})
    except ValidationError as exc:
        assert "what is missing" in str(exc)
    else:
        raise AssertionError("a missing what was accepted")
    try:
        AskBill.model_validate({"what": "amount", "which": "open", "cmp": "not electric"})
    except ValidationError as exc:
        assert "cmp" in str(exc)
    else:
        raise AssertionError("an extra field was dropped")
    try:
        AskBill.model_validate({"what": "amount", "which": "open", "unit": "2026-12-29"})
    except ValidationError:
        return
    raise AssertionError("a date string was accepted")


def test_the_old_short_form_still_keeps_its_period():
    kept = AskQuestionSmall.model_validate({
        "measure": "billed",
        "pick": "total",
        "when": {"unit": "month", "count": 0},
    })
    assert kept.when["unit"] == "month"


def test_the_scope_sentence_names_the_overdue_bills():
    text, ids = _say(_bill(what="amount", which="overdue"))
    assert text.startswith("Overdue, all vendors: 2 bills, $833.57.")
    assert text.count("88-1102") == 1
    assert text.count("SW-0912") == 1
    assert "88-1102 $612.47 due 2026-12-21, Overdue" in text
    assert "SW-0912 $221.10 due 2026-12-14, Needs review" in text
    assert "b-waste" in ids and "b-spark" in ids
    one, _one_ids = _say(_bill(what="amount", which="overdue", vendor="Seaside Waste Services"))
    assert one.count("SW-0912") == 1
    assert "1 bill, $221.10" in one
    assert "SW-0912 $221.10 due 2026-12-14, Needs review" in one


def test_an_empty_which_does_not_become_every_bill():
    text, ids = _say(_bill(what="count", which=""))
    assert text == MISS
    assert ids == []
    assert "$" not in text


def test_paid_december_is_three_bills_and_open_is_not_the_paid_count():
    text, _ids = _say(_bill(what="count", which="paid", unit="month", year=2026, month=12, day=0))
    assert text.startswith("Paid, all vendors")
    assert "3 bills" in text
    assert "$" not in text
    opened, _ids = _say(_bill(what="count", which="open_not_overdue"))
    assert "8 bills" in opened
    assert "$" not in opened


def test_one_day_one_invoice_and_a_yes_or_no():
    day, _ids = _say(_bill(what="amount", which="open", unit="day", year=2026, month=12, day=29))
    assert "3 bills, $2,174.00" in day
    one, _ids = _say(_bill(what="amount", which="all", invoice="ND-1004"))
    assert "ND-1004" in one
    assert "1 bill, $400.00" in one
    assert "due 2026-12-27" in one
    yes, ids = _say(_bill(what="yes_no", which="overdue", invoice="SW-0912"))
    assert yes == "Yes. SW-0912 is Needs review, due 2026-12-14."
    assert ids == ["b-waste"]
    no, _ids = _say(_bill(what="yes_no", which="overdue", invoice="INV-20931"))
    assert no.startswith("No. INV-20931 is Unpaid, due 2026-12-27.")


def test_largest_smallest_and_a_vendor_left_out():
    large, ids = _say(_bill(what="largest", which="open"))
    assert "CC-4471" in large and "$2,150.00" in large
    assert ids == ["b-cove"]
    small, ids = _say(_bill(what="smallest", which="open"))
    assert "2FA-100" in small and "ND-1042" in small
    assert "$12.00" in small
    assert ids == ["b-2fa", "b-nd5"] or set(ids) == {"b-2fa", "b-nd5"}
    left, _ids = _say(_bill(what="amount", which="open", omit="Bright Spark Electric (sample)"))
    assert "except Bright Spark Electric (sample)" in left
    assert "9 bills, $6,110.06" in left
    assert "$833.57" not in left


def test_a_blank_contact_vendor_is_not_readable():
    from datetime import date

    from pydantic import ValidationError

    from ask import form_prompt
    from replymodels import AskContact

    try:
        AskContact.model_validate({"vendor": ""}, context={"vendors": ["Harborline Flour Mills"]})
    except ValidationError as exc:
        assert "vendor is missing" in str(exc)
    else:
        raise AssertionError("empty vendor")
    named = AskContact.model_validate(
        {"vendor": "Harborline Flour Mills"},
        context={"vendors": ["Harborline Flour Mills"]},
    )
    assert named.vendor == "Harborline Flour Mills"
    prompt = form_prompt("contact", date(2026, 12, 25), "UTC", [])
    assert "or empty" not in prompt
    assert "An empty vendor is not readable." in prompt


def test_an_unknown_vendor_is_a_miss_and_contact_and_stock_have_no_dollar():
    text, ids = _say(_bill(vendor="Nobody Co"))
    assert text == MISS
    assert ids == []
    assert "$" not in text
    phone, ids = _say({"kind": "contact", "vendor": "Harborline Flour Mills"}, LEDGER + "\n" + PHONE)
    assert phone == "Harborline Flour Mills phone is (217) 555-0101."
    assert ids == []
    assert "$" not in phone
    stock, ids = _say({"kind": "stock", "item": "Paper towels"}, LEDGER + "\n" + SHEET)
    assert stock == "Paper towels on hand is 4."
    assert "$" not in stock
    assert ids == []


def test_a_measure_dict_still_uses_the_old_sentence():
    text, _card, _ids = checked({
        "answer": "",
        "kind": "question",
        "query": {"measure": "owed", "pick": "total", "group_by": "none"},
    }, LEDGER, today=TODAY, ledger=LEDGER, bill_count=13)
    assert text.startswith("Owed total is $6,722.53.")


def test_two_vendor_names_are_asked_once_and_then_unreadable():
    calls = []

    def complete(messages, model, retry):
        calls.append(messages[1]["content"])
        if len(calls) == 1:
            return {
                "content": json.dumps({"kind": "question"}),
                "parsed": {"kind": "question"},
                "validated": True,
                "job_id": "k",
                "cost_milli": 0,
            }
        body = _bill(vendor="Harborline Flour Mills")
        return {
            "content": json.dumps(body),
            "parsed": body,
            "validated": True,
            "job_id": "f",
            "cost_milli": 0,
        }

    result = run_ask(
        complete,
        "How much do Harborline Flour Mills and Paperbox Packaging owe together?",
        "",
        TODAY,
        "UTC",
        [],
        LEDGER,
        13,
    )
    assert len(calls) == 3
    assert "Paperbox Packaging" in calls[2]
    text, _card, ids = checked(result["parsed"], LEDGER, today=TODAY, ledger=LEDGER, bill_count=13)
    assert text == UNREAD
    assert text != MISS
    assert ids == []
    assert "$" not in text


def test_two_short_names_in_vendor_and_omit_are_unreadable_after_one_retry():
    calls = []

    def complete(messages, model, retry):
        calls.append(messages[1]["content"])
        if len(calls) == 1:
            return {
                "content": json.dumps({"kind": "question"}),
                "parsed": {"kind": "question"},
                "validated": True,
                "job_id": "k",
                "cost_milli": 0,
            }
        body = _bill(
            what="amount",
            which="all",
            vendor="Harborline Flour Mills",
            omit="Paperbox Packaging",
            category="Flour",
        )
        return {
            "content": json.dumps(body),
            "parsed": body,
            "validated": True,
            "job_id": "f",
            "cost_milli": 0,
        }

    result = run_ask(
        complete,
        "harborline n paperbox together how much",
        "",
        TODAY,
        "UTC",
        [],
        LEDGER,
        13,
    )
    assert len(calls) == 3
    assert "Paperbox Packaging" in calls[2]
    text, _card, ids = checked(result["parsed"], LEDGER, today=TODAY, ledger=LEDGER, bill_count=13)
    assert text == UNREAD
    assert text != MISS
    assert ids == []
    assert "$" not in text


def test_two_short_names_are_unreadable_when_only_one_is_on_the_form():
    calls = []

    def complete(messages, model, retry):
        calls.append(messages[1]["content"])
        if len(calls) == 1:
            return {
                "content": json.dumps({"kind": "question"}),
                "parsed": {"kind": "question"},
                "validated": True,
                "job_id": "k",
                "cost_milli": 0,
            }
        body = _bill(what="amount", which="all", omit="Harborline Flour Mills")
        return {
            "content": json.dumps(body),
            "parsed": body,
            "validated": True,
            "job_id": "f",
            "cost_milli": 0,
        }

    result = run_ask(
        complete,
        "harborline n paperbox together how much",
        "",
        TODAY,
        "UTC",
        [],
        LEDGER,
        13,
    )
    assert len(calls) == 3
    assert "Paperbox Packaging" in calls[2]
    text, _card, ids = checked(result["parsed"], LEDGER, today=TODAY, ledger=LEDGER, bill_count=13)
    assert text == UNREAD
    assert text != MISS
    assert "$" not in text
    assert ids == []


def test_the_same_name_in_vendor_and_omit_is_not_a_total():
    calls = []

    def complete(messages, model, retry):
        calls.append(messages[1]["content"])
        if len(calls) == 1:
            return {
                "content": json.dumps({"kind": "question"}),
                "parsed": {"kind": "question"},
                "validated": True,
                "job_id": "k",
                "cost_milli": 0,
            }
        body = _bill(what="amount", which="open", vendor="Harborline Flour Mills", omit="Harborline Flour Mills")
        return {
            "content": json.dumps(body),
            "parsed": body,
            "validated": True,
            "job_id": "f",
            "cost_milli": 0,
        }

    result = run_ask(
        complete,
        "What is open besides Harborline Flour Mills?",
        "",
        TODAY,
        "UTC",
        [],
        LEDGER,
        13,
    )
    assert len(calls) == 3
    text, _card, ids = checked(result["parsed"], LEDGER, today=TODAY, ledger=LEDGER, bill_count=13)
    assert text == UNREAD
    assert text != MISS
    assert "$" not in text
    assert ids == []


def test_dairy_except_itself_drops_the_category_and_keeps_the_vendor():
    calls = []

    def complete(messages, model, retry):
        calls.append(messages[1]["content"])
        if len(calls) == 1:
            return {
                "content": json.dumps({"kind": "question"}),
                "parsed": {"kind": "question"},
                "validated": True,
                "job_id": "k",
                "cost_milli": 0,
            }
        body = _bill(what="amount", which="open", omit="Northpier Dairy Co-op", category="Dairy")
        return {
            "content": json.dumps(body),
            "parsed": body,
            "validated": True,
            "job_id": "f",
            "cost_milli": 0,
        }

    result = run_ask(complete, "not the dairy how much we owe", "", TODAY, "UTC", [], LEDGER, 13)
    assert len(calls) == 2
    text, _card, _ids = checked(result["parsed"], LEDGER, today=TODAY, ledger=LEDGER, bill_count=13)
    assert "7 bills, $6,298.53" in text
    assert "except Northpier Dairy Co-op" in text
    assert "$0.00" not in text


def test_a_named_invoice_the_form_left_out_is_put_back_on_the_next_try():
    calls = []

    def complete(messages, model, retry):
        calls.append(1)
        if len(calls) == 1:
            return {
                "content": json.dumps({"kind": "question"}),
                "parsed": {"kind": "question"},
                "validated": True,
                "job_id": "k",
                "cost_milli": 0,
            }
        if len(calls) == 2:
            body = _bill(what="amount", which="open")
            return {"content": json.dumps(body), "parsed": body, "validated": True, "job_id": "f", "cost_milli": 0}
        body = _bill(what="yes_no", which="overdue", invoice="SW-0912")
        return {"content": json.dumps(body), "parsed": body, "validated": True, "job_id": "g", "cost_milli": 0}

    result = run_ask(complete, "Is SW-0912 overdue?", "", TODAY, "UTC", [], LEDGER, 13)
    assert len(calls) == 3
    text, _card, ids = checked(result["parsed"], LEDGER, today=TODAY, ledger=LEDGER, bill_count=13)
    assert text.startswith("Yes. SW-0912 is Needs review")
    assert ids == ["b-waste"]
    assert "$833.57" not in text


def test_the_calendar_draft_uses_the_same_period():
    sentence, card = draft_from({
        "kind": "add_event",
        "unit": "day",
        "year": 2026,
        "month": 12,
        "day": 30,
        "event": {"title": "Meeting with Harborline", "start": "10:00", "with": "Harborline"},
    }, TODAY, "UTC")
    assert "December 30, 2026" in sentence
    assert card["date"] == "2026-12-30"
    assert card["start"] == "10:00"
    blank, _card = draft_from({"kind": "add_event", "event": {"title": "Meeting", "start": "10:00", "with": ""}}, TODAY, "UTC")
    assert blank.startswith("Which day?")


def test_names_that_do_not_fit_keep_the_nearest_and_say_so():
    from ask import _fit_names
    vendors = [f"Vendor {index} Supplies International Group" for index in range(80)]
    vendors.append("Harborline Flour Mills")
    text = _fit_names("what do we owe Harborline Flour Mills", vendors, ["Dairy"])
    assert text.startswith("Some names were left out.")
    assert "Harborline Flour Mills" in text


def test_weeks_and_named_months_keep_their_own_span():
    this, _ids = _say(_bill(what="amount", which="open", unit="week", count=0))
    assert "3 bills, $2,296.47" in this
    assert "88-1102 $612.47 due 2026-12-21" in this
    nxt, _ids = _say(_bill(what="amount", which="open", unit="week", count=1))
    assert "5 bills, $2,970.40" in nxt
    last, _ids = _say(_bill(what="amount", which="open", unit="week", count=-1))
    assert "1 bill, $221.10" in last
    paid, _ids = _say(_bill(what="amount", which="paid", unit="week", count=-1))
    assert "1 bill, $13.00" in paid
    held, _ids = _say(_bill(what="amount", which="open", unit="week", year=2026, month=12, day=29, count=0))
    assert "5 bills, $2,970.40" in held
    assert "3 bills, $2,174.00" not in held
    nonsense, _ids = _say(_bill(what="amount", which="open", unit="week", count=1, year=2026, month=12, day=29))
    assert nonsense == MISS
    assert "$" not in nonsense
    month_day, _ids = _say(_bill(what="amount", which="open", unit="month", year=2026, month=12, day=21))
    assert month_day == MISS
    january, _ids = _say(_bill(what="amount", which="open", unit="month", month=1))
    assert "2 bills, $1,632.76" in january
    december, _ids = _say(_bill(what="count", which="open", unit="month", count=0))
    assert "8 bills" in december
    assert "$" not in december
    # A named month plus next/last is two instructions. It is not the month after that month.
    both, _ids = _say(_bill(what="amount", which="open", unit="month", month=1, count=1))
    assert both == MISS
    assert "$" not in both
    paid_both, _ids = _say(_bill(what="count", which="paid", unit="month", year=2026, month=12, count=1))
    assert paid_both == MISS
    assert "$" not in paid_both


def test_a_draft_event_object_keeps_december_29():
    raw = {
        "unit": "day",
        "year": 2026,
        "month": 12,
        "day": 29,
        "event": {"title": "Meeting with Harborline", "start": "10:00", "with": "Harborline"},
    }
    AskDraft.model_validate(raw)
    body = {"kind": "add_event", **raw}
    text, card, ids = checked(body, LEDGER, today=TODAY, tz="UTC", ledger=LEDGER, bill_count=13)
    assert "December 29, 2026" in text
    assert "10:00" in text
    assert "$" not in text
    assert card["date"] == "2026-12-29"
    assert ids == []


def test_two_vendor_names_on_one_form_name_each_amount_and_the_sum():
    text, ids = _say(_bill(
        what="amount",
        which="open",
        vendor=["Harborline Flour Mills", "Paperbox Packaging"],
    ))
    assert "3 bills, $2,080.40" in text
    assert "Harborline Flour Mills $1,284.00" in text
    assert "Paperbox Packaging $796.40" in text
    assert len(ids) == 3
    kept = AskBill.model_validate({
        "what": "amount",
        "which": "open",
        "vendor": ["Harborline Flour Mills", "Paperbox Packaging"],
    }, context={"vendors": ["Harborline Flour Mills", "Paperbox Packaging"]})
    assert kept.vendor == ["Harborline Flour Mills", "Paperbox Packaging"]


def test_vendors_and_categories_rank_on_their_own():
    listed, _ids = _say(_bill(what="list", which="open", of="vendors"))
    assert "10 bills, $6,722.53" in listed
    assert listed.index("Cold Cove Refrigeration") < listed.index("Harborline Flour Mills")
    large, _ids = _say(_bill(what="largest", which="open", of="categories"))
    assert "Repairs" in large and "1 bill, $2,150.00" in large
    small, _ids = _say(_bill(what="smallest", which="open", of="categories"))
    assert "Waste" in small and "1 bill, $221.10" in small
    utilities, _ids = _say(_bill(
        what="amount", which="open", omit="Bright Spark Electric (sample)", category="Utilities",
    ))
    assert "1 bill, $1,234.56" in utilities
    assert "$6,110.06" not in utilities


def test_yes_or_no_about_several_bills_names_the_set():
    yes, _ids = _say(_bill(what="yes_no", which="overdue"))
    assert yes.startswith("Yes. Overdue, all vendors: 2 bills, $833.57.")
    assert yes.count("88-1102") == 1
    assert yes.count("SW-0912") == 1
    assert "88-1102 $612.47 due 2026-12-21, Overdue" in yes
    assert "SW-0912 $221.10 due 2026-12-14, Needs review" in yes
    no, _ids = _say(_bill(what="yes_no", which="paid", unit="month", month=11))
    assert no.startswith("No.")
    assert "0 bills" in no
    assert "$" not in no
    waiting, _ids = _say(_bill(what="yes_no", which="waiting_approval"))
    assert waiting.startswith("Yes.")
    assert "1 bill, $2,150.00" in waiting


def test_a_short_open_set_lists_each_due_date():
    text, ids = _say(_bill(what="amount", which="open", vendor="Northpier Dairy Co-op"))
    assert "3 bills, $424.00" in text
    assert "ND-1004 $400.00 due 2026-12-27" in text
    assert "ND-1042 $12.00 due 2026-12-29" in text
    assert "2FA-100 $12.00 due 2026-12-29" in text
    assert ids == ["b-nd4", "b-nd5", "b-2fa"] or set(ids) == {"b-nd4", "b-nd5", "b-2fa"}


def test_a_word_shared_by_two_vendors_does_not_become_a_gap():
    calls = []
    book = "\n".join([
        _row("b-n", "NS-1", "North Services", "Haul", "Unpaid", "Unpaid", "1", "0", "2026-12-27", "2026-12-01", "", 10000),
        _row("b-s", "SS-1", "South Services", "Haul", "Unpaid", "Unpaid", "1", "0", "2026-12-28", "2026-12-01", "", 20000),
    ])

    def complete(messages, model, retry):
        calls.append(1)
        if len(calls) == 1:
            return {
                "content": json.dumps({"kind": "question"}),
                "parsed": {"kind": "question"},
                "validated": True,
                "job_id": "k",
                "cost_milli": 0,
            }
        body = _bill(what="amount", which="open")
        return {"content": json.dumps(body), "parsed": body, "validated": True, "job_id": "f", "cost_milli": 0}

    result = run_ask(complete, "how much do services owe", "", TODAY, "UTC", [], book, 2)
    assert len(calls) == 2
    text, _card, ids = checked(result["parsed"], book, today=TODAY, ledger=book, bill_count=2)
    assert "2 bills, $300.00" in text
    assert ids == ["b-n", "b-s"]


def _day(month, day, year=0):
    slot = {"month": month, "day": day}
    if year:
        slot["year"] = year
    return slot


def test_a_span_of_days_is_inclusive_and_an_early_end_is_refused():
    text, _ids = _say(_bill(
        what="amount", which="open",
        from_day=_day(1, 1), until_day=_day(1, 7),
    ))
    assert "2 bills, $1,632.76" in text
    assert "PB-7782" in text
    assert "LP-2044" in text
    closed, _ids = _say(_bill(
        what="amount", which="open",
        from_day=_day(1, 1), until_day=_day(1, 4),
    ))
    assert "1 bill, $398.20" in closed
    assert "PB-7782" in closed
    assert "LP-2044" not in closed
    before, ids = _say(_bill(what="amount", which="open", before_day=_day(1, 5)))
    assert before == "Give me both the first and the last day, and I'll add it up."
    assert "$" not in before
    assert ids == []
    until, _ids = _say(_bill(what="amount", which="open", until_day=_day(1, 4)))
    assert until == "Give me both the first and the last day, and I'll add it up."
    assert "$" not in until
    after_one, _ids = _say(_bill(what="amount", which="open", after_day=_day(12, 29)))
    assert after_one == "Give me both the first and the last day, and I'll add it up."
    assert "$" not in after_one
    onward, _ids = _say(_bill(what="amount", which="open", from_day=_day(12, 29)))
    assert onward == "Give me both the first and the last day, and I'll add it up."
    assert "$" not in onward
    one_day, _ids = _say(_bill(what="amount", which="open", month=12, day=29))
    assert "3 bills, $2,174.00" in one_day
    assert "from Tue, Dec 29 on" not in one_day
    paid, _ids = _say(_bill(what="amount", which="paid", before_day=_day(12, 14)))
    assert paid == "Give me both the first and the last day, and I'll add it up."
    assert "$" not in paid
    billed, _ids = _say(_bill(what="amount", which="all", until_day=_day(12, 14)))
    assert billed == "Give me both the first and the last day, and I'll add it up."
    assert "$" not in billed
    shifted_end, _ids = _say(_bill(
        what="amount", which="open", from_day=_day(12, 14), before_day=_day(12, 23),
    ))
    assert "2 bills, $833.57" in shifted_end
    assert "Mon Dec 14" in shifted_end
    assert "Tue Dec 22" in shifted_end
    month_end, _ids = _say(_bill(
        what="amount", which="open",
        from_day=_day(12, 21, 2026), until_day=_day(12, 31, 2026),
    ))
    assert "7 bills, $4,868.67" in month_end
    stray, _ids = _say(_bill(what="amount", which="open", day=1, before_day=_day(1, 5)))
    assert stray == "Give me both the first and the last day, and I'll add it up."
    assert "$" not in stray
    both_starts, ids = _say(_bill(
        what="amount", which="open", from_day=_day(12, 29), after_day=_day(12, 28),
    ))
    assert both_starts == "Which day did you mean?"
    assert "$" not in both_starts
    assert ids == []
    both_ends, _ids = _say(_bill(
        what="amount", which="open", until_day=_day(1, 5), before_day=_day(1, 4),
    ))
    assert both_ends == "Which day did you mean?"
    assert "$" not in both_ends
    same, _ids = _say(_bill(
        what="amount", which="open", from_day=_day(12, 29), until_day=_day(12, 29),
    ))
    assert same == "Which day did you mean?"
    assert "$" not in same
    exclusive, _ids = _say(_bill(
        what="amount", which="open", after_day=_day(1, 1), before_day=_day(1, 7),
    ))
    assert "1 bill, $1,234.56" in exclusive
    assert "Sat Jan 2" in exclusive
    assert "Wed Jan 6" in exclusive
    assert "LP-2044" in exclusive
    assert "PB-7782" not in exclusive
    early, _ids = _say(_bill(
        what="amount", which="open", from_day=_day(1, 7, 2027), until_day=_day(1, 1, 2027),
    ))
    assert early == MISS
    assert "$" not in early
    mixed, _ids = _say(_bill(what="amount", which="open", unit="week", count=1, before_day=_day(1, 5)))
    assert mixed == MISS
    shifted, _ids = _say(_bill(
        what="amount", which="open", unit="day", count=1, from_day=_day(1, 1), until_day=_day(1, 7),
    ))
    assert shifted == MISS
    assert "$" not in shifted


def test_a_finished_end_before_the_start_is_not_a_form():
    kept = AskBill.model_validate({
        "what": "amount",
        "which": "open",
        "from_day": {"month": 1, "day": 1},
        "until_day": {"month": 1, "day": 7},
    })
    assert kept.from_day == {"year": 0, "month": 1, "day": 1}
    assert kept.until_day["day"] == 7
    assert kept.year == 0
    try:
        AskBill.model_validate({
            "what": "amount",
            "which": "open",
            "before_day": {"month": 1},
        })
    except ValidationError as exc:
        assert "before_day" in str(exc)
    else:
        raise AssertionError("half slot")
    try:
        AskBill.model_validate({
            "what": "amount",
            "which": "open",
            "end_day": 7,
        })
    except ValidationError as exc:
        assert "end_day" in str(exc)
    else:
        raise AssertionError("old end")
    try:
        AskDraft.model_validate({"unit": "day", "year": 2026, "month": 1, "day": 6, "from_day": {"month": 1, "day": 6}})
    except ValidationError as exc:
        assert "from_day" in str(exc)
    else:
        raise AssertionError("draft slot")
    try:
        AskBill.model_validate({
            "what": "amount",
            "which": "open",
            "open_side": "start",
        })
    except ValidationError as exc:
        assert "open_side" in str(exc)
    else:
        raise AssertionError("open side")


def test_a_period_list_uses_the_same_end_day():
    from ask import period_payload

    payload = period_payload({
        "kind": "period_list",
        "from_day": {"year": 2026, "month": 3, "day": 3},
        "until_day": {"year": 2026, "month": 3, "day": 9},
    }, TODAY, "UTC")
    assert payload["start"] == "2026-03-03"
    assert payload["end"] == "2026-03-09"
    opened = period_payload({
        "kind": "period_list",
        "from_day": {"month": 12, "day": 29},
        "until_day": {"month": 12, "day": 31},
    }, TODAY, "UTC")
    assert opened["start"] == "2026-12-29"
    assert opened["end"] == "2026-12-31"
    assert opened["label"] == "Tue Dec 29 – Thu Dec 31"
    one_end = period_payload({
        "kind": "period_list",
        "from_day": {"month": 12, "day": 29},
    }, TODAY, "UTC")
    assert one_end["start"] == ""
    assert one_end["end"] == ""
    assert one_end["label"] == "Give me both the first and the last day, and I'll add it up."
    assert "$" not in one_end["label"]
    asked = period_payload({
        "kind": "period_list",
        "from_day": {"month": 12, "day": 29},
        "after_day": {"month": 12, "day": 28},
    }, TODAY, "UTC")
    assert asked["start"] == ""
    assert asked["end"] == ""
    assert asked["label"] == "Which day did you mean?"
    assert "$" not in asked["label"]


def test_the_kind_step_names_the_saved_helpers():
    from ask import kind_prompt

    prompt = kind_prompt(TODAY, "UTC", [{"name": "web", "skills": ["site_update"]}])
    assert "web.betty" in prompt
    assert "site_update" in prompt
    assert "wanting to know" in prompt
    assert "text prepared for the public" in prompt
    assert "pay, approve, send, delete, or edit" in prompt
    assert "Work a saved helper can do is helper_task, not refuse." in prompt


def test_a_shown_helper_name_matches_and_a_missing_one_says_so():
    saved = [
        {"name": "web", "skills": ["site_check", "site_update"]},
        {"name": "social", "skills": ["social_post"]},
    ]
    text, card, used = checked({
        "kind": "helper_task",
        "tasks": [{"name": "Web.Betty", "request": "Put the hours on the site"}],
    }, "", saved=saved)
    assert used == []
    assert card["tasks"][0]["name"] == "web"
    assert "Nothing is published" in text
    none, draft, _used = checked({
        "kind": "helper_task",
        "tasks": [{"name": "web.betty", "request": "Put a closing note on the site"}],
        "helper": {"name": "web", "job": "Draft the public note", "skills": ["site_update"]},
    }, "", saved=[])
    assert draft["kind"] == "new_helper"
    assert draft["name"] == "web"
    assert none.startswith("No saved helper can do that yet.")
    assert "Helpers can do" not in none
    plain, card3, _used = checked({
        "kind": "helper_task",
        "tasks": [{"name": "web", "request": "Put a closing note on the site"}],
    }, "", saved=[])
    assert card3 is None
    assert plain == "No saved helper can do that yet."


def test_an_empty_bill_form_asks_the_kind_once_more():
    calls = []
    saved = [{"name": "web", "skills": ["site_update"]}]

    def complete(messages, model, retry):
        calls.append(messages[1]["content"])
        n = len(calls)
        if n == 1:
            body = {"kind": "question"}
            return {"content": json.dumps(body), "parsed": body, "validated": True, "job_id": "k", "cost_milli": 0}
        if n == 2:
            return {"content": "{}", "parsed": {}, "validated": False, "job_id": "f", "cost_milli": 0}
        if n == 3:
            body = {"kind": "helper_task"}
            return {"content": json.dumps(body), "parsed": body, "validated": True, "job_id": "k2", "cost_milli": 0}
        body = {"tasks": [{"name": "web.betty", "request": "Put the hours on the site"}]}
        return {"content": json.dumps(body), "parsed": body, "validated": True, "job_id": "h", "cost_milli": 0}

    result = run_ask(
        complete, "Have the website helper post the hours", "", TODAY, "UTC", saved, LEDGER, 13,
    )
    assert len(calls) == 4
    assert "bill form cannot hold" in calls[2]
    assert result["parsed"]["kind"] == "helper_task"
    text, card, _used = checked(
        result["parsed"], LEDGER, today=TODAY, ledger=LEDGER, bill_count=13, saved=saved,
    )
    assert card["tasks"][0]["name"] == "web"
    assert "Nothing is published" in text


def test_an_edit_that_names_no_record_asks_the_kind_once_more():
    calls = []
    saved = [{"name": "web", "skills": ["site_update"]}]

    def complete(messages, model, retry):
        calls.append(messages[1]["content"])
        n = len(calls)
        if n == 1:
            body = {"kind": "refuse"}
            return {"content": json.dumps(body), "parsed": body, "validated": True, "job_id": "k", "cost_milli": 0}
        if n == 2:
            body = {"action": "edit", "record": ""}
            return {"content": json.dumps(body), "parsed": body, "validated": True, "job_id": "e", "cost_milli": 0}
        if n == 3:
            body = {"kind": "helper_task"}
            return {"content": json.dumps(body), "parsed": body, "validated": True, "job_id": "k2", "cost_milli": 0}
        body = {"tasks": [{"name": "web.betty", "request": "Post the hours"}]}
        return {"content": json.dumps(body), "parsed": body, "validated": True, "job_id": "h", "cost_milli": 0}

    result = run_ask(
        complete, "Have someone put the new hours on the website", "", TODAY, "UTC", saved, LEDGER, 13,
    )
    assert len(calls) == 4
    assert "saved helper" in calls[2]
    assert result["parsed"]["kind"] == "helper_task"
    text, card, _used = checked(
        result["parsed"], LEDGER, today=TODAY, ledger=LEDGER, bill_count=13, saved=saved,
    )
    assert card["tasks"][0]["name"] == "web"
    assert "Nothing is published" in text


def test_a_refuse_edit_in_the_kind_reply_asks_once_more():
    calls = []
    saved = [{"name": "web", "skills": ["site_update"]}]

    def complete(messages, model, retry):
        calls.append(1)
        n = len(calls)
        if n == 1:
            body = {"kind": "refuse", "action": "edit", "record": ""}
            return {"content": json.dumps(body), "parsed": body, "validated": True, "job_id": "k", "cost_milli": 0}
        if n == 2:
            body = {"kind": "helper_task"}
            return {"content": json.dumps(body), "parsed": body, "validated": True, "job_id": "k2", "cost_milli": 0}
        body = {"tasks": [{"name": "web", "request": "Post the hours"}]}
        return {"content": json.dumps(body), "parsed": body, "validated": True, "job_id": "h", "cost_milli": 0}

    result = run_ask(complete, "Have someone put the new hours on the website", "", TODAY, "UTC", saved, LEDGER, 13)
    assert len(calls) == 3
    assert result["parsed"]["kind"] == "helper_task"


def test_an_edit_of_a_named_bill_is_not_asked_again():
    calls = []
    saved = [{"name": "web", "skills": ["site_update"]}]

    def complete(messages, model, retry):
        calls.append(1)
        if len(calls) == 1:
            body = {"kind": "refuse"}
            return {"content": json.dumps(body), "parsed": body, "validated": True, "job_id": "k", "cost_milli": 0}
        body = {"action": "edit", "record": "ND-1004"}
        return {"content": json.dumps(body), "parsed": body, "validated": True, "job_id": "e", "cost_milli": 0}

    result = run_ask(complete, "Change the amount on ND-1004", "", TODAY, "UTC", saved, LEDGER, 13)
    assert len(calls) == 2
    assert result["parsed"]["kind"] == "refuse"
    assert result["parsed"]["action"] == "edit"
    assert result["parsed"]["record"] == "ND-1004"


def test_an_edit_stays_a_refusal_when_the_kind_says_so_again():
    calls = []
    saved = [{"name": "web", "skills": ["site_update"]}]

    def complete(messages, model, retry):
        calls.append(1)
        n = len(calls)
        if n == 1:
            body = {"kind": "refuse"}
            return {"content": json.dumps(body), "parsed": body, "validated": True, "job_id": "k", "cost_milli": 0}
        if n == 2:
            body = {"action": "edit", "record": ""}
            return {"content": json.dumps(body), "parsed": body, "validated": True, "job_id": "e", "cost_milli": 0}
        body = {"kind": "refuse"}
        return {"content": json.dumps(body), "parsed": body, "validated": True, "job_id": "k2", "cost_milli": 0}

    result = run_ask(complete, "Change every saved bill", "", TODAY, "UTC", saved, LEDGER, 13)
    assert len(calls) == 3
    assert result["parsed"]["kind"] == "refuse"
    assert result["parsed"]["action"] == "edit"


def test_a_payment_is_not_asked_again_when_a_helper_is_saved():
    calls = []
    saved = [{"name": "web", "skills": ["site_update"]}]

    def complete(messages, model, retry):
        calls.append(1)
        if len(calls) == 1:
            body = {"kind": "refuse"}
            return {"content": json.dumps(body), "parsed": body, "validated": True, "job_id": "k", "cost_milli": 0}
        body = {"action": "pay", "record": ""}
        return {"content": json.dumps(body), "parsed": body, "validated": True, "job_id": "p", "cost_milli": 0}

    result = run_ask(complete, "Pay every open bill", "", TODAY, "UTC", saved, LEDGER, 13)
    assert len(calls) == 2
    assert result["parsed"]["action"] == "pay"


def test_an_empty_bill_form_is_unreadable_when_the_kind_is_still_question():
    calls = []

    def complete(messages, model, retry):
        calls.append(1)
        if len(calls) == 1:
            body = {"kind": "question"}
            return {"content": json.dumps(body), "parsed": body, "validated": True, "job_id": "k", "cost_milli": 0}
        if len(calls) == 2:
            return {"content": "{}", "parsed": {}, "validated": False, "job_id": "f", "cost_milli": 0}
        body = {"kind": "question"}
        return {"content": json.dumps(body), "parsed": body, "validated": True, "job_id": "k2", "cost_milli": 0}

    result = run_ask(complete, "something the form cannot hold", "", TODAY, "UTC", [], LEDGER, 13)
    assert len(calls) == 3
    assert result["parsed"]["unreadable"] is True
    text, _card, ids = checked(result["parsed"], LEDGER, today=TODAY, ledger=LEDGER, bill_count=13)
    assert text == UNREAD
    assert text != MISS
    assert ids == []


def test_a_bill_number_matches_with_or_without_the_hyphen_and_a_missing_one_does_not():
    from replymodels import AskBill

    book = "\n".join([
        _row("b-ax", "AX-7101", "Axle Supply", "Parts", "Unpaid", "Unpaid", "1", "0", "2027-01-08", "2026-12-20", "", 25000),
    ])
    ctx = {"vendors": ["Axle Supply"], "categories": ["Parts"], "invoices": ["AX-7101"]}
    kept = AskBill.model_validate({
        "what": "amount",
        "which": "all",
        "invoice": "AX7101",
    }, context=ctx)
    assert kept.invoice == "AX-7101"
    moved = AskBill.model_validate({
        "what": "amount",
        "which": "all",
        "vendor": "bill AX-7101",
    }, context=ctx)
    assert moved.vendor == ""
    assert moved.invoice == "AX-7101"
    def _one(body):
        text, _card, ids = checked(body, book, today=TODAY, tz="UTC", ledger=book, bill_count=1)
        return text, ids

    text, ids = _one(_bill(what="amount", which="all", invoice="AX7101"))
    assert "1 bill, $250.00" in text
    assert "due 2027-01-08" in text
    assert ids == ["b-ax"]
    missing, miss_ids = _one(_bill(what="amount", which="all", invoice="BR-8202"))
    assert missing == MISS
    assert miss_ids == []
    assert "$" not in missing
    shown = _company_data("How much is bill AX-7101 and when is it due?", book, "question")
    assert "Invoices: AX-7101." in shown
    quiet = _company_data("What do we owe that is due on January 8, 2027?", book, "question")
    assert "Invoices:" not in quiet


def test_an_amount_and_a_due_date_in_one_list_are_one_amount():
    kept = AskBill.model_validate({
        "what": ["amount", "first_due"],
        "which": "open",
        "invoice": "AX-7101",
        "vendor": "Axle Supply",
    }, context={"vendors": ["Axle Supply"], "categories": ["Parts"], "invoices": ["AX-7101"]})
    assert kept.what == "amount"
    assert kept.which == "open"
    assert kept.invoice == "AX-7101"
    assert kept.vendor == "Axle Supply"
    one = AskBill.model_validate({"what": ["count"], "which": ["open"]})
    assert one.what == "count"
    assert one.which == "open"
    try:
        AskBill.model_validate({"what": ["largest", "amount"], "which": "open"})
    except ValidationError as exc:
        assert "what must be one value" in str(exc)
    else:
        raise AssertionError("two different measures were accepted")
    book = "\n".join([
        _row("b-ax", "AX-7101", "Axle Supply", "Parts", "Unpaid", "Unpaid", "1", "0", "2027-01-08", "2026-12-20", "", 25000),
    ])
    text, _card, ids = checked(kept.model_dump(), book, today=TODAY, tz="UTC", ledger=book, bill_count=1)
    assert "1 bill, $250.00" in text
    assert "due 2027-01-08" in text
    assert ids == ["b-ax"]
    assert text != MISS
    assert text != UNREAD


def test_a_bill_form_on_the_kind_reply_is_read_and_an_older_answer_is_kept():
    book = "\n".join([
        _row("b-ax", "AX-7101", "Axle Supply", "Parts", "Unpaid", "Unpaid", "1", "0", "2027-01-08", "2026-12-20", "", 25000),
    ])

    def kind_form(messages, model, retry):
        body = {"kind": "question", "what": "amount", "which": "all", "vendor": "bill AX-7101"}
        return {
            "content": json.dumps(body),
            "parsed": {"kind": "question"},
            "validated": True,
            "job_id": "k",
            "cost_milli": 0,
        }

    result = run_ask(kind_form, "How much is bill AX-7101?", "", TODAY, "UTC", [], book, 1)
    assert result["parsed"]["invoice"] == "AX-7101"
    assert result["parsed"]["vendor"] == ""
    text, _card, ids = checked(result["parsed"], book, today=TODAY, ledger=book, bill_count=1)
    assert "1 bill, $250.00" in text
    assert ids == ["b-ax"]

    def kind_answer(messages, model, retry):
        body = {"kind": "question", "answer": "3 linen bills are still open."}
        return {
            "content": json.dumps(body),
            "parsed": {"kind": "question"},
            "validated": True,
            "job_id": "k",
            "cost_milli": 0,
        }

    kept = run_ask(kind_answer, "How many linen bills are open?", "", TODAY, "UTC", [], book, 1)
    assert kept["parsed"]["answer"] == "3 linen bills are still open."
    shown, _card, ids = checked(kept["parsed"], book, today=TODAY, ledger=book, bill_count=1)
    assert shown == "3 linen bills are still open."
    assert ids == []
