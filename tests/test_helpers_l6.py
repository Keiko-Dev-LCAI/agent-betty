"""A job button shows that it is working, and a miss says so."""

from pathlib import Path

from tests.bzutil import call_js, js_dir

ROOT = Path(__file__).resolve().parents[1]
MISSED = "The AI did not answer."


def test_a_job_button_shows_that_it_is_working(tmp_path):
    folder = js_dir(tmp_path)
    script = r"""
import { helpersPage } from "./helperpage.js";
import { meetingView } from "./meeting.js";
import { THINKING } from "./aijob.js";
const meetingBase = {
  docs: {
    helpers: [{ id: "helper-web", name: "web", skills: ["site_check"], seat: 1 }],
    meetings: [],
  },
  meeting: { phase: "plan", lines: [], tasks: [], sentence: "" },
};
const idle = meetingView(meetingBase);
if (!idle.includes("Start the staff meeting")) throw new Error("start");
if (!idle.includes('data-action="helper-meet-start"')) throw new Error("press");
const working = meetingView({ ...meetingBase, meetingBusy: true });
if (!working.includes(THINKING)) throw new Error("thinking");
if (!working.includes("disabled")) throw new Error("disabled");
if (working.includes("helper-meet-start")) throw new Error("twice");
const missed = meetingView({
  ...meetingBase,
  meeting: { phase: "plan", lines: [], tasks: [], sentence: "MISSED_SENTENCE" },
});
if (!missed.includes("MISSED_SENTENCE")) throw new Error("miss");
if (!missed.includes("Start the staff meeting")) throw new Error("retry");
const siteBase = {
  pageId: "helper-web",
  me: { role: "owner", effective_role: "owner" },
  config: { mode: "self-hosted", helper_skills: [{ id: "site_check", name: "Website check" }] },
  docs: {
    profile: { helpers_on: true },
    helpers: [{ id: "helper-web", name: "web", skills: ["site_check"] }],
    connections: [],
    helperJobs: [],
  },
  activity: [],
  siteReport: {
    plan: "Checking the words on 1 pages uses 1 AI jobs.",
    words_checked: false,
    word_pages: 1,
  },
};
const offer = helpersPage(siteBase);
if (!offer.includes("Check the words")) throw new Error("words");
const wordsBusy = helpersPage({ ...siteBase, siteWordsBusy: true });
if (!wordsBusy.includes(THINKING)) throw new Error("words thinking");
if (!wordsBusy.includes("disabled")) throw new Error("words disabled");
if (wordsBusy.includes("helper-site-words")) throw new Error("words twice");
console.log("ok");
""".replace("MISSED_SENTENCE", MISSED)
    done = call_js(folder, script)
    assert done.returncode == 0, done.stderr or done.stdout
    assert "ok" in done.stdout
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    start = app.split("async function startMeeting()", 1)[1].split("\nasync function ", 1)[0]
    assert start.index("S.meetingBusy = true") < start.index("render()") < start.index("runMeeting()")
    run = app.split("async function runMeeting()", 1)[1].split("\nasync function ", 1)[0]
    assert MISSED in run
    words = app.split("async function checkSiteNow", 1)[1].split("\nasync function ", 1)[0]
    assert words.index("S.siteWordsBusy = true") < words.index("await call(")
    assert MISSED in words
