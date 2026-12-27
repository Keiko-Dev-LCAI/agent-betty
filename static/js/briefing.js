import { ownerMustCheck } from "./alerts.js?v=20261225-13";
import { contactForRun } from "./contacts.js?v=20261225-13";
import { policyNote } from "./policies.js?v=20261225-13";
import { redactShape } from "./shapes.js?v=20261225-13";
import { billMoney, daysBetween } from "./format.js?v=20261225-13";
import { billFacts, owedTotal } from "./owed.js?v=20261225-13";
import { addDays, eventDays, parseClock, payByWords, weekday } from "./calendar-math.js?v=20261225-13";
import { formatListed } from "./dates.js?v=20261225-13";

export function videoSlot(url) {
  const text = String(url || "").trim();
  const lower = text.toLowerCase();
  if (!text || lower.startsWith("javascript:") || lower.startsWith("data:") || lower.startsWith("http://")) {
    return { kind: "none" };
  }
  if (text.startsWith("/") && !text.startsWith("//") && !text.includes("..") && lower.endsWith(".mp4")) {
    return { kind: "video", src: text };
  }
  if (lower.startsWith("https://") && !text.includes(" ") && !text.includes("\\")) {
    return { kind: "link", href: text };
  }
  return { kind: "none" };
}

export function spokenText(value) {
  return redactShape(String(value || ""))
    .replace(/payment pin[^.]*/gi, " ")
    .replace(/```[\s\S]*?```/g, " ")
    .replace(/[#*_`>[\]]/g, " ")
    .replace(/\p{Extended_Pictographic}/gu, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function vendorName(vendors, id) {
  const row = (vendors || []).find((vendor) => vendor.id === id);
  return (row && row.legal_name) || "Vendor";
}

function item(href, label, vendor, amount, due, title, verb, go, invoice) {
  return {
    href,
    label,
    vendor: vendor || "",
    amount: amount || "",
    due: due || "",
    title: title || "",
    verb: verb || "Open",
    go: go || href,
    invoice: invoice || "",
  };
}

function previousBusinessDay(today, days) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(String(today || ""))) return "";
  const every = days === "every";
  for (let step = 1; step < 8; step += 1) {
    const day = addDays(today, -step);
    if (every || weekday(day) < 5) return day;
  }
  return addDays(today, -1);
}

function alertOpen(row, today) {
  const status = String((row && row.status) || "open");
  if (status === "checked" || status === "dismissed") return false;
  if (status === "snoozed" && row.snooze_until && today && row.snooze_until > today) return false;
  return true;
}

function billVerb(bill) {
  if (bill.status === "Waiting approval") return ["Approve", "#/approvals"];
  if (bill.status === "Needs review") return ["Review", `#/bill/${bill.id}`];
  if (bill.status === "Approved, waiting for Betty") return ["Pay", `#/bill/${bill.id}`];
  return ["Open", `#/bill/${bill.id}`];
}

export function morningDestination({ seen, hash, role, hidden }) {
  const current = String(hash || "");
  if (/^#\/bill\/[^/?#]+/.test(current)) return { redirect: false, hash: current, mark: true };
  const page = current.match(/^#\/([a-z0-9-]+)\/?$/);
  if (page && page[1] !== "briefing" && page[1] !== "dashboard") {
    return { redirect: false, hash: current, mark: false };
  }
  if (seen) return { redirect: false, hash: current, mark: false };
  const next = hidden && role === "approver" ? "#/approvals" : "#/briefing";
  return { redirect: true, hash: next, mark: true };
}

export function signInReturn(hash) {
  const current = String(hash || "");
  const match = current.match(/^#\/([a-z0-9-]+)/);
  if (!match) return { why: "", place: "" };
  const page = match[1];
  if (page === "dashboard" || page === "briefing") return { why: "", place: "" };
  const label = page.charAt(0).toUpperCase() + page.slice(1);
  return {
    why: "Sign in to open " + label + ".",
    place: current.length < 200 ? current : "",
  };
}

export function buildBriefing(input) {
  const source = input || {};
  const role = source.role === "owner" ? "owner" : "approver";
  const wallet = String(source.wallet || "").toLowerCase();
  const today = String(source.today || "");
  const dueDays = Number(source.dueDays);
  const windowDays = Number.isFinite(dueDays) ? dueDays : 3;
  const vendors = Array.isArray(source.vendors) ? source.vendors : [];
  const bills = Array.isArray(source.bills) ? source.bills : [];
  const events = Array.isArray(source.events) ? source.events : [];
  const linkEvents = Array.isArray(source.linkEvents) ? source.linkEvents : [];
  const lead = Number.isFinite(Number(source.payLead)) ? Number(source.payLead) : 3;
  const zone = String(source.zone || source.timezone || "UTC");
  const alerts = Array.isArray(source.alerts) ? source.alerts : [];
  const runs = Array.isArray(source.runs) ? source.runs : [];
  const contacts = Array.isArray(source.contacts) ? source.contacts : [];
  const policies = Array.isArray(source.policies) ? source.policies : [];
  const name = (id) => vendorName(vendors, id);
  const aboutBill = (billId) => {
    const bill = bills.find((row) => row && row.id === billId) || null;
    if (!bill) return { vendor: "", invoice: "", amount: "", due: "" };
    return {
      vendor: bill.vendor_id ? name(bill.vendor_id) : "",
      invoice: bill.invoice_number || bill.id || "",
      amount: billMoney(bill),
      due: bill.due_date || "",
    };
  };
  const alertItem = (row) => {
    const raw = row && row.bill_ids;
    const ids = Array.isArray(raw) ? raw : (typeof raw === "string" && raw ? raw.split(",") : []);
    const about = aboutBill(String(ids[0] || "").trim());
    const vendor = about.vendor || (row && row.vendor_id ? name(row.vendor_id) : "");
    const message = String((row && (row.message || row.title)) || "Alert");
    return item("#/alerts", message, vendor, about.amount, about.due, message, "Open", "#/alerts", about.invoice);
  };
  const flag = (bill, label) => {
    const vendor = vendors.find((row) => row.id === bill.vendor_id) || {};
    const note = policyNote(policies, bill, vendor);
    return note ? `${label} · ${note}` : label;
  };

  const prevDay = previousBusinessDay(today, source.days);
  const paid = bills.filter((bill) => {
    if (bill.status !== "Paid" || !bill.paid_date || !prevDay) return false;
    return bill.paid_date > prevDay && bill.paid_date <= today;
  }).map((bill) => item(
    `#/bill/${bill.id}`,
    `${name(bill.vendor_id)} · ${bill.invoice_number || ""} · ${billMoney(bill)} · ${bill.paid_date || ""}`,
    name(bill.vendor_id),
    billMoney(bill),
    bill.paid_date || "",
    "Paid",
    "Open",
    `#/bill/${bill.id}`,
    bill.invoice_number || "",
  ));

  const due = bills.filter((bill) => {
    if (!billFacts(bill, today, source.activity).owed || !bill.due_date) return false;
    const away = daysBetween(today, bill.due_date);
    if (away === null) return false;
    return away < 0 || away <= windowDays;
  }).map((bill) => {
    const away = daysBetween(today, bill.due_date);
    const when = away < 0 ? "Overdue" : "Due soon";
    const vendor = vendors.find((row) => row.id === bill.vendor_id) || {};
    const card = away < 0 ? contactForRun(vendor, contacts) : {};
    const reach = away < 0 && (card.phone || card.email) ? ` · ${[card.phone, card.email].filter(Boolean).join(" · ")}` : "";
    const words = payByWords(today, bill.due_date, lead, (iso) => formatListed(iso, "", zone));
    const [verb, go] = billVerb(bill);
    return item(
      `#/bill/${bill.id}`,
      flag(bill, `${name(bill.vendor_id)} · ${bill.invoice_number || ""} · ${billMoney(bill)} · ${when} ${bill.due_date}${words ? ` · ${words}` : ""}${reach}`),
      name(bill.vendor_id),
      billMoney(bill),
      bill.due_date,
      when,
      verb,
      go,
      bill.invoice_number || "",
    );
  });
  due.sort((a, b) => {
    const rank = (row) => (row.title === "Overdue" ? 0 : 1);
    return rank(a) - rank(b) || String(a.due).localeCompare(String(b.due));
  });

  const todayItems = [];
  for (const event of events) {
    if (!event || !event.date) continue;
    const until = event.repeat_until && event.repeat_until < today ? event.repeat_until : today;
    const days = eventDays(event, today, until);
    if (!days.includes(today)) continue;
    const clock = event.all_day || !event.start ? "" : parseClock(event.start);
    const shown = formatListed(today, clock, zone);
    todayItems.push(item(
      `#/calendar/${event.id || ""}`,
      `${event.title || "Appointment"} ${event.start || ""} ${shown}`.trim(),
      "",
      "",
      today,
      event.title || "Appointment",
    ));
  }
  const companyItems = [];
  const horizon = today && /^\d{4}-\d{2}-\d{2}$/.test(today) ? addDays(today, 7) : "";
  for (const event of linkEvents) {
    if (!event || !event.date || !horizon) continue;
    const name = String(event.from || "").replace(/\s+/g, " ").trim().slice(0, 40);
    const marked = `${event.title || "Appointment"}${name ? ` from ${name}` : ""}`;
    const until = event.repeat_until && event.repeat_until < horizon ? event.repeat_until : horizon;
    const days = eventDays(event, today, until);
    for (const day of days) {
      if (day < today || day > horizon) continue;
      const clock = event.all_day || !event.start ? "all day" : event.start;
      const row = item("#/calendar", `${marked} ${clock}`.trim(), "", "", day, marked);
      if (day === today) todayItems.push(row);
      else companyItems.push(row);
    }
  }

  const waiting = bills.filter((bill) => {
    if (bill.status !== "Waiting approval") return false;
    if (role === "owner") return true;
    const assignee = String(bill.assignee || "").toLowerCase();
    return !assignee || assignee === wallet;
  }).map((bill) => {
    const who = role === "owner" && bill.requested_by ? ` · requested by ${bill.requested_by}` : "";
    return item(
      `#/bill/${bill.id}`,
      flag(bill, `${name(bill.vendor_id)} · ${bill.invoice_number || ""} · ${billMoney(bill)}${who}`),
      name(bill.vendor_id),
      billMoney(bill),
      bill.due_date || "",
      "Waiting",
      "Approve",
      "#/approvals",
      bill.invoice_number || "",
    );
  });

  const openAlerts = alerts.filter((row) => {
    const severity = String(row.severity || "").toLowerCase();
    return (severity === "warning" || severity === "critical") && String(row.status || "open") === "open";
  }).map(alertItem);

  const betty = [
    ...runs.filter((run) => run.status === "needs_you" || run.status === "confirm").map((run) => {
      const title = run.status === "needs_you" ? "Needs you" : "Confirm";
      const about = aboutBill(run.bill_id || "");
      return item(
        `#/bill/${run.bill_id || ""}`,
        title,
        about.vendor,
        about.amount,
        about.due,
        title,
        "Open",
        `#/bill/${run.bill_id || ""}`,
        about.invoice,
      );
    }),
    ...bills.filter((bill) => bill.status === "Needs review").map((bill) => item(
      `#/bill/${bill.id}`,
      flag(bill, `${name(bill.vendor_id)} · ${bill.invoice_number || ""} · Needs review`),
      name(bill.vendor_id),
      billMoney(bill),
      bill.due_date || "",
      "Needs review",
      "Review",
      `#/bill/${bill.id}`,
      bill.invoice_number || "",
    )),
  ];

  const ready = bills.filter((bill) => bill.status === "Approved, waiting for Betty").map((bill) => {
    const [verb, go] = billVerb(bill);
    return item(
      `#/bill/${bill.id}`,
      flag(bill, `${name(bill.vendor_id)} · ${bill.invoice_number || ""} · ${billMoney(bill)}`),
      name(bill.vendor_id),
      billMoney(bill),
      bill.due_date || "",
      "Ready to pay",
      verb,
      go,
      bill.invoice_number || "",
    );
  });

  const blocks = alerts.filter((row) => ownerMustCheck(row) && alertOpen(row, today)).map(alertItem);

  const setup = (Array.isArray(source.setup) ? source.setup : []).map((step) => item(
    "#/setup",
    String((step && step.label) || "Setup"),
    "",
    "",
    "",
    String((step && step.label) || "Setup"),
  ));

  const sections = [
    { id: "today", title: "Today's appointments", empty: "", items: todayItems },
  ];
  if (companyItems.length) {
    sections.push({ id: "company", title: "Company calendar", empty: "", items: companyItems });
  }
  sections.push(
    { id: "paid", title: "Paid since the previous business day", empty: "", items: paid },
    { id: "due", title: "Overdue and due soon", empty: "", items: due },
    { id: "waiting", title: role === "owner" ? "Waiting for approval" : "Waiting on you", empty: "", items: waiting },
    { id: "alerts", title: "Alerts", empty: "", items: openAlerts },
    { id: "runs", title: "Betty's runs", empty: "", items: betty },
    { id: "ready", title: "Ready to pay", empty: "", items: ready },
    { id: "blocks", title: "Alerts blocking a payment", empty: "", items: blocks },
    { id: "setup", title: "Setup still open", empty: "", items: setup },
  );
  const facts = [];
  for (const section of sections) {
    for (const row of section.items) {
      facts.push({ vendor: row.vendor, amount: row.amount, due: row.due, title: row.title });
    }
  }
  const byId = Object.fromEntries(sections.map((section) => [section.id, section]));
  const order = role === "owner"
    ? ["blocks", "runs", "ready", "waiting", "due", "today", "setup"]
    : ["waiting", "due", "alerts", "today"];
  const seen = new Set();
  const morning = [];
  let skipped = paid.length === 0;
  for (const id of order) {
    const section = byId[id];
    const items = [];
    for (const row of (section && section.items) || []) {
      const key = String(row.href || "").startsWith("#/bill/") ? row.href : "";
      if (key && seen.has(key)) continue;
      if (key) seen.add(key);
      items.push(row);
    }
    if (!items.length) {
      skipped = true;
      continue;
    }
    morning.push({ id, title: section.title, items });
  }
  const runsReady = source.runsReady !== false;
  const calendarReady = source.calendarReady !== false;
  const calendarError = source.calendarError === true;
  const settled = runsReady && calendarReady;
  let quiet = morning.length === 0 && paid.length === 0;
  if (!settled || calendarError) quiet = false;
  return {
    sections,
    facts,
    owed_cents: owedTotal(bills, today, source.activity),
    morning,
    paid: paid.length ? { id: "paid", title: "Paid since the previous business day", items: paid } : null,
    quiet,
    rest: settled && !calendarError && !quiet && skipped,
    ready: settled,
    runsReady,
    calendarReady,
    calendarError,
  };
}

export const STILL_LOADING = "Still loading";
export const CALENDAR_MISSING = "Couldn't load your calendar";

export function morningStatusLines(data) {
  const source = data || {};
  const lines = [];
  if (source.runsReady === false || source.calendarReady === false) lines.push(STILL_LOADING);
  if (source.calendarError) lines.push(CALENDAR_MISSING);
  return lines;
}
