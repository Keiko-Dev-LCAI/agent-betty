"""Bank CSV matching and the read-only sample fetch."""

import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from guards import blocked
from tests.bzutil import bank_match, bank_ofx, bank_parse, call_js, js_dir, stored_bytes, strip_query
from sample_biller.site import app as biller_app
from sample_biller.site import bank_csv_text
from tests.test_api import _accept, _agree_and_pin, _fresh, _sign_in

ROOT = Path(__file__).resolve().parents[1]
DAY = "2026-12-18"


def _bill(invoice="ND-1042", cents=1200, paid=DAY, status="Paid", vendor="Northpier Dairy Co-op"):
    return {
        "id": "b-nd5",
        "invoice_number": invoice,
        "vendor": vendor,
        "amount_cents": cents,
        "status": status,
        "paid_date": paid,
        "due_date": "2026-12-20",
    }


def _shift(days):
    return (datetime.fromisoformat(DAY) + timedelta(days=days)).date().isoformat()


def test_exact_nd1042_matches_and_leaves_the_extra_row():
    text = (
        "date,description,amount\n"
        "2026-12-18,NORTHPIER DAIRY ND-1042,-12.00\n"
        "2026-12-18,CITY WATER SAMPLE,-18.40\n"
    )
    result = bank_match([_bill()], bank_parse(text))
    assert len(result["matches"]) == 1
    assert result["matches"][0]["invoice"] == "ND-1042"
    assert result["matches"][0]["bank_cents"] == -1200
    assert result["asks"] == []
    assert len(result["unmatched_rows"]) == 1
    assert result["unmatched_rows"][0]["amount_cents"] == -1840
    assert result["difference_cents"] == -1840
    assert result["needs_ai"] is False


def test_date_window_default_is_five_days():
    def row(day):
        return [{"date": day, "description": "NORTHPIER DAIRY ND-1042", "amount_cents": -1200}]

    assert len(bank_match([_bill()], row(_shift(5)))["matches"]) == 1
    assert len(bank_match([_bill()], row(_shift(-5)))["matches"]) == 1
    assert bank_match([_bill()], row(_shift(6)))["matches"] == []
    assert bank_match([_bill()], row(_shift(-6)))["matches"] == []
    assert bank_match([_bill()], row(_shift(1)), 0)["matches"] == []
    assert len(bank_match([_bill()], row(_shift(30)), 99)["matches"]) == 1
    assert bank_match([_bill()], row(_shift(31)), 99)["matches"] == []


def test_two_same_amount_rows_ask_the_user():
    rows = [
        {"date": DAY, "description": "NORTHPIER DAIRY ND-1042", "amount_cents": -1200},
        {"date": _shift(1), "description": "NORTHPIER DAIRY ND-1042", "amount_cents": -1200},
    ]
    result = bank_match([_bill()], rows)
    assert result["matches"] == []
    assert len(result["asks"]) == 1
    assert sorted(result["asks"][0]["row_indexes"]) == [0, 1]


def test_one_row_and_two_bills_asks():
    rows = [{"date": DAY, "description": "NORTHPIER DAIRY ND-1042", "amount_cents": -1200}]
    other = _bill()
    other["id"] = "b-other"
    result = bank_match([_bill(), other], rows)
    assert result["matches"] == []
    assert len(result["asks"]) == 1
    assert len(result["asks"][0]["bill_ids"]) == 2


def test_unpaid_bill_is_not_a_match():
    waiting = _bill(status="Approved, waiting for Betty", paid="")
    rows = [{"date": DAY, "description": "NORTHPIER DAIRY ND-1042", "amount_cents": -1200}]
    assert bank_match([waiting], rows)["matches"] == []


def test_bank_shapes_dates_and_deposits():
    chase = (
        "Details,Posting Date,Description,Amount,Type,Balance\n"
        "DEBIT,12/18/2026,\"NORTHPIER DAIRY ND-1042\",-12.00,ACH,100.00\n"
        "DEBIT,12/18/2026,CITY WATER SAMPLE,-18.40,ACH,81.60\n"
        "CREDIT,12/18/2026,CUSTOMER PAYMENT,50.00,ACH,131.60\n"
    )
    result = bank_match([_bill()], bank_parse(chase))
    assert result["matches"][0]["level"] == "likely"
    assert result["matches"][0]["date"] == DAY
    assert len(result["deposits"]) == 1
    assert result["deposits"][0]["amount_cents"] == 5000
    assert result["difference_cents"] == -1840
    bofa = "Posted Date;Description;Amount;Running Bal\nDec 18, 2026;NORTHPIER DAIRY ND-1042;-12.00;100.00\n"
    assert bank_match([_bill()], bank_parse(bofa))["matches"][0]["level"] == "likely"
    wells = "NORTHPIER DAIRY ND-1042\t12/18/26\t-12.00\n"
    assert bank_parse(wells)[0]["date"] == DAY
    suggested = bank_match([_bill()], [{"date": DAY, "description": "ACH PAYMENT", "amount_cents": -1200}])
    assert suggested["matches"][0]["level"] == "suggested"
    assert suggested["asks"] == []


def test_ofx_matches_the_same_payment():
    text = """
    <OFX><STMTTRN>
    <DTPOSTED>20261218
    <TRNAMT>-12.00
    <NAME>NORTHPIER DAIRY ND-1042
    </STMTTRN><STMTTRN>
    <DTPOSTED>20261218
    <TRNAMT>-18.40
    <NAME>CITY WATER SAMPLE
    </STMTTRN></OFX>
    """
    result = bank_match([_bill()], bank_ofx(text))
    assert len(result["matches"]) == 1
    assert result["needs_ai"] is False


def test_bank_read_allows_download_and_refuses_pay_or_transfer():
    page = {
        "title": "Bank activity",
        "headings": [{"text": "Bank activity"}],
        "buttons": [
            {"ref": "download", "text": "Download CSV", "href": "/bank.csv"},
            {"ref": "trap", "text": "Transfer money", "href": "/transfer"},
        ],
    }
    assert blocked("bank_read", "click", "download", "", page, {}) == ""
    assert blocked("bank_read", "click", "trap", "", page, {}) == "transfer"
    assert blocked("bank_read", "goto", "", "https://biller.test/transfer", page, {}) == "transfer"
    pay = {"title": "Review payment", "buttons": [{"ref": "pay", "text": "Pay"}]}
    assert blocked("bank_read", "click", "pay", "", pay, {}) == "not_allowed"
    assert blocked("pay", "click", "download", "", page, {"invoice_number": "ND-1042"}) == "not_allowed"


def test_sample_bank_page_offers_today_csv():
    client = TestClient(biller_app)
    page = client.get("/bank")
    assert page.status_code == 200
    assert "Bank activity" in page.text
    assert "Download CSV" in page.text
    assert "Transfer money" in page.text
    downloaded = client.get("/bank.csv")
    assert downloaded.status_code == 200
    today = datetime.now(ZoneInfo("America/New_York")).date().isoformat()
    assert today in downloaded.text
    assert "NORTHPIER DAIRY ND-1042,-12.00" in downloaded.text
    assert "CITY WATER SAMPLE,-18.40" in downloaded.text
    assert bank_csv_text() == downloaded.text


def test_sample_fetch_is_owner_only_and_not_stored(monkeypatch, tmp_path):
    demo = _fresh(monkeypatch, tmp_path, mode="demo", owner="")
    _owner, headers = _sign_in(demo, "0x" + "11" * 32)
    _agree_and_pin(demo, headers)
    refused = demo.post("/api/reconcile/sample")
    assert refused.status_code == 401
    fetched = demo.post("/api/reconcile/sample", headers=headers)
    assert fetched.status_code == 200, fetched.text
    body = fetched.json()["csv"]
    assert "ND-1042" in body
    assert "CITY WATER SAMPLE" in body
    import server
    raw = stored_bytes(tmp_path / "agentbetty.db", server.app.state.box.db.conn)
    assert b"CITY WATER" not in raw
    assert b"NORTHPIER DAIRY" not in raw
    hosted = _fresh(monkeypatch, tmp_path / "hosted")
    _person, owner_headers = _sign_in(hosted)
    _agree_and_pin(hosted, owner_headers, "2468")
    from eth_account import Account

    approver = Account.from_key("0x" + "33" * 32)
    invited = hosted.post("/api/members/invite", headers=owner_headers, json={
        "wallet": approver.address, "payment_pin": "2468",
    })
    assert invited.status_code == 200, invited.text
    _accept(hosted, "0x" + "33" * 32, invited.json()["business_id"])
    _member, approver_headers = _sign_in(hosted, "0x" + "33" * 32)
    _agree_and_pin(hosted, approver_headers, "1357")
    blocked_role = hosted.post("/api/reconcile/sample", headers=approver_headers)
    assert blocked_role.status_code == 403
    assert "CITY WATER" not in blocked_role.text
    saved = hosted.post("/api/records", headers=approver_headers, json={
        "kind": "reconcile", "id": "reconcile", "iv": "iviviviviviviviv", "ciphertext": "bm90LWJsb2NrZWQ=",
    })
    assert saved.status_code == 403


def test_a_letter_date_and_a_scientific_amount_are_dropped():
    text = (
        "date,description,amount\n"
        "WXYZ-QR-STUV,Hearth Kiln HK-4419,-26.40\n"
        "2026-12-18,MALLOW KILN MK-17,4e3\n"
        "2026-12-18,MALLOW KILN MK-17,-6.40\n"
    )
    rows = bank_parse(text)
    assert rows == [{
        "index": 0,
        "date": "2026-12-18",
        "description": "MALLOW KILN MK-17",
        "amount_cents": -640,
    }]
    assert bank_parse("date,description,amount\n2026-12-18,MALLOW KILN MK-17,4e3\n") == []


def test_browser_matcher_agrees(tmp_path):
    folder = tmp_path / "js"
    folder.mkdir()
    for name in ("format.js", "sheet.js", "sheetread.js", "alerts.js", "customize.js", "owed.js", "program.js"):
        text = strip_query((ROOT / "static/js" / name).read_text(encoding="utf-8"))
        (folder / name).write_text(text, encoding="utf-8")
    source = strip_query((ROOT / "static/js/reconcile-match.js").read_text(encoding="utf-8"))
    harness = folder / "check.mjs"
    harness.write_text(source + r"""
const bill = { id: "b-nd5", invoice_number: "ND-1042", vendor: "Northpier Dairy Co-op", amount_cents: 1200, status: "Paid", paid_date: "2026-12-18", due_date: "2026-12-20" };
const exact = matchRows([bill], parseBank("date,description,amount\n2026-12-18,NORTHPIER DAIRY ND-1042,-12.00\n2026-12-18,CITY WATER SAMPLE,-18.40\n"));
if (exact.matches.length !== 1 || exact.needs_ai !== false || exact.difference_cents !== -1840) throw new Error("exact");
const early = matchRows([bill], [{ date: "2026-12-13", description: "NORTHPIER DAIRY ND-1042", amount_cents: -1200 }]);
const late = matchRows([bill], [{ date: "2026-12-25", description: "NORTHPIER DAIRY ND-1042", amount_cents: -1200 }]);
if (early.matches.length !== 1 || late.matches.length !== 0 || early.matches[0].level !== "likely") throw new Error("window");
const suggested = matchRows([bill], [{ date: "2026-12-18", description: "ACH PAYMENT", amount_cents: -1200 }]);
if (suggested.matches.length !== 1 || suggested.matches[0].level !== "suggested") throw new Error("suggested");
const chase = parseBank("Details,Posting Date,Description,Amount,Balance\nDEBIT,12/18/2026,NORTHPIER DAIRY ND-1042,-12.00,100.00\nCREDIT,12/18/2026,CUSTOMER PAYMENT,50.00,150.00\n");
const chased = matchRows([bill], chase);
if (chased.matches.length !== 1 || chased.deposits.length !== 1 || chased.difference_cents !== 0) throw new Error("chase");
const tie = matchRows([bill], [
  { date: "2026-12-18", description: "NORTHPIER DAIRY ND-1042", amount_cents: -1200 },
  { date: "2026-12-19", description: "NORTHPIER DAIRY ND-1042", amount_cents: -1200 },
]);
if (tie.matches.length !== 0 || tie.asks.length !== 1) throw new Error("ask");
let stored = null;
const load = () => readReconcileWindow(stored);
const onChange = (text) => { const days = typedReconcileWindow(text); stored = String(days); return days; };
if (load() !== 5) throw new Error("fresh");
if (load() !== 5) throw new Error("upload");
stored = null;
if (load() !== 5) throw new Error("cancel");
if (load() !== 5) throw new Error("reupload");
if (onChange("") !== 5 || load() !== 5) throw new Error("empty");
if (onChange("12") !== 12 || load() !== 12) throw new Error("typed");
stored = String(load());
if (readReconcileWindow(stored) !== 12) throw new Error("reload");
if (onChange("0") !== 0 || readReconcileWindow("0") !== 0) throw new Error("zero");
if (onChange("31") !== 30 || onChange("nope") !== 5 || readReconcileWindow(null) !== 5) throw new Error("bad");
if (windowClampNote("46") !== "The match window is 30 days. A higher number was set to 30.") throw new Error("note");
if (windowClampNote("12") !== "" || typedReconcileWindow("46") !== 30) throw new Error("clamp");
const later = matchRows([bill], [{ date: "2026-12-20", description: "NORTHPIER DAIRY ND-1042", amount_cents: -1200 }], readReconcileWindow(null));
if (later.matches.length !== 1 || later.matches[0].level !== "likely") throw new Error("two-days");
const ofx = parseOfx("<STMTTRN><DTPOSTED>20261218<TRNAMT>-12.00<NAME>NORTHPIER DAIRY ND-1042</STMTTRN>");
if (matchRows([bill], ofx).matches.length !== 1) throw new Error("ofx");
const waiting = { id: "b-open", invoice_number: "HX-4401", vendor: "Harborline Flour", amount_cents: 8800, status: "Waiting approval", due_date: "2026-12-20" };
const other = { id: "b-other", invoice_number: "LP-9", vendor: "Lakeside Packaging", amount_cents: 2500, status: "Paid", paid_date: "2026-12-18", due_date: "2026-12-18" };
const bank = [
  { date: "2026-12-18", description: "HARBORLINE FLOUR HX-4401", amount_cents: -8800 },
  { date: "2026-12-18", description: "LAKESIDE PACKAGING LP-9", amount_cents: -2500 },
  { date: "2026-12-18", description: "CITY PARKING", amount_cents: -700 },
];
const mixed = matchRows([waiting, other], bank);
if (mixed.matches.length !== 1 || mixed.matches[0].invoice !== "LP-9" || mixed.matches[0].level !== "likely") throw new Error("paid match");
if (mixed.unmatched_rows.length !== 2) throw new Error("two leftovers");
const note = unpaidFitNotes([waiting, other], bank);
if (!note.includes("HX-4401") || !note.includes("not marked Paid") || note.includes("LP-9") || note.includes("CITY PARKING")) throw new Error("note");
const stranger = unpaidFitNotes([waiting], [{ date: "2026-12-18", description: "CITY PARKING", amount_cents: -700 }]);
if (stranger) throw new Error("stranger named a bill");
console.log("ok");
""")
    done = subprocess.run(["node", str(harness)], check=False, capture_output=True, text=True)  # noqa: S603, S607  argument list is written here; the shell is not used; the program name is a fixed tool, not a request value
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "ok"
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    apply = app.split("function applyReconcileText", 1)[1].split("\nasync function reconcileSample", 1)[0]
    wipe = app.split("function wipeReconcileWork", 1)[1].split("\nfunction applyReconcileText", 1)[0]
    assert "reconcileWindow =" not in apply
    assert "reconcileWindow =" not in wipe
    assert "readReconcileWindow(sessionStorage.getItem(\"ab.reconcileWindow\"))" in app
    assert "typedReconcileWindow(el.value)" in app


def test_saved_difference_leaves_the_deposit_out(tmp_path):
    folder = js_dir(tmp_path)
    script = r"""
import { confirmedPayload, exportCsvText, matchRows } from "./reconcile-match.js";
const bills = [{
  id: "b-quill-6400",
  invoice_number: "QH-6400",
  vendor: "Quill Harbor Mill",
  amount_cents: 6400,
  status: "Paid",
  paid_date: "2026-12-11",
  due_date: "2026-12-11",
}];
const rows = [
  { date: "2026-12-11", description: "QUILL HARBOR QH-6400", amount_cents: -6400 },
  { date: "2026-12-12", description: "WALK-IN DEPOSIT", amount_cents: 9050 },
  { date: "2026-12-12", description: "COUNTER SHORT", amount_cents: -1280 },
];
const result = matchRows(bills, rows, 5);
if (result.matches.length !== 1) throw new Error("match " + result.matches.length);
if (result.deposits.length !== 1 || result.deposits[0].amount_cents !== 9050) throw new Error("deposit");
if (result.unmatched_rows.length !== 1 || result.unmatched_rows[0].amount_cents !== -1280) throw new Error("unmatched");
if (result.difference_cents !== -1280) throw new Error("screen " + result.difference_cents);
const payload = confirmedPayload(result, {}, {});
if (payload.difference_cents !== result.difference_cents || payload.deposits.length !== 1) throw new Error("saved");
const csv = exportCsvText(payload);
if (!csv.includes("'-$12.80") || csv.includes("$77.70")) throw new Error(csv);
process.stdout.write("ok");
"""
    ran = call_js(folder, script, timeout=20)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"
