"""The page is shown to the model as numbered lines, so an edit always lands on words that are there."""

import json
import time

import httpx

import helperdraft
import outbound
import sitedraft
from tests.bzutil import call_js, js_dir
from tests.test_api import _agree_and_pin, _fresh, _sign_in

PIN = "482913"
PAGE = (
    "<!-- wp:heading --><h2>Visit &amp; find us</h2><!-- /wp:heading -->"
    "<ul><li>Mon to Fri: <strong>7</strong> to 5</li><li>Parking</li></ul>"
    "<p title=\"Parking\">Ring the bell > wait.</p><script>var x = '<p>no</p>';</script>"
)


def _asks(*answers):
    left = list(answers)
    seen = []

    def ask(messages):
        seen.append(messages)
        return {"parsed": left.pop(0)}

    return ask, seen


def _pages():
    return [{"path": row[0], "title": row[1], "html": row[2]} for row in sitedraft.SEED]


def test_every_line_the_model_can_name_can_be_changed():
    pages = [PAGE] + [row[2] for row in sitedraft.SEED]
    for page in pages:
        lines = sitedraft.page_lines(page)
        assert lines
        for line in lines:
            assert page.count(line) == 1
            made = sitedraft.prepare(page, "replace", line, "New words here", "")
            assert made["ok"] is True or "[" in line, (line, made)
    assert "no" not in " ".join(sitedraft.page_lines(PAGE)).split()
    assert "Parking" not in sitedraft.page_lines(PAGE)


def test_a_character_written_as_a_code_is_found_and_shown_plain():
    lines = sitedraft.page_lines(PAGE)
    ask, seen = _asks({"page": 1, "op": "edit"}, {"op": "replace", "line": 1, "new": "Visit & call us"})
    result = helperdraft.run("site", ask, "say call us", pages=[{"path": "/v", "title": "Visit", "html": PAGE}])
    assert lines[0] == "Visit &amp; find us"
    assert "1. Visit & find us" in seen[1][1]["content"]
    assert result["ok"] is True
    assert result["old_words"] == "Visit & find us"
    assert "<h2>Visit &amp; call us</h2>" in result["page"]
    again = sitedraft.prepare(PAGE, "replace", result["old_words"], result["new_words"], "")
    assert again["mark"] == result["mark"]


def test_an_added_line_keeps_every_line_of_the_page():
    ask, _seen = _asks(
        {"page": 2, "op": "edit"},
        {"op": "add_after", "line": 2, "new": "On December 31 we close at 2 PM."},
    )
    result = helperdraft.run("site", ask, "we close at 2 PM on December 31", pages=_pages())
    assert result["ok"] is True
    assert result["path"] == "/hours"
    before = sitedraft.page_lines(sitedraft.SEED[1][2])
    after = sitedraft.page_lines(result["page"])
    assert [line for line in after if line in before] == before
    assert "On December 31 we close at 2 PM." in after


def test_a_refusal_that_says_paste_brings_the_text():
    menu = next(row[2] for row in sitedraft.SEED if row[0] == "/menu")
    refused = sitedraft.prepare(menu, "replace", "Soup and bread", "Soup and rolls", "")
    assert refused["sentence"] == sitedraft.PASTE
    assert refused["new_words"] == "Soup and rolls"
    assert refused["page"] == ""


def test_a_new_page_can_be_published_with_the_words_that_were_shown():
    ask, seen = _asks({"page": 1, "op": "post"}, {"title": "Holiday hours", "new": "We close early.\n\nSee you soon."})
    result = helperdraft.run("site", ask, "make a page about the holiday", pages=_pages())
    assert len(seen) == 2
    assert result["ok"] is True
    assert result["op"] == "post"
    again = sitedraft.prepare("", "post", "", result["new_words"], result["title"])
    assert again["mark"] == result["mark"]
    assert sitedraft.published_words(again["page"], result["new_words"])


def _wordpress(monkeypatch):
    calls = []
    rows = {
        "pages": [{"id": 7, "title": {"raw": "Visit"}, "content": {"raw": PAGE}, "link": "https://shop.example/visit"}],
        "posts": [],
    }

    def send(method, url, **_kwargs):
        calls.append((method, str(url)))
        path = str(url).split("/wp-json/wp/v2/", 1)[1]
        if "?context=edit&per_page" in path:
            return httpx.Response(200, json=rows[path.split("?")[0]])
        return httpx.Response(200, json=rows["pages"][0])

    monkeypatch.setattr(outbound, "send", send)
    return calls


def test_a_connected_site_is_read_and_a_draft_is_written_for_it(monkeypatch, tmp_path):
    import server

    client = _fresh(monkeypatch, tmp_path, mode="self-hosted")
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    calls = _wordpress(monkeypatch)
    answers = [{"page": 1, "op": "edit"}, {"op": "add_after", "line": 1, "new": "We close at 2 PM on December 31."}]
    monkeypatch.setattr(server, "draft_model", lambda _box, _wallet, _messages: {"parsed": answers.pop(0)})
    secret = "abcd efgh ijkl mnop"  # noqa: S105  this stand-in is not a credential
    body = {"action": "write", "site": "https://shop.example", "user": "editor", "secret": secret}
    empty = client.post("/api/helpers/site-live", headers=headers, json={**body, "change": " "})
    assert empty.json()["sentence"] == helperdraft.NEED_CHANGE
    made = client.post("/api/helpers/site-live", headers=headers, json={**body, "change": "we close at 2 PM on December 31"})
    assert made.status_code == 200, made.text
    for _ in range(200):
        done = client.get(f"/api/ai-jobs/{made.json()['ai_job']}", headers=headers).json()
        if done.get("status") in {"done", "failed"}:
            break
        time.sleep(0.02)
    result = done["result"]
    assert result["ok"] is True, done
    assert result["page_id"] == 7
    assert result["op"] == "add_after"
    assert result["prior"] == PAGE
    assert result["base"] == sitedraft.mark_of(PAGE)
    assert result["published"] is False
    assert secret not in json.dumps(done)
    assert all(method == "GET" for method, _url in calls)
    hand = client.post("/api/helpers/site-live", headers=headers, json={
        **body, "action": "draft", "page_id": 7, "kind": "page", "op": result["op"],
        "old": result["old_words"], "new": result["new_words"],
    }).json()
    assert hand["mark"] == result["mark"]


def test_the_review_names_an_added_line_and_a_saved_draft_can_be_opened(tmp_path):
    folder = js_dir(tmp_path)
    script = r"""
import { copyLines, helpersPage } from "./helperpage.js";
const draft = { ok: true, mark: "a".repeat(64), op: "add_after", title: "Hours", path: "/hours", old_words: "Open until 5.", new_words: "Closed May 1." };
const base = {
  pageId: "helper-web",
  me: { role: "owner", effective_role: "owner" },
  config: { mode: "demo", helper_skills: [{ id: "site_update", name: "Website change" }] },
  docs: {
    profile: { helpers_on: true },
    helpers: [{ id: "helper-web", name: "web", skills: ["site_update"] }],
    connections: [],
    helperJobs: [
      { id: "job-1", helper_id: "helper-web", state: "draft", op: "add_after", draft: "Closed May 1.", request: "Website change" },
      { id: "job-2", helper_id: "helper-web", state: "published", op: "replace", draft: "Gone already", request: "Website change" },
    ],
  },
  activity: [],
};
const added = helpersPage({ ...base, siteDraft: draft });
if (!added.includes("Under this line") || added.includes("<b>Old</b>")) throw new Error("added");
if (!added.includes('data-action="helper-job-open" data-id="job-1"')) throw new Error("open");
if (added.includes("Gone already")) throw new Error("published waits");
if (copyLines(draft) !== "/hours\nUnder this line\nOpen until 5.\nAdd\nClosed May 1.") throw new Error("copy");
const changed = helpersPage({ ...base, siteDraft: { ...draft, op: "replace" } });
if (!changed.includes("<b>Old</b>")) throw new Error("old");
const paste = helpersPage({ ...base, siteDraft: { ok: false, sentence: "paste", new_words: "Soup and rolls", mark: "" } });
if (!paste.includes("Soup and rolls</textarea>")) throw new Error("paste");
console.log("ok");
"""
    done = call_js(folder, script)
    assert done.returncode == 0, done.stderr or done.stdout


def test_the_draft_buttons_do_not_pass_the_click_as_a_saved_draft():
    from pathlib import Path

    app = (Path(__file__).resolve().parents[1] / "static/js/app.js").read_text(encoding="utf-8")
    assert '"helper-site-draft": guard((el) => makeSiteDraft(el))' in app
    assert '"helper-post-draft": guard((el) => makePostDraft(el))' in app
