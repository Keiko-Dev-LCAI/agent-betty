"""Ask sends the sections the question needs. The answer stays until the page says it is saved, plus two minutes."""

import json
import shutil
import sqlite3
import subprocess
from pathlib import Path

import office
from ask import clean_query
from tests.aiwait import finish
from tests.buildnum import strip_build
from tests.bzutil import vendor_for
from tests.test_api import _agree_and_pin, _fresh, _sign_in
from tests.test_ask import _answer_until_saved

ROOT = Path(__file__).resolve().parents[1]
SENTENCE = "Your question and the matching bills, contacts and sheet rows are sent to the AI service."


def test_money_measure_drops_contact_details_and_a_contact_type_keeps_them():
    assert clean_query({"measure": "paid", "detail": "contact"})["detail"] == ""
    assert clean_query({"detail": "contact"})["detail"] == "contact"
    assert clean_query({"measure": "nope", "detail": "phone"}) == {
        "measure": "",
        "detail": "",
        "group_by": "none",
        "pick": "",
        "vendor": "",
        "category": "",
        "status": "",
        "cmp": "",
        "cents": None,
        "dates": False,
        "rank": "",
    }
    node = shutil.which("node")
    assert node
    folder = Path("/tmp/ab-ask-bo")  # noqa: S108  this path is the named scratch file for this check
    folder.mkdir(exist_ok=True)
    for name in ("ask.js", "calendar-math.js", "clock.js", "dates.js", "owed.js", "alerts.js", "format.js", "shapes.js"):
        source = (ROOT / "static" / "js" / name).read_text(encoding="utf-8")
        (folder / name).write_text(strip_build(source), encoding="utf-8")
    vendor_for(folder)
    script = r"""
import { askBlock } from "./ask.js";
const docs = {
  bills: [{ id: "b-cd", invoice_number: "CD-19", vendor_name: "Cedar Dock Cold", amount_cents: 6400, status: "Paid", paid_date: "2026-11-02", due_date: "2026-11-01" }],
  vendors: [{ legal_name: "Cedar Dock Cold", phone: "(415) 555-0148", email: "desk@cedardock.example" }],
  contacts: [{ name: "Nell Okonkwo", role: "Night lead", phone: "(415) 555-0172", email: "nell@cedardock.example", notes: "walk-in cooler" }],
  policies: [],
};
const contact = askBlock("Where is Nell this week?", docs, "", "2026-12-18", { detail: "contact" });
if (!contact.includes("(415) 555-0172")) process.exit(1);
if (!contact.includes("nell@cedardock.example")) process.exit(2);
const money = askBlock("What amount was paid to Cedar Dock Cold?", docs, "", "2026-12-18", { measure: "paid", detail: "contact" });
if (money.includes("555-0148") || money.includes("555-0172") || money.includes("@")) process.exit(3);
if (!money.includes("Cedar Dock Cold")) process.exit(4);
const words = askBlock("What is the phone number on the paid total?", docs, "", "2026-12-18", { measure: "owed" });
if (words.includes("555")) process.exit(5);
const helpFile = "## Cooler\n\nReset the cooler alarm from the Rules page.\n\n## Backup\n\nDownload a backup file from Settings.\n";
const many = [];
for (let i = 0; i < 400; i += 1) {
  many.push({ id: "o" + i, invoice_number: "OP-" + i, vendor_name: "Open Vendor Name That Is Long Enough To Use Space", amount_cents: 2500, status: "Unpaid", due_date: "2026-12-28" });
}
const packed = askBlock("How do I reset the cooler alarm?", { bills: many, vendors: [], contacts: [], policies: [] }, helpFile, "2026-12-18", {});
if (!packed.includes("Reset the cooler alarm")) process.exit(6);
if (packed.length > 12000) process.exit(7);
console.log("ok");
"""
    ran = subprocess.run([node, "--input-type=module", "--eval", script], cwd=folder, capture_output=True, text=True, check=False)  # noqa: S603  argument list is written here; the shell is not used
    assert ran.returncode == 0, ran.stderr + ran.stdout


def test_a_customer_column_hides_a_six_digit_run():
    grid = [
        ["Customer", "quantity_on_hand", "account_number"],
        ["882104", "100000", "KX441802"],
        ["7733158", "12", "AB1234567"],
    ]
    masked = office.mask_grid(grid)
    assert masked[0][0] == "Customer"
    assert masked[1][0].startswith("****")
    assert "882104" not in masked[1][0]
    assert masked[1][1] == "100000"
    assert "441802" not in masked[1][2]
    assert "1234567" not in masked[2][2]
    assert masked[2][1] == "12"
    labeled = office.mask_grid(
        [["882104", "100000"]],
        roles=[{"index": 0, "role": "customer"}, {"index": 1, "role": "quantity_on_hand"}],
    )
    assert "882104" not in labeled[0][0]
    assert labeled[0][1] == "100000"
    plain = office.mask_grid([["Oak table", "441802"]])
    assert plain[0][1] == "441802"


def test_ask_answer_is_returned_once(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="demo", owner="")
    _owner, headers = _sign_in(client, "0x" + "46" * 32)
    _agree_and_pin(client, headers)
    marker = "MOSS-ANSWER-4419"
    asked = finish(client, client.post("/api/ask", headers=headers, json={
        "mode": "data",
        "question": "How is the night shift set?",
        "excerpts": marker,
    }), headers)
    assert asked.status_code == 200, asked.text
    assert marker in asked.json()["text"]
    con = sqlite3.connect(tmp_path / "agentbetty.db")
    rows = con.execute("SELECT id, status, result_json FROM ai_jobs").fetchall()
    con.close()
    assert rows
    assert all(row[1] == "done" for row in rows)
    # The marker stays in the kept answer text, not in the other stored fields.
    kept = []
    for job_id, _status, raw in rows:
        if not raw or marker not in raw:
            continue
        body = json.loads(raw)
        assert marker in str(body.get("text") or "")
        rest = {key: value for key, value in body.items() if key != "text"}
        assert marker not in json.dumps(rest)
        kept.append(job_id)
    assert len(kept) == 1
    _answer_until_saved(client, headers, kept[0], marker)


def test_the_notice_says_what_ask_sends():
    notice = (ROOT / "static" / "notice.html").read_text(encoding="utf-8")
    page = (ROOT / "NOTICE.md").read_text(encoding="utf-8")
    help_page = (ROOT / "static" / "help" / "help.md").read_text(encoding="utf-8")
    security = (ROOT / "SECURITY.md").read_text(encoding="utf-8")
    view = (ROOT / "static" / "js" / "view.js").read_text(encoding="utf-8")
    for text in (notice, page, help_page, view):
        assert SENTENCE in text
    assert "The server never receives the plaintext" not in security
    assert "The rows stay in the browser." not in help_page
    assert "username and password" in notice
    assert "pay site" in notice
