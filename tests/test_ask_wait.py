"""Ask says it is working from the first second, and a reload can still collect the answer."""

from pathlib import Path

from tests.bzutil import call_js, js_dir

ROOT = Path(__file__).resolve().parents[1]


def test_ask_shows_the_wait_and_keeps_the_job(tmp_path):
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    send = app.split("async function sendAsk", 1)[1].split("async function resumeAsk", 1)[0]
    assert send.index("showThinking(STILL_WORKING)") < send.index("ensureLinkFeeds()")
    assert "rememberAskJob(sessionStorage, posted.ai_job, question)" in send
    assert "storeAskAnswer(saved, question, docs)" in send
    sync = app.split("function syncHash()", 1)[1].split("S.lastPage = S.page;", 1)[0]
    assert "askHistory = []" not in sync
    unlock = app.split("async function unlock", 1)[1].split("function teamShareSig", 1)[0]
    assert "resumeAsk()" in unlock
    folder = js_dir(tmp_path)
    script = r"""
import { THINKING, thinkingElapsed } from "./aijob.js";
import { forgetAskJob, readAskJob, rememberAskJob } from "./ask-outcome.js";
import { renderScreen } from "./view.js";

if (THINKING !== "Betty is working. This can take about half a minute.") throw new Error("sentence");
if (thinkingElapsed(0, 0) !== 0) throw new Error("start");
if (thinkingElapsed(0, 999) !== 0) throw new Error("first second");
if (thinkingElapsed(0, 1000) !== 1) throw new Error("one");
if (thinkingElapsed(0, 10000) !== 10) throw new Error("ten");
if (thinkingElapsed(5, 4) !== 0) throw new Error("back");

const memory = () => {
  const data = new Map();
  return {
    getItem: (key) => (data.has(key) ? data.get(key) : null),
    setItem: (key, value) => data.set(key, String(value)),
    removeItem: (key) => data.delete(key),
  };
};
const storage = memory();
if (rememberAskJob(storage, "not-a-job", "Which bills are due this week?")) throw new Error("bad id");
if (readAskJob(storage)) throw new Error("stored bad");
if (!rememberAskJob(storage, "aj-0123456789abcdef", "Which bills are due this week?")) throw new Error("save");
const pending = readAskJob(storage);
if (!pending || pending.job !== "aj-0123456789abcdef") throw new Error("job");
if (pending.question !== "Which bills are due this week?") throw new Error("question");
forgetAskJob(storage);
if (readAskJob(storage)) throw new Error("cleared");

const state = {
  screen: "app",
  page: "bills",
  askOpen: true,
  aiThinking: THINKING,
  aiElapsed: 0,
  config: { mode: "demo", ai_mode: "mock" },
  me: { effective_role: "owner", role: "owner", status: "active" },
  docs: { bills: [], vendors: [], profile: { legal_name: "Sample Bakery" } },
  askHistory: [{ role: "you", text: "Which bills are due this week?" }],
};
const html = renderScreen(state);
if (!html.includes("Betty is working. This can take about half a minute.")) throw new Error("working");
if (!html.includes("(0s)")) throw new Error("zero");
if (!html.includes('data-action="ai-cancel"')) throw new Error("cancel");
if (!html.includes("Which bills are due this week?")) throw new Error("question");
const later = renderScreen({ ...state, page: "vendors", aiElapsed: 10 });
if (!later.includes("(10s)")) throw new Error("moved");
if (!later.includes("Which bills are due this week?")) throw new Error("left the page");
process.stdout.write("ok");
"""
    ran = call_js(folder, script)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"
