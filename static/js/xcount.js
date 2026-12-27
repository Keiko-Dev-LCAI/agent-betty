/** Weighted length for one X post. A link counts as 23. An emoji counts as 2. */

export const X_LIMIT = 280;
export const POST_LIMIT = 2000;
export const LONG = "This post is too long for a standard X account.";

const SCALE = 100;
const RANGES = [
  [0, 4351, 100],
  [8192, 8205, 100],
  [8208, 8223, 100],
  [8242, 8247, 100],
];
const TRIM = new Set([".", ",", "!", "?", ":", ";", ")", "]", "'", "\""]);
const TLDS = "com|org|net|edu|gov|io|co|uk|de|fr|app|dev|shop|blog|info|biz|us|me|tv|ai|xyz|site|online|store|ca|au|jp|nl|se|no|es|it|ch|be|nz|in|br|mx";
const EXPLICIT = /https?:\/\/[^\s<>"]+/gi;
const WWW = /www\.[^\s<>"]+/gi;
const BARE = new RegExp(
  `\\b[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*\\.(?:${TLDS})\\b`,
  "gi",
);
const EMOJI = /\p{Extended_Pictographic}(?:\uFE0F|\uFE0E)?(?:\u200D\p{Extended_Pictographic}(?:\uFE0F|\uFE0E)?)*/gu;

function charWeight(code) {
  for (const [start, end, weight] of RANGES) {
    if (code >= start && code <= end) return weight;
  }
  return 200;
}

function pointIndex(text, unit) {
  let index = 0;
  let units = 0;
  for (const char of text) {
    if (units >= unit) return index;
    units += char.length;
    index += 1;
  }
  return index;
}

function collect(text, pattern, kind) {
  const found = [];
  pattern.lastIndex = 0;
  let match = pattern.exec(text);
  while (match) {
    let raw = match[0];
    while (raw && TRIM.has(raw[raw.length - 1])) raw = raw.slice(0, -1);
    if (raw) {
      found.push({
        start: pointIndex(text, match.index),
        stop: pointIndex(text, match.index + raw.length),
        kind,
      });
    }
    match = pattern.exec(text);
  }
  return found;
}

function entities(text) {
  const found = [
    ...collect(text, EXPLICIT, "url"),
    ...collect(text, WWW, "url"),
    ...collect(text, BARE, "url"),
    ...collect(text, EMOJI, "emoji"),
  ];
  found.sort((left, right) => left.start - right.start || (right.stop - right.start) - (left.stop - left.start));
  const map = new Map();
  let covered = 0;
  for (const item of found) {
    if (item.start < covered || map.has(item.start)) continue;
    map.set(item.start, item);
    covered = item.stop;
  }
  return map;
}

export function xWeighted(text) {
  const normalized = String(text || "").normalize("NFC").replace(/\r\n|\r|\n/g, "\n");
  const points = Array.from(normalized);
  const map = entities(normalized);
  let weight = 0;
  let index = 0;
  while (index < points.length) {
    const item = map.get(index);
    if (item && item.kind === "url") {
      weight += 23 * SCALE;
      index = item.stop;
      continue;
    }
    if (item && item.kind === "emoji") {
      weight += 200;
      index = item.stop;
      continue;
    }
    weight += charWeight(points[index].codePointAt(0));
    index += 1;
  }
  return Math.floor(weight / SCALE);
}

export function postCount(place, text) {
  const raw = String(text || "");
  if (place === "x") {
    const weighted = xWeighted(raw);
    const tooLong = weighted > X_LIMIT;
    const line = tooLong ? `${weighted} of ${X_LIMIT}. ${LONG}` : `${weighted} of ${X_LIMIT}`;
    return { weighted, limit: X_LIMIT, tooLong, line };
  }
  const weighted = raw.length;
  const tooLong = weighted > POST_LIMIT;
  return { weighted, limit: POST_LIMIT, tooLong, line: `${weighted} of ${POST_LIMIT}` };
}
