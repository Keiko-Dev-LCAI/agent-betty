"""Pay now stays hidden until the run list for that bill is fresh."""

import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_pay_offer_uses_the_run_list_not_one_bill_id():
    node = shutil.which("node")
    assert node
    script = """
import { heldInterrupt, mergeRunRow, openRun, payOffer, runsToWatch } from "./static/js/payhold.js";
const first = { id: "run-a", bill_id: "bill-a", status: "interrupted", submitted: 1 };
const second = { id: "run-b", bill_id: "bill-b", status: "interrupted", submitted: 1 };
if (payOffer("bill-a", [], null, false) !== "wait") process.exit(2);
if (payOffer("bill-a", [], null, true) !== "pay") process.exit(3);
if (payOffer("bill-a", [first], null, true) !== "check") process.exit(4);
if (payOffer("bill-b", [], second, false) !== "check") process.exit(5);
if (heldInterrupt("bill-b", [], second).id !== "run-b") process.exit(6);
const merged = mergeRunRow([{ id: "run-a", bill_id: "bill-a", status: "running", submitted: 0 }], first);
if (merged.length !== 1 || merged[0].status !== "interrupted" || Number(merged[0].submitted) !== 1) process.exit(7);
if (payOffer("bill-c", merged, null, true) !== "pay") process.exit(8);
const running = { id: "run-live", bill_id: "bill-a", status: "running", submitted: 0, intent: "pay" };
const confirming = { id: "run-pin", bill_id: "bill-a", status: "confirm", submitted: 0, intent: "pay" };
const auto = { id: "run-auto", bill_id: "vendor-a", status: "confirm", submitted: 0, intent: "autopay_on" };
if (payOffer("bill-a", [running], null, true) !== "wait") process.exit(9);
if (payOffer("bill-a", [confirming], null, true) !== "wait") process.exit(10);
if (!openRun("bill-a", [], confirming)) process.exit(11);
if (payOffer("bill-a", [{ id: "run-done", bill_id: "bill-a", status: "failed", submitted: 0 }], null, true) !== "pay") process.exit(12);
const watched = runsToWatch([running, auto, { id: "run-old", bill_id: "bill-z", status: "paid", intent: "pay" }]);
if (!watched.pay || watched.pay.id !== "run-live") process.exit(13);
if (!watched.autopay || watched.autopay.id !== "run-auto") process.exit(14);
console.log("ok");
"""
    ran = subprocess.run([node, "--input-type=module", "--eval", script], cwd=ROOT, capture_output=True, text=True, check=False)  # noqa: S603  argument list is written here; the shell is not used
    assert ran.returncode == 0, ran.stderr
    assert ran.stdout.strip() == "ok"
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    assert "mergeRunRow(S.runs, row)" in app
    assert "openingBill" in app
    assert "S.billRunsFor = wanted" in app
    assert "payOffer(" in view
    assert "heldInterrupt(" in view
    assert "openRun(" in view
    assert "adoptOpenRuns" in app
    assert "runsToWatch" in app
