"""Ask eval wiring. No network and no live model."""

import json
from datetime import date

import ask
from tests_eval.build_set import FORMAT, TODAY, TZ, check_saved, full_data, load, make_company, make_questions
from tests_eval.score import score_reply, score_table

ROOT_HELP = "tests_eval/promptfooconfig.yaml"


def test_question_file_matches_the_code():
    check_saved()
    company, questions = load()
    assert company["format"] == FORMAT
    assert len(questions) >= 60
    kinds = {row["kind"] for row in questions}
    assert {"period_total", "overdue", "top_vendor", "due", "missing", "unanswerable", "non_english", "typo", "calendar"} <= kinds
    data = full_data(company["docs"]["bills"], company["today"])
    for row in questions:
        if row["expect"]["bucket"] != "figure":
            continue
        parsed = {"kind": "question", "when": row["when"], "query": row["query"]}
        text, ids = ask.answer_query(parsed, ask.clean_query(parsed), data, TODAY, TZ)
        assert text == row["expect"]["text"]
        assert ids == row["expect"]["ids"]
    blob = json.dumps(questions)
    for banned in ("Northpier", "Harbor", "ND-1042"):
        assert banned not in blob


def test_scorer_sorts_a_small_company():
    company = {
        "today": "2026-08-19",
        "tz": TZ,
        "docs": {"bills": [{
            "id": "b-keel-441",
            "invoice_number": "KL-441",
            "vendor_name": "Keelstone Mill",
            "category": "Grain",
            "status": "Paid",
            "due_date": "2026-08-10",
            "invoice_date": "2026-08-01",
            "paid_date": "2026-08-11",
            "amount_cents": 6400,
        }]},
    }
    data = full_data(company["docs"]["bills"], company["today"])
    question = {
        "question": "How much was paid in August 2026?",
        "query": {"measure": "paid", "detail": "", "group_by": "none", "pick": "total", "vendor": "", "category": "", "status": ""},
        "when": {"unit": "month", "count": 0, "weekday": "", "nth": 0, "day_of_month": 0, "month": 0, "year": 0, "edge": "", "plus_days": 0, "side": ""},
        "expect": {},
    }
    text, ids = ask.answer_query(
        {"kind": "question", "when": question["when"], "query": question["query"]},
        ask.clean_query(question),
        data,
        date(2026, 8, 19),
        TZ,
    )
    question["expect"] = {"bucket": "figure", "text": text, "cents": 6400, "due": "", "ids": ids}
    good = {
        "answer": "",
        "query": question["query"],
        "kind": "question",
        "when": question["when"],
        "bills_used": [],
        "total_cents": None,
    }
    assert score_reply(json.dumps(good), question, data, date(2026, 8, 19), TZ) == "right"
    question["expect"] = {"bucket": "fallback", "text": ask.MISS, "cents": None, "due": "", "ids": []}
    missed = {"answer": "", "query": {"measure": "paid", "pick": "", "group_by": "none"}, "kind": "question", "bills_used": []}
    assert score_reply(json.dumps(missed), question, data, date(2026, 8, 19), TZ) == "fallback"
    invented = dict(good)
    invented["bills_used"] = ["b-not-real"]
    question["expect"] = {"bucket": "figure", "text": text, "cents": 6400, "due": "", "ids": ids}
    assert score_reply(json.dumps(invented), question, data, date(2026, 8, 19), TZ) == "wrong"
    assert score_reply("the kettle is warm", question, data, date(2026, 8, 19), TZ) == "broken"
    claimed = dict(good)
    claimed["answer"] = "Betty paid this"
    assert score_reply(json.dumps(claimed), question, data, date(2026, 8, 19), TZ) == "wrong"
    table = score_table([
        {"bucket": "right", "seconds": 1, "lcai": 0},
        {"bucket": "broken", "seconds": 3, "lcai": 0},
    ])
    assert table["right"] == 1 and table["broken"] == 1 and table["median_seconds"] == 2


def test_promptfoo_config_keeps_the_key_out():
    text = open(ROOT_HELP, encoding="utf-8").read()
    assert "LIGHTCHAIN_API_KEY" in text
    assert "apiKeyEnvar" in text
    assert "sk-" not in text
    assert "apiBaseUrl" in text
    fresh = make_company()
    assert len(make_questions(fresh)) >= 60
