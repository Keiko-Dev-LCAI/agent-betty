/** Turns chosen files into one paper on this device. Several photos become pages, in order. */
import { paperType, pictureSize } from "./papers.js?v=20261225-13";

const PIECE = 32 * 1024;
const PAPER_MAX = 25 * 1024 * 1024;

export const BAD_TYPE = "That file type can't be used. Use a PDF, a picture, a Word file, a spreadsheet, or a text file.";
export const PHOTOS_ONLY = "Several files at once can only be photos.";
export const TOO_BIG = "That paper is over 25 MB.";

export function jpegPagesToPdf(pages) {
  if (!pages || !pages.length) throw new Error("Add a photo first.");
  const enc = new TextEncoder();
  const parts = [];
  let size = 0;
  const add = (chunk) => {
    const bytes = typeof chunk === "string" ? enc.encode(chunk) : chunk;
    parts.push(bytes);
    size += bytes.length;
  };
  const offsets = [];
  const imageId = (i) => 3 + i * 3;
  const contentId = (i) => 4 + i * 3;
  const pageId = (i) => 5 + i * 3;
  const last = pageId(pages.length - 1);
  add("%PDF-1.4\n");
  const startObj = (n) => {
    offsets[n] = size;
    add(`${n} 0 obj\n`);
  };
  const endObj = () => add("endobj\n");
  startObj(1);
  add("<< /Type /Catalog /Pages 2 0 R >>\n");
  endObj();
  const kids = [];
  for (let i = 0; i < pages.length; i += 1) kids.push(`${pageId(i)} 0 R`);
  startObj(2);
  add(`<< /Type /Pages /Kids [${kids.join(" ")}] /Count ${pages.length} >>\n`);
  endObj();
  for (let i = 0; i < pages.length; i += 1) {
    const page = pages[i];
    const w = Math.max(1, Math.round(Number(page.width) || 1));
    const h = Math.max(1, Math.round(Number(page.height) || 1));
    const jpeg = page.bytes;
    startObj(imageId(i));
    add(`<< /Type /XObject /Subtype /Image /Width ${w} /Height ${h} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${jpeg.length} >>\nstream\n`);
    add(jpeg);
    add("\nendstream\n");
    endObj();
    const content = enc.encode(`q\n${w} 0 0 ${h} 0 0 cm\n/Im0 Do\nQ\n`);
    startObj(contentId(i));
    add(`<< /Length ${content.length} >>\nstream\n`);
    add(content);
    add("\nendstream\n");
    endObj();
    startObj(pageId(i));
    add(`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${w} ${h}] /Resources << /XObject << /Im0 ${imageId(i)} 0 R >> >> /Contents ${contentId(i)} 0 R >>\n`);
    endObj();
  }
  const xrefAt = size;
  add(`xref\n0 ${last + 1}\n`);
  add("0000000000 65535 f \n");
  for (let n = 1; n <= last; n += 1) add(`${String(offsets[n] || 0).padStart(10, "0")} 00000 n \n`);
  add(`trailer\n<< /Size ${last + 1} /Root 1 0 R >>\nstartxref\n${xrefAt}\n%%EOF\n`);
  const out = new Uint8Array(size);
  let at = 0;
  for (const chunk of parts) {
    out.set(chunk, at);
    at += chunk.length;
  }
  return out;
}

async function pngAsJpeg(bytes) {
  if (typeof createImageBitmap !== "function" || typeof OffscreenCanvas !== "function") {
    throw new Error("Add this picture on its own, or use a JPEG.");
  }
  const bitmap = await createImageBitmap(new Blob([bytes], { type: "image/png" }));
  try {
    const canvas = new OffscreenCanvas(bitmap.width, bitmap.height);
    canvas.getContext("2d").drawImage(bitmap, 0, 0);
    const jpeg = new Uint8Array(await (await canvas.convertToBlob({ type: "image/jpeg", quality: 0.92 })).arrayBuffer());
    return { bytes: jpeg, width: bitmap.width, height: bitmap.height };
  } finally {
    bitmap.close();
  }
}

export async function packFiles(fileList) {
  const files = Array.from(fileList || []).filter((file) => file && typeof file.arrayBuffer === "function");
  if (!files.length) throw new Error("Choose a file.");
  const rows = [];
  for (const file of files) {
    const bytes = new Uint8Array(await file.arrayBuffer());
    if (bytes.length > PAPER_MAX) throw new Error(TOO_BIG);
    const type = await paperType(bytes, file.name || "");
    if (!type) throw new Error(BAD_TYPE);
    rows.push({ name: file.name || "paper", bytes, type });
  }
  if (rows.length === 1) return { bytes: rows[0].bytes, type: rows[0].type, name: rows[0].name };
  if (rows.some((row) => row.type !== "jpg" && row.type !== "png")) throw new Error(PHOTOS_ONLY);
  const pages = [];
  for (const row of rows) {
    if (row.type === "jpg") {
      const size = pictureSize(row.bytes);
      pages.push({ bytes: row.bytes, width: size.width || 1, height: size.height || 1 });
    } else pages.push(await pngAsJpeg(row.bytes));
  }
  const bytes = jpegPagesToPdf(pages);
  if (bytes.length > PAPER_MAX) throw new Error(TOO_BIG);
  const stem = String(rows[0].name || "photos").replace(/\.[^.]+$/, "");
  return { bytes, type: "pdf", name: `${stem}.pdf` };
}

export function contentPieces(bytes) {
  const out = [];
  const total = Math.max(bytes.length, 1);
  for (let at = 0; at < total; at += PIECE) out.push(bytes.subarray(at, Math.min(bytes.length, at + PIECE)));
  return out.length ? out : [new Uint8Array()];
}
