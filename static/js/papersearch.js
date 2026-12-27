/** Search rows for the cabinet. The index itself stays in memory and is wiped on lock. */

export const HARD_LINE = "Hard to read. Add a few words so you can find it.";
export const SOON_DAYS = 90;
export const TEXT_CAP = 24000;
export const GROUP_CONTACTS = "Contacts";
export const GROUP_VENDORS = "Vendors";
export const GROUP_RULES = "Rules";

export function emptyRead() {
  return { v: 1, done: 0, total: 0, hard: false, words: "", pages: [], read: false, answered: false };
}

function pageShape(page) {
  if (!page || typeof page !== "object") return { text: "", how: "", sure: 0, hard: false };
  return {
    text: typeof page.text === "string" ? page.text : "",
    how: typeof page.how === "string" ? page.how.slice(0, 20) : "",
    sure: Number(page.sure) || 0,
    hard: Boolean(page.hard),
  };
}

/** A saved text piece. read is true only when a read actually finished. */
export function parseRead(value) {
  if (!value || typeof value !== "object" || Array.isArray(value) || value.v !== 1) return emptyRead();
  const pages = Array.isArray(value.pages) ? value.pages.map(pageShape) : [];
  return {
    v: 1,
    done: Number(value.done) || 0,
    total: Number(value.total) || 0,
    hard: Boolean(value.hard) || pages.some((page) => page.hard),
    words: typeof value.words === "string" ? value.words.slice(0, 500) : "",
    pages,
    read: value.read === true,
    answered: value.answered === true,
  };
}

/** Keep the stored copy inside one piece. The memory index can hold the rest of this visit. */
export function packRead(record, max = TEXT_CAP) {
  const source = record && typeof record === "object" && !Array.isArray(record) ? { ...record, v: 1 } : null;
  const saved = parseRead(source);
  const copy = {
    v: 1,
    done: saved.done,
    total: saved.total,
    hard: saved.hard,
    words: saved.words,
    pages: saved.pages.map((page) => ({ ...page })),
    read: record && record.read === true,
    answered: record && record.answered === true,
  };
  while (JSON.stringify(copy).length > max && copy.pages.some((page) => page.text)) {
    let longest = 0;
    for (let i = 1; i < copy.pages.length; i += 1) {
      if (copy.pages[i].text.length > copy.pages[longest].text.length) longest = i;
    }
    const text = copy.pages[longest].text;
    if (!text) break;
    copy.pages[longest].text = text.slice(0, Math.max(0, text.length - 400));
  }
  if (JSON.stringify(copy).length > max) {
    copy.pages = copy.pages.map((page) => ({ ...page, text: "" }));
  }
  return copy;
}

/** Pages already read are kept. A blank page is still waiting, so the next visit continues. */
export function resumePages(value) {
  const saved = parseRead(value);
  return saved.pages.map((page) => {
    if (page.text || page.how) return page;
    return { ...page, waiting: true };
  });
}

export function yearOf(date) {
  const match = /^(\d{4})-/.exec(String(date || ""));
  return match ? match[1] : "";
}

export function daysUntil(end, today) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(String(end || "")) || !/^\d{4}-\d{2}-\d{2}$/.test(String(today || ""))) return null;
  const from = Date.UTC(+today.slice(0, 4), +today.slice(5, 7) - 1, +today.slice(8, 10));
  const to = Date.UTC(+end.slice(0, 4), +end.slice(5, 7) - 1, +end.slice(8, 10));
  return Math.round((to - from) / 86400000);
}

export function endsSoon(end, today, days = SOON_DAYS) {
  const left = daysUntil(end, today);
  return left !== null && left >= 0 && left <= days;
}

export function readingLine(page, pages) {
  const n = Number(page);
  const total = Number(pages);
  if (!Number.isInteger(n) || !Number.isInteger(total) || n < 1 || total < 1) return "";
  return `Reading page ${n} of ${total}`;
}

function tagsOf(value) {
  if (Array.isArray(value)) return value.map((item) => String(item || "").trim()).filter(Boolean).slice(0, 12);
  return String(value || "").split(",").map((item) => item.trim()).filter(Boolean).slice(0, 12);
}

export function paperEntry({ id, card, drawerId, drawerName, read }) {
  const saved = parseRead(read);
  const source = card && typeof card === "object" ? card : {};
  const date = String(source.date || "").slice(0, 20);
  const end = String(source.end || "").slice(0, 20);
  const answer = String(source.answer || "").slice(0, 20);
  const person = String(source.person || "").slice(0, 80);
  return {
    id: String(id || ""),
    kind: "paper",
    group: "Papers",
    name: String(source.name || "Paper").slice(0, 120),
    drawer: String(drawerName || ""),
    drawerId: String(drawerId || ""),
    date,
    end,
    answer,
    remind: ["90", "60", "30", "7", "3", "1"].includes(String(source.remind || "")) ? String(source.remind) : "",
    remindOn: String(source.remind_on || source.remindOn || "").slice(0, 20),
    answered: saved.answered === true,
    person,
    note: String(source.note || "").slice(0, 500),
    tags: tagsOf(source.tags),
    words: saved.words,
    hard: saved.hard,
    read: saved.read,
    dates: [date, end, answer].filter(Boolean),
    who: person ? [person] : [],
    pages: saved.pages.filter((page) => page.text).map((page) => ({ text: page.text })),
    href: "",
  };
}

export function contactEntries(rows) {
  const out = [];
  for (const row of rows || []) {
    if (!row || !row.id) continue;
    const other = row.group === "other";
    const name = String((other ? (row.title || row.name) : row.name) || "").slice(0, 120);
    const role = String(row.role || "").slice(0, 80);
    const phone = String(row.phone || "").slice(0, 40);
    const notes = String((other ? row.details : row.notes) || "").slice(0, 500);
    const tags = String(row.tags || "").slice(0, 200);
    out.push({
      id: `contact:${String(row.id).slice(0, 80)}`,
      kind: "contact",
      group: GROUP_CONTACTS,
      name: name || "Contact",
      drawer: GROUP_CONTACTS,
      drawerId: "",
      date: "",
      end: "",
      person: "",
      note: notes,
      tags: tags ? [tags] : [],
      words: "",
      hard: false,
      read: false,
      dates: [],
      who: [role, phone].filter(Boolean),
      pages: [{ text: [name, role, phone, notes, tags].filter(Boolean).join("\n") }],
      href: `#/contacts/${encodeURIComponent(row.id)}`,
    });
  }
  return out;
}

export function vendorEntries(rows) {
  const out = [];
  for (const vendor of rows || []) {
    if (!vendor || !vendor.id) continue;
    const name = String(vendor.legal_name || vendor.dba || vendor.name || "").slice(0, 120);
    const phone = String(vendor.phone || "").slice(0, 40);
    const dba = vendor.dba && vendor.dba !== name ? String(vendor.dba).slice(0, 120) : "";
    out.push({
      id: `vendor:${String(vendor.id).slice(0, 80)}`,
      kind: "vendor",
      group: GROUP_VENDORS,
      name: name || "Vendor",
      drawer: GROUP_VENDORS,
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
      who: phone ? [phone] : [],
      pages: [{ text: [name, dba, phone].filter(Boolean).join("\n") }],
      href: `#/vendor/${encodeURIComponent(vendor.id)}`,
    });
  }
  return out;
}

export function policyEntries(rows) {
  const out = [];
  for (const policy of rows || []) {
    if (!policy || !policy.id) continue;
    const name = String(policy.title || "Rules").slice(0, 120);
    const body = String(policy.body || "").slice(0, 8000);
    out.push({
      id: `policy:${String(policy.id).slice(0, 80)}`,
      kind: "policy",
      group: GROUP_RULES,
      name,
      drawer: GROUP_RULES,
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
      pages: [{ text: [name, body].filter(Boolean).join("\n") }],
      href: "#/policies",
    });
  }
  return out;
}

export function applyFilters(entries, filters, today) {
  const picked = filters || {};
  const drawer = String(picked.drawer || "");
  const year = String(picked.year || "");
  const person = String(picked.person || "").trim().toLowerCase();
  return (entries || []).filter((entry) => {
    if (!entry) return false;
    if (drawer && entry.drawerId !== drawer) return false;
    if (year && yearOf(entry.date) !== year) return false;
    if (person && String(entry.person || "").trim().toLowerCase() !== person) return false;
    if (picked.soon && !endsSoon(entry.end, today)) return false;
    if (picked.hard && !entry.hard) return false;
    return true;
  });
}

export function filterChoices(entries) {
  const drawers = [];
  const years = [];
  const people = [];
  const seenDrawer = new Set();
  const seenYear = new Set();
  const seenPerson = new Set();
  for (const entry of entries || []) {
    if (!entry || entry.kind !== "paper") continue;
    if (entry.drawerId && !seenDrawer.has(entry.drawerId)) {
      seenDrawer.add(entry.drawerId);
      drawers.push({ id: entry.drawerId, name: entry.drawer || entry.drawerId });
    }
    const year = yearOf(entry.date);
    if (year && !seenYear.has(year)) {
      seenYear.add(year);
      years.push(year);
    }
    if (entry.person && !seenPerson.has(entry.person)) {
      seenPerson.add(entry.person);
      people.push(entry.person);
    }
  }
  years.sort();
  people.sort((a, b) => a.localeCompare(b));
  return { drawers, years, people };
}

/** Names, drawer and date. The words inside a paper stay off the printed page. */
export function printableLines(entries) {
  const groups = new Map();
  for (const entry of entries || []) {
    if (!entry || entry.kind !== "paper") continue;
    const drawer = entry.drawer || "Drawer";
    if (!groups.has(drawer)) groups.set(drawer, []);
    groups.get(drawer).push(entry);
  }
  const lines = [];
  for (const [drawer, rows] of groups) {
    lines.push(drawer);
    rows.sort((a, b) => String(a.name).localeCompare(String(b.name)));
    for (const row of rows) lines.push([row.name || "Paper", row.date || ""].filter(Boolean).join(" · "));
  }
  return lines;
}

export function hitView(result, entry) {
  const row = entry || {};
  return {
    id: row.id || (result && result.id) || "",
    name: row.name || "Paper",
    drawer: row.drawer || row.group || "",
    date: row.date || "",
    line: (result && result.line) || "",
    page: (result && result.page) || 1,
    href: row.href || "",
    kind: row.kind || "paper",
  };
}
