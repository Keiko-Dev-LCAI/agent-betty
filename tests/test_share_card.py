"""Share-card tags on the public pages. The image file is the card."""

import re
import struct
from pathlib import Path

from tests.test_api import _fresh

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = ("og:title", "og:description", "og:image", "og:url", "twitter:card")


def _metas(html: str) -> dict:
    found = {}
    for match in re.finditer(r"<meta\s+([^>]+)>", html):
        attrs = dict(re.findall(r'(property|name|content)="([^"]*)"', match.group(1)))
        key = attrs.get("property") or attrs.get("name")
        if key:
            found[key] = attrs.get("content", "")
    return found


def _expect(html: str, url_path: str, public: str) -> None:
    tags = _metas(html)
    missing = [name for name in REQUIRED if not tags.get(name)]
    assert missing == [], missing
    assert tags["twitter:card"] == "summary_large_image"
    assert tags["og:image"].startswith(public + "/og-image.png?v=")
    assert tags["twitter:image"] == tags["og:image"]
    assert tags["og:url"] == public + url_path
    assert tags["og:image:width"] == "1200"
    assert tags["og:image:height"] == "630"
    assert tags["og:image"].startswith(public + "/")
    blob = (tags["og:title"] + " " + tags["og:description"]).lower()
    assert "practice" not in blob
    assert "__BETTY" not in html


def test_share_cards_on_home_and_addons(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path / "card")
    home = client.get("/")
    addons = client.get("/addons")
    assert home.status_code == 200
    assert addons.status_code == 200
    assert "agentbetty.win" not in home.text
    assert "agentbetty.win" not in addons.text
    _expect(home.text, "/", "http://testserver")
    _expect(addons.text, "/addons", "http://testserver")
    assert "Agent Betty" in _metas(home.text)["og:title"]
    assert "Add-ons you can build" in _metas(addons.text)["og:title"]
    monkeypatch.setenv("BETTY_PUBLIC_URL", "https://desk.example")
    custom = _fresh(monkeypatch, tmp_path / "custom")
    _expect(custom.get("/addons").text, "/addons", "https://desk.example")
    assert custom.get("/tester").status_code == 404
    image = ROOT / "static" / "og-image.png"
    raw = image.read_bytes()
    assert raw[:8] == b"\x89PNG\r\n\x1a\n"
    width, height = struct.unpack(">II", raw[16:24])
    assert (width, height) == (1200, 630)
    assert b"practice" not in raw.lower()
    served = client.get("/og-image.png")
    assert served.status_code == 200
    assert served.content[:8] == b"\x89PNG\r\n\x1a\n"
