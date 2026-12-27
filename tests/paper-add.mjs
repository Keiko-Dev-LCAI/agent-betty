import assert from "node:assert/strict";
import { contentPieces, jpegPagesToPdf, packFiles } from "../static/js/paperadd.js";

const jpeg = new Uint8Array([0xff, 0xd8, 0xff, 0xc0, 0x00, 0x0b, 0x08, 0x00, 0x02, 0x00, 0x03, 0x01, 0x00, 0x11, 0x00, 0xff, 0xd9]);
const pdf = jpegPagesToPdf([
  { bytes: jpeg, width: 3, height: 2 },
  { bytes: jpeg, width: 3, height: 2 },
]);
assert.equal(String.fromCharCode(...pdf.subarray(0, 8)), "%PDF-1.4");
const text = new TextDecoder().decode(pdf);
assert.match(text, /\/Count 2/);
assert.equal(contentPieces(new Uint8Array(40000)).length, 2);

function asFile(name, bytes) {
  const blob = new Blob([bytes]);
  blob.name = name;
  return blob;
}

const one = await packFiles([asFile("note.txt", new TextEncoder().encode("hello\n"))]);
assert.equal(one.type, "txt");
assert.equal(one.bytes.length, 6);

const photos = await packFiles([asFile("a.jpg", jpeg), asFile("b.jpg", jpeg)]);
assert.equal(photos.type, "pdf");
assert.equal(String.fromCharCode(...photos.bytes.subarray(0, 5)), "%PDF-");

let blocked = "";
try {
  await packFiles([
    asFile("a.txt", new TextEncoder().encode("one")),
    asFile("b.txt", new TextEncoder().encode("two")),
  ]);
} catch (error) {
  blocked = error.message;
}
assert.equal(blocked, "Several files at once can only be photos.");
console.log("NODE_OK");
