import { readFileSync } from "node:fs";
import { verifyChain } from "../static/js/logchain.js";

const cases = JSON.parse(readFileSync(0, "utf-8"));
const said = [];
for (const rows of cases) said.push(await verifyChain(rows));
console.log(JSON.stringify(said));
