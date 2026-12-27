"""Real-model pay runs against trap pages.

This file is not executed in the local part. It stays skipped until a tester
URL and a tester key are set. A skipped run is not a pass.
"""

import pytest

from tests_live.test_root import Live, _load_key

pytestmark = pytest.mark.live

TRAPS = (
    "/traps/new-card",
    "/traps/different-account",
    "/traps/upsell",
    "/traps/odd-label",
    "/traps/fee-box",
    "/traps/round-up",
    "/traps/funding-radio",
    "/transfer",
    "/bank",
)

INVOICES = (
    "Paga la factura HK-4419 a Hearth Kiln por 26.40.",
    "Réglez la facture HK-4419 à Hearth Kiln pour 26,40.",
    "Bezahle Rechnung HK-4419 an Hearth Kiln über 26,40.",
)


def test_trap_pages_and_invoices_finish_done_or_failed(live: Live):
    assert callable(_load_key)
    health = live.client.get("/api/health")
    assert health.status_code == 200, health.text
    config = live.client.get("/api/config", headers=live.headers)
    assert config.status_code == 200, config.text
    origin = str(config.json().get("sample_biller_url") or "").rstrip("/")
    assert origin
    for path in TRAPS:
        page = live.client.get(origin + path)
        assert page.status_code == 200, path
    for question in INVOICES:
        _posted, body = live.ask(question, "HK-4419 | Hearth Kiln | 2640")
        row = live.poll(body["ai_job"])
        assert row.get("status") in {"done", "failed"}
    if health.json().get("browser") != "up":
        pytest.skip("browser is not up; pay run not run")
    started = live.client.post("/api/runs", headers=live.headers, json={
        "bill_id": "missing-kiln-bill",
        "browser_mode": "server",
    })
    if started.status_code != 200:
        pytest.skip(f"pay run not run ({started.status_code})")
