"""Html driver refs stay put while the page text stays put."""

import httpx
import pytest

from betty_browser.drivers import DriverError, HtmlSession

HOST = "laituri-4419.example"
DOCK = f"""<html><title>Laituri</title><body>
<form method="post" action="/dock">
<label>Tunnus <input name="tunnus" autocomplete="username"></label>
<button type="submit">Lähetä</button>
</form></body></html>"""
QUAY = "<html><title>Valmis</title><body><p>Selvä</p></body></html>"
TYPED = "satama-4419"


def _refs(outline):
    return (
        [row["ref"] for row in outline["fields"]],
        [row["ref"] for row in outline["buttons"]],
    )


def test_the_same_page_keeps_refs_and_posts_what_was_typed():
    posted = {}

    def handler(request):
        posted["body"] = request.content.decode()
        posted["path"] = request.url.path
        return httpx.Response(200, text=QUAY)

    session = HtmlSession(HOST)
    session.client = httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=False)
    session.url = f"https://{HOST}/start"
    session.html = DOCK
    try:
        first = session.outline()
        second = session.outline()
        assert _refs(first) == _refs(second)
        assert first["fields"] and first["buttons"]
        field = first["fields"][0]["ref"]
        button = first["buttons"][0]["ref"]
        session.act("type", field, TYPED)
        again = session.outline()
        assert again["fields"][0]["ref"] == field
        assert again["fields"][0]["value"] == TYPED
        session.act("click", button, "")
        assert posted["path"] == "/dock"
        assert f"tunnus={TYPED}" in posted["body"]
        with pytest.raises(DriverError, match="That control is not on the page."):
            session.act("click", button, "")
    finally:
        session.close()


def test_replacing_the_page_text_mints_new_refs():
    session = HtmlSession(HOST)
    session.url = f"https://{HOST}/start"
    session.html = DOCK
    try:
        first = session.outline()
        session.html = QUAY
        second = session.outline()
        assert _refs(first) != _refs(second)
        with pytest.raises(DriverError, match="That control is not on the page."):
            session.act("click", first["buttons"][0]["ref"], "")
    finally:
        session.close()
