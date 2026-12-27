import { keep } from "./program.js?v=20261225-13";
import { esc, madeUpLine, userText } from "./format.js?v=20261225-13";
import { practiceOffer } from "./practicepay.js?v=20261225-13";
import { clipDay, formatListed, wallEpoch, wallInZone } from "./dates.js?v=20261225-13";
import { paperReminderItems } from "./paperdates.js?v=20261225-13";
import { addDays, eventDays, expandRepeat, monthStart, parseClock, payBy, payByWords, shortDate, weekday, zoneName } from "./calendar-math.js?v=20261225-13";

const VIEWS = [
  ["day", "Day"],
  ["week", "Week"],
  ["month", "Month"],
  ["agenda", "Agenda"],
];

export const LINK_CAP = 5;
export const LINK_COLOURS = keep(["#5B4BFF", "#2A6FDB", "#2F8F6B", "#C45C26", "#A33B6B", "#B8860B"]);
export const LINK_HELP = "In Google Calendar open Settings for the calendar and copy the Secret address in iCal format. In Outlook use Publish calendar and copy the ICS link.";

export function safeColor(value) {
  const text = String(value || "");
  return /^#[0-9A-Fa-f]{6}$/.test(text) ? text : LINK_COLOURS[0];
}

export function sameEvent(a, b) {
  const key = (event) => {
    const title = String((event && event.title) || "").replace(/\s+/g, " ").trim().toLowerCase();
    const date = String((event && event.date) || "").slice(0, 10);
    const start = event && event.all_day ? "" : String((event && event.start) || "").slice(0, 5);
    return `${title}\n${date}\n${start}`;
  };
  return !!(a && b) && key(a) === key(b);
}

export function importMarks(incoming, saved) {
  const have = saved || [];
  return (incoming || []).map((event) => have.some((row) => sameEvent(event, row)));
}

export function importResult(saved, skipped, failed) {
  const parts = [`Saved ${Number(saved) || 0}.`];
  const left = Number(skipped) || 0;
  if (left) parts.push(`${left} not ticked, so not saved.`);
  const rows = Array.isArray(failed) ? failed : [];
  if (rows.length) {
    const bits = rows.map((row) => `${(row && row.title) || "Untitled"}: ${(row && row.why) || "Couldn't save this event."}`);
    parts.push(`Failed ${rows.length}. ${bits.join(" ")}`);
  }
  return parts.join(" ");
}

export function cleanLink(raw) {
  const source = raw || {};
  const name = String(source.name || "").replace(/\s+/g, " ").trim().slice(0, 40);
  const url = String(source.url || "").trim().slice(0, 2000);
  const color = LINK_COLOURS.includes(source.color) ? source.color : LINK_COLOURS[0];
  if (!name || !url) return null;
  return { name, url, color };
}

export function updatedLabel(at, now) {
  const then = Number(at) || 0;
  const clock = Number(now) || 0;
  if (!then || !clock || clock < then) return "";
  const mins = Math.floor((clock - then) / 60000);
  if (mins < 1) return "Updated just now";
  if (mins === 1) return "Updated 1 min ago";
  return `Updated ${mins} min ago`;
}

function leadOf(s) {
  const raw = s.me && s.me.pay_lead_days;
  const number = Number(raw);
  return Number.isFinite(number) ? Math.max(0, Math.min(10, Math.trunc(number))) : 3;
}

function flags(s) {
  const bag = (s.me && s.me.reminders) || {};
  return {
    payby: bag.payby !== false,
    due: bag.due !== false,
    overdue: bag.overdue !== false,
    event: bag.event !== false,
  };
}

function filters(s) {
  const bag = s.calFilters || {};
  return {
    bills: bag.bills !== false,
    appointments: bag.appointments !== false,
    reminders: bag.reminders !== false,
    member: String(bag.member || ""),
  };
}

function viewOf(s) {
  if (s.easyOn) return "agenda";
  return ["day", "month", "week", "agenda"].includes(s.calView) ? s.calView : "month";
}

function cursorOf(s) {
  return s.calCursor || s.today;
}

function canEdit(s, event) {
  const role = s.me && (s.me.effective_role || s.me.role);
  if (role === "owner" || role === "approver") return true;
  const mine = String((s.me && s.me.wallet) || "").toLowerCase();
  return String((event && event.writer) || "").toLowerCase() === mine;
}

function canSee(s, event) {
  const role = s.me && (s.me.effective_role || s.me.role);
  if (role === "owner") return true;
  if (event && event.shared === false) return false;
  if (role === "approver") return true;
  if (event && (event.shared || event.for === "everyone")) return true;
  return canEdit(s, event);
}

function vendorName(s, id) {
  const vendor = (s.docs.vendors || []).find((row) => row.id === id);
  return (vendor && (vendor.dba || vendor.legal_name)) || "Vendor";
}

function openBill(bill) {
  return bill && !String(bill.status || "").toLowerCase().startsWith("paid");
}

export function collectItems(s) {
  const today = s.today;
  const zone = zoneName((s.docs && s.docs.profile) || {});
  const lead = leadOf(s);
  const on = flags(s);
  const show = filters(s);
  const items = [];
  if (show.bills) {
    for (const bill of s.docs.bills || []) {
      if (!bill.due_date) continue;
      const paid = !openBill(bill);
      const name = vendorName(s, bill.vendor_id);
      if (paid) {
        items.push({
          key: `paid-${bill.id}`, kind: "paid", date: String(bill.paid_date || bill.due_date).slice(0, 10),
          label: `${name} paid`, href: `#/bill/${bill.id}`, tone: "paid", billId: bill.id,
        });
        continue;
      }
      const due = String(bill.due_date).slice(0, 10);
      const pay = payBy(due, lead);
      const late = due < today;
      const words = payByWords(today, due, lead, (iso) => formatListed(iso, "", zone) || iso);
      if (on.payby && words) {
        const when = words.startsWith("Pay today") ? today : pay;
        items.push({
          key: `pay-${bill.id}-${when}`, kind: "payby", date: when,
          label: `${words} · ${name}`, href: `#/bill/${bill.id}`, tone: late ? "overdue" : "soon", billId: bill.id,
        });
      }
      items.push({
        key: `due-${bill.id}`, kind: "due", date: due,
        label: `${late ? "Overdue" : "Due"} ${formatListed(due, "", zone) || due} · ${name}`, href: `#/bill/${bill.id}`,
        tone: late ? "overdue" : (due <= addDays(today, 3) ? "soon" : "bill"), billId: bill.id,
      });
      if (bill.repeats) {
        for (const day of expandRepeat(due, "monthly", addDays(today, 90), 3, 1, addDays(due, 1)).slice(0, 3)) {
          items.push({
            key: `expect-${bill.id}-${day}`, kind: "expected", date: day,
            label: `Expected ${formatListed(day, "", zone) || day} · ${name}`, href: `#/bill/${bill.id}`, tone: "paid", billId: bill.id,
          });
        }
      }
    }
  }
  for (const event of s.docs.events || []) {
    if (!canSee(s, event) || !event.date) continue;
    if (show.member && !mentions(event, show.member)) continue;
    const type = event.type === "reminder" || event.type === "task" ? event.type : "appointment";
    if (type === "appointment" && !show.appointments) continue;
    if (type !== "appointment" && !show.reminders) continue;
    const from = addDays(today, -7);
    const horizon = addDays(today, 90);
    const until = event.repeat_until && event.repeat_until < horizon ? event.repeat_until : horizon;
    const days = eventDays(event, from, until);
    for (const day of days) {
      if (day < from || day > horizon) continue;
      const when = listedWhen(day, event, zone);
      const note = event.repeat_note ? ` · ${event.repeat_note}` : "";
      items.push({
        key: `${event.id}-${day}`, kind: type, date: day, time: event.start || "",
        label: `${labelFor(type)} · ${event.title || "Untitled"} · ${when}${note}`,
        href: `#/calendar/${event.id}`, id: event.id, tone: "event", who: event.for || event.with || "",
        sync_note: String(event.sync_note || ""),
      });
    }
  }
  if (show.appointments) {
    const feeds = s.calFeeds || {};
    for (const link of (s.docs.calendar_links || []).slice(0, LINK_CAP)) {
      const feed = feeds[link.id];
      if (!feed || !Array.isArray(feed.events)) continue;
      for (const event of feed.events) {
        if (!event || !event.date) continue;
        const from = addDays(today, -7);
        const horizon = addDays(today, 90);
        const until = event.repeat_until && event.repeat_until < horizon ? event.repeat_until : horizon;
        const days = eventDays(event, from, until);
        for (const day of days) {
          if (day < from || day > horizon) continue;
          const when = listedWhen(day, event, zone);
          const note = event.repeat_note ? ` · ${event.repeat_note}` : "";
          items.push({
            key: `link-${link.id}-${day}-${event.title || ""}`,
            kind: "link",
            date: day,
            time: event.start || "",
            label: `${event.title || "Untitled"} · ${when}${note}`,
            href: "",
            tone: "link",
            from: link.name || "",
            color: safeColor(link.color),
          });
        }
      }
    }
  }
  pushDesk(s, items, today);
  return items.sort((a, b) => String(a.date).localeCompare(String(b.date)) || String(a.label).localeCompare(String(b.label)));
}

function listedWhen(day, event, zone) {
  if (!event || event.all_day || !event.start) return `All day · ${formatListed(day, "", zone) || day}`;
  const clock = parseClock(event.start);
  const shown = formatListed(day, clock, zone) || event.start;
  return clock && shown ? `${clock} · ${shown}` : (shown || event.start);
}

function pushDesk(s, items, today) {
  const zone = zoneName((s.docs && s.docs.profile) || {});
  if (s.me && s.me.briefing_on) {
    const every = s.me.briefing_days === "every";
    const morning = parseClock(s.me.briefing_time) || "08:00";
    for (let i = 0; i < 30; i += 1) {
      const day = addDays(today, i);
      if (!every && weekday(day) >= 5) continue;
      items.push({
        key: `briefing-${day}`, kind: "briefing", date: day,
        label: `This morning · ${formatListed(day, morning, zone)}`, href: "#/briefing", tone: "event",
      });
    }
  }
  const rules = s.autoRules || [];
  const lead = Number(rules[0] && rules[0].lead_days);
  if (rules.length && filters(s).bills) {
    for (const bill of s.docs.bills || []) {
      if (!openBill(bill) || !bill.due_date) continue;
      const day = payBy(String(bill.due_date).slice(0, 10), Number.isFinite(lead) ? lead : 1);
      items.push({
        key: `ready-${bill.id}`, kind: "ready", date: day,
        label: `Ready · ${formatListed(day, "08:00", zone)} · ${vendorName(s, bill.vendor_id)}`, href: `#/bill/${bill.id}`, tone: "soon", billId: bill.id,
      });
    }
  }
  for (const row of s.reportSchedules || []) {
    if (!row || !row.kind || row.kind === "off") continue;
    if (!["daily", "weekly", "monthly"].includes(row.kind)) continue;
    for (let i = 0; i < 30; i += 1) {
      const day = addDays(today, i);
      if (row.kind === "weekly" && weekday(day) !== Number(row.weekday)) continue;
      if (row.kind === "monthly" && day !== clipDay(day, Number(row.month_day))) continue;
      const reportClock = parseClock(row.hhmm) || "09:00";
      items.push({
        key: `report-${row.id}-${day}`, kind: "report", date: day,
        label: `Report · ${formatListed(day, reportClock, zone)}`, href: "#/reports", tone: "event",
      });
    }
  }
}

function mentions(event, member) {
  const blob = `${event.for || ""} ${event.with || ""} ${event.title || ""}`.toLowerCase();
  return blob.includes(String(member).toLowerCase());
}

function labelFor(type) {
  if (type === "reminder") return "Reminder";
  if (type === "task") return "Task";
  return "Appointment";
}

function inSpan(item, start, end) {
  return item.date >= start && item.date <= end;
}

function monthCells(cursor) {
  const first = monthStart(cursor);
  const lead = weekday(first);
  const start = addDays(first, -lead);
  const cells = [];
  for (let i = 0; i < 42; i += 1) cells.push(addDays(start, i));
  return cells;
}

function weekStart(iso) {
  return addDays(iso, -Math.max(0, weekday(iso)));
}

function monthTitle(iso) {
  const [year, month] = String(iso || "").split("-").map(Number);
  if (!year || !month) return "";
  const when = new Date(Date.UTC(year, month - 1, 1));
  try {
    return new Intl.DateTimeFormat("en-US", { month: "long", year: "numeric", timeZone: "UTC" }).format(when);
  } catch {
    return `${year}-${String(month).padStart(2, "0")}`;
  }
}

function itemTitle(item) {
  const label = String((item && (item.label || item.title)) || "").trim();
  return label || "Untitled";
}

function dayTitles(items) {
  if (!items.length) return "";
  const shown = items.slice(0, 3);
  const extra = items.length - shown.length;
  const lines = shown.map((item) => `<span class="cal-title">${userText(itemTitle(item))}</span>`).join("");
  const more = extra > 0 ? `<span class="cal-more">+${extra} more</span>` : "";
  return `<span class="cal-titles">${lines}${more}</span>`;
}

function colourClass(value) {
  const color = safeColor(value).toUpperCase();
  const index = LINK_COLOURS.findIndex((item) => item.toUpperCase() === color);
  return `cal-tone-${index < 0 ? 0 : index}`;
}

function list(s, items) {
  if (!items.length) return `<p class="fine">Nothing on this day.</p>`;
  const seen = new Set();
  return `<ul class="cal-list">${items.map((item) => {
    if (item.kind === "link") {
      return `<li class="cal-link ${colourClass(item.color)}"><span>${userText(item.label)}</span> <span class="cal-from">From ${esc(item.from || "")}</span></li>`;
    }
    const note = item.sync_note ? `<p class="fine">${esc(item.sync_note)}</p>` : "";
    const bill = item.billId && ((s.docs && s.docs.bills) || []).find((row) => row && row.id === item.billId);
    const payKind = item.kind === "payby" || item.kind === "ready" || item.kind === "due";
    const practice = payKind && bill && !seen.has(bill.id) ? practiceOffer(s, bill) : "";
    if (practice) seen.add(bill.id);
    if (practice) return `<li class="cal-${esc(item.tone)}"><span>${userText(item.label)}</span>${practice}${note}</li>`;
    return `<li class="cal-${esc(item.tone)}"><a href="${esc(item.href)}">${userText(item.label)}</a>${note}</li>`;
  }).join("")}</ul>`;
}

function linkForm() {
  const names = ["Purple", "Blue", "Green", "Orange", "Rose", "Gold"];
  const options = LINK_COLOURS.map((color, index) => `<option value="${color}">${names[index]}</option>`).join("");
  return `<form class="cal-card stack" aria-label="Company calendar link">
    <h3>Add a company calendar link</h3>
    <p class="fine">${esc(LINK_HELP)}</p>
    <label>Name<input name="name" required maxlength="40" autocomplete="off"></label>
    <label>Colour<select name="color">${options}</select></label>
    <label>Calendar link<input name="url" required maxlength="2000" autocomplete="off" spellcheck="false"></label>
    <div class="row">
      <button type="submit" class="btn" data-action="cal-link-save">Save link</button>
      <button type="button" class="btn ghost" data-action="cal-link-cancel">Close</button>
    </div>
  </form>`;
}

const DESKTOP_LIMIT = "A desktop calendar stays on an .ics file or the shared link. Outlook and Google stay off until this company connects them.";

function syncPanel(s) {
  const limit = `<p class="fine" id="cal-desktop-limit">${esc(DESKTOP_LIMIT)}</p>`;
  const owner = s.me && (s.me.effective_role || s.me.role) === "owner";
  if (!owner) return limit;
  const sync = s.me.sync || {};
  const lists = s.calLists || {};
  const one = (provider, label) => {
    const on = sync[provider] === true;
    const connected = sync[`${provider}_connected`] === true;
    const picks = Array.isArray(sync[`picked_${provider}`]) ? sync[`picked_${provider}`] : [];
    const rows = Array.isArray(lists[provider]) ? lists[provider] : [];
    const choices = rows.map((row) => {
      const id = String((row && row.id) || "");
      const checked = picks.includes(id) ? " checked" : "";
      return `<label class="check"><input type="checkbox" data-action="cal-sync-pick" data-provider="${provider}" data-id="${esc(id)}"${checked}>${esc((row && row.name) || id)}</label>`;
    }).join("");
    const choose = on ? `<button type="button" class="btn ghost" data-action="cal-sync-list" data-provider="${provider}">Choose ${esc(label)} calendars</button>` : "";
    const drop = connected ? `<button type="button" class="btn ghost" data-action="cal-sync-revoke" data-provider="${provider}">Disconnect ${esc(label)}</button>` : "";
    return `<label class="check"><input type="checkbox" data-action="cal-sync" data-provider="${provider}"${on ? " checked" : ""}>${esc(label)}</label>${choose}${drop}${choices}`;
  };
  return `${limit}<div class="cal-sync">${one("outlook", "Outlook")}${one("google", "Google")}</div>`;
}

function linkPanel(s) {
  const links = (s.docs.calendar_links || []).slice(0, LINK_CAP);
  const feeds = s.calFeeds || {};
  const owner = s.me && (s.me.effective_role || s.me.role) === "owner";
  const now = s.now || Date.now();
  const rows = links.map((link) => {
    const feed = feeds[link.id] || {};
    const when = updatedLabel(feed.at, now);
    const err = feed.error ? `<p class="fine">${esc(feed.error)}</p>` : "";
    const remove = owner ? `<button type="button" class="btn ghost" data-action="cal-link-remove" data-id="${esc(link.id)}">Remove link</button>` : "";
    return `<div class="cal-link-row"><span class="cal-swatch ${colourClass(link.color)}"></span><span>${esc(link.name || "")}</span>${when ? ` <span class="fine">${esc(when)}</span>` : ""}${remove}${err}</div>`;
  }).join("");
  const add = owner && links.length < LINK_CAP && !s.calLinkOpen
    ? `<button type="button" class="btn ghost" data-action="cal-link-add">Add a company calendar link</button>`
    : "";
  const refresh = links.length ? `<button type="button" class="btn ghost" data-action="cal-link-refresh">Refresh</button>` : "";
  const form = owner && s.calLinkOpen ? linkForm() : "";
  if (!add && !refresh && !rows && !form) return "";
  return `<div class="cal-links">${add}${refresh}${rows}${form}</div>`;
}

function personNames(s) {
  const names = [];
  const add = (value) => {
    const name = String(value || "").replace(/\s+/g, " ").trim();
    if (name && !names.includes(name)) names.push(name);
  };
  for (const row of (s.docs && s.docs.contacts) || []) add(row.name);
  for (const person of s.team || []) add(person.name);
  return names;
}

function editor(s) {
  const draft = s.calDraft;
  if (!draft) return "";
  const people = personNames(s);
  if (draft.for && !people.includes(draft.for)) people.unshift(draft.for);
  const options = people.map((name) => `<option${draft.for === name ? " selected" : ""}>${esc(name)}</option>`).join("");
  const overlap = s.calOverlap ? `<p class="fine">${esc(s.calOverlap)}</p>` : "";
  const editingImport = Number.isInteger(s.calImportEdit);
  const importNote = editingImport
    ? `<p class="fine">This edit stays in the list. Nothing is saved until you tap Save on the list.</p>`
    : "";
  return `<form class="cal-card stack" aria-label="Event">
    <h3>${draft.id ? "Edit" : "Add"}</h3>
    ${draft.sync_note ? `<p class="fine">${esc(draft.sync_note)}</p>` : ""}
    ${draft.repeat_note ? `<p class="fine">${esc(draft.repeat_note)}</p>` : ""}
    ${importNote}
    ${overlap}
    <label>Type<select name="type">
      <option value="appointment"${draft.type !== "reminder" && draft.type !== "task" ? " selected" : ""}>Appointment</option>
      <option value="reminder"${draft.type === "reminder" ? " selected" : ""}>Reminder</option>
      <option value="task"${draft.type === "task" ? " selected" : ""}>Task</option>
    </select></label>
    <label>Title<input name="title" required value="${esc(draft.title || "")}" maxlength="80"></label>
    <label>When<input name="when_phrase" value="${esc(draft.when_phrase || "")}" maxlength="80" autocomplete="off"></label>
    <button type="button" class="btn ghost" data-action="cal-when">Show the date</button>
    ${draft.shown ? `<p class="fine">${esc(draft.shown)}</p>` : ""}
    ${draft.other && draft.other.date ? `<button type="button" class="btn ghost" data-action="cal-when-other">Use the other date: ${esc(draft.other.label || draft.other.date)}</button>` : ""}
    ${editingImport ? "" : `<p class="fine">Nothing is saved until the date is in the picker and you tap Save.</p>`}
    <label>Date<input name="date" type="date" required value="${esc(draft.date || s.today)}"></label>
    <label class="check"><input type="checkbox" name="all_day"${draft.all_day ? " checked" : ""}>All day</label>
    <label>Start<input name="start" type="time" value="${esc(parseClock(draft.start) || "")}"></label>
    <label>End<input name="end" type="time" value="${esc(parseClock(draft.end) || "")}"></label>
    <label>Where<input name="where" value="${esc(draft.where || "")}" maxlength="120"></label>
    <label>For<select name="for"><option value="">Anyone</option>${options}</select></label>
    <label>With<input name="with" value="${esc(draft.with || "")}" maxlength="80"></label>
    <label>Notes<textarea name="notes" maxlength="400">${esc(draft.notes || "")}</textarea></label>
    <label>Repeat<select name="repeat">
      ${repeatChoices(draft).map(([kind, label]) => `<option value="${kind}"${repeatSelected(draft, kind) ? " selected" : ""}>${label}</option>`).join("")}
    </select></label>
    <label>Repeat until<input name="repeat_until" type="date" value="${esc(draft.repeat_until || "")}"></label>
    <label>Remind me<select name="remind">
      ${[["none", "None"], ["at", "At the time"], ["15m", "15 min before"], ["1h", "1 hour before"], ["1d", "1 day before"], ["custom", "Custom time"]].map(([value, label]) => `<option value="${value}"${(draft.remind || "1h") === value ? " selected" : ""}>${label}</option>`).join("")}
    </select></label>
    <label>Custom time<input name="remind_at" type="time" value="${esc(parseClock(draft.remind_at) || "")}"></label>
    <label class="check"><input type="checkbox" name="shared"${draft.shared !== false ? " checked" : ""}>Share this event with the team</label>
    <p class="fine">Checked, the team can see this event. Unchecked, only the Owner can see it. Notes stay with the Owner either way.</p>
    <div class="row">
      <button type="submit" class="btn" data-action="cal-save" data-record-id="${esc(draft.id || "")}">${editingImport ? "Keep this edit" : "Save"}</button>
      <button type="button" class="btn ghost" data-action="cal-close">Close</button>
      ${draft.id ? `<button type="button" class="btn ghost" data-action="cal-snooze" data-id="${esc(draft.id)}">Snooze 1 hour</button>` : ""}
      ${draft.id ? `<button type="button" class="btn ghost" data-action="cal-snooze-day" data-id="${esc(draft.id)}">Tomorrow</button>` : ""}
      ${draft.id ? `<button type="button" class="btn ghost" data-action="cal-done" data-id="${esc(draft.id)}">Done</button>` : ""}
      ${draft.id ? `<button type="button" class="btn ghost" data-action="cal-ics" data-id="${esc(draft.id)}">Download .ics</button>` : ""}
      ${draft.id ? `<button type="button" class="btn ghost" data-action="cal-delete" data-id="${esc(draft.id)}">Delete</button>` : ""}
    </div>
  </form>`;
}

export function calendarPage(s) {
  const view = viewOf(s);
  const cursor = cursorOf(s);
  const items = collectItems(s);
  const zone = zoneName(s.docs && s.docs.profile);
  const show = filters(s);
  const selected = s.calDay || s.today;
  const buttons = s.easyOn ? "" : VIEWS.map(([id, label]) => `<button type="button" class="btn ghost${view === id ? " on" : ""}" data-action="cal-view" data-view="${id}" aria-pressed="${view === id}">${label}</button>`).join("");
  const memberOptions = ["", ...personNames(s)].map((name) => `<option value="${esc(name)}"${show.member === name ? " selected" : ""}>${esc(name || "Everyone")}</option>`).join("");
  let body = "";
  if (view === "month") {
    const cells = monthCells(cursor);
    body = `<h3 class="cal-month">${esc(monthTitle(cursor))}</h3><div class="cal-grid" role="grid" aria-label="Month">${cells.map((day) => {
      const mine = items.filter((item) => item.date === day);
      const outside = day.slice(0, 7) !== cursor.slice(0, 7) ? " outside" : "";
      const today = day === s.today ? " today" : "";
      const names = mine.slice(0, 3).map(itemTitle).join(", ");
      const extra = mine.length > 3 ? `, +${mine.length - 3} more` : "";
      const described = names ? `${day}: ${names}${extra}` : day;
      return `<button type="button" class="cal-cell${outside}${today}" data-action="cal-day" data-date="${esc(day)}" aria-label="${esc(described)}">${Number(day.slice(8))}${dayTitles(mine)}</button>`;
    }).join("")}</div><div class="cal-daylist">${list(s, items.filter((item) => item.date === selected))}</div>`;
  } else if (view === "week") {
    const start = weekStart(cursor);
    const days = Array.from({ length: 7 }, (_, i) => addDays(start, i));
    body = `<div class="cal-week">${days.map((day) => `<section><h3>${esc(shortDate(day))}</h3>${list(s, items.filter((item) => item.date === day))}</section>`).join("")}</div>`;
  } else if (view === "day") {
    body = `<div class="cal-dayview"><h3>${esc(shortDate(selected))}</h3>${list(s, items.filter((item) => item.date === selected))}</div>`;
  } else {
    const start = cursor || s.today;
    const end = addDays(start, 30);
    body = `<div class="cal-agenda${s.easyOn ? " cal-easy" : ""}">${list(s, items.filter((item) => inSpan(item, start, end)))}</div>`;
  }
  if (s.calDraft) body = "";
  return `<section class="cal-page" aria-label="Calendar">
    <div class="cal-bar">
      <h2>Calendar</h2>
      <p class="fine">Times use ${esc(zone)}</p>
      ${syncPanel(s)}
      <button type="button" class="btn ghost" data-action="cal-today">Today</button>
      <button type="button" class="btn ghost" data-action="cal-move" data-dir="-1" aria-label="Back">Back</button>
      <button type="button" class="btn ghost" data-action="cal-move" data-dir="1" aria-label="Next">Next</button>
      ${buttons}
      <button type="button" class="btn" data-action="cal-add">Add</button>
      <button type="button" class="btn ghost" data-action="cal-ics-range">Download .ics</button>
      ${madeUpLine(s)}<label class="btn ghost">Import .ics<input class="cal-file" type="file" accept=".ics,text/calendar" data-action="cal-ics-file"></label>
    </div>
    <div class="cal-filters">
      <label class="check"><input type="checkbox" data-action="cal-filter" data-key="bills"${show.bills ? " checked" : ""}>Bills</label>
      <label class="check"><input type="checkbox" data-action="cal-filter" data-key="appointments"${show.appointments ? " checked" : ""}>Appointments</label>
      <label class="check"><input type="checkbox" data-action="cal-filter" data-key="reminders"${show.reminders ? " checked" : ""}>Reminders</label>
      <label>Team member<select data-action="cal-member">${memberOptions}</select></label>
    </div>
    ${linkPanel(s)}
    ${importList(s)}
    <div class="cal-body">${body}</div>
    ${editor(s)}
  </section>`;
}

function importList(s) {
  const rows = Array.isArray(s.calImport) ? s.calImport : [];
  if (!rows.length || Number.isInteger(s.calImportEdit)) return "";
  const ticks = Array.isArray(s.calImportOn) ? s.calImportOn : rows.map(() => true);
  const doubles = Array.isArray(s.calImportSame) ? s.calImportSame : [];
  const sameCount = doubles.filter(Boolean).length;
  const ask = sameCount
    ? `<p class="fine">${sameCount} already on the calendar. ${sameCount === 1 ? "It is" : "They are"} not ticked. Tick ${sameCount === 1 ? "it" : "them"} to add ${sameCount === 1 ? "it" : "them"} again.</p>`
    : "";
  const items = rows.map((event, index) => {
    const on = !!ticks[index];
    const when = [event && event.date, event && event.all_day ? "All day" : (event && event.start) || ""].filter(Boolean).join(" ");
    const same = doubles[index] ? `<span class="fine">Already on the calendar.</span>` : "";
    return `<li class="cal-import-row"><label class="check"><input type="checkbox" data-action="cal-import-tick" data-at="${index}"${on ? " checked" : ""}> ${esc((event && event.title) || "Untitled")}</label><span class="fine">${esc(when)}</span>${same}<button type="button" class="btn ghost" data-action="cal-import-edit" data-at="${index}">Edit</button></li>`;
  }).join("");
  return `<form class="cal-card stack" aria-label="Import">
    <h3>Import</h3>
    <p class="fine">${rows.length} events. All ticked ones are saved together.</p>
    ${ask}
    <p class="fine" data-import-note></p>
    <ul class="cal-import-list">${items}</ul>
    <div class="row">
      <button type="button" class="btn" data-action="cal-import-save">Save</button>
      <button type="button" class="btn ghost" data-action="cal-import-close">Close</button>
    </div>
  </form>`;
}

function repeatChoices(draft) {
  const kinds = [["none", "none"], ["daily", "daily"], ["weekly", "weekly"], ["monthly", "monthly"], ["yearly", "yearly"]];
  if (draft && draft.rrule) kinds.splice(1, 0, ["file", "From the file"]);
  return kinds;
}

function repeatSelected(draft, kind) {
  if (draft && draft.rrule) return kind === "file";
  return (draft && draft.repeat) === kind;
}

export function eventFromForm(data, prev) {
  const { when_phrase, other, shown, ...rest } = prev || {};
  const picked = String(data.get("repeat") || "none");
  const file = picked === "file" && !!(prev && prev.rrule);
  const next = {
    ...rest,
    id: (prev && prev.id) || "",
    type: String(data.get("type") || "appointment"),
    title: String(data.get("title") || "").trim().slice(0, 80),
    date: String(data.get("date") || "").slice(0, 10),
    all_day: data.get("all_day") === "on",
    start: parseClock(data.get("start")) || String(data.get("start") || "").slice(0, 5),
    end: parseClock(data.get("end")) || String(data.get("end") || "").slice(0, 5),
    where: String(data.get("where") || "").slice(0, 120),
    for: String(data.get("for") || "").slice(0, 80),
    with: String(data.get("with") || "").slice(0, 80),
    notes: String(data.get("notes") || "").slice(0, 400),
    repeat: file ? "file" : picked,
    repeat_until: String(data.get("repeat_until") || "").slice(0, 10),
    remind: String(data.get("remind") || "1h"),
    remind_at: parseClock(data.get("remind_at")) || String(data.get("remind_at") || "").slice(0, 5),
    shared: data.get("shared") === "on",
  };
  if (!file) {
    delete next.rrule;
    delete next.repeat_dates;
    delete next.repeat_note;
  }
  return next;
}

export function readEventForm(form, prev) {
  return eventFromForm(new FormData(form), prev);
}

function occurrenceDays(event) {
  const start = String(event.date || "").slice(0, 10);
  if (!start) return [];
  return eventDays(event, start, event.repeat_until || "");
}

function clockMinutes(value) {
  const clock = parseClock(value);
  if (!clock) return null;
  const [hour, minute] = clock.split(":").map(Number);
  return hour * 60 + minute;
}

export function overlapNote(events, draft) {
  if (!draft || draft.all_day || !draft.start || !draft.date) return "";
  const start = clockMinutes(draft.start);
  if (start === null) return "";
  const end = draft.end ? clockMinutes(draft.end) : start + 30;
  if (end === null) return "";
  const who = String(draft.for || "").toLowerCase();
  const draftDays = occurrenceDays(draft);
  for (const event of events || []) {
    if (!event || event.id === draft.id || event.all_day || !event.start) continue;
    if (who && String(event.for || "").toLowerCase() !== who) continue;
    const otherStart = clockMinutes(event.start);
    if (otherStart === null) continue;
    const otherEnd = event.end ? clockMinutes(event.end) : otherStart + 30;
    if (otherEnd === null || !(start < otherEnd && otherStart < end)) continue;
    const days = occurrenceDays(event);
    if (draftDays.some((day) => days.includes(day))) {
      return `This overlaps ${event.start} ${event.title || "an appointment"}`;
    }
  }
  return "";
}

function icsStamp(day, time) {
  const digits = String(day || "").replace(/-/g, "");
  if (!time) return digits;
  return `${digits}T${String(time).replace(":", "")}00`;
}

function icsEscape(value) {
  return String(value || "")
    .replace(/\\/g, "\\\\")
    .replace(/\r\n|\n|\r/g, "\\n")
    .replace(/;/g, "\\;")
    .replace(/,/g, "\\,");
}

function icsNow() {
  return new Date().toISOString().replace(/[-:]/g, "").replace(/\.\d{3}Z$/, "Z");
}

export function ruleFile(events, zone) {
  const tz = String(zone || "UTC").replace(/[^A-Za-z0-9_+\-/]/g, "") || "UTC";
  const lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Agent Betty//Calendar//EN"];
  let count = 0;
  for (const event of events || []) {
    if (!event || !event.rrule) continue;
    const day = String(event.date || "").slice(0, 10);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) continue;
    const stamp = day.replace(/-/g, "");
    lines.push("BEGIN:VEVENT");
    lines.push(`UID:saved-${count}@agentbetty`);
    count += 1;
    lines.push("SUMMARY:Shift");
    const clock = String(event.start || "");
    if (event.all_day || !/^\d{2}:\d{2}$/.test(clock)) {
      lines.push(`DTSTART;VALUE=DATE:${stamp}`);
    } else {
      lines.push(`DTSTART;TZID=${tz}:${stamp}T${clock.replace(":", "")}00`);
    }
    for (const raw of String(event.rrule).split("\n")) {
      const text = raw.trim();
      if (!text) continue;
      lines.push(text.toUpperCase().startsWith("RRULE:") ? text : `RRULE:${text}`);
    }
    for (const item of event.exdates || []) {
      const ex = String(item || "").slice(0, 10);
      if (/^\d{4}-\d{2}-\d{2}$/.test(ex)) lines.push(`EXDATE;VALUE=DATE:${ex.replace(/-/g, "")}`);
    }
    lines.push("END:VEVENT");
  }
  lines.push("END:VCALENDAR");
  return lines.join("\r\n");
}

function rruleOf(event) {
  const raw = String((event && event.rrule) || "").trim();
  if (raw) return raw.split("\n")[0];
  const freq = { daily: "DAILY", weekly: "WEEKLY", monthly: "MONTHLY", yearly: "YEARLY" }[String(event.repeat || "")];
  if (!freq) return "";
  const parts = [`FREQ=${freq}`];
  const interval = Number(event.repeat_interval) || 1;
  if (interval > 1) parts.push(`INTERVAL=${interval}`);
  if (Array.isArray(event.repeat_byday) && event.repeat_byday.length) parts.push(`BYDAY=${event.repeat_byday.join(",")}`);
  if (event.repeat_until) parts.push(`UNTIL=${String(event.repeat_until).replace(/-/g, "")}`);
  return parts.join(";");
}

export function icsText(events, zone) {
  const tz = String(zone || "UTC");
  const lines = [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//Agent Betty//Calendar//EN",
    "CALSCALE:GREGORIAN",
    "BEGIN:VTIMEZONE",
    `TZID:${tz}`,
    "END:VTIMEZONE",
  ];
  for (const event of events || []) {
    lines.push("BEGIN:VEVENT");
    lines.push(`UID:${icsEscape(String(event.id || "event"))}@agentbetty`);
    lines.push(`DTSTAMP:${icsNow()}`);
    lines.push(`SUMMARY:${icsEscape(event.title || "Appointment")}`);
    if (event.all_day || !event.start) {
      lines.push(`DTSTART;VALUE=DATE:${icsStamp(event.date, "")}`);
    } else {
      lines.push(`DTSTART;TZID=${tz}:${icsStamp(event.date, event.start)}`);
      if (event.end) lines.push(`DTEND;TZID=${tz}:${icsStamp(event.date, event.end)}`);
    }
    const rule = rruleOf(event);
    if (rule) lines.push(`RRULE:${rule}`);
    if (event.where) lines.push(`LOCATION:${icsEscape(event.where)}`);
    if (event.notes) lines.push(`DESCRIPTION:${icsEscape(event.notes)}`);
    lines.push("END:VEVENT");
  }
  lines.push("END:VCALENDAR");
  return lines.join("\r\n");
}

export function reminderPlan(s, nowSeconds) {
  const now = Number(nowSeconds) || Date.now() / 1000;
  const horizon = now + 60 * 86400;
  const year = now + 365 * 86400;
  const lead = leadOf(s);
  const on = flags(s);
  const zone = zoneName(s.docs && s.docs.profile);
  const items = [];
  const push = (epoch, kind) => {
    if (epoch > now && epoch < horizon && epoch < year) items.push({ epoch: Math.round(epoch), kind });
  };
  if (on.payby || on.due || on.overdue) {
    for (const bill of s.docs.bills || []) {
      if (!openBill(bill) || !bill.due_date) continue;
      const due = String(bill.due_date).slice(0, 10);
      if (on.payby) push(wallEpoch(payBy(due, lead), "09:00", zone), "bill_payby");
      if (on.due) push(wallEpoch(due, "09:00", zone), "bill_due");
      if (on.overdue) push(wallEpoch(addDays(due, 1), "09:00", zone), "bill_overdue");
    }
  }
  if (on.event) {
    for (const event of s.docs.events || []) {
      if (!canSee(s, event) || event.remind === "none" || !event.date) continue;
      if (event.snooze_epoch) {
        push(Number(event.snooze_epoch), "event");
        continue;
      }
      const today = wallInZone(now, zone).date;
      const horizonDay = today ? addDays(today, 60) : "";
      const until = event.repeat_until && horizonDay && event.repeat_until < horizonDay ? event.repeat_until : horizonDay;
      for (const day of eventDays(event, today, until)) {
        if (event.remind === "custom" && event.remind_at) {
          push(wallEpoch(day, event.remind_at, zone), "event");
          continue;
        }
        const base = event.all_day || !event.start ? wallEpoch(day, "09:00", zone) : wallEpoch(day, event.start, zone);
        push(base - offsetSeconds(event.remind), "event");
      }
    }
  }
  const zoneNow = zone;
  for (const item of paperReminderItems(s.paperEntries, now, (day) => wallEpoch(day, "09:00", zoneNow))) {
    items.push(item);
  }
  return items.slice(0, 500);
}

function offsetSeconds(remind) {
  if (remind === "15m") return 15 * 60;
  if (remind === "1h") return 3600;
  if (remind === "1d") return 86400;
  return 0;
}

function unfoldIcs(text) {
  return String(text || "").replace(/\r\n[ \t]/g, "").replace(/\n[ \t]/g, "");
}

function icsUnescape(value) {
  return String(value || "")
    .replace(/\\n/gi, "\n")
    .replace(/\\,/g, ",")
    .replace(/\\;/g, ";")
    .replace(/\\\\/g, "\\");
}

function icsParams(rawKey) {
  const parts = String(rawKey || "").split(";").slice(1);
  const bag = {};
  for (const part of parts) {
    const [name, ...rest] = part.split("=");
    bag[String(name || "").toUpperCase()] = rest.join("=");
  }
  return bag;
}

function icsDigits(value) {
  return String(value || "").replace(/[^0-9]/g, "");
}

function icsDate(digits) {
  if (digits.length < 8) return "";
  return `${digits.slice(0, 4)}-${digits.slice(4, 6)}-${digits.slice(6, 8)}`;
}

function icsClock(digits) {
  if (digits.length < 12) return "";
  return `${digits.slice(8, 10)}:${digits.slice(10, 12)}`;
}

const WINDOWS_ZONES = {
  "w. europe standard time": "Europe/Berlin",
  "romance standard time": "Europe/Paris",
  "central europe standard time": "Europe/Warsaw",
  "gmt standard time": "Europe/London",
  "eastern standard time": "America/New_York",
  "central standard time": "America/Chicago",
  "mountain standard time": "America/Denver",
  "pacific standard time": "America/Los_Angeles",
  "alaskan standard time": "America/Anchorage",
  "aleutian standard time": "America/Adak",
  "new zealand standard time": "Pacific/Auckland",
  "utc": "UTC",
};

function cleanToken(value) {
  return String(value || "").trim().replace(/^"|"$/g, "");
}

function ianaZone(name) {
  const text = cleanToken(name);
  if (!text) return "";
  try {
    Intl.DateTimeFormat("en-US", { timeZone: text }).format();
    return text;
  } catch {
    return "";
  }
}

function zoneForTzid(tzid, fileZone) {
  const named = cleanToken(tzid);
  const known = ianaZone(named);
  if (known) return { zone: known, dropped: "" };
  const mapped = WINDOWS_ZONES[named.toLowerCase()];
  if (mapped) return { zone: mapped, dropped: "" };
  if (named) return { zone: fileZone || "UTC", dropped: named };
  return { zone: fileZone || "UTC", dropped: "" };
}

function shiftWall(date, clock, fromZone, toZone) {
  const epoch = wallEpoch(date, clock || "00:00", fromZone || "UTC");
  return wallInZone(epoch, toZone || fromZone || "UTC");
}

function applyRule(row, rule, zone) {
  const bits = {};
  for (const part of String(rule || "").split(";")) {
    const [name, ...rest] = part.split("=");
    bits[String(name || "").toUpperCase()] = rest.join("=");
  }
  const freq = String(bits.FREQ || "").toUpperCase();
  const kind = { DAILY: "daily", WEEKLY: "weekly", MONTHLY: "monthly", YEARLY: "yearly" }[freq];
  if (!kind) return;
  const interval = Math.max(1, Math.min(99, Number(bits.INTERVAL) || 1));
  row.repeat = kind;
  row.repeat_interval = interval;
  if (bits.BYDAY) {
    row.repeat_byday = String(bits.BYDAY).split(",").map((token) => token.trim().toUpperCase()).filter(Boolean);
  }
  let until = "";
  if (bits.UNTIL) {
    const digits = icsDigits(bits.UNTIL);
    const date = icsDate(digits);
    if (date && /Z$/i.test(bits.UNTIL) && digits.length >= 12) {
      until = shiftWall(date, icsClock(digits), "UTC", zone).date;
    } else {
      until = date;
    }
  }
  const count = Number(bits.COUNT);
  if (!until && Number.isInteger(count) && count > 0 && row.date) {
    const days = expandRepeat(row.date, kind, "", count, interval);
    until = days[days.length - 1] || row.date;
  }
  if (until) row.repeat_until = until;
}

export function parseIcs(text, zone) {
  const events = [];
  const tz = String(zone || "UTC");
  const blocks = unfoldIcs(text).split(/BEGIN:VEVENT/i).slice(1);
  for (const block of blocks) {
    const body = block.split(/END:VEVENT/i)[0] || "";
    const lines = body.split(/\r?\n/);
    const row = { title: "", date: "", start: "", end: "", where: "", notes: "", all_day: false, type: "appointment", remind: "1h", repeat: "none", repeat_interval: 1, shared: true, exdates: [] };
    let endDate = "";
    let rule = "";
    let startWall = null;
    let endWall = null;
    const dropped = [];
    for (const line of lines) {
      if (!line || line.startsWith(" ")) continue;
      const splitAt = line.indexOf(":");
      if (splitAt < 0) continue;
      const rawKey = line.slice(0, splitAt);
      const value = icsUnescape(line.slice(splitAt + 1).trim());
      const key = String(rawKey || "").split(";")[0].toUpperCase();
      const params = icsParams(rawKey);
      if (key === "SUMMARY") row.title = value.slice(0, 80);
      if (key === "LOCATION") row.where = value.slice(0, 120);
      if (key === "DESCRIPTION") row.notes = value.slice(0, 400);
      if (key === "RRULE") rule = value;
      if (key === "EXDATE") {
        const digits = icsDigits(value);
        const date = icsDate(digits);
        if (!date) continue;
        const allDay = /VALUE=DATE/i.test(rawKey) || digits.length < 12;
        if (allDay) {
          row.exdates.push(date);
          continue;
        }
        const picked = zoneForTzid(/Z$/i.test(value) ? "UTC" : params.TZID, tz);
        if (picked.dropped) dropped.push(picked.dropped);
        row.exdates.push(shiftWall(date, icsClock(digits), picked.zone, tz).date);
      }
      if (key === "DTSTART" || key === "DTEND") {
        const digits = icsDigits(value);
        const date = icsDate(digits);
        if (!date) continue;
        const allDay = /VALUE=DATE/i.test(rawKey) || digits.length < 12;
        if (allDay) {
          if (key === "DTSTART") {
            row.date = date;
            row.all_day = true;
            row.start = "";
          } else {
            endDate = date;
            row.all_day = true;
          }
          continue;
        }
        const picked = zoneForTzid(/Z$/i.test(value) ? "UTC" : params.TZID, tz);
        if (picked.dropped) dropped.push(picked.dropped);
        const wall = shiftWall(date, icsClock(digits), picked.zone, tz);
        if (key === "DTSTART") startWall = wall;
        else endWall = wall;
      }
    }
    if (startWall) {
      row.date = startWall.date;
      row.start = startWall.start;
      row.all_day = false;
    }
    if (endWall && endWall.start) row.end = endWall.start;
    if (dropped.length) row.zone_note = `Dropped time zone ${dropped[0]}`;
    if (row.all_day && endDate && row.date && endDate > addDays(row.date, 1)) {
      row.repeat = row.repeat === "none" ? "daily" : row.repeat;
      row.repeat_until = addDays(endDate, -1);
    }
    if (rule) applyRule(row, rule, tz);
    if (row.date && row.title) events.push(row);
  }
  return events;
}


