import { keep } from "./program.js?v=20261225-13";
import { txUrl } from "./anchor.js?v=20261225-13";
import { helperCardHtml } from "./helpers.js?v=20261225-13";
import { helpersPage } from "./helperpage.js?v=20261225-13";
import { DEMO_STAMP_LINE, PRACTICE_STAMP_LINE, RECEIPT_STAMP, STAMP_FEE_LINE } from "./walletmoney.js?v=20261225-13";
import { CALENDAR_MISSING, morningStatusLines, videoSlot } from "./briefing.js?v=20261225-13";
import { activeCategories } from "./customize.js?v=20261225-13";
import { REPORT_TYPES, barStep, reportColumnPlan, reportIsDue, savedRows, scheduleOf } from "./reports.js?v=20261225-13";
import { alertLineText, openCriticalAlerts, ownerMustCheck, paidConfirmed, paymentBlockCopy } from "./alerts.js?v=20261225-13";
import { clock24, formatClock, formatListed, formatStamp, nextCivil, todayInZone } from "./dates.js?v=20261225-13";
import { UNREAD_AMOUNT, amountWasRead, billMoney, dollarCents, esc, formatCents, formatLong, hostOf, last4, madeUpLine, resetMadeUpLine, shortWallet, userText } from "./format.js?v=20261225-13";
import { practiceCanFinish, practiceOffer, practiceVendorBlocked } from "./practicepay.js?v=20261225-13";
import { fillEmptyProfile, sampleCompany } from "./sample.js?v=20261225-13";
import { paidStampSVG } from "./stamp.js?v=20261225-13";
import { BILL_COLUMNS, VENDOR_COLUMNS, billColumns, displayCell } from "./sheet.js?v=20261225-13";
import { CONTACT_MAP_FIELDS, VENDOR_MAP_FIELDS, columnSelects, contactForRun, directoryRows } from "./contacts.js?v=20261225-13";
import { POLICY_FILE_MAX, POLICY_TAGS, POLICY_TEMPLATES, policyNote, renderPolicy } from "./policies.js?v=20261225-13";
import { PLAIN } from "./privacy.js?v=20261225-13";
import { drawerIncluded } from "./paperfind.js?v=20261225-13";
import { EVENT_TYPES, bettyLine } from "./messages.js?v=20261225-13";
import { SETUP_LABELS, setupFacts, setupMarks, showSetupCard, visibleSteps } from "./setup.js?v=20261225-13";
import { addonHtml, landingAddons } from "./addons.js?v=20261225-13";
import { featureById } from "./features.js?v=20261225-13";
import { reconcilePage } from "./reconcile.js?v=20261225-13";
import { importHtml } from "./login-import.js?v=20261225-13";
import { allowedTabs, pickSettingsTab } from "./settings-tabs.js?v=20261225-13";
import { EASY_BUTTONS } from "./easy.js?v=20261225-13";
import { LETTER_TEMPLATES } from "./letters.js?v=20261225-13";
import { heldInterrupt, openRun, payOffer, paymentRunning } from "./payhold.js?v=20261225-13";
import { codeLabel, logStamp, plainTarget, plainWords, say } from "./words.js?v=20261225-13";
import { OUTSIDE_ATTRS, footerHTML as kitFooter, outsideLink } from "./footer.js?v=20261225-13";
import { payByWords, shortDate } from "./calendar-math.js?v=20261225-13";
import { billFacts, owedSnapshot, paidTotal } from "./owed.js?v=20261225-13";import {
  ALARM_LINE, CODE_HINT, NET_LINE, OFFER_LINE, PIN_LINE, codeDots, groupsToShow, phoneHref,
} from "./hurry.js?v=20261225-13";
import { paymentConfirmState } from "./payconfirm.js?v=20261225-13";
import { agentReplyCard } from "./agent-reply.js?v=20261225-13";
import { jobLinkHtml } from "./job-link.js?v=20261225-13";
import { calendarPage, collectItems } from "./calendar.js?v=20261225-13";
import { ADDON_ONLY, ROLE_LABELS, ROLES, addonBrowser, maskAccount, shortWhen, shortfallOf } from "./office.js?v=20261225-13";
import { TOUR_LINE, TOUR_STEPS, tourWaitingAnswer } from "./tour.js?v=20261225-13";
import { showValue } from "./formbase.js?v=20261225-13";
import { cleanSignInHost } from "./signin-hosts.js?v=20261225-13";
import { ACCESS_NOTE, HANDBOOK } from "./papercabinet.js?v=20261225-13";
import { DEMO_LINE } from "./demopapers.js?v=20261225-13";
import { HARD_LINE, filterChoices } from "./papersearch.js?v=20261225-13";
import { paperAttention } from "./paperdates.js?v=20261225-13";
import { draftsBanner, navAllowed, ownerAlone, rekeyLine, seeAsLine, switchCard } from "./permits.js?v=20261225-13";
import { FILL_IN, NOT_A_BILL, PAY_ASK, VENDOR_WARN, costPerFile, intakeOffer } from "./intake.js?v=20261225-13";

// Chrome compiles pattern="" with the unicodeSets flag. Parentheses and the dash
// have to be escaped, or checkValidity throws and the form never saves.
const PHONE_PATTERN = "[0-9+.\\(\\) \\-]+";

export const BUILD = "20261225-13";
export const LOST_WALLET = "Without a second owner or a next person who has accepted, nobody can open the company's records if the wallet is lost.";
const PRETEND_BUTTON = "Pretend 30 days went by";
function stayHours(s) {
  const hours = Number(s && s.config && s.config.stay_hours);
  return Number.isFinite(hours) && hours > 0 ? Math.trunc(hours) : 0;
}
function asset(path) {
  return `${path}?v=${BUILD}`;
}

const NAV = keep([
  ["dashboard", "Dashboard"],
  ["briefing", "This morning"],
  ["bills", "Bills"],
  ["vendors", "Vendors"],
  ["stock", "Stock"],
  ["calendar", "Calendar"],
  ["reconcile", "Reconcile"],
  ["approvals", "Approvals"],
  ["sheet", "Spreadsheet"],
  ["history", "History"],
  ["reports", "Reports"],
  ["forms", "Forms"],
  ["logins", "Logins"],
  ["team", "Team"],
  ["contacts", "Contacts"],
  ["policies", "Rules & Policies"],
  ["papers", "Papers"],
  ["hurry", "In a hurry"],
  ["messages", "Messages"],
  ["log", "Log"],
  ["notes", "Notes"],
  ["helpers", "Helpers"],
  ["settings", "Settings"],
  ["addons", "Add-ons"],
]);

const HIDEABLE = keep(["sheet", "history", "logins", "log", "alerts", "briefing", "team", "reports"]);

function menuHidden(s, id) {
  if (!HIDEABLE.includes(id)) return false;
  const role = s.me && (s.me.effective_role || s.me.role);
  if (!role || role === "owner") return false;
  const menu = (s.me && s.me.menu) || {};
  return menu[id] === false;
}

function navItems(s) {
  const owner = s.me && (s.me.effective_role || s.me.role) === "owner";
  const switched = !!(s.me && Number(s.me.switch_mode));
  return NAV.filter(([id]) => {
    if ((id === "notes" || id === "helpers") && !owner) return false;
    if (id === "reconcile" && !owner && !(switched && navAllowed(s.me, id))) return false;
    if (switched && !navAllowed(s.me, id)) return false;
    if (id === "papers" && !owner && !s.paperNav) return false;
    if (id === "hurry" && !owner && !s.hurryNav) return false;
    if (id === "stock" && s.officeSupported === false) return false;
    return !menuHidden(s, id);
  });
}

export function footerHTML(extra = "", s) {
  const demo = !!(s && s.config && s.config.mode === "demo");
  return kitFooter(extra, { build: BUILD, demo });
}

function demoBadge(s) {
  return s.config && s.config.mode === "demo" ? `<span class="demo-badge">DEMO: sample data only. Don't enter real passwords, bank or card details.</span>` : "";
}

function practiceBadge(s) {
  if (!s.config) return "";
  if (s.config.ai_mode === "mock") return `<span class="practice-badge">Practice AI: no Lightchain jobs</span>`;
  if (s.config.ai_mode === "live") return `<span class="practice-badge">Betty's AI runs on Lightchain.</span>`;
  return "";
}

function howPays(s) {
  if (s && s.config && s.config.mode === "demo") {
    return `<p class="fine">On a copy you run yourself, Betty signs in to the vendor's own website, or your bank's bill pay. This demo does not open a real vendor site or a bank, and it makes no real payment.</p>${pretendMoney(s)}`;
  }
  return `<p class="fine">Betty signs in to the vendor's own website, or your bank's bill pay, and pays with the payment method your business already saved there: a company card, a bank account (ACH), or bank bill pay. Save that method on each site once, yourself. Betty never types a new card, account or routing number, and stops on any page that asks for one. Bank bill pay works the same way, but hasn't been tested on a real bank yet.</p>`;
}

function whoPaysBox(s, tick) {
  const got = tick
    ? `<label class="check"><input type="checkbox" data-action="pays-ack"${s.paysAck ? " checked" : ""}> Got it</label>`
    : "";
  const lead = s.config && s.config.mode === "demo"
    ? `<p><strong>${esc(PRETEND_MONEY)} The costs below are for a copy you run yourself. Agent Betty (and its maker) never pays for those services, never holds your keys, logins or money.</strong></p>`
    : `<p><strong>You run your own copy, and you pay for and set up your own services. Agent Betty (and its maker) never pays for them, never holds your keys, logins or money.</strong></p>`;
  return `<article class="card who-pays" data-who-pays>
    ${lead}
    <ul>
      <li><strong>Lightchain AI:</strong> your own Lightchain API key, with LCAI prepaid from your wallet. On 2026-12-15 the fee was 0.05 LCAI per job. One sample payment on 2026-12-16 used 3 jobs (0.15 LCAI). Today's fee is not copied here. Set a spend cap on the key.</li>
      <li><strong>Server:</strong> your own Railway account (Hobby is $5 a month and includes $5 of use, read on 2026-12-23; one measurement on 2026-12-17 was about $6.70 a month of use, so a copy that size costs a little over $5), or Docker on your own computer for $0 hosting.</li>
      <li><strong>Chrome mode (preview):</strong> free. It runs on your own computer.</li>
      <li><strong>Optional extras you add yourself later</strong> (any outside service an add-on needs, e.g. a search API key): your own account and key, set in your own .env. None are needed for bill pay.</li>
      <li><strong>The demo at agentbetty.win</strong> is sample data on the maker's key with a small daily cap. It's for trying, not for running a business.</li>
    </ul>
    <p>One measurement, read on 2026-12-17 from a 7-day Railway estimate: the browser was about 549 MB, about $5.40 a month at that size, and the app was about 131 MB, about $1.30 a month. Together that is about $6.70 a month of usage.</p>
    ${got}
  </article>`;
}

function jobLinks(run) {
  const done = ["paid", "failed", "cancelled", "timed_out", "needs_review", "done"].includes(run.status);
  const ids = done ? (run.job_ids || []) : [];
  if (!ids.length) return "";
  return `<p class="fine">${ids.map((id) => jobLinkHtml(id)).join(", ")}</p>`;
}

function endsNote(s) {
  const when = s.config && s.config.demo_ends_on;
  if (!when) return "";
  return `<span>Demo hosting ends on: ${esc(when)}</span>`;
}

export function windowOpen(s) {
  if (!s) return false;
  if (s.pinAsk || s.separateAsk || s.progressOpen || s.noticeHtml) return true;
  if (s.payRun && s.payRun.status === "confirm") return true;
  if (s.autopayRun && s.autopayRun.status === "confirm") return true;
  return false;
}

function capHeld(s) {
  const field = s && s.capField;
  if (!field || typeof field !== "object") return false;
  return !!(String(field.reason || "").trim() && String(field.again || "").trim());
}

export function capNoteHtml(s, where) {
  if (!s || !s.capNote || s.capWhere !== where) return "";
  return `<p class="error" role="status" data-cap-note>${esc(s.capNote)}</p>`;
}

function staleHoldHTML(s) {
  if (!s || !s.staleHold) return "";
  const logins = (s.docs && s.docs.logins) || [];
  const picks = (s.staleHold.conflicts || []).map((row) => {
    const label = row.label || "This field";
    const name = `stale-pick-${row.field}`;
    const yours = showValue(row.yours, row.field, logins);
    const theirs = showValue(row.theirs, row.field, logins);
    return `<fieldset><legend>${esc(label)}</legend><label class="check"><input type="radio" name="${esc(name)}" value="yours"> Yours: ${esc(yours)}</label><label class="check"><input type="radio" name="${esc(name)}" value="theirs"> Theirs: ${esc(theirs)}</label></fieldset>`;
  }).join("");
  return `${picks}<p class="row"><button type="button" data-action="stale-save">Save over the newer copy</button> <button type="button" data-action="stale-drop">Drop my changes</button></p>`;
}

function fieldErrorMark(s) {
  if (!s || !s.fieldError) return "";
  return ` id="field-error" data-field-error`;
}

function windowErrorHTML(s) {
  if (!s || !s.error || !windowOpen(s)) return "";
  const extra = capHeld(s) ? " Trying again will not help today." : "";
  return `<p class="error" role="alert" data-window-error${fieldErrorMark(s)}>${esc(s.error)}${esc(extra)}</p>${staleHoldHTML(s)}`;
}

function err(s) {
  if (!s.error || windowOpen(s)) return "";
  const text = s.errorLink ? `<a href="${esc(s.errorLink)}">${esc(s.error)}</a>` : esc(s.error);
  return `<p class="error"${fieldErrorMark(s)}>${text}</p>${staleHoldHTML(s)}`;
}

function busy(s) {
  return s.busy ? `<p class="fine">${esc(s.busy)}</p>` : "";
}

function signStatement(message) {
  const known = [
    "Sign in to Agent Betty.",
    "Join this Agent Betty company.",
    "Decline this Agent Betty invite.",
  ];
  for (const line of String(message || "").split("\n")) {
    const text = line.trim();
    if (known.includes(text)) return text;
  }
  return "";
}

function signNote(s) {
  if (!s || !s.signMessage) return "";
  const statement = signStatement(s.signMessage);
  const lead = statement ? esc(statement) : "Your sign-in account is asking you to sign.";
  return `<p data-sign-plain>${lead}</p><details class="sign-details"><summary>The exact words you are signing</summary><pre class="sign-message" data-sign-message>${esc(s.signMessage)}</pre></details>`;
}

function connectingPage(s) {
  return `<div class="gate"><div class="gate-body one">
    <section class="card pad">
      <img class="betty-face empty-betty" src="${asset("/brand/betty-face.png")}" alt="">
      <h1>Connecting…</h1>
      <p class="lede">Betty is reaching its server.</p>
    </section>
  </div>${footerHTML("", s)}</div>`;
}

function screenMarkup(s) {
  if (s.connecting) return connectingPage(s);
  if (s.screen === "landing") return landing(s);
  if (s.screen === "terms") return terms(s);
  if (s.screen === "setup") return setupScreen(s);
  if (s.screen === "vault") return vault(s);
  if (s.screen === "pins" || s.screen === "device") return pins(s);
  if (s.screen === "lock") return lock(s);
  if (s.screen === "wait") return wait(s);
  if (s.screen === "offline") return offlinePage(s);
  if (s.screen === "join") return joinCompany(s);
  if (s.screen === "nextline") return nextLinePage(s);
  if (s.screen === "choose") return chooseCompany(s);
  return shell(s);
}

function headingText(html) {
  return String(html || "")
    .replace(/<span class="word-help"[\s\S]*?<\/span>/g, "")
    .replace(/<button\b[\s\S]*?<\/button>/g, "")
    .replace(/<[^>]+>/g, "")
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&amp;/g, "&")
    .replace(/\s+/g, " ")
    .trim();
}

function labelCardTables(html) {
  return String(html || "").replace(/<table class="cards">[\s\S]*?<\/table>/g, (table) => {
    const head = table.match(/<thead>[\s\S]*?<\/thead>/);
    const heads = head ? [...head[0].matchAll(/<th\b[^>]*>([\s\S]*?)<\/th>/g)].map((match) => headingText(match[1])) : [];
    return table.replace(/<tr\b[\s\S]*?<\/tr>/g, (row) => {
      if (row.includes("<th")) return row;
      let index = 0;
      return row.replace(/<td\b([^>]*)>/g, (open, attrs) => {
        const label = heads[index] || "";
        index += 1;
        if (/\bcolspan\b/i.test(attrs) || /\bdata-label\b/.test(attrs)) return open;
        const safe = label.replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;");
        return `<td data-label="${safe}"${attrs}>`;
      });
    });
  });
}

export function renderScreen(s) {
  resetMadeUpLine();
  return labelCardTables(screenMarkup(s));
}

function memberRole(role) {
  if (role === "owner") return "Owner";
  if (role === "approver") return "Approver";
  return "Member";
}

function companyLabel(row) {
  const name = String((row && row.name) || "").trim();
  return name || "Unnamed company";
}

function joinCompany(s) {
  const rows = s.invites || [];
  const blocks = rows.map((row) => `<section class="card pad stack">
      <h1>Join ${esc(companyLabel(row))} as ${memberRole(row.role)}?</h1>
      <p>Invited by ${esc(shortWallet(row.invited_by || ""))}.</p>
      <div class="row">
        <button type="button" class="btn" data-action="answer-invite" data-verb="join" data-member="${esc(row.member_id)}">Join</button>
        <button type="button" class="btn ghost" data-action="answer-invite" data-verb="decline" data-member="${esc(row.member_id)}">Decline</button>
      </div>
    </section>`).join("");
  return `<div class="gate"><div class="gate-body">
    ${blocks}
    ${err(s)}
    ${busy(s)}
  </div></div>`;
}

function takeOverForm(row) {
  const id = esc((row && row.id) || "");
  const business = esc((row && row.business_id) || "");
  const name = String((row && row.name) || "").trim() || "this company";
  const offer = row && row.offer ? String(row.offer) : `You can now take over ${name}`;
  return `<form class="stack">
    <h1>${esc(offer)}</h1>
    <label><input type="checkbox" name="allowed"> I am allowed to act for this company.</label>
    ${pinBox("payment_pin", "Choose a payment PIN")}
    <button type="submit" class="btn" data-action="next-take" data-id="${id}" data-business="${business}">Take over</button>
  </form>`;
}

function nextLineCards(s) {
  return (s.nextLines || []).map((row) => {
    const name = String((row && row.name) || "").trim() || "this company";
    const id = esc(row.id || "");
    const business = esc(row.business_id || "");
    const note = row && row.banner ? `<p role="status">${esc(row.banner)}</p>` : "";
    if (row.can_take) {
      return `<section class="card pad stack">
        ${takeOverForm(row)}
        ${note}
        <button type="button" class="btn ghost" data-action="next-answer" data-choice="stepdown" data-id="${id}" data-business="${business}">Step down</button>
      </section>`;
    }
    if (row.take_on && row.status !== "asked") {
      return `<section class="card pad stack">
        <h1>${esc(name)}</h1>
        ${note}
        <p>You can take over on ${esc(row.take_on)}.</p>
        <button type="button" class="btn ghost" data-action="next-answer" data-choice="stepdown" data-id="${id}" data-business="${business}">Step down</button>
      </section>`;
    }
    if (row.status === "asked") {
      return `<section class="card pad stack">
        <h1>You are asked to be next in line for ${esc(name)}</h1>
        ${note}
        <p>Place ${esc(row.place)}. ${esc(row.words || "")}</p>
        <div class="row">
          <button type="button" class="btn" data-action="next-answer" data-choice="accept" data-id="${id}" data-business="${business}">Accept</button>
          <button type="button" class="btn ghost" data-action="next-answer" data-choice="decline" data-id="${id}" data-business="${business}">Decline</button>
        </div>
      </section>`;
    }
    return `<section class="card pad stack">
      <h1>${esc(name)}</h1>
      ${note}
      <p>You are number ${esc(row.place)} in line.</p>
      <p>${esc(row.words || "")}</p>
      <button type="button" class="btn ghost" data-action="next-answer" data-choice="stepdown" data-id="${id}" data-business="${business}">Step down</button>
    </section>`;
  }).join("");
}

function nextLinePage(s) {
  const blocks = nextLineCards(s);
  return `<div class="gate"><div class="gate-body">
    ${blocks || `<section class="card pad"><h1>Who takes over</h1><p>You are not next in line.</p></section>`}
    ${err(s)}
    ${busy(s)}
  </div></div>`;
}

function chooseCompany(s) {
  const companies = s.companies || [];
  const buttons = companies.map((row) => {
    return `<button type="button" class="btn" data-action="pick-company" data-id="${esc(row.business_id)}">${esc(companyLabel(row))} · ${memberRole(row.role)}</button>`;
  }).join("");
  return `<div class="gate"><div class="gate-body">
    <section class="card pad stack">
      <h1>Which company?</h1>
      <p>This wallet is on more than one company. Pick the one to open.</p>
      ${buttons}
      ${err(s)}
      ${busy(s)}
    </section>
  </div></div>`;
}

function deskBrand(s, heading) {
  const name = String((s && s.deskName) || "").trim();
  const known = name.length > 0;
  const title = known ? name : "Agent Betty";
  const logo = String((s && s.deskLogo) || "");
  const mark = known && logo.startsWith("data:image/")
    ? `<img class="work-logo" alt="" src="${esc(logo)}">`
    : "";
  const nameHtml = heading
    ? `<h1>${esc(title)}</h1>`
    : `<strong class="work-name">${esc(title)}</strong>`;
  const line = heading && !known ? `<p class="lede">Sign in to your company's desk</p>` : "";
  return `<div class="work-brand">${mark}<img class="betty-face" src="${asset("/brand/betty-face.png")}" alt="Betty" width="72" height="72"><div>${nameHtml}${line}</div></div>`;
}

function openCompanyButton(s) {
  if (!s || !s.removedFrom || !s.removedFrom.length) return "";
  return `<div class="row"><button type="button" class="btn" data-action="open-company">Open a new company</button></div>`;
}

function workSignIn(s) {
  const ownerNote = s.config && s.config.owner_required
    ? `<p class="error">Set the owner before the first sign-in.</p><p class="fine">The setup notes explain that step.</p>`
    : "";
  return `<div class="gate work-gate"><div class="gate-body one">
    <section class="card pad stack work-sign">
      ${deskBrand(s, true)}
      <div class="row"><button type="button" class="btn" data-action="sign-in">Sign in</button></div>
      ${openCompanyButton(s)}
      ${s.returnWhy ? `<p class="fine">${esc(s.returnWhy)}</p>` : ""}
      <label class="check"><input id="stay-signed" type="checkbox">Stay signed in on this computer for ${stayHours(s)} hours</label>
      <p class="fine">Tomorrow morning you'll only need your PIN.</p>
      <p class="fine">Shared computer? Leave this off. Each person uses their own sign-in.</p>
      ${ownerNote}
      ${err(s)}
      ${signNote(s)}
      ${busy(s)}
    </section>
  </div>${footerHTML("", s)}</div>`;
}

function landing(s) {
  if (!s.config || s.config.mode !== "demo") return workSignIn(s);
  const demo = s.config && s.config.mode === "demo";
  const ai = s.config && s.config.ai_mode === "mock"
    ? `<span class="practice-badge">Practice mode. No real AI jobs.</span>`
    : (s.config && s.config.ai_mode === "live" ? `<span class="practice-badge">Betty's answers come from a real AI, and it can be wrong.</span>` : "");
  const ownerNote = s.config && s.config.owner_required
    ? `<p class="error">Set the owner before the first sign-in.</p><p class="fine">The setup notes explain that step.</p>`
    : "";
  return `<div class="gate landing-gate">
    <div class="gate-main">
      <div class="hero">
        <div class="hero-badges">${demoBadge(s)}${ai}</div>
        <div class="hero-title">
          <h1><span>Agent Betty</span></h1>
          <p class="lede">Agent Betty helps your business pay its bills. You check the bill, then you tap to pay.</p>
        </div>
        <div class="hero-actions">
          <div class="row">
            <button type="button" class="btn" data-action="sign-in">Sign in</button>
            ${tourStartButton(s)}
          </div>
          ${openCompanyButton(s)}
          ${s.returnWhy ? `<p class="fine">${esc(s.returnWhy)}</p>` : ""}
          ${s.tourDoneOffer ? `<p class="fine">Sign in to use your own company.</p>` : ""}
          <label class="check"><input id="stay-signed" type="checkbox">Stay signed in on this computer for ${stayHours(s)} hours</label>
          <p class="fine">Shared computer? Leave this off. Each person uses their own sign-in.</p>
        </div>
        <div class="fact-group">
          <div class="glass-row">
            <p class="glass">Saved logins open only with your sign-in</p>
            <p class="glass">Betty never pays without your tap + PIN</p>
          </div>
          <p>Bills, vendors, logins, and notes are encrypted in your browser. Invoices from other AI agents and pay-run details are kept on the server so Betty can work.</p>
          <p class="fine">${esc(LOST_WALLET)}</p>
        </div>
        <p class="fine"><a href="/cost#what-it-costs-to-run">What it costs to run</a></p>
        ${videoCard(s)}
        ${ownerNote}
        ${err(s)}
        ${signNote(s)}
        ${busy(s)}
        ${demo ? pretendMoney(s) : ""}
      </div>
      <div class="hero-art motion-hello"><span class="bubble"></span><span class="bubble"></span><span class="bubble"></span><img class="betty-full" src="${asset("/brand/betty-full.png")}" alt="Betty"></div>
    </div>
    ${landingAddons(s.config && s.config.features)}
    ${footerHTML(endsNote(s), s)}
  </div>`;
}

function demoTerms(s) {
  const boxes = [
    "This is a demo. The money is pretend, and Betty makes no real payment for me.",
    "I won't enter real passwords, bank or card details, tax numbers, or private details about a real person or business.",
    "The demo is provided as is, with no warranty. I use it at my own risk, and its authors are not liable for loss from using it, as far as the law allows.",
    "I've read the demo terms and the MIT License.",
  ];
  const ticks = boxes.map((line, i) => `<label class="check"><input type="checkbox" data-action="terms-tick" data-i="${i}"${s.terms[i] ? " checked" : ""}><span>${esc(line)}</span></label>`).join("");
  const ready = boxes.every((_, i) => s.terms[i]);
  return `<div class="gate"><div class="gate-body">
    <section class="card pad">
      ${demoBadge(s)}
      <h1>Before anything else</h1>
      ${pretendMoney(s)}
      <p>This demo is not a bank, a payment service, or financial, tax, or legal advice. Do not use it to run a business.</p>
      <p>Your wallet is used to sign in and to lock your data. Betty never asks for a recovery phrase. ${esc(DEMO_STAMP_LINE)} A new, empty wallet is a good choice.</p>
      <p>The AI is real. It runs on Lightchain and can be wrong. Text you type for the AI is sent to it.</p>
      <p>Bills, vendors, logins, notes, and files you save are locked with your wallet before they are saved. The server keeps that locked text and cannot read it. The server can read ids, wallet addresses, roles, times, spending limits, PIN hashes, activity codes, and an invoice another agent sent: its number, amount, who is paid, and its status. A demo company that nobody uses for 7 days is deleted, including those files and the agent invoices. Checked 2026-12-22: this demo is not keeping a server backup, so a deleted company is not saved by the host. If a backup schedule is turned on, Railway keeps a daily backup for 6 days, a weekly one for 27 days, and a monthly one for 89 days. A backup you download stays on your computer, not on the server.</p>
      <p>The demo can change, reset, or stop at any time.</p>
      <p>${esc(LOST_WALLET)}</p>
      <p><a href="/LICENSE">MIT License</a></p>
    </section>
    <section class="card pad stack">
      ${ticks}
      ${err(s)}
      <div class="row"><button type="button" class="btn" data-action="terms-continue"${ready ? "" : " disabled"}>Continue</button><button type="button" class="btn ghost" data-action="log-off">Not now</button></div>
    </section>
  </div>${footerHTML("", s)}</div>`;
}

const NOTICE_READS = {
  s1: "What Agent Betty is",
  s3: "Betty acts on your instructions",
  s4: "Your wallet, logins, and PINs",
  s5: "Payments made with your login may not be refundable as fraud",
  s6: "Other websites",
  s7: "No advice",
};

function readNotice(id) {
  const name = NOTICE_READS[id];
  if (!name) return "";
  return `<button type="button" class="linkish" data-action="open-notice" data-section="${id}">Read: ${esc(name)}</button>`;
}

function terms(s) {
  if (s.config && s.config.mode === "demo") return demoTerms(s);
  const boxes = [
    ["I am 18 or older.", ""],
    ["I've read and agree to the Agent Betty notice and the MIT License.", "s1"],
    ["I understand Agent Betty is software I run myself (or that the owner of this copy runs), not a service from its authors.", "s1"],
    ["I understand Betty acts on my instructions, and every payment I confirm is authorized by me. I'll check the payee and amount first.", "s3"],
    ["I understand that a bank may not refund a payment I told Betty to make, because I shared my login (Regulation E).", "s5"],
    [`I'm responsible for my wallet, recovery phrase, device and PINs. ${LOST_WALLET}`, "s4"],
    ["I'll only save logins for accounts I own or am allowed to use, and I accept that some websites don't allow bots.", "s6"],
    ["Betty's trends and alerts are not financial advice, and I'm still responsible for paying my bills on time.", "s7"],
    ["I'm authorized to bind this business, and I'm responsible for every member I add and every payment they request or approve, including through the API.", "s3"],
  ];
  const ticks = boxes.map((box, i) => `<label class="check"><input type="checkbox" data-action="terms-tick" data-i="${i}"${s.terms[i] ? " checked" : ""}><span>${esc(box[0])}</span></label>${readNotice(box[1])}`).join("");
  const ready = s.terms.every(Boolean);
  return `<div class="gate"><div class="gate-body">
    <section class="card pad">
      ${demoBadge(s)}
      <h1>Before anything else</h1>
      <p class="lede">Tick every box. The business box is required on every copy.</p>
      <p>A payment still needs your tap and your payment PIN. ${s.config && s.config.mode === "demo" ? esc(PRETEND_MONEY) : "The demo can only pay the sample biller."} Logins stay locked to your wallet. Bills, vendors, logins, and notes are encrypted in your browser. Invoices from other AI agents and pay-run details are kept on the server so Betty can work.</p>
      <p>Agent Betty is MIT licensed, as is, with no warranty.</p>
      ${s.config && s.config.mode === "demo" ? `<p>DEMO: sample data only. Don't enter real passwords, bank or card details.</p><p class="fine">This copy is a demo. Open the demo terms too.</p><button type="button" class="btn ghost under" data-action="open-demo-notice">Demo terms</button>` : ""}
    </section>
    <section class="card pad stack">
      ${ticks}
      ${err(s)}
      <div class="row"><button type="button" class="btn" data-action="terms-continue"${ready ? "" : " disabled"}>Continue</button><button type="button" class="btn ghost" data-action="log-off">Not now</button></div>
    </section>
  </div>${footerHTML("", s)}</div>`;
}

function setupScreen(s) {
  if (s.setupKind === "approver") return approverSetup(s);
  if (s.setupKind === "profile") return profileSetup(s, true);
  return `<div class="gate setup-gate">${setupPanel(s)}${footerHTML("", s)}</div>`;
}

function setupRole(s) {
  return (s.me && (s.me.effective_role || s.me.role)) || "owner";
}

function setupSuccessor(s) {
  const wait = s.me && s.me.pay_wait ? `<p>${esc(s.me.pay_wait)}</p>` : "";
  return `${wait}<a class="btn" href="#/next">Who takes over</a>`;
}

function setupPanel(s) {
  if (setupRole(s) !== "owner") {
    return `<section class="card pad stack">
      <h1>How Betty pays</h1>
      ${howPays(s)}
      <p class="fine">Best practice: make a separate bank sub-user for Betty with view-only or bill-pay-only rights and a low limit, if your bank offers it. Don't give Betty an admin login that can add payees or transfer money.</p>
    </section>`;
  }
  const facts = setupFacts(s);
  const steps = visibleSteps(facts.role, facts.hosted);
  const step = steps.includes(s.setupStep) ? s.setupStep : steps[0];
  const progress = setupMarks(facts);
  const list = steps.map((n) => {
    const done = progress.marks[n] ? " done" : "";
    const on = n === step ? " on" : "";
    return `<button type="button" class="setup-nav${on}${done}" data-action="setup-go" data-step="${n}" aria-current="${n === step ? "step" : "false"}"><span>${n}</span> ${esc(SETUP_LABELS[n])}</button>`;
  }).join("");
  const body = step === 1 ? setupCompany(s)
    : step === 2 ? setupTeam(s)
    : step === 3 ? setupLoginsStep(s)
    : step === 4 ? setupVendors(s)
    : step === 6 ? setupSuccessor(s)
    : setupRules(s);
  const addressNote = s.config && s.config.mode === "demo" ? "" : `<p class="fine">The first time you sign in, Betty remembers the address in the browser bar. After that, sign in at that address, at the public address in the server file, or on this computer. The public demo address does not work on your copy. To use a different address, add it in Settings and sign in there once.</p>`;
  const back = steps.indexOf(step) > 0 ? `<button type="button" class="btn ghost" data-action="setup-back"${s.busy ? " disabled" : ""}>Back</button>` : "";
  const pays = step === 1 ? whoPaysBox(s, true) : "";
  const hold = s.busy ? " disabled" : "";
  return `<div class="setup-layout">
    <nav class="setup-list" aria-label="Setup steps"><h2>Setup</h2>${list}</nav>
    <form class="setup-main card pad stack">
      ${pays}
      <h1>${esc(SETUP_LABELS[step])}</h1>
      ${addressNote}
      <p>${esc(OFFER_LINE)}. <a href="#/hurry">Open In a hurry</a></p>
      <p class="fine">You can skip this and add them later.</p>
      ${body}
      ${err(s)}${busy(s)}
      <div class="row">
        ${back}
        <button type="submit" class="btn" data-sends="pin" data-action="setup-save"${hold}>Save & next</button>
        <button type="button" class="btn ghost" data-action="setup-skip"${hold}>Skip for now</button>
        <button type="button" class="btn ghost" data-action="setup-look"${hold}>Look around first</button>
      </div>
    </form>
  </div>`;
}

function setupCard(s) {
  const setup = s.me && s.me.setup;
  if (!setup) return "";
  const facts = setupFacts(s);
  const progress = setupMarks(facts);
  const shown = { needed: progress.needed, dismissed: !!setup.dismissed, done: progress.done, total: progress.total };
  if (!showSetupCard(shown, facts.role)) return "";
  const steps = visibleSteps(facts.role, facts.hosted);
  const rows = steps.map((n) => {
    const mark = progress.marks[n] ? "Done" : "Not yet";
    return `<li><a href="#/setup" data-action="setup-open" data-step="${n}">${n}. ${esc(SETUP_LABELS[n])}</a> <span class="fine">${mark}</span></li>`;
  }).join("");
  return `<section class="card pad setup-card">
    <h2>Setup ${progress.done} of ${progress.total} done</h2>
    <ol>${rows}</ol>
    <div class="row">
      <a class="btn" href="#/setup" data-action="setup-open">Continue setup</a>
      <button type="button" class="btn ghost" data-action="setup-dismiss">Dismiss</button>
    </div>
  </section>`;
}

function signHostForm(s) {
  if (!s.config || s.config.mode === "demo" || setupRole(s) !== "owner") return "";
  const saved = String(s.config.sign_host || "").trim();
  const pending = String(s.config.sign_host_pending || "").trim();
  const now = saved
    ? `Sign-in works at ${saved}.`
    : "No sign-in address is saved yet. The first sign-in saves the address you opened.";
  const wait = pending ? ` ${pending} starts working after you open it and sign in once.` : "";
  return `<form id="sec-address" class="stack"><h2>Sign-in address</h2>
    <p>${esc(now + wait)} This computer's own address also works. The public demo address does not work on your copy.</p>
    <label>Address<input name="address" value="${esc(pending || saved)}" autocomplete="off"></label>
    <button type="submit" class="btn" data-action="save-sign-host">Save sign-in address</button>
  </form>`;
}

function setupSettings(s) {
  if (setupRole(s) !== "owner") return "";
  return `<section id="sec-setup"><h2>Setup</h2>${setupCard(s)}<p><a class="btn ghost" href="#/setup" data-action="setup-open">Open setup</a></p><p><a href="#/next">Who takes over</a></p></section>`;
}

function shownCompany(s) {
  const saved = (s.docs && s.docs.profile) || {};
  if (!s.config || s.config.mode !== "demo") return saved;
  return fillEmptyProfile(saved, sampleCompany().profile);
}

function profileFieldsForm(s) {
  const demo = s.config && s.config.mode === "demo";
  const d = demo ? fillEmptyProfile(s.setupDraft || {}, sampleCompany().profile) : (s.setupDraft || {});
  const field = (name, label, required) => {
    const phone = name === "phone" ? ` type="text" inputmode="tel" autocomplete="tel" pattern="${PHONE_PATTERN}" title="Digits, brackets, spaces, and dashes"` : "";
    const must = demo ? false : required;
    return `<label>${label}<input name="${name}" data-action="setup-field" data-live="1" value="${esc(d[name] || "")}"${phone}${must ? " required" : ""}></label>`;
  };
  const lede = demo
    ? "The sample company is filled in. Change any line, or leave it."
    : "Legal name, address, city, state, ZIP and phone are required. The rest can wait.";
  return `${madeUpLine(s)}<p class="lede">${lede}</p>
    ${field("legal_name", "Legal name", true)}
    ${field("dba", say("DBA"), false)}
    ${field("address1", "Address line 1", true)}
    ${field("address2", "Address line 2", false)}
    ${field("city", "City", true)}
    ${field("region", "State", true)}
    ${field("postal", "ZIP", true)}
    ${field("country", "Country", false)}
    ${field("phone", "Phone", true)}
    ${field("email", "Email", false)}
    ${field("website", "Website", false)}`;
}

function templateStep(s) {
  const picked = s.templateId || "basic";
  const cards = (s.templates || []).map((tpl) => {
    const names = (tpl.categories || []).map((row) => row.name).join(", ");
    return `<button type="button" class="template-card pad${picked === tpl.id ? " on" : ""}" data-action="pick-template" data-id="${esc(tpl.id)}"><b>${esc(tpl.name || tpl.id)}</b><p class="fine">${esc(names)}</p></button>`;
  }).join("");
  return `<p class="lede">Pick a starting set. You can add to it later. Nothing you add is deleted when you switch.</p><div class="template-grid">${cards}</div>`;
}

let secretMask = null;

function maskSupported() {
  if (secretMask !== null) return secretMask;
  try {
    const probe = document.createElement("input");
    probe.style.webkitTextSecurity = "disc";
    secretMask = probe.style.webkitTextSecurity === "disc";
  } catch (error) {
    secretMask = false;
  }
  return secretMask;
}

function secretField(name, label, extra = "", mode = "") {
  const more = extra ? ` ${extra}` : "";
  const keypad = mode ? ` inputmode="${mode}"` : "";
  const masked = maskSupported();
  const type = masked ? "text" : "password";
  const cover = masked ? ` class="secret" spellcheck="false" autocapitalize="off"` : "";
  return `<label>${label}<input name="${name}" type="${type}" data-secret="1" autocomplete="off"${keypad}${cover}${more}></label>`;
}

function pinBox(name, label, extra = "") {
  return secretField(name, label, extra, "numeric");
}

function pinFields(withButton = true, busy = false) {
  const button = withButton ? `<button type="submit" class="btn" data-sends="pin" data-action="save-setup-pins"${busy ? " disabled" : ""}>Save PINs</button>` : "";
  return `<p class="lede">The login PIN stays on this device. The payment PIN is checked on the server.</p>
    <p class="fine">A different payment PIN adds an extra lock on your money.</p>
    ${pinBox("login_pin", "Login PIN for this device", "required")}
    ${pinBox("pay_pin", "Payment PIN", "required")}
    ${button}`;
}

function setupCompany(s) {
  const pins = s.me && s.me.pin_set ? `<p class="fine">PINs are already set.</p>` : pinFields(false);
  const logo = logoData(s);
  return `${videoCard(s)}
    ${profileFieldsForm(s)}
    ${madeUpLine(s)}<label>Logo, PNG or JPG, 500 KB<input type="file" name="logo" accept="image/png,image/jpeg"></label>
    ${logo ? `<img class="biz-logo" alt="" src="${esc(logo)}">` : ""}
    ${pins}`;
}

function setupTeam(s) {
  return `${teamStep(s)}
    <p class="fine"><a href="#/contacts" data-action="open-contacts">Add employee contacts</a>. Contacts keep names and phones, never pay or bank numbers.</p>
    <p><a href="#/next">Who takes over</a></p>`;
}

function setupLoginsStep(s) {
  const demo = s.config && s.config.mode === "demo";
  const rows = (s.docs.logins || []).map((login) => `<li>${esc(login.label || "Login")} · ${esc(login.site || "")}</li>`).join("");
  return `${howPays(s)}
    <p class="fine">Best practice: make a separate bank sub-user for Betty with view-only or bill-pay-only rights and a low limit, if your bank offers it. Don't give Betty an admin login that can add payees or transfer money.</p>
    <p>A saved login stays read-only until you allow paying from it.</p>
    ${demo ? `<p>The demo uses the sample login. Typed logins stay off.</p>` : `<p><a href="#/logins">Add a login</a> on the Logins page. The password stays in the vault.</p>`}
    ${rows ? `<ul>${rows}</ul>` : `<p class="fine">No logins saved yet.</p>`}`;
}

function setupVendors(s) {
  const rows = (s.docs.vendors || []).map((vendor) => `<li>${esc(vendor.legal_name || vendor.dba || "Vendor")}</li>`).join("");
  const imported = s.setupImport && s.setupImport.headers ? s.setupImport.headers : [];
  const match = imported.length ? setupColumnMatch(s, imported) : "";
  const loaded = s.setupImport ? `<p class="fine">${s.setupImport.rows.length} rows ready to import.</p>` : "";
  return `${madeUpLine(s)}<p class="lede">Add one vendor, or import a CSV or Excel file. Match the columns before you save.</p>
    <p class="fine"><a href="#/contacts" data-action="open-contacts">Add vendor contacts and important websites</a>.</p>
    <label>Name<input name="legal_name" data-action="setup-vendor-field" data-live="1" value="${esc((s.setupVendor || {}).legal_name || "")}"></label>
    <label>Pay site<input name="pay_site" data-action="setup-vendor-field" data-live="1" value="${esc((s.setupVendor || {}).pay_site || "")}"></label>
    ${runInSelect(s.setupVendor || {})}
    <label>Account #<input name="account_number" data-action="setup-vendor-field" data-live="1" value="${esc((s.setupVendor || {}).account_number || "")}"></label>
    <label>Terms<input name="terms" data-action="setup-vendor-field" data-live="1" value="${esc((s.setupVendor || {}).terms || "")}"></label>
    <label>Category<input name="category" data-action="setup-vendor-field" data-live="1" value="${esc((s.setupVendor || {}).category || "")}"></label>
    ${madeUpLine(s)}<label>CSV or Excel<input type="file" name="vendor_file" accept=".csv,.xlsx,text/csv" data-action="setup-vendor-file"></label>
    ${loaded}${match}
    ${rows ? `<ul>${rows}</ul>` : ""}`;
}

function setupColumnMatch(s, headers) {
  const saved = (s.setupImport && s.setupImport.map) || {};
  return columnSelects(headers, VENDOR_MAP_FIELDS, saved, "setup-map");
}

function setupRules(s) {
  const rules = (s.me && s.me.rules) || {};
  const ruleRows = Object.keys(rules).map((key) => {
    const named = codeLabel(key);
    return `<label class="check"><input type="checkbox" name="on-${esc(key)}"${rules[key].on ? " checked" : ""}>${esc(named.plain)}</label>`;
  }).join("");
  const limit = s.me && s.me.spending_limit_cents ? (s.me.spending_limit_cents / 100).toFixed(2) : "";
  const keep = (s.me && s.me.keep_awake) || { mode: "off" };
  const idle = Number((s.me && s.me.idle_minutes) || 5);
  const vendors = (s.docs.vendors || []).map((vendor) => `<option value="${esc(vendor.id)}">${esc(vendor.legal_name || vendor.dba || vendor.id)}</option>`).join("");
  return `<p class="lede">These are the app's limits. Company policy text cannot loosen them.</p>
    <p class="fine"><a href="#/policies" data-action="open-policies">Add company policies</a>. Betty uses these as guidance. They don't change the app's limits; set those in Settings.</p>
    <label>Spending limit, dollars<input name="limit" value="${esc(limit)}" placeholder="Leave blank to keep the current limit"></label>
    ${pinBox("payment_pin", "Payment PIN, only if you change the limit or auto-approve", "data-pin=\"optional\"")}
    ${ruleRows ? `<h2>Alert rules</h2>${ruleRows}` : ""}
    ${autoList(s)}
    ${vendors ? `<label>Vendor<select name="auto_vendor"><option value="">None</option>${vendors}</select></label>
      <label>Max amount<input name="auto_max" placeholder="80.00"></label>
      <label>Days before due<select name="lead_days">${leadOptions(1)}</select></label>` : `<p class="fine">Add a vendor first, then set auto-approve here or on the vendor page.</p>`}
    <h2>Keep awake</h2>
    <label>Betty's browser<select name="mode">
      <option value="off"${keep.mode !== "hours" && keep.mode !== "always" ? " selected" : ""}>Off</option>
      <option value="hours"${keep.mode === "hours" ? " selected" : ""}>During work hours</option>
      <option value="always"${keep.mode === "always" ? " selected" : ""}>Always</option>
    </select></label>
    <h2>Idle lock</h2>
    <label>Lock after<select name="idle_minutes">
      ${[5, 15, 30, 60].map((n) => `<option value="${n}"${n === idle ? " selected" : ""}>${n} min</option>`).join("")}
    </select></label>`;
}

function heldInvites(s) {
  const rows = s.setupInvites || [];
  if (!rows.length) return "";
  return `<ul>${rows.map((row) => `<li>Held until the payment PIN is saved: ${esc(row.wallet)} · ${esc(row.role)}</li>`).join("")}</ul>`;
}

function teamStep(s) {
  const rows = (s.team || []).map((person) => `<tr><td>${esc(shortWallet(person.wallet))}</td><td>${esc(person.role)}</td><td>${esc(person.status)}</td></tr>`).join("");
  return `<table class="cards"><thead><tr><th>Role</th><th>Can do</th></tr></thead><tbody>
      <tr><td>Owner</td><td>Everything: bills, vendors, logins, team, limit, rules, models, Business profile, mark paid.</td></tr>
      <tr><td>Approver</td><td>Read bills, add bills, request payment, approve up to the limit. Can't see saved logins, can't change team, limit, rules, models or the profile.</td></tr>
    </tbody></table>
    <p>Each person uses their own sign-in and sets their own PINs. Never share a sign-in or a PIN. The log records who did what.</p>
    ${madeUpLine(s)}${heldInvites(s)}
    ${rows ? `<table class="cards"><thead><tr><th>${say("Wallet")}</th><th>Role</th><th>Status</th></tr></thead><tbody>${rows}</tbody></table>` : ""}
    <div class="row">
      <label>${say("Wallet")}<input name="wallet" placeholder="0x"></label>
      <label>Role<select name="role"><option value="approver">Approver</option><option value="owner">Owner</option></select></label>
      ${pinBox("payment_pin", "Payment PIN")}
      <button type="button" class="btn" data-sends="pin" data-action="setup-invite">Invite</button>
    </div>
    <p class="fine">Skip for now leaves the team as it is. You can invite people later in Team.</p>`;
}

function doneStep(s) {
  const d = s.setupDraft || {};
  const place = [d.address1, d.city, d.region, d.postal].filter(Boolean).join(", ");
  return `<p class="lede">${esc(d.legal_name || "Business")} is saved.</p>
    <p>${esc(place)}</p>
    <p>${esc(d.phone || "")}</p>
    <p>Change any of this later in Settings.</p>`;
}

function profileSetup(s) {
  return `<div class="gate"><form class="gate-body one">
    <section class="card pad stack">
      <h1>Business profile</h1>
      <p class="lede">This business has a name only. Add the address and phone once.</p>
      ${profileFieldsForm(s)}
      ${err(s)}${busy(s)}
      <button type="submit" class="btn" data-action="setup-next">Save and continue</button>
    </section>
  </form>${footerHTML("", s)}</div>`;
}

function approverSetup(s) {
  if ((s.setupStep || 1) < 2) {
    return `<div class="gate"><form class="gate-body one">
      <section class="card pad stack">
        <h1>Your PINs</h1>
        ${pinFields(true, s.busy)}
        ${err(s)}${busy(s)}
      </section>
    </form>${footerHTML("", s)}</div>`;
  }
  const profile = s.setupProfile;
  const card = profile ? businessBlock(profile, "") : `<p>Waiting for the Owner to share access. The business profile stays unreadable until then.</p>`;
  return `<div class="gate"><div class="gate-body one">
    <section class="card pad stack">
      <h1>You're an Approver</h1>
      ${card}
      <p>An Approver can read bills, add bills, request payment, and approve up to the limit. An Approver can't see saved logins, and can't change the team, the limit, the rules, the models, or the business profile.</p>
      <h2>How Betty pays</h2>
      ${howPays(s)}
      <p class="fine">Best practice: make a separate bank sub-user for Betty with view-only or bill-pay-only rights and a low limit, if your bank offers it. Don't give Betty an admin login that can add payees or transfer money.</p>
      <p>Each person uses their own sign-in and sets their own PINs. Never share a sign-in or a PIN. The log records who did what.</p>
      ${err(s)}${busy(s)}
      <button type="button" class="btn" data-action="setup-next">Continue</button>
      <button type="button" class="btn ghost" data-action="reload-me">Check again</button>
    </section>
  </div>${footerHTML("", s)}</div>`;
}

function vault(s) {
  const first = !s.me.has_pubkey;
  return `<div class="gate"><div class="gate-body">
    <section class="card pad">
      <img class="betty-full vault-betty" src="${asset("/brand/betty-full.png")}" alt="">
      <h1>Lock the vault to this wallet</h1>
    </section>
    <section class="card pad stack">
      <p class="lede">${s.me && s.me.vault_scheme === "v1" ? "Sign to move this vault onto this site. The first signature opens the saved key. The second locks it to this site only." : first ? "Your wallet will be asked to sign twice. The two signatures must match, or this wallet can't lock a vault." : "Sign once to unlock the key already saved for this wallet."}</p>
      <p class="fine">${esc(LOST_WALLET)}</p>
      ${err(s)}${busy(s)}
      <span class="row"><button type="button" class="btn" data-action="vault-sign"${s.busy ? " disabled" : ""}>Lock saved logins</button></span>
    </section>
  </div>${footerHTML("", s)}</div>`;
}

function pins(s) {
  const fresh = s.screen === "pins";
  return `<div class="gate"><form class="gate-body">
    <section class="card pad">
      <h1>${fresh ? "Set both PINs" : "New login PIN for this device"}</h1>
      <p class="lede">${fresh ? "The login PIN stays on this device. The payment PIN is checked on the server." : "Your payment PIN is already set. This only wraps the key on this device."}</p>
      ${fresh ? `<p class="fine">A different payment PIN adds an extra lock on your money.</p>` : ""}
    </section>
    <section class="card pad stack">
      ${pinBox("login_pin", "Login PIN for this device", "required")}
      ${fresh ? pinBox("pay_pin", "Payment PIN", "required") : ""}
      ${err(s)}${busy(s)}
      <button type="submit" class="btn" data-sends="pin" data-action="save-pins"${s.busy ? " disabled" : ""}>Continue</button>
    </section>
  </form>${footerHTML("", s)}</div>`;
}

function whoLine(s) {
  const me = s.me || {};
  let role = "Member";
  if (me.status === "Accepted, needs the key" || me.status === "Invited, not accepted yet") role = me.status;
  else if (me.effective_role === "owner") role = "Owner";
  else if (me.effective_role === "approver") role = "Approver";
  return `Signed in as ${role} · ${shortWallet(me.wallet || "")}`;
}

function shownZone(s) {
  const profile = s.docs && s.docs.profile;
  if (profile && profile.timezone) return profile.timezone;
  return browserZone();
}

export function shownWhen(value, zone) {
  const text = String(value || "").trim();
  if (!text) return "";
  if (/^\d{4}-\d{2}-\d{2}$/.test(text)) return formatLong(text) || text;
  return formatStamp(text, zone);
}

function codeCell(key) {
  const named = codeLabel(key);
  const meaning = named.meaning ? `<span class="fine"> ${esc(named.meaning)}</span>` : "";
  return `${esc(named.plain)}${meaning}`;
}

function outsideAgentLine(row) {
  const name = String((row && row.name) || "").trim() || "Agent";
  const skillName = String((row && row.skill_name) || "").trim();
  const skillId = String((row && row.skill_id) || "").trim();
  const checks = skillName && skillName !== skillId ? skillName : codeLabel(skillId).plain;
  return `${esc(name)} · ${esc(checks)}`;
}

function untilLine(s) {
  if (!s.stay || !s.sessionExp) return "";
  return `Signed in until ${formatClock(s.sessionExp, shownZone(s))}`;
}

function sessionLeave(s) {
  const armed = !!(s && s.removeArmed);
  const removeLabel = armed ? "Yes, remove this computer" : "Remove this computer";
  const removeLine = armed
    ? "Press again to wipe your Betty data on this computer."
    : "Remove this computer wipes your data here after you press it again.";
  return `<div class="stack session-leave">
    <button type="button" class="btn ghost" data-action="log-off">Log off</button>
    <p class="fine">Log off ends this sign-in and keeps your PIN on this computer.</p>
    <button type="button" class="btn ghost" data-action="remove-computer">${removeLabel}</button>
    <p class="fine">${removeLine}</p>
  </div>`;
}

function clockBanner(s) {
  if (!s || !s.clockBanner) return "";
  const back = s.screen === "app" && s.me && s.me.can_come_back
    ? `<button type="button" class="btn" data-action="come-back">I'm back</button>`
    : "";
  return `<div class="banner-demo" role="status" data-clock-banner><p>${esc(s.clockBanner)}</p>${back}</div>`;
}

function payWaitBanner(s) {
  if (!s || !s.me || !s.me.pay_wait || s.screen === "lock") return "";
  if (s.page === "setup" && Number(s.setupStep) === 6) return "";
  return `<div class="banner-demo" role="status" data-pay-wait><p>${esc(s.me.pay_wait)}</p><a class="btn" href="#/next">Who takes over</a></div>`;
}

function heldJobBanner(s) {
  const job = s && s.heldJob;
  if (!job || !job.id) return "";
  const again = job.retry ? `<button type="button" class="btn" data-action="open-job-retry">Try again</button>` : "";
  const typed = job.typed ? ` ${esc(job.typed)}` : "";
  const also = job.also ? `<p>${esc(job.also)}</p>` : "";
  return `<div class="banner-demo" role="status" data-open-job><p>${esc(job.line || "Betty is still working.")}${typed}</p>${also}${again}</div>`;
}

function paymentRunningLine(s) {
  if (!s || s.screen === "lock") return "";
  const note = paymentRunning(s.runs, s.page, s.pageId, s.me && s.me.wallet);
  if (!note) return "";
  return `<div class="banner-demo" role="status" data-pay-running><p><a href="${esc(note.href)}">${esc(note.text)}</a></p></div>`;
}

function lock(s) {
  return `<div class="gate work-gate lock-gate"><form class="gate-body one">
    <section class="card pad stack work-sign">
      ${deskBrand(s, false)}
      ${demoBadge(s)}
      ${clockBanner(s)}
      <h1>Locked</h1>
      <p>${esc(whoLine(s))}</p>
      <p class="fine">Enter your login PIN.</p>
      ${s.lockShare ? `<p data-lock-share>Someone is waiting. Unlock, then press Share access.</p>` : ""}
      <p class="fine"><button type="button" class="linkish" data-action="lock-settings">Change how long until Betty locks</button></p>
      ${pinBox("login_pin", "Login PIN")}
      ${err(s)}${busy(s)}
      <div class="row">
        <button type="submit" class="btn" data-sends="pin" data-action="unlock">Unlock</button>
      </div>
      ${sessionLeave(s)}
    </section>
  </form>${footerHTML("", s)}</div>`;
}

function wait(s) {
  return `<div class="gate"><div class="gate-body one">
    <section class="card pad">
      <img class="betty-face" src="${asset("/brand/betty-face.png")}" alt="" width="88">
      <h1>Waiting for the Owner to share access</h1>
      <p class="lede">Your key is on the team. Bills stay unreadable until the Owner unlocks and shares access.</p>
      <p>Last checked ${esc(s.lastChecked || "")}</p>
      ${sessionLeave(s)}
      <button type="button" class="btn" data-action="reload-me">Check again</button>
    </section>
  </div>${footerHTML("", s)}</div>`;
}

function pinSheetOpen(s) {
  return (s.payRun && s.payRun.status === "confirm") || (s.autopayRun && s.autopayRun.status === "confirm");
}

function tourStartButton(s) {
  if (!s.config || s.config.mode !== "demo") return "";
  return `<button type="button" class="btn ghost" data-action="start-tour">Take the 2-minute tour</button>`;
}

export function walletHelpBody(s) {
  const demo = s.config && s.config.mode === "demo";
  const coins = demo
    ? "This demo needs no coins in it."
    : "Signing in does not spend coins.";
  const tour = demo
    ? `<button type="button" class="btn ghost" data-action="start-tour">Take the tour, no wallet needed</button>`
    : "";
  return `<p>To sign in you need a wallet. A wallet is a free app or browser add-on that proves it is you, like a key.</p><p>${coins}</p><div class="row">${tour}<a class="btn ghost" href="/wallet">How to get a wallet</a></div>`;
}

function tourCard(s) {
  if (s.tour == null || Number.isNaN(Number(s.tour))) return "";
  if (pinSheetOpen(s)) return "";
  const step = Math.max(0, Math.min(TOUR_STEPS.length - 1, Number(s.tour)));
  const row = TOUR_STEPS[step];
  const last = step === TOUR_STEPS.length - 1;
  const back = step === 0 ? " disabled" : "";
  return `<div class="tour-tip" role="dialog" aria-label="Tour" tabindex="-1" data-tour-step="${step}">
    <div class="tour-copy">
      <p><b>Step ${step + 1} of ${TOUR_STEPS.length}. ${esc(row.title)}</b></p>
      <p>${esc(row.text)}</p>
      <p class="tour-sample">${esc(TOUR_LINE)}</p>
    </div>
    <div class="row">
      <button type="button" class="btn ghost" data-action="tour-back"${back}>Back</button>
      <button type="button" class="btn" data-action="tour-next">${last ? "Done" : "Next"}</button>
      <button type="button" class="btn ghost" data-action="tour-skip">Skip tour</button>
    </div>
  </div>`;
}

function tourAskSpot(s) {
  if (!s.tourAsk) return "";
  return `<section class="card pad" data-tour-spot="ask">
    <h2>A sample question</h2>
    <p><b>Question.</b> What is waiting today?</p>
    <p><b>Answer.</b> ${esc(tourWaitingAnswer(s.briefing))}</p>
  </section>`;
}

function offlinePage(s) {
  return `<div class="gate"><div class="gate-body one">
    <section class="card pad">
      <img class="betty-face empty-betty" src="${asset("/brand/betty-face.png")}" alt="">
      <h1>You're offline</h1>
      <p class="lede">Agent Betty couldn't reach its server. The page will try again when the network is back.</p>
      <button type="button" class="btn" data-action="try-again">Try again</button>
    </section>
  </div>${footerHTML("", s)}</div>`;
}

export function shell(s) {
  resetMadeUpLine();
  const page = s.page || "dashboard";
  const widePages = new Set(["sheet", "briefing", "reports", "setup", "contacts", "policies", "messages", "addons", "settings", "reconcile", "agents", "calendar", "stock", "helpers"]);
  const wide = widePages.has(page) ? " layout-wide" : "";
  const links = navItems(s).map(([id, label]) => {
    const extra = id === "messages" && s.messageUnread ? ` (${s.messageUnread})` : "";
    return `<a class="${page === id ? "on" : ""}" href="#/${id}" data-nav="${esc(id)}">${label}${extra}</a>`;
  }).join("");
  const phone = [
    ["dashboard", "Dashboard"],
    ["bills", "Bills"],
    ["approvals", "Approvals"],
    ["history", "History"],
  ].filter(([id]) => navAllowed(s.me, id) && !menuHidden(s, id)).map(([id, label]) => `<a href="#/${id}" data-nav="${esc(id)}">${label}</a>`).join("");
  const moreItems = [
    ["stock", "Stock", "#/stock"],
    ["briefing", "This morning", "#/briefing"],
    ["reports", "Reports", "#/reports"],
    ["forms", "Forms", "#/forms"],
    ["sheet", "Spreadsheet", "#/sheet"],
    ["logins", "Logins", "#/logins"],
    ["vendors", "Vendors", "#/vendors"],
    ["team", "Team", "#/team"],
    ["contacts", "Contacts", "#/contacts"],
    ["policies", "Rules & Policies", "#/policies"],
    ["messages", "Messages", "#/messages"],
    ["log", "Log", "#/log"],
    ["notes", "Notes", "#/notes"],
    ["helpers", "Helpers", "#/helpers"],
    ["alerts", "Alerts", (featureById(s.config && s.config.features, "alerts") || {}).href || "#/alerts"],
    ["settings", "Settings", "#/settings"],
    ["addons", "Add-ons", "#/addons"],
    ["easy", "Easy", "#/easy"],
  ].filter(([id]) => {
    if ((id === "notes" || id === "helpers") && !(s.me && (s.me.effective_role || s.me.role) === "owner")) return false;
    if (id === "stock" && s.officeSupported === false) return false;
    if (!navAllowed(s.me, id)) return false;
    return !menuHidden(s, id);
  });
  const more = s.moreOpen ? `<div class="more-pop">${moreItems.map(([id, label, href]) => `<a href="${href}" data-nav="${esc(id)}">${label}</a>`).join("")}</div>` : "";
  const briefingTop = s.page === "briefing" || menuHidden(s, "briefing") ? "" : `<a class="btn ghost" href="#/briefing">This morning</a>`;
  const bell = menuHidden(s, "alerts") ? "" : `<button type="button" class="bell" data-action="go-alerts">Bell ${s.bell || 0}</button>`;
  const askOpen = s.askOpen ? " ask-open" : "";
  const touring = s.tour != null && !Number.isNaN(Number(s.tour)) ? " touring" : "";
  return `<div class="shell${wide}${askOpen}${touring}">
    <aside class="side">
      <div class="brand">${brandMark(s, false)}<span>${esc(business(s))}</span></div>
      <nav aria-label="Main menu">${links}</nav>
      <div class="built-side">Built on<img src="${asset("/brand/logo.svg")}" alt="Lightchain"></div>
    </aside>
    <div class="main">
      <div class="topbar">
        ${practiceBadge(s)}
        ${browserMark(s)}
        <h1 id="desk-title">${esc(title(s))}</h1>
        ${briefingTop}
        ${s.easyOn ? `<a class="btn ghost" href="#/easy">Easy</a>` : ""}
        <span class="spacer"></span>
        ${bell}
        <button type="button" class="btn ghost" data-action="ask-open">Ask Betty</button>
        <button type="button" class="btn ghost" data-action="toggle-account">Account</button>
      </div>
      ${s.accountOpen ? `<div class="account-pop">
        <p class="who">${esc(whoLine(s))}</p>
        ${tourStartButton(s)}
        ${untilLine(s) ? `<p class="fine">${esc(untilLine(s))}</p>` : ""}
        ${sessionLeave(s)}
      </div>` : ""}
      ${s.config && s.config.mode === "demo" ? `<div class="banner-demo"><p>DEMO: sample data only. Don't enter real passwords, bank or card details.</p></div>` : ""}
      ${s.updateReady ? `<div class="banner-demo"><p>New version of Agent Betty ready.</p><button type="button" class="btn" data-action="reload-build">Reload</button></div>` : ""}
      ${s.demoStale ? `<div class="banner-demo"><p>The sample data is from an older build. Reset sample data (your team stays).</p><button type="button" class="btn" data-action="demo-reset">Reset sample data</button></div>` : ""}
      ${s.chainOk === false ? `<div class="banner-bad">Log was altered</div>` : ""}
      ${s.refreshBanner ? `<div class="banner-bad" role="status" data-refresh-problem><p>${esc(s.refreshBanner)}</p></div>` : ""}
      ${s.budgetWarning ? `<div class="banner-demo" role="status"><p>${esc(s.budgetWarning)}</p></div>` : ""}
      ${s.shareNote ? `<div class="banner-demo" role="status" data-share-note><p>${esc(s.shareNote)}</p>${s.shareRetry ? `<button type="button" class="btn" data-action="share-now">Share access</button>` : ""}</div>` : ""}
      ${clockBanner(s)}
      ${seeAsLine(s.me, s.team)}
      ${payWaitBanner(s)}
      ${heldJobBanner(s)}
      ${paymentRunningLine(s)}
      ${err(s)}${capNoteHtml(s, "page")}${signNote(s)}${busy(s)}
      ${alertLine(s)}
      ${autopayPanel(s)}
      <div class="stage">${tourAskSpot(s)}${pageBody(s)}</div>
      ${tourCard(s)}
      ${footerHTML("", s)}
      ${more}
      <nav class="bottom-nav" aria-label="Phone menu">${phone}<button type="button" data-action="toggle-more">More</button></nav>
    </div>
    ${wide ? "" : rest(s)}
    ${askPanel(s)}
  </div>`;
}

function askPanel(s) {
  if (!s.askOpen) return "";
  const rows = (s.askHistory || []).map((row, index) => {
    const tag = row.mode ? `<span class="fine">${esc(row.mode)}${row.practice ? " · Practice AI" : ""}</span>` : "";
    const buttons = (row.links || []).map((link) => link.paper
      ? `<button type="button" class="btn ghost" data-action="paper-open" data-id="${esc(link.paper)}" data-page="${esc(String(link.page || 1))}">${esc(link.label)}</button>`
      : `<button type="button" class="btn ghost" data-action="ask-go" data-href="${esc(link.href)}">${esc(link.label)}</button>`).join(" ");
    const again = row.retry && row.again
      ? `<button type="button" class="btn" data-action="ask-retry" data-question="${esc(row.again)}">Try again</button>`
      : "";
    const ids = Array.isArray(row.job_ids) && row.job_ids.length ? row.job_ids : (row.job_id ? [row.job_id] : []);
    const job = ids.length ? `<p class="fine">${ids.map((id) => jobLinkHtml(id)).join(", ")}</p>` : "";
    const model = row.model_label || row.model ? `<p class="fine">Model: ${esc(row.model_label || row.model)}</p>` : "";
    const zone = profileZone(s);
    const when = row.draft && row.draft.date
      ? (formatListed(row.draft.date, row.draft.start || "", zone) || [row.draft.weekday, row.draft.date, row.draft.start].filter(Boolean).join(" "))
      : "";
    const otherWhen = row.draft && row.draft.other_date
      ? (formatListed(row.draft.other_date, row.draft.other_start || row.draft.start || "", zone) || row.draft.other_date)
      : "";
    const otherButton = otherWhen && !row.added
      ? `<button type="button" class="btn ghost" data-action="ask-other-when" data-index="${index}">Use the other date: ${esc(otherWhen)}</button>`
      : "";
    const picker = row.draft && row.draft.date && !row.added
      ? `<form class="stack"><p class="fine">Nothing is saved until you tap Save.</p><label>Date<input type="date" name="ask_date" required value="${esc(row.draft.date)}"></label><label>Time<input type="time" name="ask_time" value="${esc(row.draft.start || "")}"></label>${otherButton}<button type="button" class="btn" data-action="ask-add-event" data-index="${index}">Save</button></form>`
      : "";
    const draft = row.draft ? `<section class="cal-card"><h3>Add to calendar</h3><p>${esc(row.draft.title || "Appointment")} · ${esc(when || "date not set")}</p>${row.draft.ask ? `<p>${esc(row.draft.ask)}</p>` : ""}${picker}</section>` : "";
    const helperCard = helperCardHtml(row.helper, index, esc);
    const asked = row.practicePay ? ((s.docs.bills || []).find((item) => item && item.id === row.practicePay) || null) : null;
    const practiceLine = asked ? practiceOffer(s, asked) : "";
    const body = practiceLine || (row.period ? `<div class="ask-period"><p>${esc(row.text)}</p></div>` : `<p>${esc(row.text)}</p>`);
    return `<div>${tag}${body}${draft}${helperCard}${again}${buttons}${model}${job}</div>`;
  }).join("");
  return `<aside class="ask-panel" aria-label="Ask Betty">
    ${madeUpLine(s)}
    <div class="row"><img class="betty-face" src="${asset("/brand/betty-face.png")}" alt="" width="42"><h2>Ask Betty</h2><span class="spacer"></span>
      <button type="button" class="btn ghost" data-action="ask-clear">Clear chat</button>
      <button type="button" class="btn ghost" data-action="ask-open">Close</button></div>
    <div class="ask-log">${rows || "<p class=\"fine\">Ask about a bill, a vendor, a paper, or how a page works.</p>"}</div>
    ${s.aiThinking ? `<p class="fine" data-ai-elapsed>${esc(s.aiThinking)} <span data-ai-seconds>(${Math.max(0, Math.floor(Number(s.aiElapsed) || 0))}s)</span> <button type="button" class="btn ghost" data-action="ai-cancel">Cancel</button></p>` : ""}
    <p class="fine">Your question and the matching bills, contacts and sheet rows are sent to the AI service.</p>
    <p class="fine">${esc(PLAIN.paper)}</p>
    <form class="stack"><label>Question<input name="question" maxlength="500"></label>
      ${capNoteHtml(s, "ask")}
      <div class="row">${s.voiceOn ? `<button type="button" class="btn ghost" data-action="ask-speak">Speak</button>` : ""}
      <button type="submit" class="btn" data-action="ask-send">Send</button></div></form>
  </aside>`;
}

function browserDot(s) {
  if (s && s.tour != null && !Number.isNaN(Number(s.tour))) return "";
  const health = s && s.browserHealth;
  if (health === "up" || health === "asleep" || health === "down") return health;
  return "";
}

function browserMark(s) {
  const state = browserDot(s);
  if (!state) return "";
  const words = state === "down" ? `<span class="browser-state">Browser down</span>` : "";
  return `<span class="browser-dot ${esc(state)}" title="Browser ${esc(state)}"></span>${words}`;
}

function title(s) {
  const names = {
    dashboard: business(s),
    briefing: "This morning",
    bills: "Bills",
    stock: "Stock",
    calendar: "Calendar",
    reconcile: "Reconcile",
    bill: "Invoice",
    approvals: "Approvals",
    sheet: "Spreadsheet",
    history: "History",
    reports: "Reports",
    forms: "Fill a form",
    receipt: "Receipt",
    logins: "Logins",
    vendors: "Vendors",
    vendor: "Vendor",
    team: "Team",
    contacts: "Contacts",
    policies: "Rules & Policies",
    messages: "Messages",
    log: "Activity log",
    settings: "Settings",
    agents: "Agent inbox",
    addons: "Add-ons you can build",
    easy: "Easy",
    alerts: "Alerts",
    companies: "Companies",
    verify: "Receipt check",
    customize: "Customize",
    notes: "Notes",
    helpers: "Helpers",
    setup: "Setup",
    missing: "Not found",
  };
  return names[s.page] || "Agent Betty";
}

function business(s) {
  const profile = s.docs.profile || {};
  return profile.dba || profile.legal_name || profile.name || "Your business";
}

function initials(name) {
  const words = String(name || "").replace(/\([^)]*\)/g, " ").split(/[^A-Za-z0-9]+/).filter(Boolean);
  const letters = words.slice(0, 2).map((word) => word[0].toUpperCase()).join("");
  return letters.slice(0, 2) || "•";
}

function brandMark(s, phone) {
  const logo = logoData(s);
  if (logo) return `<img class="${phone ? "biz-mark phone-mark" : "biz-mark"}" alt="" src="${esc(logo)}">`;
  return `<span class="${phone ? "biz-initials phone-mark" : "biz-initials"}">${esc(initials(business(s)))}</span>`;
}

export function businessBlock(profile, logoSrc) {
  const row = profile || {};
  const legal = row.legal_name || row.name || "";
  const cityLine = [row.city, row.region, row.postal].filter(Boolean).join(", ");
  const address = [row.address1, row.address2, cityLine, row.country].filter(Boolean);
  const contact = [row.phone, row.email].filter(Boolean).join(" · ");
  const tax = last4(row.tax_id);
  const logo = typeof logoSrc === "string" && logoSrc.startsWith("data:image/") ? `<img class="biz-logo" alt="" src="${esc(logoSrc)}">` : "";
  return `<header class="biz-head">${logo}<div><strong>${esc(legal)}</strong>${address.map((line) => `<p>${esc(line)}</p>`).join("")}${contact ? `<p>${esc(contact)}</p>` : ""}${tax ? `<p>Tax ID ••-•••${esc(tax)}</p>` : ""}</div></header>`;
}

function logoData(s) {
  const id = s.docs.profile && s.docs.profile.logo_id;
  const file = id && (s.docs.files || []).find((row) => row.id === id);
  return file && typeof file.data === "string" && file.data.startsWith("data:image/") ? file.data : "";
}

function vendorById(s, id) {
  return s.docs.vendors.find((vendor) => vendor.id === id) || {};
}

function autoRuleFor(s, vendorId) {
  return (s.autoRules || []).find((row) => row.active && row.vendor_id === vendorId) || null;
}

function shiftIso(iso, days) {
  const [y, m, d] = String(iso || "").split("-").map(Number);
  if (!y || !m || !d) return "";
  const date = new Date(Date.UTC(y, m - 1, d));
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

function readyBills(s) {
  const rules = (s.autoRules || []).filter((row) => row.active);
  return (s.docs.bills || []).filter((bill) => {
    if (bill.status !== "Approved, waiting for Betty" || !bill.due_date) return false;
    const rule = rules.find((row) => row.vendor_id === bill.vendor_id);
    if (!rule) return false;
    const lead = Number(rule.lead_days);
    const days = Number.isInteger(lead) && lead >= 0 && lead <= 5 ? lead : 1;
    const start = shiftIso(bill.due_date, -days);
    return s.today >= start && s.today <= bill.due_date;
  });
}

function readyLines(s) {
  return readyBills(s).map((bill) => {
    const practice = practiceOffer(s, bill);
    if (practice) return `<p class="ready-line">${practice}</p>`;
    const vendor = vendorById(s, bill.vendor_id);
    const label = vendor.dba || vendor.legal_name || "Bill";
    return `<p class="ready-line"><a href="#/bill/${esc(bill.id)}">${userText(label)} ${esc(billMoney(bill))} ready, tap to pay</a></p>`;
  }).join("");
}

function autoBadge(bill) {
  return bill && bill.auto ? ` <span class="pill auto">Auto</span>` : "";
}

function leadOptions(current) {
  const picked = Number(current);
  const value = Number.isInteger(picked) && picked >= 0 && picked <= 5 ? picked : 1;
  return [0, 1, 2, 3, 4, 5].map((n) => `<option value="${n}"${n === value ? " selected" : ""}>${n}</option>`).join("");
}

function autoVendorForm(s, vendor) {
  const rule = autoRuleFor(s, vendor.id);
  const max = rule ? formatCents(rule.max_cents) : "";
  return `<form class="stack">
    <h2>Auto-approve monthly</h2>
    <label>Max amount<input name="auto_max" required value="${esc(max)}" placeholder="80.00"></label>
    <label>Days before due<select name="lead_days">${leadOptions(rule ? rule.lead_days : 1)}</select></label>
    <button type="submit" class="btn" data-action="save-auto" data-id="${esc(vendor.id)}">Save auto-approve</button>
  </form>`;
}

function autoList(s) {
  const rows = (s.autoRules || []).filter((row) => row.active);
  const body = rows.map((row) => {
    const vendor = vendorById(s, row.vendor_id);
    const name = vendor.dba || vendor.legal_name || row.vendor_id;
    return `<tr>
      <td>${userText(name)}</td>
      <td>${esc(formatCents(row.max_cents))}</td>
      <td>${esc(shortWallet(row.set_by || ""))}</td>
      <td>${esc(shownWhen(String(row.set_at || "").slice(0, 10), shownZone(s)))}</td>
      <td><button type="button" class="btn ghost" data-action="auto-off" data-id="${esc(row.vendor_id)}">Turn off</button></td>
    </tr>`;
  }).join("");
  const table = rows.length
    ? `<table class="cards"><thead><tr><th>Vendor</th><th>Max</th><th>Set by</th><th>Date</th><th></th></tr></thead><tbody>${body}</tbody></table>`
    : `<p class="fine">No monthly auto-approve rules.</p>`;
  return `<section><h2>Auto-approve</h2>
    <p class="fine">A bill at or under the max skips approval. Paying it still needs one tap and your payment PIN. Ready bills fire at 8:00 AM. Times use ${esc(shownZone(s))}.</p>
    ${table}
  </section>`;
}

function statusLabel(bill, today, activity) {
  return billFacts(bill, today, activity).label;
}

function statusTip(bill, activity) {
  if (bill.status === "Paid" && !paidConfirmed(bill, activity)) return "Marked Paid, but no confirmation is in the log";
  return "";
}

function pill(label, tip) {
  const key = label === "Overdue" ? "overdue"
    : label === "Waiting approval" ? "waiting"
    : label && label.startsWith("Approved") ? "approved"
    : label === "Paid" ? "paid"
    : label === "Needs review" ? "needs" : "unpaid";
  const title = tip ? ` title="${esc(tip)}"` : "";
  return `<span class="pill ${key}"${title}>${esc(label)}</span>`;
}

function easyPage(s) {
  const buttons = EASY_BUTTONS.map((row) => {
    if (row.href) return `<a class="btn easy-btn" href="${row.href}" data-easy="${esc(row.id)}">${esc(row.label)}</a>`;
    return `<button type="button" class="btn easy-btn" data-action="${esc(row.action)}" data-easy="${esc(row.id)}">${esc(row.label)}</button>`;
  }).join("");
  const voice = s.voiceOn
    ? `<p class="fine">Voice is on. Betty can read the briefing. Type the payment PIN. A spoken PIN is ignored.</p>`
    : `<p class="fine">Turn on Voice in Settings to hear the briefing. The payment PIN is always typed.</p>`;
  return `<section class="easy-page"><h2>Easy</h2><div class="easy-grid">${buttons}</div>${voice}</section>`;
}

function letterBox(s, bill) {
  const draft = s.letterDraft && s.letterDraft.billId === bill.id ? s.letterDraft : null;
  const buttons = `<div class="row no-print">
    <button type="button" class="btn ghost" data-action="draft-letter" data-kind="dispute" data-id="${esc(bill.id)}">Dispute letter</button>
    <button type="button" class="btn ghost" data-action="draft-letter" data-kind="late" data-id="${esc(bill.id)}">Late note</button>
  </div>`;
  if (!draft) return buttons;
  return `${buttons}<section class="stack letter-draft"><h3>${esc(draft.title)}</h3>
    <p class="fine">Copy this. Betty does not send it.</p>
    <textarea readonly rows="8">${esc(draft.text)}</textarea>
    <button type="button" class="btn ghost" data-action="copy-letter">Copy</button></section>`;
}

function listedHosts(values) {
  const found = [];
  for (const value of values || []) {
    const host = cleanSignInHost(value);
    if (host && !found.includes(host)) found.push(host);
  }
  return found;
}

function serverSignHosts(s, vendor) {
  const id = vendor && vendor.id;
  if (!id) return [];
  const rows = (s && s.serverSignInHosts) || [];
  return listedHosts(rows.filter((row) => row && row.subject_kind === "vendor" && row.subject_id === id).map((row) => row.host));
}

export function signInHosts(s, vendor) {
  if (!s.me || s.me.effective_role !== "owner") return "";
  const allowed = serverSignHosts(s, vendor);
  const known = new Set(allowed);
  const waiting = listedHosts(vendor.sign_in_hosts).filter((host) => !known.has(host));
  const allowedList = allowed.map((host) => `<li>${esc(host)} <button type="button" class="btn ghost" data-action="remove-sign-host" data-id="${esc(vendor.id)}" data-host="${esc(host)}">Remove</button></li>`).join("");
  const waitingList = waiting.map((host) => `<li>${esc(host)} <span class="fine">Waiting for the payment PIN. Not allowed yet.</span> <button type="button" class="btn" data-action="hand-over-sign-host" data-id="${esc(vendor.id)}" data-host="${esc(host)}">Hand over</button></li>`).join("");
  return `<section class="stack"><h3>Sign-in hosts</h3>
    <p class="fine">A login on another site needs that host here. Adding or removing one needs the payment PIN.</p>
    ${allowedList ? `<ul>${allowedList}</ul>` : `<p class="fine">None yet. The vendor's own site is already allowed.</p>`}
    ${waitingList ? `<h3>Waiting to hand over</h3><p class="fine">These hosts were saved before. They are not allowed until you hand them over with the payment PIN.</p><ul>${waitingList}</ul>` : ""}
    <form class="row"><label>Host<input name="host" placeholder="login.vendor.example" autocomplete="off"></label>
      <button type="submit" class="btn" data-action="add-sign-host" data-id="${esc(vendor.id)}">Add sign-in host</button></form>
  </section>`;
}

function stockPage(s) {
  if (s.officeSupported === false) return `<p>Office spreadsheets need Chrome or Edge on a computer.</p>`;
  if (s.officeLost) {
    return `<div class="stock-page"><p>Betty can't read that folder.</p><button type="button" class="btn under" data-action="office-connect">Reconnect folder</button></div>`;
  }
  const hits = s.officeHits || [];
  const body = hits.map((row) => {
    const tone = row.tone === "out" ? "stock-out" : row.tone === "low" ? "stock-low" : "";
    const where = row.location || [row.file, row.sheet].filter(Boolean).join(" / ");
    const due = row.expected_date ? ` due ${shortWhen(row.expected_date)}` : "";
    const order = row.quantity_on_order ? `${row.quantity_on_order}${due}` : "";
    return `<tr class="${tone}"><td>${esc(row.item_name || "")}</td><td>${esc(row.item_code || "")}</td><td>${esc(row.quantity_on_hand || "")}</td><td>${esc(order)}</td><td>${esc(where)}</td><td>${esc(row.unit_price || "")}</td><td><button type="button" class="btn ghost" data-action="stock-copy" data-id="${esc(row.id || "")}">Copy answer</button></td></tr>`;
  }).join("");
  const owner = s.me && s.me.effective_role === "owner";
  const write = s.docs && s.docs.office && s.docs.office.write_back && owner;
  const needsReorder = (s.officeRows || []).some((row) => (row.kind === "inventory" || row.kind === "purchase_orders") && shortfallOf(row) > 0);
  const empty = owner
    ? `Nothing is here yet. Stock comes from a connected office spreadsheet. <a href="#/settings/office">Settings, Office spreadsheets</a>`
    : "Nothing is here yet. The Owner connects an office spreadsheet.";
  return `<div class="stock-page">
    <input id="stock-query" class="stock-search" data-action="stock-query" data-live="1" value="${esc(s.officeQuery || "")}" placeholder="Search stock" autocomplete="off">
    <p class="row"><span>${esc(s.officeUpdatedLabel || "")}</span>
      <button type="button" class="btn ghost" data-action="office-refresh">Refresh</button>
      ${s.officeMapMore ? `<button type="button" class="btn ghost" data-action="office-map-more">Map more</button>` : ""}
      ${owner && needsReorder ? `<button type="button" class="btn ghost" data-action="office-reorder">Draft a reorder</button>` : ""}</p>
    ${s.officeProgress ? `<p>${esc(s.officeProgress)}</p>` : ""}
    ${s.officeMessage ? `<p>${esc(s.officeMessage)}</p>` : ""}
    ${owner ? ((s.docs && s.docs.poDrafts) || []).filter((draft) => draft && !draft.billed_id).map((draft) => `<form class="row"><p>Purchase order draft${draft.notes ? `: ${esc(draft.notes)}` : ""}</p><label>Invoice number<input name="invoice_number" autocomplete="off"></label><button type="submit" class="btn" data-action="office-draft-invoice" data-id="${esc(draft.id)}">Save the real invoice</button></form>`).join("") : ""}
    ${hits.length ? `<div class="stock-scroll"><table class="cards"><thead><tr><th>Item</th><th>Code</th><th>On hand</th><th>On order</th><th>Location</th><th>Price</th><th></th></tr></thead><tbody>${body}</tbody></table></div>` : `<p>${empty}</p>`}
    ${write && hits[0] ? `<form class="row" data-stock-write><label>On hand for ${esc(hits[0].item_name || "this item")}<input name="qty" value="${esc(hits[0].quantity_on_hand || "")}"></label><button type="submit" class="btn" data-action="office-set-qty" data-id="${esc(hits[0].id || "")}">Save on hand</button></form>
    <form class="row"><label>Sale item<input name="item" value="${esc(hits[0].item_name || "")}"></label><label>Qty<input name="qty"></label><label>Amount<input name="amount"></label><button type="submit" class="btn" data-action="office-add-sale">Add a sale</button></form>` : ""}
  </div>`;
}

function officeSettings(s) {
  if (s.officeSupported === false) {
    return `<section id="sec-office"><h2>Office spreadsheets</h2><p>Office spreadsheets need Chrome or Edge on a computer.</p></section>`;
  }
  const office = (s.docs && s.docs.office) || {};
  const lost = s.officeLost ? `<p>Betty can't read that folder.</p><button type="button" class="btn under" data-action="office-connect">Reconnect folder</button>` : "";
  const files = (s.officeFiles || []).map((file) => `<label class="check"><input type="checkbox" data-action="office-tick" data-path="${esc(file.path)}"${file.ticked ? " checked" : ""}>${esc(file.path)}</label>`).join("");
  const review = s.officeReview ? officeReview(s.officeReview) : "";
  const preview = (s.officePreview || []).length ? officePreview(s) : "";
  const changed = s.officeChanged ? `<p>${esc(s.officeChanged)}</p><button type="button" class="btn ghost under" data-action="office-review-vendors">Review</button>` : "";
  return `<section id="sec-office"><h2>Office spreadsheets</h2>
    <p class="fine">${PLAIN.office}</p>
    ${lost}
    <p class="row"><button type="button" class="btn" data-action="office-connect">${s.officeFolderName ? "Reconnect folder" : "Connect folder"}</button>
      <span>${esc(s.officeFolderName || "")}</span></p>
    <label class="check"><input type="checkbox" data-action="office-write-back"${office.write_back ? " checked" : ""}>Write changes back to the file</label>
    <p class="fine">Off unless you turn it on. Betty can change one on-hand number or add one sales row.</p>
    <p class="fine">Changed copies stay in the Betty backups folder, next to the spreadsheets. Betty keeps the last 20 copies from the past 30 days.</p>
    ${s.officeProgress ? `<p>${esc(s.officeProgress)}</p>` : ""}
    ${files ? `<div class="stack">${files}</div><button type="button" class="btn under" data-action="office-read">Read the ticked files</button>` : ""}
    ${s.officeMapMore ? `<p><button type="button" class="btn ghost" data-action="office-map-more">Map more</button></p>` : ""}
    ${s.officeMessage ? `<p>${esc(s.officeMessage)}</p>` : ""}
    ${changed}
    ${review}
    ${preview}
  </section>`;
}

function officeReview(review) {
  const rows = (review.columns || []).map((col) => {
    const options = ROLES.map((role) => `<option value="${esc(role)}"${col.role === role ? " selected" : ""}>${esc(ROLE_LABELS[role] || role)}</option>`).join("");
    return `<tr><td>${esc((review.headers || [])[col.index] || "")}</td><td>${esc((review.samples || [])[col.index] || "")}</td><td><select data-action="office-role" data-index="${col.index}">${options}</select></td></tr>`;
  }).join("");
  const sure = review.sure ? "" : `<p>Betty isn't sure.</p>`;
  return `${sure}<p>${esc(review.file || "")} / ${esc(review.sheet || "")} · ${esc(review.sheet_kind || "")}</p>
    <table class="cards"><thead><tr><th>Header</th><th>Sample</th><th>Meaning</th></tr></thead><tbody>${rows}</tbody></table>
    <button type="button" class="btn" data-action="office-save-map">Save</button>`;
}

function officePreview(s) {
  const rows = (s.officePreview || []).map((item) => {
    const row = item.row || {};
    const name = row.vendor_name || row.contact_name || "";
    const account = row.account_number ? maskAccount(row.account_number) : "";
    return `<tr><td>${esc(item.kind)}</td><td>${esc(name)}</td><td>${esc(row.website || "")}</td><td>${esc(account)}</td><td>${esc(item.state || "")}</td></tr>`;
  }).join("");
  return `<h3>Import</h3><table class="cards"><thead><tr><th>Kind</th><th>Name</th><th>Website</th><th>Account</th><th></th></tr></thead><tbody>${rows}</tbody></table>
    <button type="button" class="btn" data-action="office-import">Import</button>`;
}

function companiesPage(s) {
  const name = business(s);
  const rows = Array.isArray(s.companies) ? s.companies : [];
  const picks = rows.length > 1
    ? rows.map((row) => `<button type="button" class="btn" data-action="pick-company" data-id="${esc(row.business_id)}">${esc(companyLabel(row))} · ${memberRole(row.role)}</button>`).join("")
    : "";
  const here = picks
    ? `<p>This sign-in is on more than one company. Pick the one to open.</p><div class="row">${picks}</div>`
    : `<p>You are in ${esc(name)}. Betty opens one company at a time.</p><p>To open a different company, sign out and sign in again. If this sign-in is on more than one company, Betty asks which one.</p>`;
  return `<div class="table-card stack">
    ${here}
    <div class="row"><button type="button" class="btn ghost" data-action="log-off">Sign out</button><a class="btn ghost" href="#/addons">Back to add-ons</a></div>
  </div>`;
}

function drawerPeople(s) {
  return (s.team || []).filter((person) => {
    if (!person || person.role === "owner") return false;
    if (person.id && s.me && person.id === s.me.member_id) return false;
    return person.status === "Active" || person.status === "Accepted, needs the key";
  });
}

function drawerAccessForm(s, drawer) {
  const people = drawerPeople(s);
  const picked = new Set(drawer.people || []);
  const ticks = people.map((person) => `<label class="check"><input type="checkbox" name="person" value="${esc(person.id)}"${picked.has(person.id) ? " checked" : ""}> ${esc(shortWallet(person.wallet))}</label>`).join("");
  const mode = drawer.mode === "add" ? "add" : "look";
  return `<form id="drawer-access" class="stack">
    <h3>Who can open this</h3>
    <p>${esc(ACCESS_NOTE)}</p>
    <label class="check"><input type="checkbox" name="everyone"${drawer.everyone ? " checked" : ""}> Everyone on the team, including people who join later</label>
    ${ticks || `<p class="fine">No other people are on the team yet.</p>`}
    <label>What they can do<select name="mode">
      <option value="look"${mode === "look" ? " selected" : ""}>Can look</option>
      <option value="add"${mode === "add" ? " selected" : ""}>Can look and add</option>
    </select></label>
    <p class="fine">Only an Owner can change or delete a paper.</p>
    <label class="check"><input type="checkbox" data-drawer-ask="${esc(drawer.id)}"${drawerIncluded(drawer.id, drawer.name, drawer.ask) ? " checked" : ""}> Include this drawer in Ask Betty</label>
    <p class="fine">Matching lines from this drawer are sent when someone asks.</p>
    <button type="button" class="btn ghost" data-action="drawer-ask" data-id="${esc(drawer.id)}">Save Ask Betty</button>
    <button type="button" class="btn" data-action="drawer-access" data-id="${esc(drawer.id)}">Save who can open this</button>
  </form>`;
}

function paperHardBox(row) {
  const read = row && row.read;
  if (!read || !read.hard) return "";
  if (row.sample) return `<p>${esc(HARD_LINE)}</p><p class="fine">${esc(read.words || "A few words may need to be added.")}</p>`;
  return `<p>${esc(HARD_LINE)}</p><p class="fine">These words stay beside the paper.</p><label>Words<input data-paper-words="${esc(row.id)}" value="${esc(read.words || "")}" maxlength="500"></label><button type="button" class="btn" data-action="paper-words" data-id="${esc(row.id)}">Save words</button>`;
}

function paperSearchBox(s) {
  const choices = filterChoices(s.paperEntries || []);
  const drawer = s.paperDrawerFilter || "";
  const year = s.paperYearFilter || "";
  const person = s.paperPersonFilter || "";
  const drawers = [`<option value="">Every drawer</option>`].concat(choices.drawers.map((item) => `<option value="${esc(item.id)}"${item.id === drawer ? " selected" : ""}>${esc(item.name || "Drawer")}</option>`)).join("");
  const years = [`<option value="">Every year</option>`].concat(choices.years.map((item) => `<option value="${esc(item)}"${item === year ? " selected" : ""}>${esc(item)}</option>`)).join("");
  const people = [`<option value="">Every person</option>`].concat(choices.people.map((item) => `<option value="${esc(item)}"${item === person ? " selected" : ""}>${esc(item)}</option>`)).join("");
  return `<form id="paper-search" class="stack">
    <label>Find<input id="paper-find" name="find" type="search" value="${esc(s.paperQuery || "")}" autocomplete="off"></label>
    <label>Drawer<select id="paper-filter-drawer" name="find-drawer">${drawers}</select></label>
    <label>Year<select id="paper-filter-year" name="find-year">${years}</select></label>
    <label>Person<select id="paper-filter-person" name="find-person">${people}</select></label>
    <label class="check"><input id="paper-filter-soon" name="find-soon" type="checkbox"${s.paperSoon ? " checked" : ""}> Ends soon</label>
    <label class="check"><input id="paper-filter-hard" name="find-hard" type="checkbox"${s.paperHard ? " checked" : ""}> Hard to read</label>
    <div id="paper-hits"></div>
    <button type="button" class="btn ghost" data-action="paper-print-list">Print the list</button>
  </form>`;
}

function paperBackControl(s, row) {
  const id = esc(row.id);
  const drawers = s.drawers || [];
  const home = String(row.drawer_id || "");
  const have = !home || drawers.some((drawer) => drawer.id === home);
  if (have) {
    return `<button type="button" class="btn" data-action="paper-put-back" data-id="${id}">Put it back</button>`;
  }
  const options = drawers.map((drawer) => `<option value="${esc(drawer.id)}">${esc(drawer.name || "Drawer")}</option>`).join("");
  return `<p class="fine">That drawer is gone. Pick another.</p><label>Drawer<select data-paper-back>${options}</select></label><button type="button" class="btn" data-action="paper-put-back" data-id="${id}">Put it back</button>`;
}

function paperCopyLine(s, copy) {
  const id = esc(copy.id);
  const when = formatStamp(copy.created_at, shownZone(s));
  return `<li class="stack"><p>${esc(copy.name || "Older copy")}</p><p class="fine">Saved ${esc(when)}</p><div class="row"><button type="button" class="btn ghost" data-action="paper-open" data-id="${id}">Open</button><button type="button" class="btn" data-action="paper-current" data-id="${id}">Make this the current copy</button></div></li>`;
}

function paperLine(s, row, owner, gone) {
  const id = esc(row.id);
  const older = Number(row.older) > 0 ? `<p class="fine">Older copies use space.</p>` : "";
  const copies = owner && !gone && Array.isArray(row.copies) && row.copies.length
    ? `<ul class="stack">${row.copies.map((copy) => paperCopyLine(s, copy)).join("")}</ul>`
    : "";
  const page = s.paperOpenId === row.id ? String(s.paperPage || 1) : "1";
  const shown = s.paperOpenId === row.id ? `<div data-paper="${id}" data-page="${esc(page)}"></div>` : "";
  let extra = "";
  if (owner && !gone && s.paperMoveId === row.id) {
    const options = (s.drawers || []).map((drawer) => `<option value="${esc(drawer.id)}"${drawer.id === row.drawer_id ? " selected" : ""}>${esc(drawer.name || "Drawer")}</option>`).join("");
    extra = `<p class="fine">People pinned to this paper can still open it.</p><label>Move to<select id="paper-move-drawer">${options}</select></label><button type="button" class="btn" data-action="paper-move-save" data-id="${id}">Move</button>`;
  } else if (owner && !gone && s.paperRenameId === row.id) {
    const card = row.card || {};
    extra = `<label>Name<input id="paper-rename" value="${esc(row.name || "")}" maxlength="120"></label><label>End date<input id="paper-rename-end" type="date" value="${esc(card.end || "")}"></label><label>Answer by<input id="paper-rename-answer" type="date" value="${esc(card.answer || "")}"></label>${remindFields("paper-rename", card.remind, card.remind_on || card.remindOn)}<button type="button" class="btn" data-action="paper-rename-save" data-id="${id}">Save</button>`;
  }
  const back = gone ? paperBackControl(s, row) : "";
  const change = owner && !gone && !row.sample
    ? `<button type="button" class="btn ghost" data-action="paper-move" data-id="${id}">Move</button><button type="button" class="btn ghost" data-action="paper-rename" data-id="${id}">Rename</button><button type="button" class="btn ghost" data-action="paper-replace" data-id="${id}">Replace the file</button><button type="button" class="btn ghost" data-action="hurry-pin-paper" data-id="${id}">Pin on In a hurry</button><button type="button" class="btn ghost" data-action="paper-delete" data-id="${id}">Delete</button>`
    : "";
  const hard = gone ? "" : paperHardBox(row);
  const answer = !gone && row.card && row.card.answer ? String(row.card.answer) : "";
  const end = !gone && row.card && row.card.end ? String(row.card.end) : "";
  const answered = !!(row.read && row.read.answered);
  const late = answer && s.today && answer < s.today && !answered;
  const answerLine = answer ? `<p class="fine">Answer by ${esc(answer)}${late ? " · Late" : ""}${answered ? " · Answered" : ""}</p>${answered ? "" : `<button type="button" class="btn ghost" data-action="paper-answered" data-id="${id}">Answered</button>`}` : "";
  const endLine = end ? `<p class="fine">Ends ${esc(end)}</p>` : "";
  const hint = owner && !gone && s.paperSuggest && s.paperSuggest.id === row.id
    ? `<p>Save this date? ${esc(s.paperSuggest.date)}</p><p>${esc(s.paperSuggest.line || "")}</p><button type="button" class="btn" data-action="paper-date-yes" data-id="${id}">Yes</button><button type="button" class="btn ghost" data-action="paper-date-no" data-id="${id}">No</button>`
    : "";
  return `<li class="stack"><p>${esc(row.name || "Paper")}</p>${older}${copies}${endLine}${answerLine}<div class="row"><button type="button" class="btn ghost" data-action="paper-open" data-id="${id}">Open</button><button type="button" class="btn ghost" data-action="paper-download" data-id="${id}">Download</button><button type="button" class="btn ghost" data-action="paper-print" data-id="${id}">Print</button>${change}${back}</div>${extra}${hint}${hard}${shown}</li>`;
}

function remindFields(prefix, remind, remindOn) {
  const chosen = remindOn ? "date" : String(remind || "");
  const options = [
    ["", "No reminder"],
    ["90", "90 days before"],
    ["60", "60 days before"],
    ["30", "30 days before"],
    ["7", "7 days before"],
    ["3", "3 days before"],
    ["1", "1 day before"],
    ["date", "A date I choose"],
  ].map(([value, label]) => `<option value="${value}"${chosen === value ? " selected" : ""}>${label}</option>`).join("");
  return `<label>Reminder<select id="${prefix}-remind">${options}</select></label><label>Reminder date<input id="${prefix}-remind-on" type="date" value="${esc(remindOn || "")}"></label>`;
}

function paperAddForm(s, drawers, owner) {
  const choices = drawers.filter((drawer) => owner || drawer.mode === "add");
  if (!choices.length) return "";
  const options = choices.map((drawer) => `<option value="${esc(drawer.id)}"${s.paperDrawer === drawer.id ? " selected" : ""}>${esc(drawer.name || "Drawer")}</option>`).join("");
  const files = (s.paperFiles || []).map((file) => esc(file.name || "file")).join(", ");
  const replacing = s.paperReplace ? `<p class="fine">This replaces the saved paper. The older copy is kept, and older copies use space.</p>` : "";
  return `<form class="card pad stack paper-drop" data-paper-drop>
    <p>Drop files here, choose them, or take a photo. Several photos can be one paper.</p>
    ${replacing}
    ${madeUpLine(s)}<input id="paper-files" type="file" multiple data-action="paper-files" accept=".pdf,.jpg,.jpeg,.png,.docx,.xlsx,.csv,.txt,image/*">
    ${madeUpLine(s)}<label class="btn">Take a photo<input id="paper-photo" type="file" accept="image/*" capture="environment" multiple data-action="paper-files"></label>
    ${files ? `<p class="fine">${files}</p><button type="button" class="btn ghost" data-action="paper-clear">Clear the files</button>` : ""}
    <label>Name<input id="paper-name" value="${esc(s.paperName || "")}" maxlength="120"></label>
    <label>Drawer<select id="paper-drawer">${options}</select></label>
    <label>Tags, if you want them<input id="paper-tags" value="${esc(s.paperTags || "")}" maxlength="200"></label>
    <label>Date<input id="paper-date" type="date" value="${esc(s.paperDate || "")}"></label>
    <label>End date<input id="paper-end" type="date" value="${esc(s.paperEnd || "")}"></label>
    <label>Answer by<input id="paper-answer" type="date" value="${esc(s.paperAnswer || "")}"></label>
    ${remindFields("paper", s.paperRemind, s.paperRemindOn)}
    <label>Person or vendor<input id="paper-person" value="${esc(s.paperPerson || "")}" maxlength="80"></label>
    <label>Note<input id="paper-note" value="${esc(s.paperNote || "")}" maxlength="500"></label>
    <label>Phone<input id="paper-phone" value="${esc(s.paperPhone || "")}" maxlength="40"></label>
    <label>Second phone<input id="paper-phone2" value="${esc(s.paperPhone2 || "")}" maxlength="40"></label>
    <label>Hours<input id="paper-hours" value="${esc(s.paperHours || "")}" maxlength="80"></label>
    <label>What they fix<input id="paper-fixes" value="${esc(s.paperFixes || "")}" maxlength="80"></label>
    <label>Policy number<input id="paper-policy" value="${esc(s.paperPolicy || "")}" maxlength="80"></label>
    <label>Claims phone<input id="paper-claims" value="${esc(s.paperClaims || "")}" maxlength="40"></label>
    <label>Landlord<input id="paper-landlord" value="${esc(s.paperLandlord || "")}" maxlength="80"></label>
    <button type="button" class="btn" data-action="paper-save">Save this paper</button>
  </form>`;
}

function papersPage(s) {
  const owner = s.me && (s.me.effective_role || s.me.role) === "owner";
  const demo = !!(s.config && s.config.mode === "demo");
  const drawers = s.drawers || [];
  const closed = !demo && !owner && !drawers.length;
  const move = !demo && owner && s.paperMoves ? `<p><button type="button" class="btn" data-action="move-papers">Move older files into Papers</button></p>` : "";
  const progressText = s.paperReading || s.paperProgress || "";
  const progress = `<p id="paper-progress" role="status">${esc(progressText)}</p>`;
  const cards = drawers.map((drawer, index) => {
    const papers = (s.paperCards || []).filter((row) => row.drawer_id === drawer.id);
    const rows = papers.map((row) => paperLine(s, row, owner, false)).join("");
    const handbook = drawer.id === HANDBOOK ? `<p><a href="#/policies">Open Rules &amp; Policies</a></p><p class="fine">The employee handbook is kept with Rules &amp; Policies.</p>` : "";
    const open = owner && s.drawerId === drawer.id;
    const tools = owner ? `<div class="row">
      <button type="button" class="btn ghost" data-action="drawer-pick" data-id="${esc(drawer.id)}">Who can open this</button>
      ${index > 0 ? `<button type="button" class="btn ghost" data-action="drawer-up" data-id="${esc(drawer.id)}">Move up</button>` : ""}
      ${index < drawers.length - 1 ? `<button type="button" class="btn ghost" data-action="drawer-down" data-id="${esc(drawer.id)}">Move down</button>` : ""}
      <button type="button" class="btn ghost" data-action="drawer-remove" data-id="${esc(drawer.id)}">Remove</button>
    </div>` : "";
    const rename = open ? `<label>Name<input id="drawer-name" value="${esc(drawer.name || "")}" maxlength="80"></label><button type="button" class="btn" data-action="drawer-rename" data-id="${esc(drawer.id)}">Rename</button>${drawerAccessForm(s, drawer)}` : "";
    return `<article class="card pad stack"><h3>${esc(drawer.name || "Drawer")}</h3>${handbook}${tools}${rename}${rows ? `<ul class="stack">${rows}</ul>` : `<p class="fine">No papers in this drawer.</p>`}</article>`;
  }).join("");
  const add = !demo && owner ? `<form class="row"><label>New drawer<input id="new-drawer" maxlength="80"></label><button type="button" class="btn" data-action="drawer-add">Add a drawer</button></form>` : "";
  const deletedRows = (s.paperDeleted || []).map((row) => paperLine(s, row, true, true)).join("");
  const deleted = !demo && owner ? `<section class="card pad stack"><h3>Deleted papers</h3><p class="fine">A deleted paper stays here for 30 days.</p>${deletedRows ? `<ul class="stack">${deletedRows}</ul>` : `<p class="fine">No deleted papers.</p>`}</section>` : "";
  const used = !demo && owner && s.paperUsage ? `<p class="fine">${esc(s.paperUsage)}</p>` : "";
  const adding = demo ? `<p>${esc(DEMO_LINE)}</p>` : paperAddForm(s, drawers, owner);
  const cabinet = closed
    ? `<p>No drawers are open to you.</p>`
    : `${used}${move}${progress}${adding}${add}${cards || `<p class="fine">No drawers yet.</p>`}${deleted}`;
  return `<section class="stack"><h2>Papers</h2>
    <p>Names stay on this device. Every drawer starts private to the Owner.</p>
    ${paperSearchBox(s)}
    ${cabinet}
  </section>`;
}

function hurryHome(s) {
  const owner = s.me && (s.me.effective_role || s.me.role) === "owner";
  if (!owner && !s.hurryNav) return "";
  return `<p class="row"><a class="btn" href="#/hurry">In a hurry</a></p>`;
}

function hurryPhone(value) {
  const href = phoneHref(value);
  const shown = esc(value || "");
  if (!href) return shown;
  return `<a href="${esc(href)}">${shown}</a> <button type="button" class="btn ghost" data-action="hurry-copy" data-phone="${esc(value)}">Copy</button>`;
}

function hurryCardBlock(s, card, owner) {
  const view = card.view || {};
  if (view.missing) return `<article class="hurry-card"><p>${esc(view.line || "")}</p></article>`;
  const late = view.late ? `<p class="hurry-past">This date has passed. ${esc(view.end)}</p>` : (view.end ? `<p>Ends ${esc(view.end)}</p>` : "");
  const bits = [
    view.fixes ? `<p>${esc(view.fixes)}</p>` : "",
    view.landlord ? `<p>${esc(view.landlord)}</p>` : "",
    view.phone ? `<p>${hurryPhone(view.phone)}</p>` : "",
    view.phone2 ? `<p>${hurryPhone(view.phone2)}</p>` : "",
    view.hours ? `<p>${esc(view.hours)}</p>` : "",
    view.claims ? `<p>Claims ${esc(view.claims)}</p>` : "",
    view.policy ? `<p>Policy ${esc(view.policy)}</p>` : "",
    view.note ? `<p>${esc(view.note)}</p>` : "",
    late,
  ].join("");
  const open = view.open ? `<button type="button" class="btn" data-action="paper-open" data-id="${esc(view.open)}">${esc(view.openLabel || "Open paper")}</button>` : "";
  const pin = owner && card.target_kind === "paper"
    ? `<p>${esc(PIN_LINE)}</p><button type="button" class="btn" data-action="hurry-pin" data-id="${esc(card.id)}">Pin this paper</button><button type="button" class="btn ghost" data-action="hurry-unpin" data-id="${esc(card.id)}">Unpin</button>`
    : "";
  const remove = owner ? `<button type="button" class="btn ghost" data-action="hurry-remove-card" data-id="${esc(card.id)}">Remove</button>` : "";
  return `<article class="hurry-card"><h3>${esc(view.name || "Card")}</h3>${bits}${open}${pin}${remove}</article>`;
}

function hurryCodeBlock(s, code, owner) {
  const shown = s.codeShown && s.codeShown.id === code.id;
  const body = shown
    ? `<p class="hurry-code">${esc(s.codeShown.text || "")}</p><button type="button" class="btn ghost" data-action="hurry-hide-code" data-id="${esc(code.id)}">Hide</button>`
    : `<p>${esc(codeDots())}</p><button type="button" class="btn" data-action="hurry-show-code" data-id="${esc(code.id)}">Show</button>`;
  const phone = code.phone ? `<p>${hurryPhone(code.phone)}</p>` : "";
  const stale = owner && code.stale && code.stale.length ? `<p>Change these codes</p><p class="fine">${esc(ALARM_LINE)}</p>` : "";
  const remove = owner ? `<button type="button" class="btn ghost" data-action="hurry-remove-code" data-id="${esc(code.id)}">Remove</button>` : "";
  return `<article class="hurry-card"><h3>${esc(code.label || "Code")}</h3>${phone}${body}${stale}${remove}</article>`;
}

function hurryLooks(s, owner) {
  if (!owner) return "";
  const rows = (s.activity || []).filter((row) => row && row.action === "code shown");
  if (!rows.length) return "";
  const items = rows.map((row) => {
    const code = (s.hurryCodes || []).find((item) => item.id === row.target);
    const label = code && code.label ? code.label : "A code";
    return `<li>${esc(label)} · ${esc(hurryPersonName(s, row.wallet || ""))} · ${esc(formatStamp(row.ts, shownZone(s)))}</li>`;
  }).join("");
  return `<section class="card pad"><h3>Who looked at this code</h3><ul>${items}</ul></section>`;
}

function hurryPersonName(s, wallet) {
  const named = addedByName(s, wallet);
  if (named && !/^0x/i.test(named)) return named;
  return "You";
}

function hurryPage(s) {
  const owner = !!(s.me && (s.me.effective_role || s.me.role) === "owner");
  const groups = s.hurryGroups || [];
  const cards = s.hurryViews || s.hurryCards || [];
  const codes = s.hurryCodes || [];
  const shown = groupsToShow(groups, cards, codes);
  const sections = shown.map((group, index) => {
    const mine = cards.filter((card) => card.group_id === group.id).map((card) => hurryCardBlock(s, card, owner)).join("");
    const locks = codes.filter((code) => code.group_id === group.id).map((code) => hurryCodeBlock(s, code, owner)).join("");
    const tools = owner ? `<div class="row">
      <label>Name<input id="hurry-name-${esc(group.id)}" value="${esc(group.name || "")}" maxlength="80"></label>
      <button type="button" class="btn ghost" data-action="hurry-rename" data-id="${esc(group.id)}">Rename</button>
      ${index > 0 ? `<button type="button" class="btn ghost" data-action="hurry-up" data-id="${esc(group.id)}">Move up</button>` : ""}
      ${index < shown.length - 1 ? `<button type="button" class="btn ghost" data-action="hurry-down" data-id="${esc(group.id)}">Move down</button>` : ""}
      <button type="button" class="btn ghost" data-action="hurry-remove-group" data-id="${esc(group.id)}">Remove</button>
    </div>` : "";
    return `<section class="card pad stack"><h3>${esc(group.name || "Group")}</h3>${tools}${mine}${locks}</section>`;
  }).join("");
  const offer = owner && !cards.length && !s.hurrySkipped && !s.hurryOffered
    ? `<section class="card pad"><p>${esc(OFFER_LINE)}</p><button type="button" class="btn" data-action="hurry-offer">Add them</button> <button type="button" class="btn ghost" data-action="hurry-skip">Skip</button></section>`
    : "";
  const groupOptions = groups.map((group) => `<option value="${esc(group.id)}">${esc(group.name || "Group")}</option>`).join("");
  const people = owner ? (s.team || []).filter((person) => person && person.id && person.role !== "owner").map((person) => {
    return `<label class="check"><input type="checkbox" name="hurry-person" value="${esc(person.id)}"> ${esc(hurryPersonName(s, person.wallet || person.id))}</label>`;
  }).join("") : "";
  const targets = [];
  for (const row of (s.docs && s.docs.contacts) || []) targets.push(["contact", row.id, row.name || row.title || "Contact"]);
  for (const row of (s.docs && s.docs.vendors) || []) targets.push(["vendor", row.id, row.legal_name || row.name || "Vendor"]);
  for (const row of s.paperCards || []) targets.push(["paper", row.id, row.name || "Paper"]);
  const targetOptions = targets.map(([kind, id, label]) => `<option value="${esc(kind)}:${esc(id)}"${s.hurryPinPaper && kind === "paper" && id === s.hurryPinPaper ? " selected" : ""}${s.hurryPinContact && kind === "contact" && id === s.hurryPinContact ? " selected" : ""}>${esc(label)}</option>`).join("");
  const add = owner ? `<form class="card pad stack">
    <h3>Add a card</h3>
    <label>Group<select id="hurry-group">${groupOptions}</select></label>
    <label>Points at<select id="hurry-target">${targetOptions}</select></label>
    <label class="check"><input id="hurry-everyone" type="checkbox"> Whole team</label>
    ${people}
    <button type="button" class="btn" data-action="hurry-save-card">Save card</button>
  </form>
  <form class="card pad stack">
    <h3>Add a code</h3>
    <p class="fine">${esc(CODE_HINT)}</p>
    <p class="fine">${esc(ALARM_LINE)}</p>
    <label>Group<select id="hurry-code-group">${groupOptions}</select></label>
    <label>Label<input id="hurry-code-label" maxlength="80"></label>
    <label>Alarm company phone<input id="hurry-code-phone" maxlength="40"></label>
    <label>Code<input id="hurry-code" type="${maskSupported() ? "text" : "password"}" data-secret="1" autocomplete="off" maxlength="80"${maskSupported() ? ' class="secret" spellcheck="false" autocapitalize="off"' : ""}></label>
    ${people}
    <button type="button" class="btn" data-action="hurry-save-code">Save code</button>
  </form>` : "";
  const print = `<p class="row"><label class="check"><input id="hurry-print-policy" type="checkbox"> Include policy numbers</label><button type="button" class="btn ghost" data-action="hurry-print">Print for the wall</button></p>`;
  return `<section class="stack"><h2>In a hurry</h2>
    <p>${esc(NET_LINE)}</p>
    ${offer}
    ${sections || (owner ? `<p class="fine">No cards yet.</p>` : `<p>Nothing is shared with you.</p>`)}
    ${print}
    ${add}
    ${hurryLooks(s, owner)}
  </section>`;
}

function pageBody(s) {
  const fn = {
    dashboard: dashboard,
    briefing: briefingPage,
    bills: bills,
    stock: stockPage,
    calendar: calendarPage,
    reconcile: reconcilePage,
    bill: billDetail,
    approvals: approvals,
    sheet: sheet,
    history: history,
    reports: reportsPage,
    forms: formsPage,
    receipt: receipt,
    logins: logins,
    vendors: vendors,
    vendor: vendorForm,
    team: team,
    next: nextPage,
    handover: handPage,
    log: logPage,
    settings: settings,
    agents: agentsPage,
    alerts: alerts,
    companies: companiesPage,
    verify: verifyPage,
    customize: customizePage,
    notes: notesPage,
    helpers: helpersBody,
    contacts: contactsPage,
    policies: policiesPage,
    papers: papersPage,
    hurry: hurryPage,
    messages: messagesPage,
    addons: () => addonHtml({ spa: true, features: s.config && s.config.features }),
    easy: easyPage,
    setup: setupPanel,
  }[s.page] || missing;
  return fn(s);
}

function videoCard(s) {
  const slot = videoSlot(s.config && s.config.video_url);
  if (slot.kind === "video") {
    return `<article class="card costs video-card"><h2>Watch how Betty works</h2><video controls preload="none" poster="${asset("/brand/betty-face.png")}" src="${esc(slot.src)}"></video></article>`;
  }
  if (slot.kind === "link") {
    const host = hostOf(slot.href);
    const label = host ? `Watch how Betty works on ${host}` : "Watch how Betty works";
    return `<article class="card costs video-card"><p>${outsideLink(slot.href, "▶ " + label)}</p></article>`;
  }
  return "";
}

function shownModel(s, kind) {
  const picked = s.me && s.me.models && s.me.models[kind];
  if (picked && String(picked).toLowerCase() !== "auto") return String(picked);
  return (s.config && s.config.auto_model) || "";
}

function shownFee(s, model) {
  const live = (s.liveModels || []).find((item) => item && item.id === model);
  if (live && live.fee !== undefined && live.fee !== null && live.fee !== "") return live.fee;
  const autoName = (s.config && s.config.auto_model) || "";
  if (model && model === autoName && s.config && s.config.auto_fee !== undefined && s.config.auto_fee !== null && s.config.auto_fee !== "") {
    return s.config.auto_fee;
  }
  return "";
}

function chatFee(s) {
  const model = shownModel(s, "chat");
  const fee = shownFee(s, model);
  if (model && fee !== "") return `${model} · ${fee} LCAI per briefing`;
  if (fee !== "") return `${fee} LCAI per briefing`;
  return "The price is on the model list.";
}

function fileFee(s) {
  return costPerFile(s.liveModels, shownModel(s, "read"));
}

function greetDay(iso) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(String(iso || ""))) return "";
  const text = new Date(`${iso}T12:00:00Z`).toLocaleDateString("en-US", {
    weekday: "long", month: "long", day: "numeric", timeZone: "UTC",
  });
  return text.replace(/\u202f/g, " ").replace(/\u00a0/g, " ");
}

export function morningLineText(row) {
  const when = formatLong(row.due) || row.due;
  const who = [row.vendor, row.invoice, row.amount].filter(Boolean);
  const title = String(row.title || "").trim();
  if (who.length) {
    const bits = [...who];
    if (title && !bits.includes(title)) bits.push(title);
    if (when && !bits.includes(when)) bits.push(when);
    return bits.join(" · ");
  }
  return [row.title || row.label, when].filter(Boolean).join(" · ");
}

function morningPractice(s, row) {
  if ((row.verb || "Open") !== "Pay") return "";
  const id = String(row.href || "").split("/").pop();
  const bill = ((s.docs && s.docs.bills) || []).find((item) => item && item.id === id);
  return bill ? practiceOffer(s, bill) : "";
}

function morningBlock(s, section) {
  const rows = section.items.map((row) => {
    const href = row.go || row.href;
    const verb = row.verb || "Open";
    const practice = morningPractice(s, row);
    const control = practice || `<a class="btn" href="${esc(href)}">${esc(verb)}</a>`;
    return `<p class="morning-line"><span>${esc(morningLineText(row))}</span>${control}</p>`;
  }).join("");
  return `<section class="morning-block"><h2>${esc(section.title)}</h2>${rows}</section>`;
}

function briefingTail(s, data) {
  const says = data.summary ? `<p>${esc(data.summary)}</p>` : "";
  const owedLine = Number.isFinite(Number(data.owed_cents)) ? `<p>Owed ${esc(formatCents(data.owed_cents))}</p>` : "";
  const modelLine = data.modelLabel ? `<p class="fine">Model: ${esc(data.modelLabel)}</p>` : "";
  const voice = s.voiceOn ? `<button type="button" class="btn ghost" data-action="read-briefing">Read it to me</button>` : "";
  return `${says}${owedLine}${modelLine}${capNoteHtml(s, "summary")}${autopayCheckButton(s)}${practiceHeldHtml(s)}<div class="row no-print">${voice}<button type="button" class="btn ghost" data-action="print-briefing">Print</button></div>`;
}

function morningStatus(data) {
  return morningStatusLines(data).map((line) => {
    const mark = line === CALENDAR_MISSING ? "data-morning-calendar" : "data-morning-loading";
    return `<p class="fine" ${mark}>${esc(line)}</p>`;
  }).join("");
}

function paperMorning(s) {
  const box = paperAttention(s.paperEntries || [], s.today || "");
  const ending = box.ending.map((row) => `<li><a href="#/papers">${esc(row.name || "Paper")}</a> · ${esc(row.end)}</li>`).join("");
  const answers = box.answers.map((row) => `<li><a href="#/papers">${esc(row.name || "Paper")}</a> · ${esc(row.answer)}${row.late ? " · Late" : ""} <button type="button" class="btn ghost" data-action="paper-answered" data-id="${esc(row.id)}">Answered</button></li>`).join("");
  if (!ending && !answers) return "";
  const title = ending ? `<h2>Papers ending soon</h2><ul class="stack">${ending}</ul>` : "";
  const answerBlock = answers ? `<h3>Answer by</h3><ul class="stack">${answers}</ul>` : "";
  return `<section class="card pad stack">${title}${answerBlock}</section>`;
}

function briefingPage(s) {
  const data = s.briefing || { morning: [], ready: false, runsReady: false, calendarReady: true };
  const hello = `<h1 class="morning-hello">Good morning, ${esc(business(s))}.</h1><p class="fine">${esc(greetDay(s.today))}</p>`;
  const ready = data.ready === true ? "1" : "0";
  const status = morningStatus(data);
  if (data.quiet) {
    return `<div class="briefing-panel morning-page" data-morning-ready="${ready}">${pretendMoney(s)}${hello}
      <div class="morning-quiet"><img class="betty-face" src="${asset("/brand/betty-face.png")}" alt="" width="72" height="72"><div><p>Nothing needs you this morning.</p><a class="btn" href="#/dashboard">Dashboard</a></div></div>
      ${draftsBanner(s)}${paperMorning(s)}${status}${briefingTail(s, data)}
    </div>`;
  }
  const blocks = (data.morning || []).map((section) => morningBlock(s, section)).join("");
  const paid = data.paid && data.paid.items && data.paid.items.length ? morningBlock(s, data.paid) : "";
  const rest = data.rest ? `<p class="fine">Nothing else needs you.</p>` : "";
  return `<div class="briefing-panel morning-page" data-morning-ready="${ready}">${pretendMoney(s)}${hello}${draftsBanner(s)}${blocks}${paid}${paperMorning(s)}${status}${rest}${briefingTail(s, data)}</div>`;
}

function dashboard(s) {
  const today = s.today;
  const snap = owedSnapshot(s.docs.bills, today, s.activity);
  const month = today.slice(0, 7);
  const monthPaid = paidTotal(s.docs.bills, today, s.activity, month);
  const ordered = dashOrder(s.docs.bills, today, s.activity);
  const rows = ordered.slice(0, s.dashLimit || ordered.length);
  const weekName = snap.week.phrase ? `Due this week (${snap.week.phrase})` : "Due this week";
  return `${pretendMoney(s)}<p class="fine">${esc(dashLine(s))}</p>
    <p class="fine">${esc(todayLine(s))}</p>
    ${setupCard(s)}
    ${draftsBanner(s)}
    ${paperMorning(s)}
    ${hurryHome(s)}
    ${readyLines(s)}
    ${reportReadyLines(s)}
    ${autopayCheckButton(s)}
    <div class="tiles">
      <div class="tile"><i class="fine">Owed</i><b data-count="${snap.owed}">${esc(formatCents(snap.owed))}</b></div>
      <div class="tile hot"><i class="fine">Overdue</i><b data-count="${snap.overdue}">${esc(formatCents(snap.overdue))}</b></div>
      <div class="tile"><i class="fine">${esc(weekName)}</i><b>${snap.week.bills.length} bills</b></div>
      <div class="tile"><i class="fine">Paid this month</i><b data-count="${monthPaid}">${esc(formatCents(monthPaid))}</b></div>
    </div>
    <p class="row"><a class="btn" href="#/forms">Fill a form</a><a class="btn ghost" href="#/reports">Reports</a></p>
    <div class="table-card dash-bills">
      <h2>Bills <a href="#/bills">Open the full list</a></h2>
      ${rows.length ? billTable(s, rows) : `<div><img class="betty-face empty-betty" src="${asset("/brand/betty-face.png")}" alt=""><p>That's every bill. Nice and tidy.</p></div>`}
    </div>`;
}

function dashOrder(bills, today, activity) {
  return [...bills].sort((a, b) => {
    const rank = (bill) => (billFacts(bill, today, activity).overdue ? 0 : 1);
    const byLate = rank(a) - rank(b);
    if (byLate) return byLate;
    return String(a.due_date || "9999").localeCompare(String(b.due_date || "9999"));
  });
}

function todayLine(s) {
  const items = collectItems(s);
  const appts = items.filter((item) => item.date === s.today && item.kind === "appointment").length;
  const pay = items.filter((item) => item.date === s.today && item.kind === "payby").length;
  const apptWord = appts === 1 ? "appointment" : "appointments";
  const billWord = pay === 1 ? "bill" : "bills";
  const zone = shownZone(s);
  return `Today: ${appts} ${apptWord}, ${pay} ${billWord} to pay by today (${zone}).`;
}

function dashLine(s) {
  const paid = s.docs.bills.filter((bill) => billFacts(bill, s.today, s.activity).state === "paid").length;
  const review = s.docs.bills.filter((bill) => bill.status === "Needs review").length;
  const ready = s.config && s.config.pay_ready ? "Pay now is ready" : "Betty's browser is not set on this copy.";
  return `${paid} paid · ${review} needs review · ${ready}`;
}

function billListColumns(s) {
  const cols = s.billColumns && s.billColumns.length ? s.billColumns : billColumns(s.docs.customize);
  return cols.filter((col) => !(s.sheet && s.sheet.hidden || []).includes(col[0]));
}

function payByPhrase(s, bill) {
  if (!bill || !bill.due_date) return "";
  if (String(bill.status || "").toLowerCase().startsWith("paid")) return "";
  const lead = s.me && Number.isFinite(Number(s.me.pay_lead_days)) ? Number(s.me.pay_lead_days) : 3;
  return payByWords(s.today, bill.due_date, lead, (iso) => formatListed(iso, "", shownZone(s)) || shortDate(iso));
}

function billListCell(s, bill, key) {
  if (key.startsWith("c_")) {
    const value = bill.custom && bill.custom[key.slice(2)];
    return value === undefined || value === null ? "" : String(value);
  }
  const vendor = vendorById(s, bill.vendor_id);
  const label = statusLabel(bill, s.today, s.activity);
  if (key === "vendor") return vendor.legal_name || "Vendor";
  if (key === "invoice") return bill.invoice_number || "";
  if (key === "invoice_date") return formatLong(bill.invoice_date);
  if (key === "received") return formatLong(bill.date_received);
  if (key === "amount") return billMoney(bill);
  if (key === "due") {
    const extra = payByPhrase(s, bill);
    return extra ? `${formatLong(bill.due_date)} · ${extra}` : formatLong(bill.due_date);
  }
  if (key === "terms") return vendor.terms || "";
  if (key === "category") return bill.category || vendor.category || "";
  if (key === "status") return label;
  if (key === "paid_date") return bill.paid_date ? formatLong(bill.paid_date) : "";
  if (key === "conf") return bill.conf_number || "";
  if (key === "approved") return bill.approved_by || "";
  if (key === "notes") return bill.notes || "";
  return displayCell(key, "");
}

function billTable(s, rows) {
  const cols = billListColumns(s);
  const head = cols.map((col) => `<th>${esc(col[1])}</th>`).join("");
  const body = rows.map((bill) => {
    const facts = billFacts(bill, s.today, s.activity);
    const label = facts.label;
    const late = facts.overdue ? " overdue" : "";
    const cells = cols.map((col) => {
      if (col[0] === "vendor") {
        return `<td><a class="vendor-name" href="#/bill/${esc(bill.id)}">${esc(billListCell(s, bill, col[0]))}</a></td>`;
      }
      if (col[0] === "paid_date" && paidConfirmed(bill, s.activity)) {
        return `<td><span class="date">${esc(formatLong(bill.paid_date))}</span> <a class="paid-badge" href="#/bill/${esc(bill.id)}">PAID IN FULL</a></td>`;
      }
      if (col[0] === "status") {
        const practice = bill.status === "Approved, waiting for Betty" ? practiceOffer(s, bill) : "";
        return `<td>${pill(label, statusTip(bill, s.activity))}${autoBadge(bill)}${practice}</td>`;
      }
      const cls = col[0] === "amount" ? "amt" : (col[0] === "due" ? "date" : "");
      return `<td${cls ? ` class="${cls}"` : ""}>${esc(billListCell(s, bill, col[0]))}</td>`;
    }).join("");
    return `<tr class="${late.trim()}">${cells}</tr>`;
  }).join("");
  const toggles = (s.billColumns && s.billColumns.length ? s.billColumns : billColumns(s.docs.customize)).map((col) => `<label class="check"><input type="checkbox" data-action="sheet-col" data-key="${esc(col[0])}"${(s.sheet && s.sheet.hidden || []).includes(col[0]) ? "" : " checked"}>${esc(col[1])}</label>`).join("");
  return `<div class="cols">${toggles}</div><div class="bill-scroll"><table class="cards"><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div>`;
}

function canAddDraft(s) {
  if (!s.me) return false;
  if (s.me.effective_role === "owner") return true;
  return !!(Number(s.me.switch_mode) && Number((s.me.switches || {}).drafts) === 1);
}

function fillMark(value, key) {
  const gaps = value && Array.isArray(value.gaps) ? value.gaps : [];
  return gaps.includes(key) ? ` <span class="fine">${esc(FILL_IN)}</span>` : "";
}

function intakeLetterLines(s) {
  return (s.intakeLetters || []).filter((row) => row && row.id).map((row) => {
    const name = row.file_name || row.name || "Paper";
    return `<p>${esc(NOT_A_BILL)} ${esc(name)} <button type="button" class="btn" data-action="intake-drawer" data-id="${esc(row.id)}">Send to a drawer</button></p>`;
  }).join("");
}

function intakeBar(s) {
  if (!canAddDraft(s)) return "";
  const offer = intakeOffer();
  const letters = intakeLetterLines(s);
  const files = `<div class="row intake-actions">${madeUpLine(s)}<label class="btn">Choose files<input type="file" multiple data-action="intake-files"></label>
      ${madeUpLine(s)}<label class="btn">Take a photo<input type="file" accept="image/*" capture="environment" data-action="intake-files"></label></div>`;
  // A browser that can watch a folder still takes a file.
  if (!offer.watch) return `<div class="stack">${letters}<p class="fine">${esc(offer.line)}</p>${files}</div>`;
  const name = s.intakeFolderName ? esc(s.intakeFolderName) : "No folder yet";
  return `<div class="stack">${letters}${files}<p class="fine">Folder: ${name}. ${esc(offer.line)}</p>
    <div class="row"><button type="button" class="btn ghost" data-action="intake-folder">Choose a folder</button>
    <button type="button" class="btn ghost" data-action="intake-now">Check now</button></div></div>`;
}

function bills(s) {
  const snap = owedSnapshot(s.docs.bills, s.today, s.activity);
  const weekName = snap.week.phrase ? `Due this week (${snap.week.phrase})` : "Due this week";
  const rows = [...s.docs.bills].sort((a, b) => String(a.due_date).localeCompare(String(b.due_date)));
  return `${pretendMoney(s)}${madeUpLine(s)}<div class="row">
      <span class="fine">Owed ${esc(formatCents(snap.owed))} · ${esc(weekName)} ${snap.week.bills.length} · Overdue ${esc(formatCents(snap.overdue))}</span>
      <a href="#/vendors">Vendors</a>
      <a href="#/agents">Agent inbox</a>
      ${s.me.effective_role === "owner" ? `<a class="btn" href="#/vendor/new">Add vendor</a>` : ""}
      ${canAddDraft(s) ? `<button type="button" class="btn" data-action="go-new-bill">Add bill</button>` : ""}
    </div>
    ${intakeBar(s)}
    ${draftsBanner(s)}
    <div class="table-card">${billTable(s, rows)}</div>`;
}

function policyBillNote(s, bill, vendor) {
  const note = policyNote((s.docs && s.docs.policies) || [], bill, vendor);
  if (!note) return "";
  return `<p class="fine">${esc(note)}</p>`;
}

function limitLabel(cents) {
  const amount = Number(cents) || 0;
  const abs = Math.abs(amount);
  const dollars = Math.floor(abs / 100);
  const change = abs % 100;
  const grouped = String(dollars).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  const body = change ? `$${grouped}.${String(change).padStart(2, "0")}` : `$${grouped}`;
  return amount < 0 ? `-${body}` : body;
}

function overLimitNote(s, bill) {
  const limit = (s.me && s.me.spending_limit_cents) || 0;
  if (!bill || !(dollarCents(bill) > limit)) return "";
  const owner = s.me && (s.me.effective_role || s.me.role) === "owner";
  if (owner) {
    return `<p class="fine">${esc(`Over your ${limitLabel(limit)} limit. Raise it in Settings > Approvals or pay by hand.`)}</p>`;
  }
  return `<p class="fine">Over your limit. The Owner must raise the limit first.</p>`;
}

function contactVendorLine(s, vendor) {
  const card = contactForRun(vendor, (s.docs && s.docs.contacts) || []);
  const phone = card.phone ? `Phone ${esc(card.phone)}` : "";
  const email = card.email ? `Email ${esc(card.email)}` : "";
  const bits = [phone, email].filter(Boolean).join(" · ");
  const line = bits || "No phone or email saved.";
  return `<p>Contact vendor: ${line}</p><p class="fine">Betty does not email or call.</p>`;
}

function paySiteHost(vendor) {
  return hostOf((vendor && vendor.pay_site) || "");
}

function paySiteIsSample(s, vendor) {
  const host = paySiteHost(vendor);
  if (!host || !s.config) return false;
  const urls = [s.config.sample_biller_url, s.config.sample_supplier_url];
  return urls.some((value) => value && hostOf(value) === host);
}

function paySiteLine(s, vendor) {
  const host = paySiteHost(vendor);
  if (!host) return vendor && vendor.sample_site ? "Pay site: sample biller" : "Pay site: not set";
  const note = paySiteIsSample(s, vendor) ? " (sample site)" : "";
  return `Pay site: ${esc(host)}${note}`;
}

function chromePaired(s) {
  return !!(s.chromeOnline && /^[a-f0-9]{16}$/.test(String(s.chromeDevice || "")));
}

function sampleVendor(s, vendor) {
  if (!vendor) return false;
  if (vendor.sample_site) return true;
  const host = hostOf(vendor.pay_site || vendor.website || "");
  if (!host) return false;
  const urls = [s.config && s.config.sample_biller_url, s.config && s.config.sample_supplier_url];
  return urls.some((value) => value && hostOf(value) === host);
}

function needsOwnChrome(s, vendor) {
  const demo = s.config && s.config.mode === "demo";
  if (demo && sampleVendor(s, vendor)) return false;
  if (demo && !(vendor && (vendor.pay_site || vendor.website))) return false;
  return true;
}

function chromePayOffer(s, vendor) {
  return chromePaired(s) && (sampleVendor(s, vendor) || !needsOwnChrome(s, vendor));
}

function runWhere(s, vendor) {
  if (!needsOwnChrome(s, vendor)) {
    return chromePaired(s) ? "Betty's server browser or My Chrome" : "Betty's server browser";
  }
  return "My Chrome";
}

function deskAskLine(s) {
  if (!s || !s.chromeOnline || s.chromeDesk !== false) return "";
  return `<p>This add-on cannot read this desk yet. <button type="button" class="btn" data-action="ask-desk">Allow this desk</button></p>`;
}

function addonSentence() {
  return `<p data-addon-only>${esc(ADDON_ONLY)}</p>`;
}

function chromeConnect() {
  if (!addonBrowser()) return addonSentence();
  return `<button type="button" class="btn" data-action="connect-chrome">Connect my Chrome</button>`;
}

function chromeChecklist() {
  if (!addonBrowser()) {
    return `<section class="stack">
      <h3>Before the first real Pay now</h3>
      ${addonSentence()}
    </section>`;
  }
  return `<section class="stack">
    <h3>Before the first real Pay now</h3>
    <ol>
      <li>Add the Betty add-on to Chrome. Open chrome://extensions, turn on Developer mode, then Load unpacked and pick the extension folder. Not in the Chrome Web Store.</li>
      <li>Pair this computer. Use Connect my Chrome in Settings and enter the device code.</li>
    </ol>
    <p>Pay now stays off until this computer is paired.</p>
    ${chromeConnect()}
  </section>`;
}

function practiceHeldHtml(s) {
  return (s.practiceHeld || []).map((bill) => practiceOffer(s, bill)).join("");
}

function helpersBody(s) {
  const notes = ((s.docs && s.docs.bills) || []).filter((bill) => bill && bill.status === "Approved, waiting for Betty").map((bill) => practiceOffer(s, bill)).join("");
  return `${notes}${helpersPage(s)}`;
}

function billDetail(s) {
  const bill = s.docs.bills.find((row) => row.id === s.pageId) || ((s.docs.drafts || []).find((row) => row.id === s.pageId));
  if (!bill && s.pageId === "new") return billForm(s, null);
  if (!bill) return missing(s);
  if (s.editing || bill.draft || bill.status === "Draft") return billForm(s, bill);
  const vendor = vendorById(s, bill.vendor_id);
  const login = s.docs.logins.find((row) => row.id === bill.login_id);
  const label = bill.read_state === "Reading" ? "Reading" : statusLabel(bill, s.today, s.activity);
  const over = dollarCents(bill) > (s.me.spending_limit_cents || 0);
  const blocked = (s.blocked || []).includes(bill.id);
  const confirmed = paidConfirmed(bill, s.activity);
  const stamp = confirmed ? `<div class="stamp-on-card">${paidStampSVG({ date: bill.paid_date, conf: bill.conf_number, byHand: bill.by_hand })}<img class="betty-face" src="${asset("/brand/betty-face.png")}" alt="" width="64"></div>${lightchainStamp(s, bill.id)}` : "";
  const savedReceipt = receiptForBill(s, bill.id);
  const receiptLink = savedReceipt ? `<p><a href="#/receipt/${esc(savedReceipt.id)}">Receipt</a></p>` : "";
  const unconfirmed = "";
  const held = s.holdPay === bill.id || (s.payRun && s.payRun.bill_id === bill.id && s.payRun.status === "needs_review");
  const interrupt = heldInterrupt(bill.id, s.runs, s.payRun);
  const offer = payOffer(bill.id, s.runs, s.payRun, s.billRunsFor === bill.id);
  const lcaiBill = bill.kind === "lcai";
  const payable = bill.status === "Approved, waiting for Betty" && bill.payable !== false && !blocked && !over && !held && (s.me.effective_role === "owner" || s.me.effective_role === "approver");
  const canPay = offer === "pay" && payable;
  const ownChrome = needsOwnChrome(s, vendor);
  const paired = chromePaired(s);
  const offerChrome = canPay && !lcaiBill && chromePayOffer(s, vendor);
  const pay = payPanel(s, bill);
  const practiceStop = canPay && !lcaiBill && !needsOwnChrome(s, vendor) && !practiceCanFinish(s, bill, vendor);
  const payBtn = canPay && !pay.again && !lcaiBill && !practiceStop && (!ownChrome || paired) && !(offerChrome && ownChrome) ? `<button type="button" class="btn" data-action="pay-now" data-id="${esc(bill.id)}">Pay now</button>` : "";
  const chromePay = offerChrome && !pay.again && !practiceStop ? (addonBrowser() ? `<button type="button" class="btn" data-action="pay-chrome" data-id="${esc(bill.id)}">Pay in my Chrome</button>` : addonSentence()) : "";
  const chromeGate = canPay && !lcaiBill && ownChrome && !paired ? chromeChecklist() : "";
  const lcaiBtn = canPay && lcaiBill ? `<button type="button" class="btn" data-action="pay-agent-lcai" data-id="${esc(bill.id)}">Confirm and pay</button>` : "";
  const holdBtns = interrupt ? `<p class="error">${esc(interrupt.last_message || "Needs review: A payment may have gone through, check the vendor site")}</p>
    <div class="row no-print">
      ${practiceOffer(s, bill) || `<button type="button" class="btn" data-action="check-payment" data-id="${esc(bill.id)}">Check payment</button>`}
      ${s.me.effective_role === "owner" ? `<button type="button" class="btn ghost" data-action="resolve-paid" data-id="${esc(interrupt.id)}">Paid by hand</button>
      <button type="button" class="btn ghost" data-action="resolve-retry" data-id="${esc(interrupt.id)}">Not paid, retry</button>` : ""}
    </div>` : "";
  const reasons = (bill.reasons || []).map((line) => `<li>${esc(line)}</li>`).join("");
  const limitNote = ["Paid", "Unpaid", "Needs review"].includes(bill.status) ? "" : overLimitNote(s, bill);
  return `<div class="table-card invoice-card">
    <div class="invoice-scroll">
    ${pretendMoney(s)}
    ${stamp}
    ${receiptLink}
    <h2>${userText(vendor.legal_name || bill.agent_name || "Vendor")} · ${esc(bill.invoice_number)}</h2>
    <p>${pill(label, statusTip(bill, s.activity))}${autoBadge(bill)} · ${esc(billMoney(bill))} · due ${esc(formatLong(bill.due_date))}${payByPhrase(s, bill) ? ` · ${esc(payByPhrase(s, bill))}` : ""}</p>
    ${readAgainLine(bill)}
    ${agentBillNotes(s, bill)}
    ${outsideBillBlock(s, bill)}
    <p class="fine">Invoice date ${esc(formatLong(bill.invoice_date))} · Received ${esc(formatLong(bill.date_received))} · ${esc(bill.category || vendor.category || "")}</p>
    <p>${paySiteLine(s, vendor)}${login ? ` · Login ${esc(login.label)}` : ""}</p>
    ${contactVendorLine(s, vendor)}
    ${policyBillNote(s, bill, vendor)}
    ${bill.notes ? `<p>${esc(bill.notes)}</p>` : ""}
    ${savedBillFile(s, bill)}
    ${reasons ? `<ul class="reasons">${reasons}</ul>` : ""}
    ${unconfirmed}
    ${pay.details}
    ${limitNote}
    ${payBlockNote(s, bill)}
    ${s.ruleNote && s.ruleBill === bill.id ? `<p data-rule-note>${esc(s.ruleNote)}</p>` : ""}
    ${s.stoppedText && s.stoppedBill === bill.id ? `<p class="error">${esc(s.stoppedText)}</p>` : ""}
    ${held ? `<p>Check the vendor page before paying again. <button type="button" class="btn ghost" data-action="clear-hold" data-id="${esc(bill.id)}">I checked the vendor page</button></p>` : ""}
    ${holdBtns}
    ${offer === "wait" && payable && !(s.payRun && s.payRun.bill_id === bill.id) ? `<p class="fine">Checking this bill…</p>` : ""}
    ${deskAskLine(s)}
    <div class="row no-print">
      ${payBtn}${practiceStop ? practiceOffer(s, bill) : ""}${capNoteHtml(s, "pay")}${chromePay}${chromeGate}${lcaiBtn}
      ${bill.status === "Unpaid" ? `<button type="button" class="btn" data-action="request-pay" data-id="${esc(bill.id)}">Request payment</button>` : ""}
      ${s.me.effective_role === "owner" && bill.status === "Needs review" ? `<button type="button" class="btn" data-action="open-mark" data-id="${esc(bill.id)}">Mark Paid by hand</button>` : ""}
      ${s.me.effective_role === "owner" ? `<button type="button" class="btn ghost" data-action="edit-bill" data-id="${esc(bill.id)}">Edit</button>` : ""}
      <button type="button" class="btn ghost" data-action="print-bill" data-id="${esc(bill.id)}">Print</button>
    </div>
    ${letterBox(s, bill)}
    ${s.markId === bill.id ? markForm(bill) : ""}
    </div>
    ${pay.actions}
  </div>`;
}

function chromePanel(s) {
  const rows = (s.chromeBrowsers || []).map((row) => {
    const state = row.online ? "Online" : "Offline";
    return `<li>${esc(row.id)} · ${state} <button type="button" class="btn ghost" data-action="revoke-chrome" data-id="${esc(row.id)}">Revoke</button></li>`;
  }).join("");
  return `<section id="sec-chrome" class="stack">
    <h2>Chrome mode <span class="pill">Preview</span></h2>
    <ul>
      <li>Desktop Chrome, Edge, or Brave only. Phones can approve, but the pay run needs a computer with Chrome open.</li>
      <li>Unpacked install: open chrome://extensions, turn on Developer mode, then Load unpacked and pick the extension folder. Not in the Chrome Web Store.</li>
      <li>The computer must be on, and Chrome must be open.</li>
      <li>${s.config && s.config.mode === "demo" ? "On a copy you run yourself, real vendor and bank sites run in your own Chrome. This demo does not open those sites." : "Real vendor and bank sites run in your own Chrome."} A paired computer can also pay a sample biller with Pay in my Chrome. Pay now on the demo sample stays on Betty's server browser.</li>
      <li>Free to run. It uses your own browser.</li>
      <li>If your Chrome is offline, a real vendor waits. Pay now stays off until this computer is paired.</li>
    </ul>
    ${addonBrowser() ? `<p class="fine">${s.chromeMessage ? esc(s.chromeMessage) : "Connect this browser, then pick My Chrome on a vendor."}</p>` : ""}
    ${deskAskLine(s)}
    ${chromeConnect()}
    <h3>Connected browsers</h3>
    ${rows ? `<ul>${rows}</ul>` : `<p class="fine">No browser connected.</p>`}
  </section>`;
}

function runInSelect(vendor) {
  const choice = String((vendor && vendor.run_in) || "");
  const selected = choice === "server" ? "chrome" : choice;
  const options = [["", "Automatic"], ["chrome", "My Chrome"]];
  return `<label>Run in<select name="run_in" data-action="setup-vendor-field" data-live="1">${options.map(([value, label]) => `<option value="${esc(value)}"${selected === value ? " selected" : ""}>${label}</option>`).join("")}</select></label>`;
}

function codeForm(run, action) {
  if (run.browser_mode === "chrome") return `<p>Type the code in the Chrome tab. Betty never sees it.</p>`;
  const code = run.sample_code ? `<p class="fine">Sample code ${esc(run.sample_code)}</p>` : "";
  return `<form class="stack"><p>Enter the code the site just sent</p>${code}
    ${secretField("code", "Code", "", "numeric")}
    <button type="submit" class="btn" data-action="${action}" data-id="${esc(run.id)}">Send code</button></form>`;
}

function shotImg(raw, alt) {
  if (typeof raw !== "string" || !raw.startsWith("iVBOR")) return "";
  return `<img class="shot" alt="${esc(alt)}" src="data:image/png;base64,${esc(raw)}">`;
}

const PAGE_UNREAD = "Not read from the page";

function pageCents(review) {
  const raw = review ? review.page_amount_cents : null;
  if (raw === null || raw === undefined || raw === "") return null;
  const number = Number(raw);
  return Number.isFinite(number) ? number : null;
}

function foldedName(value) {
  return String(value || "").trim().toLowerCase().replace(/\s+/g, " ");
}

export function confirmSheet(review, bill, vendor) {
  const row = review || {};
  const pagePayee = String(row.page_payee || "").trim();
  const cents = pageCents(row);
  const pageAmountText = String(row.page_amount_text || "").trim();
  const amountUnread = !amountWasRead(row.page_amount_cents);
  const pageAmount = amountUnread ? UNREAD_AMOUNT : (cents === null ? pageAmountText : formatCents(cents));
  const pageInvoice = String(row.page_invoice || "").trim();
  const pageSite = String(row.host || "").trim();
  const billPayee = String((vendor && vendor.legal_name) || (bill && bill.agent_name) || "").trim();
  const billAmount = String(bill.kind || "") === "lcai" ? billMoney(bill) : formatCents(Number(bill.amount_cents || 0));
  const billInvoice = String(bill.invoice_number || "").trim();
  const billSite = hostOf(vendor.pay_site || vendor.website || "");
  const missing = [];
  if (!pagePayee) missing.push("payee");
  if (cents === null) missing.push("amount");
  const differ = [];
  if (pagePayee && billPayee && foldedName(pagePayee) !== foldedName(billPayee)) differ.push("payee");
  if (cents !== null && cents !== Number(bill.amount_cents || 0)) differ.push("amount");
  if (pageInvoice && billInvoice && foldedName(pageInvoice) !== foldedName(billInvoice)) differ.push("invoice");
  if (pageSite && billSite && hostOf(pageSite) !== billSite) differ.push("site");
  const ready = missing.length === 0 && differ.length === 0 && !amountUnread;
  let why = "";
  if (amountUnread && !pagePayee) why = `${UNREAD_AMOUNT} Not read from the page: payee.`;
  else if (amountUnread) why = UNREAD_AMOUNT;
  else if (missing.length) why = `Not read from the page: ${missing.join(", ")}.`;
  else if (differ.length) why = `The page does not match your bill: ${differ.join(", ")}.`;
  const shown = (value) => esc(value || PAGE_UNREAD);
  const facts = `<div class="confirm-columns">
      <div class="page-says">
        <h3>The page says</h3>
        <p>Payee ${shown(pagePayee)}</p>
        <p>Amount ${shown(pageAmount)}</p>
        <p>Invoice ${shown(pageInvoice)}</p>
        <p>Site ${shown(pageSite)}</p>
      </div>
      <div class="bill-says">
        <h3>Your bill says</h3>
        <p>Payee ${esc(billPayee)}</p>
        <p>Amount ${esc(billAmount)}</p>
        <p>Invoice ${esc(billInvoice)}</p>
        <p>Site ${esc(billSite)}</p>
      </div>
    </div>${why ? `<p class="confirm-block">${esc(why)}</p>` : ""}`;
  return { facts, ready, why };
}

function payPanel(s, bill) {
  const run = s.payRun;
  if (!run || run.bill_id !== bill.id) return { details: "", actions: "", again: "" };
  const steps = (run.steps || []).map((line) => `<li>${esc(line)}</li>`).join("");
  let detail = "";
  let controls = "";
  if (run.status === "needs_you") controls = codeForm(run, "pay-code");
  if (run.status === "needs_review" && run.offer_check && s.me && s.me.effective_role === "owner") {
    controls = `<form class="stack">
      ${pinBox("pin", "Payment PIN")}
      <button type="submit" class="btn" data-sends="pin" data-action="accept-check" data-id="${esc(run.id)}">Accept this box for this vendor</button>
    </form>`;
  }
  if (run.status === "confirm") {
    const review = run.review || {};
    const vendor = vendorById(s, bill.vendor_id);
    const shot = shotImg(run.screenshot, "Review page");
    const sheet = confirmSheet(review, bill, vendor);
    const note = !shot && run.browser_mode === "chrome"
      ? `<p class="fine">No screenshot in Chrome mode. Check the Chrome tab before you confirm.</p>`
      : "";
    detail = `<div>
      ${note}
      ${shot}
      ${s.me && s.me.anchor_on ? `<p class="fine">${s.config && s.config.mode === "demo" ? esc(DEMO_STAMP_LINE) : `${esc(STAMP_FEE_LINE)} Betty pays on the biller's own website, so the payment itself has no public ledger record. The stamp proves this receipt existed on that date and has not been changed. It does not prove the bank moved the money.`}</p>` : ""}
    </div>`;
    const state = paymentConfirmState(sheet.ready, "", sheet.why);
    const stuck = capHeld(s);
    const go = stuck
      ? `<button type="button" class="btn" data-action="pay-cancel" data-id="${esc(run.id)}">Close</button>`
      : `<button type="submit" class="btn" data-action="pay-confirm" data-id="${esc(run.id)}" data-sheet-ready="${sheet.ready ? "yes" : "no"}" data-mismatch="${esc(sheet.why)}"${state.on ? "" : " disabled"}>Confirm and pay</button>`;
    controls = `<form class="stack" data-window="pay">
        ${sheet.facts}
        ${stuck ? "" : pinBox("pin", "Payment PIN", "data-voice=\"off\"")}
        ${windowErrorHTML(s)}
        <p class="fine" data-confirm-hint>${esc(state.line)}</p>
        ${go}
      </form>`;
  }
  const working = ["running", "confirmed", "submitting", "submitted"].includes(run.status)
    ? `<p class="motion-job"><img class="motion-spin" src="${asset("/brand/lightchain-symbol.svg")}" alt=""> Working</p>`
    : "";
  const paidLine = run.status === "paid"
    ? `<p class="motion-paid" data-run="${esc(run.id)}">Paid! Receipt saved.</p>`
    : "";
  const finished = ["paid", "failed", "cancelled", "timed_out", "needs_review", "expired", "interrupted"].includes(run.status);
  const stuckPay = run.status === "confirm" && capHeld(s);
  const againAction = run.browser_mode === "chrome" ? "pay-chrome" : "pay-now";
  const againVendor = vendorById(s, bill.vendor_id);
  const againOn = ["failed", "cancelled", "timed_out", "expired"].includes(run.status) && bill.status === "Approved, waiting for Betty" && practiceCanFinish(s, bill, againVendor);
  const cancelOn = !(finished || stuckPay);
  const gap = (againOn !== cancelOn) && controls ? " under" : "";
  const again = againOn
    ? `<button type="button" class="btn${cancelOn ? "" : gap}" data-action="${againAction}" data-id="${esc(bill.id)}">Try again</button>`
    : "";
  const cancel = cancelOn
    ? `<button type="button" class="btn ghost${againOn ? "" : gap}" data-action="pay-cancel" data-id="${esc(run.id)}">Cancel</button>`
    : "";
  const bar = `${controls}${again}${cancel}`.trim();
  const actions = bar ? `<div class="pay-actions">${bar}</div>` : "";
  const modelLine = run.model ? `<p class="fine">Model: ${esc(run.model)}${run.auto ? " (Auto)" : ""}</p>` : "";
  const moneyNote = run.status === "confirm" || run.status === "paid" ? pretendMoney(s) : "";
  const details = `<section class="pay-panel">${moneyNote}${working}${paidLine}<p>${esc(run.last_message || "")}</p><ol>${steps}</ol>${modelLine}${jobLinks(run)}${detail}</section>`;
  return { details, actions, again };
}

function autopayCheckButton(s) {
  const role = s.me && s.me.effective_role;
  if (role !== "owner" && role !== "approver") return "";
  const watching = (s.docs.vendors || []).some((vendor) => vendor.biller_autopay === "on" && vendor.active !== false);
  if (!watching) return "";
  return `<p class="row no-print"><button type="button" class="btn" data-action="autopay-check">Check autopay bills</button></p>${capNoteHtml(s, "autopay")}`;
}

function autopayBoardHTML(s) {
  const rows = s.autopayBoard || [];
  if (!rows.length) return "";
  const items = rows.map((row) => `<li>${esc(row.vendor_id)}: ${esc(row.status)}</li>`).join("");
  return `<ul class="autopay-status">${items}</ul>`;
}

function autopayMissedHTML(s) {
  const rows = s.autopaySkipped || [];
  if (!rows.length) return "";
  return rows.map((row) => `<p>${esc(row.id)} was not checked. ${esc(row.reason || "")} ${esc(row.what_to_do || "")}</p>`).join("");
}

function autopayPanel(s) {
  const board = `${autopayBoardHTML(s)}${autopayMissedHTML(s)}`;
  const run = s.autopayRun;
  const named = practiceHeldHtml(s);
  if ((!run || !run.id) && !board && !named) return "";
  if (!run || !run.id) return `<section class="pay-panel autopay-panel">${board}${named}</section>`;
  const steps = (run.steps || []).map((line) => `<li>${esc(line)}</li>`).join("");
  let extra = "";
  if (run.status === "needs_you") extra = codeForm(run, "autopay-code");
  if (run.status === "confirm") {
    const shot = shotImg(run.screenshot, "Autopay page");
    const state = paymentConfirmState(true, "", "");
    const stuck = capHeld(s);
    const go = stuck
      ? `<button type="button" class="btn" data-action="autopay-cancel" data-id="${esc(run.id)}">Close</button>`
      : `<button type="submit" class="btn" data-action="autopay-confirm" data-id="${esc(run.id)}" data-sheet-ready="yes" data-mismatch=""${state.on ? "" : " disabled"}>Confirm</button>`;
    extra = `<div>${shot}
      <form class="stack" data-window="autopay">
        ${stuck ? "" : pinBox("pin", "Payment PIN")}
        ${windowErrorHTML(s)}
        <p class="fine" data-confirm-hint>${esc(state.line)}</p>
        ${go}
      </form></div>`;
  }
  const finished = ["paid", "failed", "cancelled", "timed_out", "needs_review", "done", "expired", "interrupted"].includes(run.status);
  const stuckAuto = run.status === "confirm" && capHeld(s);
  const cancel = finished || stuckAuto ? "" : `<button type="button" class="btn ghost under" data-action="autopay-cancel" data-id="${esc(run.id)}">Cancel</button>`;
  const moneyNote = run.status === "confirm" || run.status === "paid" ? pretendMoney(s) : "";
  return `<section class="pay-panel autopay-panel">${named}${board}${moneyNote}<p>${esc(run.last_message || "")}</p><ol>${steps}</ol>${jobLinks(run)}${extra}${cancel}</section>`;
}

function autopayVendor(s, vendor) {
  const state = vendor.biller_autopay === "on" ? "on" : "off";
  const owner = s.me && s.me.effective_role === "owner";
  const blocked = practiceVendorBlocked(s, vendor);
  const open = ((s.docs && s.docs.bills) || []).filter((bill) => bill && bill.vendor_id === vendor.id && !String(bill.status || "").toLowerCase().startsWith("paid"));
  const note = blocked ? (open.map((bill) => practiceOffer(s, bill)).join("") || practiceOffer(s, null)) : "";
  const button = !owner || blocked ? "" : state === "on"
    ? `<button type="button" class="btn ghost under" data-action="autopay-off" data-id="${esc(vendor.id)}">Turn off biller autopay</button>`
    : `<button type="button" class="btn under" data-action="autopay-setup" data-id="${esc(vendor.id)}">Set up biller autopay</button>`;
  return `<section class="panel"><h2>Biller autopay</h2><p>Biller autopay: ${esc(state)}</p>${note}${button}</section>`;
}

function markForm(bill) {
  return `<form class="stack">
    <label>Date paid<input name="paid_date" type="date" value="${esc(String(bill.paid_date || "").slice(0, 10))}" required></label>
    <label>Confirmation number<input name="conf" value="${esc(bill.conf_number || "")}" required></label>
    <button type="submit" class="btn" data-action="mark-hand" data-id="${esc(bill.id)}" data-record-id="${esc(bill.id)}">Save as paid</button>
  </form>`;
}

function readingState(bill) {
  if (!bill || bill.read_state !== "Reading") return "";
  return `<p>Reading</p>`;
}

function readAgainLine(bill) {
  if (!bill || !bill.read_note) return "";
  return `<p>${esc(bill.read_note)}</p><button type="button" class="btn under" data-action="read-again" data-id="${esc(bill.id || "")}">Read it again</button>`;
}

function addedByName(s, wallet) {
  const id = String(wallet || "").trim().toLowerCase();
  for (const row of (s.docs && s.docs.contacts) || []) {
    const linked = String((row && row.member_wallet) || "").trim().toLowerCase();
    const name = String((row && row.name) || "").trim();
    if (id && linked && linked === id && name) return name;
  }
  for (const person of s.team || []) {
    const linked = String((person && person.wallet) || "").trim().toLowerCase();
    const name = String((person && (person.name || person.label)) || "").trim();
    if (id && linked && linked === id && name) return name;
  }
  const mine = String((s.me && s.me.wallet) || "").trim().toLowerCase();
  if (!id || (mine && id === mine)) return "You";
  return shortWallet(wallet) || "You";
}

function savedBillFile(s, bill) {
  if (!bill || (!bill.file_name && !bill.file_id)) return "";
  const row = ((s.docs && s.docs.files) || []).find((item) => item && item.id === bill.file_id);
  const name = bill.file_name || (row && row.name) || "File";
  const data = String((row && row.data) || "");
  const pages = Number(bill.file_pages) > 0 ? ` · ${bill.file_pages} pages` : "";
  const image = data.startsWith("data:image/")
    ? `<img class="bill-file" alt="${esc(name)}" src="${esc(data)}">`
    : "";
  return `<p data-bill-file>File: ${esc(name)}${esc(pages)}</p>${image}`;
}

function billForm(s, bill) {
  const vendors = s.docs.vendors.filter((vendor) => vendor.active !== false);
  const picked = (bill && bill.vendor_id) || (!bill && s.halfBill && s.halfBill.vendor_id) || "";
  const options = `<option value=""${picked ? "" : " selected"}>Choose a vendor</option>${vendors.map((vendor) => `<option value="${esc(vendor.id)}"${picked === vendor.id ? " selected" : ""}>${esc(vendor.legal_name)}</option>`).join("")}`;
  const logins = s.docs.logins.map((login) => `<option value="${esc(login.id)}"${bill && bill.login_id === login.id ? " selected" : ""}>${esc(login.label)}</option>`).join("");
  const value = bill || {};
  const half = !value.id && s.halfBill ? s.halfBill : {};
  const typed = (key) => value[key] || half[key] || "";
  const draftNote = value.draft || value.status === "Draft"
    ? `<p class="fine">Added by ${esc(addedByName(s, value.added_by || ""))}. File: ${esc(value.file_name || "")}</p>`
    : "";
  const vendorWarn = value.vendor_warn ? `<p class="warn">${esc(value.pay_line || VENDOR_WARN)}</p>` : "";
  const payAsk = value.pay_ask ? `<p class="fine">${esc(value.pay_ask_line || PAY_ASK)}</p>` : "";
  const payNote = value.pay_note ? `<p class="fine">${esc(value.pay_note)}</p>` : "";
  const dueNote = value.due_worked && value.due_note ? `<p class="fine">${esc(value.due_note)}</p>` : "";
  const fileNote = value.file_note ? `<p class="fine">${esc(value.file_note)}</p>` : "";
  const owner = s.me && s.me.effective_role === "owner";
  const draftButtons = owner && (value.draft || value.status === "Draft")
    ? `<div class="row"><button type="button" class="btn" data-action="confirm-draft" data-id="${esc(value.id || "")}">Confirm</button><button type="button" class="btn ghost" data-action="throw-draft" data-id="${esc(value.id || "")}">Throw away</button></div>`
    : "";
  return `<form class="table-card stack">
    ${s.ruleNote && s.ruleBill && (s.ruleBill === value.id || s.ruleBill === s.pageId) ? `<p data-rule-note>${esc(s.ruleNote)}</p>` : ""}
    ${draftNote}
    ${readingState(value)}
    ${readAgainLine(value)}
    ${vendorWarn}
    ${payAsk}
    ${payNote}
    ${fileNote}
    ${madeUpLine(s)}
    <label>Vendor${fillMark(value, "vendor")}<select name="vendor_id" data-action="bill-vendor" data-live="1">${options}</select></label>
    <label>Saved login<select name="login_id"><option value="">None</option>${logins}</select></label>
    ${howPays(s)}
    <label>Invoice number${fillMark(value, "invoice")}<input name="invoice_number" required value="${esc(typed("invoice_number"))}"></label>
    <label>Invoice date${fillMark(value, "date")}<input name="invoice_date" type="date" value="${esc(String(typed("invoice_date") || value.invoice_date || "").slice(0, 10))}" required></label>
    <label>Date received<input name="date_received" value="${esc(typed("date_received") || s.today)}" required></label>
    <label>Amount${fillMark(value, "amount")}<input name="amount" required value="${esc(String(value.kind || "") === "lcai" ? billMoney(value) : (value.amount_cents ? formatCents(value.amount_cents) : (half.amount || "")))}"></label>
    <label>Due date${fillMark(value, "due")}<input id="due-date" name="due_date" type="date" value="${esc(String(typed("due_date") || value.due_date || "").slice(0, 10))}" required></label>
    ${dueNote}
    <label>Category<input name="category" list="bill-categories" value="${esc(typed("category"))}"></label>
    <datalist id="bill-categories">${categoryOptions(s)}</datalist>
    ${customInputs(s, value, "bill")}
    <label>Notes<textarea name="notes">${esc(typed("notes"))}</textarea></label>
    ${s.me.effective_role === "owner" ? `<label class="check"><input type="checkbox" name="repeats"${value.repeats ? " checked" : ""}>Repeats monthly</label>
    <label>Auto-approve max<input name="auto_max" value="${esc(value.vendor_id && autoRuleFor(s, value.vendor_id) ? formatCents(autoRuleFor(s, value.vendor_id).max_cents) : "")}" placeholder="80.00"></label>
    <label>Days before due<select name="lead_days">${leadOptions(value.vendor_id && autoRuleFor(s, value.vendor_id) ? autoRuleFor(s, value.vendor_id).lead_days : 1)}</select></label>` : ""}
    ${madeUpLine(s)}<label>Invoice file (optional, 2 MB)<input type="file" name="file"></label>
    ${s.billFileNote && String(s.billFileFor || "") === String(s.pageId || "") ? `<p class="fine" data-bill-file>${esc(s.billFileNote)}</p>` : ""}
    ${!value.id ? `<button type="button" class="btn ghost" data-action="half-bill-clear">Start empty</button>` : ""}
    <button type="submit" class="btn" data-action="save-bill" data-new-prefix="b" data-id="${esc(value.id || "")}" data-record-id="${esc(value.id || "")}">Save bill</button>
    ${draftButtons}
  </form>`;
}

function payBlockNote(s, bill) {
  if (!(s.blocked || []).includes(bill.id)) return "";
  const lines = paymentBlockCopy(bill, s.alertRows, codeLabel);
  if (!lines.length) return `<p class="error">Payment is blocked until an Owner checks the alert.</p>`;
  const owner = s.me && s.me.effective_role === "owner";
  const items = lines.map((line) => `<li><b>${esc(line.name)}</b>. ${esc(line.reason)} <button type="button" class="btn ghost" data-action="show-alert" data-id="${esc(line.id)}">Open this alert</button></li>`).join("");
  const who = owner
    ? `<p>Open the alert and check it with your payment PIN.</p>`
    : `<p>An Owner must check this.</p>`;
  return `<div class="error"><p>Payment is blocked.</p><ul>${items}</ul>${who}</div>`;
}

function approvals(s) {
  const rows = s.docs.bills.filter((bill) => bill.status === "Waiting approval" || bill.status === "Approved, waiting for Betty");
  if (!rows.length) {
    return `<div class="table-card"><img class="betty-face empty-betty" src="${asset("/brand/betty-face.png")}" alt=""><p>That's every bill. Nice and tidy.</p></div>`;
  }
  return `<div class="table-card stack">${rows.map((bill) => approvalCard(s, bill)).join("")}</div>`;
}

function approvalCard(s, bill) {
  const vendor = vendorById(s, bill.vendor_id);
  const over = dollarCents(bill) > (s.me.spending_limit_cents || 0);
  const blocked = (s.blocked || []).includes(bill.id);
  const waiting = bill.status === "Waiting approval";
  const disabled = over || blocked;
  const button = waiting
    ? `<button type="button" class="btn under" data-action="approve" data-id="${esc(bill.id)}"${disabled ? " disabled" : ""}>Approve</button>`
    : "";
  const invoice = bill.invoice_number ? ` · ${esc(bill.invoice_number)}` : "";
  return `<article class="panel">
    <h2>${userText(vendor.legal_name || "")}${invoice} · ${esc(billMoney(bill))}</h2>
    <p>Site: ${esc(vendor.pay_site || "")}</p>
    <p>${pill(bill.status)}</p>
    ${overLimitNote(s, bill)}
    ${payBlockNote(s, bill)}
    ${bill.status === "Approved, waiting for Betty" && !openRun(bill.id, s.runs, s.payRun) ? (practiceOffer(s, bill) || `<p><a href="#/bill/${esc(bill.id)}">Pay now</a></p>`) : ""}
    ${button}
  </article>`;
}

function sheet(s) {
  const tab = s.sheet.tab || "bills";
  const billCols = s.billColumns || BILL_COLUMNS;
  const vendorCols = s.vendorColumns || VENDOR_COLUMNS;
  const cols = (tab === "vendors" ? vendorCols : billCols).filter((col) => !(s.sheet.hidden || []).includes(col[0]));
  const rows = tab === "vendors" ? s.sheetVendorRows : s.sheetRows;
  const head = cols.map((col) => {
    const mark = (s.sheet.sort || []).find((item) => item.key === col[0]);
    const arrow = mark ? (mark.dir === "asc" ? " ↑" : " ↓") : "";
    return `<th><button type="button" class="linkish" data-action="sheet-sort" data-key="${esc(col[0])}">${esc(col[1])}${arrow}</button></th>`;
  }).join("");
  let body = "";
  const paint = (row, extra) => `<tr class="${extra || ""}"${row.id ? ` data-action="sheet-open" data-id="${esc(row.id)}" data-tab="${esc(tab)}"` : ""}>${cols.map((col) => `<td>${esc(displayCell(col[0], row[col[0]]))}</td>`).join("")}</tr>`;
  if (tab === "bills" && s.sheet.view === "byvendor") {
    const names = [...new Set(rows.map((row) => row.vendor))];
    for (const name of names) {
      const mine = rows.filter((row) => row.vendor === name);
      body += mine.map((row) => paint(row, row.overdue ? "overdue" : "")).join("");
      const amount = mine.reduce((n, row) => n + (row.amount || 0), 0);
      body += `<tr class="subtotal"><td>${esc(name)} subtotal</td><td colspan="${Math.max(cols.length - 1, 1)}">${mine.length} bills · ${esc(formatCents(amount))}</td></tr>`;
    }
  } else {
    body = rows.map((row) => paint(row, row.overdue ? "overdue" : "")).join("");
  }
  const totals = s.sheetTotals || { count: 0, amount: 0, paid: 0, unpaid: 0 };
  const vendorOptions = s.docs.vendors.map((vendor) => `<option value="${esc(vendor.id)}"${(s.sheet.filters.vendors || []).includes(vendor.id) ? " selected" : ""}>${esc(vendor.legal_name)}</option>`).join("");
  const views = ["all", "unpaid", "overdue", "month", "year", "byvendor"];
  const viewButtons = views.map((view) => `<button type="button" class="btn ${s.sheet.view === view ? "" : "ghost"}" data-action="sheet-view" data-view="${view}">${esc(viewLabel(view))}</button>`).join("");
  const colToggles = (tab === "vendors" ? vendorCols : billCols).map((col) => `<label class="check"><input type="checkbox" data-action="sheet-col" data-key="${esc(col[0])}"${(s.sheet.hidden || []).includes(col[0]) ? "" : " checked"}>${esc(col[1])}</label>`).join("");
  return `${pretendMoney(s)}<div class="filters">
      <button type="button" class="btn ${tab === "bills" ? "" : "ghost"}" data-action="sheet-tab" data-tab="bills">Bills</button>
      <button type="button" class="btn ${tab === "vendors" ? "" : "ghost"}" data-action="sheet-tab" data-tab="vendors">Vendors</button>
      ${viewButtons}
      <label>Vendors<select id="sheet-vendors" multiple size="3" data-action="sheet-filter" data-live="1">${vendorOptions}</select></label>
      <label>Status<select id="sheet-status" data-action="sheet-filter" data-live="1">
        <option value="">Any</option>
        ${["Open", "Unpaid", "Overdue", "Waiting approval", "Approved", "Paid", "Needs review"].map((status) => `<option${s.sheet.filters.status === status ? " selected" : ""}>${esc(status)}</option>`).join("")}
      </select></label>
      <label>Due from<input id="due-from" data-action="sheet-filter" data-live="1" value="${esc(s.sheet.filters.dueFrom || "")}"></label>
      <label>Due to<input id="due-to" data-action="sheet-filter" data-live="1" value="${esc(s.sheet.filters.dueTo || "")}"></label>
      <label>Paid from<input id="paid-from" data-action="sheet-filter" data-live="1" value="${esc(s.sheet.filters.paidFrom || "")}"></label>
      <label>Paid to<input id="paid-to" data-action="sheet-filter" data-live="1" value="${esc(s.sheet.filters.paidTo || "")}"></label>
      <label>Search<input id="sheet-q" data-action="sheet-filter" data-live="1" value="${esc(s.sheet.filters.q || "")}"></label>
      <button type="button" class="btn ghost" data-action="sheet-clear">Clear filters</button>
      <button type="button" class="btn" data-action="export-xlsx">Excel</button>
      <button type="button" class="btn" data-action="export-csv">CSV</button>
      <button type="button" class="btn ghost" data-action="print-sheet">Print</button>
    </div>
    ${businessBlock(s.docs.profile, logoData(s))}
    <div class="cols">${colToggles}</div>
    ${sheetPractice(s)}
    <div class="sheet-wrap"><table class="sheet"><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div>
    <p class="fine">${totals.count} shown · Amount ${esc(formatCents(totals.amount))} · Paid ${esc(formatCents(totals.paid))} · Not paid ${esc(formatCents(totals.unpaid))}</p>`;
}

function sheetPractice(s) {
  if ((s.sheet && s.sheet.tab) === "vendors") return "";
  const ids = new Set((s.sheetRows || []).map((row) => row && row.id).filter(Boolean));
  return ((s.docs && s.docs.bills) || []).filter((bill) => bill && ids.has(bill.id) && bill.status === "Approved, waiting for Betty").map((bill) => practiceOffer(s, bill)).join("");
}

function viewLabel(view) {
  return { all: "All", unpaid: "Owed", overdue: "Overdue", month: "Paid this month", year: "Paid this year", byvendor: "By vendor" }[view] || view;
}

function historyForms(s) {
  const forms = (s.docs.forms || []).map((row) => `<tr>
    <td class="date">${esc(formatLong(row.date))}</td>
    <td>${esc(row.host || "")}</td>
    <td>${(row.fields || []).length}</td>
  </tr>`).join("");
  if (!forms) return "";
  return `<h2>Forms</h2><table class="cards"><thead><tr><th>Date</th><th>Host</th><th>Fields</th></tr></thead><tbody>${forms}</tbody></table>`;
}

function linkedMoney(s, row) {
  const bill = ((s.docs && s.docs.bills) || []).find((item) => item.id === row.bill_id);
  if (bill && String(bill.kind || "") === "lcai") return billMoney(bill);
  return formatCents(row.amount_cents);
}

function history(s) {
  const rows = [...s.docs.history].sort((a, b) => String(b.paid_date).localeCompare(String(a.paid_date)));
  if (!rows.length) {
    return `${pretendMoney(s)}${businessBlock(s.docs.profile, logoData(s))}<div class="table-card"><img class="betty-face empty-betty" src="${asset("/brand/betty-face.png")}" alt=""><p>That's every bill. Nice and tidy.</p>${historyForms(s)}</div>`;
  }
  const body = rows.map((row) => `<tr>
    <td class="date">${esc(formatLong(row.paid_date))} ${historyConfirmed(row, s) ? `<a class="paid-badge" href="#/bill/${esc(row.bill_id)}">PAID IN FULL</a>` : ""}</td>
    <td><span class="vendor-name">${esc(row.vendor || "")}</span></td>
    <td class="amt">${esc(linkedMoney(s, row))}</td>
    <td>${esc(row.conf_number || "")}</td>
    <td>${esc(row.approved_by || "")}</td>
    <td>${pill(historyLabel(row, s))}</td>
    <td>${row.receipt_id ? `<a href="#/receipt/${esc(row.receipt_id)}">Receipt</a>` : ""}</td>
  </tr>`).join("");
  return `${pretendMoney(s)}${businessBlock(s.docs.profile, logoData(s))}<div class="row no-print"><button type="button" class="btn ghost" data-action="print-history">Print</button></div><div class="table-card"><table class="cards"><thead><tr><th>Date paid</th><th>Vendor</th><th>Amount</th><th>Conf #</th><th>Approved by</th><th>Status</th><th>Receipt</th></tr></thead><tbody>${body}</tbody></table>${historyForms(s)}</div>`;
}

function historyConfirmed(row, s) {
  if (row.status !== "Paid" || !row.bill_id) return false;
  return paidConfirmed({ id: row.bill_id, status: "Paid" }, s.activity);
}

function historyLabel(row, s) {
  if (row.status === "Paid" && !historyConfirmed(row, s)) return "Needs review";
  return row.status || "";
}

function receipt(s) {
  const row = s.docs.receipts.find((item) => item.id === s.pageId);
  if (!row) return missing(s);
  return `<div class="table-card">
    ${pretendMoney(s)}
    <h2>${esc(row.vendor || "")} · ${esc(row.conf_number || "")}</h2>
    <p>${esc(linkedMoney(s, row))} · ${esc(formatLong(row.date))} · ${esc(row.host || "")}</p>
    ${row.model ? `<p>Model: ${esc(row.model)}</p>` : ""}
    <p>Checker: ${esc(row.result || "")}</p>
    ${(row.reasons || []).map((line) => `<p class="reasons">${esc(line)}</p>`).join("")}
    ${anchorStatus(s, row)}
    ${row.image ? `<img alt="Confirmation screenshot" src="${esc(row.image)}">` : ""}
    <button type="button" class="btn ghost" data-action="print-receipt" data-id="${esc(row.id)}">Print</button>
  </div>`;
}

function logins(s) {
  const rows = s.docs.logins.map((login) => {
    const policy = (s.loginPolicies || []).find((row) => row.login_id === login.id);
    const payable = policy && Number(policy.pay_allowed) === 1;
    const allow = payable ? "Paying allowed" : "Read only";
    const allowBtn = !payable && policy && s.me.effective_role === "owner"
      ? `<button type="button" class="btn ghost" data-action="allow-bank" data-id="${esc(login.id)}">Allow paying</button>` : "";
    return `<tr>
    <td>${esc(login.label)}</td><td>${esc(login.site)}</td><td>${esc(loginKind(s, login))}</td><td>${esc(login.username)}</td>
    <td${s.revealId === login.id ? ` data-shown-login="${esc(login.id)}"` : ""}>${s.revealId === login.id ? esc(login.password) : "••••••••"}</td>
    <td class="no-print">${esc(allow)} <button type="button" class="btn ghost" data-action="reveal-login" data-id="${esc(login.id)}">Show</button>${allowBtn}</td>
  </tr>`;
  }).join("");
  const demo = s.config.mode === "demo";
  const owner = s.me.effective_role === "owner";
  const importing = owner && s.loginImport ? importHtml(s.loginImport, esc) : "";
  return `<div class="table-card">
    <p>${esc(LOST_WALLET)}</p>
    ${demo ? `<p>Demo uses a sample login. Never type a real password here.</p>` : `<button type="button" class="btn${owner ? "" : " under"}" data-action="edit-login" data-id="">Add login</button>`}
    ${owner ? `<button type="button" class="btn ghost${demo ? " under" : ""}" data-action="login-import-open">Import logins</button>` : ""}
    ${importing}
    <table class="cards"><thead><tr><th>Label</th><th>Site</th><th>Type</th><th>Username</th><th>Password</th><th></th></tr></thead><tbody>${rows}</tbody></table>
    ${!demo && s.loginEdit ? loginForm(s) : ""}
  </div>`;
}

function loginKind(s, login) {
  const policy = (s.loginPolicies || []).find((row) => row.login_id === login.id);
  const kind = policy ? policy.kind : login.kind;
  if (kind === "bank") return "Bank";
  if (kind === "vendor") return "Vendor site";
  return "";
}

function loginForm(s) {
  const login = s.docs.logins.find((row) => row.id === s.loginEdit) || {};
  const kind = login.kind === "bank" || login.kind === "vendor" ? login.kind : "";
  return `<form class="stack">
    <label>Label<input name="label" value="${esc(login.label || "")}" required></label>
    <label>Site<input name="site" value="${esc(login.site || "")}" required></label>
    <label>Type<select name="kind">
      <option value=""${kind ? "" : " selected"}>Choose</option>
      <option value="vendor"${kind === "vendor" ? " selected" : ""}>Vendor site</option>
      <option value="bank"${kind === "bank" ? " selected" : ""}>Bank</option>
    </select></label>
    ${howPays(s)}
    <p class="fine">Best practice: make a separate bank sub-user for Betty with view-only or bill-pay-only rights and a low limit, if your bank offers it. Don't give Betty an admin login that can add payees or transfer money.</p>
    <label>Username<input name="username" value="${esc(login.username || "")}" required></label>
    ${secretField("password", "Password", 'value=""')}
    <button type="submit" class="btn" data-action="save-login" data-new-prefix="login" data-id="${esc(login.id || "")}" data-record-id="${esc(login.id || "")}">Save login</button>
  </form>`;
}

function vendors(s) {
  const rows = s.docs.vendors.map((vendor) => `<tr>
    <td><a href="#/vendor/${esc(vendor.id)}">${userText(vendor.legal_name)}</a></td>
    <td>${esc(vendor.vendor_type || "")}</td>
    <td>${esc(last4(vendor.tax_id))}</td>
    <td>${vendor.active === false ? "Archived" : "Active"}</td>
  </tr>`).join("");
  return `${madeUpLine(s)}<div class="table-card">
    ${s.me.effective_role === "owner" ? `<a class="btn" href="#/vendor/new">Add vendor</a>` : ""}
    <table class="cards"><thead><tr><th>Name</th><th>Type</th><th>Tax ID</th><th>Status</th></tr></thead><tbody>${rows}</tbody></table>
  </div>`;
}

function vendorForm(s) {
  if (s.pageId !== "new" && !s.editing) return vendorView(s);
  const vendor = s.docs.vendors.find((row) => row.id === s.pageId) || {};
  const types = vendorTypeNames(s, vendor.vendor_type).map((type) => `<option${vendor.vendor_type === type ? " selected" : ""}>${esc(type)}</option>`).join("");
  const terms = ["Due on receipt", "Net 15", "Net 30", "Net 45", "Net 60"].map((term) => `<option${vendor.terms === term ? " selected" : ""}>${esc(term)}</option>`).join("");
  const showTax = s.pageId === "new" || s.taxOpen;
  return `<form class="table-card stack">
    ${madeUpLine(s)}
    <label>Legal name<input name="legal_name" required value="${esc(vendor.legal_name || "")}"></label>
    <label>${say("DBA")}<input name="dba" value="${esc(vendor.dba || "")}"></label>
    <label>Type<select name="vendor_type">${types}</select></label>
    <label class="check"><input type="checkbox" name="active"${vendor.active === false ? "" : " checked"}>Active</label>
    <label>Street<input name="street" value="${esc(vendor.street || "")}"></label>
    <label>City<input name="city" value="${esc(vendor.city || "")}"></label>
    <label>Region<input name="region" value="${esc(vendor.region || "")}"></label>
    <label>Postal<input name="postal" value="${esc(vendor.postal || "")}"></label>
    <label>Country<input name="country" value="${esc(vendor.country || "")}"></label>
    <label>Mailing<input name="mailing" value="${esc(vendor.mailing || "")}"></label>
    <label>Phone<input name="phone" value="${esc(vendor.phone || "")}"></label>
    <label>Fax<input name="fax" value="${esc(vendor.fax || "")}"></label>
    <label>Email<input name="email" value="${esc(vendor.email || "")}"></label>
    <label>Website<input name="website" value="${esc(vendor.website || "")}"></label>
    <label>Pay site<input name="pay_site" value="${esc(vendor.pay_site || "")}"></label>
    ${runInSelect(vendor)}
    ${s.accountOpen === vendor.id || s.pageId === "new" ? `<label>Our account number<input name="account_number" value="${esc(vendor.account_number || "")}"></label>` : `<p>Account ${esc(maskAccount(vendor.account_number))} <button type="button" class="btn ghost" data-action="show-account" data-id="${esc(vendor.id || "")}">Show account number</button></p>`}
    <label>Terms<select name="terms">${terms}</select></label>
    <label>Custom days<input name="custom_days" value="${esc(vendor.custom_days || "")}"></label>
    <label>Early-pay discount<input name="early_pay" value="${esc(vendor.early_pay || "")}"></label>
    <label>Default category<input name="category" list="vendor-categories" value="${esc(vendor.category || "")}"></label>
    <datalist id="vendor-categories">${categoryOptions(s)}</datalist>
    ${customInputs(s, vendor, "vendor")}
    <label>Usual payment method<input name="pay_method" value="${esc(vendor.pay_method || "")}"></label>
    <p class="fine">Text only. Never a card or bank number.</p>
    <label>Credit limit<input name="credit_limit" value="${vendor.credit_limit_cents ? esc(formatCents(vendor.credit_limit_cents)) : ""}"></label>
    ${showTax ? `<label>Tax ID<input name="tax_id" value="${esc(vendor.tax_id || "")}"></label>` : `<p>Tax ID ${esc(last4(vendor.tax_id))} <button type="button" class="btn ghost" data-action="show-tax" data-id="${esc(vendor.id)}">Show full tax ID</button></p>`}
    <label class="check"><input type="checkbox" name="form_1099"${vendor.form_1099 ? " checked" : ""}>1099</label>
    <label class="check"><input type="checkbox" name="w9_on_file"${vendor.w9_on_file ? " checked" : ""}>${say("W-9 on file")}</label>
    <label>${say("W-9 date")}<input name="w9_date" value="${esc(vendor.w9_date || "")}"></label>
    ${madeUpLine(s)}<label>${say("W-9 file")}<input type="file" name="w9"></label>
    <label>Notes<textarea name="notes">${esc(vendor.notes || "")}</textarea></label>
    <label>Main contact name<input name="c_name" value="${esc((vendor.contacts && vendor.contacts[0] && vendor.contacts[0].name) || "")}"></label>
    <label>Main contact role<input name="c_role" value="${esc((vendor.contacts && vendor.contacts[0] && vendor.contacts[0].role) || "")}"></label>
    <label>Main contact email<input name="c_email" value="${esc((vendor.contacts && vendor.contacts[0] && vendor.contacts[0].email) || "")}"></label>
    <label>Main contact phone<input name="c_phone" value="${esc((vendor.contacts && vendor.contacts[0] && vendor.contacts[0].phone) || "")}"></label>
    <button type="submit" class="btn" data-action="save-vendor" data-new-prefix="v" data-id="${esc(vendor.id || "")}" data-record-id="${esc(vendor.id || "")}">Save vendor</button>
  </form>`;
}

function vendorBills(s, vendor) {
  const rows = (s.docs.bills || []).filter((bill) => bill.vendor_id === vendor.id);
  if (!rows.length) return `<p class="fine">No bills for this vendor.</p>`;
  const list = rows.map((bill) => `<li><a href="#/bill/${esc(bill.id)}">${esc(bill.invoice_number || bill.id)}</a> <span class="fine">${esc(bill.status || "")}</span></li>`).join("");
  return `<h3>Bills</h3><ul>${list}</ul>`;
}

function vendorView(s) {
  const vendor = s.docs.vendors.find((row) => row.id === s.pageId);
  if (!vendor) return missing(s);
  return `<div class="table-card">
    <h2>${esc(vendor.legal_name)}</h2>
    <p>${esc(vendor.vendor_type || "")} · ${vendor.active === false ? "Archived" : "Active"} · Tax ID ${esc(last4(vendor.tax_id))}</p>
    <p>${esc([vendor.street, vendor.city, vendor.region, vendor.postal, vendor.country].filter(Boolean).join(", "))}</p>
    <p>${esc(vendor.phone || "")} · ${esc(vendor.email || "")}</p>
    ${vendor.w9_on_file ? `<p>W-9 on file</p>` : ""}
    ${customLines(s, vendor, "vendor")}
    <p>Pay site ${esc(vendor.pay_site || "")} · Account ${esc(s.accountOpen === vendor.id ? (vendor.account_number || "") : maskAccount(vendor.account_number))} · ${esc(vendor.terms || "")}</p>
    ${s.me && s.me.effective_role === "owner" && vendor.account_number ? `<p><button type="button" class="btn ghost" data-action="show-account" data-id="${esc(vendor.id)}">${s.accountOpen === vendor.id ? "Hide account number" : "Show account number"}</button></p>` : ""}
    ${s.me && s.me.effective_role === "owner" && vendor.website && vendor.website !== vendor.pay_site ? `<p><button type="button" class="btn ghost" data-action="office-pay-site" data-id="${esc(vendor.id)}">Use this website as the pay site</button></p>` : ""}
    <p>Run in ${esc(runWhere(s, vendor))}</p>
    ${vendor.notes ? `<p data-vendor-notes>${esc(vendor.notes)}</p>` : ""}
    ${vendorBills(s, vendor)}
    ${signInHosts(s, vendor)}
    ${autopayVendor(s, vendor)}
    ${s.me.effective_role === "owner" ? autoVendorForm(s, vendor) : ""}
    ${s.me.effective_role === "owner" ? `<div class="row under"><button type="button" class="btn" data-action="edit-vendor" data-id="${esc(vendor.id)}">Edit</button><button type="button" class="btn ghost" data-action="archive-vendor" data-id="${esc(vendor.id)}">Archive</button></div>` : ""}
  </div>`;
}

function inviteOffers(s) {
  const rows = s.invites || [];
  if (!rows.length) return "";
  const lines = rows.map((row) => {
    const name = companyLabel(row);
    return `<p>Join ${esc(name)} as ${memberRole(row.role)}?
      <button type="button" class="btn" data-action="accept-invite" data-verb="join" data-id="${esc(row.business_id)}">Accept</button>
      <button type="button" class="btn ghost" data-action="decline-invite" data-verb="decline" data-id="${esc(row.business_id)}">Decline</button></p>`;
  }).join("");
  return `<section class="card pad stack"><h2>Invites</h2>${lines}</section>`;
}

function previewRoleControl(s) {
  if (!s.config || s.config.mode !== "demo") return "";
  if (!s.me || s.me.role !== "owner") return `<p class="fine">Preview role is for the Owner.</p>`;
  const current = s.me.effective_role === "approver" ? "approver" : "owner";
  return `<div class="row"><span class="fine">Preview role</span>
      <button type="button" class="btn ${current === "owner" ? "" : "ghost"}" data-action="preview-role" data-role="owner">Owner</button>
      <button type="button" class="btn ${current === "approver" ? "" : "ghost"}" data-action="preview-role" data-role="approver">Approver</button></div>`;
}

function nextSeatCard(s) {
  if (!s.me || !s.me.next_place) return "";
  const place = s.me.next_place;
  const id = esc(s.me.next_id || "");
  const business = esc(s.me.business_id || "");
  if (s.me.can_take) {
    return `<section class="card pad stack">
      ${takeOverForm({ id: s.me.next_id, business_id: s.me.business_id, offer: s.me.offer, name: "" })}
      <button type="button" class="btn ghost" data-action="next-answer" data-choice="stepdown" data-id="${id}" data-business="${business}">Step down</button>
    </section>`;
  }
  if (s.me.take_on && s.me.next_words !== "Asked, not accepted yet") {
    return `<section class="card pad stack">
      <p>You can take over on ${esc(s.me.take_on)}.</p>
      <button type="button" class="btn ghost" data-action="next-answer" data-choice="stepdown" data-id="${id}" data-business="${business}">Step down</button>
    </section>`;
  }
  if (s.me.next_words === "Asked, not accepted yet") {
    return `<section class="card pad stack">
      <p>You are asked to be next in line for this company. You are number ${esc(place)}.</p>
      <div class="row">
        <button type="button" class="btn" data-action="next-answer" data-choice="accept" data-id="${id}" data-business="${business}">Accept</button>
        <button type="button" class="btn ghost" data-action="next-answer" data-choice="decline" data-id="${id}" data-business="${business}">Decline</button>
      </div>
    </section>`;
  }
  return `<section class="card pad stack">
    <p>You are number ${esc(place)} in line for this company.</p>
    <p>${esc(s.me.next_words || "")}</p>
    <button type="button" class="btn ghost" data-action="next-answer" data-choice="stepdown" data-id="${id}" data-business="${business}">Step down</button>
  </section>`;
}

function handPage(s) {
  const owner = s.me && s.me.effective_role === "owner";
  if (!owner) return `<section class="card pad"><h1>Hand over this company</h1><p>Owner only.</p></section>`;
  const row = s.handover || { step: "none", items: [], ticks: [], lines: [] };
  const step = row.step || "none";
  const ticks = new Set(row.ticks || []);
  const items = (row.items || []).map((item) => {
    const on = ticks.has(item.id);
    const button = step === "outside" || step === "join"
      ? `<button type="button" class="btn ghost under" data-action="handover-tick" data-item="${esc(item.id)}"${on ? " disabled" : ""}>${on ? "Ticked" : "Tick"}</button>`
      : "";
    return `<li class="card pad"><p>${esc(item.sentence || "")}</p>${button}</li>`;
  }).join("");
  const start = step === "none" ? `<form class="stack card pad">
      <label>New owner's wallet<input name="wallet" required placeholder="0x" autocomplete="off"></label>
      <button type="submit" class="btn" data-action="handover-start">Add the new owner</button>
    </form>` : "";
  const waiting = step === "join" ? `<p>The new owner has not joined yet.</p>` : "";
  const proof = step === "proof" ? `<button type="button" class="btn" data-action="handover-proof">I opened them on this browser</button>` : "";
  const finish = step === "finish" ? `<button type="button" class="btn" data-action="handover-finish">Finish: remove the previous owner</button>` : "";
  const lines = (row.lines || []).map((line) => `<p>${esc(line)}</p>`).join("");
  const again = step === "done" ? `<p><a class="btn" href="#/next">Who takes over</a></p>` : "";
  return `<div class="stack" data-handover="${esc(step)}">
    <h1>Hand over this company</h1>
    <p>This passes on control of Betty, not legal ownership of the company.</p>
    ${start}
    ${waiting}
    ${items ? `<ul class="stack">${items}</ul>` : ""}
    ${proof}
    ${finish}
    ${lines}
    ${again}
    ${err(s)}
  </div>`;
}

function nextPage(s) {
  const owner = s.me && s.me.effective_role === "owner";
  if (!owner) return `<section class="card pad"><h1>Who takes over</h1><p>Owner only.</p></section>`;
  const days = Number(s.nextDays);
  const quietDays = Number(s.quietDays);
  const warnDays = Number(s.warnDays);
  const every = days > 0
    ? `Every ${esc(days)} days the next person is asked to sign in once.`
    : "The next person is asked to sign in on the schedule shown here.";
  const wait = quietDays > 0 && warnDays > 0
    ? `After ${esc(quietDays)} days without an Owner, Betty shows a warning for ${esc(warnDays)} days.`
    : "The wait is the one shown here.";
  const people = s.nextPeople || [];
  const rows = people.map((person, index) => {
    const up = index > 0 ? `<button type="button" class="btn ghost" data-action="next-up" data-id="${esc(person.id)}">Move up</button>` : "";
    const down = index < people.length - 1 ? `<button type="button" class="btn ghost" data-action="next-down" data-id="${esc(person.id)}">Move down</button>` : "";
    const quiet = person.push_on ? "" : " Notifications are off.";
    return `<li class="card pad">
      <p><b>${esc(person.place)}. ${esc(person.label)}</b> ${esc(shortWallet(person.wallet))}</p>
      <p>${esc(person.words || "")}${quiet}</p>
      <div class="row">${up}${down}<button type="button" class="btn ghost" data-action="next-remove" data-id="${esc(person.id)}">Remove</button></div>
    </li>`;
  }).join("");
  const quiet = (s.nextQuiet || []).map((line) => `<li>${esc(line)}</li>`).join("");
  const notices = (s.nextNotices || []).map((line) => `<p>${esc(line)}</p>`).join("");
  const ready = people.some((person) => person.status === "accepted" && person.public_key);
  const finish = ready ? `<button type="button" class="btn" data-action="next-finish">Finish sealing copies</button>` : "";
  const hold = s.me && s.me.hold_on && s.me.hold_sentence ? `<p data-hold>${esc(s.me.hold_sentence)}</p>` : "";
  const later = s.me && s.me.show_next_steps
    ? `<ol data-after-hold><li>Name your own next people.</li><li>Remove the earlier Owner.</li><li>Things outside Betty.</li></ol>`
    : "";
  return `<div class="stack">
    <h1>Who takes over</h1>
    <p>This passes on control of Betty, not legal ownership of the company.</p>
    <p>Don't pick a person who also controls the hosting account. That person could get around the wait.</p>
    <p>${every} Betty has no email.</p>
    <p>${wait}</p>
    ${hold}
    ${later}
    ${owner ? `<p><a href="#/handover">Hand over this company</a></p>` : ""}
    <p>Betty does not survive an unpaid hosting account with no usable backup.</p>
    ${s.config && s.config.mode === "demo" ? `<p><button type="button" class="btn ghost" data-action="next-pretend">${esc(PRETEND_BUTTON)}</button></p>` : ""}
    <p class="fine">Turn on notifications. Betty can only tell people who have them on.</p>
    ${quiet ? `<ul>${quiet}</ul>` : ""}
    ${notices}
    ${rows ? `<ol class="stack">${rows}</ol>` : `<p>Nobody is named yet.</p>`}
    <form class="stack card pad">
      <label>Wallet<input name="wallet" required placeholder="0x" autocomplete="off"></label>
      <label>Short name<input name="label" maxlength="40" required></label>
      <button type="submit" class="btn" data-action="next-add">Add</button>
    </form>
    ${finish}
    ${err(s)}
  </div>`;
}

function team(s) {
  const owner = s.me.effective_role === "owner";
  const canInvite = owner || (Number(s.me.switch_mode) && Number((s.me.switches || {}).hr) === 1);
  const cards = (s.team || []).map((person) => switchCard(person, s.me, (s.switchPick || {})[person.id] || "", s.drawers || [])).join("");
  const rows = (s.team || []).map((person) => `<tr>
    <td>${esc(shortWallet(person.wallet))} <button type="button" class="btn ghost" data-action="copy-wallet" data-wallet="${esc(person.wallet)}">Copy</button></td>
    <td>${esc(person.role)}</td>
    <td>${esc(shortWallet(person.added_by || ""))}</td>
    <td>${esc(shownWhen(String(person.added_at || "").slice(0, 10), shownZone(s)))}</td>
    <td>${esc(shownWhen(person.last_signin, shownZone(s)))}</td>
    <td>${esc(person.devices || 0)}</td>
    <td>${esc(person.status)}</td>
    <td>${owner && person.status !== "Removed" ? `<button type="button" class="btn ghost" data-action="role-member" data-id="${esc(person.id)}" data-role="${person.role === "owner" ? "approver" : "owner"}">Make ${person.role === "owner" ? "Approver" : "Owner"}</button>
      <button type="button" class="btn ghost" data-action="remove-member" data-id="${esc(person.id)}">Remove</button>
      <button type="button" class="btn ghost" data-action="signout-member" data-id="${esc(person.id)}">Sign out devices</button>` : ""}</td>
  </tr>`).join("");
  return `<div class="table-card">
    ${madeUpLine(s)}
    ${inviteOffers(s)}
    ${nextLineCards(s)}
    ${nextSeatCard(s)}
    ${owner ? `<p><a class="btn ghost" href="#/next">Who takes over</a></p><p><a class="btn ghost" href="#/handover">Hand over this company</a></p>` : ""}
    ${rekeyLine(s.rekeyDue)}
    ${previewRoleControl(s)}
    <p class="fine">${esc(ownerAlone())}</p>
    ${canInvite ? `<form class="row"><label>${say("Invite Approver wallet")}<input name="wallet" required></label><button class="btn" type="submit" data-action="invite">Invite</button></form>` : ""}
    <p class="fine">${s.sharedNote ? "Access shared" : ""}</p>
    <table class="cards"><thead><tr><th>${say("Wallet")}</th><th>Role</th><th>Added by</th><th>Added</th><th>Last sign-in</th><th>Devices</th><th>Status</th><th></th></tr></thead><tbody>${rows}</tbody></table>
    ${cards}
    ${officeDeskLine(s)}
  </div>`;
}

function officeDeskLine(s) {
  const desks = ((s.docs && s.docs.office && s.docs.office.desks) || []).filter((desk) => desk && desk.connected);
  if (!desks.length) return `<p class="fine">No computer has connected a spreadsheet folder.</p>`;
  const labels = desks.map((desk) => `${esc(desk.label || "Browser")} desk ${esc(desk.id || "")}`).join(", ");
  return `<p class="fine">Office spreadsheets: ${labels} connected.</p>`;
}

function logPage(s) {
  const members = [...new Set((s.activity || []).map((row) => row.wallet))];
  const actions = [...new Set((s.activity || []).map((row) => row.action))];
  return `<div class="filters">
    <label>Member<select id="log-member" data-action="log-filter" data-live="1"><option value="">Any</option>${members.map((wallet) => `<option${s.logFilter.member === wallet ? " selected" : ""}>${esc(wallet)}</option>`).join("")}</select></label>
    <label>Action<select id="log-action" data-action="log-filter" data-live="1"><option value="">Any</option>${actions.map((action) => `<option value="${esc(action)}"${s.logFilter.action === action ? " selected" : ""}>${esc(codeLabel(action).plain)}</option>`).join("")}</select></label>
    <label>From<input id="log-from" data-action="log-filter" data-live="1" value="${esc(s.logFilter.from || "")}"></label>
    <label>To<input id="log-to" data-action="log-filter" data-live="1" value="${esc(s.logFilter.to || "")}"></label>
    <button type="button" class="btn" data-action="export-log">Export</button>
  </div>
  <div class="table-card"><table class="cards"><thead><tr><th>Time</th><th>Wallet</th><th>Action</th><th>Target</th></tr></thead><tbody>
    ${filteredLog(s).map((row) => {
      const note = (s.officeNotes || {})[row.entry_hash || ""];
      const change = note ? ` ${esc(note.file || "")} / ${esc(note.sheet || "")} / ${esc(note.item || "")}: ${esc(note.old ?? "")} -> ${esc(note.new ?? "")}` : "";
      const undo = note && row.action === "office_write" ? ` <button type="button" class="btn ghost" data-action="office-undo" data-id="${esc(row.entry_hash || "")}">Undo</button>` : "";
      const stamp = logStamp(row);
      return `<tr><td>${esc(formatStamp(row.ts, shownZone(s)))}</td><td>${esc(shortWallet(row.wallet))}</td><td>${codeCell(row.action)}</td><td>${userText(plainTarget(row.target || ""))}${stamp ? ` ${esc(stamp)}` : ""}${change}${undo}</td></tr>`;
    }).join("")}
  </tbody></table></div>
  ${importedHistory(s)}`;
}

function importedHistory(s) {
  const rows = s.importedActivity || [];
  if (!rows.length) return "";
  const body = rows.map((row) => `<tr><td>${esc(formatStamp(row.ts, shownZone(s)))}</td><td>${esc(shortWallet(row.wallet))}</td><td>${codeCell(row.action)}</td><td>${userText(plainTarget(row.target || ""))}</td></tr>`).join("");
  return `<h2>Imported history</h2><p class="fine">Copied from a backup file. These rows are not approvals or payments.</p><div class="table-card"><table class="cards"><thead><tr><th>Time</th><th>Wallet</th><th>Action</th><th>Target</th></tr></thead><tbody>${body}</tbody></table></div>`;
}

function filteredLog(s) {
  return (s.activity || []).filter((row) => {
    if (s.logFilter.member && row.wallet !== s.logFilter.member) return false;
    if (s.logFilter.action && row.action !== s.logFilter.action) return false;
    const day = String(row.ts || "").slice(0, 10);
    if (s.logFilter.from && day < s.logFilter.from) return false;
    if (s.logFilter.to && day > s.logFilter.to) return false;
    return true;
  });
}

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

function browserZone() {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || "America/New_York";
  } catch {
    return "America/New_York";
  }
}

function profileCard(s) {
  const owner = s.me.effective_role === "owner";
  const profile = shownCompany(s);
  const logo = logoData(s);
  if (!owner) return `<section id="sec-profile" class="profile-card"><h2>Business profile</h2>${madeUpLine(s)}${businessBlock(profile, logo)}</section>`;
  const month = Number(profile.fiscal_month || 1);
  const months = MONTHS.map((label, index) => `<option value="${index + 1}"${month === index + 1 ? " selected" : ""}>${label}</option>`).join("");
  const tax = s.profileTax
    ? `<label>Tax ID<input name="tax_id" value="${esc(profile.tax_id || "")}"></label>`
    : `<p>Tax ID ${profile.tax_id ? `••-•••${esc(last4(profile.tax_id))}` : ""} <button type="button" class="btn ghost" data-action="show-profile-tax">Show full tax ID</button></p>`;
  const nameMust = s.config && s.config.mode === "demo" ? "" : " required";
  return `<section id="sec-profile" class="profile-card"><h2>Business profile</h2>
    <form class="stack">
      ${madeUpLine(s)}
      <label>Legal name<input name="legal_name"${nameMust} value="${esc(profile.legal_name || profile.name || "")}"></label>
      <label>${say("DBA")}<input name="dba" value="${esc(profile.dba || "")}"></label>
      <label>Address line 1<input name="address1" value="${esc(profile.address1 || "")}"></label>
      <label>Address line 2<input name="address2" value="${esc(profile.address2 || "")}"></label>
      <label>City<input name="city" value="${esc(profile.city || "")}"></label>
      <label>State / region<input name="region" value="${esc(profile.region || "")}"></label>
      <label>ZIP / postal code<input name="postal" value="${esc(profile.postal || "")}"></label>
      <label>Country<input name="country" value="${esc(profile.country || "United States")}"></label>
      <label>Phone<input name="phone" type="text" inputmode="tel" autocomplete="tel" pattern="${PHONE_PATTERN}" title="Digits, brackets, spaces, and dashes" value="${esc(profile.phone || "")}"></label>
      <label>Email<input name="email" value="${esc(profile.email || "")}"></label>
      <label>Website<input name="website" value="${esc(profile.website || "")}"></label>
      ${tax}
      ${madeUpLine(s)}<label>Logo, PNG or JPG, 500 KB<input type="file" name="logo" accept="image/png,image/jpeg"></label>
      ${logo ? `<img class="biz-logo" alt="Business logo" src="${esc(logo)}"><button type="button" class="btn ghost" data-action="remove-logo">Remove</button>` : ""}
      <label>Fiscal year starts<select name="fiscal_month">${months}</select></label>
      <label>Time zone<input name="timezone" value="${esc(profile.timezone || browserZone())}"></label>
      <label class="check"><input type="checkbox" name="clock_24"${clock24() ? " checked" : ""}>Use 24-hour time on this computer</label>
      <p class="fine">Times use ${esc(profile.timezone || browserZone())}.</p>
      ${(profile.timezone && browserZone() !== profile.timezone) ? `<p class="fine">This computer is set to ${esc(browserZone())}. The company uses ${esc(profile.timezone)}.</p>` : ""}
      <p>Currency USD</p>
      <button type="submit" class="btn" data-action="save-profile" data-record-id="profile">Save profile</button>
    </form>
  </section>`;
}

function notifications(s) {
  return `<div id="sec-notifications"><h2>Notifications</h2>
    <p>On an iPhone, push arrives only after you add Agent Betty to your Home Screen.</p>
    <button type="button" class="btn ghost" data-action="enable-push">Allow notifications</button>
    <label class="check"><input type="checkbox" data-action="mute-briefing"${s.me.briefing_mute ? " checked" : ""}>Mute the morning briefing</label>
    <form class="stack"><h2>Betty updates</h2>
      <p class="fine">Muted updates stay in Messages, without a push. The push only says you have a new message.</p>
      ${EVENT_TYPES.map((kind) => `<label class="check"><input type="checkbox" name="mute" value="${esc(kind)}"${(s.me.message_mute || []).includes(kind) ? " checked" : ""}>Mute ${esc(kind.replace(/_/g, " "))}</label>`).join("")}
      <button type="submit" class="btn" data-action="save-message-mute">Save notification settings</button>
    </form>
    <label class="check"><input type="checkbox" data-action="toggle-voice"${s.voiceOn ? " checked" : ""}>Voice</label>
    <p class="fine">Voice uses this browser's speech. The payment PIN is typed, never spoken.</p>
    <label class="check"><input type="checkbox" data-action="toggle-easy"${s.easyOn ? " checked" : ""}>Easy mode</label>
    <label>Amount jump warning, percent<input data-action="save-jump" inputmode="numeric" value="${esc(s.jumpPercent ?? 25)}"></label>
  </div>`;
}

function lockHours(minutes) {
  const n = Number(minutes);
  if (n < 60) return `${n} min`;
  if (n === 60) return "60 min";
  return `${n / 60} h`;
}

function lockForm(s) {
  const max = Number(s.me.idle_max || 60);
  const mine = Number(s.me.idle_minutes || 5);
  const choices = [5, 15, 30, 60, 120, 240, 480];
  const owner = s.me.effective_role === "owner";
  const opts = (limit, current) => choices.filter((n) => n <= limit).map((n) => `<option value="${n}"${n === current ? " selected" : ""}>${lockHours(n)}</option>`).join("");
  const maxField = owner
    ? `<label>Business max<select name="idle_max">${opts(480, choices.includes(max) ? max : 60)}</select></label>`
    : `<p class="fine">Business max ${esc(lockHours(max))}</p>`;
  const keep = s.me.keep_awake || { mode: "off", days: [1, 2, 3, 4, 5], start: "09:00", end: "17:00", tz: (s.docs.profile && s.docs.profile.timezone) || "UTC" };
  const days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((name, index) => {
    const n = index + 1;
    const on = (keep.days || []).map(Number).includes(n);
    return `<label class="check"><input type="checkbox" name="day" value="${n}"${on ? " checked" : ""}>${name}</label>`;
  }).join("");
  const awake = s.browserStatus === "awake" ? "Awake" : "Asleep (wakes on Pay now, about 10–30 seconds).";
  const awakeForm = owner ? `<form id="sec-browser" class="stack"><h2>Betty's browser</h2>
      ${pretendMoney(s)}
      <label>Keep awake<select name="mode">
        <option value="off"${keep.mode !== "hours" && keep.mode !== "always" ? " selected" : ""}>Off</option>
        <option value="hours"${keep.mode === "hours" ? " selected" : ""}>During work hours</option>
        <option value="always"${keep.mode === "always" ? " selected" : ""}>Always</option>
      </select></label>
      <div class="row">${days}</div>
      <label>Start<input name="start" type="time" required value="${esc(keep.start || "09:00")}"></label>
      <label>End<input name="end" type="time" required value="${esc(keep.end || "17:00")}"></label>
      <label>Time zone<select name="tz">${zoneOptions(keep.tz || "UTC")}</select></label>
      <p>Browser: ${esc(awake)}</p>
      <button type="submit" class="btn" data-action="save-awake">Save keep awake</button>
    </form>` : `<p>Browser: ${esc(awake)}</p>`;
  const personalLimit = owner ? 480 : max;
  return `<form id="sec-lock" class="stack"><h2>Lock</h2>
      ${maxField}
      <label>Lock after<select name="idle_minutes">${opts(personalLimit, choices.includes(mine) ? mine : 5)}</select></label>
      <label class="check"><input type="checkbox" name="stay"${s.stay ? " checked" : ""}>Stay signed in ${stayHours(s)} h</label>
      <p class="fine">A pay run or a payment PIN box pauses the lock timer.</p>
      <button type="submit" class="btn" data-action="save-lock">Save lock</button>
    </form>${awakeForm}`;
}

function rememberedSettingsTab() {
  try {
    return sessionStorage.getItem("ab.settingsTab") || "";
  } catch {
    return "";
  }
}

function currentSettingsTab(s) {
  const owner = s.me && s.me.effective_role === "owner";
  return pickSettingsTab(s.pageId, owner, rememberedSettingsTab());
}

function agentBillNotes(s, bill) {
  if (!bill || !bill.from_agent) return "";
  const title = bill.kind === "lcai" ? "Pay an AI agent in LCAI" : "From an AI agent";
  const job = bill.job_id ? `<p>${jobLinkHtml(bill.job_id)}</p>` : "";
  const anchor = bill.anchor_tx
    ? `<p>Receipt stamp ${outsideLink(`https://lightscan.app/tx/${bill.anchor_tx}`, "View on Lightscan")}</p>`
    : practiceStampHtml({ bill_id: bill.id, practice_stamp: practiceFingerprint(s, bill.id), tx_hash: "" });
  const sent = bill.receipt_sent_at ? `<p>receipt sent back to agent ${esc(bill.receipt_sent_at)}</p>` : "";
  const chain = bill.tx_hash ? `<p>Lightchain transaction ${esc(bill.tx_hash)}</p>` : "";
  const extra = bill.other_text
    ? `<p>Other text from this agent</p><pre class="fine">${esc(bill.other_text)}</pre>`
    : "";
  const raw = bill.source_shown || bill.source_text
    ? `<p>Invoice text</p><pre class="fine">${esc(bill.source_shown || bill.source_text)}</pre>`
    : "";
  const truck = bill.usdot
    ? `<p>Carrier check for USDOT ${esc(bill.usdot)}.</p>${agentReplyCard({ answer: bill.outside_answer || "", raw: bill.outside_raw || "" })}<p class="fine">${esc(bill.outside_at || "")}</p>`
    : "";
  return `<section class="stack"><p>${title}</p>${job}${truck}${extra}${raw}${chain}${anchor}${sent}</section>`;
}

function outsideBillBlock(s, bill) {
  const owner = s.me && s.me.effective_role === "owner";
  const settings = s.agentSettings || {};
  const agents = s.outsideAgents || [];
  const pays = (s.outsidePays || []).filter((row) => row.bill_id === bill.id);
  const past = pays.map((row) => {
    const held = row.status === "pending" || row.status === "unknown";
    const warn = held ? `<p class="error">This payment may have gone through, check Basescan</p>` : "";
    return warn + agentReplyCard(row);
  }).join("");
  if (!owner || !settings.outside_on || !agents.length) return past;
  const ask = s.outsideAsk && s.outsideAsk.billId === bill.id ? s.outsideAsk : null;
  const choices = agents.map((row) => `<option value="${esc(row.id)}"${ask && ask.agentId === row.id ? " selected" : ""}>${esc(row.name || row.skill_id)} · ${esc(row.skill_name || row.skill_id)}</option>`).join("");
  let panel = `<button type="button" class="btn ghost" data-action="ask-outside" data-id="${esc(bill.id)}">Ask another AI agent to check this bill</button>`;
  if (ask && ask.step === "edit") {
    panel = `<form class="stack"><label>Agent<select name="agent_id" data-action="outside-agent">${choices}</select></label>
      <label>Text that will be sent<textarea name="outside_text" rows="4">${esc(ask.text || "")}</textarea></label>
      <div class="row"><button type="button" class="btn" data-action="outside-price" data-id="${esc(bill.id)}">See the price</button>
      <button type="button" class="btn ghost" data-action="outside-cancel" data-id="${esc(bill.id)}">Cancel</button></div></form>`;
  } else if (ask && ask.step === "confirm" && ask.quote) {
    const quote = ask.quote;
    const practice = quote.practice === true;
    const money = practice
      ? `<p>Practice</p>`
      : `<p>Price $${esc(quote.price || "")}</p>
      <p>Payee ${esc(quote.payee || "")}</p>
      <p>Network ${esc(quote.network || "")}</p>`;
    panel = `<p>Agent ${esc(quote.agent || "")}</p>
      <p>Skill ${esc(quote.skill || "")}</p>
      <p>Text</p><pre>${esc(quote.text || "")}</pre>
      ${pretendMoney(s)}
      ${money}
      <div class="row"><button type="button" class="btn" data-action="outside-pay" data-id="${esc(bill.id)}">Confirm and pay</button>
      <button type="button" class="btn ghost" data-action="outside-cancel" data-id="${esc(bill.id)}">Cancel</button></div>`;
  } else if (ask && ask.step === "done" && ask.result) {
    const result = ask.result;
    panel = agentReplyCard({
      agent_name: result.agent,
      skill_name: result.skill,
      amount: result.practice ? "Practice" : result.price,
      answer: result.answer,
      tx_hash: result.practice ? "" : result.tx_hash,
      basescan: result.practice ? "" : result.basescan,
      link_tx: result.practice ? "" : result.link_tx,
      link_receipt: result.practice ? "" : result.link_receipt,
      receipt: result.practice ? "" : result.receipt,
    });
  }
  return `<section class="stack">${past}${panel}</section>`;
}

function agentsPage(s) {
  const rows = (s.agentBills || []).filter((row) => row.status !== "refused");
  const body = rows.map((row) => {
    const money = esc(billMoney(row));
    const flags = (row.flags || []).map((flag) => esc(flag)).join(", ");
    const job = row.job_id ? jobLinkHtml(row.job_id) : "";
    return `<tr><td><a href="#/bill/${esc(row.id)}">${esc(row.invoice_number || "")}</a></td><td>${esc(row.agent_name || "")}</td><td>${money}</td><td>${esc(row.status || "")}</td><td>${flags}</td><td>${job}</td></tr>`;
  }).join("");
  const table = body
    ? `<table class="cards"><thead><tr><th>Invoice</th><th>Agent</th><th>Amount</th><th>Status</th><th>Flags</th><th>Job</th></tr></thead><tbody>${body}</tbody></table>`
    : `<p class="fine">No invoices from other AI agents yet.</p>`;
  return `<section class="stack"><p>Invoices from other AI agents land here. Nothing is paid until you tap Confirm and enter the payment PIN.</p>${table}<p><a href="#/settings/agents">Other AI agents</a></p></section>`;
}

function agentSettings(s) {
  const vendors = (s.docs.vendors || []).filter((vendor) => vendor.active !== false);
  const options = vendors.map((vendor) => `<option value="${esc(vendor.id)}">${esc(vendor.legal_name || vendor.id)}</option>`).join("");
  const rows = (s.agentPartners || []).map((row) => {
    const used = row.last_used ? esc(row.last_used) : "not used yet";
    const state = row.revoked ? "Revoked" : "Active";
    const button = row.revoked ? "" : `<button type="button" class="btn ghost" data-action="revoke-agent" data-id="${esc(row.id)}">Revoke</button>`;
    return `<li>${esc(row.name)} · ${esc(row.vendor_name || row.vendor_id)} · ${state} · last used ${used} ${button}</li>`;
  }).join("");
  const settings = s.agentSettings || {};
  const key = s.agentKey ? `<p>Copy this key now. Betty stores only a hash, and this is the only time it is shown.</p><p><code>${esc(s.agentKey)}</code></p>` : "";
  return `<section id="sec-agents" class="stack"><h2>Other AI agents</h2>
    <p>Another AI agent can send Betty an invoice or ask if that invoice is paid. Betty answers only about that agent's own invoices. She never pays unless you tap Confirm and enter the payment PIN.</p>
    <p><a href="#/agents">Open the agent inbox</a></p>
    ${key}
    ${rows ? `<ul>${rows}</ul>` : `<p class="fine">No agent keys yet.</p>`}
    <form class="stack"><h3>New agent key</h3>
      <label>Name<input name="name" required maxlength="80"></label>
      <label>Vendor<select name="vendor_id">${options}</select></label>
      <label>Saved account<input name="saved_account" maxlength="80" placeholder="The account already saved for this vendor"></label>
      <label>LCAI address<input name="lcai_address" maxlength="42" placeholder="Only for paying this agent in LCAI"></label>
      <button type="submit" class="btn" data-action="create-agent-key">Make a key</button>
    </form>
    <form class="stack"><h3>Outside checks</h3>
      <p class="fine">Off unless you turn it on. A check never pays a bill and never skips Confirm and the payment PIN.</p>
      <label class="check"><input type="checkbox" name="truck_check"${settings.truck_check ? " checked" : ""}>Check trucking companies with an outside AI agent</label>
      <p class="fine">Before you pay a trucking bill, Betty can ask whether the trucking company is registered and active. Only the public USDOT number is sent.</p>
      <h3>Agents Betty can pay</h3>
      ${s.config && s.config.mode === "demo" ? `${pretendMoney(s)}<p>Paying another agent here is practice.</p>` : `<p>Betty pays these agents tiny amounts in USDC on Base. She always asks you first.</p>`}
      <label class="check"><input type="checkbox" name="outside_on"${settings.outside_on ? " checked" : ""}>Turn on sending the text shown on the confirm screen</label>
      <label>Most in one day, dollars<input name="daily_cap" inputmode="decimal" value="${esc(((settings.daily_cap_cents ?? 25) / 100).toFixed(2))}"></label>
      ${(s.outsideAgents || []).length ? `<ul>${(s.outsideAgents || []).map((row) => `<li>${outsideAgentLine(row)} · $${esc(((row.call_cap_cents || 0) / 100).toFixed(2))} <button type="button" class="btn ghost" data-action="remove-outside-agent" data-id="${esc(row.id)}">Remove</button></li>`).join("")}</ul>` : `<p class="fine">No agents yet.</p>`}
      ${s.config && s.config.mode === "demo" ? `<p>The practice agent is built in. A demo does not add another agent's address.</p>` : `<label>Agent card link<input name="card_url" value="${esc((s.outsideCard && s.outsideCard.url) || "")}" placeholder="https://"></label>
      <button type="button" class="btn ghost" data-action="read-outside-card">Read this agent</button>
      ${s.outsideCard ? `<p>${esc(s.outsideCard.name || "Agent")}</p><label>Skill<select name="skill_id">${(s.outsideCard.skills || []).map((skill) => `<option value="${esc(skill.id)}">${esc(skill.name)}${skill.price ? ` · $${esc(skill.price)}` : ""}</option>`).join("")}</select></label><label>Most for one call, dollars<input name="call_cap" inputmode="decimal" value="0.05"></label><button type="button" class="btn" data-action="add-outside-agent">Add this agent</button>` : ""}`}
      <button type="submit" class="btn" data-action="save-agent-settings">Save outside checks</button>
    </form>
  </section>`;
}

function settingsFrame(s, tab, panels) {
  const owner = s.me && s.me.effective_role === "owner";
  const tabs = allowedTabs(!!owner);
  const bar = tabs.map((item) => {
    const on = item.id === tab;
    const selected = on ? "true" : "false";
    return `<a role="tab" class="btn ghost${on ? " on" : ""}" href="#/settings/${item.id}" aria-selected="${selected}" tabindex="${on ? "0" : "-1"}">${esc(item.label)}</a>`;
  }).join("");
  return `<div class="settings-page">
    ${pretendMoney(s)}
    <div class="section-tabs" role="tablist" aria-label="Settings sections">${bar}</div>
    <div class="settings-grid" role="tabpanel" id="settings-panel">${panels[tab] || ""}</div>
  </div>`;
}

function bettyPointers(s) {
  const demo = !!(s && s.config && s.config.mode === "demo");
  const which = demo
    ? "In this demo the stamp is practice, so nothing is on Lightchain."
    : "On your own copy the stamp is the record on Lightchain.";
  return `<section id="sec-verify"><h2>Receipt check</h2>
      <p>Receipt check says whether a saved receipt is the same as when it was stamped. It does not prove the bank moved the money.</p>
      <p class="fine" data-check-which>${esc(which)}</p>
      <p><a class="btn ghost" href="#/verify">Open receipt check</a></p>
    </section>
    <section id="sec-form-needs"><h2>Betty needs this</h2>
      <p>When a form is waiting for an answer, Fill a form shows Betty needs this. That step stays on the form.</p>
      <p><a class="btn ghost" href="#/forms">Open Fill a form</a></p>
    </section>
    <section id="sec-form-review"><h2>Review before submit</h2>
      <p>Before a form is sent, Fill a form shows Review before submit. Nothing is sent until you submit and enter the payment PIN.</p>
      <p><a class="btn ghost" href="#/forms">Open Fill a form</a></p>
    </section>`;
}

function demoCapsForm(s) {
  const caps = s.demoCaps;
  if (!caps) return "";
  const field = (name, label, spend) => `<label>${esc(label)}<input name="${name}" inputmode="numeric" value="${esc(String(caps[name]))}"></label><p class="fine">${esc(spend)}</p>`;
  const testers = (caps.testers || []).map((wallet) => `<li>${esc(wallet)} <button type="button" class="btn ghost" data-action="remove-tester" data-wallet="${esc(wallet)}">Remove</button></li>`).join("");
  return `<form id="sec-demo-caps" class="stack"><h3>Daily caps</h3>
    <p class="fine">Public visitors use the public caps. The owner wallet and the tester list share the tester caps and do not count against the public caps.</p>
    ${field("public_job_cap", "Public jobs per Eastern day", `Today: ${caps.public_jobs_today} jobs`)}
    ${field("public_ask_cap", "Public Asks per wallet per Eastern day", `Today on this wallet: ${caps.public_asks_today} Asks`)}
    ${field("public_lcai_cap", "Public LCAI per UTC day", `Today: ${caps.public_lcai_today} LCAI`)}
    ${field("tester_job_cap", "Tester jobs per Eastern day", `Today: ${caps.tester_jobs_today} jobs`)}
    ${field("tester_lcai_cap", "Tester LCAI per UTC day", `Today: ${caps.tester_lcai_today} LCAI`)}
    <button type="submit" class="btn" data-action="save-demo-caps">Save caps</button>
    <h3>Tester wallets</h3>
    ${testers ? `<ul>${testers}</ul>` : `<p class="fine">No extra tester wallets. The owner wallet already uses this budget.</p>`}
    <label>Wallet<input name="add_tester" maxlength="42" placeholder="0x" autocomplete="off"></label>
    <button type="submit" class="btn" data-action="add-tester">Add tester</button>
  </form>`;
}

function settings(s) {
  const owner = s.me.effective_role === "owner";
  const tab = currentSettingsTab(s);
  const profile = profileCard(s);
  if (!owner) {
    const panels = {
      business: profile,
      security: `${lockForm(s)}${notifications(s)}<p>An Approver can read bills, request payment, and approve. Members, the limit, logins, vendors, and models stay with the Owner.</p>`,
    };
    return settingsFrame(s, tab, panels);
  }
  const rules = s.me.rules || {};
  const ruleRows = Object.keys(rules).map((key) => {
    const named = codeLabel(key);
    return `<label class="check"><input type="checkbox" name="on-${esc(key)}"${rules[key].on ? " checked" : ""}>${esc(named.plain)}</label>
    <p class="fine">${esc(named.meaning)}</p>
    <label>Threshold<input name="th-${esc(key)}" value="${esc(rules[key].threshold)}"></label>`;
  }).join("");
  const tested = s.me.pay_tested || [];
  const current = s.me.models || {};
  const modelSelect = (job) => {
    const picked = current[job] || "auto";
    const auto = !picked || picked === "auto";
    const options = tested.map((model) => `<option value="${esc(model)}"${picked === model ? " selected" : ""}>${esc(model)}</option>`).join("");
    const extra = job === "pay" ? `<option disabled>Not tested for paying yet</option>` : "";
    const named = codeLabel(job);
    return `<label>${esc(named.plain)}<select name="${esc(job)}"><option value="auto"${auto ? " selected" : ""}>Auto (recommended)</option>${options}${extra}</select></label><p class="fine">${esc(named.meaning)}</p>`;
  };
  const demoTools = s.config && s.config.mode === "demo"
    ? `<section id="sec-demo" class="demo-tools"><h2>Demo tools</h2><p>Puts the sample bills, vendors and logins back to the latest build. Your team and PINs stay.</p><button type="button" class="btn under" data-action="demo-reset">Reset sample data</button>${demoCapsForm(s)}</section>`
    : "";
  const backup = `<section id="sec-backup"><h2>Backup</h2>
    <p class="fine">${say("Download an encrypted backup of this company. Without the owner's wallet, this backup can't be opened. It does not include payment PINs or server keys. Restore replaces this company only when no payment has been logged.")}</p>
    <p class="fine">The list of who takes over is not in the file.</p>
    <button type="button" class="btn under" data-action="backup-download">Download encrypted backup</button>
    ${madeUpLine(s)}<label>Backup file<input id="backup-file" type="file" accept=".betty-backup,application/zip" data-action="backup-file"></label>
    <div class="row"><button type="button" class="btn ghost" data-action="backup-preview">Preview</button>
    <button type="button" class="btn" data-action="backup-restore">Restore</button></div>
    ${s.backupSummary ? `<p>${esc(s.backupSummary)}</p>` : ""}
  </section>`;
  const panels = {
    business: `${profile}${setupSettings(s)}${s.paperUsage ? `<p id="paper-usage" class="${s.paperWarn ? "warn" : "fine"}">${esc(s.paperUsage)}</p>` : ""}`,
    security: `${lockForm(s)}
      <form id="sec-alerts" class="stack"><h2>Alert rules</h2><p class="fine">Lockout at 5 and 10 wrong payment PINs stays fixed.</p>${ruleRows}
        <button type="submit" class="btn" data-action="save-rules">Save rules</button></form>
      <form id="sec-reminders" class="stack"><h2>Bill reminders</h2>
        <p class="fine">The push text never includes a vendor or an amount. Times use ${esc(shownZone(s))}.</p>
        <label class="check"><input type="checkbox" name="payby"${s.me.reminders && s.me.reminders.payby === false ? "" : " checked"}>On the pay-by day</label>
        <label class="check"><input type="checkbox" name="due"${s.me.reminders && s.me.reminders.due === false ? "" : " checked"}>On the due date</label>
        <label class="check"><input type="checkbox" name="overdue"${s.me.reminders && s.me.reminders.overdue === false ? "" : " checked"}>The day after it is due</label>
        <label class="check"><input type="checkbox" name="event"${s.me.reminders && s.me.reminders.event === false ? "" : " checked"}>Appointment reminders</label>
        <button type="submit" class="btn" data-action="save-reminders">Save reminders</button>
      </form>
      <form id="sec-limit" class="stack"><h2>Spending limit</h2>
        <label>Dollars<input name="limit" value="${esc(((s.me.spending_limit_cents || 0) / 100).toFixed(2))}"></label>
        <button type="submit" class="btn" data-action="save-limit">Save limit</button></form>
      ${signHostForm(s)}
      ${notifications(s)}`,
    approvals: `<div id="sec-auto">${autoList(s)}</div>${approvalRulesForm(s)}
      <form id="sec-contacts-role" class="stack"><h2>Contacts</h2>
        <p class="fine">Approvers can always view contacts. This lets them add and edit contacts and websites. They still cannot delete them, and they cannot change logins. A person with their own switches uses that switch instead.</p>
        <label class="check"><input type="checkbox" name="on"${s.me.approver_contacts ? " checked" : ""}>Approvers can add and edit contacts</label>
        <button type="submit" class="btn" data-action="save-contacts-role">Save contacts setting</button>
      </form>`,
    betty: `${chromePanel(s)}
      <form id="sec-models" class="stack"><h2>AI models</h2>
        <p class="fine">Auto follows the model order. Pay uses a model that already passed a pay test and does not switch. Other jobs may try the next model once when the first answer cannot be used.</p>
        ${modelSelect("pay")}${modelSelect("read")}${modelSelect("review")}${modelSelect("chat")}
        ${s.config && s.config.ai_mode === "mock" ? `<p>Practice mode: add your Lightchain key to use real AI</p>` : `<p class="fine">Run pay test uses the sample biller three times. Three passes unlock that model for paying. A one-job check does not unlock paying.</p>`}
        <button type="button" class="btn" data-action="pay-test">Run pay test</button>
        ${s.payTestMessage ? `<p>${esc(s.payTestMessage)}</p>` : ""}
        ${s.payTestCount ? `<p class="fine">${esc(s.payTestCount)}</p>` : ""}
        ${modelRoster(s)}
        <ul class="fees">${modelFees(s, tested, current)}</ul>
        <button type="submit" class="btn" data-action="save-models">Save models</button></form>
      <div id="sec-key"><h2>Lightchain key</h2>
        <button type="button" class="btn" data-action="test-key">Test my Lightchain key</button>
        ${s.keyMessage ? `<p>${esc(s.keyMessage)}</p>` : ""}
        ${s.modelMessage ? `<p class="fine">${esc(s.modelMessage)}</p>` : ""}
      </div>
      <form id="sec-ai-budget" class="stack"><h2>AI budget</h2>
        <p class="fine">${say("Warn when LCAI spent today nears this amount. On the demo, the warning also uses the demo cap. Leave 0 to turn the copy's own budget off.")}</p>
        <label>${say("Daily budget in LCAI")}<input name="budget" inputmode="decimal" value="${esc(String(s.me.ai_budget_lcai ?? 0))}"></label>
        <button type="submit" class="btn" data-action="save-ai-budget">Save AI budget</button>
      </form>
      <form id="sec-take" class="stack"><h2>Betty's take</h2>
        <p class="fine">Off unless you turn it on. One review-model job writes a short note from the report totals. ${esc(reviewFee(s))}. Not financial or tax advice.</p>
        <label class="check"><input type="checkbox" name="take"${s.me.report_take ? " checked" : ""}>Betty's take on Reports</label>
        <button type="submit" class="btn" data-action="save-report-take">Save Betty's take</button>
      </form>
      ${bettyPointers(s)}`,
    bills: billsSetupForm(s),
    briefing: `<form id="sec-briefing" class="stack"><h2>This morning</h2>
        <p class="fine">The lists are built in this browser from bills you can already see. They do not use a Lightchain job. The morning push only says that the briefing is ready. Times use ${esc(shownZone(s))}.</p>
        <label class="check"><input type="checkbox" name="on"${s.me.briefing_on ? " checked" : ""}>Morning push</label>
        <label>Time<input name="time" value="${esc(s.me.briefing_time || "08:00")}" placeholder="08:00"></label>
        <label>Days<select name="days">
          <option value="weekdays"${s.me.briefing_days !== "every" ? " selected" : ""}>Monday to Friday</option>
          <option value="every"${s.me.briefing_days === "every" ? " selected" : ""}>Every day</option>
        </select></label>
        <label>Time zone<input name="tz" value="${esc(s.me.briefing_tz || (s.docs.profile && s.docs.profile.timezone) || "UTC")}"></label>
        <label class="check"><input type="checkbox" name="summary"${s.me.briefing_summary ? " checked" : ""}>Add Betty's written summary (uses 1 Lightchain job, ${esc(chatFee(s))})</label>
        <button type="submit" class="btn" data-action="save-briefing">Save briefing</button>
      </form>
      ${reportRolesForm(s)}
      ${reportScheduleList(s)}`,
    receipts: receiptsAnchorForm(s),
    backup: `${backup}${demoTools}`,
    agents: agentSettings(s),
    office: officeSettings(s),
  };
  return settingsFrame(s, tab, panels);
}

function modelRoster(s) {
  const rows = s.liveModels || [];
  if (!rows.length) return "";
  const checks = s.modelChecks || {};
  const items = rows.map((row) => {
    const name = row.id || "";
    const known = row.fee !== undefined && row.fee !== null && row.fee !== "";
    const fee = known ? `${row.fee} LCAI per job` : "see lightscan.app/ai";
    const status = checks[name] || "not checked";
    return `<li><span>${esc(name)}</span><span>${esc(String(fee))}</span><span>checked: ${esc(status)}</span><button type="button" class="btn ghost" data-action="model-check" data-id="${esc(name)}">Check this model</button></li>`;
  }).join("");
  return `<ul class="model-roster">${items}</ul>`;
}

function modelFees(s, tested, current) {
  const named = [...new Set([...(tested || []), ...Object.values(current || {})].filter(Boolean))];
  return named.map((model) => {
    const row = (s.liveModels || []).find((item) => item.id === model);
    const known = row && row.fee !== undefined && row.fee !== null && row.fee !== "";
    const fee = known ? `${row.fee} LCAI per job` : "see lightscan.app/ai";
    return `<li>${esc(model)} · ${esc(String(fee))}</li>`;
  }).join("");
}

function alertWord(kind, value) {
  const table = kind === "status"
    ? { open: "Open", snoozed: "Snoozed", dismissed: "Dismissed", checked: "Checked" }
    : { info: "Info", warning: "Warning", critical: "Critical" };
  if (!value) return "";
  return table[value] || value;
}

function alerts(s) {
  const severities = ["", "info", "warning", "critical"];
  const list = (s.alertRows || []).filter((row) => {
    if (s.alertFilter.severity && row.severity !== s.alertFilter.severity) return false;
    if (s.alertFilter.status && (row.status || "open") !== s.alertFilter.status) return false;
    if (s.alertFilter.vendor && row.vendor_id !== s.alertFilter.vendor) return false;
    return true;
  });
  const vendors = s.docs.vendors.map((vendor) => `<option value="${esc(vendor.id)}"${s.alertFilter.vendor === vendor.id ? " selected" : ""}>${esc(vendor.legal_name)}</option>`).join("");
  return `${pretendMoney(s)}<div class="filters">
    <label>Severity<select id="alert-sev" data-action="alert-filter" data-live="1">${severities.map((item) => `<option value="${item}"${s.alertFilter.severity === item ? " selected" : ""}>${item ? esc(alertWord("severity", item)) : "Any"}</option>`).join("")}</select></label>
    <label>Status<select id="alert-status" data-action="alert-filter" data-live="1">
      ${["", "open", "snoozed", "dismissed", "checked"].map((item) => `<option value="${item}"${s.alertFilter.status === item ? " selected" : ""}>${item ? esc(alertWord("status", item)) : "Any"}</option>`).join("")}
    </select></label>
    <label>Vendor<select id="alert-vendor" data-action="alert-filter" data-live="1"><option value="">Any</option>${vendors}</select></label>
  </div>
  <div class="table-card stack">${list.map((row) => alertCard(s, row)).join("") || "<p>No alerts in this filter.</p>"}</div>`;
}

function alertCard(s, row) {
  const owner = s.me.effective_role === "owner";
  const critical = row.severity === "critical";
  const snooze = !ownerMustCheck(row) || owner
    ? `<button type="button" class="btn ghost" data-action="alert-snooze" data-id="${esc(row.id)}" data-kind="${esc(row.kind)}" data-for="day">Snooze 1 day</button>
      <button type="button" class="btn ghost" data-action="alert-snooze" data-id="${esc(row.id)}" data-kind="${esc(row.kind)}" data-for="week">Snooze 1 week</button>`
    : "";
  return `<article class="panel ${esc(row.severity || "")}" data-alert-id="${esc(row.id)}">
    <p><img class="betty-face" src="${asset("/brand/betty-face.png")}" alt="" width="42"> <b>${esc(alertWord("severity", row.severity || ""))}</b> ${esc(row.message || "")}</p>
    <p class="fine">${esc(alertWord("status", row.status || "open"))}${row.snooze_until ? ` · until ${esc(row.snooze_until)}` : ""}</p>
    <div class="row">
      ${critical ? "" : `<button type="button" class="btn ghost" data-action="alert-dismiss" data-id="${esc(row.id)}" data-kind="${esc(row.kind)}">Dismiss</button>`}
      ${snooze}
      ${owner && ownerMustCheck(row) ? `<button type="button" class="btn" data-action="alert-checked" data-id="${esc(row.id)}" data-kind="${esc(row.kind)}">I checked this</button>` : ""}
    </div>
  </article>`;
}

export const PRETEND_MONEY = "Pretend money. No real payment is made.";

export function pretendMoney(s) {
  if (!s || !s.config || s.config.mode !== "demo") return "";
  return `<p class="pretend-money" data-pretend-money>${esc(PRETEND_MONEY)}</p>`;
}

export function stampSwitchNote(s) {
  if (!s || !s.config || s.config.mode !== "demo") return "";
  return `<p class="fine" data-practice-stamp>${esc(PRACTICE_STAMP_LINE)}</p>`;
}

export function practiceStampHtml(row) {
  if (!row || row.tx_hash || !row.practice_stamp) return "";
  return `<p class="practice-stamp">${esc(PRACTICE_STAMP_LINE)}</p>`;
}

export const MISSING_STAMP_LINE = "This receipt has no stamp. It was saved without one.";
export const STAMP_SAME = "The saved receipt is the same as when it was stamped.";
export const STAMP_CHANGED = "The saved receipt was changed after it was stamped.";

export function practiceCheck(stored, again) {
  const left = String(stored || "").trim().toLowerCase();
  const right = String(again || "").trim().toLowerCase();
  if (left && left === right) return { ok: true, text: STAMP_SAME };
  return { ok: false, text: STAMP_CHANGED };
}

export function receiptCheckName(receipt) {
  if (!receipt) return "This receipt";
  const vendor = String(receipt.vendor || "").trim();
  const hasAmount = receipt.amount_cents !== undefined && receipt.amount_cents !== null && receipt.amount_cents !== "";
  const amount = hasAmount ? formatCents(receipt.amount_cents) : "";
  const date = formatLong(receipt.date || "");
  const parts = [vendor, amount, date].filter(Boolean);
  return parts.join(", ") || "This receipt";
}

export function receiptStampWords(row, fingerprint) {
  const item = row || {};
  const practice = String(item.practice_stamp || fingerprint || "").trim();
  if (String(item.tx_hash || "").trim()) return { stamped: true, practice: false, text: "" };
  if (practice) return { stamped: true, practice: true, text: PRACTICE_STAMP_LINE };
  if (String(item.anchor_hash || "").trim()) return { stamped: false, practice: false, text: "No receipt stamp yet" };
  return { stamped: false, practice: false, text: MISSING_STAMP_LINE };
}

export function verifyChoiceHtml(s) {
  const rows = ((s && s.docs && s.docs.receipts) || []).filter((row) => row && row.bill_id);
  const wanted = String((s && s.pageId) || "");
  if (wanted && rows.some((row) => row.bill_id === wanted)) return "";
  const missing = wanted ? `<p data-verify-missing>That receipt is not on this desk.</p>` : "";
  if (!rows.length) {
    return `<div class="table-card stack"><h2>Receipt check</h2>${missing}<p data-verify-empty>There is no saved receipt to check.</p><p><a href="#/history">History</a></p></div>`;
  }
  const items = rows.map((row) => {
    const words = receiptStampWords(row, practiceFingerprint(s, row.bill_id));
    const mark = words.stamped
      ? `<span data-stamp-yes>Has a stamp.</span>`
      : `<span data-stamp-no>${esc(words.text)}</span>`;
    return `<li><a href="#/verify/${esc(row.bill_id)}">${esc(receiptCheckName(row))}</a> ${mark}</li>`;
  }).join("");
  return `<div class="table-card stack"><h2>Receipt check</h2>${missing}<p data-verify-do>Press a receipt to open its check.</p><ul data-verify-list>${items}</ul></div>`;
}

export function stampChoiceText(on) {
  return on ? "The stamp is now on." : "The stamp is off.";
}

export function stampCountText(count) {
  const n = Number(count) || 0;
  return n === 1 ? "Stamped 1 receipt." : `Stamped ${n} receipts.`;
}

export function stampGapText(rows, demo) {
  const list = Array.isArray(rows) ? rows : [];
  if (!list.length) return "No receipt from today.";
  const stamped = (row) => !!(row && (row.tx_hash || (demo && row.practice_stamp)));
  if (list.every(stamped)) return "All of today's receipts already have one.";
  return "Nothing to stamp. A receipt from today was saved without one.";
}

export function stampAnswerHtml(note) {
  if (!note || !note.text) return "";
  const links = (note.links || []).map((link) => ` <a href="${esc(link.href)}">${esc(link.label)}</a>`).join("");
  return `<p role="status" data-stamp-answer>${esc(note.text)}${links}</p>`;
}

function receiptsAnchorForm(s) {
  const demo = !!(s && s.config && s.config.mode === "demo");
  const extra = demo ? DEMO_STAMP_LINE : STAMP_FEE_LINE;
  return `<form id="sec-anchor" class="stack"><h2>${esc(RECEIPT_STAMP)}</h2>
      <p data-stamp-what>${esc("A stamp lets you check later that a saved receipt was not changed. It does not prove that the bank moved the money.")}</p>
      <p class="fine" data-stamp-which>${esc(extra)}</p>
      <label class="check"><input type="checkbox" name="on"${s.me.anchor_on ? " checked" : ""}>Stamp each new receipt.</label>
      <button type="submit" class="btn" data-action="save-anchor">Save this choice</button>
      <button type="button" class="btn ghost" data-action="anchor-today">Stamp today's receipts now</button>
      ${stampAnswerHtml(s && s.stampNote)}
    </form>`;
}

function receiptForBill(s, billId) {
  return (s.docs.receipts || []).find((row) => row.bill_id === billId) || null;
}

export function anchorMark(s, billId, txHash) {
  const hash = String(txHash || "").trim();
  if (!hash) return null;
  const rows = (s && s.anchors) || [];
  const match = rows.find((row) => String(row.bill_id || "") === String(billId || "") && String(row.tx_hash || "").toLowerCase() === hash.toLowerCase());
  const checked = !!(match && (match.checked === true || Number(match.checked) === 1));
  return { hash, checked, label: checked ? "Verified on Lightchain" : "Not checked yet" };
}

function anchorLink(s, billId, txHash) {
  const mark = anchorMark(s, billId, txHash);
  if (!mark) return "";
  const arrow = mark.checked ? " ↗" : "";
  return outsideLink(txUrl(mark.hash), `${mark.label}${arrow}`);
}

function practiceFingerprint(s, billId) {
  const listed = ((s && s.practiceStamps) || []).find((item) => String(item.bill_id || "") === String(billId || ""));
  return listed && listed.fingerprint ? listed.fingerprint : "";
}

function lightchainStamp(s, billId) {
  const row = receiptForBill(s, billId);
  if (row && row.tx_hash) return `<p class="anchor-line">${anchorLink(s, billId, row.tx_hash)}</p>`;
  const practice = practiceStampHtml(row) || practiceStampHtml({ bill_id: billId, practice_stamp: practiceFingerprint(s, billId), tx_hash: "" });
  return practice;
}

function anchorStatus(s, row) {
  const note = row.note ? `<p class="fine">${esc(row.note)}</p>` : "";
  const words = receiptStampWords(row, practiceFingerprint(s, row.bill_id));
  if (words.stamped && !words.practice) {
    return `<p>${anchorLink(s, row.bill_id, row.tx_hash)} <a href="#/verify/${esc(row.bill_id)}">Check this receipt</a></p>${note}`;
  }
  if (words.practice) {
    return `<p class="practice-stamp">${esc(words.text)}</p><p><a href="#/verify/${esc(row.bill_id)}">Check this receipt</a></p>${note}`;
  }
  if (row.anchor_hash) {
    return `<p>${esc(words.text)}</p><button type="button" class="btn under" data-action="anchor-now" data-id="${esc(row.id)}">${esc(RECEIPT_STAMP)}</button>${note}`;
  }
  return `<p data-no-stamp>${esc(words.text)}</p>${note}`;
}

function verifyPage(s) {
  const choice = verifyChoiceHtml(s);
  if (choice) return choice;
  const result = s.verifyResult;
  const receipt = ((s.docs && s.docs.receipts) || []).find((row) => row.bill_id === s.pageId);
  const words = receiptStampWords(receipt, practiceFingerprint(s, s.pageId));
  const mark = !result ? "…" : (result.ok ? "✓" : "✗");
  const text = result ? result.text : "Checking the saved receipt.";
  const intro = words.practice
    ? esc(words.text)
    : words.stamped
      ? "This check reads the stamp on Lightchain and compares it with this receipt. It does not prove the bank moved the money."
      : esc(words.text);
  const back = receipt && receipt.id
    ? `<p><a href="#/receipt/${esc(receipt.id)}">Back to this receipt</a></p>`
    : "";
  return `<div class="table-card stack">
    <h2>Receipt check</h2>
    <p>${intro}</p>
    <p data-verify-name>${esc(receiptCheckName(receipt))}</p>
    <p class="verify-mark">${mark} ${esc(text)}</p>
    ${back}
  </div>`;
}

function categoryOptions(s) {
  return activeCategories(s.docs && s.docs.customize).map((row) => `<option value="${esc(row.name)}"></option>`).join("");
}

function recordFields(s, kind) {
  const rows = (s.docs && s.docs.customize && s.docs.customize.fields) || [];
  return rows.filter((row) => (row.record || "bill") === kind).slice(0, 15);
}

function customInputs(s, record, kind) {
  const values = (record && record.custom) || {};
  return recordFields(s, kind).map((field) => {
    const value = values[field.id] ?? "";
    const req = field.required ? " required" : "";
    if (field.type === "yesno") {
      const on = value === true || value === "Yes" || value === "on";
      return `<label class="check"><input type="checkbox" name="c_${esc(field.id)}"${on ? " checked" : ""}>${esc(field.name)}</label>`;
    }
    if (field.type === "pick") {
      const options = String(field.options || "").split(",").map((item) => item.trim()).filter(Boolean);
      return `<label>${esc(field.name)}<select name="c_${esc(field.id)}"${req}><option value=""></option>${options.map((opt) => `<option${String(value) === opt ? " selected" : ""}>${esc(opt)}</option>`).join("")}</select></label>`;
    }
    return `<label>${esc(field.name)}<input name="c_${esc(field.id)}" value="${esc(value)}"${req}></label>`;
  }).join("");
}

function customLines(s, record, kind) {
  const values = (record && record.custom) || {};
  return recordFields(s, kind).map((field) => {
    const value = values[field.id];
    if (value === undefined || value === null || value === "") return "";
    return `<p>${esc(field.name)}: ${esc(value)}</p>`;
  }).join("");
}

function vendorTypeNames(s, current) {
  const base = ["supplier", "utility", "service", "landlord", "other"];
  const extra = ((s.docs && s.docs.customize && s.docs.customize.vendor_types) || []).map((name) => String(name || "").trim()).filter(Boolean);
  const all = [...base];
  for (const name of extra) {
    if (!all.includes(name)) all.push(name);
  }
  if (current && !all.includes(current)) all.push(current);
  return all;
}

function moneyBlank(cents) {
  if (cents === undefined || cents === null || Number(cents) < 0) return "";
  return (Number(cents) / 100).toFixed(2);
}

function customizeDraftOf(s) {
  return s.customizeDraft || { categories: [], fields: [], template: "basic" };
}

function billsSetupForm(s) {
  const draft = customizeDraftOf(s);
  const categories = (draft.categories || []).map((row, index) => `<div class="customize-row">
      <label>Category<input data-cat-name="${esc(row.id)}" value="${esc(row.name || "")}"></label>
      <label class="check"><input type="checkbox" data-cat-tax="${esc(row.id)}"${row.tax ? " checked" : ""}>Tax</label>
      <label class="check"><input type="checkbox" data-cat-arch="${esc(row.id)}"${row.archived ? " checked" : ""}>Archive</label>
      <div class="row">
        <button type="button" class="btn ghost" data-action="cat-up" data-id="${esc(row.id)}"${index === 0 ? " disabled" : ""}>Up</button>
        <button type="button" class="btn ghost" data-action="cat-down" data-id="${esc(row.id)}"${index === draft.categories.length - 1 ? " disabled" : ""}>Down</button>
      </div>
    </div>`).join("");
  const types = ["text", "number", "money", "date", "yesno", "pick"];
  const fields = (draft.fields || []).map((row) => `<div class="customize-row">
      <label>Field<input data-field-name="${esc(row.id)}" value="${esc(row.name || "")}"></label>
      <label>On<select data-field-record="${esc(row.id)}">
        <option value="bill"${row.record !== "vendor" ? " selected" : ""}>Bills</option>
        <option value="vendor"${row.record === "vendor" ? " selected" : ""}>Vendors</option>
      </select></label>
      <label>Type<select data-field-type="${esc(row.id)}">${types.map((type) => `<option value="${type}"${row.type === type ? " selected" : ""}>${type}</option>`).join("")}</select></label>
      <label>Pick list, comma separated<input data-field-opt="${esc(row.id)}" value="${esc(row.options || "")}"></label>
      <label class="check"><input type="checkbox" data-field-req="${esc(row.id)}"${row.required ? " checked" : ""}>Required</label>
      <label class="check"><input type="checkbox" data-field-show="${esc(row.id)}"${row.show !== false ? " checked" : ""}>Show in the table</label>
    </div>`).join("");
  const templateOptions = (s.templates || []).map((tpl) => `<option value="${esc(tpl.id)}"${draft.template === tpl.id ? " selected" : ""}>${esc(tpl.name || tpl.id)}</option>`).join("");
  const lead = s.me && Number.isFinite(Number(s.me.pay_lead_days)) ? Number(s.me.pay_lead_days) : 3;
  const payByForm = `<form id="sec-payby" class="stack"><h2>Pay by</h2>
    <p class="fine">Pay bills this many days before the due date. A weekend moves to the Friday before.</p>
    <p class="fine" id="file-cost">One new file costs ${esc(fileFee(s))}.</p>
    <label>Days before the due date<input name="pay_lead_days" type="number" min="0" max="10" value="${esc(String(lead))}"></label>
    <button type="submit" class="btn" data-action="save-pay-by">Save pay-by days</button>
  </form>`;
  return `${payByForm}<form class="stack span-all" data-customize-form="1">
    <section id="sec-categories"><h2>Bill categories</h2>
      <p class="fine">Archived categories stay on old bills. The tax flag is stored for a later tax summary.</p>
      ${categories || `<p class="fine">No categories yet.</p>`}
      <div class="row">
        <label>New category<input name="new-category"></label>
        <button type="button" class="btn" data-action="add-category">Add category</button>
      </div>
    </section>
    <section id="sec-fields"><h2>Custom fields</h2>
      <p class="fine">Up to 15 on bills and 15 on vendors. Values stay inside the encrypted record.</p>
      ${fields}
      <div class="row">
        <label>New field<input name="new-field"></label>
        <label>On<select name="new-record"><option value="bill">Bills</option><option value="vendor">Vendors</option></select></label>
        <button type="button" class="btn" data-action="add-field">Add field</button>
      </div>
    </section>
    <section id="sec-template"><h2>Template</h2>
      <p class="fine">Applying a template adds categories and fields. It does not delete ones you already have.</p>
      <label>Template<select name="template">${templateOptions}</select></label>
      <button type="button" class="btn ghost" data-action="apply-template">Apply template</button>
      <div class="stack"><h3>Letter templates</h3>
        <p class="fine">Dispute and late-payment drafts. Betty never sends them. You copy the text.</p>
        ${LETTER_TEMPLATES.map((row) => `<button type="button" class="btn ghost" data-action="copy-letter-template" data-id="${esc(row.id)}">${esc(row.title)}</button>`).join(" ")}
      </div>
      <button type="submit" class="btn" data-action="save-bills-setup" data-record-id="customize">Save bills setup</button>
    </section>
  </form>`;
}

function approvalRulesForm(s) {
  const menu = (s.me && s.me.menu) || {};
  const menuBoxes = HIDEABLE.map((id) => `<label class="check"><input type="checkbox" name="menu-${esc(id)}"${menu[id] === false ? "" : " checked"}>Show ${esc(id)}</label>`).join("");
  return `<form class="stack span-all">
    <section id="sec-approval-limits"><h2>Approval limits</h2>
      <p class="fine">Leave a box blank to leave that rule off. These are in addition to the business spending limit. An Approver still needs an approval on the bill.</p>
      <label>Per-Approver limit, dollars<input name="approver_limit" value="${esc(moneyBlank(s.me.approver_limit_cents))}" placeholder="Off"></label>
      <label>Two approvals above, dollars<input name="two_approval" value="${esc(moneyBlank(s.me.two_approval_cents))}" placeholder="Off"></label>
    </section>
    <section id="sec-menu"><h2>Menu for Approvers</h2>
      <p class="fine">Hiding a page only hides the link. The Owner still sees every page. The server still checks the role.</p>
      ${menuBoxes}
      <button type="submit" class="btn" data-action="save-approval-rules">Save approval rules</button>
    </section>
  </form>`;
}

function customizePage(s) {
  if (!s.me || (s.me.effective_role || s.me.role) !== "owner") {
    return `<div class="table-card"><p>Owner only</p></div>`;
  }
  return `<div class="table-card stack">
    <p>Categories, fields, and the template are in Settings, on Bills setup. Approval limits and the menu for Approvers are on Approvals.</p>
    <p><a class="btn" href="#/settings/bills">Bills setup</a> <a class="btn ghost" href="#/settings/approvals">Approvals</a></p>
  </div>`;
}

function canWriteContacts(s) {
  const role = s.me && (s.me.effective_role || s.me.role);
  if (role === "owner") return true;
  return role === "approver" && !!(s.me && s.me.approver_contacts);
}

function contactsPage(s) {
  const tab = s.contactTab || "all";
  const tabs = [
    ["all", "All"],
    ["employees", "Employees"],
    ["vendors", "Vendors"],
    ["websites", "Websites"],
    ["other", "Other"],
  ];
  const tabBar = tabs.map(([id, label]) => {
    const on = tab === id ? " on" : "";
    const selected = tab === id ? "true" : "false";
    return `<button type="button" class="btn ghost${on}" role="tab" aria-selected="${selected}" data-action="contact-tab" data-id="${id}">${label}</button>`;
  }).join("");
  const rows = directoryRows({
    contacts: (s.docs && s.docs.contacts) || [],
    sites: (s.docs && s.docs.sites) || [],
    vendors: (s.docs && s.docs.vendors) || [],
    tab,
    query: s.contactQuery || "",
  });
  const body = rows.map((row) => `<tr>
    <td><a href="${esc(row.href)}">${userText(row.name || "Untitled")}</a></td>
    <td>${userText(row.group)}</td>
    <td>${userText(row.role || "")}</td>
    <td>${userText(row.phone || "")}</td>
    <td>${userText(row.email || "")}</td>
    <td>${userText(row.site || "")}</td>
  </tr>`).join("");
  const selected = contactDetail(s);
  const writer = canWriteContacts(s) ? contactEditor(s, tab) : `<p class="fine">You can view contacts. The Owner adds and edits them.</p>`;
  const imported = s.contactImport && s.contactImport.headers && s.contactImport.headers.length
    ? `${columnSelects(s.contactImport.headers, CONTACT_MAP_FIELDS, s.contactImport.map || {}, "contact-map")}
      <p class="fine">${s.contactImport.rows.length} rows ready.</p>
      <button type="button" class="btn" data-action="contact-import">Import employees</button>`
    : "";
  const tools = canWriteContacts(s) && (tab === "all" || tab === "employees")
    ? `${madeUpLine(s)}<label>CSV or Excel<input type="file" accept=".csv,.xlsx,text/csv" data-action="contact-file"></label>${imported}`
    : "";
  return `${madeUpLine(s)}<div class="contacts-layout">
    <div class="table-card stack">
      <div class="contact-tabs" role="tablist">${tabBar}</div>
      <label>Search<input id="contact-search" data-action="contact-search" data-live="1" value="${esc(s.contactQuery || "")}" placeholder="Name, company, role, site, notes"></label>
      <p class="fine">Names and phones stay encrypted on this company. Betty does not email or call.</p>
      ${s.config && s.config.mode === "demo" ? `<p class="fine">Sample directory. Don't enter real people, phones, or bank details.</p>` : ""}
      <div class="row">
        <button type="button" class="btn ghost" data-action="contact-export-csv">Export CSV</button>
        <button type="button" class="btn ghost" data-action="contact-export-xlsx">Export Excel</button>
      </div>
      <table class="cards"><thead><tr><th>Name</th><th>Group</th><th>Role</th><th>Phone</th><th>Email</th><th>Site</th></tr></thead><tbody>${body || `<tr><td colspan="6">Nothing in this tab yet.</td></tr>`}</tbody></table>
      ${tools}
    </div>
    <div class="table-card stack">${selected}${writer}</div>
  </div>`;
}

function contactDetail(s) {
  const id = s.pageId || "";
  if (!id) return `<p class="fine">Pick a row to see it.</p>`;
  const person = ((s.docs && s.docs.contacts) || []).find((row) => row.id === id);
  const site = ((s.docs && s.docs.sites) || []).find((row) => row.id === id);
  const owner = s.me && s.me.effective_role === "owner";
  if (person) {
    const title = person.group === "other" ? (person.title || "") : (person.name || "");
    const extra = person.group === "other"
      ? `<p>${esc(person.details || "")}</p><p class="fine">${esc(person.tags || "")}</p>`
      : `<p>${esc(person.role || "")}</p><p>${person.phone ? hurryPhone(person.phone) : ""}</p><p>${person.phone2 ? hurryPhone(person.phone2) : ""}</p><p>${esc(person.hours || "")}</p><p>${esc(person.fixes || "")}</p><p>${esc(person.email || "")}</p><p>${esc(person.notes || "")}</p>`;
    const pin = owner ? `<button type="button" class="btn ghost" data-action="hurry-pin-contact" data-id="${esc(person.id)}">Show on In a hurry</button>` : "";
    const remove = owner ? `<button type="button" class="btn ghost" data-action="contact-delete" data-id="${esc(person.id)}">Delete</button>` : "";
    return `<h2>${userText(title)}</h2>${extra}${pin}${remove}`;
  }
  if (site) {
    const saved = site.login_id ? `<p><a href="#/logins">Login saved</a></p>` : "";
    const remove = owner ? `<button type="button" class="btn ghost" data-action="contact-delete" data-id="${esc(site.id)}" data-kind="site">Delete</button>` : "";
    const href = /^https?:\/\//i.test(String(site.url || "")) ? site.url : "";
    const link = href ? `<a href="${esc(href)}">${esc(href)}</a>` : esc(site.url || "");
    return `<h2>${esc(site.name || "")}</h2><p>${link}</p><p>${esc(site.purpose || "")}</p>${saved}${remove}`;
  }
  return `<p class="fine">Pick a row to see it.</p>`;
}

function contactEditor(s, tab) {
  const id = s.pageId || "";
  const person = ((s.docs && s.docs.contacts) || []).find((row) => row.id === id);
  const site = ((s.docs && s.docs.sites) || []).find((row) => row.id === id);
  if (tab === "vendors" && !person && !site) {
    return `<p class="fine">Vendor contacts live on the vendor record. This tab does not copy them.</p><p><a class="btn" href="#/vendors">Open vendors</a></p>`;
  }
  if (site || tab === "websites") {
    const row = site || {};
    const logins = ((s.docs && s.docs.logins) || []).map((login) => {
      const on = row.login_id === login.id ? " selected" : "";
      return `<option value="${esc(login.id)}"${on}>${esc(login.label || "Login")}</option>`;
    }).join("");
    return `<form class="stack">${madeUpLine(s)}<h2>${row.id ? "Edit website" : "Add website"}</h2>
      <label>Name<input name="name" value="${esc(row.name || "")}" required></label>
      <label>URL<input name="url" value="${esc(row.url || "")}" placeholder="https://"></label>
      <label>What it's for<input name="purpose" value="${esc(row.purpose || "")}"></label>
      <label>Saved login<select name="login_id"><option value="">None</option>${logins}</select></label>
      <p class="fine">The list shows Login saved. It never shows the username or password.</p>
      <button type="submit" class="btn" data-action="save-contact" data-group="site" data-new-prefix="site" data-id="${esc(row.id || "")}" data-record-id="${esc(row.id || "")}">Save website</button>
    </form>`;
  }
  if ((person && person.group === "other") || tab === "other") {
    const row = person && person.group === "other" ? person : {};
    return `<form class="stack">${madeUpLine(s)}<h2>${row.id ? "Edit note" : "Add other"}</h2>
      <label>Title<input name="title" value="${esc(row.title || "")}" required></label>
      <label>Details<textarea name="details">${esc(row.details || "")}</textarea></label>
      <label>Tags<input name="tags" value="${esc(row.tags || "")}"></label>
      <button type="submit" class="btn" data-action="save-contact" data-group="other" data-new-prefix="other" data-id="${esc(row.id || "")}" data-record-id="${esc(row.id || "")}">Save</button>
    </form>`;
  }
  const row = person && person.group !== "other" ? person : {};
  const wallets = (s.team || []).map((member) => {
    const on = row.member_wallet === member.wallet ? " selected" : "";
    return `<option value="${esc(member.wallet || "")}"${on}>${esc(shortWallet(member.wallet || ""))}</option>`;
  }).join("");
  return `<form class="stack">${madeUpLine(s)}<h2>${row.id ? "Edit employee" : "Add employee"}</h2>
    <label>Name<input name="name" value="${esc(row.name || "")}" required></label>
    <label>Role<input name="role" value="${esc(row.role || "")}"></label>
    <label>Phone<input name="phone" value="${esc(row.phone || "")}"></label>
    <label>Second phone<input name="phone2" value="${esc(row.phone2 || "")}"></label>
    <label>Hours<input name="hours" value="${esc(row.hours || "")}"></label>
    <label>What they fix<input name="fixes" value="${esc(row.fixes || "")}"></label>
    <label>Policy number<input name="policy_no" value="${esc(row.policy_no || "")}"></label>
    <label>Claims phone<input name="claims_phone" value="${esc(row.claims_phone || "")}"></label>
    <label>End date<input name="end" type="date" value="${esc(row.end || "")}"></label>
    <label>Email<input name="email" value="${esc(row.email || "")}"></label>
    <label>Notes<textarea name="notes">${esc(row.notes || "")}</textarea></label>
    <p class="fine">No SSN, pay, or bank fields. Those words in notes are refused.</p>
    <label>Team wallet, optional<select name="member_wallet"><option value="">None</option>${wallets}</select></label>
    <button type="submit" class="btn" data-action="save-contact" data-group="employee" data-new-prefix="contact" data-id="${esc(row.id || "")}" data-record-id="${esc(row.id || "")}">Save employee</button>
  </form>`;
}

function messagesPage(s) {
  const muted = new Set(s.me.message_mute || []);
  const rows = (s.messages || []).filter((row) => !(row.channel === "betty" && muted.has(row.event_type)) && !row.deleted);
  const thread = s.messageThread || "team";
  const people = (s.team || []).filter((person) => person.id && person.id !== (s.me && s.me.member_id) && person.status !== "Removed");
  const tabs = [["team", "Team"], ["betty", "Betty updates"], ...people.map((person) => [person.id, shortWallet(person.wallet || "")])];
  const tabBar = tabs.map(([id, label]) => `<button type="button" class="btn ghost${thread === id ? " on" : ""}" role="tab" aria-selected="${thread === id ? "true" : "false"}" data-action="message-thread" data-id="${esc(id)}">${esc(label)}</button>`).join("");
  const threadName = (tabs.find(([id]) => id === thread) || ["", "Messages"])[1];
  const shown = rows.filter((row) => {
    if (thread === "team") return row.channel === "team";
    if (thread === "betty") return row.channel === "betty";
    return row.channel === "direct" && (row.sender_id === thread || row.recipient_id === thread);
  });
  const lines = shown.map((row) => {
    const edited = row.edited_at ? ` <span class="fine">edited</span>` : "";
    const mine = row.sender_id && s.me && row.sender_id === s.me.member_id;
    const owner = s.me && s.me.effective_role === "owner";
    const remove = row.channel !== "betty" && (mine || (owner && row.channel === "team"))
      ? `<button type="button" class="btn ghost under" data-action="message-delete" data-id="${esc(row.id)}">Delete</button>` : "";
    let text = row.text || "";
    if (row.channel === "betty") {
      text = bettyLine(row, (s.docs && s.docs.bills) || [], (s.docs && s.docs.vendors) || []);
      const open = row.event_bill ? ` <a href="#/bill/${esc(row.event_bill)}">Open</a>` : "";
      return `<li><p>${esc(text)}${open}</p></li>`;
    }
    return `<li><p>${linkify(esc(text))}${edited}</p>${remove}</li>`;
  }).join("");
  const compose = thread === "betty" ? `<p class="fine">Betty posts updates. A message cannot pay a bill.</p>` : `<form class="stack">
      ${madeUpLine(s)}
      <label>Message<textarea name="text" maxlength="2000" required></textarea></label>
      <p class="fine">Text only. "Pay this" in a message does nothing.</p>
      <button type="submit" class="btn" data-action="message-send">Send</button>
    </form>`;
  return `<div class="contacts-layout">
    <div class="table-card stack"><h2>${esc(threadName)}</h2><ul>${lines || "<li>No messages yet.</li>"}</ul>${compose}</div>
    <div class="table-card stack"><div class="contact-tabs" role="tablist">${tabBar}</div></div>
  </div>`;
}

function linkify(escaped) {
  return escaped.replace(/https?:\/\/[^\s<]+/g, (url) => `<a href="${url}" ${OUTSIDE_ATTRS}>${url}</a>`);
}

function policiesPage(s) {
  const query = String(s.policyQuery || "").trim().toLowerCase();
  const rows = ((s.docs && s.docs.policies) || []).filter((policy) => {
    if (!query) return true;
    return `${policy.title || ""} ${(policy.tags || []).join(" ")} ${policy.body || ""}`.toLowerCase().includes(query);
  });
  const list = rows.map((policy) => `<li><a href="#/policies/${esc(policy.id)}">${userText(policy.title || "Policy")}</a> <span class="fine">${userText((policy.tags || []).join(", "))}</span></li>`).join("");
  const current = ((s.docs && s.docs.policies) || []).find((policy) => policy.id === s.pageId);
  const owner = s.me && s.me.effective_role === "owner";
  const offer = owner && !((s.docs && s.docs.policies) || []).length
    ? `<div class="stack"><h2>Starter templates</h2><p class="fine">Edit me. This is not legal advice.</p>${POLICY_TEMPLATES.map((row) => `<button type="button" class="btn ghost" data-action="policy-template" data-id="${esc(row.id)}">${esc(row.title)}</button>`).join(" ")}</div>`
    : "";
  const more = owner
    ? `<p>${POLICY_TEMPLATES.map((row) => `<button type="button" class="btn ghost" data-action="policy-template" data-id="${esc(row.id)}">${esc(row.title)}</button>`).join(" ")}</p>`
    : "";
  return `<div class="contacts-layout${current && current.file_id ? " with-paper" : ""}">
    <div class="table-card stack">
      <label>Search<input id="policy-search" data-action="policy-search" data-live="1" value="${esc(s.policyQuery || "")}" placeholder="Title, tag, or words"></label>
      <p class="fine">Betty uses these as guidance. They don't change the app's limits; set those in Settings.</p>
      ${offer}
      <ul>${list || `<li>No policies yet.</li>`}</ul>
      ${more}
    </div>
    <div class="table-card stack">${current ? policyReader(s, current, owner) : policyEditor(s, null, owner)}</div>
  </div>`;
}

function policyReader(s, policy, owner) {
  const when = [policy.updated_by, policy.updated_on].filter(Boolean).join(" · ");
  const history = (policy.history || []).slice(0, 5).map((row) => `<li>${esc(row.title || "")} · ${esc(row.updated_on || "")}</li>`).join("");
  const file = policyFileView(s, policy.file_id);
  const editor = owner ? policyEditor(s, policy, true) : `<p class="fine">The Owner edits policies.</p>`;
  return `<h2>${esc(policy.title || "")}</h2>
    <p class="fine">${[esc((policy.tags || []).join(", ")), when && `Last updated ${esc(when)}`].filter(Boolean).join(" · ")}</p>
    <div class="policy-body">${renderPolicy(policy.body || "")}</div>
    ${file}
    ${history ? `<h3>Earlier versions</h3><ul>${history}</ul>` : ""}
    ${editor}`;
}

function policyFileView(s, fileId) {
  if (!fileId) return "";
  const file = ((s.docs && s.docs.files) || []).find((row) => row.id === fileId);
  if (!file || !file.data) return `<p class="fine">A document is saved with this section.</p>`;
  if (String(file.data).startsWith("data:")) {
    return `<div class="paper-view" data-paper="${esc(file.id)}"></div><p><a class="btn ghost" download="${esc(file.name || "document")}" href="${esc(file.data)}">Download ${esc(file.name || "document")}</a></p><p class="fine">Paste the key parts into the section.</p>`;
  }
  return "";
}

function policyEditor(s, policy, owner) {
  if (!owner) return "";
  const row = policy || {};
  const tags = new Set(row.tags || []);
  const body = s.policyPaste != null ? s.policyPaste : (row.body || "");
  const boxes = POLICY_TAGS.map((tag) => `<label class="check"><input type="checkbox" name="tags" value="${esc(tag)}"${tags.has(tag) ? " checked" : ""}>${esc(tag)}</label>`).join("");
  return `<form class="stack"><h2>${row.id ? "Edit section" : "New section"}</h2>
    <label>Title<input name="title" value="${esc(row.title || "")}" required></label>
    <div>${boxes}</div>
    <label>Section<textarea name="body">${esc(body)}</textarea></label>
    ${madeUpLine(s)}<label>PDF, DOCX, or TXT, up to ${POLICY_FILE_MAX / (1024 * 1024)} MB<input type="file" name="policy_file" accept=".pdf,.docx,.txt,text/plain,application/pdf" data-action="policy-file"></label>
    ${s.policyFileNote ? `<p class="fine">${esc(s.policyFileNote)}</p>` : ""}
    <button type="submit" class="btn" data-action="save-policy" data-new-prefix="policy" data-id="${esc(row.id || "")}" data-record-id="${esc(row.id || "")}">Save section</button>
    ${row.id ? `<button type="button" class="btn ghost" data-action="policy-delete" data-id="${esc(row.id)}">Delete</button>` : ""}
  </form>`;
}

function notesPage(s) {
  if (!s.me || (s.me.effective_role || s.me.role) !== "owner") {
    return `<div class="table-card"><p>The Owner keeps notes.</p></div>`;
  }
  const rows = (s.docs.notes || []).map((note) => `<article class="panel"><h2>${esc(note.title || "")}</h2><p>${esc(note.body || "")}</p></article>`).join("");
  return `<div class="table-card stack">
    ${rows || `<p class="fine">No notes yet.</p>`}
    <form class="stack">
      ${madeUpLine(s)}
      <label>Title<input name="title" required></label>
      ${s.fieldNote && s.fieldNote.field === "title" ? `<p class="error" data-field="title">${esc(s.fieldNote.message)}</p>` : ""}
      <label>Note<textarea name="body"></textarea></label>
      <button type="submit" class="btn" data-action="save-note" data-new-prefix="note">Save note</button>
    </form>
  </div>`;
}

function reviewFee(s) {
  const model = shownModel(s, "review");
  const fee = shownFee(s, model);
  if (model && fee !== "") return `${model} · ${fee} LCAI`;
  if (fee !== "") return `${fee} LCAI`;
  return "The price is on the model list.";
}

function formVendorDetails(s) {
  const id = (s.formDraft && s.formDraft.vendor) || "";
  const vendor = (s.docs.vendors || []).find((row) => row.id === id);
  if (!vendor) return "";
  const name = vendor.legal_name || vendor.name || "Vendor";
  return `<div id="form-vendor-details" class="form-vendor">
    <p>${userText(name)}</p>
    <p>Pay site ${userText(vendor.pay_site || "None saved")}</p>
    <p>${userText(vendor.phone || "No phone")} · ${userText(vendor.email || "No email")}</p>
  </div>`;
}

function formsPage(s) {
  const draft = s.formDraft || {};
  const picked = draft.vendor || "";
  const vendors = (s.docs.vendors || []).map((vendor) => `<option value="${esc(vendor.id)}"${vendor.id === picked ? " selected" : ""}>${esc(vendor.legal_name || vendor.name || "Vendor")}</option>`).join("");
  const run = s.formRun;
  let panel = `<form class="stack">
      <label>Form address<input name="url" placeholder="https://" value="${esc(draft.url || "")}"></label>
      <label>Vendor<select name="vendor" data-action="form-vendor"><option value="">None</option>${vendors}</select></label>
      ${formVendorDetails(s)}
      <label>What this form is for<input name="purpose" maxlength="200" value="${esc(draft.purpose || "")}"></label>
      <button type="submit" class="btn" data-action="fill-form">Fill a form</button>
    </form>`;
  if (s.config && s.config.sample_biller_url) {
    panel += `<p class="fine"><button type="button" class="btn ghost" data-action="use-sample-form">Use the sample supplier form</button></p>`;
  }
  if (run && run.status === "needs_you") {
    const needs = (run.needs || []).map((row) => {
      const site = run.host ? `${esc(run.host)} asks for this. ` : "";
      const kind = esc(row.kind || "words");
      const list = Array.isArray(row.choices) && row.choices.length ? `: ${row.choices.map((item) => esc(String(item))).join(", ")}` : "";
      return `<label>${esc(row.label)}<span class="fine">${site}This field takes ${kind}${list}. Save answers goes on with the form.</span><input data-need="${esc(row.ref)}" name="need"></label>`;
    }).join("");
    panel += `<form class="stack"><h2>Betty needs this</h2><p class="fine">Waiting for your answers.</p>${needs}<button type="submit" class="btn" data-action="form-answers">Save answers</button></form>`;
  }
  if (run && run.status === "confirm") {
    const shot = run.screenshot ? `<img alt="Filled form" src="data:image/png;base64,${esc(run.screenshot)}">` : "";
    const rows = (run.fields || []).map((row) => `<tr>
      <td>${esc(row.label)}</td>
      <td><input data-field="${esc(row.ref)}" value="${esc(row.value)}"></td>
      <td>${esc(row.source)}</td>
    </tr>`).join("");
    panel += `<form class="stack"><h2>Review before submit</h2>${shot}
      <table class="cards"><thead><tr><th>Field</th><th>Value</th><th>Source</th></tr></thead><tbody>${rows}</tbody></table>
      <button type="submit" class="btn" data-action="form-submit">Submit</button>
      <button type="button" class="btn ghost" data-action="form-cancel">Cancel</button></form>`;
  }
  if (run && run.message && run.status !== "confirm") panel += `<p>${esc(run.message)}</p>`;
  if (run && (run.status === "running" || run.status === "needs_you" || run.status === "failed" || run.status === "stopped")) {
    panel += `<p><button type="button" class="btn ghost" data-action="form-cancel">Cancel</button></p>`;
  }
  return `<div class="table-card stack"><p class="fine">Betty fills a form from the business profile, the vendor, or what you type here. Nothing is sent until you submit and enter the payment PIN.</p>${panel}${capNoteHtml(s, "form")}</div>`;
}

function canMakeReports(s) {
  const roles = (s.me && s.me.report_roles) || ["owner"];
  return roles.includes(s.me && s.me.effective_role);
}

function seenReports() {
  try {
    const parsed = JSON.parse(sessionStorage.getItem("ab.reportSeen") || "{}");
    return parsed && typeof parsed === "object" ? parsed : {};
  } catch {
    return {};
  }
}

function profileZone(s) {
  return (s.docs.profile && s.docs.profile.timezone) || "UTC";
}

function reportReadyLines(s) {
  const seen = seenReports();
  const now = new Date();
  return (s.docs.reports || []).map((def) => {
    const schedule = scheduleOf(def, s.reportSchedules, profileZone(s));
    if (!schedule || !reportIsDue(schedule, now, seen[def.id] || "")) return "";
    return `<p class="ready-line"><a href="#/reports" data-action="open-report" data-id="${esc(def.id)}">Your ${esc(def.name || "report")} is ready</a></p>`;
  }).join("");
}

function reportRolesForm(s) {
  const roles = (s.me && s.me.report_roles) || ["owner"];
  const on = roles.includes("approver") ? " checked" : "";
  return `<form id="sec-report-roles" class="stack"><h2>Who can make and schedule reports</h2>
    <p class="fine">The Owner can always do this. Each person's schedule pushes only to them.</p>
    <label class="check"><input type="checkbox" name="approver"${on}>Approver</label>
    <button type="submit" class="btn" data-action="save-report-roles">Save who can make reports</button>
  </form>`;
}

function reportWhen(row, zone) {
  if (!row || !row.kind || row.kind === "off") return "Off";
  const day = nextCivil(todayInZone(zone), row.kind, row.weekday, row.month_day);
  const hhmm = String(row.hhmm || "");
  const clock = /^\d{2}:\d{2}$/.test(hhmm) ? hhmm : "";
  const shown = day ? formatListed(day, clock, zone) : "";
  if (row.kind === "weekly") return shown ? `Weekly · ${shown}` : `Weekly ${hhmm}`;
  if (row.kind === "monthly") return shown ? `Monthly · ${shown}` : `Monthly day ${row.month_day} ${hhmm}`;
  return shown ? `Daily · ${shown}` : `Daily ${hhmm}`;
}

function reportScheduleList(s) {
  const rows = s.reportSchedules || [];
  if (!rows.length) return `<div id="sec-schedules" class="stack"><h2>Report schedules</h2><p class="fine">No schedules yet.</p></div>`;
  const body = rows.map((row) => {
    const def = (s.docs.reports || []).find((item) => item.id === row.id);
    const label = (def && def.name) || row.id;
    const when = reportWhen(row, profileZone(s));
    return `<tr><td>${esc(label)}</td><td>${esc(shortWallet(row.wallet))}</td><td>${esc(when)}</td><td><button type="button" class="btn ghost" data-action="report-unschedule" data-id="${esc(row.id)}">Turn off</button></td></tr>`;
  }).join("");
  return `<div id="sec-schedules" class="stack"><h2>Report schedules</h2><p class="fine">Times use ${esc(profileZone(s))}.</p><table class="cards"><thead><tr><th>Report</th><th>Pushes to</th><th>When</th><th></th></tr></thead><tbody>${body}</tbody></table></div>`;
}

function reportCell(key, value) {
  if (key === "amount") return formatCents(value);
  if (value === undefined || value === null) return "";
  return String(value);
}

function savedReportBlock(s) {
  const list = (s.docs.reports || []).map((def) => {
    const mine = (s.reportSchedules || []).some((row) => row.id === def.id);
    const off = mine ? `<button type="button" class="btn ghost" data-action="report-unschedule" data-id="${esc(def.id)}">Turn off</button>` : "";
    return `<p><button type="button" class="btn ghost" data-action="open-report" data-id="${esc(def.id)}">${esc(def.name || def.id)}</button> ${off}</p>`;
  }).join("");
  let open = "";
  if (s.openReport) {
    const def = (s.docs.reports || []).find((row) => row.id === s.openReport);
    if (def) {
      const packed = savedRows(def, { bills: s.docs.bills, vendors: s.docs.vendors, activity: s.activity, runs: s.runs }, s.today);
      const head = packed.columns.map((col) => `<th>${esc(col[1])}</th>`).join("");
      const body = packed.rows.map((row) => `<tr>${packed.columns.map((col) => `<td>${esc(reportCell(col[0], row[col[0]]))}</td>`).join("")}</tr>`).join("");
      const note = s.reportText ? `<p>${esc(s.reportText)}</p>` : "";
      open = `<section><h2>${esc(def.name || "Report")}</h2>${note}<table class="cards"><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>
        <p><button type="button" class="btn ghost" data-action="close-report">Back to the full report</button></p></section>`;
    }
  }
  const types = REPORT_TYPES.map((name) => `<option>${esc(name)}</option>`).join("");
  const vendors = (s.docs.vendors || []).map((row) => `<option value="${esc(row.id)}">${esc(row.dba || row.legal_name || row.id)}</option>`).join("");
  const names = new Set();
  for (const row of ((s.docs.customize && s.docs.customize.categories) || [])) {
    if (!row.archived && row.name) names.add(row.name);
  }
  for (const vendor of s.docs.vendors || []) {
    if (vendor.category) names.add(vendor.category);
  }
  const categories = [...names].sort().map((name) => `<option>${esc(name)}</option>`).join("");
  const days = Array.from({ length: 31 }, (_n, i) => `<option value="${i + 1}">${i + 1}</option>`).join("");
  const week = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    .map((name, i) => `<option value="${i}">${name}</option>`).join("");
  const form = canMakeReports(s) ? `<form class="stack"><h2>Save as my report</h2>
    <label>Name<input name="name" maxlength="80" required></label>
    <label>Type<select name="type" data-action="report-type">${types}</select></label>
    <label>Date range<select name="range">
      <option value="next7">Next 7 days</option>
      <option value="last7">Last 7 days</option>
      <option value="month" selected>This month</option>
      <option value="last_month">Last month</option>
    </select></label>
    <label>Vendors<select name="vendors" multiple>${vendors}</select></label>
    <label>Categories<select name="categories" multiple>${categories}</select></label>
    <label>Columns</label>
    <div id="report-columns">${reportColumnPlan("Summary").map(([key, label]) => `<label class="check"><input type="checkbox" name="column" value="${esc(key)}" checked>${esc(label)}</label>`).join("")}</div>
    <label>Schedule<select name="schedule">
      <option value="off">Off</option>
      <option value="daily">Daily</option>
      <option value="weekly">Weekly</option>
      <option value="monthly">Monthly</option>
    </select></label>
    <label>Time<input name="time" value="08:00" placeholder="08:00"></label>
    <label>Weekday<select name="weekday">${week}</select></label>
    <label>Day of month<select name="day">${days}</select></label>
    <label class="check"><input type="checkbox" name="summary">Add a written summary (off unless the morning summary is on)</label>
    <button type="submit" class="btn" data-action="save-report">Save as my report</button>
  </form>` : "";
  return `${reportReadyLines(s)}<section><h2>Saved reports</h2>${list || `<p class="fine">None saved yet.</p>`}</section>${open}${form}`;
}

function reportsPage(s) {
  const saved = savedReportBlock(s);
  const pack = s.report;
  const filters = s.reportFilters || {};
  const categories = ((s.docs.customize && s.docs.customize.categories) || [])
    .filter((row) => !row.archived)
    .map((row) => `<option value="${esc(row.name)}"${filters.category === row.name ? " selected" : ""}>${esc(row.name)}</option>`)
    .join("");
  const fields = ((s.docs.customize && s.docs.customize.fields) || [])
    .filter((row) => row.record !== "vendor" && row.show !== false)
    .map((row) => `<option value="${esc(row.id)}"${filters.fieldId === row.id ? " selected" : ""}>${esc(row.name)}</option>`)
    .join("");
  if (!pack) return `<div class="table-card stack">${saved}<p>Reports open from the bills on this desk.</p></div>`;
  const monthMax = (pack.spend.by_month || []).reduce((n, row) => Math.max(n, row.cents), 0) || 1;
  const months = (pack.spend.by_month || []).map((row) => `<div class="bar-row"><span>${esc(row.name)}</span><span class="bar-track"><i class="bar-fill bar-${row.step || barStep(row.cents, monthMax)}"></i></span><span>${esc(formatCents(row.cents))}</span></div>`).join("");
  const quarters = (pack.spend.by_quarter || []).map((row) => `<p>${esc(row.name)} · ${esc(formatCents(row.cents))}</p>`).join("");
  const categoriesOut = (pack.spend.by_category || []).map((row) => `<p>${esc(row.name)} · ${esc(formatCents(row.cents))}</p>`).join("");
  const vendors = (pack.spend.by_vendor || []).map((row) => `<p>${userText(row.name)} · ${esc(formatCents(row.cents))}</p>`).join("");
  const ages = pack.payables.ages || {};
  const ageLine = ["current", "1-30", "31-60", "61-90", "90+"].map((key) => `${key} ${formatCents(ages[key] || 0)}`).join(" · ");
  const upcoming = (pack.payables.upcoming || []).map((row) => {
    const invoice = row.invoice ? ` · ${esc(row.invoice)}` : "";
    return `<p>${esc(row.name)}${invoice} · ${esc(formatLong(row.due))} · ${esc(row.money || formatCents(row.cents))}</p>`;
  }).join("");
  const whom = (pack.approvals.by_whom || []).map((row) => `<p>${esc(row.name)} · ${row.count}</p>`).join("");
  const owner = s.me && s.me.effective_role === "owner";
  const take = owner && s.me.report_take
    ? `<button type="button" class="btn" data-action="report-take">Betty's take · ${esc(reviewFee(s))}</button>${capNoteHtml(s, "summary")}`
    : (owner ? `<p class="fine">Betty's take is off. Turn it on under Settings. It uses one review-model job.</p>${capNoteHtml(s, "summary")}` : capNoteHtml(s, "summary"));
  const written = s.reportText ? `<p>${esc(s.reportText)}</p>` : "";
  const jumps = [
    ["report-saved", "Saved"],
    ["report-spend", "Spend"],
    ["report-payables", "Payables"],
    ["report-approvals", "Approvals"],
    ["report-runs", "Runs"],
  ].map(([id, label]) => `<button type="button" class="btn ghost" role="tab" data-action="jump" data-id="${id}">${label}</button>`).join("");
  return `<div class="stack">
    <div class="section-tabs" role="tablist" aria-label="Report sections">${jumps}</div>
    <div class="table-card stack">
    <section id="report-saved">${saved}</section>
    <p class="advice">${esc(pack.advice)}</p>
    <form class="row">
      <label>From<input name="from" value="${esc(filters.from || "")}" data-action="report-filter" data-live="1"></label>
      <label>To<input name="to" value="${esc(filters.to || "")}" data-action="report-filter" data-live="1"></label>
      <label>Category<select name="category" data-action="report-filter" data-live="1"><option value="">Any</option>${categories}</select></label>
      <label>Custom field<select name="fieldId" data-action="report-filter" data-live="1"><option value="">Any</option>${fields}</select></label>
      <label>Field value<input name="fieldValue" value="${esc(filters.fieldValue || "")}" data-action="report-filter" data-live="1"></label>
    </form>
    <section id="report-spend"><h2>Spend</h2>
      <p>This range ${esc(formatCents(pack.spend.total))} · Year before ${esc(formatCents(pack.spend.last_year))}</p>
      <div class="bars">${months}</div>
      ${quarters}${categoriesOut}${vendors}
    </section>
    <section id="report-payables"><h2>Payables</h2><p>${esc(ageLine)}</p>${upcoming}<p>Average days to pay ${pack.payables.avg_days}</p></section>
    <section id="report-approvals"><h2>Approvals and team</h2>
      <p>Requested ${pack.approvals.requested} · Approved ${pack.approvals.approved} · Paid ${pack.approvals.paid}</p>
      ${whom}<p>Average days from approval to paid ${pack.approvals.avg_days}</p>
    </section>
    <section id="report-runs"><h2>Betty's runs</h2>
      <p>Passed ${pack.runs.passed} · Needs review ${pack.runs.needs_review} · Failed ${pack.runs.failed} · Average steps ${pack.runs.avg_steps}</p>
    </section>
    ${take}${written}
    <div class="row no-print">
      <button type="button" class="btn" data-action="export-report">Excel</button>
      <button type="button" class="btn" data-action="export-report-csv">CSV</button>
      <button type="button" class="btn ghost" data-action="print-report">Print</button>
    </div>
    </div>
  </div>`;
}

function missing() {
  return `<div class="table-card"><img class="betty-face empty-betty" src="${asset("/brand/betty-face.png")}" alt=""><h2>That page isn't here</h2><a href="#/dashboard">Back to the dashboard</a></div>`;
}

function lastPaidLine(s) {
  if (s.page !== "dashboard") return "";
  const paid = [...s.docs.bills].filter((bill) => billFacts(bill, s.today, s.activity).state === "paid").sort((a, b) => String(b.paid_date).localeCompare(String(a.paid_date)))[0];
  if (!paid) return "";
  const vendor = vendorById(s, paid.vendor_id);
  return `<p class="fine last-paid"><a href="#/bill/${esc(paid.id)}">Last paid ${userText(vendor.legal_name || "Vendor")} ${esc(billMoney(paid))} ${esc(formatLong(paid.paid_date))} <span class="paid-badge">PAID</span></a></p>`;
}

function vendorBillAlerts(s) {
  if (s.page !== "bill") return "";
  const bill = (s.docs.bills || []).find((row) => row.id === s.pageId);
  if (!bill) return "";
  const rows = openCriticalAlerts(s.alertRows, s.today).filter((row) => row.vendor_id && row.vendor_id === bill.vendor_id);
  return rows.map((row) => alertCard(s, row)).join("");
}

function billTimeline(s) {
  const bill = (s.docs.bills || []).find((row) => row.id === s.pageId);
  if (!bill) return "";
  const runIds = (s.runs || []).filter((row) => row.bill_id === bill.id).map((row) => row.id);
  const rows = (s.activity || []).filter((row) => {
    const target = String(row.target || "");
    if (target === bill.id) return true;
    return runIds.some((id) => target === id || target.startsWith(id + ":"));
  }).slice(-8);
  const items = rows.map((row) => `<li><b>${esc(codeLabel(row.action).plain)}</b> <span class="fine">${esc(formatStamp(row.ts, shownZone(s)))}</span></li>`).join("");
  const status = s.config && s.config.mode === "demo" ? "Pay now uses the sample biller." : "Pay now uses Betty's browser on an approved bill.";
  return `<aside class="rest"><div class="panel"><h2>This bill</h2>${items ? `<ol class="bill-timeline">${items}</ol>` : `<p class="fine">No activity yet.</p>`}<p class="fine">${esc(status)}</p>${pretendMoney(s)}</div>${vendorBillAlerts(s)}</aside>`;
}

function rest(s) {
  if (s.page === "bill") return billTimeline(s);
  return `<aside class="rest">
    <div class="rest-betty"><img class="betty-full" src="${asset("/brand/betty-full.png")}" alt=""><div><b>Betty is resting</b><p class="fine">${s.config && s.config.mode === "demo" ? "Pay now uses the sample biller." : (s.config && s.config.pay_ready ? "Pay now uses Betty's browser on an approved bill." : "Betty's browser is not set on this copy.")}</p>${menuHidden(s, "briefing") ? "" : `<a class="btn under" href="#/briefing">This morning</a>`}</div></div>
    <div class="panel"><h2>Approved bills can be paid</h2><p class="fine">A bill you approve is marked Approved, waiting for Betty. Betty stops once before paying. Check the payee and amount, then Confirm with your payment PIN.</p>${lastPaidLine(s)}</div>
  </aside>`;
}

function zoneOptions(current) {
  const picked = String(current || "UTC");
  let zones = ["UTC"];
  try {
    if (typeof Intl.supportedValuesOf === "function") zones = Intl.supportedValuesOf("timeZone");
  } catch { zones = ["UTC"]; }
  if (!zones.includes(picked)) zones = [picked, ...zones];
  return zones.map((zone) => `<option value="${esc(zone)}"${zone === picked ? " selected" : ""}>${esc(zone)}</option>`).join("");
}

function alertLine(s) {
  if (s.page === "alerts" || vendorBillAlerts(s)) return "";
  const line = alertLineText(s.alertRows, (s.docs && s.docs.vendors) || [], s.today);
  return line ? `<p class="alert-line"><a href="#/alerts">${esc(line)}</a></p>` : "";
}

function infoToasts(s) {
  const all = (s.toasts || []).filter((toast) => toast.severity !== "critical");
  const shown = all.slice(0, 3);
  const extra = all.length - shown.length;
  const items = shown.map((toast) => {
    const title = toast.severity && toast.severity !== "info" ? `<b>${esc(alertWord("severity", toast.severity))}</b>` : "";
    return `<div class="toast ${esc(toast.severity || "info")}" data-id="${esc(toast.id)}" role="status">
    <img class="betty-face" src="${asset("/brand/betty-face.png")}" alt="">
    <span>${title}<p>${esc(toast.message || "")}</p></span>
    <button type="button" data-action="toast-close" data-id="${esc(toast.id)}">Close</button>
  </div>`;
  }).join("");
  const more = extra > 0 ? `<p class="toast-more">+${extra} more</p>` : "";
  if (!items && !more) return "";
  return `<div class="toasts">${items}${more}</div>`;
}

export function overlayHTML(s) {
  const notes = infoToasts(s);
  const box = modal(s);
  if (!notes && !box) return "";
  return `<div class="overlay">${notes}${box}</div>`;
}

function separateNote(s) {
  const match = (s.separateAsk && s.separateAsk.match) || {};
  const local = ((s.docs && s.docs.bills) || []).find((row) => row.id === match.id) || {};
  const date = local.invoice_date || local.due_date || match.due_date || "";
  const amount = local.amount_cents || match.amount_cents || 0;
  const status = local.status || (match.paid ? "Paid" : "On file");
  const owner = s.me && s.me.effective_role === "owner";
  const buttons = owner
    ? `<button type="button" class="btn" data-action="separate-confirm">It is a separate bill</button><button type="button" class="btn ghost" data-action="separate-cancel">Cancel</button>`
    : `<p>An Owner must confirm this.</p><button type="button" class="btn ghost" data-action="separate-cancel">Close</button>`;
  return `<div class="modal-back"><div class="modal stack" data-window="separate">
    <h2>Same invoice</h2>
    <p>This matches a bill already on file.</p>
    <p>Date ${esc(date)}. Amount ${esc(formatCents(amount))}. Status ${esc(status)}.</p>
    ${windowErrorHTML(s)}
    <div class="row">${buttons}</div>
  </div></div>`;
}

function pinWindow(s) {
  const ask = s.pinAsk || {};
  const stuck = capHeld(s);
  const waiting = !!ask.pending && !s.error;
  let body = "";
  if (stuck || (s.error && ask.pending)) {
    body = `${windowErrorHTML(s)}<div class="row"><button type="button" class="btn" data-action="cancel-pin">Close</button></div>`;
  } else if (waiting) {
    body = `<p class="fine">Checking…</p>`;
  } else {
    body = `${pinBox("pin", "PIN")}${windowErrorHTML(s)}<div class="row"><button class="btn" type="submit" data-sends="pin" data-action="submit-pin">Continue</button><button type="button" class="btn ghost" data-action="cancel-pin">Cancel</button></div>`;
  }
  return `<div class="modal-back"><form class="modal stack" data-window="pin"><h2>${esc(ask.reason || "Payment PIN")}</h2>${body}</form></div>`;
}

function modal(s) {
  if (s.pinAsk) return pinWindow(s);
  if (s.separateAsk) return separateNote(s);
  if (s.progressOpen) {
    return `<div class="modal-back"><div class="modal" data-window="progress"><h2>Re-keying the vault</h2><div class="progress"><i id="rekey-bar"></i></div><p class="fine">${esc(s.progress || 0)}%</p>${windowErrorHTML(s)}</div></div>`;
  }
  if (s.noticeHtml) {
    return `<div class="modal-back"><div class="modal" data-window="notice"><div class="notice-body">${s.noticeHtml}</div>${windowErrorHTML(s)}<button type="button" class="btn" data-action="close-notice">Close</button></div></div>`;
  }
  return "";
}
