"""The word check runs in the background on the pages already priced."""

import sqlite3
import threading
import time

import outbound
import sitecheck
from tests.bzutil import call_js, js_dir
from tests.test_api import _agree_and_pin, _fresh, _sign_in

PIN = "482913"
MARK = "page-mark-4419"
URL = "http://shop.example/"


def _ok(body, content_type="text/html", status=200):
    return {
        "status": status,
        "body": body if isinstance(body, bytes) else body.encode(),
        "content_type": content_type,
    }


def _pages():
    home = f"<html><body>Open until 5. {MARK}<a href=\"/hours\">Hours</a></body></html>"
    hours = "<html><body>Closed on Sunday.</body></html>"
    return {
        "http://shop.example/robots.txt": _ok("", "text/plain", status=404),
        "http://shop.example/sitemap.xml": _ok("", "text/xml", status=404),
        "http://shop.example/": _ok(home),
        "http://shop.example/hours": _ok(hours),
    }


def _install(monkeypatch, pages):
    sent = []

    def fake_send(_method, url, **_kwargs):
        sent.append(url)
        row = pages.get(url)
        if row is None:
            raise outbound.OutboundError(outbound.PUBLIC)

        class Response:
            def __init__(self):
                self.status_code = row["status"]
                self.content = row["body"]
                self.headers = {"content-type": row["content_type"]}
                self.url = url

        return Response()

    monkeypatch.setattr(outbound, "send", fake_send)
    return sent


def _tester_jobs(tmp_path, wallet):
    con = sqlite3.connect(tmp_path / "agentbetty.db")
    row = con.execute(
        "SELECT COALESCE(SUM(n), 0) FROM tester_jobs WHERE wallet=?",
        (wallet.lower(),),
    ).fetchone()
    con.close()
    return int(row[0])


def _poll(client, headers, job):
    last = None
    for _ in range(100):
        last = client.get(f"/api/ai-jobs/{job}", headers=headers)
        assert last.status_code == 200, last.text
        if last.json().get("status") in {"done", "failed"}:
            return last.json()
        time.sleep(0.02)
    raise AssertionError(last.text if last else "still waiting")


def test_stop_is_checked_before_the_next_page_is_paid():
    paid = []

    def pay():
        paid.append(1)
        return ""

    def stop():
        return len(paid) > 0

    report = sitecheck.run_word_check(
        [{"url": "http://shop.example/", "text": "Open until 5."}, {"url": "http://shop.example/hours", "text": "Closed on Sunday."}],
        "Open until 6.",
        "North Shop",
        "2026-12-25",
        lambda *_args: [{"quote": "Open until 5.", "why": "The hours disagree."}],
        stop,
        pay,
        None,
    )
    assert paid == [1]
    assert report["pages_done"] == 1
    assert report["pages_total"] == 2
    assert report["pages_used"] == 1
    assert report["stopped"] is True
    assert report["words_checked"] is False
    assert report["words"] == "Checked 1 of 2 pages."
    assert report["findings"][0]["quote"] == "Open until 5."
    second = sitecheck.run_word_check(
        [{"url": "http://shop.example/", "text": "Open until 5."}, {"url": "http://shop.example/hours", "text": "Closed on Sunday."}],
        "Open until 6.",
        "North Shop",
        "2026-12-25",
        lambda text, *_args: [{"quote": "Closed on Sunday.", "why": "Sunday."}] if "Sunday" in text else [],
        lambda: False,
        pay,
        None,
        start=report["pages_done"],
        prior=report["findings"],
        used_already=report["pages_used"],
    )
    assert paid == [1, 1]
    assert second["pages_done"] == 2
    assert second["words_checked"] is True
    assert second["words"] == "Checked the words on 2 pages."
    assert [row["quote"] for row in second["findings"]] == ["Open until 5.", "Closed on Sunday."]


def test_the_word_check_does_not_reread_or_charge_the_next_page(monkeypatch, tmp_path):
    import server

    client = _fresh(monkeypatch, tmp_path, mode="self-hosted", key="local")
    account, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    sent = _install(monkeypatch, _pages())
    started = threading.Event()
    release = threading.Event()
    asked = []

    def ask(text, _facts, _profile, _today):
        asked.append(text[:80])
        if len(asked) == 1:
            started.set()
            release.wait(3)
        return [{"quote": "Open until 5.", "why": "The hours disagree."}]

    monkeypatch.setattr(server, "_site_words", lambda _box, _wallet: ask)
    try:
        made = client.post("/api/helpers/site-check", headers=headers, json={"url": URL})
        assert made.status_code == 200, made.text
        assert "pages" not in made.json()
        assert MARK not in made.text
        fetched = len(sent)
        assert fetched > 0
        before = _tester_jobs(tmp_path, account.address)
        began = time.monotonic()
        confirmed = client.post("/api/helpers/site-check", headers=headers, json={
            "url": URL,
            "confirm_words": True,
            "facts": "Open until 6.",
            "profile": "North Shop",
            "today": "2026-12-25",
        })
        assert time.monotonic() - began < 1
        assert confirmed.status_code == 200, confirmed.text
        body = confirmed.json()
        assert body["ai_job"]
        assert body["words_checked"] is False
        assert MARK not in confirmed.text
        assert len(sent) == fetched
        for _ in range(50):
            if started.is_set():
                break
            time.sleep(0.02)
        assert started.is_set()
        again = client.post("/api/helpers/site-check", headers=headers, json={
            "url": URL,
            "confirm_words": True,
            "facts": "Open until 6.",
            "profile": "North Shop",
            "today": "2026-12-25",
        })
        assert again.status_code == 200, again.text
        assert again.json()["ai_job"] == body["ai_job"]
        assert len(asked) == 1
        assert len(sent) == fetched
        stopped = client.post("/api/helpers/site-words/stop", headers=headers, json={"job": body["ai_job"]})
        assert stopped.status_code == 200, stopped.text
        release.set()
        row = _poll(client, headers, body["ai_job"])
        assert row["status"] == "done"
        result = row["result"]
        assert result["words"] == "Checked 1 of 2 pages."
        assert result["pages_done"] == 1
        assert result["pages_total"] == 2
        assert MARK not in str(result)
        assert len(asked) == 1
        assert _tester_jobs(tmp_path, account.address) == before
        repeat = client.post("/api/helpers/site-check", headers=headers, json={
            "url": URL,
            "confirm_words": True,
        })
        assert repeat.status_code == 200, repeat.text
        resumed = repeat.json()
        assert resumed.get("ai_job") and resumed["ai_job"] != body["ai_job"]
        assert resumed["words_checked"] is False
        assert len(sent) == fetched
        assert MARK not in repeat.text
        row2 = _poll(client, headers, resumed["ai_job"])
        assert row2["status"] == "done"
        result2 = row2["result"]
        assert result2["words_checked"] is True
        assert result2["pages_done"] == 2
        assert any(item.get("quote") == "Open until 5." for item in result2["findings"])
        assert asked[0].startswith("Open until 5.")
        assert "Closed on Sunday." in asked[1]
        assert len(asked) == 2
        assert _tester_jobs(tmp_path, account.address) == before
        frozen = client.post("/api/helpers/site-check", headers=headers, json={
            "url": URL,
            "confirm_words": True,
        })
        assert frozen.status_code == 200, frozen.text
        assert "ai_job" not in frozen.json()
        assert frozen.json()["words_checked"] is True
        assert len(asked) == 2
        assert len(sent) == fetched
        assert MARK not in frozen.text
    finally:
        release.set()


def test_words_without_a_priced_check_do_not_read_the_site(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, key="local")
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    sent = _install(monkeypatch, _pages())
    made = client.post("/api/helpers/site-check", headers=headers, json={
        "url": URL,
        "confirm_words": True,
        "facts": "Open until 6.",
    })
    assert made.status_code == 200, made.text
    assert made.json()["words"] == "The word check was not run."
    assert sent == []
    assert MARK not in made.text


def test_the_page_shows_progress_and_a_stop_button(tmp_path):
    folder = js_dir(tmp_path)
    script = r"""
import { helpersPage } from "./helperpage.js";
const running = helpersPage({
  pageId: "helper-web",
  me: { role: "owner", effective_role: "owner" },
  siteReport: {
    plan: "The link check uses no AI. Checking the words on 2 pages uses 2 AI jobs, about 0.05 LCAI each.",
    words: "Checked 1 of 2 pages.",
    word_job: "aj-0123456789abcdef",
    words_checked: false,
    findings: [{ quote: "<b>Open until 5</b>", why: "old" }],
  },
  config: { mode: "self-hosted", helper_skills: [{ id: "site_check", name: "Website check" }] },
  docs: {
    profile: { helpers_on: true },
    helpers: [{ id: "helper-web", name: "web", skills: ["site_check"] }],
    connections: [],
    helperJobs: [],
  },
  activity: [],
});
if (!running.includes("Stop")) throw new Error("stop");
if (!running.includes('data-action="helper-site-stop"')) throw new Error("action");
if (running.includes("Check the words")) throw new Error("again");
if (running.includes("onclick")) throw new Error("inline");
if (!running.includes("&lt;b&gt;")) throw new Error("escaped");
if (running.includes("Connect X") || running.includes("WordPress")) throw new Error("connect");
const idle = helpersPage({
  pageId: "helper-web",
  me: { role: "owner", effective_role: "owner" },
  siteReport: {
    plan: "The link check uses no AI. Checking the words on 2 pages uses 2 AI jobs, about 0.05 LCAI each.",
    words_checked: false,
  },
  config: { mode: "self-hosted", helper_skills: [{ id: "site_check", name: "Website check" }] },
  docs: {
    profile: { helpers_on: true },
    helpers: [{ id: "helper-web", name: "web", skills: ["site_check"] }],
    connections: [],
    helperJobs: [],
  },
  activity: [],
});
if (!idle.includes("Check the words")) throw new Error("offer");
if (idle.includes(">Stop<")) throw new Error("idle stop");
console.log("ok");
"""
    done = call_js(folder, script)
    assert done.returncode == 0, done.stderr or done.stdout
    assert "ok" in done.stdout
