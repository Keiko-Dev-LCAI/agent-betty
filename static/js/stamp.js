import { esc, formatLong } from "./format.js?v=20261225-13";

export function paidStampSVG({ date, conf, byHand, mini = false }) {
  const shown = formatLong(date);
  const width = mini ? 168 : 360;
  const height = mini ? 64 : (byHand ? 142 : 130);
  const title = mini ? 28 : 40;
  const dateY = mini ? 46 : 78;
  const confY = mini ? 58 : (byHand ? 108 : 112);
  const lineY = dateY + (mini ? 4 : 8);
  return `<svg class="stamp${mini ? " mini-stamp" : ""}" viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" role="img" aria-label="Paid in full">
    <rect x="3" y="3" width="${width - 6}" height="${height - 6}" rx="2" fill="#ffffff" stroke="#E0284F" stroke-width="${mini ? 3 : 6}"></rect>
    <text x="${width / 2}" y="${title}" text-anchor="middle" fill="#E0284F" font-family="Inter, sans-serif" font-size="${mini ? 16 : 32}" font-weight="800" letter-spacing="1">PAID IN FULL</text>
    <text x="${width / 2}" y="${dateY}" text-anchor="middle" fill="#E0284F" font-family="Source Serif 4, Georgia, serif" font-size="${mini ? 11 : 20}">DATE: ${esc(shown)}</text>
    <line x1="${width * 0.42}" y1="${lineY}" x2="${width * 0.78}" y2="${lineY}" stroke="#E0284F" stroke-width="${mini ? 1 : 2}"></line>
    <text x="${width / 2}" y="${confY}" text-anchor="middle" fill="#E0284F" font-family="Inter, sans-serif" font-size="${mini ? 9 : 14}" font-weight="700">Conf # ${esc(conf || "")}</text>
    ${byHand && !mini ? `<text x="${width / 2}" y="128" text-anchor="middle" fill="#E0284F" font-family="Inter, sans-serif" font-size="13" font-weight="700">Marked by hand</text>` : ""}
  </svg>`;
}
