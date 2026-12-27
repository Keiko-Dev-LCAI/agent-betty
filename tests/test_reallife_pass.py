"""The real-life runner refuses a pass file for the four stated reasons.

These tests do not open a browser.
"""

from scripts.buildstamp import real_life_problems
from scripts.reallife import (
    BROWSER_CAP,
    DOES_NOT_APPLY,
    JOBS,
    READ_JOB,
    SITUATIONS,
    decide,
    fold,
    parse_text,
    parts,
    pass_lines,
    table_lines,
)


def _passed_grid():
    cells = {}
    for job in JOBS:
        for number, _label in SITUATIONS:
            if (job, number) in DOES_NOT_APPLY:
                cells[(job, number)] = "DOES NOT APPLY"
            else:
                cells[(job, number)] = "PASSED"
    return cells


def test_a_failed_cell_is_refused():
    cells = _passed_grid()
    cells[("pay", 2)] = "FAILED"
    assert decide(cells, "abc", "abc", True) == "a cell failed"


def test_a_cell_that_was_not_reported_is_refused():
    cells = _passed_grid()
    del cells[("ask", 1)]
    assert decide(cells, "abc", "abc", True) == "a cell was not walked"
    empty = fold([])
    assert empty[("ask", 1)][0] == "NOT WALKED"
    assert decide({key: value[0] for key, value in empty.items()}, "abc", "abc", True) == "a cell was not walked"


def test_another_commit_is_refused():
    assert decide(_passed_grid(), "abc", "def", True) == "the walked commit is not this commit"


def test_an_unclean_tree_is_refused():
    assert decide(_passed_grid(), "abc", "abc", False) == "the tree is not clean"


def test_a_full_pass_may_be_written_and_the_stamp_accepts_it():
    assert decide(_passed_grid(), "abc", "abc", True) == ""
    text = pass_lines("abc", "2026-12-26T22:00:00Z")
    assert real_life_problems("abc", text) == []


def test_the_tour_lock_and_week_do_not_apply():
    cells = fold([
        {
            "job": "first visit and tour",
            "situation": 10,
            "piece": "",
            "result": "NOT WALKED",
            "reason": "the tour ends before a company exists",
            "mid": False,
            "owner": "window 2",
        }
    ])
    assert cells[("first visit and tour", 10)][0] == "DOES NOT APPLY"
    assert cells[("first visit and tour", 11)][0] == "DOES NOT APPLY"
    assert "no company" in cells[("first visit and tour", 10)][1]
    assert len(table_lines(cells)) == 167


def test_a_429_is_a_failed_walk():
    cells = fold(parse_text(
        "ROW ask | a slow model | PASSED | the server answered 429\n",
        "window 5",
    ))
    assert cells[("ask", 2)][0] == "FAILED"
    assert "429" in cells[("ask", 2)][1]
    assert "ask slower" in cells[("ask", 2)][1]


def test_the_mid_model_report_replaces_the_after_save_report():
    text = "\n".join([
        "ROW ask | the server stopped and started | FAILED | the old stop",
        "ROW ask | the server stopped while the model was working | PASSED | one answer",
    ])
    cells = fold(parse_text(text, "window 5"))
    assert cells[("ask", 5)] == ("PASSED", "passed")


def test_the_pdf_and_the_picture_are_one_job():
    text = "\n".join([
        "SCREEN Read a bill from a PDF | 8 | PASSED | fine",
        "SCREEN Read a bill from a picture | 8 | FAILED | the picture was cut off",
    ])
    cells = fold(parse_text(text, "window 2"))
    assert cells[(READ_JOB, 8)][0] == "FAILED"
    assert "window 2" in cells[(READ_JOB, 8)][1]


def test_a_situation_missing_one_part_is_not_walked():
    text = "tests/real_life_w3.py::test_vendor_refresh_asks_then_saves_one PASSED\n"
    cells = fold(parse_text(text, "window 3"))
    assert cells[("add a vendor", 6)][0] == "NOT WALKED"
    assert "window 3" in cells[("add a vendor", 6)][1]


def test_every_part_stays_within_four_browsers():
    assert len(JOBS) == 15
    assert len(SITUATIONS) == 11
    planned = parts()
    assert planned
    assert all(part["browsers"] <= BROWSER_CAP for part in planned)
    assert sum(1 for part in planned if part["browsers"] == 3) == 2


def test_a_report_after_the_pytest_path_still_counts():
    text = "tests/test_real_life_screens.py SCREEN Approve | 8 | PASSED | \n"
    cells = fold(parse_text(text, "window 2"))
    assert cells[("approve", 8)] == ("PASSED", "passed")


def test_an_empty_reason_stays_passed():
    text = "SCREEN Match a bank file | 10 | PASSED |"
    cells = fold(parse_text(text, "window 2"))
    assert cells[("match a bank file", 10)] == ("PASSED", "passed")


def test_a_w3_summary_records_the_piece_it_ran():
    node = "tests/real_life_w3.py::test_vendor_refresh_asks_then_saves_one"
    text = "tests/real_life_w3.py .\n======== 1 passed, 2 warnings in 19.04s ========\n"
    cells = fold(parse_text(text, "window 3", [node]))
    assert cells[("add a vendor", 6)][0] == "NOT WALKED"
    assert "nobody reported this cell" not in cells[("add a vendor", 6)][1]
    assert "window 3" in cells[("add a vendor", 6)][1]


def test_a_w3_failure_keeps_the_assertion():
    node = "tests/real_life_w3.py::test_pay_pressed_twice"
    text = "E the desk was empty\n======== 1 failed, 2 warnings in 21.28s ========\n"
    cells = fold(parse_text(text, "window 3", [node]))
    assert cells[("pay", 7)][0] == "FAILED"
    assert "desk was empty" in cells[("pay", 7)][1]
    assert "window 3" in cells[("pay", 7)][1]


def test_a_w3_log_with_no_summary_is_not_a_pass():
    node = "tests/real_life_w3.py::test_pay_pressed_twice"
    text = "tests/real_life_w3.py .\n"
    cells = fold(parse_text(text, "window 3", [node]))
    assert cells[("pay", 7)][0] == "NOT WALKED"
    assert "nobody reported this cell" in cells[("pay", 7)][1]


def test_digits_inside_a_record_id_are_not_a_429():
    text = (
        "CALM add a vendor | button pressed twice | PASSED | "
        "rows=1 opened-id=v-abc429def | a long screen that is not the result\n"
    )
    cells = fold(parse_text(text, "window 3"))
    assert cells[("add a vendor", 7)] == ("PASSED", "passed")


def test_a_calm_line_other_than_the_double_press_is_ignored():
    text = "tests/test_real_life.py CALM pay | calm | NOT WALKED | later\n"
    cells = fold(parse_text(text, "window 3"))
    assert cells[("pay", 7)][0] == "NOT WALKED"
    assert "nobody reported this cell" in cells[("pay", 7)][1]
