"""Owner and tester wallets use a separate daily allowance."""

from datetime import datetime
from zoneinfo import ZoneInfo

from eth_account import Account

from budget import DemoBudget, utc_day
from db import DB
from tests.aiwait import finish
from tests.test_api import _accept, _agree_and_pin, _fresh, _sign_in


def _ask(client, headers, text="What is due?"):
    return client.post("/api/ask", headers=headers, json={"mode": "data", "question": text, "excerpts": ""})


def test_seed_does_not_restore_a_removed_wallet(tmp_path):
    database = DB(tmp_path / "seed.db")
    wallet = "0x" + "ab" * 20
    database.seed_testers([wallet])
    assert database.remove_tester(wallet) is True
    database.seed_testers([wallet])
    assert database.tester_wallets() == []


def test_tester_lcai_does_not_use_the_public_ledger(tmp_path):
    database = DB(tmp_path / "lcai.db")

    class Inner:
        def model_for(self, _job):
            return "mistral-small:24b"

        def chat(self, *_args, **_kwargs):
            return {"cost_milli": 40, "job_id": "j-public"}

    DemoBudget(Inner(), database, 8).chat("chat", [])
    DemoBudget(Inner(), database, 20, table="tester_lcai").chat("chat", [])
    day = utc_day()
    assert database.lcai_snapshot(day)[0] > 0
    public_milli = database.lcai_snapshot(day)[0]
    assert database.lcai_snapshot(day, "tester_lcai")[0] == public_milli
    assert database.reserve_lcai(day, 8000, 8000) is False
    assert database.reserve_lcai(day, 1000, 20000, "tester_lcai") is True
    assert database.lcai_snapshot(day)[0] == public_milli


def test_public_stops_and_tester_uses_the_other_cap(monkeypatch, tmp_path):
    owner_key = "0x" + "11" * 32
    public_key = "0x" + "33" * 32
    tester_key = "0x" + "44" * 32
    owner = Account.from_key(owner_key)
    tester = Account.from_key(tester_key)
    client = _fresh(
        monkeypatch, tmp_path, mode="demo", owner=owner.address, key="test-key", DEMO_PUBLIC="1",
        DEMO_DAILY_JOB_CAP="1", DEMO_ASK_PER_WALLET_PER_DAY="10", TESTER_DAILY_JOB_CAP="1",
        BETTY_TESTER_WALLETS=tester.address,
    )
    import server

    class Stub:
        def chat(self, job, messages, max_tokens=256, require_json=True):
            return {
                "content": '{"answer":"Due on Friday.","kind":"question","event":null,"bills_used":[],"total_cents":null}',
                "job_id": "chatcmpl-quota",
                "cost_milli": 1,
                "delivered": True,
            }

    monkeypatch.setattr(server, "_client", lambda *args, **kwargs: Stub())
    _owner, owner_headers = _sign_in(client, owner_key)
    _agree_and_pin(client, owner_headers, "482913")
    _public, public_headers = _sign_in(client, public_key)
    _agree_and_pin(client, public_headers, "482913")
    _tester, tester_headers = _sign_in(client, tester_key)
    _agree_and_pin(client, tester_headers, "482913")
    database = client.app.state.box.db
    day = datetime.now(ZoneInfo("America/New_York")).date().isoformat()

    first = finish(client, _ask(client, public_headers), public_headers)
    assert first.status_code == 200, first.text
    blocked = _ask(client, public_headers)
    assert blocked.status_code == 429
    assert "This free demo has reached its number of tries for today." in blocked.text
    assert database.job_total(day) == 1
    assert database._one("SELECT n FROM demo_jobs WHERE day=? AND wallet=?", (day, tester.address.lower())) is None

    allowed = finish(client, _ask(client, tester_headers), tester_headers)
    assert allowed.status_code == 200, allowed.text
    assert database.job_total(day) == 1
    assert database.job_total(day, "tester_jobs") == 1
    assert database._one("SELECT n FROM demo_ask_runs WHERE wallet=?", (tester.address.lower(),)) is None
    stopped = _ask(client, tester_headers)
    assert stopped.status_code == 429
    assert "This tester wallet has used its number of tries for today." in stopped.text
    assert database.job_total(day, "tester_jobs") == 1

    stranger = client.get("/api/settings/demo-caps", headers=public_headers)
    assert stranger.status_code == 403
    stranger_post = client.post("/api/settings/demo-caps", headers=public_headers, json={"public_job_cap": 9, "payment_pin": "482913"})
    assert stranger_post.status_code == 403
    approver = Account.from_key("0x" + "55" * 32)
    invited = client.post("/api/members/invite", headers=owner_headers, json={"wallet": approver.address, "payment_pin": "482913"})
    assert invited.status_code == 200, invited.text
    _accept(client, "0x" + "55" * 32, invited.json()["business_id"])
    _person, approver_headers = _sign_in(client, "0x" + "55" * 32)
    _agree_and_pin(client, approver_headers, "1357")
    assert client.get("/api/settings/demo-caps", headers=approver_headers).status_code == 403
    assert client.post("/api/settings/demo-caps", headers=approver_headers, json={"tester_job_cap": 9, "payment_pin": "1357"}).status_code == 403
    preview = client.post("/api/demo/preview", headers=owner_headers, json={"role": "approver"})
    assert preview.status_code == 200, preview.text
    assert client.get("/api/settings/demo-caps", headers=owner_headers).status_code == 403
    client.post("/api/demo/preview", headers=owner_headers, json={"role": "owner"})

    opened = client.get("/api/settings/demo-caps", headers=owner_headers)
    assert opened.status_code == 200, opened.text
    assert opened.json()["public_job_cap"] == 1
    assert opened.json()["tester_job_cap"] == 1
    assert tester.address.lower() in opened.json()["testers"]
    assert "public_jobs_today" in opened.json()
    no_pin = client.post("/api/settings/demo-caps", headers=owner_headers, json={"tester_job_cap": 3})
    assert no_pin.status_code == 400
    assert no_pin.json()["detail"] == "Enter your payment PIN."
    bad = client.post("/api/settings/demo-caps", headers=owner_headers, json={"payment_pin": "482913", "add_tester": "0x1234"})
    assert bad.status_code == 422, bad.text
    assert bad.json()["detail"] == "That request was not valid: add_tester"
    raised = client.post("/api/settings/demo-caps", headers=owner_headers, json={"payment_pin": "482913", "tester_job_cap": 3, "public_job_cap": 1})
    assert raised.status_code == 200, raised.text
    assert raised.json()["tester_job_cap"] == 3
    removed = client.post("/api/settings/demo-caps", headers=owner_headers, json={"payment_pin": "482913", "remove_tester": tester.address})
    assert removed.status_code == 200, removed.text
    assert tester.address.lower() not in removed.json()["testers"]
    again = _ask(client, tester_headers)
    assert again.status_code == 429
    assert database._one("SELECT n FROM demo_jobs WHERE day=? AND wallet=?", (day, tester.address.lower())) is None
    actions = [row["action"] for row in database.activity(client.get("/api/me", headers=owner_headers).json()["business_id"])]
    assert "demo_cap" in actions
    assert "tester_wallet" in actions
    config = client.get("/api/config").json()
    assert "testers" not in config
    assert tester.address.lower() not in str(config).lower()
    assert config["demo_daily_job_cap"] == 1
    assert config["demo_lcai_cap"] == 8
