import assert from "node:assert/strict";
import { chainJobId, jobLinkHtml } from "../static/js/job-link.js";

assert.equal(chainJobId("219607"), "219607");
assert.equal(chainJobId("chatcmpl-218889"), "218889");
assert.equal(chainJobId("chatcmpl-abc"), "");
assert.equal(chainJobId("job-206014"), "");
assert.equal(chainJobId("practice"), "");
assert.equal(chainJobId(""), "");

const linked = jobLinkHtml("chatcmpl-219607");
assert.match(linked, /href="https:\/\/lightscan\.app\/ai\/jobs\/219607"/);
assert.match(linked, />Job 219607</);
assert.equal(linked.includes("chatcmpl"), false);

const pending = jobLinkHtml("chatcmpl-not-a-job");
assert.equal(pending.includes("href"), false);
assert.match(pending, /Job pending/);

console.log("PASS job link");
