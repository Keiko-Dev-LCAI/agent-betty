"""First-run setup flags. Plain steps only: no company content."""

import shutil
import sqlite3
import subprocess

from eth_account import Account
from eth_account.messages import encode_defunct

from db import DB
from setupstate import public
from tests.test_api import _accept, _agree_and_pin, _fresh, _sign_in

ROOT = __import__("pathlib").Path(__file__).resolve().parents[1]


def _verified(client, key=None):
    account = Account.from_key(key or ("0x" + "11" * 32))
    nonce = client.post("/api/auth/nonce", json={"wallet": account.address})
    assert nonce.status_code == 200, nonce.text
    message = nonce.json()["message"]
    signed = Account.sign_message(encode_defunct(text=message), account.key)
    verified = client.post("/api/auth/verify", json={
        "wallet": account.address,
        "message": message,
        "signature": signed.signature.hex(),
        "device_id": "device-setup",
    })
    assert verified.status_code == 200, verified.text
    token = verified.json()["token"]
    return verified.json(), {"Authorization": "Bearer " + token}


def test_new_business_first_sign_in_needs_setup(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    body, headers = _verified(client)
    assert body["created_business"] is True
    assert body["setup_needed"] is True
    _agree_and_pin(client, headers)
    me = client.get("/api/me", headers=headers)
    assert me.status_code == 200, me.text
    setup = me.json()["setup"]
    assert setup["needed"] is True
    assert setup["done"] == 0
    assert setup["dismissed"] is False
    assert "blocked" not in setup


def test_skip_and_look_around_do_not_block(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    import server
    business_id = client.get("/api/me", headers=headers).json()["business_id"]
    before = len(server.app.state.box.db.activity(business_id))
    skipped = client.post("/api/setup", headers=headers, json={"action": "skip", "step": 3})
    assert skipped.status_code == 200, skipped.text
    assert skipped.json()["setup"]["steps"]["3"] == 0
    assert skipped.json()["setup"]["needed"] is True
    assert len(server.app.state.box.db.activity(business_id)) == before
    listed = client.get("/api/records", headers=headers)
    assert listed.status_code == 200, listed.text
    saved = client.post("/api/records", headers=headers, json={
        "kind": "note", "iv": "iviviviviviviviv", "ciphertext": "bm90LWJsb2NrZWQ=",
    })
    assert saved.status_code == 200, saved.text


def test_card_goes_away_when_done_or_dismissed(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    for step in (1, 2, 4):
        done = client.post("/api/setup", headers=headers, json={"action": "done", "step": step})
        assert done.status_code == 200, done.text
    partial = client.get("/api/me", headers=headers).json()["setup"]
    assert partial["done"] == 3
    assert partial["needed"] is True
    dismissed = client.post("/api/setup", headers=headers, json={"action": "dismiss"})
    assert dismissed.status_code == 200, dismissed.text
    assert dismissed.json()["setup"]["needed"] is False
    assert dismissed.json()["setup"]["dismissed"] is True
    import server
    business_id = client.get("/api/me", headers=headers).json()["business_id"]
    actions = [row["action"] for row in server.app.state.box.db.activity(business_id)]
    assert actions.count("setup_step_done") == 3
    assert "setup_dismissed" in actions

    other = _fresh(monkeypatch, tmp_path / "done")
    _owner2, headers2 = _sign_in(other)
    _agree_and_pin(other, headers2)
    for step in range(1, 6):
        assert other.post("/api/setup", headers=headers2, json={"action": "done", "step": step}).status_code == 200
    finished = other.get("/api/me", headers=headers2).json()["setup"]
    assert finished["done"] == 5
    assert finished["needed"] is False
    assert finished["dismissed"] is False


def test_approver_does_not_get_owner_steps(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, owner_headers = _sign_in(client)
    _agree_and_pin(client, owner_headers, "2468")
    approver = Account.from_key("0x" + "33" * 32)
    invited = client.post("/api/members/invite", headers=owner_headers, json={
        "wallet": approver.address, "payment_pin": "2468",
    })
    assert invited.status_code == 200, invited.text
    _accept(client, "0x" + "33" * 32, invited.json()["business_id"])
    body, approver_headers = _verified(client, "0x" + "33" * 32)
    assert body["setup_needed"] is False
    assert body["role"] == "approver"
    me = client.get("/api/me", headers=approver_headers)
    steps = me.json()["setup"]["steps"]
    assert steps == {}
    for owner_step in ("2", "3", "5"):
        assert owner_step not in steps
    forbidden = client.post("/api/setup", headers=approver_headers, json={"action": "done", "step": 2})
    assert forbidden.status_code == 403


def test_existing_demo_company_is_marked_done(tmp_path):
    path = tmp_path / "old.db"
    conn = sqlite3.connect(path)
    conn.execute(
        """CREATE TABLE businesses (
          id TEXT PRIMARY KEY,
          mode TEXT NOT NULL,
          created_at TEXT NOT NULL,
          last_use TEXT NOT NULL,
          spending_limit_cents INTEGER NOT NULL,
          rules_json TEXT NOT NULL,
          model_pay TEXT,
          model_read TEXT,
          model_review TEXT,
          model_chat TEXT,
          blob_bytes INTEGER NOT NULL DEFAULT 0
        )"""
    )
    conn.execute(
        """INSERT INTO businesses(id, mode, created_at, last_use, spending_limit_cents, rules_json)
           VALUES('sample-co', 'demo', '2026-12-01T00:00:00Z', '2026-12-01T00:00:00Z', 10000, '{}')"""
    )
    conn.commit()
    conn.close()
    database = DB(path)
    row = database.business("sample-co")
    shown = public(row["setup_json"], "owner")
    assert shown["needed"] is False
    assert shown["done"] == 5
    fresh = database.create_business("demo", 10000, "{}", {})
    created = public(database.business(fresh)["setup_json"], "owner")
    assert created["needed"] is True
    assert created["done"] == 0
    database.close()


def test_pays_ack_is_stored_and_does_not_count_as_a_step(monkeypatch, tmp_path):
    from setupstate import parse

    assert parse(None)["pays"] == 0
    assert parse("{}")["pays"] == 0
    assert parse('{"1":1}')["pays"] == 0
    kept = parse('{"pays":1,"1":0,"2":0,"3":0,"4":0,"5":0,"dismissed":0}')
    assert kept["pays"] == 1
    assert sum(kept[str(step)] for step in range(1, 6)) == 0

    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    before = client.get("/api/me", headers=headers).json()["setup"]
    assert before["done"] == 0
    assert before["pays"] is False
    acked = client.post("/api/setup", headers=headers, json={"action": "pays"})
    assert acked.status_code == 200, acked.text
    setup = acked.json()["setup"]
    assert setup["pays"] is True
    assert setup["done"] == 0
    assert setup["needed"] is True
    again = client.get("/api/me", headers=headers).json()["setup"]
    assert again["pays"] is True
    assert again["done"] == 0


def test_who_pays_box_matches_on_readme_landing_and_setup():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    view = (ROOT / "static" / "js" / "view.js").read_text(encoding="utf-8")
    app = (ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")
    phrases = [
        "You run your own copy, and you pay for and set up your own services. Agent Betty (and its maker) never pays for them, never holds your keys, logins or money.",
        # The old lines showed 0.05 as a current "about", and called the
        # 2026-12-17 measurement "today's size". A price now carries the date
        # it was read. Today's Lightchain fee was not on the fee page.
        "your own Lightchain API key, with LCAI prepaid from your wallet. On 2026-12-15 the fee was 0.05 LCAI per job. One sample payment on 2026-12-16 used 3 jobs (0.15 LCAI). Today's fee is not copied here. Set a spend cap on the key.",
        "your own Railway account (Hobby is $5 a month and includes $5 of use, read on 2026-12-23; one measurement on 2026-12-17 was about $6.70 a month of use, so a copy that size costs a little over $5), or Docker on your own computer for $0 hosting.",
        "Chrome mode (preview):",
        "free. It runs on your own computer.",
        "Optional extras you add yourself later",
        "(any outside service an add-on needs, e.g. a search API key): your own account and key, set in your own .env. None are needed for bill pay.",
        "The demo at agentbetty.win",
        "is sample data on the maker's key with a small daily cap. It's for trying, not for running a business.",
        "One measurement, read on 2026-12-17 from a 7-day Railway estimate: the browser was about 549 MB, about $5.40 a month at that size, and the app was about 131 MB, about $1.30 a month. Together that is about $6.70 a month of usage.",
    ]
    for phrase in phrases:
        assert phrase in readme, phrase
        assert phrase in view, phrase
    assert readme.index(phrases[0]) < readme.index("Agent Betty is open-source")
    landing = view[view.index("function landing"):view.index("function demoTerms")]
    assert "whoPaysBox" not in landing
    assert landing.index('class="lede"') < landing.index('data-action="sign-in"')
    assert "What it costs to run" in landing
    for word in ("ciphertext", "ACH", "API key", "AIVM", "Railway", "Docker", ".env", "mistral"):
        assert word not in landing
    assert "not measured" not in landing
    panel = view[view.index("function setupPanel"):view.index("function setupCard")]
    owner = panel[panel.index("whoPaysBox(s, true)"):]
    assert owner.index("whoPaysBox(s, true)") < owner.index("<h1>")
    assert "Got it" in view
    assert 'S.error = "Tick Got it before you save."' in app
    assert 'localStorage.getItem("ab.paysAck")' in app
    assert 'action="pays-ack"' in view or 'data-action="pays-ack"' in view
    example = (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
    keys = [
        "LIGHTCHAIN_API_KEY",
        "OWNER_WALLET",
        "SESSION_SECRET",
        "VAPID_PUBLIC_KEY",
        "VAPID_PRIVATE_KEY",
        "BROWSER_TOKEN",
        "SAMPLE_BILLER_RESET_TOKEN",
        "DEMO_ADMIN_WALLETS",
    ]
    for key in keys:
        line = next(row for row in example if row.startswith(key + "="))
        assert line == f"{key}=", line
        above = example[example.index(line) - 1]
        assert "Yours" in above, key


def test_setup_card_hides_when_done_or_dismissed():
    node = shutil.which("node")
    assert node, "node is required"
    script = """
import { showSetupCard, visibleSteps } from "./static/js/setup.js";
if (!showSetupCard({ needed: true, dismissed: false, done: 4 }, "owner")) process.exit(2);
if (showSetupCard({ needed: true, dismissed: true, done: 4 }, "owner")) process.exit(3);
if (showSetupCard({ needed: false, dismissed: false, done: 5 }, "owner")) process.exit(4);
if (showSetupCard({ needed: true, dismissed: false, done: 0 }, "approver")) process.exit(5);
const steps = visibleSteps("approver");
if (steps.includes(2) || steps.includes(3) || steps.includes(5)) process.exit(6);
if (!visibleSteps("owner").includes(3)) process.exit(7);
console.log("ok");
"""
    ran = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        [node, "--input-type=module", "--eval", script],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert ran.returncode == 0, ran.stderr
    assert ran.stdout.strip() == "ok"
    view = (ROOT / "static" / "js" / "view.js").read_text(encoding="utf-8")
    assert "Save & next" in view
    assert "Skip for now" in view
    pins = (ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")
    start = pins.index("async function saveSetupPins")
    body = pins[start:pins.index("async function loadApproverCard")]
    assert body.index('S.screen = "wait"') < body.index('"/api/members/wrap"')
    assert "Look around first" in view
    assert "Setup ${progress.done} of ${progress.total} done" in view
