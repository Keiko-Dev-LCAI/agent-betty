"""The Helpers page reads the one registry and the one picture list."""

from helpers import known, templates
from tests.bzutil import call_js, js_dir


def test_three_ready_helpers_use_real_skills():
    rows = templates()
    assert [row["name"] for row in rows] == ["web", "social", "inventory"]
    for row in rows:
        assert row["skills"]
        for skill_id in row["skills"]:
            assert known(skill_id)


def test_helpers_page_switch_cards_and_letter_badge(tmp_path):
    folder = js_dir(tmp_path)
    script = r"""
import { helpersOn, helpersPage, pictureFor, helperMorning } from "./helperpage.js";
import { codePlain } from "./words.js";
const off = helpersPage({
  me: { role: "owner", effective_role: "owner" },
  config: { mode: "self-hosted" },
  docs: { profile: {}, helpers: [], connections: [], helperJobs: [] },
});
if (!off.includes("Helpers are off")) throw new Error("switch off");
if (off.includes("Add a helper")) throw new Error("add while off");
if (helpersOn({}, "demo") !== true) throw new Error("demo on");
if (helpersOn({ helpers_on: false }, "demo") !== false) throw new Error("explicit off");
if (helpersOn({ helpers_on: true }, "self-hosted") !== true) throw new Error("explicit on");
const html = helpersPage({
  me: { role: "owner", effective_role: "owner" },
  helperOffer: true,
  config: {
    mode: "demo",
    helper_templates: [
      { name: "web", job: "Watch the website and draft changes.", skills: ["site_check", "site_update"] },
      { name: "social", job: "Draft posts.", skills: ["social_post"] },
      { name: "inventory", job: "Watch stock and draft reorders.", skills: ["stock_watch"] },
    ],
    helper_skills: [
      { id: "site_check", name: "Website check" },
      { id: "desk_question", name: "Desk question" },
    ],
  },
  docs: {
    profile: {},
    helpers: [
      { id: "helper-web", name: "web", job: "Watch the website", skills: ["site_check", "site_update"] },
      { id: "helper-note", name: "notes", job: "Answer a question", skills: ["desk_question"] },
    ],
    connections: [],
    helperJobs: [{ id: "job-1", helper_id: "helper-web", state: "waiting", request: "Put the hours up", job_id: "12345" }],
  },
  activity: [],
});
if (!html.includes("web.betty")) throw new Error("name");
if (!html.includes("notes.betty")) throw new Error("letter helper");
if (!html.includes("helper-letter")) throw new Error("badge");
if (!html.includes("/brand/helpers/badge-web.png")) throw new Error("picture");
if (!html.includes("Something else")) throw new Error("ask");
if (!html.includes("Add a helper") && !html.includes("helper-add-template")) throw new Error("offer");
if (!html.includes('href="#/dashboard">Home</a>')) throw new Error("home");
if (pictureFor(["social_post"]) !== "/brand/helpers/badge-social.png") throw new Error("social art");
if (pictureFor(["desk_question"]) !== "") throw new Error("no art");
const morning = helperMorning({
  helpers: [{ id: "helper-web", name: "web" }],
  helperJobs: [{ helper_id: "helper-web", state: "draft" }],
});
if (morning.length !== 1 || !morning[0].title.includes("web.betty")) throw new Error("morning");
const detail = helpersPage({
  pageId: "helper-web",
  me: { role: "owner", effective_role: "owner" },
  config: {
    mode: "demo",
    helper_skills: [{ id: "site_check", name: "Website check" }, { id: "site_update", name: "Website change" }],
  },
  docs: {
    profile: { timezone: "UTC" },
    helpers: [{ id: "helper-web", name: "web", job: "Watch the website", skills: ["site_check"], facts: "Open at 9" }],
    connections: [{ id: "connection-site", name: "The shop site" }],
    helperJobs: [{ id: "job-1", helper_id: "helper-web", state: "waiting", draft: "<script>no</script>", job_id: "12345" }],
  },
  activity: [{ action: "helper_add", target: "helper-web", ts: "2026-12-25T11:00:00Z" }],
});
if (!detail.includes("Website check")) throw new Error("skill");
if (!detail.includes("&lt;script&gt;")) throw new Error("escaped");
if (detail.includes("<script>")) throw new Error("raw html");
if (!detail.includes("Job 12345")) throw new Error("job");
if (!detail.includes("Back")) throw new Error("back");
if (codePlain("helper_add") !== "Helper added") throw new Error("log word");
const stranger = helpersPage({ me: { role: "approver", effective_role: "approver" }, docs: {} });
if (!stranger.includes("The Owner keeps helpers.")) throw new Error("owner");
console.log("ok");
"""
    done = call_js(folder, script)
    assert done.returncode == 0, done.stderr or done.stdout
    assert "ok" in done.stdout
