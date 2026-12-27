"""The demo says it opens no outside site, and a zero-page plan has no word button."""

import outbound
import sitecheck
from tests.bzutil import call_js, js_dir
from tests.test_api import _agree_and_pin, _fresh, _sign_in
from tests.test_helpers_h1 import _approver

PIN = "482913"
ZERO = (
    "The link check uses no AI. Checking the words on 0 pages uses 0 AI jobs, "
    "about 0.05 LCAI each. On 2026-12-15 that was the published fee."
)


def _owner(monkeypatch, tmp_path, mode="demo"):
    client = _fresh(monkeypatch, tmp_path, mode=mode)
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    return client, headers


def test_a_demo_address_is_not_opened(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    sent = []

    def fail_if_connected(*_args, **_kwargs):
        sent.append("out")
        raise AssertionError("demo fetch reached the network")

    monkeypatch.setattr(outbound, "send", fail_if_connected)
    made = client.post("/api/helpers/site-check", headers=headers, json={"url": "https://shop.example/"})
    assert made.status_code == 200, made.text
    body = made.json()
    assert body["sentence"] == "The demo opens no outside site."
    assert body["links"] == []
    assert body["plan"] == ""
    assert body["word_pages"] == 0
    assert body["pages_read"] == 0
    assert "couldn't check" not in made.text
    assert "robots" not in made.text
    assert sent == []
    again = client.post("/api/helpers/site-check", headers=headers, json={
        "url": "https://shop.example/",
        "confirm_words": True,
    })
    assert again.status_code == 200, again.text
    assert again.json()["sentence"] == "The demo opens no outside site."
    assert "ai_job" not in again.json()
    assert sent == []
    approver = _approver(client, headers)
    assert client.post("/api/helpers/site-check", headers=approver, json={"url": "https://shop.example/"}).status_code == 403
    direct = sitecheck.check_site("https://shop.example/", "demo", fetch=fail_if_connected)
    assert direct["sentence"] == sitecheck.DEMO_OUTSIDE
    assert direct["plan"] == ""
    assert sent == []


def test_a_self_hosted_check_still_reads(monkeypatch):
    origin = "http://shop.example"
    seen = []

    def fetch(url, _left):
        seen.append(url)
        if url.endswith("/robots.txt"):
            return {"status": 404, "body": b"", "content_type": "text/plain", "error": "", "final_url": url}
        return {
            "status": 200,
            "body": b"<html><body>Open until 5.</body></html>",
            "content_type": "text/html",
            "error": "",
            "final_url": url,
        }

    report = sitecheck.check_site(origin + "/", "self-hosted", fetch=fetch, now=lambda: 0)
    assert report["pages_read"] >= 1
    assert report["word_pages"] >= 1
    assert "uses no AI" in report["plan"]
    assert "0 pages" not in report["plan"]
    assert seen


def test_the_page_says_why_and_hides_an_empty_word_check(tmp_path):
    folder = js_dir(tmp_path)
    script = r"""
import { helpersPage } from "./helperpage.js";
const docs = {
  profile: { helpers_on: true },
  helpers: [{ id: "helper-web", name: "web", skills: ["site_check"] }],
  connections: [],
  helperJobs: [],
};
const me = { role: "owner", effective_role: "owner" };
const demo = helpersPage({
  pageId: "helper-web",
  me,
  config: { mode: "demo", helper_skills: [{ id: "site_check", name: "Website check" }] },
  docs,
  activity: [],
});
const addressAt = demo.indexOf("Site address");
const checkAt = demo.indexOf("Check links");
const practiceAt = demo.indexOf("Check the practice site");
if (addressAt < 0 || checkAt < 0 || practiceAt < 0) throw new Error("missing");
if (!(addressAt < checkAt && checkAt < practiceAt)) throw new Error("order");
if (practiceAt - checkAt > 180) throw new Error("apart");
if (!demo.includes("The demo opens no outside site.")) throw new Error("reason");
if (demo.indexOf("The demo opens no outside site.") > addressAt) throw new Error("after");
const zero = helpersPage({
  pageId: "helper-web",
  me,
  siteReport: {
    plan: "The link check uses no AI. Checking the words on 0 pages uses 0 AI jobs, about 0.05 LCAI each. On 2026-12-15 that was the published fee.",
    word_pages: 0,
    words_checked: false,
  },
  config: { mode: "self-hosted", helper_skills: [{ id: "site_check", name: "Website check" }] },
  docs,
  activity: [],
});
if (zero.includes("Check the words")) throw new Error("button");
if (!zero.includes("0 pages")) throw new Error("plan");
if (zero.includes("The demo opens no outside site.")) throw new Error("own copy");
const one = helpersPage({
  pageId: "helper-web",
  me,
  siteReport: {
    plan: "The link check uses no AI. Checking the words on 1 pages uses 1 AI jobs, about 0.05 LCAI each.",
    word_pages: 1,
    words_checked: false,
  },
  config: { mode: "self-hosted", helper_skills: [{ id: "site_check", name: "Website check" }] },
  docs,
  activity: [],
});
if (!one.includes("Check the words")) throw new Error("offer");
if (one.includes("Check the practice site")) throw new Error("practice on own copy");
console.log("ok");
"""
    done = call_js(folder, script)
    assert done.returncode == 0, done.stderr or done.stdout
    assert "ok" in done.stdout
