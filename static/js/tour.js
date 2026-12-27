import { keep } from "./program.js?v=20261225-13";
import { buildBriefing } from "./briefing.js?v=20261225-13";
import { formatCents } from "./format.js?v=20261225-13";
import { sampleCompany } from "./sample.js?v=20261225-13";

export const TOUR_LINE = "Sample company, pretend money";

const PAID_IDS = ["b-nd1", "b-nd2", "b-nd3"];

export const TOUR_STEPS = keep([
  {
    title: "This morning",
    text: "This is the first screen. It lists what needs you today.",
    page: "briefing",
    pageId: "",
    mark: "h1.morning-hello",
    ask: false,
  },
  {
    title: "A sample bill",
    text: "This is a sample bill. You read it, then you decide. Betty does not pay until you tap and enter your PIN.",
    page: "bill",
    pageId: "b-nd5",
    mark: ".invoice-card h2",
    ask: false,
  },
  {
    title: "Paid",
    text: "After a payment, the bill shows Paid and the receipt is saved. This sample is already paid.",
    page: "bill",
    pageId: "b-nd1",
    mark: ".stamp-on-card",
    ask: false,
  },
  {
    title: "Match a bank file",
    text: "This page matches a bank file to paid bills. It does not pay anything.",
    page: "reconcile",
    pageId: "",
    mark: "label:has(#reconcile-file)",
    ask: false,
  },
  {
    title: "Ask about a bill",
    text: "You can ask about bills already on the desk, and about a paper you can open. A poor scan or handwriting may need a few words added. This answer is a sample. Chat cannot pay a bill.",
    page: "briefing",
    pageId: "",
    mark: "[data-tour-spot='ask']",
    ask: true,
  },
  {
    title: "The bill list",
    text: "All the bills are in this list. Open one to see it.",
    page: "bills",
    pageId: "",
    mark: "a.vendor-name",
    ask: false,
  },
  {
    title: "Agent inbox",
    text: "Other agents can send an invoice here. Betty still does not pay unless you tap and enter your PIN.",
    page: "agents",
    pageId: "",
    mark: "section.stack > p",
    ask: false,
  },
]);

export function tourWaitingAnswer(briefing) {
  const data = briefing || {};
  const lines = [];
  for (const section of data.morning || []) {
    for (const row of section.items || []) {
      const bits = [row.vendor, row.invoice, row.amount].filter(Boolean);
      if (bits.length) lines.push(bits.join(" · "));
      if (lines.length >= 3) break;
    }
    if (lines.length >= 3) break;
  }
  const owed = Number.isFinite(Number(data.owed_cents)) ? `Owed ${formatCents(data.owed_cents)}.` : "";
  const body = lines.length ? `${lines.join(". ")}.` : "Nothing is waiting.";
  return [body, owed, TOUR_LINE].filter(Boolean).join(" ");
}

export function tourStep(index) {
  const step = Number(index);
  if (!Number.isInteger(step) || step < 0 || step >= TOUR_STEPS.length) return null;
  return TOUR_STEPS[step];
}

function tourToday(real) {
  const today = String((real && real.today) || "").trim();
  return /^\d{4}-\d{2}-\d{2}$/.test(today) ? today : "2026-12-22";
}

export function tourDesk(today) {
  const docs = sampleCompany(today);
  const paid = (docs.bills || []).find((row) => row.id === "b-nd1");
  const receipts = [...(docs.receipts || [])];
  if (paid) {
    receipts.push({
      id: "rc-nd1",
      bill_id: paid.id,
      vendor: "",
      conf_number: paid.conf_number || "",
      date: paid.paid_date || today,
      host: "",
      result: "Sample",
      reasons: [],
    });
  }
  return {
    docs: { ...docs, receipts },
    activity: PAID_IDS.map((id) => ({ action: "bill_paid", target: id })),
  };
}

function agentCopy(docs) {
  const source = (docs.bills || []).find((row) => row.id === "b-nd5");
  if (!source) return [];
  return [{ ...source, from_agent: true, agent_name: "Sample agent" }];
}

export function tourView(real, index) {
  const step = tourStep(index) || TOUR_STEPS[0];
  const today = tourToday(real);
  const desk = tourDesk(today);
  const docs = desk.docs;
  const briefing = buildBriefing({
    role: "owner",
    today,
    vendors: docs.vendors || [],
    bills: docs.bills || [],
    events: docs.events || [],
    linkEvents: docs.calendar_links || [],
    alerts: [],
    runs: [],
    contacts: docs.contacts || [],
    policies: docs.policies || [],
    activity: desk.activity,
    runsReady: true,
    calendarReady: true,
  });
  const config = (real && real.config) || {};
  return {
    screen: "app",
    config: { mode: "demo", ai_mode: config.ai_mode || "live", stay_hours: config.stay_hours || 24, pay_ready: false },
    me: { effective_role: "owner", role: "owner", spending_limit_cents: 100000, name: "Sample owner", menu: {} },
    docs,
    activity: desk.activity,
    today,
    page: step.page,
    pageId: step.pageId,
    tour: tourStep(index) ? Number(index) : 0,
    tourDesk: true,
    tourAsk: !!step.ask,
    briefing,
    agentBills: agentCopy(docs),
    askOpen: false,
    askHistory: [],
    error: "",
    busy: "",
    alertRows: [],
    autoRules: [],
    runs: [],
    blocked: [],
    sheet: { tab: "bills", view: "all", hidden: [], sort: [], filters: {} },
    toasts: [],
    voiceOn: false,
    easyOn: false,
    moreOpen: false,
    accountOpen: false,
    browserHealth: "",
    chainOk: true,
    updateReady: false,
    demoStale: false,
    budgetWarning: "",
    shareNote: "",
    shareRetry: false,
    bell: 0,
    messageUnread: 0,
    officeSupported: false,
    loginPolicies: [],
    security: [],
    reportSchedules: [],
    holdPay: "",
    stoppedText: "",
    stoppedBill: "",
    payRun: null,
    autopayRun: null,
    billRunsFor: step.page === "bill" ? step.pageId : "",
    chromeOnline: false,
    chromeDesk: null,
    editing: false,
    markId: "",
    reconcileWork: null,
    reconcileWindow: 5,
    reconcileWindowNote: "",
    pinned: false,
  };
}

export function applyTour(root, step) {
  if (!root || !step || typeof root.querySelector !== "function") return false;
  const mark = root.querySelector(step.mark);
  if (!mark) return false;
  if (mark.classList) mark.classList.add("tour-mark");
  if (typeof mark.scrollIntoView === "function") mark.scrollIntoView({ block: "start", inline: "nearest" });
  const tip = root.querySelector(".tour-tip");
  if (tip && typeof tip.focus === "function") tip.focus();
  return true;
}
