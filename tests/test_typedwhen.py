"""Typed dates resolve before anyone taps Save. Money dates stay on the picker."""

from __future__ import annotations

import subprocess
from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError

import ask
import typedwhen
from replymodels import AskReply
from tests.buildnum import copy_imports

TODAY = date(2026, 6, 2)
ROOT = Path(__file__).resolve().parents[1]


def test_next_weekday_keeps_the_nearer_day_and_the_week_after():
    got = typedwhen.resolve_phrase("next Wednesday", TODAY, "America/New_York")
    assert [row["date"] for row in got] == ["2026-06-03", "2026-06-10"]
    assert [row["time"] for row in got] == ["", ""]


def test_the_weekday_after_next_is_one_day():
    got = typedwhen.resolve_phrase("Friday after next", TODAY, "America/New_York")
    assert [row["date"] for row in got] == ["2026-06-12"]


def test_month_end_and_quarter_end_use_the_rules():
    assert typedwhen.resolve_phrase("end of next month", TODAY)[0]["date"] == "2026-07-31"
    assert typedwhen.resolve_phrase("end of the quarter", TODAY)[0]["date"] == "2026-06-30"


def test_a_count_of_weeks_does_not_keep_noon():
    six = typedwhen.resolve_phrase("in 6 weeks", TODAY)[0]
    assert six == {
        "date": "2026-07-14",
        "time": "",
        "label": "Tuesday, July 14, 2026",
    }
    five = typedwhen.resolve_phrase("en 5 semanas", TODAY)[0]
    assert five["date"] == "2026-07-07"
    assert five["time"] == ""


def test_structured_when_resolves_and_refuses_an_iso_date():
    pair = typedwhen.resolve_when({"date": "08-11", "time": "16:10"}, TODAY)
    assert [row["date"] for row in pair] == ["2026-08-11", "2026-11-08"]
    assert pair[0]["time"] == "16:10"
    offset = typedwhen.resolve_when({"offset_days": 11, "time": "21:00"}, TODAY)
    assert offset[0]["date"] == "2026-06-13"
    assert offset[0]["time"] == "21:00"
    assert typedwhen.resolve_when({"month_end": True}, TODAY)[0]["date"] == "2026-06-30"
    monday = typedwhen.resolve_when({"weekday": "mon", "which": "after_next"}, TODAY)
    assert [row["date"] for row in monday] == ["2026-06-15"]
    this_week = typedwhen.resolve_when({"weekday": "wed", "which": "this"}, TODAY)
    assert this_week[0]["date"] == "2026-06-03"
    with pytest.raises(ValueError):
        typedwhen.typed_ok({"date": "2026-08-19"})
    assert typedwhen.resolve_when({"date": "2026-08-19"}, TODAY) == []
    with pytest.raises(ValidationError):
        AskReply.model_validate({"kind": "add_event", "when": {"date": "2026-08-19"}})


def test_written_dates_in_spanish_and_a_typed_iso_phrase():
    august = typedwhen.resolve_phrase("19 de agosto", TODAY)[0]
    assert august["date"] == "2026-08-19"
    assert august["time"] == ""
    afternoon = typedwhen.resolve_phrase("15 de septiembre a las 4 pm", TODAY)[0]
    assert afternoon["date"] == "2026-09-15"
    assert afternoon["time"] == "16:00"
    typed = typedwhen.resolve_phrase("2027-08-19", TODAY)
    assert [row["date"] for row in typed] == ["2027-08-19"]
    assert typed[0]["time"] == ""


def test_the_draft_shows_both_readings_and_is_not_saved():
    text, card, _used = ask.checked(
        {
            "answer": "Put the glaze check on the calendar.",
            "kind": "add_event",
            "when": {"weekday": "wed", "which": "next", "time": "09:15"},
            "event": {"title": "Glaze check", "start": "09:15"},
        },
        "",
        today=TODAY,
        tz="America/New_York",
    )
    assert card["date"] == "2026-06-03"
    assert card["other_date"] == "2026-06-10"
    assert card["start"] == "09:15"
    assert card["other_start"] == "09:15"
    assert text.startswith("Glaze check is drafted for Wednesday, June 3, 2026 at 09:15.")
    assert "Draft, not saved. Tap Save to add it." in text
    assert "The other reading is Wednesday, June 10, 2026." in text
    assert "scheduled" not in text.lower()


def test_a_named_year_does_not_rewrite_a_typed_when():
    parsed = {"when": {"offset_weeks": 6}}
    ask.keep_named_year(parsed, "the tasting in 2027", TODAY, "America/New_York")
    assert parsed["when"] == {"offset_weeks": 6}


def test_money_modules_do_not_parse_a_phrase():
    for name in ("autopay.py", "payrun.py", "markpaid.py", "autoapprove.py"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert "dateparser" not in text
        assert "typedwhen" not in text


def test_the_saved_event_drops_the_phrase(tmp_path):
    dest = tmp_path / "js"
    copy_imports(dest, "calendar.js")
    script = tmp_path / "check.mjs"
    script.write_text(
        "\n".join([
            'import { eventFromForm } from "./js/calendar.js";',
            "const prev = {",
            '  id: "ev-kept",',
            '  when_phrase: "in 6 weeks",',
            '  other: { date: "2026-07-21", start: "", label: "later" },',
            '  shown: "Tuesday, July 14, 2026",',
            '  writer: "kept-writer",',
            "};",
            "const data = new FormData();",
            'data.set("type", "reminder");',
            'data.set("title", "Glaze check");',
            'data.set("date", "2026-07-14");',
            'data.set("start", "16:10");',
            'data.set("notes", "keep me");',
            'data.set("when_phrase", "in 6 weeks");',
            'data.set("shared", "on");',
            "const saved = eventFromForm(data, prev);",
            "const keys = Object.keys(saved);",
            'for (const name of ["when_phrase", "other", "shown"]) {',
            "  if (keys.includes(name)) process.exit(1);",
            "}",
            'if (saved.date !== "2026-07-14") process.exit(2);',
            'if (saved.title !== "Glaze check") process.exit(3);',
            'if (saved.notes !== "keep me") process.exit(4);',
            'if (saved.start !== "16:10") process.exit(5);',
            'if (saved.id !== "ev-kept") process.exit(6);',
            'if (saved.writer !== "kept-writer") process.exit(7);',
        ]),
        encoding="utf-8",
    )
    run = subprocess.run(
        ["node", str(script)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert run.returncode == 0, run.stderr or run.stdout


def test_money_dates_refuse_a_phrase_and_when_read_does_not_pay(monkeypatch, tmp_path):
    import clock
    from tests.test_api import _agree_and_pin, _fresh, _sign_in

    client = _fresh(monkeypatch, tmp_path)
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    monkeypatch.setattr(clock, "today_in_zone", lambda _zone: TODAY)

    remind = client.post(
        "/api/autopay/remind",
        headers=headers,
        json={"vendor_id": "v-kiln", "dues": ["the Friday after the kiln firing"]},
    )
    assert remind.status_code == 422
    assert remind.json()["field"] == "dues"

    impossible = client.post(
        "/api/autopay/remind",
        headers=headers,
        json={"vendor_id": "v-kiln", "dues": ["2026-02-31"]},
    )
    assert impossible.status_code == 422
    assert impossible.json()["field"] == "dues"

    setup = client.post(
        "/api/autopay/setup",
        headers=headers,
        json={"when": {"offset_days": 4}},
    )
    assert setup.status_code == 422
    assert setup.json()["field"] == "when"

    runs = client.post(
        "/api/runs",
        headers=headers,
        json={"today": "Friday after the firing"},
    )
    assert runs.status_code == 422
    assert runs.json()["field"] == "today"

    record = client.post(
        "/api/records",
        headers=headers,
        json={"due_date": "after the glaze cools"},
    )
    assert record.status_code == 422
    assert record.json()["field"] == "due_date"

    read = client.post(
        "/api/when/read",
        headers=headers,
        json={"phrase": "in 6 weeks", "zone": "America/New_York"},
    )
    assert read.status_code == 200
    body = read.json()
    assert set(body) == {"readings", "zone"}
    assert body["zone"] == "America/New_York"
    assert len(body["readings"]) == 1
    assert body["readings"][0]["date"] == "2026-07-14"
    assert body["readings"][0]["time"] == ""
