import { keep } from "./program.js?v=20261225-13";
import { encryptJson } from "./crypto.js?v=20261225-13";

export const OWNER_KINDS = keep(["helper", "connection", "helper_job", "meeting"]);

export function ownerKind(kind) {
  return OWNER_KINDS.indexOf(String(kind || "")) !== -1;
}

export function helperCardHtml(card, index, esc) {
  if (!card || !esc) return "";
  if (card.kind === "new_helper") {
    const skills = (card.skill_names || []).map((name) => esc(name)).join(", ");
    return `<section class="cal-card"><h3>Add this helper</h3><p>${esc(card.shown || "")}</p><form class="stack"><p class="fine">Nothing is saved until you tap Add this helper.</p><label>Name<input name="helper_name" required maxlength="24" value="${esc(card.name || "")}"></label><label>Job<input name="helper_job" required maxlength="200" value="${esc(card.job || "")}"></label><p>Skills: ${skills}</p><button type="button" class="btn" data-action="ask-add-helper" data-index="${index}">Add this helper</button></form></section>`;
  }
  if (card.kind === "helper_task") {
    const tasks = (card.tasks || []).map((task) => `<section class="cal-card"><h3>${esc(task.shown || task.name || "Helper")}</h3><p>${esc(task.request || "")}</p><p class="fine">This draft is not posted.</p></section>`).join("");
    return tasks;
  }
  if (card.kind === "staff_meeting") {
    return `<section class="cal-card"><h3>Staff meeting</h3><p>${esc(card.shown || "The staff meeting starts when you tap the button. Nothing is published.")}</p><button type="button" class="btn under" data-action="helper-meet">Start the staff meeting</button></section>`;
  }
  return "";
}

export async function sealConnection(obj, key) {
  const listed = { ...obj };
  const secret = String(listed.secret || "");
  delete listed.secret;
  delete listed.sealed;
  return {
    enc: await encryptJson(key, listed),
    secret: await encryptJson(key, { secret }),
  };
}
