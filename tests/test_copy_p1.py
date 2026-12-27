from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TRUE = "Invoices from other AI agents and pay-run details are kept on the server so Betty can work."
FALSE = (
    "Server stores ciphertext only",
    "The server stores ciphertext for bills",
    "Activity details are ciphertext.",
)


def test_the_landing_does_not_say_the_server_stores_ciphertext_only():
    view = (ROOT / "static" / "js" / "view.js").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    security = (ROOT / "SECURITY.md").read_text(encoding="utf-8")
    for text in (view, readme, security):
        assert TRUE in text
        for line in FALSE:
            assert line not in text
    assert "Bills, vendors, logins, and notes are encrypted in your browser." in view
    assert "approval promise" in security
