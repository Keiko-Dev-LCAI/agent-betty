"""The post names its limit. A long page keeps its reason. Facts reach the edit."""

import json

import helperdraft
import sitedraft
import socialdraft
import xpost
from tests.bzutil import call_js, js_dir
from tests.test_api import _agree_and_pin, _fresh, _sign_in

PIN = "482913"
HOME = next(row for row in sitedraft.SEED if row[0] == "/")
SAMPLES = [
    "hi",
    "a" * 280,
    "a" * 281,
    "https://example.com/a",
    "see https://example.com/long/path?q=1 now",
    "https://example.com/a.",
    "(https://example.com/a)",
    "example.com",
    "see example.com today",
    "www.example.com",
    "file.txt",
    "a.co",
    "😀",
    "😀😀",
    "👨‍👩‍👧‍👦",
    "日本語",
    "hi\nthere",
    "hi\r\nthere",
    "Rye is $4",
    "",
]


def _owner(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="self-hosted")
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    return client, headers


def _pages():
    return [{"path": HOME[0], "title": HOME[1], "html": HOME[2], "stamp": ""}]


def test_an_x_post_is_counted_and_one_retry_uses_the_reason():
    calls = []

    def ask(messages):
        calls.append(json.dumps(messages))
        if len(calls) == 1:
            return {"parsed": {"text": "a" * 300}}
        return {"parsed": {"text": "Fresh rye this morning."}}

    result = helperdraft.run("post", ask, "rye", name="North Bakery", place="x")
    assert result["ok"] is True
    assert result["text"] == "Fresh rye this morning."
    assert result["key"]
    assert len(calls) == 2
    assert "The post goes on X." in calls[0]
    assert "280" in calls[0]
    assert "A link counts as 23." in calls[0]
    assert xpost.LONG in calls[1]
    assert calls[1].index("Last check:") < calls[1].index("Request:")
    still = []

    def again(messages):
        still.append(messages)
        return {"parsed": {"text": "b" * 281}}

    refused = helperdraft.run("post", again, "rye", place="x")
    assert refused["ok"] is False
    assert refused["sentence"] == xpost.LONG
    assert refused["text"] == "b" * 281
    assert "key" not in refused
    assert len(still) == 2
    assert xpost.fits("a" * 280)
    assert not xpost.fits("a" * 281)
    assert xpost.weighted("https://example.com/a") == 23
    assert xpost.weighted("😀") == 2


def test_a_long_page_keeps_the_reason_and_the_facts():
    visible = ["A" * 15000, "TAILMARKER"]
    messages = helperdraft.edit_messages(
        "our holiday hours", "Home", visible, sitedraft.ONCE,
        facts="we close at 2 PM", name="North Bakery", today="2026-12-31",
    )
    user = messages[1]["content"]
    assert len(user) <= 12000
    assert "TAILMARKER" not in user
    assert "You did not see all of it." in user
    assert user.index(sitedraft.ONCE) < user.index("Page:")
    assert "we close at 2 PM" in user
    assert "North Bakery" in user
    assert "2026-12-31" in user
    short = helperdraft.edit_messages("hours", "Home", ["Open until 5."], "", "rye", "North Bakery", "2026-12-31")
    assert "You did not see all of it." not in short[1]["content"]
    calls = []

    def ask(messages_in):
        calls.append(json.dumps(messages_in))
        if "Pages:" in calls[-1]:
            return {"parsed": {"page": 1, "op": "edit"}}
        return {"parsed": {"op": "replace", "line": 2, "new": "Open until 2. Rye is $9."}}

    result = helperdraft.run(
        "site", ask, "we close at 2", facts="rye bread", name="North Bakery", today="2026-12-31", pages=_pages(),
    )
    assert result["ok"] is True
    assert "$9" in result["marks"]
    assert "2" not in result["marks"]
    assert "2026-12-31" in calls[0]
    assert "North Bakery" in calls[1]
    assert result["note"] == ""


def test_a_text_that_is_too_long_is_not_published(monkeypatch, tmp_path):
    client, headers = _owner(monkeypatch, tmp_path)
    text = "c" * 281
    drafted = client.post(
        "/api/helpers/post-draft",
        headers=headers,
        json={"action": "draft", "place": "x", "text": text, "request": "rye"},
    )
    assert drafted.status_code == 200, drafted.text
    body = drafted.json()
    assert body["ok"] is False
    assert body["sentence"] == xpost.LONG
    assert not body.get("key")
    assert body["published"] is False
    sent = client.post(
        "/api/helpers/post-draft",
        headers=headers,
        json={"action": "publish", "place": "x", "text": text, "key": socialdraft.draft_key("x", text)},
    )
    assert sent.status_code == 200, sent.text
    refused = sent.json()
    assert refused["sentence"] == xpost.LONG
    assert refused["published"] is False


def test_the_field_shows_the_same_count_x_uses(tmp_path):
    folder = js_dir(tmp_path)
    script = (
        "import { postCount, LONG, X_LIMIT } from './xcount.js';\n"
        f"const samples = {json.dumps(SAMPLES)};\n"
        "const rows = samples.map((text) => postCount('x', text));\n"
        "console.log(JSON.stringify({ long: LONG, limit: X_LIMIT, rows, other: postCount('facebook', 'abcd').line }));\n"
    )
    done = call_js(folder, script)
    assert done.returncode == 0, done.stderr or done.stdout
    payload = json.loads(done.stdout)
    assert payload["long"] == xpost.LONG
    assert payload["limit"] == xpost.LIMIT
    assert payload["other"] == "4 of 2000"
    for text, row in zip(SAMPLES, payload["rows"], strict=True):
        parsed = xpost.parse_tweet(text)
        assert row["weighted"] == parsed.weightedLength, text
        assert row["tooLong"] is (parsed.weightedLength > xpost.LIMIT)
    page = r"""
import { helpersPage } from "./helperpage.js";
const base = {
  pageId: "helper-social",
  me: { role: "owner", effective_role: "owner" },
  config: { mode: "demo", helper_skills: [{ id: "social_post", name: "Social post" }] },
  docs: {
    profile: { helpers_on: true },
    helpers: [{ id: "helper-social", name: "social", skills: ["social_post"] }],
    connections: [],
    helperJobs: [],
  },
  activity: [],
  postPlace: "x",
};
const page = helpersPage(base);
if (!page.includes("data-post-count")) throw new Error("count");
if (!page.includes("0 of 280")) throw new Error("zero");
const long = "a".repeat(281);
const over = helpersPage({
  ...base,
  postText: long,
  postDraft: { key: "ab".repeat(32), text: long, place: "x", ok: false, sentence: "" },
});
if (!over.includes("281 of 280")) throw new Error("over");
if (over.includes("helper-post-feed")) throw new Error("published");
console.log("ok");
"""
    showed = call_js(folder, page)
    assert showed.returncode == 0, showed.stderr or showed.stdout
