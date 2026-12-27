import { noteBeside, registerActions } from "./actions.js?v=20261225-13";
import { ownerKind, sealConnection } from "./helpers.js?v=20261225-13";
import { copyLines, helperMorning, helpersOn } from "./helperpage.js?v=20261225-13";
import { lineWait, packMeeting, rememberMeeting, savedMeeting, seatFor } from "./meeting.js?v=20261225-13";
import { openSignIn, pkce, redrawPicture, waitForCode } from "./xconnect.js";
import { postCount } from "./xcount.js";
import { draftPlan, stockLook, stockMorning } from "./stocklook.js?v=20261225-13";
import { browserErrorText, invalidField } from "./fielderror.js?v=20261225-13";
import { featureById } from "./features.js?v=20261225-13";
import { alertStateOf, blockedBillIds, blockText, blocksForBill, computeBillAlerts, ownerMustCheck, paidConfirmed, paidIdSet, payBlockError, pruneAlertState, usePaidActions, visibleAlerts } from "./alerts.js?v=20261225-13";
import { api, bindAuthLost, bindNet, connectWallet, getToken, personalSign, refreshBannerStamp, refreshIsFailed, sendSelfTransaction, sendValueTransaction, setRefreshGood, setToken, signBaseUsdc } from "./api.js?v=20261225-13";
import { anchorGate, merkleProof, merkleRootHex, proofMatches, randomSaltHex, readAnchorTx, receiptHashHex, sha256Hex, txDataHex, txUrl } from "./anchor.js?v=20261225-13";
import { buildBriefing, morningDestination, morningStatusLines, signInReturn, spokenText } from "./briefing.js?v=20261225-13";
import { outsideLink } from "./footer.js?v=20261225-13";
import { installWordHelp, logStamp, openWordHelp } from "./words.js?v=20261225-13";
import { contactForRun, exportRows, notesBlocked } from "./contacts.js?v=20261225-13";
import { verifyChain } from "./logchain.js?v=20261225-13";
import { showPaper } from "./paperview.js?v=20261225-13";
import { contentPieces, packFiles } from "./paperadd.js?v=20261225-13";
import { PaperIndex, PAPER_MISS, blocksLedgerAsk, passagesForAsk } from "./paperfind.js?v=20261225-13";
import { openAfresh, openPdf, readPaper } from "./papers.js?v=20261225-13";
import {
  applyFilters, contactEntries, emptyRead, hitView, paperEntry, parseRead, policyEntries,
  printableLines, readingLine, resumePages, vendorEntries, packRead,
} from "./papersearch.js?v=20261225-13";
import { suggestDate } from "./paperdates.js?v=20261225-13";
import { FIRST_DRAWERS, filesToMove, loadCabinet, nextMissing, ownerWrap, usageSentence } from "./papercabinet.js?v=20261225-13";
import { DEMO_LINE, demoBytes, demoDrawerRows, demoPaperRows } from "./demopapers.js?v=20261225-13";
import { FIRST_GROUPS, SHOW_MS, cardView, groupsToShow, keptCode, wallLines } from "./hurry.js?v=20261225-13";
import { POLICY_FILE_MAX, POLICY_TEMPLATES, moneyLimitCents, policyExcerpt } from "./policies.js?v=20261225-13";
import { payOutcome, receiptModel } from "./pay-outcome.js?v=20261225-13";
import { openDirect, openTeam, sealDirect, sealTeam, unreadCount } from "./messages.js?v=20261225-13";
import { THINKING, pollAiJob, takenResult, thinkingElapsed } from "./aijob.js?v=20261225-13";
import { askPayload, billLedger, chatButtons, periodList, wantsContact } from "./ask.js?v=20261225-13";
import { STILL_WORKING, askOutcome, capSentence, forgetAskJob, pollAsk, pushAsk, readAskJob, readCap, rememberAskJob } from "./ask-outcome.js?v=20261225-13";
import { formatStamp, setClock24, todayInZone } from "./dates.js?v=20261225-13";
import { decorateMotion } from "./motion.js?v=20261225-13";
import { blankCustomize, mergeTemplate, slug } from "./customize.js?v=20261225-13";
import { pickSettingsTab, settingsTabSentence } from "./settings-tabs.js?v=20261225-13";
import {
  applyPinFailure, claimLegacyWrap, decryptBytes, decryptJson, deleteDeviceWrap, deriveKek, encryptBytes, encryptJson, generateMemberKeys, exportPublic, openBackup, openSealedKey, sealBackup, sealKey,
  importPublic, legacyVaultMessage, listDeviceWraps, loadDeviceWrap, makeBdk, prepareLoginPin, proofForSavedPin, saveDeviceWrap,
  pubsForWrap, restoreWords, unwrapBdk, unwrapKekWithPin, unwrapPrivate, vaultMessage, wrapBdk, wrapKekWithPin, wrapPrivate, wrapSlot,
} from "./crypto.js?v=20261225-13";
import { addDays, billMoney, exportFileName, formatCents, hostOf, parseCents, pinIsWeak, todayYMD } from "./format.js?v=20261225-13";
import { applyReportLabels, publicTake, reportColumnPlan, reportLabels, reportOccurrence, reportPack, reportRows, savedRows, scheduleOf } from "./reports.js?v=20261225-13";
import { SAMPLE_APPROVER, SAMPLE_LOGO, SEED_ANCHOR, SEED_VERSION, applySetupProfile, fillEmptyProfile, phoneAccepted, sampleCompany, seedDayForShift, seedIsStale, shiftSeedDate } from "./sample.js?v=20261225-13";
import { SETUP_LABELS, queueInvite, seedProgress, setupFacts, setupMarks, visibleSteps } from "./setup.js?v=20261225-13";
import {
  BILL_COLUMNS, VENDOR_COLUMNS, billColumns, billRows, displayCell, exportCsv, exportWorkbook, filterBills,
  rowsToSheet, tableWorkbook,
  loadSheetPrefs, saveSheetPrefs, sortRows, totals, vendorColumns, vendorRows,
} from "./sheet.js?v=20261225-13";
import { paidStampSVG } from "./stamp.js?v=20261225-13";
import { applyColumns, demoDecision, markReview, parseLoginCsv, sampleLoginCsv, sameLogin, wipeImport } from "./login-import.js?v=20261225-13";
import { confirmedPayload, exportCsvText, matchRows, parseBank, readBank, readReconcileWindow, typedReconcileWindow, unpaidFitNotes, windowClampNote, wipeRows } from "./reconcile-match.js?v=20261225-13";
import { TOO_BIG, fileTooBig, rowsFromGrid } from "./sheetread.js?v=20261225-13";
import { OPEN_RUN, heldInterrupt, mergeRunRow, paymentRunning, returnBill, runsToWatch } from "./payhold.js?v=20261225-13";
import { paymentConfirmState } from "./payconfirm.js?v=20261225-13";
import { pinSendHeld } from "./pinhold.js?v=20261225-13";
import { readableRecordId, recordStoreId } from "./recordid.js?v=20261225-13";
import { cursorFromPoll, freshUploadId, planWrite, storedRev, withFileHistory } from "./recordwrite.js?v=20261225-13";
import { CONNECT_GIVE_UP_MS, clientRecordId, connectScreen, plainProblem, refreshLine, releaseFreshId } from "./failopen.js?v=20261225-13";
import { BUILD, PRETEND_MONEY, STAMP_CHANGED, STAMP_SAME, anchorMark, businessBlock, overlayHTML, practiceCheck, practiceStampHtml, pretendMoney, receiptStampWords, renderScreen, stampChoiceText, stampCountText, stampGapText, walletHelpBody, windowOpen } from "./view.js?v=20261225-13";
import { practiceCanFinish, practiceOnAskPay, practicePayText, practiceSentenceDue, practiceVendorBlocked } from "./practicepay.js?v=20261225-13";
import { drawerChanges, navAllowed, showHrList, switchPayload, switchStamp } from "./permits.js?v=20261225-13";
import {
  WATCH_MS, amountCents, contentHash, drawerTapTarget, fileSteady, intakeFilePlan, loadIntakeHandle,
  oneReadSentence, planIntake, readGuess, saveIntakeHandle, FILE_NOT_KEPT,
} from "./intake.js?v=20261225-13";
import { WALLET_MONEY_REFUSAL, serverMode } from "./walletmoney.js?v=20261225-13";
import { TOUR_STEPS, applyTour, tourStep, tourView } from "./tour.js?v=20261225-13";
import { assignRunWatch } from "./watchrun.js?v=20261225-13";
import { applyPicks, cloneRecord, holdClears, mergeOver, personRecord, refreshNotice, refreshPlan, sameValue, showValue } from "./formbase.js?v=20261225-13";
import { followHash } from "./hashroute.js?v=20261225-13";
import { addDays as calAddDays, addMonths as calAddMonths, eventDays } from "./calendar-math.js?v=20261225-13";
import { cleanLink, importMarks, importResult, overlapNote, readEventForm, reminderPlan, ruleFile, sameEvent } from "./calendar.js?v=20261225-13";
import { spokenPin } from "./easy.js?v=20261225-13";
import { draftLetter, templateText } from "./letters.js?v=20261225-13";
import { cleanSignInHost, cleanSignInHosts } from "./signin-hosts.js?v=20261225-13";
import { autopayBoard, autopayContinues, autopayEndLabel } from "./autopay-queue.js?v=20261225-13";
import { watcherAlerts } from "./watchers.js?v=20261225-13";
import {
  ADDON_ONLY, addXlsxRow, applyMapping, addonBrowser, billFromDraft, browserLabel, checkMapping, copyLine, deleteXlsxRow, deskCode,
  domainOf, draftRefusal, editCsvGrid, fileFingerprint, fingerprintFor, folderPickerAvailable, forgetSkip, FORMULA_CELL_TEXT, headerKey, keptBackups, listSheets,
  loadDeskCode, loadOfficeHandle, maskAccount, maskGrid, mappingFromGrid, matchSaved, officeFacts, officeMapStep, parseCsv, parseNumber, rememberSkip,
  clearOfficeDesk,
  parseWorkbook, pickerMode, readBackupCell, reorderRecord, restoreXlsxCells, saveDeskCode, saveOfficeHandle, searchRows,
  setXlsxCell, shortfallOf, stockTone, updatedLabel, vendorChanges, vendorMatch, vendorPreview, writeCsv, xlsxFormulaCell, LOCK_MESSAGE,
} from "./office.js?v=20261225-13";
import { termsDigest } from "./termsdigest.js?v=20261225-13";
import { paymentFingerprint } from "./vendorpay.js?v=20261225-13";

const KNOWN = new Set(["dashboard", "bills", "stock", "bill", "calendar", "reconcile", "approvals", "sheet", "history", "receipt", "logins", "vendors", "vendor", "team", "next", "handover", "contacts", "policies", "papers", "hurry", "messages", "log", "settings", "agents", "addons", "alerts", "companies", "verify", "briefing", "customize", "notes", "helpers", "reports", "forms", "setup", "easy"]);

function jumpStored() {
  const raw = Number(localStorage.getItem("ab.jumpPct") || "25");
  if (!Number.isFinite(raw) || raw < 0 || raw > 500) return 25;
  return raw;
}

function speakOut(text) {
  if (!S.voiceOn || !window.speechSynthesis) return;
  const spoken = spokenText(text);
  if (!spoken || spokenPin(spoken)) return;
  window.speechSynthesis.cancel();
  window.speechSynthesis.speak(new SpeechSynthesisUtterance(spoken));
}

function freshState() {
  return {
  config: null,
  me: {},
  voiceOn: localStorage.getItem("ab.voice") === "1",
  easyOn: localStorage.getItem("ab.easy") === "1",
  jumpPercent: jumpStored(),
  letterDraft: null,
  briefing: null,
  briefingAsked: false,
  screen: "landing",
  companies: [],
  companyPick: "",
  pendingWallet: "",
  pendingStay: false,
  removeArmed: false,
  invites: [],
  nextPeople: [],
  handover: null,
  nextDays: 0,
  nextQuiet: [],
  nextLines: [],
  nextNotices: [],
  nextOffered: false,
  quietDays: 0,
  warnDays: 0,
  clockBanner: "",
  removedFrom: [],
  page: "dashboard",
  pageId: "",
  error: "",
  errorLink: "",
  fieldError: "",
  fieldShown: "",
  fieldPlace: false,
  capNote: "",
  capWhere: "",
  capField: null,
  stampNote: null,
  walletHelp: "",
  returnWhy: "",
  updateReady: false,
  holdPay: "",
  stoppedText: "",
  stoppedBill: "",
  heldJob: null,
  openJobs: [],
  browserStatus: "asleep",
  busy: "",
  docs: emptyDocs(),
  drawn: {},
  team: [],
  activity: [],
  importedActivity: [],
  security: [],
  autoRules: [],
  autopayRun: null,
  autopayTimer: null,
  autopayQueue: [],
  autopayBoard: [],
  autopaySkipped: [],
  autopayAdvanced: "",
  autopayStamped: "",
  autopayVendor: "",
  chainOk: true,
  toasts: [],
  terms: Array(9).fill(false),
  sheet: { tab: "bills", view: "all", hidden: [], sort: [{ key: "due", dir: "asc" }], filters: {} },
  sheetRows: [],
  sheetVendorRows: [],
  sheetTotals: { count: 0, amount: 0, paid: 0, unpaid: 0 },
  logFilter: {},
  alertFilter: { severity: "", status: "", vendor: "" },
  alertRows: [],
  alertFocus: "",
  separateAsk: null,
  blocked: [],
  today: "",
  pinAsk: null,
  ruleNote: "",
  ruleBill: "",
  progressOpen: false,
  progress: 0,
  noticeHtml: "",
  lastChecked: "",
  setupInvites: [],
  fieldNote: null,
  moreOpen: false,
  sharedNote: false,
  shareNote: "",
  shareRetry: false,
  lockShare: false,
  waitTimer: 0,
  billFile: null,
  billFileNote: "",
  billFileOk: false,
  billFilePages: 0,
  billFileFor: "",
  halfBill: null,
  keyMessage: "",
  modelMessage: "",
  liveModels: [],
  modelChecks: {},
  budgetWarning: "",
  tour: null,
  modelsLoaded: false,
  revealId: "",
  loginEdit: "",
  editing: false,
  markId: "",
  taxOpen: false,
  businessName: "",
  dashLimit: 6,
  profileTax: false,
  setupStep: 1,
  paysAck: localStorage.getItem("ab.paysAck") === "1",
  setupKind: "",
  setupDraft: {},
  setupAfterVault: 0,
  setupProfile: null,
  setupImport: null,
  setupVendor: {},
  installPrompt: null,
  contactTab: "all",
  contactQuery: "",
  contactImport: null,
  policyQuery: "",
  policyPaste: null,
  policyFileId: "",
  policyFileNote: "",
  accountOpen: false,
  stay: localStorage.getItem("ab.stay") === "1",
  sessionExp: Number(localStorage.getItem("ab.exp") || 0),
  deskName: storedDeskName(),
  deskLogo: storedDeskLogo(),
  stayWarned: false,
  syncedAt: "",
  demoStale: false,
  demoCaps: null,
  kek: null,
  bdk: null,
  odk: null,
  privateKey: null,
  drawerKeys: {},
  paperNav: null,
  drawers: [],
  drawerId: "",
  paperFiles: [],
  paperName: "",
  paperDrawer: "",
  paperTags: "",
  paperDate: "",
  paperEnd: "",
  paperAnswer: "",
  paperRemind: "",
  paperRemindOn: "",
  paperSuggest: null,
  paperPerson: "",
  paperNote: "",
  paperPhone: "",
  paperPhone2: "",
  paperHours: "",
  paperFixes: "",
  paperPolicy: "",
  paperClaims: "",
  paperLandlord: "",
  hurryGroups: [],
  hurryCards: [],
  hurryViews: [],
  hurryCodes: [],
  hurryNav: false,
  hurryLoaded: false,
  hurrySkipped: hurryStored("ab.hurrySkip"),
  hurryOffered: hurryStored("ab.hurryOffer"),
  codeShown: null,
  hurryPinPaper: "",
  hurryPinContact: "",
  paperReplace: "",
  paperOpenId: "",
  paperMoveId: "",
  paperRenameId: "",
  paperBytes: {},
  paperDeleted: [],
  paperUsage: "",
  paperHold: null,
  paperQuery: "",
  paperDrawerFilter: "",
  paperYearFilter: "",
  paperPersonFilter: "",
  paperSoon: false,
  paperHard: false,
  paperPage: 1,
  paperEntries: [],
  paperReading: "",
  publicB64: "",
  bell: 0,
  payRunId: "",
  payRun: null,
  payTimer: null,
  paySaved: "",
  payPin: "",
  anchorProof: "",
  payTestMessage: "",
  payTestCount: "",
  formRun: null,
  formTimer: null,
  report: null,
  reportFilters: null,
  reportText: "",
  reportSchedules: [],
  openReport: "",
  runs: [],
  runsLoaded: false,
  billRunsFor: "",
  browserHealth: "",
  chromeOnline: false,
  chromeDesk: null,
  chromeDevice: "",
  chromeBrowsers: [],
  chromeMessage: "",
  loginPolicies: [],
  serverSignInHosts: [],
  backupSummary: "",
  reconcileWork: null,
  reconcileWindow: (() => {
    try {
      return readReconcileWindow(sessionStorage.getItem("ab.reconcileWindow"));
    } catch { /* the default window is 5 days */ }
    return 5;
  })(),
  reconcileWindowNote: "",
  loginImport: null,
  officeSupported: folderPickerAvailable(),
  intakeHandle: null,
  intakeFolderName: "",
  intakeStamps: {},
  intakeBusy: false,
  intakeTimer: null,
  intakeLetters: [],
  letterFiles: {},
  paperLetterId: "",
  intakeLocal: [],
  officeRows: [],
  officeHits: [],
  officeFiles: [],
  officeNotes: {},
  officeQuery: "",
  };
}

const S = freshState();

function emptyDocs() {
  return { profile: null, vendors: [], bills: [], drafts: [], logins: [], receipts: [], history: [], alerts: [], files: [], customize: null, notes: [], forms: [], reports: [], contacts: [], sites: [], policies: [], reconcile: null, events: [], calendar_links: [], office: null, poDrafts: [], helpers: [], connections: [], helperJobs: [], meetings: [] };
}

// One list for a reload and for a save. A kind missing here never shows on the desk.
const DOC_LISTS = {
  vendor: "vendors",
  bill: "bills",
  login: "logins",
  receipt: "receipts",
  history: "history",
  alert: "alerts",
  file: "files",
  form: "forms",
  report: "reports",
  contact: "contacts",
  site: "sites",
  policy: "policies",
  event: "events",
  calendar_link: "calendar_links",
  po_draft: "poDrafts",
  helper: "helpers",
  connection: "connections",
  helper_job: "helperJobs",
  meeting: "meetings",
};

function deviceId() {
  let id = localStorage.getItem("ab.device");
  if (!id) {
    id = crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(16).slice(2)}`;
    localStorage.setItem("ab.device", id);
  }
  return id;
}

function personSlot() {
  if (!S.me) return "";
  return wrapSlot(S.me.business_id, S.me.member_id || S.me.id);
}

async function thisDevicePin(device) {
  const res = await api(`/api/devices/pin?device_id=${encodeURIComponent(device)}`);
  return !!(res.ok && res.data && res.data.has_pin === true);
}

async function openDeviceWrap() {
  const slot = personSlot();
  if (!slot) return null;
  const mine = await loadDeviceWrap(slot);
  if (mine) return mine;
  const computer = deviceId();
  let belongs = false;
  try { belongs = await thisDevicePin(computer); }
  catch { belongs = false; }
  if (!belongs) return null;
  const moved = await claimLegacyWrap(slot, true);
  if (!moved) return null;
  if (moved.device_id) return moved;
  const stamped = { ...moved, device_id: computer };
  await saveDeviceWrap(stamped, slot);
  return stamped;
}

async function deviceIdForPerson() {
  const slot = personSlot();
  const mine = slot ? await loadDeviceWrap(slot) : null;
  if (mine && mine.device_id) return String(mine.device_id);
  const computer = deviceId();
  const rows = await listDeviceWraps();
  const busy = rows.some((row) => row && String(row.slot || "") !== slot);
  if (!busy) return computer;
  let extra = "";
  try { extra = sessionStorage.getItem("ab.deviceNew") || ""; } catch { extra = ""; }
  if (!extra || extra === computer) {
    extra = crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(16).slice(2)}`;
    try { sessionStorage.setItem("ab.deviceNew", extra); } catch { /* the wrap stores it on save */ }
  }
  return extra;
}

let paperIndex = null;
let paperReadStop = null;
let codeTimer = 0;

function stopPaperReads() {
  if (paperReadStop) paperReadStop.abort();
  paperReadStop = null;
  S.paperReading = "";
}

function clearPaperSearch() {
  stopPaperReads();
  if (paperIndex) paperIndex.clear();
  paperIndex = null;
  S.paperEntries = [];
  S.paperQuery = "";
  S.paperReading = "";
  S.paperSuggest = null;
}

function wipeKeys() {
  S.kek = null;
  S.bdk = null;
  S.odk = null;
  S.privateKey = null;
  S.drawerKeys = {};
  S.paperNav = null;
  S.paperBytes = {};
  S.paperFiles = [];
  S.paperHold = null;
  S.paperOpenId = "";
  S.paperDeleted = [];
  clearPaperSearch();
  hideShownCode();
  S.hurryGroups = [];
  S.hurryCards = [];
  S.hurryViews = [];
  S.hurryCodes = [];
  S.hurryNav = false;
  S.hurryLoaded = false;
  S.hurryPinPaper = "";
  S.hurryPinContact = "";
}

const DEVICE_KEYS = new Set(["ab.voice", "ab.easy", "ab.jumpPct", "ab.device", "ab.deskName", "ab.deskLogo", "ab.morning"]);

function morningStamp() {
  const business = (S.me && S.me.business_id) || "";
  const person = (S.me && (S.me.member_id || S.me.id)) || "";
  return `${business}|${person}|${S.today || ""}`;
}

function morningSeen() {
  try { return localStorage.getItem("ab.morning") === morningStamp(); }
  catch { return false; }
}

function markMorning() {
  const stamp = morningStamp();
  if (!stamp.endsWith("|") && stamp.split("|")[2]) {
    try { localStorage.setItem("ab.morning", stamp); } catch { /* private mode */ }
  }
}

function storedDeskName() {
  try { return String(localStorage.getItem("ab.deskName") || "").trim(); }
  catch { return ""; }
}

function storedDeskLogo() {
  try {
    const value = String(localStorage.getItem("ab.deskLogo") || "");
    return value.startsWith("data:image/") ? value : "";
  } catch { return ""; }
}

export function rememberDeskBrand() {
  const profile = S.docs && S.docs.profile;
  if (!profile) return;
  const name = String(profile.dba || profile.legal_name || profile.name || "").trim();
  if (!name) return;
  S.deskName = name;
  try { localStorage.setItem("ab.deskName", name); } catch { /* private mode keeps the name on this page */ }
  S.deskLogo = "";
  try { localStorage.removeItem("ab.deskLogo"); } catch { /* private mode */ }
  const logo = logoData();
  if (!logo) return;
  try {
    localStorage.setItem("ab.deskLogo", logo);
    S.deskLogo = logo;
  } catch { /* the name stays when the logo does not fit */ }
}

function clearSessionStores() {
  for (const store of [sessionStorage, localStorage]) {
    const drop = [];
    try {
      for (let i = 0; i < store.length; i += 1) {
        const key = store.key(i);
        if (key && key.startsWith("ab.") && !DEVICE_KEYS.has(key)) drop.push(key);
      }
      for (const key of drop) store.removeItem(key);
    } catch { /* private mode */ }
  }
}

function haltDeskTimers() {
  clearTimeout(S.idleTimer);
  clearTimeout(S.stayWarn);
  clearTimeout(S.meetingTimer);
  clearTimeout(S.connectTimer);
  clearTimeout(S.bootTimer);
  clearInterval(S.autopayTimer);
  clearInterval(S.payTimer);
  clearInterval(S.formTimer);
  clearInterval(S.reachWatch);
  clearInterval(S.liveTimer);
  clearInterval(S.buildTimer);
  clearInterval(S.intakeTimer);
  clearInterval(S.waitTimer);
  S.idleTimer = null;
  S.stayWarn = null;
  S.meetingTimer = null;
  S.connectTimer = null;
  S.bootTimer = null;
  S.autopayTimer = null;
  S.payTimer = null;
  S.formTimer = null;
  S.reachWatch = null;
  S.liveTimer = null;
  S.buildTimer = null;
  S.intakeTimer = null;
  S.waitTimer = 0;
  stopThinkingClock();
  stopCalendarLinks();
}

function blankPlain(value, seen) {
  if (!value || typeof value !== "object") return;
  if (Object.isFrozen(value)) return;
  if (seen.has(value)) return;
  if (value instanceof Map) {
    seen.add(value);
    for (const item of value.values()) blankPlain(item, seen);
    return;
  }
  if (Array.isArray(value)) {
    seen.add(value);
    for (let i = 0; i < value.length; i += 1) {
      const item = value[i];
      if (typeof item === "string") value[i] = "";
      else blankPlain(item, seen);
    }
    return;
  }
  const proto = Object.getPrototypeOf(value);
  if (proto !== Object.prototype && proto !== null) return;
  seen.add(value);
  for (const key of Object.keys(value)) {
    const item = value[key];
    if (typeof item === "string") value[key] = "";
    else blankPlain(item, seen);
  }
}

function blankDesk() {
  const seen = new Set();
  for (const key of Object.keys(S)) {
    if (key === "config" || key === "installPrompt") continue;
    const item = S[key];
    if (typeof item === "string") S[key] = "";
    else blankPlain(item, seen);
  }
  blankPlain(officeCache, seen);
  deskSnap = "";
  shareSig = "";
}

let deskGen = 0;

export async function wipeSession() {
  deskGen += 1;
  const config = S.config;
  const installPrompt = S.installPrompt;
  haltDeskTimers();
  if (S.pinAsk && S.pinAsk.resolve) {
    const resolve = S.pinAsk.resolve;
    S.pinAsk = null;
    resolve("");
  }
  try { if (window.speechSynthesis) window.speechSynthesis.cancel(); } catch { /* no speech */ }
  meetingStart = null;
  try {
    const page = document.getElementById("app");
    if (page) page.innerHTML = "";
  } catch { /* no page */ }
  blankDesk();
  officeCache.clear();
  officeReading = false;
  officeDeskNoted = false;
  shareBusy = false;
  releaseTypedForms();
  clearSessionStores();
  try { await clearOfficeDesk(); } catch { /* the folder handle is still dropped from memory */ }
  const next = freshState();
  for (const key of Object.keys(S)) {
    if (!Object.prototype.hasOwnProperty.call(next, key)) delete S[key];
  }
  Object.assign(S, next);
  S.config = config;
  S.installPrompt = installPrompt;
  wipeKeys();
}

function readTour() {
  let raw = null;
  try { raw = sessionStorage.getItem("ab.tour"); } catch { raw = null; }
  if (raw == null || raw === "") {
    S.tour = null;
    return;
  }
  const step = Number(raw);
  const bad = !Number.isInteger(step) || step < 0 || step >= TOUR_STEPS.length;
  const notDemo = S.config && S.config.mode !== "demo";
  if (bad || notDemo) {
    try {
      sessionStorage.removeItem("ab.tour");
      sessionStorage.removeItem("ab.tourFrom");
    } catch { /* already gone */ }
    S.tour = null;
    return;
  }
  S.tour = step;
}

function touringNow() {
  return S.tour != null && S.config && S.config.mode === "demo";
}

function termsCount() {
  return S.config && S.config.mode === "demo" ? 4 : 9;
}

function termsSize() {
  const count = termsCount();
  if (S.terms.length === count) return;
  const next = Array(count).fill(false);
  S.terms.forEach((on, index) => { if (index < count) next[index] = !!on; });
  S.terms = next;
}

let formEpoch = 0;
let paintedEpoch = 0;
const savedForms = new WeakSet();

function releaseTypedForms() {
  formEpoch += 1;
}

function typedSecret(el) {
  if (!el || el.dataset.secret) return true;
  if (el.id === "stay-signed") return true;
  const name = String(el.name || "").toLowerCase();
  if (name === "pin" || name.endsWith("_pin") || name.includes("password") || name.includes("secret") || name.includes("passphrase") || name.includes("recovery")) return true;
  return el.type === "password";
}

/** Ask Betty stands beside every page. Its question belongs to the person, not to the page or to a save. */
function askForm(form) {
  return !!form.querySelector('[data-action="ask-send"]');
}

function formKeepKey(form) {
  if (askForm(form)) return "ask";
  const submit = form.querySelector("[data-action]");
  const names = [...form.querySelectorAll("input, textarea, select")].map((el) => el.name || "").filter(Boolean).sort();
  return [
    S.screen || "",
    S.page || "",
    S.pageId || "",
    form.id || "",
    submit ? submit.dataset.action || "" : "",
    submit ? submit.dataset.group || "" : "",
    submit ? submit.dataset.id || "" : "",
    names.join(","),
  ].join("|");
}

function sameControl(el, field) {
  if (!el || typedSecret(el)) return false;
  // A paper field has an id and no name. Matching on the empty name wrote the
  // drawer id into the name. A name still identifies a field that has one,
  // including when its id changes on the next draw. An id is used only when
  // there is no name. A field with neither is not copied onto a different one.
  if (field.name) return el.name === field.name;
  if (field.id) return el.id === field.id;
  return false;
}

function snapshotTyped() {
  const saved = formEpoch !== paintedEpoch;
  const root = document.getElementById("app");
  if (!root) return [];
  const kept = [];
  for (const form of root.querySelectorAll("form")) {
    if (saved && !askForm(form)) continue;
    const fields = [];
    let fileAgain = !!form.querySelector("[data-file-again]");
    for (const el of form.querySelectorAll("input, textarea, select")) {
      if (typedSecret(el)) continue;
      if (el.type === "file") {
        if (el.files && el.files.length && !paperChoiceKept(el)) fileAgain = true;
        continue;
      }
      const mark = { name: el.name || "", id: el.id || "" };
      if (!mark.name && !mark.id) continue;
      if (el.type === "checkbox" || el.type === "radio") {
        if (el.checked !== el.defaultChecked) fields.push({ ...mark, kind: "check", value: el.value, checked: el.checked });
        continue;
      }
      if ("value" in el && el.value !== el.defaultValue) fields.push({ ...mark, kind: "text", value: el.value });
    }
    if (!fields.length && !fileAgain) continue;
    kept.push({ key: formKeepKey(form), fields, fileAgain });
  }
  return kept;
}

function restoreTyped(root, kept) {
  if (!root || !kept || !kept.length) return;
  const forms = [...root.querySelectorAll("form")];
  for (const item of kept) {
    const form = forms.find((node) => formKeepKey(node) === item.key);
    if (!form) continue;
    for (const field of item.fields) {
      const nodes = [...form.querySelectorAll("input, textarea, select")].filter((el) => sameControl(el, field));
      if (field.kind === "check") {
        const match = nodes.find((el) => {
          if (el.type !== "checkbox" && el.type !== "radio") return false;
          if (field.name) return el.value === field.value;
          return true;
        });
        if (match) match.checked = !!field.checked;
        continue;
      }
      const input = nodes.find((el) => el.type !== "file" && el.type !== "checkbox" && el.type !== "radio");
      if (input) input.value = field.value;
    }
    if (!item.fileAgain || form.querySelector("[data-file-again]")) continue;
    const file = form.querySelector('input[type="file"]');
    if (!file) continue;
    const note = document.createElement("p");
    note.className = "fine";
    note.dataset.fileAgain = "1";
    note.textContent = "Choose the file again.";
    file.parentNode.insertBefore(note, file);
  }
}

function armWaitPoll() {
  if (S.waitTimer) return;
  S.waitTimer = setInterval(() => {
    if (S.screen !== "wait") {
      clearInterval(S.waitTimer);
      S.waitTimer = 0;
      return;
    }
    refreshMe().then(() => {
      S.lastChecked = new Date().toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" });
      if (S.me && (S.me.has_bdk || S.me.wrapped_bdk)) {
        clearInterval(S.waitTimer);
        S.waitTimer = 0;
        openDesk().catch(() => {});
        return;
      }
      if (S.screen === "wait") render();
    }).catch(() => {});
  }, 2000);
  if (S.waitTimer.unref) S.waitTimer.unref();
}

const HALF_KEY = "ab.halfBill";
let halfSeal = 0;

function halfWho() {
  return {
    business: (S.me && S.me.business_id) || "",
    person: String((S.me && S.me.wallet) || "").trim().toLowerCase(),
  };
}

function clearHalfBill() {
  halfSeal += 1;
  S.halfBill = null;
  try { localStorage.removeItem(HALF_KEY); } catch { /* private mode */ }
}

async function sealHalfBill(fields) {
  const ticket = ++halfSeal;
  const { business, person } = halfWho();
  if (!S.bdk || !business || !person) return;
  try {
    const sealed = await encryptJson(S.bdk, fields);
    if (ticket !== halfSeal) return;
    localStorage.setItem(HALF_KEY, JSON.stringify({
      business,
      person,
      iv: sealed.iv,
      ciphertext: sealed.ciphertext,
    }));
  } catch { /* this tab still shows what was typed */ }
}

async function loadHalfBill() {
  const { business, person } = halfWho();
  if (!S.bdk || !business || !person) {
    S.halfBill = null;
    return;
  }
  let saved = null;
  try { saved = JSON.parse(localStorage.getItem(HALF_KEY) || "null"); } catch { saved = null; }
  if (!saved || saved.business !== business || saved.person !== person || !saved.iv || !saved.ciphertext) {
    S.halfBill = null;
    return;
  }
  try {
    const fields = await decryptJson(S.bdk, saved.iv, saved.ciphertext);
    S.halfBill = fields && typeof fields === "object" ? fields : null;
  } catch {
    S.halfBill = null;
  }
}

const PRESS_LIMIT_MS = 1000;
const pressPointers = new Set();
const pressWhere = new Map();
let pressKeyDown = false;
let pressKeyLive = false;
let pressAwaitClick = false;
let pressEventDepth = 0;
const pressClosers = [];
let pressStarted = 0;
let pressCap = 0;
let renderAfterPress = false;

function pressControl(node) {
  const el = node && node.nodeType === 1 ? node : (node && node.parentElement);
  if (!el || typeof el.closest !== "function") return null;
  return el.closest("a, button, input, select, textarea, summary, label, [role='button'], [role='link'], [role='tab'], [data-action]");
}

function keyHolds(event) {
  if (event.metaKey || event.ctrlKey || event.altKey) return false;
  if (event.key !== "Enter" && event.key !== " ") return false;
  const el = pressControl(event.target);
  if (!el) return false;
  const tag = el.tagName;
  if (tag === "SELECT" || tag === "TEXTAREA") return false;
  if (tag === "INPUT") {
    const type = String(el.type || "text").toLowerCase();
    return type === "checkbox" || type === "button" || type === "submit" || type === "reset";
  }
  if (tag === "BUTTON" || tag === "A" || tag === "SUMMARY") return true;
  const role = String(el.getAttribute("role") || "").toLowerCase();
  return role === "button" || role === "link";
}

function selectList(node) {
  const el = pressControl(node);
  return !!(el && el.tagName === "SELECT");
}

function pressDown() {
  // The press's own event is in progress. The handler's render paints now.
  if (pressEventDepth > 0) return false;
  if (!pressPointers.size && !pressKeyDown && !pressAwaitClick) return false;
  if (!pressStarted) return false;
  return Date.now() - pressStarted < PRESS_LIMIT_MS;
}

function dropPressTimer() {
  if (!pressCap) return;
  clearTimeout(pressCap);
  pressCap = 0;
}

function runHeldRender() {
  if (pressDown()) return;
  if (!renderAfterPress) return;
  renderAfterPress = false;
  render();
}

function queueHeldRender() {
  const timer = setTimeout(runHeldRender, 0);
  if (timer.unref) timer.unref();
}

let pressEpoch = 0;
let pressArmed = 0;

function finishPress() {
  pressEpoch += 1;
  pressPointers.clear();
  pressWhere.clear();
  pressKeyDown = false;
  pressKeyLive = false;
  pressAwaitClick = false;
  pressEventDepth = 0;
  pressArmed = 0;
  pressStarted = 0;
  pressClosers.length = 0;
  dropPressTimer();
  queueHeldRender();
}

function startPress(id, point, fromKey) {
  const held = pressDown();
  if (fromKey) pressKeyDown = true;
  else if (id != null) {
    pressPointers.add(id);
    if (point) pressWhere.set(id, point);
  }
  if (held) return;
  pressStarted = Date.now();
  dropPressTimer();
  pressCap = setTimeout(finishPress, PRESS_LIMIT_MS);
  if (pressCap.unref) pressCap.unref();
}

function releasePointer(id) {
  pressPointers.delete(id);
  pressWhere.delete(id);
  if (pressPointers.size || pressKeyDown) return;
  // A finger's click follows the lift in a later turn. Keep the control until then.
  pressAwaitClick = true;
}

function releaseKey() {
  pressKeyLive = false;
  pressKeyDown = false;
  if (pressPointers.size || pressAwaitClick) return;
  dropPressTimer();
  pressStarted = 0;
  queueHeldRender();
}

function ownKeyClick(event) {
  if (!pressKeyDown && !pressKeyLive) return false;
  const active = document.activeElement;
  const control = pressControl(event.target);
  if (!control || !active) return false;
  return control === active || (typeof control.contains === "function" && control.contains(active));
}

// The press has done its job once its own event starts. While that event runs,
// render() paints at once. A redraw that was waiting paints after the handler,
// and only when the handler did not paint.
function armHandlerDraw(endPointer) {
  if (endPointer) {
    pressAwaitClick = false;
    if (!pressPointers.size && !pressKeyDown && !pressKeyLive) {
      pressStarted = 0;
      dropPressTimer();
    }
  }
  // A microtask runs before the handler, which put the redraw off again.
  // The bubble listener is after the handler. The timer covers a stopped event.
  const epoch = pressEpoch;
  pressEventDepth += 1;
  pressArmed += 1;
  let closed = false;
  const close = () => {
    if (closed || epoch !== pressEpoch) return;
    closed = true;
    pressArmed = Math.max(0, pressArmed - 1);
    pressEventDepth = Math.max(0, pressEventDepth - 1);
    if (pressDown()) return;
    runHeldRender();
  };
  pressClosers.push(close);
  const timer = setTimeout(close, 0);
  if (timer.unref) timer.unref();
}

function onActivatingBubble() {
  if (!pressArmed) return;
  const close = pressClosers.pop();
  if (close) close();
}

function onActivatingCapture(event) {
  const type = event.type;
  if (type === "click") {
    if (pressPointers.size) return;
    if (pressKeyDown || pressKeyLive) {
      if (!ownKeyClick(event)) return;
      // Enter clicks while the key is still down. After its click it has nothing left to protect.
      pressKeyDown = false;
      pressKeyLive = false;
      armHandlerDraw(true);
      return;
    }
    if (!pressAwaitClick) return;
    armHandlerDraw(true);
    return;
  }
  if (pressPointers.size || pressAwaitClick) return;
  if (!pressKeyDown && !pressKeyLive) return;
  const tag = event.target && event.target.tagName;
  const field = tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || type === "submit";
  if (!field) return;
  pressKeyLive = false;
  pressKeyDown = false;
  if (!pressPointers.size && !pressAwaitClick) {
    pressStarted = 0;
    dropPressTimer();
  }
  armHandlerDraw(false);
}

function armPressHold() {
  if (typeof window === "undefined" || armPressHold.armed) return;
  armPressHold.armed = true;
  const bareKey = new Set(["Shift", "Control", "Alt", "Meta"]);
  window.addEventListener("pointerdown", (event) => {
    if (event.button !== 0) return;
    if (selectList(event.target)) {
      // The list opens on this press. A choice has to draw at once.
      if (!pressKeyDown && !pressKeyLive) return;
      pressKeyLive = false;
      pressKeyDown = false;
      if (pressPointers.size || pressAwaitClick) return;
      pressStarted = 0;
      dropPressTimer();
      queueHeldRender();
      return;
    }
    if (!pressControl(event.target)) return;
    startPress(event.pointerId, { x: event.clientX, y: event.clientY }, false);
  }, true);
  window.addEventListener("keydown", (event) => {
    if (!keyHolds(event)) return;
    if (event.repeat) {
      // A key that stays down is one press. The browser would click again for every repeat.
      if (event.key === "Enter") event.preventDefault();
      return;
    }
    pressKeyLive = true;
    startPress(null, null, true);
  }, true);
  window.addEventListener("pointerup", (event) => {
    if (!pressPointers.has(event.pointerId)) return;
    releasePointer(event.pointerId);
  }, true);
  window.addEventListener("keyup", (event) => {
    if (bareKey.has(event.key)) return;
    if (event.key !== "Enter" && event.key !== " ") return;
    if (!pressKeyLive && !pressKeyDown) return;
    releaseKey();
  }, true);
  for (const type of ["click", "change", "input", "submit"]) {
    window.addEventListener(type, onActivatingCapture, true);
    window.addEventListener(type, onActivatingBubble, false);
  }
  window.addEventListener("pointercancel", () => {
    if (!pressPointers.size && !pressKeyDown && !pressKeyLive) return;
    finishPress();
  }, true);
  window.addEventListener("blur", () => {
    if (!pressPointers.size && !pressKeyDown && !pressKeyLive) return;
    finishPress();
  });
  window.addEventListener("pointermove", (event) => {
    if (event.pointerType !== "touch" && event.pointerType !== "pen") return;
    const start = pressWhere.get(event.pointerId);
    if (!start) return;
    const dx = event.clientX - start.x;
    const dy = event.clientY - start.y;
    if (dx * dx + dy * dy < 256) return;
    finishPress();
  }, true);
  document.addEventListener("pointerleave", () => {
    if (!pressPointers.size && !pressKeyDown && !pressKeyLive) return;
    finishPress();
  });
}

armPressHold();

/** Where the cursor is, for a field that has a name and no id. */
function fieldPlace(el) {
  if (!el || el.id || !el.name || !el.form) return null;
  const same = [...el.form.elements].filter((row) => row.name === el.name);
  return { key: formKeepKey(el.form), name: el.name, at: same.indexOf(el), end: el.selectionEnd };
}

function fieldAt(root, place) {
  if (!place) return null;
  const form = [...root.querySelectorAll("form")].find((row) => formKeepKey(row) === place.key);
  return form ? [...form.elements].filter((row) => row.name === place.name)[place.at] || null : null;
}

function render() {
  // A redraw between press and release drops the click and says nothing.
  if (pressDown()) {
    renderAfterPress = true;
    return;
  }
  renderAfterPress = false;
  savedSiteDraft();
  savedPostDraft();
  savedMeetingDraft();
  readTour();
  if (S.fieldError && S.error !== S.fieldShown) {
    S.fieldError = "";
    S.fieldPlace = false;
  }
  const touring = touringNow();
  if (S.screen === "terms") termsSize();
  if (S.screen === "app" && !touring) ensureSampleLogin();
  const view = touring ? tourView(S, S.tour) : S;
  if (document.documentElement) {
    if (touring) document.documentElement.dataset.tour = "1";
    else delete document.documentElement.dataset.tour;
  }
  const active = document.activeElement;
  const focusId = active && active.id;
  const asked = S.focusAction || "";
  const focusAction = (active && active.getAttribute && active.getAttribute("data-action")) || asked;
  const wasButton = !!(active && active.tagName === "BUTTON");
  const focusHeading = !!S.focusHeading;
  S.focusAction = "";
  S.focusHeading = false;
  const pos = active && active.selectionStart;
  const app = document.getElementById("app");
  if (!app) return;
  handOverChosenFiles(app);
  const kept = snapshotTyped();
  const typing = fieldPlace(active);
  app.innerHTML = renderScreen(view) + overlayHTML(touring ? view : S);
  watchFileFields(app);
  // The fresh id is part of the form key. Stamp it before the typed text is put back,
  // or a new note looks like a different form and the text is dropped.
  stampOpenIds(app);
  baselineFields(app);
  blankUnsavedBill(app);
  restoreTyped(app, kept);
  S.paperShown = showPaper(app, (id) => {
    const bytes = S.paperBytes && S.paperBytes[id];
    if (bytes) {
      const row = (S.paperCards || []).concat(S.paperDeleted || []).find((item) => item && item.id === id);
      return { name: (row && row.name) || "Paper", data: bytes };
    }
    return ((view.docs && view.docs.files) || []).find((row) => row.id === id);
  });
  bindPaperDrop(app);
  bindPaperFind(app);
  paintPaperHits();
  paintedEpoch = formEpoch;
  captureDrawn(app);
  if (S.screen === "wait") armWaitPoll();
  const bar = document.getElementById("rekey-bar");
  if (bar) bar.style.width = `${S.progress || 0}%`;
  let restored = false;
  if (focusId && !asked) {
    const el = document.getElementById(focusId);
    if (el) {
      el.focus();
      restored = true;
      if (typeof pos === "number" && el.setSelectionRange) {
        try { el.setSelectionRange(pos, pos); } catch { /* number inputs */ }
      }
    }
  }
  if (!restored && !asked) {
    const el = fieldAt(app, typing);
    if (el) {
      el.focus();
      restored = true;
      if (typeof pos === "number" && el.setSelectionRange) {
        try { el.setSelectionRange(pos, typing.end); } catch { /* number inputs */ }
      }
    }
  }
  if (!restored && focusAction) {
    let matches = [];
    try {
      matches = [...app.querySelectorAll(`[data-action="${CSS.escape(focusAction)}"]`)];
    } catch { matches = []; }
    if (matches.length === 1) {
      matches[0].focus();
      restored = true;
    }
  }
  if (!restored && (wasButton || focusHeading || asked) && S.screen === "app") {
    const heading = app.querySelector(".topbar h1");
    if (heading) {
      heading.tabIndex = -1;
      try { heading.focus({ preventScroll: true }); } catch { heading.focus(); }
    }
  }
  if (S.alertFocus) {
    let node = null;
    try {
      node = app.querySelector(`[data-alert-id="${CSS.escape(String(S.alertFocus))}"]`);
    } catch { node = null; }
    if (node && node.scrollIntoView) {
      node.scrollIntoView({ block: "nearest" });
      S.alertFocus = "";
    }
  }
  if (!touring && S.screen === "app" && S.page === "dashboard") requestAnimationFrame(fitDashRows);
  decorateMotion(app);
  armPaymentPins(app);
  if (touring) applyTour(app, tourStep(S.tour));
  else placeWalletHelp(app);
  if (S.fieldError) {
    invalidField(app, S.fieldError, S.fieldPlace ? true : "keep");
    S.fieldPlace = false;
  }
  holdBusyControl();
}

function importRowId(group, place, prefix) {
  return clientRecordId(
    { dataset: { action: "import", group: String(group), place: String(place) } },
    prefix || group,
    "",
  );
}

function releaseImportRow(group, place, prefix) {
  releaseFreshId(
    { dataset: { action: "import", group: String(group), place: String(place) } },
    prefix || group,
  );
}

function formImportPlace(result) {
  if (result && result.id) return String(result.id);
  if (result && result.importPlace) return String(result.importPlace);
  const next = String((S.formPlaces = (S.formPlaces || 0) + 1));
  if (result) result.importPlace = next;
  return next;
}

function idFromControl(el, prefix) {
  const stem = (el && el.dataset && el.dataset.newPrefix) || prefix || "row";
  const known = el && el.dataset && String(el.dataset.id || "").trim();
  return clientRecordId(el, stem, known);
}

function releaseStampedId(el, prefix) {
  const stem = (el && el.dataset && (el.dataset.newPrefix || prefix)) || prefix || "";
  const fresh = el && el.dataset && el.dataset.freshId;
  releaseFreshId(el, stem);
  if (!el || !el.dataset || !fresh || el.dataset.id !== fresh) return;
  delete el.dataset.id;
  delete el.dataset.recordId;
}

function stampOpenIds(root) {
  if (!root || typeof root.querySelectorAll !== "function") return;
  for (const button of root.querySelectorAll("button[data-new-prefix]")) {
    const prefix = button.dataset.newPrefix || "";
    if (!prefix || button.dataset.id) continue;
    const id = clientRecordId(button, prefix, "");
    button.dataset.id = id;
    button.dataset.recordId = id;
  }
}

function holdBusyControl() {
  const root = typeof document !== "undefined" ? document.documentElement : null;
  const name = root && root.dataset ? root.dataset.actionBusy : "";
  if (!name || typeof document.querySelector !== "function") return;
  const escape = globalThis.CSS && typeof CSS.escape === "function" ? CSS.escape : (value) => String(value);
  let node = null;
  try {
    node = document.querySelector(`[data-action="${escape(name)}"]`);
  } catch {
    node = null;
  }
  if (!node) return;
  node.dataset.busy = "1";
  if (typeof node.setAttribute === "function") {
    node.setAttribute("aria-busy", "true");
    node.setAttribute("aria-pressed", "true");
  }
  node.disabled = true;
}

let pressedAction = "";

function noteWalletNeed(error) {
  if (!error || error.code !== "need-wallet") return false;
  S.busy = "";
  S.error = "";
  S.errorLink = "";
  S.walletHelp = pressedAction || "*";
  return true;
}

function placeWalletHelp(app) {
  if (!S.walletHelp || !app) return;
  const gate = app.querySelector(".work-gate");
  if (gate) gate.classList.add("wallet-open");
  const help = document.createElement("div");
  help.id = "wallet-help";
  help.className = "wallet-help";
  help.setAttribute("role", "status");
  help.innerHTML = walletHelpBody(S);
  let button = null;
  const action = String(S.walletHelp);
  if (action !== "*") {
    try {
      const nodes = [...app.querySelectorAll(`[data-action="${CSS.escape(action)}"]`)];
      button = nodes.find((node) => node.getClientRects().length) || nodes[0] || null;
    } catch { button = null; }
  }
  const anchor = (button && (button.closest(".row") || button)) || null;
  if (anchor && anchor.parentNode) anchor.insertAdjacentElement("afterend", help);
  else app.prepend(help);
  if (help.scrollIntoView) help.scrollIntoView({ block: "nearest" });
}

function armPaymentPins(root) {
  root.querySelectorAll('input[name="pin"], input[name="payment_pin"], input[name="pay_pin"], input[name="login_pin"]').forEach((input) => {
    const row = input.closest(".row");
    const box = row && row.querySelector("button") ? row : (input.closest("form") || input.parentElement);
    if (!box) return;
    const sync = () => holdPaymentPin(box, input);
    input.addEventListener("input", sync);
    sync();
  });
}

function holdPaymentPin(box, input) {
  const typed = String(input.value || "");
  const optional = input.dataset.pin === "optional";
  let short = false;
  box.querySelectorAll("button").forEach((button) => {
    const action = button.dataset.action || "";
    if (action.startsWith("cancel")) return;
    if (action === "pay-confirm" || action === "autopay-confirm") {
      const ready = button.dataset.sheetReady !== "no";
      const state = paymentConfirmState(ready, typed, button.dataset.mismatch || "");
      button.disabled = !state.on;
      const hint = box.querySelector("[data-confirm-hint]");
      if (hint) hint.textContent = state.line;
      return;
    }
    if (button.dataset.sends !== "pin") return;
    const off = pinSendHeld(true, typed, optional);
    button.disabled = off;
    if (off) short = true;
  });
  let note = box.querySelector("[data-pin-hold]");
  if (short) {
    if (!note) {
      note = document.createElement("p");
      note.dataset.pinHold = "1";
      note.className = "fine";
      box.appendChild(note);
    }
    note.textContent = "Enter the PIN. This stays off until it has 4 digits.";
  } else if (note) {
    note.remove();
  }
}

function fitDashRows() {
  if (S.screen !== "app" || S.page !== "dashboard") return;
  const card = document.querySelector(".dash-bills");
  if (!card) return;
  const rows = [...card.querySelectorAll("tbody tr")];
  const row = rows[0];
  const title = card.querySelector("h2");
  const head = card.querySelector("thead");
  const style = getComputedStyle(card);
  const pad = (parseFloat(style.paddingTop) || 0) + (parseFloat(style.paddingBottom) || 0);
  const titleBox = title ? title.getBoundingClientRect().height : 0;
  const titleStyle = title ? getComputedStyle(title) : null;
  const titleM = titleStyle ? (parseFloat(titleStyle.marginTop) || 0) + (parseFloat(titleStyle.marginBottom) || 0) : 0;
  const headH = head ? head.getBoundingClientRect().height : 0;
  const rowH = Math.max(row ? row.getBoundingClientRect().height : 36, 28);
  const room = card.clientHeight - pad - titleBox - titleM - headH;
  let next = Math.max(1, Math.floor(room / rowH));
  const over = card.scrollHeight - card.clientHeight;
  if (over > 1 && rows.length) next = Math.max(1, rows.length - Math.max(1, Math.ceil(over / rowH)));
  const showingAll = rows.length < (S.dashLimit || rows.length);
  if (over <= 1 && (next <= rows.length || showingAll)) {
    S.dashPasses = 0;
    return;
  }
  if (next === S.dashLimit) {
    S.dashPasses = 0;
    return;
  }
  if ((S.dashPasses || 0) > 5) return;
  S.dashPasses = (S.dashPasses || 0) + 1;
  S.dashLimit = next;
  render();
}

async function call(path, options) {
  const res = await api(path, options);
  if (!res.ok) {
    const detail = res.data && res.data.detail;
    if (res.status === 403 && detail === "removed") {
      const profile = S.docs && S.docs.profile;
      const named = profile && (profile.dba || profile.legal_name || profile.name);
      const company = String(named || storedDeskName() || "that company");
      setToken("");
      await wipeSession();
      S.screen = "landing";
      S.error = "You were removed from " + company + ". Sign in again.";
      render();
      const error = new Error(S.error);
      error.status = 403;
      error.removed = true;
      throw error;
    }
    const problem = plainProblem(res.status, res.data);
    if (problem) {
      if (problem.detail) console.error(problem.detail);
      const error = new Error(problem.message);
      error.status = res.status;
      error.serverProblem = true;
      error.detail = problem.detail;
      throw error;
    }
    const message = typeof detail === "string" ? detail : (detail && detail.message) || "The request failed.";
    const error = new Error(message);
    error.alerts = detail && detail.alerts;
    error.detail = detail;
    error.cap = detail && typeof detail === "object" ? detail.cap : null;
    error.field = res.data && typeof res.data.field === "string" ? res.data.field : "";
    error.status = res.status;
    throw error;
  }
  return res.data;
}

function capPlace(action) {
  if (action === "pay-now" || action === "pay-chrome" || action === "pay-agent-lcai") return "pay";
  if (action === "ask-send") return "ask";
  if (action === "fill-form" || action === "form-submit" || action === "form-answers") return "form";
  if (action === "report-take") return "summary";
  if (action === "autopay-check") return "autopay";
  return "page";
}

function holdCap(message, where, cap) {
  const field = readCap(cap);
  if (!field) return false;
  const text = capSentence(field);
  S.capNote = text;
  S.capWhere = where || capPlace(pressedAction);
  S.capField = field;
  S.busy = "";
  speakStatus(text);
  return true;
}

function releaseCap(where) {
  if (!S.capNote && !S.capField) return;
  if (!where || S.capWhere === where) {
    S.capNote = "";
    S.capWhere = "";
    S.capField = null;
  }
}

const pressing = new Set();

function pressKey(el) {
  const data = (el && el.dataset) || {};
  return Object.keys(data).sort().map((key) => `${key}=${data[key] ?? ""}`).join("\n");
}

function guard(fn) {
  return async (el, ev) => {
    const key = pressKey(el);
    if (pressing.has(key)) return;
    pressing.add(key);
    if (el && typeof el.setAttribute === "function") el.setAttribute("aria-pressed", "true");
    pressedAction = (el && el.dataset && el.dataset.action) || "";
    S.walletHelp = "";
    try {
      await fn(el, ev);
      if (S.pinAsk && S.pinAsk.pending && !S.error) {
        S.pinAsk = null;
        render();
      }
    } catch (error) {
      const quiet = browserErrorText(error);
      if (quiet === "") return;
      if (error && error.removed) return;
      if (quiet) {
        S.busy = "";
        S.fieldError = "";
        S.fieldShown = "";
        S.fieldPlace = false;
        S.error = quiet;
        S.errorLink = "";
        render();
        return;
      }
      if (noteWalletNeed(error)) {
        render();
        return;
      }
      if (error && error.status === 401) {
        S.busy = "";
        S.error = error.message || "Sign in again to continue.";
        render();
        return;
      }
      if (error && error.status === 429) {
        S.busy = "";
        const message = error.message || "Too many requests.";
        if (holdCap(message, "", error && error.cap)) {
          if (windowOpen(S)) S.error = message;
          render();
          return;
        }
        if (windowOpen(S)) {
          S.error = message;
          render();
          return;
        }
        showCatching(true, message);
        return;
      }
      if (error && error.status === 0) {
        S.busy = "";
        if (error.serverProblem) {
          S.fieldError = "";
          S.fieldShown = "";
          S.fieldPlace = false;
          S.error = error.message;
          S.errorLink = "";
        }
        noteReach(false);
        if (error.serverProblem && S.screen === "app") render();
        return;
      }
      if (error && error.handled) {
        S.busy = "";
        S.fieldError = "";
        S.fieldShown = "";
        S.fieldPlace = false;
        if (!S.error) S.error = error.message || "That step did not finish.";
        render();
        return;
      }
      if (error && error.status === 422) {
        S.busy = "";
        S.progressOpen = false;
        const alias = typeof FIELD_ALIAS !== "undefined" ? FIELD_ALIAS[error.field] : "";
        const named = invalidField((el && el.form) || document.getElementById("app"), alias || error.field, false);
        S.errorLink = "";
        S.error = named.text;
        S.fieldShown = named.text;
        S.fieldError = named.named ? String(error.field || "") : "";
        S.fieldPlace = named.named;
        render();
        return;
      }
      S.busy = "";
      S.progressOpen = false;
      S.fieldError = "";
      S.fieldShown = "";
      S.fieldPlace = false;
      S.error = error.message || "Something went wrong.";
      S.errorLink = /check it first/.test(S.error) ? "#/alerts" : "";
      render();
    } finally {
      pressing.delete(key);
      if (el && typeof el.removeAttribute === "function") el.removeAttribute("aria-pressed");
    }
  };
}

function payBusy() {
  return !!(S.payRunId && S.payRun && !PAY_DONE.has(S.payRun.status));
}

function autopayBusy() {
  return !!(S.autopayRun && S.autopayRun.id && !AUTOPAY_DONE.has(S.autopayRun.status));
}

function bumpIdle() {
  clearTimeout(S.idleTimer);
  if (S.screen !== "app" || S.pinAsk || payBusy() || autopayBusy()) return;
  const minutes = (S.me && S.me.idle_minutes) || (S.config && S.config.idle_minutes) || 5;
  S.idleTimer = setTimeout(() => { lockScreen("the screen locked"); }, minutes * 60 * 1000);
}

export async function lockScreen(reason) {
  if (S.screen !== "app") return;
  const waiting = sharePending().length > 0;
  const gen = deskGen;
  haltDeskTimers();
  const stoppingAutopay = !payBusy() && autopayBusy();
  const runId = payBusy() ? S.payRunId : (stoppingAutopay ? S.autopayRun.id : "");
  if (runId) {
    try {
      await call(`/api/runs/${encodeURIComponent(runId)}/stop`, { method: "POST", body: { reason } });
    } catch { /* unlocking still locks the screen */ }
  }
  if (S.screen !== "app" || deskGen !== gen) return;
  const token = getToken();
  const stay = !!S.stay;
  const me = S.me ? { ...S.me } : {};
  const exp = S.sessionExp;
  await wipeSession();
  if (deskGen !== gen + 1) return;
  if (token) setToken(token, stay);
  S.me = me;
  S.stay = stay;
  S.sessionExp = exp;
  if (stay && exp) {
    try { localStorage.setItem("ab.exp", String(exp)); } catch { /* private mode */ }
  }
  armStayWarning();
  S.screen = "lock";
  S.lockShare = waiting;
  S.error = "";
  S.busy = "";
  render();
}

let deskSnap = "";
let shareSig = "";
let shareBusy = false;
const SHARE_MISSED = "The company key was not shared.";
const SHARE_WAITING = "A new approver has not set up a key yet.";

export function samePaymentPin(known) {
  const pin = String(known || "").trim();
  return /^\d{4,12}$/.test(pin) ? pin : "";
}

export function anchorCredential(proof, knownPin) {
  const ready = String(proof || "").trim();
  if (ready) return { proof: ready, pin: "" };
  return { proof: "", pin: samePaymentPin(knownPin) };
}

function holdAnchorProof(row) {
  const proof = row && row.anchor_proof ? String(row.anchor_proof) : "";
  if (proof) S.anchorProof = proof;
  if (row && Object.prototype.hasOwnProperty.call(row, "anchor_proof")) delete row.anchor_proof;
}

function takePaidPin() {
  const pin = samePaymentPin(S.payPin);
  S.payPin = "";
  return pin;
}

function askPin(reason) {
  return new Promise((resolve) => {
    S.pinAsk = { resolve, reason: reason || "" };
    bumpIdle();
    render();
  });
}

function captureDesk() {
  deskSnap = JSON.stringify({
    a: (S.docs.alerts || []).map((row) => [row.id, row.status || "", row.snooze_until || ""]),
    s: (S.security || []).map((row) => [row.id, row.status || "", row.severity || "", row.rule || "", row.vendor_id || ""]),
    b: S.browserStatus || "",
    k: S.blocked || [],
    m: (S.messages || []).map((row) => [row.id, row.rev, row.deleted ? 1 : 0]),
    w: S.budgetWarning || "",
  });
}

function demoSampleUser(username) {
  return username === "demo-bakery" || username === "demo-2fa";
}

function ensureSampleLogin() {
  if (!S.config || S.config.mode !== "demo" || !S.docs) return;
  if (!Array.isArray(S.docs.logins)) S.docs.logins = [];
  const rows = S.docs.logins;
  const site = S.config.sample_biller_url || "";
  for (const login of sampleCompany().logins) {
    if (!login.sample) continue;
    if (rows.some((row) => row.id === login.id)) continue;
    rows.push({ ...login, site: login.site || site });
  }
}

async function ensureSampleDirectory() {
  if (!S.config || S.config.mode !== "demo" || !S.bdk || S.me.effective_role !== "owner") return;
  const company = sampleCompany();
  const site = (S.config && S.config.sample_biller_url) || "";
  const have = new Set([...(S.docs.contacts || []), ...(S.docs.sites || [])].map((row) => row.id));
  for (const person of company.contacts || []) {
    if (have.has(person.id)) continue;
    try {
      await saveNew("contact", person);
      S.docs.contacts.push(person);
    } catch { /* the desk still opens */ }
  }
  for (const row of company.sites || []) {
    if (have.has(row.id)) continue;
    const next = { ...row };
    if (next.sample && site) next.url = site;
    try {
      await saveNew("site", next);
      S.docs.sites.push(next);
    } catch { /* the desk still opens */ }
  }
}

async function openNamed(hash, token) {
  if (S.screen === "app" && S.bdk) {
    if ((location.hash || "") !== hash) location.hash = hash;
    else render();
    return;
  }
  sessionStorage.setItem("ab.looked", "1");
  if (!S.privateKey) {
    S.setupAfterVault = token;
    S.screen = "vault";
    render();
    return;
  }
  if (!S.me.pin_set || !S.me.has_bdk) {
    S.setupAfterVault = token;
    S.screen = S.me.pin_set ? "device" : "pins";
    render();
    return;
  }
  location.hash = hash;
  await openDesk();
}

async function openContacts() {
  return openNamed("#/contacts", "contacts");
}

async function openPolicies() {
  return openNamed("#/policies", "policies");
}

async function openMessages() {
  return openNamed("#/messages", "messages");
}

async function applyMessages(data) {
  if (!S.bdk || !data) return;
  const prior = new Map((S.messages || []).map((row) => [row.id, row]));
  const opened = [];
  for (const row of data.messages || []) {
    const had = prior.get(row.id);
    if (had && had.text && had.ciphertext === row.ciphertext && had.copy_cipher === (row.copy_cipher || "")) {
      opened.push({ ...had, ...row, text: had.text });
      continue;
    }
    const copy = { ...row, text: "" };
    try {
      if (row.channel === "team" && row.ciphertext) copy.text = await openTeam(S.bdk, row);
      if (row.channel === "direct" && S.privateKey) {
        const mine = row.sender_id === S.me.member_id;
        const otherId = mine ? row.recipient_id : row.sender_id;
        const other = (S.team || []).find((person) => person.id === otherId);
        const pubB64 = mine ? S.publicB64 : (other && other.public_key);
        if (pubB64) copy.text = await openDirect(S.privateKey, await importPublic(pubB64), mine, row);
      }
    } catch { /* leave the row locked */ }
    opened.push(copy);
  }
  S.messages = opened;
  const read = new Set(JSON.parse(sessionStorage.getItem("ab.messageRead") || "[]"));
  S.messageUnread = unreadCount(opened, read, (S.me && S.me.message_mute) || []);
}

async function loadMessages() {
  if (!S.bdk) return;
  await applyMessages(await call("/api/messages?limit=200"));
}

async function ensureSampleMessages() {
  if (!S.config || S.config.mode !== "demo" || !S.bdk || S.me.effective_role !== "owner") return;
  if ((S.messages || []).some((row) => row.channel === "team")) return;
  try {
    const hello = await sealTeam(S.bdk, "Welcome to the sample bakery team channel.");
    const next = await sealTeam(S.bdk, "Bills stay on this list until someone approves them.");
    await call("/api/messages", { method: "POST", body: { channel: "team", iv: hello.iv, ciphertext: hello.ciphertext } });
    await call("/api/messages", { method: "POST", body: { channel: "team", iv: next.iv, ciphertext: next.ciphertext } });
    await loadMessages();
  } catch { /* the desk still opens */ }
}

async function sendMessage(form) {
  const text = String(new FormData(form).get("text") || "").trim().slice(0, 2000);
  if (!text || !S.bdk || !S.privateKey) return;
  const thread = S.messageThread || "team";
  let body;
  if (thread === "team") {
    const packed = await sealTeam(S.bdk, text);
    body = { channel: "team", iv: packed.iv, ciphertext: packed.ciphertext };
  } else {
    const person = (S.team || []).find((row) => row.id === thread);
    if (!person || !person.public_key) {
      S.error = "That teammate has no key yet.";
      render();
      return;
    }
    const packed = await sealDirect(
      S.privateKey,
      await importPublic(S.publicB64),
      await importPublic(person.public_key),
      text,
    );
    body = { channel: "direct", recipient_id: person.id, ...packed };
  }
  await call("/api/messages", { method: "POST", body });
  await loadMessages();
  render();
}

async function deleteMessage(el) {
  await call(`/api/messages/${encodeURIComponent(el.dataset.id)}`, { method: "DELETE" });
  await loadMessages();
  render();
}

async function saveMessageMute(form) {
  const muted = new FormData(form).getAll("mute");
  const saved = await call("/api/settings/notifications", { method: "POST", body: { muted } });
  S.me.message_mute = (saved && saved.muted) || muted;
  await loadMessages();
  told("Saved");
}

function billsForAsk() {
  return (S.docs.bills || []).map((bill) => {
    const vendor = (S.docs.vendors || []).find((row) => row.id === bill.vendor_id);
    return { ...bill, vendor_name: (vendor && (vendor.legal_name || vendor.dba)) || "" };
  });
}

function businessToday() {
  const zone = calendarZone();
  return { zone, today: todayInZone(zone) };
}

function calendarZone() {
  return (S.docs.profile && S.docs.profile.timezone) || browserZone();
}

let thinkingTimer = null;

function stopThinkingClock() {
  if (thinkingTimer) clearInterval(thinkingTimer);
  thinkingTimer = null;
}

function paintThinkingSeconds() {
  const node = document.querySelector("[data-ai-seconds]");
  if (node) node.textContent = `(${S.aiElapsed}s)`;
}

function showThinking(sentence) {
  S.aiThinking = sentence || THINKING;
  if (thinkingTimer) return;
  S.aiElapsed = 0;
  const started = Date.now();
  const tick = () => {
    S.aiElapsed = thinkingElapsed(started, Date.now());
    paintThinkingSeconds();
  };
  render();
  tick();
  thinkingTimer = setInterval(tick, 1000);
  if (thinkingTimer.unref) thinkingTimer.unref();
}

function tickThinking(elapsed) {
  const shown = Math.max(Number(S.aiElapsed) || 0, Math.floor(Number(elapsed) || 0));
  S.aiElapsed = shown;
  paintThinkingSeconds();
}

function helpForAsk(text) {
  const sentence = settingsTabSentence();
  const source = String(text || "");
  if (!source.includes("## Settings")) return `${source}\n\n## Settings\n\n${sentence}\n`;
  return source.replace(/## Settings\n\n[\s\S]*?(?=\n## |$)/, `## Settings\n\n${sentence}\n`);
}

const INTERRUPT_LINE = "Interrupted. Nothing was answered.";

function jobInterrupted(result) {
  return !!(result && result.interrupted === true);
}
const MISSING_LINE = "That record is not on the desk.";
const jobWatch = new Set();
const placedJobs = new Set();
const paperByBill = new Map();
let adoptFlight = null;
let replaceJobId = "";
let pageMoved = false;
let missingId = "";

export async function sealWork(kind, id, typed) {
  return jobNote(kind, id, typed);
}

async function jobNote(kind, id, typed) {
  if (!S.bdk) return null;
  try {
    return await encryptJson(S.bdk, {
      kind: String(kind || ""),
      id: String(id || ""),
      typed: String(typed || "").slice(0, 500),
    });
  } catch {
    return null;
  }
}

async function openWork(note) {
  const iv = note && typeof note.iv === "string" ? note.iv : "";
  const cipher = note && typeof note.ciphertext === "string" ? note.ciphertext : "";
  if (!iv || !cipher || !S.bdk) return null;
  try {
    const work = await decryptJson(S.bdk, iv, cipher);
    if (!work || typeof work !== "object") return null;
    return {
      kind: String(work.kind || ""),
      id: String(work.id || ""),
      typed: String(work.typed || "").slice(0, 500),
    };
  } catch {
    return null;
  }
}

function noteJob(id) {
  if (id) jobWatch.add(String(id));
}

function payJobKind(kind) {
  const text = String(kind || "");
  return text === "pay" || text === "check_payment" || text.startsWith("autopay");
}

function billById(id) {
  const want = String(id || "");
  if (!want) return null;
  return (S.docs.drafts || []).find((row) => row && row.id === want)
    || (S.docs.bills || []).find((row) => row && row.id === want)
    || null;
}

function sayMissing(id) {
  missingId = String(id || "missing");
  paintOpenJobs();
}

async function markJobSaved(jobId) {
  if (!jobId) return;
  try {
    await call(`/api/ai-jobs/${encodeURIComponent(jobId)}/saved`, { method: "POST", body: {} });
  } catch { /* a later page can still save it */ }
}

async function placeBillRead(billId, result) {
  const bill = billById(billId);
  if (!bill) return "missing";
  let paper = paperByBill.get(bill.id) || "";
  if (!paper) {
    try {
      const bytes = bytesFromKeptFile(bill.file_id);
      if (bytes) {
        const read = await readPaper(bytes, bill.file_name || "Paper");
        paper = (read.pages || []).map((page) => (page && page.text) || "").join("\n");
      }
    } catch { /* settle says the paper could not be read */ }
  }
  await settleIntake(bill, paper, result);
  return true;
}

async function placeWork(work, result) {
  const kind = String((work && work.kind) || "");
  const id = String((work && work.id) || "");
  const saved = result || {};
  if (kind === "ask") {
    S.askOpen = true;
    try { storeAskAnswer(saved, (work && work.typed) || "", S.docs, saved.passages); } catch { /* the banner still carries the words */ }
    return true;
  }
  if (kind === "bill") return placeBillRead(id, saved);
  if (kind === "bank") {
    if (S.reconcileWork) S.reconcileWork.suggestion = String(saved.sentence || saved.text || "").slice(0, 500);
    return true;
  }
  if (kind === "site") {
    if (id && !helperById(id)) return "missing";
    const line = String(saved.new_words || saved.text || "");
    if (line) S.siteNew = line.slice(0, 2000);
    return true;
  }
  if (kind === "post") {
    if (id && !helperById(id)) return "missing";
    const line = String(saved.text || "");
    if (line) S.postText = line.slice(0, 2000);
    return true;
  }
  if (kind === "briefing") {
    if (!S.briefing || typeof S.briefing !== "object") S.briefing = {};
    S.briefing.summary = String(saved.text || "");
    if (S.openReport) S.reportText = String(saved.text || "");
    return true;
  }
  if (kind === "review") {
    S.reportText = String(saved.text || "");
    return true;
  }
  if (kind === "office") {
    const unsure = !(saved.mapping && saved.mapping.sure);
    S.officeMessage = saved.ok === false ? (saved.text || "Betty isn't sure.") : (unsure ? "Betty isn't sure." : "");
    return true;
  }
  if (kind === "site_words") {
    const failed = saved.ok === false;
    const words = String(saved.words || (failed ? "The word check was not run." : (S.siteReport && S.siteReport.words) || ""));
    storeSiteReport({
      ...(S.siteReport || {}),
      ...saved,
      words,
      word_job: "",
      ai_job: "",
    });
    return true;
  }
  if (kind === "model-check") {
    S.modelMessage = String(saved.message || saved.text || "");
    return true;
  }
  if (kind === "key-test") {
    S.keyMessage = String(saved.message || saved.text || "");
    return true;
  }
  return true;
}

async function showInterrupt(id, work, result) {
  const jobId = String(id || "");
  const kind = String((work && work.kind) || "");
  const record = String((work && work.id) || "");
  const line = String((result && result.text) || INTERRUPT_LINE);
  if (kind === "bill" && record) {
    const bill = billById(record);
    if (bill) {
      try { await markIntakeUnread(bill, line); } catch { /* the sentence stays on the banner */ }
    }
  }
  let entry = (S.openJobs || []).find((row) => row.id === jobId);
  if (!entry) {
    entry = { id: jobId, kind, work: work || null, typed: "", resultText: "", retry: false };
    S.openJobs = (S.openJobs || []).concat(entry);
  }
  entry.work = work || entry.work || null;
  entry.typed = (work && work.typed) || entry.typed || "";
  entry.resultText = line;
  entry.interrupted = true;
  entry.retry = !!(work && work.kind && kind !== "bill");
  paintOpenJobs();
}

async function placeFinished(jobId, work, result) {
  const id = String(jobId || "");
  if (!id || placedJobs.has(id)) return;
  if (!result || result.taken || takenResult(result)) {
    placedJobs.add(id);
    dropOpenJob(id);
    return;
  }
  if (jobInterrupted(result)) {
    await showInterrupt(id, work, result);
    return;
  }
  placedJobs.add(id);
  const placed = await placeWork(work, result);
  render();
  await markJobSaved(id);
  dropOpenJob(id);
  if (placed === "missing") sayMissing((work && work.id) || id);
}

async function openEntry(job) {
  const work = await openWork(job && job.note);
  return {
    id: String(job.id || ""),
    kind: String(job.kind || ""),
    work,
    typed: work ? work.typed : "",
    resultText: "",
    retry: false,
  };
}

function paintOpenJobs() {
  const visible = (S.openJobs || []).filter((job) => job && job.id);
  if (!visible.length) {
    S.heldJob = missingId ? { id: missingId, kind: "", line: MISSING_LINE, typed: "", retry: false, work: null } : null;
    render();
    return;
  }
  const interrupted = visible.find((job) => job.interrupted);
  const retryJob = visible.find((job) => job.retry);
  const lead = interrupted || visible[0];
  S.heldJob = {
    id: lead.id,
    kind: lead.kind,
    line: lead.resultText || "Betty is still working.",
    typed: visible.map((job) => job.typed).filter(Boolean).join(" "),
    also: missingId ? MISSING_LINE : "",
    retry: !!(retryJob && retryJob.retry),
    work: (retryJob || lead).work || null,
  };
  render();
}

function dropOpenJob(id) {
  S.openJobs = (S.openJobs || []).filter((job) => job.id !== id);
  paintOpenJobs();
}

async function placeOpenJob(job) {
  let result;
  try {
    result = await pollAiJob(job.id, call, tickThinking);
  } catch {
    return;
  }
  const entry = (S.openJobs || []).find((row) => row.id === job.id);
  if (!entry) return;
  await placeFinished(job.id, entry.work, result);
}

async function adoptOpenNow(steer, hash, savedPlace) {
  await resumeOpenForm();
  if (S.screen === "app") {
    const listed = (S.runs || []).filter((row) => row && OPEN_RUN.has(row.status));
    if (listed.length) {
      const full = [];
      for (const row of listed) {
        if (row.intent || row.review) {
          full.push(row);
          continue;
        }
        try {
          full.push(await call(`/api/runs/${encodeURIComponent(row.id)}`));
        } catch {
          full.push(row);
        }
      }
      const plan = runsToWatch(full);
      if (plan.pay && S.payRunId !== plan.pay.id) watchRun(plan.pay);
      if (plan.autopay && (!S.autopayRun || S.autopayRun.id !== plan.autopay.id)) watchRun(plan.autopay, "autopay");
      for (const row of full) S.runs = mergeRunRow(S.runs, row);
      const back = steer ? returnBill(plan.pay, S.me && S.me.wallet, hash, savedPlace) : "";
      if (back && !pageMoved && (location.hash || "") !== back) {
        location.hash = back;
        pageMoved = true;
      }
      if (!pollBlocked(pollHold())) render();
    }
  }
  const form = S.formRun;
  const morningOpen = !steer && ((location.hash || "") === "#/briefing" || (location.hash || "") === "#/approvals");
  if (!pageMoved && !morningOpen && form && form.id && (form.status === "running" || form.status === "needs_you" || form.status === "confirm")) {
    const here = location.hash || "";
    if (!here.startsWith("#/bill/") && here !== "#/forms") {
      location.hash = "#/forms";
      pageMoved = true;
    }
  }
  let jobs = [];
  try {
    const row = await call("/api/ai-jobs/open");
    jobs = (row && row.jobs) || [];
  } catch {
    return;
  }
  const open = jobs.filter((job) => job && job.id && !jobWatch.has(job.id) && !payJobKind(job.kind) && job.kind !== "form");
  if (!open.length) return;
  open.forEach((job) => noteJob(job.id));
  const known = new Set((S.openJobs || []).map((job) => job.id));
  const entries = [];
  for (const job of open) {
    if (known.has(job.id)) continue;
    entries.push(await openEntry(job));
  }
  if (!entries.length) return;
  S.openJobs = (S.openJobs || []).concat(entries);
  missingId = "";
  paintOpenJobs();
  await Promise.all(entries.map((job) => placeOpenJob(job)));
}

function adoptOpenRuns(steer, hash, savedPlace) {
  const next = (adoptFlight || Promise.resolve()).then(() => adoptOpenNow(steer, hash, savedPlace));
  adoptFlight = next.catch(() => {});
  return next;
}

function adoptOpenWork() {
  return adoptOpenRuns(false, location.hash || "", "");
}

async function retryHeldJob() {
  const job = S.heldJob;
  const work = job && job.work;
  if (!job || !job.retry || !work || !work.kind) return;
  replaceJobId = job.id;
  missingId = "";
  S.heldJob = null;
  render();
  if (work.kind === "ask") {
    const form = document.createElement("form");
    const input = document.createElement("input");
    input.name = "question";
    input.value = work.typed || "";
    form.append(input);
    await sendAsk(form);
    return;
  }
  if (work.kind === "bill") {
    await readDraftAgain({ dataset: { id: work.id } });
    return;
  }
  if (work.kind === "bank") {
    await reconcileSuggest();
    return;
  }
  if (work.kind === "site") {
    location.hash = `#/helpers/${encodeURIComponent(work.id)}`;
    syncHash();
    S.siteChange = work.typed || "";
    S.siteOld = "";
    S.siteNew = "";
    await makeSiteDraft(null);
    return;
  }
  if (work.kind === "post") {
    location.hash = `#/helpers/${encodeURIComponent(work.id)}`;
    syncHash();
    S.postRequest = work.typed || "";
    S.postText = "";
    await makePostDraft(null);
    return;
  }
  if (work.kind === "briefing") {
    S.briefingAsked = false;
    await prepareBriefing();
    return;
  }
  if (work.kind === "review") {
    await reportTake();
    return;
  }
  if (work.kind === "office") await mapNextOffice();
}

async function billReadOpen() {
  try {
    const row = await call("/api/ai-jobs/open");
    return ((row && row.jobs) || []).some((job) => job && job.kind === "read");
  } catch {
    return true;
  }
}

async function waitAi(posted, poll) {
  if (!posted || !posted.ai_job) return posted;
  noteJob(posted.ai_job);
  const control = { cancelled: false };
  S.aiCancel = control;
  if (!thinkingTimer) showThinking();
  try {
    const result = await (poll || pollAiJob)(posted.ai_job, call, tickThinking, control);
    if (result && result.cancelled) {
      const error = new Error("Cancelled.");
      error.handled = true;
      throw error;
    }
    if (result && result.taken) return { taken: true };
    return result;
  } finally {
    stopThinkingClock();
    S.aiThinking = "";
    S.aiCancel = null;
  }
}

async function publishReminders() {
  const items = reminderPlan(S, Date.now() / 1000);
  await call("/api/reminders", { method: "POST", body: { items } });
}

function downloadText(name, text, type) {
  const blob = new Blob([text], { type: type || "text/calendar" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  URL.revokeObjectURL(url);
}

function eventsInDays(days) {
  const start = S.today;
  const end = calAddDays(start, days);
  const out = [];
  for (const event of S.docs.events || []) {
    const until = event.repeat_until && event.repeat_until < end ? event.repeat_until : end;
    const dates = eventDays(event, start, until);
    for (const day of dates) {
      if (day >= start && day <= end) out.push({ ...event, date: day });
    }
  }
  return out;
}

function readImportTicks() {
  if (typeof document === "undefined" || !document.querySelectorAll || !Array.isArray(S.calImportOn)) return;
  const boxes = document.querySelectorAll('input[data-action="cal-import-tick"]');
  if (!boxes.length) return;
  boxes.forEach((box) => {
    const at = Number(box.dataset.at);
    if (Number.isInteger(at) && at >= 0 && at < S.calImportOn.length) S.calImportOn[at] = !!box.checked;
  });
}

function importProgress(text) {
  S.error = text;
  if (typeof document === "undefined" || !document.querySelector) return;
  const note = document.querySelector("[data-import-note]");
  if (note) note.textContent = text;
}

async function saveImported(el) {
  readImportTicks();
  const list = Array.isArray(S.calImport) ? S.calImport : [];
  const on = Array.isArray(S.calImportOn) ? S.calImportOn : [];
  const same = Array.isArray(S.calImportSame) ? S.calImportSame : [];
  const picked = [];
  let skipped = 0;
  list.forEach((event, index) => {
    if (on[index]) picked.push(index);
    else skipped += 1;
  });
  if (!picked.length) {
    S.error = "Nothing ticked. Nothing was saved.";
    render();
    return;
  }
  const failed = [];
  const failedAt = new Set();
  const savedAt = new Set();
  let saved = 0;
  for (let place = 0; place < picked.length; place += 1) {
    const index = picked[place];
    const source = list[index] || {};
    importProgress(`Saving ${place + 1} of ${picked.length}.`);
    const next = { ...source };
    delete next.id;
    if (!next.title || !/^\d{4}-\d{2}-\d{2}$/.test(String(next.date || ""))) {
      failed.push({ title: next.title || "Untitled", why: "Add a title and a date." });
      failedAt.add(index);
      continue;
    }
    next.id = clientRecordId(el, "event", "");
    try {
      await saveNew("event", next);
      releaseFreshId(el, "event");
      next.writer = String((S.me && S.me.wallet) || "").toLowerCase();
      S.docs.events = S.docs.events || [];
      S.docs.events.push(next);
      saved += 1;
      savedAt.add(index);
    } catch (error) {
      releaseFreshId(el, "event");
      failed.push({ title: next.title || "Untitled", why: (error && error.message) || "Couldn't save this event." });
      failedAt.add(index);
    }
  }
  let reminder = "";
  if (saved) {
    try {
      await publishReminders();
    } catch (error) {
      reminder = (error && error.message) || "Reminders were not updated.";
    }
  }
  const sentence = importResult(saved, failedAt.size ? 0 : skipped, failed);
  S.error = reminder ? `${sentence} ${reminder}` : sentence;
  if (!failedAt.size) {
    S.calImport = [];
    S.calImportOn = [];
    S.calImportSame = [];
  } else {
    const nextRows = [];
    const nextOn = [];
    const nextSame = [];
    list.forEach((event, index) => {
      if (savedAt.has(index)) return;
      nextRows.push(event);
      nextOn.push(!!on[index]);
      nextSame.push(!!same[index]);
    });
    S.calImport = nextRows;
    S.calImportOn = nextOn;
    S.calImportSame = nextSame;
  }
  S.calImportEdit = null;
  S.calDraft = null;
  S.calOverlap = "";
  render();
}

async function saveCalendar(el) {
  const form = el.closest("form");
  const prev = S.calDraft || {};
  const next = readEventForm(form, prev);
  if (Number.isInteger(S.calImportEdit)) {
    if (!next.title || !/^\d{4}-\d{2}-\d{2}$/.test(next.date)) {
      S.error = "Add a title and a date.";
      render();
      return;
    }
    const at = S.calImportEdit;
    const kept = { ...next, id: "" };
    if (!Array.isArray(S.calImport)) S.calImport = [];
    if (!Array.isArray(S.calImportSame)) S.calImportSame = [];
    if (!Array.isArray(S.calImportOn)) S.calImportOn = [];
    S.calImport[at] = kept;
    const stillSame = (S.docs.events || []).some((row) => sameEvent(kept, row));
    S.calImportSame[at] = stillSame;
    if (stillSame) S.calImportOn[at] = false;
    S.calImportEdit = null;
    S.calDraft = null;
    S.calOverlap = "";
    S.error = "Edit kept. Nothing is saved until you tap Save on the list.";
    render();
    return;
  }
  if (!next.title || !/^\d{4}-\d{2}-\d{2}$/.test(next.date)) {
    S.error = "Add a title and a date.";
    render();
    return;
  }
  S.calOverlap = overlapNote(S.docs.events || [], next);
  if (!next.id) {
    next.id = clientRecordId(el, "event", "");
    await saveNew("event", next);
    releaseStampedId(el, "event");
    next.writer = String((S.me && S.me.wallet) || "").toLowerCase();
    S.docs.events.push(next);
  } else {
    await saveExisting("event", next);
    placeDoc("event", next);
  }
  S.calDraft = null;
  S.error = "";
  await publishReminders();
  if ((location.hash || "") !== "#/calendar") location.hash = "#/calendar";
  render();
}

async function deleteCalendar(el) {
  const id = el.dataset.id || (S.calDraft && S.calDraft.id);
  if (!id) return;
  await call(recordUrl(id), { method: "DELETE" });
  S.docs.events = (S.docs.events || []).filter((row) => row.id !== id);
  S.calDraft = null;
  await publishReminders();
  if (location.hash.startsWith("#/calendar/")) location.hash = "#/calendar";
  render();
}

function linkEventsForFacts() {
  const out = [];
  for (const link of (S.docs.calendar_links || []).slice(0, 5)) {
    const feed = (S.calFeeds || {})[link.id];
    if (!feed || !Array.isArray(feed.events)) continue;
    for (const event of feed.events) {
      if (!event) continue;
      out.push({
        title: event.title,
        date: event.date,
        start: event.start,
        end: event.end,
        all_day: event.all_day,
        repeat: event.repeat,
        repeat_until: event.repeat_until,
        repeat_interval: event.repeat_interval,
        repeat_byday: event.repeat_byday,
        repeat_dates: event.repeat_dates,
        repeat_note: event.repeat_note,
        rrule: event.rrule,
        exdates: event.exdates,
        from: link.name,
      });
    }
  }
  return out;
}

async function refreshSavedRepeats() {
  const events = (S.docs.events || []).filter((row) => row && row.rrule && /^\d{4}-\d{2}-\d{2}$/.test(String(row.date || "").slice(0, 10)));
  if (!events.length) return;
  const zone = calendarZone();
  let res;
  try {
    res = await call("/api/calendar/read", {
      method: "POST",
      body: { text: ruleFile(events.slice(0, 400), zone), zone },
    });
  } catch {
    return;
  }
  const parsed = Array.isArray(res && res.events) ? res.events : [];
  const note = String((res && res.note) || "");
  if (note.includes("took too long") || note.includes("Betty is busy") || parsed.length !== Math.min(events.length, 400)) return;
  parsed.forEach((row, index) => {
    if (row && Array.isArray(row.repeat_dates)) events[index].repeat_dates = row.repeat_dates;
  });
}

async function refreshCalendarLinks() {
  if (S.calRefreshPromise) return S.calRefreshPromise;
  S.calRefreshPromise = refreshCalendarLinksNow().finally(() => { S.calRefreshPromise = null; });
  return S.calRefreshPromise;
}

async function refreshCalendarLinksNow() {
  const links = (S.docs.calendar_links || []).slice(0, 5);
  const known = new Set(links.map((link) => link.id));
  S.calFeeds = S.calFeeds || {};
  for (const id of Object.keys(S.calFeeds)) {
    if (!known.has(id)) delete S.calFeeds[id];
  }
  for (const link of links) await refreshOneLink(link);
  if (S.screen === "app") render();
}

async function refreshOneLink(link) {
  S.calFeeds = S.calFeeds || {};
  const prev = S.calFeeds[link.id] || { events: [], at: 0, error: "" };
  const name = String(link.name || "calendar");
  try {
    const res = await call("/api/calendar/fetch", {
      method: "POST",
      body: { url: link.url, zone: calendarZone() },
    });
    const events = Array.isArray(res && res.events) ? res.events : [];
    const note = String((res && res.note) || "");
    const kept = !events.length && note && prev.events && prev.events.length ? prev.events : events;
    S.calFeeds[link.id] = { events: kept, at: Date.now(), tried: Date.now(), error: note };
  } catch (error) {
    const fromServer = error && error.status && error.message;
    S.calFeeds[link.id] = {
      events: prev.events || [],
      at: prev.at || 0,
      tried: Date.now(),
      error: fromServer || `Couldn't read the ${name} calendar. Check the link.`,
    };
  }
}

async function ensureLinkFeeds() {
  const links = (S.docs.calendar_links || []).slice(0, 5);
  if (!links.length) return;
  const now = Date.now();
  const stale = links.some((link) => {
    const feed = (S.calFeeds || {})[link.id];
    return !feed || !feed.tried || now - feed.tried > 15 * 60 * 1000;
  });
  if (stale) await refreshCalendarLinks();
}

function startCalendarLinks() {
  if (S.calTimer) clearInterval(S.calTimer);
  refreshCalendarLinks();
  S.calTimer = setInterval(() => {
    if (S.page === "calendar") refreshCalendarLinks();
  }, 15 * 60 * 1000);
}

function stopCalendarLinks() {
  if (S.calTimer) clearInterval(S.calTimer);
  S.calTimer = 0;
}

async function saveCalendarLink(el) {
  if (!S.me || S.me.effective_role !== "owner") return;
  const links = S.docs.calendar_links || [];
  if (links.length >= 5) {
    S.error = "You can save 5 company calendars.";
    render();
    return;
  }
  const cleaned = cleanLink({
    name: new FormData(el.closest("form")).get("name"),
    url: new FormData(el.closest("form")).get("url"),
    color: new FormData(el.closest("form")).get("color"),
  });
  if (!cleaned) {
    S.error = "Add a name and a calendar link.";
    render();
    return;
  }
  const row = { id: `cl-${crypto.randomUUID().replace(/-/g, "").slice(0, 12)}`, ...cleaned };
  await saveNew("calendar_link", row);
  S.docs.calendar_links = S.docs.calendar_links || [];
  S.docs.calendar_links.push(row);
  S.calLinkOpen = false;
  S.error = "";
  // The link is saved. Close the form before the feed is read, so leaving is not blocked.
  render();
  await refreshOneLink(row);
  render();
}

async function removeCalendarLink(el) {
  if (!S.me || S.me.effective_role !== "owner") return;
  const id = el.dataset.id || "";
  if (!id) return;
  await call(recordUrl(id), { method: "DELETE" });
  S.docs.calendar_links = (S.docs.calendar_links || []).filter((row) => row.id !== id);
  if (S.calFeeds) delete S.calFeeds[id];
  S.error = "";
  render();
}

async function shiftEvent(event, change) {
  const next = { ...event, ...change };
  await saveExisting("event", next);
  placeDoc("event", next);
  S.calDraft = next;
  await publishReminders();
  told("Saved");
}

async function showTypedWhen(el) {
  const form = el.closest("form");
  const phrase = String((form ? new FormData(form).get("when_phrase") : "") || "").trim().slice(0, 80);
  if (!phrase) {
    S.error = "Type a date.";
    render();
    return;
  }
  const res = await call("/api/when/read", { method: "POST", body: { phrase, zone: calendarZone() } });
  const readings = Array.isArray(res && res.readings) ? res.readings : [];
  const first = readings[0];
  if (!first || !/^\d{4}-\d{2}-\d{2}$/.test(String(first.date || ""))) {
    S.error = "That date could not be read.";
    render();
    return;
  }
  const second = readings[1] && /^\d{4}-\d{2}-\d{2}$/.test(String(readings[1].date || "")) ? readings[1] : null;
  S.calDraft = {
    ...(S.calDraft || {}),
    when_phrase: phrase,
    date: String(first.date).slice(0, 10),
    start: String(first.time || "").slice(0, 5),
    shown: String(first.label || ""),
    other: second ? {
      date: String(second.date).slice(0, 10),
      start: String(second.time || "").slice(0, 5),
      label: String(second.label || ""),
    } : null,
  };
  S.error = "";
  render();
}

function useCalendarOther() {
  const draft = S.calDraft;
  if (!draft || !draft.other || !draft.other.date) return;
  const current = { date: draft.date || "", start: draft.start || "", label: draft.shown || "" };
  S.calDraft = {
    ...draft,
    date: draft.other.date,
    start: draft.other.start || "",
    shown: draft.other.label || "",
    other: current.date ? current : null,
  };
  S.error = "";
  render();
}

function useAskOther(el) {
  const row = (S.askHistory || [])[Number(el.dataset.index)];
  const draft = row && row.draft;
  if (!draft || !draft.other_date || row.added) return;
  const date = draft.date;
  const start = draft.start || "";
  draft.date = draft.other_date;
  draft.start = draft.other_start || "";
  draft.other_date = date;
  draft.other_start = start;
  try { sessionStorage.setItem("ab.ask", JSON.stringify(S.askHistory)); } catch { /* private mode */ }
  render();
}

function helperOwner() {
  return !!(S.me && (S.me.effective_role || S.me.role) === "owner");
}

function helperById(id) {
  return (S.docs.helpers || []).find((row) => row && row.id === id) || null;
}

function rememberHelperForm(el) {
  const form = el && el.closest ? el.closest("form") : null;
  if (!form) return;
  const data = new FormData(form);
  const draft = {
    id: form.dataset.helper || "",
    job: String(data.get("job") || ""),
    facts: String(data.get("facts") || ""),
    connection_id: String(data.get("connection_id") || ""),
    skills: data.getAll("skill").map((item) => String(item)),
  };
  try { sessionStorage.setItem("ab.helperForm", JSON.stringify(draft)); } catch { /* private mode keeps the form on this page */ }
}

function helperOffer() {
  if (!helperOwner()) return;
  S.helperOffer = true;
  render();
}

async function helpersSwitch(el) {
  if (!helperOwner()) return;
  const profile = S.docs && S.docs.profile;
  if (!profile) {
    S.error = "Save the business profile first.";
    render();
    return;
  }
  const next = { ...profile, helpers_on: !!el.checked };
  await saveExisting("profile", next, null, { action: "helper_switch", target: "profile" });
  placeDoc("profile", next);
  S.error = "";
  render();
}

async function addHelperTemplate(el) {
  if (!helperOwner()) return;
  const name = String(el.dataset.name || "");
  const templates = (S.config && S.config.helper_templates) || [];
  const row = templates.find((item) => item && item.name === name);
  if (!row) {
    S.error = "That helper is not one of the ready ones.";
    render();
    return;
  }
  if ((S.docs.helpers || []).some((item) => item && item.name === row.name)) {
    S.error = "That helper name is already in use.";
    render();
    return;
  }
  const id = `helper-${crypto.randomUUID().replace(/-/g, "").slice(0, 12)}`;
  const skills = Array.isArray(row.skills) ? row.skills : [];
  await ensureMeetingPlaces();
  const obj = {
    id,
    name: row.name,
    job: row.job || "",
    skills,
    facts: "",
    paused: false,
    connection_id: "",
    seat: takeSeat(skills),
  };
  await saveNew("helper", obj, null, { action: "helper_add", target: id });
  placeDoc("helper", obj);
  S.helperOffer = false;
  S.error = "";
  location.hash = `#/helpers/${id}`;
  render();
}

async function saveHelper(el) {
  if (!helperOwner()) return;
  const prior = helperById(el.dataset.id);
  if (!prior) return;
  const form = el.closest("form");
  const data = form ? new FormData(form) : new FormData();
  const skills = data.getAll("skill").map((item) => String(item));
  if (!skills.length) {
    S.error = "Pick a skill for this helper.";
    render();
    return;
  }
  const job = String(data.get("job") || "").trim();
  const facts = String(data.get("facts") || "");
  const connection = String(data.get("connection_id") || "");
  const next = { ...prior, job, facts, skills, connection_id: connection };
  const actions = [];
  if ((prior.connection_id || "") !== connection) actions.push(connection ? "helper_connect" : "helper_disconnect");
  const sameSkills = skills.join(",") === (prior.skills || []).join(",");
  if (job !== String(prior.job || "") || facts !== String(prior.facts || "") || !sameSkills) actions.push("helper_change");
  if (!actions.length) {
    try { sessionStorage.removeItem("ab.helperForm"); } catch { /* already gone */ }
    told("Saved");
    return;
  }
  await saveExisting("helper", next, null, { action: actions[0], target: prior.id });
  for (const action of actions.slice(1)) {
    await call("/api/activity", { method: "POST", body: { action, target: prior.id } });
  }
  placeDoc("helper", next);
  try { sessionStorage.removeItem("ab.helperForm"); } catch { /* already gone */ }
  S.error = "";
  told("Saved");
  render();
}

async function setHelperPaused(el, paused) {
  if (!helperOwner()) return;
  const prior = helperById(el.dataset.id);
  if (!prior || !!prior.paused === paused) return;
  const next = { ...prior, paused };
  await saveExisting("helper", next, null, { action: paused ? "helper_pause" : "helper_resume", target: prior.id });
  placeDoc("helper", next);
  render();
}

async function removeHelper(el) {
  if (!helperOwner()) return;
  const id = el.dataset.id || "";
  const prior = helperById(id);
  if (!prior) return;
  if (S.helperRemove !== id) {
    S.helperRemove = id;
    render();
    return;
  }
  await call(recordUrl(id), { method: "DELETE" });
  await call("/api/activity", { method: "POST", body: { action: "helper_remove", target: id } });
  S.docs.helpers = (S.docs.helpers || []).filter((row) => row && row.id !== id);
  S.helperRemove = "";
  S.helperAskConnection = prior.connection_id || "";
  try { sessionStorage.removeItem("ab.helperForm"); } catch { /* already gone */ }
  location.hash = "#/helpers";
  render();
}

async function dropHelperConnection() {
  if (!helperOwner()) return;
  const id = S.helperAskConnection || "";
  if (!id) return;
  if (S.config && S.config.mode === "demo") {
    S.helperAskConnection = "";
    render();
    return;
  }
  const pin = await askPin();
  if (!pin) return;
  await call(recordUrl(id), { method: "DELETE", body: { payment_pin: pin } });
  await call("/api/activity", { method: "POST", body: { action: "helper_disconnect", target: id } });
  S.docs.connections = (S.docs.connections || []).filter((row) => row && row.id !== id);
  S.helperAskConnection = "";
  S.error = "";
  render();
}

function keepHelperConnection() {
  S.helperAskConnection = "";
  render();
}

function savedMeetingDraft() {
  if (S.meeting && S.meeting.key) return;
  const kept = savedMeeting();
  if (kept && kept.key) S.meeting = kept;
}

function takeSeat(skills) {
  if (!S.meetingPlaces) return 0;
  const taken = (S.docs.helpers || []).map((row) => Number(row && row.seat) || 0);
  return seatFor(skills, taken, S.meetingPlaces) || 0;
}

function ensureMeetingPlaces() {
  if (S.meetingPlaces) return Promise.resolve(S.meetingPlaces);
  if (S.meetingPlacesPromise) return S.meetingPlacesPromise;
  S.meetingPlacesPromise = fetch("/brand/helpers/meeting.json").then((response) => (response.ok ? response.json() : null)).then((data) => {
    if (data && Array.isArray(data.seats)) {
      S.meetingPlaces = data;
      render();
    }
    return S.meetingPlaces || null;
  }).catch(() => null);
  return S.meetingPlacesPromise;
}

function meetingSince() {
  const rows = (S.docs && S.docs.meetings) || [];
  let latest = "";
  for (const row of rows) {
    const stamp = String((row && (row.updated_at || row.date)) || "");
    if (stamp > latest) latest = stamp;
  }
  return latest;
}

function meetingKey() {
  const bytes = new Uint8Array(32);
  crypto.getRandomValues(bytes);
  return [...bytes].map((byte) => byte.toString(16).padStart(2, "0")).join("");
}

function reducedMotion() {
  return !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
}

function armMeeting() {
  const meeting = S.meeting;
  if (!meeting || meeting.paused || meeting.reduced || !Array.isArray(meeting.lines)) return;
  if ((meeting.index || 0) >= meeting.lines.length) return;
  clearTimeout(S.meetingTimer);
  const line = meeting.lines[meeting.index || 0];
  S.meetingTimer = setTimeout(() => {
    S.meetingTimer = 0;
    stepMeeting(1);
  }, lineWait(line && line.text));
}

function stepMeeting(count) {
  const meeting = S.meeting;
  if (!meeting || !Array.isArray(meeting.lines) || !meeting.lines.length) return;
  clearTimeout(S.meetingTimer);
  S.meetingTimer = 0;
  const next = Math.min(meeting.lines.length, (meeting.index || 0) + count);
  const line = meeting.lines[next - 1];
  meeting.index = next;
  meeting.announce = true;
  rememberMeeting(meeting);
  render();
  if (line && S.voiceOn) speakOut(line.text);
  if (next >= meeting.lines.length) void finishMeeting();
  else if (!meeting.paused && !meeting.reduced) armMeeting();
}

async function planMeeting() {
  if (!helperOwner()) return;
  const helpers = (S.docs && S.docs.helpers) || [];
  if (!helpers.length) {
    S.meeting = { phase: "empty", sentence: "", lines: [], tasks: [], index: 0 };
    if ((location.hash || "") !== "#/helpers/meeting") location.hash = "#/helpers/meeting";
    return;
  }
  if (S.meeting && S.meeting.lines && S.meeting.lines.length && S.meeting.phase !== "saved") {
    location.hash = "#/helpers/meeting";
    return;
  }
  const body = packMeeting(S.docs, meetingSince(), S.siteReport, S.stockLook);
  const saved = await call("/api/helpers/meeting", { method: "POST", body: { action: "plan", ...body } });
  S.meeting = {
    phase: "plan",
    sentence: String((saved && saved.sentence) || ""),
    lines: [],
    tasks: [],
    index: 0,
    answers: [],
  };
  location.hash = "#/helpers/meeting";
  render();
}

let meetingStart = null;

async function startMeeting() {
  if (meetingStart) return meetingStart;
  if (!helperOwner()) return;
  S.meetingBusy = true;
  render();
  meetingStart = runMeeting();
  try {
    return await meetingStart;
  } finally {
    S.meetingBusy = false;
    meetingStart = null;
    render();
  }
}

async function runMeeting() {
  if (!helperOwner()) return;
  const body = packMeeting(S.docs, meetingSince(), S.siteReport, S.stockLook);
  const key = meetingKey();
  let saved;
  try {
    saved = await call("/api/helpers/meeting", { method: "POST", body: { action: "start", key, ...body } });
  } catch (error) {
    const said = String((error && error.message) || "").trim();
    S.meeting = { phase: "plan", sentence: said || "The AI did not answer.", lines: [], tasks: [], index: 0 };
    render();
    throw error;
  }
  if (!saved || saved.ok === false) {
    S.meeting = { phase: "plan", sentence: String((saved && saved.sentence) || "The AI did not answer."), lines: [], tasks: [], index: 0 };
    render();
    return;
  }
  if (saved.continue) {
    const same = S.meeting && S.meeting.key === saved.key ? S.meeting : null;
    S.meeting = same || {
      key: String(saved.key || ""),
      phase: "live",
      sentence: String(saved.sentence || ""),
      lines: [],
      tasks: [],
      index: 0,
      paused: true,
    };
    location.hash = "#/helpers/meeting";
    render();
    return;
  }
  const lines = Array.isArray(saved.lines) ? saved.lines : [];
  const tasks = Array.isArray(saved.tasks) ? saved.tasks : [];
  const reduced = reducedMotion();
  S.meeting = {
    key: String(saved.key || key),
    phase: "live",
    lines,
    tasks,
    index: reduced ? lines.length : 0,
    paused: false,
    reduced,
    sentence: String(saved.sentence || (saved.plain === true ? "The AI did not answer." : "")),
    jobId: String(saved.job_id || ""),
    plain: saved.plain === true,
    announce: false,
    answers: [],
  };
  rememberMeeting(S.meeting);
  await storeMeetingRecord(S.meeting, "open");
  for (const task of tasks) await storeProposedTask(task, S.meeting.key);
  location.hash = "#/helpers/meeting";
  render();
  if (reduced) {
    speakMeeting(lines, 0, false);
    return;
  }
  armMeeting();
}

async function storeMeetingRecord(meeting, phase) {
  const id = `meeting-${String(meeting.key || "").slice(0, 12)}`;
  const prior = ((S.docs && S.docs.meetings) || []).find((row) => row && row.id === id);
  const obj = {
    id,
    key: meeting.key,
    date: String(S.today || "").slice(0, 10),
    phase,
    lines: meeting.lines || [],
    tasks: meeting.tasks || [],
    answers: meeting.answers || [],
  };
  if (prior && prior.rev) {
    obj.rev = prior.rev;
    const saved = await saveExisting("meeting", obj, null, null);
    obj.rev = saved && saved.rev ? saved.rev : obj.rev;
    placeDoc("meeting", obj);
    return;
  }
  const saved = await saveNew("meeting", obj, null, phase === "open" ? { action: "helper_meet", target: id } : null);
  obj.rev = saved && saved.rev ? saved.rev : 1;
  placeDoc("meeting", obj);
}

async function storeProposedTask(task, key) {
  if (!task || !task.helper_id || !task.request) return;
  const id = `job-${crypto.randomUUID().replace(/-/g, "").slice(0, 12)}`;
  const obj = {
    id,
    helper_id: task.helper_id,
    helper_name: task.helper || "",
    state: "proposed",
    request: task.request,
    reason: task.reason || "",
    fact_ids: Array.isArray(task.facts) ? task.facts : [],
    skill: task.skill || "",
    meeting_key: key,
  };
  await saveNew("helper_job", obj);
  obj.rev = obj.rev || 1;
  placeDoc("helper_job", obj);
}

async function finishMeeting() {
  const meeting = S.meeting;
  if (!meeting || !meeting.key || meeting.phase === "saved") return;
  meeting.phase = "saved";
  meeting.index = (meeting.lines || []).length;
  rememberMeeting(meeting);
  try {
    await storeMeetingRecord(meeting, "saved");
    await call("/api/helpers/meeting", { method: "POST", body: { action: "save", key: meeting.key } });
  } catch { /* the notes stay on this page */ }
}

function speakMeeting(lines, index, started) {
  if (!S.voiceOn || !window.speechSynthesis) return;
  const line = lines && lines[index];
  if (!line) return;
  if (!started) window.speechSynthesis.cancel();
  const spoken = spokenText(line.text);
  if (!spoken || spokenPin(spoken)) {
    speakMeeting(lines, index + 1, true);
    return;
  }
  const utterance = new SpeechSynthesisUtterance(spoken);
  utterance.onend = () => speakMeeting(lines, index + 1, true);
  window.speechSynthesis.speak(utterance);
}

function pauseMeeting() {
  const meeting = S.meeting;
  if (!meeting) return;
  meeting.paused = !meeting.paused;
  if (meeting.paused) {
    clearTimeout(S.meetingTimer);
    S.meetingTimer = 0;
  }
  rememberMeeting(meeting);
  render();
  if (!meeting.paused) armMeeting();
}

function openSavedMeeting(el) {
  const id = el && el.dataset ? el.dataset.id : "";
  const row = ((S.docs && S.docs.meetings) || []).find((item) => item && item.id === id);
  if (!row) return;
  S.meeting = {
    key: row.key || "",
    phase: "saved",
    lines: Array.isArray(row.lines) ? row.lines : [],
    tasks: Array.isArray(row.tasks) ? row.tasks : [],
    answers: Array.isArray(row.answers) ? row.answers : [],
    index: Array.isArray(row.lines) ? row.lines.length : 0,
    reduced: true,
    sentence: "Opened again. No new AI job.",
    paused: true,
  };
  rememberMeeting(S.meeting);
  render();
}

async function askSiteDraft(helper, asked) {
  // One path for the form, a helper's task, and the staff meeting. A connected site is read with its own password.
  const profile = (S.docs && S.docs.profile) || {};
  const linked = wordpressRow(helper);
  const body = {
    action: "write",
    change: asked,
    facts: String((helper && helper.facts) || "").slice(0, 4000),
    name: String(profile.dba || profile.legal_name || profile.name || "").slice(0, 120),
    today: String(S.today || "").slice(0, 40),
  };
  if (linked) {
    const secret = await wordpressSecret(linked);
    if (!secret) return { ok: false, sentence: "Betty needs your PIN to read the site." };
    Object.assign(body, { site: linked.site, user: linked.user, secret });
  }
  const note = await jobNote("site", (helper && helper.id) || "", asked);
  if (note) body.note = note;
  let report = await call(linked ? "/api/helpers/site-live" : "/api/helpers/site-edit", { method: "POST", body });
  if (report && report.ai_job) {
    noteJob(report.ai_job);
    const saved = await pollAiJob(report.ai_job, call);
    if (saved && saved.taken) return { skipped: true };
    if (jobInterrupted(saved)) {
      await showInterrupt(report.ai_job, { kind: "site", id: (helper && helper.id) || "", typed: asked }, saved);
      return { skipped: true };
    }
    await placeFinished(report.ai_job, { kind: "site", id: (helper && helper.id) || "", typed: asked }, saved || {});
    return saved || {};
  }
  return report || {};
}

function siteJobFields(report) {
  const fields = {
    draft: String(report.new_words || "").slice(0, 2000),
    prior: String(report.old_words || "").slice(0, 2000),
    path: String(report.path || report.address || "").slice(0, 300),
    title: String(report.title || "").slice(0, 120),
    op: String(report.op || "").slice(0, 20),
    page_id: Number(report.page_id) || 0,
    kind: String(report.kind || "").slice(0, 8),
  };
  const earlier = String(report.prior || "");
  if (earlier) fields.page = earlier.slice(0, 20000);
  return fields;
}

async function writtenDraft(helper, request, jobId) {
  const skills = (helper && helper.skills) || [];
  const asked = String(request || "").trim().slice(0, 2000);
  if (skills.includes("site_update")) {
    if (!asked) return { ok: false, sentence: "Type what should change." };
    const report = await askSiteDraft(helper, asked);
    if (report.ok && report.mark) {
      rememberSiteDraft({ ...report, job: jobId });
      S.sitePrior = String(report.prior || "");
      return { ok: true, fields: siteJobFields(report) };
    }
    return { ok: false, sentence: String(report.sentence || report.text || "The draft was not written.") };
  }
  if (skills.includes("social_post")) {
    if (!asked) return { ok: false, sentence: "Type the post." };
    const profile = (S.docs && S.docs.profile) || {};
    const postBody = {
      action: "write",
      place: "x",
      text: "",
      request: asked,
      facts: String((helper && helper.facts) || "").slice(0, 4000),
      name: String(profile.dba || profile.legal_name || profile.name || "").slice(0, 120),
      extra: "",
    };
    const postNote = await jobNote("post", (helper && helper.id) || "", asked);
    if (postNote) postBody.note = postNote;
    let report = await call("/api/helpers/post-draft", { method: "POST", body: postBody });
    if (report && report.ai_job) {
      noteJob(report.ai_job);
      const saved = await pollAiJob(report.ai_job, call);
      if (saved && saved.taken) return { skipped: true };
      if (jobInterrupted(saved)) {
        await showInterrupt(report.ai_job, { kind: "post", id: (helper && helper.id) || "", typed: asked }, saved);
        return { skipped: true };
      }
      await placeFinished(report.ai_job, { kind: "post", id: (helper && helper.id) || "", typed: asked }, saved || {});
      report = saved || {};
    }
    if (report && report.text) {
      S.postPlace = "x";
      S.postRequest = asked;
      S.postWrote = { request: asked, place: "x", text: S.postText };
    }
    rememberPostDraft({ ...(report || {}), job: jobId });
    if (report && report.ok && report.text) {
      return { ok: true, fields: { draft: S.postText, place: "x" } };
    }
    return { ok: false, sentence: String((report && (report.sentence || report.text)) || "The draft was not written.") };
  }
  return { skipped: true };
}

async function openDraftJob(el) {
  // A saved draft comes back to its review. No AI job.
  const id = el && el.dataset ? el.dataset.id : "";
  const job = (S.docs.helperJobs || []).find((row) => row && row.id === id && row.state === "draft");
  if (!job || S.drafting) return;
  if (job.place) {
    S.postPlace = String(job.place);
    S.postText = String(job.draft || "");
    S.postRequest = "";
    S.postWrote = null;
    render();
    await makePostDraft(null, id);
    return;
  }
  S.siteOp = String(job.op || "replace");
  S.siteOld = String(job.prior || "");
  S.siteNew = String(job.draft || "");
  S.siteTitle = String(job.title || "");
  S.sitePath = job.page_id ? String(job.page_id) : String(job.path || "");
  S.siteKind = String(job.kind || "");
  S.siteChange = "";
  S.siteWrote = null;
  await makeSiteDraft(null, id);
}

async function dropDraftJob(el) {
  const id = el && el.dataset ? el.dataset.id : "";
  const site = savedSiteDraft();
  const post = savedPostDraft();
  if (site && site.job === id) return dropSiteDraft();
  if (post && post.job === id) return dropPostDraft();
  await closeDraftJob(id, "no");
  render();
}

async function answerHelperTask(el, answer, request) {
  const id = el && el.dataset ? el.dataset.id : "";
  const job = (S.docs.helperJobs || []).find((row) => row && row.id === id && row.state === "proposed");
  if (!job || S.drafting) return;
  const next = { ...job };
  if (answer === "yes") {
    S.drafting = true;
    S.error = "";
    render();
    try {
      const helper = (S.docs.helpers || []).find((row) => row && row.id === job.helper_id);
      const written = await writtenDraft(helper, job.request || "", job.id);
      if (written && written.skipped) next.state = "draft";
      else if (written && written.ok) {
        next.state = "draft";
        Object.assign(next, written.fields);
      } else {
        S.error = String((written && written.sentence) || "The draft was not written.");
      }
    } finally {
      S.drafting = false;
    }
  } else if (answer === "no") next.state = "no";
  else next.request = String(request || job.request || "").slice(0, 400);
  if (answer === "yes" && next.state !== "draft") {
    S.taskEdit = "";
    S.taskText = "";
    render();
    return;
  }
  await saveExisting("helper_job", next, null, { action: answer === "no" ? "helper_refuse" : "helper_draft", target: job.id });
  placeDoc("helper_job", next);
  S.taskEdit = "";
  S.taskText = "";
  render();
}

async function answerMeetingTask(index, answer, request) {
  const meeting = S.meeting;
  const task = meeting && meeting.tasks && meeting.tasks[index];
  if (!task || S.drafting) return;
  const jobs = (S.docs.helperJobs || []).filter((row) => row && row.state === "proposed" && row.meeting_key === meeting.key && row.helper_id === task.helper_id);
  const job = jobs.find((row) => row.request === task.request) || jobs[0];
  if (!job) return;
  const next = { ...job };
  if (answer === "yes") {
    S.drafting = true;
    S.error = "";
    render();
    try {
      const helper = (S.docs.helpers || []).find((row) => row && row.id === job.helper_id);
      const written = await writtenDraft(helper, task.request || job.request || "", job.id);
      if (written && written.skipped) next.state = "draft";
      else if (written && written.ok) {
        next.state = "draft";
        Object.assign(next, written.fields);
      } else {
        S.error = String((written && written.sentence) || "The draft was not written.");
      }
    } finally {
      S.drafting = false;
    }
  } else if (answer === "no") next.state = "no";
  else if (answer === "change") {
    next.request = String(request || task.request || "").slice(0, 400);
    next.state = "proposed";
    task.request = next.request;
  }
  meeting.answers = meeting.answers || [];
  if (answer === "yes" && next.state !== "draft") {
    rememberMeeting(meeting);
    render();
    return;
  }
  meeting.answers[index] = answer === "change" ? "change" : answer;
  await saveExisting("helper_job", next, null, { action: answer === "no" ? "helper_refuse" : "helper_draft", target: job.id });
  placeDoc("helper_job", next);
  rememberMeeting(meeting);
  render();
}

async function addAskHelper(el) {
  const row = (S.askHistory || [])[Number(el.dataset.index)];
  const card = row && row.helper;
  if (!card || card.kind !== "new_helper" || row.added) return;
  const form = el.closest("form");
  const data = form ? new FormData(form) : new FormData();
  const name = String(data.get("helper_name") || "").trim();
  const job = String(data.get("helper_job") || "").trim();
  const id = `helper-${crypto.randomUUID().replace(/-/g, "").slice(0, 12)}`;
  const skills = Array.isArray(card.skills) ? card.skills : [];
  await ensureMeetingPlaces();
  const seat = takeSeat(skills);
  await saveNew("helper", {
    id, name, job, skills, facts: "", paused: false, connection_id: "", seat,
  }, null, { action: "helper_add", target: id });
  row.added = true;
  S.docs.helpers = S.docs.helpers || [];
  S.docs.helpers.push({ id, name, job, skills, seat, rev: 1 });
  S.error = "";
  told("Saved");
}

async function addAskEvent(el) {
  const row = (S.askHistory || [])[Number(el.dataset.index)];
  const draft = row && row.draft;
  if (!draft || row.added) return;
  const form = el.closest("form");
  const data = form ? new FormData(form) : new FormData();
  const date = String(data.get("ask_date") || "").slice(0, 10);
  const start = String(data.get("ask_time") || "").slice(0, 5);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || !/^([01]\d|2[0-3]):[0-5]\d$/.test(start)) {
    S.error = "Add a date and a time.";
    render();
    return;
  }
  const event = {
    id: `ev-${crypto.randomUUID().replace(/-/g, "").slice(0, 12)}`,
    type: "appointment",
    title: String(draft.title || "Appointment").slice(0, 80),
    date,
    start,
    end: String(draft.end || "").slice(0, 5),
    with: String(draft.with || "").slice(0, 80),
    all_day: false,
    remind: "1h",
    repeat: "none",
    shared: true,
    for: "",
    where: "",
    notes: "",
  };
  await saveNew("event", event);
  event.writer = String((S.me && S.me.wallet) || "").toLowerCase();
  S.docs.events.push(event);
  row.added = true;
  await publishReminders();
  location.hash = "#/calendar";
  render();
}

function keepCalendarSync(saved) {
  if (!S.me || !saved) return;
  S.me.pay_lead_days = saved.pay_lead_days;
  S.me.reminders = saved.reminders;
  S.me.sync = saved.sync || S.me.sync;
}

async function savePayBy(el) {
  const days = Number(new FormData(el.form).get("pay_lead_days"));
  const saved = await call("/api/settings/calendar", { method: "POST", body: { pay_lead_days: days } });
  S.me.pay_lead_days = saved.pay_lead_days;
  S.me.reminders = saved.reminders;
  await publishReminders();
  S.error = "";
  told("Saved");
}

async function saveReminders(el) {
  const form = el.form;
  const saved = await call("/api/settings/calendar", {
    method: "POST",
    body: {
      payby: Boolean(form.elements.payby && form.elements.payby.checked),
      due: Boolean(form.elements.due && form.elements.due.checked),
      overdue: Boolean(form.elements.overdue && form.elements.overdue.checked),
      event: Boolean(form.elements.event && form.elements.event.checked),
    },
  });
  S.me.pay_lead_days = saved.pay_lead_days;
  S.me.reminders = saved.reminders;
  await publishReminders();
  S.error = "";
  render();
}

function keepAsk(row) {
  S.askHistory = pushAsk(S.askHistory, row);
  try { sessionStorage.setItem("ab.ask", JSON.stringify(S.askHistory)); } catch { /* private mode */ }
}

function finishAsk(row) {
  keepAsk(row);
  forgetAskJob(sessionStorage);
}

function paperAskLinks(passages) {
  const links = [];
  for (const row of passages || []) {
    if (!row || !row.id) continue;
    links.push({
      href: "#/papers",
      label: `Open ${row.name || "Paper"}, page ${row.page || 1}`,
      paper: row.id,
      page: row.page || 1,
    });
  }
  return links;
}

function storeAskAnswer(saved, question, docs, passages) {
  const lines = passages || (saved && saved.passages) || [];
  let text = (saved && saved.text) || "";
  const period = saved && saved.period && saved.period.start ? saved.period : null;
  if (period) text = periodList(docs, period).text;
  text = practiceOnAskPay(S, text, saved && saved.bills_used);
  const retry = !!(saved && saved.retry);
  finishAsk({
    role: "betty",
    text,
    mode: (saved && saved.mode) || "data",
    practice: !!(saved && saved.practice),
    job_id: (saved && saved.job_id) || "",
    job_ids: Array.isArray(saved && saved.job_ids) ? saved.job_ids : [],
    model: (saved && saved.model) || "",
    model_label: (saved && saved.model_label) || "",
    auto: !!(saved && saved.auto),
    draft: (saved && saved.draft_event) || null,
    helper: (saved && saved.helper_card) || null,
    period,
    links: chatButtons(text, docs, saved && saved.bills_used).concat(paperAskLinks(lines)).slice(0, 6),
    retry,
    again: retry ? question : "",
  });
  speakOut(text);
}

async function sendAsk(form) {
  const question = String(new FormData(form).get("question") || "").trim().slice(0, 500);
  S.askOpen = true;
  if (!question) {
    keepAsk({ role: "betty", text: "Type a question first." });
    S.error = "";
    render();
    return;
  }
  if (spokenPin(question)) {
    keepAsk({ role: "betty", text: "Type the payment PIN. Betty does not take a spoken PIN." });
    S.error = "";
    render();
    return;
  }
  keepAsk({ role: "you", text: question });
  // It is in the chat now. The field is free for the next question.
  const field = form.querySelector('[name="question"]');
  if (field) field.value = "";
  S.error = "";
  showThinking(STILL_WORKING);
  try {
  if (!paperIndex) {
    try { await fillPaperCards(); } catch { /* the question still goes out without papers */ }
  }
  const paperRows = (S.paperEntries || []).filter((row) => row && row.kind === "paper");
  const passages = passagesForAsk(paperIndex, question, paperRows, S.drawers || []);
  if (blocksLedgerAsk(question, paperRows, S.drawers || []) && !passages.length) {
    finishAsk({ role: "betty", text: PAPER_MISS });
    return;
  }
  const clock = businessToday();
  await ensureLinkFeeds();
  let officeFactsText = "";
  try { officeFactsText = officeFacts(question, S.officeRows || []); } catch { officeFactsText = ""; }
  const docs = { ...S.docs, bills: billsForAsk(), activity: S.activity, pay_lead_days: S.me && S.me.pay_lead_days, link_events: linkEventsForFacts(), office_facts: officeFactsText, paper_passages: passages };
  const iso = clock.today;
  if (!S.askHelp) {
    try {
      const res = await fetch("/help/help.md");
      S.askHelp = res.ok ? helpForAsk(await res.text()) : helpForAsk("");
    } catch {
      S.askHelp = helpForAsk("");
    }
  }
  const postAsk = async (query) => {
    const cap = Number(S.config && S.config.excerpt_chars) || 0;
    const packet = askPayload(question, docs, S.askHelp, iso, query, cap || undefined);
    if (packet.period_too_big) {
      finishAsk({ role: "betty", text: packet.text });
      return null;
    }
    const askBody = {
      mode: "data",
      question,
      excerpts: packet.excerpts,
      today: iso,
      tz: clock.zone,
      ledger: packet.ledger,
      bill_count: packet.bill_count,
    };
    const askNote = await jobNote("ask", "ask", question);
    if (askNote) askBody.note = askNote;
    const posted = await call("/api/ask", { method: "POST", body: askBody });
    if (posted && posted.ai_job && replaceJobId) {
      const oldId = replaceJobId;
      replaceJobId = "";
      void markJobSaved(oldId);
    }
    if (posted && posted.ai_job) rememberAskJob(sessionStorage, posted.ai_job, question);
    const answered = await waitAi(posted, pollAsk);
    if (answered && posted && posted.ai_job) answered.ai_job = posted.ai_job;
    return answered;
  };
    const askWork = { kind: "ask", id: "ask", typed: question };
    let saved = await postAsk({});
    if (saved && !saved.taken && saved.ai_job && wantsContact(saved.query)) {
      if (!jobInterrupted(saved)) await placeFinished(saved.ai_job, askWork, saved);
      saved = await postAsk(saved.query);
    }
    releaseCap("ask");
    if (saved && !saved.taken && jobInterrupted(saved)) {
      await showInterrupt(saved.ai_job, askWork, saved);
    } else if (saved && !saved.taken && saved.ai_job) {
      saved.passages = passages;
      await placeFinished(saved.ai_job, askWork, saved);
    } else if (saved && !saved.taken) {
      saved.passages = passages;
      storeAskAnswer(saved, question, docs);
    }
  } catch (error) {
    const dropped = !!(error && error.serverProblem);
    finishAsk({
      role: "betty",
      text: askOutcome(error),
      retry: dropped,
      again: dropped ? question : "",
    });
    if (!holdCap(error && error.message, "ask", error && error.cap)) S.error = "";
  } finally {
    stopThinkingClock();
    S.aiThinking = "";
    S.aiCancel = null;
  }
  render();
}

async function resumeAsk() {
  const pending = readAskJob(sessionStorage);
  if (!pending) return;
  noteJob(pending.job);
  if (!Array.isArray(S.askHistory) || !S.askHistory.length) {
    try { S.askHistory = JSON.parse(sessionStorage.getItem("ab.ask") || "[]"); } catch { S.askHistory = []; }
  }
  S.askOpen = true;
  showThinking(STILL_WORKING);
  try {
    const saved = await waitAi({ ai_job: pending.job }, pollAsk);
    if (!paperIndex) {
      try { await fillPaperCards(); } catch { /* the saved answer still shows */ }
    }
    const paperRows = (S.paperEntries || []).filter((row) => row && row.kind === "paper");
    const passages = passagesForAsk(paperIndex, pending.question, paperRows, S.drawers || []);
    const docs = { ...S.docs, bills: billsForAsk(), activity: S.activity, pay_lead_days: S.me && S.me.pay_lead_days };
    if (saved && !saved.taken && jobInterrupted(saved)) {
      await showInterrupt(pending.job, { kind: "ask", id: "ask", typed: pending.question }, saved);
    } else if (saved && !saved.taken) {
      saved.passages = passages;
      await placeFinished(pending.job, { kind: "ask", id: "ask", typed: pending.question }, saved);
    }
  } catch (error) {
    const dropped = !!(error && error.serverProblem);
    finishAsk({
      role: "betty",
      text: askOutcome(error),
      retry: dropped,
      again: dropped ? (pending.question || "") : "",
    });
  } finally {
    stopThinkingClock();
    S.aiThinking = "";
    S.aiCancel = null;
  }
  render();
}

const SAMPLE_STAMP = [
  ["b-nd1", "ND-1001"],
  ["b-nd2", "ND-1002"],
  ["b-nd3", "ND-1003"],
];

async function ensureSampleStamp() {
  if (!S.config || S.config.mode !== "demo" || !S.bdk || !S.me || S.me.effective_role !== "owner") return;
  const receipts = S.docs.receipts || [];
  if (receipts.some((row) => row && (row.tx_hash || row.practice_stamp))) return;
  const bills = S.docs.bills || [];
  let chosen = null;
  let bill = null;
  for (const [id, invoice] of SAMPLE_STAMP) {
    const found = receipts.find((row) => row && row.bill_id === id);
    const match = bills.find((row) => row && row.id === id && row.invoice_number === invoice);
    if (!found || !match) continue;
    chosen = found;
    bill = match;
    break;
  }
  if (!chosen || !bill) return;
  try {
    const anchored = await anchorFields(bill, {
      amount_cents: chosen.amount_cents,
      conf_number: chosen.conf_number,
      paid_date: chosen.date,
      page_host: chosen.host || "",
      job_id: "practice",
    });
    if (!anchored || !/^[a-f0-9]{64}$/.test(String(anchored.anchor_hash || ""))) return;
    const next = { ...chosen, ...anchored, practice_stamp: anchored.anchor_hash, tx_hash: "" };
    await writeRecord("receipt", next.id, next);
    Object.assign(chosen, next);
  } catch { /* the desk still opens */ }
}

async function ensureSamplePolicies() {
  if (!S.config || S.config.mode !== "demo" || !S.bdk || S.me.effective_role !== "owner") return;
  const have = new Set((S.docs.policies || []).map((row) => row.id));
  for (const policy of sampleCompany().policies || []) {
    if (have.has(policy.id)) continue;
    try {
      await saveNew("policy", policy);
      S.docs.policies.push(policy);
    } catch { /* the desk still opens */ }
  }
}

function rememberPage() {
  const token = S.setupAfterVault;
  if (token !== "contacts" && token !== "policies" && token !== "messages") return;
  S.setupAfterVault = 0;
  location.hash = `#/${token}`;
}

function refreshWhen() {
  const saved = refreshBannerStamp();
  if (saved) return saved;
  const zone = (S.docs && S.docs.profile && S.docs.profile.timezone) || "UTC";
  return formatStamp(S.syncedAt, zone);
}

function showRefreshProblem() {
  const line = refreshLine(refreshWhen());
  if (S.refreshBanner === line) return;
  S.refreshBanner = line;
  if (S.screen === "app") render();
}

function rememberRefreshGood() {
  const zone = (S.docs && S.docs.profile && S.docs.profile.timezone) || "UTC";
  const when = formatStamp(S.syncedAt, zone) || "";
  setRefreshGood(when);
  if (!S.refreshBanner) return;
  S.refreshBanner = "";
  if (S.screen === "app") render();
}

async function liveRefresh() {
  if (S.screen !== "app" || !S.bdk || S.recordSeq == null || !S.syncedAt) return;
  if (document.hidden) return;
  refreshToday();
  let listed;
  try {
    listed = await call(`/api/records?after_seq=${encodeURIComponent(String(S.recordSeq))}`);
  } catch {
    showRefreshProblem();
    return;
  }
  let data = {};
  let deskFailed = false;
  try {
    data = await call(`/api/desk/changes?since=${encodeURIComponent(S.syncedAt)}`);
  } catch {
    deskFailed = true;
    data = {};
  }
  data.records = listed;
  await applyChanges(data);
  if (deskFailed || refreshIsFailed()) showRefreshProblem();
  else rememberRefreshGood();
}

function dropDoc(kind, id) {
  if (!S.docs || !id) return;
  const key = String(id);
  if (kind === "profile" && S.docs.profile && (S.docs.profile.id === key || key === "profile")) {
    S.docs.profile = null;
    return;
  }
  if (kind === "reconcile" && S.docs.reconcile && S.docs.reconcile.id === key) {
    S.docs.reconcile = null;
    return;
  }
  if (kind === "customize" && S.docs.customize && S.docs.customize.id === key) {
    S.docs.customize = null;
    return;
  }
  if (kind === "office" && S.docs.office && S.docs.office.id === key) {
    S.docs.office = null;
    return;
  }
  if (kind === "note") {
    S.docs.notes = (S.docs.notes || []).filter((row) => row && row.id !== key);
    return;
  }
  const bucket = DOC_LISTS[kind];
  if (!bucket || !Array.isArray(S.docs[bucket])) return;
  S.docs[bucket] = S.docs[bucket].filter((row) => row && row.id !== key);
}

async function applyChanges(data) {
  const body = data || {};
  let changed = false;
  let activityMoved = false;
  const pack = body.records || {};
  const records = pack.records || [];
  const steps = [];
  for (const row of records) steps.push({ seq: Number(row && row.seq) || 0, row });
  for (const tomb of pack.tombstones || []) steps.push({ seq: Number(tomb && tomb.seq) || 0, tomb });
  steps.sort((a, b) => a.seq - b.seq);
  let told = false;
  let opened = false;
  for (const step of steps) {
    if (step.tomb) {
      dropDoc(step.tomb.kind, step.tomb.id);
      changed = true;
      continue;
    }
    const row = step.row;
    noteSync(row.updated_at);
    try {
      const obj = await decryptJson(S.bdk, row.iv, row.ciphertext);
      keepReadableId(obj, row.id);
      obj.rev = row.rev;
      obj.updated_at = row.updated_at;
      if (row.kind === "bill") applyServerPaid(obj, row.paid);
      if (row.kind === "vendor" && row.w9_on_file) obj.w9_on_file = true;
      const how = takeIncoming(row.kind, obj, row.writer);
      if (how === "told") told = true;
      else if (how === "replaced") {
        changed = true;
        opened = true;
      } else if (how !== "kept") changed = true;
    } catch { /* skip a row this browser cannot read */ }
  }
  const nextCursor = cursorFromPoll(pack.seq);
  if (nextCursor != null) S.recordSeq = nextCursor;
  if (body.activity && body.activity.entries) {
    const next = body.activity.entries;
    const prev = S.activity || [];
    const lastNext = next.length ? next[next.length - 1].id : "";
    const lastPrev = prev.length ? prev[prev.length - 1].id : "";
    if (next.length !== prev.length || lastNext !== lastPrev) {
      rememberActivity(body.activity);
      S.chainOk = await verifyChain(next);
      changed = true;
      activityMoved = true;
    }
  }
  if (body.messages) await applyMessages(body.messages);
  if (body.budget) applyBudget(body.budget);
  if (body.security) S.security = body.security.alerts || [];
  if (body.browser && body.browser.status) S.browserStatus = body.browser.status;
  if (body.runs) applyRuns(body.runs);
  if (body.team && body.team.members) S.team = body.team.members;
  if (activityMoved) {
    for (const bill of S.docs.bills || []) reconcileApprovedBill(bill);
  }
  const teamMoved = teamShareSig() !== shareSig;
  await refreshAlerts();
  const snap = JSON.stringify({
    a: (S.docs.alerts || []).map((row) => [row.id, row.status || "", row.snooze_until || ""]),
    s: (S.security || []).map((row) => [row.id, row.status || "", row.severity || "", row.rule || "", row.vendor_id || ""]),
    b: S.browserStatus || "",
    k: S.blocked || [],
    m: (S.messages || []).map((row) => [row.id, row.rev, row.deleted ? 1 : 0]),
    w: S.budgetWarning || "",
  });
  if (snap === deskSnap && !changed && !teamMoved && !told) return;
  deskSnap = snap;
  if (teamMoved) await shareWaiting();
  const autopayForm = S.autopayRun && (S.autopayRun.status === "confirm" || S.autopayRun.status === "needs_you");
  const holdOpen = S.pinAsk || S.editing || S.loginEdit || S.markId || S.separateAsk || S.pageId === "new" || formIsDirty() || autopayForm;
  if (holdOpen && !told && !opened) return;
  if (!told) {
    S.error = "";
    S.errorLink = "";
  }
  render();
}

async function reloadBuild() {
  try {
    if (navigator.serviceWorker) {
      const reg = await navigator.serviceWorker.getRegistration();
      if (reg && reg.update) await reg.update();
    }
  } catch { /* the reload still fetches the new files */ }
  location.reload();
}

async function watchBuild() {
  let build = "";
  try {
    const res = await fetch("/api/health", { headers: { Accept: "application/json" } });
    if (!res.ok) return;
    const data = await res.json();
    build = data.build || "";
    if (data.browser) S.browserHealth = data.browser;
  } catch {
    return;
  }
  if (!build || build === BUILD) {
    if (S.updateReady) {
      S.updateReady = false;
      if (S.screen === "app") render();
    }
    return;
  }
  // A new bill leaves editing false. The same flags that hold a redraw
  // hold this page, so a new version shows the banner and the typed text stays.
  const formOpen = S.pinAsk || S.editing || S.loginEdit || S.markId || S.separateAsk || S.pageId === "new" || formIsDirty() || payBusy() || autopayBusy() || S.busy || S.screen === "setup" || S.screen === "terms";
  if (!formOpen) {
    await reloadBuild();
    return;
  }
  if (!S.updateReady) {
    S.updateReady = true;
    render();
  }
}

async function saveLock(el) {
  const form = new FormData(el.form);
  const body = {
    idle_minutes: Number(form.get("idle_minutes")),
    stay: form.get("stay") === "on",
  };
  if (S.me.effective_role === "owner" && form.get("idle_max") != null) {
    const max = Number(form.get("idle_max"));
    body.idle_max = max;
    if (max !== Number(S.me.idle_max || 60)) {
      const pin = await askPin();
      if (!pin) return;
      body.payment_pin = pin;
    }
  }
  const saved = await call("/api/settings/lock", { method: "POST", body });
  S.me.idle_minutes = saved.idle_minutes;
  S.me.idle_max = saved.idle_max;
  S.me.stay = !!saved.stay;
  S.me.session_exp = Number(saved.session_exp || 0);
  if (saved.token) setToken(saved.token, !!saved.stay);
  applySession(S.me);
  bumpIdle();
  S.error = "";
  told("Saved");
}

async function saveAwake(el) {
  if (S.me.effective_role !== "owner") return;
  const form = new FormData(el.form);
  const saved = await call("/api/settings/awake", {
    method: "POST",
    body: {
      mode: String(form.get("mode") || "off"),
      days: form.getAll("day").map(Number),
      start: String(form.get("start") || "09:00"),
      end: String(form.get("end") || "17:00"),
      tz: String(form.get("tz") || "UTC"),
    },
  });
  S.me.keep_awake = saved.keep_awake;
  if (saved.browser) S.browserStatus = saved.browser;
  S.error = "";
  told("Saved");
}

function clearHold() {
  S.holdPay = "";
  S.stoppedText = "";
  sessionStorage.removeItem("ab.hold");
  render();
}

function seenSet() {
  try { return new Set(JSON.parse(sessionStorage.getItem("ab.seen") || "[]")); }
  catch { return new Set(); }
}

function rememberSeen(ids) {
  const all = seenSet();
  ids.forEach((id) => all.add(id));
  sessionStorage.setItem("ab.seen", JSON.stringify([...all]));
}

function billsForMatch() {
  const vendors = (S.docs && S.docs.vendors) || [];
  return ((S.docs && S.docs.bills) || []).map((bill) => {
    const vendor = vendors.find((row) => row.id === bill.vendor_id);
    return { ...bill, vendor: bill.vendor || bill.payee || (vendor && (vendor.legal_name || vendor.name)) || "" };
  });
}

function wipeReconcileWork() {
  if (S.reconcileWork) wipeRows(S.reconcileWork.rows);
  S.reconcileWork = null;
}

function applyReconcileText(text) {
  const read = readBank(text);
  if (read.error) {
    wipeReconcileWork();
    S.error = read.error;
    if (S.page !== "reconcile") location.hash = "#/reconcile";
    render();
    return;
  }
  const rows = read.rows.length ? read.rows : parseBank(text);
  const bills = billsForMatch();
  const result = matchRows(bills, rows, S.reconcileWindow);
  S.reconcileWork = {
    rows,
    result,
    confirmed: {},
    picked: {},
    skipped: {},
    suggestion: "",
    note: unpaidFitNotes(bills, rows),
  };
  S.error = read.error || (rows.length ? "" : "This file is missing a date, an amount, and a description.");
  if (S.page !== "reconcile") location.hash = "#/reconcile";
  render();
}

async function reconcileSample() {
  if (!S.me || S.me.effective_role !== "owner") return;
  const data = await call("/api/reconcile/sample", { method: "POST", body: {} });
  applyReconcileText(data.csv || "");
}

function gridAsCsv(grid) {
  return (grid || []).map((row) => (row || []).map((cell) => {
    const text = String(cell ?? "");
    return /[",\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
  }).join(",")).join("\n");
}

async function reconcileFile(input) {
  const file = input.files && input.files[0];
  input.value = "";
  if (!file || !S.me || S.me.effective_role !== "owner") return;
  if (fileTooBig(file.size)) throw new Error(TOO_BIG);
  const name = String(file.name || "");
  let text = "";
  try {
    if (/\.xlsx$/i.test(name)) {
      const buf = new Uint8Array(await file.arrayBuffer());
      const sheets = await parseWorkbook(name || "bank.xlsx", buf);
      text = gridAsCsv((sheets[0] && sheets[0].grid) || []);
    } else {
      text = await file.text();
    }
    applyReconcileText(text);
  } finally {
    text = "";
  }
}

function reconcileConfirm(el) {
  if (!S.reconcileWork) return;
  S.reconcileWork.confirmed[`${el.dataset.bill}|${el.dataset.row}`] = true;
  render();
}

function reconcilePick(el) {
  const work = S.reconcileWork;
  if (!work) return;
  const ask = (work.result.asks || [])[Number(el.dataset.ask)];
  const row = ask && (ask.rows || []).find((item) => String(item.index) === String(el.dataset.row));
  const bill = ask && ask.bills && ask.bills[0];
  if (!row || !bill) return;
  work.picked[el.dataset.ask] = {
    bill_id: bill.bill_id,
    invoice: bill.invoice,
    row_index: row.index,
    date: row.date,
    description: row.description,
    amount_cents: bill.amount_cents,
    bank_cents: row.amount_cents,
  };
  render();
}

function reconcileSkip(el) {
  if (!S.reconcileWork) return;
  S.reconcileWork.skipped[el.dataset.ask] = true;
  render();
}

function reconcilePayload() {
  const saved = S.docs && S.docs.reconcile;
  const work = S.reconcileWork;
  if (!work) return saved;
  return confirmedPayload(work.result, work.confirmed, work.picked);
}

function reconcileExport() {
  const payload = reconcilePayload();
  if (!payload) return;
  const csv = `\uFEFF${S.config && S.config.mode === "demo" ? `"${PRETEND_MONEY}"\r\n` : ""}${exportCsvText(payload)}`;
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "reconciliation.csv";
  link.click();
  URL.revokeObjectURL(url);
}

async function reconcileSave() {
  if (!S.me || S.me.effective_role !== "owner" || !S.reconcileWork) return;
  const payload = reconcilePayload();
  const proposed = (S.reconcileWork.result.matches || []).length;
  const confirmed = (S.reconcileWork.result.matches || []).filter((row) => S.reconcileWork.confirmed[`${row.bill_id}|${row.row_index}`]).length;
  if (confirmed !== proposed) {
    S.error = "Confirm each match first.";
    render();
    return;
  }
  const obj = {
    id: "reconcile",
    reconciled_count: payload.reconciled_count,
    matches: payload.matches,
    unmatched_rows: payload.unmatched_rows,
    deposits: payload.deposits || [],
    difference_cents: payload.difference_cents,
    saved_at: new Date().toISOString(),
  };
  const prev = S.docs.reconcile;
  const activity = { action: "reconcile_save", target: "reconcile" };
  if (prev && prev.rev) {
    obj.rev = prev.rev;
    await saveExisting("reconcile", obj, null, activity);
  } else await saveNew("reconcile", obj, null, activity);
  S.docs.reconcile = obj;
  wipeReconcileWork();
  S.error = "";
  render();
}

function wipeLoginImport() {
  wipeImport(S.loginImport);
  S.loginImport = null;
}

function openLoginImport(text) {
  if (!S.me || S.me.effective_role !== "owner") return;
  const parsed = parseLoginCsv(text);
  if (!parsed.rows.length && (!parsed.needsColumns || (parsed.headers || []).length < 2)) {
    S.error = "That file has no logins.";
    render();
    return;
  }
  const demo = S.config && S.config.mode === "demo";
  if (parsed.needsColumns) {
    S.loginImport = { phase: "columns", needsColumns: true, headers: parsed.headers, pending: parsed.pending, demo, skipped: 0 };
  } else {
    const host = (S.config && S.config.sample_biller_url) || "";
    S.loginImport = { phase: "review", rows: markReview(parsed.rows, S.docs.logins || [], host), skipped: parsed.skipped, demo };
  }
  render();
}

async function readLoginFile(input) {
  const file = input.files && input.files[0];
  input.value = "";
  if (!file) return;
  let text = "";
  try {
    text = await file.text();
    openLoginImport(text);
  } finally {
    text = "";
  }
}

function applyLoginColumns() {
  const state = S.loginImport;
  if (!state) return;
  const site = document.getElementById("import-col-site");
  const username = document.getElementById("import-col-username");
  const password = document.getElementById("import-col-password");
  const label = document.getElementById("import-col-label");
  if (!site || !username || !password || !label) return;
  const mapped = applyColumns(state.headers, state.pending, {
    site: site.value, username: username.value, password: password.value, label: label.value,
  });
  const host = (S.config && S.config.sample_biller_url) || "";
  wipeImport(state);
  S.loginImport = {
    phase: "review",
    rows: markReview(mapped.rows, S.docs.logins || [], host),
    skipped: mapped.skipped,
    demo: S.config && S.config.mode === "demo",
  };
  render();
}

async function saveImportedLogins() {
  const state = S.loginImport;
  if (!state || !S.me || S.me.effective_role !== "owner") return;
  const chosen = (state.rows || []).filter((row) => row.checked && (!row.duplicate || row.replace)).slice(0, 200);
  if (S.config && S.config.mode === "demo") {
    const decision = demoDecision(chosen);
    wipeLoginImport();
    S.error = decision.ok ? "" : decision.message;
    if (decision.ok) pushToast({ id: "import-sample", severity: "info", message: "The sample biller login is already on this demo." });
    render();
    return;
  }
  if (!chosen.length) {
    wipeLoginImport();
    render();
    return;
  }
  const pin = await askPin();
  if (!pin) {
    wipeLoginImport();
    render();
    return;
  }
  for (let index = 0; index < chosen.length; index += 1) {
    const row = chosen[index];
    const prev = (S.docs.logins || []).find((item) => sameLogin(item, row));
    const id = prev ? prev.id : importRowId("login", index, "login");
    const login = { ...(prev || {}), id, label: row.label, site: row.url, username: row.username, password: row.password, kind: row.kind };
    if (prev) await saveExisting("login", login, pin, { action: "vault_edit", target: id });
    else await saveNew("login", login, pin, { action: "vault_add", target: id });
    try {
      await call(`/api/logins/${encodeURIComponent(id)}/policy`, { method: "POST", body: { host: row.host, kind: row.kind || "", url: row.url || "" } });
    } catch (error) {
      const message = error && error.message;
      S.error = !message || message === "The request failed." ? "That login's site was not saved." : message;
      row.password = "";
      render();
      return;
    }
    releaseImportRow("login", index, "login");
    row.password = "";
  }
  wipeLoginImport();
  await loadDesk();
  render();
}

async function reconcileSuggest() {
  const work = S.reconcileWork;
  if (!work || !work.result || !work.result.needs_ai) return;
  const rows = work.result.unmatched_rows || [];
  const bills = work.result.unmatched_bills || [];
  const money = (cents) => {
    const value = Math.trunc(Number(cents) || 0);
    const abs = Math.abs(value);
    return `${value < 0 ? "-" : ""}$${Math.trunc(abs / 100)}.${String(abs % 100).padStart(2, "0")}`;
  };
  const data = [
    ...rows.map((row) => `bank ${row.date} ${row.description} ${money(row.amount_cents)}`),
    ...bills.map((bill) => `bill ${bill.invoice} ${bill.vendor} ${money(bill.amount_cents)}`),
  ].join("\n").slice(0, 12000);
  if (!data.trim()) throw new Error("No suggestion came back.");
  const bankBody = { task: "bank", data };
  const bankNote = await jobNote("bank", "bank", data.slice(0, 500));
  if (bankNote) bankBody.note = bankNote;
  const posted = await call("/api/read", { method: "POST", body: bankBody });
  const saved = await waitAi(posted);
  if (!saved || saved.taken) return;
  if (jobInterrupted(saved)) {
    await showInterrupt(posted && posted.ai_job, { kind: "bank", id: "bank", typed: data.slice(0, 500) }, saved);
    return;
  }
  if (posted && posted.ai_job) {
    await placeFinished(posted.ai_job, { kind: "bank", id: "bank", typed: data.slice(0, 500) }, saved);
  }
  const text = String((saved && saved.text) || "").trim();
  if (!text) throw new Error("No suggestion came back.");
  render();
}

const officeCache = new Map();
export { officeCache as officeFileCache, S as sessionState };
let officeReading = false;
let officeDeskNoted = false;

function officeOwner() {
  return !!(S.me && S.me.effective_role === "owner" && S.bdk);
}

function officeRecord() {
  const current = S.docs.office || {};
  return {
    id: "office",
    folder_name: current.folder_name || "",
    write_back: !!current.write_back,
    files: Array.isArray(current.files) ? current.files.map((file) => ({ path: file.path, ticked: !!file.ticked })) : [],
    maps: Array.isArray(current.maps) ? current.maps.slice() : [],
    skipped: Array.isArray(current.skipped) ? current.skipped.slice() : [],
    desks: Array.isArray(current.desks) ? current.desks.slice() : [],
    vendor_snap: Array.isArray(current.vendor_snap) ? current.vendor_snap.slice() : [],
    rev: current.rev,
  };
}

async function saveOfficeRecord(next) {
  next.id = "office";
  if (!officeOwner()) {
    S.docs.office = { ...(S.docs.office || {}), ...next };
    return;
  }
  if (next.rev) await saveExisting("office", next);
  else await saveNew("office", next);
  S.docs.office = next;
}

function sheetFileKind(path) {
  const lower = String(path || "").toLowerCase();
  if (lower.endsWith(".csv")) return "csv";
  if (lower.endsWith(".xlsx")) return "xlsx";
  if (lower.endsWith(".xls")) return "xls";
  return "";
}

async function officePermission(handle, write, ask) {
  if (!handle) return "denied";
  if (typeof handle.queryPermission !== "function") return "granted";
  const mode = pickerMode(!!write);
  try {
    let state = await handle.queryPermission(mode);
    if (state !== "granted" && ask && typeof handle.requestPermission === "function") {
      state = await handle.requestPermission(mode);
    }
    return state || "prompt";
  } catch {
    return "denied";
  }
}

async function ensureOfficeHandle() {
  S.officeSupported = folderPickerAvailable();
  if (!S.officeSupported) return null;
  let handle = null;
  try { handle = await loadOfficeHandle(); } catch { handle = null; }
  const savedName = (S.docs.office && S.docs.office.folder_name) || "";
  S.officeFolderName = (handle && handle.name) || savedName;
  if (!handle) {
    S.officeLost = false;
    S.officeHandle = null;
    return null;
  }
  const state = await officePermission(handle, false, false);
  if (state !== "granted") {
    S.officeLost = true;
    S.officeHandle = null;
    return null;
  }
  S.officeLost = false;
  S.officeHandle = handle;
  if (!officeDeskNoted && officeOwner()) {
    officeDeskNoted = true;
    const rec = officeRecord();
    await rememberOfficeDesk(rec, true);
    await saveOfficeRecord(rec);
  }
  return handle;
}

async function rememberOfficeDesk(rec, connected) {
  let code = "";
  try { code = await loadDeskCode(); } catch { code = ""; }
  if (!code) {
    code = deskCode();
    try { await saveDeskCode(code); } catch { /* the desk id still goes on the business record */ }
  }
  const desks = (rec.desks || []).filter((desk) => desk && desk.id !== code);
  desks.push({ id: code, label: browserLabel(), connected: !!connected, seen: new Date().toISOString() });
  rec.desks = desks.slice(-12);
}

async function connectOffice() {
  if (!officeOwner()) return;
  if (!folderPickerAvailable()) {
    S.officeSupported = false;
    render();
    return;
  }
  const write = !!(S.docs.office && S.docs.office.write_back);
  const handle = await showDirectoryPicker({ ...pickerMode(write), id: "agentbetty-office" });
  if (typeof handle.requestPermission === "function") {
    try { await handle.requestPermission(pickerMode(write)); } catch { /* this visit is already allowed */ }
  }
  await saveOfficeHandle(handle);
  S.officeHandle = handle;
  S.officeLost = false;
  S.officeSupported = true;
  S.officeFolderName = handle.name || "";
  const rec = officeRecord();
  rec.folder_name = S.officeFolderName;
  await rememberOfficeDesk(rec, true);
  await saveOfficeRecord(rec);
  await loadOfficeFiles();
  render();
}

async function loadOfficeFiles() {
  const handle = S.officeHandle || await ensureOfficeHandle();
  if (!handle) return;
  let listed = [];
  try {
    listed = await listSheets(handle);
  } catch {
    S.officeLost = true;
    S.officeFiles = [];
    return;
  }
  const ticks = new Map(((S.docs.office && S.docs.office.files) || []).map((file) => [file.path, !!file.ticked]));
  S.officeFiles = listed.map((file) => ({
    path: file.path,
    ticked: ticks.has(file.path) ? ticks.get(file.path) : false,
    handle: file.handle,
  }));
}

async function tickOffice(el) {
  if (!officeOwner()) return;
  const file = (S.officeFiles || []).find((row) => row.path === el.dataset.path);
  if (file) file.ticked = !!el.checked;
  const rec = officeRecord();
  rec.files = (S.officeFiles || []).map((row) => ({ path: row.path, ticked: !!row.ticked }));
  await saveOfficeRecord(rec);
}

async function toggleOfficeWrite(el) {
  if (!officeOwner()) return;
  const on = !!el.checked;
  if (on) {
    const handle = S.officeHandle || await ensureOfficeHandle();
    if (handle) {
      const state = await officePermission(handle, true, true);
      if (state !== "granted") {
        S.officeMessage = "Betty needs permission to change the files.";
        render();
        return;
      }
    }
  }
  const rec = officeRecord();
  rec.write_back = on;
  await saveOfficeRecord(rec);
  S.officeMessage = "";
  render();
}

function adoptMap(map, headerRow) {
  const next = JSON.parse(JSON.stringify(map || {}));
  next.layout = next.layout || {};
  const old = Number(next.layout.header_row) || 0;
  const found = Number(headerRow) || 0;
  if (found > 0 && old > 0 && found !== old) {
    const delta = found - old;
    next.layout.header_row = found;
    if (next.layout.table_start) next.layout.table_start += delta;
    if (next.layout.table_end) next.layout.table_end += delta;
    for (const key of ["total_rows", "subtotal_rows", "blank_rows"]) {
      next.layout[key] = (next.layout[key] || []).map((n) => Number(n) + delta);
    }
  }
  return next;
}

function bindSheetMap(path, sheetName, mapping) {
  const entry = officeCache.get(path);
  if (!entry) return;
  const sheet = (entry.sheets || []).find((row) => row.name === sheetName);
  if (!sheet) return;
  sheet.mapping = mapping;
  sheet.hit = { map: mapping, headerRow: Number(mapping.layout && mapping.layout.header_row) || 0 };
}

function rebuildOfficeRows() {
  const rows = [];
  for (const [path, entry] of officeCache) {
    for (const sheet of entry.sheets || []) {
      const mapping = sheet.mapping || (sheet.hit && sheet.hit.map);
      if (!mapping || !mapping.sheet_kind) continue;
      for (const row of applyMapping(sheet.grid, mapping, path, sheet.name)) {
        const col = row.cell ? row.cell.col : "";
        row.id = [path, sheet.name, row.source_row, row.period || "", col].join("|");
        row.modified = entry.modified;
        row.fingerprint = mapping.fingerprint || "";
        rows.push(row);
      }
    }
  }
  S.officeRows = rows;
  showStock();
  const preview = vendorPreview(rows, (S.docs && S.docs.vendors) || []);
  if (preview.length) S.officePreview = preview;
  const changed = vendorChanges(rows, (S.docs.office && S.docs.office.vendor_snap) || []);
  S.officeVendorChanges = changed.changes || [];
  const counts = new Map();
  for (const row of changed.changes || []) {
    const name = row.file || "the file";
    counts.set(name, (counts.get(name) || 0) + 1);
  }
  S.officeChanged = [...counts.entries()].map(([name, count]) => `${count} vendors changed in ${name}`).join(". ");
}

function showStock() {
  const stock = (S.officeRows || []).filter((row) => row.kind === "inventory" || row.kind === "price_list" || row.kind === "purchase_orders");
  const query = S.officeQuery || "";
  const hits = query ? searchRows(stock, query, 40) : stock.filter((row) => stockTone(row)).slice(0, 40);
  S.officeHits = hits.map((row) => ({ ...row, tone: stockTone(row) }));
  S.officeUpdatedLabel = S.officeReadAt ? updatedLabel(S.officeReadAt, Date.now()) : "";
}

function stockQuery(el) {
  S.officeQuery = el.value || "";
  showStock();
  render();
}

async function copyStock(el) {
  const row = (S.officeHits || []).find((item) => item.id === el.dataset.id);
  if (!row) return;
  const line = copyLine(row);
  try { await navigator.clipboard.writeText(line); } catch { /* the line still shows on the page */ }
  S.officeMessage = line;
  render();
}

async function readOfficeFiles() {
  if (officeReading) return;
  if (!S.officeHandle) await ensureOfficeHandle();
  if (!S.officeHandle || S.officeLost) {
    S.officeLost = true;
    render();
    return;
  }
  officeReading = true;
  S.officeMapped = 0;
  S.officeMapMore = false;
  try {
    const ticked = (S.officeFiles || []).filter((file) => file.ticked && file.handle);
    if (officeOwner()) {
      const rec = officeRecord();
      rec.files = (S.officeFiles || []).map((row) => ({ path: row.path, ticked: !!row.ticked }));
      rec.folder_name = S.officeFolderName || rec.folder_name;
      await saveOfficeRecord(rec);
    }
    const queue = [];
    const removed = [];
    const unread = [];
    let total = 0;
    let failed = 0;
    for (const file of ticked) {
      let got;
      try {
        got = await file.handle.getFile();
      } catch {
        failed += 1;
        removed.push(file.path);
        officeCache.delete(file.path);
        continue;
      }
      const cached = officeCache.get(file.path);
      if (cached && cached.modified === got.lastModified && cached.sheets) {
        total += cached.sheets.length;
        continue;
      }
      const buf = new Uint8Array(await got.arrayBuffer());
      let sheets;
      try {
        sheets = await parseWorkbook(file.path, buf);
      } catch (error) {
        unread.push(`${file.path} could not be read.`);
        officeCache.delete(file.path);
        S.officeMessage = error.message || "That file could not be read.";
        continue;
      }
      const parsed = [];
      const maps = (S.docs.office && S.docs.office.maps) || [];
      for (const sheet of sheets) {
        total += 1;
        const hit = matchSaved(sheet.grid, maps);
        const mapping = hit ? adoptMap(hit.map, hit.headerRow) : null;
        parsed.push({ name: sheet.name, grid: sheet.grid, csv: sheet.csv || null, hit, mapping });
        if (!mapping) queue.push({ path: file.path, sheet: sheet.name, grid: sheet.grid, modified: got.lastModified });
      }
      officeCache.set(file.path, { modified: got.lastModified, sheets: parsed, fileHandle: file.handle });
    }
    if (ticked.length && failed === ticked.length) {
      S.officeLost = true;
      const prior = S.stockLook || {};
      S.stockLook = { ...prior, open: false, closed: "The desk is closed. This check is not running." };
      render();
      return;
    }
    S.stockPending = { removed, unread };
    S.officeTotal = total;
    S.officeQueue = queue;
    S.officeReadAt = Date.now();
    rebuildOfficeRows();
    if (queue.length) S.officeProgress = `Reading ${total - queue.length + 1} of ${total} sheets`;
    else S.officeProgress = "";
    render();
    await mapNextOffice();
  } finally {
    officeReading = false;
  }
}

function reviewFrom(item, mapping, saved) {
  const headerRow = Number(mapping.layout && mapping.layout.header_row) || 0;
  const header = headerRow ? (item.grid[headerRow - 1] || []) : [];
  const sample = item.grid[headerRow] || item.grid[0] || [];
  return {
    file: item.path,
    sheet: item.sheet,
    grid: item.grid,
    modified: item.modified,
    sheet_kind: mapping.sheet_kind,
    period: mapping.period,
    layout: mapping.layout,
    columns: mapping.columns,
    sure: !!mapping.sure,
    headers: header,
    samples: sample,
    job_id: (saved && saved.job_id) || "",
    model: (saved && saved.model) || "",
  };
}

async function keepOfficeSkip(fingerprint) {
  if (!fingerprint) return;
  const rec = officeRecord();
  rec.skipped = rememberSkip(rec.skipped, fingerprint);
  await saveOfficeRecord(rec);
}

function stockHelper() {
  return ((S.docs && S.docs.helpers) || []).find((row) => row && !row.paused && Array.isArray(row.skills) && row.skills.includes("stock_watch"));
}

function rememberStockLook(look) {
  S.stockLook = look;
  if (!look || !look.open) return;
  try {
    sessionStorage.setItem("ab.stockLook", JSON.stringify({
      open: true,
      lines: look.lines || [],
      ages: look.ages || [],
      unread: look.unread || [],
      closed: "",
      snap: look.snap || [],
      readAt: look.readAt || 0,
      stamp: look.stamp || "",
    }));
  } catch { /* the page still shows this check */ }
}

function savedStockLook() {
  if (S.stockLook && (S.stockLook.lines || S.stockLook.snap || S.stockLook.closed)) return S.stockLook;
  try {
    const parsed = JSON.parse(sessionStorage.getItem("ab.stockLook") || "null");
    if (parsed && typeof parsed === "object") {
      S.stockLook = parsed;
      return parsed;
    }
  } catch { /* first check */ }
  return S.stockLook || null;
}

function finishStockLook(force) {
  if (!helperOwner()) return;
  if (!helpersOn((S.docs && S.docs.profile) || {}, S.config && S.config.mode)) return;
  if (!stockHelper()) return;
  if ((S.officeQueue || []).length) return;
  if (!S.officeReadAt && !force) return;
  if (!force && S.stockLook && S.stockLook.readAt === S.officeReadAt) return;
  const saved = savedStockLook();
  const previous = saved && Array.isArray(saved.snap) ? saved.snap : null;
  const extra = S.stockPending || {};
  S.stockPending = null;
  const files = [];
  for (const [path, entry] of officeCache) files.push({ path, modified: entry && entry.modified });
  const deskOpen = !!(S.officeHandle && !S.officeLost && S.officeSupported !== false);
  const look = stockLook(previous, S.officeRows || [], {
    deskOpen,
    now: Date.now(),
    files,
    removed: extra.removed || [],
    unread: extra.unread || [],
  });
  if (!deskOpen) {
    S.stockLook = { ...(saved || {}), open: false, closed: look.closed, snap: look.snap || (saved && saved.snap) || [] };
    return;
  }
  look.readAt = S.officeReadAt || Date.now();
  rememberStockLook(look);
}

function rememberSiteUrl(el) {
  S.siteUrl = String((el && el.value) || "").slice(0, 300);
}

function storeSiteReport(report) {
  const source = report || {};
  const links = Array.isArray(source.links) ? source.links.slice(0, 80).map((row) => ({
    url: String((row && row.url) || "").slice(0, 300),
    state: String((row && row.state) || "").slice(0, 40),
  })) : [];
  const findings = Array.isArray(source.findings) ? source.findings.slice(0, 40).map((row) => ({
    url: String((row && row.url) || "").slice(0, 300),
    quote: String((row && row.quote) || "").slice(0, 400),
    why: String((row && row.why) || "").slice(0, 300),
  })) : [];
  const checked = !!source.words_checked;
  const job = checked ? "" : String(source.word_job || source.ai_job || "").slice(0, 24);
  S.siteReport = {
    sentence: String(source.sentence || "").slice(0, 500),
    plan: String(source.plan || "").slice(0, 500),
    words: String(source.words || "").slice(0, 300),
    words_checked: checked,
    word_job: job,
    pages_done: Number(source.pages_done) || 0,
    pages_total: Number(source.pages_total) || 0,
    links,
    findings,
    stamp: String(source.stamp || "").slice(0, 40),
    old: String(source.old || "").slice(0, 200),
  };
  if (typeof source.word_pages === "number" && Number.isFinite(source.word_pages)) {
    S.siteReport.word_pages = source.word_pages > 0 ? Math.floor(source.word_pages) : 0;
  }
  rememberSiteWords();
}

function rememberSiteWords() {
  try {
    sessionStorage.setItem("ab.siteWords", JSON.stringify({
      url: String(S.siteUrl || "").slice(0, 300),
      report: S.siteReport || {},
    }));
  } catch { /* private mode */ }
}

function savedSiteWords() {
  try {
    const parsed = JSON.parse(sessionStorage.getItem("ab.siteWords") || "null");
    if (parsed && typeof parsed === "object" && parsed.report) return parsed;
  } catch { /* first check */ }
  return null;
}

let siteWordGen = 0;

async function watchSiteWords(job) {
  const mine = ++siteWordGen;
  const id = String(job || "");
  if (!id) return;
  noteJob(id);
  try {
    for (;;) {
      if (mine !== siteWordGen) return;
      const row = await call("/api/ai-jobs/" + encodeURIComponent(id));
      if (mine !== siteWordGen) return;
      const doneCount = Number(row && row.pages_done) || 0;
      const total = Number(row && row.pages_total) || Number(S.siteReport && S.siteReport.pages_total) || 0;
      if (row && (row.status === "done" || row.status === "failed")) {
        if (takenResult(row.result)) return;
        const result = { ...(row.result || {}), pages_done: Number((row.result && row.result.pages_done) || doneCount), pages_total: Number((row.result && row.result.pages_total) || total) };
        await placeFinished(id, { kind: "site_words", id: String(S.pageId || S.siteUrl || ""), typed: String(S.siteUrl || "") }, result);
        S.error = "";
        return;
      }
      const words = total ? `Checked ${doneCount} of ${total} pages.` : "Checked 0 pages.";
      storeSiteReport({
        ...(S.siteReport || {}),
        words,
        pages_done: doneCount,
        pages_total: total,
        word_job: id,
        words_checked: false,
      });
      render();
      await new Promise((resolve) => setTimeout(resolve, 1000));
    }
  } catch (error) {
    if (mine !== siteWordGen) return;
    S.error = (error && error.message) || "The word check was not run.";
    render();
  }
}

function resumeSiteWords() {
  const saved = savedSiteWords();
  if (!saved) return;
  S.siteUrl = String(saved.url || "").slice(0, 300);
  storeSiteReport(saved.report || {});
  const job = S.siteReport && S.siteReport.word_job;
  if (job && !S.siteReport.words_checked) watchSiteWords(job);
}

async function stopSiteWords() {
  const job = S.siteReport && S.siteReport.word_job;
  if (!job) return;
  await call("/api/helpers/site-words/stop", { method: "POST", body: { job } });
}

async function checkPracticeSite() {
  if (!helperOwner()) return;
  const report = await call("/api/helpers/site-edit", { method: "POST", body: { action: "check" } });
  storeSiteReport(report);
  S.error = "";
  render();
}

async function checkSiteNow(confirmWords) {
  if (!helperOwner()) return;
  if (confirmWords && S.siteWordsBusy) return;
  const url = String(S.siteUrl || "").trim();
  if (!url) {
    S.error = "Type the site address.";
    render();
    return;
  }
  const helper = helperById(S.pageId || "");
  const profile = (S.docs && S.docs.profile) || {};
  const body = { url };
  if (confirmWords) {
    body.confirm_words = true;
    body.facts = String((helper && helper.facts) || "").slice(0, 4000);
    body.profile = String(profile.dba || profile.legal_name || profile.name || "").slice(0, 400);
    body.today = String(S.today || "").slice(0, 40);
    const wordsNote = await jobNote("site_words", (helper && helper.id) || url, url);
    if (wordsNote) body.note = wordsNote;
    S.siteWordsBusy = true;
    render();
  }
  try {
    const report = await call("/api/helpers/site-check", { method: "POST", body });
    storeSiteReport(report);
    S.error = "";
    const job = report && (report.ai_job || report.word_job);
    if (confirmWords && !job && !(report && report.words_checked)) {
      const told = String((report && (report.words || report.sentence)) || "").trim();
      if (!told) S.siteReport = { ...(S.siteReport || {}), words: "The AI did not answer." };
    }
    if (job && !(report && report.words_checked)) watchSiteWords(job);
  } finally {
    if (confirmWords) S.siteWordsBusy = false;
  }
  render();
}

function readSiteForm(el) {
  const form = el && el.closest ? el.closest("form") : document.querySelector("form[data-site-draft]");
  if (!form) return;
  const data = new FormData(form);
  S.siteChange = String(data.get("site_change") || "").slice(0, 2000);
  S.siteOld = String(data.get("site_old") || "").slice(0, 2000);
  S.siteNew = String(data.get("site_new") || "").slice(0, 2000);
  const wrote = S.siteWrote;
  if (wrote && wrote.change !== S.siteChange && wrote.old === S.siteOld && wrote.words === S.siteNew) {
    // These words were Betty's answer to an earlier request.
    S.siteWrote = null;
    S.siteOld = "";
    S.siteNew = "";
    emptyFields(form, ["site_old", "site_new", "site_title"]);
  }
  S.siteOp = String(data.get("site_op") || "replace").slice(0, 20);
  S.siteTitle = String(data.get("site_title") || "").slice(0, 120);
  S.sitePath = String(data.get("site_path") || "").slice(0, 80);
}

function emptyFields(form, names) {
  for (const name of names) {
    const field = form.elements ? form.elements[name] : null;
    if (field) field.value = "";
  }
}

function rememberSiteDraft(draft) {
  const source = draft || {};
  const kept = {
    ok: !!source.ok,
    sentence: String(source.sentence || "").slice(0, 300),
    old_words: String(source.old_words || "").slice(0, 2000),
    new_words: String(source.new_words || "").slice(0, 2000),
    title: String(source.title || "").slice(0, 120),
    address: String(source.address || source.path || "").slice(0, 80),
    path: String(source.path || source.address || "").slice(0, 80),
    mark: String(source.mark || "").slice(0, 64),
    check: String(source.check || "").slice(0, 200),
    note: String(source.note || "").slice(0, 200),
    marks: Array.isArray(source.marks) ? source.marks.slice(0, 20).map((item) => String(item).slice(0, 200)) : [],
    base: String(source.base || "").slice(0, 64),
    page_id: Number(source.page_id) || 0,
    kind: String(source.kind || "").slice(0, 8),
    rev: Number(source.rev) || 0,
    op: String(source.op || "").slice(0, 20),
    published: !!source.published,
    published_rev: Number(source.published_rev || source.rev) || 0,
    stamp: String(source.stamp || "").slice(0, 40),
    job: String(source.job || "").slice(0, 80),
  };
  if (source.published) kept.published_rev = Number(source.rev) || kept.published_rev;
  S.siteDraft = kept;
  try { sessionStorage.setItem("ab.siteDraft", JSON.stringify(kept)); } catch { /* this page still shows it */ }
}

function savedSiteDraft() {
  if (S.siteDraft && (S.siteDraft.mark || S.siteDraft.sentence)) return S.siteDraft;
  try {
    const parsed = JSON.parse(sessionStorage.getItem("ab.siteDraft") || "null");
    if (parsed && typeof parsed === "object") {
      rememberSiteDraft(parsed);
      return S.siteDraft;
    }
  } catch { /* first draft */ }
  return S.siteDraft || null;
}

async function loadPracticePages() {
  if (!helperOwner()) return;
  const report = await call("/api/helpers/site-edit", { method: "POST", body: { action: "list" } });
  const rows = Array.isArray(report.pages) ? report.pages.slice(0, 40) : [];
  S.practicePages = rows.map((row) => ({
    path: String((row && row.path) || "").slice(0, 80),
    title: String((row && row.title) || "").slice(0, 120),
    rev: Number(row && row.rev) || 0,
    stamp: String((row && row.stamp) || "").slice(0, 40),
  }));
  render();
}

async function closeDraftJob(id, state) {
  // A draft that was published, dropped, undone, or replaced no longer waits for a yes.
  const job = id ? (S.docs.helperJobs || []).find((row) => row && row.id === id) : null;
  if (!job || job.state === state) return;
  const next = { ...job, state };
  await saveExisting("helper_job", next);
  placeDoc("helper_job", next);
}

async function storeDraftJob(request, fields) {
  const helper = helperById(S.pageId || "");
  if (!helper || !S.bdk) return "";
  const id = `job-${(crypto.randomUUID ? crypto.randomUUID() : String(Date.now())).replace(/-/g, "").slice(0, 12)}`;
  const obj = {
    id,
    helper_id: helper.id,
    state: "draft",
    request,
    ...fields,
  };
  await saveNew("helper_job", obj);
  obj.rev = obj.rev || 1;
  placeDoc("helper_job", obj);
  return id;
}

const FORM_SITE = "Website change";
const FORM_POST = "Post";

async function replaceFormJob(draft, request) {
  // A second draft from the form takes the place of the first. A helper's task stays until it is answered.
  const job = draft && draft.job ? (S.docs.helperJobs || []).find((row) => row && row.id === draft.job) : null;
  if (job && job.state === "draft" && job.request === request) await closeDraftJob(job.id, "replaced");
}

async function keepSiteDraft(report, jobId) {
  // The earlier words are saved before the draft can be published.
  if (!report || !report.ok) {
    if (!jobId) await replaceFormJob(savedSiteDraft(), FORM_SITE);
    rememberSiteDraft({ ...(report || {}), job: jobId || "" });
    return;
  }
  const job = jobId || await storeDraftJob(FORM_SITE, siteJobFields(report));
  if (!job) {
    rememberSiteDraft({ sentence: "Nothing was published. Betty could not save the earlier words." });
    return;
  }
  if (!jobId) await replaceFormJob(savedSiteDraft(), FORM_SITE);
  rememberSiteDraft({ ...report, job });
}

async function keepPostDraft(report, jobId) {
  const before = savedPostDraft();
  let job = jobId || "";
  if (!job && report && report.ok && report.key) {
    job = await storeDraftJob(FORM_POST, { draft: String(report.text || "").slice(0, 2000), place: String(report.place || "") });
  }
  if (!jobId) await replaceFormJob(before, FORM_POST);
  rememberPostDraft({ ...(report || {}), job });
}

function wordpressRow(helper) {
  if (!helper || (S.config && S.config.mode === "demo")) return null;
  const row = (S.docs.connections || []).find((item) => item && item.id === (helper.connection_id || ""));
  if (!row || row.kind !== "wordpress" || !row.site || !row.user) return null;
  return row;
}

async function wordpressSecret(row) {
  const pin = await askPin();
  if (!pin) return "";
  const opened = await call(`/api/connections/${encodeURIComponent(row.store_id || row.id)}/show`, {
    method: "POST",
    body: { payment_pin: pin },
  });
  const held = await decryptJson(S.odk, opened.iv, opened.ciphertext);
  return String((held && held.secret) || "");
}

async function saveWordPress(el) {
  if (!helperOwner() || (S.config && S.config.mode === "demo")) return;
  const form = el && el.closest ? el.closest("form") : null;
  const data = form ? new FormData(form) : new FormData();
  const site = String(data.get("wp_site") || "").trim();
  const user = String(data.get("wp_user") || "").trim();
  const secret = String(data.get("wp_secret") || "");
  if (!site.startsWith("https://") || !user || !secret) {
    S.error = "Use HTTPS, the WordPress user, and the application password.";
    render();
    return;
  }
  const pin = await askPin();
  if (!pin) return;
  const id = `connection-${(crypto.randomUUID ? crypto.randomUUID() : String(Date.now())).replace(/-/g, "").slice(0, 12)}`;
  let host = "WordPress";
  try { host = new URL(site).host; } catch { /* the typed address stays the label */ }
  const stored = { id, name: host, kind: "wordpress", site, user, secret };
  await saveNew("connection", stored, pin, { action: "helper_connect", target: id });
  delete stored.secret;
  placeDoc("connection", stored);
  const helper = helperById(S.pageId || "");
  if (helper) {
    const next = { ...helper, connection_id: id };
    await saveExisting("helper", next, null, { action: "helper_connect", target: helper.id });
    placeDoc("helper", next);
  }
  S.error = "";
  render();
}

async function readWordPress() {
  if (!helperOwner()) return;
  const linked = wordpressRow(helperById(S.pageId || ""));
  if (!linked) {
    S.error = "Save the WordPress connection first.";
    render();
    return;
  }
  const secret = await wordpressSecret(linked);
  if (!secret) return;
  const report = await call("/api/helpers/site-live", {
    method: "POST",
    body: { action: "read", site: linked.site, user: linked.user, secret },
  });
  const rows = Array.isArray(report.pages) ? report.pages.slice(0, 40) : [];
  S.practicePages = rows.map((row) => ({
    path: String((row && row.id) || ""),
    title: String((row && row.title) || "").slice(0, 120),
    kind: String((row && row.kind) || "page").slice(0, 8),
    stamp: "",
  }));
  S.siteKind = "";
  S.error = "";
  render();
}

async function makeSiteDraft(el, jobId) {
  if (!helperOwner() || S.drafting) return;
  if (el) readSiteForm(el);
  const linked = wordpressRow(helperById(S.pageId || ""));
  const hand = String(S.siteOld || "").trim() || String(S.siteNew || "").trim();
  S.drafting = true;
  S.error = "";
  render();
  try {
    if (!hand && String(S.siteChange || "").trim()) {
      const asked = String(S.siteChange || "").slice(0, 2000);
      const report = await askSiteDraft(helperById(S.pageId || ""), asked);
      await keepSiteDraft(report);
      if (report && report.ok) {
        S.siteOld = String(report.old_words || "").slice(0, 2000);
        S.siteNew = String(report.new_words || "").slice(0, 2000);
        S.siteWrote = { change: asked, old: S.siteOld, words: S.siteNew };
        if (report.op) S.siteOp = String(report.op).slice(0, 20);
        if (report.op === "post") S.siteTitle = String(report.title || "").slice(0, 120);
        S.sitePath = linked ? (report.page_id ? String(report.page_id) : "") : String(report.path || "").slice(0, 80);
        S.sitePrior = String(report.prior || "");
        S.error = "";
      } else {
        S.error = String((report && (report.sentence || report.text)) || "The draft was not written.");
      }
    } else if (linked) {
      const secret = await wordpressSecret(linked);
      if (secret) {
        const picked = (S.practicePages || []).find((row) => row && row.path === S.sitePath);
        const report = await call("/api/helpers/site-live", {
          method: "POST",
          body: {
            action: "draft",
            site: linked.site,
            user: linked.user,
            secret,
            page_id: Number(S.sitePath) || 0,
            kind: (picked && picked.kind) || (jobId && S.siteKind) || "page",
            op: String(S.siteOp || "replace").slice(0, 20),
            old: String(S.siteOld || "").slice(0, 2000),
            new: String(S.siteNew || "").slice(0, 2000),
            title: String(S.siteTitle || "").slice(0, 120),
          },
        });
        S.sitePrior = String((report && report.prior) || "");
        await keepSiteDraft({ ...(report || {}), op: String(S.siteOp || "replace").slice(0, 20) }, jobId);
        S.error = "";
      }
    } else {
      const report = await call("/api/helpers/site-edit", {
        method: "POST",
        body: {
          action: "draft",
          path: String(S.sitePath || "").slice(0, 80),
          op: String(S.siteOp || "replace").slice(0, 20),
          old: String(S.siteOld || "").slice(0, 2000),
          new: String(S.siteNew || "").slice(0, 2000),
          title: String(S.siteTitle || "").slice(0, 120),
        },
      });
      await keepSiteDraft(report, jobId);
      S.error = "";
    }
  } finally {
    S.drafting = false;
  }
  render();
}

async function publishSiteDraft() {
  if (!helperOwner()) return;
  const draft = savedSiteDraft();
  if (!draft || !draft.mark) return;
  const linked = wordpressRow(helperById(S.pageId || ""));
  if (linked) {
    const secret = await wordpressSecret(linked);
    if (!secret) return;
    const report = await call("/api/helpers/site-live", {
      method: "POST",
      body: {
        action: "publish",
        site: linked.site,
        user: linked.user,
        secret,
        page_id: Number(draft.page_id) || 0,
        kind: draft.kind || "page",
        op: draft.op,
        old: draft.old_words,
        new: draft.new_words,
        title: draft.title,
        mark: draft.mark,
        base: draft.base,
      },
    });
    if (report && report.prior) S.sitePrior = String(report.prior);
    rememberSiteDraft({
      ...draft,
      ok: !!report.ok,
      sentence: report.sentence,
      published: !!report.published,
      page_id: report.page_id || draft.page_id,
      address: report.address || draft.address,
    });
    if (report && report.published) await closeDraftJob(draft.job, "published");
    S.error = "";
    render();
    return;
  }
  if (!(S.config && S.config.mode === "demo")) return;
  const report = await call("/api/helpers/site-edit", {
    method: "POST",
    body: {
      action: "publish",
      path: draft.path || draft.address,
      op: draft.op,
      old: draft.old_words,
      new: draft.new_words,
      title: draft.title,
      rev: draft.rev,
      mark: draft.mark,
    },
  });
  rememberSiteDraft({
    ...draft,
    ok: !!report.ok,
    sentence: report.sentence,
    published: !!report.published,
    rev: report.published ? report.rev : draft.rev,
    published_rev: report.published ? report.rev : 0,
  });
  if (report.published) await closeDraftJob(draft.job, "published");
  S.error = "";
  render();
}

async function dropSiteDraft() {
  if (!helperOwner()) return;
  const draft = savedSiteDraft();
  const path = draft && (draft.path || draft.address);
  S.siteDraft = null;
  try { sessionStorage.removeItem("ab.siteDraft"); } catch { /* already gone */ }
  if (draft) await closeDraftJob(draft.job, "no");
  if (path) await call("/api/helpers/site-edit", { method: "POST", body: { action: "refuse", path } });
  render();
}

async function undoSiteDraft() {
  if (!helperOwner()) return;
  const draft = savedSiteDraft();
  if (!draft) return;
  const helper = helperById(S.pageId || "");
  const linked = wordpressRow(helper);
  if (linked) {
    const secret = await wordpressSecret(linked);
    let earlier = S.sitePrior;
    if (!earlier && helper) {
      const jobs = (S.docs.helperJobs || []).filter((row) => row && row.helper_id === helper.id && row.page);
      const last = jobs[jobs.length - 1];
      earlier = last ? String(last.page) : "";
    }
    if (!secret || !earlier) return;
    const report = await call("/api/helpers/site-live", {
      method: "POST",
      body: {
        action: "undo",
        site: linked.site,
        user: linked.user,
        secret,
        page_id: Number(draft.page_id) || 0,
        kind: draft.kind || "page",
        mark: draft.mark,
        prior: String(earlier).slice(0, 20000),
      },
    });
    rememberSiteDraft({ ...draft, ok: !!report.ok, sentence: report.sentence, published: false });
    S.error = "";
    render();
    return;
  }
  if (!(S.config && S.config.mode === "demo")) return;
  const report = await call("/api/helpers/site-edit", {
    method: "POST",
    body: { action: "undo", path: draft.path || draft.address, rev: draft.published_rev || draft.rev },
  });
  rememberSiteDraft({ ...draft, ok: !!report.ok, sentence: report.sentence, published: false });
  S.error = "";
  render();
}

async function copySiteText() {
  const draft = savedSiteDraft();
  if (!draft) return;
  const text = copyLines(draft);
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) await navigator.clipboard.writeText(text);
  } catch { /* the text stays in the box */ }
}

function readPostForm(el) {
  const form = el && el.closest ? el.closest("form") : document.querySelector("form[data-post-draft]");
  if (!form) return;
  const data = new FormData(form);
  S.postPlace = String(data.get("post_place") || "x").slice(0, 20);
  S.postRequest = String(data.get("post_request") || "").slice(0, 2000);
  S.postText = String(data.get("post_text") || "").slice(0, 2000);
  const wrote = S.postWrote;
  if (wrote && wrote.text === S.postText && (wrote.request !== S.postRequest || wrote.place !== S.postPlace)) {
    // This text was Betty's answer to an earlier request, or for another place.
    S.postWrote = null;
    S.postText = "";
    emptyFields(form, ["post_text"]);
  }
  S.postBillOn = data.get("post_bill_on") === "on";
  S.postBill = String(data.get("post_bill") || "").slice(0, 80);
  S.postVendorOn = data.get("post_vendor_on") === "on";
  S.postVendor = String(data.get("post_vendor") || "").slice(0, 80);
  S.postStockOn = data.get("post_stock_on") === "on";
  const count = document.querySelector("[data-post-count]");
  if (count) count.textContent = postCount(S.postPlace || "x", S.postText || "").line;
}

function billWords(bill) {
  if (!bill) return "";
  const invoice = bill.invoice_number || "";
  const amount = Number.isFinite(Number(bill.amount_cents)) ? billMoney(bill) : "";
  const due = bill.due_date || "";
  return [invoice, amount, due].filter(Boolean).join(" ");
}

function postExtra() {
  const parts = [];
  if (S.postBillOn) {
    const bill = ((S.docs && S.docs.bills) || []).find((row) => row && row.id === S.postBill);
    if (bill) parts.push(billWords(bill));
  }
  if (S.postVendorOn) {
    const vendor = ((S.docs && S.docs.vendors) || []).find((row) => row && row.id === S.postVendor);
    if (vendor) parts.push(String(vendor.dba || vendor.legal_name || ""));
  }
  if (S.postStockOn) parts.push(((S.stockLook && S.stockLook.lines) || []).join(" "));
  return parts.join("\n").slice(0, 4000);
}

function rememberPostDraft(draft) {
  const source = draft || {};
  const kept = {
    ok: !!source.ok,
    sentence: String(source.sentence || "").slice(0, 300),
    check: String(source.check || "").slice(0, 200),
    place: String(source.place || "").slice(0, 20),
    text: String(source.text || "").slice(0, 2000),
    key: String(source.key || "").slice(0, 64),
    marks: Array.isArray(source.marks) ? source.marks.slice(0, 20).map((item) => String(item).slice(0, 200)) : [],
    published: !!source.published,
    stamp: String(source.stamp || "").slice(0, 40),
    price: String(source.price || "").slice(0, 200),
    job: String(source.job || "").slice(0, 80),
  };
  S.postDraft = kept;
  try { sessionStorage.setItem("ab.postDraft", JSON.stringify(kept)); } catch { /* this page still shows it */ }
}

function savedPostDraft() {
  if (S.postDraft && (S.postDraft.key || S.postDraft.sentence)) return S.postDraft;
  try {
    const parsed = JSON.parse(sessionStorage.getItem("ab.postDraft") || "null");
    if (parsed && typeof parsed === "object") {
      rememberPostDraft(parsed);
      return S.postDraft;
    }
  } catch { /* first post */ }
  return S.postDraft || null;
}

async function makePostDraft(el, jobId) {
  if (!helperOwner() || S.drafting) return;
  if (el) readPostForm(el);
  const helper = helperById(S.pageId || "");
  const profile = (S.docs && S.docs.profile) || {};
  const text = String(S.postText || "").slice(0, 2000);
  const request = String(S.postRequest || "").slice(0, 2000);
  S.drafting = true;
  S.error = "";
  render();
  try {
    const draftBody = {
      action: text.trim() ? "draft" : "write",
      place: S.postPlace || "x",
      text,
      request,
      facts: String((helper && helper.facts) || "").slice(0, 4000),
      name: String(profile.dba || profile.legal_name || profile.name || "").slice(0, 120),
      extra: postExtra(),
    };
    if (!text.trim()) {
      const draftNote = await jobNote("post", (helper && helper.id) || "", request);
      if (draftNote) draftBody.note = draftNote;
    }
    let report = await call("/api/helpers/post-draft", { method: "POST", body: draftBody });
    if (!text.trim() && report && report.ai_job) {
      const saved = await pollAiJob(report.ai_job, call);
      if (saved && !saved.taken && !jobInterrupted(saved)) {
        await placeFinished(report.ai_job, { kind: "post", id: (helper && helper.id) || "", typed: request }, saved);
      } else if (jobInterrupted(saved)) {
        await showInterrupt(report.ai_job, { kind: "post", id: (helper && helper.id) || "", typed: request }, saved);
      }
      report = saved || report;
    }
    if (report && report.text && !text.trim()) {
      S.postWrote = { request, place: S.postPlace || "x", text: S.postText };
    }
    await keepPostDraft(report, jobId);
    S.error = report && report.ok === false ? String(report.sentence || report.text || "") : "";
  } finally {
    S.drafting = false;
  }
  render();
}

async function publishPostDraft() {
  if (!helperOwner()) return;
  const draft = savedPostDraft();
  if (!draft || !draft.key || draft.place !== "x") return;
  if (!(S.config && S.config.mode === "demo")) return;
  const report = await call("/api/helpers/post-draft", {
    method: "POST",
    body: { action: "publish", place: draft.place, text: draft.text, key: draft.key },
  });
  rememberPostDraft({ ...draft, ok: !!report.ok, sentence: report.sentence, stamp: report.stamp, published: !!report.published });
  if (report.published) {
    await closeDraftJob(draft.job, "published");
    await loadPracticeFeed();
  }
  S.error = "";
  render();
}

async function loadPracticeFeed() {
  if (!helperOwner()) return;
  const report = await call("/api/helpers/post-draft", { method: "POST", body: { action: "feed" } });
  const rows = Array.isArray(report.posts) ? report.posts.slice(0, 20) : [];
  S.postFeed = rows.map((row) => ({
    place: String((row && row.place) || "").slice(0, 20),
    text: String((row && row.text) || "").slice(0, 2000),
    stamp: String((row && row.stamp) || "").slice(0, 40),
  }));
  render();
}

async function sayPosted() {
  if (!helperOwner()) return;
  const draft = savedPostDraft();
  if (!draft || !draft.key || (draft.place !== "facebook" && draft.place !== "instagram")) return;
  const report = await call("/api/helpers/post-draft", {
    method: "POST",
    body: { action: "posted", place: draft.place, text: draft.text, key: draft.key },
  });
  rememberPostDraft({ ...draft, ok: !!report.ok, sentence: report.sentence, published: false });
  if (report.ok) await closeDraftJob(draft.job, "published");
  S.error = "";
  render();
}

async function copyPostText() {
  const draft = savedPostDraft();
  if (!draft) return;
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) await navigator.clipboard.writeText(String(draft.text || ""));
  } catch { /* the text stays in the box */ }
}

async function dropPostDraft() {
  if (!helperOwner()) return;
  const draft = savedPostDraft();
  const place = draft && draft.place;
  S.postDraft = null;
  S.postPicture = "";
  try { sessionStorage.removeItem("ab.postDraft"); } catch { /* already gone */ }
  if (draft) await closeDraftJob(draft.job, "no");
  if (place) await call("/api/helpers/post-draft", { method: "POST", body: { action: "refuse", place } });
  render();
}

function xConnectionId() {
  const raw = crypto.randomUUID ? crypto.randomUUID() : String(Date.now());
  return `connection-${String(raw).replace(/-/g, "").slice(0, 12)}`;
}

function xAccountName(value) {
  const name = String(value || "");
  return /^[A-Za-z0-9_]{1,15}$/.test(name) ? name : "";
}

function xLife(seconds) {
  const life = Number(seconds);
  return life >= 60 && life <= 86400 ? life : 7200;
}

function xRedirect() {
  if (typeof location === "undefined" || location.protocol !== "https:") return "";
  return `${location.origin}/connect/x`;
}

function xRow() {
  if (S.config && S.config.mode === "demo") return null;
  const helper = helperById(S.pageId || "");
  if (!helper) return null;
  const row = (S.docs.connections || []).find((item) => item && item.id === (helper.connection_id || ""));
  if (!row || row.kind !== "x" || !row.client_id) return null;
  return row;
}

function loadXNote() {
  if (S.xNoteLoaded || S.xNotePromise) return;
  if (!S.config || S.config.mode === "demo" || !helperOwner()) return;
  S.xNotePromise = call("/api/helpers/post-live", { method: "POST", body: { action: "info" } }).then((report) => {
    if (!report || !report.ok) return;
    S.xNote = String(report.note || "").slice(0, 300);
    S.xUserNote = String(report.user_read || "").slice(0, 300);
    S.xMediaNote = String(report.media || "").slice(0, 300);
    S.xNoteLoaded = true;
    if (S.page === "helpers") render();
  }).catch(() => {});
}

async function xOpen(row) {
  const pin = await askPin();
  if (!pin) return null;
  const opened = await call(`/api/connections/${encodeURIComponent(row.store_id || row.id)}/show`, {
    method: "POST",
    body: { payment_pin: pin },
  });
  const held = await decryptJson(S.odk, opened.iv, opened.ciphertext);
  let pack = null;
  try { pack = JSON.parse(String((held && held.secret) || "")); } catch { pack = null; }
  return { pin, pack: pack && typeof pack === "object" ? pack : null };
}

async function xRefresh(row, pin, pack) {
  const report = await call("/api/helpers/post-live", {
    method: "POST",
    body: {
      action: "refresh",
      client_id: String(row.client_id || "").slice(0, 200),
      client_secret: String(pack.client_secret || "").slice(0, 200),
      refresh_token: String(pack.refresh_token || "").slice(0, 2000),
    },
  });
  if (!report || !report.save || !report.access_token || !report.refresh_token) {
    return { ok: false, sentence: (report && report.sentence) || "Connect X again." };
  }
  const expiresAt = Date.now() + xLife(report.expires_in) * 1000;
  const next = {
    ...row,
    secret: JSON.stringify({
      access_token: String(report.access_token),
      refresh_token: String(report.refresh_token),
      expires_at: expiresAt,
      client_secret: String(pack.client_secret || ""),
    }),
  };
  try {
    await saveExisting("connection", next, pin);
  } catch {
    delete next.secret;
    return { ok: false, sentence: "Connect X again." };
  }
  delete next.secret;
  placeDoc("connection", next);
  return { ok: true, access: String(report.access_token), expiresAt };
}

async function connectX(el) {
  if (!helperOwner() || (S.config && S.config.mode === "demo")) return;
  const form = el && el.closest ? el.closest("form") : null;
  const data = form ? new FormData(form) : new FormData();
  const clientId = String(data.get("x_client") || "").trim().slice(0, 200);
  const clientSecret = String(data.get("x_secret") || "").slice(0, 200);
  if (clientId.length < 8 || clientSecret.length < 8) {
    S.error = "Use the client id and the client secret from the X app.";
    render();
    return;
  }
  const redirect = xRedirect();
  if (!redirect) {
    S.error = "Connect X needs the HTTPS address of this desk.";
    render();
    return;
  }
  const made = await pkce();
  const opened = await call("/api/helpers/post-live", {
    method: "POST",
    body: {
      action: "authorize",
      client_id: clientId,
      redirect_uri: redirect,
      state: made.state,
      code_challenge: made.challenge,
    },
  });
  if (!opened || !opened.url) {
    S.error = (opened && opened.sentence) || "Connect X again.";
    render();
    return;
  }
  if (!openSignIn(opened.url)) {
    S.error = "Connect X again.";
    render();
    return;
  }
  const back = await waitForCode(made.state, 180000);
  if (!back || back.problem || !back.code) {
    S.error = "Connect X again.";
    render();
    return;
  }
  const pin = await askPin();
  if (!pin) return;
  const linked = await call("/api/helpers/post-live", {
    method: "POST",
    body: {
      action: "connect",
      client_id: clientId,
      client_secret: clientSecret,
      redirect_uri: redirect,
      state: made.state,
      expect: made.state,
      code: back.code,
      verifier: made.verifier,
    },
  });
  if (!linked || !linked.save || !linked.access_token || !linked.refresh_token) {
    S.error = (linked && linked.sentence) || "Connect X again.";
    render();
    return;
  }
  const account = xAccountName(linked.account);
  const id = xConnectionId();
  const stored = {
    id,
    name: account || "X",
    kind: "x",
    account,
    client_id: clientId,
    secret: JSON.stringify({
      access_token: String(linked.access_token),
      refresh_token: String(linked.refresh_token),
      expires_at: Date.now() + xLife(linked.expires_in) * 1000,
      client_secret: clientSecret,
    }),
  };
  await saveNew("connection", stored, pin, { action: "helper_connect", target: id });
  delete stored.secret;
  placeDoc("connection", stored);
  const helper = helperById(S.pageId || "");
  if (helper) {
    const next = { ...helper, connection_id: id };
    await saveExisting("helper", next, null, { action: "helper_connect", target: helper.id });
    placeDoc("helper", next);
  }
  S.error = "";
  render();
}

async function postToX() {
  if (!helperOwner() || (S.config && S.config.mode === "demo")) return;
  const draft = savedPostDraft();
  if (!draft || !draft.key || draft.place !== "x") return;
  const row = xRow();
  if (!row) {
    S.error = "Save this connection, then post.";
    render();
    return;
  }
  const opened = await xOpen(row);
  if (!opened) return;
  const pack = opened.pack;
  if (!pack || !pack.access_token || !pack.refresh_token) {
    S.error = "Connect X again.";
    render();
    return;
  }
  let access = String(pack.access_token);
  let expiresAt = Number(pack.expires_at) || 0;
  let refreshed = false;
  if (expiresAt < Date.now() + 120000) {
    const fresh = await xRefresh(row, opened.pin, pack);
    if (!fresh.ok) {
      S.error = fresh.sentence;
      render();
      return;
    }
    access = fresh.access;
    expiresAt = fresh.expiresAt;
    refreshed = true;
  }
  const body = {
    action: "publish",
    text: String(draft.text || "").slice(0, 2000),
    key: String(draft.key || "").slice(0, 64),
    access_token: access,
    expires_at: expiresAt,
    account: xAccountName(row.account),
  };
  if (S.postPicture) body.picture = String(S.postPicture);
  let report = await call("/api/helpers/post-live", { method: "POST", body });
  if (report && report.need_refresh && !refreshed) {
    const fresh = await xRefresh(row, opened.pin, pack);
    if (!fresh.ok) {
      S.error = fresh.sentence;
      render();
      return;
    }
    body.access_token = fresh.access;
    body.expires_at = fresh.expiresAt;
    report = await call("/api/helpers/post-live", { method: "POST", body });
  }
  rememberPostDraft({
    ...draft,
    ok: !!(report && report.ok),
    sentence: report && report.sentence,
    published: !!(report && report.published),
    price: (report && report.price) || draft.price,
  });
  if (report && report.published) {
    S.postPicture = "";
    await closeDraftJob(draft.job, "published");
  }
  S.error = "";
  render();
}

async function disconnectX() {
  if (!helperOwner() || (S.config && S.config.mode === "demo")) return;
  const row = xRow();
  if (!row) return;
  const opened = await xOpen(row);
  if (!opened) return;
  const pack = opened.pack || {};
  const report = await call("/api/helpers/post-live", {
    method: "POST",
    body: {
      action: "disconnect",
      client_id: String(row.client_id || "").slice(0, 200),
      client_secret: String(pack.client_secret || "").slice(0, 200),
      refresh_token: String(pack.refresh_token || "").slice(0, 2000),
    },
  });
  if (!report || !report.ok) {
    S.error = (report && report.sentence) || "Connect X again.";
    render();
    return;
  }
  try {
    await call(recordUrl(row.id), { method: "DELETE", body: { payment_pin: opened.pin } });
  } catch {
    S.error = "X was disconnected. Remove the saved connection.";
    render();
    return;
  }
  await call("/api/activity", { method: "POST", body: { action: "helper_disconnect", target: row.id } });
  S.docs.connections = (S.docs.connections || []).filter((item) => item && item.id !== row.id);
  S.postPicture = "";
  S.error = "";
  render();
}

async function attachXPicture(el) {
  if (!helperOwner() || (S.config && S.config.mode === "demo")) return;
  const file = el && el.files && el.files[0];
  if (!file) return;
  const drawn = await redrawPicture(file);
  if (!drawn || drawn.error || !drawn.data) {
    S.postPicture = "";
    S.error = (drawn && drawn.error) || "That picture could not be read.";
    render();
    return;
  }
  S.postPicture = String(drawn.data);
  S.error = "";
  render();
}

async function checkPracticeStock() {
  if (!helperOwner()) return;
  const report = await call("/api/helpers/practice-stock", { method: "POST", body: { action: "read" } });
  const rows = Array.isArray(report.rows) ? report.rows : [];
  const look = stockLook(null, rows, {
    deskOpen: true,
    now: Date.now(),
    files: [{ path: String(report.sheet || ""), modified: Date.now() }],
  });
  look.stamp = String(report.stamp || "");
  look.readAt = Date.now();
  rememberStockLook(look);
  S.error = "";
  render();
}

async function checkStockNow() {
  if (!helperOwner()) return;
  if (S.officeSupported === false) return;
  await ensureOfficeHandle();
  if (!S.officeHandle || S.officeLost) {
    const prior = savedStockLook() || {};
    S.stockLook = { ...prior, open: false, closed: "The desk is closed. This check is not running." };
    render();
    return;
  }
  const before = S.officeReadAt || 0;
  await refreshOffice(true);
  if ((S.officeReadAt || 0) === before) finishStockLook(true);
}

async function uploadStockFile(el) {
  if (!helperOwner()) return;
  const file = el.files && el.files[0];
  if (!file) return;
  const buf = new Uint8Array(await file.arrayBuffer());
  let sheets = [];
  const unread = [];
  try {
    sheets = await parseWorkbook(file.name, buf);
  } catch {
    unread.push(`${file.name} could not be read.`);
  }
  const rows = [];
  for (const sheet of sheets) {
    const mapping = mappingFromGrid(sheet.grid);
    if (!mapping || mapping.sheet_kind !== "inventory") {
      unread.push(`${file.name} / ${sheet.name} could not be read. Betty could not tell the columns.`);
      continue;
    }
    for (const row of applyMapping(sheet.grid, mapping, file.name, sheet.name)) rows.push(row);
  }
  const saved = savedStockLook();
  const look = stockLook(saved && saved.snap, rows, {
    deskOpen: true,
    now: Date.now(),
    files: [{ path: file.name, modified: file.lastModified }],
    unread,
  });
  look.readAt = Date.now();
  rememberStockLook(look);
  render();
}

async function mapNextOffice() {
  const queue = S.officeQueue || [];
  while (queue.length) {
    const item = queue[0];
    const maps = (S.docs.office && S.docs.office.maps) || [];
    const skipped = (S.docs.office && S.docs.office.skipped) || [];
    const step = officeMapStep(item, maps, skipped, S.officeMapped || 0);
    if (step.action === "bind") {
      queue.shift();
      bindSheetMap(item.path, item.sheet, adoptMap(step.match.map, step.match.headerRow));
      rebuildOfficeRows();
      continue;
    }
    if (step.action === "skip") {
      queue.shift();
      continue;
    }
    if (step.action === "more") {
      S.officeMapMore = true;
      S.officeProgress = "";
      render();
      return;
    }
    const total = S.officeTotal || queue.length;
    S.officeProgress = `Reading ${total - queue.length + 1} of ${total} sheets`;
    render();
    S.officeMapped = (S.officeMapped || 0) + 1;
    const officeBody = { file: item.path, sheet: item.sheet, grid: maskGrid(item.grid) };
    const officeNote = await jobNote("office", item.path || "", item.sheet || "");
    if (officeNote) officeBody.note = officeNote;
    const posted = await call("/api/office/map", { method: "POST", body: officeBody });
    const saved = await waitAi(posted);
    if (jobInterrupted(saved)) {
      await showInterrupt(posted && posted.ai_job, { kind: "office", id: item.path || "", typed: item.sheet || "" }, saved);
      queue.shift();
      continue;
    }
    if (saved && !saved.taken && posted && posted.ai_job) {
      await placeFinished(posted.ai_job, { kind: "office", id: item.path || "", typed: item.sheet || "" }, saved);
    }
    if (saved && saved.taken) {
      queue.shift();
      continue;
    }
    queue.shift();
    if (!saved || saved.ok === false || !saved.mapping) {
      S.officeMessage = (saved && saved.text) || "Betty isn't sure.";
      await keepOfficeSkip(step.fingerprint);
      continue;
    }
    const mapping = checkMapping(saved.mapping, item.grid);
    S.officeReview = reviewFrom(item, mapping, saved);
    S.officeMessage = mapping.sure ? "" : "Betty isn't sure.";
    await keepOfficeSkip(step.fingerprint);
    render();
    return;
  }
  S.officeMapMore = false;
  S.officeProgress = "";
  finishStockLook(false);
  if (!S.officeReview) render();
}

async function mapMoreOffice() {
  S.officeMapped = 0;
  S.officeMapMore = false;
  await mapNextOffice();
}

function officeRole(el) {
  if (!S.officeReview) return;
  const col = (S.officeReview.columns || []).find((row) => row.index === Number(el.dataset.index));
  if (col) col.role = el.value;
}

async function saveOfficeMap() {
  const review = S.officeReview;
  if (!review || !officeOwner()) return;
  const checked = checkMapping({
    sheet_kind: review.sheet_kind,
    period: review.period,
    layout: review.layout,
    columns: review.columns,
  }, review.grid);
  const sameKind = checked.sheet_kind === review.sheet_kind;
  const sameCols = JSON.stringify(checked.columns) === JSON.stringify(review.columns);
  if (!sameKind || !sameCols) {
    review.columns = checked.columns;
    review.sheet_kind = checked.sheet_kind;
    review.period = checked.period;
    review.layout = checked.layout;
    review.sure = !!checked.sure;
    S.officeMessage = checked.sure ? "" : "Betty isn't sure.";
    render();
    return;
  }
  const fingerprint = fingerprintFor(review.grid, checked);
  const savedMap = {
    fingerprint,
    sheet_kind: checked.sheet_kind,
    period: checked.period,
    layout: checked.layout,
    columns: checked.columns,
    sure: !!checked.sure,
  };
  const rec = officeRecord();
  rec.maps = (rec.maps || []).filter((map) => map.fingerprint !== fingerprint);
  rec.maps.push(savedMap);
  rec.maps = rec.maps.slice(-80);
  rec.skipped = forgetSkip(rec.skipped, [fingerprint, headerKey((review.grid && review.grid[0]) || [])]);
  await saveOfficeRecord(rec);
  bindSheetMap(review.file, review.sheet, savedMap);
  S.officeReview = null;
  S.officeMessage = "";
  rebuildOfficeRows();
  await mapNextOffice();
}

async function refreshOffice(force) {
  const pressed = !!(force && force.dataset && force.dataset.action === "office-refresh");
  if (!S.officeSupported || !S.officeHandle) {
    if (pressed) told("Connect a folder first (Settings > Office)");
    return;
  }
  await ensureOfficeHandle();
  if (S.officeHandle && !(S.officeFiles || []).length) await loadOfficeFiles();
  const stale = !S.officeReadAt || Date.now() - S.officeReadAt > 120000;
  const ticked = (S.officeFiles || []).some((file) => file.ticked);
  if ((force || stale) && ticked && S.officeHandle && !S.officeLost && !officeReading) await readOfficeFiles();
  else {
    showStock();
    render();
  }
}

function reviewOfficeVendors() {
  const rows = (S.officeVendorChanges || []).length ? S.officeVendorChanges : (S.officeRows || []);
  S.officePreview = vendorPreview(rows, (S.docs && S.docs.vendors) || []);
  render();
}

async function importOfficeVendors() {
  if (!officeOwner()) return;
  const preview = S.officePreview || [];
  if (!preview.length) return;
  const rec = officeRecord();
  const snap = [...(rec.vendor_snap || [])];
  for (let index = 0; index < preview.length; index += 1) {
    const item = preview[index];
    const row = item.row || {};
    if (item.kind === "vendor") {
      const existing = item.match || vendorMatch(row, S.docs.vendors || []);
      if (existing) {
        const next = {
          ...existing,
          legal_name: row.vendor_name || existing.legal_name,
          website: row.website || existing.website,
          phone: row.phone || existing.phone,
          email: row.email || existing.email,
          terms: row.terms || existing.terms,
          notes: row.notes || existing.notes,
          account_number: row.account_number || existing.account_number,
          updated: S.today,
        };
        const saved = await commitVendor(next, existing, { action: "vendor_change", target: next.id });
        if (!saved) return;
        const index = S.docs.vendors.findIndex((vendor) => vendor.id === next.id);
        if (index >= 0) S.docs.vendors[index] = next;
      } else {
        const id = importRowId("office-v", index, "v");
        const vendor = {
          id,
          legal_name: row.vendor_name || "",
          dba: "",
          vendor_type: "supplier",
          active: true,
          website: row.website || "",
          pay_site: "",
          account_number: row.account_number || "",
          phone: row.phone || "",
          email: row.email || "",
          terms: row.terms || "Net 30",
          notes: row.notes || "",
          contacts: [],
          created: S.today,
          updated: S.today,
          is_new: true,
        };
        const saved = await commitVendor(vendor, null, { action: "vendor_create", target: id });
        if (!saved) return;
        releaseImportRow("office-v", index, "v");
        S.docs.vendors.push(vendor);
      }
      const name = row.vendor_name || "";
      const entry = { file: row.file || "", name, website: domainOf(row.website), account: row.account_number ? maskAccount(row.account_number) : "" };
      const prior = snap.findIndex((itemSnap) => itemSnap.file === entry.file && String(itemSnap.name || "").toLowerCase() === name.toLowerCase());
      if (prior >= 0) snap[prior] = entry;
      else snap.push(entry);
    } else if (item.kind === "contact" && row.contact_name) {
      const vendor = item.match || (row.vendor_name ? vendorMatch({ vendor_name: row.vendor_name, website: row.website }, S.docs.vendors || []) : null);
      const nameKey = String(row.contact_name).toLowerCase();
      const dup = (S.docs.contacts || []).some((person) => String(person.name || "").toLowerCase() === nameKey && (!vendor || person.vendor_id === vendor.id));
      if (dup) continue;
      const notes = row.notes || "";
      if (notesBlocked([row.contact_name, row.contact_role, row.phone, row.email, notes].filter(Boolean).join(" "))) {
        S.error = "Leave SSN, pay, and bank numbers out of contacts.";
        continue;
      }
      const person = {
        id: `c-${Date.now()}-${Math.random().toString(16).slice(2, 6)}`,
        group: "employee",
        name: row.contact_name,
        role: row.contact_role || "",
        phone: row.phone || "",
        email: row.email || "",
        notes,
        vendor_id: vendor ? vendor.id : "",
      };
      await saveNew("contact", person);
      S.docs.contacts = S.docs.contacts || [];
      S.docs.contacts.push(person);
      if (vendor) {
        const contacts = [...(vendor.contacts || [])];
        if (!contacts.some((itemContact) => String(itemContact.name || "").toLowerCase() === nameKey)) {
          contacts.push({ name: person.name, role: person.role, email: person.email, phone: person.phone, notes: "" });
          vendor.contacts = contacts;
          await saveExisting("vendor", vendor, null, { action: "vendor_change", target: vendor.id });
        }
      }
    }
  }
  rec.vendor_snap = snap.slice(-200);
  await saveOfficeRecord(rec);
  S.officePreview = vendorPreview(S.officeRows || [], S.docs.vendors || []);
  S.officeChanged = "";
  S.officeMessage = "Imported.";
  render();
}

async function fileByPath(path) {
  const cached = officeCache.get(path);
  if (cached && cached.fileHandle) return cached.fileHandle;
  if (!S.officeHandle) await ensureOfficeHandle();
  if (!(S.officeFiles || []).length) await loadOfficeFiles();
  const listed = (S.officeFiles || []).find((file) => file.path === path);
  return listed && listed.handle;
}

async function rereadFile(path, handle) {
  const file = await handle.getFile();
  const buf = new Uint8Array(await file.arrayBuffer());
  const sheets = await parseWorkbook(path, buf);
  const entry = officeCache.get(path) || { sheets: [], fileHandle: handle };
  const previous = entry.sheets || [];
  entry.modified = file.lastModified;
  entry.fileHandle = handle;
  entry.sheets = sheets.map((sheet) => {
    const prev = previous.find((item) => item.name === sheet.name);
    return {
      name: sheet.name,
      grid: sheet.grid,
      csv: sheet.csv || (prev && prev.csv) || null,
      mapping: prev && (prev.mapping || (prev.hit && prev.hit.map)),
      hit: prev && prev.hit,
    };
  });
  officeCache.set(path, entry);
  return entry;
}

async function changedOfficeValue(row) {
  const handle = await fileByPath(row.file);
  if (!handle) {
    S.officeLost = true;
    throw new Error("Betty can't read that folder.");
  }
  let file;
  try {
    file = await handle.getFile();
  } catch {
    S.officeLost = true;
    throw new Error("Betty can't read that folder.");
  }
  if (file.lastModified === row.modified) return null;
  const buf = new Uint8Array(await file.arrayBuffer());
  const sheets = await parseWorkbook(row.file, buf);
  const sheet = sheets.find((item) => item.name === row.sheet) || sheets[0];
  const cell = row.cell || {};
  const value = sheet ? String(((sheet.grid[cell.row - 1] || [])[cell.col]) ?? "") : "";
  await rereadFile(row.file, handle);
  rebuildOfficeRows();
  return value;
}

async function backupOfficeFile(fileHandle, path) {
  const root = S.officeHandle;
  if (!root || typeof root.getDirectoryHandle !== "function") throw new Error("Betty can't read that folder.");
  const state = await officePermission(root, true, true);
  if (state !== "granted") throw new Error("Betty needs permission to change the files.");
  let dir;
  try {
    dir = await root.getDirectoryHandle("Betty backups", { create: true });
  } catch {
    throw new Error(LOCK_MESSAGE);
  }
  const stamp = new Date().toISOString().replace(/[:.]/g, "-");
  const backupName = `${stamp}-${String(path || "sheet").split("/").pop()}`;
  const dest = await dir.getFileHandle(backupName, { create: true });
  const src = await fileHandle.getFile();
  const bytes = new Uint8Array(await src.arrayBuffer());
  const writable = await dest.createWritable();
  await writable.write(bytes);
  await writable.close();
  return { name: backupName, bytes };
}

async function pruneOfficeBackups(path) {
  if (!S.officeHandle || typeof S.officeHandle.getDirectoryHandle !== "function") return;
  let dir;
  try {
    dir = await S.officeHandle.getDirectoryHandle("Betty backups");
  } catch {
    return;
  }
  const base = String(path || "sheet").split("/").pop();
  const files = [];
  for await (const [name, handle] of dir.entries()) {
    if (!handle || handle.kind === "directory" || !name.endsWith(`-${base}`)) continue;
    try {
      const file = await handle.getFile();
      files.push({ name, modified: file.lastModified });
    } catch { /* skip a copy we cannot read */ }
  }
  for (const name of keptBackups(files, Date.now()).drop) {
    try { await dir.removeEntry(name); } catch { /* leave a copy we cannot delete */ }
  }
}

async function writeHandle(fileHandle, bytes, original) {
  let writable;
  try {
    writable = await fileHandle.createWritable();
  } catch {
    throw new Error(LOCK_MESSAGE);
  }
  try {
    await writable.write(bytes);
    await writable.close();
  } catch {
    try { await writable.abort(); } catch { /* the writer already closed */ }
    if (original) {
      try {
        const again = await fileHandle.createWritable();
        await again.write(original);
        await again.close();
      } catch { /* the backup folder still has the copy */ }
    }
    throw new Error(LOCK_MESSAGE);
  }
}

async function logOfficeChange(note) {
  const enc = await encryptJson(S.bdk, {
    file: note.file || "",
    sheet: note.sheet || "",
    item: note.item || "",
    old: note.old ?? "",
    new: note.new ?? "",
    backup: note.backup || "",
    row: note.row || 0,
    col: note.col || 0,
    cells: note.cells || [],
    target: note.target || "cell",
    op: note.op || "set",
    after: note.after || "",
  });
  await call("/api/activity", {
    method: "POST",
    body: {
      action: note.action,
      target: String(note.target || "cell").slice(0, 80),
      details_iv: enc.iv,
      details_ct: enc.ciphertext,
    },
  });
  rememberActivity(await call("/api/activity"));
  await decryptOfficeNotes();
}

async function decryptOfficeNotes() {
  if (!S.bdk) return;
  const notes = {};
  for (const row of S.activity || []) {
    if (row.action !== "office_write" && row.action !== "office_undo") continue;
    if (!row.details_iv || !row.details_ct || !row.entry_hash) continue;
    try {
      notes[row.entry_hash] = await decryptJson(S.bdk, row.details_iv, row.details_ct);
    } catch { /* leave that line off the log */ }
  }
  S.officeNotes = notes;
}

function officeRowById(id) {
  return (S.officeRows || []).find((row) => row.id === id) || (S.officeHits || []).find((row) => row.id === id);
}

async function writeOfficeCell(row, value, target) {
  const kind = sheetFileKind(row.file);
  if (kind !== "csv" && kind !== "xlsx") throw new Error("Betty can change .xlsx and .csv files.");
  const handle = await fileByPath(row.file);
  if (!handle) throw new Error("Betty can't read that folder.");
  const fresh = await changedOfficeValue(row);
  if (fresh !== null) return fresh;
  const cell = row.cell;
  if (!cell) throw new Error("Betty isn't sure.");
  if (kind === "xlsx") {
    const live = new Uint8Array(await (await handle.getFile()).arrayBuffer());
    if (await xlsxFormulaCell(live, row.sheet, cell.row, cell.col)) return { formula: true };
  }
  const backup = await backupOfficeFile(handle, row.file);
  let next;
  if (kind === "csv") {
    const parsed = parseCsv(new TextDecoder().decode(backup.bytes));
    next = new TextEncoder().encode(writeCsv(editCsvGrid(parsed.grid, [{ row: cell.row, col: cell.col, value }]), parsed));
  } else {
    next = await setXlsxCell(backup.bytes, row.sheet, cell.row, cell.col, value);
  }
  await writeHandle(handle, next, backup.bytes);
  await pruneOfficeBackups(row.file);
  await logOfficeChange({
    action: "office_write",
    op: "set",
    target,
    file: row.file,
    sheet: row.sheet,
    item: row.item_name || row.item_code || "",
    old: row.quantity_on_hand ?? "",
    new: String(value),
    backup: backup.name,
    row: cell.row,
    col: cell.col,
    cells: [{ row: cell.row, col: cell.col }],
    after: await fileFingerprint(next),
  });
  await rereadFile(row.file, handle);
  rebuildOfficeRows();
  return null;
}

async function setOfficeQty(el) {
  if (!officeOwner() || !(S.docs.office && S.docs.office.write_back)) return;
  const row = officeRowById(el.dataset.id);
  if (!row) return;
  const qty = String(new FormData(el.form).get("qty") || "").trim();
  if (parseNumber(qty) === null) {
    S.officeMessage = "Type a number.";
    render();
    return;
  }
  const fresh = await writeOfficeCell(row, qty, "on_hand");
  if (fresh && fresh.formula) {
    S.officeMessage = FORMULA_CELL_TEXT;
    render();
    return;
  }
  if (fresh !== null) {
    S.officeMessage = `That file changed. On hand is now ${fresh}. Save again if you still want to change it.`;
    render();
    return;
  }
  S.officeMessage = "Saved.";
  render();
}

function salesTarget() {
  for (const [path, entry] of officeCache) {
    for (const sheet of entry.sheets || []) {
      const mapping = sheet.mapping || (sheet.hit && sheet.hit.map);
      if (!mapping) continue;
      if (mapping.sheet_kind !== "sales_detail" && mapping.sheet_kind !== "sales_summary") continue;
      if (mapping.layout && mapping.layout.periods === "columns") continue;
      return { path, entry, sheet, mapping };
    }
  }
  return null;
}

async function addOfficeSale(el) {
  if (!officeOwner() || !(S.docs.office && S.docs.office.write_back)) return;
  const form = new FormData(el.form);
  const item = String(form.get("item") || "").trim();
  const qty = String(form.get("qty") || "").trim();
  const amount = String(form.get("amount") || "").trim();
  const target = salesTarget();
  if (!target) {
    S.officeMessage = "Betty isn't sure where to add that sale.";
    render();
    return;
  }
  const kind = sheetFileKind(target.path);
  if (kind !== "csv" && kind !== "xlsx") {
    S.officeMessage = "Betty can change .xlsx and .csv files.";
    render();
    return;
  }
  const handle = target.entry.fileHandle;
  if (!handle) throw new Error("Betty can't read that folder.");
  let file;
  try { file = await handle.getFile(); } catch {
    S.officeLost = true;
    throw new Error("Betty can't read that folder.");
  }
  if (file.lastModified !== target.entry.modified) {
    await rereadFile(target.path, handle);
    rebuildOfficeRows();
    S.officeMessage = "That file changed. Read it again before adding a sale.";
    render();
    return;
  }
  const cols = target.mapping.columns || [];
  const colOf = (role) => {
    const found = cols.find((col) => col.role === role);
    return found ? found.index : -1;
  };
  const cells = [];
  const put = (role, value) => {
    const col = colOf(role);
    if (col < 0 || value === "") return;
    cells.push({ col, value });
  };
  put("item_name", item);
  put("quantity_sold", qty);
  put("sale_amount", amount);
  put("sale_date", S.today);
  if (!cells.length) {
    S.officeMessage = "Betty isn't sure where to add that sale.";
    render();
    return;
  }
  const end = Number(target.mapping.layout && target.mapping.layout.table_end) || target.sheet.grid.length;
  const atRow = end + 1;
  const backup = await backupOfficeFile(handle, target.path);
  let next;
  if (kind === "csv") {
    const parsed = parseCsv(new TextDecoder().decode(backup.bytes));
    const grid = parsed.grid.map((line) => [...line]);
    const added = [];
    for (const cell of cells) {
      while (added.length <= cell.col) added.push("");
      added[cell.col] = String(cell.value);
    }
    grid.splice(Math.max(0, atRow - 1), 0, added);
    next = new TextEncoder().encode(writeCsv(grid, parsed));
  } else {
    next = await addXlsxRow(backup.bytes, target.sheet.name, atRow, cells);
  }
  await writeHandle(handle, next, backup.bytes);
  await pruneOfficeBackups(target.path);
  await logOfficeChange({
    action: "office_write",
    op: "insert",
    target: "sale",
    file: target.path,
    sheet: target.sheet.name,
    item,
    old: "",
    new: amount || qty,
    backup: backup.name,
    row: atRow,
    col: cells[0].col,
    cells: cells.map((cell) => ({ row: atRow, col: cell.col })),
    after: await fileFingerprint(next),
  });
  await rereadFile(target.path, handle);
  rebuildOfficeRows();
  S.officeMessage = "Saved.";
  render();
}

async function undoOffice(el) {
  if (!officeOwner()) return;
  const note = (S.officeNotes || {})[el.dataset.id];
  if (!note || !note.backup) return;
  const handle = await fileByPath(note.file);
  if (!handle || !S.officeHandle) {
    S.officeLost = true;
    S.officeMessage = "Betty can't read that folder.";
    render();
    return;
  }
  const kind = sheetFileKind(note.file);
  if (kind !== "csv" && kind !== "xlsx") throw new Error("Betty can change .xlsx and .csv files.");
  const backups = await S.officeHandle.getDirectoryHandle("Betty backups");
  const backupHandle = await backups.getFileHandle(note.backup);
  const backupBytes = new Uint8Array(await (await backupHandle.getFile()).arrayBuffer());
  const liveBytes = new Uint8Array(await (await handle.getFile()).arrayBuffer());
  if (note.after) {
    const now = await fileFingerprint(liveBytes);
    if (now !== note.after) {
      S.officeMessage = "That file changed since this edit. Undo was not applied.";
      render();
      return;
    }
  }
  if (note.op === "insert") {
    if (!note.after) {
      S.officeMessage = "That file changed since this edit. Undo was not applied.";
      render();
      return;
    }
    let removed;
    if (kind === "csv") {
      const parsed = parseCsv(new TextDecoder().decode(liveBytes));
      const grid = parsed.grid.map((line) => [...line]);
      const index = Math.max(0, Number(note.row) - 1);
      if (index < grid.length) grid.splice(index, 1);
      removed = new TextEncoder().encode(writeCsv(grid, parsed));
    } else {
      removed = await deleteXlsxRow(liveBytes, note.sheet, note.row);
    }
    await writeHandle(handle, removed, liveBytes);
    await pruneOfficeBackups(note.file);
    await logOfficeChange({
      action: "office_undo",
      op: "delete",
      target: note.target || "sale",
      file: note.file,
      sheet: note.sheet,
      item: note.item || "",
      old: note.new ?? "",
      new: "",
      backup: note.backup,
      row: note.row,
      col: note.col,
      cells: [],
      after: await fileFingerprint(removed),
    });
    await rereadFile(note.file, handle);
    rebuildOfficeRows();
    S.officeMessage = "Undone.";
    render();
    return;
  }
  const edits = Array.isArray(note.cells) && note.cells.length ? note.cells : [{ row: note.row, col: note.col }];
  const filled = [];
  for (const edit of edits) {
    let oldValue = "";
    if (kind === "csv") {
      const parsed = parseCsv(new TextDecoder().decode(backupBytes));
      oldValue = String(((parsed.grid[edit.row - 1] || [])[edit.col]) ?? "");
    } else {
      oldValue = await readBackupCell(backupBytes, note.sheet, edit.row, edit.col);
    }
    filled.push({ row: edit.row, col: edit.col, value: oldValue });
  }
  let next;
  if (kind === "csv") {
    const parsed = parseCsv(new TextDecoder().decode(liveBytes));
    next = new TextEncoder().encode(writeCsv(editCsvGrid(parsed.grid, filled), parsed));
  } else {
    next = await restoreXlsxCells(liveBytes, backupBytes, note.sheet, filled);
  }
  await writeHandle(handle, next, liveBytes);
  await pruneOfficeBackups(note.file);
  await logOfficeChange({
    action: "office_undo",
    target: note.target || "cell",
    file: note.file,
    sheet: note.sheet,
    item: note.item || "",
    old: note.new ?? "",
    new: filled[0] ? filled[0].value : "",
    backup: note.backup,
    row: note.row,
    col: note.col,
    cells: filled.map((edit) => ({ row: edit.row, col: edit.col })),
  });
  await rereadFile(note.file, handle);
  rebuildOfficeRows();
  S.officeMessage = "Undone.";
  render();
}

async function draftReorder() {
  if (!officeOwner()) return;
  const plan = draftPlan(S.officeRows || [], (S.docs && S.docs.vendors) || [], (S.docs && S.docs.poDrafts) || []);
  let made = 0;
  for (let index = 0; index < plan.make.length; index += 1) {
    const item = plan.make[index];
    const id = importRowId("po", index, "po");
    const draft = reorderRecord({
      vendorId: item.vendorId,
      amountCents: item.amountCents,
      notes: item.notes,
      lines: item.lines,
    });
    draft.id = id;
    await saveNew("po_draft", draft);
    releaseImportRow("po", index, "po");
    S.docs.poDrafts = S.docs.poDrafts || [];
    S.docs.poDrafts.push(draft);
    made += 1;
  }
  if (plan.missing.length) S.officeMessage = "Add the supplier first for those lines.";
  else if (made) S.officeMessage = "Draft reorder saved. Enter the real invoice before it can be approved or paid. A draft is not an order. Nothing goes to a supplier.";
  else if (plan.skip.length) S.officeMessage = "That draft is already here. A draft is not an order. Nothing goes to a supplier.";
  else S.officeMessage = "Nothing is low.";
  render();
}

async function saveDraftInvoice(el) {
  if (!officeOwner()) return;
  const draft = (S.docs.poDrafts || []).find((row) => row.id === el.dataset.id);
  const invoice = String(new FormData(el.form).get("invoice_number") || "");
  const built = billFromDraft(draft, invoice);
  if (!built.record) {
    S.officeMessage = built.error || draftRefusal(draft);
    render();
    return;
  }
  const id = `b-${crypto.randomUUID ? crypto.randomUUID() : Date.now()}`;
  const bill = { ...built.record, id };
  await saveNew("bill", bill, null, { action: "bill_add", target: id });
  S.docs.bills = S.docs.bills || [];
  S.docs.bills.push(bill);
  if (draft) {
    draft.invoice_number = bill.invoice_number;
    draft.billed_id = id;
    try { await saveExisting("po_draft", draft); } catch { /* the bill is already saved */ }
  }
  S.officeMessage = "Saved as a bill.";
  render();
}

async function useWebsiteAsPaySite(el) {
  if (!officeOwner()) return;
  const vendor = (S.docs.vendors || []).find((row) => row.id === el.dataset.id);
  if (!vendor || !vendor.website || vendor.website === vendor.pay_site) return;
  const prev = { ...vendor };
  vendor.pay_site = vendor.website;
  vendor.updated = S.today;
  const saved = await commitVendor(vendor, prev, { action: "vendor_change", target: vendor.id });
  if (!saved) {
    vendor.pay_site = prev.pay_site;
    return;
  }
  render();
}

function showAccount(el) {
  if (!officeOwner()) return;
  S.accountOpen = S.accountOpen === el.dataset.id ? "" : el.dataset.id;
  render();
}

function showCatching(on, message) {
  if (typeof document === "undefined" || !document.body) return;
  const node = document.getElementById("catching");
  if (!on) {
    if (node) node.remove();
    return;
  }
  const text = message ? String(message) : "Betty is catching up";
  if (node) {
    node.textContent = text;
    return;
  }
  const line = document.createElement("p");
  line.id = "catching";
  line.className = "banner-demo";
  line.setAttribute("role", "status");
  line.textContent = text;
  document.body.prepend(line);
}

function ensureReachWatch() {
  if (S.reachWatch) return;
  S.reachWatch = setInterval(() => {
    fetch("/api/health", { headers: { Accept: "application/json" } })
      .then((res) => { if (res.ok) noteReach(true); })
      .catch(() => {});
  }, 2000);
  if (S.reachWatch.unref) S.reachWatch.unref();
}

function noteReach(up) {
  const page = typeof document !== "undefined" && document.body ? document.body : null;
  if (up) {
    if (S.reachWatch) {
      clearInterval(S.reachWatch);
      S.reachWatch = 0;
    }
    const banner = page && document.getElementById("offline-banner");
    if (banner) banner.remove();
    if (!S.config && !S.booting) bootSession().catch(() => {});
    return;
  }
  if (S.bdk && S.screen === "app") {
    if (page && !document.getElementById("offline-banner")) {
      const banner = document.createElement("div");
      banner.id = "offline-banner";
      banner.className = "banner-bad";
      banner.innerHTML = `<h1>You're offline</h1><p class="lede">Agent Betty couldn't reach its server. The page will try again when the network is back.</p>`;
      page.prepend(banner);
    }
    ensureReachWatch();
    return;
  }
  if (S.screen !== "offline") {
    S.screenBefore = S.screen || "landing";
    S.screen = "offline";
    render();
  }
  ensureReachWatch();
}

function noteReturn() {
  const back = signInReturn(location.hash || "");
  S.returnWhy = back.why;
  if (!back.place) return;
  try { sessionStorage.setItem("ab.place", back.place); } catch { /* private mode */ }
}

async function openSession() {
  const generation = (S.connectGen || 0) + 1;
  S.connectGen = generation;
  S.connecting = true;
  S.connectGaveUp = false;
  render();
  await new Promise((resolve) => {
    let settled = false;
    const finish = (mode) => {
      if (settled || S.connectGen !== generation) {
        resolve();
        return;
      }
      settled = true;
      clearTimeout(S.connectTimer);
      S.connectTimer = 0;
      S.connecting = false;
      if (mode === "offline") {
        S.connectGaveUp = true;
        S.screen = "offline";
      }
      render();
      resolve();
    };
    S.connectTimer = setTimeout(() => {
      if (connectScreen(CONNECT_GIVE_UP_MS) !== "offline") return;
      finish("offline");
    }, CONNECT_GIVE_UP_MS);
    if (S.connectTimer && S.connectTimer.unref) S.connectTimer.unref();
    resume().then(() => {
      if (settled || S.connectGen !== generation) {
        if (S.connectGaveUp) {
          S.screen = "offline";
          S.connecting = false;
          render();
        }
        return;
      }
      finish("ready");
    }).catch((error) => {
      if (settled || S.connectGen !== generation) return;
      if (error && error.removed) finish("ready");
      else finish("offline");
    });
  });
}

async function tryAgain() {
  if (!getToken()) {
    S.connecting = false;
    S.screen = S.screenBefore || "landing";
    S.screenBefore = "";
    render();
    return;
  }
  if (!S.config) {
    await bootSession();
    return;
  }
  await openSession();
}

async function bootSession() {
  if (S.booting) return;
  S.booting = true;
  try {
    const cfg = await api("/api/config");
    if (cfg.status === 0) {
      noteReach(false);
      return;
    }
    if (!cfg.ok) {
      showCatching(true);
      clearTimeout(S.bootTimer);
      S.bootTimer = setTimeout(() => { bootSession().catch(() => {}); }, 2000);
      if (S.bootTimer.unref) S.bootTimer.unref();
      return;
    }
    showCatching(false);
    const first = !S.config;
    S.config = cfg.data;
    usePaidActions(cfg.data && cfg.data.paid_log_actions);
    if (S.screen === "offline") S.screen = S.screenBefore || "landing";
    S.screenBefore = "";
    const banner = document.getElementById("offline-banner");
    if (banner) banner.remove();
    if (!S.loops) {
      S.loops = true;
      try { S.chromeDevice = sessionStorage.getItem("ab.chromeDevice") || ""; } catch { S.chromeDevice = ""; }
      pingChrome().catch(() => {});
      openDeskPort();
      S.liveTimer = setInterval(() => {
        if (S.screen === "app" && S.bdk) liveRefresh().catch(() => { showRefreshProblem(); });
      }, 20 * 1000);
      document.addEventListener("visibilitychange", () => {
        if (!document.hidden && S.screen === "app" && S.bdk) liveRefresh().catch(() => { showRefreshProblem(); });
      });
      S.buildTimer = setInterval(() => { watchBuild().catch(() => {}); }, 60 * 1000);
      armIntakeWatch();
      window.addEventListener("focus", () => { watchBuild().catch(() => {}); });
      armStayWarning();
    }
    if (first) {
      if (getToken()) await openSession();
      else {
        noteReturn();
        render();
      }
    }
  } finally {
    S.booting = false;
  }
}

export async function start() {
  try { setClock24(localStorage.getItem("ab.clock24") === "1"); } catch { /* private mode */ }
  if (S.bootBound) {
    await bootSession();
    return;
  }
  S.bootBound = true;
  installWordHelp();
  bindNet({ catching: showCatching, reach: noteReach });
  bindAuthLost(() => {
    const place = S.screen === "app" ? String(location.hash || "") : "";
    wipeSession().then(() => {
      if (place.startsWith("#/") && place.length < 200) {
        try { sessionStorage.setItem("ab.place", place); } catch { /* private mode */ }
      }
      S.screen = "landing";
      S.error = "Sign in again";
      S.busy = "";
      render();
    });
  });
  const prefs = loadSheetPrefs();
  S.sheet.hidden = prefs.hidden;
  S.sheet.sort = prefs.sort;
  refreshToday();
  window.addEventListener("beforeinstallprompt", (event) => {
    event.preventDefault();
    S.installPrompt = event;
    render();
  });
  window.addEventListener("beforeunload", (event) => {
    if (!formIsDirty()) return;
    event.preventDefault();
    event.returnValue = "Save your work. Unsaved changes will be lost.";
  });
  window.addEventListener("resize", () => {
    if (S.screen === "app" && S.page === "dashboard") {
      S.dashPasses = 0;
      fitDashRows();
    }
  });
  registerActions({
    "try-again": tryAgain,
    "pwa-install": async () => {
      const prompt = S.installPrompt;
      if (!prompt || typeof prompt.prompt !== "function") return;
      S.installPrompt = null;
      await prompt.prompt();
      render();
    },
    "stale-save": guard(staleSave),
    "stale-drop": guard(staleDrop),
    "sign-in": guard(signIn),
    "open-company": guard(openCompany),
    "pick-company": guard(chooseCompany),
    "answer-invite": guard(answerInvite),
    "accept-invite": guard(replyInvite),
    "decline-invite": guard(replyInvite),
    "start-tour": guard(startTour),
    "tour-back": tourBack,
    "tour-next": tourNext,
    "tour-skip": tourSkip,
    "terms-tick": termsTick,
    "terms-continue": guard(termsContinue),
    "open-notice": guard(openNotice),
    "open-demo-notice": guard(openDemoNotice),
    "close-notice": closeNotice,
    "save-name": guard(saveName),
    "vault-sign": guard(vaultSign),
    "save-pins": guard(savePins),
    "save-setup-pins": guard(saveSetupPins),
    "unlock": guard(unlock),
    "log-off": guard(logOff),
    "remove-computer": guard(removeComputer),
    "reload-me": guard(async () => { await refreshMe(); await resume(); }),
    "share-now": guard(async () => { await shareWaiting(true); }),
    "submit-pin": submitPin,
    "cancel-pin": cancelPin,
    "go-alerts": () => {
      const row = featureById(S.config && S.config.features, "alerts");
      location.hash = row && row.href ? row.href : "#/alerts";
    },
    "jump": (el) => { jumpTo(el && el.dataset && el.dataset.id); },
    "form-vendor": (el) => { pickFormVendor(el); },
    "toggle-more": () => { S.moreOpen = !S.moreOpen; render(); },
    "toast-close": toastClose,
    "copy-wallet": guard(copyWallet),
    "preview-role": guard(previewRole),
    "invite": guard(invite),
    "switch-save": guard(saveSwitches),
    "switch-yes": guard(yesSwitches),
    "switch-undo": guard(undoSwitches),
    "see-as": guard(seeAs),
    "lockout": guard(lockoutMember),
    "confirm-draft": guard(confirmDraft),
    "throw-draft": guard(throwDraft),
    "read-again": guard(readDraftAgain),
    "switch-starting": (el) => {
      S.switchPick = S.switchPick || {};
      S.switchPick[el.dataset.id] = String(el.value || "");
      render();
    },
    "next-add": guard(addNext),
    "handover-start": guard(startHandover),
    "handover-tick": guard(tickHandover),
    "handover-proof": guard(proveHandover),
    "handover-finish": guard(finishHandover),
    "next-pretend": guard(pretendDays),
    "next-finish": guard(finishNext),
    "next-up": guard(moveNext),
    "next-down": guard(moveNext),
    "next-remove": guard(removeNext),
    "next-answer": guard(answerNext),
    "next-take": guard(takeNext),
    "come-back": guard(comeBack),
    "role-member": guard(roleMember),
    "remove-member": guard(removeMember),
    "signout-member": guard(signoutMember),
    "request-pay": guard(requestPay),
    "approve": guard(approve),
    "open-mark": (el) => { S.markId = el.dataset.id; render(); },
    "mark-hand": guard(markHand),
    "edit-bill": (el) => { S.editing = true; goHash(`#/bill/${el.dataset.id}`); },
    "word-help": (el) => { openWordHelp(el); },
    "go-new-bill": () => { location.hash = "#/bill/new"; },
    "intake-folder": guard(pickIntakeFolder),
    "intake-now": guard(() => scanIntake(true)),
    "intake-files": (el) => { intakePicked(el).catch(() => {}); },
    "intake-drawer": guard(sendIntakeLetter),
    "save-bill": guard(saveBill),
    "bill-vendor": billVendor,
    "print-bill": guard(printBill),
    "print-receipt": guard(printReceipt),
    "reveal-login": guard(revealLogin),
    "edit-login": (el) => { S.loginEdit = el.dataset.id || "new"; render(); },
    "save-login": guard(saveLogin),
    "allow-bank": guard(allowBank),
    "backup-download": guard(backupDownload),
    "move-papers": guard(moveOlderFiles),
    "drawer-add": guard(addDrawer),
    "drawer-rename": guard(renameDrawer),
    "drawer-remove": guard(removeDrawer),
    "drawer-access": guard(saveDrawerAccess),
    "drawer-ask": guard(saveDrawerAsk),
    "drawer-pick": (el) => { S.drawerId = el.dataset.id || ""; render(); },
    "drawer-up": guard((el) => moveDrawer(el.dataset.id, -1)),
    "drawer-down": guard((el) => moveDrawer(el.dataset.id, 1)),
    "paper-files": (el) => { rememberPaperFiles(el.files); },
    "paper-clear": () => { S.paperFiles = []; S.paperHold = null; render(); },
    "paper-save": guard(savePaper),
    "paper-open": guard(openSavedPaper),
    "paper-hit": guard(openPaperHit),
    "paper-words": guard(savePaperWords),
    "paper-print-list": printPaperList,
    "paper-download": guard(downloadPaper),
    "paper-print": guard(printPaper),
    "paper-move": (el) => { S.paperMoveId = el.dataset.id || ""; S.paperRenameId = ""; render(); },
    "paper-rename": (el) => { S.paperRenameId = el.dataset.id || ""; S.paperMoveId = ""; render(); },
    "paper-replace": (el) => { S.paperReplace = el.dataset.id || ""; S.paperFiles = []; S.paperHold = null; render(); },
    "paper-move-save": guard(moveSavedPaper),
    "paper-rename-save": guard(renameSavedPaper),
    "paper-answered": guard(markPaperAnswered),
    "paper-date-yes": guard(acceptPaperDate),
    "paper-date-no": (el) => { declinePaperDate(el); },
    "paper-delete": guard(deleteSavedPaper),
    "paper-put-back": guard(putPaperBack),
    "paper-current": guard(makePaperCurrent),
    "hurry-copy": guard(copyHurryPhone),
    "hurry-pin": guard(pinHurryPaper),
    "hurry-unpin": guard(unpinHurryPaper),
    "hurry-remove-card": guard(removeHurryCard),
    "hurry-show-code": guard(showHurryCode),
    "hurry-hide-code": hideHurryCode,
    "hurry-remove-code": guard(removeHurryCode),
    "hurry-rename": guard(renameHurryGroup),
    "hurry-up": guard((el) => moveHurryGroup(el.dataset.id, -1)),
    "hurry-down": guard((el) => moveHurryGroup(el.dataset.id, 1)),
    "hurry-remove-group": guard(removeHurryGroup),
    "hurry-offer": guard(offerHurry),
    "hurry-skip": skipHurry,
    "hurry-save-card": guard(saveHurryCard),
    "hurry-save-code": guard(saveHurryCode),
    "hurry-print": printHurryWall,
    "hurry-pin-paper": pinPaperOnHurry,
    "hurry-pin-contact": pinContactOnHurry,
    "backup-file": guard((el) => { if (el.files && el.files[0]) S.backupFile = el.files[0]; }),
    "ai-cancel": () => { if (S.aiCancel) S.aiCancel.cancelled = true; },
    "open-job-retry": guard(retryHeldJob),
    "backup-preview": guard(backupPreview),
    "backup-restore": guard(backupRestore),
    "edit-vendor": () => {
      if (!S.me || S.me.effective_role !== "owner") return;
      S.editing = true;
      S.taxOpen = false;
      render();
    },
    "half-bill-clear": (el) => {
      clearHalfBill();
      dropBillFile();
      markFormSaved(el && el.form);
      render();
    },
    "show-tax": guard(showTax),
    "save-vendor": guard(saveVendor),
    "connect-chrome": guard(connectChrome),
    "ask-desk": guard(askDesk),
    "revoke-chrome": guard(revokeChrome),
    "archive-vendor": guard(archiveVendor),
    "sheet-tab": sheetTab,
    "sheet-view": sheetView,
    "sheet-sort": sheetSort,
    "sheet-filter": sheetFilter,
    "sheet-clear": sheetClear,
    "sheet-col": sheetCol,
    "sheet-open": sheetOpen,
    "export-xlsx": guard(exportXlsx),
    "export-csv": guard(exportCsvClick),
    "print-sheet": guard(printSheet),
    "print-history": guard(printHistory),
    "log-filter": logFilter,
    "export-log": guard(exportLog),
    "save-rules": guard(saveRules),
    "save-limit": guard(saveLimit),
    "save-sign-host": guard(saveSignHost),
    "save-models": guard(saveModels),
    "save-profile": guard(saveProfile),
    "setup-next": guard(setupNext),
    "setup-save": guard(setupSave),
    "setup-skip": guard(setupSkip),
    "setup-look": guard(setupLook),
    "setup-go": setupGo,
    "setup-open": setupOpen,
    "setup-dismiss": guard(setupDismiss),
    "setup-back": () => {
      const steps = setupSteps();
      const index = steps.indexOf(S.setupStep || 1);
      if (index > 0) setSetupStep(steps[index - 1]);
      S.error = "";
      render();
    },
    "pays-ack": (el) => {
      // The router delivers change for a checkbox, not the click.
      S.paysAck = !!(el && el.checked);
      localStorage.setItem("ab.paysAck", S.paysAck ? "1" : "0");
      S.error = "";
      if (S.paysAck) markSetup("pays").catch(() => {});
      render();
    },
    "setup-field": (el) => { S.setupDraft[el.name] = el.value; },
    "setup-vendor-field": (el) => { S.setupVendor[el.name] = el.value; },
    "setup-vendor-file": guard(setupVendorFile),
    "setup-map": (el) => {
      if (!S.setupImport) return;
      if (!S.setupImport.map) S.setupImport.map = {};
      S.setupImport.map[el.name] = el.value;
    },
    "setup-invite": guard(setupInvite),
    "toggle-account": () => { S.accountOpen = !S.accountOpen; render(); },
    "demo-reset": guard(resetDemo),
    "save-demo-caps": guard(saveDemoCaps),
    "add-tester": guard(addTester),
    "remove-tester": guard(removeTester),
    "remove-logo": guard(removeLogo),
    "show-profile-tax": () => { S.profileTax = true; render(); },
    "test-key": guard(testKey),
    "model-check": guard(modelCheck),
    "save-ai-budget": guard(saveAiBudget),
    "pay-now": guard(payNow),
    "pay-chrome": guard(payInChrome),
    "pay-agent-lcai": guard(payAgentLcai),
    "create-agent-key": guard(createAgentKey),
    "revoke-agent": guard(revokeAgent),
    "save-agent-settings": guard(saveAgentSettings),
    "read-outside-card": guard(readOutsideCard),
    "add-outside-agent": guard(addOutsideAgent),
    "remove-outside-agent": guard(removeOutsideAgent),
    "ask-outside": askOutside,
    "outside-agent": (el) => { if (S.outsideAsk) S.outsideAsk.agentId = el.value; },
    "outside-price": guard(outsidePrice),
    "outside-pay": guard(outsidePay),
    "outside-cancel": outsideCancel,
    "check-payment": guard(checkPayment),
    "resolve-paid": guard((el) => resolveHold(el, "paid_by_hand")),
    "resolve-retry": guard((el) => resolveHold(el, "not_paid")),
    "pay-code": guard(payCode),
    "pay-confirm": guard(payConfirm),
    "accept-check": guard(acceptCheck),
    "pay-cancel": guard(payCancel),
    "pay-test": guard(payTest),
    "save-anchor": guard(saveAnchor),
    "save-briefing": guard(saveBriefing),
    "mute-briefing": guard(muteBriefing),
    "toggle-voice": toggleVoice,
    "toggle-easy": toggleEasy,
    "save-jump": saveJump,
    "ask-speak": askSpeak,
    "draft-letter": draftBillLetter,
    "copy-letter": copyLetter,
    "copy-letter-template": copyLetterTemplate,
    "add-sign-host": guard(addSignHost),
    "remove-sign-host": guard(removeSignHost),
    "hand-over-sign-host": guard(handOverSignHost),
    "read-briefing": readBriefing,
    "print-briefing": printBriefing,
    "anchor-now": guard(anchorNow),
    "anchor-today": guard(anchorToday),
    "pick-template": (el) => { S.templateId = el.dataset.id || "basic"; render(); },
    "add-category": addCategory,
    "add-field": addField,
    "cat-up": (el) => moveCustomize(el, "categories", -1),
    "cat-down": (el) => moveCustomize(el, "categories", 1),
    "apply-template": guard(applyTemplate),
    "save-customize": guard(saveCustomize),
    "save-bills-setup": guard(saveBillsSetup),
    "save-approval-rules": guard(saveApprovalRules),
    "save-note": guard(saveNote),
    "open-contacts": guard(openContacts),
    "contact-tab": (el) => { S.contactTab = el.dataset.id || "all"; S.error = ""; render(); },
    "contact-search": (el) => { S.contactQuery = el.value || ""; render(); },
    "contact-file": guard(contactFile),
    "contact-map": (el) => {
      if (!S.contactImport) return;
      if (!S.contactImport.map) S.contactImport.map = {};
      S.contactImport.map[el.name] = el.value;
    },
    "contact-import": guard(importContacts),
    "save-contact": guard(saveContact),
    "contact-delete": guard(deleteContact),
    "contact-export-csv": guard(() => exportContacts("csv")),
    "contact-export-xlsx": guard(() => exportContacts("xlsx")),
    "save-contacts-role": guard(saveContactsRole),
    "open-policies": guard(openPolicies),
    "policy-search": (el) => { S.policyQuery = el.value || ""; render(); },
    "policy-template": guard(usePolicyTemplate),
    "save-policy": guard(savePolicy),
    "policy-delete": guard(deletePolicy),
    "policy-file": guard(policyFile),
    "open-messages": guard(openMessages),
    "message-thread": (el) => {
      S.messageThread = el.dataset.id || "team";
      const read = new Set(JSON.parse(sessionStorage.getItem("ab.messageRead") || "[]"));
      for (const row of S.messages || []) {
        const show = S.messageThread === "team" ? row.channel === "team"
          : S.messageThread === "betty" ? row.channel === "betty"
            : row.channel === "direct" && (row.sender_id === S.messageThread || row.recipient_id === S.messageThread);
        if (show) read.add(row.id);
      }
      sessionStorage.setItem("ab.messageRead", JSON.stringify([...read].slice(-400)));
      S.messageUnread = unreadCount(S.messages, read, (S.me && S.me.message_mute) || []);
      render();
    },
    "message-send": guard((el) => sendMessage(el.closest("form"))),
    "message-delete": guard(deleteMessage),
    "save-message-mute": guard((el) => saveMessageMute(el.closest("form"))),
    "ask-open": () => {
      S.askOpen = !S.askOpen;
      if (S.askOpen && !S.askHistory) S.askHistory = [];
      try { if (S.askOpen && !S.askHistory.length) S.askHistory = JSON.parse(sessionStorage.getItem("ab.ask") || "[]"); } catch { S.askHistory = []; }
      render();
    },
    "ask-clear": () => {
      S.askHistory = [];
      sessionStorage.removeItem("ab.ask");
      render();
    },
    "ask-send": guard((el) => sendAsk(el.closest("form"))),
    "ask-retry": guard(async (el) => {
      const question = String((el && el.dataset && el.dataset.question) || "").trim();
      if (!question) return;
      const form = document.createElement("form");
      const input = document.createElement("input");
      input.name = "question";
      input.value = question;
      form.append(input);
      await sendAsk(form);
    }),
    "ask-add-event": guard(addAskEvent),
    "ask-add-helper": guard(addAskHelper),
    "helper-offer": helperOffer,
    "helper-type": rememberHelperForm,
    "helpers-switch": guard(helpersSwitch),
    "helper-add-template": guard(addHelperTemplate),
    "helper-save": guard(saveHelper),
    "helper-pause": guard((el) => setHelperPaused(el, true)),
    "helper-resume": guard((el) => setHelperPaused(el, false)),
    "helper-remove": guard(removeHelper),
    "helper-drop-connection": guard(dropHelperConnection),
    "helper-keep-connection": keepHelperConnection,
    "helper-meet": () => { location.hash = "#/helpers/meeting"; },
    "helper-meet-start": guard(startMeeting),
    "helper-meet-pause": pauseMeeting,
    "helper-meet-next": () => stepMeeting(1),
    "helper-meet-skip": () => { if (S.meeting && S.meeting.lines) stepMeeting(S.meeting.lines.length); },
    "helper-meet-open": openSavedMeeting,
    "helper-meet-yes": guard((el) => answerMeetingTask(Number(el.dataset.index), "yes")),
    "helper-meet-no": guard((el) => answerMeetingTask(Number(el.dataset.index), "no")),
    "helper-meet-change": (el) => {
      S.taskEdit = `meet:${el.dataset.index}`;
      const task = S.meeting && S.meeting.tasks && S.meeting.tasks[Number(el.dataset.index)];
      S.taskText = task ? task.request : "";
      render();
    },
    "helper-meet-save": guard((el) => {
      const form = el.closest("form");
      const data = form ? new FormData(form) : new FormData();
      return answerMeetingTask(Number(el.dataset.index), "change", String(data.get("task_request") || S.taskText || ""));
    }),
    "helper-task-type": (el) => { S.taskText = String(el && el.value || ""); },
    "helper-task-yes": guard((el) => answerHelperTask(el, "yes")),
    "helper-task-no": guard((el) => answerHelperTask(el, "no")),
    "helper-task-change": (el) => { S.taskEdit = el.dataset.id || ""; S.taskText = ""; render(); },
    "helper-task-save": guard((el) => {
      const form = el.closest("form");
      const data = form ? new FormData(form) : new FormData();
      return answerHelperTask(el, "change", String(data.get("task_request") || S.taskText || ""));
    }),
    "helper-job-open": guard(openDraftJob),
    "helper-job-drop": guard(dropDraftJob),
    "helper-site-type": rememberSiteUrl,
    "helper-site-check": guard(() => checkSiteNow(false)),
    "helper-practice-check": guard(checkPracticeSite),
    "helper-site-words": guard(() => checkSiteNow(true)),
    "helper-site-stop": guard(stopSiteWords),
    "helper-draft-type": readSiteForm,
    "helper-practice-pages": guard(loadPracticePages),
    "helper-wp-save": guard(saveWordPress),
    "helper-wp-read": guard(readWordPress),
    "helper-site-draft": guard((el) => makeSiteDraft(el)),
    "helper-site-publish": guard(publishSiteDraft),
    "helper-site-dont": guard(dropSiteDraft),
    "helper-site-undo": guard(undoSiteDraft),
    "helper-site-copy": guard(copySiteText),
    "helper-post-type": readPostForm,
    "helper-post-draft": guard((el) => makePostDraft(el)),
    "helper-post-feed": guard(publishPostDraft),
    "helper-post-show": guard(loadPracticeFeed),
    "helper-post-said": guard(sayPosted),
    "helper-post-copy": guard(copyPostText),
    "helper-post-dont": guard(dropPostDraft),
    "helper-x-connect": guard(connectX),
    "helper-x-post": guard(postToX),
    "helper-x-disconnect": guard(disconnectX),
    "helper-x-picture": guard(attachXPicture),
    "helper-stock-check": guard(checkStockNow),
    "helper-stock-practice": guard(checkPracticeStock),
    "helper-stock-file": guard(uploadStockFile),
    "ask-other-when": (el) => useAskOther(el),
    "cal-view": (el) => { S.calView = el.dataset.view || "month"; render(); },
    "cal-today": () => { S.calCursor = S.today; S.calDay = S.today; render(); },
    "cal-move": (el) => {
      const view = S.easyOn ? "agenda" : (S.calView || "month");
      const dir = Number(el.dataset.dir) || 1;
      const cursor = S.calCursor || S.today;
      if (view === "week") S.calCursor = calAddDays(cursor, 7 * dir);
      else if (view === "agenda") S.calCursor = calAddDays(cursor, 30 * dir);
      else if (view === "day") {
        S.calCursor = calAddDays(cursor, dir);
        S.calDay = S.calCursor;
      } else S.calCursor = calAddMonths(cursor, dir);
      render();
    },
    "cal-day": (el) => { S.calDay = el.dataset.date || S.today; render(); },
    "cal-add": () => {
      S.calImportEdit = null;
      S.calDraft = { date: S.calDay || S.today, type: "appointment", remind: "1h", repeat: "none", shared: true };
      S.calOverlap = "";
      render();
    },
    "cal-close": () => {
      if (Number.isInteger(S.calImportEdit)) {
        S.calImportEdit = null;
        S.calDraft = null;
        S.calOverlap = "";
        S.error = "Edit discarded. The list is unchanged.";
        render();
        return;
      }
      S.calDraft = null;
      S.calOverlap = "";
      render();
    },
    "cal-save": guard(saveCalendar),
    "cal-when": guard(showTypedWhen),
    "cal-when-other": () => useCalendarOther(),
    "cal-delete": guard(deleteCalendar),
    "cal-filter": (el) => {
      S.calFilters = S.calFilters || {};
      S.calFilters[el.dataset.key] = !!el.checked;
      render();
    },
    "cal-member": (el, event) => {
      if (event && event.type !== "change") return;
      S.calFilters = S.calFilters || {};
      S.calFilters.member = el.value || "";
      render();
    },
    "cal-ics": guard(async () => {
      const event = S.calDraft;
      if (!event) return;
      const res = await call("/api/calendar/ics", { method: "POST", body: { events: [event], zone: calendarZone() } });
      if (!res || !res.ics) {
        S.error = "That file is not a calendar.";
        render();
        return;
      }
      downloadText("agent-betty.ics", res.ics);
    }),
    "cal-ics-range": guard(async () => {
      const res = await call("/api/calendar/ics", { method: "POST", body: { events: eventsInDays(90), zone: calendarZone() } });
      if (!res || !res.ics) {
        S.error = "That file is not a calendar.";
        render();
        return;
      }
      downloadText("agent-betty.ics", res.ics);
    }),
    "cal-import-tick": (el) => {
      const at = Number(el.dataset.at);
      if (!Array.isArray(S.calImportOn) || !Number.isInteger(at) || at < 0 || at >= S.calImportOn.length) return;
      S.calImportOn[at] = !!el.checked;
    },
    "cal-import-edit": (el) => {
      readImportTicks();
      const at = Number(el.dataset.at);
      const row = (S.calImport || [])[at];
      if (!row || !Number.isInteger(at)) return;
      S.calImportEdit = at;
      S.calDraft = { ...row };
      S.calOverlap = overlapNote(S.docs.events || [], S.calDraft);
      render();
    },
    "cal-import-save": guard(saveImported),
    "cal-import-close": () => {
      S.calImport = [];
      S.calImportOn = [];
      S.calImportSame = [];
      S.calImportEdit = null;
      S.calDraft = null;
      S.calOverlap = "";
      S.error = "Nothing was saved.";
      render();
    },
    "cal-ics-file": guard(async (el) => {
      const file = el.files && el.files[0];
      if (!file) return;
      if (file.size > 5 * 1024 * 1024) {
        el.value = "";
        S.error = "That file is over 5 MB.";
        render();
        return;
      }
      S.error = "Reading the file.";
      render();
      const res = await call("/api/calendar/read", { method: "POST", body: { text: await file.text(), zone: calendarZone() } });
      const parsed = Array.isArray(res && res.events) ? res.events : [];
      const note = String((res && res.note) || "");
      if (el) el.value = "";
      if (!parsed.length) {
        S.error = note || "That file has no events.";
        render();
        return;
      }
      const rows = parsed.map((event) => ({ ...event }));
      const marks = importMarks(rows, S.docs.events || []);
      S.calImport = rows;
      S.calImportSame = marks;
      S.calImportOn = marks.map((same) => !same);
      S.calImportEdit = null;
      S.calDraft = null;
      S.calOverlap = "";
      const sameCount = marks.filter(Boolean).length;
      const ask = sameCount ? `${sameCount} already on the calendar, left unticked. Tick them to add them again.` : "";
      S.error = [note, ask].filter(Boolean).join(" ");
      render();
    }),
    "cal-sync": guard(async (el) => {
      const provider = el.dataset.provider === "google" ? "google" : "outlook";
      const saved = await call("/api/settings/calendar", { method: "POST", body: { [provider]: !!el.checked } });
      keepCalendarSync(saved);
      render();
    }),
    "cal-sync-revoke": guard(async (el) => {
      const provider = el.dataset.provider === "google" ? "google" : "outlook";
      const saved = await call("/api/settings/calendar", { method: "POST", body: { revoke: provider } });
      keepCalendarSync(saved);
      render();
    }),
    "cal-sync-list": guard(async (el) => {
      const provider = el.dataset.provider === "google" ? "google" : "outlook";
      const saved = await call("/api/calendar/sync/list", { method: "POST", body: { provider } });
      S.calLists = S.calLists || {};
      S.calLists[provider] = Array.isArray(saved.calendars) ? saved.calendars : [];
      render();
    }),
    "cal-sync-pick": guard(async (el) => {
      const provider = el.dataset.provider === "google" ? "google" : "outlook";
      const key = provider === "google" ? "picked_google" : "picked_outlook";
      const boxes = [...document.querySelectorAll(`input[data-action="cal-sync-pick"][data-provider="${provider}"]`)];
      const ids = boxes.filter((box) => box.checked).map((box) => box.dataset.id).filter(Boolean);
      const saved = await call("/api/settings/calendar", { method: "POST", body: { [key]: ids } });
      keepCalendarSync(saved);
      render();
    }),
    "cal-snooze": guard(async (el) => {
      const event = (S.docs.events || []).find((row) => row.id === el.dataset.id);
      if (!event) return;
      await shiftEvent(event, { snooze_epoch: Math.round(Date.now() / 1000) + 3600 });
    }),
    "cal-snooze-day": guard(async (el) => {
      const event = (S.docs.events || []).find((row) => row.id === el.dataset.id);
      if (!event) return;
      await shiftEvent(event, { snooze_epoch: Math.round(Date.now() / 1000) + 86400 });
    }),
    "cal-done": guard(async (el) => {
      const event = (S.docs.events || []).find((row) => row.id === el.dataset.id);
      if (!event) return;
      await shiftEvent(event, { remind: "none", snooze_epoch: 0 });
    }),
    "cal-link-add": () => {
      if (!S.me || S.me.effective_role !== "owner") return;
      S.calLinkOpen = true;
      render();
    },
    "cal-link-cancel": () => { S.calLinkOpen = false; render(); },
    "cal-link-save": guard(saveCalendarLink),
    "cal-link-remove": guard(removeCalendarLink),
    "cal-link-refresh": guard(() => refreshCalendarLinks()),
    "save-pay-by": guard(savePayBy),
    "save-reminders": guard(saveReminders),
    "ask-go": (el) => {
      const href = String(el.dataset.href || "");
      if (!href.startsWith("#/")) return;
      location.hash = href;
    },
    "fill-form": guard(fillForm),
    "use-sample-form": useSampleForm,
    "form-answers": guard(formAnswers),
    "form-submit": guard(formSubmit),
    "form-cancel": guard(formCancel),
    "report-filter": reportFilter,
    "report-take": guard(reportTake),
    "save-report-take": guard(saveReportTake),
    "save-report-roles": guard(saveReportRoles),
    "save-report": guard(saveReport),
    "report-type": (el) => {
      const box = document.getElementById("report-columns");
      if (!box) return;
      box.innerHTML = reportColumnPlan(el.value).map(([key, label]) => `<label class="check"><input type="checkbox" name="column" value="${escapeText(key)}" checked>${escapeText(label)}</label>`).join("");
    },
    "open-report": guard(openSavedReport),
    "close-report": closeSavedReport,
    "report-unschedule": guard(unscheduleReport),
    "export-report": guard(exportReport),
    "export-report-csv": guard(exportReportCsv),
    "print-report": guard(printReport),
    "enable-push": guard(enablePush),
    "alert-filter": alertFilter,
    "show-alert": (el) => {
      const id = String(el.dataset.id || "");
      if (!id) return;
      S.alertFocus = id;
      if ((location.hash || "") === "#/alerts") render();
      else location.hash = "#/alerts";
    },
    "separate-cancel": () => finishSeparate(false),
    "separate-confirm": () => finishSeparate(true),
    "alert-dismiss": guard((el) => setAlert(el, "dismissed")),
    "alert-snooze": guard((el) => setAlert(el, "snoozed")),
    "alert-checked": guard((el) => setAlert(el, "checked")),
    "reload-build": reloadBuild,
    "lock-settings": () => { sessionStorage.setItem("ab.after", "settings"); },
    "save-lock": guard(saveLock),
    "save-awake": guard(saveAwake),
    "clear-hold": clearHold,
    "save-auto": guard(saveAuto),
    "auto-off": guard(autoOff),
    "autopay-setup": guard(autopaySetup),
    "autopay-off": guard(autopayOff),
    "autopay-check": guard(autopayCheck),
    "autopay-confirm": guard(autopayConfirm),
    "autopay-code": guard(autopayCode),
    "autopay-cancel": guard(autopayCancel),
    "reconcile-window": (el) => {
      const note = windowClampNote(el.value);
      const days = typedReconcileWindow(el.value);
      S.reconcileWindow = days;
      const changed = note !== (S.reconcileWindowNote || "");
      S.reconcileWindowNote = note;
      try { sessionStorage.setItem("ab.reconcileWindow", String(days)); } catch { /* keep the page value */ }
      if (changed) render();
      else el.value = String(days);
    },
    "reconcile-sample": guard(reconcileSample),
    "reconcile-cancel": () => { wipeReconcileWork(); S.error = ""; render(); },
    "reconcile-confirm": (el) => reconcileConfirm(el),
    "reconcile-pick": (el) => reconcilePick(el),
    "reconcile-skip": (el) => reconcileSkip(el),
    "reconcile-save": guard(reconcileSave),
    "reconcile-export": reconcileExport,
    "reconcile-suggest": guard(reconcileSuggest),
    "login-import-open": () => {
      if (!S.me || S.me.effective_role !== "owner") return;
      S.loginImport = { phase: "pick", demo: S.config && S.config.mode === "demo" };
      render();
    },
    "login-import-sample": () => openLoginImport(sampleLoginCsv((S.config && S.config.sample_biller_url) || "https://sample.example")),
    "login-import-cancel": () => { wipeLoginImport(); render(); },
    "login-import-columns": () => applyLoginColumns(),
    "login-import-kind": (el) => {
      const row = S.loginImport && S.loginImport.rows && S.loginImport.rows[Number(el.dataset.index)];
      if (!row) return;
      const picked = el.dataset.kind === "bank" ? "bank" : el.dataset.kind === "vendor" ? "vendor" : "";
      if (!picked) return;
      row.kind = picked;
      render();
    },
    "login-import-save": guard(saveImportedLogins),
    "office-connect": guard(connectOffice),
    "office-tick": guard(tickOffice),
    "office-write-back": guard(toggleOfficeWrite),
    "office-read": guard(readOfficeFiles),
    "office-role": officeRole,
    "office-save-map": guard(saveOfficeMap),
    "office-map-more": guard(mapMoreOffice),
    "office-refresh": guard(refreshOffice),
    "office-reorder": guard(draftReorder),
    "office-draft-invoice": guard(saveDraftInvoice),
    "stock-query": stockQuery,
    "stock-copy": guard(copyStock),
    "office-set-qty": guard(setOfficeQty),
    "office-add-sale": guard(addOfficeSale),
    "office-import": guard(importOfficeVendors),
    "office-review-vendors": reviewOfficeVendors,
    "office-pay-site": guard(useWebsiteAsPaySite),
    "show-account": showAccount,
    "office-undo": guard(undoOffice),
  });
  const onReconcileFile = guard((el) => reconcileFile(el));
  const onLoginFile = guard((el) => readLoginFile(el));
  document.addEventListener("input", (event) => {
    const el = event.target;
    if (!el || !el.form) return;
    const save = el.form.querySelector('[data-action="save-bill"]');
    // The new-bill button is stamped with a fresh id before the bill exists.
    if (!save || S.pageId !== "new") return;
    if (el.type === "file" || typedSecret(el)) return;
    const data = new FormData(el.form);
    const fields = {};
    for (const name of ["vendor_id", "invoice_number", "invoice_date", "date_received", "amount", "due_date", "category", "notes"]) {
      fields[name] = String(data.get(name) || "");
    }
    if (!fields.invoice_number && !fields.amount && !fields.notes && !fields.vendor_id) {
      clearHalfBill();
      return;
    }
    S.halfBill = fields;
    void sealHalfBill(fields);
  });
  watchChosenFiles();
  document.addEventListener("change", (event) => {
    if (event.target && event.target.name === "sw-hr" && event.target.form) {
      showHrList(event.target.form, !!event.target.checked);
    }
    if (event.target && event.target.id === "reconcile-file") onReconcileFile(event.target, event);
    if (event.target && event.target.name === "file" && event.target.form && event.target.form.querySelector('[data-action="save-bill"]')) {
      noteBillFile(event.target).catch((error) => {
        S.billFile = null;
        S.billFileOk = false;
        S.billFileNote = (error && error.message) || "That file could not be read.";
        render();
      });
    }
    if (event.target && event.target.id === "login-import-file") onLoginFile(event.target, event);
    if (event.target && event.target.dataset && event.target.dataset.importCheck !== undefined && S.loginImport) {
      const row = S.loginImport.rows[Number(event.target.dataset.importCheck)];
      if (row) row.checked = event.target.checked;
    }
    if (event.target && event.target.dataset && event.target.dataset.importReplace !== undefined && S.loginImport) {
      const row = S.loginImport.rows[Number(event.target.dataset.importReplace)];
      if (row) row.replace = event.target.checked;
    }
  });
  window.addEventListener("hashchange", (event) => {
    if (S.tour != null) return;
    if (S.leaveBack) {
      S.leaveBack = false;
      return;
    }
    if (S.leaveYes) {
      if (S.screen === "app") syncHash();
      return;
    }
    if (S.screen === "app" && formIsDirty()) {
      let stay = "#/dashboard";
      try { stay = new URL(event.oldURL).hash || stay; } catch { /* keep the desk */ }
      if (!window.confirm("Save your work. Unsaved changes will be lost.")) {
        S.leaveBack = true;
        if ((location.hash || "") !== stay) location.hash = stay;
        else S.leaveBack = false;
        return;
      }
      S.leaveYes = true;
    }
    if (S.screen === "app") syncHash();
    S.leaveYes = false;
  });
  document.addEventListener("focusin", (event) => {
    if (!event.target || event.target.id !== "stock-query") return;
    if (S.officeReadAt && Date.now() - S.officeReadAt > 120000) refreshOffice(true).catch(() => {});
  });
  window.addEventListener("pointerdown", bumpIdle);
  window.addEventListener("keydown", bumpIdle);
  window.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    if (S.tour != null && !Number.isNaN(Number(S.tour))) return;
    if (S.noticeHtml) {
      closeNotice();
      return;
    }
    if (S.pinAsk && !S.pinAsk.pending) {
      event.preventDefault();
      cancelPin();
      return;
    }
    if (S.askOpen) {
      event.preventDefault();
      S.askOpen = false;
      S.focusAction = "ask-open";
      render();
      return;
    }
    if (S.accountOpen) {
      event.preventDefault();
      S.accountOpen = false;
      S.focusAction = "toggle-account";
      render();
      return;
    }
    if (S.moreOpen) {
      event.preventDefault();
      S.moreOpen = false;
      S.focusAction = "toggle-more";
      render();
    }
  });
  window.addEventListener("keydown", (event) => {
    if (S.tour == null) return;
    if (event.key === "Escape") {
      event.preventDefault();
      tourSkip();
      return;
    }
    const tag = event.target && event.target.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA") return;
    if (event.key === "ArrowRight") {
      event.preventDefault();
      tourNext();
    } else if (event.key === "ArrowLeft") {
      event.preventDefault();
      tourBack();
    }
  });
  window.addEventListener("keydown", (event) => {
    const tab = event.target && event.target.closest && event.target.closest("[role=tab]");
    if (!tab) return;
    const list = tab.closest("[role=tablist]");
    if (!list) return;
    const tabs = [...list.querySelectorAll("[role=tab]")];
    const index = tabs.indexOf(tab);
    let next = -1;
    if (event.key === "ArrowRight" || event.key === "ArrowDown") next = (index + 1) % tabs.length;
    if (event.key === "ArrowLeft" || event.key === "ArrowUp") next = (index - 1 + tabs.length) % tabs.length;
    if (event.key === "Home") next = 0;
    if (event.key === "End") next = tabs.length - 1;
    if (next < 0 || !tabs.length) return;
    event.preventDefault();
    const target = tabs[next];
    target.focus();
    const href = target.getAttribute("href") || "";
    if (href.startsWith("#/")) {
      if ((location.hash || "") !== href) location.hash = href;
      return;
    }
    if (target.dataset.action === "jump") {
      jumpTo(target.dataset.id || "");
      return;
    }
    if (target.dataset.action) target.click();
  });
  await bootSession();
}

async function resume() {
  S.me = await call("/api/me");
  applySession(S.me);
  refreshToday();
  if (!S.me.terms_ok) {
    S.screen = "terms";
    render();
    return;
  }
  if (S.me.status === "Accepted, needs the key" && S.me.has_pubkey) {
    S.screen = "wait";
    S.lastChecked = new Date().toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" });
    render();
    return;
  }
  const wrap = await openDeviceWrap();
  if (!S.me.has_pubkey || !wrap) {
    S.screen = "vault";
    render();
    return;
  }
  if (!S.me.pin_set) {
    S.screen = "vault";
    render();
    return;
  }
  S.screen = "lock";
  try {
    const team = await call("/api/team");
    S.team = (team && team.members) || [];
    S.lockShare = sharePending().length > 0;
  } catch {
    S.lockShare = false;
  }
  render();
}

async function refreshMe() {
  S.me = await call("/api/me");
  if (S.me && S.me.browser) S.browserStatus = S.me.browser;
  applySession(S.me);
  if (S.switchReload && !S.switchLoading) {
    S.switchReload = false;
    S.switchLoading = true;
    try { await loadDesk(); }
    finally { S.switchLoading = false; }
  }
}

function applySession(me) {
  const stamp = switchStamp(me);
  if (S.switchStamp && stamp !== S.switchStamp) {
    S.docs = emptyDocs();
    S.runs = [];
    S.security = [];
    const page = S.page || "";
    if (page && !navAllowed(me, page)) {
      S.page = "dashboard";
      if ((location.hash || "") !== "#/dashboard") location.hash = "#/dashboard";
    }
    S.switchReload = true;
  }
  S.switchStamp = stamp;
  S.clockBanner = me && me.clock_banner ? String(me.clock_banner) : "";
  S.stay = !!(me && me.stay);
  if (me && me.setup && me.setup.pays) {
    S.paysAck = true;
    localStorage.setItem("ab.paysAck", "1");
  }
  S.sessionExp = me && me.session_exp ? Number(me.session_exp) : S.sessionExp;
  if (S.stay && S.sessionExp) localStorage.setItem("ab.exp", String(S.sessionExp));
  armStayWarning();
}

function refreshToday() {
  S.today = businessToday().today;
}

function formatUntil(epoch) {
  const zone = calendarZone();
  try {
    const when = new Date(Number(epoch) * 1000).toLocaleTimeString("en-US", {
      hour: "numeric", minute: "2-digit", timeZone: zone,
    });
    return `${when} ${zone}`;
  } catch {
    const when = new Date(Number(epoch) * 1000).toLocaleTimeString("en-US", {
      hour: "numeric", minute: "2-digit", timeZone: "UTC",
    });
    return `${when} UTC`;
  }
}

function baselineFields(root) {
  if (!root || typeof root.querySelectorAll !== "function") return;
  for (const el of root.querySelectorAll("select, input, textarea")) {
    if (!el || el.type === "file" || el.type === "checkbox" || el.type === "radio") continue;
    if ("value" in el && el.defaultValue !== el.value) el.defaultValue = el.value;
  }
}

function blankUnsavedBill(root) {
  // A new bill is saved only when the server has saved it. A half-typed bill
  // is drawn into the fields, so the saved default stays the empty form.
  if (!root || S.page !== "bill" || S.pageId !== "new") return;
  let form = null;
  for (const node of root.querySelectorAll("form")) {
    if (node.querySelector('[data-action="save-bill"]')) { form = node; break; }
  }
  if (!form) return;
  // A clean field takes its value from the default. The half-typed text is
  // already drawn, so keep that text and only move the default.
  const emptyDefault = (el, next) => {
    if (!el || !("defaultValue" in el)) return;
    const current = el.value;
    el.defaultValue = next;
    if (el.value !== current) el.value = current;
  };
  for (const name of ["invoice_number", "invoice_date", "amount", "due_date", "category", "notes"]) {
    emptyDefault(form.querySelector(`[name="${name}"]`), "");
  }
  emptyDefault(form.querySelector('[name="date_received"]'), S.today || "");
  const vendor = form.querySelector('[name="vendor_id"]');
  if (vendor && vendor.options) {
    const chosen = vendor.value;
    for (const opt of vendor.options) opt.defaultSelected = opt.value === "";
    if (vendor.value !== chosen) vendor.value = chosen;
  }
}

function markFormSaved(form) {
  releaseTypedForms();
  if (!form || typeof form.querySelectorAll !== "function") return;
  savedForms.add(form);
  baselineFields(form);
  for (const el of form.querySelectorAll("input")) {
    if (el && (el.type === "checkbox" || el.type === "radio")) el.defaultChecked = el.checked;
  }
}

function formIsDirty() {
  const root = document.getElementById("app");
  if (!root) return false;
  for (const el of root.querySelectorAll("input, textarea, select")) {
    if (typedSecret(el)) continue;
    // A question that was already sent is not a record waiting to be saved.
    if (el.name === "question" && el.form && el.form.querySelector('[data-action="ask-send"]')) continue;
    if (el.type === "file" && el.form && savedForms.has(el.form)) continue;
    if (el.type === "checkbox" || el.type === "radio") {
      if (el.checked !== el.defaultChecked) return true;
    } else if ("value" in el && el.value !== el.defaultValue) {
      return true;
    }
  }
  return false;
}

function armStayWarning() {
  clearTimeout(S.stayWarn);
  if (!S.stay || !S.sessionExp) return;
  const end = Number(S.sessionExp) * 1000;
  const delay = end - 10 * 60 * 1000 - Date.now();
  const fire = () => {
    if (S.stayWarned || end <= Date.now()) return;
    S.stayWarned = true;
    const unsaved = formIsDirty() ? " Save your work. Unsaved changes will be lost." : "";
    pushToast({ id: "stay-warn", severity: "info", message: `Sign-in ends at ${formatUntil(S.sessionExp)}. Sign in again to keep working.${unsaved}` });
    if (S.screen === "app" || S.screen === "lock") render();
  };
  if (delay <= 0) {
    fire();
    return;
  }
  S.stayWarn = setTimeout(fire, delay);
}

export function tourOpen(mode) {
  if (mode !== "demo") return { step: null, error: "The tour runs on the demo. This copy is not the demo." };
  return { step: 0, error: "" };
}

function rememberTourFrom() {
  try {
    if (sessionStorage.getItem("ab.tourFrom")) return;
    sessionStorage.setItem("ab.tourFrom", JSON.stringify({
      screen: S.screen,
      hash: location.hash || "",
      page: S.page,
      pageId: S.pageId,
    }));
  } catch { /* the tour still starts in this tab */ }
}

function endTour(done) {
  let from = null;
  try { from = JSON.parse(sessionStorage.getItem("ab.tourFrom") || "null"); } catch { from = null; }
  try {
    sessionStorage.removeItem("ab.tour");
    sessionStorage.removeItem("ab.tourFrom");
  } catch { /* already gone */ }
  S.tour = null;
  S.askOpen = false;
  S.accountOpen = false;
  if (from && from.screen) S.screen = from.screen;
  if (from && typeof from.page === "string") {
    S.page = from.page;
    S.pageId = from.pageId || "";
  }
  S.tourDoneOffer = !!done && S.screen !== "app";
  if (from && typeof from.hash === "string" && from.hash !== (location.hash || "")) location.hash = from.hash;
  render();
}

async function startTour() {
  const opened = tourOpen(S.config && S.config.mode);
  if (opened.step == null) {
    S.error = opened.error;
    render();
    return;
  }
  rememberTourFrom();
  try { sessionStorage.setItem("ab.tour", String(opened.step)); } catch { /* the tour still starts in this tab */ }
  S.tour = opened.step;
  S.error = "";
  S.askOpen = false;
  S.accountOpen = false;
  S.tourDoneOffer = false;
  render();
}

function tourBack() {
  readTour();
  const step = S.tour == null ? 0 : S.tour;
  if (step <= 0) return;
  const next = step - 1;
  try { sessionStorage.setItem("ab.tour", String(next)); } catch { /* keep the in-memory step */ }
  S.tour = next;
  S.askOpen = false;
  render();
}

function tourNext() {
  readTour();
  const step = S.tour == null ? 0 : S.tour;
  if (step >= TOUR_STEPS.length - 1) {
    endTour(true);
    return;
  }
  const next = step + 1;
  try { sessionStorage.setItem("ab.tour", String(next)); } catch { /* keep the in-memory step */ }
  S.tour = next;
  S.askOpen = false;
  render();
}

function tourSkip() {
  endTour(false);
}

async function finishSignIn(verified, stay) {
  setToken(verified.token, !!(stay && verified.stay));
  S.stay = !!verified.stay;
  S.sessionExp = Number(verified.expires_at || 0);
  S.stayWarned = false;
  if (S.stay) localStorage.setItem("ab.exp", String(S.sessionExp));
  armStayWarning();
  S.companyPick = "";
  S.pendingWallet = "";
  S.companies = [];
  S.invites = [];
  S.busy = "";
  await refreshMe();
  const saved = await openDeviceWrap();
  const slot = personSlot();
  if (saved && slot && Number(saved.fails || 0) > 0) {
    await saveDeviceWrap({ ...saved, fails: 0 }, slot);
  }
  await resume();
}

async function signIn() {
  const stayBox = document.getElementById("stay-signed");
  const stay = stayBox ? !!stayBox.checked : !!S.pendingStay;
  S.pendingStay = stay;
  S.error = "";
  S.busy = "Waiting for the wallet…";
  render();
  const wallet = await connectWallet();
  const nonce = await call("/api/auth/nonce", { method: "POST", body: { wallet } });
  S.signMessage = nonce.message;
  render();
  let signature;
  try {
    signature = await personalSign(nonce.message, wallet);
  } finally {
    S.signMessage = "";
  }
  const verified = await call("/api/auth/verify", {
    method: "POST",
    body: { wallet, signature, message: nonce.message, device_id: deviceId(), stay },
  });
  if (verified && Array.isArray(verified.invites) && verified.invites.length && !verified.token) {
    S.invites = verified.invites;
    S.pendingWallet = wallet;
    S.companies = [];
    S.companyPick = "";
    S.screen = "join";
    S.error = "";
    S.busy = "";
    render();
    return;
  }
  if (verified && verified.next_line && !verified.token) {
    S.nextLines = Array.isArray(verified.lines) ? verified.lines : [];
    S.pendingWallet = wallet;
    S.companies = [];
    S.companyPick = "";
    S.invites = [];
    S.screen = "nextline";
    S.error = "";
    S.busy = "";
    render();
    return;
  }
  if (verified && verified.choose) {
    S.companies = verified.companies || [];
    S.companyPick = String(verified.pick || "");
    S.pendingWallet = wallet;
    S.screen = S.companyPick && S.companies.length ? "choose" : "landing";
    S.error = S.screen === "choose" ? "" : "Sign in again.";
    S.busy = "";
    render();
    return;
  }
  if (verified && verified.removed) {
    S.screen = "landing";
    S.error = String(verified.message || "You were removed from that company.");
    S.removedFrom = Array.isArray(verified.companies) ? verified.companies : [];
    S.pendingWallet = wallet;
    S.companies = [];
    S.companyPick = "";
    S.invites = [];
    S.busy = "";
    render();
    return;
  }
  await finishSignIn(verified, stay);
}

async function answerInvite(el) {
  const memberId = String((el && el.dataset && el.dataset.member) || "");
  const verb = String((el && el.dataset && el.dataset.verb) || "");
  const wallet = S.pendingWallet || "";
  const row = (S.invites || []).find((item) => item.member_id === memberId);
  const act = row && row.act;
  if ((verb !== "join" && verb !== "decline") || !act || !wallet) {
    S.screen = "landing";
    S.error = "Sign in again.";
    S.busy = "";
    render();
    return;
  }
  S.error = "";
  S.busy = verb === "join" ? "Joining…" : "Declining…";
  render();
  const stay = !!S.pendingStay;
  const verified = await call("/api/auth/verify", {
    method: "POST",
    body: { wallet, act, verb, member_id: memberId, device_id: deviceId(), stay },
  });
  if (verb === "decline") {
    S.invites = (S.invites || []).filter((item) => item.member_id !== memberId);
    S.busy = "";
    if (!S.invites.length) {
      S.screen = "landing";
      S.pendingWallet = "";
    }
    render();
    return;
  }
  await finishSignIn(verified, stay);
}

async function chooseCompany(el) {
  const businessId = el && el.dataset ? String(el.dataset.id || "") : "";
  const pick = S.companyPick || "";
  const wallet = S.pendingWallet || "";
  if (!pick || !wallet || !businessId) {
    S.companyPick = "";
    S.pendingWallet = "";
    S.companies = [];
    S.screen = "landing";
    S.error = "Sign in again.";
    S.busy = "";
    render();
    return;
  }
  S.error = "";
  S.busy = "Opening that company…";
  render();
  const stay = !!S.pendingStay;
  let verified;
  try {
    verified = await call("/api/auth/verify", {
      method: "POST",
      body: { wallet, pick, business_id: businessId, device_id: deviceId(), stay },
    });
  } catch (error) {
    S.companyPick = "";
    S.pendingWallet = "";
    S.companies = [];
    S.screen = "landing";
    throw error;
  }
  await finishSignIn(verified, stay);
}

async function openCompany() {
  const wallet = S.pendingWallet || "";
  if (!wallet) {
    S.screen = "landing";
    S.error = "Sign in again.";
    S.busy = "";
    render();
    return;
  }
  S.error = "";
  S.busy = "Opening a company…";
  render();
  const stay = !!S.pendingStay;
  const nonce = await call("/api/auth/nonce", { method: "POST", body: { wallet } });
  S.signMessage = nonce.message;
  render();
  let signature;
  try {
    signature = await personalSign(nonce.message, wallet);
  } finally {
    S.signMessage = "";
  }
  const verified = await call("/api/auth/verify", {
    method: "POST",
    body: {
      wallet,
      signature,
      message: nonce.message,
      device_id: deviceId(),
      stay,
      open_company: true,
    },
  });
  S.removedFrom = [];
  await finishSignIn(verified, stay);
}

async function replyInvite(el) {
  const businessId = el && el.dataset ? String(el.dataset.id || "") : "";
  const verb = el && el.dataset ? String(el.dataset.verb || "") : "";
  if ((verb !== "join" && verb !== "decline") || !businessId) return;
  S.error = "";
  S.busy = "Waiting for the wallet…";
  render();
  const connected = await connectWallet();
  const wallet = String(connected || "").toLowerCase();
  if (!wallet || (S.me && S.me.wallet && wallet !== String(S.me.wallet).toLowerCase())) {
    throw new Error("Use the wallet that is signed in.");
  }
  const nonce = await call("/api/members/invites/nonce", {
    method: "POST",
    body: { wallet, business_id: businessId, verb },
  });
  S.signMessage = nonce.message;
  render();
  let signature;
  try {
    signature = await personalSign(nonce.message, connected);
  } finally {
    S.signMessage = "";
  }
  const path = verb === "join" ? "/api/members/invites/accept" : "/api/members/invites/decline";
  await call(path, { method: "POST", body: { wallet, message: nonce.message, signature } });
  S.invites = ((await call("/api/members/invites")).invites) || [];
  S.busy = "";
  pushToast({
    id: `invite-${businessId}-${verb}`,
    severity: "info",
    message: verb === "join" ? "Invite accepted. Sign in again to open that company." : "Invite declined.",
  });
  render();
}

function termsTick(el) {
  const index = Number(el.dataset.i);
  S.terms[index] = el.checked;
  S.error = "";
  render();
}

async function termsContinue() {
  termsSize();
  if (!S.terms.every(Boolean)) return;
  await call("/api/terms", { method: "POST", body: { version: "2026-12-26-a", accepted: S.terms.slice() } });
  await refreshMe();
  if (S.me.role === "owner" && !S.me.pin_set) {
    beginSetup("owner");
    return;
  }
  S.screen = "vault";
  render();
}

async function openNotice(el) {
  const res = await fetch("/notice.html");
  S.noticeHtml = await res.text();
  render();
  const section = el && el.dataset.section;
  if (section) {
    const node = document.getElementById(section);
    if (node) node.scrollIntoView();
  }
}

async function openDemoNotice() {
  const res = await fetch("/notice-demo.html");
  S.noticeHtml = await res.text();
  render();
}

function closeNotice() {
  S.noticeHtml = "";
  render();
}

async function saveName(el) {
  S.businessName = String(new FormData(el.form).get("name") || "").trim();
  if (!S.businessName) {
    S.error = "Enter a business name.";
    render();
    return;
  }
  S.screen = "vault";
  render();
}

function ownerKept(kind, obj) {
  if (kind === "note" || ownerKind(kind)) return true;
  return kind === "event" && !!(obj && obj.shared === false);
}

function recordKey(kind, obj) {
  if (ownerKept(kind, obj)) {
    if (!S.odk) throw new Error("The owner key is not open yet.");
    return S.odk;
  }
  return S.bdk;
}

function recordUrl(id) {
  return `/api/records/${encodeURIComponent(recordStoreId(id))}`;
}

function keepReadableId(obj, storedId) {
  const bodyId = obj && typeof obj.id === "string" ? obj.id : "";
  obj.id = readableRecordId(storedId, bodyId);
  obj.store_id = storedId;
  return obj;
}

function recordAudience(kind, obj) {
  if (kind === "note" || ownerKind(kind)) return "owner";
  if (kind === "event") return obj && obj.shared === false ? "owner" : "team";
  return "";
}

async function openStored(row) {
  if ((row.audience === "owner" || row.kind === "note") && S.odk) {
    try {
      return await decryptJson(S.odk, row.iv, row.ciphertext);
    } catch { /* a note from before the owner key still uses the business key */ }
  }
  return decryptJson(S.bdk, row.iv, row.ciphertext);
}

async function adoptVault(oldKek) {
  const wallet = S.me.wallet;
  const domain = S.me.vault_domain;
  const salt = S.me.vault_salt;
  if (!domain || !salt) throw new Error("This site has not issued a vault salt yet. Reload and try again.");
  const message = vaultMessage(domain, wallet, salt);
  const first = await personalSign(message, wallet);
  if (!S.me.has_pubkey) {
    const second = await personalSign(message, wallet);
    if (first.toLowerCase() !== second.toLowerCase()) {
      throw new Error("This wallet gives a different signature each time, so it can't lock your vault. Use MetaMask or a hardware wallet.");
    }
  }
  S.kek = await deriveKek(first);
  let privateKey = null;
  let publicB64 = "";
  if (oldKek) {
    privateKey = await unwrapPrivate(oldKek, S.me.wrapped_private);
    publicB64 = S.me.public_key;
  } else if (S.me.has_pubkey) {
    privateKey = await unwrapPrivate(S.kek, S.me.wrapped_private);
    publicB64 = S.me.public_key;
  } else {
    const pair = await generateMemberKeys();
    privateKey = pair.privateKey;
    publicB64 = await exportPublic(pair.publicKey);
  }
  S.privateKey = privateKey;
  S.publicB64 = publicB64;
  const wrapped = await wrapPrivate(S.kek, privateKey);
  await call("/api/keys", { method: "POST", body: { public_key: publicB64, wrapped_private: wrapped } });
  await refreshMe();
}

async function importPubs(names) {
  const pubs = [];
  for (const name of names || []) {
    if (name) pubs.push(await importPublic(name));
  }
  return pubs;
}

async function openMyKey(packed, stored) {
  const pubs = await importPubs(pubsForWrap(stored, S.team || []));
  if (!pubs.length) throw new Error("The business key is not shared with this wallet.");
  return unwrapBdk(S.privateKey, pubs, packed);
}

async function healOwnKey(kind) {
  const mine = S.publicB64 || (S.me && S.me.public_key) || "";
  const key = kind === "odk" ? S.odk : S.bdk;
  if (!mine || !key || !S.privateKey || !S.me) return;
  const stored = kind === "odk" ? (S.me.odk_sealer || "") : (S.me.bdk_sealer || "");
  if (stored === mine) return;
  const packed = await wrapBdk(S.privateKey, await importPublic(mine), key);
  const body = { public_key: mine, wrapped_private: S.me.wrapped_private };
  if (kind === "odk") body.wrapped_odk = packed;
  else body.wrapped_bdk = packed;
  await call("/api/keys", { method: "POST", body });
  await refreshMe();
}

async function ensureOwnerKey() {
  if ((S.me.effective_role || S.me.role) !== "owner" || !S.privateKey) return;
  if (S.me.vault_scheme === "v1" || S.odk) return;
  const mine = S.publicB64 || S.me.public_key;
  if (!mine) return;
  if (S.me.wrapped_odk) {
    S.odk = await openMyKey(S.me.wrapped_odk, S.me.odk_sealer);
    await healOwnKey("odk");
    return;
  }
  S.odk = await makeBdk();
  const packed = await wrapBdk(S.privateKey, await importPublic(mine), S.odk);
  await call("/api/keys", {
    method: "POST",
    body: { public_key: mine, wrapped_private: S.me.wrapped_private, wrapped_odk: packed },
  });
  await refreshMe();
}

async function vaultSign() {
  const wallet = S.me.wallet;
  S.busy = "Waiting for the wallet…";
  S.error = "";
  render();
  try {
    let oldKek = null;
    if (S.me.has_pubkey && S.me.vault_scheme === "v1") {
      oldKek = await deriveKek(await personalSign(legacyVaultMessage(wallet), wallet));
    }
    await adoptVault(oldKek);
    if (oldKek) {
      const slot = personSlot();
      if (slot) await deleteDeviceWrap(slot);
      await deleteDeviceWrap();
    }
  } catch (error) {
    S.busy = "";
    S.kek = null;
    S.privateKey = null;
    S.error = (error && error.message) || "The wallet request was dismissed.";
    render();
    return;
  }
  S.busy = "";
  const owner = S.me.role === "owner" || S.me.effective_role === "owner";
  if (S.setupAfterVault) {
    const step = S.setupAfterVault;
    S.setupAfterVault = 0;
    if (step === "desk" || step === "contacts" || step === "policies" || step === "messages") {
      if (!S.me.pin_set) {
        S.setupAfterVault = step;
        S.screen = "pins";
        render();
        return;
      }
      if (step === "contacts" || step === "policies" || step === "messages") location.hash = `#/${step}`;
      await openDesk();
      return;
    }
    S.screen = "setup";
    setSetupStep(step);
    if (step === 2 && S.setupKind !== "approver" && S.setupKind !== "profile") {
      try { await loadTemplates(); } catch { /* the template step can still continue */ }
    }
    render();
    return;
  }
  if (!S.me.pin_set && owner) {
    beginSetup("owner");
    return;
  }
  if (!S.me.pin_set) {
    beginSetup("approver");
    return;
  }
  if (!S.me.has_bdk && !owner) S.screen = "wait";
  else if (!S.me.has_bdk) S.screen = "pins";
  else S.screen = "device";
  render();
}

function profileReady(profile) {
  if (!profile) return false;
  return ["legal_name", "address1", "city", "postal", "phone"].every((key) => String(profile[key] || "").trim());
}

function setSetupStep(step) {
  S.setupStep = step;
  sessionStorage.setItem("ab.setupStep", String(step));
}

function setupHosted() {
  const mode = (S.me && S.me.mode) || (S.config && S.config.mode) || "";
  return !!(mode && mode !== "demo");
}

function setupSteps() {
  return visibleSteps((S.me && S.me.effective_role) || "owner", setupHosted());
}

function beginSetup(kind) {
  S.setupKind = kind;
  const saved = Number(sessionStorage.getItem("ab.setupStep") || "1");
  const cap = setupHosted() ? 6 : 5;
  S.setupStep = saved >= 1 && saved <= cap ? saved : 1;
  S.screen = "setup";
  S.error = "";
  if (kind === "owner" && S.config && S.config.mode === "demo") {
    S.setupDraft = applySetupProfile("demo", S.docs.profile, S.setupDraft).draft;
  }
  render();
}

function readSetupForm(form) {
  const data = new FormData(form);
  for (const [key, value] of data.entries()) {
    if (typeof value === "string") S.setupDraft[key] = value.trim();
  }
}

function setupInvalid() {
  if (S.config && S.config.mode === "demo") {
    S.setupDraft = fillEmptyProfile(S.setupDraft, sampleCompany().profile);
  }
  const missing = ["legal_name", "address1", "city", "region", "postal", "phone"].some((key) => !String(S.setupDraft[key] || "").trim());
  if (missing) {
    S.error = "Legal name, address, city, state, ZIP and phone are required.";
    return true;
  }
  if (!phoneAccepted(S.setupDraft.phone)) {
    S.error = "Use a phone number. Brackets, spaces, and dashes are fine.";
    return true;
  }
  return false;
}

async function setupNext(el) {
  S.error = "";
  if (S.setupKind === "profile") {
    readSetupForm(el.form);
    if (setupInvalid()) { render(); return; }
    await saveSetupProfile();
    S.setupKind = "";
    await openDesk();
    return;
  }
  if (S.setupKind === "approver") {
    await openDesk();
    return;
  }
  if (S.setupStep === 1) {
    readSetupForm(el.form);
    if (setupInvalid()) { render(); return; }
    if (!S.privateKey) {
      S.setupAfterVault = 2;
      S.screen = "vault";
      render();
      return;
    }
    S.setupStep = 2;
    try { await loadTemplates(); } catch { /* Next still picks Basic if the list is empty */ }
    render();
    return;
  }
  if (S.setupStep === 2) {
    if (!S.templateId) S.templateId = "basic";
    S.setupStep = 3;
    render();
    return;
  }
  if (S.setupStep === 4) {
    S.setupStep = 5;
    render();
    return;
  }
  S.setupPayPin = "";
  await openDesk();
}

async function saveSetupPins(el) {
  const form = new FormData(el.form);
  const loginPin = String(form.get("login_pin") || "");
  const payPin = String(form.get("pay_pin") || "");
  if (!/^\d{4,12}$/.test(loginPin) || !/^\d{4,12}$/.test(payPin)) {
    S.error = "Use a PIN of 4 to 12 digits.";
    render();
    return;
  }
  if (pinIsWeak(loginPin) || pinIsWeak(payPin)) {
    S.error = "That PIN is too easy to guess.";
    render();
    return;
  }
  if (!S.kek || !S.privateKey) {
    S.setupAfterVault = 2;
    S.screen = "vault";
    render();
    return;
  }
  if (!S.me.pin_set) {
    await call("/api/pin", { method: "POST", body: { pin: payPin } });
    await refreshMe();
  }
  await flushSetupInvites(payPin);
  S.busy = "Locking this device…";
  S.error = "";
  render();
  await wait(40);
  await saveLoginWrap(loginPin, S.kek);
  if (!S.me.has_bdk) {
    if ((S.me.effective_role || S.me.role) !== "owner") {
      S.busy = "";
      S.screen = "wait";
      render();
      return;
    }
    S.bdk = await makeBdk();
    const packed = await wrapBdk(S.privateKey, await importPublic(S.publicB64), S.bdk);
    await call("/api/members/wrap", {
      method: "POST",
      body: { payment_pin: payPin, wraps: [{ member_id: S.me.member_id, wrapped_bdk: packed }] },
    });
    await refreshMe();
  }
  S.busy = "";
  if (S.setupKind === "approver") {
    S.setupStep = 2;
    await loadApproverCard();
    render();
    return;
  }
  S.busy = seedProgress("profile", 1, 1);
  render();
  await saveSetupProfile();
  if (S.config.mode === "demo") await seedDemo(payPin);
  else await saveTemplateChoice(payPin);
  S.setupPayPin = "";
  S.setupStep = 4;
  S.busy = "";
  S.team = (await call("/api/team")).members;
  render();
}

async function loadApproverCard() {
  S.setupProfile = null;
  if (!S.me.wrapped_bdk || !S.privateKey) return;
  const team = await call("/api/team");
  S.team = team.members;
  S.bdk = await openMyKey(S.me.wrapped_bdk, S.me.bdk_sealer);
  await healOwnKey("bdk");
  const records = await call("/api/records?kind=profile");
  const row = records.records[0];
  if (!row) return;
  const obj = await decryptJson(S.bdk, row.iv, row.ciphertext);
  obj.id = row.id;
  obj.rev = row.rev;
  S.setupProfile = obj;
}

async function saveSetupProfile() {
  const draft = S.setupDraft;
  const legal = String(draft.legal_name || "").trim();
  const dba = String(draft.dba || "").trim();
  const profile = {
    id: "profile",
    name: dba || legal,
    legal_name: legal,
    dba,
    address1: String(draft.address1 || "").trim(),
    address2: String(draft.address2 || "").trim(),
    city: String(draft.city || "").trim(),
    region: String(draft.region || "").trim(),
    postal: String(draft.postal || "").trim(),
    country: String(draft.country || "United States").trim() || "United States",
    phone: String(draft.phone || "").trim(),
    email: String(draft.email || "").trim(),
    website: String(draft.website || "").trim(),
    tax_id: String(draft.tax_id || ""),
    logo_id: String(draft.logo_id || ""),
    history: Array.isArray(S.docs.profile && S.docs.profile.history) ? S.docs.profile.history.slice() : [],
    fiscal_month: Number(draft.fiscal_month || 1),
    timezone: String(draft.timezone || browserZone()),
    currency: "USD",
    seed_version: (S.docs.profile && S.docs.profile.seed_version) || (S.config && S.config.mode === "demo" ? SEED_VERSION : ""),
    seed_day: (S.docs.profile && S.docs.profile.seed_day) || "",
  };
  const existing = await call("/api/records?kind=profile");
  const row = existing.records[0];
  if (row) profile.rev = row.rev;
  await writeRecord("profile", "profile", profile, { fields: [...profileFields(profile), "logo"] });
  S.docs.profile = profile;
}

async function flushSetupInvites(pin) {
  const pending = S.setupInvites || [];
  if (!pending.length || !pin) return;
  S.setupInvites = [];
  for (const row of pending) {
    await call("/api/members/invite", {
      method: "POST",
      body: { wallet: row.wallet, role: row.role || "approver", payment_pin: pin },
    });
  }
  S.team = (await call("/api/team")).members;
}

async function setupInvite(el) {
  const form = new FormData(el.form);
  const wallet = String(form.get("wallet") || "").trim();
  const role = String(form.get("role") || "approver");
  const held = queueInvite(!!(S.me && S.me.pin_set), wallet, role, S.setupInvites || []);
  if (!held.send) {
    if (!wallet) {
      told("Wallet is needed");
      return;
    }
    S.setupInvites = held.pending;
    S.error = "";
    render();
    return;
  }
  const pin = String(form.get("payment_pin") || "");
  if (!/^\d{4,12}$/.test(pin)) {
    S.error = "Use a payment PIN of 4 to 12 digits.";
    render();
    return;
  }
  await call("/api/members/invite", { method: "POST", body: { wallet, role, payment_pin: pin } });
  S.team = (await call("/api/team")).members;
  S.error = "";
  render();
}

async function markSetup(action, step) {
  if (step === 6) return;
  if (!S.me || (S.me.effective_role || S.me.role) !== "owner") return;
  const saved = await call("/api/setup", { method: "POST", body: { action, step } });
  S.me.setup = saved.setup;
}

function advanceSetup() {
  const steps = setupSteps();
  const index = steps.indexOf(S.setupStep || 1);
  if (index < 0 || index >= steps.length - 1) {
    sessionStorage.setItem("ab.looked", "1");
    sessionStorage.removeItem("ab.setupStep");
    if ((location.hash || "") === "#/setup") location.hash = "#/dashboard";
    openDesk();
    return;
  }
  setSetupStep(steps[index + 1]);
  S.error = "";
  render();
}

async function setupSave(el) {
  S.error = "";
  const step = S.setupStep || 1;
  if (step === 1 && !S.paysAck) {
    S.error = "Tick Got it before you save.";
    render();
    return;
  }
  if (step === 1) {
    try {
      await markSetup("pays");
    } catch {
      S.error = "Got it could not be saved. Try again.";
      render();
      return;
    }
  }
  if (step === 1) {
    const ok = await saveSetupCompany(el);
    if (!ok) {
      if (S.screen === "setup" || S.page === "setup") render();
      return;
    }
  } else if (step === 4) {
    const ok = await saveSetupVendors(el);
    if (!ok) { render(); return; }
  } else if (step === 5) {
    const ok = await saveSetupRules(el);
    if (!ok) { render(); return; }
  }
  await markSetup("done", step);
  advanceSetup();
}

async function setupSkip() {
  S.error = "";
  await markSetup("skip", S.setupStep || 1);
  advanceSetup();
}

async function setupLook() {
  sessionStorage.setItem("ab.looked", "1");
  if (!S.privateKey) {
    S.setupAfterVault = "desk";
    S.screen = "vault";
    render();
    return;
  }
  if (!S.me.pin_set || !S.me.has_bdk) {
    S.setupAfterVault = "desk";
    S.screen = S.me.pin_set ? "device" : "pins";
    render();
    return;
  }
  if ((location.hash || "") === "#/setup") location.hash = "#/dashboard";
  await openDesk();
}

function setupGo(el) {
  setSetupStep(Number(el.dataset.step) || 1);
  S.error = "";
  render();
}

function setupOpen(el) {
  const step = Number(el && el.dataset && el.dataset.step) || S.setupStep || 1;
  S.setupKind = "";
  setSetupStep(step);
  S.error = "";
  if (S.screen !== "app") {
    S.screen = "setup";
    render();
    return;
  }
  if ((location.hash || "") !== "#/setup") location.hash = "#/setup";
  else render();
}

async function setupDismiss() {
  await markSetup("dismiss");
  sessionStorage.setItem("ab.looked", "1");
  if (S.screen !== "app") await openDesk();
  else render();
}

async function saveSetupCompany(el) {
  readSetupForm(el.form);
  if (setupInvalid()) return false;
  if (!S.kek || !S.privateKey) {
    S.setupAfterVault = 1;
    S.screen = "vault";
    render();
    return false;
  }
  const form = new FormData(el.form);
  if (!S.me.pin_set) {
    const loginPin = String(form.get("login_pin") || "");
    const payPin = String(form.get("pay_pin") || "");
    if (!/^\d{4,12}$/.test(loginPin) || !/^\d{4,12}$/.test(payPin)) {
      S.error = "Use a PIN of 4 to 12 digits.";
      return false;
    }
    if (pinIsWeak(loginPin) || pinIsWeak(payPin)) {
      S.error = "That PIN is too easy to guess.";
      return false;
    }
    await call("/api/pin", { method: "POST", body: { pin: payPin } });
    await refreshMe();
    await saveLoginWrap(loginPin, S.kek);
    if (!S.me.has_bdk) {
      S.bdk = await makeBdk();
      const packed = await wrapBdk(S.privateKey, await importPublic(S.publicB64), S.bdk);
      await call("/api/members/wrap", {
        method: "POST",
        body: { payment_pin: payPin, wraps: [{ member_id: S.me.member_id, wrapped_bdk: packed }] },
      });
      await refreshMe();
    }
    await flushSetupInvites(payPin);
    if (S.config.mode === "demo") await seedDemo(payPin);
    else {
      try { await loadTemplates(); } catch { /* Basic still saves if the list is empty */ }
      await saveTemplateChoice(payPin);
    }
  }
  const logoId = await saveSetupLogo(el);
  if (logoId === null) return false;
  if (logoId) S.setupDraft.logo_id = logoId;
  else if (S.docs.profile && S.docs.profile.logo_id) S.setupDraft.logo_id = S.docs.profile.logo_id;
  else if (S.config.mode === "demo") S.setupDraft.logo_id = "logo-sample";
  await saveSetupProfile();
  if (S.bdk) await loadDesk();
  return true;
}

async function saveSetupLogo(el) {
  const file = el.form.elements.logo && el.form.elements.logo.files && el.form.elements.logo.files[0];
  if (!file) return "";
  if (file.size > 500 * 1024) {
    S.error = "Logo must be 500 KB or smaller.";
    return null;
  }
  if (file.type !== "image/png" && file.type !== "image/jpeg") {
    S.error = "Logo must be a PNG or JPG.";
    return null;
  }
  const data = await readFile(file);
  const prev = S.docs.profile || {};
  const uploaded = withFileHistory(
    { logo_id: prev.logo_id || "", history: Array.isArray(prev.history) ? prev.history.slice() : [] },
    "logo_id",
    freshUploadId("logo"),
  );
  await writeRecord("file", uploaded.logo_id, { id: uploaded.logo_id, name: file.name, data });
  if (S.docs.profile) S.docs.profile.history = uploaded.history || S.docs.profile.history;
  return uploaded.logo_id;
}

async function setupVendorFile(el) {
  const file = el.files && el.files[0];
  if (!file) return;
  S.setupImport = await rowsFromSheet(file);
  render();
}

async function rowsFromSheet(file) {
  if (!file || fileTooBig(file.size)) throw new Error(TOO_BIG);
  const name = file.name || "import.xlsx";
  const buf = new Uint8Array(await file.arrayBuffer());
  const sheets = await parseWorkbook(name, buf);
  return rowsFromGrid((sheets[0] && sheets[0].grid) || []);
}

function mappedCell(row, header) {
  if (!header) return "";
  return String(row[header] || "").trim();
}

function paySiteFor(typed) {
  const site = String(typed || "").trim();
  if (S.config && S.config.mode === "demo") {
    if (!site) return (S.config.sample_biller_url || "https://vendor.example");
  }
  return site;
}

async function saveSetupVendors(el) {
  const form = new FormData(el.form);
  const manual = {
    legal_name: String(form.get("legal_name") || S.setupVendor.legal_name || "").trim(),
    pay_site: paySiteFor(form.get("pay_site") || S.setupVendor.pay_site || ""),
    run_in: cleanRunIn(form.get("run_in") || S.setupVendor.run_in || ""),
    account_number: String(form.get("account_number") || S.setupVendor.account_number || "").trim(),
    terms: String(form.get("terms") || S.setupVendor.terms || "").trim() || "Net 30",
    category: String(form.get("category") || S.setupVendor.category || "").trim(),
  };
  const rows = [];
  if (manual.legal_name) rows.push(manual);
  const imported = S.setupImport;
  if (imported && imported.rows.length) {
    const map = {
      name: String(form.get("map_name") || ""),
      site: String(form.get("map_site") || ""),
      account: String(form.get("map_account") || ""),
      terms: String(form.get("map_terms") || ""),
      category: String(form.get("map_category") || ""),
    };
    imported.rows.forEach((row) => {
      const legal = mappedCell(row, map.name);
      if (!legal) return;
      rows.push({
        legal_name: legal,
        pay_site: paySiteFor(mappedCell(row, map.site)),
        account_number: mappedCell(row, map.account),
        terms: mappedCell(row, map.terms) || "Net 30",
        category: mappedCell(row, map.category),
      });
    });
  }
  for (let index = 0; index < rows.length; index += 1) {
    const row = rows[index];
    const id = importRowId("setup-v", index, "v");
    const vendor = {
      id,
      legal_name: row.legal_name,
      dba: "",
      vendor_type: "supplier",
      active: true,
      pay_site: row.pay_site,
      run_in: cleanRunIn(row.run_in || ""),
      account_number: row.account_number,
      terms: row.terms,
      category: row.category,
      contacts: [],
      created: S.today,
      updated: S.today,
      is_new: true,
    };
    await saveNew("vendor", vendor, null, { action: "vendor_create", target: id });
    releaseImportRow("setup-v", index, "v");
    S.docs.vendors.push(vendor);
  }
  S.setupVendor = {};
  S.setupImport = null;
  return true;
}

async function saveSetupRules(el) {
  const form = new FormData(el.form);
  const limit = String(form.get("limit") || "").trim();
  const pin = String(form.get("payment_pin") || "");
  if (limit) {
    const cents = parseCents(limit);
    if (cents === null) {
      S.error = "Enter a spending limit in dollars and cents.";
      return false;
    }
    if (cents !== Number(S.me.spending_limit_cents)) {
      if (!/^\d{4,12}$/.test(pin)) {
        S.error = "Enter your payment PIN to change the spending limit.";
        return false;
      }
      const saved = await call("/api/settings/limit", { method: "POST", body: { cents, payment_pin: pin } });
      S.me.spending_limit_cents = saved.cents;
    }
  }
  const before = S.me.rules || {};
  const rules = {};
  let changed = false;
  Object.keys(before).forEach((key) => {
    const on = form.get(`on-${key}`) === "on";
    const threshold = Number(before[key].threshold);
    rules[key] = { on, threshold };
    if (Boolean(before[key].on) !== on) changed = true;
  });
  if (changed) {
    const body = { rules };
    const turningOff = Object.keys(before).some((key) => before[key].on && !rules[key].on);
    if (turningOff) {
      if (!/^\d{4,12}$/.test(pin)) {
        S.error = "Enter your payment PIN to turn an alert off.";
        return false;
      }
      const enc = await encryptJson(S.bdk, { before, after: rules });
      body.payment_pin = pin;
      body.details_iv = enc.iv;
      body.details_ct = enc.ciphertext;
    }
    const saved = await call("/api/settings/rules", { method: "POST", body });
    S.me.rules = saved.rules;
  }
  const max = String(form.get("auto_max") || "").trim();
  const vendorId = String(form.get("auto_vendor") || "");
  if (max && vendorId) {
    const cents = parseCents(max);
    if (cents === null) {
      S.error = "Enter an auto-approve max.";
      return false;
    }
    if (!/^\d{4,12}$/.test(pin)) {
      S.error = "Enter your payment PIN to set auto-approve.";
      return false;
    }
    const vendor = (S.docs.vendors || []).find((row) => row.id === vendorId) || {};
    await call("/api/autoapprove", {
      method: "POST",
      body: {
        vendor_id: vendorId,
        max_cents: cents,
        lead_days: Number(form.get("lead_days") ?? 1),
        payment_fingerprint: await paymentFingerprint(vendor),
        payment_pin: pin,
        on: true,
      },
    });
    S.autoRules = (await call("/api/autoapprove")).rules || [];
  }
  const mode = String(form.get("mode") || "off");
  await call("/api/settings/awake", {
    method: "POST",
    body: {
      mode,
      days: [1, 2, 3, 4, 5],
      start: "09:00",
      end: "17:00",
      tz: (S.docs.profile && S.docs.profile.timezone) || "UTC",
    },
  });
  const idle = Number(form.get("idle_minutes") || 5);
  const locked = await call("/api/settings/lock", { method: "POST", body: { idle_minutes: idle, stay: S.stay } });
  S.me.idle_minutes = locked.idle_minutes;
  S.me.idle_max = locked.idle_max;
  return true;
}

async function savePins(el) {
  const form = new FormData(el.form);
  const loginPin = String(form.get("login_pin") || "");
  const payPin = String(form.get("pay_pin") || "");
  if (!/^\d{4,12}$/.test(loginPin) || (S.screen === "pins" && !/^\d{4,12}$/.test(payPin))) {
    S.error = "Use a payment PIN of 4 to 12 digits.";
    render();
    return;
  }
  if (pinIsWeak(loginPin) || (payPin && pinIsWeak(payPin))) {
    S.error = "That PIN is too easy to guess.";
    render();
    return;
  }
  if (S.screen === "pins") S.businessName = String(form.get("business") || S.businessName || "").trim();
  if (!S.me.pin_set) {
    await call("/api/pin", { method: "POST", body: { pin: payPin } });
    await refreshMe();
  }
  S.busy = "Locking this device…";
  S.error = "";
  render();
  await wait(40);
  await saveLoginWrap(loginPin, S.kek);
  if (!S.me.has_bdk) {
    if (S.me.effective_role !== "owner") {
      S.busy = "";
      S.screen = "wait";
      render();
      return;
    }
    S.bdk = await makeBdk();
    const packed = await wrapBdk(S.privateKey, await importPublic(S.publicB64), S.bdk);
    await call("/api/members/wrap", {
      method: "POST",
      body: { payment_pin: payPin, wraps: [{ member_id: S.me.member_id, wrapped_bdk: packed }] },
    });
    await refreshMe();
    S.busy = seedProgress("profile", 1, 1);
    render();
    await finishSetup(payPin);
  }
  S.busy = "";
  rememberPage();
  await openDesk();
}

async function finishSetup(payPin) {
  if (S.config.mode === "demo") {
    const existing = await call("/api/records?kind=bill");
    if (!existing.records.length) await seedDemo(payPin);
  }
}

function isSampleLogoFile(file) {
  return !!file && file.id === "logo-sample" && file.name === "sample-bakery.png";
}

function keptUserLogo() {
  const id = S.docs.profile && S.docs.profile.logo_id;
  if (!id) return null;
  const file = (S.docs.files || []).find((row) => row.id === id);
  if (!file || typeof file.data !== "string" || !file.data.startsWith("data:image/")) return null;
  if (isSampleLogoFile(file)) return null;
  return { id: file.id, name: file.name || "logo.png", data: file.data };
}

async function writeSampleLogo(have) {
  const record = { id: "logo-sample", name: "sample-bakery.png", data: SAMPLE_LOGO };
  if (!have.has("logo-sample")) {
    await writeRecord("file", record.id, record);
    return;
  }
  const existing = (S.docs.files || []).find((row) => row.id === "logo-sample");
  if (!isSampleLogoFile(existing) || existing.data === SAMPLE_LOGO) return;
  await writeRecord("file", existing.id, { ...existing, name: "sample-bakery.png", data: SAMPLE_LOGO });
}

async function showSeed(label, index, total) {
  S.busy = seedProgress(label, index, total);
  render();
  await wait(0);
}

async function eachSeed(label, rows, step) {
  const list = Array.isArray(rows) ? rows : [];
  for (let index = 0; index < list.length; index += 1) {
    await showSeed(label, index + 1, list.length);
    await step(list[index]);
  }
}

async function seedDemo(payPin, keptLogo) {
  const company = sampleCompany(S.today);
  company.profile.model = "none";
  company.profile.seed_version = SEED_VERSION;
  company.profile.seed_day = /^\d{4}-\d{2}-\d{2}$/.test(String(S.today || "")) ? String(S.today) : "";
  const site = (S.config && S.config.sample_biller_url) || "";
  for (const vendor of company.vendors) {
    if (vendor.sample_site && site) {
      vendor.website = site;
      vendor.pay_site = site;
    }
    if (vendor.sample_path && site) {
      const base = String(site).replace(/\/$/, "");
      vendor.pay_site = base + vendor.sample_path;
      vendor.website = vendor.pay_site;
    }
  }
  for (const login of company.logins) {
    if (login.sample && site) login.site = site;
  }
  const have = new Set((await call("/api/records")).records.map((row) => row.id));
  await showSeed("profile", 1, 1);
  const userLogo = keptLogo && !isSampleLogoFile(keptLogo) ? keptLogo : null;
  if (!(userLogo && userLogo.id === "logo-sample")) await writeSampleLogo(have);
  if (userLogo && !have.has(userLogo.id)) {
    await writeRecord("file", userLogo.id, { id: userLogo.id, name: userLogo.name, data: userLogo.data });
  }
  company.profile.logo_id = userLogo ? userLogo.id : "logo-sample";
  if (!have.has("profile")) await writeRecord("profile", "profile", company.profile, { fields: profileFields(company.profile) });
  else if (S.docs.profile && seedIsStale(S.docs.profile.seed_version, SEED_VERSION)) {
    const current = S.docs.profile.logo_id || "";
    if (!current || (current === "logo-sample" && !(userLogo && userLogo.id === "logo-sample"))) {
      S.docs.profile.logo_id = "logo-sample";
    }
    S.docs.profile.seed_version = SEED_VERSION;
    await writeRecord("profile", "profile", S.docs.profile, { fields: profileFields(S.docs.profile) });
  }
  if (!have.has("customize")) {
    let template = { id: "retail", name: "Retail shop / café", categories: [], fields: [] };
    try {
      const res = await fetch(`/templates/retail.json?v=${BUILD}`);
      if (res.ok) template = await res.json();
    } catch { /* the sample bills still seed */ }
    await saveNew("customize", mergeTemplate(null, template), payPin, null, null, ["categories", "fields", "template"]);
  }
  await eachSeed("vendors", company.vendors, async (vendor) => {
    await saveNew("vendor", vendor, null, { action: "vendor_create", target: vendor.id }, null, null, { pay_site: vendor.pay_site || "" });
    if (!(S.docs.vendors || []).some((row) => row.id === vendor.id)) S.docs.vendors.push(vendor);
  });
  await eachSeed("contacts", company.contacts, async (person) => {
    if (!have.has(person.id)) await saveNew("contact", person);
  });
  await eachSeed("sites", company.sites, async (siteRow) => {
    if (have.has(siteRow.id)) return;
    const next = { ...siteRow };
    if (next.sample && site) next.url = site;
    await saveNew("site", next);
  });
  await eachSeed("policies", company.policies, async (policy) => {
    if (!have.has(policy.id)) await saveNew("policy", policy);
  });
  await eachSeed("events", sampleEvents(S.today), async (event) => {
    if (!have.has(event.id)) await saveNew("event", event);
  });
  await eachSeed("bills", company.bills, async (bill) => {
    bill.model = "none";
    const vendor = company.vendors.find((item) => item.id === bill.vendor_id) || {};
    if (bill.status === "Paid" || bill.status === "Needs review") {
      const receiptId = `r-${bill.id}`;
      const host = hostOf(vendor.pay_site || "");
      const image = sampleReceipt(bill.conf_number, billMoney(bill), host);
      await writeRecord("receipt", receiptId, {
        id: receiptId,
        bill_id: bill.id,
        vendor: vendor.legal_name,
        conf_number: bill.conf_number,
        amount_cents: bill.amount_cents,
        date: bill.paid_date,
        host,
        result: bill.status,
        reasons: bill.reasons || [],
        image,
        model: "none",
      });
      await writeRecord("history", `h-${bill.id}`, {
        id: `h-${bill.id}`,
        bill_id: bill.id,
        vendor: vendor.legal_name,
        paid_date: bill.paid_date,
        amount_cents: bill.amount_cents,
        conf_number: bill.conf_number,
        approved_by: bill.approved_by,
        status: bill.status,
        by_hand: false,
        receipt_id: receiptId,
        model: "none",
      });
      bill.receipt_id = receiptId;
    }
    await saveNew("bill", bill, null, { action: "bill_add", target: bill.id });
    if (String(bill.status || "").startsWith("Approved")) await putBill(bill, "approve", payPin);
    if (bill.status === "Paid") {
      const enc = await encryptJson(S.bdk, bill);
      const marked = await call(`/api/bills/${encodeURIComponent(bill.id)}/act`, {
        method: "POST",
        body: {
          action: "mark_hand", iv: enc.iv, ciphertext: enc.ciphertext, payment_pin: payPin,
          base_rev: Number(bill.rev || 0),
        },
      });
      bill.rev = marked.rev;
      noteSync(marked.updated_at);
    }
  });
  const zone = company.profile.timezone || "America/New_York";
  await eachSeed("reports", company.reports, async (report) => {
    if (have.has(report.id)) return;
    await saveNew("report", report);
    await call("/api/reports/saved", { method: "POST", body: { id: report.id } });
    const sched = report.schedule || {};
    await call("/api/reports/schedule", {
      method: "POST",
      body: {
        id: report.id,
        kind: sched.kind || "off",
        time: sched.time || "08:00",
        weekday: Number(sched.weekday) || 0,
        day: Number(sched.day) || 1,
        tz: zone,
      },
    });
  });
  try {
    await showSeed("team", 1, 1);
    await call("/api/members/invite", { method: "POST", body: { wallet: SAMPLE_APPROVER, payment_pin: payPin } });
  } catch (error) {
    if (!/already/.test(error.message || "")) throw error;
  }
  S.busy = "";
}

function sampleReceipt(conf, amount, host) {
  const canvas = document.createElement("canvas");
  canvas.width = 640;
  canvas.height = 280;
  const pen = canvas.getContext("2d");
  pen.fillStyle = "#f7f5ff";
  pen.fillRect(0, 0, 640, 280);
  pen.fillStyle = "#24143f";
  pen.font = "28px sans-serif";
  pen.fillText("Sample receipt", 36, 64);
  pen.font = "20px sans-serif";
  pen.fillText(`Confirmation ${conf}`, 36, 120);
  pen.fillText(amount, 36, 160);
  pen.fillText(host, 36, 200);
  return canvas.toDataURL("image/png");
}

function sampleEvents(today) {
  const rows = [
    { id: "ev-vendor", type: "appointment", title: "Vendor meeting", date: "2026-12-21", start: "14:00", end: "15:00", with: "Harborline", all_day: false, remind: "1h", repeat: "none", shared: true, for: "Ada Crumb", where: "", notes: "" },
    { id: "ev-health", type: "appointment", title: "Health inspection", date: "2026-12-23", start: "10:00", end: "11:00", with: "", all_day: false, remind: "1d", repeat: "none", shared: true, for: "Nico Peel", where: "", notes: "" },
    { id: "ev-payroll", type: "reminder", title: "Payroll provider deadline", date: "2026-12-31", start: "", end: "", with: "", all_day: true, remind: "1d", repeat: "none", shared: true, for: "", where: "", notes: "" },
    { id: "ev-landlord", type: "reminder", title: "Call the landlord", date: "2026-12-22", start: "09:00", end: "09:30", with: "", all_day: false, remind: "at", repeat: "weekly", repeat_until: "2027-01-19", shared: true, for: "Sam Yeast", where: "", notes: "" },
  ];
  if (!today) return rows;
  return rows.map((row) => ({
    ...row,
    date: shiftSeedDate(row.date, today),
    repeat_until: row.repeat_until ? shiftSeedDate(row.repeat_until, today) : "",
  }));
}

const PROFILE_KEYS = ["name", "legal_name", "dba", "address1", "address2", "city", "region", "postal", "country", "phone", "email", "website", "tax_id", "logo", "fiscal_month", "timezone", "currency"];

function profileFields(obj) {
  return PROFILE_KEYS.filter((key) => Object.prototype.hasOwnProperty.call(obj, key));
}

function browserZone() {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || "America/New_York";
  } catch {
    return "America/New_York";
  }
}

async function loadTemplates() {
  if (S.templates && S.templates.length) return S.templates;
  const listed = await call("/api/templates");
  const ids = ((listed && listed.templates) || []).filter((id) => /^[a-z0-9_-]{1,40}$/.test(String(id || "")));
  const rows = [];
  for (const id of ids) {
    const res = await fetch(`/templates/${id}.json?v=${BUILD}`);
    if (!res.ok) continue;
    const body = await res.json();
    if (body && body.id) rows.push(body);
  }
  S.templates = rows;
  return rows;
}

async function saveTemplateChoice(payPin) {
  const id = S.templateId || "basic";
  const template = (S.templates || []).find((row) => row.id === id) || { id, categories: [], fields: [] };
  const next = mergeTemplate(S.docs.customize, template);
  const sections = ["categories", "fields", "template"];
  if (S.docs.customize && S.docs.customize.rev) {
    next.rev = S.docs.customize.rev;
    await saveExisting("customize", next, payPin, null, null, sections);
  } else {
    await saveNew("customize", next, payPin, null, null, sections);
  }
  S.docs.customize = next;
}

function captureCustomize(form) {
  const draft = S.customizeDraft || blankCustomize();
  draft.categories = (draft.categories || []).map((row) => {
    const name = form.querySelector(`[data-cat-name="${cssEscape(row.id)}"]`);
    const tax = form.querySelector(`[data-cat-tax="${cssEscape(row.id)}"]`);
    const archived = form.querySelector(`[data-cat-arch="${cssEscape(row.id)}"]`);
    return {
      ...row,
      name: name ? String(name.value || "").trim() || row.name : row.name,
      tax: tax ? tax.checked : Boolean(row.tax),
      archived: archived ? archived.checked : Boolean(row.archived),
    };
  });
  draft.fields = (draft.fields || []).map((row) => {
    const name = form.querySelector(`[data-field-name="${cssEscape(row.id)}"]`);
    const record = form.querySelector(`[data-field-record="${cssEscape(row.id)}"]`);
    const type = form.querySelector(`[data-field-type="${cssEscape(row.id)}"]`);
    const required = form.querySelector(`[data-field-req="${cssEscape(row.id)}"]`);
    const show = form.querySelector(`[data-field-show="${cssEscape(row.id)}"]`);
    const options = form.querySelector(`[data-field-opt="${cssEscape(row.id)}"]`);
    return {
      ...row,
      name: name ? String(name.value || "").trim() || row.name : row.name,
      record: record && record.value === "vendor" ? "vendor" : "bill",
      type: type && type.value ? type.value : (row.type || "text"),
      required: required ? required.checked : Boolean(row.required),
      show: show ? show.checked : row.show !== false,
      options: options ? String(options.value || "") : (row.options || ""),
    };
  });
  S.customizeDraft = draft;
  return draft;
}

function cssEscape(value) {
  if (window.CSS && CSS.escape) return CSS.escape(String(value));
  return String(value).replace(/["\\]/g, "\\$&");
}

function freshId(rows, base) {
  let id = slug(base);
  const used = new Set((rows || []).map((row) => row.id));
  if (!used.has(id)) return id;
  let n = 2;
  while (used.has(`${id}-${n}`)) n += 1;
  return `${id}-${n}`;
}

function addCategory(el) {
  if (!el.form) return;
  const draft = captureCustomize(el.form);
  const name = String(new FormData(el.form).get("new-category") || "").trim();
  if (!name) return;
  draft.categories.push({ id: freshId(draft.categories, name), name, tax: false, archived: false });
  S.error = "";
  render();
}

function addField(el) {
  if (!el.form) return;
  const draft = captureCustomize(el.form);
  const form = new FormData(el.form);
  const name = String(form.get("new-field") || "").trim();
  const record = form.get("new-record") === "vendor" ? "vendor" : "bill";
  if (!name) return;
  const count = (draft.fields || []).filter((row) => (row.record || "bill") === record).length;
  if (count >= 15) {
    S.error = "15 custom fields is the limit for that record.";
    render();
    return;
  }
  draft.fields.push({
    id: freshId(draft.fields, `${record}-${name}`),
    name,
    record,
    type: "text",
    required: false,
    show: true,
    options: "",
  });
  S.error = "";
  render();
}

function moveCustomize(el, key, dir) {
  if (!el.form) return;
  const draft = captureCustomize(el.form);
  const rows = draft[key] || [];
  const index = rows.findIndex((row) => row.id === el.dataset.id);
  const next = index + dir;
  if (index < 0 || next < 0 || next >= rows.length) return;
  const [item] = rows.splice(index, 1);
  rows.splice(next, 0, item);
  render();
}

async function applyTemplate(el) {
  if (!el.form) return;
  captureCustomize(el.form);
  await loadTemplates();
  const id = String(new FormData(el.form).get("template") || S.customizeDraft.template || "basic");
  const template = (S.templates || []).find((row) => row.id === id);
  if (!template) return;
  const merged = mergeTemplate(S.customizeDraft, template);
  merged.rev = S.customizeDraft.rev;
  merged.updated_at = S.customizeDraft.updated_at;
  S.customizeDraft = merged;
  S.error = "";
  render();
}

function optionalCents(raw) {
  const text = String(raw ?? "").trim();
  if (!text) return -1;
  const cents = parseCents(text);
  if (cents === null || cents < 0) throw new Error("Enter a dollar amount, or leave it blank.");
  return cents;
}

async function saveBillsSetup(el) {
  if (S.me.effective_role !== "owner") return;
  const draft = captureCustomize(el.form);
  const pin = await askPin();
  if (!pin) return;
  draft.id = "customize";
  const sections = ["categories", "fields", "template"];
  if (draft.rev) await saveExisting("customize", draft, pin, null, null, sections);
  else await saveNew("customize", draft, pin, null, null, sections);
  await loadDesk();
  S.customizeDraft = JSON.parse(JSON.stringify(S.docs.customize || draft));
  S.error = "";
  render();
}

async function saveApprovalRules(el) {
  if (S.me.effective_role !== "owner") return;
  const form = new FormData(el.form);
  const approver = optionalCents(form.get("approver_limit"));
  const two = optionalCents(form.get("two_approval"));
  const pin = await askPin();
  if (!pin) return;
  const menu = {};
  for (const id of ["sheet", "history", "logins", "log", "alerts", "briefing", "team", "reports"]) {
    menu[id] = form.get(`menu-${id}`) === "on";
  }
  await call("/api/settings/customize", {
    method: "POST",
    body: {
      payment_pin: pin,
      approver_limit_cents: approver,
      two_approval_cents: two,
      menu,
    },
  });
  await refreshMe();
  S.error = "";
  render();
}

async function saveCustomize(el) {
  if (S.me.effective_role !== "owner") return;
  const form = new FormData(el.form);
  const approver = optionalCents(form.get("approver_limit"));
  const two = optionalCents(form.get("two_approval"));
  const draft = captureCustomize(el.form);
  const pin = await askPin();
  if (!pin) return;
  draft.id = "customize";
  const sections = ["categories", "fields", "template"];
  if (draft.rev) await saveExisting("customize", draft, pin, null, null, sections);
  else await saveNew("customize", draft, pin, null, null, sections);
  const menu = {};
  for (const id of ["sheet", "history", "logins", "log", "alerts", "briefing", "team", "reports"]) {
    menu[id] = form.get(`menu-${id}`) === "on";
  }
  await call("/api/settings/customize", {
    method: "POST",
    body: {
      payment_pin: pin,
      approver_limit_cents: approver,
      two_approval_cents: two,
      menu,
    },
  });
  await refreshMe();
  await loadDesk();
  S.customizeDraft = JSON.parse(JSON.stringify(S.docs.customize || draft));
  S.error = "";
  render();
}

async function saveNote(el) {
  if (S.me.effective_role !== "owner") return;
  const form = new FormData(el.form);
  const title = String(form.get("title") || "").trim();
  if (!title) {
    told("Title is needed", "title");
    return;
  }
  S.fieldNote = null;
  const id = clientRecordId(el, "note", (el.dataset && el.dataset.id) || "");
  await saveNew("note", { id, title, body: String(form.get("body") || "") });
  releaseStampedId(el, "note");
  await loadDesk();
  render();
}

function contactBlocked(parts) {
  return notesBlocked(parts.filter(Boolean).join(" "));
}

async function saveContact(el) {
  const form = new FormData(el.form);
  const group = el.dataset.group || "employee";
  const existingId = el.dataset.id || "";
  const prefix = group === "site" ? "site" : "contact";
  const id = clientRecordId(el, prefix, existingId);
  let record;
  let kind = "contact";
  if (group === "site") {
    kind = "site";
    record = {
      id,
      name: String(form.get("name") || "").trim(),
      url: String(form.get("url") || "").trim(),
      purpose: String(form.get("purpose") || "").trim(),
      login_id: String(form.get("login_id") || "").trim(),
    };
    if (!record.name) {
      S.error = "Name is required.";
      render();
      return;
    }
    if (contactBlocked([record.name, record.url, record.purpose])) {
      S.error = "Leave SSN, pay, and bank numbers out of contacts.";
      render();
      return;
    }
  } else if (group === "other") {
    record = {
      id,
      group: "other",
      title: String(form.get("title") || "").trim(),
      details: String(form.get("details") || "").trim(),
      tags: String(form.get("tags") || "").trim(),
    };
    if (!record.title) {
      S.error = "Title is required.";
      render();
      return;
    }
    if (contactBlocked([record.title, record.details, record.tags])) {
      S.error = "Leave SSN, pay, and bank numbers out of contacts.";
      render();
      return;
    }
  } else {
    record = {
      id,
      group: "employee",
      name: String(form.get("name") || "").trim(),
      role: String(form.get("role") || "").trim(),
      phone: String(form.get("phone") || "").trim(),
      phone2: String(form.get("phone2") || "").trim(),
      hours: String(form.get("hours") || "").trim(),
      fixes: String(form.get("fixes") || "").trim(),
      policy_no: String(form.get("policy_no") || "").trim(),
      claims_phone: String(form.get("claims_phone") || "").trim(),
      end: String(form.get("end") || "").trim(),
      email: String(form.get("email") || "").trim(),
      notes: String(form.get("notes") || "").trim(),
      member_wallet: String(form.get("member_wallet") || "").trim(),
    };
    if (!record.name) {
      S.error = "Name is required.";
      render();
      return;
    }
    if (contactBlocked([
      record.name, record.role, record.phone, record.phone2, record.hours, record.fixes,
      record.policy_no, record.claims_phone, record.end, record.email, record.notes,
    ])) {
      S.error = "Leave SSN, pay, and bank numbers out of contacts.";
      render();
      return;
    }
  }
  const list = kind === "site" ? (S.docs.sites || []) : (S.docs.contacts || []);
  const prior = list.find((row) => row.id === record.id);
  if (prior) await saveExisting(kind, { ...prior, ...record });
  else await saveNew(kind, record);
  releaseStampedId(el, prefix);
  await loadDesk();
  render();
}

async function deleteContact(el) {
  if (S.me.effective_role !== "owner") return;
  await call(recordUrl(el.dataset.id), { method: "DELETE" });
  if (S.pageId === el.dataset.id) location.hash = "#/contacts";
  await loadDesk();
  render();
}

async function contactFile(el) {
  const file = el.files && el.files[0];
  if (!file) return;
  S.contactImport = await rowsFromSheet(file);
  render();
}

async function importContacts() {
  const pack = S.contactImport;
  if (!pack || !pack.rows) return;
  const map = pack.map || {};
  let blocked = 0;
  for (const row of pack.rows) {
    const person = {
      id: `c-${Date.now()}-${Math.random().toString(16).slice(2, 8)}`,
      group: "employee",
      name: mappedCell(row, map.map_name),
      role: mappedCell(row, map.map_role),
      phone: mappedCell(row, map.map_phone),
      email: mappedCell(row, map.map_email),
      notes: mappedCell(row, map.map_notes),
      member_wallet: "",
    };
    if (!person.name) continue;
    if (contactBlocked([person.name, person.role, person.phone, person.email, person.notes])) {
      blocked += 1;
      continue;
    }
    await saveNew("contact", person);
  }
  S.contactImport = null;
  if (blocked) S.error = "Leave SSN, pay, and bank numbers out of contacts.";
  await loadDesk();
  render();
}

async function exportContacts(kind) {
  const pin = await askPin();
  if (!pin) return;
  await call("/api/contacts/export", { method: "POST", body: { payment_pin: pin } });
  const rows = exportRows({ contacts: S.docs.contacts, sites: S.docs.sites, vendors: S.docs.vendors });
  if (S.config && S.config.mode === "demo") rows.unshift({ group: PRETEND_MONEY });
  const stamp = todayYMD();
  const base = exportFileName(S.businessName || "business", "contacts", stamp);
  if (kind === "xlsx") {
    if (!window.XLSX) throw new Error("The spreadsheet reader did not load.");
    const book = window.XLSX.utils.book_new();
    const sheet = window.XLSX.utils.json_to_sheet(rows);
    window.XLSX.utils.book_append_sheet(book, sheet, "Contacts");
    window.XLSX.writeFile(book, `${base}.xlsx`);
    render();
    return;
  }
  const columns = [
    ["group", "Group"], ["name", "Name"], ["role", "Role"], ["phone", "Phone"],
    ["email", "Email"], ["site", "Site"], ["notes", "Notes"],
  ];
  exportCsv(columns, rows, `${base}.csv`, [S.config && S.config.mode === "demo" ? PRETEND_MONEY : "", "Contacts. Betty does not email or call."].filter(Boolean));
  render();
}

async function saveContactsRole(el) {
  const on = !!(el.form && el.form.elements.on && el.form.elements.on.checked);
  const saved = await call("/api/settings/contacts", { method: "POST", body: { on } });
  S.me.approver_contacts = !!saved.approver_contacts;
  await refreshMe();
  told("Saved");
}

async function usePolicyTemplate(el) {
  if (S.me.effective_role !== "owner") return;
  const found = POLICY_TEMPLATES.find((row) => row.id === el.dataset.id);
  if (!found) return;
  if ((S.docs.policies || []).some((row) => row.id === found.id)) {
    location.hash = `#/policies/${found.id}`;
    return;
  }
  await saveNew("policy", { ...found, updated_by: "Owner", updated_on: todayYMD(), history: [], file_id: "" });
  await loadDesk();
  location.hash = `#/policies/${found.id}`;
}

async function savePolicy(el) {
  if (S.me.effective_role !== "owner") return;
  const form = new FormData(el.form);
  const existingId = el.dataset.id || "";
  const prior = (S.docs.policies || []).find((row) => row.id === existingId);
  const title = String(form.get("title") || "").trim();
  const body = S.policyPaste != null ? S.policyPaste : String(form.get("body") || "");
  if (!title) {
    S.error = "Title is required.";
    render();
    return;
  }
  const tags = [...form.getAll("tags")].map((tag) => String(tag));
  const previous = prior && prior.body !== body
    ? [{ title: prior.title, body: prior.body, tags: prior.tags || [], updated_by: prior.updated_by || "", updated_on: prior.updated_on || "" }, ...(prior.history || [])].slice(0, 5)
    : ((prior && prior.history) || []);
  const record = {
    id: clientRecordId(el, "policy", existingId),
    title,
    tags,
    body,
    draft: false,
    file_id: S.policyFileId || (prior && prior.file_id) || "",
    updated_by: "Owner",
    updated_on: todayYMD(),
    history: previous,
  };
  if (tags.includes("spending")) {
    const limit = moneyLimitCents({ body });
    if (limit != null) record.limit_cents = limit;
  }
  if (prior) await saveExisting("policy", { ...prior, ...record });
  else await saveNew("policy", record);
  releaseStampedId(el, "policy");
  S.policyFileId = "";
  S.policyFileNote = "";
  S.policyPaste = null;
  await loadDesk();
  if (!existingId) location.hash = `#/policies/${record.id}`;
  else render();
}

async function deletePolicy(el) {
  if (S.me.effective_role !== "owner") return;
  await call(recordUrl(el.dataset.id), { method: "DELETE" });
  if (S.pageId === el.dataset.id) location.hash = "#/policies";
  await loadDesk();
  render();
}

async function policyFile(el) {
  const file = el.files && el.files[0];
  if (!file) return;
  if (file.size > POLICY_FILE_MAX) {
    S.error = `That file is over ${POLICY_FILE_MAX / (1024 * 1024)} MB.`;
    render();
    return;
  }
  const name = String(file.name || "").toLowerCase();
  if (name.endsWith(".txt") || file.type === "text/plain") {
    const text = await file.text();
    const box = el.form && el.form.elements.body;
    S.policyPaste = text;
    S.policyFileNote = "The text file is in the section. Save to keep it.";
    render();
    return;
  }
  const data = await readFile(file, POLICY_FILE_MAX);
  const id = freshUploadId("policy");
  await writeRecord("file", id, { id, name: file.name, data });
  S.policyFileId = id;
  S.policyFileNote = "PDF stays view-only. Paste the key parts into the section.";
  if (!name.endsWith(".pdf")) S.policyFileNote = "That document is saved. Paste the key parts into the section.";
  render();
}

function useSampleForm() {
  const base = (S.config && S.config.sample_biller_url) || "";
  const input = document.querySelector("input[name=url]");
  if (input && base) input.value = `${base}/onboarding`;
}

async function fillForm(el) {
  const form = new FormData(el.form);
  let url = String(form.get("url") || "").trim();
  const vendor = (S.docs.vendors || []).find((row) => row.id === String(form.get("vendor") || ""));
  if (!url && vendor && vendor.website) url = String(vendor.website);
  const purpose = String(form.get("purpose") || "").trim();
  const profile = S.docs.profile || {};
  const address = [profile.address1, profile.address2, profile.city, profile.region, profile.postal].filter(Boolean).join(", ");
  const body = {
    url,
    purpose,
    profile: {
      name: profile.legal_name || profile.name || "",
      address,
      phone: profile.phone || "",
      email: profile.email || "",
    },
    vendor: vendor ? { name: vendor.legal_name || vendor.name || "", w9: vendor.w9 || "" } : {},
  };
  const login = vendor && vendor.login_id
    ? (S.docs.logins || []).find((row) => row.id === vendor.login_id)
    : null;
  if (login) {
    const page = hostOf(url);
    const pinned = storedSignHosts(vendor, login);
    const allowed = new Set([hostOf(login.site), ...pinned].filter(Boolean));
    if (page && allowed.has(page)) {
      body.login_id = login.id;
      body.vendor_id = vendor.id;
      const ready = await ensureLoginSecret(login);
      if (!ready) return;
      if (login.username && login.password) body.login = { username: login.username, password: login.password };
    }
  }
  S.formRun = await call("/api/forms/start", { method: "POST", body });
  S.error = "";
  releaseCap("form");
  syncFormPoll();
  render();
}

function syncFormPoll() {
  clearInterval(S.formTimer);
  S.formTimer = null;
  const run = S.formRun;
  if (!run || !run.id || run.status !== "running") return;
  S.formTimer = setInterval(() => {
    pollForm().catch((error) => {
      S.error = (error && error.message) || "Something went wrong.";
      clearInterval(S.formTimer);
      S.formTimer = null;
      render();
    });
  }, 500);
}

export function pollBlocked(hold) {
  return !!(hold && (hold.lock || hold.pin || hold.edit));
}

export function pollPaint(hold, prev, next) {
  if (pollBlocked(hold)) return false;
  const before = prev || {};
  const after = next || {};
  const status = String(after.status || "");
  const message = String(after.message != null ? after.message : (after.last_message || ""));
  const oldMessage = String(before.message != null ? before.message : (before.last_message || ""));
  return status !== String(before.status || "") || message !== oldMessage;
}

function pollHold() {
  return {
    lock: S.screen === "lock",
    pin: !!S.pinAsk,
    // An open login form holds only its own page. An open Ask Betty holds none: a redraw keeps what is typed.
    edit: !!(S.editing || S.markId || (S.loginEdit && S.page === "logins")),
  };
}

async function pollForm() {
  if (!S.formRun || !S.formRun.id || S.formRun.status !== "running") return;
  const row = await call(`/api/forms/${encodeURIComponent(S.formRun.id)}`);
  if (!S.formRun || S.formRun.id !== row.id) return;
  const paint = pollPaint(pollHold(), S.formRun, row);
  S.formRun = row;
  if (row.status !== "running") {
    clearInterval(S.formTimer);
    S.formTimer = null;
  }
  if (row.status === "submitted") {
    await keepSubmittedForm(row);
    return;
  }
  if (paint) render();
}

async function formAnswers(el) {
  if (!S.formRun || !S.formRun.id) return;
  const values = [...el.form.querySelectorAll("[data-need]")].map((input) => ({ ref: input.dataset.need, value: input.value }));
  S.formRun = await call(`/api/forms/${S.formRun.id}/answers`, { method: "POST", body: { values } });
  if (S.formRun && S.formRun.status === "running") syncFormPoll();
  render();
}

async function formSubmit(el) {
  if (!S.formRun || !S.formRun.id) return;
  const pin = await askPin();
  if (!pin) return;
  const fields = [...el.form.querySelectorAll("[data-field]")].map((input) => ({ ref: input.dataset.field, value: input.value }));
  const result = await call(`/api/forms/${S.formRun.id}/submit`, { method: "POST", body: { payment_pin: pin, fields } });
  S.formRun = result;
  if (result.status === "running") {
    syncFormPoll();
    render();
    return;
  }
  if (result.status === "submitted") {
    await keepSubmittedForm(result);
    return;
  }
  render();
}

async function keepSubmittedForm(result) {
  if (!result || result.status !== "submitted" || result.formKept) return;
  if (result.id && S.formKept === result.id) return;
  const shot = typeof result.screenshot === "string" && result.screenshot.startsWith("iVBOR")
    ? `data:image/png;base64,${result.screenshot}` : "";
  const id = importRowId("form", formImportPlace(result), "form");
  await saveNew("form", {
    id,
    host: result.host,
    date: result.date,
    screenshot: shot,
    fields: (result.fields || []).map((row) => ({ label: row.label, value: row.value, source: row.source })),
  });
  result.formKept = true;
  if (result.id) S.formKept = result.id;
  releaseImportRow("form", formImportPlace(result), "form");
  await loadDesk();
  location.hash = "#/history";
  if (!pollBlocked(pollHold())) render();
}

async function formCancel() {
  clearInterval(S.formTimer);
  S.formTimer = null;
  if (!S.formRun || !S.formRun.id) {
    S.formRun = null;
    render();
    return;
  }
  await call(`/api/forms/${encodeURIComponent(S.formRun.id)}/cancel`, { method: "POST", body: {} });
  S.formRun = null;
  render();
}

function prepareReport() {
  if (!S.reportFilters) {
    const today = S.today || todayYMD();
    S.reportFilters = { from: addDays(today, -90), to: today, category: "", fieldId: "", fieldValue: "" };
  }
  S.report = reportPack({
    bills: S.docs.bills,
    vendors: S.docs.vendors,
    activity: S.activity,
    runs: S.runs || [],
    today: S.today || todayYMD(),
    from: S.reportFilters.from,
    to: S.reportFilters.to,
    category: S.reportFilters.category,
    fieldId: S.reportFilters.fieldId,
    fieldValue: S.reportFilters.fieldValue,
  });
}

export function payPollContinues(screen, runId, status) {
  if (screen !== "app" || !runId) return false;
  return !PAY_DONE.has(status || "");
}

export function staleCopy(status, detail) {
  if (status !== 409) return false;
  const text = String(detail || "");
  return text.includes("Someone else changed this") && text.includes("Here's the latest version.");
}

export function applyServerPaid(bill, paid) {
  if (!bill || !paid || paid.status !== "Paid") return bill;
  bill.status = "Paid";
  if (paid.paid_date) bill.paid_date = paid.paid_date;
  if (paid.conf_number) bill.conf_number = paid.conf_number;
  bill.by_hand = false;
  return bill;
}

export function billsToStamp(bills, runs, activity) {
  const paid = new Set();
  for (const row of runs || []) {
    if (row && row.status === "paid" && row.bill_id) paid.add(row.bill_id);
  }
  for (const row of activity || []) {
    if (row && row.action === "bill_paid" && row.target) paid.add(row.target);
  }
  const ids = [];
  for (const bill of bills || []) {
    if (!bill || !paid.has(bill.id)) continue;
    if (String(bill.status || "").toLowerCase().startsWith("paid")) continue;
    ids.push(bill.id);
  }
  return ids;
}

async function stampPaidBills() {
  for (const id of billsToStamp(S.docs && S.docs.bills, S.runs, S.activity)) {
    const bill = (S.docs.bills || []).find((row) => row.id === id);
    if (!bill) continue;
    bill.status = "Paid";
    try {
      await putBill(bill, "paid_stamp");
    } catch { /* a second pay is still refused */ }
  }
}

function applyRuns(listed) {
  S.runsLoaded = true;
  S.runs = (listed && listed.runs) || [];
  S.holds = (S.runs || []).filter((row) => row.status === "interrupted" && Number(row.submitted));
  prepareReport();
}

async function loadRuns() {
  let ok = false;
  try {
    applyRuns(await call("/api/runs"));
    ok = true;
  } catch {
    applyRuns({ runs: [] });
  }
  if (S.page === "reports") render();
  return ok;
}

function reportFilter(el) {
  const form = el.form || el.closest("form");
  if (!form) return;
  const data = new FormData(form);
  S.reportFilters = {
    from: String(data.get("from") || ""),
    to: String(data.get("to") || ""),
    category: String(data.get("category") || ""),
    fieldId: String(data.get("fieldId") || ""),
    fieldValue: String(data.get("fieldValue") || ""),
  };
  S.reportText = "";
  prepareReport();
  render();
}

async function reportTake() {
  if (S.me.effective_role !== "owner" || !S.me.report_take || !S.report) return;
  const labels = reportLabels(S.report);
  const takeBody = publicTake(S.report);
  const takeNote = await jobNote("review", (S.report && S.report.id) || "review", (labels && labels[0]) || "");
  if (takeNote) takeBody.note = takeNote;
  const posted = await call("/api/reports/take", { method: "POST", body: takeBody });
  const res = await waitAi(posted);
  if (jobInterrupted(res)) {
    await showInterrupt(posted && posted.ai_job, { kind: "review", id: (S.report && S.report.id) || "review", typed: (labels && labels[0]) || "" }, res);
    return;
  }
  if (res && !res.taken && posted && posted.ai_job) {
    await placeFinished(posted.ai_job, { kind: "review", id: (S.report && S.report.id) || "review", typed: (labels && labels[0]) || "" }, res);
  }
  if (res && res.ok === false && holdCap(res.text, "summary", res && res.cap)) S.reportText = "";
  else {
    releaseCap("summary");
    S.reportText = applyReportLabels((res && res.text) || "", labels);
  }
  render();
}

async function saveReportTake(el) {
  if (S.me.effective_role !== "owner") return;
  const pin = await askPin();
  if (!pin) return;
  const saved = await call("/api/settings/report-take", {
    method: "POST",
    body: { payment_pin: pin, take: Boolean(new FormData(el.form).get("take")) },
  });
  S.me.report_take = saved.report_take;
  S.error = "";
  render();
}

async function saveReportRoles(el) {
  if (S.me.effective_role !== "owner") return;
  const approver = Boolean(new FormData(el.form).get("approver"));
  const pin = await askPin();
  if (!pin) return;
  const saved = await call("/api/settings/report-roles", {
    method: "POST",
    body: { payment_pin: pin, roles: approver ? ["owner", "approver"] : ["owner"] },
  });
  S.me.report_roles = saved.report_roles;
  S.error = "";
  render();
}

async function saveReport(el) {
  const roles = (S.me && S.me.report_roles) || ["owner"];
  if (!roles.includes(S.me.effective_role)) return;
  const form = new FormData(el.form);
  const name = String(form.get("name") || "").trim();
  if (!name) {
    S.error = "Name the report.";
    render();
    return;
  }
  const id = `report-${Date.now().toString(36)}`;
  const schedule = {
    kind: String(form.get("schedule") || "off"),
    time: String(form.get("time") || "08:00"),
    weekday: Number(form.get("weekday")),
    day: Number(form.get("day")),
  };
  const obj = {
    id,
    name,
    type: String(form.get("type") || "Summary"),
    range: String(form.get("range") || "month"),
    vendors: form.getAll("vendors").map(String).filter(Boolean),
    categories: form.getAll("categories").map(String).filter(Boolean),
    columns: form.getAll("column").map(String).filter(Boolean),
    summary: form.get("summary") === "on",
    schedule,
  };
  await saveNew("report", obj);
  S.docs.reports.push(obj);
  await call("/api/reports/saved", { method: "POST", body: { id } });
  const tz = (S.docs.profile && S.docs.profile.timezone) || "UTC";
  await call("/api/reports/schedule", {
    method: "POST",
    body: { id, kind: schedule.kind, time: schedule.time, weekday: schedule.weekday, day: schedule.day, tz },
  });
  S.reportSchedules = (S.reportSchedules || []).filter((row) => row.id !== id);
  if (schedule.kind !== "off") {
    S.reportSchedules.push({
      id,
      wallet: S.me.wallet,
      kind: schedule.kind,
      hhmm: schedule.time,
      weekday: schedule.weekday,
      month_day: schedule.day,
      tz,
    });
  }
  S.openReport = id;
  S.error = "";
  markReportSeen(id);
  render();
}

async function openSavedReport(el) {
  const id = el.dataset.id || "";
  S.openReport = id;
  markReportSeen(id);
  const def = (S.docs.reports || []).find((row) => row.id === id);
  if (def && def.summary && S.me.briefing_summary) {
    const packed = savedRows(def, deskDocs(), S.today || todayYMD());
    const items = packed.rows.slice(0, 40).map((row) => ({
      vendor: String(row.vendor || row.name || ""),
      amount: formatCents(row.amount || 0),
      due: String(row.due || row.paid || ""),
      title: String(def.type || "Report"),
    }));
    const posted = await call("/api/briefing/summary", { method: "POST", body: { items } });
    const res = await waitAi(posted);
    if (!res || res.taken) return;
    S.reportText = res.text || "";
  }
  if (S.page !== "reports") location.hash = "#/reports";
  else render();
}

function closeSavedReport() {
  S.openReport = "";
  S.reportText = "";
  render();
}

async function unscheduleReport(el) {
  const id = el.dataset.id || "";
  await call("/api/reports/schedule", { method: "POST", body: { id, kind: "off" } });
  S.reportSchedules = (S.reportSchedules || []).filter((row) => row.id !== id);
  const def = (S.docs.reports || []).find((row) => row.id === id);
  if (def && def.schedule) def.schedule.kind = "off";
  render();
}

function markReportSeen(id) {
  const def = (S.docs.reports || []).find((row) => row.id === id);
  if (!def) return;
  const schedule = scheduleOf(def, S.reportSchedules, (S.docs.profile && S.docs.profile.timezone) || "UTC");
  if (!schedule) return;
  const key = reportOccurrence(schedule, new Date());
  if (!key) return;
  let seen = {};
  try {
    seen = JSON.parse(sessionStorage.getItem("ab.reportSeen") || "{}");
  } catch {
    seen = {};
  }
  seen[id] = key;
  sessionStorage.setItem("ab.reportSeen", JSON.stringify(seen));
}

function rowsForExport() {
  if (S.openReport) {
    const def = (S.docs.reports || []).find((row) => row.id === S.openReport);
    if (def) return savedRows(def, deskDocs(), S.today || todayYMD());
  }
  return reportRows(S.report || {});
}

function deskDocs() {
  return { bills: S.docs.bills, vendors: S.docs.vendors, activity: S.activity, runs: S.runs };
}

async function exportReport() {
  const packed = rowsForExport();
  const preface = [S.config && S.config.mode === "demo" ? PRETEND_MONEY : "", ((S.docs.profile && (S.docs.profile.legal_name || S.docs.profile.name)) || "Your business"), (S.report && S.report.advice) || "", ""].filter((line, index) => index > 0 || line);
  const sheet = rowsToSheet(packed.columns, packed.rows, preface);
  const out = await tableWorkbook([{ sheet, name: "Report" }], preface.length);
  const stamp = (S.reportFilters && S.reportFilters.to) || todayYMD();
  const name = `${exportFileName(S.businessName || "business", "bills", stamp).replace(/-bills-/, "-report-")}.xlsx`;
  const blob = new Blob([out], { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

function exportReportCsv() {
  const packed = rowsForExport();
  const stamp = (S.reportFilters && S.reportFilters.to) || todayYMD();
  const name = `${exportFileName(S.businessName || "business", "bills", stamp).replace(/-bills-/, "-report-")}.csv`;
  const preface = [S.config && S.config.mode === "demo" ? PRETEND_MONEY : "", (S.docs.profile && (S.docs.profile.legal_name || S.docs.profile.name)) || "Your business", (S.report && S.report.advice) || ""].filter((line, index) => index > 0 || line);
  exportCsv(packed.columns, packed.rows, name, preface);
}

function printReport() {
  const packed = rowsForExport();
  const head = packed.columns.map((col) => `<th>${escapeText(col[1])}</th>`).join("");
  const lines = packed.rows.map((row) => `<tr>${packed.columns.map((col) => {
    const value = col[0] === "amount" ? formatCents(row[col[0]]) : row[col[0]];
    return `<td>${escapeText(value)}</td>`;
  }).join("")}</tr>`).join("");
  const open = (S.docs.reports || []).find((row) => row.id === S.openReport);
  const title = (open && open.name) || "Reports";
  const root = document.getElementById("print-root");
  root.className = "";
  root.innerHTML = `<article>${pretendMoney(S)}${businessBlock(S.docs.profile, logoData())}<h1>${escapeText(title)}</h1><p>${escapeText((S.report && S.report.advice) || "")}</p><table><thead><tr>${head}</tr></thead><tbody>${lines}</tbody></table></article>`;
  window.print();
}

function readCustom(form, record, kind) {
  const fields = ((S.docs.customize && S.docs.customize.fields) || []).filter((row) => (row.record || "bill") === kind).slice(0, 15);
  const custom = { ...((record && record.custom) || {}) };
  for (const field of fields) {
    const key = `c_${field.id}`;
    if (field.type === "yesno") custom[field.id] = form.get(key) === "on" ? "Yes" : "No";
    else custom[field.id] = String(form.get(key) ?? "");
  }
  return custom;
}

function customPrintLines(record, kind) {
  const fields = ((S.docs.customize && S.docs.customize.fields) || []).filter((row) => (row.record || "bill") === kind).slice(0, 15);
  return fields.map((field) => {
    const value = record.custom && record.custom[field.id];
    if (value === undefined || value === null || value === "") return "";
    return `<p>${escapeText(field.name)}: ${escapeText(value)}</p>`;
  }).join("");
}

async function sealLogin(obj) {
  const listed = { ...obj };
  const password = String(listed.password || "");
  delete listed.password;
  delete listed.sealed;
  const key = recordKey("login", listed);
  return {
    enc: await encryptJson(key, listed),
    secret: await encryptJson(key, { password }),
  };
}

function finishSeparate(confirm) {
  const pending = S.separateAsk;
  if (!pending || !pending.resolve) return;
  S.separateAsk = null;
  if (!confirm) {
    pending.resolve(false);
    render();
    return;
  }
  if (!S.me || S.me.effective_role !== "owner") {
    pending.resolve(false);
    S.error = "An Owner must confirm this is a separate bill.";
    render();
    return;
  }
  render();
  askPin().then((pin) => pending.resolve(pin ? { pin } : false));
}

function askSeparate(match) {
  return new Promise((resolve) => {
    S.separateAsk = { match, resolve };
    bumpIdle();
    render();
  });
}

async function commitRecord(path, method, body) {
  try {
    return await call(path, { method, body });
  } catch (error) {
    const match = error && error.detail && error.detail.code === "same_invoice" ? error.detail.match : null;
    if (!error || error.status !== 409 || !match || body.separate) throw error;
    const answer = await askSeparate(match);
    if (!answer || !answer.pin) {
      const stop = new Error("Not saved. It matches a bill already on file.");
      stop.handled = true;
      throw stop;
    }
    return call(path, { method, body: { ...body, separate: true, payment_pin: answer.pin } });
  }
}

async function stampComputed(kind, record) {
  if (kind === "vendor" && record) record.payment_fp = await paymentFingerprint(record);
  return record;
}

async function lookupRecord(id) {
  if (!id) return null;
  try {
    const listed = await call(`/api/records?id=${encodeURIComponent(recordStoreId(id))}`);
    const want = recordStoreId(id);
    return ((listed && listed.records) || []).find((row) => row && row.id === want) || null;
  } catch {
    return null;
  }
}

async function writeRecord(kind, id, body, opt) {
  const options = opt || {};
  const record = body && typeof body === "object" ? body : {};
  record.id = record.id || id;
  return saveNew(
    kind, record,
    options.pin || null, options.activity || null, options.fields || null, options.sections || null,
    options.extra || null,
  );
}

async function saveNew(kind, obj, pin, activity, fields, sections, extra) {
  if (obj) {
    const stored = storedDoc(kind, obj.id);
    const serverRow = stored ? null : await lookupRecord(obj.id);
    const plan = planWrite(obj, stored, serverRow);
    if (plan.method === "PUT") {
      if (!storedRev(obj.rev)) obj.rev = plan.rev;
      return saveExisting(kind, obj, pin, activity, fields, sections);
    }
  }
  await stampComputed(kind, obj);
  let enc;
  let secret = null;
  if (kind === "login") {
    const sealed = await sealLogin(obj);
    enc = sealed.enc;
    secret = sealed.secret;
  } else if (kind === "connection") {
    const sealed = await sealConnection(obj, recordKey(kind, obj));
    enc = sealed.enc;
    secret = sealed.secret;
  } else {
    enc = await encryptJson(recordKey(kind, obj), obj);
  }
  const body = { kind, id: recordStoreId(obj.id), iv: enc.iv, ciphertext: enc.ciphertext };
  if (kind === "helper") {
    body.name = String(obj.name || "");
    body.skills = Array.isArray(obj.skills) ? obj.skills : [];
  }
  if (secret) {
    body.secret_iv = secret.iv;
    body.secret_ciphertext = secret.ciphertext;
  }
  const audience = recordAudience(kind, obj);
  if (audience) body.audience = audience;
  if (pin) body.payment_pin = pin;
  if (activity) body.activity = activity;
  if (fields) body.fields = fields;
  if (sections && sections.length) body.sections = sections;
  if (kind === "vendor") {
    body.pay_site = String((extra && extra.pay_site) || obj.pay_site || "");
    body.payment_fingerprint = obj.payment_fp;
  }
  if (kind === "bill" && (obj.status === "Draft" || obj.draft)) {
    body.draft = true;
    body.file_name = String(obj.file_name || "").slice(0, 120);
  } else if (kind === "bill") body.terms = await billPayTerms(obj);
  if (kind === "profile") body.public_name = String(obj.dba || obj.legal_name || obj.name || "").trim().slice(0, 120);
  let saved;
  try {
    saved = await commitRecord("/api/records", "POST", body);
  } catch (error) {
    if (error && error.status === 409 && String(error.message || "").includes("already exists")) {
      const serverRow = await lookupRecord(obj.id);
      const rev = storedRev(serverRow && serverRow.rev);
      if (rev) {
        obj.rev = rev;
        return saveExisting(kind, obj, pin, activity, fields, sections);
      }
    }
    throw error;
  }
  obj.rev = saved.rev;
  obj.updated_at = saved.updated_at;
  noteSync(saved.updated_at);
  noteSavedActivity(saved);
  return saved;
}

function noteSync(stamp) {
  if (stamp && (!S.syncedAt || stamp > S.syncedAt)) S.syncedAt = stamp;
}

function noteSavedActivity(saved) {
  const rows = saved && saved.activity;
  if (!Array.isArray(rows) || !rows.length) return;
  const have = new Set((S.activity || []).map((row) => row.id));
  const next = (S.activity || []).slice();
  for (const row of rows) {
    if (!row || have.has(row.id)) continue;
    have.add(row.id);
    next.push(row);
  }
  S.activity = next;
}

async function saveProfile(el) {
  if (S.me.effective_role !== "owner") return;
  const form = new FormData(el.form);
  const clockOn = form.get("clock_24") === "on";
  try { localStorage.setItem("ab.clock24", clockOn ? "1" : "0"); } catch { /* private mode */ }
  setClock24(clockOn);
  const prev = S.docs.profile || { id: "profile" };
  const legal = String(form.get("legal_name") || "").trim();
  const dba = String(form.get("dba") || "").trim();
  let logoId = prev.logo_id || "";
  let logoHistory = Array.isArray(prev.history) ? prev.history.slice() : [];
  const file = el.form.elements.logo && el.form.elements.logo.files[0];
  if (file) {
    if (file.size > 500 * 1024) {
      S.error = "Logo must be 500 KB or smaller.";
      render();
      return;
    }
    if (file.type !== "image/png" && file.type !== "image/jpeg") {
      S.error = "Logo must be a PNG or JPG.";
      render();
      return;
    }
    const data = await readFile(file);
    const uploaded = withFileHistory({ logo_id: logoId, history: logoHistory }, "logo_id", freshUploadId("logo"));
    logoId = uploaded.logo_id;
    logoHistory = uploaded.history || logoHistory;
    await writeRecord("file", logoId, { id: logoId, name: file.name, data });
  }
  const phone = String(form.get("phone") || "").trim();
  const email = String(form.get("email") || "").trim();
  const tax = S.profileTax ? String(form.get("tax_id") || "") : (prev.tax_id || "");
  let next = {
    id: "profile",
    name: dba || legal,
    legal_name: legal,
    dba,
    address1: String(form.get("address1") || "").trim(),
    address2: String(form.get("address2") || "").trim(),
    city: String(form.get("city") || "").trim(),
    region: String(form.get("region") || "").trim(),
    postal: String(form.get("postal") || "").trim(),
    country: String(form.get("country") || "United States").trim() || "United States",
    phone,
    email,
    website: String(form.get("website") || "").trim(),
    tax_id: tax,
    logo_id: logoId,
    history: logoHistory,
    fiscal_month: Number(form.get("fiscal_month") || 1),
    timezone: String(form.get("timezone") || browserZone()),
    currency: "USD",
    seed_version: prev.seed_version || "",
    seed_day: prev.seed_day || "",
  };
  if (S.config && S.config.mode === "demo") {
    next = fillEmptyProfile(next, sampleCompany().profile);
    next.name = next.dba || next.legal_name;
  }
  if (!String(next.legal_name || "").trim()) {
    S.error = "Legal name is required.";
    render();
    return;
  }
  if (next.phone && !phoneAccepted(next.phone)) {
    S.error = "Use a phone number. Brackets, spaces, and dashes are fine.";
    render();
    return;
  }
  const names = [...profileFields(next), "logo"];
  await writeRecord("profile", "profile", next, { fields: names });
  S.profileTax = false;
  S.error = "";
  await loadDesk();
  render();
}

async function removeLogo() {
  const prev = S.docs.profile;
  if (!prev || S.me.effective_role !== "owner") return;
  if (prev.logo_id) {
    const removed = await api(recordUrl(prev.logo_id), { method: "DELETE" });
    if (!removed.ok && removed.status !== 404) {
      const detail = removed.data && removed.data.detail;
      throw new Error(typeof detail === "string" ? detail : "The request failed.");
    }
  }
  const next = { ...prev, logo_id: "" };
  await writeRecord("profile", "profile", next, { fields: ["logo"] });
  await loadDesk();
  told("Saved");
}

async function saveExisting(kind, obj, pin, activity, fields, sections) {
  const sending = recordForWrite(kind, obj);
  if (!storedRev(sending.rev)) {
    const stored = storedDoc(kind, sending.id);
    const serverRow = stored ? null : await lookupRecord(sending.id);
    const plan = planWrite(sending, stored, serverRow);
    if (plan.method === "POST") return saveNew(kind, sending, pin, activity, fields, sections);
    if (plan.rev) sending.rev = plan.rev;
  }
  await stampComputed(kind, sending);
  let enc;
  let secret = null;
  if (kind === "login") {
    const sealed = await sealLogin(sending);
    enc = sealed.enc;
    secret = sealed.secret;
  } else if (kind === "connection") {
    const sealed = await sealConnection(sending, recordKey(kind, sending));
    enc = sealed.enc;
    secret = sealed.secret;
  } else {
    enc = await encryptJson(recordKey(kind, sending), sending);
  }
  const body = { iv: enc.iv, ciphertext: enc.ciphertext, base_rev: storedRev(sending.rev) || Number(sending.rev || 0) };
  if (kind === "helper") {
    body.name = String(sending.name || "");
    body.skills = Array.isArray(sending.skills) ? sending.skills : [];
  }
  if (secret) {
    body.secret_iv = secret.iv;
    body.secret_ciphertext = secret.ciphertext;
  }
  const audience = recordAudience(kind, sending);
  if (audience) body.audience = audience;
  if (pin) body.payment_pin = pin;
  if (activity) body.activity = activity;
  if (fields) body.fields = fields;
  if (sections && sections.length) body.sections = sections;
  if (kind === "vendor") {
    body.pay_site = String(sending.pay_site || "");
    body.payment_fingerprint = sending.payment_fp;
  }
  if (kind === "bill" && (sending.status === "Draft" || sending.draft)) {
    body.draft = true;
    body.file_name = String(sending.file_name || "").slice(0, 120);
  } else if (kind === "bill") body.terms = await billPayTerms(sending);
  if (kind === "profile") body.public_name = String(sending.dba || sending.legal_name || sending.name || "").trim().slice(0, 120);
  try {
    const saved = await commitRecord(recordUrl(sending.id), "PUT", body);
    rememberSaved(kind, sending, saved);
    if (obj && obj !== sending) Object.assign(obj, sending);
    rememberDrawn(kind, sending, saved);
    finishOver(sending.id);
    return saved;
  } catch (error) {
    if (!staleCopy(error.status, error.message)) throw error;
    await showStale(sending, { how: "record", kind, pin, activity, fields, sections });
    error.handled = true;
    throw error;
  }
}

function storedDoc(kind, id) {
  if (!S.docs) return null;
  if (kind === "profile") return S.docs.profile && S.docs.profile.id === id ? S.docs.profile : null;
  if (kind === "office") return S.docs.office && S.docs.office.id === id ? S.docs.office : null;
  if (kind === "reconcile") return S.docs.reconcile && S.docs.reconcile.id === id ? S.docs.reconcile : null;
  if (kind === "customize") return S.docs.customize && S.docs.customize.id === id ? S.docs.customize : null;
  const bucket = DOC_LISTS[kind];
  const list = bucket && S.docs[bucket];
  if (!list) return null;
  return list.find((row) => row && row.id === id) || null;
}

function rememberSaved(kind, obj, saved) {
  obj.rev = saved.rev;
  obj.updated_at = saved.updated_at;
  noteSync(saved.updated_at);
  noteSavedActivity(saved);
  const stored = storedDoc(kind, obj.id);
  if (stored && stored !== obj) {
    stored.rev = saved.rev;
    stored.updated_at = saved.updated_at;
  }
}

async function leaveForWalletSignIn() {
  setToken("");
  await wipeSession();
  S.screen = "landing";
  S.error = "Five wrong login PINs. Sign with your wallet again.";
  S.busy = "";
  render();
}

async function saveLoginWrap(loginPin, kek) {
  const slot = personSlot();
  if (!slot) throw new Error("Sign with your wallet again.");
  const prepared = await prepareLoginPin(loginPin);
  const device = await deviceIdForPerson();
  const issued = await call("/api/devices/secret", {
    method: "POST",
    body: { device_id: device, verifier: prepared.proof, reset: true },
  });
  if (!issued || !issued.secret) throw new Error("Sign with your wallet again.");
  const record = await wrapKekWithPin(loginPin, kek, issued.secret, prepared);
  record.device_id = device;
  await saveDeviceWrap(record, slot);
  await call("/api/devices/pin", { method: "POST", body: { device_id: device, has_pin: true } });
}

async function keepPinFailure(saved) {
  const next = applyPinFailure(saved);
  S.busy = "";
  if (!next) {
    await leaveForWalletSignIn();
    return;
  }
  await saveDeviceWrap(next, personSlot());
  S.error = "That login PIN didn't match.";
  render();
}

async function unlock(el) {
  const pin = String(new FormData(el.form).get("login_pin") || "");
  const saved = await openDeviceWrap();
  if (!saved) {
    S.screen = "vault";
    render();
    return;
  }
  if (saved.scheme !== "pin+device") {
    const slot = personSlot();
    if (slot) await deleteDeviceWrap(slot);
    await deleteDeviceWrap();
    S.screen = "vault";
    S.error = "Sign with your wallet again.";
    render();
    return;
  }
  if (Number(saved.fails || 0) >= 5) {
    await leaveForWalletSignIn();
    return;
  }
  if (!/^\d{4,12}$/.test(pin)) {
    S.error = "Enter your login PIN.";
    render();
    return;
  }
  S.busy = "Unlocking…";
  S.error = "";
  render();
  await wait(20);
  let secret = "";
  let pinBits = null;
  try {
    const prepared = await proofForSavedPin(pin, saved);
    pinBits = prepared.pinBits;
    const issued = await call("/api/devices/secret", {
      method: "POST",
      body: { device_id: String(saved.device_id || deviceId()), proof: prepared.proof },
    });
    secret = issued && issued.secret || "";
    if (issued && issued.token) {
      setToken(issued.token, true);
      S.stay = true;
      if (issued.expires_at) {
        S.sessionExp = Number(issued.expires_at);
        try { localStorage.setItem("ab.exp", String(S.sessionExp)); } catch { /* private mode */ }
        armStayWarning();
      }
    }
  } catch (error) {
    S.busy = "";
    const locked = error && error.status === 403 && /Five wrong/.test(error.message || "");
    if (locked) {
      await leaveForWalletSignIn();
      return;
    }
    if (error && error.status === 403) {
      await keepPinFailure(saved);
      return;
    }
    S.error = (error && error.message) || "Sign with your wallet again.";
    render();
    return;
  }
  if (!secret) {
    S.busy = "";
    S.error = "Sign with your wallet again.";
    render();
    return;
  }
  try {
    S.kek = await unwrapKekWithPin(pin, saved, secret, pinBits);
  } catch {
    await keepPinFailure(saved);
    return;
  }
  if (S.me.vault_scheme === "v1") {
    try {
      await adoptVault(S.kek);
      await saveLoginWrap(pin, S.kek);
    } catch (error) {
      S.busy = "";
      S.kek = null;
      S.screen = "vault";
      S.error = (error && error.message) || "Sign with your wallet to open the vault on this site.";
      render();
      return;
    }
  } else {
    await saveDeviceWrap({ ...saved, fails: 0 }, personSlot());
  }
  try {
    S.privateKey = await unwrapPrivate(S.kek, S.me.wrapped_private);
  } catch {
    S.busy = "";
    S.kek = null;
    S.screen = "vault";
    S.error = "Sign with your wallet to open the vault on this site.";
    render();
    return;
  }
  S.publicB64 = S.me.public_key;
  S.busy = "";
  rememberPage();
  await openDesk();
}

async function openDesk() {
  await refreshMe();
  const desk = await call("/api/desk");
  S.team = (desk.team && desk.team.members) || [];
  S.rekeyDue = (desk.team && desk.team.rekey_due) || "";
  if ((S.me.effective_role || S.me.role) === "owner") {
    try { await ensureOwnerKey(); }
    catch (error) { S.error = (error && error.message) || "The owner key is not open yet."; }
  }
  if (!S.me.wrapped_bdk) {
    S.screen = "wait";
    render();
    return;
  }
  S.bdk = await openMyKey(S.me.wrapped_bdk, S.me.bdk_sealer);
  await healOwnKey("bdk");
  await applyDesk(desk);
  await finishDueRekey();
  const demo = S.config && S.config.mode === "demo";
  if (S.me.effective_role === "owner" && demo && S.docs.profile) {
    const applied = applySetupProfile("demo", S.docs.profile, {});
    if (applied.skipStep1) {
      S.setupDraft = applied.draft;
      await saveSetupProfile();
    }
  }
  if (S.me.setup && S.me.effective_role === "owner" && sessionStorage.getItem("ab.looked") !== "1") {
    const progress = setupMarks(setupFacts(S));
    const deskAlready = !!(S.me.pin_set && S.me.has_bdk);
    const stillInSetup = !!sessionStorage.getItem("ab.setupStep");
    if (progress.needed && !S.me.setup.dismissed && (!deskAlready || stillInSetup)) {
      beginSetup("owner");
      return;
    }
  }
  if (!S.me.setup && S.me.effective_role === "owner" && !profileReady(S.docs.profile)) {
    S.setupKind = "profile";
    S.setupStep = 1;
    if (demo) {
      S.setupDraft = applySetupProfile("demo", S.docs.profile, {}).draft;
    } else {
      S.setupDraft = { ...(S.docs.profile || {}) };
      if (!S.setupDraft.legal_name) S.setupDraft.legal_name = (S.docs.profile && S.docs.profile.name) || "";
    }
    S.screen = "setup";
    render();
    return;
  }
  S.screen = "app";
  await shareWaiting();
  refreshToday();
  const openedFrom = location.hash || "";
  const savedPlace = sessionStorage.getItem("ab.place") || "";
  const opened = morningDestination({
    seen: morningSeen(),
    hash: openedFrom,
    role: (S.me && (S.me.effective_role || S.me.role)) || "",
    hidden: briefingHidden(),
  });
  if (opened.mark) markMorning();
  const after = sessionStorage.getItem("ab.after");
  const place = savedPlace;
  const keepBill = /^#\/bill\/[^/?#]+/.test(location.hash || "");
  if (opened.redirect) {
    if ((location.hash || "") !== opened.hash) location.hash = opened.hash;
  } else if (keepBill) {
    /* a link to one bill opens that bill */
  } else if (after === "settings") {
    sessionStorage.removeItem("ab.after");
    location.hash = "#/settings";
  } else if (place.startsWith("#/") && place.length < 200) {
    sessionStorage.removeItem("ab.place");
    if ((location.hash || "") !== place) location.hash = place;
  } else if (!location.hash) location.hash = "#/dashboard";
  try {
    const stopped = JSON.parse(sessionStorage.getItem("ab.stopped") || "null");
    if (stopped && stopped.text) {
      S.stoppedBill = stopped.bill || "";
      S.stoppedText = stopped.text;
    }
  } catch { /* a bad note does not block the desk */ }
  const hold = sessionStorage.getItem("ab.hold") || "";
  if (hold) S.holdPay = hold;
  await loadHalfBill();
  syncHash();
  bumpIdle();
  resumeAsk();
  resumeSiteWords();
  armIntakeWatch();
  void adoptOpenRuns(!opened.redirect, openedFrom, savedPlace);
  if (S.odk && S.me && S.me.effective_role === "owner") {
    offerNextSeal();
  }
}

function teamShareSig() {
  return (S.team || []).map((person) => [
    person.id || "",
    person.status || "",
    person.public_key ? "1" : "0",
    person.has_bdk ? "1" : "0",
  ].join(":")).sort().join("|");
}

function sharePending() {
  return (S.team || []).filter((person) => {
    if (!person || person.id === (S.me && S.me.member_id)) return false;
    if (person.has_bdk) return false;
    const status = person.status || "";
    if (status === "Removed" || status === "Declined" || status === "Invited, not accepted yet") return false;
    return true;
  });
}

async function shareWaiting(force) {
  if (shareBusy) return;
  if (!S.me || S.me.effective_role !== "owner" || !S.bdk || !S.privateKey) return;
  if (S.screen !== "app") return;
  if (S.pinAsk || S.separateAsk || S.progressOpen) {
    if (sharePending().some((person) => person.public_key) && !S.shareNote) {
      S.shareNote = "Someone is waiting for access.";
      S.shareRetry = true;
      render();
    }
    return;
  }
  const sig = teamShareSig();
  const pending = sharePending();
  if (!force && sig === shareSig) return;
  const ready = pending.filter((person) => person.public_key);
  const waiting = pending.filter((person) => !person.public_key);
  if (!ready.length) {
    shareSig = sig;
    const note = waiting.length ? SHARE_WAITING : "";
    if (S.shareNote !== note || S.shareRetry) {
      S.shareNote = note;
      S.shareRetry = false;
      render();
    }
    return;
  }
  shareBusy = true;
  shareSig = sig;
  S.shareNote = "Someone is waiting for access.";
  S.shareRetry = true;
  try {
    const pin = await askPin("Share access with the new approver.");
    if (!pin) {
      S.shareNote = SHARE_MISSED;
      S.shareRetry = true;
      render();
      return;
    }
    const wraps = [];
    for (const person of ready) {
      const mine = S.publicB64 || S.me.public_key;
      const item = {
        member_id: person.id,
        wrapped_bdk: await wrapBdk(S.privateKey, await importPublic(person.public_key), S.bdk),
        bdk_sealer: mine,
      };
      if (person.role === "owner" && S.odk) {
        item.wrapped_odk = await wrapBdk(S.privateKey, await importPublic(person.public_key), S.odk);
        item.odk_sealer = mine;
      }
      wraps.push(item);
    }
    await call("/api/members/wrap", { method: "POST", body: { payment_pin: pin, wraps } });
    const team = await call("/api/team");
    S.team = team.members || [];
    shareSig = teamShareSig();
    S.sharedNote = true;
    S.shareNote = sharePending().some((person) => !person.public_key) ? SHARE_WAITING : "";
    S.shareRetry = false;
    render();
  } catch {
    S.shareNote = SHARE_MISSED;
    S.shareRetry = true;
    render();
  } finally {
    shareBusy = false;
    // The desk refresh asks for this PIN outside a button guard, so nothing
    // else closes the window after the share finishes.
    if (S.pinAsk && S.pinAsk.pending && !S.error) {
      S.pinAsk = null;
      render();
    }
  }
}

async function loadDesk() {
  const ownerNow = S.me && (S.me.effective_role || S.me.role) === "owner";
  if (!ownerNow) S.paperNav = null;
  releaseTypedForms();
  refreshToday();
  const desk = await call("/api/desk");
  if (desk.team && desk.team.members) {
    S.team = desk.team.members;
    S.rekeyDue = desk.team.rekey_due || "";
  }
  await applyDesk(desk);
  await resumeOpenForm();
  if (!S.me || (S.me.effective_role || S.me.role) === "owner" || S.screen !== "app") return;
  let open = false;
  try {
    const row = await call("/api/drawers");
    open = ((row && row.drawers) || []).length > 0;
  } catch { open = false; }
  const changed = S.paperNav !== open;
  S.paperNav = open;
  if (changed && S.page === "papers") {
    S.papersLoaded = false;
    syncHash();
  }
}

async function resumeOpenForm() {
  if (S.formRun && S.formRun.id) return;
  try {
    const row = await call("/api/forms/open");
    if (row && row.open && row.open.id) {
      S.formRun = row.open;
      if (S.formRun.status === "running") syncFormPoll();
    }
  } catch { /* the forms page can still start a new one */ }
}

async function applyDesk(desk) {
  refreshToday();
  const records = desk.records || { records: [] };
  const activity = desk.activity || { entries: [] };
  const invites = desk.invites || {};
  const autos = desk.autoapprove || {};
  const schedules = desk.schedules || {};
  const anchors = desk.anchors || {};
  const security = desk.security || { alerts: [] };
  S.invites = invites.invites || [];
  S.nextLines = invites.lines || [];
  S.autoRules = autos.rules || [];
  S.reportSchedules = schedules.schedules || [];
  S.anchors = anchors.anchors || [];
  S.practiceStamps = anchors.practice_stamps || [];
  if (desk.team && desk.team.members) {
    S.team = desk.team.members;
    S.rekeyDue = desk.team.rekey_due || "";
  }
  rememberActivity(activity);
  S.security = security.alerts || [];
  S.chainOk = await verifyChain(activity.entries || []);
  S.docs = emptyDocs();
  S.intakeLetters = [];
  const reseal = [];
  let closed = 0;
  for (const row of records.records) {
    try {
      if (row.kind === "login" && !row.ciphertext) {
        S.docs.logins.push({
          id: row.id,
          rev: row.rev,
          updated_at: row.updated_at,
          writer: row.writer || "",
          label: "",
          site: "",
          username: "",
          password: "",
          sealed: true,
        });
        noteSync(row.updated_at);
        continue;
      }
      const obj = await openStored(row);
      keepReadableId(obj, row.id);
      obj.rev = row.rev;
      obj.updated_at = row.updated_at;
      obj.writer = row.writer || "";
      if (row.kind === "bill") applyServerPaid(obj, row.paid);
      if (row.kind === "vendor" && row.w9_on_file) obj.w9_on_file = true;
      noteSync(row.updated_at);
      const bucket = DOC_LISTS[row.kind];
      if (row.kind === "bill" && (obj.status === "Draft" || row.draft)) {
        obj.draft = true;
        obj.added_by = row.added_by || obj.added_by || "";
        obj.file_name = row.file_name || obj.file_name || "";
        if (obj.letter) keepLetter(obj);
        else S.docs.drafts.push(obj);
      } else if (row.kind === "profile") S.docs.profile = obj;
      else if (row.kind === "reconcile") S.docs.reconcile = obj;
      else if (row.kind === "customize") S.docs.customize = obj;
      else if (row.kind === "note") S.docs.notes.push(obj);
      else if (row.kind === "office") S.docs.office = obj;
      else if (bucket) S.docs[bucket].push(obj);
      if (S.odk && row.audience !== "owner" && ownerKept(row.kind, obj)) reseal.push({ kind: row.kind, obj });
    } catch {
      closed += 1;
    }
  }
  if (closed) S.error = `${closed} records could not be opened.`;
  const loadedSeq = cursorFromPoll(records.seq);
  if (loadedSeq != null) S.recordSeq = loadedSeq;
  refreshToday();
  for (const item of reseal) {
    try { await saveExisting(item.kind, item.obj); } catch { /* the owner can still read the older copy */ }
  }
  for (const bill of S.docs.bills || []) reconcileApprovedBill(bill);
  ensureSampleLogin();
  S.demoStale = demoNeedsReset();
  if (desk.demo_caps) S.demoCaps = desk.demo_caps;
  else if (!S.me || !S.me.operator) S.demoCaps = null;
  await refreshAlerts();
  await refreshSavedRepeats();
  await fillPaperCards().catch(() => {});
  await loadHurry(false).catch(() => {});
  await publishReminders();
  await ensureSampleDirectory();
  await ensureSamplePolicies();
  await ensureSampleStamp();
  await applyMessages(desk.messages || { messages: [] });
  await ensureSampleMessages();
  applyRuns(desk.runs || { runs: [] });
  await stampPaidBills();
  applyBudget(desk.budget);
  S.loginPolicies = (desk.login_policies && desk.login_policies.policies) || [];
  S.serverSignInHosts = (desk.login_policies && desk.login_policies.sign_in_hosts) || [];
  if (desk.browser && desk.browser.status) S.browserStatus = desk.browser.status;
  await applyAgents(desk.agents || { bills: [] });
  await ensureOfficeHandle().catch(() => {});
  await decryptOfficeNotes().catch(() => {});
  captureDesk();
  refreshToday();
  rememberDeskBrand();
  rememberRefreshGood();
  void resumeReadingDrafts();
}

function agentDeskBill(row) {
  const day = String(row.created_at || "").slice(0, 10);
  return {
    ...row,
    from_agent: true,
    due_date: day,
    invoice_date: day,
    date_received: day,
    reasons: row.flags || row.reasons || [],
    notes: "",
    category: row.kind === "lcai" ? "LCAI" : "",
    rev: row.rev || 1,
  };
}

async function applyAgents(inbox) {
  const body = inbox || {};
  S.agentBills = (body.bills || []).filter((row) => row.status !== "refused");
  if (S.me && S.me.effective_role === "owner" && Object.prototype.hasOwnProperty.call(body, "partners")) {
    S.agentPartners = body.partners || [];
    S.agentSettings = body.settings || {};
    S.outsideAgents = body.outside_agents || [];
    S.outsidePays = body.outside_pays || [];
  }
  await sealAgentInvoices();
  const ids = new Set((S.docs.bills || []).map((row) => row.id));
  for (const row of S.agentBills) {
    const existing = (S.docs.bills || []).find((item) => item.id === row.id);
    if (!existing) {
      if (!ids.has(row.id)) S.docs.bills.push(agentDeskBill(row));
      continue;
    }
    existing.source_text = row.source_text || "";
    existing.source_shown = row.source_shown || "";
    existing.source_iv = row.source_iv || "";
    existing.source_ct = row.source_ct || "";
    existing.other_text = row.other_text || "";
  }
}

async function loadAgents() {
  try {
    const inbox = await call("/api/agents/inbox");
    const extra = { bills: inbox.bills || [] };
    if (S.me && S.me.effective_role === "owner") {
      try {
        const partners = await call("/api/agents/partners");
        extra.partners = partners.partners || [];
        extra.settings = partners.settings || {};
        extra.outside_agents = partners.outside_agents || [];
        extra.outside_pays = partners.outside_pays || [];
      } catch { /* the inbox still shows */ }
    }
    await applyAgents(extra);
  } catch {
    S.agentBills = [];
  }
}

async function sealAgentInvoices() {
  if (!S.bdk) return;
  for (const row of S.agentBills || []) {
    if (row.source_text) {
      try {
        const enc = await encryptJson(S.bdk, { text: row.source_text });
        const saved = await call(`/api/agents/bills/${encodeURIComponent(row.id)}/source`, { method: "POST", body: enc });
        row.source_shown = row.source_text;
        row.source_text = "";
        row.source_iv = saved.source_iv || enc.iv;
        row.source_ct = saved.source_ct || enc.ciphertext;
      } catch {
        /* the bill still shows the text from this response */
      }
      continue;
    }
    if (row.source_iv && row.source_ct && !row.source_shown) {
      try {
        const opened = await decryptJson(S.bdk, row.source_iv, row.source_ct);
        row.source_shown = String((opened && opened.text) || "");
      } catch {
        row.source_shown = "";
      }
    }
  }
}

async function createAgentKey(el) {
  const form = new FormData(el.form);
  const vendorId = String(form.get("vendor_id") || "");
  const vendor = (S.docs.vendors || []).find((row) => row.id === vendorId) || {};
  const login = (S.docs.logins || []).find((row) => row.vendor_id === vendorId)
    || (S.docs.logins || []).find((row) => row.id === "login-sample")
    || {};
  const made = await call("/api/agents/partners", {
    method: "POST",
    body: {
      name: String(form.get("name") || ""),
      vendor_id: vendorId,
      vendor_name: vendor.legal_name || vendor.dba || vendor.name || "",
      saved_account: String(form.get("saved_account") || ""),
      lcai_address: String(form.get("lcai_address") || "").trim(),
      login_id: login.id || "",
    },
  });
  S.agentKey = made.key || "";
  S.error = "";
  await loadAgents();
  render();
}

async function revokeAgent(el) {
  await call(`/api/agents/partners/${encodeURIComponent(el.dataset.id)}/revoke`, { method: "POST", body: {} });
  S.agentKey = "";
  await loadAgents();
  render();
}

function dollarCents(raw) {
  const text = String(raw ?? "").trim();
  const match = /^(\d+)(?:\.(\d{1,2}))?$/.exec(text);
  if (!match) return text;
  return Number(match[1]) * 100 + Number((match[2] || "").padEnd(2, "0"));
}

async function saveAgentSettings(el) {
  const saved = await call("/api/agents/settings", {
    method: "POST",
    body: {
      truck_check: Boolean(el.form.elements.truck_check.checked),
      outside_on: Boolean(el.form.elements.outside_on.checked),
      daily_cap_cents: dollarCents(el.form.elements.daily_cap.value),
    },
  });
  S.agentSettings = saved;
  S.error = "";
  render();
}

async function readOutsideCard(el) {
  const url = String(new FormData(el.form).get("card_url") || "").trim();
  const card = await call("/api/agents/outside/card", { method: "POST", body: { card_url: url } });
  S.outsideCard = { url, name: card.name || "", skills: card.skills || [] };
  S.error = "";
  render();
}

async function addOutsideAgent(el) {
  const form = new FormData(el.form);
  await call("/api/agents/outside", {
    method: "POST",
    body: {
      card_url: String(form.get("card_url") || "").trim(),
      skill_id: String(form.get("skill_id") || ""),
      call_cap_cents: dollarCents(form.get("call_cap")),
    },
  });
  S.outsideCard = null;
  S.error = "";
  await loadAgents();
  render();
}

async function removeOutsideAgent(el) {
  await call(`/api/agents/outside/${encodeURIComponent(el.dataset.id)}/remove`, { method: "POST", body: {} });
  S.error = "";
  await loadAgents();
  render();
}

function billAskText(bill) {
  const vendor = (S.docs.vendors || []).find((row) => row.id === bill.vendor_id) || {};
  return [bill.invoice_number ? `Invoice ${bill.invoice_number}` : "", vendor.legal_name || bill.agent_name || "", bill.notes || ""].filter(Boolean).join(". ");
}

function askOutside(el) {
  const bill = (S.docs.bills || []).find((row) => row.id === el.dataset.id);
  if (!bill) return;
  const agents = S.outsideAgents || [];
  S.outsideAsk = { billId: bill.id, step: "edit", agentId: agents[0] ? agents[0].id : "", text: billAskText(bill) };
  S.error = "";
  render();
}

function outsideCancel() {
  S.outsideAsk = null;
  S.error = "";
  render();
}

async function outsidePrice(el) {
  const ask = S.outsideAsk;
  if (!ask || ask.billId !== el.dataset.id) return;
  const form = el.form || el.closest("form") || document;
  const area = form.querySelector ? form.querySelector("[name='outside_text']") : null;
  const pick = form.querySelector ? form.querySelector("[name='agent_id']") : null;
  if (area) ask.text = area.value;
  if (pick) ask.agentId = pick.value;
  const pin = await askPin();
  if (!pin) return;
  const quote = await call("/api/agents/outside/quote", {
    method: "POST",
    body: { agent_id: ask.agentId, bill_id: ask.billId, text: ask.text, payment_pin: pin },
  });
  ask.step = "confirm";
  ask.quote = quote;
  S.error = "";
  render();
}

async function outsidePay(el) {
  const ask = S.outsideAsk;
  if (!ask || ask.billId !== el.dataset.id || !ask.quote) return;
  const pin = await askPin();
  if (!pin) return;
  const quote = ask.quote;
  const accept = quote.accept || {};
  const body = {
    quote_id: quote.quote_id,
    payment_pin: pin,
  };
  if (!quote.practice) {
    body.payment = await signBaseUsdc(accept);
    body.network = accept.network;
    body.asset = accept.asset;
    body.payTo = accept.payTo;
    body.amount = String(accept.maxAmountRequired || accept.amount || "");
  }
  const result = await call("/api/agents/outside/settle", {
    method: "POST",
    body,
  });
  ask.step = "done";
  ask.result = result;
  S.error = "";
  await loadAgents();
  render();
}

async function payAgentLcai(el) {
  const pin = await askPin();
  if (!pin) return;
  const blocked = draftPayError(el.dataset.id);
  if (blocked) throw new Error(blocked);
  const bill = (S.docs.bills || []).find((row) => row.id === el.dataset.id);
  if (!bill) throw new Error("That bill is not on this desk.");
  const prepared = await call("/api/agents/lcai/prepare", {
    method: "POST",
    body: { bill_id: bill.id, payment_pin: pin },
  });
  if (prepared.practice) {
    const recorded = await call("/api/agents/lcai/record", {
      method: "POST",
      body: { bill_id: bill.id, payment_pin: pin },
    });
    bill.tx_hash = "";
    bill.status = recorded.status || "Practice";
    bill.payable = false;
    render();
    return;
  }
  const tx = await sendValueTransaction({ to: prepared.to, valueWei: prepared.value_wei, data: prepared.data });
  const recorded = await call("/api/agents/lcai/record", {
    method: "POST",
    body: { bill_id: bill.id, payment_pin: pin, tx_hash: tx },
  });
  bill.tx_hash = recorded.tx_hash || tx;
  bill.status = recorded.status || "Sent, waiting for the chain";
  bill.payable = false;
  if (recorded.status !== "Paid") {
    render();
    return;
  }
  bill.conf_number = String(tx).slice(0, 10);
  bill.paid_date = todayYMD();
  const cents = Number(recorded.amount_cents);
  await finishAgentAnchor(bill, { conf_number: bill.conf_number, paid_date: bill.paid_date, amount_cents: cents, page_host: "lightchain" }, pin);
}

async function refreshAlerts() {
  const computed = [
    ...computeBillAlerts({
      bills: S.docs.bills,
      vendors: S.docs.vendors,
      rules: S.me.rules,
      limitCents: S.me.spending_limit_cents,
      today: S.today,
      activity: S.activity,
    }),
    ...watcherAlerts({
      bills: S.docs.bills,
      vendors: S.docs.vendors,
      today: S.today,
      jumpPercent: S.jumpPercent,
    }),
  ];
  const live = new Set(computed.map((item) => item.id));
  const state = alertStateOf(S.docs.alerts);
  const pruned = pruneAlertState(state, live);
  if (JSON.stringify(state.entries || {}) !== JSON.stringify(pruned.entries)) {
    const next = { ...state, id: "alert-state", entries: pruned.entries };
    try {
      const saved = await writeRecord("alert", "alert-state", next);
      if (saved && saved.rev) next.rev = saved.rev;
    } catch { /* the desk still shows the pruned set */ }
    const rest = (S.docs.alerts || []).filter((row) => row && row.id !== "alert-state");
    S.docs.alerts = [next, ...rest];
  }
  const stored = Object.keys(pruned.entries).map((id) => ({ id, ...(pruned.entries[id] || {}) }));
  const visible = visibleAlerts(computed, stored, S.today);
  const securityVisible = S.security.filter((row) => {
    if (row.status === "dismissed" || row.status === "checked") return false;
    if (row.status === "snoozed" && row.snooze_until && row.snooze_until > S.today) return false;
    return true;
  });
  S.alertRows = [
    ...computed.map((item) => {
      const prev = stored.find((row) => row.id === item.id);
      return { ...item, ...(prev || {}), message: item.message, kind: "bill", status: (prev && prev.status) || "open" };
    }),
    ...S.security.map((row) => ({ ...row, kind: "security" })),
  ];
  const blocked = new Set(blockedBillIds(computed, stored));
  for (const bill of S.docs.bills || []) {
    if (blocksForBill(bill, S.alertRows).length) blocked.add(bill.id);
  }
  S.blocked = [...blocked];
  S.bell = visible.length + securityVisible.length;
  const seen = seenSet();
  const fresh = visible.filter((item) => !seen.has(item.id));
  const rest = fresh.filter((item) => item.severity !== "critical");
  if (rest[0]) pushToast(rest[0]);
  if (fresh.length) rememberSeen(fresh.map((item) => item.id));
}

function pushToast(item) {
  if (!item || item.severity === "critical") return;
  if (S.toasts.some((toast) => toast.id === item.id)) return;
  S.toasts.push({ id: item.id, severity: item.severity, message: item.message });
  setTimeout(() => {
    S.toasts = S.toasts.filter((toast) => toast.id !== item.id);
    const node = document.querySelector(`.toast[data-id="${CSS.escape(String(item.id))}"]`);
    if (node) node.remove();
  }, 8000);
}

function jumpTo(id) {
  const node = document.getElementById(id || "");
  if (!node) {
    told("That section is not on this page.");
    return;
  }
  document.querySelectorAll(".jump-mark").forEach((item) => item.classList.remove("jump-mark"));
  node.classList.add("jump-mark");
  if (!node.hasAttribute("tabindex")) node.tabIndex = -1;
  node.scrollIntoView({ block: "start" });
  if (typeof node.focus === "function") node.focus({ preventScroll: true });
}

function pickFormVendor(el) {
  const form = (el && el.form) || (el && el.closest && el.closest("form"));
  const data = form ? new FormData(form) : null;
  S.formDraft = {
    url: data ? String(data.get("url") || "") : "",
    purpose: data ? String(data.get("purpose") || "") : "",
    vendor: String((el && el.value) || ""),
  };
  render();
}

function told(message, field) {
  S.fieldNote = field ? { field, message } : null;
  pushToast({ id: "told-" + Date.now(), severity: "info", message });
  speakStatus(message);
  render();
}

let spokenTicket = 0;

function speakStatus(text) {
  const body = document.body;
  if (!body) return;
  let node = document.getElementById("live-status");
  if (!node) {
    node = document.createElement("div");
    node.id = "live-status";
    node.className = "live-status";
    node.setAttribute("role", "status");
    node.setAttribute("aria-live", "polite");
    node.setAttribute("aria-atomic", "true");
    body.appendChild(node);
  }
  const ticket = ++spokenTicket;
  const next = String(text || "");
  node.textContent = "";
  window.setTimeout(() => {
    if (ticket !== spokenTicket) return;
    node.textContent = next;
  }, 50);
}

function goHash(hash) {
  if (followHash(location.hash || "", hash, S.screen)) syncHash();
  else location.hash = hash;
}

function toastClose(el) {
  S.toasts = S.toasts.filter((toast) => toast.id !== el.dataset.id);
  render();
}

function syncHash() {
  if (S.tour != null) return;
  const raw = (location.hash || "#/dashboard").replace(/^#\/?/, "");
  const [page, id] = raw.split("/");
  const nextPage = KNOWN.has(page) ? page : "missing";
  const nextId = decodeURIComponent(id || "");
  const openingBill = nextPage === "bill" && nextId && (nextPage !== S.page || nextId !== S.pageId);
  if (openingBill && nextId === "new") S.billRunsFor = nextId;
  else if (openingBill && S.billRunsFor !== nextId) S.billRunsFor = "";
  if (nextPage !== S.page || nextId !== S.pageId) {
    const live = document.querySelector("[data-customize-form]");
    if (live) captureCustomize(live);
    S.error = "";
    S.errorLink = "";
    S.capNote = "";
    S.capWhere = "";
    S.capField = null;
    S.policyPaste = null;
    clearStaleHold();
    if (S.billFileFor && !(nextPage === "bill" && nextId === S.billFileFor)) dropBillFile();
  }
  S.page = nextPage;
  S.pageId = nextId;
  if (nextPage === "calendar" && nextId) {
    const found = (S.docs.events || []).find((row) => row.id === nextId);
    if (found && (!S.calDraft || S.calDraft.id !== found.id)) {
      S.calDraft = { ...found };
      S.calOverlap = "";
    }
  }
  if (S.page !== "bill") S.editing = false;
  if (S.page !== "bill") S.markId = "";
  if (S.page === "settings") {
    const owner = S.me && S.me.effective_role === "owner";
    let remembered = "";
    try { remembered = sessionStorage.getItem("ab.settingsTab") || ""; } catch { remembered = ""; }
    const tab = pickSettingsTab(S.pageId, !!owner, remembered);
    if (tab !== S.pageId) {
      S.pageId = tab;
      const next = `#/settings/${tab}`;
      if ((location.hash || "") !== next) location.hash = next;
    }
    try { sessionStorage.setItem("ab.settingsTab", tab); } catch { /* private mode */ }
    if (owner && !S.modelsLoaded) loadModels();
    if (owner && (tab === "bills" || tab === "approvals") && !S.customizeDraft) {
      S.customizeDraft = JSON.parse(JSON.stringify(S.docs.customize || blankCustomize()));
    }
    if (owner && tab === "bills" && !(S.templates && S.templates.length)) {
      loadTemplates().then(() => { if (S.page === "settings") render(); }).catch(() => {});
    }
    if (owner && tab === "betty") {
      loadBrowsers().then(() => { if (S.page === "settings" && S.pageId === "betty") render(); }).catch(() => {});
    }
    if (owner) {
      call("/api/papers/usage").then((row) => {
        if (S.page !== "settings") return;
        const line = usageSentence(row.used, row.cap);
        const warn = !!row.warn;
        if (S.paperUsage === line && S.paperWarn === warn) return;
        S.paperUsage = line;
        S.paperWarn = warn;
        render();
      }).catch(() => {});
    }
  }
  if (S.page === "team") {
    showDrawers(false).then((rows) => {
      S.drawers = rows || [];
      if (S.page === "team") render();
    }).catch(() => {});
  }
  if (S.page === "papers") {
    if (!S.papersLoaded) {
      S.papersLoaded = true;
      reloadPapers().catch(() => {});
    }
  } else {
    S.papersLoaded = false;
    stopPaperReads();
  }
  if (S.page === "hurry") {
    if (!S.hurryLoaded) {
      S.hurryLoaded = true;
      loadHurry(true).then(() => { if (S.page === "hurry") render(); }).catch(() => { S.hurryLoaded = false; });
    }
  } else if (S.hurryLoaded) {
    S.hurryLoaded = false;
    hideShownCode();
  }
  if (S.me && (S.me.effective_role || S.me.role) !== "owner" && S.paperNav == null && S.screen === "app") {
    S.paperNav = false;
    call("/api/drawers").then((row) => {
      const open = ((row && row.drawers) || []).length > 0;
      if (S.paperNav === open) return;
      S.paperNav = open;
      if (S.page === "papers") {
        S.papersLoaded = false;
        syncHash();
      } else render();
    }).catch(() => {});
  }
  if (S.page === "customize" && S.lastPage !== "customize") {
    S.customizeDraft = JSON.parse(JSON.stringify(S.docs.customize || blankCustomize()));
  }
  if (S.page === "briefing" && S.me) paintBriefing([], false);
  if (!(S.page === "helpers" && S.pageId === "meeting") && S.meetingTimer) {
    clearTimeout(S.meetingTimer);
    S.meetingTimer = 0;
  }
  if (S.page === "helpers") {
    ensureMeetingPlaces();
    loadXNote();
  }
  if (S.page === "helpers" && S.pageId === "meeting" && !S.meetingPlanning) {
    savedMeetingDraft();
    const open = S.meeting && S.meeting.phase;
    if (!open) {
      S.meetingPlanning = true;
      planMeeting().finally(() => { S.meetingPlanning = false; });
    }
  }
  prepareSheet();
  render();
  syncPayPoll();
  if (S.page === "verify") runVerify().catch((error) => { S.verifyResult = { ok: false, text: error.message || "It was changed." }; render(); });
  if (S.page === "reports" && !S.runsLoaded) loadRuns();
  if (S.page === "bill" && S.pageId && S.billRunsFor !== S.pageId) {
    const wanted = S.pageId;
    loadRuns().then((ok) => {
      if (!ok || S.page !== "bill" || S.pageId !== wanted) return;
      S.billRunsFor = wanted;
      if (formIsDirty() || S.editing || S.pinAsk || S.pageId === "new") return;
      render();
      syncPayPoll();
    }).catch(() => {});
  }
  if (S.page === "briefing") prepareBriefing().catch((error) => {
    const message = (error && error.message) || "The briefing could not be opened.";
    if (!holdCap(message, "summary", error && error.cap)) S.error = message;
    render();
  });
  else S.briefingAsked = false;
  if (S.page === "calendar" && S.lastPage !== "calendar") startCalendarLinks();
  if (S.page !== "calendar") stopCalendarLinks();
  if (S.page === "customize" && !(S.templates && S.templates.length)) {
    loadTemplates().then(() => { if (S.page === "customize") render(); }).catch(() => {});
  }
  if (S.page === "stock") refreshOffice(false).catch((error) => { S.officeMessage = error.message || "Betty can't read that folder."; render(); });
  if (S.page === "settings" && S.pageId === "office") {
    ensureOfficeHandle()
      .then(() => loadOfficeFiles())
      .then(() => { if (S.page === "settings" && S.pageId === "office") render(); })
      .catch(() => {});
  }
  if (S.page === "log") decryptOfficeNotes().then(() => { if (S.page === "log") render(); }).catch(() => {});
  if (S.page === "next" && S.lastPage !== "next" && S.me && S.me.effective_role === "owner") {
    loadNext().catch((error) => {
      S.error = (error && error.message) || "Who takes over could not be opened.";
      render();
    });
  }
  if (S.page === "handover" && S.lastPage !== "handover" && S.me && S.me.effective_role === "owner") {
    loadHandover().catch((error) => {
      S.error = (error && error.message) || "Hand over this company could not be opened.";
      render();
    });
  }
  S.lastPage = S.page;
}

async function loadModels() {
  S.modelsLoaded = true;
  const res = await api("/api/lightchain/models");
  S.modelMessage = (res.data && res.data.message) || "";
  S.liveModels = (res.data && res.data.models) || [];
  S.modelChecks = (res.data && res.data.checks) || {};
  render();
}

function applyBudget(row) {
  if (!row) return;
  const message = row.message || "";
  S.budgetWarning = message;
  if (row.near && message && sessionStorage.getItem("ab.budgetAlert") !== message) {
    sessionStorage.setItem("ab.budgetAlert", message);
    pushToast({ id: "ai-budget", severity: "warning", message });
  }
}

async function loadBudget() {
  try {
    applyBudget(await call("/api/ai/budget"));
  } catch { /* the next refresh tries again */ }
}

function prepareSheet() {
  prepareReport();
  const customize = S.docs.customize;
  S.billColumns = billColumns(customize);
  S.vendorColumns = vendorColumns(customize);
  const filters = {
    vendors: S.sheet.filters.vendors || [],
    status: S.sheet.filters.status || "",
    dueFrom: S.sheet.filters.dueFrom || "",
    dueTo: S.sheet.filters.dueTo || "",
    paidFrom: S.sheet.filters.paidFrom || "",
    paidTo: S.sheet.filters.paidTo || "",
    q: S.sheet.filters.q || "",
    view: S.sheet.view === "byvendor" ? "" : S.sheet.view,
  };
  const rows = filterBills(billRows(S.docs.bills, S.docs.vendors, S.today, S.activity, customize), filters, S.today);
  const billSort = (S.sheet.sort || []).filter((item) => S.billColumns.some((col) => col[0] === item.key));
  const vendorSort = (S.sheet.sort || []).filter((item) => S.vendorColumns.some((col) => col[0] === item.key));
  S.sheetRows = sortRows(rows, billSort.length ? billSort : [{ key: "due", dir: "asc" }]);
  let vendors = vendorRows(S.docs.vendors, S.docs.bills, S.activity, customize);
  if (filters.q) {
    const q = filters.q.toLowerCase();
    vendors = vendors.filter((row) => `${row.name} ${row.notes} ${row.email} ${Object.keys(row).filter((key) => key.startsWith("c_")).map((key) => row[key]).join(" ")}`.toLowerCase().includes(q));
  }
  S.sheetVendorRows = sortRows(vendors, vendorSort.length ? vendorSort : [{ key: "name", dir: "asc" }]);
  S.sheetTotals = totals(S.sheetRows);
}

function clearMorningStamp() {
  const business = (S.me && S.me.business_id) || "";
  const person = (S.me && (S.me.member_id || S.me.id)) || "";
  const prefix = `${business}|${person}|`;
  if (prefix.length < 3) return;
  try {
    const stamp = localStorage.getItem("ab.morning") || "";
    if (stamp.startsWith(prefix)) localStorage.removeItem("ab.morning");
  } catch { /* private mode */ }
}

function clearRememberedBrand(rows) {
  const someone = (rows || []).some((row) => row && row.scheme === "pin+device");
  if (someone) {
    clearMorningStamp();
    return;
  }
  try {
    localStorage.removeItem("ab.deskName");
    localStorage.removeItem("ab.deskLogo");
    localStorage.removeItem("ab.morning");
  } catch { /* private mode */ }
}

export async function logOff() {
  clearHalfBill();
  haltDeskTimers();
  await api("/api/auth/logout", { method: "POST", body: {} });
  setToken("");
  await wipeSession();
  S.screen = "landing";
  S.error = "";
  S.busy = "";
  render();
}

async function removeComputer() {
  if (!S.removeArmed) {
    S.removeArmed = true;
    render();
    return;
  }
  const slot = personSlot();
  const mine = slot ? await loadDeviceWrap(slot) : null;
  const device = (mine && mine.device_id) || deviceId();
  S.busy = "Removing this computer…";
  S.error = "";
  render();
  try {
    await call("/api/devices/remove", { method: "POST", body: { device_id: device } });
  } catch (error) {
    S.busy = "";
    S.removeArmed = false;
    S.error = (error && error.message) || "This computer is still on the account.";
    render();
    return;
  }
  haltDeskTimers();
  try { await api("/api/auth/logout", { method: "POST", body: {} }); } catch { /* the session still ends here */ }
  if (slot) {
    try { await deleteDeviceWrap(slot); } catch { /* already gone */ }
  }
  let rows = [];
  try { rows = await listDeviceWraps(); } catch { rows = []; }
  clearRememberedBrand(rows);
  setToken("");
  await wipeSession();
  S.screen = "landing";
  S.error = "";
  S.busy = "";
  render();
}

function submitPin(el) {
  const ask = S.pinAsk;
  if (!ask || ask.pending) return;
  const pin = String(new FormData(el.form).get("pin") || "");
  bumpIdle();
  if (!/^\d{4,12}$/.test(pin)) {
    S.error = "Use a payment PIN of 4 to 12 digits.";
    render();
    return;
  }
  S.error = "";
  ask.pending = true;
  render();
  if (ask.resolve) ask.resolve(pin);
}

function cancelPin() {
  const ask = S.pinAsk;
  const resolve = ask && ask.resolve;
  const pending = ask && ask.pending;
  S.pinAsk = null;
  S.error = "";
  bumpIdle();
  if (resolve && !pending) resolve("");
  render();
}

async function copyWallet(el) {
  await navigator.clipboard.writeText(el.dataset.wallet || "");
}

async function previewRole(el) {
  await call("/api/demo/preview", { method: "POST", body: { role: el.dataset.role } });
  await refreshMe();
  render();
}

function keptTeam(team) {
  S.team = team.members || [];
  S.rekeyDue = team.rekey_due || "";
}

async function saveSwitches(el) {
  const pin = await askPin();
  if (!pin) return;
  const packed = switchPayload(el.form);
  if (!packed || packed.error) {
    S.error = (packed && packed.error) || "Type a limit in dollars, or leave it empty.";
    render();
    return;
  }
  const drawers = packed.drawers || [];
  const plan = drawerChanges(el.dataset.id, drawers, S.drawers || [], S.me || {});
  if (!plan || plan.error) {
    S.error = (plan && plan.error) || "Only an Owner can change this drawer.";
    render();
    return;
  }
  const touching = (plan.give || []).concat(plan.take || []);
  const ownerNow = S.me && (S.me.effective_role || S.me.role) === "owner" && !S.me.preview_as;
  if (touching.length && ownerNow && !S.odk) {
    S.error = "Open the company before changing a drawer.";
    render();
    return;
  }
  for (const id of touching) {
    if (!S.drawerKeys || !S.drawerKeys[id] || !S.privateKey) {
      S.error = "Open that drawer once before sharing it.";
      render();
      return;
    }
  }
  await call(`/api/members/${el.dataset.id}/switches`, {
    method: "POST",
    body: { payment_pin: pin, ...packed.body },
  });
  for (const id of plan.give || []) {
    if (ownerNow) await shareOneDrawer(id, el.dataset.id, pin);
    else await shareDrawerKey(id, el.dataset.id, pin);
  }
  for (const id of plan.take || []) {
    await takeOneDrawer(id, el.dataset.id, pin);
  }
  if (S.switchPick) delete S.switchPick[el.dataset.id];
  keptTeam(await call("/api/team"));
  await refreshMe();
  render();
}

async function yesSwitches(el) {
  const pin = await askPin();
  if (!pin) return;
  await call(`/api/members/${el.dataset.id}/switches/yes`, { method: "POST", body: { payment_pin: pin } });
  keptTeam(await call("/api/team"));
  render();
}

async function undoSwitches(el) {
  const pin = await askPin();
  if (!pin) return;
  await call(`/api/members/${el.dataset.id}/switches/undo`, { method: "POST", body: { payment_pin: pin } });
  keptTeam(await call("/api/team"));
  await refreshMe();
  render();
}

async function seeAs(el) {
  const id = el.dataset.id || "";
  await call("/api/members/see", { method: "POST", body: { member_id: id } });
  await refreshMe();
  render();
}

async function lockoutMember(el) {
  const pin = await askPin();
  if (!pin) return;
  await call(`/api/members/${el.dataset.id}/lockout`, { method: "POST", body: { payment_pin: pin } });
  keptTeam(await call("/api/team"));
  render();
}

async function confirmDraft(el) {
  const id = el.dataset.id;
  const bill = (S.docs.drafts || []).find((row) => row.id === id) || S.docs.bills.find((row) => row.id === id);
  if (!bill) return;
  const form = el.form;
  if (form) {
    const data = new FormData(form);
    bill.vendor_id = String(data.get("vendor_id") || "").trim();
    bill.invoice_number = String(data.get("invoice_number") || "").trim();
    bill.invoice_date = String(data.get("invoice_date") || "").slice(0, 10);
    bill.due_date = String(data.get("due_date") || "").slice(0, 10);
    const rawAmount = String(data.get("amount") || "").trim();
    if (!rawAmount) bill.amount_cents = 0;
    else {
      const amount = parseCents(rawAmount);
      if (amount !== null) bill.amount_cents = amount;
    }
  }
  if (!String(bill.vendor_id || "").trim() || !String(bill.invoice_number || "").trim() || !String(bill.due_date || "").trim() || !(Number(bill.amount_cents) > 0)) {
    S.error = "Fill in every field.";
    render();
    return;
  }
  bill.status = "Unpaid";
  bill.draft = true;
  await saveExisting("bill", bill);
  const pin = await askPin();
  if (!pin) return;
  const vendor = (S.docs.vendors || []).find((row) => row.id === bill.vendor_id) || {};
  const terms = await billPayTerms(bill);
  await call(`/api/bills/${id}/confirm`, {
    method: "POST",
    body: {
      payment_pin: pin,
      amount_cents: terms.amount_cents,
      terms_digest: terms.terms_digest,
      vendor_id: terms.vendor_id,
      due_date: terms.due_date,
      invoice_number: bill.invoice_number || "",
      payee: vendor.legal_name || "",
      vendor_site: vendor.pay_site || "",
    },
  });
  bill.draft = false;
  S.docs.drafts = (S.docs.drafts || []).filter((row) => row.id !== id);
  placeDoc("bill", bill);
  await tryAutoApprove(bill);
  render();
}

async function throwDraft(el) {
  const id = el.dataset.id;
  await call(`/api/bills/${id}/throw`, { method: "POST", body: {} });
  S.docs.drafts = (S.docs.drafts || []).filter((row) => row.id !== id);
  S.docs.bills = (S.docs.bills || []).filter((row) => row.id !== id);
  location.hash = "#/bills";
  render();
}

async function invite(el) {
  const wallet = String(new FormData(el.form).get("wallet") || "").trim();
  const pin = await askPin();
  if (!pin) return;
  await call("/api/members/invite", { method: "POST", body: { wallet, payment_pin: pin } });
  const team = await call("/api/team");
  S.team = team.members;
  S.rekeyDue = team.rekey_due || "";
  rememberActivity(await call("/api/activity"));
  S.security = (await call("/api/alerts/security")).alerts;
  render();
}

async function roleMember(el) {
  const pin = await askPin();
  if (!pin) return;
  const person = (S.team || []).find((row) => row.id === el.dataset.id);
  if (el.dataset.role === "approver" && person && person.role === "owner") {
    await turnKeys(el.dataset.id, pin, "demote");
    return;
  }
  await call(`/api/members/${el.dataset.id}/role`, { method: "POST", body: { role: el.dataset.role, payment_pin: pin } });
  S.team = (await call("/api/team")).members;
  if (el.dataset.role === "owner" && S.odk) {
    const person = S.team.find((row) => row.id === el.dataset.id);
    if (person && person.public_key && !person.has_odk) {
      await call("/api/members/wrap", {
        method: "POST",
        body: {
          payment_pin: pin,
          wraps: [{
            member_id: person.id,
            wrapped_odk: await wrapBdk(S.privateKey, await importPublic(person.public_key), S.odk),
            odk_sealer: S.publicB64 || S.me.public_key,
          }],
        },
      });
    }
  }
  render();
}

async function signoutMember(el) {
  const pin = await askPin();
  if (!pin) return;
  await call(`/api/members/${el.dataset.id}/signout`, { method: "POST", body: { payment_pin: pin } });
  render();
}

async function packRemoval(nextKey, pin, ownerKey) {
  const records = await call("/api/records");
  const packed = [];
  const total = records.records.length || 1;
  for (let i = 0; i < records.records.length; i += 1) {
    const row = records.records[i];
    if (row.kind === "login") {
      const opened = await call(`/api/logins/${encodeURIComponent(row.id)}/show`, {
        method: "POST",
        body: { payment_pin: pin },
      });
      let listed = {};
      let password = "";
      if (opened.part === "secret") {
        if (row.ciphertext) listed = await openStored(row);
        const secret = await decryptJson(S.bdk, opened.iv, opened.ciphertext);
        password = String((secret && secret.password) || "");
      } else if (opened.ciphertext) {
        listed = await decryptJson(S.bdk, opened.iv, opened.ciphertext);
        password = String(listed.password || "");
      }
      delete listed.password;
      delete listed.sealed;
      const enc = await encryptJson(nextKey, listed);
      const secretEnc = await encryptJson(nextKey, { password });
      packed.push({
        id: row.id,
        iv: enc.iv,
        ciphertext: enc.ciphertext,
        secret_iv: secretEnc.iv,
        secret_ciphertext: secretEnc.ciphertext,
        base_rev: Number(row.rev || 0),
      });
      S.progress = Math.round(((i + 1) / total) * 80);
      const bar = document.getElementById("rekey-bar");
      if (bar) bar.style.width = `${S.progress}%`;
      continue;
    }
    const plain = await openStored(row);
    const kept = row.audience === "owner" || ownerKept(row.kind, plain);
    const noteKey = ownerKey || S.odk;
    const enc = await encryptJson(kept && noteKey ? noteKey : nextKey, plain);
    packed.push({ id: row.id, iv: enc.iv, ciphertext: enc.ciphertext, base_rev: Number(row.rev || 0) });
    S.progress = Math.round(((i + 1) / total) * 80);
    const bar = document.getElementById("rekey-bar");
    if (bar) bar.style.width = `${S.progress}%`;
  }
  const listed = await call("/api/messages");
  const messages = [];
  for (const row of listed.messages || []) {
    let iv = row.iv || "";
    let ciphertext = row.ciphertext || "";
    let copyIv = row.copy_iv || "";
    let copyCipher = row.copy_cipher || "";
    if (row.channel === "team" && ciphertext && !row.deleted) {
      try {
        const text = await openTeam(S.bdk, row);
        const enc = await sealTeam(nextKey, text);
        iv = enc.iv;
        ciphertext = enc.ciphertext;
        copyIv = "";
        copyCipher = "";
      } catch { /* keep a row this key cannot open */ }
    }
    messages.push({
      id: row.id, iv, ciphertext, copy_iv: copyIv, copy_cipher: copyCipher,
      base_rev: Number(row.rev || 0),
    });
  }
  const log = await call("/api/activity");
  const activity = [];
  for (const row of log.entries || []) {
    let detailsIv = row.details_iv || "";
    let detailsCt = row.details_ct || "";
    if (detailsIv && detailsCt) {
      try {
        const plain = await decryptJson(S.bdk, detailsIv, detailsCt);
        const enc = await encryptJson(nextKey, plain);
        detailsIv = enc.iv;
        detailsCt = enc.ciphertext;
      } catch { /* keep a row this key cannot open */ }
    }
    activity.push({ id: row.id, details_iv: detailsIv, details_ct: detailsCt });
  }
  return { records: packed, messages, activity };
}

async function pretendDays() {
  await call("/api/next/pretend", { method: "POST", body: {} });
  await loadNext();
}

async function loadHandover() {
  const data = await call("/api/handover");
  S.handover = data || null;
  if (S.page === "handover") render();
}

async function startHandover(el) {
  const pin = await askPin();
  if (!pin) return;
  const form = new FormData(el.form);
  await call("/api/handover", {
    method: "POST",
    body: { payment_pin: pin, wallet: String(form.get("wallet") || "").trim() },
  });
  await loadHandover();
}

async function tickHandover(el) {
  const item = String((el && el.dataset && el.dataset.item) || "");
  await call("/api/handover/tick", { method: "POST", body: { item } });
  await loadHandover();
}

async function proveHandover() {
  const listed = await call("/api/records");
  const rows = (listed && listed.records) || [];
  const bill = rows.find((row) => row && (row.kind === "bill" || row.kind === "vendor" || row.kind === "file" || row.kind === "contact" || row.kind === "profile" || row.kind === "receipt"));
  const login = rows.find((row) => row && row.kind === "login");
  const note = rows.find((row) => row && row.kind === "note" && (!login || row.id !== login.id) && (!bill || row.id !== bill.id));
  if (!bill || !login || !note) {
    S.error = "Add a bill, a saved login, and an owner-only note first.";
    render();
    return;
  }
  try {
    await openStored(bill);
    await openStored(login);
    await openStored(note);
  } catch {
    S.error = "This browser could not open those records.";
    render();
    return;
  }
  const sealer = S.publicB64 || (S.me && S.me.public_key) || "";
  await call("/api/handover/proof", {
    method: "POST",
    body: { record_id: bill.id, login_id: login.id, note_id: note.id, sealer },
  });
  await loadHandover();
}

async function finishHandover() {
  const pin = await askPin();
  if (!pin) return;
  const id = String((S.handover && S.handover.seller_id) || "");
  await turnKeys(id, pin, "remove");
  await loadHandover();
}

async function removeMember(el) {
  const pin = await askPin();
  if (!pin) return;
  await turnKeys(el.dataset.id, pin, "remove");
}

async function finishDueRekey() {
  const ids = String(S.rekeyDue || "").split(",").map((item) => item.trim()).filter(Boolean);
  if (!ids.length) return;
  if (!S.me || (S.me.effective_role || S.me.role) !== "owner" || S.me.preview_as) return;
  if (!S.privateKey || !S.bdk) return;
  const pin = await askPin("A person was removed. Make the new company key.");
  if (!pin) return;
  try {
    for (const id of ids) {
      await turnKeys(id, pin, "remove");
    }
  } catch (error) {
    S.error = (error && error.message) || "The new company key is not done yet.";
  }
}

async function turnKeys(leavingId, pin, mode) {
  const nextKey = await makeBdk();
  const mine = S.publicB64 || (S.me && S.me.public_key) || "";
  S.progressOpen = true;
  S.progress = 0;
  render();
  let nextOdk = null;
  for (let attempt = 0; attempt < 2; attempt += 1) {
    const team = await call("/api/team");
    S.team = team.members || [];
    const leaving = S.team.find((person) => person.id === leavingId);
    const leavingOwner = leaving && leaving.role === "owner";
    if (leavingOwner && !nextOdk) nextOdk = await makeBdk();
    const wraps = [];
    for (const person of S.team) {
      if (!person.public_key || person.status === "Removed" || person.status === "Declined") continue;
      if (mode === "remove" && person.id === leavingId) continue;
      const item = {
        member_id: person.id,
        wrapped_bdk: await wrapBdk(S.privateKey, await importPublic(person.public_key), nextKey),
        bdk_sealer: mine,
      };
      if (nextOdk && person.role === "owner" && person.id !== leavingId) {
        item.wrapped_odk = await wrapBdk(S.privateKey, await importPublic(person.public_key), nextOdk);
        item.odk_sealer = mine;
      }
      wraps.push(item);
    }
    const line = await call("/api/next");
    const finished = (line.people || []).filter((person) => person.status === "finished" && person.public_key);
    const ownerKey = nextOdk || S.odk;
    if (finished.length && !ownerKey) {
      S.progressOpen = false;
      throw new Error("The owner key is not open.");
    }
    const nextWraps = [];
    for (const person of finished) {
      const pub = await importPublic(person.public_key);
      nextWraps.push({
        next_id: person.id,
        wrapped_bdk: await wrapBdk(S.privateKey, pub, nextKey),
        wrapped_odk: await wrapBdk(S.privateKey, pub, ownerKey),
        bdk_sealer: mine,
        odk_sealer: mine,
      });
    }
    const packed = await packRemoval(nextKey, pin, nextOdk || S.odk);
    const body = {
      payment_pin: pin,
      records: packed.records,
      messages: packed.messages,
      activity: packed.activity,
      wraps,
      next_wraps: nextWraps,
    };
    if (mode === "demote") body.demote_member_id = leavingId;
    else body.remove_member_id = leavingId;
    try {
      await call("/api/rekey", { method: "POST", body });
      break;
    } catch (error) {
      if (error.status !== 409 || attempt === 1) throw error;
    }
  }
  S.bdk = nextKey;
  if (nextOdk) S.odk = nextOdk;
  S.progress = 100;
  S.progressOpen = false;
  await loadDesk();
  render();
}

function rememberNext(data) {
  S.nextPeople = (data && data.people) || [];
  S.nextDays = data && data.check_days ? data.check_days : S.nextDays;
  S.quietDays = data && Number(data.quiet_days) > 0 ? Number(data.quiet_days) : S.quietDays;
  S.warnDays = data && Number(data.warn_days) > 0 ? Number(data.warn_days) : S.warnDays;
  S.nextQuiet = (data && data.quiet) || [];
  S.nextNotices = (data && data.notices) || [];
}

async function loadNext() {
  const data = await call("/api/next");
  rememberNext(data);
  if (S.page === "next") render();
}

async function addNext(el) {
  const pin = await askPin();
  if (!pin) return;
  const form = new FormData(el.form);
  await call("/api/next", {
    method: "POST",
    body: {
      payment_pin: pin,
      wallet: String(form.get("wallet") || "").trim(),
      label: String(form.get("label") || "").trim(),
    },
  });
  await loadNext();
}

async function removeNext(el) {
  const pin = await askPin();
  if (!pin) return;
  const id = String((el && el.dataset && el.dataset.id) || "");
  await call(`/api/next/${encodeURIComponent(id)}/remove`, { method: "POST", body: { payment_pin: pin } });
  await loadNext();
}

async function moveNext(el) {
  const pin = await askPin();
  if (!pin) return;
  const id = String((el && el.dataset && el.dataset.id) || "");
  const ids = (S.nextPeople || []).map((person) => person.id);
  const index = ids.indexOf(id);
  const swap = (el && el.dataset && el.dataset.action) === "next-up" ? index - 1 : index + 1;
  if (index < 0 || swap < 0 || swap >= ids.length) return;
  const order = ids.slice();
  const hold = order[index];
  order[index] = order[swap];
  order[swap] = hold;
  await call("/api/next/order", { method: "POST", body: { payment_pin: pin, ids: order } });
  await loadNext();
}

async function finishNext() {
  const line = await call("/api/next");
  rememberNext(line);
  const waiting = (line.people || []).filter((person) => person.status === "accepted" && person.public_key);
  if (!waiting.length) {
    if (S.page === "next") render();
    return;
  }
  if (!S.bdk || !S.privateKey || !S.odk) {
    S.error = "The owner key is not open.";
    render();
    return;
  }
  const pin = await askPin("Give the next person their sealed copy.");
  if (!pin) return;
  const mine = S.publicB64 || (S.me && S.me.public_key) || "";
  const copies = [];
  for (const person of waiting) {
    const pub = await importPublic(person.public_key);
    copies.push({
      id: person.id,
      wrapped_bdk: await wrapBdk(S.privateKey, pub, S.bdk),
      wrapped_odk: await wrapBdk(S.privateKey, pub, S.odk),
      bdk_sealer: mine,
      odk_sealer: mine,
    });
  }
  await call("/api/next/copies", { method: "POST", body: { payment_pin: pin, copies } });
  await loadNext();
}

async function offerNextSeal() {
  if (S.nextOffered || S.pinAsk) return;
  S.nextOffered = true;
  // Asked at sign-in, not by a button. The guard still closes the PIN window and shows what went wrong.
  await guard(finishNext)();
}

async function answerNext(el) {
  const choice = String((el && el.dataset && el.dataset.choice) || "");
  const purpose = { accept: "next-accept", decline: "next-decline", stepdown: "next-down" }[choice];
  if (!purpose) return;
  const rowId = String((el && el.dataset && el.dataset.id) || (S.me && S.me.next_id) || "");
  const businessId = String((el && el.dataset && el.dataset.business) || (S.me && S.me.business_id) || "");
  const wallet = S.pendingWallet || (S.me && S.me.wallet) || "";
  if (!wallet || !rowId || !businessId) {
    S.error = "Sign in again.";
    render();
    return;
  }
  const line = (S.nextLines || []).find((item) => item.id === rowId) || {};
  let publicKey = "";
  let wrappedPrivate = "";
  if (choice === "accept" && line.salt && !line.has_key) {
    const vault = vaultMessage(line.domain, wallet, line.salt);
    const first = await personalSign(vault, wallet);
    const second = await personalSign(vault, wallet);
    if (first.toLowerCase() !== second.toLowerCase()) {
      throw new Error("This wallet gives a different signature each time, so it can't lock your vault. Use MetaMask or a hardware wallet.");
    }
    const kek = await deriveKek(first);
    const pair = await generateMemberKeys();
    publicKey = await exportPublic(pair.publicKey);
    wrappedPrivate = await wrapPrivate(kek, pair.privateKey);
  }
  const nonce = await call("/api/next/nonce", {
    method: "POST",
    body: { wallet, purpose, business_id: businessId, next_id: rowId },
  });
  S.signMessage = nonce.message;
  render();
  let signature;
  try {
    signature = await personalSign(nonce.message, wallet);
  } finally {
    S.signMessage = "";
  }
  const body = { wallet, message: nonce.message, signature };
  if (publicKey) {
    body.public_key = publicKey;
    body.wrapped_private = wrappedPrivate;
  }
  await call("/api/next/answer", { method: "POST", body });
  if (S.screen === "app") {
    await refreshMe();
    S.nextLines = ((await call("/api/members/invites")).lines) || [];
    S.busy = "";
    render();
    return;
  }
  let seeNonce;
  try {
    seeNonce = await call("/api/next/nonce", { method: "POST", body: { wallet, purpose: "next-see" } });
  } catch (error) {
    if (error.status === 404) {
      S.screen = "landing";
      S.nextLines = [];
      S.busy = "";
      S.error = "";
      render();
      return;
    }
    throw error;
  }
  S.signMessage = seeNonce.message;
  render();
  let seeSig;
  try {
    seeSig = await personalSign(seeNonce.message, wallet);
  } finally {
    S.signMessage = "";
  }
  const seen = await call("/api/next/see", {
    method: "POST",
    body: { wallet, message: seeNonce.message, signature: seeSig },
  });
  S.nextLines = seen.lines || [];
  S.screen = "nextline";
  S.busy = "";
  render();
}

async function takeNext(el) {
  const form = el && el.closest ? el.closest("form") : null;
  const box = form ? form.querySelector('input[name="allowed"]') : null;
  if (!box || !box.checked) {
    S.error = "Tick the box that says you are allowed to act for this company.";
    S.busy = "";
    render();
    return;
  }
  const payment = form ? String((form.elements.payment_pin && form.elements.payment_pin.value) || "") : "";
  if (!/^\d{4,12}$/.test(payment)) {
    S.error = "Use a payment PIN of 4 to 12 digits.";
    S.busy = "";
    render();
    return;
  }
  if (pinIsWeak(payment)) {
    S.error = "That PIN is too easy to guess.";
    S.busy = "";
    render();
    return;
  }
  const rowId = String((el && el.dataset && el.dataset.id) || (S.me && S.me.next_id) || "");
  const businessId = String((el && el.dataset && el.dataset.business) || (S.me && S.me.business_id) || "");
  const wallet = S.pendingWallet || (S.me && S.me.wallet) || "";
  if (!wallet || !rowId || !businessId) {
    S.error = "Sign in again.";
    S.busy = "";
    render();
    return;
  }
  const nonce = await call("/api/next/nonce", {
    method: "POST",
    body: { wallet, purpose: "next-take", business_id: businessId, next_id: rowId },
  });
  S.signMessage = nonce.message;
  render();
  let signature;
  try {
    signature = await personalSign(nonce.message, wallet);
  } finally {
    S.signMessage = "";
  }
  await call("/api/next/take", {
    method: "POST",
    body: {
      wallet,
      message: nonce.message,
      signature,
      allowed: true,
      payment_pin: payment,
    },
  });
  if (S.screen === "app") {
    await refreshMe();
    S.nextLines = ((await call("/api/members/invites")).lines) || [];
    S.busy = "";
    if (businessId !== S.me.business_id) {
      pushToast({
        id: `next-take-${businessId}`,
        severity: "info",
        message: "You are the Owner now. Sign in again to open that company.",
      });
    }
    render();
    return;
  }
  S.screen = "landing";
  S.returnWhy = "You are the Owner now. Sign in with your wallet.";
  S.nextLines = [];
  S.busy = "";
  S.error = "";
  render();
}

async function comeBack() {
  const id = S.me && S.me.come_back_id;
  if (!id) return;
  const pin = await askPin();
  if (!pin) return;
  await turnKeys(id, pin, "remove");
}

async function putBill(bill, action, pin) {
  const sending = recordForWrite("bill", bill);
  const enc = await encryptJson(S.bdk, sending);
  const terms = await billPayTerms(sending);
  const body = {
    action,
    iv: enc.iv,
    ciphertext: enc.ciphertext,
    amount_cents: terms.amount_cents,
    terms_digest: terms.terms_digest,
    vendor_id: terms.vendor_id,
    due_date: terms.due_date,
    base_rev: Number(sending.rev || 0),
  };
  if (pin) body.payment_pin = pin;
  try {
    const saved = await call(`/api/bills/${encodeURIComponent(sending.id)}/act`, { method: "POST", body });
    rememberSaved("bill", sending, saved);
    if (bill && bill !== sending) Object.assign(bill, sending);
    rememberDrawn("bill", sending, saved);
    const local = S.docs.bills.find((row) => row.id === sending.id);
    if (local && local !== sending) Object.assign(local, sending);
    finishOver(sending.id);
  } catch (error) {
    if (!staleCopy(error.status, error.message)) throw error;
    await showStale(sending, { how: "bill", action, pin });
    error.handled = true;
    throw error;
  }
}

function demoNeedsReset() {
  if (!S.config || S.config.mode !== "demo" || S.me.effective_role !== "owner") return false;
  const sample = new Set(["ND-1001", "ND-1002", "ND-1003"]);
  const bare = S.docs.bills.some((bill) => sample.has(bill.invoice_number) && bill.status === "Paid" && !paidConfirmed(bill, S.activity));
  const seeded = (S.docs.profile && S.docs.profile.seed_version) || "";
  return bare || seedIsStale(seeded, SEED_VERSION);
}

async function loadDemoCaps() {
  S.demoCaps = null;
  if (!S.me || !S.me.operator) return;
  try {
    S.demoCaps = await call("/api/settings/demo-caps");
  } catch {
    S.demoCaps = null;
  }
}

async function saveDemoCaps(el) {
  const pin = await askPin();
  if (!pin) return;
  const form = new FormData(el.form);
  const body = { payment_pin: pin };
  for (const name of ["public_job_cap", "public_ask_cap", "public_lcai_cap", "tester_job_cap", "tester_lcai_cap"]) {
    body[name] = Number(form.get(name));
  }
  await call("/api/settings/demo-caps", { method: "POST", body });
  await loadDemoCaps();
  render();
}

async function addTester(el) {
  const pin = await askPin();
  if (!pin) return;
  const addTesterWallet = String(new FormData(el.form).get("add_tester") || "").trim();
  await call("/api/settings/demo-caps", { method: "POST", body: { payment_pin: pin, add_tester: addTesterWallet } });
  await loadDemoCaps();
  render();
}

async function removeTester(el) {
  const pin = await askPin();
  if (!pin) return;
  await call("/api/settings/demo-caps", { method: "POST", body: { payment_pin: pin, remove_tester: el.dataset.wallet || "" } });
  await loadDemoCaps();
  render();
}

async function resetDemo() {
  if (!S.config || S.config.mode !== "demo" || S.me.effective_role !== "owner") return;
  const pin = await askPin();
  if (!pin) return;
  const kept = keptUserLogo();
  await call("/api/demo/reset", { method: "POST", body: { payment_pin: pin } });
  await seedDemo(pin, kept);
  await loadDesk();
  render();
}

function placeDoc(kind, obj) {
  if (kind === "office") {
    S.docs.office = obj;
    return;
  }
  if (kind === "profile") {
    S.docs.profile = obj;
    return;
  }
  if (kind === "reconcile") {
    S.docs.reconcile = obj;
    return;
  }
  if (kind === "customize") {
    S.docs.customize = obj;
    return;
  }
  if (kind === "note") {
    const notes = S.docs.notes || [];
    const index = notes.findIndex((row) => row.id === obj.id);
    if (index >= 0) notes[index] = obj;
    else notes.push(obj);
    S.docs.notes = notes;
    return;
  }
  if (kind === "bill" && (obj.status === "Draft" || obj.draft)) {
    obj.draft = true;
    const drafts = S.docs.drafts || [];
    const at = drafts.findIndex((row) => row.id === obj.id);
    if (at >= 0) drafts[at] = obj;
    else drafts.push(obj);
    S.docs.drafts = drafts;
    S.docs.bills = (S.docs.bills || []).filter((row) => row.id !== obj.id);
    return;
  }
  const bucket = DOC_LISTS[kind];
  if (!bucket) return;
  const list = S.docs[bucket];
  const index = list.findIndex((row) => row.id === obj.id);
  if (index >= 0) list[index] = obj;
  else list.push(obj);
}

// The amount box is named amount. The saved bill stores amount_cents.
const FIELD_ALIAS = {
  amount_cents: "amount",
  credit_limit_cents: "credit_limit",
  conf_number: "conf",
};

function findRecord(id) {
  if (!id || !S.docs) return null;
  const singles = [
    ["profile", S.docs.profile],
    ["office", S.docs.office],
    ["reconcile", S.docs.reconcile],
    ["customize", S.docs.customize],
  ];
  for (const [kind, obj] of singles) {
    if (obj && (obj.id === id || id === kind)) return { kind, obj };
  }
  const note = (S.docs.notes || []).find((row) => row && row.id === id);
  if (note) return { kind: "note", obj: note };
  for (const [kind, bucket] of Object.entries(DOC_LISTS)) {
    const found = (S.docs[bucket] || []).find((row) => row && row.id === id);
    if (found) return { kind, obj: found };
  }
  return null;
}

function ownWords(label) {
  if (!label) return "";
  const skip = new Set(["INPUT", "TEXTAREA", "SELECT", "BUTTON", "OPTION", "DATALIST"]);
  const nodes = label.childNodes;
  if (!nodes || !nodes.length) return String(label.textContent || "").replace(/\s+/g, " ").trim();
  let text = "";
  for (const node of nodes) {
    if (skip.has(String(node.nodeName || "").toUpperCase())) continue;
    text += node.textContent || "";
  }
  return text.replace(/\s+/g, " ").trim();
}

function formLabels(form, record) {
  const counts = {};
  const found = [];
  if (!form) return {};
  for (const label of form.querySelectorAll("label")) {
    const control = label.querySelector("input, textarea, select") || (label.htmlFor && form.querySelector(`#${CSS.escape(label.htmlFor)}`));
    const name = control && control.name;
    if (!name) continue;
    counts[name] = (counts[name] || 0) + 1;
    found.push({ name, words: ownWords(label) });
  }
  const labels = {};
  for (const row of found) {
    if (counts[row.name] === 1 && row.words) labels[row.name] = row.words;
  }
  if (record) {
    for (const [key, alias] of Object.entries(FIELD_ALIAS)) {
      if (labels[alias] && !labels[key] && Object.prototype.hasOwnProperty.call(record, key)) labels[key] = labels[alias];
    }
  }
  return labels;
}

function formForRecord(id) {
  const root = document.getElementById("app");
  if (!root || !id) return null;
  for (const form of root.querySelectorAll("form")) {
    const button = form.querySelector("[data-record-id]");
    if (button && button.dataset.recordId === id) return form;
  }
  return null;
}

function formDirty(form) {
  if (!form) return false;
  for (const el of form.querySelectorAll("input, textarea, select")) {
    if (!el || el.dataset.secret || el.id === "stay-signed") continue;
    if (el.type === "checkbox" || el.type === "radio") {
      if (el.checked !== el.defaultChecked) return true;
    } else if ("value" in el && el.value !== el.defaultValue) return true;
  }
  return false;
}

function namedControls(form, name) {
  if (!form || !name) return [];
  return [...form.querySelectorAll("input, textarea, select")].filter((el) => el.name === name);
}

function controlValue(el, sample, money) {
  if (!el) return "";
  if (el.type === "checkbox") return typeof sample === "boolean" ? !!el.checked : (el.checked ? el.value : "");
  if (money) {
    const cents = parseCents(el.value);
    return cents == null ? el.value : cents;
  }
  if (typeof sample === "number" && el.value !== "" && !Number.isNaN(Number(el.value))) return Number(el.value);
  return el.value;
}

function sameMembers(left, right) {
  if (!Array.isArray(left) || !Array.isArray(right) || left.length !== right.length) return false;
  const a = left.map((item) => String(item)).sort();
  const b = right.map((item) => String(item)).sort();
  return a.every((item, index) => item === b[index]);
}

function typedFromForm(form, values) {
  const typed = {};
  if (!form || !values) return typed;
  for (const key of Object.keys(values)) {
    if (key === "rev" || key === "updated_at") continue;
    const alias = FIELD_ALIAS[key];
    let used = namedControls(form, key);
    if (!used.length && alias) used = namedControls(form, alias);
    if (!used.length || used.some((el) => el.dataset && el.dataset.secret)) continue;
    if (used[0].type === "radio") {
      const on = used.find((el) => el.checked);
      const value = on ? on.value : "";
      if (!sameValue(values[key], value)) typed[key] = value;
      continue;
    }
    if (used.length > 1 && used[0].type === "checkbox" && Array.isArray(values[key])) {
      const picked = used.filter((el) => el.checked).map((el) => el.value);
      if (!sameMembers(values[key], picked)) typed[key] = picked;
      continue;
    }
    const value = controlValue(used[0], values[key], key.endsWith("_cents") && !!alias);
    if (!sameValue(values[key], value)) typed[key] = value;
  }
  return typed;
}

function captureDrawn(root) {
  if (!S.drawn) S.drawn = {};
  const open = [];
  const scope = root || document.getElementById("app");
  if (scope) {
    for (const form of scope.querySelectorAll("form")) {
      const button = form.querySelector("[data-record-id]");
      const id = button && String(button.dataset.recordId || "").trim();
      if (!id) continue;
      open.push(id);
      const found = findRecord(id);
      if (!found) continue;
      const labels = formLabels(form, found.obj);
      const prior = S.drawn[id];
      const rev = found.obj.rev;
      if (!prior || prior.rev !== rev || prior.kind !== found.kind) {
        S.drawn[id] = { kind: found.kind, id, rev, values: cloneRecord(found.obj), labels };
      } else {
        prior.labels = labels;
      }
    }
  }
  for (const id of Object.keys(S.drawn)) {
    if (!open.includes(id)) delete S.drawn[id];
  }
  if (holdClears(S.staleHold, open)) {
    S.staleHold = null;
    if (S.error && (String(S.error).includes("This page still shows what you typed.") || String(S.error).includes("Pick one."))) S.error = "";
  }
}

function clearStaleHold() {
  S.staleHold = null;
}

function takeIncoming(kind, obj, writer) {
  const id = obj && obj.id;
  const drawn = id && S.drawn ? S.drawn[id] : null;
  const open = drawn && drawn.kind === kind ? drawn : null;
  const form = open ? formForRecord(id) : null;
  const dirty = !!(form && formDirty(form));
  const typed = dirty ? typedFromForm(form, open.values) : null;
  const plan = refreshPlan(open, dirty, S.staleHold, obj, writer, typed);
  if (plan.action === "placed" || plan.action === "replaced") {
    placeDoc(kind, obj);
    if (kind === "bill") reconcileApprovedBill(obj);
    return plan.action;
  }
  if (plan.action === "told" && !plan.again) {
    S.staleHold = {
      id,
      kind,
      rev: obj.rev,
      latest: cloneRecord(obj),
      over: false,
      labels: (open && open.labels) || {},
    };
    S.error = plan.notice;
    pushToast({ id: `stale-${id}-${obj.rev}`, severity: "warning", message: plan.notice });
  }
  return plan.action;
}

function readPicks(conflicts) {
  const picks = {};
  if (typeof document === "undefined") return picks;
  for (const row of conflicts || []) {
    if (!/^[A-Za-z0-9_-]+$/.test(String(row.field || ""))) continue;
    const chosen = document.querySelector(`input[name="stale-pick-${row.field}"]:checked`);
    if (!chosen) continue;
    picks[row.field] = chosen.value === "theirs" ? row.theirs : row.yours;
  }
  return picks;
}

function recordForWrite(kind, obj) {
  const id = obj && obj.id;
  const hold = S.staleHold;
  const drawn = id && S.drawn ? S.drawn[id] : null;
  if (hold && hold.over && hold.id === id && hold.latest) {
    const labels = (drawn && drawn.labels) || hold.labels || {};
    const base = (drawn && drawn.values) || obj;
    const merged = mergeOver(base, obj, hold.latest, labels);
    if (merged.conflicts.length) {
      const picks = readPicks(merged.conflicts);
      const missing = merged.conflicts.filter((row) => !Object.prototype.hasOwnProperty.call(picks, row.field));
      if (missing.length) {
        hold.conflicts = merged.conflicts;
        const logins = (S.docs && S.docs.logins) || [];
        S.error = missing.map((row) => `${row.label}. Yours: ${showValue(row.yours, row.field, logins)} Theirs: ${showValue(row.theirs, row.field, logins)} Pick one.`).join(" ");
        const error = new Error(S.error);
        error.handled = true;
        throw error;
      }
      const picked = applyPicks(merged.record, merged.conflicts, picks);
      picked.rev = hold.latest.rev;
      return picked;
    }
    merged.record.rev = hold.latest.rev;
    return merged.record;
  }
  if (drawn && drawn.kind === kind && drawn.values) return personRecord(drawn.values, obj);
  return obj;
}

function rememberDrawn(kind, obj, saved) {
  if (!obj || !obj.id) return;
  if (!S.drawn) S.drawn = {};
  const rev = saved && saved.rev != null ? saved.rev : obj.rev;
  const values = cloneRecord(obj);
  values.rev = rev;
  if (saved && saved.updated_at) values.updated_at = saved.updated_at;
  const prior = S.drawn[obj.id];
  S.drawn[obj.id] = { kind, id: obj.id, rev, values, labels: (prior && prior.labels) || {} };
}

function finishOver(id) {
  const hold = S.staleHold;
  if (!hold || !hold.over || hold.id !== id) return;
  S.staleHold = null;
  if (S.error && (String(S.error).includes("This page still shows what you typed.") || String(S.error).includes("Pick one."))) S.error = "";
}

async function showStale(previous, retry) {
  const listed = await call("/api/records");
  const row = listed.records.find((item) => item.id === recordStoreId(previous.id));
  if (!row) return;
  const latest = await decryptJson(S.bdk, row.iv, row.ciphertext);
  keepReadableId(latest, row.id);
  latest.rev = row.rev;
  latest.updated_at = row.updated_at;
  noteSync(row.updated_at);
  const drawn = S.drawn && S.drawn[previous.id];
  const labels = (drawn && drawn.labels) || {};
  const opened = drawn && drawn.values ? drawn.values : previous;
  const message = refreshNotice(row.kind, row.writer, opened, latest, labels);
  S.error = message;
  S.staleHold = {
    typed: previous,
    latest,
    rev: row.rev,
    kind: row.kind,
    id: previous.id,
    retry: retry || {},
    over: false,
    labels,
  };
  pushToast({ id: `stale-${row.id}-${row.rev}`, severity: "warning", message });
  if (String(latest.status || "").startsWith("Approved")) {
    pushToast({ id: `approved-${row.id}-${row.rev}`, severity: "info", message: "This bill is already Approved." });
  }
}

async function staleSave() {
  const hold = S.staleHold;
  if (!hold) return;
  hold.over = true;
  const retry = hold.retry || {};
  if (hold.typed && retry.how === "bill") {
    await putBill(hold.typed, retry.action, retry.pin);
    return;
  }
  if (hold.typed && retry.how === "request") {
    await sendBillRequest(hold.typed, retry.note);
    return;
  }
  const form = formForRecord(hold.id);
  const button = form && form.querySelector('button[type="submit"][data-record-id]');
  if (button) {
    button.click();
    return;
  }
  if (hold.typed) await saveExisting(retry.kind || hold.kind, hold.typed, retry.pin, retry.activity, retry.fields, retry.sections);
}

async function staleDrop() {
  const hold = S.staleHold;
  if (!hold) return;
  if (hold.latest) placeDoc(hold.kind, hold.latest);
  if (hold.id && S.drawn) delete S.drawn[hold.id];
  S.staleHold = null;
  S.error = "";
  releaseTypedForms();
  render();
}

async function pollRecords() {
  if (S.screen !== "app" || !S.bdk || !S.syncedAt) return;
  const since = S.syncedAt;
  const data = await call(`/api/records?since=${encodeURIComponent(since)}`);
  if (!data.records.length) return;
  let changed = false;
  let told = false;
  let opened = false;
  for (const row of data.records) {
    noteSync(row.updated_at);
    try {
      const obj = await decryptJson(S.bdk, row.iv, row.ciphertext);
      keepReadableId(obj, row.id);
      obj.rev = row.rev;
      obj.updated_at = row.updated_at;
      if (row.kind === "bill") applyServerPaid(obj, row.paid);
      if (row.kind === "vendor" && row.w9_on_file) obj.w9_on_file = true;
      const how = takeIncoming(row.kind, obj, row.writer);
      if (how === "told") told = true;
      else if (how === "replaced") {
        changed = true;
        opened = true;
      } else if (how !== "kept") changed = true;
    } catch { /* skip a row this browser cannot read */ }
  }
  if (!changed && !told) return;
  if (changed) pushToast({ id: `team-${Date.now()}`, severity: "info", message: "Bills updated by a team member." });
  const holdOpen = S.editing || S.loginEdit || S.markId || S.pinAsk || formIsDirty();
  if (holdOpen && !told && !opened) return;
  if (!told) S.error = "";
  const y = window.scrollY;
  prepareSheet();
  await refreshAlerts();
  render();
  window.scrollTo(0, y);
}

function draftPayError(id) {
  const draft = (S.docs.poDrafts || []).find((row) => row.id === id);
  return draftRefusal(draft);
}

async function sendBillRequest(bill, note) {
  const sending = recordForWrite("bill", bill);
  const saved = await call(`/api/bills/${encodeURIComponent(sending.id)}/act`, {
    method: "POST",
    body: {
      action: "request",
      details_iv: note.iv,
      details_ct: note.ciphertext,
      base_rev: Number(sending.rev || 0),
    },
  });
  rememberSaved("bill", sending, saved);
  if (bill && bill !== sending) Object.assign(bill, sending);
  rememberDrawn("bill", sending, saved);
  finishOver(sending.id);
  return saved;
}

async function requestPay(el) {
  const blocked = draftPayError(el.dataset.id);
  if (blocked) throw new Error(blocked);
  const bill = S.docs.bills.find((row) => row.id === el.dataset.id);
  if (!bill) return;
  const note = await encryptJson(S.bdk, {
    id: bill.id,
    asked: "Waiting approval",
    invoice: bill.invoice_number || "",
  });
  try {
    await sendBillRequest(bill, note);
  } catch (error) {
    if (!staleCopy(error.status, error.message)) throw error;
    await showStale(bill, { how: "request", note });
    error.handled = true;
    throw error;
  }
  bill.status = "Waiting approval";
  bill.requested_by = S.me.effective_role === "owner" ? "Owner" : "Approver";
  render();
}

async function approveWithPin(billId, pin) {
  const blocked = draftPayError(billId);
  if (blocked) throw new Error(blocked);
  const bill = (S.docs.bills || []).find((row) => row.id === billId);
  if (!bill) throw new Error("That bill is not on this desk.");
  if (!pin) throw new Error("Enter the payment PIN.");
  const reason = payBlockError(bill, S.alertRows || [], S.docs.vendors, S.me.spending_limit_cents);
  if (reason) throw new Error(reason);
  bill.status = "Approved, waiting for Betty";
  bill.approved_by = S.me.effective_role === "owner" ? "Owner" : "Approver";
  await putBill(bill, "approve", pin);
  render();
}

async function approve(el) {
  const pin = await askPin();
  if (!pin) return;
  await approveWithPin(el.dataset.id, pin);
}

async function markHand(el) {
  const blocked = draftPayError(el.dataset.id);
  if (blocked) throw new Error(blocked);
  const bill = S.docs.bills.find((row) => row.id === el.dataset.id);
  const form = new FormData(el.form);
  const paid = String(form.get("paid_date") || "");
  const conf = String(form.get("conf") || "");
  if (!/^\d{4}-\d{2}-\d{2}$/.test(paid) || conf.length < 4) {
    S.error = "Enter a date as YYYY-MM-DD and a confirmation number.";
    render();
    return;
  }
  const pin = await askPin();
  if (!pin) return;
  bill.status = "Paid";
  bill.paid_date = paid;
  bill.conf_number = conf;
  bill.by_hand = true;
  bill.approved_by = bill.approved_by || "Owner";
  await putBill(bill, "mark_hand", pin);
  const vendor = S.docs.vendors.find((row) => row.id === bill.vendor_id) || {};
  await writeRecord("history", `h-${bill.id}-hand`, {
    id: `h-${bill.id}-hand`,
    bill_id: bill.id,
    vendor: vendor.legal_name || "",
    paid_date: paid,
    amount_cents: bill.amount_cents,
    conf_number: conf,
    approved_by: bill.approved_by,
    status: "Paid",
    by_hand: true,
    model: "none",
  });
  S.markId = "";
  await loadDesk();
  render();
}

async function billPayTerms(bill) {
  const vendor = (S.docs.vendors || []).find((row) => row.id === bill.vendor_id) || {};
  const site = vendor.pay_site || vendorSite(vendor) || "";
  const terms_digest = await termsDigest(S.bdk, {
    payee: vendor.legal_name || "",
    invoice: bill.invoice_number || "",
    site,
    account: vendor.account_number || "",
  });
  return {
    amount_cents: bill.amount_cents,
    terms_digest,
    vendor_id: bill.vendor_id || "",
    due_date: bill.due_date || "",
  };
}

export function applyActivityStatus(bill, activity, seats) {
  if (!bill) return bill;
  const rev = String(bill.rev ?? "");
  const rows = Array.isArray(activity) ? activity : [];
  const removed = new Set();
  if (Array.isArray(seats)) {
    for (const seat of seats) {
      const wallet = String((seat && seat.wallet) || "").toLowerCase();
      if (wallet && String((seat && seat.status) || "").toLowerCase() === "removed") removed.add(wallet);
    }
  }
  const counts = (row) => {
    if (!row || row.action !== "bill_approve" || row.target !== bill.id || String(row.rev || "") !== rev) return false;
    const wallet = String(row.wallet || "");
    if (wallet.toLowerCase().startsWith("approved by rule ")) return true;
    if (removed.has(wallet.toLowerCase())) return false;
    return true;
  };
  const requested = rows.some((row) => row && row.action === "bill_request" && row.target === bill.id && String(row.rev || "") === rev);
  const approved = rows.find(counts);
  const status = String(bill.status || "");
  if (status.toLowerCase().startsWith("paid")) return bill;
  if (requested && status !== "Needs review" && status !== "Approved, waiting for Betty" && status !== "Waiting approval") {
    bill.status = "Waiting approval";
  }
  if (approved) {
    bill.status = "Approved, waiting for Betty";
    if (String(approved.wallet || "").toLowerCase().startsWith("approved by rule ")) {
      bill.auto = true;
      bill.approved_by = "Auto";
    }
  } else if (Array.isArray(seats) && status !== "Needs review") {
    const dropped = rows.some((row) => {
      if (!row || row.action !== "bill_approve" || row.target !== bill.id || String(row.rev || "") !== rev) return false;
      const wallet = String(row.wallet || "").toLowerCase();
      return removed.has(wallet) && !wallet.startsWith("approved by rule ");
    });
    if (dropped) bill.status = "Waiting approval";
  }
  return bill;
}

function reconcileApprovedBill(bill) {
  applyActivityStatus(bill, S.activity, S.team);
}

function ruleNames(bill, rule) {
  const vendor = (S.docs.vendors || []).find((row) => row.id === bill.vendor_id) || {};
  const name = vendor.legal_name || vendor.dba || "This vendor";
  const amount = formatCents(Number(bill.amount_cents) || 0);
  const limit = formatCents(Number(rule && rule.max_cents) || 0);
  return { name, amount, limit };
}

function ruleBecause(code) {
  const why = {
    inactive: "the auto-approve rule is off",
    old: "the auto-approve rule has expired",
    amount: "the amount could not be read",
    over: "it is over that limit",
    changed: "the vendor pay details changed",
    duplicate: "it may be a duplicate",
    amount_off: "the amount is off for this vendor",
    limit: "it is over the spending limit",
    second: "it needs a second approval",
    approver: "it is over what this person may approve",
    terms: "the saved terms do not match",
    vendor: "no vendor is on the bill",
  };
  return why[code] || "the auto-approve rule did not apply";
}

function sayRule(bill, text) {
  S.ruleBill = bill.id;
  S.ruleNote = text;
}

function personMayApprove(person) {
  if (!person || person.status === "Removed") return false;
  const role = person.effective_role || person.role || "";
  if (role === "owner") return true;
  if (Number(person.switch_mode)) return Number((person.switches || {}).approve || 0) === 1;
  return role === "approver";
}

function approverLine() {
  const names = [];
  const seen = new Set();
  for (const person of S.team || []) {
    if (!personMayApprove(person)) continue;
    const role = person.effective_role || person.role || "";
    let label = String(person.name || person.label || "").trim();
    if (!label) label = role === "owner" ? "the Owner" : "an Approver";
    if (seen.has(label)) continue;
    seen.add(label);
    names.push(label);
  }
  if (!names.length) return "the Owner";
  if (names.length === 1) return names[0];
  return `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}`;
}

async function tryAutoApprove(bill, knownPin) {
  const rule = (S.autoRules || []).find((row) => row.active && row.vendor_id === bill.vendor_id);
  if (!rule || bill.status === "Paid" || bill.status === "Needs review" || bill.draft) return;
  const { name, amount, limit } = ruleNames(bill, rule);
  const cents = Number(bill.amount_cents);
  if (!Number.isFinite(cents) || cents < 0) {
    sayRule(bill, `This bill still needs approval because the amount could not be read for ${name}, and the auto-approve limit is ${limit}.`);
    return;
  }
  if (cents > Number(rule.max_cents)) {
    if (bill.status !== "Draft" && !bill.draft) {
      sayRule(bill, `This bill still needs approval because ${name} at ${amount} is over the ${limit} auto-approve limit.`);
    }
    return;
  }
  const within = `${name} is ${amount}, within the ${limit} limit.`;
  if (!personMayApprove(S.me)) {
    sayRule(bill, `This bill still needs approval by ${approverLine()}. ${within}`);
    return;
  }
  if (bill.status === "Draft" || bill.draft) return;
  let paymentPin = samePaymentPin(knownPin);
  if (!paymentPin) paymentPin = await askPin(within);
  if (!/^\d{4,12}$/.test(String(paymentPin || ""))) {
    sayRule(bill, `This bill still needs approval because the payment PIN was not entered for ${name} at ${amount}, within the ${limit} limit.`);
    return;
  }
  let saved;
  try {
    saved = await call(`/api/bills/${encodeURIComponent(bill.id)}/auto`, {
      method: "POST",
      body: { payment_pin: paymentPin },
    });
  } catch (error) {
    const message = String((error && error.message) || "the server refused it").replace(/\.$/, "");
    sayRule(bill, `This bill still needs approval because ${message}, for ${name} at ${amount}, and the auto-approve limit is ${limit}.`);
    return;
  }
  if (!saved || !saved.applied) {
    sayRule(bill, `This bill still needs approval because ${ruleBecause(saved && saved.reason)}, for ${name} at ${amount}, and the auto-approve limit is ${limit}.`);
    return;
  }
  if (S.ruleBill === bill.id) {
    S.ruleBill = "";
    S.ruleNote = "";
  }
  bill.status = "Approved, waiting for Betty";
  bill.approved_by = "Auto";
  bill.auto = true;
  if (saved.rev) bill.rev = saved.rev;
}

async function saveAuto(el) {
  if (S.me.effective_role !== "owner") return;
  const form = new FormData(el.form);
  const max = parseCents(form.get("auto_max"));
  if (max === null) {
    S.error = "Enter an auto-approve max.";
    render();
    return;
  }
  const vendor = S.docs.vendors.find((row) => row.id === el.dataset.id) || {};
  const pin = await askPin();
  if (!pin) return;
  await call("/api/autoapprove", {
    method: "POST",
    body: {
      vendor_id: el.dataset.id,
      max_cents: max,
      lead_days: Number(form.get("lead_days") ?? 1),
      payment_fingerprint: await paymentFingerprint(vendor),
      payment_pin: pin,
      on: true,
    },
  });
  S.autoRules = (await call("/api/autoapprove")).rules || [];
  S.error = "";
  render();
}

async function autoOff(el) {
  const pin = await askPin();
  if (!pin) return;
  await call("/api/autoapprove", {
    method: "POST",
    body: { vendor_id: el.dataset.id, on: false, payment_pin: pin },
  });
  S.autoRules = (await call("/api/autoapprove")).rules || [];
  S.error = "";
  render();
}

function billVendor(el) {
  const form = el.form;
  const vendor = S.docs.vendors.find((row) => row.id === el.value);
  if (!vendor || !form) return;
  const invoice = form.elements.invoice_date.value || S.today;
  const days = termDays(vendor.terms, form.elements.custom_days && form.elements.custom_days.value);
  if (form.elements.due_date && !form.elements.due_date.value) form.elements.due_date.value = addDays(invoice, days);
}

function termDays(terms, custom) {
  if (custom && /^\d+$/.test(String(custom))) return Number(custom);
  const named = { "Due on receipt": 0, "Net 15": 15, "Net 30": 30, "Net 45": 45, "Net 60": 60 };
  if (named[terms] !== undefined) return named[terms];
  const match = String(terms || "").match(/\d+/);
  return match ? Number(match[0]) : 30;
}

function canIntake() {
  if (!S.me || S.screen !== "app" || !S.bdk) return false;
  if ((S.me.effective_role || S.me.role) === "owner") return true;
  return Number(S.me.switch_mode) === 1 && Number((S.me.switches || {}).drafts) === 1;
}

function armIntakeWatch() {
  if (S.intakeTimer) return;
  loadIntakeHandle().then((handle) => {
    if (!handle || S.intakeHandle) return;
    S.intakeHandle = handle;
    S.intakeFolderName = handle.name || "";
  }).catch(() => {});
  S.intakeTimer = setInterval(() => {
    if (canIntake()) scanIntake().catch(() => {});
  }, WATCH_MS);
}

async function pickIntakeFolder() {
  if (!canIntake() || typeof showDirectoryPicker !== "function") return;
  const handle = await showDirectoryPicker({ mode: "read", id: "agentbetty-bills" });
  if (typeof handle.requestPermission === "function") {
    try { await handle.requestPermission({ mode: "read" }); } catch { /* this visit is already allowed */ }
  }
  await saveIntakeHandle(handle);
  S.intakeHandle = handle;
  S.intakeFolderName = handle.name || "Bills to enter";
  render();
  await scanIntake();
}

async function fileStamp(entry) {
  const file = await entry.getFile();
  return { file, stamp: { size: file.size, mtime: file.lastModified } };
}

async function scanIntake(now) {
  if (S.intakeBusy || !canIntake()) return;
  const handle = S.intakeHandle;
  if (!handle || typeof handle.entries !== "function") return;
  S.intakeBusy = true;
  try {
    if (typeof handle.requestPermission === "function") {
      const allowed = await handle.requestPermission({ mode: "read" });
      if (allowed === "denied") return;
    }
    const seen = [];
    for await (const [name, entry] of handle.entries()) {
      if (!entry || entry.kind !== "file") continue;
      seen.push({ name, entry, ...(await fileStamp(entry)) });
    }
    if (now) await new Promise((resolve) => setTimeout(resolve, 400));
    const waiting = [];
    for (const item of seen) {
      const again = now ? await fileStamp(item.entry) : item;
      const prev = now ? item.stamp : (S.intakeStamps || {})[item.name];
      if (!fileSteady(prev, again.stamp)) {
        S.intakeStamps[item.name] = again.stamp;
        continue;
      }
      S.intakeStamps[item.name] = again.stamp;
      waiting.push(again.file);
    }
    await takeIntakeFiles(waiting);
    render();
  } catch {
    /* a lost folder waits for the next check */
  } finally {
    S.intakeBusy = false;
  }
}

async function intakePicked(el) {
  const files = [...(el && el.files || [])];
  if (el) el.value = "";
  if (!canIntake()) return;
  await takeIntakeFiles(files);
  render();
}

async function readIntakeGuess(text, bill) {
  try {
    const body = { task: "bill", data: String(text || "").slice(0, 12000) };
    const note = bill ? await jobNote("bill", bill.id, bill.file_name || "") : null;
    if (note) body.note = note;
    if (bill) paperByBill.set(bill.id, String(text || ""));
    const posted = await call("/api/read", { method: "POST", body });
    const saved = await waitAi(posted, pollAsk);
    const job = (posted && posted.ai_job) || "";
    if (saved && saved.taken) return { quiet: true, result: null, job };
    return { quiet: false, result: saved || null, job };
  } catch (error) {
    const message = error && error.message;
    if (error && error.serverProblem) S.error = String(message || "");
    const reason = message && message !== "The request failed." ? message : "";
    return { quiet: false, failed: true, reason, result: null, job: "" };
  }
}

const readingNow = new Set();

async function saveIntakeDraft(file, plan, id, sha) {
  const billId = id || `b-${crypto.randomUUID()}`;
  const read = (plan && plan.read) || {};
  const vendor = read.vendorId ? (S.docs.vendors || []).find((row) => row.id === read.vendorId) : null;
  let fileId = "";
  let fileNote = "";
  const keptFile = intakeFilePlan(file && file.size);
  if (file && keptFile.keep) {
    try {
      const data = await readFile(file, file.size);
      fileId = freshUploadId("file");
      const kept = { id: fileId, name: file.name, data };
      await writeRecord("file", fileId, kept);
      // Read it again uses this copy. The desk refresh may not have arrived yet.
      placeDoc("file", kept);
    } catch {
      fileId = "";
      fileNote = FILE_NOT_KEPT;
    }
  } else if (file) {
    fileNote = keptFile.line;
  }
  const bill = {
    id: billId,
    vendor_id: vendor ? vendor.id : "",
    login_id: "",
    invoice_number: read.invoice || "",
    invoice_date: read.date || "",
    date_received: S.today || "",
    amount_cents: amountCents(read.amount),
    due_date: read.due || "",
    category: "",
    notes: "",
    status: "Draft",
    draft: true,
    read_state: plan ? "" : "Reading",
    read_note: "",
    file_sha: String(sha || ""),
    file_name: String((file && file.name) || "").slice(0, 120),
    added_by: String((S.me && S.me.wallet) || ""),
    file_id: fileId,
    gaps: (plan && plan.gaps) || read.gaps || [],
    vendor_warn: !!read.vendorWarn,
    pay_line: read.payLine || "",
    pay_ask: !!read.payAsk,
    pay_ask_line: read.payAskLine || "",
    pay_note: read.payNote || "",
    due_worked: !!read.dueWorked,
    due_note: read.dueNote || "",
    file_note: fileNote,
    model: "none",
  };
  await saveNew("bill", bill, null, { action: "bill_add", target: billId });
  placeDoc("bill", bill);
  return bill;
}

function bytesFromKeptFile(fileId) {
  const row = (S.docs.files || []).find((item) => item && item.id === fileId);
  const text = String((row && row.data) || "");
  const mark = ";base64,";
  const at = text.indexOf(mark);
  if (at < 0) return null;
  try {
    const raw = atob(text.slice(at + mark.length));
    if (!raw) return null;
    const out = new Uint8Array(raw.length);
    for (let i = 0; i < raw.length; i += 1) out[i] = raw.charCodeAt(i) & 255;
    return out;
  } catch {
    return null;
  }
}

function paperFile(bytes, name) {
  const label = String(name || "Paper").slice(0, 120) || "Paper";
  try {
    return new File([bytes], label);
  } catch {
    return null;
  }
}

function applyIntakePlan(bill, plan) {
  const read = (plan && plan.read) || {};
  const vendor = read.vendorId ? (S.docs.vendors || []).find((row) => row.id === read.vendorId) : null;
  bill.vendor_id = vendor ? vendor.id : "";
  bill.invoice_number = read.invoice || "";
  bill.invoice_date = read.date || "";
  bill.amount_cents = amountCents(read.amount);
  bill.due_date = read.due || "";
  bill.gaps = (plan && plan.gaps) || read.gaps || [];
  bill.vendor_warn = !!read.vendorWarn;
  bill.pay_line = read.payLine || "";
  bill.pay_ask = !!read.payAsk;
  bill.pay_ask_line = read.payAskLine || "";
  bill.pay_note = read.payNote || "";
  bill.due_worked = !!read.dueWorked;
  bill.due_note = read.dueNote || "";
  bill.read_state = "";
  bill.read_note = "";
  bill.status = "Draft";
  bill.draft = true;
}

async function markIntakeUnread(bill, sentence) {
  bill.read_state = "";
  bill.read_note = oneReadSentence(sentence);
  bill.status = "Draft";
  bill.draft = true;
  placeDoc("bill", bill);
  // A reading ends minutes later, while the person does something else. The note waits with the draft.
  if (S.page === "bill" && S.pageId === bill.id) S.editing = true;
  // Show the note before the save. A dead server still leaves Read it again on the page.
  render();
  await saveExisting("bill", bill);
}

async function throwReadingDraft(id) {
  await call(`/api/bills/${id}/throw`, { method: "POST", body: {} });
  S.docs.drafts = (S.docs.drafts || []).filter((row) => row.id !== id);
}

async function settleIntake(bill, paperText, result) {
  const paper = String(paperText || "");
  const saved = result || {};
  if (!paper.trim()) {
    await markIntakeUnread(bill, "The paper could not be read.");
    return;
  }
  if (jobInterrupted(saved) || saved.ok === false) {
    await markIntakeUnread(bill, String(saved.text || "") || "The paper could not be read.");
    return;
  }
  const plan = await planIntake({
    guess: readGuess(saved.text),
    text: paper,
    failed: false,
    vendors: S.docs.vendors,
  });
  if (plan.kind === "drawer") {
    bill.letter = true;
    bill.read_state = "";
    bill.read_note = "";
    bill.status = "Draft";
    bill.draft = true;
    await saveExisting("bill", bill);
    const bytes = bytesFromKeptFile(bill.file_id);
    const held = bytes ? paperFile(bytes, bill.file_name) : null;
    if (held) {
      if (!S.letterFiles) S.letterFiles = {};
      S.letterFiles[bill.id] = held;
    }
    keepLetter(bill);
    render();
    return;
  }
  applyIntakePlan(bill, plan);
  await saveExisting("bill", bill);
  placeDoc("bill", bill);
  S.error = "";
  render();
}

async function finishIntakeRead(bill, bytes, file) {
  const name = (file && file.name) || bill.file_name || "";
  let text = "";
  try {
    const read = await readPaper(bytes, name);
    text = (read.pages || []).map((page) => (page && page.text) || "").join("\n");
  } catch (error) {
    const reason = (error && error.message) || "The paper could not be read.";
    await markIntakeUnread(bill, reason);
    return;
  }
  if (!String(text).trim()) {
    await markIntakeUnread(bill, "The paper could not be read.");
    return;
  }
  const asked = await readIntakeGuess(text, bill);
  if (asked.quiet) return;
  if (asked.failed && !asked.result) {
    if (asked.reason) S.error = String(asked.reason);
    await markIntakeUnread(bill, asked.reason || "The paper could not be read.");
    return;
  }
  const result = asked.result || {};
  if (jobInterrupted(result)) {
    await showInterrupt(asked.job, { kind: "bill", id: bill.id, typed: bill.file_name || "" }, result);
    return;
  }
  await settleIntake(bill, text, result);
  if (asked.job) {
    placedJobs.add(asked.job);
    await markJobSaved(asked.job);
    dropOpenJob(asked.job);
  }
}

/** A paper waits for the ones before it. Until its turn a person may have deleted it or moved it on. */
function stillReading(id) {
  return (S.docs.drafts || []).find((row) => row && row.id === id && row.read_state === "Reading") || null;
}

/** New papers are read side by side. Papers left behind are read only while no page of this browser reads. */
async function holdReading(left, work) {
  const locks = globalThis.navigator && navigator.locks;
  if (!locks) return work();
  const ask = left ? { ifAvailable: true } : { mode: "shared" };
  return locks.request("ab.reading", ask, (lock) => (lock ? work() : false));
}

let resumeTimer = 0;

/** A page that closed left papers waiting behind the one that was being read. Their turn comes when that one ends. */
function resumeReadingLater() {
  clearTimeout(resumeTimer);
  resumeTimer = setTimeout(() => {
    if (S.screen === "app") void resumeReadingDrafts();
  }, 5000);
  if (resumeTimer.unref) resumeTimer.unref();
}

async function resumeReadingDrafts() {
  const waiting = (S.docs.drafts || []).filter((row) => row && row.read_state === "Reading" && !readingNow.has(row.id));
  if (!waiting.length) return;
  if (await billReadOpen()) {
    resumeReadingLater();
    return;
  }
  if (await holdReading(true, () => readWaitingDrafts(waiting)) === false) resumeReadingLater();
}

async function readWaitingDrafts(waiting) {
  for (const { id } of waiting) {
    const row = await lookupRecord(id);
    const bill = stillReading(id);
    if (!bill || readingNow.has(id)) continue;
    // Another page has read it since. Its answer is the stored one.
    if (row && storedRev(row.rev) !== storedRev(bill.rev)) continue;
    readingNow.add(id);
    try {
      const bytes = bytesFromKeptFile(bill.file_id);
      if (!bytes) {
        await markIntakeUnread(bill, bill.file_id ? "The paper could not be read." : FILE_NOT_KEPT);
        continue;
      }
      await finishIntakeRead(bill, bytes, paperFile(bytes, bill.file_name));
    } catch {
      try { await markIntakeUnread(bill, "The paper could not be read."); } catch { /* the draft stays Reading and a reload goes on */ }
    } finally {
      readingNow.delete(id);
    }
  }
}

async function readDraftAgain(el) {
  const id = el && el.dataset && el.dataset.id;
  let bill = (S.docs.drafts || []).find((row) => row && row.id === id);
  if (!bill) return;
  // The note is already on the page while the failed read is still letting go.
  // Wait for that, then start. A press during a live read does not start a second one.
  if (readingNow.has(bill.id)) {
    if (!bill.read_note) return;
    const end = Date.now() + 3000;
    while (readingNow.has(id) && Date.now() < end) {
      await new Promise((resolve) => setTimeout(resolve, 50));
    }
    bill = (S.docs.drafts || []).find((row) => row && row.id === id);
    if (!bill || readingNow.has(id)) return;
  }
  readingNow.add(bill.id);
  try {
    bill.read_state = "Reading";
    bill.read_note = "";
    bill.status = "Draft";
    bill.draft = true;
    await saveExisting("bill", bill);
    placeDoc("bill", bill);
    render();
    const bytes = bytesFromKeptFile(bill.file_id);
    if (!bytes) {
      await markIntakeUnread(bill, bill.file_id ? "The paper could not be read." : FILE_NOT_KEPT);
      return;
    }
    await openAfresh(bytes);
    await finishIntakeRead(bill, bytes, paperFile(bytes, bill.file_name));
  } finally {
    readingNow.delete(bill.id);
  }
}

/** Every file is saved as a draft before the first one is read. Reading can take minutes, and the page may be closed. */
async function takeIntakeFiles(files) {
  const reads = [];
  for (const file of files) {
    const read = await takeIntakeFile(file);
    if (read) reads.push(read);
  }
  if (!reads.length) return;
  await holdReading(false, async () => {
    for (const read of reads) await read();
  });
}

/** Saves the file as a draft. Returns the step that reads it. */
async function takeIntakeFile(file) {
  const bytes = new Uint8Array(await file.arrayBuffer());
  const sha = await contentHash(bytes);
  if ((S.intakeLocal || []).includes(sha)) return null;
  const id = `b-${crypto.randomUUID()}`;
  let claimed;
  try {
    claimed = await call("/api/bills/seen", { method: "POST", body: { sha256: sha, bill_id: id } });
  } catch {
    return null;
  }
  if (claimed && claimed.taken) return null;
  S.intakeLocal = (S.intakeLocal || []).concat(sha);
  readingNow.add(id);
  let bill;
  try {
    bill = await saveIntakeDraft(file, null, id, sha);
  } catch {
    readingNow.delete(id);
    try {
      await call("/api/bills/seen", { method: "POST", body: { sha256: sha, bill_id: id, release: true } });
    } catch { /* the file stays marked so it is not entered twice */ }
    S.intakeLocal = (S.intakeLocal || []).filter((item) => item !== sha);
    return null;
  }
  render();
  return async () => {
    bill = stillReading(id);
    try {
      if (bill) await finishIntakeRead(bill, bytes, file);
    } catch {
      if (!bill.read_note) {
        try { await markIntakeUnread(bill, "The paper could not be read."); } catch { /* the draft stays Reading and a reload goes on */ }
      }
    } finally {
      readingNow.delete(id);
    }
  };
}

function keepLetter(bill) {
  if (!bill || !bill.id) return;
  const rows = S.intakeLetters || [];
  const at = rows.findIndex((row) => row && row.id === bill.id);
  if (at >= 0) rows[at] = bill;
  else rows.push(bill);
  S.intakeLetters = rows;
  S.docs.drafts = (S.docs.drafts || []).filter((row) => row.id !== bill.id);
}

function letterFile(letter) {
  if (!letter || !letter.id) return null;
  const cached = S.letterFiles && S.letterFiles[letter.id];
  if (cached) return cached;
  const bytes = bytesFromKeptFile(letter.file_id);
  if (!bytes) return null;
  const file = paperFile(bytes, letter.file_name || letter.name);
  if (!file) return null;
  if (!S.letterFiles) S.letterFiles = {};
  S.letterFiles[letter.id] = file;
  return file;
}

async function forgetLetter(id) {
  if (!id) return;
  try {
    await throwReadingDraft(id);
  } catch {
    return;
  }
  S.intakeLetters = (S.intakeLetters || []).filter((row) => row.id !== id);
  if (S.letterFiles) delete S.letterFiles[id];
  if (S.paperLetterId === id) S.paperLetterId = "";
}

async function sendIntakeLetter(el) {
  const id = el && el.dataset && el.dataset.id;
  const letter = (S.intakeLetters || []).find((row) => row && row.id === id);
  if (!letter) return;
  const file = letterFile(letter);
  if (!file) {
    S.error = FILE_NOT_KEPT;
    render();
    return;
  }
  S.paperFiles = [file];
  S.paperName = String(letter.file_name || letter.name || "Paper").replace(/\.[^.]+$/, "").slice(0, 120);
  S.paperHold = null;
  S.paperLetterId = letter.id;
  const drawer = drawerTapTarget(S.drawers || [], S.drawerId);
  if (!drawer) {
    location.hash = "#/papers";
    render();
    return;
  }
  S.paperDrawer = drawer;
  await savePaper();
}

const BILL_FILE_MAX = 2 * 1024 * 1024;
const BILL_PAGE_MAX = 10;

function billFileKind(name) {
  const lower = String(name || "").toLowerCase();
  if (/\.(jpe?g|png)$/.test(lower)) return "photo";
  if (/\.pdf$/.test(lower)) return "pdf";
  return "";
}

function dropBillFile() {
  S.billFile = null;
  S.billFileOk = false;
  S.billFileNote = "";
  S.billFilePages = 0;
  S.billFileFor = "";
}

function billFormKey() {
  return S.page === "bill" ? String(S.pageId || "") : "";
}

async function pdfPageCount(bytes) {
  const opened = await openPdf(bytes);
  try {
    return opened.doc.numPages || 0;
  } finally {
    await opened.task.destroy().catch(() => {});
  }
}

async function noteBillFile(input) {
  const file = input.files && input.files[0];
  const formKey = billFormKey();
  S.billFile = null;
  S.billFileOk = false;
  S.billFilePages = 0;
  S.billFileFor = formKey;
  if (!file) {
    S.billFileNote = "";
    S.billFileFor = "";
    render();
    return;
  }
  if (!file.size) {
    input.value = "";
    S.billFileNote = "This file is empty.";
    render();
    return;
  }
  const kind = billFileKind(file.name);
  if (!kind) {
    input.value = "";
    S.billFileNote = "Betty can't use that kind of file. Use a photo or a PDF.";
    render();
    return;
  }
  if (file.size > BILL_FILE_MAX) {
    input.value = "";
    S.billFileNote = "That file is over 2 MB.";
    render();
    return;
  }
  if (kind === "pdf") {
    const bytes = new Uint8Array(await file.arrayBuffer());
    let count = 0;
    try {
      count = await pdfPageCount(bytes);
    } catch (error) {
      input.value = "";
      S.billFileNote = (error && error.message) || "Betty could not read the pages in that scan.";
      render();
      return;
    }
    if (!count) {
      input.value = "";
      S.billFileNote = "Betty could not read the pages in that scan.";
      render();
      return;
    }
    if (count > BILL_PAGE_MAX) {
      input.value = "";
      S.billFileNote = `That scan has ${count} pages. Betty keeps a scan of up to 10 pages.`;
      render();
      return;
    }
    S.billFilePages = count;
  }
  S.billFile = file;
  S.billFileOk = true;
  S.billFileFor = formKey;
  S.billFileNote = `File: ${file.name}`;
  render();
}

async function saveBill(el) {
  const form = new FormData(el.form);
  const amountBox = el.form && el.form.querySelector('input[name="amount"]');
  const amount = parseCents(form.get("amount"));
  if (amount === null) {
    noteBeside(amountBox, "Please write the amount like 1,234.50");
    return;
  }
  noteBeside(amountBox, "");
  const id = idFromControl(el, "b");
  const prev = S.docs.bills.find((row) => row.id === id) || (S.docs.drafts || []).find((row) => row.id === id);
  const vendor = S.docs.vendors.find((row) => row.id === form.get("vendor_id")) || {};
  const invoiceDate = String(form.get("invoice_date") || S.today);
  let due = String(form.get("due_date") || "");
  if (!due) due = addDays(invoiceDate, termDays(vendor.terms));
  const formKey = billFormKey();
  const owned = S.billFileOk && S.billFile && S.billFileFor === formKey ? S.billFile : null;
  const file = (el.form.elements.file && el.form.elements.file.files[0]) || owned;
  let fileId = prev ? prev.file_id || "" : "";
  let fileHistory = prev && Array.isArray(prev.history) ? prev.history.slice() : null;
  if (file) {
    const data = await readFile(file);
    const uploaded = withFileHistory(
      { file_id: fileId, history: fileHistory || [] },
      "file_id",
      freshUploadId("file"),
    );
    fileId = uploaded.file_id;
    fileHistory = uploaded.history || fileHistory;
    const kept = { id: fileId, name: file.name, data };
    await writeRecord("file", fileId, kept);
    placeDoc("file", kept);
  }
  const bill = {
    ...(prev || {}),
    id,
    vendor_id: String(form.get("vendor_id") || ""),
    login_id: String(form.get("login_id") || ""),
    invoice_number: String(form.get("invoice_number") || ""),
    invoice_date: invoiceDate,
    date_received: String(form.get("date_received") || S.today),
    amount_cents: amount,
    due_date: due,
    category: String(form.get("category") || ""),
    custom: readCustom(form, prev, "bill"),
    notes: String(form.get("notes") || ""),
    status: prev ? prev.status : (Number(S.me.switch_mode) && (S.me.effective_role || S.me.role) !== "owner" ? "Draft" : "Unpaid"),
    repeats: form.get("repeats") === "on",
    model: "none",
    file_id: fileId,
  };
  if (Array.isArray(fileHistory) && fileHistory.length) bill.history = fileHistory;
  if (file) {
    bill.file_name = file.name;
    if (S.billFileFor === formKey && S.billFilePages) bill.file_pages = S.billFilePages;
  }
  const drafting = bill.status === "Draft" || bill.draft;
  const activity = { action: prev ? "bill_edit" : "bill_add", target: id };
  if (prev) await saveExisting("bill", bill, null, activity);
  else await saveNew("bill", bill, null, activity);
  releaseStampedId(el, "b");
  let paymentPin = "";
  if (form.get("repeats") === "on" && S.me.effective_role === "owner") {
    const max = parseCents(form.get("auto_max"));
    if (max === null) {
      S.error = "Enter an auto-approve max.";
      render();
      return;
    }
    const pin = await askPin();
    if (!pin) return;
    paymentPin = pin;
    await call("/api/autoapprove", {
      method: "POST",
      body: {
        vendor_id: bill.vendor_id,
        max_cents: max,
        lead_days: Number(form.get("lead_days") ?? 1),
        payment_fingerprint: await paymentFingerprint(vendor),
        payment_pin: pin,
        on: true,
      },
    });
    S.autoRules = (await call("/api/autoapprove")).rules || [];
  }
  if (!drafting || !personMayApprove(S.me)) await tryAutoApprove(bill, paymentPin);
  placeDoc("bill", bill);
  dropBillFile();
  if (!prev) clearHalfBill();
  S.editing = false;
  S.error = "";
  S.billRunsFor = id;
  const next = `#/bill/${id}`;
  markFormSaved(el.form);
  S.focusHeading = true;
  if ((location.hash || "") !== next) location.hash = next;
  else render();
}

async function printBill(el) {
  const bill = S.docs.bills.find((row) => row.id === el.dataset.id);
  if (!bill) return;
  const vendor = S.docs.vendors.find((row) => row.id === bill.vendor_id) || {};
  const stamp = paidConfirmed(bill, S.activity) ? paidStampSVG({ date: bill.paid_date, conf: bill.conf_number, byHand: bill.by_hand }) : "";
  const anchored = (S.docs.receipts || []).find((row) => row.bill_id === bill.id);
  const link = anchored && anchored.tx_hash ? anchorPrint(bill.id, anchored.tx_hash) : practiceStampHtml(anchored);
  const root = document.getElementById("print-root");
  root.className = "";
  const category = bill.category ? `<p>Category ${escapeText(bill.category)}</p>` : "";
  root.innerHTML = `<article>${pretendMoney(S)}${businessBlock(S.docs.profile, logoData())}<h1>${escapeText(vendor.legal_name || "")}</h1><p>${escapeText(bill.invoice_number)} · ${escapeText(billMoney(bill))}</p><p>Due ${escapeText(bill.due_date)}</p>${category}${customPrintLines(bill, "bill")}${(bill.reasons || []).map((line) => `<p>${escapeText(line)}</p>`).join("")}${stamp}${link}</article>`;
  await call("/api/activity", { method: "POST", body: { action: "print", target: bill.id } });
  window.print();
}

function escapeText(value) {
  return String(value ?? "").replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
}

async function printReceipt(el) {
  const row = S.docs.receipts.find((item) => item.id === el.dataset.id);
  if (!row) return;
  const root = document.getElementById("print-root");
  root.className = "";
  const linked = (S.docs.bills || []).find((item) => item.id === row.bill_id);
  const money = linked && String(linked.kind || "") === "lcai" ? billMoney(linked) : formatCents(row.amount_cents);
  const words = receiptStampWords(row);
  const link = words.stamped && !words.practice
    ? `<p>Hash ${escapeText(row.anchor_hash || "")}</p>${anchorPrint(row.bill_id, row.tx_hash)}`
    : `<p${words.practice ? ' class="practice-stamp"' : ""}>${escapeText(words.text)}</p>`;
  const model = row.model ? `<p>Model: ${escapeText(row.model)}</p>` : "";
  root.innerHTML = `<article>${pretendMoney(S)}<h1>Receipt ${escapeText(row.conf_number)}</h1><p>${escapeText(money)} · ${escapeText(row.date)} · ${escapeText(row.host)}</p>${model}<p>${escapeText(row.result || "")}</p><p>${escapeText(row.note || "")}</p>${link}${row.image ? `<img alt="" src="${escapeText(row.image)}">` : ""}</article>`;
  window.print();
}

async function applyShownLogin(login, opened) {
  if (!opened || !opened.ciphertext) throw new Error("That login did not open.");
  if (opened.part === "secret") {
    const secret = await decryptJson(S.bdk, opened.iv, opened.ciphertext);
    login.password = String((secret && secret.password) || "");
    login.sealed = false;
    return;
  }
  const full = await decryptJson(S.bdk, opened.iv, opened.ciphertext);
  const password = String(full.password || "");
  delete full.password;
  Object.assign(login, full, { id: login.id, rev: login.rev, password, sealed: false });
}

async function ensureLoginSecret(login, pin) {
  if (!login) return false;
  if (login.sample) return true;
  if (login.password) return true;
  const typed = pin || await askPin();
  if (!typed) return false;
  const opened = await call(`/api/logins/${encodeURIComponent(login.id)}/show`, {
    method: "POST",
    body: { payment_pin: typed },
  });
  await applyShownLogin(login, opened);
  return true;
}

async function revealLogin(el) {
  const id = el.dataset.id;
  if (S.revealId === id) {
    S.revealId = "";
    render();
    return;
  }
  const pin = await askPin();
  if (!pin) return;
  const login = (S.docs.logins || []).find((row) => row.id === id);
  if (!login) return;
  const opened = await call(`/api/logins/${encodeURIComponent(id)}/show`, {
    method: "POST",
    body: { payment_pin: pin },
  });
  await applyShownLogin(login, opened);
  S.revealId = id;
  render();
  const shown = document.querySelector(`[data-shown-login="${String(id).replace(/"/g, "")}"]`);
  const text = shown ? shown.textContent : "";
  if (text !== String(login.password || "")) {
    login.password = "";
    S.revealId = "";
    render();
  }
}

async function saveLogin(el) {
  if (S.config.mode === "demo") {
    S.error = "Demo mode can't save real logins.";
    render();
    return;
  }
  const form = new FormData(el.form);
  const pin = await askPin();
  if (!pin) return;
  const id = idFromControl(el, "login");
  const prev = S.docs.logins.find((row) => row.id === id);
  const login = {
    ...(prev || {}),
    id,
    label: String(form.get("label") || ""),
    site: String(form.get("site") || ""),
    username: String(form.get("username") || ""),
    password: String(form.get("password") || ""),
    kind: ["bank", "vendor"].includes(String(form.get("kind") || "")) ? String(form.get("kind") || "") : "",
  };
  if (!login.password && prev) {
    const ready = await ensureLoginSecret(prev, pin);
    if (!ready) return;
    login.password = prev.password || "";
  }
  if (prev) await saveExisting("login", login, pin, { action: "vault_edit", target: id });
  else await saveNew("login", login, pin, { action: "vault_add", target: id });
  await call(`/api/logins/${encodeURIComponent(id)}/policy`, {
    method: "POST",
    body: { host: login.site, url: login.site, kind: login.kind || "" },
  });
  releaseStampedId(el, "login");
  S.loginEdit = "";
  await loadDesk();
  render();
}

async function allowBank(el) {
  const pin = await askPin();
  if (!pin) return;
  await call(`/api/logins/${encodeURIComponent(el.dataset.id)}/allow-pay`, {
    method: "POST",
    body: { payment_pin: pin },
  });
  await loadDesk();
  render();
}

async function checkPayment(el) {
  const bill = S.docs.bills.find((row) => row.id === el.dataset.id);
  if (!bill) return;
  const vendor = S.docs.vendors.find((row) => row.id === bill.vendor_id) || {};
  if (runTarget(vendor) !== "chrome" && !practiceCanFinish(S, bill, vendor)) {
    S.practiceHeld = [bill];
    S.error = practicePayText();
    render();
    return;
  }
  ensureSampleLogin();
  const login = S.docs.logins.find((row) => row.id === bill.login_id);
  if (!login) {
    S.error = "This bill has no saved login.";
    render();
    return;
  }
  const mode = runTarget(vendor);
  if (mode !== "chrome" && S.browserHealth === "down") {
    S.error = "Betty's browser is down. We'll retry; try again in a few minutes.";
    render();
    return;
  }
  const pin = await askPin();
  if (!pin) return;
  const prepared = await prepareLogin(login, vendor, mode === "chrome" ? "chrome" : "", pin);
  if (!prepared) return;
  if (prepared.browser_mode === "chrome") {
    const released = await releaseChromeLogin(login, pin);
    if (!released) return;
  }
  const started = await call("/api/runs/check", {
    method: "POST",
    body: {
      payment_pin: pin,
      bill_id: bill.id,
      vendor_id: bill.vendor_id || "",
      payment_fingerprint: await paymentFingerprint(vendor),
      invoice_number: bill.invoice_number,
      amount_cents: bill.amount_cents,
      payee: vendor.legal_name || "",
      vendor_site: vendorSite(vendor) || vendor.pay_site || vendor.website || "",
      status: bill.status,
      seed_day: companySeedDay(),
      login_id: bill.login_id || "",
      browser_mode: prepared.browser_mode,
      device_id: prepared.device_id,
      login: prepared.login,
      contact: contactForRun(vendor, S.docs.contacts),
      policy: policyExcerpt(S.docs.policies, bill, vendor),
    },
  });
  watchRun(started);
  render();
}

async function resolveHold(el, status) {
  const pin = await askPin();
  if (!pin) return;
  await call(`/api/runs/${encodeURIComponent(el.dataset.id)}/resolve`, {
    method: "POST",
    body: { payment_pin: pin, status },
  });
  await loadDesk();
  render();
}

function isZipBytes(raw) {
  return raw.length >= 4 && raw[0] === 0x50 && raw[1] === 0x4b && raw[2] === 0x03 && raw[3] === 0x04;
}

async function bytesOfBackup(file) {
  const raw = new Uint8Array(await file.arrayBuffer());
  if (isZipBytes(raw)) return raw;
  if (!S.bdk) throw new Error("The business key is not open yet.");
  return openBackup(S.bdk, raw);
}

function ownerPubs() {
  const pubs = [];
  const seen = new Set();
  const add = (key) => {
    const text = String(key || "").trim();
    if (!text || seen.has(text)) return;
    seen.add(text);
    pubs.push(text);
  };
  add(S.publicB64);
  if (S.me) add(S.me.public_key);
  for (const person of S.team || []) {
    if (person && person.role === "owner") add(person.public_key);
  }
  return pubs;
}

function peopleWhoCanHoldAKey() {
  return (S.team || []).filter((person) => {
    if (!person || person.role === "owner") return false;
    if (person.status !== "Active" && person.status !== "Accepted, needs the key") return false;
    return !!String(person.public_key || "").trim();
  });
}

async function openDrawerKey(drawer) {
  if (!drawer) return null;
  const wraps = drawer.wraps || [];
  const mine = S.me && S.me.member_id;
  const owner = S.me && (S.me.effective_role || S.me.role) === "owner";
  if (owner && S.odk) {
    const row = wraps.find((item) => item && item.holder === "owner");
    if (row) {
      try { return await openSealedKey(S.odk, row.iv, row.wrapped); } catch { /* a member wrap may still open */ }
    }
  }
  const row = wraps.find((item) => item && item.holder === mine);
  if (!row || !S.privateKey) return null;
  const pubs = ownerPubs();
  if (!pubs.length) return null;
  try {
    return await unwrapBdk(S.privateKey, pubs, row.wrapped);
  } catch {
    return null;
  }
}

async function openPaperKey(wraps, drawerKey) {
  const rows = wraps || [];
  if (drawerKey) {
    const sealed = rows.find((item) => item && item.holder === "drawer");
    if (sealed) {
      try { return await openSealedKey(drawerKey, sealed.iv, sealed.wrapped); } catch { /* the owner wrap may still open */ }
    }
  }
  const owned = rows.find((item) => item && item.holder === "owner");
  if (owned && S.privateKey) {
    const pubs = ownerPubs();
    if (pubs.length) {
      try { return await unwrapBdk(S.privateKey, pubs, owned.wrapped); } catch { /* a pin may still open this one paper */ }
    }
  }
  return openPinnedPaperKey(rows);
}

async function openPinnedPaperKey(rows) {
  const mine = S.me && (S.me.member_id || S.me.id);
  const pinned = (rows || []).find((item) => item && mine && item.holder === mine);
  if (!pinned || !S.privateKey) return null;
  const pubs = ownerPubs();
  if (!pubs.length) return null;
  try {
    return await unwrapBdk(S.privateKey, pubs, pinned.wrapped);
  } catch {
    return null;
  }
}

async function sealDrawerFor(drawerKey, people) {
  if (!S.odk || !S.privateKey) throw new Error("Open the company before changing a drawer.");
  const sealed = await sealKey(S.odk, drawerKey);
  const wraps = [{ holder: "owner", iv: sealed.iv, wrapped: sealed.ciphertext }];
  for (const person of people) {
    const packed = await wrapBdk(S.privateKey, await importPublic(person.public_key), drawerKey);
    wraps.push({ holder: person.id, iv: "cGFja2VkLWl2MTI=", wrapped: packed });
  }
  return wraps;
}

async function seedDrawers() {
  if (!S.odk) return;
  if (!S.drawerKeys) S.drawerKeys = {};
  for (const pair of FIRST_DRAWERS) {
    const id = pair[0];
    const label = pair[1];
    const key = await makeBdk();
    const sealed = await sealKey(S.odk, key);
    const name = await encryptJson(key, label);
    try {
      await call("/api/drawers", {
        method: "POST",
        body: {
          id,
          name_iv: name.iv,
          name_ct: name.ciphertext,
          wraps: [{ holder: "owner", iv: sealed.iv, wrapped: sealed.ciphertext }],
        },
      });
    } catch (error) {
      if (!error || error.status !== 409) throw error;
    }
    S.drawerKeys[id] = key;
  }
}

async function showDrawers(seed) {
  if (!S.drawerKeys) S.drawerKeys = {};
  const owner = S.me && (S.me.effective_role || S.me.role) === "owner";
  let row = await call("/api/drawers");
  let drawers = (row && row.drawers) || [];
  if (seed && owner && S.odk && drawers.length === 0) {
    await seedDrawers();
    row = await call("/api/drawers");
    drawers = (row && row.drawers) || [];
  }
  const shown = [];
  for (const drawer of drawers) {
    let key = S.drawerKeys[drawer.id] || null;
    if (!key) key = await openDrawerKey(drawer);
    if (key) S.drawerKeys[drawer.id] = key;
    let name = "";
    if (key && drawer.name_iv && drawer.name_ct) {
      try { name = await decryptJson(key, drawer.name_iv, drawer.name_ct); } catch { name = ""; }
    }
    if (typeof name !== "string") name = "";
    shown.push(Object.assign({}, drawer, { name }));
  }
  return shown;
}

function hurryStored(key) {
  try { return sessionStorage.getItem(key) === "1"; } catch { return false; }
}

function setHurryFlag(key, on) {
  try {
    if (on) sessionStorage.setItem(key, "1");
    else sessionStorage.removeItem(key);
  } catch { /* private mode keeps the choice on this page */ }
}

function hideShownCode() {
  if (codeTimer) clearTimeout(codeTimer);
  codeTimer = 0;
  S.codeShown = null;
}

function myMemberId() {
  return (S.me && (S.me.member_id || S.me.id)) || "";
}

function hurryPeople(el) {
  const form = el && el.closest ? el.closest("form") : null;
  const root = form || document;
  return Array.from(root.querySelectorAll('input[name="hurry-person"]:checked')).map((node) => node.value).filter(Boolean);
}

async function sealForPeople(key, people) {
  const wraps = [];
  for (const person of people) {
    const pub = String(person.public_key || "").trim();
    if (!person.id || !pub) continue;
    const packed = await wrapBdk(S.privateKey, await importPublic(pub), key);
    wraps.push({ holder: person.id, iv: "cGFja2VkLWl2MTI=", wrapped: packed });
  }
  return wraps;
}

async function seedHurryGroups() {
  if (!S.bdk) return;
  for (const pair of FIRST_GROUPS) {
    const name = await encryptJson(S.bdk, pair[1]);
    try {
      await call("/api/hurry/groups", {
        method: "POST",
        body: { id: pair[0], name_iv: name.iv, name_ct: name.ciphertext },
      });
    } catch (error) {
      if (!error || error.status !== 409) throw error;
    }
  }
}

function hurryFound(card) {
  const kind = card && card.target_kind;
  const id = card && card.target_id;
  if (kind === "contact") {
    const row = ((S.docs && S.docs.contacts) || []).find((item) => item && item.id === id);
    if (!row) return null;
    return {
      name: row.name || row.title || "",
      role: row.role || "",
      phone: row.phone || "",
      phone2: row.phone2 || "",
      hours: row.hours || "",
      fixes: row.fixes || "",
      notes: row.notes || row.details || "",
      policy_no: row.policy_no || "",
      claims_phone: row.claims_phone || "",
      end: row.end || "",
    };
  }
  if (kind === "vendor") {
    const row = ((S.docs && S.docs.vendors) || []).find((item) => item && item.id === id);
    if (!row) return null;
    return {
      name: row.legal_name || row.dba || row.name || "",
      phone: row.phone || "",
    };
  }
  if (kind === "paper") {
    const row = (S.paperCards || []).find((item) => item && item.id === id);
    if (!row) return null;
    const saved = row.card || {};
    return {
      name: row.name || saved.name || "",
      phone: saved.phone || "",
      phone2: saved.phone2 || "",
      hours: saved.hours || "",
      fixes: saved.fixes || "",
      notes: saved.note || "",
      policy_no: saved.policy_no || "",
      claims_phone: saved.claims_phone || "",
      end: saved.end || "",
      landlord: saved.landlord || "",
      person: saved.person || "",
    };
  }
  return null;
}

function paintHurryViews() {
  const owner = S.me && (S.me.effective_role || S.me.role) === "owner";
  S.hurryViews = (S.hurryCards || []).map((card) => Object.assign({}, card, {
    view: cardView(card, hurryFound(card), S.today || "", !!owner),
  }));
}

async function openCodeKey(wraps) {
  const rows = wraps || [];
  const owner = S.me && (S.me.effective_role || S.me.role) === "owner";
  if (owner && S.odk) {
    const row = rows.find((item) => item && item.holder === "owner");
    if (row) {
      try { return await openSealedKey(S.odk, row.iv, row.wrapped); } catch { /* the person's own wrap is separate */ }
    }
  }
  const mine = myMemberId();
  const row = rows.find((item) => item && mine && item.holder === mine);
  if (!row || !S.privateKey) return null;
  const pubs = ownerPubs();
  if (!pubs.length) return null;
  try { return await unwrapBdk(S.privateKey, pubs, row.wrapped); } catch { return null; }
}

async function namedCodes(rows) {
  const owner = S.me && (S.me.effective_role || S.me.role) === "owner";
  const out = [];
  for (const row of rows || []) {
    let key = null;
    try { key = await openCodeKey(row.wraps); } catch { key = null; }
    if (!key) {
      if (!owner) continue;
      const stale = (row.stale && row.stale.length) ? row.stale : ["closed"];
      out.push(Object.assign({}, row, { label: "", phone: "", key: null, stale }));
      continue;
    }
    let label = "";
    let phone = "";
    try {
      const opened = await decryptJson(key, row.label_iv, row.label_ct);
      label = typeof opened === "string" ? opened : "";
    } catch { label = ""; }
    try {
      const opened = await decryptJson(key, row.phone_iv, row.phone_ct);
      phone = typeof opened === "string" ? opened : "";
    } catch { phone = ""; }
    out.push(Object.assign({}, row, { label, phone, key }));
  }
  return out;
}

async function loadHurry(seed) {
  const owner = S.me && (S.me.effective_role || S.me.role) === "owner";
  let row = await call("/api/hurry");
  let groups = (row && row.groups) || [];
  if (seed && owner && S.bdk && groups.length === 0) {
    await seedHurryGroups();
    row = await call("/api/hurry");
    groups = (row && row.groups) || [];
  }
  const named = [];
  for (const group of groups) {
    let name = "";
    if (S.bdk && group.name_iv && group.name_ct) {
      try {
        const opened = await decryptJson(S.bdk, group.name_iv, group.name_ct);
        name = typeof opened === "string" ? opened : "";
      } catch { name = ""; }
    }
    named.push(Object.assign({}, group, { name }));
  }
  S.hurryGroups = named;
  S.hurryCards = (row && row.cards) || [];
  const codes = await call("/api/codes");
  S.hurryCodes = await namedCodes((codes && codes.codes) || []);
  paintHurryViews();
  S.hurryNav = !!owner || (S.hurryCards || []).length > 0 || (S.hurryCodes || []).length > 0;
  rebuildPaperIndex();
}

async function offerHurry() {
  await seedHurryGroups();
  S.hurryOffered = true;
  setHurryFlag("ab.hurryOffer", true);
  await loadHurry(false);
  render();
}

function skipHurry() {
  S.hurrySkipped = true;
  setHurryFlag("ab.hurrySkip", true);
  render();
}

function pinPaperOnHurry(el) {
  S.hurryPinPaper = (el && el.dataset && el.dataset.id) || "";
  S.hurryPinContact = "";
  if (location.hash === "#/hurry") render();
  else location.hash = "#/hurry";
}

function pinContactOnHurry(el) {
  S.hurryPinContact = (el && el.dataset && el.dataset.id) || "";
  S.hurryPinPaper = "";
  if (location.hash === "#/hurry") render();
  else location.hash = "#/hurry";
}

async function copyHurryPhone(el) {
  const phone = String((el && el.dataset && el.dataset.phone) || "");
  if (!phone || !navigator.clipboard || typeof navigator.clipboard.writeText !== "function") return;
  await navigator.clipboard.writeText(phone);
}

async function saveHurryCard(el) {
  const group = document.getElementById("hurry-group");
  const target = document.getElementById("hurry-target");
  const everyone = document.getElementById("hurry-everyone");
  const groupId = String((group && group.value) || "");
  const raw = String((target && target.value) || "");
  const split = raw.indexOf(":");
  if (!groupId || split < 1) {
    S.error = "Choose a group and what this card points at.";
    render();
    return;
  }
  const kind = raw.slice(0, split);
  const targetId = raw.slice(split + 1);
  const whole = !!(everyone && everyone.checked);
  const id = freshUploadId("card").replace(/-/g, "");
  await call("/api/hurry/cards", {
    method: "POST",
    body: {
      id,
      group_id: groupId,
      target_kind: kind,
      target_id: targetId,
      everyone: whole,
      people: whole ? [] : hurryPeople(el),
    },
  });
  S.hurryPinPaper = "";
  S.hurryPinContact = "";
  await loadHurry(false);
  render();
}

async function removeHurryCard(el) {
  const id = el && el.dataset && el.dataset.id;
  if (!id) return;
  await call(`/api/hurry/cards/${encodeURIComponent(id)}`, { method: "DELETE" });
  await loadHurry(false);
  render();
}

function hurryReaders(card) {
  const team = peopleWhoCanHoldAKey();
  if (card && card.everyone) return team;
  const wanted = new Set(card && card.people || []);
  return team.filter((person) => wanted.has(person.id));
}

async function pinHurryPaper(el) {
  const id = el && el.dataset && el.dataset.id;
  const card = (S.hurryCards || []).find((row) => row && row.id === id);
  if (!card || card.target_kind !== "paper") return;
  const paper = findPaper(card.target_id);
  if (!paper) {
    S.error = "This card needs a new paper";
    render();
    return;
  }
  if (!S.privateKey) throw new Error("Open the company before pinning a paper.");
  const readers = hurryReaders(card);
  const missing = (card.people || []).filter((memberId) => !readers.some((person) => person.id === memberId));
  if (!card.everyone && missing.length) {
    S.error = "That person needs a key before they can open this paper.";
    render();
    return;
  }
  const wraps = await sealForPeople(await paperKeyFor(paper), readers);
  if (!wraps.length) {
    S.error = "Pick a person who can hold a key.";
    render();
    return;
  }
  await call(`/api/hurry/cards/${encodeURIComponent(id)}/pin`, { method: "POST", body: { wraps } });
  await loadHurry(false);
  render();
}

async function unpinHurryPaper(el) {
  const id = el && el.dataset && el.dataset.id;
  if (!id) return;
  await call(`/api/hurry/cards/${encodeURIComponent(id)}/pin`, {
    method: "POST",
    body: { unpin: true, wraps: [] },
  });
  await loadHurry(false);
  render();
}

async function renameHurryGroup(el) {
  const id = el && el.dataset && el.dataset.id;
  if (!id || !S.bdk) return;
  const input = document.getElementById(`hurry-name-${id}`);
  const label = String((input && input.value) || "").trim().slice(0, 80);
  if (!label) {
    S.error = "Type a name for the group.";
    render();
    return;
  }
  const name = await encryptJson(S.bdk, label);
  await call(`/api/hurry/groups/${encodeURIComponent(id)}`, {
    method: "PUT",
    body: { name_iv: name.iv, name_ct: name.ciphertext },
  });
  await loadHurry(false);
  render();
}

async function moveHurryGroup(id, step) {
  const groups = S.hurryGroups || [];
  const shown = groupsToShow(groups, S.hurryViews || S.hurryCards, S.hurryCodes);
  const index = shown.findIndex((group) => group.id === id);
  const next = index + step;
  if (index < 0 || next < 0 || next >= shown.length) return;
  const order = shown.map((group) => group.id);
  const swap = order[index];
  order[index] = order[next];
  order[next] = swap;
  const hidden = groups.map((group) => group.id).filter((groupId) => order.indexOf(groupId) < 0);
  await call("/api/hurry/groups/order", { method: "POST", body: { ids: order.concat(hidden) } });
  await loadHurry(false);
  render();
}

async function removeHurryGroup(el) {
  const id = el && el.dataset && el.dataset.id;
  if (!id) return;
  await call(`/api/hurry/groups/${encodeURIComponent(id)}`, { method: "DELETE" });
  await loadHurry(false);
  render();
}

async function saveHurryCode(el) {
  const group = document.getElementById("hurry-code-group");
  const labelNode = document.getElementById("hurry-code-label");
  const phoneNode = document.getElementById("hurry-code-phone");
  const secretNode = document.getElementById("hurry-code");
  const groupId = String((group && group.value) || "");
  const label = String((labelNode && labelNode.value) || "").trim().slice(0, 80);
  const phone = String((phoneNode && phoneNode.value) || "").trim().slice(0, 40);
  const secret = keptCode(secretNode && secretNode.value);
  if (!groupId || !label || !secret) {
    S.error = "Type a label and the code.";
    render();
    return;
  }
  if (!S.odk || !S.privateKey) throw new Error("Open the company before saving a code.");
  const picked = new Set(hurryPeople(el));
  const readers = peopleWhoCanHoldAKey().filter((person) => picked.has(person.id));
  if (picked.size && readers.length < picked.size) {
    S.error = "That person needs a key before they can open this code.";
    render();
    return;
  }
  const codeKey = await makeBdk();
  const labelCt = await encryptJson(codeKey, label);
  const phoneCt = await encryptJson(codeKey, phone);
  const lockCt = await encryptJson(codeKey, secret);
  const sealed = await sealKey(S.odk, codeKey);
  const wraps = [{ holder: "owner", iv: sealed.iv, wrapped: sealed.ciphertext }].concat(await sealForPeople(codeKey, readers));
  await call("/api/codes", {
    method: "POST",
    body: {
      id: freshUploadId("code").replace(/-/g, ""),
      group_id: groupId,
      label_iv: labelCt.iv,
      label_ct: labelCt.ciphertext,
      phone_iv: phoneCt.iv,
      phone_ct: phoneCt.ciphertext,
      lock_iv: lockCt.iv,
      lock_ct: lockCt.ciphertext,
      everyone: false,
      people: readers.map((person) => person.id),
      wraps,
    },
  });
  if (secretNode) secretNode.value = "";
  await loadHurry(false);
  render();
}

async function removeHurryCode(el) {
  const id = el && el.dataset && el.dataset.id;
  if (!id) return;
  if (S.codeShown && S.codeShown.id === id) hideShownCode();
  await call(`/api/codes/${encodeURIComponent(id)}`, { method: "DELETE" });
  await loadHurry(false);
  render();
}

function hideHurryCode() {
  hideShownCode();
  render();
}

async function showHurryCode(el) {
  const id = el && el.dataset && el.dataset.id;
  const row = (S.hurryCodes || []).find((item) => item && item.id === id);
  if (!row || !row.key) return;
  const pin = await askPin();
  if (!pin) return;
  const opened = await call(`/api/codes/${encodeURIComponent(id)}/show`, {
    method: "POST",
    body: { payment_pin: pin },
  });
  const text = await decryptJson(row.key, opened.lock_iv, opened.lock_ct);
  const shown = keptCode(text);
  if (typeof shown !== "string" || !shown) {
    hideShownCode();
    render();
    return;
  }
  hideShownCode();
  S.codeShown = { id, text: shown };
  codeTimer = setTimeout(() => {
    if (S.codeShown && S.codeShown.id === id) {
      S.codeShown = null;
      if (S.page === "hurry") render();
    }
  }, SHOW_MS);
  try { rememberActivity(await call("/api/activity")); } catch { /* the code still hides on its own */ }
  render();
}

function printHurryWall() {
  const tick = document.getElementById("hurry-print-policy");
  const lines = wallLines(S.hurryViews || [], !!(tick && tick.checked));
  const root = document.getElementById("print-root");
  if (!root) return;
  root.className = "";
  root.replaceChildren();
  const title = document.createElement("h1");
  title.textContent = "In a hurry";
  root.append(title);
  for (const line of lines) {
    const node = document.createElement("p");
    node.textContent = line;
    root.append(node);
  }
  if (typeof window.print === "function") window.print();
}

function bindPaperDrop(root) {
  const zone = root && root.querySelector("[data-paper-drop]");
  if (!zone) return;
  zone.addEventListener("dragover", (event) => { event.preventDefault(); });
  zone.addEventListener("drop", (event) => {
    event.preventDefault();
    rememberPaperFiles(event.dataTransfer && event.dataTransfer.files);
  });
}

function readPaperField(id) {
  const node = document.getElementById(id);
  return node ? String(node.value || "") : null;
}

function paperRemindFrom(selectId, dateId) {
  const pick = readPaperField(selectId);
  if (pick === null) return null;
  const on = String(readPaperField(dateId) || "").slice(0, 20);
  if (pick === "date") return { remind: "", remind_on: on };
  if (["90", "60", "30", "7", "3", "1"].includes(pick)) return { remind: pick, remind_on: "" };
  return { remind: "", remind_on: "" };
}

function rememberPaperForm() {
  const name = readPaperField("paper-name");
  if (name !== null) S.paperName = name;
  const drawer = readPaperField("paper-drawer");
  if (drawer !== null) S.paperDrawer = drawer;
  const tags = readPaperField("paper-tags");
  if (tags !== null) S.paperTags = tags;
  const date = readPaperField("paper-date");
  if (date !== null) S.paperDate = date;
  const end = readPaperField("paper-end");
  if (end !== null) S.paperEnd = end;
  const answer = readPaperField("paper-answer");
  if (answer !== null) S.paperAnswer = answer;
  const remind = paperRemindFrom("paper-remind", "paper-remind-on");
  if (remind) {
    S.paperRemind = remind.remind;
    S.paperRemindOn = remind.remind_on;
  }
  const person = readPaperField("paper-person");
  if (person !== null) S.paperPerson = person;
  const note = readPaperField("paper-note");
  if (note !== null) S.paperNote = note;
  const phone = readPaperField("paper-phone");
  if (phone !== null) S.paperPhone = phone;
  const phone2 = readPaperField("paper-phone2");
  if (phone2 !== null) S.paperPhone2 = phone2;
  const hours = readPaperField("paper-hours");
  if (hours !== null) S.paperHours = hours;
  const fixes = readPaperField("paper-fixes");
  if (fixes !== null) S.paperFixes = fixes;
  const policy = readPaperField("paper-policy");
  if (policy !== null) S.paperPolicy = policy;
  const claims = readPaperField("paper-claims");
  if (claims !== null) S.paperClaims = claims;
  const landlord = readPaperField("paper-landlord");
  if (landlord !== null) S.paperLandlord = landlord;
}

function paperFileKey(file) {
  return `${file && file.name}:${file && file.size}:${file && file.lastModified}`;
}

function addPaperFiles(list) {
  const files = Array.from(list || []).filter(Boolean);
  if (!files.length) return false;
  const have = new Set((S.paperFiles || []).map(paperFileKey));
  const fresh = files.filter((file) => !have.has(paperFileKey(file)));
  if (!fresh.length) return false;
  if (!String(S.paperName || "").trim()) {
    S.paperName = String(fresh[0].name || "").replace(/\.[^.]+$/, "").slice(0, 120);
  }
  S.paperFiles = (S.paperFiles || []).concat(fresh);
  S.paperHold = null;
  return true;
}

function paperChoiceKept(el) {
  if (!el || !el.dataset || el.dataset.action !== "paper-files" || !el.files || !el.files.length) return false;
  const have = new Set((S.paperFiles || []).map(paperFileKey));
  return Array.from(el.files).every((file) => have.has(paperFileKey(file)));
}

// The last file each field has handed over. A field that still holds another one has not been read.
const fileHanded = new WeakMap();
const fileWatched = new WeakSet();

/** A redraw removes the field. What was chosen in it goes to its own handler first. */
function handOverChosenFiles(root) {
  for (const input of root.querySelectorAll('input[type="file"]')) {
    const first = input.files && input.files[0];
    if (!first || fileHanded.get(input) === first) continue;
    input.dispatchEvent(new Event("change", { bubbles: true }));
  }
}

/** The page was drawn again while the file window was open. The choice belongs to the same field on the page now. */
function moveChosenFiles(input) {
  if (input.isConnected || !input.files || !input.files.length) return;
  // The browser can tell twice about one choice.
  if (fileHanded.get(input) === input.files[0]) return;
  fileHanded.set(input, input.files[0]);
  const key = input.form ? formKeepKey(input.form) : "";
  const same = [...document.querySelectorAll('input[type="file"]')]
    .find((el) => el.outerHTML === input.outerHTML && (el.form ? formKeepKey(el.form) : "") === key);
  if (same) {
    same.files = input.files;
    same.dispatchEvent(new Event("change", { bubbles: true }));
    return;
  }
  S.error = "Choose the file again.";
  render();
}

function watchChosenFiles() {
  const field = (event) => {
    const el = event.target;
    return el && el.tagName === "INPUT" && el.type === "file" ? el : null;
  };
  document.addEventListener("change", (event) => {
    const el = field(event);
    if (el && el.files && el.files[0]) fileHanded.set(el, el.files[0]);
  }, true);
}

/** A field that has left the page tells nobody but itself. Each one is watched from the moment it is drawn. */
function watchFileFields(root) {
  for (const input of root.querySelectorAll('input[type="file"]')) {
    if (fileWatched.has(input)) continue;
    fileWatched.add(input);
    input.addEventListener("change", () => moveChosenFiles(input));
  }
}

function rememberPaperFiles(list) {
  const files = Array.from(list || []);
  if (!files.length) return;
  rememberPaperForm();
  if (addPaperFiles(files)) render();
}

function findPaper(id) {
  const cards = S.paperCards || [];
  const copies = [];
  for (const row of cards) {
    for (const copy of (row && row.copies) || []) copies.push(copy);
  }
  return cards.concat(copies, S.paperDeleted || []).find((row) => row && row.id === id) || null;
}

async function namedPapers(cards) {
  const out = [];
  for (const row of cards || []) {
    const drawerKey = S.drawerKeys && S.drawerKeys[row.drawer_id];
    let key = null;
    try { key = await openPaperKey(row.wraps, drawerKey); } catch { key = null; }
    let card = {};
    const piece = row.pieces && row.pieces[0];
    if (key && piece) {
      try {
        const opened = await decryptJson(key, piece.iv, piece.ciphertext);
        if (opened && typeof opened === "object") card = opened;
      } catch { card = {}; }
    }
    const name = typeof card.name === "string" && card.name ? card.name : "Paper";
    const named = Object.assign({}, row, { name, card });
    if (Array.isArray(row.copies)) named.copies = await namedPapers(row.copies);
    out.push(named);
  }
  return out;
}

async function paperKeyFor(row) {
  const drawerKey = row && S.drawerKeys && S.drawerKeys[row.drawer_id];
  const key = await openPaperKey((row && row.wraps) || [], drawerKey);
  if (!key) throw new Error("This paper could not be opened.");
  return key;
}

async function loadPaperBytes(row) {
  if (row && row.sample) {
    const bytes = demoBytes(row.id);
    if (!S.paperBytes) S.paperBytes = {};
    S.paperBytes[row.id] = bytes;
    return bytes;
  }
  if (S.paperBytes && S.paperBytes[row.id]) return S.paperBytes[row.id];
  const key = await paperKeyFor(row);
  const progress = await call(`/api/papers/${encodeURIComponent(row.id)}/progress`);
  const nums = (progress.pieces && progress.pieces.content) || [];
  const chunks = [];
  for (const n of nums) {
    const piece = await call(`/api/papers/${encodeURIComponent(row.id)}/content?piece=content&n=${n}`);
    chunks.push(await decryptBytes(key, piece.iv, piece.ciphertext));
  }
  let length = 0;
  for (const chunk of chunks) length += chunk.length;
  const out = new Uint8Array(length);
  let at = 0;
  for (const chunk of chunks) {
    out.set(chunk, at);
    at += chunk.length;
  }
  if (!S.paperBytes) S.paperBytes = {};
  S.paperBytes[row.id] = out;
  return out;
}

function savePaperFile(bytes, name) {
  const blob = new Blob([bytes], { type: "application/octet-stream" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = String(name || "paper").replace(/[\\/]/g, "").slice(0, 120) || "paper";
  link.click();
  URL.revokeObjectURL(url);
}

async function openSavedPaper(el) {
  const row = findPaper(el && el.dataset && el.dataset.id);
  if (!row) return;
  const page = Number(el && el.dataset && el.dataset.page) || 1;
  if (S.page !== "papers") {
    S.page = "papers";
    if (location.hash !== "#/papers") history.pushState(null, "", "#/papers");
  }
  await loadPaperBytes(row);
  S.paperOpenId = row.id;
  S.paperPage = page;
  render();
  if (S.paperShown) await S.paperShown;
}

async function openPaperHit(el) {
  const href = el && el.dataset && el.dataset.href;
  if (href && String(href).startsWith("#/")) {
    location.hash = href;
    return;
  }
  const id = el && el.dataset && el.dataset.id;
  if (id && String(id).indexOf(":") !== -1) return;
  await openSavedPaper(el);
}

async function downloadPaper(el) {
  const row = findPaper(el && el.dataset && el.dataset.id);
  if (!row) return;
  const bytes = await loadPaperBytes(row);
  const ext = row.kind ? "." + row.kind : "";
  const name = row.name && String(row.name).includes(".") ? row.name : (row.name || "paper") + ext;
  savePaperFile(bytes, name);
}

async function printPaper(el) {
  await openSavedPaper(el);
  if (typeof window.print === "function") window.print();
}

async function sealPaperWraps(paperKey, drawerId) {
  const pub = S.publicB64 || (S.me && S.me.public_key) || "";
  if (!S.privateKey || !pub) throw new Error("Open the company before saving a paper.");
  const packed = await wrapBdk(S.privateKey, await importPublic(pub), paperKey);
  const wraps = [ownerWrap(packed)];
  const drawerKey = S.drawerKeys && S.drawerKeys[drawerId];
  if (drawerKey) {
    const sealed = await sealKey(drawerKey, paperKey);
    wraps.push({ holder: "drawer", iv: sealed.iv, wrapped: sealed.ciphertext });
  }
  return wraps;
}

function paperToken(name, drawer) {
  const files = (S.paperFiles || []).map((file) => `${file.name}:${file.size}:${file.lastModified}`).join("|");
  return files + "|" + name + "|" + drawer + "|" + (S.paperReplace || "");
}

async function putPaperPieces(paperId, part, pieces) {
  const progress = await call(`/api/papers/${encodeURIComponent(paperId)}/progress`);
  const have = new Set((progress.pieces && progress.pieces[part]) || []);
  for (let n = 0; n < pieces.length; n += 1) {
    if (have.has(n)) continue;
    S.paperProgress = `Saving the paper, ${n + 1} of ${pieces.length}`;
    const node = document.getElementById("paper-progress");
    if (node) node.textContent = S.paperProgress;
    await call(`/api/papers/${encodeURIComponent(paperId)}/pieces/${part}/${n}`, {
      method: "PUT",
      body: pieces[n],
    });
  }
}

function demoDesk() {
  return !!(S.config && S.config.mode === "demo");
}

function demoBlocked() {
  if (!demoDesk()) return false;
  S.error = DEMO_LINE;
  render();
  return true;
}

async function savePaper() {
  if (demoBlocked()) return;
  rememberPaperForm();
  const name = String(S.paperName || "").trim().slice(0, 120);
  const drawerField = document.getElementById("paper-drawer");
  const drawer = String(S.paperDrawer || (drawerField && drawerField.value) || "");
  if (!name) {
    S.error = "Type a name for the paper.";
    render();
    return;
  }
  if (!drawer) {
    S.error = "Choose a drawer.";
    render();
    return;
  }
  const token = paperToken(name, drawer);
  let hold = S.paperHold && S.paperHold.token === token ? S.paperHold : null;
  if (!hold) {
    if (!(S.paperFiles || []).length) {
      S.error = "Choose a file.";
      render();
      return;
    }
    const packed = await packFiles(S.paperFiles);
    const paperKey = await makeBdk();
    const wraps = await sealPaperWraps(paperKey, drawer);
    const tags = String(S.paperTags || "").split(",").map((item) => item.trim()).filter(Boolean).slice(0, 12);
    const card = await encryptJson(paperKey, {
      name,
      drawer,
      tags,
      date: String(S.paperDate || "").slice(0, 20),
      end: String(S.paperEnd || "").slice(0, 20),
      answer: String(S.paperAnswer || "").slice(0, 20),
      remind: ["90", "60", "30", "7", "3", "1"].includes(String(S.paperRemind || "")) ? String(S.paperRemind) : "",
      remind_on: String(S.paperRemindOn || "").slice(0, 20),
      person: String(S.paperPerson || "").slice(0, 80),
      note: String(S.paperNote || "").slice(0, 500),
      phone: String(S.paperPhone || "").slice(0, 40),
      phone2: String(S.paperPhone2 || "").slice(0, 40),
      hours: String(S.paperHours || "").slice(0, 80),
      fixes: String(S.paperFixes || "").slice(0, 80),
      policy_no: String(S.paperPolicy || "").slice(0, 80),
      claims_phone: String(S.paperClaims || "").slice(0, 40),
      landlord: String(S.paperLandlord || "").slice(0, 80),
      size: packed.bytes.length,
      kind: packed.type,
    });
    const text = await encryptJson(paperKey, "");
    const content = [];
    for (const chunk of contentPieces(packed.bytes)) content.push(await encryptBytes(paperKey, chunk));
    hold = {
      token,
      id: "",
      size: packed.bytes.length,
      type: packed.type,
      wraps,
      card,
      text,
      content,
      replaces: S.paperReplace || "",
    };
    S.paperHold = hold;
  }
  if (!hold.id) {
    const paperId = freshUploadId("paper");
    const body = {
      id: paperId,
      drawer_id: drawer,
      size: hold.size,
      kind: hold.type,
      wraps: hold.wraps,
    };
    if (hold.replaces) body.replaces = hold.replaces;
    await call("/api/papers", { method: "POST", body });
    hold.id = paperId;
    try { sessionStorage.setItem("ab.paperAdd", paperId); } catch { /* private mode */ }
  }
  const progress = await call(`/api/papers/${encodeURIComponent(hold.id)}/progress`);
  if (progress.status === "open") {
    await putPaperPieces(hold.id, "card", [hold.card]);
    await putPaperPieces(hold.id, "text", [hold.text]);
    await putPaperPieces(hold.id, "content", hold.content);
    await call(`/api/papers/${encodeURIComponent(hold.id)}/finish`, { method: "POST", body: {} });
  }
  try { sessionStorage.removeItem("ab.paperAdd"); } catch { /* private mode */ }
  S.paperHold = null;
  S.paperFiles = [];
  S.paperReplace = "";
  S.paperName = "";
  S.paperProgress = "";
  const sentLetter = S.paperLetterId;
  if (sentLetter) await forgetLetter(sentLetter);
  S.papersLoaded = false;
  if (S.page === "papers") {
    S.papersLoaded = true;
    await reloadPapers();
  }
}

async function moveSavedPaper(el) {
  if (demoBlocked()) return;
  const id = el && el.dataset && el.dataset.id;
  const select = document.getElementById("paper-move-drawer");
  const drawer = select ? String(select.value || "") : "";
  const row = findPaper(id);
  if (!row || !drawer) return;
  const key = await paperKeyFor(row);
  const wraps = await sealPaperWraps(key, drawer);
  await call(`/api/papers/${encodeURIComponent(id)}/move`, {
    method: "POST",
    body: { drawer_id: drawer, wraps },
  });
  S.paperMoveId = "";
  if (S.paperBytes) delete S.paperBytes[id];
  await reloadPapers();
}

async function renameSavedPaper(el) {
  if (demoBlocked()) return;
  const id = el && el.dataset && el.dataset.id;
  const input = document.getElementById("paper-rename");
  const name = String((input && input.value) || "").trim().slice(0, 120);
  if (!name) {
    S.error = "Type a name for the paper.";
    render();
    return;
  }
  const row = findPaper(id);
  if (!row) return;
  const key = await paperKeyFor(row);
  const card = Object.assign({}, row.card || {}, { name });
  const end = readPaperField("paper-rename-end");
  if (end !== null) card.end = end.slice(0, 20);
  const answer = readPaperField("paper-rename-answer");
  if (answer !== null) card.answer = answer.slice(0, 20);
  const remind = paperRemindFrom("paper-rename-remind", "paper-rename-remind-on");
  if (remind) {
    card.remind = remind.remind;
    card.remind_on = remind.remind_on;
  }
  const sealed = await encryptJson(key, card);
  await call(`/api/papers/${encodeURIComponent(id)}/card`, {
    method: "PUT",
    body: { iv: sealed.iv, ciphertext: sealed.ciphertext },
  });
  S.paperRenameId = "";
  await reloadPapers();
}

async function makePaperCurrent(el) {
  if (demoBlocked()) return;
  const id = el && el.dataset && el.dataset.id;
  if (!id) return;
  const row = findPaper(id);
  if (!row) return;
  const key = await paperKeyFor(row);
  const wraps = await sealPaperWraps(key, row.drawer_id || "");
  await call(`/api/papers/${encodeURIComponent(id)}/current`, { method: "POST", body: { wraps } });
  if (S.paperBytes) delete S.paperBytes[id];
  await reloadPapers();
}

async function putPaperBack(el) {
  if (demoBlocked()) return;
  const id = el && el.dataset && el.dataset.id;
  if (!id) return;
  const row = findPaper(id);
  if (!row) return;
  const line = el.closest("li");
  const select = line ? line.querySelector("[data-paper-back]") : null;
  const drawer = select ? String(select.value || "") : String(row.drawer_id || "");
  const key = await paperKeyFor(row);
  const wraps = await sealPaperWraps(key, drawer);
  const body = { wraps };
  if (select) body.drawer_id = drawer;
  await call(`/api/papers/${encodeURIComponent(id)}/putback`, { method: "POST", body });
  if (S.paperBytes) delete S.paperBytes[id];
  if (S.paperOpenId === id) S.paperOpenId = "";
  await reloadPapers();
}

async function deleteSavedPaper(el) {
  if (demoBlocked()) return;
  const id = el && el.dataset && el.dataset.id;
  if (!id) return;
  const pin = await askPin();
  if (!pin) return;
  await call(`/api/papers/${encodeURIComponent(id)}`, { method: "DELETE", body: { payment_pin: pin } });
  if (S.paperBytes) delete S.paperBytes[id];
  if (S.paperOpenId === id) S.paperOpenId = "";
  await reloadPapers();
}

function paperEntryFromRow(row) {
  const drawer = (S.drawers || []).find((item) => item.id === row.drawer_id);
  return paperEntry({
    id: row.id,
    card: row.card || {},
    drawerId: row.drawer_id || "",
    drawerName: (drawer && drawer.name) || "",
    read: row.read,
  });
}

function rebuildPaperIndex() {
  const entries = [];
  for (const row of S.paperCards || []) entries.push(paperEntryFromRow(row));
  for (const entry of contactEntries((S.docs && S.docs.contacts) || [])) entries.push(entry);
  for (const entry of vendorEntries((S.docs && S.docs.vendors) || [])) entries.push(entry);
  for (const entry of policyEntries((S.docs && S.docs.policies) || [])) entries.push(entry);
  for (const code of S.hurryCodes || []) {
    const label = String((code && code.label) || "").slice(0, 80);
    if (!code || !code.id || !label) continue;
    entries.push({
      id: `code:${String(code.id).slice(0, 80)}`,
      kind: "code",
      group: "In a hurry",
      name: label,
      drawer: "In a hurry",
      drawerId: "",
      date: "",
      end: "",
      person: "",
      note: "",
      tags: [],
      words: "",
      hard: false,
      read: false,
      dates: [],
      who: [],
      pages: [{ text: label }],
      href: "#/hurry",
    });
  }
  const index = new PaperIndex();
  for (const entry of entries) {
    if (entry && entry.id) index.add(entry);
  }
  if (paperIndex) paperIndex.clear();
  paperIndex = index;
  S.paperEntries = entries;
}

function indexOnePaper(row) {
  const entry = paperEntryFromRow(row);
  if (!paperIndex) paperIndex = new PaperIndex();
  paperIndex.add(entry);
  const list = S.paperEntries || [];
  const at = list.findIndex((item) => item.id === entry.id);
  if (at >= 0) list[at] = entry;
  else list.push(entry);
  S.paperEntries = list;
}

function paperFilters() {
  return {
    drawer: S.paperDrawerFilter || "",
    year: S.paperYearFilter || "",
    person: S.paperPersonFilter || "",
    soon: !!S.paperSoon,
    hard: !!S.paperHard,
  };
}

function paintPaperHits() {
  const box = document.getElementById("paper-hits");
  if (!box) return;
  box.replaceChildren();
  const query = String(S.paperQuery || "");
  if (!query.trim() || !paperIndex) return;
  const allowed = new Set(applyFilters(S.paperEntries || [], paperFilters(), S.today || "").map((entry) => entry.id));
  const found = paperIndex.search(query, { only: (paper) => paper && allowed.has(paper.id) });
  for (const hit of found.results || []) {
    const view = hitView(hit, hit.paper);
    const row = document.createElement("p");
    const button = document.createElement("button");
    button.type = "button";
    button.className = "btn ghost";
    button.dataset.action = "paper-hit";
    button.dataset.id = view.id;
    button.dataset.page = String(view.page || 1);
    if (view.href && String(view.href).startsWith("#/")) button.dataset.href = view.href;
    button.textContent = [view.name, view.drawer, view.date].filter(Boolean).join(" · ") || "Paper";
    row.append(button);
    if (view.line) {
      const line = document.createElement("span");
      line.textContent = ` ${view.line}`;
      row.append(line);
    }
    box.append(row);
  }
}

function bindPaperFind(root) {
  if (!root) return;
  const input = root.querySelector("#paper-find");
  if (input) {
    input.addEventListener("input", () => {
      S.paperQuery = input.value;
      paintPaperHits();
    });
  }
  const apply = () => {
    const drawer = root.querySelector("#paper-filter-drawer");
    const year = root.querySelector("#paper-filter-year");
    const person = root.querySelector("#paper-filter-person");
    const soon = root.querySelector("#paper-filter-soon");
    const hard = root.querySelector("#paper-filter-hard");
    S.paperDrawerFilter = drawer ? drawer.value : "";
    S.paperYearFilter = year ? year.value : "";
    S.paperPersonFilter = person ? person.value : "";
    S.paperSoon = !!(soon && soon.checked);
    S.paperHard = !!(hard && hard.checked);
    paintPaperHits();
  };
  for (const id of ["#paper-filter-drawer", "#paper-filter-year", "#paper-filter-person", "#paper-filter-soon", "#paper-filter-hard"]) {
    const node = root.querySelector(id);
    if (node) node.addEventListener("change", apply);
  }
}

function printPaperList() {
  const lines = printableLines(applyFilters(S.paperEntries || [], paperFilters(), S.today || ""));
  const root = document.getElementById("print-root");
  if (!root) return;
  root.className = "";
  root.replaceChildren();
  const title = document.createElement("h1");
  title.textContent = "Papers";
  root.append(title);
  for (const line of lines) {
    const node = document.createElement("p");
    node.textContent = line;
    root.append(node);
  }
  if (typeof window.print === "function") window.print();
}

async function openPaperRead(row, textRow) {
  const piece = textRow && textRow.pieces && textRow.pieces[0];
  let read = emptyRead();
  try {
    const key = piece || (textRow && textRow.note) ? await paperKeyFor(row) : null;
    if (key && piece) read = parseRead(await decryptJson(key, piece.iv, piece.ciphertext));
    const note = textRow && textRow.note;
    if (key && note) {
      const added = parseRead(await decryptJson(key, note.iv, note.ciphertext));
      if (added.words) read.words = added.words;
      if (added.hard) read.hard = true;
      if (added.answered) read.answered = true;
    }
  } catch {
    return emptyRead();
  }
  return read;
}

async function storePaperRead(row, record, beside) {
  if (demoDesk() || (row && row.sample)) return;
  const key = await paperKeyFor(row);
  const sealed = await encryptJson(key, packRead(record));
  const body = beside
    ? { iv: sealed.iv, ciphertext: sealed.ciphertext, beside: true }
    : { iv: sealed.iv, ciphertext: sealed.ciphertext };
  await call(`/api/papers/${encodeURIComponent(row.id)}/text`, {
    method: "PUT",
    body,
  });
}

async function savePaperWords(el) {
  if (demoBlocked()) return;
  const id = el && el.dataset && el.dataset.id;
  const row = findPaper(id);
  if (!row) return;
  const field = document.querySelector(`[data-paper-words="${id}"]`);
  const words = String((field && field.value) || "").trim().slice(0, 500);
  const prior = parseRead(row.read);
  const next = { ...prior, v: 1, words, hard: true, read: prior.read === true };
  await storePaperRead(row, next, true);
  row.read = next;
  indexOnePaper(row);
  render();
}

async function readPapersInBackground() {
  stopPaperReads();
  const stop = new AbortController();
  paperReadStop = stop;
  for (const row of (S.paperCards || []).slice()) {
    if (stop.signal.aborted || S.page !== "papers") return;
    const saved = parseRead(row.read);
    if (saved.read && saved.total > 0 && saved.done >= saved.total) continue;
    let bytes = null;
    try { bytes = await loadPaperBytes(row); } catch { bytes = null; }
    if (stop.signal.aborted || S.page !== "papers") return;
    if (!bytes) continue;
    let result = null;
    try {
      result = await readPaper(bytes, row.name || "paper", {
        done: resumePages(saved),
        signal: stop.signal,
        onProgress: ({ page, pages }) => {
          const line = readingLine(page, pages);
          if (!line || stop.signal.aborted) return;
          S.paperReading = line;
          const node = document.getElementById("paper-progress");
          if (node) node.textContent = line;
        },
        onPage: async (page, count, total) => {
          if (stop.signal.aborted) return;
          const prior = parseRead(row.read);
          const pages = prior.pages.slice();
          pages[count - 1] = {
            text: String((page && page.text) || ""),
            how: String((page && page.how) || ""),
            sure: Number(page && page.sure) || 0,
            hard: Boolean(page && page.hard),
          };
          row.read = {
            v: 1,
            done: count,
            total,
            hard: prior.hard || Boolean(page && page.hard),
            words: prior.words,
            pages,
            read: false,
            answered: prior.answered === true,
          };
          try { await storePaperRead(row, row.read); } catch { /* this visit still has the pages */ }
          indexOnePaper(row);
          paintPaperHits();
        },
      });
    } catch (error) {
      if (stop.signal.aborted || (error && error.name === "AbortError")) return;
      continue;
    }
    if (stop.signal.aborted || !result) continue;
    const prior = parseRead(row.read);
    const finished = {
      v: 1,
      done: (result.pages || []).length,
      total: result.count || (result.pages || []).length,
      hard: Boolean(result.hard),
      words: prior.words,
      pages: (result.pages || []).map((page) => ({
        text: String((page && page.text) || ""),
        how: String((page && page.how) || ""),
        sure: Number(page && page.sure) || 0,
        hard: Boolean(page && page.hard),
      })),
      read: true,
      answered: prior.answered === true,
    };
    row.read = finished;
    try { await storePaperRead(row, finished); } catch { /* the index still holds this visit */ }
    indexOnePaper(row);
    if (S.paperBytes && S.paperOpenId !== row.id) delete S.paperBytes[row.id];
    S.paperReading = "";
    const owner = S.me && (S.me.effective_role || S.me.role) === "owner";
    let suggest = false;
    if (owner && !S.paperSuggest) {
      const found = suggestDate((finished.pages || []).map((page) => page.text).join("\n"));
      const card = row.card || {};
      if (found && !card.end && !card.answer) {
        S.paperSuggest = { id: row.id, date: found.date, line: found.line };
        suggest = true;
      }
    }
    if ((finished.hard || suggest) && S.page === "papers") render();
    else paintPaperHits();
  }
  if (paperReadStop === stop) {
    paperReadStop = null;
    S.paperReading = "";
    const node = document.getElementById("paper-progress");
    if (node && node.textContent.indexOf("Reading page ") === 0) node.textContent = "";
  }
}

async function markPaperAnswered(el) {
  const id = el && el.dataset && el.dataset.id;
  const row = findPaper(id);
  if (!row) return;
  const prior = parseRead(row.read);
  const next = { ...prior, v: 1, answered: true };
  await storePaperRead(row, next, true);
  row.read = next;
  indexOnePaper(row);
  publishReminders().catch(() => {});
  render();
}

async function acceptPaperDate(el) {
  const id = el && el.dataset && el.dataset.id;
  const hint = S.paperSuggest;
  const owner = S.me && (S.me.effective_role || S.me.role) === "owner";
  if (!owner || !hint || hint.id !== id) return;
  const row = findPaper(id);
  if (!row) return;
  const key = await paperKeyFor(row);
  const card = Object.assign({}, row.card || {});
  if (/answer/i.test(String(hint.line || ""))) card.answer = hint.date;
  else card.end = hint.date;
  const sealed = await encryptJson(key, card);
  await call(`/api/papers/${encodeURIComponent(id)}/card`, {
    method: "PUT",
    body: { iv: sealed.iv, ciphertext: sealed.ciphertext },
  });
  S.paperSuggest = null;
  await reloadPapers();
}

function declinePaperDate(el) {
  const id = el && el.dataset && el.dataset.id;
  if (S.paperSuggest && (!id || S.paperSuggest.id === id)) S.paperSuggest = null;
  render();
}

async function fillPaperCards() {
  if (demoDesk()) {
    S.drawers = demoDrawerRows();
    S.paperCards = demoPaperRows();
    S.paperText = [];
    S.paperNav = true;
    rebuildPaperIndex();
    return;
  }
  const box = await loadCabinet(call);
  S.drawers = await showDrawers(S.page === "papers");
  S.paperCards = await namedPapers(box.cards || []);
  const textRows = new Map((box.text || []).map((row) => [row.id, row]));
  for (const row of S.paperCards) row.read = await openPaperRead(row, textRows.get(row.id));
  S.paperText = box.text || [];
  const owner = S.me && (S.me.effective_role || S.me.role) === "owner";
  S.paperNav = owner || (S.drawers || []).length > 0;
  rebuildPaperIndex();
}

async function reloadPapers() {
  const owner = S.me && (S.me.effective_role || S.me.role) === "owner";
  await fillPaperCards();
  if (demoDesk()) {
    S.paperMoves = false;
    S.paperUsage = "";
    S.paperDeleted = [];
    if (S.page === "papers") render();
    publishReminders().catch(() => {});
    return;
  }
  if (S.page === "papers") {
    S.paperMoves = owner && filesToMove(S.docs).length > 0;
    if (owner) {
      try {
        const used = await call("/api/papers/usage");
        S.paperUsage = usageSentence(used && used.used, used && used.cap);
      } catch { S.paperUsage = ""; }
      try {
        const deleted = await call("/api/papers/deleted");
        S.paperDeleted = await namedPapers((deleted && deleted.papers) || []);
      } catch { S.paperDeleted = []; }
    } else {
      S.paperUsage = "";
      S.paperDeleted = [];
    }
    const live = new Set();
    for (const row of (S.paperCards || []).concat(S.paperDeleted || [])) {
      if (row && row.id) live.add(row.id);
      for (const copy of (row && row.copies) || []) {
        if (copy && copy.id) live.add(copy.id);
      }
    }
    if (S.paperBytes) {
      for (const id of Object.keys(S.paperBytes)) {
        if (!live.has(id)) delete S.paperBytes[id];
      }
    }
    if (S.paperOpenId && !live.has(S.paperOpenId)) S.paperOpenId = "";
    render();
    readPapersInBackground().catch(() => {});
  }
  publishReminders().catch(() => {});
}

function freshDrawerId(label) {
  const used = new Set((S.drawers || []).map((row) => row.id));
  let id = slug(label).replace(/-/g, "");
  if (!/^[A-Za-z0-9_]{2,60}$/.test(id) || used.has(id)) {
    id = "d" + Math.random().toString(16).slice(2, 10);
  }
  return id;
}

async function addDrawer() {
  const input = document.getElementById("new-drawer");
  const label = String((input && input.value) || "").trim().slice(0, 80);
  if (!label) {
    S.error = "Type a name for the drawer.";
    render();
    return;
  }
  if (!S.odk) throw new Error("Open the company before adding a drawer.");
  const key = await makeBdk();
  const sealed = await sealKey(S.odk, key);
  const name = await encryptJson(key, label);
  let id = freshDrawerId(label);
  try {
    await call("/api/drawers", {
      method: "POST",
      body: {
        id,
        name_iv: name.iv,
        name_ct: name.ciphertext,
        wraps: [{ holder: "owner", iv: sealed.iv, wrapped: sealed.ciphertext }],
      },
    });
  } catch (error) {
    if (!error || error.status !== 409) throw error;
    id = "d" + Math.random().toString(16).slice(2, 10);
    await call("/api/drawers", {
      method: "POST",
      body: {
        id,
        name_iv: name.iv,
        name_ct: name.ciphertext,
        wraps: [{ holder: "owner", iv: sealed.iv, wrapped: sealed.ciphertext }],
      },
    });
  }
  if (!S.drawerKeys) S.drawerKeys = {};
  S.drawerKeys[id] = key;
  S.papersLoaded = false;
  if (S.page === "papers") {
    S.papersLoaded = true;
    await reloadPapers();
  }
}

async function renameDrawer(el) {
  const id = (el && el.dataset && el.dataset.id) || "";
  const input = document.getElementById("drawer-name");
  const label = String((input && input.value) || "").trim().slice(0, 80);
  if (!label) {
    S.error = "Type a name for the drawer.";
    render();
    return;
  }
  const key = S.drawerKeys && S.drawerKeys[id];
  if (!key) throw new Error("Open this drawer before renaming it.");
  const name = await encryptJson(key, label);
  await call(`/api/drawers/${encodeURIComponent(id)}`, {
    method: "PUT",
    body: { name_iv: name.iv, name_ct: name.ciphertext },
  });
  S.papersLoaded = false;
  if (S.page === "papers") {
    S.papersLoaded = true;
    await reloadPapers();
  }
}

async function removeDrawer(el) {
  const id = (el && el.dataset && el.dataset.id) || "";
  await call(`/api/drawers/${encodeURIComponent(id)}`, { method: "DELETE" });
  if (S.drawerKeys) delete S.drawerKeys[id];
  if (S.drawerId === id) S.drawerId = "";
  S.papersLoaded = false;
  if (S.page === "papers") {
    S.papersLoaded = true;
    await reloadPapers();
  }
}

async function moveDrawer(id, step) {
  const drawers = (S.drawers || []).slice();
  const index = drawers.findIndex((row) => row.id === id);
  const next = index + step;
  if (index < 0 || next < 0 || next >= drawers.length) return;
  const swap = drawers[index];
  drawers[index] = drawers[next];
  drawers[next] = swap;
  await call("/api/drawers/order", {
    method: "POST",
    body: { ids: drawers.map((row) => row.id) },
  });
  S.papersLoaded = false;
  if (S.page === "papers") {
    S.papersLoaded = true;
    await reloadPapers();
  }
}

async function saveDrawerAsk(el) {
  const id = (el && el.dataset && el.dataset.id) || "";
  if (!id) return;
  const box = document.querySelector(`[data-drawer-ask="${id}"]`);
  const on = !!(box && box.checked);
  const pin = await askPin();
  if (!pin) return;
  await call(`/api/drawers/${encodeURIComponent(id)}/ask`, {
    method: "POST",
    body: { payment_pin: pin, on },
  });
  await reloadPapers();
  told("Saved");
}

async function postDrawerAccess(id, everyone, mode, picked, pin) {
  if (!S.odk || !S.privateKey) throw new Error("Open the company before changing a drawer.");
  const team = await call("/api/team");
  S.team = (team && team.members) || [];
  const sealable = peopleWhoCanHoldAKey();
  if (!everyone) {
    for (const memberId of picked) {
      const person = (S.team || []).find((row) => row && row.id === memberId);
      if (!person || !String(person.public_key || "").trim()) {
        throw new Error("That person does not have a key yet.");
      }
    }
  }
  const targets = everyone ? sealable : sealable.filter((person) => picked.indexOf(person.id) !== -1);
  const drawerKey = await makeBdk();
  const wraps = await sealDrawerFor(drawerKey, targets);
  const old = (S.drawerKeys && S.drawerKeys[id]) || null;
  const listed = await call(`/api/drawers/${encodeURIComponent(id)}/keys`);
  const paperWraps = [];
  for (const paper of (listed && listed.papers) || []) {
    const paperKey = await openPaperKey(paper.wraps, old);
    if (!paperKey) throw new Error("A paper in this drawer could not be opened.");
    const again = await sealKey(drawerKey, paperKey);
    paperWraps.push({
      paper_id: paper.id,
      holder: "drawer",
      iv: again.iv,
      wrapped: again.ciphertext,
    });
  }
  await call(`/api/drawers/${encodeURIComponent(id)}/access`, {
    method: "POST",
    body: {
      payment_pin: pin,
      mode,
      everyone,
      people: everyone ? [] : targets.map((person) => person.id),
      wraps,
      paper_wraps: paperWraps,
    },
  });
  if (!S.drawerKeys) S.drawerKeys = {};
  S.drawerKeys[id] = drawerKey;
}

async function shareDrawerKey(drawerId, memberId, pin) {
  const drawerKey = S.drawerKeys && S.drawerKeys[drawerId];
  if (!drawerKey || !S.privateKey) throw new Error("Open that drawer once before sharing it.");
  const row = await call("/api/drawers");
  const drawer = ((row && row.drawers) || []).find((item) => item && item.id === drawerId);
  if (!drawer) throw new Error("Open that drawer once before sharing it.");
  if (drawer.everyone) return;
  const person = (S.team || []).find((item) => item && item.id === memberId);
  if (!person || !String(person.public_key || "").trim()) {
    throw new Error("That person does not have a key yet.");
  }
  const people = Array.isArray(drawer.people) ? drawer.people.map((item) => String(item)) : [];
  if (people.indexOf(memberId) === -1) people.push(memberId);
  const wraps = await sealForPeople(drawerKey, [person]);
  if (!wraps.length) throw new Error("That person does not have a key yet.");
  const mode = drawer.mode === "add" ? "add" : "look";
  await call(`/api/drawers/${encodeURIComponent(drawerId)}/access`, {
    method: "POST",
    body: { payment_pin: pin, mode, everyone: false, people, wraps },
  });
}

async function takeOneDrawer(drawerId, memberId, pin) {
  const row = await call("/api/drawers");
  const drawer = ((row && row.drawers) || []).find((item) => item && item.id === drawerId);
  if (!drawer || drawer.everyone) return;
  const people = (Array.isArray(drawer.people) ? drawer.people.map((item) => String(item)) : []).filter((item) => item !== memberId);
  const mode = drawer.mode === "add" ? "add" : "look";
  await postDrawerAccess(drawerId, false, mode, people, pin);
}

async function shareOneDrawer(drawerId, memberId, pin) {
  const row = await call("/api/drawers");
  const drawer = ((row && row.drawers) || []).find((item) => item && item.id === drawerId);
  if (!drawer) throw new Error("Open that drawer once before sharing it.");
  if (drawer.everyone) return;
  const people = Array.isArray(drawer.people) ? drawer.people.map((item) => String(item)) : [];
  if (people.indexOf(memberId) === -1) people.push(memberId);
  const mode = drawer.mode === "add" ? "add" : "look";
  await postDrawerAccess(drawerId, false, mode, people, pin);
}

async function saveDrawerAccess(el) {
  const id = (el && el.dataset && el.dataset.id) || "";
  const form = document.getElementById("drawer-access");
  if (!form) return;
  const data = new FormData(form);
  const everyone = data.get("everyone") === "on";
  const mode = data.get("mode") === "add" ? "add" : "look";
  const picked = data.getAll("person").map((value) => String(value));
  const pin = await askPin();
  if (!pin) return;
  await postDrawerAccess(id, everyone, mode, picked, pin);
  const drawerKey = S.drawerKeys && S.drawerKeys[id];
  const known = (S.drawers || []).find((row) => row.id === id);
  const named = document.getElementById("drawer-name");
  const label = String((named && named.value) || (known && known.name) || "").trim().slice(0, 80);
  if (label && drawerKey) {
    const name = await encryptJson(drawerKey, label);
    await call(`/api/drawers/${encodeURIComponent(id)}`, {
      method: "PUT",
      body: { name_iv: name.iv, name_ct: name.ciphertext },
    });
  }
  S.papersLoaded = false;
  if (S.page === "papers") {
    S.papersLoaded = true;
    await reloadPapers();
  }
}

async function moveOlderFiles() {
  const rows = filesToMove(S.docs);
  if (!rows.length) return;
  const pub = S.publicB64 || (S.me && S.me.public_key) || "";
  if (!S.privateKey || !S.bdk || !pub) {
    S.error = "Open the company before moving files.";
    render();
    return;
  }
  let done = 0;
  for (const file of rows) {
    done += 1;
    S.paperProgress = `Moving files, ${done} of ${rows.length}`;
    const node = document.getElementById("paper-progress");
    if (node) node.textContent = S.paperProgress;
    const vendor = (S.docs.vendors || []).find((row) => row.w9_file_id === file.id);
    const paperKey = await makeBdk();
    const packed = await wrapBdk(S.privateKey, await importPublic(pub), paperKey);
    const wraps = [ownerWrap(packed)];
    if (file.w9 && S.drawerKeys && S.drawerKeys.taxes) {
      const sealedDrawer = await sealKey(S.drawerKeys.taxes, paperKey);
      wraps.push({ holder: "drawer", iv: sealedDrawer.iv, wrapped: sealedDrawer.ciphertext });
    }
    const card = await encryptJson(paperKey, {
      name: file.name || "",
      drawer: file.w9 ? "Taxes" : "",
      tags: [],
      size: typeof file.data === "string" ? file.data.length : 0,
    });
    const small = await encryptJson(S.bdk, { id: file.id, adopted: true, name: file.name || "" });
    let stored = "";
    try { stored = sessionStorage.getItem("ab.paperOpen") || ""; } catch { stored = ""; }
    const mark = `${file.id}:`;
    let paperId = stored.startsWith(mark) ? stored.slice(mark.length) : "";
    let resumed = false;
    if (paperId) {
      try {
        const progress = await call(`/api/papers/${paperId}/progress`);
        const have = (progress.pieces && progress.pieces.card) || [];
        if (progress.status === "open" && nextMissing(have, 1) === -1) {
          await call(`/api/papers/${paperId}/finish`, {
            method: "POST",
            body: { adopt_id: file.id, record_iv: small.iv, record_cipher: small.ciphertext },
          });
          resumed = true;
        } else if (progress.status === "open") {
          await call(`/api/papers/${paperId}`, { method: "DELETE", body: { payment_pin: "" } });
          paperId = "";
        }
      } catch { paperId = ""; }
    }
    if (!resumed) {
      paperId = freshUploadId("paper");
      try { sessionStorage.setItem("ab.paperOpen", `${file.id}:${paperId}`); } catch { /* private mode */ }
      await call("/api/papers", {
        method: "POST",
        body: {
          id: paperId,
          drawer_id: file.w9 ? "taxes" : "",
          size: 0,
          kind: "file",
          w9: file.w9 === true,
          vendor_id: vendor && vendor.id ? vendor.id : "",
          wraps,
        },
      });
      const progress = await call(`/api/papers/${paperId}/progress`);
      const have = (progress.pieces && progress.pieces.card) || [];
      if (nextMissing(have, 1) !== -1) {
        await call(`/api/papers/${paperId}/pieces/card/0`, {
          method: "PUT",
          body: { iv: card.iv, ciphertext: card.ciphertext },
        });
      }
      await call(`/api/papers/${paperId}/finish`, {
        method: "POST",
        body: { adopt_id: file.id, record_iv: small.iv, record_cipher: small.ciphertext },
      });
    }
    try { sessionStorage.removeItem("ab.paperOpen"); } catch { /* private mode */ }
  }
  S.paperProgress = "";
  await loadDesk();
  S.papersLoaded = false;
  if (S.page === "papers") syncHash();
  else render();
}

async function backupDownload() {
  const pin = await askPin();
  if (!pin) return;
  if (!S.bdk) {
    S.error = "The business key is not open yet.";
    render();
    return;
  }
  const response = await fetch("/api/backup", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: "Bearer " + getToken(),
    },
    body: JSON.stringify({ payment_pin: pin }),
  });
  if (!response.ok) {
    S.error = "The backup did not download.";
    render();
    return;
  }
  const sealed = await sealBackup(S.bdk, new Uint8Array(await response.arrayBuffer()));
  const blob = new Blob([sealed], { type: "application/octet-stream" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "company.betty-backup";
  link.click();
  URL.revokeObjectURL(url);
  render();
}

function chosenBackup() {
  const input = document.getElementById("backup-file");
  const picked = input && input.files && input.files[0];
  if (picked) S.backupFile = picked;
  return S.backupFile || null;
}

async function backupPreview() {
  const file = chosenBackup();
  if (!file) {
    S.error = "Choose a backup file first.";
    render();
    return;
  }
  let raw;
  try {
    raw = await bytesOfBackup(file);
  } catch (error) {
    S.error = "That backup did not open.";
    render();
    return;
  }
  const response = await fetch("/api/backup/preview", {
    method: "POST",
    headers: {
      "Content-Type": "application/zip",
      Authorization: "Bearer " + getToken(),
    },
    body: raw,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    S.error = data.detail || "That backup did not preview.";
    render();
    return;
  }
  S.backupSummary = data.summary || "";
  S.error = "";
  render();
}

async function backupRestore() {
  const file = chosenBackup();
  if (!file) {
    S.error = "Choose a backup file first.";
    render();
    return;
  }
  const pin = await askPin();
  if (!pin) return;
  let raw;
  try {
    raw = await bytesOfBackup(file);
  } catch (error) {
    S.error = "That backup did not open.";
    render();
    return;
  }
  const body = new FormData();
  body.set("payment_pin", pin);
  body.set("file", new Blob([raw], { type: "application/zip" }), file.name || "company.betty-backup");
  const response = await fetch("/api/backup/restore", {
    method: "POST",
    headers: { Authorization: "Bearer " + getToken() },
    body,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    S.error = data.detail || "That backup was not restored.";
    render();
    return;
  }
  const holders = data.key_holders || [];
  let opened = false;
  try {
    await refreshMe();
    if (S.me && S.me.wrapped_bdk && S.privateKey) {
      const people = holders.concat(S.team || []);
      S.bdk = await unwrapBdk(
        S.privateKey,
        await importPubs(pubsForWrap(S.me.bdk_sealer, people)),
        S.me.wrapped_bdk,
      );
      const listed = await call("/api/records");
      const rows = listed.records || [];
      const row = rows.find((item) => item.ciphertext && item.audience !== "owner") || rows.find((item) => item.ciphertext);
      if (row) await decryptJson(S.bdk, row.iv, row.ciphertext);
      opened = true;
    }
  } catch {
    opened = false;
  }
  const words = restoreWords(opened, (S.me && S.me.bdk_sealer) || "", holders);
  S.backupFile = null;
  if (!opened) {
    S.backupSummary = "";
    S.error = words;
    render();
    return;
  }
  S.backupSummary = data.summary || words;
  S.error = "";
  await loadDesk();
  render();
}

async function showTax() {
  const pin = await askPin();
  if (!pin) return;
  await call("/api/pin/check", { method: "POST", body: { pin } });
  S.taxOpen = true;
  S.editing = true;
  render();
}

async function commitVendor(next, prev, activity) {
  const creating = !(prev && prev.id);
  let pin = null;
  if (!creating) {
    const before = await paymentFingerprint(prev);
    const after = await paymentFingerprint(next);
    if (before !== after) {
      pin = await askPin();
      if (!pin) return null;
      next.payment_changed = true;
      next.approved_fp = prev.approved_fp || before;
    }
  } else {
    next.approved_fp = await paymentFingerprint(next);
  }
  next.payment_fp = await paymentFingerprint(next);
  return writeRecord("vendor", next.id, next, {
    pin,
    activity,
    extra: { pay_site: next.pay_site || "" },
  });
}

async function saveVendor(el) {
  const form = new FormData(el.form);
  const id = idFromControl(el, "v");
  const prev = S.docs.vendors.find((row) => row.id === id) || {};
  const tax = form.get("tax_id");
  const next = {
    ...prev,
    id,
    legal_name: String(form.get("legal_name") || ""),
    dba: String(form.get("dba") || ""),
    vendor_type: String(form.get("vendor_type") || "supplier"),
    active: form.get("active") === "on",
    street: String(form.get("street") || ""),
    city: String(form.get("city") || ""),
    region: String(form.get("region") || ""),
    postal: String(form.get("postal") || ""),
    country: String(form.get("country") || ""),
    mailing: String(form.get("mailing") || ""),
    phone: String(form.get("phone") || ""),
    fax: String(form.get("fax") || ""),
    email: String(form.get("email") || ""),
    website: String(form.get("website") || ""),
    pay_site: String(form.get("pay_site") || ""),
    run_in: cleanRunIn(form.get("run_in") || ""),
    account_number: form.get("account_number") === null ? (prev.account_number || "") : String(form.get("account_number") || ""),
    terms: String(form.get("custom_days") || "") ? `Net ${form.get("custom_days")}` : String(form.get("terms") || "Net 30"),
    custom_days: String(form.get("custom_days") || ""),
    early_pay: String(form.get("early_pay") || ""),
    category: String(form.get("category") || ""),
    custom: readCustom(form, prev, "vendor"),
    pay_method: String(form.get("pay_method") || ""),
    credit_limit_cents: form.get("credit_limit") ? parseCents(form.get("credit_limit")) : null,
    tax_id: tax === null ? (prev.tax_id || "") : String(tax),
    form_1099: form.get("form_1099") === "on",
    w9_on_file: form.get("w9_on_file") === "on",
    w9_date: String(form.get("w9_date") || ""),
    notes: String(form.get("notes") || ""),
    created: prev.created || S.today,
    updated: S.today,
    is_new: !prev.id,
  };
  const contact = {
    name: String(form.get("c_name") || ""),
    role: String(form.get("c_role") || ""),
    email: String(form.get("c_email") || ""),
    phone: String(form.get("c_phone") || ""),
    notes: "",
  };
  const contacts = [...(prev.contacts || [])];
  if (contact.name) contacts[0] = contact;
  next.contacts = contacts.filter((item) => item && item.name);
  const file = el.form.elements.w9 && el.form.elements.w9.files[0];
  if (file) {
    const data = await readFile(file);
    const uploaded = withFileHistory(next, "w9_file_id", freshUploadId("w9"));
    next.w9_file_id = uploaded.w9_file_id;
    if (Array.isArray(uploaded.history) && uploaded.history.length) next.history = uploaded.history;
    await writeRecord("file", next.w9_file_id, { id: next.w9_file_id, name: file.name, data });
    next.w9_on_file = true;
  }
  const saved = await commitVendor(next, prev.id ? prev : null, { action: prev.id ? "vendor_change" : "vendor_create", target: id });
  if (!saved) return;
  releaseStampedId(el, "v");
  S.editing = false;
  await loadDesk();
  markFormSaved(el.form);
  const vendorHash = `#/vendor/${id}`;
  S.focusAction = "save-vendor";
  if ((location.hash || "") !== vendorHash) location.hash = vendorHash;
  else render();
}

async function archiveVendor(el) {
  const vendor = S.docs.vendors.find((row) => row.id === el.dataset.id);
  if (!vendor) return;
  const wasActive = vendor.active;
  const prev = { ...vendor, active: true };
  vendor.active = false;
  vendor.updated = S.today;
  const saved = await commitVendor(vendor, prev, { action: "vendor_change", target: vendor.id });
  if (!saved) {
    vendor.active = wasActive;
    return;
  }
  await loadDesk();
  render();
}

function readFile(file, maxBytes) {
  const limit = maxBytes || (2 * 1024 * 1024);
  return new Promise((resolve, reject) => {
    if (file.size > limit) {
      reject(new Error(`That file is over ${Math.round(limit / (1024 * 1024))} MB.`));
      return;
    }
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result || ""));
    reader.onerror = () => reject(new Error("The file could not be read."));
    reader.readAsDataURL(file);
  });
}

function sheetTab(el) {
  S.sheet.tab = el.dataset.tab;
  prepareSheet();
  render();
}

function sheetView(el) {
  S.sheet.view = el.dataset.view;
  S.sheet.tab = "bills";
  prepareSheet();
  render();
}

function sheetSort(el, ev) {
  const key = el.dataset.key;
  const sort = (S.sheet.sort || []).slice();
  if (ev.shiftKey && sort[0] && sort[0].key !== key) {
    const found = sort.find((item) => item.key === key);
    if (found) found.dir = found.dir === "asc" ? "desc" : "asc";
    else sort.push({ key, dir: "asc" });
    S.sheet.sort = sort.slice(0, 2);
  } else {
    const dir = sort[0] && sort[0].key === key && sort[0].dir === "asc" ? "desc" : "asc";
    S.sheet.sort = [{ key, dir }];
  }
  saveSheetPrefs(S.sheet);
  prepareSheet();
  render();
}

function sheetFilter() {
  const selected = document.getElementById("sheet-vendors");
  S.sheet.filters = {
    vendors: selected ? [...selected.selectedOptions].map((option) => option.value) : [],
    status: valueOf("sheet-status"),
    dueFrom: valueOf("due-from"),
    dueTo: valueOf("due-to"),
    paidFrom: valueOf("paid-from"),
    paidTo: valueOf("paid-to"),
    q: valueOf("sheet-q"),
  };
  prepareSheet();
  render();
}

function sheetClear() {
  S.sheet.filters = {};
  S.sheet.view = "all";
  prepareSheet();
  render();
}

function sheetCol(el) {
  const key = el.dataset.key;
  const hidden = new Set(S.sheet.hidden || []);
  if (el.checked) hidden.delete(key);
  else hidden.add(key);
  S.sheet.hidden = [...hidden];
  saveSheetPrefs(S.sheet);
  render();
}

function sheetOpen(el) {
  if (el.dataset.tab === "vendors") {
    S.sheet.filters.vendors = [el.dataset.id];
    S.sheet.tab = "bills";
    S.sheet.view = "all";
    prepareSheet();
    render();
    return;
  }
  location.hash = `#/bill/${el.dataset.id}`;
}

function legalName() {
  const profile = S.docs.profile || {};
  return profile.legal_name || profile.name || "Your business";
}

function exportRange() {
  const filters = S.sheet.filters || {};
  if (filters.dueFrom || filters.dueTo) return `${filters.dueFrom || "start"} to ${filters.dueTo || S.today}`;
  const dates = (S.sheetRows || []).map((row) => row.due).filter(Boolean).sort();
  if (dates.length) return `${dates[0]} to ${dates[dates.length - 1]}`;
  return S.today;
}

function logoData() {
  const id = S.docs.profile && S.docs.profile.logo_id;
  const file = id && (S.docs.files || []).find((row) => row.id === id);
  return file && typeof file.data === "string" && file.data.startsWith("data:image/") ? file.data : "";
}

async function exportXlsx() {
  await exportWorkbook({
    note: S.config && S.config.mode === "demo" ? PRETEND_MONEY : "",
    bills: S.sheetRows,
    vendors: S.sheetVendorRows,
    byVendor: S.sheet.view === "byvendor",
    tab: S.sheet.tab,
    legalName: legalName(),
    businessName: legalName(),
    rangeLabel: exportRange(),
    day: S.today,
    billColumns: S.billColumns || BILL_COLUMNS,
    vendorColumns: S.vendorColumns || VENDOR_COLUMNS,
  });
  await call("/api/activity", { method: "POST", body: { action: "export", target: S.sheet.tab } });
}

async function exportCsvClick() {
  const source = S.sheet.tab === "vendors" ? (S.vendorColumns || VENDOR_COLUMNS) : (S.billColumns || BILL_COLUMNS);
  const columns = source.filter((col) => !S.sheet.hidden.includes(col[0]));
  const rows = S.sheet.tab === "vendors" ? S.sheetVendorRows : S.sheetRows;
  const name = `${exportFileName(legalName(), S.sheet.tab === "vendors" ? "vendors" : "bills", S.today)}.csv`;
  exportCsv(columns, rows, name, [S.config && S.config.mode === "demo" ? PRETEND_MONEY : "", legalName(), exportRange(), ""].filter((line, index) => index > 0 || line));
  await call("/api/activity", { method: "POST", body: { action: "export", target: S.sheet.tab } });
}

async function printHistory() {
  const rows = [...S.docs.history].sort((a, b) => String(b.paid_date).localeCompare(String(a.paid_date)));
  const body = rows.map((row) => {
    const linked = (S.docs.bills || []).find((item) => item.id === row.bill_id);
    const money = linked && String(linked.kind || "") === "lcai" ? billMoney(linked) : formatCents(row.amount_cents);
    return `<tr><td>${escapeText(row.paid_date || "")}</td><td>${escapeText(row.vendor || "")}</td><td>${escapeText(money)}</td><td>${escapeText(row.conf_number || "")}</td></tr>`;
  }).join("");
  const root = document.getElementById("print-root");
  root.className = "";
  root.innerHTML = `${pretendMoney(S)}${businessBlock(S.docs.profile, logoData())}<table><thead><tr><th>Date paid</th><th>Vendor</th><th>Amount</th><th>Conf #</th></tr></thead><tbody>${body}</tbody></table>`;
  await call("/api/activity", { method: "POST", body: { action: "print", target: "history" } });
  window.print();
}

async function printSheet() {
  const columns = S.sheet.tab === "vendors" ? (S.vendorColumns || VENDOR_COLUMNS) : (S.billColumns || BILL_COLUMNS);
  const shown = columns.filter((col) => !(S.sheet.hidden || []).includes(col[0]));
  const rows = S.sheet.tab === "vendors" ? S.sheetVendorRows : S.sheetRows;
  const root = document.getElementById("print-root");
  root.className = "print-sheet";
  const head = shown.map((col) => `<th>${escapeText(col[1])}</th>`).join("");
  const body = rows.map((row) => `<tr>${shown.map((col) => `<td>${escapeText(displayCell(col[0], row[col[0]]))}</td>`).join("")}</tr>`).join("");
  root.innerHTML = `${pretendMoney(S)}${businessBlock(S.docs.profile, logoData())}<table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>`;
  await call("/api/activity", { method: "POST", body: { action: "print", target: "sheet" } });
  window.print();
}

function rememberActivity(payload) {
  const body = payload || {};
  S.activity = body.entries || [];
  S.importedActivity = body.imported || [];
  S.paidIds = paidIdSet(S.activity);
}

function logFilter() {
  S.logFilter = {
    member: valueOf("log-member"),
    action: valueOf("log-action"),
    from: valueOf("log-from"),
    to: valueOf("log-to"),
  };
  render();
}

async function exportLog() {
  const rows = S.activity.filter((row) => {
    if (S.logFilter.member && row.wallet !== S.logFilter.member) return false;
    if (S.logFilter.action && row.action !== S.logFilter.action) return false;
    const day = String(row.ts || "").slice(0, 10);
    if (S.logFilter.from && day < S.logFilter.from) return false;
    if (S.logFilter.to && day > S.logFilter.to) return false;
    return true;
  });
  const header = ["Time", "Wallet", "Action", "Target"];
  const notice = S.config && S.config.mode === "demo" ? [[PRETEND_MONEY]] : [];
  const aoa = [...notice, [legalName()], [S.today], [], header, ...rows.map((row) => [row.ts, row.wallet, guardExport(row.action), guardExport([row.target, logStamp(row)].filter(Boolean).join(" "))])];
  const book = window.XLSX.utils.book_new();
  const sheet = window.XLSX.utils.aoa_to_sheet(aoa);
  sheet["!freeze"] = { xSplit: 0, ySplit: 4 + notice.length };
  window.XLSX.utils.book_append_sheet(book, sheet, "Log");
  const out = window.XLSX.write(book, { bookType: "xlsx", type: "array" });
  download(`${exportFileName(legalName(), "log", S.today)}.xlsx`, out, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet");
  await call("/api/activity", { method: "POST", body: { action: "export", target: "log" } });
}

function guardExport(value) {
  const text = String(value ?? "");
  return /^[=+\-@\t\r]/.test(text) ? `'${text}` : text;
}

function download(filename, bytes, type) {
  const blob = new Blob([bytes], { type });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function saveRules(el) {
  const form = new FormData(el.form);
  const before = S.me.rules || {};
  const rules = {};
  let needsPin = false;
  Object.keys(before).forEach((key) => {
    const on = form.get(`on-${key}`) === "on";
    const threshold = Number(form.get(`th-${key}`));
    rules[key] = { on, threshold };
    if (before[key].on && !on) needsPin = true;
    if (Number(before[key].threshold) !== threshold) needsPin = true;
  });
  const body = { rules };
  if (needsPin) {
    const pin = await askPin();
    if (!pin) return;
    const enc = await encryptJson(S.bdk, { before, after: rules });
    body.payment_pin = pin;
    body.details_iv = enc.iv;
    body.details_ct = enc.ciphertext;
  }
  const saved = await call("/api/settings/rules", { method: "POST", body });
  S.me.rules = saved.rules;
  rememberActivity(await call("/api/activity"));
  await refreshAlerts();
  render();
}

async function saveSignHost(el) {
  const address = String(new FormData(el.form).get("address") || "").trim();
  if (!address) {
    S.error = "Enter the address as it looks in the browser bar.";
    render();
    return;
  }
  const saved = await call("/api/settings/sign-host", { method: "POST", body: { address } });
  if (S.config) {
    S.config.sign_host = saved.sign_host || "";
    S.config.sign_host_pending = saved.sign_host_pending || "";
  }
  S.error = "";
  render();
}

async function saveLimit(el) {
  const cents = parseCents(new FormData(el.form).get("limit"));
  if (cents === null) {
    S.error = "Enter a spending limit in dollars and cents.";
    render();
    return;
  }
  const pin = await askPin();
  if (!pin) return;
  const saved = await call("/api/settings/limit", { method: "POST", body: { cents, payment_pin: pin } });
  S.me.spending_limit_cents = saved.cents;
  render();
}

async function saveModels(el) {
  const form = new FormData(el.form);
  const pin = await askPin();
  if (!pin) return;
  const saved = await call("/api/settings/models", {
    method: "POST",
    body: {
      payment_pin: pin,
      models: {
        pay: form.get("pay"),
        read: form.get("read"),
        review: form.get("review"),
        chat: form.get("chat"),
      },
    },
  });
  S.me.models = saved.models;
  render();
}

const PAY_DONE = new Set(["failed", "cancelled", "timed_out", "paid", "needs_review", "scheduled", "done", "expired", "interrupted"]);
const AUTOPAY_DONE = new Set(["failed", "cancelled", "timed_out", "paid", "needs_review", "scheduled", "done", "expired", "interrupted"]);

function watchRun(run, kind) {
  const plan = assignRunWatch(S, run, kind);
  if (plan.slot === "autopay") syncAutopayPoll();
  else syncPayPoll();
}

function syncPayPoll() {
  clearInterval(S.payTimer);
  S.payTimer = null;
  const run = S.payRun;
  if (!payPollContinues(S.screen, S.payRunId, run && run.status)) return;
  S.payTimer = setInterval(() => {
    pollPay().catch((error) => {
      S.error = (error && error.message) || "The pay run could not be saved.";
      render();
    });
  }, 2000);
}

async function pollPay() {
  if (S.screen !== "app" || !S.payRunId) return;
  const row = await call(`/api/runs/${encodeURIComponent(S.payRunId)}`);
  const prev = S.payRun || {};
  const paint = pollPaint(pollHold(), prev, row);
  S.payRun = row;
  S.runs = mergeRunRow(S.runs, row);
  S.holds = (S.runs || []).filter((item) => item.status === "interrupted" && Number(item.submitted));
  const watching = S.page === "bill" && S.pageId === row.bill_id;
  if (heldInterrupt(row.bill_id, S.runs, row) && watching) S.billRunsFor = row.bill_id;
  if (PAY_DONE.has(row.status)) {
    clearInterval(S.payTimer);
    S.payTimer = null;
    bumpIdle();
  }
  if (payOutcome(row).kind !== "wait") {
    await settlePay(row);
    return;
  }
  if ((paint && watching) || payLineOld()) render();
}

/** The line about a running payment, on a page that is not its bill, says something else now. */
function payLineOld() {
  if (pollBlocked(pollHold())) return false;
  const note = paymentRunning(S.runs, S.page, S.pageId, S.me && S.me.wallet);
  const text = note ? note.text : "";
  if (text === (S.paySaid || "")) return false;
  S.paySaid = text;
  return true;
}

async function settlePay(row) {
  const outcome = payOutcome(row);
  if (outcome.kind === "wait" || S.paySaved === row.id) return;
  S.paySaved = row.id;
  if (outcome.kind === "paid") {
    await savePaid(row);
    return;
  }
  if (outcome.kind === "scheduled") {
    if (!pollBlocked(pollHold())) render();
    return;
  }
  if (outcome.kind === "again") {
    leavePayOpen(row, outcome.reason);
    return;
  }
  S.payPin = "";
  await saveReview(row, outcome.reason);
}

function leavePayOpen(run, reason) {
  const text = String(reason || (run && run.last_message) || "").trim();
  S.stoppedText = text;
  S.stoppedBill = (run && run.bill_id) || "";
  try {
    sessionStorage.setItem("ab.stopped", JSON.stringify({ text, bill: S.stoppedBill }));
  } catch { /* a full store does not change the bill */ }
  assignRunWatch(S, null, "");
  if (!pollBlocked(pollHold())) render();
}

async function saveReview(run, reason) {
  if (run && run.reached === false && !Number(run.submitted)) {
    leavePayOpen(run, reason);
    return;
  }
  const bill = (S.docs.bills || []).find((row) => row.id === run.bill_id);
  if (!bill || String(bill.status || "").toLowerCase().startsWith("paid")) {
    if (!pollBlocked(pollHold())) render();
    return;
  }
  bill.status = "Needs review";
  bill.reasons = [reason];
  bill.conf_number = "";
  try {
    await putBill(bill, "needs_review");
    await loadDesk();
  } catch (error) {
    if (!(error && error.handled)) S.error = (error && error.message) || reason;
  }
  if (!pollBlocked(pollHold())) render();
}

async function finishAgentAnchor(bill, receipt, knownPin) {
  const anchored = await anchorFields(bill, receipt);
  const record = { from_agent: true, bill_id: bill.id, anchor_hash: anchored.anchor_hash, jobs: anchored.jobs };
  if (S.me && S.me.anchor_on) {
    try {
      const savedStamp = await publishAnchor(record, undefined, knownPin);
      if (savedStamp) bill.anchor_tx = savedStamp;
    } catch (error) {
      if (!noteWalletNeed(error)) S.error = (error && error.message) || "No receipt stamp yet";
    }
  }
  await loadDesk();
  render();
}

async function savePaid(run) {
  const bill = S.docs.bills.find((row) => row.id === run.bill_id);
  const receipt = run.receipt || {};
  const pin = takePaidPin();
  if (!bill || !receipt.conf_number) {
    render();
    return;
  }
  if (bill.from_agent) {
    bill.status = "Paid";
    bill.paid_date = receipt.paid_date || "";
    bill.conf_number = receipt.conf_number;
    await finishAgentAnchor(bill, receipt, pin);
    return;
  }
  bill.status = "Paid";
  bill.paid_date = receipt.paid_date || "";
  bill.conf_number = receipt.conf_number;
  bill.by_hand = false;
  await putBill(bill, "paid_stamp");
  const vendor = S.docs.vendors.find((row) => row.id === bill.vendor_id) || {};
  const png = typeof receipt.screenshot === "string" && receipt.screenshot.startsWith("iVBOR") ? receipt.screenshot : "";
  const image = png ? `data:image/png;base64,${png}` : "";
  const stamp = Date.now();
  const receiptId = `r-${bill.id}-${stamp}`;
  const anchored = await anchorFields(bill, receipt);
  const saved = {
    id: receiptId,
    bill_id: bill.id,
    vendor: vendor.legal_name || "",
    conf_number: receipt.conf_number,
    amount_cents: receipt.amount_cents,
    date: receipt.paid_date,
    host: receipt.page_host,
    result: "Paid",
    reasons: [],
    image,
    model: receiptModel(run, S.config && S.config.ai_mode),
    ...anchored,
  };
  await writeRecord("receipt", saved.id, saved);
  if (S.me.anchor_on) {
    try {
      await publishAnchor(saved, undefined, pin);
    } catch (error) {
      if (!noteWalletNeed(error)) S.error = error.message || "No receipt stamp yet";
    }
  }
  await writeRecord("history", `h-${bill.id}-${stamp}`, {
    id: `h-${bill.id}-${stamp}`,
    bill_id: bill.id,
    vendor: vendor.legal_name || "",
    paid_date: receipt.paid_date,
    amount_cents: receipt.amount_cents,
    conf_number: receipt.conf_number,
    approved_by: bill.approved_by || "",
    status: "Paid",
    by_hand: false,
    receipt_id: receiptId,
    model: receiptModel(run, S.config && S.config.ai_mode),
  });
  await loadDesk();
  render();
}

async function anchorFields(bill, receipt) {
  if (receipt && receipt.anchor_hash && receipt.anchor_salt) {
    const jobs = Array.isArray(receipt.jobs) && receipt.jobs.length ? receipt.jobs : [receipt.job_id || bill.job_id || "practice"];
    return {
      amount_cents: receipt.amount_cents,
      bill_id: bill.id,
      conf: receipt.conf || receipt.conf_number || "",
      date: receipt.date || receipt.paid_date || "",
      host: receipt.host || receipt.page_host || "",
      jobs,
      note: receipt.note || "",
      screenshot_sha256: receipt.screenshot_sha256 || "",
      anchor_salt: receipt.anchor_salt,
      anchor_hash: receipt.anchor_hash,
      tx_hash: "",
      chain_id: 9200,
      block_time: "",
      merkle_proof: [],
    };
  }
  const live = S.config && S.config.ai_mode === "live";
  const notes = [];
  if (S.config && S.config.mode === "demo") notes.push(live ? "Sample payment" : "Sample payment, practice AI");
  if (bill.outside_sha) notes.push("receipt note sha256: " + bill.outside_sha);
  if (bill.sanctions_sha) notes.push("receipt note sha256: " + bill.sanctions_sha);
  const note = notes.join(" ");
  let shot = "";
  if (typeof receipt.screenshot === "string" && receipt.screenshot.startsWith("iVBOR")) {
    shot = await sha256Hex(Uint8Array.from(atob(receipt.screenshot), (ch) => ch.charCodeAt(0)));
  }
  const salt = randomSaltHex();
  const fields = {
    amount_cents: receipt.amount_cents,
    bill_id: bill.id,
    conf: receipt.conf_number,
    date: receipt.paid_date,
    host: receipt.page_host || "",
    jobs: [receipt.job_id || bill.job_id || "practice"],
    note,
    screenshot_sha256: shot,
  };
  return { ...fields, anchor_salt: salt, anchor_hash: await receiptHashHex(fields, salt), tx_hash: "", chain_id: 9200, block_time: "", merkle_proof: [] };
}

function anchorPrint(billId, txHash) {
  const mark = anchorMark(S, billId, txHash);
  if (!mark) return "";
  return `<p>${outsideLink(txUrl(mark.hash), mark.label)}</p>`;
}

function anchorBody(record, tx, pin, proof) {
  return {
    bill_id: record.bill_id,
    tx_hash: tx,
    payment_pin: pin,
    anchor_proof: proof || "",
    receipt_hash: String(record.anchor_hash || "").trim().toLowerCase(),
  };
}

async function savePracticeStamp(record, knownPin) {
  const cred = anchorCredential(S.anchorProof, knownPin);
  let pin = cred.pin;
  if (!cred.proof && !pin) {
    pin = await askPin();
    if (!pin) throw new Error(S.error || "Enter your payment PIN.");
  }
  const fingerprint = String(record.anchor_hash || "").trim().toLowerCase();
  if (!/^[a-f0-9]{64}$/.test(fingerprint)) throw new Error("That receipt has no stamp.");
  record.practice_stamp = fingerprint;
  record.tx_hash = "";
  if (!record.from_agent) await writeRecord("receipt", record.id, record);
  const body = anchorBody(record, "", pin, cred.proof);
  body.practice = true;
  body.tx_hash = "";
  body.receipt_hash = fingerprint;
  await call("/api/anchors", { method: "POST", body });
  if (cred.proof) S.anchorProof = "";
  return "";
}

async function publishAnchor(record, dataHex, knownPin) {
  const mode = await serverMode();
  if (mode === "demo") return savePracticeStamp(record, knownPin);
  if (!mode) throw new Error(WALLET_MONEY_REFUSAL);
  const cred = anchorCredential(S.anchorProof, knownPin);
  let pin = cred.pin;
  if (!cred.proof && !pin) {
    pin = await askPin();
    if (!pin) throw new Error(S.error || "Enter your payment PIN.");
  }
  const tx = await sendSelfTransaction(dataHex || txDataHex(record.anchor_hash, (record.jobs && record.jobs[0]) || "practice"));
  record.tx_hash = tx;
  if (!record.from_agent) await writeRecord("receipt", record.id, record);
  await call("/api/anchors", {
    method: "POST",
    body: anchorBody(record, tx, pin, cred.proof),
  });
  if (cred.proof) S.anchorProof = "";
  return tx;
}

function calendarBriefingState() {
  const links = (S.docs.calendar_links || []).slice(0, 5);
  if (!links.length) return { ready: true, error: false };
  const now = Date.now();
  let ready = true;
  let error = false;
  for (const link of links) {
    const feed = (S.calFeeds || {})[link.id];
    const fresh = !!(feed && feed.tried && now - feed.tried <= 15 * 60 * 1000);
    if (!fresh) ready = false;
    else if (feed.error) error = true;
  }
  return { ready, error };
}

function paintBriefing(runs, runsReady) {
  const docs = S.docs || {};
  const dueRule = S.me && S.me.rules && S.me.rules.due_soon;
  const dueDays = dueRule && Number.isFinite(Number(dueRule.threshold)) ? Number(dueRule.threshold) : 3;
  const calendar = calendarBriefingState();
  const previous = S.briefing || {};
  const built = buildBriefing({
    role: S.me && S.me.effective_role,
    wallet: S.me && S.me.wallet,
    today: S.today,
    dueDays,
    vendors: docs.vendors,
    bills: docs.bills,
    events: docs.events,
    linkEvents: linkEventsForFacts(),
    payLead: S.me && S.me.pay_lead_days,
    contacts: docs.contacts,
    policies: docs.policies,
    alerts: S.alertRows,
    runs: runs || [],
    activity: S.activity,
    days: (S.me && S.me.briefing_days) || "weekdays",
    setup: unfinishedSetup(),
    runsReady,
    calendarReady: calendar.ready,
    calendarError: calendar.error,
  });
  if (previous.summary) built.summary = previous.summary;
  if (previous.modelLabel) built.modelLabel = previous.modelLabel;
  const owner = S.me && (S.me.effective_role || S.me.role) === "owner";
  if (owner && helpersOn(docs.profile || {}, S.config && S.config.mode)) {
    const items = helperMorning(docs);
    if (items.length) {
      built.morning = (built.morning || []).concat([{ id: "helpers", title: "Drafts waiting for a yes", items }]);
      built.quiet = false;
    }
    const stockRow = (docs.helpers || []).find((row) => row && !row.paused && Array.isArray(row.skills) && row.skills.includes("stock_watch"));
    const stockItems = stockRow ? stockMorning(savedStockLook(), stockRow.id) : [];
    if (stockItems.length) {
      built.morning = (built.morning || []).concat([{ id: "helper-stock", title: "Stock", items: stockItems }]);
      built.quiet = false;
    }
  }
  S.briefing = built;
}

async function prepareBriefing() {
  const token = (S.briefingToken = (S.briefingToken || 0) + 1);
  let runs = [];
  try {
    const listed = await call("/api/runs");
    runs = listed.runs || [];
  } catch {
    runs = [];
  }
  if (token !== S.briefingToken) return;
  paintBriefing(runs, true);
  render();
  await ensureLinkFeeds();
  if (token !== S.briefingToken) return;
  paintBriefing(runs, true);
  if (!S.me.briefing_summary) {
    S.briefing.summary = S.config && S.config.ai_mode === "mock"
      ? "Practice mode: lists only. Add your Lightchain key for a written summary."
      : "";
    render();
    return;
  }
  render();
  if (S.briefingAsked) return;
  S.briefingAsked = true;
  try {
    const open = await call("/api/ai-jobs/open");
    if (((open && open.jobs) || []).some((job) => job && job.kind === "briefing")) return;
  } catch { /* a missed list still asks once */ }
  const briefBody = { items: S.briefing.facts };
  const briefNote = await jobNote("briefing", "briefing", "");
  if (briefNote) briefBody.note = briefNote;
  const posted = await call("/api/briefing/summary", { method: "POST", body: briefBody });
  const res = await waitAi(posted);
  if (jobInterrupted(res)) {
    await showInterrupt(posted && posted.ai_job, { kind: "briefing", id: "briefing", typed: "" }, res);
    return;
  }
  if (res && !res.taken && posted && posted.ai_job) {
    await placeFinished(posted.ai_job, { kind: "briefing", id: "briefing", typed: "" }, res);
  }
  if (token !== S.briefingToken || !res || res.taken) return;
  if (res && (res.model_label || res.model)) S.briefing.modelLabel = res.model_label || res.model;
  if (res && res.ok === false && holdCap(res.text, "summary", res && res.cap)) S.briefing.summary = "";
  else {
    releaseCap("summary");
    S.briefing.summary = (res && res.text) || "";
  }
  render();
}

async function saveBriefing(el) {
  if (S.me.effective_role !== "owner") return;
  const pin = await askPin();
  if (!pin) return;
  const form = new FormData(el.form);
  const saved = await call("/api/settings/briefing", {
    method: "POST",
    body: {
      payment_pin: pin,
      on: Boolean(form.get("on")),
      time: String(form.get("time") || "08:00"),
      days: String(form.get("days") || "weekdays"),
      tz: String(form.get("tz") || "UTC"),
      summary: Boolean(form.get("summary")),
    },
  });
  S.me.briefing_on = saved.briefing_on;
  S.me.briefing_time = saved.briefing_time;
  S.me.briefing_days = saved.briefing_days;
  S.me.briefing_tz = saved.briefing_tz;
  S.me.briefing_summary = saved.briefing_summary;
  S.briefingAsked = false;
  S.error = "";
  render();
}

async function muteBriefing(el) {
  const saved = await call("/api/settings/briefing-mute", { method: "POST", body: { mute: Boolean(el.checked) } });
  S.me.briefing_mute = saved.mute;
  told(saved.mute ? "Morning briefing muted." : "Morning briefing on.");
}

function toggleVoice(el) {
  S.voiceOn = Boolean(el.checked);
  localStorage.setItem("ab.voice", S.voiceOn ? "1" : "0");
  if (!S.voiceOn && window.speechSynthesis) window.speechSynthesis.cancel();
}

function toggleEasy(el) {
  S.easyOn = Boolean(el.checked);
  localStorage.setItem("ab.easy", S.easyOn ? "1" : "0");
  if (S.easyOn) location.hash = "#/easy";
  render();
}

function saveJump(el) {
  const raw = Number(el.value);
  S.jumpPercent = Number.isFinite(raw) && raw >= 0 && raw <= 500 ? raw : 25;
  localStorage.setItem("ab.jumpPct", String(S.jumpPercent));
  refreshAlerts().then(() => { if (S.screen === "app") render(); }).catch(() => {});
}

function askSpeak() {
  if (!S.voiceOn) return;
  const Rec = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Rec) {
    S.error = "This browser has no speech recognition.";
    render();
    return;
  }
  const rec = new Rec();
  rec.lang = "en-US";
  rec.onresult = (event) => {
    const heard = event.results && event.results[0] && event.results[0][0] ? event.results[0][0].transcript : "";
    if (spokenPin(heard)) {
      S.error = "Type the payment PIN. Betty does not take a spoken PIN.";
      render();
      return;
    }
    const input = document.querySelector(".ask-panel input[name=question]");
    if (input) input.value = String(heard || "").slice(0, 500);
  };
  rec.start();
}

function draftBillLetter(el) {
  const bill = (S.docs.bills || []).find((row) => row.id === el.dataset.id);
  if (!bill) return;
  const vendor = (S.docs.vendors || []).find((row) => row.id === bill.vendor_id) || {};
  const draft = draftLetter(el.dataset.kind || "dispute", {
    bill,
    vendor,
    business: (S.docs.profile) || {},
  });
  S.letterDraft = { billId: bill.id, title: draft.title, text: draft.text };
  render();
}

async function copyText(text) {
  const value = String(text || "");
  if (!value) return;
  try {
    await navigator.clipboard.writeText(value);
    S.error = "";
  } catch {
    S.error = "Copy was blocked. Select the letter and copy it yourself. Betty does not send it.";
  }
  render();
}

function copyLetter() {
  const draft = S.letterDraft;
  if (!draft) return;
  copyText(draft.text);
}

function copyLetterTemplate(el) {
  copyText(templateText(el.dataset.id || "dispute"));
}

function storedSignHosts(vendor, login) {
  const ids = new Set();
  if (vendor && vendor.id) ids.add(vendor.id);
  if (login && login.id) ids.add(login.id);
  const found = [];
  for (const row of S.serverSignInHosts || []) {
    if (!row || !ids.has(row.subject_id)) continue;
    if (row.subject_kind !== "vendor" && row.subject_kind !== "login") continue;
    const host = cleanSignInHost(row.host);
    if (host && !found.includes(host)) found.push(host);
  }
  return found;
}

async function handOverSignHost(el) {
  if (!S.me || S.me.effective_role !== "owner") return;
  const vendor = (S.docs.vendors || []).find((row) => row.id === el.dataset.id);
  if (!vendor) return;
  const host = cleanSignInHost(el.dataset.host);
  if (!host) return;
  const pin = await askPin();
  if (!pin) return;
  await call(`/api/logins/${encodeURIComponent(vendor.id)}/policy`, {
    method: "POST",
    body: { payment_pin: pin, vendor_id: vendor.id, sign_in_host: host },
  });
  S.error = "";
  await loadDesk();
  render();
}

async function addSignHost(el) {
  if (!S.me || S.me.effective_role !== "owner") return;
  const vendor = (S.docs.vendors || []).find((row) => row.id === el.dataset.id);
  if (!vendor) return;
  const host = cleanSignInHost(new FormData(el.form).get("host"));
  if (!host) {
    S.error = "Use a https host name, like login.vendor.example.";
    render();
    return;
  }
  const pin = await askPin();
  if (!pin) return;
  await call(`/api/logins/${encodeURIComponent(vendor.id)}/policy`, {
    method: "POST",
    body: { payment_pin: pin, vendor_id: vendor.id, sign_in_host: host },
  });
  const hosts = cleanSignInHosts([...(vendor.sign_in_hosts || []), host]);
  vendor.sign_in_hosts = hosts;
  await saveExisting("vendor", vendor, null, { action: "vendor_change", target: vendor.id });
  S.error = "";
  await loadDesk();
  render();
}

async function removeSignHost(el) {
  if (!S.me || S.me.effective_role !== "owner") return;
  const vendor = (S.docs.vendors || []).find((row) => row.id === el.dataset.id);
  if (!vendor) return;
  const pin = await askPin();
  if (!pin) return;
  const host = cleanSignInHost(el.dataset.host);
  await call(`/api/logins/${encodeURIComponent(vendor.id)}/policy`, {
    method: "POST",
    body: { payment_pin: pin, vendor_id: vendor.id, remove_host: host },
  });
  vendor.sign_in_hosts = cleanSignInHosts(vendor.sign_in_hosts).filter((item) => item !== host);
  await saveExisting("vendor", vendor, null, { action: "vendor_change", target: vendor.id });
  await loadDesk();
  render();
}

function briefingHidden() {
  const role = S.me && (S.me.effective_role || S.me.role);
  if (!role || role === "owner") return false;
  const menu = (S.me && S.me.menu) || {};
  return menu.briefing === false;
}

function unfinishedSetup() {
  const role = (S.me && (S.me.effective_role || S.me.role)) || "";
  if (role !== "owner") return [];
  const progress = setupMarks(setupFacts(S));
  if (!progress.needed) return [];
  return setupSteps().filter((step) => !progress.marks[step]).map((step) => ({
    label: SETUP_LABELS[step] || "Setup",
  }));
}

function morningSections(data) {
  const rows = [...(data.morning || [])];
  if (data.paid && data.paid.items && data.paid.items.length) rows.push(data.paid);
  return rows;
}

function readBriefing() {
  if (!S.voiceOn || !S.briefing || !window.speechSynthesis) return;
  const parts = [];
  for (const section of morningSections(S.briefing)) {
    parts.push(section.title);
    for (const row of section.items) parts.push(row.label);
  }
  for (const line of morningStatusLines(S.briefing)) parts.push(line);
  if (S.briefing.quiet) parts.push("Nothing needs you this morning.");
  else if (S.briefing.rest) parts.push("Nothing else needs you.");
  if (S.briefing.summary) parts.push(S.briefing.summary);
  const text = spokenText(parts.join(". "));
  window.speechSynthesis.cancel();
  const uttered = new SpeechSynthesisUtterance(text);
  window.speechSynthesis.speak(uttered);
}

function printBriefing() {
  const data = S.briefing;
  if (!data) return;
  const lines = morningSections(data).map((section) => {
    const body = section.items.map((row) => `<p>${escapeText(row.label)}</p>`).join("");
    return `<h2>${escapeText(section.title)}</h2>${body}`;
  }).join("");
  const notes = morningStatusLines(data).map((line) => `<p>${escapeText(line)}</p>`).join("");
  const rest = data.quiet
    ? "<p>Nothing needs you this morning.</p>"
    : (data.rest ? "<p>Nothing else needs you.</p>" : "");
  const root = document.getElementById("print-root");
  root.className = "";
  root.innerHTML = `<article>${pretendMoney(S)}${businessBlock(S.docs.profile, logoData())}<h1>This morning</h1>${data.summary ? `<p>${escapeText(data.summary)}</p>` : ""}${lines}${notes}${rest}</article>`;
  window.print();
}

function withListedStamp(row) {
  if (!row || row.tx_hash || row.practice_stamp) return row;
  const listed = (S.practiceStamps || []).find((item) => String(item.bill_id || "") === String(row.bill_id || "") && item.fingerprint);
  if (!listed) return row;
  return { ...row, practice_stamp: listed.fingerprint };
}

function todayReceipts() {
  const today = S.today;
  return (S.docs.receipts || []).filter((row) => (row.date || "") === today);
}

function stampLinks(rows) {
  return (rows || []).map((row) => {
    const vendor = String((row && row.vendor) || "").trim();
    const hasAmount = row && row.amount_cents !== undefined && row.amount_cents !== null && row.amount_cents !== "";
    const amount = hasAmount ? formatCents(row.amount_cents) : "";
    const label = [vendor, amount].filter(Boolean).join(" ") || "Receipt";
    const href = row && row.id ? `#/receipt/${row.id}` : `#/bill/${(row && row.bill_id) || ""}`;
    return { href, label };
  });
}

function stampSpoken(text, links) {
  const names = (links || []).map((link) => String(link.label || "").trim()).filter(Boolean);
  if (!names.length) return text;
  return `${text} ${names.join(". ")}`;
}

function showStampAnswer(text, links) {
  const list = links || [];
  S.stampNote = { text, links: list };
  S.error = "";
  told(stampSpoken(text, list));
}

function finishStampPress(stamped) {
  if (!stamped.length) {
    S.stampNote = null;
    render();
    return;
  }
  const text = stampCountText(stamped.length);
  const links = stampLinks(stamped);
  S.stampNote = { text, links };
  told(stampSpoken(text, links));
}

async function saveAnchor(el) {
  if (S.me.effective_role !== "owner") return;
  const pin = await askPin();
  if (!pin) return;
  const saved = await call("/api/settings/anchor", {
    method: "POST",
    body: { payment_pin: pin, on: Boolean(el.form.elements.on.checked) },
  });
  S.me.anchor_on = saved.on;
  showStampAnswer(stampChoiceText(!!saved.on));
}

async function anchorNow(el) {
  const record = S.docs.receipts.find((row) => row.id === el.dataset.id);
  if (!record || !record.anchor_hash) return;
  const stamped = [];
  try {
    await publishAnchor(record);
    S.error = "";
    stamped.push(record);
  } catch (error) {
    if (!noteWalletNeed(error)) S.error = error.message || "No receipt stamp yet";
  }
  await loadDesk();
  finishStampPress(stamped);
}

async function practiceToday() {
  const rows = todayReceipts();
  const ready = rows.filter((row) => row.anchor_hash && !row.tx_hash && !row.practice_stamp);
  if (!ready.length) {
    showStampAnswer(stampGapText(rows.map(withListedStamp), true));
    return;
  }
  const pin = await askPin();
  if (!pin) return;
  const stamped = [];
  try {
    for (const row of ready) {
      await savePracticeStamp(row, pin);
      stamped.push(row);
    }
    S.error = "";
  } catch (error) {
    if (!noteWalletNeed(error)) S.error = error.message || "No receipt stamp yet";
  }
  await loadDesk();
  finishStampPress(stamped);
}

async function anchorToday() {
  const mode = await serverMode();
  if (!mode) {
    S.error = WALLET_MONEY_REFUSAL;
    S.stampNote = null;
    render();
    return;
  }
  if (mode === "demo") {
    await practiceToday();
    return;
  }
  const rows = todayReceipts();
  const ready = rows.filter((row) => row.anchor_hash && !row.tx_hash);
  if (!ready.length) {
    showStampAnswer(stampGapText(rows, false));
    return;
  }
  const pin = await askPin();
  if (!pin) return;
  const leaves = ready.map((row) => row.anchor_hash);
  const root = await merkleRootHex(leaves);
  const stamped = [];
  try {
    const tx = await sendSelfTransaction(txDataHex(root, "batch"));
    for (let index = 0; index < ready.length; index += 1) {
      ready[index].tx_hash = tx;
      ready[index].merkle_proof = await merkleProof(leaves, index);
      await writeRecord("receipt", ready[index].id, ready[index]);
      await call("/api/anchors", {
        method: "POST",
        body: anchorBody(ready[index], tx, pin),
      });
      stamped.push(ready[index]);
    }
    S.error = "";
  } catch (error) {
    if (!noteWalletNeed(error)) S.error = error.message || "No receipt stamp yet";
  }
  await loadDesk();
  finishStampPress(stamped);
}

async function runVerify() {
  if (!S.pageId) {
    S.verifyResult = null;
    render();
    return;
  }
  const receipt = (S.docs.receipts || []).find((row) => row.bill_id === S.pageId);
  if (!receipt) {
    S.verifyResult = null;
    render();
    return;
  }
  if (!receipt.anchor_hash || !receipt.anchor_salt) {
    S.verifyResult = { ok: false, text: "No receipt stamp yet" };
    render();
    return;
  }
  const again = await receiptHashHex(receipt, receipt.anchor_salt);
  if (receipt.practice_stamp && !receipt.tx_hash) {
    S.verifyResult = again === receipt.anchor_hash
      ? practiceCheck(receipt.practice_stamp, again)
      : { ok: false, text: STAMP_CHANGED };
    render();
    return;
  }
  if (again !== receipt.anchor_hash || !receipt.tx_hash) {
    S.verifyResult = { ok: false, text: again === receipt.anchor_hash ? "No receipt stamp yet" : STAMP_CHANGED };
    render();
    return;
  }
  const tx = await readAnchorTx(receipt.tx_hash);
  const gate = anchorGate(tx, S.me && S.me.anchor_wallet);
  if (!gate.ok) {
    S.verifyResult = { ok: false, text: gate.text };
    render();
    return;
  }
  const parsed = gate.parsed;
  let matches = parsed.hash === receipt.anchor_hash;
  if (!matches && parsed.job === "batch") matches = await proofMatches(receipt.anchor_hash, receipt.merkle_proof || [], parsed.hash);
  S.verifyResult = matches
    ? { ok: true, text: STAMP_SAME }
    : { ok: false, text: STAMP_CHANGED };
  render();
}

function cleanRunIn(value) {
  const choice = String(value || "");
  return choice === "chrome" || choice === "server" ? choice : "";
}

function vendorIsSample(vendor) {
  if (!vendor) return false;
  if (vendor.sample_site) return true;
  const site = vendor.pay_site || vendor.website || "";
  let host = "";
  try { host = new URL(site).host; } catch { host = ""; }
  if (!host) return false;
  const urls = [S.config && S.config.sample_biller_url, S.config && S.config.sample_supplier_url];
  return urls.some((value) => {
    try { return value && new URL(value).host === host; } catch { return false; }
  });
}

function runTarget(vendor) {
  const demo = S.config && S.config.mode === "demo";
  const site = vendorSite(vendor);
  if (demo && (vendorIsSample(vendor) || !site)) return "server";
  return "chrome";
}

function sendExtension(message) {
  const id = S.config && S.config.extension_id;
  if (!id || !window.chrome || !chrome.runtime || !chrome.runtime.sendMessage) {
    return Promise.reject(new Error("Install the Agent Betty extension in this browser."));
  }
  return new Promise((resolve, reject) => {
    chrome.runtime.sendMessage(id, message, (reply) => {
      const err = chrome.runtime.lastError;
      if (err) {
        reject(new Error(err.message || "Install the Agent Betty extension in this browser."));
        return;
      }
      if (!reply || reply.ok === false) {
        reject(new Error((reply && reply.error) || "This browser is not connected."));
        return;
      }
      resolve(reply);
    });
  });
}

async function prepareLogin(login, vendor, browser, pin) {
  const mode = browser === "chrome" ? "chrome" : runTarget(vendor);
  if (mode !== "chrome") {
    const ready = await ensureLoginSecret(login, pin);
    if (!ready) return null;
    return {
      browser_mode: "server",
      device_id: "",
      login: { username: login.username, password: login.password },
    };
  }
  return { browser_mode: "chrome", device_id: S.chromeDevice || "", login: {} };
}

async function releaseChromeLogin(login, pin) {
  const typed = pin || await askPin();
  if (!typed) return false;
  const ready = await ensureLoginSecret(login, typed);
  if (!ready) return false;
  await call("/api/pin/check", { method: "POST", body: { pin: typed } });
  S.chromeLogin = { username: String(login.username || ""), password: String(login.password || "") };
  return true;
}

async function pingChrome() {
  if (!S.config || !S.config.extension_id) return;
  try { S.chromeDevice = sessionStorage.getItem("ab.chromeDevice") || S.chromeDevice || ""; } catch { /* private mode */ }
  const before = S.chromeDesk;
  try {
    const reply = await sendExtension({ type: "ping" });
    S.chromeOnline = !!(reply && reply.ok);
    S.chromeDesk = !!(reply && reply.desk);
    if (reply && reply.device_id) S.chromeDevice = reply.device_id;
  } catch {
    S.chromeOnline = false;
  }
  if (S.screen === "app" && S.chromeDesk !== before) render();
}

async function askDesk() {
  await sendExtension({ type: "ask-desk" });
}

async function loadBrowsers() {
  if (!S.me || S.me.effective_role !== "owner") return;
  const data = await call("/api/extension/browsers");
  S.chromeBrowsers = (data && data.browsers) || [];
}

async function connectChrome() {
  if (!addonBrowser()) {
    S.chromeMessage = ADDON_ONLY;
    render();
    return;
  }
  if (!S.me || S.me.effective_role !== "owner") return;
  const pin = await askPin();
  if (!pin) return;
  const paired = await call("/api/extension/pair", { method: "POST", body: { pin } });
  await sendExtension({
    type: "pair",
    token: paired.token,
    origin: location.origin,
    device_id: paired.device_id,
  });
  S.chromeDevice = paired.device_id || "";
  S.chromeOnline = true;
  try { sessionStorage.setItem("ab.chromeDevice", S.chromeDevice); } catch { /* private mode */ }
  S.chromeMessage = "This browser is connected.";
  await loadBrowsers();
  render();
}

async function revokeChrome(el) {
  const pin = await askPin();
  if (!pin) return;
  await call("/api/extension/revoke", { method: "POST", body: { device_id: el.dataset.id, pin } });
  if (S.chromeDevice === el.dataset.id) {
    S.chromeDevice = "";
    S.chromeOnline = false;
    try { sessionStorage.removeItem("ab.chromeDevice"); } catch { /* private mode */ }
  }
  S.chromeMessage = "That browser was disconnected.";
  await loadBrowsers();
  render();
}

function deskSummary() {
  const due = [];
  const waiting = [];
  for (const bill of S.docs.bills || []) {
    const vendor = (S.docs.vendors || []).find((row) => row.id === bill.vendor_id) || {};
    const item = {
      id: bill.id,
      payee: vendor.legal_name || "",
      amount_cents: bill.amount_cents,
      due: bill.due_date || "",
      status: bill.status,
    };
    if (bill.status === "Approved, waiting for Betty") due.push(item);
    if (bill.status === "Waiting approval") waiting.push(item);
  }
  return {
    bills: due,
    waiting,
    briefing: `${due.length} bills Betty can pay. ${waiting.length} waiting for approval.`,
  };
}

function openDeskPort() {
  const id = S.config && S.config.extension_id;
  if (!id || !window.chrome || !chrome.runtime || !chrome.runtime.connect) return;
  if (S.deskPort) return;
  let port;
  try {
    port = chrome.runtime.connect(id, { name: "betty" });
  } catch {
    return;
  }
  S.deskPort = port;
  port.onDisconnect.addListener(() => {
    if (S.deskPort === port) S.deskPort = null;
  });
  port.onMessage.addListener((message) => {
    if (!message || !message.type) return;
    const type = message.type;
    const body = message.body || {};
    if (type === "summary-request") {
      deskReply(type, deskSummary());
      return;
    }
    if (type === "login-step") {
      const held = S.chromeLogin || {};
      const role = body.role === "password" ? "password" : "username";
      const secret = role === "password" ? String(held.password || "") : String(held.username || "");
      if (!secret) {
        deskReply(type, { ok: false, message: "Open Betty again to send the login" });
        return;
      }
      deskReply(type, { ok: true, secret });
      return;
    }
    if (type === "panel-pay") {
      startPay(body.bill_id)
        .then((row) => deskReply(type, { ok: true, run_id: row && row.id }))
        .catch((error) => deskReply(type, { ok: false, message: error.message || "The request failed." }));
      return;
    }
    if (type === "panel-approve") {
      approveWithPin(body.bill_id, body.pin)
        .then(() => deskReply(type, { ok: true }))
        .catch((error) => deskReply(type, { ok: false, message: error.message || "The request failed." }));
      return;
    }
    if (type === "panel-ask") {
      const id = `p${Date.now().toString(36)}${Math.random().toString(36).slice(2, 8)}`;
      if (!S.panelAnswers) S.panelAnswers = {};
      S.panelAnswers[id] = { pending: true };
      deskReply(type, { ok: true, started: true, id });
      const form = document.createElement("form");
      const input = document.createElement("input");
      input.name = "question";
      input.value = String(body.question || "");
      form.append(input);
      sendAsk(form).then(() => {
        const last = (S.askHistory || []).filter((row) => row.role === "betty").pop();
        S.panelAnswers[id] = { pending: false, text: (last && last.text) || "" };
      }).catch((error) => {
        S.panelAnswers[id] = { pending: false, message: (error && error.message) || "The request failed." };
      });
      return;
    }
    if (type === "panel-ask-poll") {
      const row = (S.panelAnswers && S.panelAnswers[body.id]) || null;
      if (!row) {
        deskReply(type, { ok: false, message: "That question is not running." });
        return;
      }
      if (row.pending) {
        deskReply(type, { ok: true, pending: true });
        return;
      }
      deskReply(type, { ok: true, pending: false, text: row.text || "", message: row.message || "" });
    }
  });
}

function deskReply(request, body) {
  const port = S.deskPort;
  if (!port) return;
  try {
    port.postMessage({ request, body: body || {} });
  } catch {
    S.deskPort = null;
  }
}

async function startPay(billId, browser) {
  watchRun(null);
  S.paySaved = "";
  ensureSampleLogin();
  const blocked = draftPayError(billId);
  if (blocked) throw new Error(blocked);
  const bill = (S.docs.bills || []).find((row) => row.id === billId);
  if (!bill) throw new Error("That bill is not on this desk.");
  if (String(bill.status || "").toLowerCase().startsWith("paid") || (S.runs || []).some((row) => row && row.bill_id === bill.id && row.status === "paid")) {
    throw new Error("This bill is already paid.");
  }
  const vendor = (S.docs.vendors || []).find((row) => row.id === bill.vendor_id) || {};
  const demo = S.config && S.config.mode === "demo";
  const sample = demo && (vendorIsSample(vendor) || !vendorSite(vendor));
  const forceChrome = browser === "chrome";
  const paired = !!(S.chromeOnline && /^[a-f0-9]{16}$/.test(String(S.chromeDevice || "")));
  if ((forceChrome || !sample) && !paired) {
    throw new Error("Add the Betty add-on and pair this computer before paying a real vendor.");
  }
  if (practiceSentenceDue(S, bill, vendor)) throw new Error(practicePayText());
  const login = (S.docs.logins || []).find((row) => row.id === bill.login_id);
  if (!login) throw new Error("This bill has no saved login.");
  if (S.config && S.config.mode === "demo" && !demoSampleUser(login.username)) {
    throw new Error("Demo mode can only use the sample login.");
  }
  const prepared = await prepareLogin(login, vendor, forceChrome ? "chrome" : "");
  if (!prepared) return;
  if (prepared.browser_mode === "chrome") {
    const released = await releaseChromeLogin(login);
    if (!released) return;
  }
  if (prepared.browser_mode !== "chrome" && S.browserHealth === "down") {
    throw new Error("Betty's browser is down. We'll retry; try again in a few minutes.");
  }
  const freshSecurity = (await call("/api/alerts/security")).alerts || [];
  S.security = freshSecurity;
  const rows = [
    ...(S.alertRows || []).filter((row) => row.kind !== "security"),
    ...freshSecurity.map((row) => ({ ...row, kind: "security" })),
  ];
  const blocks = blocksForBill(bill, rows);
  if (blocks.length) {
    const error = new Error(blockText(blocks[0], S.docs.vendors));
    S.errorLink = "#/alerts";
    throw error;
  }
  const started = await call("/api/runs", {
    method: "POST",
    body: {
      bill_id: bill.id,
      vendor_id: bill.vendor_id || "",
      payment_fingerprint: await paymentFingerprint(vendor),
      invoice_number: bill.invoice_number,
      amount_cents: bill.amount_cents,
      payee: vendor.legal_name || "",
      terms_digest: (await billPayTerms(bill)).terms_digest,
      payment_method: vendor.pay_method || "",
      vendor_site: vendorSite(vendor) || vendor.pay_site || vendor.website || "",
      status: bill.status,
      seed_day: companySeedDay(),
      login_id: bill.login_id || login.id || "",
      browser_mode: prepared.browser_mode,
      device_id: prepared.device_id,
      login: prepared.login,
      contact: contactForRun(vendor, S.docs.contacts),
      policy: policyExcerpt(S.docs.policies, bill, vendor),
    },
  });
  S.paySaved = "";
  S.payPin = "";
  S.anchorProof = "";
  S.error = "";
  releaseCap("pay");
  watchRun(started);
  if (S.stoppedBill === bill.id) {
    S.stoppedText = "";
    S.stoppedBill = "";
    sessionStorage.removeItem("ab.stopped");
  }
  bumpIdle();
  render();
  return started;
}

async function payNow(el) {
  await startPay(el.dataset.id);
}

async function payInChrome(el) {
  if (!addonBrowser()) {
    S.error = ADDON_ONLY;
    render();
    return;
  }
  await startPay(el.dataset.id, "chrome");
}

async function payCode(el) {
  const code = String(new FormData(el.form).get("code") || "");
  const row = await call(`/api/runs/${encodeURIComponent(el.dataset.id)}/code`, { method: "POST", body: { code } });
  S.payRun = row;
  render();
}

async function acceptCheck(el) {
  const pin = String(new FormData(el.form).get("pin") || "");
  const row = await call(`/api/runs/${encodeURIComponent(el.dataset.id)}/accept-check`, { method: "POST", body: { payment_pin: pin } });
  S.payRun = row;
  S.runs = mergeRunRow(S.runs, row);
  render();
}

async function payConfirm(el) {
  const pin = String(new FormData(el.form).get("pin") || "");
  const row = await call(`/api/runs/${encodeURIComponent(el.dataset.id)}/confirm`, { method: "POST", body: { payment_pin: pin } });
  holdAnchorProof(row);
  S.payPin = "";
  S.payRun = row;
  S.runs = mergeRunRow(S.runs, row);
  syncPayPoll();
  if (payOutcome(row).kind !== "wait") {
    await settlePay(row);
    return;
  }
  render();
}

async function payCancel(el) {
  const row = await call(`/api/runs/${encodeURIComponent(el.dataset.id)}/cancel`, { method: "POST", body: {} });
  S.payPin = "";
  S.anchorProof = "";
  S.payRun = row;
  render();
}

function vendorSite(vendor) {
  if (vendor.pay_site) return vendor.pay_site;
  if (vendor.sample_site && S.config && S.config.sample_biller_url) return S.config.sample_biller_url;
  return vendor.website || "";
}

function loginFor(vendor) {
  const tagged = (S.docs.logins || []).find((row) => row.vendor_id === vendor.id);
  if (tagged) return tagged;
  const bill = (S.docs.bills || []).find((row) => row.vendor_id === vendor.id && row.login_id);
  if (bill) {
    const found = (S.docs.logins || []).find((row) => row.id === bill.login_id);
    if (found) return found;
  }
  if (S.config && S.config.mode === "demo") {
    return (S.docs.logins || []).find((row) => row.sample || row.username === "demo-bakery") || null;
  }
  return null;
}

function vendorMax(vendorId) {
  const rule = (S.autoRules || []).find((row) => row.active && row.vendor_id === vendorId);
  return rule ? Number(rule.max_cents) : -1;
}

function billAmountOff(bill) {
  return (S.alertRows || []).some((row) => {
    if (row.rule !== "amount_off" || (row.status || "open") !== "open") return false;
    const raw = row.bill_ids;
    const ids = Array.isArray(raw) ? raw.map(String) : (typeof raw === "string" && raw ? raw.split(",").filter(Boolean) : []);
    if (ids.length) return ids.includes(bill.id);
    return !!row.vendor_id && row.vendor_id === bill.vendor_id;
  });
}

function syncAutopayPoll() {
  clearInterval(S.autopayTimer);
  S.autopayTimer = null;
  const run = S.autopayRun;
  if (S.screen !== "app" || !run || !run.id) return;
  if (AUTOPAY_DONE.has(run.status)) return;
  S.autopayTimer = setInterval(() => {
    pollAutopay().catch((error) => {
      S.error = (error && error.message) || "Something went wrong.";
      render();
    });
  }, 2000);
}

function companySeedDay() {
  const saved = S.docs && S.docs.profile && S.docs.profile.seed_day;
  if (/^\d{4}-\d{2}-\d{2}$/.test(String(saved || ""))) return String(saved);
  const origin = sampleCompany(SEED_ANCHOR);
  for (const bill of S.docs.bills || []) {
    const seed = (origin.bills || []).find((row) => row && row.id === bill.id);
    if (!seed) continue;
    const day = seedDayForShift(seed.due_date, bill.due_date);
    if (day) return day;
  }
  return "";
}

function noteAutopay(rows) {
  const next = [...(S.autopayBoard || [])];
  for (const row of autopayBoard(rows)) {
    const at = next.findIndex((item) => item.vendor_id === row.vendor_id);
    if (at >= 0) next[at] = row;
    else next.push(row);
  }
  S.autopayBoard = next;
}

async function launchAutopay(path, body, pin) {
  const payload = { ...body };
  if (pin) payload.payment_pin = pin;
  const started = await call(path, { method: "POST", body: payload });
  if (started && started.vendors) noteAutopay(started.vendors);
  S.autopaySkipped = (started && started.not_checked) || [];
  S.autopayVendor = body.vendor_id || "";
  S.autopayStamped = "";
  S.error = "";
  releaseCap("autopay");
  watchRun(started, "autopay");
  bumpIdle();
  render();
}

async function pollAutopay() {
  const run = S.autopayRun;
  if (!run || !run.id) return;
  const row = await call(`/api/runs/${encodeURIComponent(run.id)}`);
  const prev = S.autopayRun || {};
  const paint = pollPaint(pollHold(), prev, row);
  S.autopayRun = row;
  if (AUTOPAY_DONE.has(row.status)) {
    clearInterval(S.autopayTimer);
    S.autopayTimer = null;
    bumpIdle();
    await settleAutopay(row);
    return;
  }
  if (paint) render();
}

async function remindAutopay(vendor) {
  if (!vendor) return;
  const dues = [...new Set((S.docs.bills || [])
    .filter((bill) => bill.vendor_id === vendor.id && bill.status !== "Paid" && bill.due_date)
    .map((bill) => bill.due_date))];
  if (!dues.length) return;
  await call("/api/autopay/remind", { method: "POST", body: { vendor_id: vendor.id, dues } });
}

async function stampMatch(match, screenshot, run) {
  const bill = (S.docs.bills || []).find((row) => row.id === match.bill_id);
  if (!bill || !match.conf_number || bill.status === "Paid") return;
  bill.status = "Paid";
  bill.paid_date = match.paid_date || "";
  bill.conf_number = match.conf_number;
  bill.by_hand = false;
  await putBill(bill, "paid_stamp");
  const vendor = (S.docs.vendors || []).find((row) => row.id === bill.vendor_id) || {};
  const png = typeof screenshot === "string" && screenshot.startsWith("iVBOR") ? screenshot : "";
  const image = png ? `data:image/png;base64,${png}` : "";
  const stamp = Date.now();
  const receiptId = `r-${bill.id}-${stamp}`;
  const receipt = {
    conf_number: match.conf_number,
    amount_cents: match.amount_cents,
    paid_date: match.paid_date || "",
    page_host: match.page_host || "",
    screenshot: png,
  };
  const anchored = await anchorFields(bill, receipt);
  await writeRecord("receipt", receiptId, {
    id: receiptId,
    bill_id: bill.id,
    vendor: vendor.legal_name || "",
    conf_number: match.conf_number,
    amount_cents: match.amount_cents,
    date: match.paid_date,
    host: match.page_host,
    result: "Paid",
    reasons: [],
    image,
    model: receiptModel(run, S.config && S.config.ai_mode),
    ...anchored,
  });
  await writeRecord("history", `h-${bill.id}-${stamp}`, {
    id: `h-${bill.id}-${stamp}`,
    bill_id: bill.id,
    vendor: vendor.legal_name || "",
    paid_date: match.paid_date,
    amount_cents: match.amount_cents,
    conf_number: match.conf_number,
    approved_by: bill.approved_by || "",
    status: "Paid",
    by_hand: false,
    receipt_id: receiptId,
    model: receiptModel(run, S.config && S.config.ai_mode),
  });
}

async function settleAutopay(row) {
  if (!row || S.autopayAdvanced === row.id) return;
  S.autopayAdvanced = row.id;
  if (S.autopayStamped !== row.id) {
    S.autopayStamped = row.id;
    if (row.status === "done" && row.autopay && (row.autopay.state === "on" || row.autopay.state === "off")) {
      const vendor = (S.docs.vendors || []).find((item) => item.id === (row.autopay.vendor_id || S.autopayVendor));
      if (vendor) {
        vendor.biller_autopay = row.autopay.state;
        await saveExisting("vendor", vendor);
        if (row.autopay.state === "on") await remindAutopay(vendor);
      }
    }
    const foundOff = (row.alerts || []).some((item) => item && item.rule === "autopay_off");
    if (foundOff) {
      const vendor = (S.docs.vendors || []).find((item) => item.id === (row.vendor_id || S.autopayVendor));
      if (vendor && vendor.biller_autopay === "on" && vendor.autopay_seen !== "off") {
        vendor.autopay_seen = "off";
        await saveExisting("vendor", vendor);
      }
    }
    if (row.status === "paid") {
      const shot = (row.receipt && row.receipt.screenshot) || "";
      for (const match of row.matches || []) await stampMatch(match, shot, row);
      const vendor = (S.docs.vendors || []).find((item) => item.id === S.autopayVendor);
      if (vendor) await remindAutopay(vendor);
    }
    if (row.status === "paid" || row.status === "needs_review" || row.status === "done") await refreshAlerts();
  }
  const label = autopayEndLabel(row.status);
  if (label) noteAutopay([{ vendor_id: row.vendor_id || S.autopayVendor || "", status: label }]);
  const next = (S.autopayQueue || []).shift();
  if (next && autopayContinues(row.status)) {
    await launchAutopay("/api/autopay/check", next, "");
    return;
  }
  await loadDesk();
  if (!pollBlocked(pollHold())) render();
}

async function beginAutopay(el, on) {
  if (!S.me || S.me.effective_role !== "owner") return;
  if (payBusy() || autopayBusy()) {
    S.error = "A pay run is already going.";
    render();
    return;
  }
  ensureSampleLogin();
  const vendor = (S.docs.vendors || []).find((row) => row.id === el.dataset.id);
  if (!vendor) return;
  if (runTarget(vendor) !== "chrome" && practiceVendorBlocked(S, vendor)) {
    S.practiceHeld = (S.docs.bills || []).filter((bill) => {
      return bill && bill.vendor_id === vendor.id && !String(bill.status || "").toLowerCase().startsWith("paid");
    });
    S.error = practicePayText();
    render();
    return;
  }
  const login = loginFor(vendor);
  if (!login) {
    S.error = "This vendor has no saved login.";
    render();
    return;
  }
  if (S.config && S.config.mode === "demo" && !demoSampleUser(login.username)) {
    S.error = "Demo mode can only use the sample login.";
    render();
    return;
  }
  const site = vendorSite(vendor);
  if (!site) {
    S.error = "This vendor has no site set.";
    render();
    return;
  }
  const pin = await askPin();
  if (!pin) return;
  const prepared = await prepareLogin(login, vendor, "", pin);
  if (!prepared) return;
  if (prepared.browser_mode === "chrome") {
    const released = await releaseChromeLogin(login, pin);
    if (!released) return;
  }
  S.autopayQueue = [];
  await launchAutopay("/api/autopay/setup", {
    on,
    vendor_id: vendor.id,
    vendor_site: site,
    browser_mode: prepared.browser_mode,
    device_id: prepared.device_id,
    login: prepared.login,
    today: S.today || todayYMD(),
    seed_day: companySeedDay(),
    max_cents: vendorMax(vendor.id),
    bills: [],
  }, pin);
}

async function autopaySetup(el) {
  await beginAutopay(el, true);
}

async function autopayOff(el) {
  await beginAutopay(el, false);
}

function practiceAutopaySplit(group, body) {
  const named = [];
  const kept = [];
  const host = hostOf(group.site);
  const seen = new Set();
  const consider = (bill, vendor, fromJob) => {
    if (!bill || !bill.id || seen.has(bill.id)) return;
    seen.add(bill.id);
    if (practiceSentenceDue(S, bill, vendor)) {
      named.push(bill);
      return;
    }
    if (fromJob) kept.push(bill);
  };
  for (const item of body.bills || []) {
    const bill = (S.docs.bills || []).find((row) => row && row.id === item.id) || item;
    const vendor = (S.docs.vendors || []).find((row) => row && row.id === (bill.vendor_id || item.vendor_id)) || {};
    consider(bill, vendor, true);
  }
  for (const vendor of S.docs.vendors || []) {
    if (!vendor || vendor.active === false) continue;
    if (hostOf(vendorSite(vendor)) !== host) continue;
    for (const bill of S.docs.bills || []) {
      if (!bill || bill.vendor_id !== vendor.id) continue;
      if (String(bill.status || "").toLowerCase().startsWith("paid")) continue;
      consider(bill, vendor, false);
    }
  }
  const keptIds = new Set(kept.map((bill) => bill.id));
  return {
    named,
    bills: (body.bills || []).filter((item) => item && keptIds.has(item.id)),
  };
}

function autopayCheckBody(group) {
  const login = group.vendors.map(loginFor).find(Boolean);
  if (!login) return null;
  if (S.config && S.config.mode === "demo" && !demoSampleUser(login.username)) return null;
  const mode = runTarget(group.vendors[0]);
  const bills = [];
  for (const vendor of group.vendors) {
    for (const bill of S.docs.bills || []) {
      if (bill.vendor_id !== vendor.id || bill.status === "Paid") continue;
      bills.push({
        id: bill.id,
        invoice_number: bill.invoice_number || "",
        amount_cents: bill.amount_cents,
        due_date: bill.due_date || "",
        payee: vendor.legal_name || "",
        vendor_id: vendor.id,
        amount_off: billAmountOff(bill),
        max_cents: vendorMax(vendor.id),
      });
    }
  }
  const chrome = mode === "chrome";
  return {
    vendor_id: group.vendors[0].id,
    vendor_site: group.site,
    browser_mode: chrome ? "chrome" : "server",
    device_id: chrome ? (S.chromeDevice || "") : "",
    login: chrome ? {} : { username: login.username, password: login.password },
    today: S.today || todayYMD(),
    seed_day: companySeedDay(),
    max_cents: vendorMax(group.vendors[0].id),
    bills,
  };
}

async function autopayCheck() {
  const role = S.me && S.me.effective_role;
  if (role !== "owner" && role !== "approver") return;
  if (payBusy() || autopayBusy()) {
    S.error = "A pay run is already going.";
    render();
    return;
  }
  ensureSampleLogin();
  const vendors = (S.docs.vendors || []).filter((vendor) => vendor.biller_autopay === "on" && vendor.active !== false);
  if (!vendors.length) {
    S.error = "No vendor has biller autopay on.";
    render();
    return;
  }
  const groups = new Map();
  for (const vendor of vendors) {
    const site = vendorSite(vendor);
    const host = hostOf(site);
    if (!host) continue;
    if (!groups.has(host)) groups.set(host, { site, vendors: [] });
    groups.get(host).vendors.push(vendor);
  }
  const jobs = [];
  const skipped = [];
  let chromeLogin = null;
  const pending = [];
  for (const group of groups.values()) {
    const login = group.vendors.map(loginFor).find(Boolean);
    if (login && !login.sample && !login.password) pending.push(login);
  }
  let pin = "";
  if (pending.length) {
    pin = await askPin();
    if (!pin) return;
    for (const login of pending) {
      if (!(await ensureLoginSecret(login, pin))) return;
    }
  }
  const named = [];
  for (const group of groups.values()) {
    const body = autopayCheckBody(group);
    if (!body) {
      for (const vendor of group.vendors) skipped.push({ vendor_id: vendor.id, status: "skipped: no login" });
      continue;
    }
    const split = practiceAutopaySplit(group, body);
    named.push(...split.named);
    if (!split.bills.length) continue;
    body.bills = split.bills;
    if (body.browser_mode === "chrome" && !chromeLogin) {
      chromeLogin = group.vendors.map(loginFor).find(Boolean) || null;
    }
    jobs.push(body);
  }
  S.practiceHeld = named;
  S.autopayBoard = autopayBoard(skipped);
  if (!jobs.length) {
    S.error = "";
    render();
    return;
  }
  if (chromeLogin) {
    const released = await releaseChromeLogin(chromeLogin, pin);
    if (!released) return;
  }
  S.autopayQueue = jobs.slice(1);
  await launchAutopay("/api/autopay/check", jobs[0], "");
}

async function autopayConfirm(el) {
  const pin = String(new FormData(el.form).get("pin") || "");
  const row = await call(`/api/runs/${encodeURIComponent(el.dataset.id)}/confirm`, { method: "POST", body: { payment_pin: pin } });
  holdAnchorProof(row);
  S.autopayRun = row;
  bumpIdle();
  render();
}

async function autopayCode(el) {
  const code = String(new FormData(el.form).get("code") || "");
  const row = await call(`/api/runs/${encodeURIComponent(el.dataset.id)}/code`, { method: "POST", body: { code } });
  S.autopayRun = row;
  bumpIdle();
  render();
}

async function autopayCancel(el) {
  const row = await call(`/api/runs/${encodeURIComponent(el.dataset.id)}/cancel`, { method: "POST", body: {} });
  S.autopayRun = row;
  if (AUTOPAY_DONE.has(row.status)) {
    clearInterval(S.autopayTimer);
    S.autopayTimer = null;
    bumpIdle();
    await settleAutopay(row);
  }
  render();
}

async function payTest() {
  const pin = await askPin();
  if (!pin) return;
  const select = document.querySelector('select[name="pay"]');
  const model = select ? select.value : ((S.me.models || {}).pay || "");
  const res = await call("/api/settings/pay-test", { method: "POST", body: { payment_pin: pin, model } });
  S.payTestMessage = res.message || "";
  S.payTestCount = typeof res.passed === "number" ? `${res.passed} of 3 passed.` : "";
  await refreshMe();
  render();
}

async function modelCheck(el) {
  const model = el.dataset.id || "";
  const checkBody = { model };
  const checkNote = await jobNote("model-check", model, model);
  if (checkNote) checkBody.note = checkNote;
  const posted = await call("/api/lightchain/model-check", { method: "POST", body: checkBody });
  const data = await waitAi(posted);
  if (jobInterrupted(data)) {
    await showInterrupt(posted && posted.ai_job, { kind: "model-check", id: model, typed: model }, data);
    return;
  }
  if (data && !data.taken && posted && posted.ai_job) {
    await placeFinished(posted.ai_job, { kind: "model-check", id: model, typed: model }, data);
  }
  if (!data || data.taken) return;
  if (data.status === "works" || data.status === "failed") {
    S.modelChecks = { ...S.modelChecks, [model]: data.status };
    S.modelMessage = data.status === "works"
      ? `Checked: works.${data.job_id ? " Job " + data.job_id + "." : ""}`
      : "Checked: failed.";
  } else {
    S.modelMessage = data.message || "The check did not finish.";
  }
  await loadBudget();
  render();
}

async function saveAiBudget(el) {
  const pin = await askPin();
  if (!pin) return;
  const budget = String(new FormData(el.form).get("budget") || "").trim();
  const saved = await call("/api/settings/ai-budget", { method: "POST", body: { payment_pin: pin, budget } });
  S.me.ai_budget_lcai = saved.budget_lcai;
  await loadBudget();
  render();
}

async function testKey() {
  if (!S.config || !S.config.has_lightchain_key) {
    told("Add your key first");
    return;
  }
  const keyNote = await jobNote("key-test", "key", "");
  const res = await api("/api/lightchain/test", { method: "POST", body: keyNote ? { note: keyNote } : {} });
  let data = res.data || {};
  if (res.ok && data.ai_job) {
    const saved = await waitAi(data);
    if (saved && !saved.taken && !jobInterrupted(saved)) {
      await placeFinished(data.ai_job, { kind: "key-test", id: "key", typed: "" }, saved);
    }
    data = saved || data;
  }
  if (!data || data.taken) return;
  S.keyMessage = data.message || (data.ok ? `Key answered. Job ${data.job_id}.` : "The test failed.");
  render();
}

async function enablePush() {
  try {
    const key = await call("/api/push/public-key");
    if (!key.public_key || !("serviceWorker" in navigator) || !("PushManager" in window)) {
      told("Push isn't available in this browser yet.");
      return;
    }
    const ready = await navigator.serviceWorker.ready;
    const sub = await ready.pushManager.subscribe({
      userVisibleOnly: true,
      applicationServerKey: urlB64ToBytes(key.public_key),
    });
    const json = sub.toJSON();
    await call("/api/push/subscribe", { method: "POST", body: { endpoint: sub.endpoint, keys: json.keys } });
    S.error = "";
    told("Saved");
  } catch (error) {
    const name = error && error.name;
    const message = String((error && error.message) || "");
    if (name === "NotAllowedError" || name === "NotSupportedError" || /denied|permission|not allowed/i.test(message)) {
      told("This browser blocks notifications: here is how to allow them");
      return;
    }
    throw error;
  }
}

function urlB64ToBytes(value) {
  const pad = "=".repeat((4 - (value.length % 4)) % 4);
  const b64 = (value + pad).replace(/-/g, "+").replace(/_/g, "/");
  const raw = atob(b64);
  const out = new Uint8Array(raw.length);
  for (let i = 0; i < raw.length; i += 1) out[i] = raw.charCodeAt(i);
  return out;
}

function alertFilter() {
  S.alertFilter = {
    severity: valueOf("alert-sev"),
    status: valueOf("alert-status"),
    vendor: valueOf("alert-vendor"),
  };
  render();
}

async function setAlert(el, status) {
  const id = el.dataset.id;
  const kind = el.dataset.kind;
  const row = kind === "security"
    ? (S.security || []).find((item) => item.id === id)
    : (S.alertRows || []).find((item) => item.id === id);
  const gate = row ? { ...row, kind: kind || row.kind } : null;
  if (gate && gate.severity === "critical" && status === "dismissed") return;
  if (kind === "security") {
    const action = status === "checked" ? "checked" : status === "snoozed" ? "snooze" : "dismiss";
    const body = { action, for: el.dataset.for || "day" };
    if (gate && ownerMustCheck(gate) && (action === "checked" || action === "snooze")) {
      const pin = await askPin();
      if (!pin) return;
      body.payment_pin = pin;
    }
    await call(`/api/alerts/security/${encodeURIComponent(id)}`, { method: "POST", body });
    S.security = (await call("/api/alerts/security")).alerts;
    rememberActivity(await call("/api/activity"));
    if (action === "checked" && row && row.rule === "vendor_changed") {
      const vendor = (S.docs.vendors || []).find((item) => item.id === row.vendor_id);
      if (vendor) {
        vendor.approved_fp = vendor.payment_fp || vendor.approved_fp || "";
        vendor.payment_changed = false;
        await saveExisting("vendor", vendor, null, { action: "vendor_change", target: vendor.id });
      }
    }
  } else {
    if (row && row.severity === "critical" && status === "checked") {
      const pin = await askPin();
      if (!pin) return;
      await call(`/api/alerts/bill/${encodeURIComponent(id)}`, { method: "POST", body: { action: "checked", payment_pin: pin } });
      rememberActivity(await call("/api/activity"));
    }
    const state = alertStateOf(S.docs.alerts);
    const entries = { ...(state.entries || {}) };
    entries[id] = {
      status: status === "snoozed" ? "snoozed" : status === "checked" ? "checked" : "dismissed",
      snooze_until: status === "snoozed" ? addDays(S.today, el.dataset.for === "week" ? 7 : 1) : "",
    };
    const next = { ...state, id: "alert-state", entries };
    await writeRecord("alert", "alert-state", next);
    const local = (S.docs.alerts || []).find((item) => item.id === "alert-state");
    if (local) Object.assign(local, next);
    else S.docs.alerts.push(next);
    if (!(row && row.severity === "critical" && status === "checked")) {
      await call("/api/activity", {
        method: "POST",
        body: { action: status === "snoozed" ? "alert_snooze" : status === "checked" ? "alert_checked" : "alert_dismiss", target: id },
      });
    }
  }
  S.error = "";
  S.errorLink = "";
  await refreshAlerts();
  render();
}

function valueOf(id) {
  const el = document.getElementById(id);
  return el ? el.value : "";
}

function wait(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}
