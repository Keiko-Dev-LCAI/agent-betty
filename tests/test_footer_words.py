"""The shared footer says each plain word once, and the tree names nobody."""

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.bzutil import call_js, js_dir

ROOT = Path(__file__).resolve().parents[1]


def test_footer_says_each_plain_word_once(tmp_path):
    # The old footer offered "Get Lightchain coins" on the demo, in the same tab, without naming the bridge.
    folder = js_dir(tmp_path)
    script = r"""
import { footerHTML } from "./footer.js";
import { say } from "./words.js";
import { renderScreen } from "./view.js";

function visible(html) {
  return html
    .replace(/<span class="word-help"[^>]*>[\s\S]*?<\/span>/g, "")
    .replace(/<button[\s\S]*?<\/button>/g, "")
    .replace(/<[^>]+>/g, " ")
    .replace(/&#39;/g, "'")
    .replace(/\s+/g, " ")
    .trim();
}
function count(text, needle) {
  let n = 0;
  let from = 0;
  while (true) {
    const at = text.indexOf(needle, from);
    if (at < 0) return n;
    n += 1;
    from = at + needle.length;
  }
}
const foot = visible(footerHTML(""));
if (count(foot, "Lightchain coins") !== 1) throw new Error("coins " + foot);
if (!foot.includes("Get Lightchain coins on the Lightchain bridge")) throw new Error("link " + foot);
const raw = footerHTML("");
if (!raw.includes("https://bridge.lightchain.ai")) throw new Error("bridge");
if (!raw.includes('target="_blank"') || !raw.includes('rel="noopener"')) throw new Error("tab");
if (!raw.includes('data-action="open-notice"')) throw new Error("terms");
if ((raw.match(/Lightchain coins/g) || []).length !== 1) throw new Error("label");
const demoFoot = footerHTML("", { demo: true });
if (demoFoot.includes("bridge.lightchain.ai") || demoFoot.includes("Get Lightchain coins")) throw new Error("demo coins");

const badge = visible(say("Live on AIVM"));
if (badge !== "Live on Lightchain's computer") throw new Error("badge " + badge);
if (count(badge, "Lightchain") !== 1) throw new Error("lightchain " + badge);

const dba = visible(say("DBA"));
if (dba !== "trading name (DBA)") throw new Error("dba " + dba);
const anchor = visible(say("Anchor on Lightchain"));
if (anchor !== "receipt proof on Lightchain") throw new Error("anchor " + anchor);

const state = {
  screen: "app",
  page: "logins",
  today: "2026-08-19",
  activity: [],
  config: { mode: "self-hosted", ai_mode: "live", features: [], stay_hours: 4 },
  me: { effective_role: "owner", role: "owner", status: "active", pay_lead_days: 2 },
  docs: { bills: [], vendors: [], logins: [], profile: { legal_name: "Moss Kiln" } },
  loginPolicies: [],
  toasts: [],
  terms: [],
  messages: [],
  messageThread: "team",
  alertRows: [],
};
const desk = visible(renderScreen(state));
if (count(desk, "Betty's AI runs on Lightchain.") !== 1) throw new Error("top " + desk);
if (desk.includes("Lightchain's computer")) throw new Error("old aivm");
if (desk.includes("Lightchain Lightchain")) throw new Error("doubled");
if (count(desk, "Lightchain coins") !== 1) throw new Error("desk coins " + desk);

const landing = visible(renderScreen({
  screen: "landing",
  config: { mode: "demo", ai_mode: "live", demo_ends_on: "2026-08-19", stay_hours: 4 },
  terms: [],
}));
if (!landing.includes("Demo hosting ends on: 2026-08-19")) throw new Error("ends " + landing);
if (landing.includes("Get Lightchain coins") || landing.includes("bridge.lightchain.ai")) throw new Error("demo coins");
if (!landing.includes("Betty's answers come from a real AI, and it can be wrong.")) throw new Error("ai");
if (landing.includes("This copy uses a real AI")) throw new Error("old ai");
if (!landing.includes("Saved logins open only with your sign-in")) throw new Error("logins");
if (landing.includes("hosting by")) throw new Error("named");
process.stdout.write("ok");
"""
    done = call_js(folder, script)
    assert done.returncode == 0, done.stderr or done.stdout
    assert done.stdout.strip() == "ok"
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    assert 'say("DBA / trading name")' not in view
    assert 'say("Live on Lightchain AIVM")' not in view
    assert 'say("Anchor receipts on Lightchain")' not in view
    # "Live on Lightchain's computer" did not say whose AI. The top bar says that in plain words.
    assert 'say("Live on AIVM")' not in view
    assert "Betty's AI runs on Lightchain." in view
    assert 'say("Anchor on Lightchain")' not in view
    assert "Receipt stamp" in view


def _private_names():
    """The names that must not be in the code are never written in the code. They wait in the maker's own file."""
    place = Path(os.environ.get("AB_NAMES_FILE") or Path.home() / ".config" / "pii-guard" / "names")
    if not place.is_file():
        return []
    return [line.strip().lower() for line in place.read_text(encoding="utf-8").splitlines() if line.strip()]


def _joined(text):
    """A word cut into quoted pieces reads as the whole word."""
    return re.sub(r"""["']\s*\+\s*["']""", "", text.lower())


def test_a_word_in_pieces_is_put_together():
    assert "samplename" in _joined("""x = "sam" + 'ple' + "Name" """)


def test_the_tree_names_nobody():
    needles = _private_names()
    if not needles:
        pytest.skip("not run: this computer has no file of private names")
    git = shutil.which("git")
    listed = subprocess.run([git, "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=ROOT, capture_output=True, check=True)
    hits = []
    for name in listed.stdout.decode("utf-8").split("\0"):
        path = ROOT / name
        if not name or not path.is_file():
            continue
        try:
            text = _joined(path.read_text(encoding="utf-8"))
        except UnicodeError:
            text = ""
        if any(needle in name.lower() or needle in text for needle in needles):
            hits.append(name)
    assert not hits, hits
