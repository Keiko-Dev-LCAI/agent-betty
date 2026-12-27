const PREFIX = "AGENTBETTY1";
export const CHAIN_ID = 9200;
export const TX_URL = "https://lightscan.app/tx/";

function jobsOf(fields) {
  const jobs = fields.jobs;
  if (jobs === undefined || jobs === null || jobs === "" || jobs === "practice") return ["practice"];
  return (Array.isArray(jobs) ? jobs : [jobs]).map((item) => String(item));
}

export function canonicalReceipt(fields, saltHex) {
  if (!/^[0-9a-f]{64}$/.test(saltHex || "")) throw new Error("A receipt hash needs a 32-byte salt.");
  const body = {
    amount_cents: Number(fields.amount_cents),
    bill_id: String(fields.bill_id),
    conf: String(fields.conf),
    date: String(fields.date),
    host: String(fields.host),
    jobs: jobsOf(fields),
    note: String(fields.note || ""),
    screenshot_sha256: String(fields.screenshot_sha256 || ""),
    salt: saltHex,
  };
  const ordered = {};
  Object.keys(body).sort().forEach((key) => { ordered[key] = body[key]; });
  return JSON.stringify(ordered);
}

export async function sha256Hex(bytes) {
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  return [...new Uint8Array(digest)].map((byte) => byte.toString(16).padStart(2, "0")).join("");
}

export async function receiptHashHex(fields, saltHex) {
  const encoded = new TextEncoder().encode(canonicalReceipt(fields, saltHex));
  return sha256Hex(encoded);
}

export function txDataHex(hashHex, jobId) {
  if (!/^[0-9a-f]{64}$/.test(hashHex || "")) throw new Error("The anchor hash must be 32 bytes.");
  const job = jobId || "practice";
  if (!job || job.length > 64) throw new Error("The job id does not fit in the anchor.");
  const prefix = [...new TextEncoder().encode(PREFIX)].map((byte) => byte.toString(16).padStart(2, "0")).join("");
  const jobHex = [...new TextEncoder().encode(job)].map((byte) => byte.toString(16).padStart(2, "0")).join("");
  return "0x" + prefix + hashHex + jobHex;
}

export function parseTxData(hex) {
  const raw = String(hex || "").replace(/^0x/i, "").toLowerCase();
  const prefix = [...new TextEncoder().encode(PREFIX)].map((byte) => byte.toString(16).padStart(2, "0")).join("");
  if (!/^[0-9a-f]*$/.test(raw) || raw.length % 2 !== 0 || !raw.startsWith(prefix) || raw.length < prefix.length + 64) {
    throw new Error("That transaction is not an Agent Betty anchor.");
  }
  const hash = raw.slice(prefix.length, prefix.length + 64);
  const rest = raw.slice(prefix.length + 64);
  if (!rest) return { hash, job: "" };
  const pairs = rest.match(/../g);
  if (!pairs || pairs.join("") !== rest) throw new Error("That transaction is not an Agent Betty anchor.");
  const job = new TextDecoder().decode(Uint8Array.from(pairs.map((pair) => parseInt(pair, 16))));
  return { hash, job };
}

export function anchorGate(tx, wallet) {
  if (!tx || tx.pending || !tx.blockTime) return { ok: false, text: "pending" };
  const from = String(tx.from || "").toLowerCase();
  const owner = String(wallet || "").toLowerCase();
  if (!from || !owner || from !== owner) return { ok: false, text: "It was changed." };
  const status = String(tx.status || "").toLowerCase();
  if (status && status !== "0x1" && status !== "1") return { ok: false, text: "The transaction did not succeed." };
  try {
    return { ok: true, parsed: parseTxData(tx.input) };
  } catch (error) {
    return { ok: false, text: (error && error.message) || "That transaction is not an Agent Betty anchor." };
  }
}

function hexToBytes(hex) {
  return Uint8Array.from(hex.match(/../g).map((pair) => parseInt(pair, 16)));
}

async function leafHex(dataHex) {
  const bytes = new Uint8Array(1 + dataHex.length / 2);
  bytes[0] = 0;
  bytes.set(hexToBytes(dataHex), 1);
  return sha256Hex(bytes);
}

async function nodeHex(left, right) {
  const a = hexToBytes(left);
  const b = hexToBytes(right);
  const bytes = new Uint8Array(1 + a.length + b.length);
  bytes[0] = 1;
  bytes.set(a, 1);
  bytes.set(b, 1 + a.length);
  return sha256Hex(bytes);
}

export async function merkleRootHex(leaves) {
  if (!leaves.length) throw new Error("A batch needs at least one receipt.");
  let level = [];
  for (const leaf of leaves) level.push(await leafHex(leaf));
  while (level.length > 1) {
    if (level.length % 2 === 1) level.push(level[level.length - 1]);
    const next = [];
    for (let i = 0; i < level.length; i += 2) next.push(await nodeHex(level[i], level[i + 1]));
    level = next;
  }
  return level[0];
}

export async function merkleProof(leaves, index) {
  if (index < 0 || index >= leaves.length) throw new Error("That receipt is not in the batch.");
  let level = [];
  for (const leaf of leaves) level.push(await leafHex(leaf));
  const proof = [];
  let cursor = index;
  while (level.length > 1) {
    if (level.length % 2 === 1) level.push(level[level.length - 1]);
    proof.push({ side: cursor % 2 === 1 ? "left" : "right", hash: level[cursor ^ 1] });
    cursor = Math.floor(cursor / 2);
    const next = [];
    for (let i = 0; i < level.length; i += 2) next.push(await nodeHex(level[i], level[i + 1]));
    level = next;
  }
  return proof;
}

export async function proofMatches(leafHexValue, proof, root) {
  let acc = await leafHex(leafHexValue);
  for (const step of proof) {
    acc = step.side === "left" ? await nodeHex(step.hash, acc) : await nodeHex(acc, step.hash);
  }
  return acc === root;
}

export function txUrl(hash) {
  return TX_URL + hash;
}

async function rpc(method, params) {
  const response = await fetch("https://rpc.mainnet.lightchain.ai", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ jsonrpc: "2.0", id: 1, method, params }),
  });
  const data = await response.json();
  if (!data.result) throw new Error("That transaction was not found.");
  return data.result;
}

export async function readAnchorTx(txHash) {
  const tx = await rpc("eth_getTransactionByHash", [txHash]);
  let blockTime = "";
  let status = "";
  if (tx.blockNumber) {
    const block = await rpc("eth_getBlockByNumber", [tx.blockNumber, false]);
    const stamp = Number.parseInt(block.timestamp, 16) * 1000;
    blockTime = new Date(stamp).toISOString().slice(0, 10);
    const mined = await rpc("eth_getTransactionReceipt", [txHash]);
    status = mined && mined.status ? String(mined.status) : "";
  }
  return { input: tx.input || "", blockTime, from: tx.from || "", pending: !tx.blockNumber, status };
}

export function randomSaltHex() {
  const bytes = new Uint8Array(32);
  crypto.getRandomValues(bytes);
  return [...bytes].map((byte) => byte.toString(16).padStart(2, "0")).join("");
}
