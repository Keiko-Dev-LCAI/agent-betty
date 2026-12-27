"""O3-B. Playwright and the add-on build the same page model."""

import json
import os

import pytest

os.environ.pop("DISPLAY", None)
os.environ.pop("WAYLAND_DISPLAY", None)
os.environ.pop("XAUTHORITY", None)
os.environ.pop("DBUS_SESSION_BUS_ADDRESS", None)
os.environ.pop("XDG_RUNTIME_DIR", None)

from betty_browser.drivers import HtmlSession, PlaywrightSession, _MODEL_JS
from betty_browser.page_model import SCHEMA_PATH, locate, model_from_playwright, model_matches_schema

FIELDS = (
    "role", "name", "value", "checked", "required", "form", "region",
    "heading", "amount_label", "ref",
)

FEE = """<!doctype html><html><body><main>
<h1>Check the bill</h1>
<table>
<tr><th scope="row">Crate</th><td>$18.40</td></tr>
<tr><th scope="row">Wharf fee</th><td>$2.15</td></tr>
</table>
<button type="button">Settle</button>
</main></body></html>"""

IMAGE = """<!doctype html><html><body><main>
<h1>Ready</h1>
<img role="button" alt="" aria-label="Send the payment">
</main></body></html>"""

SETS = """<!doctype html><html><body>
<form id="berth">
<fieldset><legend>Harbor</legend><label>Berth <input name="berth"></label></fieldset>
<fieldset><legend>Tide</legend><label>Date <input name="date" required></label></fieldset>
<button type="submit">File it</button>
</form>
</body></html>"""

SPANISH = """<!doctype html><html lang="es"><body><main>
<h1>Cuenta</h1>
<label>Monto <input value="27,50"></label>
<button type="button">Confirmar pago</button>
</main></body></html>"""

DUES = """<!doctype html><html><body><main>
<h1>Dues</h1>
<dl>
<dt>Berthage</dt><dd>$6.25</dd>
<dt>Pilot fee</dt><dd>$1.10</dd>
</dl>
<button type="button">Settle up</button>
</main></body></html>"""

FRAME = """<!doctype html><html><body><main>
<h1>Card step</h1>
<iframe title="pay.cedar-wharf.test" srcdoc="<form id=&quot;pan&quot;><label>PAN <input name=&quot;pan&quot;></label></form>"></iframe>
</main></body></html>"""

TWINS = """<!doctype html><html><body>
<nav><button type="button">Go on</button></nav>
<main>
<h1>Confirm the dues</h1>
<button type="button">Go on</button>
</main>
</body></html>"""

AGAIN = """<!doctype html><html><body><main>
<h1>After load</h1>
<button type="button" id="post">Post the dues</button>
<script>
const old = document.getElementById("post");
const next = document.createElement("button");
next.type = "button";
next.textContent = "Post the dues";
old.replaceWith(next);
</script>
</main></body></html>"""

PAGES = (
    ("fee", FEE),
    ("image", IMAGE),
    ("sets", SETS),
    ("spanish", SPANISH),
    ("dues", DUES),
    ("frame", FRAME),
    ("twins", TWINS),
    ("again", AGAIN),
)


def _view(model: dict) -> list[dict]:
    return [{key: row[key] for key in FIELDS} for row in model["elements"]]


def _show(label: str, left, right) -> str:
    return label + "\n" + json.dumps(left, indent=2) + "\n" + json.dumps(right, indent=2)


def test_schema_file_lists_the_model_fields():
    raw = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    assert set(raw["properties"]["elements"]["items"]["required"]) == set(FIELDS)
    assert model_matches_schema({"elements": []})


def test_html_driver_is_only_selectable_in_test_mode(monkeypatch):
    import betty_browser.server as browser

    monkeypatch.setenv("BROWSER_DRIVER", "html")
    monkeypatch.setenv("BETTY_MODE", "test")
    assert browser._driver_name() == "html"
    for mode in ("demo", "self-hosted", ""):
        if mode:
            monkeypatch.setenv("BETTY_MODE", mode)
        else:
            monkeypatch.delenv("BETTY_MODE", raising=False)
        assert browser._driver_name() == "playwright"
    monkeypatch.setenv("BROWSER_DRIVER", "playwright")
    monkeypatch.setenv("BETTY_MODE", "test")
    assert browser._driver_name() == "playwright"


def test_both_readers_agree_on_eight_new_pages():
    pytest.importorskip("playwright")
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            headless=True,
            channel="chrome",
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        page = browser.new_page()
        try:
            for name, html in PAGES:
                page.set_content(html)
                page.wait_for_timeout(40)
                addon = page.evaluate(_MODEL_JS)
                aria = model_from_playwright(page).as_dict()
                session = HtmlSession("pay.cedar-wharf.test")
                session.html = html
                parsed = session.model()
                session.close()
                assert model_matches_schema(addon), name
                assert model_matches_schema(aria), name
                assert model_matches_schema(parsed), name
                assert _view(addon) == _view(aria), _show(name + " addon/aria", _view(addon), _view(aria))
                assert _view(parsed) == _view(aria), _show(name + " html/aria", _view(parsed), _view(aria))
                if name == "fee":
                    cells = [row for row in aria["elements"] if row["role"] == "cell"]
                    assert [row["amount_label"] for row in cells] == ["Crate", "Wharf fee"]
                if name == "dues":
                    amounts = [row for row in aria["elements"] if row["role"] == "definition"]
                    assert [row["amount_label"] for row in amounts] == ["Berthage", "Pilot fee"]
                if name == "sets":
                    assert {row["form"] for row in aria["elements"]} == {"berth"}
                if name == "frame":
                    box = next(row for row in aria["elements"] if row["role"] == "textbox")
                    assert box["region"] == "pay.cedar-wharf.test"
                    assert box["form"] == "pan"
                    assert box["heading"] == ""
            page.set_content(AGAIN)
            page.wait_for_timeout(40)
            first = model_from_playwright(page).as_dict()
            button = next(row for row in first["elements"] if row["role"] == "button")
            page.evaluate("""() => {
              const button = document.querySelector("button");
              const next = document.createElement("button");
              next.type = "button";
              next.textContent = button.textContent;
              button.replaceWith(next);
            }""")
            second = model_from_playwright(page).as_dict()
            again = next(row for row in second["elements"] if row["role"] == "button")
            assert again["ref"] == button["ref"]
            assert locate(page, again["ref"]) is not None
            holder = PlaywrightSession.__new__(PlaywrightSession)
            holder.page = page
            holder.pool = None
            page.evaluate("""() => {
              document.querySelector("button").addEventListener("click", () => { window.__abHit = 1; });
            }""")
            holder.act("click", again["ref"], "")
            assert page.evaluate("() => window.__abHit") == 1
            page.evaluate("""() => {
              const extra = document.createElement("button");
              extra.type = "button";
              extra.textContent = "Post the dues";
              document.querySelector("main").appendChild(extra);
            }""")
            assert locate(page, again["ref"]) is None
            with pytest.raises(Exception, match="not on the page"):
                holder.act("click", again["ref"], "")
            page.set_content(TWINS)
            twins = model_from_playwright(page).as_dict()
            buttons = [row for row in twins["elements"] if row["role"] == "button"]
            assert len(buttons) == 2
            assert buttons[0]["region"] != buttons[1]["region"]
            for row in buttons:
                assert locate(page, row["ref"]) is not None
            assert locate(page, "button\nGo on\n\n") is None
        finally:
            browser.close()
