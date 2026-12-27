/** Reads a paper on this device. Nothing is sent anywhere, and nothing inside a paper is run. */
import { parseCsv, parseWorkbook, unzip } from "./office.js?v=20261225-13";

export const PAPER_MAX = 25 * 1024 * 1024;
export const PAGE_MAX = 1000;
export const PICTURE_PIXELS = 120e6;
export const BAD_TYPE = "Betty can't use this type of file. Choose a PDF, JPG, PNG, DOCX, XLSX, CSV or TXT.";
export const PAPER_TOO_BIG = "This paper is over 25 MB. Choose a smaller file.";
export const PICTURE_TOO_BIG = "This picture is too large for Betty to open.";
export const LOCKED_PDF = "This PDF has a password. Save a copy without the password, then add that.";
export const BROKEN_FILE = "Betty couldn't open this file. It may be damaged.";
export const HARD_TO_READ = "Hard to read. Add a few words so you can find it.";

export const STOPPED_PAGE = "This paper closed the page while Betty was opening it. Type the bill in yourself, or save a new copy of the file.";

const READ_PIXELS = 7e6;
const SMALL_PIXELS = 3e6;
const TRY_MS = 25_000;
const PAGE_MS = 60_000;
const SURE = 70;
const VERY_SURE = 94;
const WORD_SURE = 45;
const TEXT_MAX = 2_000_000;
const PDF_HOME = new URL("../vendor/pdfjs/", import.meta.url).href;
const READER_HOME = new URL("../vendor/tesseract/", import.meta.url).href;

const OPENING = "ab.opening";
const OPEN_TRIES = 2;
const openHere = new Set();

function openingMarks() {
  try {
    const marks = JSON.parse(globalThis.localStorage.getItem(OPENING) || "{}");
    return marks && typeof marks === "object" && !Array.isArray(marks) ? marks : {};
  } catch {
    return {};
  }
}

function setOpening(key, count) {
  try {
    const marks = Object.entries(openingMarks()).filter(([name]) => name !== key).slice(-40);
    if (count) marks.push([key, count]);
    globalThis.localStorage.setItem(OPENING, JSON.stringify(Object.fromEntries(marks)));
  } catch { /* a browser that keeps nothing cannot count */ }
}

// A page that is closed or refreshed says so. A page that a paper brought down cannot, and its mark stays.
if (globalThis.addEventListener) {
  globalThis.addEventListener("pagehide", () => {
    for (const key of openHere) setOpening(key, 0);
  });
}

async function openingKey(bytes, use) {
  if (!globalThis.crypto || !crypto.subtle) return "";
  const hash = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
  return use + Array.from(hash.subarray(0, 12), (one) => one.toString(16).padStart(2, "0")).join("");
}

/** Any paper that brought the page down twice is left alone, so it can't do that at every start. */
async function whileOpening(key, work) {
  if (!key) return work();
  const tries = Number(openingMarks()[key]) || 0;
  if (tries >= OPEN_TRIES) throw new Error(STOPPED_PAGE);
  setOpening(key, tries + 1);
  openHere.add(key);
  try {
    return await work();
  } finally {
    openHere.delete(key);
    setOpening(key, 0);
  }
}

/** The person asked for this paper by hand, so the count starts over. */
export async function openAfresh(bytes) {
  setOpening(await openingKey(bytes, "read:"), 0);
}

function starts(bytes, ...values) {
  return values.every((value, index) => bytes[index] === value);
}

function plainText(bytes) {
  if (starts(bytes, 0xff, 0xfe)) return new TextDecoder("utf-16le").decode(bytes);
  if (starts(bytes, 0xfe, 0xff)) return new TextDecoder("utf-16be").decode(bytes);
  if (bytes.includes(0)) return null;
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    const text = new TextDecoder("windows-1252").decode(bytes);
    // eslint-disable-next-line no-control-regex
    const odd = (text.match(/[\u0001-\u0008\u000e-\u001f\u007f-\u009f]/g) || []).length;
    return odd * 200 > text.length ? null : text;
  }
}

/** The real type, from the content. The name only tells a CSV from a TXT. */
export async function paperType(bytes, name = "") {
  if (!bytes || !bytes.length) return "";
  if (starts(bytes, 0xff, 0xd8, 0xff)) return "jpg";
  if (starts(bytes, 0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a)) return "png";
  const head = new TextDecoder("latin1").decode(bytes.subarray(0, 1024));
  if (head.includes("%PDF-")) return "pdf";
  if (starts(bytes, 0x50, 0x4b, 0x03, 0x04)) {
    const seen = new Set();
    try {
      await unzip(bytes, (entry) => {
        seen.add(entry);
        return false;
      });
    } catch {
      return "";
    }
    if (seen.has("word/document.xml")) return "docx";
    if (seen.has("xl/workbook.xml")) return "xlsx";
    return "";
  }
  if (plainText(bytes) === null) return "";
  return /\.csv$/i.test(name) ? "csv" : "txt";
}

/** Width and height written in the file, read before any picture is unpacked. */
export function pictureSize(bytes) {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  if (starts(bytes, 0x89, 0x50) && bytes.length > 24) return { width: view.getUint32(16), height: view.getUint32(20) };
  let at = 2;
  while (at + 9 < bytes.length) {
    if (bytes[at] !== 0xff) {
      at += 1;
      continue;
    }
    const mark = bytes[at + 1];
    if (mark === 0xff || mark === 0x01 || (mark >= 0xd0 && mark <= 0xd9)) {
      at += mark === 0xff ? 1 : 2;
      continue;
    }
    if (mark >= 0xc0 && mark <= 0xcf && ![0xc4, 0xc8, 0xcc].includes(mark)) {
      return { width: view.getUint16(at + 7), height: view.getUint16(at + 5) };
    }
    at += 2 + view.getUint16(at + 2);
  }
  return { width: 0, height: 0 };
}

/** Letters and digits that a person could search for. A font without a real alphabet gives none. */
export function readableWords(text) {
  const value = String(text || "");
  const solid = value.replace(/\s/g, "");
  if (!solid) return 0;
  const known = (solid.match(/[\p{L}\p{N}\p{P}\p{Sc}\p{Sm}]/gu) || []).join("").length;
  if (known / solid.length < 0.7) return 0;
  return (value.match(/[\p{L}\p{N}]{2,}/gu) || []).length;
}

function tidy(text) {
  return String(text || "")
    .slice(0, TEXT_MAX)
    .split(/\r\n|\r|\n|\f/)
    .map((line) => line.replace(/[^\S\n]+/g, " ").trim())
    .filter(Boolean)
    .join("\n");
}

function newCanvas(width, height) {
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(width));
  canvas.height = Math.max(1, Math.round(height));
  return canvas;
}

function drop(canvas) {
  if (!canvas) return;
  canvas.width = 0;
  canvas.height = 0;
}

let pdfReady = null;

async function pdfLib() {
  if (!pdfReady) {
    pdfReady = import("../vendor/pdfjs/pdf.min.mjs").then((lib) => {
      lib.GlobalWorkerOptions.workerSrc = `${PDF_HOME}pdf.worker.min.mjs`;
      return lib;
    });
    pdfReady.catch(() => {
      pdfReady = null;
    });
  }
  return pdfReady;
}

export async function openPdf(bytes) {
  const lib = await pdfLib();
  // The library takes over the bytes it is given, so it gets its own copy.
  const task = lib.getDocument({
    data: bytes.slice(),
    cMapUrl: `${PDF_HOME}cmaps/`,
    standardFontDataUrl: `${PDF_HOME}standard_fonts/`,
    iccUrl: `${PDF_HOME}iccs/`,
    wasmUrl: `${PDF_HOME}wasm/`,
    maxImageSize: PICTURE_PIXELS,
    enableXfa: false,
    stopAtErrors: false,
    verbosity: 0,
  });
  try {
    return { lib, task, doc: await task.promise };
  } catch (error) {
    await task.destroy().catch(() => {});
    throw new Error(error && error.name === "PasswordException" ? LOCKED_PDF : BROKEN_FILE);
  }
}

async function pdfPageCanvas(lib, page, scale) {
  const viewport = page.getViewport({ scale });
  const canvas = newCanvas(viewport.width, viewport.height);
  // Filled form boxes are drawn. Links and buttons are only a picture.
  await page.render({ canvas, viewport, annotationMode: lib.AnnotationMode.ENABLE, background: "#ffffff" }).promise;
  return canvas;
}

async function pdfPageWords(page) {
  const content = await page.getTextContent();
  let text = "";
  for (const item of content.items) {
    if (typeof item.str !== "string") continue;
    text += item.str;
    if (item.hasEOL) text += "\n";
  }
  const boxes = await page.getAnnotations({ intent: "display" }).catch(() => []);
  const filled = boxes
    .filter((box) => box.fieldType && !box.password && !box.checkBox && !box.radioButton)
    .map((box) => (Array.isArray(box.fieldValue) ? box.fieldValue.join(" ") : box.fieldValue))
    .filter((value) => typeof value === "string" && value.trim());
  return tidy([text, ...filled].join("\n"));
}

/** The share of the page its largest picture covers, following every move and resize on the page. */
async function pictureShare(lib, page) {
  const { OPS, Util } = lib;
  const list = await page.getOperatorList();
  const view = page.getViewport({ scale: 1 });
  const area = Math.max(1, view.width * view.height);
  const stack = [];
  let now = [1, 0, 0, 1, 0, 0];
  let most = 0;
  const pictures = new Set([OPS.paintImageXObject, OPS.paintInlineImageXObject, OPS.paintImageMaskXObject, OPS.paintInlineImageXObjectGroup, OPS.paintImageMaskXObjectGroup, OPS.paintImageXObjectRepeat, OPS.paintImageMaskXObjectRepeat]);
  let strips = 0;
  for (let index = 0; index < list.fnArray.length; index += 1) {
    const step = list.fnArray[index];
    const args = list.argsArray[index];
    if (step === OPS.save || step === OPS.paintFormXObjectBegin) stack.push(now);
    if (step === OPS.restore || step === OPS.paintFormXObjectEnd) now = stack.pop() || now;
    if (step === OPS.transform) now = Util.transform(now, args);
    if (step === OPS.paintFormXObjectBegin && args && args[0]) now = Util.transform(now, args[0]);
    if (pictures.has(step)) {
      const size = Math.abs(now[0] * now[3] - now[1] * now[2]) / area;
      strips += size;
      most = Math.max(most, size, Math.min(1, strips));
    }
  }
  return most;
}

/** True when the page is one even shade, such as the back of a scan. */
function blankCanvas(canvas) {
  const small = newCanvas(160, 160);
  const pen = small.getContext("2d", { willReadFrequently: true });
  pen.drawImage(canvas, 0, 0, 160, 160);
  const { data } = pen.getImageData(0, 0, 160, 160);
  let low = 255;
  let high = 0;
  for (let at = 0; at < data.length; at += 4) {
    const shade = (data[at] * 3 + data[at + 1] * 6 + data[at + 2]) / 10;
    if (shade < low) low = shade;
    if (shade > high) high = shade;
  }
  drop(small);
  return high - low < 24;
}

async function pictureCanvas(bytes, type) {
  const size = pictureSize(bytes);
  if (!size.width || !size.height) throw new Error(BROKEN_FILE);
  if (size.width * size.height > PICTURE_PIXELS) throw new Error(PICTURE_TOO_BIG);
  let picture;
  try {
    picture = await createImageBitmap(new Blob([bytes], { type: type === "png" ? "image/png" : "image/jpeg" }), { imageOrientation: "from-image" });
  } catch {
    throw new Error(BROKEN_FILE);
  }
  const canvas = newCanvas(picture.width, picture.height);
  const pen = canvas.getContext("2d");
  pen.fillStyle = "#ffffff";
  pen.fillRect(0, 0, canvas.width, canvas.height);
  pen.drawImage(picture, 0, 0);
  picture.close();
  return canvas;
}

/** A copy at a size the reader does well with. Small pictures are made larger, large ones smaller. */
function sized(canvas) {
  const pixels = canvas.width * canvas.height;
  const scale = pixels > READ_PIXELS ? Math.sqrt(READ_PIXELS / pixels) : Math.min(2.5, Math.max(1, Math.sqrt(SMALL_PIXELS / pixels)));
  const copy = newCanvas(canvas.width * scale, canvas.height * scale);
  const pen = copy.getContext("2d", { willReadFrequently: true });
  pen.imageSmoothingQuality = "high";
  pen.drawImage(canvas, 0, 0, copy.width, copy.height);
  return copy;
}

/** The mean around each point, for a square of 2 * reach + 1. */
function around(from, width, height, reach) {
  const sums = new Float64Array((width + 1) * (height + 1));
  for (let y = 0; y < height; y += 1) {
    let row = 0;
    for (let x = 0; x < width; x += 1) {
      row += from[y * width + x];
      sums[(y + 1) * (width + 1) + x + 1] = sums[y * (width + 1) + x + 1] + row;
    }
  }
  const out = new Float32Array(width * height);
  for (let y = 0; y < height; y += 1) {
    const top = Math.max(0, y - reach);
    const end = Math.min(height, y + reach + 1);
    for (let x = 0; x < width; x += 1) {
      const left = Math.max(0, x - reach);
      const right = Math.min(width, x + reach + 1);
      const sum = sums[end * (width + 1) + right] - sums[top * (width + 1) + right] - sums[end * (width + 1) + left] + sums[top * (width + 1) + left];
      out[y * width + x] = sum / ((end - top) * (right - left));
    }
  }
  return out;
}

/** How speckled the paper is. The middle of many small steps, so writing does not count. */
function grainOf(canvas) {
  const { data } = canvas.getContext("2d", { willReadFrequently: true }).getImageData(0, 0, canvas.width, canvas.height);
  const steps = [];
  for (let at = 4; at < data.length - 4; at += 4 * 997) {
    steps.push(Math.abs(data[at + 1] * 2 - data[at - 3] - data[at + 5]) / (data[at + 1] + 8));
  }
  steps.sort((a, b) => a - b);
  return steps[Math.floor(steps.length / 2)] || 0;
}

/** Evens out shade and grain, so a dark photo looks like ink on white paper. Changes the canvas it is given. */
function evened(canvas) {
  const { width, height } = canvas;
  const pen = canvas.getContext("2d", { willReadFrequently: true });
  const shot = pen.getImageData(0, 0, width, height);
  const { data } = shot;
  const grey = new Float32Array(width * height);
  for (let at = 0; at < grey.length; at += 1) grey[at] = data[at * 4] * 0.3 + data[at * 4 + 1] * 0.59 + data[at * 4 + 2] * 0.11;
  const grain = grainOf(canvas);
  const soft = grain > 0.02 ? around(grey, width, height, grain > 0.15 ? 2 : 1) : grey;
  const shade = around(soft, width, height, Math.max(12, Math.round(width / 40)));
  const counts = new Uint32Array(256);
  for (let at = 0; at < soft.length; at += 1) {
    const shown = Math.min(255, Math.max(0, Math.round((soft[at] / Math.max(4, shade[at])) * 200)));
    grey[at] = shown;
    counts[shown] += 1;
  }
  const level = (share) => {
    let total = 0;
    for (let at = 0; at < 256; at += 1) {
      total += counts[at];
      if (total >= soft.length * share) return at;
    }
    return 255;
  };
  // Most of a page is paper. The spread on its light side is grain, and the same spread on the dark side is not ink.
  const paper = level(0.5);
  const white = Math.min(paper - 16, paper - 2.5 * (level(0.84) - paper));
  const ink = Math.min(level(0.01), white - 20);
  const span = Math.max(20, white - ink);
  for (let at = 0; at < grey.length; at += 1) {
    const shown = Math.min(255, Math.max(0, ((grey[at] - ink) / span) * 255));
    data[at * 4] = shown;
    data[at * 4 + 1] = shown;
    data[at * 4 + 2] = shown;
    data[at * 4 + 3] = 255;
  }
  pen.putImageData(shot, 0, 0);
  return canvas;
}

/** How far the lines of writing lean, and whether they run up the page. Found from where the ink lies. */
function lean(canvas) {
  const scale = Math.min(1, 700 / Math.max(canvas.width, canvas.height));
  const small = newCanvas(canvas.width * scale, canvas.height * scale);
  const pen = small.getContext("2d", { willReadFrequently: true });
  pen.drawImage(canvas, 0, 0, small.width, small.height);
  const { data } = pen.getImageData(0, 0, small.width, small.height);
  const xs = [];
  const ys = [];
  for (let y = 0; y < small.height; y += 1) {
    for (let x = 0; x < small.width; x += 1) {
      if (data[(y * small.width + x) * 4] < 140) {
        xs.push(x - small.width / 2);
        ys.push(y - small.height / 2);
      }
    }
  }
  drop(small);
  const step = Math.max(1, Math.floor(xs.length / 25_000));
  const sharp = (across, down, degrees) => {
    const angle = (degrees * Math.PI) / 180;
    const cos = Math.cos(angle);
    const sin = Math.sin(angle);
    const rows = new Float64Array(1100);
    for (let at = 0; at < across.length; at += step) rows[Math.round(down[at] * cos - across[at] * sin) + 550] += 1;
    let score = 0;
    for (let row = 1; row < rows.length; row += 1) score += (rows[row] - rows[row - 1]) ** 2;
    return score;
  };
  const best = (across, down) => {
    let top = { degrees: 0, score: sharp(across, down, 0) };
    const look = (from, to, by) => {
      for (let degrees = from; degrees <= to + 1e-9; degrees += by) {
        const score = sharp(across, down, degrees);
        if (score > top.score) top = { degrees, score };
      }
    };
    look(-15, 15, 1);
    look(top.degrees - 0.75, top.degrees + 0.75, 0.25);
    return top;
  };
  const flat = best(xs, ys);
  const upright = best(ys.map((value) => -value), xs);
  return upright.score > flat.score * 1.15 ? { degrees: upright.degrees, side: true } : { degrees: flat.degrees, side: false };
}

/** A copy turned by any number of degrees, with white corners. */
function turned(canvas, degrees) {
  const angle = (degrees * Math.PI) / 180;
  const cos = Math.abs(Math.cos(angle));
  const sin = Math.abs(Math.sin(angle));
  const copy = newCanvas(canvas.width * cos + canvas.height * sin, canvas.width * sin + canvas.height * cos);
  const pen = copy.getContext("2d");
  pen.fillStyle = "#ffffff";
  pen.fillRect(0, 0, copy.width, copy.height);
  pen.translate(copy.width / 2, copy.height / 2);
  pen.rotate(angle);
  pen.imageSmoothingQuality = "high";
  pen.drawImage(canvas, -canvas.width / 2, -canvas.height / 2);
  return copy;
}

/** Keeps the words the reader was fairly sure of. Specks and stains read as letters are left out. */
function seenWords(data) {
  let sum = 0;
  let size = 0;
  const lines = [];
  for (const block of data.blocks || []) {
    for (const line of block.paragraphs.flatMap((part) => part.lines)) {
      const kept = line.words.filter((word) => word.confidence >= WORD_SURE);
      for (const word of line.words) {
        sum += word.confidence * word.text.length;
        size += word.text.length;
      }
      if (kept.some((word) => /[\p{L}\p{N}]/u.test(word.text))) lines.push(kept.map((word) => word.text).join(" "));
    }
  }
  return { text: tidy(lines.join("\n")), sure: size ? Math.round(sum / size) : 0 };
}

/** One reader for pictures of text. It starts at the first page that needs it and is closed after the paper. */
function wordReader() {
  let started = null;
  let onPart = null;
  const start = () => {
    if (!started) {
      started = import("../vendor/tesseract/tesseract.esm.min.js").then(({ default: lib }) => lib.createWorker("eng", 1, {
        workerPath: `${READER_HOME}worker.min.js`,
        corePath: `${READER_HOME}tesseract-core-simd-lstm.wasm.js`,
        langPath: READER_HOME.replace(/\/$/, ""),
        workerBlobURL: false,
        cacheMethod: "none",
        logger: (note) => {
          if (onPart && note.status === "recognizing text") onPart(note.progress);
        },
      }));
    }
    return started;
  };
  const stop = async () => {
    if (!started) return;
    const worker = await started.catch(() => null);
    started = null;
    if (worker) await worker.terminate();
  };
  const once = async (canvas, room) => {
    const worker = await start();
    let clock = null;
    const late = new Promise((resolve) => {
      clock = setTimeout(() => resolve(null), room);
    });
    const job = worker.recognize(canvas, {}, { blocks: true }).catch(() => null);
    const done = await Promise.race([job, late]);
    clearTimeout(clock);
    if (!done) {
      // It can't be asked to give up, so it is closed. The next page starts a new one.
      await stop();
      return { text: "", sure: 0 };
    }
    return seenWords(done.data);
  };
  return {
    /** The picture as a page of writing. A page scanned sideways or upside down is tried the other way round. */
    async read(canvas, part) {
      onPart = part || null;
      const ends = performance.now() + PAGE_MS;
      const plain = sized(canvas);
      const clean = grainOf(plain) < 0.02;
      const even = evened(sized(canvas));
      const { degrees, side } = lean(even);
      const score = (row) => row.sure * Math.min(1, readableWords(row.text) / 10);
      let best = { text: "", sure: 0 };
      // A clean page is read as it is first. One with shade or grain is evened out. Both are tried when the first is not sure.
      for (const quarter of side ? [270, 90, 0, 180] : [0, 180, 90, 270]) {
        if (best.sure >= SURE && readableWords(best.text) >= 10) break;
        for (const page of clean ? [plain, even] : [even]) {
          const room = Math.min(TRY_MS, ends - performance.now());
          if (room < 1000 || best.sure >= VERY_SURE) break;
          const copy = turned(page, quarter - degrees);
          const next = await once(copy, room);
          drop(copy);
          if (score(next) > score(best)) best = next;
        }
      }
      drop(plain);
      drop(even);
      return best;
    },
    close: stop,
  };
}

async function readPicturePage(canvas, reader, part) {
  if (blankCanvas(canvas)) return { text: "", how: "blank", sure: 100, hard: false };
  const found = await reader.read(canvas, part);
  return { text: found.text, how: "read", sure: found.sure, hard: found.sure < 80 || readableWords(found.text) < 3 };
}

/** Word keeps its text in small XML files. Only the words are taken. */
export function wordXmlText(xml, parser = new DOMParser()) {
  if (/<!DOCTYPE/i.test(xml.slice(0, 2000))) throw new Error(BROKEN_FILE);
  const doc = parser.parseFromString(xml, "application/xml");
  if (doc.getElementsByTagName("parsererror").length) throw new Error(BROKEN_FILE);
  const lines = [];
  let line = "";
  const walk = (node) => {
    for (const child of node.childNodes) {
      const tag = child.localName;
      if (!tag || tag === "del" || tag === "instrText" || tag === "Fallback") continue;
      if (tag === "t") line += child.textContent;
      else if (tag === "tab") line += " ";
      else if (tag === "br" || tag === "cr") line += "\n";
      else walk(child);
      if (tag === "p") {
        lines.push(line);
        line = "";
      }
    }
  };
  walk(doc);
  if (line) lines.push(line);
  return tidy(lines.join("\n"));
}

async function docxText(bytes) {
  const wanted = /^word\/(document|header\d*|footer\d*|footnotes|endnotes)\.xml$/;
  const files = await unzip(bytes, (name) => wanted.test(name));
  const order = [...files.keys()].sort((a, b) => Number(b === "word/document.xml") - Number(a === "word/document.xml") || a.localeCompare(b));
  return order.map((name) => wordXmlText(new TextDecoder().decode(files.get(name)))).filter(Boolean).join("\n");
}

let sheetReady = null;

function sheetLib() {
  if (globalThis.XLSX) return Promise.resolve(globalThis.XLSX);
  if (!sheetReady) {
    sheetReady = new Promise((resolve, reject) => {
      const tag = document.createElement("script");
      tag.src = new URL("../vendor/xlsx.full.min.js", import.meta.url).href;
      tag.onload = () => resolve(globalThis.XLSX);
      tag.onerror = () => {
        sheetReady = null;
        tag.remove();
        reject(new Error("The spreadsheet reader did not load."));
      };
      document.head.append(tag);
    });
  }
  return sheetReady;
}

function gridText(grid) {
  return tidy(grid.map((row) => row.map((cell) => String(cell ?? "").replace(/\s+/g, " ").trim()).filter(Boolean).join(" | ")).join("\n"));
}

async function sheetPages(bytes, name, type) {
  if (type === "csv") return [{ title: "", text: gridText(parseCsv(plainText(bytes)).grid) }];
  await unzip(bytes);
  const sheets = await parseWorkbook("paper.xlsx", bytes, await sheetLib());
  return sheets.map((sheet) => ({ title: sheet.name, text: gridText(sheet.grid) }));
}

function textPage(text, title = "") {
  const clean = tidy(text);
  return { title, text: clean, how: "text", sure: 100, hard: !readableWords(clean) };
}

function stopIfAsked(signal) {
  if (signal && signal.aborted) throw new DOMException("Stopped", "AbortError");
}

/**
 * Every page of a paper as { text, how, sure, hard }.
 * "done" holds pages kept from last time, so a closed page carries on where it stopped.
 * onPage gets each new page to save. onProgress gets { page, pages, part }.
 */
export async function readPaper(bytes, name, choices = {}) {
  if (bytes.length > PAPER_MAX) throw new Error(PAPER_TOO_BIG);
  return whileOpening(await openingKey(bytes, "read:"), () => readPages(bytes, name, choices));
}

async function readPages(bytes, name, { done = [], onPage, onProgress, signal, pictures = true } = {}) {
  const type = await paperType(bytes, name);
  if (!type) throw new Error(BAD_TYPE);
  const pages = [];
  let total = 1;
  const keep = async (page) => {
    pages.push(page);
    if (onPage) await onPage(page, pages.length, total);
  };
  const tell = (page, part = 0) => {
    if (onProgress) onProgress({ page, pages: total, part });
  };
  const reader = wordReader();
  let pdf = null;
  try {
    if (type === "pdf") {
      pdf = await openPdf(bytes);
      const all = pdf.doc.numPages;
      total = Math.min(all, PAGE_MAX);
      for (let number = 1; number <= total; number += 1) {
        stopIfAsked(signal);
        if (done[number - 1] && !done[number - 1].waiting) {
          pages.push(done[number - 1]);
          continue;
        }
        tell(number);
        await keep(await readPdfPage(pdf, number, reader, pictures, (part) => tell(number, part)));
      }
      return { type, pages, count: all, left: all - total, hard: pages.some((page) => page.hard) };
    }
    if (type === "jpg" || type === "png") {
      if (done[0] && !done[0].waiting) pages.push(done[0]);
      else if (!pictures) await keep({ text: "", how: "", sure: 0, hard: false, waiting: true });
      else {
        tell(1);
        const canvas = await pictureCanvas(bytes, type);
        try {
          await keep(await readPicturePage(canvas, reader, (part) => tell(1, part)));
        } finally {
          drop(canvas);
        }
      }
    } else if (type === "docx") {
      await keep(textPage(await docxText(bytes)));
    } else if (type === "xlsx" || type === "csv") {
      const sheets = await sheetPages(bytes, name, type);
      total = sheets.length;
      for (const sheet of sheets) await keep(textPage(sheet.text, sheet.title));
    } else await keep(textPage(plainText(bytes)));
    return { type, pages, count: pages.length, left: 0, hard: pages.some((page) => page.hard) };
  } finally {
    await reader.close();
    if (pdf) await pdf.task.destroy().catch(() => {});
  }
}

async function readPdfPage(pdf, number, reader, pictures, part) {
  let page;
  try {
    page = await pdf.doc.getPage(number);
    const text = await pdfPageWords(page);
    const words = readableWords(text);
    const scanned = words < 60 && (words < 3 || (await pictureShare(pdf.lib, page)) > 0.5);
    if (!scanned) return { text, how: "text", sure: 100, hard: false };
    if (!pictures) return { text: words ? text : "", how: "", sure: 0, hard: false, waiting: true };
    const size = page.getViewport({ scale: 1 });
    const scale = Math.min(300 / 72, Math.sqrt(READ_PIXELS / Math.max(1, size.width * size.height)));
    const canvas = await pdfPageCanvas(pdf.lib, page, scale);
    const found = await readPicturePage(canvas, reader, part);
    drop(canvas);
    if (words) found.text = [text, found.text].filter(Boolean).join("\n");
    return found;
  } catch (error) {
    // One bad page must not lose the others. It is marked, never called read.
    return { text: "", how: "failed", sure: 0, hard: true };
  } finally {
    if (page) page.cleanup();
  }
}

/** A paper opened to look at. Pages are drawn, or shown as plain text. Close it to free the memory. */
export async function openPaper(bytes, name) {
  if (bytes.length > PAPER_MAX) throw new Error(PAPER_TOO_BIG);
  // The next press by the person may try once more, so a refusal here starts the count over.
  const step = async (use, work) => {
    const key = await openingKey(bytes, use);
    try {
      return await whileOpening(key, work);
    } catch (error) {
      if (error.message === STOPPED_PAGE) setOpening(key, 0);
      throw error;
    }
  };
  const paper = await step("look:", () => openPages(bytes, name));
  return paper.draw ? { ...paper, draw: (number, width) => step("draw:", () => paper.draw(number, width)) } : paper;
}

async function openPages(bytes, name) {
  const type = await paperType(bytes, name);
  if (!type) throw new Error(BAD_TYPE);
  if (type === "pdf") {
    const pdf = await openPdf(bytes);
    return {
      type,
      pages: pdf.doc.numPages,
      async draw(number, width) {
        const page = await pdf.doc.getPage(Math.min(Math.max(1, number), pdf.doc.numPages));
        const size = page.getViewport({ scale: 1 });
        const scale = Math.min(width / size.width, Math.sqrt(16e6 / Math.max(1, size.width * size.height)));
        const canvas = await pdfPageCanvas(pdf.lib, page, scale);
        page.cleanup();
        return canvas;
      },
      close: () => pdf.task.destroy(),
    };
  }
  if (type === "jpg" || type === "png") {
    const whole = await pictureCanvas(bytes, type);
    return {
      type,
      pages: 1,
      async draw(_number, width) {
        const wide = Math.min(width, whole.width);
        const copy = newCanvas(wide, (whole.height * wide) / whole.width);
        const pen = copy.getContext("2d");
        pen.imageSmoothingQuality = "high";
        pen.drawImage(whole, 0, 0, copy.width, copy.height);
        return copy;
      },
      close: async () => drop(whole),
    };
  }
  const { pages } = await readPages(bytes, name);
  return {
    type,
    pages: pages.length,
    text: (number) => pages[Math.min(Math.max(1, number), pages.length) - 1],
    close: async () => {},
  };
}
