import { outsideLink } from "./footer.js?v=20261225-13";

/* A Lightscan job page only exists for a numeric on-chain id. Anything else stays unlinked. */

export function chainJobId(value) {
  const text = String(value ?? "").trim().replace(/^chatcmpl-/, "");
  return /^[1-9]\d{0,18}$/.test(text) ? text : "";
}

export function jobLinkHtml(value) {
  const id = chainJobId(value);
  if (!id) return `<span>Job pending</span>`;
  return outsideLink(`https://lightscan.app/ai/jobs/${id}`, `Job ${id} on Lightscan`);
}
