/** A fake timer for the desk clock. Date.now stays put while the civil time is checked. */

import { todayInZone, wallInZone } from "../static/js/clock.js";

const RealDate = Date;

function withNow(iso, fn) {
  const frozen = Date.parse(iso);
  class Stopped extends RealDate {
    constructor(...args) {
      if (args.length === 0) super(frozen);
      else super(...args);
    }
    static now() {
      return frozen;
    }
  }
  globalThis.Date = Stopped;
  try {
    return fn();
  } finally {
    globalThis.Date = RealDate;
  }
}

function findEpoch(zone, ymd, hhmm) {
  const [year, month, day] = ymd.split("-").map(Number);
  const [hour, minute] = hhmm.split(":").map(Number);
  const guess = Date.UTC(year, month - 1, day, hour, minute);
  for (let stamp = guess - 36 * 3600 * 1000; stamp <= guess + 36 * 3600 * 1000; stamp += 60 * 1000) {
    const wall = wallInZone(stamp / 1000, zone);
    if (wall.date === ymd && wall.start === hhmm) return stamp / 1000;
  }
  throw new Error(`no ${ymd} ${hhmm} in ${zone}`);
}

function gapHours(zone, start, end) {
  return (findEpoch(zone, end, "09:00") - findEpoch(zone, start, "09:00")) / 3600;
}

function check(name, ok) {
  if (!ok) {
    console.error(name);
    process.exit(1);
  }
}

const spring = withNow("2026-03-09T13:00:00.000Z", () => todayInZone("America/New_York"));
check("spring morning", spring === "2026-03-09");

const pairs = [
  ["America/New_York", "2026-03-07", "2026-03-09", 47],
  ["America/New_York", "2026-10-31", "2026-11-02", 49],
  ["Australia/Lord_Howe", "2026-04-04", "2026-04-06", 48.5],
  ["Australia/Lord_Howe", "2026-10-03", "2026-10-05", 47.5],
  ["Europe/London", "2026-03-28", "2026-03-30", 47],
  ["Europe/London", "2026-10-24", "2026-10-26", 49],
];
for (const [zone, start, end, hours] of pairs) {
  check(`${zone} ${start}`, gapHours(zone, start, end) === hours);
}

const still = ["America/Phoenix", "Asia/Kolkata"];
for (const zone of still) {
  const gap = gapHours(zone, "2026-01-15", "2026-07-15");
  const [ay, am, ad] = [2026, 1, 15];
  const [by, bm, bd] = [2026, 7, 15];
  const days = (Date.UTC(by, bm - 1, bd) - Date.UTC(ay, am - 1, ad)) / 86400000;
  check(`${zone} still`, gap === days * 24);
}

const phoenix = findEpoch("America/Phoenix", "2026-01-15", "09:00");
const kolkata = findEpoch("Asia/Kolkata", "2026-01-15", "09:00");
check("offset", phoenix - kolkata === 12.5 * 3600);

const leap = withNow("2028-02-29T16:00:00.000Z", () => todayInZone("America/Phoenix"));
check("leap", leap === "2028-02-29");
const short = withNow("2026-03-01T06:30:00.000Z", () => todayInZone("America/Phoenix"));
check("short february", short === "2026-02-28");

const yearEnd = findEpoch("America/Phoenix", "2026-12-31", "23:00");
const next = wallInZone(yearEnd + 3600, "America/Phoenix");
check("new year", next.date === "2027-01-01" && next.start === "00:00");
