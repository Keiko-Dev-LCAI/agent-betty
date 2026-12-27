/** Dates on a paper. The reminder is an epoch and a kind. The paper name stays on the device. */
import { keep } from "./program.js?v=20261225-13";
import { endsSoon } from "./papersearch.js?v=20261225-13";

export const REMIND_DAYS = keep([90, 60, 30, 7, 3, 1]);
export const PAPER_PUSH = "A paper needs your attention.";
const YEAR = 365 * 86400;
const MONTHS = {
  january: 1, february: 2, march: 3, april: 4, may: 5, june: 6,
  july: 7, august: 8, september: 9, october: 10, november: 11, december: 12,
};

function day(value) {
  const text = String(value || "").slice(0, 10);
  return /^\d{4}-\d{2}-\d{2}$/.test(text) ? text : "";
}

function realDay(iso) {
  if (!day(iso)) return false;
  const stamp = Date.UTC(+iso.slice(0, 4), +iso.slice(5, 7) - 1, +iso.slice(8, 10));
  const back = new Date(stamp);
  return back.getUTCFullYear() === +iso.slice(0, 4)
    && back.getUTCMonth() + 1 === +iso.slice(5, 7)
    && back.getUTCDate() === +iso.slice(8, 10);
}

export function shiftDate(iso, days) {
  if (!realDay(iso) || !Number.isInteger(days)) return "";
  const stamp = Date.UTC(+iso.slice(0, 4), +iso.slice(5, 7) - 1, +iso.slice(8, 10));
  const next = new Date(stamp + days * 86400000);
  const month = String(next.getUTCMonth() + 1).padStart(2, "0");
  const date = String(next.getUTCDate()).padStart(2, "0");
  return `${next.getUTCFullYear()}-${month}-${date}`;
}

export function remindChoice(value) {
  const number = Number(value);
  return REMIND_DAYS.includes(number) ? String(number) : "";
}

/** The morning the reminder should fire. A chosen date wins. Otherwise count back from the end or the answer-by date. */
export function remindOn(entry) {
  const chosen = day(entry && (entry.remindOn || entry.remind_on));
  if (chosen) return chosen;
  const days = Number(entry && entry.remind);
  if (!REMIND_DAYS.includes(days)) return "";
  const base = day(entry.end) || day(entry.answer);
  if (!base) return "";
  return shiftDate(base, -days);
}

export function paperReminderItems(entries, now, epochFor) {
  const moment = Number(now) || 0;
  const items = [];
  const seen = new Set();
  for (const entry of entries || []) {
    if (!entry || entry.kind !== "paper") continue;
    if (entry.answered && !day(entry.end)) continue;
    const when = remindOn(entry);
    if (!when || typeof epochFor !== "function") continue;
    const epoch = Math.round(Number(epochFor(when)) || 0);
    if (!(epoch > moment && epoch < moment + YEAR)) continue;
    if (seen.has(epoch)) continue;
    seen.add(epoch);
    items.push({ epoch, kind: "paper" });
  }
  return items;
}

export function paperAttention(entries, today) {
  const ending = [];
  const answers = [];
  const dayText = String(today || "");
  for (const entry of entries || []) {
    if (!entry || entry.kind !== "paper") continue;
    if (entry.end && endsSoon(entry.end, dayText)) {
      ending.push({ id: entry.id, name: entry.name || "Paper", end: entry.end });
    }
    if (entry.answer && !entry.answered) {
      answers.push({
        id: entry.id,
        name: entry.name || "Paper",
        answer: entry.answer,
        late: Boolean(dayText) && entry.answer < dayText,
      });
    }
  }
  return { ending, answers };
}

function fromParts(year, month, date) {
  if (!month || month < 1 || month > 12) return "";
  const iso = `${year}-${String(month).padStart(2, "0")}-${String(Number(date)).padStart(2, "0")}`;
  return realDay(iso) ? iso : "";
}

/** A date written in the paper, with the line it came from. The page asks before saving it. */
export function suggestDate(text) {
  for (const raw of String(text || "").split("\n")) {
    const line = raw.trim();
    if (!line) continue;
    const iso = /(\d{4}-\d{2}-\d{2})/.exec(line);
    if (iso && realDay(iso[1])) return { date: iso[1], line: line.slice(0, 220) };
    const named = /\b([A-Za-z]+)\s+(\d{1,2}),\s*(\d{4})\b/.exec(line);
    if (!named) continue;
    const date = fromParts(named[3], MONTHS[named[1].toLowerCase()], named[2]);
    if (date) return { date, line: line.slice(0, 220) };
  }
  return null;
}
