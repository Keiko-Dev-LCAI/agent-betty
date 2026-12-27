/** Secret shapes. A word such as password is not a secret. A number shape is. */

const IBAN = /^[A-Z]{2}\d{2}[A-Z0-9]{11,30}$/;
const IBAN_SPACED = /[A-Za-z]{2}\d{2}(?:[ \-][A-Za-z0-9]{1,4}){3,10}/g;
const IBAN_TOKEN = /[A-Za-z0-9]{15,34}/g;
const SSN = /\d{3}-\d{2}-\d{4}/;
const EIN = /\d{2}-\d{7}/;
const RUN = /\d(?:[ \-]?\d){12,}/g;

function ibanHit(raw) {
  const spaced = raw.match(IBAN_SPACED) || [];
  IBAN_SPACED.lastIndex = 0;
  if (spaced.some((hit) => IBAN.test(hit.replace(/[^A-Za-z0-9]/g, "").toUpperCase()))) return true;
  const tokens = raw.match(IBAN_TOKEN) || [];
  IBAN_TOKEN.lastIndex = 0;
  return tokens.some((token) => IBAN.test(token.toUpperCase()));
}

export function secretShape(text) {
  const raw = String(text || "");
  if (ibanHit(raw) || SSN.test(raw) || EIN.test(raw)) return true;
  const runs = raw.match(RUN) || [];
  RUN.lastIndex = 0;
  return runs.some((run) => run.replace(/\D/g, "").length >= 13);
}

function ibanSpan(hit) {
  let cut = hit;
  let compact = cut.replace(/[^A-Za-z0-9]/g, "").toUpperCase();
  while (/\s+[A-Za-z]+$/.test(cut)) {
    const shorter = cut.replace(/\s+[A-Za-z]+$/, "");
    const next = shorter.replace(/[^A-Za-z0-9]/g, "").toUpperCase();
    if (/^[A-Z]{2}\d{2}[A-Z0-9]{11,30}$/.test(next)) {
      cut = shorter;
      compact = next;
      continue;
    }
    break;
  }
  if (!/^[A-Z]{2}\d{2}[A-Z0-9]{11,30}$/.test(compact)) return null;
  return cut;
}

export function redactShape(text) {
  return String(text || "")
    .replace(/\d{3}-\d{2}-\d{4}/g, " ")
    .replace(/\d{2}-\d{7}/g, " ")
    .replace(/\d(?:[ \-]?\d){12,}/g, (run) => (run.replace(/\D/g, "").length >= 13 ? " " : run))
    .replace(/[A-Za-z]{2}\d{2}(?:[ \-]?[A-Za-z0-9]){11,30}/g, (hit) => {
      const cut = ibanSpan(hit);
      if (!cut) return hit;
      return ` ${hit.slice(cut.length)}`;
    });
}
