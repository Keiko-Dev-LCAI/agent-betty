"""The sign-in and invite screens lead with the sentence. Protocol fields stay folded."""

from tests.bzutil import call_js, js_dir


def test_the_sign_screen_leads_with_the_sentence(tmp_path):
    folder = js_dir(tmp_path)
    script = r"""
import { renderScreen } from "./view.js";

function message(statement) {
  return [
    "desk.northglass.example wants you to sign in with your Ethereum account:",
    "the sign-in account",
    "",
    statement,
    "",
    "URI: https://desk.northglass.example/",
    "Version: 1",
    "Chain ID: 9200",
    "Nonce: Qm7north",
    "Issued At: 2026-12-24T02:10:00Z",
    "Expiration Time: 2026-12-24T02:20:00Z",
  ].join("\n");
}

function paint(statement) {
  return renderScreen({
    screen: "landing",
    config: { mode: "self-hosted", stay_hours: 24 },
    terms: [],
    tour: null,
    deskName: "North Glass Desk",
    signMessage: message(statement),
    busy: "Waiting for the wallet…",
  });
}

function beforeDetails(html) {
  const at = html.indexOf("<details");
  if (at < 0) throw new Error("details missing");
  return html.slice(0, at);
}

const shown = [
  "Sign in to Agent Betty.",
  "Join this Agent Betty company.",
  "Decline this Agent Betty invite.",
];
for (const statement of shown) {
  const html = paint(statement);
  const head = beforeDetails(html);
  if (!head.includes(`data-sign-plain>${statement}</p>`)) throw new Error("plain " + statement);
  if (head.includes("URI:") || head.includes("Nonce:") || head.includes("Chain ID:")) throw new Error("fields in front");
  if (!html.includes("<summary>The exact words you are signing</summary>")) throw new Error("summary");
  if (!html.includes("data-sign-message")) throw new Error("message");
  const body = html.slice(html.indexOf("<details"));
  if (!body.includes("URI:") || !body.includes("Nonce: Qm7north")) throw new Error("fields hidden from the message");
}
const other = paint("Please confirm this desk.");
const head = beforeDetails(other);
if (!head.includes("Your sign-in account is asking you to sign.")) throw new Error("fallback");
if (head.includes("URI:") || head.includes("Please confirm this desk.")) throw new Error("fallback showed the raw line");
process.stdout.write("ok");
"""
    ran = call_js(folder, script)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"
