import { keep } from "./program.js?v=20261225-13";
import { secretShape } from "./shapes.js?v=20261225-13";

export const VENDOR_MAP_FIELDS = keep([
  ["map_name", "Name", ["name", "legal name", "legal_name", "vendor"]],
  ["map_site", "Pay site", ["pay site", "pay_site", "website", "site"]],
  ["map_account", "Account #", ["account", "account #", "account number", "account_number"]],
  ["map_terms", "Terms", ["terms"]],
  ["map_category", "Category", ["category"]],
]);

export const CONTACT_MAP_FIELDS = keep([
  ["map_name", "Name", ["name", "employee", "contact"]],
  ["map_role", "Role", ["role", "title"]],
  ["map_phone", "Phone", ["phone", "tel", "mobile"]],
  ["map_email", "Email", ["email", "e-mail"]],
  ["map_notes", "Notes", ["notes", "note"]],
]);

export function notesBlocked(text) {
  return secretShape(text);
}

function escCell(value) {
  return String(value || "").replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;");
}

export function columnSelects(headers, fields, saved, action) {
  const pickedMap = saved || {};
  const act = action || "contact-map";
  return fields.map(([name, label, guesses]) => {
    const picked = pickedMap[name] || headers.find((header) => guesses.includes(String(header).toLowerCase())) || "";
    const options = [`<option value="">Skip</option>`].concat(headers.map((header) => {
      const on = header === picked ? " selected" : "";
      return `<option value="${escCell(header)}"${on}>${escCell(header)}</option>`;
    }));
    return `<label>${escCell(label)} column<select name="${escCell(name)}" data-action="${escCell(act)}">${options.join("")}</select></label>`;
  }).join("");
}

function clip(value) {
  return String(value || "").replace(/\s+/g, " ").trim().slice(0, 200);
}

export function contactForRun(vendor, contacts) {
  const row = vendor || {};
  const linked = (contacts || []).find((item) => item && item.vendor_id && item.vendor_id === row.id);
  const person = linked || (Array.isArray(row.contacts) && row.contacts[0]) || {};
  const out = {};
  const name = clip(person.name || row.legal_name || "");
  const phone = clip(person.phone || row.phone || "");
  const email = clip(person.email || row.email || "");
  const site = clip(row.pay_site || row.website || person.site || "");
  if (name) out.name = name;
  if (phone) out.phone = phone;
  if (email) out.email = email;
  if (site) out.site = site;
  return out;
}

function hay(row) {
  return [row.name, row.role, row.phone, row.email, row.notes, row.site, row.tags, row.company].join(" ").toLowerCase();
}

export function directoryRows(input) {
  const source = input || {};
  const tab = source.tab || "all";
  const query = String(source.query || "").trim().toLowerCase();
  const rows = [];
  const wantEmployee = tab === "all" || tab === "employees";
  const wantOther = tab === "all" || tab === "other";
  const wantSite = tab === "all" || tab === "websites";
  const wantVendor = tab === "all" || tab === "vendors";
  if (wantEmployee || wantOther) {
    for (const row of source.contacts || []) {
      const group = row.group === "other" ? "other" : "employee";
      if (group === "employee" && !wantEmployee) continue;
      if (group === "other" && !wantOther) continue;
      rows.push({
        id: row.id,
        kind: "contact",
        group,
        name: row.group === "other" ? (row.title || row.name || "") : (row.name || ""),
        role: row.role || "",
        phone: row.phone || "",
        email: row.email || "",
        notes: row.group === "other" ? (row.details || "") : (row.notes || ""),
        site: "",
        tags: row.tags || "",
        company: "",
        href: `#/contacts/${encodeURIComponent(row.id || "")}`,
      });
    }
  }
  if (wantSite) {
    for (const row of source.sites || []) {
      rows.push({
        id: row.id,
        kind: "site",
        group: "website",
        name: row.name || "",
        role: row.purpose || "",
        phone: "",
        email: "",
        notes: "",
        site: row.url || "",
        tags: "",
        company: "",
        login_id: row.login_id || "",
        href: `#/contacts/${encodeURIComponent(row.id || "")}`,
      });
    }
  }
  if (wantVendor) {
    for (const vendor of source.vendors || []) {
      const people = Array.isArray(vendor.contacts) ? vendor.contacts : [];
      const first = people[0] || {};
      rows.push({
        id: vendor.id,
        kind: "vendor",
        group: "vendor",
        name: vendor.legal_name || vendor.dba || "",
        role: first.role || "",
        phone: first.phone || vendor.phone || "",
        email: first.email || vendor.email || "",
        notes: people.map((person) => person.name).filter(Boolean).join(", "),
        site: vendor.pay_site || vendor.website || "",
        tags: vendor.category || "",
        company: vendor.legal_name || "",
        href: `#/vendor/${encodeURIComponent(vendor.id || "")}`,
      });
    }
  }
  if (!query) return rows;
  return rows.filter((row) => hay(row).includes(query));
}

export function exportRows(input) {
  return directoryRows({ ...(input || {}), tab: "all", query: "" }).map((row) => ({
    group: row.group,
    name: row.name,
    role: row.role,
    phone: row.phone,
    email: row.email,
    site: row.site,
    notes: row.notes,
  }));
}
