import { formatStamp } from "./dates.js?v=20261225-13";
import { billMoney, esc } from "./format.js?v=20261225-13";
import { jobLinkHtml } from "./job-link.js?v=20261225-13";
import { codePlain } from "./words.js?v=20261225-13";
import { meetingView } from "./meeting.js";
import { connectForm, connectedLine } from "./xconnect.js";
import { postCount } from "./xcount.js";
import { THINKING } from "./aijob.js?v=20261225-13";
import { keep } from "./program.js?v=20261225-13";

/* One list. A later picture is a new row here, and the pages pick it up. */
export const HELPER_ART = keep([
  { skills: ["site_check", "site_update"], src: "/brand/helpers/badge-web.png" },
  { skills: ["social_post"], src: "/brand/helpers/badge-social.png" },
  { skills: ["stock_watch"], src: "/brand/helpers/badge-inventory.png" },
]);

const COLORS = ["#1f6f8b", "#6b4c7a", "#2f6b4f", "#8a5a2b", "#3d4f8a", "#7a3e4a"];

export function helpersOn(profile, mode) {
  const flag = profile && Object.prototype.hasOwnProperty.call(profile, "helpers_on") ? profile.helpers_on : undefined;
  if (flag === true) return true;
  if (flag === false) return false;
  return mode === "demo";
}

export function pictureFor(skills) {
  const have = new Set(Array.isArray(skills) ? skills : []);
  for (const row of HELPER_ART) {
    if (row.skills.some((id) => have.has(id))) return row.src;
  }
  return "";
}

export function badgeColor(name) {
  const text = String(name || "A");
  let n = 0;
  for (let i = 0; i < text.length; i += 1) n = (n + text.charCodeAt(i)) % COLORS.length;
  return COLORS[n];
}

export function shownHelper(name) {
  const text = String(name || "").trim();
  return text ? `${text}.betty` : "Helper";
}

function waitingJob(job) {
  const state = String((job && job.state) || "");
  return state === "waiting" || state === "draft" || state === "proposed";
}

export function helperMorning(docs) {
  const jobs = (docs && docs.helperJobs) || [];
  const helpers = (docs && docs.helpers) || [];
  const items = [];
  for (const job of jobs) {
    if (!job || !waitingJob(job)) continue;
    const helper = helpers.find((row) => row && row.id === job.helper_id) || {};
    const name = shownHelper(helper.name || job.helper_name || "");
    const href = `#/helpers/${encodeURIComponent(job.helper_id || "")}`;
    if (job.state === "proposed") {
      items.push({ title: `${name} has a task waiting for an answer`, href, verb: "Answer" });
      continue;
    }
    items.push({
      title: `${name} has a draft waiting for a yes`,
      href,
      verb: "Review",
    });
  }
  return items;
}

function mark(name, skills) {
  const src = pictureFor(skills);
  if (src) return `<img class="helper-face" src="${esc(src)}" alt="" width="96" height="96">`;
  const letter = String(name || "?").trim().slice(0, 1).toUpperCase() || "?";
  return `<span class="helper-letter" style="background:${esc(badgeColor(name))}">${esc(letter)}</span>`;
}

const LINE_SKILLS = {
  helper_check: ["site_check", "site_update"],
  helper_read: ["site_check", "site_update"],
  helper_undo: ["site_update"],
  helper_stock: ["stock_watch"],
  helper_said: ["social_post"],
};

function ownsLine(row, helper, jobs) {
  if (!row) return false;
  if (row.target === helper.id || (jobs || []).some((jobRow) => jobRow && jobRow.id === row.target)) return true;
  const action = String(row.action || "");
  const skills = new Set(helper.skills || []);
  const target = String(row.target || "");
  if (action === "helper_draft" || action === "helper_publish" || action === "helper_refuse") {
    if (target === "x" || target === "facebook" || target === "instagram") return skills.has("social_post");
    if (target.startsWith("/")) return skills.has("site_update") || skills.has("site_check");
    return false;
  }
  const wanted = LINE_SKILLS[action];
  return Array.isArray(wanted) && wanted.some((skill) => skills.has(skill));
}

function lastLine(helper, docs, activity) {
  const jobs = ((docs && docs.helperJobs) || []).filter((job) => job && job.helper_id === helper.id);
  const waiting = jobs.find(waitingJob);
  if (waiting) return "A draft is waiting for a yes";
  const rows = (activity || []).filter((row) => row && row.target === helper.id);
  const latest = rows[rows.length - 1];
  if (latest) return codePlain(latest.action);
  if (helper.paused) return "Paused";
  return "Nothing yet";
}

function readDraft(helperId) {
  try {
    const parsed = JSON.parse(sessionStorage.getItem("ab.helperForm") || "null");
    if (parsed && parsed.id === helperId) return parsed;
  } catch { /* private mode keeps the form on this page */ }
  return null;
}

function skillBoxes(skills, selected) {
  const picked = new Set(selected || []);
  return (skills || []).map((row) => {
    const id = String(row.id || "");
    const on = picked.has(id) ? " checked" : "";
    return `<label class="check"><input type="checkbox" name="skill" value="${esc(id)}" data-action="helper-type" data-live="1"${on}>${esc(row.name || id)}</label>`;
  }).join("");
}

function wordpressLink(s, helper) {
  if (!s || !helper || (s.config && s.config.mode === "demo")) return null;
  const draft = readDraft(helper.id);
  const chosen = draft && draft.connection_id != null ? draft.connection_id : (helper.connection_id || "");
  const row = ((s.docs && s.docs.connections) || []).find((item) => item && item.id === chosen);
  if (!row || row.kind !== "wordpress" || !row.site || !row.user) return null;
  return row;
}

function connectionOptions(docs, selected) {
  const rows = (docs && docs.connections) || [];
  const options = [`<option value="">No connection</option>`];
  for (const row of rows) {
    if (!row || !row.id) continue;
    const label = row.name || row.host || row.site || "Saved connection";
    const on = row.id === selected ? " selected" : "";
    options.push(`<option value="${esc(row.id)}"${on}>${esc(label)}</option>`);
  }
  return options.join("");
}

function stockClosed(s, look) {
  if (s.officeSupported === false) return "";
  if (look.closed) return look.closed;
  if (look.open) return "";
  return "The desk is closed. This check is not running.";
}

function siteBlock(s, helper) {
  const skills = helper.skills || [];
  if (!skills.includes("site_check")) return "";
  const report = s.siteReport || {};
  const url = s.siteUrl || "";
  const demo = !!(s.config && s.config.mode === "demo");
  const links = (report.links || []).map((row) => `<li>${esc(row.state)}: ${esc(row.url)}</li>`).join("");
  const findings = (report.findings || []).map((row) => `<li>${esc(row.quote)} — ${esc(row.why)}</li>`).join("");
  const running = !!(report.word_job && !report.words_checked);
  const wordsButton = report.plan && !report.words_checked && !running && report.word_pages !== 0
    ? (s.siteWordsBusy
      ? `<button type="button" class="btn ghost" disabled>${esc(THINKING)}</button>`
      : `<button type="button" class="btn ghost" data-action="helper-site-words">Check the words</button>`)
    : "";
  const stop = running
    ? `<button type="button" class="btn ghost" data-action="helper-site-stop">Stop</button>`
    : "";
  const outside = demo ? `<p>The demo opens no outside site.</p>` : "";
  const practice = demo ? `<button type="button" class="btn" data-action="helper-practice-check">Check the practice site</button>` : "";
  const stamp = report.stamp ? `<p>${esc(report.stamp)}</p>` : "";
  const old = report.old ? `<p>Old fact: ${esc(report.old)}</p>` : "";
  return `<h3>Website</h3>${outside}<form class="stack"><label>Site address<input name="site_url" maxlength="300" data-action="helper-site-type" data-live="1" value="${esc(url)}"></label><p class="row"><button type="button" class="btn" data-action="helper-site-check">Check links</button>${practice}</p></form><p>The link check uses no AI.</p>${stamp}${old}${report.sentence ? `<p>${esc(report.sentence)}</p>` : ""}${report.plan ? `<p>${esc(report.plan)}</p>` : ""}${report.words ? `<p>${esc(report.words)}</p>` : ""}${links ? `<ul>${links}</ul>` : ""}${findings ? `<ul>${findings}</ul>` : ""}${wordsButton}${stop}`;
}

function changeNames(draft) {
  // An added paragraph leaves the line above it as it is, so that line is not called old.
  return draft.op === "add_after" ? ["Under this line", "Add"] : ["Old", "New"];
}

export function copyLines(draft) {
  const [first, second] = changeNames(draft);
  const top = [draft.address || draft.path || ""];
  if (draft.op === "post") return top.concat(draft.title || "", draft.new_words || "").join("\n");
  return top.concat(first, draft.old_words || "", second, draft.new_words || "").join("\n");
}

function changeBlock(s, helper) {
  const skills = helper.skills || [];
  if (!skills.includes("site_update")) return "";
  const draft = s.siteDraft || {};
  const demo = !!(s.config && s.config.mode === "demo");
  const pages = s.practicePages || [];
  const chosen = s.sitePath || "";
  const options = [`<option value="">Choose a page</option>`].concat(pages.map((row) => {
    const on = row.path === chosen ? " selected" : "";
    return `<option value="${esc(row.path)}"${on}>${esc(row.title)} ${esc(row.path)}</option>`;
  }));
  const listed = pages.map((row) => `<li>${row.stamp ? `${esc(row.stamp)} ` : ""}${esc(row.title)} ${esc(row.path)}</li>`).join("");
  const op = s.siteOp || "replace";
  const wordpress = wordpressLink(s, helper);
  const steps = demo ? "" : `<h3>WordPress</h3><p>WordPress 5.6 or later. Make a separate user with the Editor role, not an administrator. The application password can do whatever that user can do. Use HTTPS. Betty reads the site to test the connection. She does not write a test page. The password is sent for one call and is not written in the log.</p><form class="stack" data-wp-connect="1"><label>Site<input name="wp_site" type="url" maxlength="300" autocomplete="off"></label><label>User<input name="wp_user" maxlength="60" autocomplete="off"></label><label>Application password<input name="wp_secret" type="password" maxlength="255" autocomplete="new-password"></label><p class="row"><button type="button" class="btn" data-action="helper-wp-save">Save this connection</button><button type="button" class="btn ghost" data-action="helper-wp-read">Read the site</button></p></form>`;
  const publish = `<p class="row"><button type="button" class="btn" data-action="helper-site-publish">Publish this change</button><button type="button" class="btn ghost" data-action="helper-site-dont">Don't</button></p>`;
  const copy = `<p>Copy this text</p><textarea readonly rows="6">${esc(copyLines(draft))}</textarea><p class="row"><button type="button" class="btn" data-action="helper-site-copy">Copy this text</button><button type="button" class="btn ghost" data-action="helper-site-dont">Don't</button></p>`;
  const undo = draft.published ? `<button type="button" class="btn ghost" data-action="helper-site-undo">Undo</button>` : "";
  const siteMarks = (draft.marks || []).map((token) => `<li>${esc(token)}</li>`).join("");
  const review = draft.mark ? `<h4>Review</h4>${draft.stamp ? `<p>${esc(draft.stamp)}</p>` : ""}<p>${esc(draft.title || "")} ${esc(draft.address || draft.path || "")}</p><div class="row">${draft.op === "post" ? "" : `<div><p><b>${changeNames(draft)[0]}</b></p><p>${esc(draft.old_words || "")}</p></div>`}<div><p><b>${changeNames(draft)[1]}</b></p><p>${esc(draft.new_words || "")}</p></div></div>${draft.check ? `<p>${esc(draft.check)}</p>` : ""}${siteMarks ? `<ul>${siteMarks}</ul>` : ""}${draft.published ? undo : (wordpress || demo ? publish : copy)}` : "";
  const paste = !draft.mark && draft.new_words ? `<textarea readonly rows="4">${esc(draft.new_words)}</textarea>` : "";
  const practice = demo ? `<button type="button" class="btn" data-action="helper-practice-pages">Show the practice pages</button>` : "";
  return `<h3>Website change</h3>${steps}<p>Nothing is published until you tap that text.</p>${practice}${listed ? `<ul>${listed}</ul>` : ""}<form class="stack" data-site-draft="1"><label>Page<select name="site_path" data-action="helper-draft-type" data-live="1">${options.join("")}</select></label><label>What to do<select name="site_op" data-action="helper-draft-type" data-live="1"><option value="replace"${op === "replace" ? " selected" : ""}>Replace these words</option><option value="add_after"${op === "add_after" ? " selected" : ""}>Add a paragraph after</option><option value="post"${op === "post" ? " selected" : ""}>New post</option></select></label><label>What should change<textarea name="site_change" maxlength="2000" data-action="helper-draft-type" data-live="1">${esc(s.siteChange || "")}</textarea></label><label>Words on the page<textarea name="site_old" maxlength="2000" data-action="helper-draft-type" data-live="1">${esc(s.siteOld || "")}</textarea></label><label>New words<textarea name="site_new" maxlength="2000" data-action="helper-draft-type" data-live="1">${esc(s.siteNew || "")}</textarea></label><label>Title for a new post<input name="site_title" maxlength="120" data-action="helper-draft-type" data-live="1" value="${esc(s.siteTitle || "")}"></label>${s.drafting ? `<button type="button" class="btn" data-action="helper-site-draft" disabled>${esc(THINKING)}</button>` : `<button type="button" class="btn" data-action="helper-site-draft">Make a draft</button>`}</form>${draft.sentence ? `<p>${esc(draft.sentence)}</p>` : ""}${draft.note ? `<p>${esc(draft.note)}</p>` : ""}${paste}${review}`;
}

function xLink(s, helper) {
  if (!s || !helper || (s.config && s.config.mode === "demo")) return null;
  const row = ((s.docs && s.docs.connections) || []).find((item) => item && item.id === (helper.connection_id || ""));
  if (!row || row.kind !== "x" || !row.client_id) return null;
  return row;
}

function socialBlock(s, helper) {
  const skills = helper.skills || [];
  if (!skills.includes("social_post")) return "";
  const draft = s.postDraft || {};
  const demo = !!(s.config && s.config.mode === "demo");
  const place = s.postPlace || "x";
  const linked = xLink(s, helper);
  const showX = !demo && place === "x";
  const xHead = showX ? (linked ? connectedLine(linked.account, !!s.postPicture) : connectForm(s)) : "";
  const docs = s.docs || {};
  const bills = (docs.bills || []).filter((row) => row && row.id).slice(0, 20);
  const vendors = (docs.vendors || []).filter((row) => row && row.id).slice(0, 20);
  const billOptions = [`<option value="">Choose a bill</option>`].concat(bills.map((row) => {
    const on = row.id === s.postBill ? " selected" : "";
    const vendor = vendors.find((item) => item && item.id === row.vendor_id) || {};
    const amount = Number.isFinite(Number(row.amount_cents)) ? billMoney(row) : "";
    const label = [vendor.dba || vendor.legal_name || "", row.invoice_number || "", amount].filter(Boolean).join(" ") || "Bill";
    return `<option value="${esc(row.id)}"${on}>${esc(label)}</option>`;
  }));
  const vendorOptions = [`<option value="">Choose a vendor</option>`].concat(vendors.map((row) => {
    const on = row.id === s.postVendor ? " selected" : "";
    return `<option value="${esc(row.id)}"${on}>${esc(row.dba || row.legal_name || "Vendor")}</option>`;
  }));
  const marks = (draft.marks || []).map((token) => `<li>${esc(token)}</li>`).join("");
  const feed = (s.postFeed || []).map((row) => `<li>${row.stamp ? `${esc(row.stamp)} ` : ""}${esc(row.place)}: ${esc(row.text)}</li>`).join("");
  const showFeed = demo ? `<button type="button" class="btn ghost" data-action="helper-post-show">Show the practice feed</button>` : "";
  const onFeed = demo && draft.place === "x" && draft.key;
  const said = draft.place === "facebook" || draft.place === "instagram";
  const postX = showX && linked && draft.key;
  const counted = postCount(place, String(draft.text || ""));
  const mainButton = counted.tooLong && place === "x"
    ? `<button type="button" class="btn" disabled>${esc(counted.line)}</button>`
    : onFeed
      ? `<button type="button" class="btn" data-action="helper-post-feed">Put this on the practice feed</button>`
      : postX
        ? `<button type="button" class="btn" data-action="helper-x-post">Post this</button>`
        : `<button type="button" class="btn" data-action="helper-post-copy">Copy this text</button>`;
  const review = draft.key ? `<h4>Review</h4>${draft.stamp ? `<p>${esc(draft.stamp)}</p>` : ""}${postX ? `<p>${linked.account ? `Account: @${esc(linked.account)}` : "The account name was not read."}</p>` : ""}${draft.price ? `<p>${esc(draft.price)}</p>` : ""}<p>${esc(draft.text || "")}</p>${draft.check ? `<p>${esc(draft.check)}</p>` : ""}${marks ? `<ul>${marks}</ul>` : ""}<p class="row">${mainButton}${said ? `<button type="button" class="btn" data-action="helper-post-said">I posted it</button>` : ""}<button type="button" class="btn ghost" data-action="helper-post-dont">Don't</button></p>${onFeed || postX ? "" : `<textarea readonly rows="4">${esc(draft.text || "")}</textarea>`}` : "";
  return `<h3>Post</h3><p>Nothing is posted until you tap that text.</p>${xHead}${showFeed}<p>Practice feed. Betty did not post this to X, Facebook, or Instagram.</p>${feed ? `<ul>${feed}</ul>` : ""}<form class="stack" data-post-draft="1"><label>Where<select name="post_place" data-action="helper-post-type" data-live="1"><option value="x"${place === "x" ? " selected" : ""}>X</option><option value="facebook"${place === "facebook" ? " selected" : ""}>Facebook</option><option value="instagram"${place === "instagram" ? " selected" : ""}>Instagram</option></select></label><label>What this post is about<textarea name="post_request" maxlength="2000" data-action="helper-post-type" data-live="1">${esc(s.postRequest || "")}</textarea></label><label>Post<textarea name="post_text" maxlength="2000" data-action="helper-post-type" data-live="1">${esc(s.postText || "")}</textarea></label><p data-post-count>${esc(postCount(place, s.postText || "").line)}</p><label class="check"><input type="checkbox" name="post_bill_on" data-action="helper-post-type" data-live="1"${s.postBillOn ? " checked" : ""}> Include this bill</label><label>Bill<select name="post_bill" data-action="helper-post-type" data-live="1">${billOptions.join("")}</select></label><label class="check"><input type="checkbox" name="post_vendor_on" data-action="helper-post-type" data-live="1"${s.postVendorOn ? " checked" : ""}> Include this vendor</label><label>Vendor<select name="post_vendor" data-action="helper-post-type" data-live="1">${vendorOptions.join("")}</select></label><label class="check"><input type="checkbox" name="post_stock_on" data-action="helper-post-type" data-live="1"${s.postStockOn ? " checked" : ""}> Include the stock check</label>${s.drafting ? `<button type="button" class="btn" data-action="helper-post-draft" disabled>${esc(THINKING)}</button>` : `<button type="button" class="btn" data-action="helper-post-draft">Make a draft</button>`}</form>${draft.sentence ? `<p>${esc(draft.sentence)}</p>` : ""}${review}`;
}

function stockBlock(s, helper) {
  const skills = helper.skills || [];
  if (!skills.includes("stock_watch")) return "";
  const look = s.stockLook || {};
  const closed = stockClosed(s, look);
  const lines = (look.lines || []).map((line) => `<p>${esc(line)}</p>`).join("");
  const ages = (look.ages || []).map((line) => `<p class="fine">${esc(line)}</p>`).join("");
  const unread = (look.unread || []).map((line) => `<p>${esc(line)}</p>`).join("");
  const upload = s.officeSupported === false
    ? `<p>Office spreadsheets need Chrome or Edge on a computer.</p><label class="btn">Upload a spreadsheet for one check<input type="file" accept=".csv,.xlsx,.xls,text/csv" data-action="helper-stock-file"></label>`
    : `<button type="button" class="btn" data-action="helper-stock-check">Check now</button>`;
  const sample = (s.config && s.config.mode === "demo")
    ? `<button type="button" class="btn" data-action="helper-stock-practice">Check the practice stock sheet</button>`
    : "";
  const stamp = look.stamp ? `<p>${esc(look.stamp)}</p>` : "";
  return `<h3>Stock</h3>${closed ? `<p>${esc(closed)}</p>` : ""}${upload}${sample}${stamp}${lines}${ages}${unread}<p>A draft is not an order. Nothing goes to a supplier.</p><button type="button" class="btn ghost" data-action="office-reorder">Draft reorders</button>`;
}

function homeBack(detail) {
  const back = detail ? `<a class="btn ghost" href="#/helpers">Back</a>` : "";
  return `<p class="row"><a class="btn ghost" href="#/dashboard">Home</a>${back}</p>`;
}

function switchForm(on) {
  const checked = on ? " checked" : "";
  return `<form class="stack"><label class="check"><input type="checkbox" name="helpers_on" data-action="helpers-switch"${checked}> Use helpers</label></form>`;
}

function listPage(s, on) {
  const docs = s.docs || {};
  const helpers = docs.helpers || [];
  if (!on) {
    return `<div class="table-card stack"><p>Betty's dolphins</p><p>Helpers are off for this company.</p>${switchForm(false)}${homeBack(false)}</div>`;
  }
  const cards = helpers.map((helper) => {
    const name = shownHelper(helper.name);
    const job = helper.paused ? "Paused" : (helper.job || "");
    const waiting = ((docs.helperJobs) || []).some((jobRow) => jobRow && jobRow.helper_id === helper.id && waitingJob(jobRow));
    const verb = waiting ? "Review" : "Open";
    return `<article class="card helper-card"><div>${mark(helper.name, helper.skills)}</div><h2>${esc(name)}</h2><p>${esc(job)}</p><p class="fine">${esc(lastLine(helper, docs, s.activity))}</p><a class="btn" href="#/helpers/${encodeURIComponent(helper.id || "")}">${verb}</a></article>`;
  }).join("");
  const templates = (s.config && s.config.helper_templates) || [];
  const offer = s.helperOffer ? `<div class="stack"><p>Pick one, or ask Betty for something else.</p>${templates.map((row) => `<button type="button" class="btn" data-action="helper-add-template" data-name="${esc(row.name)}">${esc(shownHelper(row.name))}</button>`).join("")}<button type="button" class="btn ghost" data-action="ask-open">Something else</button></div>` : `<button type="button" class="btn" data-action="helper-offer">Add a helper</button>`;
  const ask = s.helperAskConnection ? `<form class="stack"><p>The helper was removed. Its history stays.</p>${s.config && s.config.mode === "demo" ? `<p>Demo mode can't save a connection.</p><button type="button" class="btn" data-action="helper-keep-connection">Keep it</button>` : `<p>Delete its connection too?</p><button type="button" class="btn" data-action="helper-drop-connection">Delete the connection</button><button type="button" class="btn ghost" data-action="helper-keep-connection">Keep it</button>`}</form>` : "";
  const empty = helpers.length ? "" : `<p>No helpers yet.</p>`;
  const meet = `<p><a class="btn" href="#/helpers/meeting">Staff meeting</a></p>`;
  return `<div class="table-card stack"><p>Betty's dolphins</p>${switchForm(true)}${meet}${offer}${ask}${empty}<div class="helper-grid">${cards}</div>${homeBack(false)}</div>`;
}

function detailPage(s, helper) {
  const docs = s.docs || {};
  const draft = readDraft(helper.id) || {};
  const job = draft.job != null ? draft.job : (helper.job || "");
  const facts = draft.facts != null ? draft.facts : (helper.facts || "");
  const skills = Array.isArray(draft.skills) ? draft.skills : (helper.skills || []);
  const connection = draft.connection_id != null ? draft.connection_id : (helper.connection_id || "");
  const skillRows = (s.config && s.config.helper_skills) || [];
  const names = skillRows.filter((row) => skills.includes(row.id)).map((row) => row.name);
  const jobs = (docs.helperJobs || []).filter((row) => row && row.helper_id === helper.id);
  const waiting = jobs.filter(waitingJob).map((row) => {
    const text = String(row.draft || row.request || "");
    const when = row.updated_at ? formatStamp(row.updated_at, (docs.profile && docs.profile.timezone) || "UTC") : "";
    const link = row.job_id ? jobLinkHtml(row.job_id) : "";
    const proposed = row.state === "proposed";
    const editing = proposed && s.taskEdit === row.id;
    const answer = proposed
      ? (editing
        ? `<form class="stack"><label>Change the request<textarea name="task_request" maxlength="400" data-action="helper-task-type" data-live="1">${esc(s.taskText != null ? s.taskText : text)}</textarea></label><button type="button" class="btn" data-action="helper-task-save" data-id="${esc(row.id)}">Save</button></form>`
        : (s.drafting
          ? `<p class="row"><button type="button" class="btn" disabled>${esc(THINKING)}</button></p>`
          : `<p class="row"><button type="button" class="btn" data-action="helper-task-yes" data-id="${esc(row.id)}">Yes</button><button type="button" class="btn" data-action="helper-task-change" data-id="${esc(row.id)}">Change</button><button type="button" class="btn ghost" data-action="helper-task-no" data-id="${esc(row.id)}">No</button></p>`))
      : (row.place || row.op
        ? `<p class="row"><button type="button" class="btn" data-action="helper-job-open" data-id="${esc(row.id)}">Open this draft</button><button type="button" class="btn ghost" data-action="helper-job-drop" data-id="${esc(row.id)}">Don't</button></p>`
        : "");
    return `<article class="card"><h3>${proposed ? "Waiting for an answer" : "Waiting for a yes"}</h3><p>${esc(text)}</p>${when ? `<p class="fine">${esc(when)}</p>` : ""}<p class="fine">Nothing is published until you tap that text.</p>${answer}${link ? `<p class="fine">${link}</p>` : ""}</article>`;
  }).join("");
  const history = (s.activity || []).filter((row) => ownsLine(row, helper, jobs)).slice(-12).map((row) => {
    const when = formatStamp(row.ts, (docs.profile && docs.profile.timezone) || "UTC");
    const stamp = String(row.action || "").startsWith("helper_") ? String(row.promise || "") : "";
    return `<li><b>${esc(codePlain(row.action))}</b> ${stamp ? `<span>${esc(stamp)}</span> ` : ""}<span class="fine">${esc(when)}</span></li>`;
  }).join("");
  const pause = helper.paused
    ? `<button type="button" class="btn" data-action="helper-resume" data-id="${esc(helper.id)}">Resume</button>`
    : `<button type="button" class="btn ghost" data-action="helper-pause" data-id="${esc(helper.id)}">Pause</button>`;
  const armed = s.helperRemove === helper.id;
  const remove = armed
    ? `<p>Remove ${esc(shownHelper(helper.name))}? The history stays.</p><button type="button" class="btn" data-action="helper-remove" data-id="${esc(helper.id)}">Remove</button>`
    : `<button type="button" class="btn ghost" data-action="helper-remove" data-id="${esc(helper.id)}">Remove</button>`;
  return `<div class="table-card stack">${homeBack(true)}<div class="row">${mark(helper.name, skills)}<div><h2>${esc(shownHelper(helper.name))}</h2>${helper.paused ? `<p>Paused</p>` : ""}</div></div>
    <form class="stack" data-helper="${esc(helper.id)}">
      <label>Job<input name="job" maxlength="200" data-action="helper-type" data-live="1" value="${esc(job)}"></label>
      <label>Facts<textarea name="facts" data-action="helper-type" data-live="1">${esc(facts)}</textarea></label>
      <fieldset><legend>Skills</legend>${skillBoxes(skillRows, skills)}</fieldset>
      <p class="fine">${esc(names.join(", "))}</p>
      <label>Connection<select name="connection_id" data-action="helper-type" data-live="1">${connectionOptions(docs, connection)}</select></label>
      <button type="submit" class="btn" data-action="helper-save" data-id="${esc(helper.id)}">Save</button>
    </form>
    ${siteBlock(s, helper)}
    ${changeBlock(s, helper)}
    ${socialBlock(s, helper)}
    ${stockBlock(s, helper)}
    <h3>Drafts waiting for a yes</h3>
    ${waiting || `<p class="fine">No drafts waiting.</p>`}
    <h3>What it did before</h3>
    ${history ? `<ul>${history}</ul>` : `<p class="fine">Nothing yet.</p>`}
    <div class="row">${pause}${remove}</div>
  </div>`;
}

export function helpersPage(s) {
  const state = s || {};
  const owner = state.me && (state.me.effective_role || state.me.role) === "owner";
  if (!owner) return `<div class="table-card"><p>The Owner keeps helpers.</p>${homeBack(false)}</div>`;
  const docs = state.docs || {};
  const on = helpersOn(docs.profile || {}, state.config && state.config.mode);
  if (!state.pageId) return listPage(state, on);
  if (!on) return listPage(state, false);
  if (state.pageId === "meeting") return meetingView(state);
  const helper = (docs.helpers || []).find((row) => row && row.id === state.pageId);
  if (!helper) return `<div class="table-card stack"><p>That helper isn't here.</p>${homeBack(true)}</div>`;
  return detailPage(state, helper);
}
