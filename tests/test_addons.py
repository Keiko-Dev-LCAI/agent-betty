"""Add-ons are a text page. No feature code is added for them."""

import subprocess
from pathlib import Path

import server
from tests.buildnum import build_number
from tests.test_api import _fresh

ROOT = Path(__file__).resolve().parents[1]
BANNED = (
    "X_API_KEY",
    "TWITTER_API",
    "TWITTER_BEARER",
    "META_PAGE_TOKEN",
    "FACEBOOK_TOKEN",
    "CALDAV_URL",
    "PLAID",
    "STRIPE_SECRET",
    "/api/tweets",
    "/api/facebook",
    "navigator.bluetooth",
)


def test_addons_page_is_public_text(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="demo", owner="")
    opened = client.get("/addons")
    assert opened.status_code == 200
    body = opened.text
    assert "Add-ons you can build" in body
    assert "Agent Betty is MIT open source" in body
    assert "Pretend money. No real payment is made." in body
    # The old sentence said nothing on the page was built. Alerts and Companies are.
    assert "aren't built or supported" not in body
    assert "Ideas on this page are not built yet." in body
    assert "A card marked Built is already in Agent Betty." in body
    for marker in ("Northpier", "Harbor Paper", "demo-bakery"):
        assert marker not in body
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    script = """
import { ADDONS, ADDON_TAG, headingId } from "./static/js/addons.js";
const lines = ADDONS.map((card) => headingId(card.title) + "\\t" + card.title);
if (new Set(lines).size !== ADDONS.length) throw new Error("duplicate");
if (!ADDONS.length) throw new Error("empty");
console.log(lines.join("\\n"));
console.log("TAG " + ADDON_TAG);
"""
    ran = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        ["node", "--input-type=module", "--eval", script],  # noqa: S607  the program name is a fixed tool, not a request value
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert ran.returncode == 0, ran.stderr
    for line in ran.stdout.splitlines():
        if line.startswith("TAG "):
            assert line == "TAG Not built: build it yourself"
            continue
        anchor, title = line.split("\t", 1)
        assert f"### {title}" in readme
        assert server._heading_id(title) == anchor
    rendered = (ROOT / "static/js/addons.js").read_text(encoding="utf-8")
    assert "Not built: build it yourself" in rendered
    # The old label was "Dev guide". A visitor link says where it goes.
    assert "Developer guide" in rendered
    assert "<summary>For developers</summary>" in rendered
    assert "aren't built or supported" not in rendered
    assert "Dev guide" not in rendered
    assert "← Back to Agent Betty" in body
    assert 'name="viewport"' in body
    assert 'class="public-home" href="/"' in body
    footer = (ROOT / "static/js/footer.js").read_text(encoding="utf-8")
    page_js = (ROOT / "static/js/addons-page.js").read_text(encoding="utf-8")
    public_js = (ROOT / "static/js/public-page.js").read_text(encoding="utf-8")
    assert body and page_js and public_js
    assert "https://bridge.lightchain.ai" in footer
    # Terms open the framed page. The raw notice file stays for the in-app window.
    assert 'href="/notice"' in public_js
    assert 'href="/notice.html"' not in public_js
    assert f"footer.js?v={build_number()}" in public_js
    css = (ROOT / "static/css/app.css").read_text(encoding="utf-8")
    assert "repeat(auto-fill, minmax(380px, 1fr))" in css
    guide = client.get("/README.md")
    assert guide.status_code == 200
    assert "text/html" in guide.headers["content-type"]
    # The old id was the builder title "company-x-twitter-posting". The heading is now the business action.
    assert '<h3 id="post-on-the-company-x-account">' in guide.text
    assert "<code>LIGHTCHAIN_API_KEY</code>" in guide.text
    assert "`LIGHTCHAIN_API_KEY`" not in guide.text
    assert "<h2" in guide.text
    assert "## " not in guide.text


def test_addon_ideas_have_no_code():
    roots = [ROOT]
    hits = []
    for path in roots[0].rglob("*"):
        if not path.is_file():
            continue
        if path.suffix not in {".py", ".js"}:
            continue
        if "vendor" in path.parts or ".venv" in path.parts or "node_modules" in path.parts:
            continue
        if path.name == "test_addons.py":
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for word in BANNED:
            if word in text:
                hits.append(path.name)
    assert hits == []
    example = (ROOT / ".env.example").read_text(encoding="utf-8")
    for word in BANNED:
        assert word not in example
