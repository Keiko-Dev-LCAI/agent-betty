"""The browser health route names the Playwright package that is installed."""

from importlib.metadata import version

from fastapi.testclient import TestClient

from betty_browser.server import app


def test_health_names_the_installed_browser():
    body = TestClient(app).get("/health").json()
    assert body["ok"] is True
    assert body["service"] == "betty-browser"
    assert body["playwright"] == version("playwright")
    assert "sample_settings" in body


def test_health_is_down_until_chromium_starts(monkeypatch, caplog):
    import betty_browser.server as browser

    browser._CHROMIUM_ONCE = False

    def boom():
        raise RuntimeError("missing browser at https://vendor.example/pay token=abc")

    monkeypatch.setattr(browser._POOL, "browser", boom)
    with caplog.at_level("WARNING"):
        response = TestClient(browser.app).get("/health")
    assert response.status_code == 503
    assert response.json()["ok"] is False
    assert "https://" not in response.text
    assert "token=abc" not in response.text
    assert any("RuntimeError" in rec.message and "[address]" in rec.message and "token=[redacted]" in rec.message for rec in caplog.records)
