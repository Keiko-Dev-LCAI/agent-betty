import { readFileSync, writeFileSync } from "node:fs";
import { askBlock } from "./ask.js";

const spec = JSON.parse(readFileSync(process.argv[2], "utf8"));
const out = {};
for (const row of spec.questions) {
  out[row.id] = askBlock(row.question, spec.docs, spec.help, spec.today, row.query || {});
}
writeFileSync(process.argv[3], JSON.stringify(out));
