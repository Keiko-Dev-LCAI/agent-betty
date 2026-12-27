import assert from "node:assert/strict";
import { ACCESS_NOTE, FIRST_DRAWERS, HANDBOOK, filesToMove, nextMissing, ownerWrap, pieceCount, usageSentence } from "../static/js/papercabinet.js";

assert.equal(usageSentence(0, 1000), "Used 0 bytes of 1000 bytes");
assert.equal(usageSentence(800, 1000), "Used 800 bytes of 1000 bytes. Papers are nearly full.");
assert.equal(usageSentence(0, 0), "Used 0 bytes of 0 bytes. Papers are nearly full.");
assert.equal(pieceCount(32768), 1);
assert.equal(pieceCount(32769), 2);
assert.equal(nextMissing([0, 1, 3], 5), 2);
assert.equal(nextMissing([0, 1, 2], 3), -1);
assert.deepEqual(ownerWrap("abc"), { holder: "owner", iv: "cGFja2VkLWl2MTI=", wrapped: "abc" });
const moves = filesToMove({
  files: [
    { id: "file0001aa", name: "form", data: "abc" },
    { id: "file0002aa", name: "done", data: "abc", adopted: true },
    { id: "file0003aa", name: "empty" },
  ],
  vendors: [{ id: "vendor001", w9_file_id: "file0001aa" }],
});
assert.equal(moves.length, 1);
assert.equal(moves[0].id, "file0001aa");
assert.equal(moves[0].w9, true);
assert.equal(FIRST_DRAWERS.some((row) => row[0] === "taxes" && row[1] === "Taxes"), true);
assert.equal(HANDBOOK, "handbook");
assert.equal(ACCESS_NOTE, "They may still have papers they already saved or printed.");
console.log("NODE_OK");
