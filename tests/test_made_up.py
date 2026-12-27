"""A demo says to use made-up details where people type, and the company starts as the sample."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LINE = "Demo: use made-up details only."
JS = ROOT / "static" / "js"


def _text(name):
    return (JS / name).read_text(encoding="utf-8")


def _function(text, name):
    marker = f"function {name}("
    start = text.index(marker)
    return text[start:text.index("\nfunction ", start + 1)]


def test_one_shared_line_is_on_the_places_people_type():
    form = _text("format.js")
    assert form.count(LINE) == 1
    view = _text("view.js")
    assert LINE not in view
    for name in (
        "profileFieldsForm", "bills", "billForm", "vendors", "vendorForm",
        "contactsPage", "contactEditor", "notesPage", "messagesPage", "team",
        "askPanel", "setupVendors", "teamStep", "profileCard",
    ):
        assert "madeUpLine(s)" in _function(view, name)
    for name in ("view.js", "reconcile.js", "calendar.js", "login-import.js"):
        body = _text(name)
        assert "madeUpLine" in body
        for line in body.splitlines():
            if 'type="file"' not in line:
                continue
            assert "madeUpLine" in line or name == "login-import.js"


def test_the_company_page_starts_as_the_sample_and_setup_does_not_demand_real_details():
    view = _text("view.js")
    company = _function(view, "shownCompany")
    assert "fillEmptyProfile" in company
    assert "sampleCompany().profile" in company
    fields = _function(view, "profileFieldsForm")
    assert "The sample company is filled in. Change any line, or leave it." in fields
    assert "Legal name, address, city, state, ZIP and phone are required. The rest can wait." in fields
    assert "demo ? false : required" in fields
    app = (ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")
    invalid = app[app.index("function setupInvalid"):app.index("async function setupNext")]
    assert invalid.index("fillEmptyProfile") < invalid.index("are required")
    save = app[app.index("async function saveProfile"):app.index("async function removeLogo")]
    assert save.index("fillEmptyProfile") < save.index("Legal name is required.")
    sample = _text("sample.js")
    required = sample[sample.index("export const WIZARD_REQUIRED"):sample.index("export function missingWizardFields")]
    assert "email" not in required
    assert "tax_id" not in required
    assert "stops real" not in view
    assert "word list" not in view
