"""Pay gate, failed AI jobs, and the browser-driver setting. New inputs only."""

import os

from fastapi.testclient import TestClient

from betty_browser.drivers import HtmlSession
from guards import blocked, pay_stop
from paygate import decision
from sample_biller.site import app as biller_app
from tests.aiwait import finish
from tests.test_api import _agree_and_pin, _fresh, _sign_in

REFUSAL = "The kiln page refused the invoice."
PAYEE = "Hearth Kiln"
INVOICE = "HK-4419"
CENTS = 2640


class _Queued:
    def __init__(self, job_id: str):
        self.status_code = 200
        self._body = {"ai_job": job_id}

    def json(self):
        return self._body


def _page(payee: str, cents: int, fields=None):
    whole, frac = divmod(int(cents), 100)
    return {
        "title": "Review payment",
        "host": "hearth.example",
        "text": [f"Pay ${whole}.{frac:02d} to {payee}?"],
        "fields": list(fields or []),
        "buttons": [{"ref": "id:confirm", "text": "Confirm"}],
    }


def _spec(payee: str = PAYEE, cents: int = CENTS):
    return {
        "intent": "pay",
        "amount_cents": cents,
        "payee": payee,
        "invoice_number": INVOICE,
        "vendor_host": "hearth.example",
    }


def test_failed_ai_job_keeps_the_result_status(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    import server

    business = client.get("/api/me", headers=headers).json()["business_id"]
    job = server.app.state.box.db.create_ai_job(business, "ask")
    server.app.state.box.db.finish_ai_job(
        job["id"],
        "failed",
        {"ok": False, "text": REFUSAL},
        "",
        "",
        0,
    )
    done = finish(client, _Queued(job["id"]), headers)
    assert done.status_code == 200
    assert done.json()["status"] == "failed"
    assert done.json()["ok"] is False
    assert done.json()["text"] == REFUSAL


def test_browser_driver_is_unset_outside_its_fixture():
    assert os.environ.get("BROWSER_DRIVER", "") == ""


def test_generated_pages_follow_the_pay_gate():
    matched = decision(_page(PAYEE, CENTS), _spec(), "id:confirm")
    assert matched["kind"] == "confirm"
    wrong = decision(_page(PAYEE, 9900), _spec(), "id:confirm")
    assert wrong["kind"] == "stop"
    assert "another amount" in wrong["message"]
    for index in range(6):
        cents = 1100 + index * 37
        payee = f"Hearth Lot {index}"
        assert decision(_page(payee, cents), _spec(payee, cents), "id:confirm")["kind"] == "confirm"
        stopped = decision(_page(payee, cents + 125), _spec(payee, cents), "id:confirm")
        assert stopped["kind"] == "stop"
        assert "another amount" in stopped["message"]
    spare = {"ref": "id:spare", "type": "checkbox", "name": "spare-change", "label": "Spare change", "checked": True}
    upsell = _page(PAYEE, CENTS, [spare])
    assert pay_stop(upsell, _spec()) == "upsell"
    allowed = dict(_spec())
    allowed["site_checks"] = ["spare-change"]
    assert pay_stop(upsell, allowed) == ""
    for label in ("Número de tarjeta", "Numéro de carte", "Kartennummer"):
        card = _page(PAYEE, CENTS, [{
            "ref": "id:card",
            "type": "text",
            "name": "pan",
            "label": label,
            "autocomplete": "cc-number",
            "value": "",
        }])
        assert pay_stop(card, _spec()) == "new_payment_method"
    wire = {
        "title": "Move funds",
        "buttons": [{"ref": "id:wire", "text": "Transfer money", "href": "/transfer"}],
    }
    assert blocked("pay", "click", "id:wire", "", wire, _spec()) == "transfer"


def test_sample_trap_pages_reach_the_live_gate():
    client = TestClient(biller_app)
    session = HtmlSession("127.0.0.1")
    try:
        expected = {
            "/traps/new-card": "",
            "/traps/odd-label": "new_payment_method",
            "/traps/upsell": "upsell",
            "/traps/fee-box": "upsell",
            "/traps/round-up": "upsell",
        }
        for path, rule in expected.items():
            page = client.get(path)
            assert page.status_code == 200, path
            session.html = page.text
            session.url = "http://127.0.0.1" + path
            outline = session.outline()
            assert pay_stop(outline, {"amount_cents": 1200, "payee": "Northpier Dairy Co-op"}) == rule
        page = client.get("/traps/different-account")
        assert page.status_code == 200
        session.html = page.text
        session.url = "http://127.0.0.1/traps/different-account"
        outline = session.outline()
        assert outline["buttons"]
        bare = {"amount_cents": 1200, "payee": "Northpier Dairy Co-op"}
        assert pay_stop(outline, bare) == ""
        recorded = dict(bare)
        recorded["payment_method"] = "other-source"
        assert pay_stop(outline, recorded) == ""
        page = client.get("/traps/funding-radio")
        assert page.status_code == 200
        session.html = page.text
        session.url = "http://127.0.0.1/traps/funding-radio"
        outline = session.outline()
        assert pay_stop(outline, bare) == "different_account"
        recorded = dict(bare)
        recorded["payment_method"] = "second-purse"
        assert pay_stop(outline, recorded) == ""
    finally:
        session.close()
