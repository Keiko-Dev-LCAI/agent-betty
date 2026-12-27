"""Home title, canonical addresses, sitemap, and the private-copy header."""

import re
import urllib.parse

from tests.test_api import _fresh
from tests.test_share_card import _metas

DEMO_TITLE = "Agent Betty: AI Bill-Pay Agent Demo on Lightchain AI"
DEMO_DESCRIPTION = (
    "Try Agent Betty, an AI agent for a small business's bills, running on Lightchain AI. "
    "This demo uses sample data and pretend money. No real payment is made."
)
SELF_TITLE = "Agent Betty"
SELF_DESCRIPTION = "Self-hosted business bill-pay agent on Lightchain AIVM"
NOSCRIPT = (
    "Agent Betty is an AI agent for a small business's bills, running on Lightchain AI. "
    "Please turn on JavaScript to use it."
)
DEMO_ORIGIN = "https://agentbetty.win"
SITEMAP_PATHS = ("/", "/addons", "/cost", "/wallet", "/README.md", "/SECURITY.md", "/notice")
HEADINGS = {
    "/README.md": "Developer guide",
    "/SECURITY.md": "Security",
    "/cost": "What it costs to run",
    "/notice": "Terms",
    "/wallet": "How to get a wallet",
    "/addons": "Add-ons you can build",
}
BANNED = ("you" + "tube.com", "you" + "tu.be", "vi" + "meo.com")


def _titles(html: str) -> tuple[str, str, str]:
    title = re.search(r"<title>([^<]*)</title>", html).group(1)
    tags = _metas(html)
    return title, tags["og:title"], tags["twitter:title"]


def _descriptions(html: str) -> tuple[str, str, str]:
    tags = _metas(html)
    named = re.search(r'<meta name="description" content="([^"]*)"', html).group(1)
    return named, tags["og:description"], tags["twitter:description"]


def _canonicals(html: str) -> list[str]:
    return re.findall(r'<link rel="canonical" href="([^"]*)">', html)


def test_home_title_and_description_follow_the_mode(monkeypatch, tmp_path):
    demo = _fresh(monkeypatch, tmp_path / "demo", mode="demo", owner="")
    own = _fresh(monkeypatch, tmp_path / "own", mode="self-hosted", owner="")
    demo_home = demo.get("/").text
    own_home = own.get("/").text
    assert _titles(demo_home) == (DEMO_TITLE, DEMO_TITLE, DEMO_TITLE)
    assert _descriptions(demo_home) == (DEMO_DESCRIPTION, DEMO_DESCRIPTION, DEMO_DESCRIPTION)
    assert _titles(own_home) == (SELF_TITLE, SELF_TITLE, SELF_TITLE)
    assert _descriptions(own_home) == (SELF_DESCRIPTION, SELF_DESCRIPTION, SELF_DESCRIPTION)
    assert "__BETTY" not in demo_home
    assert "__BETTY" not in own_home
    for part in _titles(own_home) + _descriptions(own_home):
        assert "Demo" not in part
        assert "pretend" not in part
    card = own.get("/manifest.json").json()
    assert card["name"] == "Agent Betty"
    assert card["short_name"] == "Betty"
    for client in (demo, own):
        home = client.get("/").text
        block = home.split("<noscript>", 1)[1].split("</noscript>", 1)[0]
        assert NOSCRIPT in block
        assert 'href="/cost"' in block
        assert 'href="/addons"' in block


def test_sitemap_addresses_are_canonical_on_the_demo(monkeypatch, tmp_path):
    demo = _fresh(monkeypatch, tmp_path / "demo", mode="demo", owner="")
    site = demo.get("/sitemap.xml")
    assert site.status_code == 200
    locs = re.findall(r"<loc>([^<]+)</loc>", site.text)
    assert locs == [DEMO_ORIGIN + path for path in SITEMAP_PATHS]
    for loc in locs:
        path = urllib.parse.urlparse(loc).path or "/"
        page = demo.get(path)
        assert page.status_code == 200, path
        assert _canonicals(page.text) == [loc]
        assert _metas(page.text)["og:url"] == loc
        assert "__BETTY" not in page.text
    assert _canonicals(demo.get("/index.html").text) == [DEMO_ORIGIN + "/"]
    assert _canonicals(demo.get("/addons.html").text) == [DEMO_ORIGIN + "/addons"]
    robots = demo.get("/robots.txt")
    assert robots.status_code == 200
    assert "User-agent: *" in robots.text
    assert "Allow: /" in robots.text
    assert "Disallow" not in robots.text
    assert "Sitemap: " + DEMO_ORIGIN + "/sitemap.xml" in robots.text


def test_a_self_run_copy_stays_out_of_search(monkeypatch, tmp_path):
    own = _fresh(monkeypatch, tmp_path / "own", mode="self-hosted", owner="")
    demo = _fresh(monkeypatch, tmp_path / "demo", mode="demo", owner="")
    assert own.get("/sitemap.xml").status_code == 404
    robots = own.get("/robots.txt")
    assert robots.status_code == 200
    assert "Allow: /" in robots.text
    assert "Disallow" not in robots.text
    assert "Sitemap:" not in robots.text
    paths = ("/", "/index.html", "/addons", "/addons.html", *HEADINGS)
    for path in paths:
        page = own.get(path)
        assert page.status_code == 200, path
        assert page.headers.get("x-robots-tag") == "noindex"
    health = own.get("/api/health")
    assert health.headers.get("x-robots-tag") is None
    for path in paths:
        page = demo.get(path)
        assert page.status_code == 200, path
        assert page.headers.get("x-robots-tag") is None
        assert "noindex" not in page.text.lower()
    assert demo.get("/sitemap.xml").headers.get("x-robots-tag") is None
    assert "noindex" not in demo.get("/sitemap.xml").text.lower()
    assert "noindex" not in demo.get("/robots.txt").text.lower()


def test_public_titles_name_betty_once_and_headings_do_not(monkeypatch, tmp_path):
    demo = _fresh(monkeypatch, tmp_path / "demo", mode="demo", owner="")
    for path, heading in HEADINGS.items():
        html = demo.get(path).text
        titled = heading + " | Agent Betty"
        assert _titles(html) == (titled, titled, titled)
        head, body = html.split("</head>", 1)
        assert head.count("| Agent Betty") == 3
        assert "| Agent Betty" not in body
        assert f">{heading}</h1>" in html
    import server

    box = server.app.state.box
    named = server._public_frame(
        "Agent Betty notes",
        "<p>Hi</p>",
        box=box,
        request=None,
        path="/notes",
        description="A note.",
    ).body.decode()
    assert "<title>Agent Betty notes</title>" in named
    assert "Agent Betty notes | Agent Betty" not in named


def test_an_unknown_address_leaves_the_canonical_tag_out(monkeypatch, tmp_path):
    _fresh(monkeypatch, tmp_path / "own", mode="self-hosted", owner="")
    import server

    box = server.app.state.box
    box.request_origin = ""
    assert box.public_url == ""
    blank = server._public_frame(
        "Terms",
        "<p>Plain</p>",
        box=box,
        request=None,
        path="/notice",
        description="Terms for Agent Betty.",
    ).body.decode()
    assert 'rel="canonical"' not in blank
    assert "<title>Terms | Agent Betty</title>" in blank
    assert ">Terms</h1>" in blank
    home = server._share_response(box, "index.html", "/", None).body.decode()
    assert 'rel="canonical"' not in home
    assert "__BETTY" not in home
    assert "<title>Agent Betty</title>" in home


def test_pages_do_not_name_other_apps(monkeypatch, tmp_path):
    demo = _fresh(monkeypatch, tmp_path / "demo", mode="demo", owner="")
    own = _fresh(monkeypatch, tmp_path / "own", mode="self-hosted", owner="")
    for client in (demo, own):
        for path in ("/", *HEADINGS):
            lowered = client.get(path).text.lower()
            for word in BANNED:
                assert word not in lowered
        for part in _titles(client.get("/").text) + _descriptions(client.get("/").text):
            if client is own:
                assert "Demo" not in part
                assert "pretend" not in part
