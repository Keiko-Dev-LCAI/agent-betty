"""One business day for dates, repeats, clocks, bank files, and demo seeds."""

import shutil
import subprocess
from datetime import date, datetime, timedelta, timezone

import calendarmath
import outside_agent
import quota
from ask import system_prompt
from autoapprove import ready_epoch
from budget import utc_day
from tests.buildnum import copy_imports
from dates import cap_day, resolve, today_in_zone
from markpaid import parse_date


def test_business_day_period_and_repeat_use_the_original_start():
    auckland = datetime(2027, 1, 2, 19, 0, tzinfo=timezone.utc)
    adak = datetime(2027, 1, 4, 6, 0, tzinfo=timezone.utc)
    assert today_in_zone("Pacific/Auckland", auckland) == date(2027, 1, 3)
    assert today_in_zone("America/Adak", adak) == date(2027, 1, 3)
    assert cap_day(auckland, "Pacific/Auckland") == "2027-01-03"
    assert cap_day(adak, "America/Adak") == "2027-01-03"
    assert quota.pay_day() == utc_day() == cap_day()
    assert outside_agent._day() == cap_day()

    today = date(2027, 1, 3)
    past = resolve({"unit": "month", "month": 10, "side": "past"}, today, "Pacific/Auckland")
    future = resolve({"unit": "month", "month": 10, "side": "future"}, today, "America/Adak")
    assert past == (date(2026, 10, 1), date(2026, 10, 31))
    assert future == (date(2027, 10, 1), date(2027, 10, 31))

    start = date(2026, 1, 30)
    days = calendarmath.expand_repeat(start, "monthly", date(2027, 3, 30), 20, 1, start)
    assert date(2026, 2, 28) in days
    assert date(2026, 3, 30) in days
    assert date(2026, 3, 28) not in days
    assert date(2027, 2, 28) in days
    assert date(2027, 3, 30) in days
    assert date(2027, 3, 28) not in days

    daily = date(2026, 1, 1)
    window = daily + timedelta(days=400)
    hits = calendarmath.expand_repeat(daily, "daily", window + timedelta(days=2), 20, 1, window)
    assert hits[0] == window
    assert len(calendarmath.expand_repeat(daily, "daily", None, 20)) == 20

    june = datetime.fromtimestamp(ready_epoch("2026-06-15", 0, "America/New_York"), timezone.utc)
    assert june.isoformat() == "2026-06-15T12:00:00+00:00"
    island = datetime.fromtimestamp(ready_epoch("2026-06-15", 0, "Pacific/Auckland"), timezone.utc)
    assert island.isoformat() == "2026-06-14T20:00:00+00:00"

    assert parse_date("13/06/2027") == "2027-06-13"
    assert parse_date("05/06/2027", day_first=True) == "2027-06-05"
    assert parse_date("05/06/2027") == "2027-05-06"

    text = system_prompt(date(2027, 1, 3), "Pacific/Auckland")
    assert '"side": "past" or "future" or ""' in text
    assert "Upcoming" not in text
    assert "after next" not in text.lower()


def test_browser_clock_ics_bank_and_seed_day(tmp_path):
    node = shutil.which("node")
    assert node
    folder = tmp_path / "js"
    copy_imports(
        folder,
        "calendar-math.js", "dates.js", "briefing.js", "calendar.js", "reconcile-match.js", "sample.js",
    )
    script = r"""
import { expandRepeat, parseClock } from "./calendar-math.js";
import { formatClock, todayInZone } from "./dates.js";
import { buildBriefing } from "./briefing.js";
import { calendarPage, collectItems, icsText, overlapNote, parseIcs } from "./calendar.js";
import { readBank } from "./reconcile-match.js";
import { sampleCompany, seedDayForShift, shiftSeedDate } from "./sample.js";

const auckland = todayInZone("Pacific/Auckland", new Date(Date.UTC(2027, 0, 2, 19, 0)));
const adak = todayInZone("America/Adak", new Date(Date.UTC(2027, 0, 4, 6, 0)));
if (auckland !== "2027-01-03" || adak !== "2027-01-03") throw new Error("today " + auckland + " " + adak);
if (parseClock("2pm") !== "14:00" || parseClock("7:30pm") !== "19:30") throw new Error("clock");
if (parseClock("12pm") !== "12:00" || parseClock("12am") !== "00:00" || parseClock("14:00") !== "14:00") throw new Error("noon");

const months = expandRepeat("2026-01-30", "monthly", "2027-03-30", 20, 1, "2026-01-30");
if (!months.includes("2026-03-30") || months.includes("2026-03-28")) throw new Error("march " + months.join(","));
if (!months.includes("2027-02-28") || !months.includes("2027-03-30")) throw new Error("next year");
const far = expandRepeat("2026-01-01", "daily", "2027-02-07", 20, 1, "2027-02-05");
if (far[0] !== "2027-02-05") throw new Error("window " + far[0]);

const note = overlapNote(
  [{ id: "ev-dock", date: "2027-03-16", start: "7:30pm", title: "Dock count" }],
  { date: "2027-03-16", start: "7:30pm", title: "Flour check" },
);
if (!note.includes("7:30pm") || !note.includes("Dock count")) throw new Error("overlap " + note);

const ics = [
  "BEGIN:VCALENDAR",
  "BEGIN:VEVENT",
  "SUMMARY:Dock hours",
  'DTSTART;TZID="W. Europe Standard Time":20270302T193000',
  'DTEND;TZID="W. Europe Standard Time":20270302T203000',
  "RRULE:FREQ=WEEKLY;BYDAY=TU,TH",
  "EXDATE;VALUE=DATE:20270304",
  "END:VEVENT",
  "END:VCALENDAR",
].join("\r\n");
const parsed = parseIcs(ics, "Europe/Berlin");
if (parsed.length !== 1) throw new Error("ics count");
const row = parsed[0];
if (row.date !== "2027-03-02" || row.start !== "19:30" || row.end !== "20:30") throw new Error("wall " + row.date + " " + row.start + " " + row.end);
if (row.zone_note) throw new Error("zone dropped " + row.zone_note);
const hits = expandRepeat(row.date, row.repeat, "2027-03-11", 0, row.repeat_interval, row.date, { byday: row.repeat_byday, exdates: row.exdates });
if (!hits.includes("2027-03-02") || hits.includes("2027-03-04") || !hits.includes("2027-03-11")) throw new Error("byday " + hits.join(","));

const swapped = parseIcs([
  "BEGIN:VCALENDAR",
  "BEGIN:VEVENT",
  "SUMMARY:Dock hours",
  'DTEND;TZID="W. Europe Standard Time":20270302T203000',
  'DTSTART;TZID="W. Europe Standard Time":20270302T193000',
  "END:VEVENT",
  "END:VCALENDAR",
].join("\r\n"), "Europe/Berlin");
if (swapped[0].end !== "20:30" || swapped[0].start !== "19:30") throw new Error("swapped end");
const exported = icsText([{ id: "ev-dock", title: "Dock hours", date: "2027-03-02", start: "19:30", end: "20:30", repeat: "weekly", repeat_byday: ["TU", "TH"], repeat_until: "2027-03-11" }], "Europe/Berlin");
if (!exported.includes("BEGIN:VTIMEZONE") || !exported.includes("RRULE:FREQ=WEEKLY") || !exported.includes("BYDAY=TU,TH")) throw new Error("export");

const bank = readBank("Fecha;Importe\n23/04/2027;-2.345,10\n");
if (bank.error || bank.rows.length !== 1) throw new Error("bank " + bank.error);
if (bank.rows[0].date !== "2027-04-23" || bank.rows[0].amount_cents !== -234510) throw new Error("cents " + JSON.stringify(bank.rows[0]));
const dotted = readBank("23.04.2027;1.234,56\n");
if (dotted.error || dotted.rows[0].date !== "2027-04-23" || dotted.rows[0].amount_cents !== 123456) throw new Error("euro style");
const us = readBank("Posted,Details,Amount\n12/19/2027,Malt drop,\"$1,234.56\"\n");
if (us.error || us.rows[0].date !== "2027-12-19" || us.rows[0].amount_cents !== 123456) throw new Error("us " + JSON.stringify(us));
const mixed = readBank("When;Amount\n05/06/2027;1.23\n06/05/2027;1,23\n");
if (mixed.error !== "This file's dates or amounts can be read two ways. Pick one format and try again." || mixed.rows.length) throw new Error("refuse " + mixed.error);

const plain = sampleCompany();
const nd = plain.bills.find((bill) => bill.invoice_number === "ND-1042");
if (!nd || nd.due_date !== "2026-12-20") throw new Error("anchor bill");
const shifted = sampleCompany("2027-03-15");
const dues = shifted.bills.map((bill) => bill.due_date);
if (dues.some((day) => day.startsWith("2026-"))) throw new Error("stuck " + dues.join(","));
if (!dues.some((day) => day > "2027-03-15") || !dues.some((day) => day < "2027-03-15")) throw new Error("spread");
if (shiftSeedDate("2026-12-21", "2027-03-15") !== "2027-03-20") throw new Error("event day");
if (shiftSeedDate("2026-12-12", "2027-03-15") !== "2027-03-11") throw new Error("overdue day");
if (shiftSeedDate("2026-12-28", "2027-03-15") !== "2027-03-27") throw new Error("upcoming day");
if (seedDayForShift("2026-12-20", "2026-12-20") !== "2026-12-16") throw new Error("anchor seed");
if (seedDayForShift("2026-12-20", "2026-12-28") !== "2026-12-24") throw new Error("later seed");
if (shiftSeedDate("2026-12-20", seedDayForShift("2026-12-20", "2027-02-28")) !== "2027-02-28") throw new Error("round trip");

const brief = buildBriefing({
  today: "2027-03-15",
  role: "owner",
  bills: [],
  vendors: [],
  events: [],
  linkEvents: [
    { title: "Near dock", date: "2027-03-18", start: "09:00", all_day: false },
    { title: "Far dock", date: "2027-03-25", start: "09:00", all_day: false },
  ],
});
const company = (brief.sections || []).find((section) => section.id === "company");
const labels = company ? company.items.map((item) => item.text || item.label || "") : [];
const packed = JSON.stringify(brief);
if (!packed.includes("Near dock") || packed.includes("Far dock")) throw new Error("horizon " + packed.slice(0, 400));

const page = calendarPage({
  today: "2027-03-15",
  docs: {
    bills: [],
    events: [],
    contacts: [{ name: "Ada Crumb" }, { name: "Nico Peel" }],
    vendors: [],
    profile: { timezone: "Europe/Berlin" },
    calendar_links: [],
  },
  team: [{ name: "Sam Yeast" }],
  calDraft: { title: "Dock count", date: "2027-03-16", start: "7:30pm", for: "Ada Crumb" },
});
if (!page.includes("Times use Europe/Berlin")) throw new Error("zone line");
if (!page.includes("Ada Crumb") || !page.includes("Nico Peel") || !page.includes("Sam Yeast")) throw new Error("people");
if (page.includes("the boss")) throw new Error("role name");
if (!page.includes('type="date"') || !page.includes('type="time"')) throw new Error("pickers");

const expected = collectItems({
  today: "2026-03-15",
  docs: {
    bills: [{ id: "b-malt", vendor_id: "v1", due_date: "2026-01-30", status: "Unpaid", repeats: true }],
    events: [],
    vendors: [{ id: "v1", legal_name: "Malt Dock" }],
    calendar_links: [],
  },
}).filter((item) => item.kind === "expected").map((item) => item.date);
if (!expected.includes("2026-03-30") || expected.includes("2026-03-28")) throw new Error("preview " + expected.join(","));

const clock = formatClock(Date.UTC(2027, 5, 15, 12, 0) / 1000, "America/New_York");
if (!clock.includes("America/New_York") || !clock.includes("8:00")) throw new Error("clock zone " + clock);
console.log("ok");
"""
    ran = subprocess.run([node, "--input-type=module", "--eval", script], cwd=folder, capture_output=True, text=True, check=False)  # noqa: S603  argument list is written here; the shell is not used
    assert ran.returncode == 0, ran.stderr + ran.stdout
    assert ran.stdout.strip() == "ok"
