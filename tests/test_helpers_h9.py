"""Practice bakery, practice feed, and the sample stock sheet."""

import json
from pathlib import Path

import outbound
import rolegate
import sitedraft
from tests.bzutil import call_js, js_dir
from tests.test_api import _agree_and_pin, _fresh, _sign_in
from tests.test_helpers_h1 import _approver

PIN = "482913"
ROOT = Path(__file__).resolve().parents[1]


def _owner(monkeypatch, tmp_path, mode="demo"):
    client = _fresh(monkeypatch, tmp_path, mode=mode)
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    return client, headers


def _post(client, headers, path, body):
    made = client.post(path, headers=headers, json=body)
    assert made.status_code == 200, made.text
    return made.json()


def test_the_sample_bakery_has_one_broken_link_and_one_old_fact():
    pages = [{"path": path, "html": html, "stamp": "Practice"} for path, _title, html in sitedraft.SEED]
    report = sitedraft.practice_check(pages)
    assert report["stamp"] == "Practice"
    assert report["old"] == "Open until 3."
    assert report["links"] == [{"url": "/order", "state": "broken"}]
    assert report["pages_read"] == len(sitedraft.SEED)
    assert "http://" not in report["sentence"]
    assert "https://" not in report["sentence"]
    home = next(html for path, _title, html in sitedraft.SEED if path == "/")
    assert home.count("Open until 5.") == 1


def test_a_demo_run_stays_inside_and_stamps_practice(monkeypatch, tmp_path):
    calls = []

    def _leave(*_args, **_kwargs):
        calls.append("left")
        raise AssertionError("left the server")

    monkeypatch.setattr(outbound, "send", _leave)
    client, headers = _owner(monkeypatch, tmp_path)
    assert rolegate.TABLE[("POST", "/api/helpers/practice-stock")] == "owner"
    assert client.post("/api/helpers/practice-stock", json={"action": "read"}).status_code == 401
    approver = _approver(client, headers)
    assert client.post("/api/helpers/practice-stock", headers=approver, json={"action": "read"}).status_code == 403
    assert client.post(
        "/api/helpers/practice-stock", headers=headers, json={"action": "read", "note": "x"},
    ).status_code == 422
    checked = _post(client, headers, "/api/helpers/site-edit", {"action": "check"})
    assert checked["stamp"] == "Practice"
    assert checked["old"] == "Open until 3."
    assert checked["links"] == [{"url": "/order", "state": "broken"}]
    assert "post_id" not in checked
    drafted = _post(client, headers, "/api/helpers/site-edit", {
        "action": "draft", "path": "/", "op": "replace", "old": "Open until 5.", "new": "Open until 6.",
    })
    published = _post(client, headers, "/api/helpers/site-edit", {
        "action": "publish",
        "path": "/",
        "op": "replace",
        "old": "Open until 5.",
        "new": "Open until 6.",
        "rev": drafted["rev"],
        "mark": drafted["mark"],
    })
    assert published["stamp"] == "Practice"
    assert published["published"] is True
    post = _post(client, headers, "/api/helpers/post-draft", {
        "action": "draft", "place": "x", "text": "Fresh rye this morning.", "name": "North Bakery",
    })
    fed = _post(client, headers, "/api/helpers/post-draft", {
        "action": "publish", "place": "x", "text": post["text"], "key": post["key"],
    })
    assert fed["stamp"] == "Practice"
    assert fed["published"] is True
    assert "post_id" not in fed
    assert "x.com" not in json.dumps(fed)
    feed = _post(client, headers, "/api/helpers/post-draft", {"action": "feed"})
    assert feed["posts"][0]["stamp"] == "Practice"
    assert "id" not in feed["posts"][0]
    stock = _post(client, headers, "/api/helpers/practice-stock", {"action": "read"})
    assert stock["stamp"] == "Practice"
    assert stock["sheet"] == "Practice stock sheet"
    assert any(row["item_name"] == "Rye flour" for row in stock["rows"])
    assert stock["published"] is False
    planned = _post(client, headers, "/api/helpers/meeting", {"action": "plan", "people": [], "records": []})
    assert planned["published"] is False
    assert calls == []
    entries = client.get("/api/activity", headers=headers).json()["entries"]
    promises = [row["promise"] for row in entries if str(row["action"]).startswith("helper_")]
    assert "Practice" in promises
    logged = json.dumps(entries)
    assert "Fresh rye this morning." not in logged
    assert "Rye flour" not in logged
    assert "Open until 3." not in logged
    assert "x.com" not in logged
    me = client.get("/api/me", headers=headers).json()
    other = client.app.state.box.db.practice_pages_full("other-bakery")
    own = client.app.state.box.db.practice_page(me["business_id"], "/")
    untouched = next(row for row in other if row["path"] == "/")
    assert "Open until 6." in own["html"]
    assert "Open until 6." not in untouched["html"]
    features = client.get("/api/config").json()["features"]
    assert any(row["id"] == "helper-post" and row["href"] == "#/helpers" for row in features)


def test_own_copy_does_not_open_the_practice_sheet(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path, mode="self-hosted")
    checked = _post(client, headers, "/api/helpers/site-edit", {"action": "check"})
    assert checked["pages_read"] == 0
    assert checked["stamp"] == ""
    stock = client.post("/api/helpers/practice-stock", headers=headers, json={"action": "read"})
    assert stock.status_code == 200
    assert stock.json()["ok"] is False
    assert stock.json()["rows"] == []
    guide = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "Add-on ideas (not built)" in guide
    assert "Never auto-post" in guide
    assert "pages_manage_posts" in guide
    assert "cannot post to Facebook or Instagram" in guide
    assert "New. Not yet tried on a real X account." in guide
    assert "2026-12-25" in guide
    assert "cannot post to X" not in guide
    assert "A connection to X is not in this version." not in guide
    assert "WordPress 5.6" in guide
    assert "Editor role" in guide


def test_the_page_shows_the_stored_stamp(tmp_path):
    folder = js_dir(tmp_path)
    script = r"""
import { helpersPage } from "./helperpage.js";
import { stockLook } from "./stocklook.js";
import { logStamp } from "./words.js";
import { ADDONS } from "./addons.js";
const rows = [
  { kind: "inventory", item_name: "Rye flour", quantity_on_hand: "1", quantity_on_order: "0", reorder_point: "6", supplier: "Mill Co", file: "Practice stock sheet", location: "Back" },
  { kind: "inventory", item_name: "Salt", quantity_on_hand: "20", quantity_on_order: "0", reorder_point: "4", supplier: "Mill Co", file: "Practice stock sheet", location: "Back" },
];
const look = stockLook(null, rows, { deskOpen: true, now: 1000, files: [{ path: "Practice stock sheet", modified: 1000 }] });
if (!look.lines.join(" ").includes("Rye flour")) throw new Error("low");
if (look.lines.join(" ").includes("Salt is low")) throw new Error("salt");
const base = {
  pageId: "helper-stock",
  me: { role: "owner", effective_role: "owner" },
  config: { mode: "demo", helper_skills: [{ id: "stock_watch", name: "Stock" }] },
  docs: {
    profile: { helpers_on: true },
    helpers: [{ id: "helper-stock", name: "stock", skills: ["stock_watch"] }],
    connections: [],
    helperJobs: [],
  },
  activity: [{ action: "helper_stock", promise: "Practice", target: "Practice stock sheet", ts: "2026-12-25T00:00:00Z" }],
};
const blank = helpersPage({ ...base, activity: [], stockLook: { ...look, stamp: "" } });
if (blank.includes(">Practice<")) throw new Error("invented stamp");
const shown = helpersPage({ ...base, stockLook: { ...look, stamp: "Practice" } });
if (!shown.includes(">Practice<")) throw new Error("stored stamp");
if (!shown.includes("Practice")) throw new Error("history stamp");
if (shown.includes("WordPress") || shown.includes("Connect X")) throw new Error("connect");
if (logStamp({ action: "helper_stock", promise: "Practice" }) !== "Practice") throw new Error("log");
if (logStamp({ action: "bill_paid", promise: "Practice" }) !== "") throw new Error("other promise");
const card = ADDONS.find((row) => row.title === "Post on the company X account");
if (!card || card.feature !== "helper-post") throw new Error("x feature");
if (card.does.includes("goes out")) throw new Error("x goes out");
const face = ADDONS.find((row) => row.title === "Post on the company Facebook page");
if (!face || face.feature) throw new Error("facebook built");
if (!face.does.includes("paste")) throw new Error("paste");
const stock = ADDONS.find((row) => row.title === "Read the register and count stock");
if (!stock || stock.feature) throw new Error("register built");
if (!stock.does.includes("still an idea")) throw new Error("idea");
"""
    ran = call_js(folder, script, timeout=40)
    assert ran.returncode == 0, ran.stderr or ran.stdout
