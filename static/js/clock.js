/** One clock. Moments are UTC. A due date stays a civil date. Intl does the zone display. */

export const PAY_BY_DEFAULT = 3;

let use24 = false;

export function setClock24(on) {
  use24 = Boolean(on);
}

export function clock24() {
  return use24;
}

export function todayInZone(zone, now = new Date()) {
  const named = String(zone || "");
  const options = { year: "numeric", month: "2-digit", day: "2-digit" };
  if (named) options.timeZone = named;
  try {
    return ymd(new Intl.DateTimeFormat("en-US", options).formatToParts(now));
  } catch {
    return ymd(new Intl.DateTimeFormat("en-US", { year: "numeric", month: "2-digit", day: "2-digit" }).formatToParts(now));
  }
}

function ymd(parts) {
  const bag = Object.fromEntries(parts.map((part) => [part.type, part.value]));
  return `${bag.year}-${bag.month}-${bag.day}`;
}

export function formatClock(epochSeconds, zone) {
  const named = String(zone || "").trim() || "UTC";
  const when = new Date(Number(epochSeconds) * 1000);
  let clock = "";
  try {
    clock = when.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit", timeZone: named });
  } catch {
    clock = when.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit", timeZone: "UTC" });
    return `${clock} UTC`;
  }
  return `${clock} ${named}`;
}

export function formatStamp(value, zone) {
  const text = String(value || "").trim();
  if (!text) return "";
  const parsed = Date.parse(text);
  if (Number.isNaN(parsed)) return text;
  const named = String(zone || "").trim() || "UTC";
  try {
    const formatted = new Intl.DateTimeFormat("en-US", {
      timeZone: named,
      month: "short",
      day: "numeric",
      hour: "numeric",
      minute: "2-digit",
    }).format(new Date(parsed));
    return tidy(formatted);
  } catch {
    return text;
  }
}

export function wallInZone(epochSeconds, zone) {
  const when = new Date(Number(epochSeconds) * 1000);
  const named = String(zone || "UTC");
  try {
    const fmt = new Intl.DateTimeFormat("en-US", {
      timeZone: named,
      hourCycle: "h23",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
    });
    const bag = Object.fromEntries(fmt.formatToParts(when).map((part) => [part.type, part.value]));
    return { date: `${bag.year}-${bag.month}-${bag.day}`, start: `${bag.hour}:${bag.minute}` };
  } catch {
    return { date: "", start: "" };
  }
}

const WEEKDAY_NAME = { Mon: 0, Tue: 1, Wed: 2, Thu: 3, Fri: 4, Sat: 5, Sun: 6 };

export function zoneParts(now, tz) {
  const fmt = new Intl.DateTimeFormat("en-US", {
    timeZone: tz || "UTC",
    hourCycle: "h23",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    weekday: "short",
  });
  const bag = {};
  for (const part of fmt.formatToParts(now)) bag[part.type] = part.value;
  let hour = Number(bag.hour);
  if (hour === 24) hour = 0;
  return {
    year: bag.year,
    month: bag.month,
    day: bag.day,
    hour,
    minute: Number(bag.minute),
    weekday: WEEKDAY_NAME[bag.weekday] ?? -1,
  };
}

export function monthLength(year, month) {
  return new Date(Date.UTC(Number(year), Number(month), 0)).getUTCDate();
}

export function clipDay(iso, want) {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(iso || ""));
  if (!match) return "";
  const day = Number(want);
  if (!Number.isInteger(day) || day < 1 || day > 31) return "";
  const picked = Math.min(day, monthLength(match[1], match[2]));
  return `${match[1]}-${match[2]}-${String(picked).padStart(2, "0")}`;
}

function offsetMs(epochMs, zone) {
  const fmt = new Intl.DateTimeFormat("en-US", {
    timeZone: zone,
    hourCycle: "h23",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
  const bag = {};
  for (const part of fmt.formatToParts(new Date(epochMs))) bag[part.type] = part.value;
  let hour = Number(bag.hour);
  if (hour === 24) hour = 0;
  const shown = Date.UTC(Number(bag.year), Number(bag.month) - 1, Number(bag.day), hour, Number(bag.minute), Number(bag.second));
  return shown - epochMs;
}

export function wallEpoch(iso, hhmm, zone) {
  const [year, month, day] = String(iso || "").split("-").map(Number);
  const [hour, minute] = String(hhmm || "00:00").split(":").map(Number);
  if (!year) return 0;
  const named = String(zone || "UTC") || "UTC";
  try {
    // A time that comes twice uses the earlier instant. A time that does not
    // exist keeps the offset from before the jump. clock.py local_epoch does the same.
    const desired = Date.UTC(year, month - 1, day, hour || 0, minute || 0, 0);
    const seen = new Set();
    const consider = (epochMs) => {
      seen.add(offsetMs(epochMs, named));
    };
    consider(desired);
    let guess = desired;
    for (let pass = 0; pass < 2; pass += 1) {
      const off = offsetMs(guess, named);
      seen.add(off);
      guess = desired - off;
    }
    consider(guess);
    for (const delta of [-120, -90, -60, -45, -30, -15, 15, 30, 45, 60, 90, 120]) {
      consider(guess + delta * 60 * 1000);
    }
    const hits = [];
    for (const off of seen) {
      const instant = desired - off;
      if (offsetMs(instant, named) === off) hits.push(instant);
    }
    if (hits.length) return Math.min(...hits) / 1000;
    let smallest = null;
    for (const off of seen) {
      if (smallest === null || off < smallest) smallest = off;
    }
    return (desired - smallest) / 1000;
  } catch {
    return Date.UTC(year, month - 1, day, hour || 0, minute || 0) / 1000;
  }
}

function tidy(text) {
  return String(text || "").replace(/\u202f/g, " ").replace(/\u00a0/g, " ");
}

export function formatListed(iso, hhmm, zone) {
  const day = String(iso || "").slice(0, 10);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) return "";
  const named = String(zone || "UTC").trim() || "UTC";
  const clock = String(hhmm || "");
  const hasTime = /^\d{2}:\d{2}$/.test(clock);
  const epoch = wallEpoch(day, hasTime ? clock : "12:00", named);
  const when = new Date(epoch * 1000);
  const base = { timeZone: named, weekday: "short", month: "short", day: "numeric" };
  if (hasTime) {
    base.hour = use24 ? "2-digit" : "numeric";
    base.minute = "2-digit";
    base.hour12 = !use24;
  }
  try {
    return tidy(new Intl.DateTimeFormat("en-US", { ...base, timeZoneName: "shortGeneric" }).format(when));
  } catch {
    try {
      return tidy(new Intl.DateTimeFormat("en-US", { ...base, timeZoneName: "short" }).format(when));
    } catch {
      return hasTime ? `${day} ${clock}` : day;
    }
  }
}

export function clampLead(days) {
  const number = Number(days);
  if (!Number.isFinite(number)) return PAY_BY_DEFAULT;
  return Math.max(0, Math.min(10, Math.trunc(number)));
}

export function addDays(iso, days) {
  const [year, month, day] = String(iso || "").split("-").map(Number);
  if (!year || !month || !day) return "";
  const date = new Date(Date.UTC(year, month - 1, day + Number(days || 0)));
  const m = String(date.getUTCMonth() + 1).padStart(2, "0");
  const d = String(date.getUTCDate()).padStart(2, "0");
  return `${date.getUTCFullYear()}-${m}-${d}`;
}

export function weekday(iso) {
  const [year, month, day] = String(iso || "").split("-").map(Number);
  if (!year) return -1;
  const utc = new Date(Date.UTC(year, month - 1, day)).getUTCDay();
  return utc === 0 ? 6 : utc - 1;
}

export function payBy(iso, lead) {
  let day = addDays(iso, -clampLead(lead));
  while (day && weekday(day) >= 5) day = addDays(day, -1);
  return day;
}

/** The pay-by line every page uses. A pay-by day already gone, with the due day still ahead, says pay today. */
export function payByWords(today, due, lead, format) {
  const end = String(due || "").slice(0, 10);
  const now = String(today || "").slice(0, 10);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(end)) return "";
  const day = payBy(end, lead);
  if (!day) return "";
  const show = typeof format === "function" ? format : shortDate;
  if (/^\d{4}-\d{2}-\d{2}$/.test(now) && day < now && end >= now) {
    const shown = shortDate(end);
    return shown ? `Pay today, due ${shown}` : "Pay today";
  }
  return `Pay by ${show(day) || shortDate(day) || day}`;
}

export function monthStart(iso) {
  return `${String(iso || "").slice(0, 7)}-01`;
}

export function addMonths(iso, count) {
  const [year, month, day] = String(iso || "").split("-").map(Number);
  if (!year) return "";
  const date = new Date(Date.UTC(year, month - 1 + Number(count || 0), 1));
  const last = new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth() + 1, 0)).getUTCDate();
  const picked = Math.min(day, last);
  const m = String(date.getUTCMonth() + 1).padStart(2, "0");
  const d = String(picked).padStart(2, "0");
  return `${date.getUTCFullYear()}-${m}-${d}`;
}

export function parseClock(value) {
  const text = String(value || "").trim().toLowerCase().replace(/\s+/g, "");
  const spoken = text.match(/^(\d{1,2})(?::(\d{2}))?(am|pm)$/);
  if (spoken) {
    let hour = Number(spoken[1]);
    const minute = Number(spoken[2] || "0");
    if (hour < 1 || hour > 12 || minute > 59) return "";
    if (hour === 12) hour = 0;
    if (spoken[3] === "pm") hour += 12;
    return `${String(hour).padStart(2, "0")}:${String(minute).padStart(2, "0")}`;
  }
  const clock = text.match(/^(\d{1,2}):(\d{2})$/);
  if (!clock) return "";
  const hour = Number(clock[1]);
  const minute = Number(clock[2]);
  if (hour > 23 || minute > 59) return "";
  return `${String(hour).padStart(2, "0")}:${String(minute).padStart(2, "0")}`;
}

function daysBetween(from, to) {
  const [ay, am, ad] = String(from || "").split("-").map(Number);
  const [by, bm, bd] = String(to || "").split("-").map(Number);
  if (!ay || !by) return 0;
  return Math.round((Date.UTC(by, bm - 1, bd) - Date.UTC(ay, am - 1, ad)) / 86400000);
}

function onStep(start, kind, index, step) {
  const count = index * step;
  if (kind === "daily") return addDays(start, count);
  if (kind === "weekly") return addDays(start, 7 * count);
  if (kind === "monthly") return addMonths(start, count);
  return addMonths(start, 12 * count);
}

function firstIndex(start, kind, step, from) {
  if (!from || from <= start) return 0;
  if (kind === "daily") return Math.max(0, Math.floor(daysBetween(start, from) / step) - 1);
  if (kind === "weekly") return Math.max(0, Math.floor(daysBetween(start, from) / (7 * step)) - 1);
  const [ay, am] = String(start).split("-").map(Number);
  const [by, bm] = String(from).split("-").map(Number);
  const months = (by - ay) * 12 + (bm - am);
  const unit = kind === "yearly" ? 12 * step : step;
  return Math.max(0, Math.floor(months / unit) - 1);
}

const WEEKDAY = { MO: 0, TU: 1, WE: 2, TH: 3, FR: 4, SA: 5, SU: 6 };

function repeatCap(until, from, limit) {
  if (from) return 4000;
  if (until) return 20000;
  const asked = Number(limit);
  if (!Number.isFinite(asked) || asked <= 0) return 20;
  return Math.max(1, Math.min(20000, Math.trunc(asked)));
}

function expandWeekdays(start, byday, step, from, until, cap, skip) {
  const want = new Set(byday.map((token) => WEEKDAY[String(token || "").slice(0, 2).toUpperCase()]).filter((day) => day >= 0));
  const out = [];
  let cursor = from && from > start ? from : start;
  let guard = 0;
  while (out.length < cap && guard < 20000) {
    guard += 1;
    if (until && cursor > until) break;
    const weeks = Math.floor(daysBetween(start, cursor) / 7);
    if (weeks >= 0 && weeks % step === 0 && want.has(weekday(cursor)) && !skip.has(cursor)) out.push(cursor);
    cursor = addDays(cursor, 1);
  }
  return out;
}

export function expandRepeat(start, repeat, until, limit = 20, interval = 1, windowFrom = "", options = null) {
  const listed = options && Array.isArray(options.dates) ? options.dates : null;
  if (listed) {
    const from = String(windowFrom || "");
    const skip = new Set((options && options.exdates) || []);
    const cap = from || until ? repeatCap(until, from, limit) : listed.length;
    const out = [];
    for (const raw of listed) {
      const day = String(raw || "").slice(0, 10);
      if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) continue;
      if (until && day > until) continue;
      if (from && day < from) continue;
      if (skip.has(day)) continue;
      out.push(day);
      if (out.length >= cap) break;
    }
    return out;
  }
  const kind = String(repeat || "none");
  if (!start || !["daily", "weekly", "monthly", "yearly"].includes(kind)) return start ? [start] : [];
  const step = Math.max(1, Math.min(99, Number(interval) || 1));
  const from = String(windowFrom || "");
  const cap = repeatCap(until, from, limit);
  const byday = options && Array.isArray(options.byday) ? options.byday : [];
  const skip = new Set((options && options.exdates) || []);
  if (kind === "weekly" && byday.length) return expandWeekdays(start, byday, step, from, until, cap, skip);
  const out = [];
  let index = from ? firstIndex(start, kind, step, from) : 0;
  while (out.length < cap && index < 20000) {
    const cursor = onStep(start, kind, index, step);
    if (!cursor) break;
    if (until && cursor > until) break;
    if ((!from || cursor >= from) && !skip.has(cursor)) out.push(cursor);
    index += 1;
  }
  return out;
}

export function eventDays(event, from, until) {
  if (!event || !event.date) return [];
  const options = {
    byday: event.repeat_byday,
    exdates: event.exdates,
  };
  if (Array.isArray(event.repeat_dates)) options.dates = event.repeat_dates;
  return expandRepeat(
    String(event.date).slice(0, 10),
    event.repeat || "none",
    until || "",
    0,
    event.repeat_interval || 1,
    from || "",
    options,
  );
}

export function nextCivil(today, kind, weekdayWant, monthWant) {
  const start = String(today || "");
  if (!/^\d{4}-\d{2}-\d{2}$/.test(start)) return "";
  const mode = String(kind || "");
  for (let i = 0; i < 40; i += 1) {
    const day = addDays(start, i);
    if (mode === "daily") return day;
    if (mode === "weekly" && weekday(day) === Number(weekdayWant)) return day;
    if (mode === "monthly" && day === clipDay(day, Number(monthWant))) return day;
  }
  return "";
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function shortDate(iso) {
  const [year, month, day] = String(iso || "").split("-").map(Number);
  if (!year || !month || !day) return "";
  return `${MONTHS[month - 1]} ${day}`;
}

export function zoneName(profile) {
  const name = profile && profile.timezone;
  if (name && typeof name === "string") return name;
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
  } catch {
    return "UTC";
  }
}
