import { esc } from "./format.js?v=20261225-13";
import { jobLinkHtml } from "./job-link.js?v=20261225-13";
import { THINKING } from "./aijob.js?v=20261225-13";

export const ADD_FIRST = "Add your first helper";
const STORE = "ab.meeting";

function shown(name) {
  const text = String(name || "").trim();
  if (text === "Betty") return "Betty";
  return text ? `${text}.betty` : "Helper";
}

function artName(value) {
  const name = String(value || "");
  return /^[a-z0-9.-]+\.(png|webp)$/.test(name) ? name : "";
}

export function seatFor(skills, taken, places) {
  const used = new Set((taken || []).map((item) => Number(item)));
  const seats = (places && places.seats) || [];
  for (const skill of skills || []) {
    for (const seat of seats) {
      if ((seat.skills || []).includes(skill) && !used.has(Number(seat.id))) return Number(seat.id);
    }
  }
  return 0;
}

export function lineWait(text) {
  const words = String(text || "").trim().split(/\s+/).filter(Boolean).length;
  return Math.min(12000, Math.max(2500, words * 330));
}

export function packMeeting(docs, since, siteReport, stockLook) {
  const source = docs || {};
  const people = (source.helpers || []).filter((row) => row && row.id).slice(0, 12).map((row) => ({
    id: String(row.id).slice(0, 80),
    name: String(row.name || "").slice(0, 24),
    skills: (Array.isArray(row.skills) ? row.skills : []).slice(0, 8).map((item) => String(item).slice(0, 40)),
    paused: row.paused === true,
    seat: Number(row.seat) > 0 ? Number(row.seat) : 0,
  }));
  const web = people.find((row) => !row.paused && row.skills.includes("site_check"));
  const stock = people.find((row) => !row.paused && row.skills.includes("stock_watch"));
  const records = [];
  const held = [];
  for (const job of source.helperJobs || []) {
    if (!job || !job.id) continue;
    const state = String(job.state || "");
    if (state === "proposed" || state === "no") {
      held.push({
        id: String(job.id).slice(0, 80),
        helper_id: String(job.helper_id || "").slice(0, 80),
        request: String(job.request || "").slice(0, 400),
        state,
        fact_ids: (Array.isArray(job.fact_ids) ? job.fact_ids : []).slice(0, 12).map((item) => String(item).slice(0, 80)),
      });
      continue;
    }
    records.push({
      kind: "helper_job",
      id: String(job.id).slice(0, 80),
      helper_id: String(job.helper_id || "").slice(0, 80),
      text: String(job.request || job.draft || "").slice(0, 400),
      state,
      at: String(job.updated_at || "").slice(0, 40),
    });
  }
  for (const event of source.events || []) {
    if (!event || !event.id || event.shared === false || event.audience === "owner") continue;
    records.push({
      kind: "event",
      id: String(event.id).slice(0, 80),
      text: String(event.title || "").slice(0, 400),
      audience: "",
      at: String(event.date || event.updated_at || "").slice(0, 40),
    });
  }
  for (const policy of source.policies || []) {
    if (!policy || !policy.id || policy.audience === "owner") continue;
    records.push({
      kind: "policy",
      id: String(policy.id).slice(0, 80),
      text: String(policy.title || policy.name || "").slice(0, 400),
      audience: "",
      at: String(policy.updated_at || "").slice(0, 40),
    });
  }
  for (const link of (siteReport && siteReport.links) || []) {
    if (!link || link.state !== "broken" || !web) continue;
    records.push({
      kind: "link",
      id: String(records.length + 1),
      helper_id: web.id,
      text: String(link.url || "").slice(0, 300),
      state: "broken",
    });
  }
  for (const row of (siteReport && siteReport.findings) || []) {
    if (!row || !web) continue;
    const quote = String(row.quote || "").slice(0, 400);
    if (!quote) continue;
    records.push({ kind: "page", id: String(records.length + 1), helper_id: web.id, text: quote });
  }
  for (const line of (stockLook && stockLook.lines) || []) {
    const text = String(line || "");
    if (!text || !stock || text.startsWith("Nothing is low") || text.startsWith("Nothing became low")) continue;
    records.push({ kind: "stock", id: String(records.length + 1), helper_id: stock.id, text: text.slice(0, 400) });
  }
  return { since: String(since || "").slice(0, 40), people, records: records.slice(0, 80), held: held.slice(0, 40) };
}

export function rememberMeeting(meeting) {
  if (!meeting) {
    try { sessionStorage.removeItem(STORE); } catch { /* already gone */ }
    return;
  }
  const kept = {
    key: String(meeting.key || ""),
    phase: String(meeting.phase || ""),
    lines: Array.isArray(meeting.lines) ? meeting.lines.slice(0, 40) : [],
    tasks: Array.isArray(meeting.tasks) ? meeting.tasks.slice(0, 5) : [],
    index: Number(meeting.index) || 0,
    paused: meeting.paused === true,
    reduced: meeting.reduced === true,
    sentence: String(meeting.sentence || "").slice(0, 400),
    jobId: String(meeting.jobId || "").slice(0, 80),
    plain: meeting.plain === true,
  };
  try { sessionStorage.setItem(STORE, JSON.stringify(kept)); } catch { /* private mode keeps this tab */ }
}

export function savedMeeting() {
  try {
    const parsed = JSON.parse(sessionStorage.getItem(STORE) || "null");
    if (!parsed || typeof parsed !== "object") return null;
    return parsed;
  } catch {
    return null;
  }
}

function seatBox(places, seat) {
  const row = ((places && places.seats) || []).find((item) => Number(item.id) === Number(seat));
  return row && Array.isArray(row.box) && row.box.length === 4 ? row.box : null;
}

function scene(places, helpers, speaker) {
  const picture = artName(places && places.picture);
  const fallback = artName(places && places.fallback);
  const alt = esc(String((places && places.alt) || "Betty at a table with five dolphins.").slice(0, 120));
  if (!picture && !fallback) return `<p>The picture is not loaded. The meeting still runs.</p><p class="meeting-who">Speaking: ${esc(shown(speaker))}</p>`;
  const src = picture || fallback;
  const full = `<img class="meeting-full" src="/brand/helpers/${esc(src)}" alt="${alt}">`;
  const source = picture && fallback ? `<source srcset="/brand/helpers/${esc(picture)}" type="image/webp">` : "";
  const tags = [];
  let zoom = "";
  for (const helper of helpers || []) {
    const box = seatBox(places, helper.seat);
    if (!box) continue;
    const on = speaker === helper.name ? " speaking" : "";
    tags.push(`<span class="meeting-tag${on}" style="left:${Number(box[0])}%;top:${Number(box[1])}%">${esc(shown(helper.name))}</span>`);
    if (speaker === helper.name) {
      const x = (Number(box[0]) + Number(box[2])) / 2;
      const y = (Number(box[1]) + Number(box[3])) / 2;
      tags.push(`<span class="meeting-glow" style="left:${Number(box[0])}%;top:${Number(box[1])}%;width:${Number(box[2]) - Number(box[0])}%;height:${Number(box[3]) - Number(box[1])}%"></span>`);
      zoom = `<img class="meeting-zoom" src="/brand/helpers/${esc(src)}" alt="" style="object-position:${x}% ${y}%">`;
    }
  }
  return `<div class="meeting-scene"><picture>${source}${full}</picture>${tags.join("")}</div><p class="meeting-who">Speaking: ${esc(shown(speaker))}</p>${zoom}`;
}

function taskCards(tasks, answers, edit, draft, working) {
  return (tasks || []).map((task, index) => {
    const answer = answers && answers[index] ? answers[index] : "";
    const editing = edit === `meet:${index}`;
    const buttons = working
      ? `<p class="row"><button type="button" class="btn" disabled>${esc(THINKING)}</button></p>`
      : `<p class="row"><button type="button" class="btn" data-action="helper-meet-yes" data-index="${index}">Yes</button><button type="button" class="btn" data-action="helper-meet-change" data-index="${index}">Change</button><button type="button" class="btn ghost" data-action="helper-meet-no" data-index="${index}">No</button></p>`;
    const said = answer
      ? `<p>Answer: ${esc(answer)}</p>`
      : (editing
        ? `<form class="stack"><label>Change the request<textarea name="task_request" maxlength="400" data-action="helper-task-type" data-live="1">${esc(draft != null ? draft : (task.request || ""))}</textarea></label><button type="button" class="btn" data-action="helper-meet-save" data-index="${index}">Save</button></form>`
        : buttons);
    return `<article class="card"><h3>${esc(shown(task.helper))}</h3><p>${esc(task.request || "")}</p><p class="fine">${esc(task.reason || "")}</p><p class="fine">Nothing is published until you tap that text.</p>${said}</article>`;
  }).join("");
}

export function meetingView(state) {
  const docs = (state && state.docs) || {};
  const helpers = (docs.helpers || []).filter((row) => row && !row.removed);
  const places = state && state.meetingPlaces;
  const home = `<p class="row"><a class="btn ghost" href="#/dashboard">Home</a><a class="btn ghost" href="#/helpers">Back</a></p>`;
  if (!helpers.length) {
    return `<div class="table-card stack meeting-fit">${scene(places, [], "")}<p>${esc(ADD_FIRST)}</p>${home}</div>`;
  }
  const meeting = (state && state.meeting) || {};
  const lines = Array.isArray(meeting.lines) ? meeting.lines : [];
  const reduced = meeting.reduced === true;
  const shownCount = reduced ? lines.length : Math.min(lines.length, Number(meeting.index) || 0);
  const visible = lines.slice(0, shownCount);
  const current = visible[visible.length - 1] || {};
  const speaker = current.who || "";
  const seated = helpers.filter((row) => Number(row.seat) > 0);
  const extra = helpers.filter((row) => !(Number(row.seat) > 0) && !row.paused);
  const badges = extra.map((row) => `<span class="helper-letter" style="background:#1f6f8b">${esc(String(row.name || "?").slice(0, 1).toUpperCase())}</span> ${esc(shown(row.name))}`).join(" ");
  const words = reduced
    ? `<ol class="meeting-list">${visible.map((line) => `<li><b>${esc(shown(line.who))}</b> ${esc(line.text || "")}</li>`).join("")}</ol>`
    : `<p class="meeting-now" aria-live="polite">${meeting.announce && current.text ? esc(current.text) : ""}</p><ol class="meeting-list" aria-hidden="true">${visible.map((line) => `<li><b>${esc(shown(line.who))}</b> ${esc(line.text || "")}</li>`).join("")}</ol>`;
  const controls = lines.length && !reduced
    ? `<p class="row"><button type="button" class="btn" data-action="helper-meet-pause">${meeting.paused ? "Resume" : "Pause"}</button><button type="button" class="btn" data-action="helper-meet-next">Next</button><button type="button" class="btn ghost" data-action="helper-meet-skip">Skip to the end</button></p>`
    : "";
  const plan = meeting.sentence ? `<p>${esc(meeting.sentence)}</p>` : "";
  const start = meeting.phase === "live" && lines.length
    ? ""
    : (state.meetingBusy
      ? `<button type="button" class="btn" disabled>${esc(THINKING)}</button>`
      : `<button type="button" class="btn" data-action="helper-meet-start">Start the staff meeting</button>`);
  const job = meeting.jobId ? `<p class="fine">${jobLinkHtml(meeting.jobId)}</p>` : "";
  const saved = ((docs.meetings) || []).filter((row) => row && row.phase === "saved").slice(-5).map((row) => `<li><button type="button" class="btn ghost" data-action="helper-meet-open" data-id="${esc(row.id)}">${esc(row.date || "Saved meeting")}</button></li>`).join("");
  const agenda = lines.map((line) => `<li>${esc(shown(line.who))}</li>`).join("");
  return `<div class="table-card meeting-fit"><div class="meeting-layout"><div class="stack">${scene(places, seated, speaker)}${badges ? `<p>${badges}</p>` : ""}${plan}${words}${controls}${start}${job}${home}</div><aside class="stack"><h3>Agenda</h3>${agenda ? `<ol>${agenda}</ol>` : `<p class="fine">The meeting has not started.</p>`}<h3>Tasks</h3>${taskCards(meeting.tasks, meeting.answers, state.taskEdit, state.taskText, !!state.drafting) || `<p class="fine">No tasks yet.</p>`}${saved ? `<h3>Saved meetings</h3><ul>${saved}</ul>` : ""}</aside></div></div>`;
}
