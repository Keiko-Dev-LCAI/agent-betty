"""Open bills are counted from the ledger, including every unpaid state."""

from datetime import date

from ask import MISS, checked

TODAY = date(2026, 12, 25)

# The page. Each row is one bill a person can see. Paid rows are not open.
PAGE = [
    {"invoice": "ND-1004", "vendor": "Northpier Dairy", "status": "Unpaid", "label": "Unpaid", "owed": True, "cents": 40000, "due": "2026-12-27", "invoiced": "2026-12-01"},
    {"invoice": "SW-0912", "vendor": "Bright Spark", "status": "Needs review", "label": "Needs review", "owed": True, "cents": 22110, "due": "2026-12-29", "invoiced": "2026-12-02"},
    {"invoice": "CC-4471", "vendor": "Cold Cove", "status": "Waiting approval", "label": "Waiting approval", "owed": True, "cents": 215000, "due": "2026-12-29", "invoiced": "2026-12-03"},
    {"invoice": "LP-2044", "vendor": "Lakeside", "status": "Approved, waiting for Betty", "label": "Approved, waiting for Betty", "owed": True, "cents": 123456, "due": "2027-01-06", "invoiced": "2026-12-04"},
    {"invoice": "INV-20931", "vendor": "Harborline", "status": "Unpaid", "label": "Unpaid", "owed": True, "cents": 128400, "due": "2026-12-14", "invoiced": "2026-12-05"},
    {"invoice": "BR-3001", "vendor": "Bright Spark", "status": "Needs review", "label": "Needs review", "owed": True, "cents": 50000, "due": "2026-12-18", "invoiced": "2026-12-06"},
    {"invoice": "QL-3002", "vendor": "Quarry Lane", "status": "Waiting approval", "label": "Waiting approval", "owed": True, "cents": 88000, "due": "2026-11-20", "invoiced": "2026-11-02"},
    {"invoice": "HM-3003", "vendor": "Harborline", "status": "Approved, waiting for Betty", "label": "Approved, waiting for Betty", "owed": True, "cents": 25000, "due": "2026-12-22", "invoiced": "2026-12-08"},
    {"invoice": "ND-1042", "vendor": "Northpier Dairy", "status": "Unpaid", "label": "Unpaid", "owed": True, "cents": 1200, "due": "2026-12-29", "invoiced": "2026-12-09"},
    {"invoice": "PD-9", "vendor": "Cold Cove", "status": "Paid", "label": "Paid", "owed": False, "cents": 99900, "due": "2026-12-02", "invoiced": "2026-12-01"},
    {"invoice": "EQ-200", "vendor": "Quarry Lane", "status": "Unpaid", "label": "Unpaid", "owed": True, "cents": 20000, "due": "2026-12-11", "invoiced": "2026-12-01"},
]


def _line(row: dict) -> str:
    return "\t".join([
        "bill",
        "b-" + row["invoice"].lower(),
        row["invoice"],
        row["vendor"],
        "Goods",
        row["status"],
        row["label"],
        "1" if row["owed"] else "0",
        "0",
        row["due"],
        row["invoiced"],
        "" if row["owed"] else "2026-12-02",
        str(row["cents"]),
    ])


LEDGER = "\n".join(_line(row) for row in PAGE)


def _ask(query: dict, when=None) -> str:
    parsed = {
        "kind": "question",
        "answer": "The model named five bills.",
        "query": query,
        "bills_used": ["b-nd-1004"],
        "total_cents": 1,
    }
    if when is not None:
        parsed["when"] = when
    text, _card, _ids = checked(parsed, "", TODAY, "UTC", ledger=LEDGER, bill_count=len(PAGE))
    return text


def _same(text: str, rows: list[dict]) -> None:
    for row in rows:
        assert row["invoice"] in text
    for row in PAGE:
        if row not in rows:
            assert row["invoice"] not in text
    labels = []
    for row in rows:
        if row["label"] not in labels:
            labels.append(row["label"])
    for label in labels:
        assert label in text
    assert "Counted" in text
    assert str(len(rows)) in text


def test_open_bills_over_200_include_every_unpaid_state():
    page = [row for row in PAGE if row["owed"] and row["cents"] > 20000]
    assert len(page) == 8
    text = _ask({
        "measure": "count",
        "pick": "list",
        "group_by": "none",
        "status": "open",
        "cmp": "gt",
        "cents": 20000,
    })
    _same(text, page)
    assert "ND-1042" not in text
    assert "PD-9" not in text
    assert "EQ-200" not in text


def test_open_bills_in_december_match_the_page():
    page = [row for row in PAGE if row["owed"] and row["due"].startswith("2026-12")]
    text = _ask(
        {"measure": "count", "pick": "list", "group_by": "none", "status": "open"},
        {"unit": "month", "count": 0},
    )
    _same(text, page)
    assert "LP-2044" not in text


def test_one_vendor_matches_the_page():
    page = [row for row in PAGE if row["owed"] and row["vendor"] == "Cold Cove"]
    text = _ask({
        "measure": "owed",
        "pick": "list",
        "group_by": "none",
        "vendor": "Cold Cove",
        "status": "open",
    })
    _same(text, page)
    assert text.count("CC-4471") == 1


def test_one_state_matches_the_page():
    page = [row for row in PAGE if row["label"] == "Needs review"]
    text = _ask({
        "measure": "count",
        "pick": "list",
        "group_by": "none",
        "status": "Needs review",
    })
    _same(text, page)
    assert "Waiting approval" not in text


def test_a_model_list_is_not_the_answer():
    parsed = {
        "kind": "question",
        "answer": "SW-0912, CC-4471, LP-2044, ND-1004, INV-20931. 5 bills.",
        "query": {"measure": "", "pick": "", "group_by": "none"},
        "bills_used": [],
        "total_cents": None,
    }
    text, _card, ids = checked(parsed, "", TODAY, "UTC", ledger=LEDGER, bill_count=len(PAGE))
    assert text == MISS
    assert ids == []
