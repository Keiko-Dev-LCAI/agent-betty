"""A calendar file shows every event, and one Save covers the ticked ones."""

import subprocess
from pathlib import Path

from tests.buildnum import copy_imports

ROOT = Path(__file__).resolve().parents[1]


def test_import_list_ticks_every_event_and_names_the_result(tmp_path):
    css = (ROOT / "static/css/app.css").read_text(encoding="utf-8")
    assert ".cal-import-list" in css and "max-height: 24rem" in css
    assert ".cal-import-row" in css and "content-visibility: auto" in css
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    assert "Save adds this one" not in app
    assert "cal-import-page" not in app
    assert "marks.map((same) => !same)" in app
    assert "importResult(saved, failedAt.size ? 0 : skipped, failed)" in app
    folder = tmp_path / "cal-import-js"
    copy_imports(folder, "calendar.js")
    script = r"""
import { calendarPage, importMarks, importResult, sameEvent } from "./calendar.js";

const saved = [{ title: "Kiln check", date: "2026-12-25", start: "09:00", all_day: false }];
if (!sameEvent(saved[0], { title: "  kiln   check ", date: "2026-12-25", start: "09:00" })) throw new Error("same");
if (sameEvent(saved[0], { title: "Kiln check", date: "2026-12-26", start: "09:00" })) throw new Error("day");
const incoming = [
  { title: "Kiln check", date: "2026-12-25", start: "09:00" },
  { title: "Dock hours", date: "2026-12-25", start: "10:00" },
];
const marks = importMarks(incoming, saved);
if (marks[0] !== true || marks[1] !== false) throw new Error("marks " + marks.join(","));
const said = importResult(8, 2, [{ title: "Kiln check", why: "Add a title and a date." }]);
if (said !== "Saved 8. 2 not ticked, so not saved. Failed 1. Kiln check: Add a title and a date.") throw new Error("said " + said);
if (importResult(11, 0, []) !== "Saved 11.") throw new Error("plain");

function state(extra) {
  return {
    today: "2026-12-25",
    calView: "month",
    calCursor: "2026-12-25",
    calDay: "2026-12-25",
    docs: {
      bills: [], events: saved, contacts: [], vendors: [],
      profile: { timezone: "UTC" }, calendar_links: [],
    },
    team: [],
    me: { role: "owner", effective_role: "owner" },
    ...extra,
  };
}

const rows = Array.from({ length: 11 }, (_, index) => ({
  title: `Shift ${index + 1}`,
  date: "2026-12-25",
  start: "09:00",
  all_day: false,
}));
const page = calendarPage(state({
  calImport: rows,
  calImportOn: rows.map(() => true),
  calImportSame: rows.map(() => false),
}));
if (page.includes("Event 1 of") || page.includes("Previous event") || page.includes("Next event")) throw new Error("pager");
if ((page.match(/data-action="cal-import-tick"/g) || []).length !== 11) throw new Error("ticks");
if ((page.match(/data-action="cal-import-edit"/g) || []).length !== 11) throw new Error("edits");
if ((page.match(/data-action="cal-import-tick" data-at="\d+" checked/g) || []).length !== 11) throw new Error("not all ticked");
if ((page.match(/data-action="cal-import-save"/g) || []).length !== 1) throw new Error("save");
if (!page.includes("Shift 1") || !page.includes("Shift 11")) throw new Error("names");
if (!page.includes("All ticked ones are saved together.")) throw new Error("together");

const again = calendarPage(state({
  calImport: incoming,
  calImportOn: [false, true],
  calImportSame: marks,
}));
if (!again.includes("1 already on the calendar. It is not ticked.")) throw new Error("ask");
if (!again.includes("Already on the calendar.")) throw new Error("row");
if (again.includes('data-at="0" checked')) throw new Error("double ticked");
if (!again.includes('data-at="1" checked')) throw new Error("new unticked");

const editing = calendarPage(state({
  calImport: rows,
  calImportOn: rows.map(() => true),
  calImportEdit: 0,
  calDraft: rows[0],
}));
if (!editing.includes("Keep this edit")) throw new Error("keep");
if (editing.includes("cal-import-save") || editing.includes("Event 1 of")) throw new Error("list still open");
if (!editing.includes("Shift 1")) throw new Error("draft");

const many = Array.from({ length: 400 }, (_, index) => ({
  title: `Bulk ${index + 1}`,
  date: "2026-12-25",
  start: "09:00",
  all_day: false,
}));
const started = Date.now();
const bulk = calendarPage(state({
  calImport: many,
  calImportOn: many.map(() => true),
  calImportSame: many.map(() => false),
}));
const took = Date.now() - started;
if (took > 1000) throw new Error("slow " + took);
if (!bulk.includes('data-at="399"') || bulk.includes("Event 1 of")) throw new Error("bulk");
if ((bulk.match(/data-action="cal-import-tick"/g) || []).length !== 400) throw new Error("bulk ticks");
console.log("ok");
"""
    ran = subprocess.run(
        ["node", "--input-type=module", "--eval", script],
        cwd=folder,
        capture_output=True,
        text=True,
        check=False,
    )
    assert ran.returncode == 0, ran.stderr + ran.stdout
    assert ran.stdout.strip() == "ok"
