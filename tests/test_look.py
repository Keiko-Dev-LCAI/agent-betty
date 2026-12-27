"""One demo line on a page, phone controls that stay inside, and a named person in a hurry."""

from pathlib import Path

from tests.bzutil import call_js, js_dir

ROOT = Path(__file__).resolve().parents[1]
LINE = "Demo: use made-up details only."


def _view():
    return (ROOT / "static/js/view.js").read_text(encoding="utf-8")


def _fn(source, name):
    marker = f"function {name}("
    start = source.index(marker)
    nxt = source.find("\nfunction ", start + len(marker))
    return source[start:nxt if nxt != -1 else len(source)]


def test_the_demo_line_is_once_and_the_phone_controls_stay_inside(tmp_path):
    view = _view()
    screen = _fn(view, "renderScreen")
    shell = _fn(view, "shell")
    assert "resetMadeUpLine()" in screen
    assert "resetMadeUpLine()" in shell
    soon = next(line for line in view.splitlines() if "paper-filter-soon" in line)
    hard = next(line for line in view.splitlines() if "paper-filter-hard" in line)
    assert 'class="check"' in soon
    assert 'class="check"' in hard
    intake = _fn(view, "intakeBar")
    assert "intake-actions" in intake
    assert "madeUpLine(s)" in intake
    css = (ROOT / "static/css/app.css").read_text(encoding="utf-8")
    clip = css.split('label.btn input[type="file"]', 1)[1].split("}", 1)[0]
    assert "position: absolute" in clip
    assert "min-width: 0" in clip
    phone = css.split("@media (max-width: 760px)", 1)[1]
    assert "min-width: 44px" in phone
    assert phone.index("min-width: 44px") < phone.index('.check input, input[type="checkbox"]')
    boxes = phone.split('.check input, input[type="checkbox"], input[type="radio"]', 1)[1].split("}", 1)[0]
    assert "1.15rem" in boxes
    assert "44px" not in boxes
    folder = js_dir(tmp_path)
    script = r"""
import { renderScreen } from "./view.js";
import { madeUpLine, resetMadeUpLine } from "./format.js";
const demo = { config: { mode: "demo" } };
resetMadeUpLine();
const first = madeUpLine(demo);
const second = madeUpLine(demo);
if (!first.includes("Demo: use made-up details only.")) throw new Error("missing");
if (second !== "") throw new Error("twice");
resetMadeUpLine();
if (!madeUpLine(demo).includes("Demo: use made-up details only.")) throw new Error("not reset");
if (madeUpLine({ config: { mode: "self-hosted" } }) !== "") throw new Error("hosted");
const state = {
  screen: "app",
  page: "bills",
  askOpen: true,
  config: { mode: "demo", ai_mode: "mock" },
  me: { effective_role: "owner", role: "owner", status: "active" },
  docs: { bills: [], vendors: [], drafts: [], profile: { legal_name: "Sample Bakery" } },
};
const html = renderScreen(state);
const shown = html.split("Demo: use made-up details only.").length - 1;
if (shown !== 1) throw new Error("bills " + shown);
const papers = renderScreen({ ...state, page: "papers", askOpen: false, drawers: [] });
if (!papers.includes('id="paper-filter-soon"')) throw new Error("soon");
if (!papers.includes('class="check"><input id="paper-filter-soon"')) throw new Error("soon box");
if (!papers.includes('class="check"><input id="paper-filter-hard"')) throw new Error("hard box");
process.stdout.write("ok");
"""
    ran = call_js(folder, script)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"


def test_a_hurry_person_is_a_name_or_you(tmp_path):
    view = _view()
    page = _fn(view, "hurryPage")
    looks = _fn(view, "hurryLooks")
    assert "hurryPersonName(" in page
    assert "hurryPersonName(" in looks
    assert "shortWallet(person.wallet" not in page
    assert "shortWallet(row.wallet" not in looks
    folder = js_dir(tmp_path)
    script = r"""
import { renderScreen } from "./view.js";
const named = "0x" + "ab".repeat(20);
const other = "0x" + "ef".repeat(20);
const state = {
  screen: "app",
  page: "hurry",
  config: { mode: "demo", ai_mode: "mock" },
  me: { effective_role: "owner", role: "owner", status: "active", wallet: "0x" + "cd".repeat(20) },
  docs: {
    bills: [], vendors: [], profile: {},
    contacts: [{ id: "c-mina", name: "Mina Cole", member_wallet: named }],
  },
  team: [
    { id: "m-mina", role: "member", wallet: named, status: "Active" },
    { id: "m-other", role: "member", wallet: other, status: "Active" },
  ],
  activity: [{ action: "code shown", wallet: named, target: "code-1", ts: "2026-12-26T15:00:00Z" }],
  hurryCodes: [{ id: "code-1", label: "Door", group_id: "g1" }],
  hurryGroups: [{ id: "g1", name: "Front" }],
  hurryCards: [],
};
const html = renderScreen(state);
const people = [...html.matchAll(/name="hurry-person"[^>]*> ([^<]+)</g)].map((row) => row[1]);
if (!people.includes("Mina Cole")) throw new Error("name " + people.join("|"));
if (!people.includes("You")) throw new Error("you " + people.join("|"));
if (people.some((line) => line.includes("0x"))) throw new Error("wallet " + people.join("|"));
if (!html.includes("Door · Mina Cole")) throw new Error("looked");
if (html.includes(named) || html.includes(other)) throw new Error("full wallet");
process.stdout.write("ok");
"""
    ran = call_js(folder, script)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"
