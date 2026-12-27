"""A reload keeps a payment request that was stored as an activity note."""

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_request_survives_a_reload_and_approval_still_wins():
    src = (ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")
    start = src.index("export function applyActivityStatus")
    end = src.index("function reconcileApprovedBill")
    script = src[start:end] + """
const request = [{ action: "bill_request", target: "b1", rev: "3" }];
const unpaid = { id: "b1", rev: 3, status: "Unpaid" };
applyActivityStatus(unpaid, request);
if (unpaid.status !== "Waiting approval") process.exit(1);
const edited = { id: "b1", rev: 4, status: "Unpaid" };
applyActivityStatus(edited, request);
if (edited.status !== "Unpaid") process.exit(2);
const both = { id: "b1", rev: 3, status: "Unpaid" };
applyActivityStatus(both, request.concat([{ action: "bill_approve", target: "b1", rev: "3", wallet: "desk" }]));
if (both.status !== "Approved, waiting for Betty") process.exit(3);
const paid = { id: "b1", rev: 3, status: "Paid" };
applyActivityStatus(paid, request.concat([{ action: "bill_approve", target: "b1", rev: "3", wallet: "desk" }]));
if (paid.status !== "Paid") process.exit(4);
const auto = { id: "b1", rev: 3, status: "Unpaid" };
applyActivityStatus(auto, [{ action: "bill_approve", target: "b1", rev: "3", wallet: "approved by rule 1" }]);
if (auto.status !== "Approved, waiting for Betty" || auto.approved_by !== "Auto" || auto.auto !== true) process.exit(5);
const review = { id: "b1", rev: 3, status: "Needs review" };
applyActivityStatus(review, request);
if (review.status !== "Needs review") process.exit(6);
"""
    ran = subprocess.run(["node", "--input-type=module", "-e", script], check=False, capture_output=True, text=True)  # noqa: S603, S607  argument list is written here; the shell is not used; the program name is a fixed tool, not a request value
    assert ran.returncode == 0, ran.stderr
