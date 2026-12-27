/** Read a password CSV in the browser. Passwords never go into the page HTML. */

import { madeUpLine } from "./format.js?v=20261225-13";

export const IMPORT_WARNING = "Your file is read only in this browser. Only the logins you tick are saved, locked with your wallet. Delete the exported file from your computer after this. It has all your passwords in plain text.";
const READ_CAP = 500;
const SAVE_CAP = 200;

const FIELDS = {
  chrome: { url: "url", username: "username", password: "password", label: "name" },
  firefox: { url: "url", username: "username", password: "password", label: "url" },
  bitwarden: { url: "login_uri", username: "login_username", password: "login_password", label: "name" },
  "1password": { url: "url", username: "username", password: "password", label: "title" },
  lastpass: { url: "url", username: "username", password: "password", label: "name" },
};

export function sampleLoginCsv(sampleUrl) {
  const url = sampleUrl || "https://sample.example";
  return [
    "name,url,username,password,note",
    `Sample biller,${url},demo-bakery,sample-bakery-door-1847,demo`,
    "North shop,https://shop.example/login,shopper,not-a-real-pass,no",
    "City Bank,https://citybank.example,teller,not-a-bank-pass,bank",
    "Paper Box,https://pay.paperbox.example,buyer,not-a-vendor-pass,no",
  ].join("\n");
}

function splitCsv(text) {
  const rows = [];
  let row = [];
  let cell = "";
  let quote = false;
  const sample = String(text || "").replace(/^\uFEFF/, "");
  for (let i = 0; i < sample.length; i += 1) {
    const ch = sample[i];
    if (quote) {
      if (ch === '"') {
        if (sample[i + 1] === '"') {
          cell += '"';
          i += 1;
        } else quote = false;
      } else cell += ch;
    } else if (ch === '"') quote = true;
    else if (ch === ",") {
      row.push(cell);
      cell = "";
    } else if (ch === "\n") {
      row.push(cell);
      rows.push(row);
      row = [];
      cell = "";
    } else if (ch !== "\r") cell += ch;
  }
  if (cell.length || row.length) {
    row.push(cell);
    rows.push(row);
  }
  return rows.filter((item) => item.some((value) => String(value).trim()));
}

function normHeader(value) {
  return String(value || "").trim().toLowerCase();
}

export function detectFormat(headers) {
  const names = new Set((headers || []).map(normHeader));
  if (names.has("login_uri") && names.has("login_username") && names.has("login_password")) return "bitwarden";
  if (names.has("title") && names.has("url") && names.has("username") && names.has("password")) return "1password";
  if (names.has("url") && names.has("username") && names.has("password") && (names.has("grouping") || names.has("extra"))) return "lastpass";
  if (names.has("name") && names.has("url") && names.has("username") && names.has("password") && names.has("note")) return "chrome";
  if (names.has("url") && names.has("username") && names.has("password")) return "firefox";
  return "";
}

function privateHost(host) {
  const name = String(host || "").toLowerCase().replace(/^\[|\]$/g, "");
  if (!name || name === "localhost" || name.endsWith(".localhost") || name.endsWith(".local") || name.endsWith(".internal")) return true;
  if (name === "::1" || name.includes(":")) return true;
  const parts = name.split(".");
  if (parts.length !== 4 || parts.some((part) => !/^\d+$/.test(part))) return false;
  const nums = parts.map(Number);
  const [a, b] = nums;
  if (nums.some((part) => part > 255)) return true;
  if (a === 10 || a === 127 || a === 0) return true;
  if (a === 169 && b === 254) return true;
  if (a === 192 && b === 168) return true;
  if (a === 172 && b >= 16 && b <= 31) return true;
  return false;
}

export function httpsHost(value) {
  const url = httpsLoginUrl(value);
  if (!url) return "";
  try {
    return new URL(url).hostname.toLowerCase();
  } catch {
    return "";
  }
}

export function httpsLoginUrl(value) {
  try {
    const parsed = new URL(String(value || "").trim());
    if (parsed.protocol !== "https:") return "";
    if (parsed.username || parsed.password) return "";
    const host = parsed.hostname.toLowerCase();
    if (!host || privateHost(host)) return "";
    const path = parsed.pathname || "";
    const search = parsed.search || "";
    if ((path === "" || path === "/") && !search) return `https://${host}`;
    return `https://${host}${path || "/"}${search}`;
  } catch {
    return "";
  }
}

function cell(row, headers, name) {
  const index = headers.findIndex((header) => normHeader(header) === name);
  if (index < 0 || index >= row.length) return "";
  return String(row[index] || "").trim();
}

function rowFrom(headers, raw, fields) {
  const url = fields.url === null ? raw[fields.urlIndex] : cell(raw, headers, fields.url);
  const username = fields.username === null ? raw[fields.usernameIndex] : cell(raw, headers, fields.username);
  const password = fields.password === null ? raw[fields.passwordIndex] : cell(raw, headers, fields.password);
  const label = fields.label === null ? raw[fields.labelIndex] : cell(raw, headers, fields.label);
  const full = httpsLoginUrl(url);
  const host = httpsHost(full);
  if (!host || !String(password || "").trim()) return null;
  return {
    id: "",
    label: String(label || host).slice(0, 80),
    url: full,
    host,
    username: String(username || "").trim(),
    password: String(password),
    kind: "",
    checked: false,
    replace: false,
    duplicate: false,
    sample: false,
  };
}

export function parseLoginCsv(text, columns) {
  const table = splitCsv(text);
  if (!table.length) return { format: "", headers: [], rows: [], skipped: 0, truncated: false, needsColumns: false };
  const headers = table[0];
  const format = columns ? "custom" : detectFormat(headers);
  const body = table.slice(1, READ_CAP + 1);
  const truncated = table.length - 1 > READ_CAP;
  if (!format) {
    return { format: "", headers, rows: [], skipped: 0, truncated, needsColumns: true, pending: body };
  }
  const fields = columns
    ? { url: null, username: null, password: null, label: null, urlIndex: columns.site, usernameIndex: columns.username, passwordIndex: columns.password, labelIndex: columns.label }
    : FIELDS[format];
  const rows = [];
  let skipped = 0;
  body.forEach((raw, index) => {
    const made = rowFrom(headers, raw, fields);
    if (!made) {
      skipped += 1;
      return;
    }
    made.id = `import-${index + 1}`;
    rows.push(made);
  });
  return { format, headers, rows, skipped, truncated, needsColumns: false };
}

export function applyColumns(headers, pending, columns) {
  const fields = {
    url: null,
    username: null,
    password: null,
    label: null,
    urlIndex: Number(columns.site),
    usernameIndex: Number(columns.username),
    passwordIndex: Number(columns.password),
    labelIndex: Number(columns.label),
  };
  const rows = [];
  let skipped = 0;
  (pending || []).forEach((raw, index) => {
    const made = rowFrom(headers || [], raw, fields);
    if (!made) {
      skipped += 1;
      return;
    }
    made.id = `import-${index + 1}`;
    rows.push(made);
  });
  return { rows, skipped };
}

export function markReview(rows, existing, sampleHost) {
  const sample = httpsHost(sampleHost) || hostOnly(sampleHost);
  return (rows || []).map((row) => {
    const duplicate = (existing || []).some((item) => sameLogin(item, row));
    const sampleRow = !!sample && row.host === sample && (row.username === "demo-bakery" || row.username === "demo-2fa");
    return { ...row, duplicate, sample: sampleRow, checked: false, replace: false };
  });
}

function hostOnly(value) {
  const text = String(value || "").trim();
  if (!text) return "";
  if (text.includes("://")) return httpsHost(text) || "";
  return text.split("/")[0].split(":")[0].toLowerCase();
}

export function sameLogin(item, row) {
  const left = hostOnly(item && (item.site || item.url || item.host));
  const right = hostOnly(row && (row.host || row.site || row.url));
  if (!left || !right || left !== right) return false;
  return String((item && item.username) || "") === String((row && row.username) || "");
}

export function savePlan(rows) {
  const chosen = [];
  for (const row of rows || []) {
    if (!row.checked) continue;
    if (row.duplicate && !row.replace) continue;
    const url = httpsLoginUrl(row.url || `https://${row.host}`);
    if (!url || !httpsHost(url)) continue;
    if (chosen.length >= SAVE_CAP) break;
    chosen.push({
      id: row.id,
      host: row.host,
      url,
      username: row.username,
      password: row.password,
      label: row.label,
      kind: row.kind === "bank" || row.kind === "vendor" ? row.kind : "",
      sample: !!row.sample,
    });
  }
  return chosen;
}

export function demoDecision(chosen) {
  if ((chosen || []).some((row) => !row.sample)) return { ok: false, message: "Demo mode can't save real logins." };
  return { ok: true, message: "" };
}

export function postedBodies(chosen, pin) {
  return (chosen || []).map((row) => ({
    record: {
      kind: "login",
      id: row.id,
      iv: "iv",
      ciphertext: "ct",
      payment_pin: pin,
      activity: { action: "vault_add", target: row.id },
    },
    policy: { host: row.host, kind: row.kind || "", url: row.url || "" },
  }));
}

export function wipeImport(state) {
  if (!state) return;
  for (const row of state.rows || []) {
    row.password = "";
    row.username = "";
    row.url = "";
    row.label = "";
    row.host = "";
  }
  if (state.rows) state.rows.length = 0;
  for (const row of state.pending || []) {
    for (let i = 0; i < row.length; i += 1) row[i] = "";
    row.length = 0;
  }
  if (state.pending) state.pending.length = 0;
  state.text = "";
  state.wiped = true;
}

export function importHtml(state, esc) {
  const safe = esc || ((value) => String(value ?? ""));
  const warning = `<p class="fine">${safe(IMPORT_WARNING)}</p>`;
  if (!state || state.phase === "pick") {
    const made = madeUpLine({ config: { mode: state && state.demo ? "demo" : "self-hosted" } });
    return `${made}${warning}<div class="row">
      <label class="btn">Import logins<input id="login-import-file" type="file" accept=".csv,text/csv" hidden></label>
      ${state && state.demo ? `<button type="button" class="btn ghost" data-action="login-import-sample">Try with a sample file</button>` : ""}
      <button type="button" class="btn ghost" data-action="login-import-cancel">Cancel</button>
    </div>`;
  }
  if (state.needsColumns) {
    const options = (state.headers || []).map((header, index) => `<option value="${index}">${safe(header || `Column ${index + 1}`)}</option>`).join("");
    return `${warning}<p>Pick the columns.</p><div class="row">
      <label>Site<select id="import-col-site">${options}</select></label>
      <label>Username<select id="import-col-username">${options}</select></label>
      <label>Password<select id="import-col-password">${options}</select></label>
      <label>Label<select id="import-col-label">${options}</select></label>
      <button type="button" class="btn" data-action="login-import-columns">Use these columns</button>
      <button type="button" class="btn ghost" data-action="login-import-cancel">Cancel</button>
    </div>`;
  }
  const rows = (state.rows || []).map((row, index) => `<tr>
    <td><input type="checkbox" data-import-check="${index}"${row.checked ? " checked" : ""}></td>
    <td>${safe(row.url || row.host)}</td>
    <td>${safe(row.username)}</td>
    <td>••••••••</td>
    <td><button type="button" class="btn ghost" data-action="login-import-kind" data-index="${index}" data-kind="vendor">Vendor</button>
      <button type="button" class="btn ghost" data-action="login-import-kind" data-index="${index}" data-kind="bank">Bank</button>
      ${safe(row.kind === "bank" ? "Bank" : row.kind === "vendor" ? "Vendor" : "Choose")}</td>
    <td>${row.duplicate ? `Already saved. <label class="check"><input type="checkbox" data-import-replace="${index}"${row.replace ? " checked" : ""}>Replace</label>` : ""}</td>
  </tr>`).join("");
  const note = state.skipped ? `<p class="fine">${safe(String(state.skipped))} rows skipped. A row needs an https site and a password. Local and private sites are left out.</p>` : "";
  return `${warning}${note}<table class="cards"><thead><tr><th>Save</th><th>Site</th><th>Username</th><th>Password</th><th>Type</th><th></th></tr></thead><tbody>${rows}</tbody></table>
    <div class="row"><button type="button" class="btn" data-action="login-import-save">Save ticked logins</button>
    <button type="button" class="btn ghost" data-action="login-import-cancel">Cancel</button></div>`;
}
