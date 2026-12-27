import assert from "node:assert/strict";
import { payOutcome } from "../static/js/pay-outcome.js";

const paid = payOutcome({
  status: "paid",
  receipt: { conf_number: "C-100", paid_date: "2026-12-19" },
});
assert.equal(paid.kind, "paid");
assert.equal(paid.conf_number, "C-100");
assert.equal(paid.paid_date, "2026-12-19");

const bare = payOutcome({ status: "paid", receipt: {}, last_message: "Paid." });
assert.equal(bare.kind, "review");
assert.match(bare.reason, /confirmation number/);

const review = payOutcome({ status: "needs_review", last_message: "The amount on the page was different." });
assert.equal(review.kind, "review");
assert.match(review.reason, /amount on the page/);

const waiting = payOutcome({ status: "confirm", last_message: "Check the page." });
assert.equal(waiting.kind, "wait");

const again = payOutcome({
  status: "failed",
  submitted: 0,
  reached: false,
  last_message: "Betty couldn't reach Lightchain. Nothing was paid.",
});
assert.equal(again.kind, "again");
assert.match(again.reason, /Nothing was paid/);

const pressed = payOutcome({
  status: "failed",
  submitted: 1,
  reached: false,
  last_message: "Needs review: A payment may have gone through, check the vendor site",
});
assert.equal(pressed.kind, "wait");

console.log("PASS pay outcome");
