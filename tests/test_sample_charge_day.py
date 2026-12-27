"""The sample charge uses the company's first day.

The old test required the payment date to equal the due date. That due date
can be in the future, and the check then marked the bill Paid. A charge
already in the history uses the first day, which has come.
"""

import re
import secrets
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from autopay import judge_check
from sample_biller.site import SAMPLE_PASSWORD, SAMPLE_USERNAME

TOKEN = secrets.token_hex(8)
CLOCKS = ("2026-12-22", "2026-12-24", "2027-01-01", "2027-01-30", "2027-02-28")


def _company(number: int) -> str:
    return f"{number:032x}"


def _headers(company: str, day: str = "") -> dict:
    headers = {"X-Betty-Browser": TOKEN, "X-Betty-Company": company}
    if day:
        headers["X-Betty-Seed-Day"] = day
    return headers


def _prepare(monkeypatch, tmp_path):
    from sample_biller import site

    monkeypatch.setenv("BROWSER_TOKEN", TOKEN)
    monkeypatch.setenv("SAMPLE_BILLER_HOST", "biller.test")
    monkeypatch.setenv("SAMPLE_STATE_PATH", str(tmp_path / "state.json"))
    site.drop_memory()
    site.SESSIONS.clear()
    return site


def _sign(client, company: str, day: str = ""):
    opened = client.post(
        "/sign-in",
        data={"username": SAMPLE_USERNAME, "password": SAMPLE_PASSWORD},
        headers=_headers(company, day) if company else ({"X-Betty-Seed-Day": day} if day else {}),
    )
    assert opened.status_code == 200
    return opened


def _charges(client, company: str, day: str):
    turned = client.post("/autopay/on", headers=_headers(company, day) if company else {})
    assert "Autopay is on" in turned.text
    page = client.get("/charges", headers=_headers(company, day) if company else {})
    assert page.status_code == 200
    return page


def _outline(page) -> dict:
    text = re.findall(r"<p>(.*?)</p>", page.text)
    return {
        "title": "Charge history",
        "host": "biller.test",
        "text": text,
        "headings": [],
        "buttons": [],
        "fields": [],
    }


def _spec(due: str, today: str) -> dict:
    return {
        "vendor_id": "v-dairy",
        "vendor_site": "https://biller.test/",
        "today": today,
        "max_cents": 5000,
        "bills": [{
            "id": "b-nd5",
            "invoice_number": "ND-1042",
            "amount_cents": 1200,
            "due_date": due,
            "vendor_id": "v-dairy",
            "payee": "Northpier Dairy Co-op",
        }],
    }


def _paid_outline(date_text: str) -> dict:
    return {
        "title": "Charge history",
        "host": "biller.test",
        "text": [
            "Invoice ND-1042",
            "Confirmation number SB-AUTO42",
            "Amount paid $12.00",
            f"Payment date {date_text}",
        ],
        "headings": [],
    }


def test_shift_matches_the_desk_rule():
    from server import _request_seed_day
    from sample_biller.site import shift_seed_date

    assert _request_seed_day({"seed_day": "2026-12-24"}) == "2026-12-24"
    assert _request_seed_day({"seed_day": "2026-02-31"}) == ""
    assert _request_seed_day({"today": "2027-02-28"}) == ""

    assert shift_seed_date("2026-12-21", "2027-03-15") == "2027-03-20"
    assert shift_seed_date("2026-12-12", "2027-03-15") == "2027-03-11"
    assert shift_seed_date("2026-12-28", "2027-03-15") == "2027-03-27"
    assert shift_seed_date("2026-12-20", "") == "2026-12-20"
    assert shift_seed_date("2026-12-20", "2026-12-16") == "2026-12-20"
    assert shift_seed_date("2026-12-20", "2026-12-24") == "2026-12-28"


def test_charge_follows_the_company_seed_day(monkeypatch, tmp_path):
    time_machine = __import__("time_machine")
    site = _prepare(monkeypatch, tmp_path)
    for number, day in enumerate(CLOCKS, start=1):
        stamp = datetime.fromisoformat(f"{day}T15:00:00").replace(tzinfo=ZoneInfo("America/New_York"))
        with time_machine.travel(stamp, tick=False):
            client = TestClient(site.app)
            company = _company(number)
            opened = _sign(client, company, day)
            due = site.shift_seed_date("2026-12-20", day)
            assert f"due {site._long_date(due)}" in opened.text
            page = _charges(client, company, day)
            charge = site._charge_from(day)
            assert f"Invoice {charge['invoice']}" in page.text
            assert f"Amount paid $12.00" in page.text
            assert f"Payment date {charge['date']}" in page.text
            checked = judge_check(_spec(due, day), _outline(page))
            assert checked["status"] == "paid"
            assert checked["matches"][0]["paid_date"] == day
    made = _company(1)
    assert site.SEED_DAYS[made] == CLOCKS[0]
    later = TestClient(site.app)
    _sign(later, made, "2027-02-28")
    stuck = _charges(later, made, "2027-02-28")
    assert f"Payment date {site._charge_from(CLOCKS[0])['date']}" in stuck.text
    aged = _company(20)
    first = TestClient(site.app)
    _sign(first, aged, "2026-12-18")
    site.drop_memory()
    clock = datetime.fromisoformat("2027-02-28T15:00:00").replace(tzinfo=ZoneInfo("America/New_York"))
    with time_machine.travel(clock, tick=False):
        again = TestClient(site.app)
        _sign(again, aged, "2027-02-28")
        page = _charges(again, aged, "2027-02-28")
    assert "Payment date December 18, 2026" in page.text
    due = site.shift_seed_date("2026-12-20", "2026-12-18")
    checked = judge_check(_spec(due, "2027-02-28"), _outline(page))
    assert checked["status"] == "paid"
    bare = TestClient(site.app)
    _sign(bare, "", "")
    plain = _charges(bare, "", "")
    assert "Payment date December 20, 2026" in plain.text
    assert site.SEED_DAYS.get("") is None
    stranger = TestClient(site.app)
    stranger.post(
        "/sign-in",
        data={"username": SAMPLE_USERNAME, "password": SAMPLE_PASSWORD},
        headers={"X-Betty-Browser": "not-the-token", "X-Betty-Company": _company(21), "X-Betty-Seed-Day": "2027-02-28"},
    )
    stranger.post("/autopay/on")
    refused = stranger.get("/charges")
    assert "Payment date December 20, 2026" in refused.text
    assert _company(21) not in site.SEED_DAYS


def test_a_far_charge_still_does_not_match():
    near = judge_check(_spec("2026-12-20", "2026-12-27"), _paid_outline("December 27, 2026"))
    assert near["status"] == "paid"
    far = judge_check(_spec("2026-12-20", "2027-02-28"), _paid_outline("December 28, 2026"))
    assert far["status"] == "needs_review"
    assert far["matches"] == []
    missed = judge_check(_spec("2026-12-20", "2027-02-28"), _paid_outline("January 30, 2027"))
    assert missed["status"] == "needs_review"
    assert missed["matches"] == []


def test_the_browser_sends_the_seed_day_with_the_company(monkeypatch):
    import httpx

    from betty_browser.drivers import HtmlSession, PlaywrightSession
    from betty_browser.server import _SESSIONS
    from betty_browser.server import app as browser_app
    from browser_client import BrowserClient
    from payrun import _open_browser

    monkeypatch.setenv("BROWSER_TOKEN", TOKEN)
    monkeypatch.setenv("SAMPLE_BILLER_HOST", "biller.test")
    monkeypatch.setenv("BROWSER_DRIVER", "html")
    monkeypatch.setenv("BETTY_MODE", "self-hosted")
    import betty_browser.server as browser_gate
    monkeypatch.setattr(browser_gate, "_driver_name", lambda: "html")
    monkeypatch.setenv("ALLOWED_HOSTS", "")
    seen = []

    def handler(request):
        seen.append(request.headers.get("x-betty-seed-day"))
        return httpx.Response(200, text="<html><title>Biller</title><p>ok</p></html>")

    session = HtmlSession("biller.test", company_id=_company(3), seed_day="2026-12-24")
    session.client = httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=False)
    try:
        session.goto("https://biller.test/charges")
    finally:
        session.client.close()
    assert seen == ["2026-12-24"]
    blank = []

    def other(request):
        blank.append(request.headers.get("x-betty-seed-day"))
        return httpx.Response(200, text="<html><title>Other</title></html>")

    vendor = HtmlSession("other.test", company_id=_company(3), seed_day="2026-12-24")
    vendor.client = httpx.Client(transport=httpx.MockTransport(other), follow_redirects=False)
    try:
        vendor.goto("https://other.test/")
    finally:
        vendor.client.close()
    assert blank == [None]

    class Page:
        def route(self, *_args, **_kwargs):
            return None

        def on(self, *_args, **_kwargs):
            return None

    class Browser:
        def __init__(self):
            self.kwargs = {}

        def new_context(self, **kwargs):
            self.kwargs = kwargs
            return self

        def new_page(self):
            return Page()

        def on(self, *_args, **_kwargs):
            return None

    sample = Browser()
    PlaywrightSession("biller.test", sample, company_id=_company(3), seed_day="2027-01-01")
    assert sample.kwargs["extra_http_headers"]["X-Betty-Seed-Day"] == "2027-01-01"
    client = TestClient(browser_app)
    headers = {"Authorization": "Bearer " + TOKEN}
    opened = []
    try:
        sample_open = client.post(
            "/sessions",
            headers=headers,
            json={"allow_host": "biller.test", "business_id": _company(4), "seed_day": "2027-01-30"},
        )
        assert sample_open.status_code == 200
        opened.append(sample_open.json()["id"])
        assert _SESSIONS[opened[-1]]["driver"].seed_day == "2027-01-30"
        other_open = client.post(
            "/sessions",
            headers=headers,
            json={"allow_host": "other.test", "business_id": _company(4), "seed_day": "2027-01-30"},
        )
        assert other_open.status_code == 200
        opened.append(other_open.json()["id"])
        assert _SESSIONS[opened[-1]]["driver"].seed_day == ""
    finally:
        for sid in opened:
            client.delete(f"/sessions/{sid}", headers=headers)
    sent = {}

    class Recording(BrowserClient):
        def _json(self, method, path, payload, timeout=None, step=""):
            sent["body"] = payload
            return {"id": "sid-day"}

    recorder = Recording("http://browser.test", TOKEN)
    recorder.company_id = _company(5)
    recorder.seed_day = "2026-12-22"
    assert recorder.open("biller.test") == "sid-day"
    assert sent["body"]["seed_day"] == "2026-12-22"
    recorder.company_id = "not-a-company"
    recorder.open("biller.test")
    assert "seed_day" not in sent["body"]
    carried = _open_browser(
        {
            "browser_url": "http://browser.test",
            "browser_token": TOKEN,
            "business_id": _company(6),
            "seed_day": "2026-12-24",
            "browser_mode": "server",
        },
        "run-day",
    )
    assert carried.seed_day == "2026-12-24"
    assert carried.company_id == _company(6)
