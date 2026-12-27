/** Finds papers by any word in them. The index lives in memory only and holds just what this person was sent. */
import { keep } from "./program.js?v=20261225-13";
import MiniSearch from "../vendor/minisearch.js?v=20261225-13";

const UNSPACED = /[\p{Script=Han}\p{Script=Hiragana}\p{Script=Katakana}\p{Script=Thai}\p{Script=Khmer}\p{Script=Lao}\p{Script=Myanmar}]/u;
const LINE_MAX = 220;

function plain(word) {
  return word.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase();
}

/** Words and numbers. Languages written without spaces are split by the browser's own rules. */
export function paperWords(text) {
  const words = [];
  for (const run of String(text || "").match(/[\p{L}\p{N}\p{M}]+/gu) || []) {
    if (UNSPACED.test(run) && globalThis.Intl && Intl.Segmenter) {
      for (const part of new Intl.Segmenter(undefined, { granularity: "word" }).segment(run)) words.push(part.segment);
    } else words.push(run);
  }
  return words;
}

function pageLines(text) {
  return String(text || "").split("\n").filter(Boolean);
}

function cut(line, terms) {
  if (line.length <= LINE_MAX) return line;
  const low = plain(line);
  const spots = terms.map((term) => low.indexOf(term)).filter((at) => at >= 0);
  const from = Math.max(0, Math.min(line.length - LINE_MAX, (spots.length ? Math.min(...spots) : 0) - 60));
  return `${from ? "…" : ""}${line.slice(from, from + LINE_MAX).trim()}${from + LINE_MAX < line.length ? "…" : ""}`;
}

/**
 * papers: [{ id, name, tags, who, note, words, dates, pages: [{ text }] }]
 * "words" are the ones a person added to a paper that was hard to read.
 */
export class PaperIndex {
  constructor() {
    this.clear();
  }

  clear() {
    this.papers = new Map();
    this.mini = new MiniSearch({
      idField: "key",
      fields: ["name", "card", "text"],
      storeFields: ["paper", "page"],
      tokenize: paperWords,
      processTerm: (term) => plain(term) || null,
    });
  }

  get size() {
    return this.papers.size;
  }

  add(paper) {
    if (!paper || !paper.id) return;
    this.remove(paper.id);
    const card = [paper.tags, paper.who, paper.note, paper.words, paper.dates].flat().filter(Boolean).join("\n");
    const pages = paper.pages && paper.pages.length ? paper.pages : [{ text: "" }];
    const rows = pages.map((page, index) => ({
      key: `${paper.id}\n${index + 1}`,
      paper: paper.id,
      page: index + 1,
      name: paper.name || "",
      card,
      text: String((page && page.text) || ""),
    }));
    this.mini.addAll(rows);
    this.papers.set(paper.id, { paper, card, rows });
  }

  remove(id) {
    const held = this.papers.get(id);
    if (!held) return;
    this.mini.removeAll(held.rows);
    this.papers.delete(id);
  }

  /**
   * Best papers first, each with the page and line to open.
   * all is false when no paper holds every word, so the page can say the match is partial.
   */
  search(query, { limit = 30, only } = {}) {
    const asked = [...new Set(paperWords(query).map(plain).filter(Boolean))];
    if (!asked.length) return { all: true, results: [] };
    const options = {
      boost: { name: 4, card: 2 },
      prefix: (term) => term.length > 1,
      fuzzy: (term) => (/\d/.test(term) || term.length < 5 ? false : 0.2),
      weights: { fuzzy: 0.3, prefix: 0.6 },
      filter: only ? (hit) => only(this.papers.get(hit.paper).paper) : undefined,
    };
    const byPaper = new Map();
    for (const hit of this.mini.search(query, { ...options, combineWith: "OR" })) {
      const row = byPaper.get(hit.paper) || { score: 0, asked: new Set(), pages: [] };
      const had = new Set(hit.queryTerms);
      for (const term of had) row.asked.add(term);
      row.pages.push({ page: hit.page, score: hit.score, asked: had.size, match: hit.match });
      byPaper.set(hit.paper, row);
    }
    const rows = [...byPaper.entries()].map(([id, row]) => {
      row.pages.sort((a, b) => b.asked - a.asked || b.score - a.score || a.page - b.page);
      return { id, asked: row.asked.size, near: row.pages[0].asked, score: row.pages[0].score, pages: row.pages };
    });
    const whole = rows.filter((row) => row.asked === asked.length);
    const chosen = whole.length ? whole : rows;
    chosen.sort((a, b) => b.near - a.near || b.asked - a.asked || b.score - a.score);
    return {
      all: whole.length > 0,
      results: chosen.slice(0, limit).map((row) => this.#shown(row)),
    };
  }

  #shown(row) {
    const { paper, rows } = this.papers.get(row.id);
    const best = row.pages[0];
    const terms = Object.keys(best.match).filter((term) => best.match[term].includes("text"));
    const line = this.#line(rows[best.page - 1].text, terms);
    return {
      id: row.id,
      paper,
      page: best.page,
      line: line.text,
      terms,
      matches: row.pages.length,
      where: terms.length ? "text" : "card",
    };
  }

  #line(text, terms) {
    if (!terms.length) return { text: "", at: -1 };
    const wanted = new Set(terms);
    let best = { text: "", at: -1, found: 0 };
    pageLines(text).forEach((line, at) => {
      const found = new Set(paperWords(line).map(plain).filter((word) => wanted.has(word))).size;
      if (found > best.found) best = { text: cut(line, terms), at, found };
    });
    return best;
  }

  /** The few passages that fit a question, each with its paper and page, within a set length. */
  passages(question, { room = 3000, limit = 4, around = 2, only } = {}) {
    const picked = [];
    let left = room;
    for (const hit of this.search(question, { limit, only }).results) {
      const lines = pageLines(this.papers.get(hit.id).rows[hit.page - 1].text);
      const spot = this.#line(lines.join("\n"), hit.terms).at;
      const from = Math.max(0, spot - around);
      const text = spot < 0 ? "" : lines.slice(from, spot + around + 1).join("\n").slice(0, left);
      if (!text) continue;
      left -= text.length;
      picked.push({ id: hit.id, name: hit.paper.name || "", page: hit.page, text });
      if (left <= 0) break;
    }
    return picked;
  }
}

/** These drawers stay out of Ask Betty until the owner turns that one on. */
export const ASK_QUIET_IDS = keep(new Set(["taxes", "newhire", "accident", "unemploy"]));
export const ASK_QUIET_NAMES = keep(new Set([
  "taxes",
  "new hire papers",
  "accident reports",
  "unemployment claims",
]));
export const PAPER_MISS = "Betty couldn't find that in the papers you can open.";

const PAPER_TOPIC = new Set([
  "lease", "leases", "contract", "contracts", "insurance", "tax", "taxes",
  "hire", "accident", "accidents", "unemployment", "claim", "claims",
  "handbook", "paper", "papers", "policy",
]);

/** null keeps the default. 1 includes the drawer. 0 leaves it out. */
export function drawerIncluded(drawerId, drawerName, ask) {
  if (ask === 1 || ask === true) return true;
  if (ask === 0 || ask === false) return false;
  const id = String(drawerId || "");
  const name = String(drawerName || "").trim().toLowerCase();
  if (ASK_QUIET_IDS.has(id) || ASK_QUIET_NAMES.has(name)) return false;
  return true;
}

export function passagesForAsk(index, question, papers, drawers) {
  const byId = new Map((drawers || []).filter((row) => row && row.id).map((row) => [row.id, row]));
  const open = new Set((papers || []).filter((row) => row && row.kind === "paper" && row.id).map((row) => row.id));
  if (!index || !open.size) return [];
  return index.passages(question, {
    only: (paper) => {
      if (!paper || paper.kind !== "paper" || !open.has(paper.id)) return false;
      const drawer = byId.get(paper.drawerId) || {};
      return drawerIncluded(paper.drawerId, paper.drawer || drawer.name, drawer.ask);
    },
  });
}

export function asksAboutPaper(question, papers) {
  const words = new Set(paperWords(question).map(plain));
  for (const word of words) {
    if (PAPER_TOPIC.has(word)) return true;
  }
  for (const paper of papers || []) {
    if (!paper || paper.kind !== "paper") continue;
    for (const word of paperWords(paper.name).map(plain)) {
      if (word.length > 3 && words.has(word)) return true;
    }
  }
  return false;
}

/** A paper Ask will not open cannot take the place of the bills. */
export function blocksLedgerAsk(question, papers, drawers) {
  const byId = new Map((drawers || []).filter((row) => row && row.id).map((row) => [row.id, row]));
  const askable = (papers || []).filter((row) => {
    if (!row || row.kind !== "paper") return false;
    const drawer = byId.get(row.drawerId) || {};
    return drawerIncluded(row.drawerId, row.drawer || drawer.name, drawer.ask);
  });
  return asksAboutPaper(question, askable);
}
