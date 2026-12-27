"""Sample papers stay in the browser. The public demo refuses any other paper."""

import base64
from pathlib import Path

import pytest
from eth_account import Account

import paperstore
from db import DB
from tests.bzutil import call_js, js_dir
from tests.test_api import _agree_and_pin, _fresh, _sign_in
from tests.test_f1 import _open, _start
from tests.test_request_walk import walk

ROOT = Path(__file__).resolve().parents[1]
REFUSE = "The demo only keeps its sample papers."
SCAN = "A poor scan or handwriting may need a few words added."
IV = base64.b64encode(b"packed-iv12").decode()
WRAP = base64.b64encode(b"wrapped-key-bytes").decode()
CARD_IV = base64.b64encode(b"iviviviviviv").decode()
CARD = base64.b64encode(b"MARKERCARD99!!").decode()
PIN = _agree_and_pin.__defaults__[0]


def _body():
    return {
        "id": "paperdemo1",
        "size": 0,
        "kind": "file",
        "wraps": [{"holder": "owner", "iv": IV, "wrapped": WRAP}],
    }


def test_sample_papers_are_found_and_a_crowd_stays_fast(tmp_path):
    folder = js_dir(tmp_path)
    script = r"""
import { PaperIndex } from "./paperfind.js";
import { paperEntry } from "./papersearch.js";
import { demoCounts, demoPaperRows } from "./demopapers.js";
import { phoneHref } from "./hurry.js";

const rows = demoPaperRows();
if (rows.length !== 25) throw new Error("count " + rows.length);
const counts = demoCounts();
if (counts.lease !== 2 || counts.tax !== 2 || counts.hire !== 4 || counts.contract !== 3 || counts.bill !== 3 || counts.scan !== 1) {
  throw new Error("sorts " + JSON.stringify(counts));
}
const hits = rows.filter((row) => String(row.read.pages[0].text).includes("quayhold"));
if (hits.length !== 1 || hits[0].id !== "samplelease") throw new Error("lease");
const scan = rows.find((row) => row.id === "samplescan1");
if (!scan || !scan.read.hard || scan.read.words !== "warehouse dock scan") throw new Error("scan");
if (phoneHref("javascript:alert(1)") !== "") throw new Error("phone");
const index = new PaperIndex();
for (const row of rows) {
  index.add(paperEntry({
    id: row.id, card: row.card, drawerId: row.drawer_id, drawerName: row.drawer_id, read: row.read,
  }));
}
const found = index.search("quayhold");
if (!found.results || found.results.length !== 1 || found.results[0].id !== "samplelease") throw new Error("search");
if (found.results[0].page !== 1) throw new Error("page");
const crowd = new PaperIndex();
for (let n = 0; n < 300; n += 1) {
  crowd.add({
    id: "crowd" + n,
    name: "Paper " + n,
    tags: [],
    who: [],
    note: "",
    words: "",
    dates: [],
    pages: [{ text: n === 177 ? "only the word quayhold sits in this one" : ("salt invoice " + n) }],
  });
}
const started = Date.now();
const many = crowd.search("quayhold");
const ms = Date.now() - started;
const one = (many.results || []).find((row) => row.id === "crowd177");
if (!one) throw new Error("crowd");
if (ms > 2000) throw new Error("slow " + ms);
process.stdout.write("ms=" + ms);
"""
    ran = call_js(folder, script, timeout=40)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.startswith("ms="), ran.stdout
    assert int(ran.stdout.split("=", 1)[1]) < 2000
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    sw = (ROOT / "static/sw.js").read_text(encoding="utf-8")
    assert "DEMO_LINE" in view
    assert "demoPaperRows" in app
    assert "demopapers.js" not in sw
    for name in (
        "NOTICE.md", "static/notice.html", "static/help/help.md", "README.md",
        "static/js/privacy.js", "static/js/tour.js",
    ):
        assert SCAN in (ROOT / name).read_text(encoding="utf-8"), name


def test_the_demo_refuses_any_other_paper(monkeypatch, tmp_path):
    demo = _fresh(monkeypatch, tmp_path / "demo", mode="demo", owner="")
    assert walk(demo.app.routes) == []
    _who, headers = _sign_in(demo, Account.create())
    _agree_and_pin(demo, headers)
    extra = demo.post("/api/papers", headers=headers, json={**_body(), "name": "<script>"})
    assert extra.status_code == 422
    started = demo.post("/api/papers", headers=headers, json=_body())
    assert started.status_code == 403, started.text
    assert started.json()["detail"] == REFUSE
    piece = demo.put(
        "/api/papers/paperdemo1/pieces/card/0",
        headers=headers,
        json={"iv": CARD_IV, "ciphertext": CARD},
    )
    assert piece.status_code == 403
    assert piece.json()["detail"] == REFUSE
    finished = demo.post("/api/papers/paperdemo1/finish", headers=headers, json={})
    assert finished.status_code == 403
    card = demo.put(
        "/api/papers/paperdemo1/card",
        headers=headers,
        json={"iv": CARD_IV, "ciphertext": CARD},
    )
    assert card.status_code == 403
    text = demo.put(
        "/api/papers/paperdemo1/text",
        headers=headers,
        json={"iv": CARD_IV, "ciphertext": CARD},
    )
    assert text.status_code == 403
    moved = demo.post(
        "/api/papers/paperdemo1/move",
        headers=headers,
        json={"drawer_id": "leases", "wraps": _body()["wraps"]},
    )
    assert moved.status_code == 403
    back = demo.post("/api/papers/paperdemo1/putback", headers=headers, json={})
    assert back.status_code == 403
    current = demo.post("/api/papers/paperdemo1/current", headers=headers, json={})
    assert current.status_code == 403
    deleted = demo.request(
        "DELETE", "/api/papers/paperdemo1", headers=headers, json={"payment_pin": PIN},
    )
    assert deleted.status_code == 403
    assert deleted.json()["detail"] == REFUSE
    listed = demo.get("/api/papers", headers=headers)
    assert listed.status_code == 200
    assert listed.json()["papers"] == []
    hidden = demo.get("/api/papers/paperdemo1/content?piece=content&n=0", headers=headers)
    assert hidden.status_code == 404
    stored = demo.app.state.box.db.conn.execute("SELECT COUNT(*) FROM papers").fetchone()[0]
    assert stored == 0


def test_a_copy_you_run_still_saves_a_paper_and_another_company_cannot_read_it(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    started = _start(client, headers, "paperdemo1")
    assert started.status_code == 200, started.text
    database = client.app.state.box.db
    other = database.create_business("self-hosted", 0, "{}", {})
    assert other != biz
    mine = database.conn.execute(
        "SELECT id FROM papers WHERE business_id=?", (biz,),
    ).fetchone()
    assert mine["id"] == "paperdemo1"
    assert database.conn.execute(
        "SELECT id FROM papers WHERE business_id=?", (other,),
    ).fetchone() is None
    with pytest.raises(paperstore.PaperError) as caught:
        paperstore.one_content(database, other, "paperdemo1", "content", 0, owner=True)
    assert caught.value.status == 404
    assert caught.value.message == "That paper is not in this company."


def test_an_older_database_keeps_its_rows_when_paper_tables_appear(tmp_path):
    path = tmp_path / "desk.db"
    database = DB(path)
    biz = database.create_business("self-hosted", 0, "{}", {})
    database.put_record(biz, "file-old", "file", "iviviviviviviviv", "Y2lwaGVy")
    for name in (
        "papers", "paper_pieces", "paper_wraps", "drawers", "drawer_wraps", "drawer_people", "bill_seen",
    ):
        database.conn.execute("DROP TABLE IF EXISTS " + name)
    database.conn.commit()
    database.conn.close()
    again = DB(path)
    names = {row[0] for row in again.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert "papers" in names
    assert "drawers" in names
    assert "bill_seen" in names
    kept = again.conn.execute(
        "SELECT id, ciphertext FROM records WHERE business_id=?", (biz,),
    ).fetchone()
    assert kept["id"] == "file-old"
    assert kept["ciphertext"] == "Y2lwaGVy"
    company = again.conn.execute("SELECT id FROM businesses WHERE id=?", (biz,)).fetchone()
    assert company["id"] == biz
