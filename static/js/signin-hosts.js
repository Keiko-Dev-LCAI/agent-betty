/** Sign-in hosts. https names only. The server checks the list again on a pay run. */

const HOST = /^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?)+$/;

export function cleanSignInHost(value) {
  let text = String(value || "").trim().toLowerCase();
  if (!text || text.startsWith("http://")) return "";
  if (text.startsWith("https://")) text = text.slice(8);
  text = text.split("/")[0].split("?")[0].split("#")[0].split(":")[0];
  if (!text || text.includes("..") || !HOST.test(text)) return "";
  return text;
}

export function cleanSignInHosts(values) {
  const out = [];
  for (const item of Array.isArray(values) ? values : []) {
    const host = cleanSignInHost(item);
    if (host && !out.includes(host)) out.push(host);
    if (out.length >= 8) break;
  }
  return out;
}
