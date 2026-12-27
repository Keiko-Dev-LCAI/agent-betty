"""A business copy shows a plain sign-in. The public demo landing stays."""

from pathlib import Path

from tests.bzutil import call_js, js_dir
from tests.test_api import _fresh

ROOT = Path(__file__).resolve().parents[1]
LOGO = "data:image/gif;base64,R0lGODlhAQABAAAAACw="


def test_public_config_has_no_company_name_or_logo(monkeypatch, tmp_path):
    banned = ("legal_name", "dba", "logo", "company", "company_name", "desk_name", "desk_logo", "display_name")
    hosted = _fresh(monkeypatch, tmp_path / "hosted", mode="self-hosted", owner="")
    body = hosted.get("/api/config").json()
    keys = {str(key).lower() for key in body}
    for name in banned:
        assert name not in keys
    assert body["mode"] != "demo"
    assert body["owner_required"] is True
    demo = _fresh(monkeypatch, tmp_path / "demo", mode="demo", owner="")
    demo_keys = {str(key).lower() for key in demo.get("/api/config").json()}
    for name in banned:
        assert name not in demo_keys


def test_work_sign_in_is_quiet_and_demo_landing_stays(tmp_path):
    folder = js_dir(tmp_path)
    script = r"""
import { renderScreen } from "./view.js";
const logo = process.env.BZ_LOGO;
const base = { terms: [], tour: null, stay_hours: 36 };
function paint(extra) {
  return renderScreen({ screen: "landing", ...base, ...extra });
}
const demo = paint({
  config: { mode: "demo", stay_hours: 24, video_url: "https://example.com/betty" },
});
if (!demo.includes("helps your business pay its bills")) throw new Error("pitch");
if (!demo.includes("What it costs to run")) throw new Error("cost");
if (!demo.includes("Take the 2-minute tour")) throw new Error("tour");
if (!demo.includes("sample data only")) throw new Error("sample");
if (demo.includes("Logins locked to your wallet")) throw new Error("old lock line");
if (!demo.includes("Saved logins open only with your sign-in")) throw new Error("logins");
if (demo.includes("bridge.lightchain.ai") || demo.includes("Get Lightchain coins")) throw new Error("demo coins");
if (!demo.includes('data-action="sign-in"')) throw new Error("sign");
if (demo.includes("Tomorrow morning you'll only need your PIN.")) throw new Error("demo copy");
const fresh = paint({
  config: { mode: "self-hosted", stay_hours: 36, owner_required: true, video_url: "https://example.com/betty" },
  error: "Five wrong login PINs. Sign with your wallet again.",
});
const gone = [
  "helps your business pay its bills",
  "What it costs to run",
  "Take the 2-minute tour",
  "sample data only",
  "Saved logins open only with your sign-in",
  "idea-card",
  "video-card",
  "Watch how Betty works",
];
for (const phrase of gone) {
  if (fresh.includes(phrase)) throw new Error("still " + phrase);
}
const need = [
  "Agent Betty",
  "Sign in to your company's desk",
  'data-action="sign-in"',
  'id="stay-signed"',
  "Shared computer? Leave this off.",
  "Set the owner before the first sign-in.",
  "Five wrong login PINs. Sign with your wallet again.",
  "Stay signed in on this computer for 36 hours",
  "Tomorrow morning you'll only need your PIN.",
];
for (const phrase of need) {
  if (!fresh.includes(phrase)) throw new Error("missing " + phrase);
}
if (!fresh.includes("class=\"kit\"") && !fresh.includes("Terms")) throw new Error("footer");
const known = paint({
  config: { mode: "self-hosted", stay_hours: 36 },
  deskName: "Harbor Desk",
  deskLogo: logo,
});
if (!known.includes("Harbor Desk")) throw new Error("name");
if (!known.includes(logo)) throw new Error("logo");
if (known.includes("Sign in to your company's desk")) throw new Error("new computer");
if (known.includes("What it costs to run")) throw new Error("known pitch");
const locked = renderScreen({
  screen: "lock",
  config: { mode: "self-hosted" },
  me: { effective_role: "owner" },
  deskName: "Harbor Desk",
  deskLogo: logo,
  docs: { profile: {} },
});
if (!locked.includes("Harbor Desk") || !locked.includes(logo) || !locked.includes(">Locked<")) throw new Error("lock");
if (locked.includes("Sign in to your company's desk")) throw new Error("lock line");
const newLock = renderScreen({
  screen: "lock",
  config: { mode: "self-hosted" },
  me: {},
  docs: { profile: {} },
});
if (!newLock.includes("Agent Betty") || !newLock.includes(">Locked<")) throw new Error("new lock");
process.stdout.write("ok");
"""
    ran = call_js(folder, script, {"BZ_LOGO": LOGO})
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"


def test_the_name_is_remembered_here_and_kept_on_log_off(tmp_path):
    folder = js_dir(tmp_path)
    script = r"""
const memory = () => {
  const data = new Map();
  return {
    getItem: (key) => (data.has(key) ? data.get(key) : null),
    setItem: (key, value) => data.set(key, String(value)),
    removeItem: (key) => data.delete(key),
    key: (index) => [...data.keys()][index] ?? null,
    get length() { return data.size; },
  };
};
const disk = memory();
globalThis.localStorage = disk;
globalThis.sessionStorage = memory();
globalThis.document = {
  getElementById: () => null,
  activeElement: null,
  createElement: () => ({ style: {}, dataset: {}, classList: { add() {}, remove() {} }, addEventListener() {} }),
  querySelector: () => null,
  querySelectorAll: () => [],
  addEventListener() {},
};
globalThis.window = globalThis;
globalThis.addEventListener ||= () => {};
globalThis.matchMedia = () => ({ matches: false });
const { rememberDeskBrand, sessionState, wipeSession } = await import("./app.js");
sessionState.docs.profile = { legal_name: "   " };
rememberDeskBrand();
if (disk.getItem("ab.deskName")) throw new Error("blank name");
sessionState.docs.profile = {
  dba: "Harbor Desk",
  legal_name: "Harbor Legal",
  name: "Other",
  logo_id: "logo-1",
};
sessionState.docs.files = [{ id: "logo-1", data: process.env.BZ_LOGO }];
rememberDeskBrand();
if (disk.getItem("ab.deskName") !== "Harbor Desk") throw new Error("dba");
if (sessionState.deskName !== "Harbor Desk") throw new Error("state");
if (disk.getItem("ab.deskLogo") !== process.env.BZ_LOGO) throw new Error("logo");
sessionState.docs.profile = { legal_name: "Harbor Desk" };
sessionState.docs.files = [];
rememberDeskBrand();
if (disk.getItem("ab.deskLogo")) throw new Error("logo stayed");
if (disk.getItem("ab.deskName") !== "Harbor Desk") throw new Error("name dropped");
const realSet = disk.setItem.bind(disk);
disk.setItem = (key, value) => {
  if (key === "ab.deskLogo") throw new Error("quota");
  realSet(key, value);
};
sessionState.docs.files = [{ id: "logo-1", data: process.env.BZ_LOGO }];
sessionState.docs.profile.logo_id = "logo-1";
rememberDeskBrand();
if (disk.getItem("ab.deskName") !== "Harbor Desk") throw new Error("name after quota");
if (disk.getItem("ab.deskLogo")) throw new Error("logo after quota");
if (sessionState.deskLogo) throw new Error("state logo");
disk.setItem = realSet;
disk.setItem("ab.stay", "1");
disk.setItem("ab.token", "desk-token");
await wipeSession();
if (disk.getItem("ab.deskName") !== "Harbor Desk") throw new Error("wiped name");
if (disk.getItem("ab.stay")) throw new Error("stay kept");
if (disk.getItem("ab.token")) throw new Error("token kept");
if (sessionState.deskName !== "Harbor Desk") throw new Error("reloaded");
process.stdout.write("ok");
"""
    ran = call_js(folder, script, {"BZ_LOGO": LOGO}, timeout=60)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"
