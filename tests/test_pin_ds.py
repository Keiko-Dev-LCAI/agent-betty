"""PIN send buttons are marked where they are drawn. The side panel has a masked field."""

import re
import shutil
import subprocess
from pathlib import Path

from tests.buildnum import strip_build

ROOT = Path(__file__).resolve().parents[1]

SENDS = (
    "setup-save",
    "save-setup-pins",
    "setup-invite",
    "save-pins",
    "unlock",
    "accept-check",
    "submit-pin",
)


def test_marked_buttons_wait_for_four_characters_and_a_note_does_not():
    node = shutil.which("node")
    assert node
    folder = Path("/tmp/ab-ds-js")  # noqa: S108  this path is the named scratch file for this check
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir()
    for path in (ROOT / "static" / "js").glob("*.js"):
        text = strip_build(path.read_text(encoding="utf-8"))
        (folder / path.name).write_text(text, encoding="utf-8")
    script = r"""
import { pinSendHeld } from "./pinhold.js";

const buttons = [
  { label: "Approve", sends: "pin" },
  { label: "Bestätigen", sends: "pin" },
  { label: "Save note", sends: "" },
];
for (const button of buttons) {
  const marked = button.sends === "pin";
  const shortHeld = pinSendHeld(marked, "wx", false);
  const fullHeld = pinSendHeld(marked, "wxyz", false);
  if (button.label === "Save note") {
    if (shortHeld || fullHeld) process.exit(2);
    continue;
  }
  if (!shortHeld || fullHeld) process.exit(3);
}
if (pinSendHeld(true, "", true)) process.exit(4);
if (!pinSendHeld(true, "wx", true)) process.exit(5);
if (pinSendHeld(true, "wxyz", true)) process.exit(6);
console.log("ok");
"""
    ran = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        [node, "--input-type=module", "--eval", script],
        cwd=folder,
        capture_output=True,
        text=True,
        check=False,
    )
    assert ran.returncode == 0, ran.stderr + ran.stdout
    assert ran.stdout.strip() == "ok"
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    for action in SENDS:
        tags = re.findall(rf'<button\b[^>]*data-action="{action}"[^>]*>', view)
        assert tags == [tags[0]] if tags else False
        assert len(tags) == 1
        assert 'data-sends="pin"' in tags[0]
    note = re.search(r'<button\b[^>]*data-action="save-note"[^>]*>', view)
    assert note and "data-sends" not in note.group(0)
    cancel = re.search(r'<button\b[^>]*data-action="cancel-pin"[^>]*>', view)
    assert cancel and "data-sends" not in cancel.group(0)
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    hold = app.split("function holdPaymentPin", 1)[1].split("function fitDashRows", 1)[0]
    assert "confirm|save|invite|continue" not in hold
    assert "button.type" not in hold
    assert 'dataset.sends !== "pin"' in hold
    assert "pay-confirm" in hold and "autopay-confirm" in hold
    panel = (ROOT / "extension/sidepanel.html").read_text(encoding="utf-8")
    side = (ROOT / "extension/sidepanel.js").read_text(encoding="utf-8")
    assert "window.prompt" not in side
    assert 'id="panel-pin"' in panel
    assert 'class="secret"' in panel
    assert 'type="text"' in panel
    assert 'type="password"' not in panel
    assert "-webkit-text-security: disc" in panel
    assert "text-security: disc" in panel
    assert 'getElementById("panel-pin")' in side
    assert "panel-pay" in side
    assert 'textContent = "Pay"' in side
