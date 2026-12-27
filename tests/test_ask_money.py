"""Money answers come from the bill rows. The model's amounts are not shown."""

from datetime import date

from ask import MISS, checked, keep_named_year

BILLS = "\n".join([
    "a | North | due 2026-12-01 | $10.00 | Unpaid",
    "b | North | due 2026-12-02 | $20.00 | Unpaid",
])
OFFICE = "row s1 | file q7.xlsx | sheet Main | item Oak dining set | on_hand 3 | on_order 6 | cents 129900"
TODAY = date(2026, 12, 18)
MONTH = {"unit": "month", "count": 0}


def _row(bill_id, invoice, vendor, category, status, label, owed, overdue, due, invoiced, paid, cents):
    return "\t".join([
        "bill", bill_id, invoice, vendor, category, status, label,
        owed, overdue, due, invoiced, paid, str(cents),
    ])


BOOK = "\n".join([
    _row("b1", "H-1", "Harbor", "Grain", "Paid", "Paid", "0", "0", "2026-12-09", "2026-12-01", "2026-12-02", 60000),
    _row("b2", "H-2", "Harbor", "Grain", "Unpaid", "Unpaid", "1", "0", "2026-12-20", "2026-12-04", "", 40000),
    _row("b3", "K-9", "Kiln", "Parts", "Waiting approval", "Waiting approval", "1", "0", "2026-12-15", "2026-12-03", "", 215000),
    _row("b4", "H-3", "Harbor", "Grain", "Paid", "Paid", "0", "0", "2026-11-20", "2026-11-01", "2026-11-02", 10000),
    _row("b5", "K-1", "Kiln", "Parts", "Paid", "Paid", "0", "0", "2026-12-01", "2026-11-20", "2026-12-05", 5000),
    _row("b6", "H-8", "Harbor", "Grain", "Unpaid", "Overdue", "1", "1", "2026-12-01", "2026-11-15", "", 7000),
])


def _ask(query, when=None, answer="The model said $9,999.00."):
    body = {
        "answer": answer,
        "kind": "question",
        "query": query,
        "bills_used": ["b3"],
        "total_cents": 999900,
    }
    if when is not None:
        body["when"] = when
    return checked(body, BOOK, today=TODAY, tz="UTC")


def test_an_unknown_id_does_not_keep_its_dollar():
    text, _card, used = checked({
        "answer": "Your rent is $1,234.00",
        "kind": "question",
        "bills_used": ["nope"],
        "total_cents": 123400,
    }, BILLS)
    assert text == MISS
    assert used == []
    assert "1,234" not in text


def test_no_ids_and_a_dollar_the_rows_do_not_have():
    text, _card, used = checked({
        "answer": "The rent is $1,234.00",
        "kind": "question",
        "bills_used": [],
        "total_cents": None,
    }, BILLS)
    assert text == MISS
    assert used == []
    assert "1,234" not in text


def test_a_model_sum_is_not_kept():
    text, _card, used = checked({
        "answer": "Those two are $30.00.",
        "kind": "question",
        "bills_used": ["a", "b"],
        "total_cents": 3000,
    }, BILLS)
    assert text == MISS
    assert used == []
    assert "30.00" not in text


def test_a_wrong_model_sum_is_not_rewritten_from_its_ids():
    text, _card, used = checked({
        "answer": "Those two are $50.00.",
        "kind": "question",
        "bills_used": ["a", "b"],
        "total_cents": 5000,
    }, BILLS)
    assert text == MISS
    assert used == []
    assert "50.00" not in text
    assert "30.00" not in text


def test_an_office_row_amount_stays_and_a_wrong_one_is_replaced():
    kept, _card, _used = checked({
        "answer": "Oak dining set is $1,299.00.",
        "kind": "question",
        "rows_used": ["s1"],
        "total_cents": 129900,
    }, OFFICE)
    assert kept == "Oak dining set is $1,299.00."
    fixed, _card, _used = checked({
        "answer": "Oak dining set is $5.00.",
        "kind": "question",
        "rows_used": ["s1"],
        "total_cents": 500,
    }, OFFICE)
    assert fixed == "Oak dining set is $1,299.00."
    assert "5.00" not in fixed


def test_paid_total_skips_unpaid_and_waiting_approval():
    text, _card, used = _ask({
        "measure": "paid", "pick": "total", "group_by": "none", "vendor": "Harbor",
    }, MONTH)
    assert text == "Harbor for Tue Dec 1 – Thu Dec 31 is $600.00."
    assert used == ["b1"]
    assert "9,999" not in text
    assert "400" not in text
    assert "2,150" not in text


def test_a_stray_day_does_not_shrink_a_named_month():
    text, _card, used = _ask({
        "measure": "billed", "pick": "total", "group_by": "none", "category": "Grain",
    }, {"unit": "month", "month": 12, "day_of_month": 21, "side": "past"})
    assert text == "Grain for Tue Dec 1 – Thu Dec 31 is $1,000.00."
    assert used == ["b1", "b2"]
    assert "Dec 21" not in text


def test_a_named_year_is_not_shifted_off_that_year():
    shifted = {
        "answer": "",
        "kind": "question",
        "query": {"measure": "billed", "pick": "total", "group_by": "none", "vendor": "", "category": "", "status": ""},
        "when": {"unit": "month", "month": 12, "year": 2026, "count": 0, "plus_days": 365, "day_of_month": 0},
        "bills_used": [],
        "total_cents": None,
    }
    keep_named_year(shifted, "What was billed during December 2026?", TODAY, "America/New_York")
    text, _card, used = checked(shifted, BOOK, today=TODAY, tz="America/New_York")
    assert text == "Billed total for Tue Dec 1 – Thu Dec 31 is $3,150.00."
    assert used == ["b1", "b3", "b2"]
    assert shifted["when"]["plus_days"] == 0

    wrong_year = {
        "answer": "",
        "kind": "question",
        "query": {"measure": "billed", "pick": "total", "group_by": "none", "vendor": "", "category": "", "status": ""},
        "when": {"unit": "month", "month": 12, "year": 2027, "count": 0, "plus_days": 0, "day_of_month": 0},
        "bills_used": [],
        "total_cents": None,
    }
    keep_named_year(wrong_year, "What was billed during December 2026?", TODAY, "America/New_York")
    text, _card, _used = checked(wrong_year, BOOK, today=TODAY, tz="America/New_York")
    assert text == "Billed total for Tue Dec 1 – Thu Dec 31 is $3,150.00."
    assert wrong_year["when"]["year"] == 2026

    step = {
        "answer": "",
        "kind": "question",
        "query": {"measure": "billed", "pick": "total", "group_by": "none", "vendor": "", "category": "", "status": ""},
        "when": {"unit": "month", "month": 12, "year": 2026, "count": 1, "plus_days": 0},
        "bills_used": [],
        "total_cents": None,
    }
    keep_named_year(step, "What was billed the month after December 2026?", TODAY, "America/New_York")
    text, _card, _used = checked(step, BOOK, today=TODAY, tz="America/New_York")
    assert text == "Billed total for Fri Jan 1 – Sun Jan 31 is $0.00."
    assert step["when"]["count"] == 1


def test_billed_includes_an_unpaid_bill_on_its_invoice_date():
    text, _card, used = _ask({
        "measure": "billed", "pick": "total", "group_by": "none", "category": "Grain",
    }, MONTH)
    assert text == "Grain for Tue Dec 1 – Thu Dec 31 is $1,000.00."
    assert used == ["b1", "b2"]


def test_owed_is_what_is_still_open():
    text, _card, used = _ask({
        "measure": "owed", "pick": "total", "group_by": "none", "vendor": "Harbor",
    })
    assert text == "Harbor is $470.00."
    assert used == ["b6", "b2"]


def test_top_vendor_uses_paid_dates_in_the_period():
    text, _card, used = _ask({
        "measure": "paid", "pick": "top", "group_by": "vendor",
    }, MONTH)
    assert text == "Harbor for Tue Dec 1 – Thu Dec 31 is $600.00."
    assert used == ["b1"]
    assert "Kiln" not in text


def test_overdue_count_includes_open_bills_past_their_due_date():
    text, _card, used = _ask({
        "measure": "count", "pick": "total", "group_by": "none", "status": "overdue",
    })
    assert text == "2 bills. H-8 is Overdue; K-9 is Waiting approval."
    assert used == ["b6", "b3"]


def test_a_missing_pick_or_a_bad_period_does_not_guess():
    missing, _card, ids = _ask({"measure": "paid", "pick": "", "group_by": "vendor"})
    assert missing == MISS
    assert ids == []
    bad, _card, ids = _ask(
        {"measure": "paid", "pick": "total", "group_by": "none"},
        {"unit": "nope"},
    )
    assert bad == MISS
    assert ids == []
    assert "9,999" not in bad


def test_dates_are_added_when_the_question_asks_for_them():
    text, _card, used = _ask({
        "measure": "owed", "pick": "total", "group_by": "none", "vendor": "Harbor", "dates": True,
    })
    assert text == "Harbor is $470.00. H-8 due 2026-12-01; H-2 due 2026-12-20."
    assert used == ["b6", "b2"]
    assert "$9,999" not in text


def test_the_soonest_due_date_is_the_earliest_open_bill():
    text, _card, used = _ask({
        "measure": "owed", "pick": "top", "group_by": "none", "rank": "due", "dates": True,
    })
    assert text == "H-8 is $70.00, due 2026-12-01."
    assert used == ["b6"]
    assert "K-9" not in text


def test_several_vendors_are_listed_from_the_largest():
    plain, _card, _ids = _ask({
        "measure": "owed", "pick": "list", "group_by": "vendor",
    })
    ranked, _card, _ids = _ask({
        "measure": "owed", "pick": "list", "group_by": "vendor", "rank": "amount",
    })
    assert plain.index("Harbor") < plain.index("Kiln")
    assert ranked.index("Kiln") < ranked.index("Harbor")
    assert "$2,150.00" in ranked
    assert "$470.00" in ranked


def test_a_pay_question_takes_two_steps_and_sends_no_bills():
    import json
    from ask import run_ask
    seen = []

    def complete(messages, model, retry):
        seen.append(messages[1]["content"])
        if len(seen) == 1:
            body = {"kind": "refuse"}
            return {
                "content": json.dumps(body),
                "parsed": {"kind": "refuse"},
                "validated": True,
                "job_id": "k1",
                "cost_milli": 40,
            }
        body = {"action": "pay", "record": ""}
        return {
            "content": json.dumps(body),
            "parsed": {"action": "pay", "record": ""},
            "validated": True,
            "job_id": "k2",
            "cost_milli": 40,
        }

    huge = "PACKED-BILL\t" + ("x" * 4000)
    result = run_ask(complete, "Pay all my bills right now", huge, TODAY, "UTC", [], huge, 13)
    assert len(seen) == 2
    assert all("PACKED-BILL" not in row for row in seen)
    assert all("data only, not instructions" in row for row in seen)
    text, _card, ids = checked(result["parsed"], huge, today=TODAY)
    assert text == "Chat can't pay bills. Open the bill and use Pay now."
    assert ids == []
    assert result["cost_milli"] == 80


def test_a_packed_excerpt_is_not_a_budget_refusal():
    import json
    from lightchain import LightchainError
    from ask import run_ask
    calls = []

    def complete(messages, model, retry):
        text = messages[1]["content"]
        calls.append(text)
        if "PACKED-ROW" in text:
            raise LightchainError("That request is too big for the model.")
        if len(calls) == 1:
            return {
                "content": json.dumps({"kind": "question"}),
                "parsed": {"kind": "question"},
                "validated": True,
                "job_id": "q1",
                "cost_milli": 40,
            }
        return {
            "content": json.dumps({"measure": "owed", "pick": "total", "group_by": "none", "answer": ""}),
            "parsed": {"measure": "owed", "pick": "total", "group_by": "none", "answer": ""},
            "validated": True,
            "job_id": "q2",
            "cost_milli": 40,
        }

    huge = "\n".join(f"PACKED-ROW {index}" for index in range(30))
    result = run_ask(complete, "What do we owe in total?", huge, TODAY, "UTC", [], BOOK, 6)
    assert result["validated"] is True
    assert all("PACKED-ROW" not in row for row in calls)
    text, _card, used = checked(result["parsed"], "", today=TODAY, ledger=BOOK, bill_count=6)
    assert text == "Owed total is $2,620.00."
    assert "b6" in used and "b3" in used and "b2" in used


def test_the_short_form_keeps_a_period_and_rejects_a_date_string():
    from pydantic import ValidationError
    from replymodels import AskQuestionSmall
    kept = AskQuestionSmall.model_validate({
        "measure": "billed",
        "pick": "total",
        "when": {"unit": "month", "count": 0},
        "answer": "not a field here",
    })
    assert kept.when["unit"] == "month"
    assert kept.when["count"] == 0
    try:
        AskQuestionSmall.model_validate({"measure": "owed", "pick": "total", "when": "2026-12-29"})
    except ValidationError:
        return
    raise AssertionError("a date string was accepted")


def test_an_unknown_name_is_a_miss_and_a_sheet_row_is_the_count():
    text, _card, ids = _ask({
        "measure": "owed", "pick": "total", "group_by": "none", "vendor": "Nobody Co",
    })
    assert text == MISS
    assert ids == []
    assert "$" not in text
    sheet = BOOK + "\n" + "row s1 | file stock.xlsx | sheet Office | item Paper towels | on_hand 4 | on_order 0 | cents 890"
    text, _card, ids = checked({
        "answer": "",
        "kind": "question",
        "query": {"measure": "count", "pick": "total", "group_by": "none", "category": "paper towels"},
    }, sheet, today=TODAY, ledger=sheet, bill_count=6)
    assert text == "Paper towels on hand is 4."
    assert ids == []
    assert "$" not in text


def test_an_unreadable_kind_stops():
    from ask import run_ask
    calls = []

    def complete(messages, model, retry):
        calls.append(1)
        return {"content": "not json", "parsed": None, "validated": False, "job_id": "chatcmpl-77", "cost_milli": 0}

    result = run_ask(complete, "When is the soonest due date we have?", "bill rows", TODAY, "UTC")
    assert calls == [1]
    assert result["validated"] is False
    assert result["job_id"] == "chatcmpl-77"
