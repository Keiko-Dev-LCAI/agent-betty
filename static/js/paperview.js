/** Shows a saved paper on the page. PDF pages and pictures are drawn. Everything else is plain text. */
import { openPaper } from "./papers.js?v=20261225-13";

const WIDE = 1400;

let shown = null;

export function dataBytes(data) {
  if (data instanceof Uint8Array) return data;
  const text = String(data || "");
  const comma = text.indexOf(",");
  if (!text.startsWith("data:") || comma < 0) return new Uint8Array();
  if (!/;base64$/i.test(text.slice(0, comma))) return new TextEncoder().encode(decodeURIComponent(text.slice(comma + 1)));
  return Uint8Array.from(atob(text.slice(comma + 1)), (ch) => ch.charCodeAt(0));
}

function button(label, act) {
  const el = document.createElement("button");
  el.type = "button";
  el.className = "btn ghost";
  el.textContent = label;
  el.addEventListener("click", act);
  return el;
}

function note(slot, text) {
  const line = document.createElement("p");
  line.className = "fine";
  line.textContent = text;
  slot.replaceChildren(line);
}

export async function closePaper() {
  const last = shown;
  shown = null;
  if (last && last.paper) await last.paper.close().catch(() => {});
}

async function turn(state, page) {
  state.page = Math.min(Math.max(1, page), state.paper.pages);
  const asked = state.page;
  if (state.paper.draw) {
    const canvas = await state.paper.draw(asked, WIDE);
    if (state !== shown || asked !== state.page) return;
    canvas.className = "paper-page";
    canvas.setAttribute("role", "img");
    canvas.setAttribute("aria-label", `${state.name}, page ${asked}`);
    state.sheet = canvas;
  } else {
    const row = state.paper.text(asked);
    const text = document.createElement("pre");
    text.className = "paper-text";
    text.textContent = [row.title, row.text || "This page has no words in it."].filter(Boolean).join("\n\n");
    state.sheet = text;
  }
  put(state);
}

function put(state) {
  const slot = state.slot;
  if (!slot || !slot.isConnected || !state.sheet) return;
  const parts = [state.sheet];
  if (state.paper.pages > 1) {
    const bar = document.createElement("div");
    bar.className = "paper-bar";
    const where = document.createElement("span");
    where.textContent = `Page ${state.page} of ${state.paper.pages}`;
    where.setAttribute("aria-live", "polite");
    const step = (by) => () => turn(state, state.page + by).catch(() => note(state.slot, "Betty couldn't show that page."));
    const back = button("Previous page", step(-1));
    const next = button("Next page", step(1));
    back.disabled = state.page === 1;
    next.disabled = state.page === state.paper.pages;
    bar.append(back, where, next);
    parts.unshift(bar);
  }
  slot.replaceChildren(...parts);
}

/**
 * Fills the page's paper slot after each repaint: <div data-paper="id" data-page="1"></div>.
 * find(id) gives { name, data }. The open paper stays open while the page repaints around it.
 */
export async function showPaper(root, find) {
  const slot = root.querySelector("[data-paper]");
  if (!slot) {
    if (shown) await closePaper();
    return;
  }
  const id = slot.dataset.paper;
  if (shown && shown.id === id) {
    shown.slot = slot;
    if (shown.sheet) put(shown);
    else note(slot, shown.failed || "Opening the paper…");
    return;
  }
  await closePaper();
  const file = find(id);
  if (!file) return;
  const state = { id, slot, name: file.name || "Paper", page: 1, paper: null, sheet: null, failed: "" };
  shown = state;
  note(slot, "Opening the paper…");
  try {
    const paper = await openPaper(dataBytes(file.data), file.name || "");
    if (shown !== state) {
      await paper.close();
      return;
    }
    state.paper = paper;
    await turn(state, Number(slot.dataset.page) || 1);
  } catch (error) {
    state.failed = (error && error.message) || "Betty couldn't open this file.";
    if (shown === state && state.slot.isConnected) note(state.slot, state.failed);
  }
}
