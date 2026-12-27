"""A pay test that stops says which run and why. Practice still does not unlock."""

from db import DB
from payrun import PayError, _finish_pay_test


def _ready(tmp_path, ai_mode, timeout=40):
    database = DB(tmp_path / "pay-test.db")
    business = database.create_business("demo", 50000, "{}", {})
    spec = {
        "ai_mode": ai_mode,
        "browser_url": "http://127.0.0.1:9",
        "sample_host": "127.0.0.1",
        "sample_origin": "http://127.0.0.1:9",
        "business_id": business,
        "wallet": "desk",
        "mode": "demo",
        "timeout": timeout,
        "model": "mistral-small:24b",
    }
    return database, spec


def test_a_stopped_run_names_the_run_and_the_message(tmp_path, monkeypatch):
    database, spec = _ready(tmp_path, "live", timeout=40)
    waited = []

    def started(_db, _spec):
        return {"id": "run-kept"}

    def wait(_db, _business, _run_id, seconds):
        waited.append(seconds)
        return {"status": "needs_review", "last_message": "Betty stopped: this step isn't allowed."}

    monkeypatch.setattr("payrun.launch", started)
    monkeypatch.setattr("payrun._wait", wait)
    body = _finish_pay_test(database, spec)
    assert waited == [40]
    assert body["passed"] == 0
    assert body["practice"] is False
    assert body["ok"] is False
    assert body["message"] == "Run 1 of 3 needs a person to look. Betty stopped: this step isn't allowed."
    assert "Not tested for paying yet" not in body["message"]


def test_a_start_refusal_is_the_message(tmp_path, monkeypatch):
    database, spec = _ready(tmp_path, "live")

    def refused(_db, _spec):
        raise PayError(403, "Amount is off alert: check it first")

    monkeypatch.setattr("payrun.launch", refused)
    body = _finish_pay_test(database, spec)
    assert body["passed"] == 0
    assert body["message"] == "Run 1 of 3 failed. Amount is off alert: check it first"


def test_a_busy_company_on_the_first_run_still_raises(tmp_path, monkeypatch):
    database, spec = _ready(tmp_path, "live")

    def busy(_db, _spec):
        raise PayError(429, "A pay run is already going.")

    monkeypatch.setattr("payrun.launch", busy)
    try:
        _finish_pay_test(database, spec)
    except PayError as exc:
        assert exc.status == 429
    else:
        raise AssertionError("expected the busy run to raise")


def test_three_practice_passes_keep_the_practice_sentence(tmp_path, monkeypatch):
    database, spec = _ready(tmp_path, "mock")

    def started(_db, _spec):
        return {"id": "run-paid"}

    def wait(_db, _business, _run_id, seconds):
        return {"status": "paid", "last_message": "Paid."}

    monkeypatch.setattr("payrun.launch", started)
    monkeypatch.setattr("payrun._wait", wait)
    body = _finish_pay_test(database, spec)
    assert body["passed"] == 3
    assert body["practice"] is True
    assert body["message"] == "Practice mode: this doesn't unlock real models"


def test_a_practice_stop_keeps_the_practice_sentence_and_the_reason(tmp_path, monkeypatch):
    database, spec = _ready(tmp_path, "mock")

    def started(_db, _spec):
        return {"id": "run-stop"}

    def wait(_db, _business, _run_id, seconds):
        return {"status": "timed_out", "last_message": "The pay run timed out."}

    monkeypatch.setattr("payrun.launch", started)
    monkeypatch.setattr("payrun._wait", wait)
    body = _finish_pay_test(database, spec)
    assert body["passed"] == 0
    assert body["practice"] is True
    assert body["message"] == "Practice mode: this doesn't unlock real models. Run 1 of 3 timed out. The pay run timed out."


def test_a_missing_timeout_uses_the_pay_run_limit(tmp_path, monkeypatch):
    database, spec = _ready(tmp_path, "live")
    spec.pop("timeout")
    waited = []

    def started(_db, _spec):
        return {"id": "run-limit"}

    def wait(_db, _business, _run_id, seconds):
        waited.append(seconds)
        return {"status": "paid", "last_message": "Paid."}

    monkeypatch.setattr("payrun.launch", started)
    monkeypatch.setattr("payrun._wait", wait)
    body = _finish_pay_test(database, spec)
    assert waited == [1800, 1800, 1800]
    assert body["passed"] == 3
    assert body["message"] == "3 of 3 passed. This model can pay."
