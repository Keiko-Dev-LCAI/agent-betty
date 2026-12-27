"""Security pass for the helper routes. Nothing here is sent off the machine."""

import json
import socket
from pathlib import Path

import httpx
import pytest

import helpers
import limits
import meeting
import outbound
import reqmodels
import rolegate
import sitecheck
from limits import route_class
from tests.bzutil import call_js, js_dir
from tests.test_api import _agree_and_pin, _fresh, _sign_in
from tests.test_helpers_h1 import HOLD, IV, META, PIN, _approver, _helper

MARK = "alarm-row-4419"
ROUTES = (
    ("/api/helpers/site-check", {"url": "http://shop.example/"}),
    ("/api/helpers/site-edit", {"action": "list"}),
    ("/api/helpers/site-live", {"action": "read"}),
    ("/api/helpers/post-draft", {"action": "feed"}),
    ("/api/helpers/practice-stock", {"action": "read"}),
    ("/api/helpers/meeting", {"action": "plan"}),
)
ROOT = Path(__file__).resolve().parents[1]


def _owner(monkeypatch, tmp_path, mode="self-hosted", owner="default"):
    client = _fresh(monkeypatch, tmp_path, mode=mode, owner=owner)
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    return client, headers


def _post(client, headers, path, body):
    made = client.post(path, headers=headers, json=body)
    assert made.status_code == 200, made.text
    return made.json()


class _Sent(httpx.BaseTransport):
    def __init__(self):
        self.urls = []

    def handle_request(self, request):
        self.urls.append(str(request.url))
        return httpx.Response(200, text="should-not-be-read")


def _private(_host, _port, _family, _socktype):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.9.8.7", 0))]


def test_signed_out_and_approver_are_refused(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    assert rolegate.gaps(client.app.router.routes) == []
    approver = _approver(client, headers)
    for path, body in ROUTES:
        assert rolegate.TABLE[("POST", path)] == "owner"
        assert ("POST", path) in reqmodels.BODY_MODELS
        assert route_class("POST", path) == "write"
        assert client.post(path, json=body).status_code == 401
        assert client.post(path, headers=approver, json=body).status_code == 403
        extra = client.post(path, headers=headers, json={**body, "note": "x"})
        assert extra.status_code == 422


def test_another_company_cannot_open_these_ids(monkeypatch, tmp_path):
    demo = _fresh(monkeypatch, tmp_path, mode="demo", owner="")
    _a, headers_a = _sign_in(demo, "0x" + "11" * 32)
    _agree_and_pin(demo, headers_a, PIN)
    _b, headers_b = _sign_in(demo, "0x" + "22" * 32)
    _agree_and_pin(demo, headers_b, PIN)
    made = demo.post("/api/records", headers=headers_a, json=_helper("web", ["site_check"], "helper-a"))
    assert made.status_code == 200, made.text
    job = demo.post("/api/records", headers=headers_a, json={
        "kind": "helper_job", "id": "job-a", "iv": IV, "ciphertext": "am9iLWE=",
    })
    assert job.status_code == 200, job.text
    listed_b = demo.get("/api/records", headers=headers_b).json()["records"]
    assert {row["id"] for row in listed_b}.isdisjoint({"helper-a", "job-a"})
    stolen = demo.put("/api/records/helper-a", headers=headers_b, json={
        "iv": IV, "ciphertext": "bm9wZQ==", "base_rev": 1,
    })
    assert stolen.status_code == 404
    assert MARK not in stolen.text
    removed = demo.delete("/api/records/job-a", headers=headers_b)
    assert removed.status_code == 404
    still = {row["id"] for row in demo.get("/api/records", headers=headers_a).json()["records"]}
    assert {"helper-a", "job-a"} <= still
    draft = _post(demo, headers_a, "/api/helpers/site-edit", {
        "action": "draft", "path": "/", "op": "replace", "old": "Open until 5.", "new": "Open until 6.",
    })
    published = _post(demo, headers_a, "/api/helpers/site-edit", {
        "action": "publish", "path": "/", "op": "replace",
        "old": "Open until 5.", "new": "Open until 6.", "rev": draft["rev"], "mark": draft["mark"],
    })
    assert published["published"] is True
    other = _post(demo, headers_b, "/api/helpers/site-edit", {
        "action": "draft", "path": "/", "op": "replace", "old": "Open until 5.", "new": "Open until 4.",
    })
    assert other["ok"] is True
    undo = _post(demo, headers_b, "/api/helpers/site-edit", {
        "action": "undo", "path": "/", "rev": published["rev"],
    })
    assert undo["ok"] is False
    me_a = demo.get("/api/me", headers=headers_a).json()
    kept = demo.app.state.box.db.practice_page(me_a["business_id"], "/")
    assert "Open until 6." in kept["html"]
    post = _post(demo, headers_a, "/api/helpers/post-draft", {
        "action": "draft", "place": "x", "text": "Rye token from company A.",
        "facts": "Rye token from company A.", "name": "North Bakery",
    })
    fed = _post(demo, headers_a, "/api/helpers/post-draft", {
        "action": "publish", "place": "x", "text": post["text"], "key": post["key"],
    })
    assert fed["published"] is True
    theirs = _post(demo, headers_b, "/api/helpers/post-draft", {"action": "feed"})
    assert "Rye token from company A." not in json.dumps(theirs)
    people = [{"id": "helper-a", "name": "web", "skills": ["site_check"], "paused": False, "seat": 1}]
    key = "a" * 64
    started = _post(demo, headers_a, "/api/helpers/meeting", {
        "action": "start", "key": key, "people": people, "records": [],
    })
    assert started["key"] == key
    demo.post("/api/helpers/meeting", headers=headers_b, json={"action": "save", "key": key})
    row = demo.app.state.box.db.conn.execute(
        "SELECT state FROM meeting_open WHERE business_id=?", (me_a["business_id"],),
    ).fetchone()
    assert row["state"] == "open"


def test_another_companys_connection_secret_stays_put(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    box = client.app.state.box
    mine = client.get("/api/me", headers=headers).json()["business_id"]
    other = box.db.create_business(box.mode, box.limit_cents, "{}", {
        "pay": "auto", "read": "auto", "review": "auto", "chat": "auto",
    })
    box.db.put_record(
        other, "connection-other", "connection", IV, META,
        secret_iv=IV, secret_ciphertext=MARK,
    )
    box.db.put_record(other, "helper-other", "helper", IV, "aGVscGVyLW90aGVy")
    box.db.put_record(other, "job-other", "helper_job", IV, "am9iLW90aGVy")
    shown = client.post("/api/connections/connection-other/show", headers=headers, json={"payment_pin": PIN})
    assert shown.status_code == 404
    assert MARK not in shown.text
    listed = client.get("/api/records", headers=headers)
    assert "helper-other" not in listed.text
    assert "job-other" not in listed.text
    assert MARK not in listed.text
    saved = client.post("/api/records", headers=headers, json={
        "kind": "connection", "id": "connection-mine", "iv": IV, "ciphertext": META,
        "secret_iv": IV, "secret_ciphertext": HOLD, "payment_pin": PIN,
    })
    assert saved.status_code == 200, saved.text
    activity = client.get("/api/activity", headers=headers).text
    assert HOLD not in activity
    assert MARK not in activity
    backup = client.post("/api/backup", headers=headers, json={"payment_pin": PIN})
    assert backup.status_code == 200, backup.text
    assert MARK.encode() not in backup.content
    assert box.db.record(mine, "connection-other") is None
    assert box.db.record(other, "connection-other")["secret_ciphertext"] == MARK


def test_a_private_address_sends_nothing(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    sent = _Sent()
    real = outbound.send

    def wrapped(method, url, **kwargs):
        kwargs["transport"] = sent
        kwargs["resolve"] = _private
        return real(method, url, **kwargs)

    monkeypatch.setattr(outbound, "send", wrapped)
    literal = client.post("/api/helpers/site-check", headers=headers, json={"url": "http://10.9.8.7/secret"})
    assert literal.status_code == 200, literal.text
    named = client.post("/api/helpers/site-check", headers=headers, json={"url": "http://shop.example/secret"})
    assert named.status_code == 200, named.text
    assert sent.urls == []
    assert "should-not-be-read" not in literal.text
    assert "should-not-be-read" not in named.text
    activity = client.get("/api/activity", headers=headers).text
    assert "/secret" not in activity
    assert "should-not-be-read" not in activity


def test_a_sitemap_entity_is_not_expanded():
    bomb = (
        b"<?xml version='1.0'?><!DOCTYPE urlset [<!ENTITY x '"
        + MARK.encode()
        + b"'>]><urlset><url><loc>&x;</loc></url></urlset>"
    )
    assert sitecheck._locs(bomb) == []
    plain = b"<urlset><url><loc>http://shop.example/hours</loc></url></urlset>"
    assert sitecheck._locs(plain) == ["http://shop.example/hours"]


def test_a_code_or_a_private_paper_does_not_reach_a_helper():
    helpers.reset_registered()
    try:
        for reads, asks in ((["password"], "which page"), (["site"], "alarm"), (["alarm"], "which page")):
            with pytest.raises(helpers.SkillRefused):
                helpers.register({
                    "id": "take_code",
                    "name": "Take a code",
                    "sentence": "Reads a page.",
                    "needs": "nothing",
                    "fn": lambda data: data,
                    "reads": reads,
                    "asks": asks,
                    "makes": "answer",
                    "after_yes": "Nothing is published.",
                })
        person = {
            "role": "owner",
            "records": [
                {"kind": "site", "id": "site-1", "text": "Open until 5.", "password": MARK, "alarm": MARK},
                {"kind": "file", "id": "file-1", "text": "private paper " + MARK},
                {"kind": "login", "id": "login-1", "text": MARK},
                {"kind": "alarm", "id": "alarm-1", "text": MARK},
            ],
        }
        packed = json.dumps(helpers.skill_data(person, {"id": "site_check"}))
        assert "Open until 5." in packed
        assert MARK not in packed
        assert "private paper" not in packed
        people = [{"id": "helper-web", "name": "web", "skills": ["site_check"], "seat": 1}]
        records = [
            {"kind": "page", "id": "page-1", "helper_id": "helper-web", "text": "Open until 5.", "alarm": MARK},
            {"kind": "file", "id": "file-1", "text": "private paper " + MARK},
            {"kind": "alarm", "id": "alarm-1", "text": MARK},
            {"kind": "login", "id": "login-1", "text": MARK, "password": MARK},
        ]
        bundle = meeting.collect(people, records, "")
        heard = json.dumps(bundle)
        assert MARK not in heard
        assert "private paper" not in heard
        assert MARK not in json.dumps(meeting.messages(bundle))
    finally:
        helpers.reset_registered()


def test_html_from_a_page_or_a_sheet_is_escaped(tmp_path):
    folder = js_dir(tmp_path)
    script = r"""
import { helpersPage } from "./helperpage.js";
import { stockLook } from "./stocklook.js";
import { meetingView } from "./meeting.js";
const nasty = "<script>alert(1)</script>";
const rows = [{
  kind: "inventory", item_name: nasty, quantity_on_hand: "1", quantity_on_order: "0",
  reorder_point: "6", supplier: "Mill", file: "sheet", location: "Back",
}];
const look = stockLook(null, rows, { deskOpen: true, now: 1000, files: [{ path: "sheet", modified: 1000 }] });
const page = helpersPage({
  pageId: "helper-web",
  me: { role: "owner", effective_role: "owner" },
  config: { mode: "demo", helper_skills: [{ id: "site_check", name: "Website" }, { id: "stock_watch", name: "Stock" }] },
  docs: {
    profile: { helpers_on: true },
    helpers: [{ id: "helper-web", name: "web", skills: ["site_check", "stock_watch"] }],
    connections: [],
    helperJobs: [],
  },
  activity: [],
  siteReport: {
    sentence: nasty,
    links: [{ state: "broken", url: nasty }],
    findings: [{ quote: nasty, why: nasty }],
  },
  stockLook: look,
});
if (page.includes("<script>")) throw new Error("page html");
if (!page.includes("&lt;script&gt;")) throw new Error("page escaped");
const view = meetingView({
  docs: { helpers: [{ id: "helper-web", name: "web", skills: ["site_check"], seat: 1 }] },
  meeting: { lines: [{ who: "web", text: nasty }], index: 1, reduced: true, phase: "live" },
  meetingPlaces: { picture: "", fallback: "", alt: "", betty: [], seats: [] },
});
if (view.includes("<script>")) throw new Error("meeting html");
if (!view.includes("&lt;script&gt;")) throw new Error("meeting escaped");
"""
    ran = call_js(folder, script, timeout=40)
    assert ran.returncode == 0, ran.stderr or ran.stdout


def test_a_huge_body_and_the_write_limit_stop_the_route(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path, mode="demo", owner="")
    huge = client.post("/api/helpers/site-edit", headers=headers, json={"action": "list", "path": "x" * 70000})
    assert huge.status_code == 413
    limits.PLAN["write"] = (0, 0.0)
    client.app.state.box.limits.rows.clear()
    try:
        blocked = client.post("/api/helpers/practice-stock", headers=headers, json={"action": "read"})
        assert blocked.status_code == 429
        assert "Too many requests" in blocked.text
    finally:
        limits.PLAN["write"] = (200, 5.0)
        client.app.state.box.limits.rows.clear()
