import { termsDigestRaw } from "../static/js/termsdigest.js";

const raw = Buffer.from(process.argv[2] || "", "hex");
const fields = JSON.parse(process.argv[3] || "{}");
const digest = await termsDigestRaw(raw, fields);
process.stdout.write(digest);
