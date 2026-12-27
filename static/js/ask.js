import { eventDays, payBy } from "./calendar-math.js?v=20261225-13";
import { todayInZone } from "./dates.js?v=20261225-13";
import { billMoney, dollarCents } from "./format.js?v=20261225-13";
import MiniSearch from "../vendor/minisearch.js?v=20261225-13";
import { billFacts, owedTotal, weekBounds, weekPhrase } from "./owed.js?v=20261225-13";
import { secretShape } from "./shapes.js?v=20261225-13";

const ASK_CAP = 12000;
export const PERIOD_TOO_BIG = "That period is too big. Ask for a shorter one.";

const STOP = new Set(["the", "a", "an", "of", "to", "we", "do", "what", "is", "are", "our", "for", "and", "in", "on", "my", "how", "can", "where", "why", "you", "your", "this", "that", "with", "from", "have", "has", "was", "were", "will", "about", "please", "show", "tell", "much", "many", "any", "all", "does", "did", "into", "not"]);

function dollars(cents) {
  const value = Math.trunc(Number(cents) || 0);
  const sign = value < 0 ? "-" : "";
  const abs = Math.abs(value);
  const whole = String(Math.trunc(abs / 100)).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `${sign}$${whole}.${String(abs % 100).padStart(2, "0")}`;
}

function isoShift(iso, days) {
  const [year, month, day] = String(iso || "").split("-").map(Number);
  const date = new Date(Date.UTC(year, (month || 1) - 1, (day || 1) + days));
  const m = String(date.getUTCMonth() + 1).padStart(2, "0");
  const d = String(date.getUTCDate()).padStart(2, "0");
  return `${date.getUTCFullYear()}-${m}-${d}`;
}

function book(docs) {
  return docs && docs.activity;
}

function openBill(bill, today, activity) {
  return billFacts(bill, today, activity).owed;
}

export function summaryBlock(docs, today) {
  const day = String(today || "").slice(0, 10) || todayInZone("");
  const soon = isoShift(day, 7);
  const month = day.slice(0, 7);
  const bills = (docs && docs.bills) || [];
  const activity = book(docs);
  const open = bills.filter((bill) => openBill(bill, day, activity));
  const overdue = open.filter((bill) => billFacts(bill, day, activity).overdue);
  const upcoming = open.filter((bill) => {
    const due = String(bill.due_date || "").slice(0, 10);
    return due && due >= day && due <= soon;
  });
  const paid = bills.filter((bill) => !openBill(bill, day, activity) && String(bill.paid_date || bill.due_date || "").startsWith(month));
  const week = weekBounds(day);
  const paidWeek = bills.filter((bill) => {
    const facts = billFacts(bill, day, activity);
    const paidOn = String(bill.paid_date || "").slice(0, 10);
    return facts.state === "paid" && week.start && paidOn >= week.start && paidOn <= week.end;
  });
  const totals = new Map();
  for (const bill of open) {
    if (String(bill.kind || "") === "lcai") continue;
    const name = bill.vendor_name || bill.vendor || "Unknown";
    totals.set(name, (totals.get(name) || 0) + dollarCents(bill));
  }
  const top = [...totals.entries()].sort((a, b) => b[1] - a[1]).slice(0, 5);
  const sum = (rows) => rows.reduce((total, bill) => total + dollarCents(bill), 0);
  const listed = (rows) => rows.map((bill) => `${bill.invoice_number || bill.id} due ${String(bill.due_date || "").slice(0, 10) || "no date"}`).join("; ");
  const span = weekPhrase(day, soon);
  return [
    `Open total: ${dollars(owedTotal(bills, day, activity))}`,
    `Overdue: ${overdue.length} ${overdue.length === 1 ? "bill" : "bills"}, ${dollars(sum(overdue))}${overdue.length ? ` (${listed(overdue)})` : ""}`,
    `Due in 7 days: ${upcoming.length} ${upcoming.length === 1 ? "bill" : "bills"}, ${dollars(sum(upcoming))}${upcoming.length ? ` (${listed(upcoming)})` : ""}${span ? ` · ${span}` : ""}`,
    `Paid this month: ${dollars(sum(paid))}`,
    `Paid this week: ${dollars(sum(paidWeek))}`,
    `Top open vendors: ${top.map(([name, cents]) => `${name} ${dollars(cents)}`).join("; ") || "none"}`,
  ].join("\n");
}

const PAGES = [
  ["bills", "Bills"],
  ["approvals", "Approvals"],
  ["vendors", "Vendors"],
  ["contacts", "Contacts"],
  ["policies", "Rules & Policies"],
  ["messages", "Messages"],
  ["settings", "Settings"],
  ["team", "Team"],
  ["reports", "Reports"],
  ["logins", "Logins"],
  ["backup", "Backup"],
];

export function chatButtons(answer, docs, billsUsed) {
  const text = String(answer || "").toLowerCase();
  const links = [];
  const wanted = new Set((billsUsed || []).map((id) => String(id)));
  for (const bill of (docs && docs.bills) || []) {
    if (!wanted.has(String(bill.id))) continue;
    const num = String(bill.invoice_number || bill.id || "");
    if (num) links.push({ href: `#/bill/${bill.id}`, label: `Open ${num}` });
  }
  for (const [id, label] of PAGES) {
    if (text.includes(label.toLowerCase())) links.push({ href: `#/${id}`, label: `Open ${label}` });
  }
  return links.filter((row) => row.href.startsWith("#/")).slice(0, 4);
}

function tokens(question, min) {
  return String(question || "")
    .toLowerCase()
    .split(/[^\p{L}\p{N}$]+/u)
    .filter((word) => word.length > min && !STOP.has(word));
}

export function pickHelp(question, markdown) {
  const words = tokens(question, 3);
  const parts = String(markdown || "").split(/^## /m).filter(Boolean);
  const hits = [];
  for (const part of parts) {
    const text = `## ${part}`.trim();
    const low = text.toLowerCase();
    const score = words.filter((word) => low.includes(word)).length;
    if (score) hits.push({ score, text });
  }
  if (!hits.length) {
    const titles = parts.map((part) => {
      const title = String(part).split("\n", 1)[0].trim();
      return title ? `## ${title}` : "";
    }).filter(Boolean);
    return titles.join("\n").slice(0, 3000);
  }
  hits.sort((a, b) => b.score - a.score);
  return hits.slice(0, 2).map((row) => row.text).join("\n\n").slice(0, 3000);
}
const MEASURES = new Set(["paid", "billed", "owed", "count"]);

export function wantsContact(query) {
  if (!query || typeof query !== "object") return false;
  if (MEASURES.has(String(query.measure || ""))) return false;
  return String(query.detail || "") === "contact";
}

function detailLine(parts, phone, email, query) {
  const bits = parts.map((part) => String(part || "").trim()).filter(Boolean);
  if (wantsContact(query)) {
    if (phone) bits.push(String(phone).trim());
    if (email) bits.push(String(email).trim());
  }
  return bits.join(" ").replace(/\s+/g, " ").trim();
}

export function dataExcerpts(question, docs, query) {
  const words = tokens(question, 2);
  const lines = [];
  const take = (label, value) => {
    const text = String(value || "").replace(/\s+/g, " ").trim();
    if (!text || secretShape(text)) return;
    lines.push(`${label}: ${text}`.slice(0, 240));
  };
  const hit = (blob) => words.some((word) => blob.toLowerCase().includes(word));
  const vendors = (docs && docs.vendors) || [];
  for (const bill of (docs && docs.bills) || []) {
    const blob = `${bill.invoice_number || ""} ${bill.status || ""} ${lineCategory(bill, vendors)} ${bill.amount_cents || ""}`;
    if (hit(blob) || hit(String(bill.vendor_name || ""))) {
      take("Bill", `${bill.invoice_number || bill.id} ${bill.vendor_name || bill.vendor || ""} due ${String(bill.due_date || "").slice(0, 10) || "no date"} ${billMoney(bill)} ${billFacts(bill, "", book(docs)).label}`);
    }
  }
  for (const vendor of (docs && docs.vendors) || []) {
    const blob = `${vendor.legal_name || ""} ${vendor.dba || ""}`;
    if (hit(blob)) take("Vendor", detailLine([vendor.legal_name || "", vendor.dba || ""], vendor.phone, vendor.email, query));
  }
  for (const person of (docs && docs.contacts) || []) {
    const blob = `${person.name || ""} ${person.role || ""} ${person.notes || ""}`;
    if (hit(blob)) take("Contact", detailLine([person.name || "", person.role || ""], person.phone, person.email, query));
  }
  for (const policy of (docs && docs.policies) || []) {
    const blob = `${policy.title || ""} ${policy.body || ""}`;
    if (hit(blob)) take(policy.title || "Policy", policy.body || "");
  }
  return lines.join("\n").slice(0, 3000);
}

function billField(value) {
  return String(value || "").replace(/[\t\r\n]+/g, " ").trim();
}

function lineCategory(bill, vendors) {
  if (bill && bill.category) return String(bill.category);
  const id = bill && bill.vendor_id;
  const vendor = (vendors || []).find((row) => row && row.id === id);
  return (vendor && vendor.category) || "";
}

function billDay(value) {
  const text = String(value || "").slice(0, 10);
  return /^\d{4}-\d{2}-\d{2}$/.test(text) ? text : "";
}

function billLine(bill, today, activity, vendors) {
  const facts = billFacts(bill, today, activity);
  return [
    "bill",
    billField(bill && bill.id),
    billField(bill && bill.invoice_number),
    billField((bill && (bill.vendor_name || bill.vendor)) || ""),
    billField(lineCategory(bill, vendors)),
    billField(bill && bill.status),
    billField(facts.label),
    facts.owed ? "1" : "0",
    facts.overdue ? "1" : "0",
    billDay(bill && bill.due_date),
    billDay(bill && bill.invoice_date),
    billDay(bill && bill.paid_date),
    String(dollarCents(bill)),
  ].join("\t");
}

function billRows(docs, today) {
  const bills = [...((docs && docs.bills) || [])].filter((bill) => String(bill.status || "") !== "Draft" && !bill.draft);
  const activity = book(docs);
  const open = bills.filter((bill) => openBill(bill, today, activity)).sort((a, b) => String(a.due_date || "").localeCompare(String(b.due_date || "")));
  const paid = bills.filter((bill) => !openBill(bill, today, activity)).sort((a, b) => String(a.paid_date || a.due_date || "").localeCompare(String(b.paid_date || b.due_date || "")));
  return [...open, ...paid];
}

function matchNotes(question, docs, query) {
  const words = tokens(question, 2);
  const lines = [];
  const take = (label, value) => {
    const text = String(value || "").replace(/\s+/g, " ").trim();
    if (!text || secretShape(text)) return;
    lines.push(`${label}: ${text}`.slice(0, 240));
  };
  const hit = (blob) => words.some((word) => blob.toLowerCase().includes(word));
  for (const vendor of (docs && docs.vendors) || []) {
    const blob = `${vendor.legal_name || ""} ${vendor.dba || ""}`;
    if (hit(blob)) take("Vendor", detailLine([vendor.legal_name || "", vendor.dba || ""], vendor.phone, vendor.email, query));
  }
  for (const person of (docs && docs.contacts) || []) {
    const blob = `${person.name || ""} ${person.role || ""} ${person.notes || ""}`;
    if (hit(blob)) take("Contact", detailLine([person.name || "", person.role || ""], person.phone, person.email, query));
  }
  for (const policy of (docs && docs.policies) || []) {
    const blob = `${policy.title || ""} ${policy.body || ""}`;
    if (hit(blob)) take(policy.title || "Policy", policy.body || "");
  }
  return lines.join("\n");
}

function calendarFacts(docs, today) {
  const day = String(today || "").slice(0, 10);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) return "";
  const end = isoShift(day, 366);
  const lead = Number.isFinite(Number(docs && docs.pay_lead_days)) ? Number(docs.pay_lead_days) : 3;
  const out = [];
  for (const bill of (docs && docs.bills) || []) {
    if (!openBill(bill, "", book(docs)) || !bill.due_date) continue;
    const due = String(bill.due_date).slice(0, 10);
    const pay = payBy(due, lead);
    out.push(`Due ${due} pay by ${pay || "no date"} ${bill.vendor_name || "Vendor"} ${bill.invoice_number || bill.id || ""}`.trim());
  }
  for (const event of (docs && docs.events) || []) {
    if (!event || !event.date) continue;
    const eventEnd = isoShift(day, 7);
    const ownUntil = event.repeat_until && event.repeat_until < eventEnd ? event.repeat_until : eventEnd;
    const days = eventDays(event, day, ownUntil);
    for (const when of days) {
      if (when < day || when > eventEnd) continue;
      const clock = event.all_day || !event.start ? "all day" : event.start;
      out.push(`${when} ${clock} ${event.title || "Appointment"} ${event.with || ""}`.trim());
    }
  }
  for (const event of (docs && docs.link_events) || []) {
    if (!event || !event.date) continue;
    const eventEnd = isoShift(day, 7);
    const linkUntil = event.repeat_until && event.repeat_until < eventEnd ? event.repeat_until : eventEnd;
    const days = eventDays(event, day, linkUntil);
    const name = String(event.from || "").replace(/\s+/g, " ").trim().slice(0, 40);
    const mark = name ? ` from ${name}` : "";
    for (const when of days) {
      if (when < day || when > eventEnd) continue;
      const clock = event.all_day || !event.start ? "all day" : event.start;
      out.push(`${when} ${clock} ${event.title || "Appointment"}${mark}`.trim());
    }
  }
  out.sort((a, b) => factKey(a).localeCompare(factKey(b)) || a.localeCompare(b));
  return out.join("\n");
}

function factKey(line) {
  const due = /^Due (\d{4}-\d{2}-\d{2})/.exec(line);
  if (due) return due[1];
  const day = /^(\d{4}-\d{2}-\d{2}) /.exec(line);
  return day ? day[1] : "9999-99-99";
}

function dayHeading(iso) {
  const [year, month, day] = String(iso || "").split("-").map(Number);
  if (!year || !month || !day) return iso;
  const utc = new Date(Date.UTC(year, month - 1, day));
  const names = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  return `${names[utc.getUTCDay()]} ${months[month - 1]} ${day}`;
}

export function periodList(docs, period) {
  const start = String((period && period.start) || "");
  const end = String((period && period.end) || "");
  const label = String((period && period.label) || "");
  if (!/^\d{4}-\d{2}-\d{2}$/.test(start) || !/^\d{4}-\d{2}-\d{2}$/.test(end)) {
    return { text: "Which days?", count: 0 };
  }
  const named = Array.isArray(period && period.sources) ? period.sources : [];
  const sources = new Set(named.length ? named : ["calendar", "linked", "bills", "pay"]);
  const rows = [];
  const lead = Number.isFinite(Number(docs && docs.pay_lead_days)) ? Number(docs.pay_lead_days) : 3;
  for (const bill of (docs && docs.bills) || []) {
    if (!openBill(bill, "", book(docs)) || !bill.due_date) continue;
    const due = String(bill.due_date).slice(0, 10);
    const title = `${bill.vendor_name || bill.vendor || "Vendor"} ${bill.invoice_number || bill.id || ""}`.replace(/\s+/g, " ").trim();
    if (sources.has("bills") && due >= start && due <= end) rows.push({ date: due, time: "", title, source: "bill" });
    if (sources.has("pay")) {
      const pay = payBy(due, lead);
      if (pay && pay >= start && pay <= end) rows.push({ date: pay, time: "", title, source: "pay" });
    }
  }
  const take = (events, source) => {
    for (const event of events || []) {
      if (!event || !event.date) continue;
      const days = eventDays(
        event,
        start,
        event.repeat_until && event.repeat_until < end ? event.repeat_until : end,
      );
      const extra = source === "linked" ? ` ${event.from || ""}` : ` ${event.with || ""}`;
      const title = `${event.title || "Appointment"}${extra}`.replace(/\s+/g, " ").trim();
      for (const when of days) {
        if (when < start || when > end) continue;
        const clock = event.all_day || !event.start ? "" : String(event.start).slice(0, 5);
        rows.push({ date: when, time: clock, title, source });
      }
    }
  };
  if (sources.has("calendar")) take(docs && docs.events, "calendar");
  if (sources.has("linked")) take(docs && docs.link_events, "linked");
  rows.sort((a, b) => a.date.localeCompare(b.date) || a.time.localeCompare(b.time) || a.title.localeCompare(b.title) || a.source.localeCompare(b.source));
  const lines = [label, `${rows.length} ${rows.length === 1 ? "item" : "items"}`];
  let last = "";
  for (const row of rows) {
    if (row.date !== last) {
      lines.push("");
      lines.push(dayHeading(row.date));
      last = row.date;
    }
    lines.push(`${row.time || "all day"} ${row.title} · ${row.source}`);
  }
  return { text: lines.join("\n"), count: rows.length };
}

function querySpan(query) {
  const period = query && query.period;
  if (!period || typeof period !== "object") return null;
  const start = String(period.start || "");
  const end = String(period.end || "");
  if (!/^\d{4}-\d{2}-\d{2}$/.test(start) || !/^\d{4}-\d{2}-\d{2}$/.test(end) || start > end) return null;
  return { start, end };
}

function measureDay(bill, measure, status) {
  const paid = billDay(bill && bill.paid_date);
  const invoiced = billDay(bill && bill.invoice_date);
  const due = billDay(bill && bill.due_date);
  if (measure === "paid" || String(status || "").toLowerCase() === "paid") return paid;
  if (measure === "billed") return invoiced;
  return due;
}

function nameHits(field, needle) {
  const wanted = String(needle || "").replace(/\s+/g, " ").trim().toLowerCase();
  if (!wanted) return true;
  const hay = String(field || "").replace(/\s+/g, " ").trim().toLowerCase();
  if (wanted === hay) return true;
  return wanted.length >= 3 && hay.includes(wanted);
}

function dayInSpan(day, span) {
  return Boolean(day) && day >= span.start && day <= span.end;
}

function billInAnchor(bill, query, span, vendors) {
  if (!nameHits(bill && (bill.vendor_name || bill.vendor), query && query.vendor)) return false;
  if (!nameHits(lineCategory(bill, vendors), query && query.category)) return false;
  if (!span) return true;
  const measure = String((query && query.measure) || "");
  if (!measure) {
    return [bill && bill.due_date, bill && bill.invoice_date, bill && bill.paid_date].some((value) => dayInSpan(billDay(value), span));
  }
  return dayInSpan(measureDay(bill, measure, query && query.status), span);
}

function anchoredQuery(query) {
  if (querySpan(query)) return true;
  const measure = String((query && query.measure) || "");
  const pick = String((query && query.pick) || "");
  const money = measure === "paid" || measure === "billed" || measure === "owed" || measure === "count";
  return money && (pick === "total" || pick === "list" || pick === "top");
}

function searchHits(question, rows, vendors, officeLines, help) {
  const words = tokens(question, 2);
  if (!words.length) return [];
  const documents = [];
  rows.forEach((bill, index) => {
    documents.push({
      id: `bill-${index}`,
      kind: "bill",
      index,
      text: [bill && bill.id, bill && bill.invoice_number, bill && (bill.vendor_name || bill.vendor), lineCategory(bill, vendors), bill && bill.status].filter(Boolean).join(" "),
    });
  });
  (vendors || []).forEach((vendor, index) => {
    documents.push({
      id: `vendor-${index}`,
      kind: "vendor",
      index,
      text: [vendor && vendor.legal_name, vendor && vendor.dba, vendor && vendor.category].filter(Boolean).join(" "),
    });
  });
  officeLines.forEach((line, index) => {
    documents.push({ id: `office-${index}`, kind: "office", index, text: line });
  });
  String(help || "").split(/^## /m).filter(Boolean).forEach((part, index) => {
    documents.push({ id: `help-${index}`, kind: "help", index, text: part });
  });
  if (!documents.length) return [];
  const mini = new MiniSearch({ fields: ["text"], storeFields: ["kind", "index"] });
  mini.addAll(documents);
  return mini.search(words.join(" "), { fuzzy: 0.2, prefix: true, combineWith: "OR" });
}

function helpFromHits(help, hits) {
  const parts = String(help || "").split(/^## /m).filter(Boolean);
  const picked = hits.filter((hit) => hit.kind === "help" && parts[hit.index]).sort((a, b) => b.score - a.score);
  if (!picked.length) return "";
  return picked.slice(0, 2).map((hit) => `## ${parts[hit.index]}`.trim()).join("\n\n").slice(0, 3000);
}

function billScores(hits, rows, vendors) {
  const score = new Map();
  const bump = (index, value) => {
    if (value > (score.get(index) || 0)) score.set(index, value);
  };
  for (const hit of hits) {
    if (hit.kind === "bill") bump(hit.index, hit.score);
    if (hit.kind !== "vendor") continue;
    const vendor = vendors[hit.index];
    if (!vendor) continue;
    rows.forEach((bill, index) => {
      const sameId = vendor.id && bill && bill.vendor_id === vendor.id;
      const sameName = vendor.legal_name && nameHits(bill && (bill.vendor_name || bill.vendor), vendor.legal_name);
      if (sameId || sameName) bump(index, hit.score);
    });
  }
  return score;
}

function rankedExcerpt(state) {
  const span = querySpan(state.query);
  const anchored = anchoredQuery(state.query);
  const hits = searchHits(state.question, state.rows, state.vendors, state.officeLines, state.help);
  if (!anchored && !hits.length) return null;
  const score = billScores(hits, state.rows, state.vendors);
  const required = [];
  const ranked = [];
  const plain = [];
  state.rows.forEach((bill, index) => {
    if (anchored && billInAnchor(bill, state.query, span, state.vendors)) required.push(bill);
    else if (score.has(index)) ranked.push({ bill, score: score.get(index), index });
    else plain.push(bill);
  });
  ranked.sort((a, b) => b.score - a.score || a.index - b.index);
  let rankedBills = ranked.map((row) => row.bill);
  let plainBills = plain;
  const officeHit = new Set(hits.filter((hit) => hit.kind === "office").map((hit) => hit.index));
  let officeLocal = [
    ...state.officeLines.filter((_line, index) => officeHit.has(index)),
    ...state.officeLines.filter((_line, index) => !officeHit.has(index)),
  ];
  const matchedHelp = helpFromHits(state.help, hits);
  let helpLocal = matchedHelp || state.helpText;
  let notesLocal = state.notes;
  let summaryLocal = state.summary;
  // A period question already has its own list. The rolling calendar is filler.
  let calendarLocal = span ? "" : state.calendar;
  let periodLines = [];
  if (span) {
    const period = state.query.period;
    const listed = periodList(state.docs, {
      start: span.start,
      end: span.end,
      label: String((period && period.label) || ""),
      sources: period && period.sources,
    });
    periodLines = String(listed.text || "").split("\n");
  }
  const limit = Number(state.cap) > 0 ? Number(state.cap) : ASK_CAP;
  const linesOf = () => [...required, ...rankedBills, ...plainBills].map((bill) => billLine(bill, state.today, state.activity, state.vendors));
  const pack = () => [periodLines.join("\n"), helpLocal, notesLocal, officeLocal.join("\n"), summaryLocal, calendarLocal, linesOf().join("\n")].filter(Boolean).join("\n");
  let guard = 0;
  while (pack().length > limit && guard < 8000) {
    guard += 1;
    const before = pack().length;
    if (plainBills.length) {
      plainBills.pop();
    } else {
      const facts = calendarLocal ? calendarLocal.split("\n") : [];
      if (facts.length > 1) {
        facts.pop();
        calendarLocal = facts.join("\n");
      } else if (officeLocal.length > officeHit.size) {
        officeLocal.pop();
      } else if (rankedBills.length) {
        rankedBills.pop();
      } else if (notesLocal) {
        notesLocal = "";
      } else if (helpLocal && !matchedHelp) {
        helpLocal = "";
      } else if (summaryLocal) {
        summaryLocal = "";
      } else if (span) {
        return PERIOD_TOO_BIG;
      } else if (helpLocal) {
        helpLocal = "";
      } else if (required.length) {
        required.pop();
      } else if (officeLocal.length) {
        officeLocal = [];
      } else if (calendarLocal) {
        calendarLocal = "";
      } else {
        break;
      }
    }
    if (pack().length >= before) break;
  }
  const text = pack();
  if (span && text.length > limit) return PERIOD_TOO_BIG;
  return text.length > limit ? text.slice(0, limit) : text;
}

export function billLedger(docs, today) {
  const activity = book(docs);
  const vendors = (docs && docs.vendors) || [];
  return billRows(docs, today).map((bill) => billLine(bill, today, activity, vendors)).join("\n");
}

function vendorPhones(docs) {
  const lines = [];
  for (const vendor of (docs && docs.vendors) || []) {
    const name = String((vendor && (vendor.legal_name || vendor.dba)) || "").replace(/\s+/g, " ").trim();
    const phone = String((vendor && vendor.phone) || "").replace(/\s+/g, " ").trim();
    if (!name || !phone || secretShape(phone)) continue;
    lines.push(`Vendor: ${name} phone ${phone}`.slice(0, 240));
  }
  return lines.join("\n");
}

export function askPayload(question, docs, help, today, query, cap) {
  const excerpts = askBlock(question, docs, help, today, query || {}, cap);
  if (excerpts === PERIOD_TOO_BIG) {
    return { excerpts: "", ledger: "", bill_count: 0, period_too_big: true, text: PERIOD_TOO_BIG };
  }
  const bills = billLedger(docs, today);
  const phones = vendorPhones(docs);
  const office = String((docs && docs.office_facts) || "").split("\n").filter(Boolean).join("\n");
  const ledger = [bills, phones, office].filter(Boolean).join("\n");
  const bill_count = bills ? bills.split("\n").filter((line) => line.startsWith("bill\t")).length : 0;
  return { excerpts, ledger, bill_count };
}

function paperPassageText(docs) {
  const rows = Array.isArray(docs && docs.paper_passages) ? docs.paper_passages : [];
  return rows.map((row) => {
    const name = String((row && row.name) || "Paper").replace(/\s+/g, " ").trim().slice(0, 120);
    const page = Number(row && row.page) || 1;
    const text = String((row && row.text) || "").trim();
    if (!text) return "";
    return `Paper ${name} page ${page}\n${text}`;
  }).filter(Boolean).join("\n").slice(0, 3000);
}

export function askBlock(question, docs, help, today, query, cap) {
  const limit = Number(cap) > 0 ? Number(cap) : ASK_CAP;
  const summary = summaryBlock(docs, today);
  let calendar = calendarFacts(docs, today);
  const notes = matchNotes(question, docs, query);
  const helpText = pickHelp(question, help);
  const activity = book(docs);
  const vendors = (docs && docs.vendors) || [];
  const rows = billRows(docs, today);
  const lines = rows.map((bill) => billLine(bill, today, activity, vendors));
  let officeLines = String((docs && docs.office_facts) || "").split("\n").filter(Boolean);
  const paperText = paperPassageText(docs);
  const pack = () => [paperText, helpText, notes, officeLines.join("\n"), summary, calendar, lines.join("\n")].filter(Boolean).join("\n");
  if (pack().length > limit) {
    const ranked = rankedExcerpt({
      question, docs, help, today, query, summary, notes, helpText, activity, vendors, rows, officeLines, calendar, cap: limit,
    });
    if (ranked !== null) {
      const joined = [paperText, ranked].filter(Boolean).join("\n");
      return joined.length > limit ? joined.slice(0, limit) : joined;
    }
    if (querySpan(query)) return PERIOD_TOO_BIG;
  }
  while (pack().length > limit) {
    const paidAt = rows.findIndex((bill) => !openBill(bill, today, activity));
    if (paidAt >= 0) {
      rows.splice(paidAt, 1);
      lines.splice(paidAt, 1);
      continue;
    }
    if (rows.length > 1) {
      rows.pop();
      lines.pop();
      continue;
    }
    const facts = calendar ? calendar.split("\n") : [];
    if (facts.length > 1) {
      facts.pop();
      calendar = facts.join("\n");
      continue;
    }
    if (officeLines.length > 8) {
      officeLines.pop();
      continue;
    }
    break;
  }
  const text = pack();
  return text.length > limit ? text.slice(0, limit) : text;
}
