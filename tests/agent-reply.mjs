import assert from "node:assert/strict";
import { agentReplyCard } from "../static/js/agent-reply.js";

const TX = "0x" + "ab".repeat(32);
const RECEIPT = "rcpt_1234567890abcd";
const SIGNATURE = "SIGSECRETVALUE123456";

function visible(html) {
  return html.split("<details")[0].replace(/<[^>]+>/g, "");
}

function main(html) {
  assert.equal(html.includes("<details open"), false);
  assert.match(html, /<summary>Show full reply<\/summary>/);
  assert.match(html, /agent-reply-json/);
  assert.equal(html.includes("<script"), false);
  return visible(html);
}

const cross = agentReplyCard({
  agent_name: "Desk check",
  skill_name: "compare",
  amount: "0.05",
  tx_hash: TX,
  answer: JSON.stringify({
    verdict: "pass",
    summary: "The lines match.",
    issues: [{ severity: "low", problem: "Date is off by one day", suggestion: "Ask the vendor" }],
    receipt_id: RECEIPT,
    receipt_url: "https://receipts.example/r/" + RECEIPT,
    network: "base",
    transaction: TX,
    signature: SIGNATURE,
    nested: { hash: "deadbeefdeadbeef" },
  }),
});
const crossText = main(cross);
assert.match(crossText, /Desk check/);
assert.match(crossText, /compare/);
assert.match(crossText, /\$0\.05/);
assert.match(crossText, /Pass/);
assert.match(crossText, /The lines match\./);
assert.match(crossText, /low — Date is off by one day — Ask the vendor/);
assert.equal(crossText.includes(TX), false);
assert.equal(crossText.includes(RECEIPT), false);
assert.equal(crossText.includes(SIGNATURE), false);
assert.equal(cross.split("<details")[0].includes("<a "), false);
assert.equal(cross.includes("basescan.org"), false);
assert.match(cross.split("<details")[1], new RegExp(SIGNATURE));

const light = agentReplyCard({
  agent_name: "Desk check",
  answer: JSON.stringify({ verdict: "fail", summary: "No match.", network: "lightchain", transaction: TX }),
});
assert.match(main(light), /Does not pass/);
assert.equal(light.includes("lightscan.app"), false);
assert.equal(light.split("<details")[0].includes("<a "), false);

const speed = agentReplyCard({
  agent_name: "Carrier desk",
  skill_name: "fmcsa-carrier-lookup",
  answer: JSON.stringify({
    tool: "lookup_fmcsa_carrier",
    found: true,
    carrier: { name: "ROAD CO", operatingStatus: "ACTIVE" },
    message: "Do not show this sentence.",
  }),
});
const speedText = main(speed);
assert.match(speedText, /Carrier desk/);
assert.match(speedText, /No verdict/);
assert.match(speedText, /The agent answered, but gave no verdict/);
assert.equal(speedText.includes("lookup_fmcsa_carrier"), false);
assert.equal(speedText.includes("Do not show this sentence"), false);
assert.match(speed.split("<details")[1], /lookup_fmcsa_carrier/);

const plain = agentReplyCard({
  agent_name: "Notes",
  answer: "The dates line up.",
});
const plainText = main(plain);
assert.match(plainText, /The dates line up\./);
assert.match(plainText, /No verdict/);
assert.equal(plainText.includes("The agent answered, but gave no verdict"), false);

const hostile = agentReplyCard({
  agent_name: "<script>alert(1)</script>",
  answer: JSON.stringify({
    verdict: "pass",
    summary: "<script>alert(1)</script><img src=x onerror=alert(1)>",
    issues: [{ severity: "<b>high</b>", problem: "<script>bad()</script>", suggestion: "Keep it" }],
  }),
});
const hostileText = main(hostile);
assert.match(hostileText, /&lt;script&gt;alert\(1\)&lt;\/script&gt;/);
assert.equal(hostile.includes("<script>"), false);
assert.equal(hostile.includes("<img"), false);
assert.equal(hostile.includes("<b>"), false);

const empty = agentReplyCard({ agent_name: "Desk check", answer: "" });
const emptyText = main(empty);
assert.match(emptyText, /The agent answered, but gave no verdict/);
assert.match(emptyText, /No verdict/);
assert.match(emptyText, /Desk check/);

const dumped = "The lines match.\n" + JSON.stringify({ verdict: "pass", summary: "The lines match.", signature: SIGNATURE });
const dumpedText = main(agentReplyCard({ agent_name: "Desk check", answer: dumped }));
assert.match(dumpedText, /The lines match\./);
assert.equal(dumpedText.includes(SIGNATURE), false);

const slip = "QH-6400";
const slipUrl = "https://paper.quill-harbor.example/slips/" + slip;
const linked = agentReplyCard({
  agent_name: "Harbor desk",
  tx_hash: TX,
  link_tx: TX,
  link_receipt: slipUrl,
  basescan: "javascript:alert(1)",
  answer: JSON.stringify({
    verdict: "pass",
    summary: "Slip matches.",
    receipt_id: slip,
    receipt_url: slipUrl,
    network: "base",
    transaction: TX,
  }),
});
assert.match(linked, new RegExp(`href="${slipUrl}"`));
assert.match(linked, new RegExp(`href="https://basescan.org/tx/${TX}"`));
assert.equal(linked.includes("javascript:"), false);

for (const bad of [
  "javascript:alert(1)",
  "http://paper.quill-harbor.example/slips/" + slip,
  "https://ada:bee@paper.quill-harbor.example/slips/" + slip,
  "https://10.9.8.7/slips/" + slip,
  "https://localhost/slips/" + slip,
]) {
  const html = agentReplyCard({
    agent_name: "Harbor desk",
    answer: JSON.stringify({
      verdict: "pass",
      summary: "Slip matches.",
      receipt_id: slip,
      receipt_url: bad,
    }),
  });
  assert.equal(html.split("<details")[0].includes("<a "), false, bad);
  assert.equal(html.includes('href="javascript:'), false, bad);
}

const own = "https://slip.flint-harbor.example/r/slip-5509";
const other = "http://other.flint-harbor.example/r/slip-5509";
const dataUrl = "data:text/html,pay-again-5509";
const shortTx = "0x" + "c7".repeat(31) + "c";
function unchecked(url, tx) {
  return agentReplyCard({
    agent_name: "Flint desk",
    answer: JSON.stringify({
      verdict: "pass",
      summary: "Slip 5509.",
      receipt_url: url,
      transaction: tx,
    }),
  });
}
for (const html of [unchecked(other, shortTx), unchecked(dataUrl, shortTx)]) {
  const face = html.split("<details")[0];
  assert.equal(face.includes("<a "), false);
  assert.equal(face.includes("href="), false);
  assert.match(face, /Payment /);
  assert.match(face, /Receipt /);
}
const checked = agentReplyCard({
  agent_name: "Flint desk",
  link_receipt: own,
  answer: JSON.stringify({
    verdict: "pass",
    summary: "Slip 5509.",
    receipt_url: own,
    transaction: shortTx,
  }),
});
assert.match(checked, new RegExp(`href="${own}"`));
assert.equal(checked.includes("basescan.org"), false);
assert.equal(checked.includes("lightscan.app"), false);
assert.match(checked.split("<details")[0], /Payment /);

console.log("PASS agent reply card");
