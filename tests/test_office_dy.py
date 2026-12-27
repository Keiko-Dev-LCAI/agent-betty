"""Office trend order comes from the period, then from the file time."""

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_office_trend_uses_the_period_or_says_no_date():
    script = r"""
import { officeFacts } from "./static/js/office.js";

function changeLines(text) {
  return text.split("\n").filter((line) => line.startsWith("trend_change "));
}

function centsOf(line) {
  const match = line.match(/cents (-?\d+)/);
  if (!match) throw new Error("missing cents");
  return Number(match[1]);
}

const months = officeFacts("which month sold more", [
  { kind: "sales_summary", file: "Umsatz Oktober.xlsx", sheet: "Floor", period: "Oktober", sale_amount: "48.20", modified: 1700000000000 },
  { kind: "sales_summary", file: "Umsatz September.xlsx", sheet: "Floor", period: "September", sale_amount: "31.75", modified: 1700000900000 },
]);
const monthLines = changeLines(months);
if (monthLines.length !== 1) throw new Error("expected one month change");
if (!monthLines[0].startsWith("trend_change | period Oktober |")) throw new Error("newer period");
if (!monthLines[0].includes("file Umsatz Oktober.xlsx")) throw new Error("newer file");
if (monthLines[0].includes("September")) throw new Error("older period named as newer");
if (centsOf(monthLines[0]) <= 0) throw new Error("month sign");

const none = officeFacts("what changed with no dates", [
  { kind: "sales_summary", file: "North tally.xlsx", sheet: "Floor", period: "", sale_amount: "12.40" },
  { kind: "sales_summary", file: "South tally.xlsx", sheet: "Floor", period: "", sale_amount: "18.10" },
]);
const noneLines = changeLines(none);
if (noneLines.length !== 1 || noneLines[0] !== "trend_change | no date is known") throw new Error("no date line");
if (noneLines.some((line) => line.includes("cents"))) throw new Error("undated trend claimed a number");

const files = officeFacts("which file is newer", [
  { kind: "sales_detail", file: "West tally.xlsx", sheet: "Yard", period: "", sale_amount: "22.00", modified: 1700000000000 },
  { kind: "sales_detail", file: "East tally.xlsx", sheet: "Yard", period: "", sale_amount: "27.50", modified: 1700000100000 },
]);
const fileLines = changeLines(files);
if (fileLines.length !== 1) throw new Error("expected one file change");
if (!fileLines[0].includes("file East tally.xlsx")) throw new Error("later file");
if (centsOf(fileLines[0]) <= 0) throw new Error("file sign");
"""
    ran = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        ["node", "--input-type=module", "--eval", script],  # noqa: S607  the program name is a fixed tool, not a request value
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert ran.returncode == 0, ran.stderr + ran.stdout
