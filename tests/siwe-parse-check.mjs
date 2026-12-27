import { createRequire } from "node:module";
import { readFileSync } from "node:fs";

const require = createRequire(process.env.SIWE_PREFIX + "/package.json");
const { ParsedMessage } = require("@spruceid/siwe-parser");
const text = readFileSync(0, "utf8");
try {
  const parsed = new ParsedMessage(text);
  process.stdout.write(JSON.stringify({
    domain: parsed.domain,
    chainId: parsed.chainId,
    statement: parsed.statement || "",
  }));
} catch {
  process.stdout.write(JSON.stringify({ refused: true }));
}
