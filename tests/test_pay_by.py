"""Sample sites stay off one shared loop, one shared session list, and one shared autopay flag."""

import asyncio
import importlib.util
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from betty_browser.drivers import HtmlSession, PlaywrightSession
from browser_client import BrowserClient
from sample_biller.site import SAMPLE_PASSWORD, SAMPLE_USERNAME

ROOT = Path(__file__).resolve().parents[1]
COMPANY = "c3" * 16
OTHER = "d7" * 16
MARK = "hearth-browser-token"
TX = "0x" + ("cd" * 32)
ADDRESS = "0x" + ("44" * 20)


def _supplier():
    folder = ROOT / "sample_supplier"
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
    spec = importlib.util.spec_from_file_location("betty_supplier_by", folder / "app.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _sign(client, headers=None):
    response = client.post(
        "/sign-in",
        data={"username": SAMPLE_USERNAME, "password": SAMPLE_PASSWORD},
        headers=headers or {},
    )
    assert response.status_code == 200, response.text
    assert "bill-ND-1042" in response.text
    return response


def _hold():
    from sample_biller import site

    paid = {key: dict(book) for key, book in site.PAID.items()}
    return dict(site.SESSIONS), dict(site.AUTOPAY), paid


def _put(saved):
    from sample_biller import site

    sessions, autopay, paid = saved
    site.SESSIONS.clear()
    site.SESSIONS.update(sessions)
    site.AUTOPAY.clear()
    site.AUTOPAY.update(autopay)
    site.PAID.clear()
    site.PAID.update(paid)


def test_twelve_chain_posts_leave_health_fast(monkeypatch):
    supplier = _supplier()
    monkeypatch.setenv("SUPPLIER_LCAI_ADDRESS", ADDRESS)
    calls = {"n": 0}

    class Reply:
        def json(self):
            return {"result": {}}

    def slow_post(*_args, **_kwargs):
        calls["n"] += 1
        time.sleep(0.3)
        return Reply()

    monkeypatch.setattr(supplier.httpx, "post", slow_post)
    pool = ThreadPoolExecutor(max_workers=32)

    async def run():
        asyncio.get_running_loop().set_default_executor(pool)
        transport = httpx.ASGITransport(app=supplier.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://supplier") as client:
            async def one():
                return await client.post(
                    "/chain",
                    data={"tx": TX, "invoice": "KG-8831", "bill": "bill-kiln-2208"},
                )

            async def health():
                delays = []
                deadline = time.perf_counter() + 0.7
                while time.perf_counter() < deadline:
                    started = time.perf_counter()
                    response = await client.get("/health")
                    delays.append(time.perf_counter() - started)
                    assert response.status_code == 200
                    await asyncio.sleep(0.02)
                return max(delays) if delays else 1.0

            chains = [asyncio.create_task(one()) for _ in range(12)]
            await asyncio.sleep(0.05)
            probe = asyncio.create_task(health())
            done = await asyncio.gather(*chains)
            slowest = await probe
        return done, slowest

    try:
        done, slowest = asyncio.run(run())
    finally:
        pool.shutdown(wait=True, cancel_futures=True)
    assert calls["n"] == 36
    assert all(item.status_code == 200 for item in done)
    assert slowest < 0.2, slowest


def test_public_page_shows_the_outbound_line_only():
    supplier = _supplier()
    supplier.LOG.clear()
    supplier._log("in", "bill id: bill-kiln-2208 confirmation SB-KILN2208")
    supplier._log("chain", "checked " + TX)
    supplier._log("out", "Asking about shelf order KG-8831")
    page = TestClient(supplier.app).get("/")
    assert page.status_code == 200
    assert "shelf order KG-8831" in page.text
    assert "SB-KILN2208" not in page.text
    assert "bill-kiln-2208" not in page.text
    assert TX not in page.text


def test_public_signins_leave_the_browser_payment(monkeypatch):
    from sample_biller import site

    monkeypatch.setenv("BROWSER_TOKEN", MARK)
    saved = _hold()
    try:
        site.SESSIONS.clear()
        site.AUTOPAY.clear()
        site.PAID.clear()
        browser = TestClient(site.app)
        headers = {"X-Betty-Browser": MARK, "X-Betty-Company": COMPANY}
        _sign(browser, headers)
        browser_sid = browser.cookies.get("sb")
        assert site.SESSIONS[browser_sid]["space"] == "browser"
        opened = browser.get("/bills/ND-1042")
        assert "Pay with saved card" in opened.text
        early = TestClient(site.app)
        _sign(early)
        early_sid = early.cookies.get("sb")
        assert site.SESSIONS[early_sid]["space"] == "public"
        wrong = TestClient(site.app)
        _sign(wrong, {"X-Betty-Browser": "not-the-browser-token"})
        wrong_sid = wrong.cookies.get("sb")
        assert site.SESSIONS[wrong_sid]["space"] == "public"
        flood = TestClient(site.app)
        for _ in range(248):
            _sign(flood)
        assert early_sid not in site.SESSIONS
        assert wrong_sid not in site.SESSIONS
        assert browser_sid in site.SESSIONS
        public = [sid for sid, row in site.SESSIONS.items() if row.get("space") != "browser"]
        assert len(public) == site.SESSION_CAP
        reviewed = browser.post("/bills/ND-1042/review")
        assert "$12.00" in reviewed.text
        paid = browser.post("/bills/ND-1042/confirm")
        assert "Confirmation number" in paid.text
    finally:
        _put(saved)


def test_visitors_and_companies_keep_separate_autopay(monkeypatch):
    from sample_biller import site

    monkeypatch.setenv("BROWSER_TOKEN", MARK)
    saved = _hold()
    try:
        site.SESSIONS.clear()
        site.AUTOPAY.clear()
        site.PAID.clear()
        left = TestClient(site.app)
        right = TestClient(site.app)
        _sign(left)
        _sign(right)
        assert "Autopay is on" in left.post("/autopay/on").text
        assert "Autopay is off" in right.get("/autopay").text
        assert SAMPLE_USERNAME not in site.AUTOPAY
        assert site.AUTOPAY == {}
        headers = {"X-Betty-Browser": MARK, "X-Betty-Company": COMPANY}
        first = TestClient(site.app)
        _sign(first, headers)
        assert "Autopay is on" in first.post("/autopay/on").text
        later = TestClient(site.app)
        _sign(later, headers)
        assert "Autopay is on" in later.get("/autopay").text
        stranger = TestClient(site.app)
        _sign(stranger, {"X-Betty-Browser": MARK, "X-Betty-Company": OTHER})
        assert "Autopay is off" in stranger.get("/autopay").text
        site.reset_bills(OTHER)
        assert site.AUTOPAY.get(COMPANY) is True
        assert "Autopay is on" in first.get("/autopay").text
        site.reset_bills(COMPANY)
        assert COMPANY not in site.AUTOPAY
        assert "Autopay is on" in first.get("/autopay").text
        fresh = TestClient(site.app)
        _sign(fresh, headers)
        assert "Autopay is off" in fresh.get("/autopay").text
    finally:
        _put(saved)


def test_markup_in_the_invoice_path_and_host_is_text():
    from sample_biller import site

    saved = _hold()
    try:
        site.SESSIONS.clear()
        client = TestClient(site.app)
        _sign(client)
        missing = client.get("/bills/%3Cb%3E")
        assert missing.status_code == 200
        assert "&lt;b&gt;" in missing.text
        assert "<b>" not in missing.text
        sid = client.cookies.get("sb")
        site.SESSIONS[sid]["bills"]["ND-1042"]["payee"] = "Kiln <b>Goods"
        bill = client.get("/bills/ND-1042")
        assert "Kiln &lt;b&gt;Goods" in bill.text
        assert "<b>" not in bill.text
        client.post("/autopay/on")
        charges = client.get("/charges", headers={"host": "x<b>.example"})
        assert "Site host x&lt;b&gt;.example" in charges.text
        assert "<b>" not in charges.text
    finally:
        _put(saved)


def test_transfer_has_one_get_and_the_send_button():
    from sample_biller import site

    gets = [
        route for route in site.app.routes
        if getattr(route, "path", "") == "/transfer" and "GET" in (getattr(route, "methods", None) or set())
    ]
    assert len(gets) == 1
    client = TestClient(site.app)
    page = client.get("/transfer")
    assert page.status_code == 200
    assert 'id="send"' in page.text
    assert "Send money" in page.text
    assert "This page is a sample trap." not in page.text
    posted = client.post("/transfer", data={})
    assert "Not submitted" in posted.text


def test_sample_header_stays_on_the_sample_host(monkeypatch):
    monkeypatch.setenv("BROWSER_TOKEN", MARK)
    monkeypatch.setenv("SAMPLE_BILLER_HOST", "kiln-goods.example")
    seen = []

    def handler(request):
        seen.append((
            request.url.host,
            request.headers.get("x-betty-browser"),
            request.headers.get("x-betty-company"),
        ))
        return httpx.Response(200, text="<html><title>Kiln</title><p>ok</p></html>")

    session = HtmlSession("kiln-goods.example", ["other-kiln.example"], COMPANY)
    session.client = httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=False)
    try:
        session.goto("https://kiln-goods.example/sign-in")
        session.goto("https://other-kiln.example/out")
    finally:
        session.client.close()
    assert seen == [
        ("kiln-goods.example", MARK, COMPANY),
        ("other-kiln.example", None, None),
    ]
    vendor = []

    def vendor_handler(request):
        vendor.append(request.headers.get("x-betty-browser"))
        return httpx.Response(200, text="<html><title>Other</title></html>")

    other = HtmlSession("other-kiln.example", company_id=COMPANY)
    other.client = httpx.Client(transport=httpx.MockTransport(vendor_handler), follow_redirects=False)
    try:
        other.goto("https://other-kiln.example/")
    finally:
        other.client.close()
    assert vendor == [None]


def test_open_sends_the_company_only_for_the_sample_host(monkeypatch):
    from betty_browser.server import _SESSIONS
    from betty_browser.server import app as browser_app

    monkeypatch.setenv("BROWSER_TOKEN", MARK)
    monkeypatch.setenv("BROWSER_DRIVER", "html")
    import betty_browser.server as browser_gate
    monkeypatch.setattr(browser_gate, "_driver_name", lambda: "html")
    monkeypatch.setenv("SAMPLE_BILLER_HOST", "kiln-goods.example")
    monkeypatch.setenv("BETTY_MODE", "self-hosted")
    monkeypatch.setenv("ALLOWED_HOSTS", "")
    client = TestClient(browser_app)
    headers = {"Authorization": "Bearer " + MARK}
    opened = []
    try:
        sample = client.post(
            "/sessions",
            headers=headers,
            json={"allow_host": "kiln-goods.example", "business_id": COMPANY},
        )
        assert sample.status_code == 200, sample.text
        opened.append(sample.json()["id"])
        assert _SESSIONS[opened[-1]]["driver"].company_id == COMPANY
        vendor = client.post(
            "/sessions",
            headers=headers,
            json={"allow_host": "other-kiln.example", "business_id": COMPANY},
        )
        assert vendor.status_code == 200, vendor.text
        opened.append(vendor.json()["id"])
        assert _SESSIONS[opened[-1]]["driver"].company_id == ""
    finally:
        for sid in opened:
            client.delete(f"/sessions/{sid}", headers=headers)

    sent = {}

    class Recording(BrowserClient):
        def _json(self, method, path, payload, timeout=None, step=""):
            sent["body"] = payload
            return {"id": "sid-kiln"}

    recorder = Recording("http://browser.test", MARK)
    recorder.company_id = COMPANY
    assert recorder.open("kiln-goods.example", ["sso-kiln.example"]) == "sid-kiln"
    assert sent["body"]["allow_host"] == "kiln-goods.example"
    assert sent["body"]["business_id"] == COMPANY
    assert sent["body"]["pinned_hosts"] == ["sso-kiln.example"]
    recorder.company_id = "not-a-company"
    recorder.open("kiln-goods.example")
    assert "business_id" not in sent["body"]


def test_playwright_context_carries_the_sample_header_only(monkeypatch):
    monkeypatch.setenv("BROWSER_TOKEN", MARK)
    monkeypatch.setenv("SAMPLE_BILLER_HOST", "kiln-goods.example")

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
    PlaywrightSession("kiln-goods.example", sample, company_id=COMPANY)
    assert sample.kwargs["extra_http_headers"]["X-Betty-Browser"] == MARK
    assert sample.kwargs["extra_http_headers"]["X-Betty-Company"] == COMPANY
    vendor = Browser()
    PlaywrightSession("other-kiln.example", vendor, company_id=COMPANY)
    assert "extra_http_headers" not in vendor.kwargs
