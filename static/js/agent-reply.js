import { esc } from "./format.js";
import { OUTSIDE_ATTRS } from "./footer.js?v=20261225-13";

/* One card for any outside agent's reply. Fields are escaped. The full reply stays closed. */

const PASS = new Set(["pass", "passed", "ok", "yes", "true", "clear"]);
const FAIL = new Set(["fail", "failed", "no", "false", "reject", "rejected"]);

function parseJson(text) {
  try {
    return JSON.parse(text);
  } catch {
    return null;
  }
}

function splitReply(text) {
  const raw = String(text ?? "").trim();
  if (!raw) return { lead: "", data: null };
  const whole = parseJson(raw);
  if (whole && typeof whole === "object") return { lead: "", data: whole };
  const start = raw.indexOf("{");
  const end = raw.lastIndexOf("}");
  if (start >= 0 && end > start) {
    const data = parseJson(raw.slice(start, end + 1));
    if (data && typeof data === "object" && !Array.isArray(data)) {
      return { lead: raw.slice(0, start).trim(), data };
    }
  }
  return { lead: raw, data: null };
}

function asObject(value) {
  if (!value) return null;
  if (typeof value === "object") {
    if (Array.isArray(value)) {
      const first = value.find((item) => item && typeof item === "object");
      return first || null;
    }
    return value;
  }
  const parsed = parseJson(String(value).trim());
  if (Array.isArray(parsed)) return asObject(parsed);
  if (parsed && typeof parsed === "object") return parsed;
  return null;
}

function verdictOf(value) {
  if (value === true) return "Pass";
  if (value === false) return "Does not pass";
  const text = String(value ?? "").trim().toLowerCase();
  if (!text) return "No verdict";
  if (PASS.has(text)) return "Pass";
  if (FAIL.has(text) || text === "does not pass") return "Does not pass";
  return "No verdict";
}

function shortValue(value) {
  const text = String(value ?? "");
  if (text.length <= 12) return text;
  return `${text.slice(0, 6)}…${text.slice(-4)}`;
}

function firstText(...values) {
  for (const value of values) {
    if (value == null) continue;
    if (typeof value === "object") continue;
    const text = String(value).trim();
    if (text) return text;
  }
  return "";
}

function publicHttps(value) {
  let url;
  try {
    url = new URL(String(value || "").trim());
  } catch {
    return "";
  }
  if (url.username || url.password || url.protocol !== "https:") return "";
  const host = url.hostname.toLowerCase();
  if (!host.includes(".") || host === "localhost" || host.endsWith(".localhost")) return "";
  if (host.startsWith("[") || host.includes(":")) return "";
  const labels = host.split(".");
  if (labels.some((label) => !/^[a-z0-9-]+$/.test(label) || label.startsWith("-") || label.endsWith("-"))) return "";
  if (labels.every((label) => /^\d+$/.test(label))) return "";
  return url.origin + url.pathname + url.search + url.hash;
}

function proof(row, data, receipt) {
  const network = firstText(
    data && data.network,
    data && data.chain,
    receipt && receipt.network,
    receipt && receipt.chain,
  ).toLowerCase();
  const tx = firstText(
    data && data.transaction,
    data && data.tx,
    data && data.tx_hash,
    data && data.txHash,
    receipt && receipt.transaction,
    receipt && receipt.tx,
    receipt && receipt.txHash,
    row.tx_hash,
  );
  const linkTx = firstText(row.link_tx);
  const lightchain = network.includes("light");
  let href = "";
  if (/^0x[0-9a-fA-F]{64}$/.test(linkTx)) {
    href = lightchain ? `https://lightscan.app/tx/${linkTx}` : `https://basescan.org/tx/${linkTx}`;
  }
  const nested = data && data.receipt && typeof data.receipt === "object" ? data.receipt : null;
  const receiptId = firstText(
    data && data.receipt_id,
    data && data.receiptId,
    nested && nested.id,
    nested && nested.receipt_id,
    receipt && receipt.receipt_id,
  );
  const receiptUrl = firstText(
    data && data.receipt_url,
    nested && nested.url,
    receipt && receipt.url,
  );
  const linkReceipt = publicHttps(firstText(row.link_receipt));
  return { tx, href, receiptId, receiptUrl, linkReceipt, linkTx };
}

function issueLines(data) {
  const issues = data && Array.isArray(data.issues) ? data.issues : [];
  return issues.map((item) => {
    if (!item || typeof item !== "object") return "";
    const severity = String(item.severity || "").trim();
    const problem = String(item.problem || item.message || "").trim();
    const suggestion = String(item.suggestion || "").trim();
    return [severity, problem, suggestion].filter(Boolean).join(" — ");
  }).filter(Boolean);
}

function linkHtml(href, full) {
  const safe = publicHttps(href);
  if (!safe) return esc(shortValue(full));
  return `<a href="${esc(safe)}" ${OUTSIDE_ATTRS}>${esc(shortValue(full))}</a>`;
}

export function agentReplyCard(row) {
  const source = row || {};
  const split = splitReply(source.answer);
  const data = split.data && !Array.isArray(split.data) ? split.data : null;
  const receipt = asObject(source.receipt);
  const summary = firstText(data && data.summary, split.lead);
  const verdict = verdictOf(data ? data.verdict : "");
  const name = firstText(source.agent_name, source.agent) || "Outside agent";
  const skill = firstText(source.skill_name, source.skill, source.skill_id);
  const price = firstText(source.amount, source.price);
  const priceLine = !price ? "" : price === "Practice" ? `<p>Practice</p>` : `<p>Price paid $${esc(price)}</p>`;
  const skillLine = skill ? `<p>Skill ${esc(skill)}</p>` : "";
  const issues = issueLines(data).map((line) => `<li>${esc(line)}</li>`).join("");
  const issueBlock = issues ? `<ul class="agent-reply-issues">${issues}</ul>` : "";
  const found = proof(source, data, receipt);
  const links = [];
  if (found.href) links.push(`<p>Payment ${linkHtml(found.href, found.linkTx)}</p>`);
  else if (found.tx) links.push(`<p>Payment ${esc(shortValue(found.tx))}</p>`);
  const receiptText = found.receiptUrl || found.receiptId;
  if (receiptText) {
    const shown = found.linkReceipt
      ? linkHtml(found.linkReceipt, found.receiptId || receiptText)
      : esc(shortValue(receiptText));
    links.push(`<p>Receipt ${shown}</p>`);
  }
  const body = summary
    ? `<p>${esc(summary)}</p>`
    : `<p>The agent answered, but gave no verdict</p>`;
  const fullSource = data || (source.raw && typeof source.raw === "object" ? source.raw : null);
  const fullText = fullSource ? JSON.stringify(fullSource, null, 2) : String(source.answer ?? source.raw ?? "");
  const full = `<details class="agent-reply-full"><summary>Show full reply</summary><pre class="fine agent-reply-json">${esc(fullText)}</pre></details>`;
  return `<article class="agent-reply"><p>${esc(name)}</p>${skillLine}${priceLine}<p class="agent-verdict">${esc(verdict)}</p>${body}${issueBlock}${links.join("")}${full}</article>`;
}
