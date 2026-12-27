"""A refreshed page finds the run the server still has open."""

import json
from pathlib import Path

import payrun
from tests.bzutil import call_js, js_dir

ROOT = Path(__file__).resolve().parents[1]


def test_a_run_keeps_the_job_it_was_given():
    row = {
        "id": "run1",
        "bill_id": "b-nd5",
        "status": "confirm",
        "step_count": 2,
        "ai_jobs": 1,
        "started_at": "2026-12-26T14:00:00Z",
        "ended_at": "",
        "last_message": "Check the page, then enter your payment PIN.",
        "submitted": 0,
        "approvals_asked": 1,
        "pins_checked": 0,
    }
    shown = payrun._view(row, {
        "intent": "pay",
        "steps": ["Waking Betty up…"],
        "review": {"page_payee": "Northpier Dairy Co-op", "page_amount_cents": 1200},
    })
    assert shown["intent"] == "pay"
    assert shown["status"] == "confirm"
    assert shown["review"]["page_payee"] == "Northpier Dairy Co-op"
    assert "test-key" not in json.dumps(shown)


def test_a_refresh_shows_the_confirm_and_hides_pay_now(tmp_path):
    folder = js_dir(tmp_path)
    state = {
        "screen": "app",
        "page": "bill",
        "pageId": "b-nd5",
        "today": "2026-12-26",
        "activity": [],
        "config": {
            "mode": "demo",
            "ai_mode": "mock",
            "pay_ready": True,
            "features": [],
            "sample_biller_url": "https://biller.example",
        },
        "me": {
            "effective_role": "owner",
            "role": "owner",
            "status": "active",
            "spending_limit_cents": 100000,
            "pay_lead_days": 2,
        },
        "docs": {
            "bills": [{
                "id": "b-nd5",
                "vendor_id": "v-nd",
                "invoice_number": "ND-1042",
                "amount_cents": 1200,
                "status": "Approved, waiting for Betty",
                "payable": True,
                "due_date": "2026-12-30",
                "invoice_date": "2026-12-01",
                "date_received": "2026-12-02",
                "category": "Dairy",
            }],
            "vendors": [{
                "id": "v-nd",
                "legal_name": "Northpier Dairy Co-op",
                "pay_site": "https://biller.example/pay",
                "website": "",
                "category": "Dairy",
            }],
            "logins": [],
            "drafts": [],
            "profile": {"legal_name": "Sample Bakery"},
            "policies": [],
            "contacts": [],
        },
        "runs": [{
            "id": "run-pin",
            "bill_id": "b-nd5",
            "status": "confirm",
            "submitted": 0,
            "intent": "pay",
            "last_message": "Check the page, then enter your payment PIN.",
        }],
        "billRunsFor": "b-nd5",
        "payRun": {
            "id": "run-pin",
            "bill_id": "b-nd5",
            "status": "confirm",
            "submitted": 0,
            "intent": "pay",
            "last_message": "Check the page, then enter your payment PIN.",
            "review": {
                "page_payee": "Northpier Dairy Co-op",
                "page_amount_cents": 1200,
                "page_invoice": "ND-1042",
                "host": "biller.example",
            },
            "steps": [],
        },
        "holdPay": "",
        "blocked": [],
        "team": [],
    }
    waiting = {
        **state,
        "payRun": None,
        "runs": [{
            "id": "run-live",
            "bill_id": "b-nd5",
            "status": "running",
            "submitted": 0,
            "intent": "pay",
        }],
    }
    done = call_js(
        folder,
        """
import { renderScreen } from "./view.js";
const state = JSON.parse(process.env.OPEN_STATE);
const waiting = JSON.parse(process.env.OPEN_WAITING);
const html = renderScreen(state);
const quiet = renderScreen(waiting);
process.stdout.write(JSON.stringify({ html, quiet }));
""",
        {"OPEN_STATE": json.dumps(state), "OPEN_WAITING": json.dumps(waiting)},
    )
    assert done.returncode == 0, done.stderr or done.stdout
    body = json.loads(done.stdout)
    assert 'data-action="pay-confirm"' in body["html"]
    assert "Payment PIN" in body["html"]
    assert 'data-action="pay-now"' not in body["html"]
    assert "Checking this bill" not in body["html"]
    assert 'data-action="pay-now"' not in body["quiet"]
    assert "Checking this bill" in body["quiet"]


def test_only_the_starter_without_a_place_returns_to_the_bill(tmp_path):
    row = {
        "id": "run1",
        "bill_id": "b-nd5",
        "wallet": "starter",
        "status": "confirm",
        "step_count": 2,
        "ai_jobs": 1,
        "started_at": "2026-12-26T14:00:00Z",
        "ended_at": "",
        "last_message": "Check the page, then enter your payment PIN.",
        "submitted": 0,
        "approvals_asked": 1,
        "pins_checked": 0,
    }
    shown = payrun._view(row, {"intent": "pay", "steps": [], "review": {}})
    assert shown["wallet"] == "starter"
    bare = payrun._view({key: value for key, value in row.items() if key != "wallet"}, {"intent": "pay"})
    assert bare["wallet"] == ""
    folder = js_dir(tmp_path)
    done = call_js(
        folder,
        """
import { returnBill } from "./payhold.js";
const run = { id: "run-pin", bill_id: "b-nd5", status: "confirm", intent: "pay", wallet: "starter" };
const out = {
  starter: returnBill(run, "starter", "", ""),
  letters: returnBill(run, "Starter", "", ""),
  reader: returnBill(run, "reader", "", ""),
  vendors: returnBill(run, "starter", "#/vendors", ""),
  saved: returnBill(run, "starter", "", "#/bills"),
  dashboard: returnBill(run, "starter", "#/dashboard", ""),
  briefing: returnBill(run, "starter", "#/briefing", ""),
  settings: returnBill(run, "starter", "#/settings/betty", ""),
  autopay: returnBill({ ...run, intent: "autopay_on", bill_id: "vendor-a" }, "starter", "", ""),
  missing: returnBill({ ...run, wallet: "" }, "starter", "", ""),
  submitted: returnBill({ ...run, status: "submitted" }, "starter", "", ""),
};
process.stdout.write(JSON.stringify(out));
""",
    )
    assert done.returncode == 0, done.stderr or done.stdout
    got = json.loads(done.stdout)
    assert got["starter"] == "#/bill/b-nd5"
    assert got["letters"] == "#/bill/b-nd5"
    assert got["dashboard"] == "#/bill/b-nd5"
    assert got["briefing"] == "#/bill/b-nd5"
    assert got["reader"] == ""
    assert got["vendors"] == ""
    assert got["saved"] == ""
    assert got["settings"] == ""
    assert got["autopay"] == ""
    assert got["missing"] == ""
    assert got["submitted"] == ""
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    desk = app.split("async function openDesk()", 1)[1].split("function teamShareSig", 1)[0]
    adopt = app.split("async function adoptOpenNow", 1)[1].split("function syncPayPoll", 1)[0]
    assert desk.index("const openedFrom") < desk.index("location.hash =")
    assert "adoptOpenRuns(!opened.redirect, openedFrom, savedPlace)" in desk
    assert "returnBill(plan.pay, S.me && S.me.wallet, hash, savedPlace)" in adopt


def _screen(wallet, page, page_id, runs):
    return {
        "screen": "app",
        "page": page,
        "pageId": page_id,
        "today": "2026-12-26",
        "activity": [],
        "config": {
            "mode": "demo",
            "ai_mode": "mock",
            "pay_ready": True,
            "features": [],
            "sample_biller_url": "https://biller.example",
        },
        "me": {
            "effective_role": "owner",
            "role": "owner",
            "status": "active",
            "wallet": wallet,
            "spending_limit_cents": 100000,
            "pay_lead_days": 2,
        },
        "docs": {
            "bills": [{
                "id": "b-nd5",
                "vendor_id": "v-nd",
                "invoice_number": "ND-1042",
                "amount_cents": 1200,
                "status": "Approved, waiting for Betty",
                "payable": True,
                "due_date": "2026-12-30",
                "invoice_date": "2026-12-01",
                "date_received": "2026-12-02",
                "category": "Dairy",
            }],
            "vendors": [{
                "id": "v-nd",
                "legal_name": "Northpier Dairy Co-op",
                "pay_site": "https://biller.example/pay",
                "website": "",
                "category": "Dairy",
            }],
            "logins": [],
            "drafts": [],
            "profile": {"legal_name": "Sample Bakery"},
            "policies": [],
            "contacts": [],
        },
        "runs": runs,
        "billRunsFor": page_id,
        "payRun": None,
        "holdPay": "",
        "blocked": [],
        "team": [],
    }


def _running_line(html):
    mark = html.find("data-pay-running")
    if mark < 0:
        return ""
    return html[mark:html.find("</div>", mark)]


def test_everyone_else_sees_one_line_that_a_payment_is_running(tmp_path):
    pay = {
        "id": "run-live",
        "bill_id": "b-nd5",
        "status": "running",
        "submitted": 0,
        "intent": "pay",
        "wallet": "starter",
    }
    auto = {
        "id": "run-auto",
        "bill_id": "vendor-a",
        "status": "confirm",
        "submitted": 0,
        "intent": "autopay_on",
        "wallet": "starter",
    }
    folder = js_dir(tmp_path)
    done = call_js(
        folder,
        """
import { renderScreen } from "./view.js";
const screens = JSON.parse(process.env.OPEN_SCREENS);
const html = {};
for (const [name, state] of Object.entries(screens)) html[name] = renderScreen(state);
process.stdout.write(JSON.stringify(html));
""",
        {"OPEN_SCREENS": json.dumps({
            "reader": _screen("reader", "dashboard", "", [pay]),
            "starter": _screen("starter", "bill", "b-nd5", [pay]),
            "reader_bill": _screen("reader", "bill", "b-nd5", [pay]),
            "autopay": _screen("reader", "vendors", "", [auto]),
            "both": _screen("reader", "vendors", "", [pay, auto]),
            "asked": _screen("starter", "vendors", "", [{**pay, "status": "confirm"}]),
            "colleague": _screen("reader", "vendors", "", [{**pay, "status": "confirm"}]),
        })},
    )
    assert done.returncode == 0, done.stderr or done.stdout
    body = json.loads(done.stdout)
    reader = _running_line(body["reader"])
    assert reader.count("A payment is running") == 1
    assert 'href="#/bill/b-nd5"' in reader
    assert "data-pay-running" not in body["starter"]
    assert "A payment is running" not in body["starter"]
    assert "data-pay-running" not in body["reader_bill"]
    autopay = _running_line(body["autopay"])
    assert autopay.count("A payment is running") == 1
    assert 'href="#/dashboard"' in autopay
    assert "#/bill/" not in autopay
    asked = _running_line(body["asked"])
    assert asked.count("A payment waits for you") == 1
    assert 'href="#/bill/b-nd5"' in asked
    colleague = _running_line(body["colleague"])
    assert colleague.count("A payment is running") == 1
    assert "waits for you" not in colleague
    both = _running_line(body["both"])
    assert body["both"].count("data-pay-running") == 1
    assert both.count("A payment is running") == 1
    assert 'href="#/bill/b-nd5"' in both
