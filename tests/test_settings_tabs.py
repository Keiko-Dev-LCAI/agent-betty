"""Settings tabs keep every section in one place, and a deep link opens that tab."""

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_each_section_belongs_to_one_tab():
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    script = """
import { SETTINGS_TABS, pickSettingsTab, sectionTab, allowedTabs } from "./static/js/settings-tabs.js";
const ids = SETTINGS_TABS.flatMap((tab) => tab.sections);
if (new Set(ids).size !== ids.length) throw new Error("duplicate section");
if (SETTINGS_TABS.length < 8) throw new Error("tabs");
const approver = allowedTabs(false).map((tab) => tab.id);
if (approver.join(",") !== "business,security") throw new Error(approver.join(","));
if (pickSettingsTab("security", false, "betty") !== "security") throw new Error("security");
if (pickSettingsTab("betty", false, "") !== "business") throw new Error("approver betty");
if (pickSettingsTab("", true, "receipts") !== "receipts") throw new Error("remember");
if (sectionTab("sec-anchor") !== "receipts") throw new Error("anchor");
if (sectionTab("sec-limit") !== "security") throw new Error("limit");
console.log(ids.join("\\n"));
"""
    ran = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        ["node", "--input-type=module", "--eval", script],  # noqa: S607  the program name is a fixed tool, not a request value
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert ran.returncode == 0, ran.stderr
    for section_id in ran.stdout.split():
        assert f'id="{section_id}"' in view
    assert 'role="tablist"' in view
    assert 'aria-label="Settings sections"' in view
    assert "#/settings/${item.id}" in view
    assert "Betty needs this" in view
    assert "Review before submit" in view
    settings = view.split("function settings", 1)[1]
    assert settings.index("if (!owner)") < settings.index("demo-tools")
