"""Messages store ciphertext and ids. A message cannot start a payment."""

import shutil
import subprocess
from pathlib import Path

from eth_account import Account

import messages as inbox
import payrun
import server
from tests.buildnum import strip_build
from tests.test_api import _accept, _act, _agree_and_pin, _bill, _fresh, _sign_in

ROOT = Path(__file__).resolve().parents[1]
IV = "iviviviviviv"
CT = "abcdefghijk"
MARKER = "pay ND-1042"
NAME = "Northpier Dairy Co-op"


def test_a_finished_pay_notes_paid_and_a_policy_excerpt_is_server_side():
    seen = []

    def hook(kind, bill, run):
        seen.append((kind, bill, run))

    payrun._note_betty({"on_event": hook, "bill_id": "b-1"}, "paid", "run-1")
    payrun._note_betty({"on_event": hook, "bill_id": "b-1"}, "failed", "run-2")
    payrun._note_policy({"on_event": hook, "bill_id": "b-1", "policy": "Keep flour under the weekly cap."}, "run-3")
    payrun._note_policy({"on_event": hook, "bill_id": "b-1", "policy": "   "}, "run-4")
    assert seen == [("paid", "b-1", "run-1"), ("policy", "b-1", "run-3")]


def test_push_text_is_generic():
    assert inbox.PUSH_TEXT == "Agent Betty: you have a new message."
    assert "ND-1042" not in inbox.PUSH_TEXT
    assert NAME not in inbox.PUSH_TEXT


def test_message_is_ciphertext_and_cannot_pay(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    pushed = []
    monkeypatch.setattr(server, "_push", lambda *args, **kwargs: pushed.append(args))
    refused = client.post("/api/messages", headers=headers, json={
        "channel": "team", "text": MARKER,
    })
    assert refused.status_code == 422, refused.text
    assert refused.json()["detail"] == "That request was not valid: text"
    business = _business(client, headers)
    assert client.app.state.box.db.recent_runs(business) == []
    saved = client.post("/api/messages", headers=headers, json={
        "channel": "team", "iv": IV, "ciphertext": CT, "note": MARKER,
    })
    assert saved.status_code == 422, saved.text
    assert saved.json()["detail"] == "That request was not valid: note"
    assert MARKER.encode() not in (tmp_path / "agentbetty.db").read_bytes()
    ok = client.post("/api/messages", headers=headers, json={"channel": "team", "iv": IV, "ciphertext": CT})
    assert ok.status_code == 200, ok.text
    raw = (tmp_path / "agentbetty.db").read_bytes()
    assert MARKER.encode() not in raw
    assert client.app.state.box.db.recent_runs(business) == []
    sneaky = client.post("/api/messages/event", headers=headers, json={
        "type": "paid", "bill_id": "b-open", "name": NAME, "amount": "12.00",
    })
    assert sneaky.status_code == 404, sneaky.text
    raw = (tmp_path / "agentbetty.db").read_bytes()
    assert NAME.encode() not in raw
    assert b"12.00" not in raw
    assert not [item for item in client.app.state.box.db.messages(business) if item["channel"] == "betty"]
    made = _bill(
        client, headers, "b-hx",
        amount_cents=8800, payee="Harbor Mill", invoice_number="HX-4401",
        vendor_site="https://pay.example.test/bills/HX-4401",
    )
    approved = _act(
        client, headers, "b-hx", rev=made["rev"], amount_cents=8800,
        payee="Harbor Mill", invoice_number="HX-4401", vendor_site="https://pay.example.test/bills/HX-4401",
    )
    assert approved.status_code == 200, approved.text
    row = [item for item in client.app.state.box.db.messages(business) if item["channel"] == "betty"][-1]
    assert row["event_type"] == "approved"
    assert row["event_bill"] == "b-hx"
    assert row["ciphertext"] == ""
    assert pushed
    muted = client.post("/api/settings/notifications", headers=headers, json={"muted": ["approved"]})
    assert muted.status_code == 200, muted.text
    pushed.clear()
    second = _bill(
        client, headers, "b-hx2",
        amount_cents=8800, payee="Harbor Mill", invoice_number="HX-4401",
        vendor_site="https://pay.example.test/bills/HX-4401",
    )
    again = _act(
        client, headers, "b-hx2", rev=second["rev"], amount_cents=8800,
        payee="Harbor Mill", invoice_number="HX-4401", vendor_site="https://pay.example.test/bills/HX-4401",
    )
    assert again.status_code == 200, again.text
    assert pushed == []
    listed = client.get("/api/messages", headers=headers)
    assert listed.status_code == 200
    assert "approved" in listed.json()["muted"]
    assert all(item["event_type"] in {"", "approved"} for item in listed.json()["messages"])


def test_direct_message_is_hidden_from_a_third_member(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, owner_headers = _sign_in(client)
    _agree_and_pin(client, owner_headers, "2468")
    first = Account.from_key("0x" + "33" * 32)
    second = Account.from_key("0x" + "55" * 32)
    for person, pin in ((first, "1357"), (second, "2468")):
        invited = client.post("/api/members/invite", headers=owner_headers, json={
            "wallet": person.address, "payment_pin": "2468",
        })
        assert invited.status_code == 200, invited.text
        _accept(client, person, invited.json()["business_id"])
        shared = client.post("/api/members/wrap", headers=owner_headers, json={
            "payment_pin": "2468",
            "wraps": [{"member_id": invited.json()["id"], "wrapped_bdk": "wrapped-key-blob!!"}],
        })
        assert shared.status_code == 200, shared.text
    _one, first_headers = _sign_in(client, "0x" + "33" * 32)
    _agree_and_pin(client, first_headers, "1357")
    _two, second_headers = _sign_in(client, "0x" + "55" * 32)
    _agree_and_pin(client, second_headers, "2468")
    team = client.get("/api/team", headers=owner_headers).json()["members"]
    first_id = next(row["id"] for row in team if row["wallet"].lower() == first.address.lower())
    pushed = []
    monkeypatch.setattr(server, "_push", lambda *args, **kwargs: pushed.append(args))
    saved = client.post("/api/messages", headers=owner_headers, json={
        "channel": "direct",
        "recipient_id": first_id,
        "iv": IV,
        "ciphertext": CT,
        "copy_iv": IV,
        "copy_cipher": CT + "copy",
    })
    assert saved.status_code == 200, saved.text
    assert pushed and pushed[0][3] == inbox.PUSH_TEXT
    assert MARKER not in str(pushed)
    mine = client.get("/api/messages", headers=first_headers).json()["messages"]
    assert any(row["id"] == saved.json()["id"] for row in mine)
    other = client.get("/api/messages", headers=second_headers).json()["messages"]
    assert all(row["id"] != saved.json()["id"] for row in other)
    team_post = client.post("/api/messages", headers=owner_headers, json={"channel": "team", "iv": IV, "ciphertext": CT})
    assert team_post.status_code == 200, team_post.text
    removed = client.delete(f"/api/messages/{team_post.json()['id']}", headers=first_headers)
    assert removed.status_code == 403
    gone = client.delete(f"/api/messages/{team_post.json()['id']}", headers=owner_headers)
    assert gone.status_code == 200, gone.text
    assert client.app.state.box.db.recent_runs(_business(client, owner_headers)) == []


def test_direct_seal_is_not_the_business_key(tmp_path):
    node = shutil.which("node")
    assert node
    folder = tmp_path / "js"
    folder.mkdir()
    for name in ("crypto.js", "format.js", "messages.js", "program.js"):
        text = (ROOT / "static" / "js" / name).read_text(encoding="utf-8")
        (folder / name).write_text(strip_build(text), encoding="utf-8")
    script = r"""
import { generateMemberKeys, exportPublic, importPublic, makeBdk, decryptJson } from "./crypto.js";
import { sealDirect, openDirect, bettyLine, unreadCount, PUSH_TEXT } from "./messages.js";
const a = await generateMemberKeys();
const b = await generateMemberKeys();
const c = await generateMemberKeys();
const aPub = await importPublic(await exportPublic(a.publicKey));
const bPub = await importPublic(await exportPublic(b.publicKey));
const cPub = await importPublic(await exportPublic(c.publicKey));
const packed = await sealDirect(a.privateKey, aPub, bPub, "pay ND-1042");
const bdk = await makeBdk();
let bdkFailed = false;
try { await decryptJson(bdk, packed.iv, packed.ciphertext); } catch { bdkFailed = true; }
if (!bdkFailed) process.exit(2);
let thirdFailed = false;
try { await openDirect(c.privateKey, aPub, false, packed); } catch { thirdFailed = true; }
if (!thirdFailed) process.exit(3);
const seen = await openDirect(b.privateKey, aPub, false, packed);
if (seen !== "pay ND-1042") process.exit(4);
const mine = await openDirect(a.privateKey, aPub, true, packed);
if (mine !== "pay ND-1042") process.exit(5);
const line = bettyLine(
  { event_type: "paid", event_bill: "b-nd5" },
  [{ id: "b-nd5", invoice_number: "ND-1042", amount_cents: 1200, vendor_id: "v" }],
  [{ id: "v", legal_name: "Northpier Dairy Co-op" }],
);
if (line !== "Northpier Dairy Co-op ND-1042 $12.00 was paid. Receipt") process.exit(6);
if (unreadCount([{ id: "1", channel: "betty", event_type: "paid", deleted: false }], new Set(), ["paid"]) !== 0) process.exit(7);
if (PUSH_TEXT !== "Agent Betty: you have a new message.") process.exit(8);
console.log("ok");
"""
    ran = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        [node, "--input-type=module", "--eval", script],
        cwd=folder, capture_output=True, text=True, check=False,
    )
    assert ran.returncode == 0, ran.stderr + ran.stdout
    app = (ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")
    start = app.index("async function sendMessage")
    chunk = app[start:app.index("async function deleteMessage")]
    assert "payNow" not in chunk
    view = (ROOT / "static" / "js" / "view.js").read_text(encoding="utf-8")
    assert "Pay this" in view


def _business(client, headers) -> str:
    return client.get("/api/me", headers=headers).json()["business_id"]
