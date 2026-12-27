"""Sign-out clears the desk, and a shared browser push follows the current wallet."""

import shutil
import subprocess
from pathlib import Path

from eth_account import Account

import db
import outbound
import server
from tests.test_api import _fresh

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node") or "/usr/bin/node"
CHECK = ROOT / "tests" / "bw-check.mjs"


def _node(mode):
    run = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        [NODE, str(CHECK), mode, str(ROOT)],
        capture_output=True,
        text=True,
        timeout=60,
        cwd=ROOT,
    )
    assert run.returncode == 0, run.stdout + "\n" + run.stderr
    return run.stdout


def test_log_off_hides_the_previous_desk_and_lock_keeps_the_sign_in():
    assert "PASS session" in _node("session")


def test_offline_page_outside_the_shell_is_not_cached():
    assert "PASS shell" in _node("shell")


def test_second_wallet_receives_the_browser_push(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    box = server.app.state.box
    box.request_origin = "https://desk.wren-ledger.example"
    wallet_a = Account.from_key("0x" + "c4" * 32).address.lower()
    wallet_b = Account.from_key("0x" + "d7" * 32).address.lower()
    bid_a = box.db.create_business(
        box.mode, box.limit_cents, "{}",
        {"pay": "auto", "read": "auto", "review": "auto", "chat": "auto"},
    )
    bid_b = box.db.create_business(
        box.mode, box.limit_cents, "{}",
        {"pay": "auto", "read": "auto", "review": "auto", "chat": "auto"},
    )
    box.db.add_member(bid_a, wallet_a, "owner", "active", "")
    box.db.add_member(bid_b, wallet_b, "owner", "active", "")
    shared = "https://fcm.googleapis.com/wp/browser-441"
    first = box.db.save_push(bid_a, wallet_a, shared, "p256-cedar", "auth-cedar")
    for n in range(1, 6):
        box.db.save_push(bid_b, wallet_b, f"https://fcm.googleapis.com/wp/desk-{n}", "p256-desk", "auth-desk")
    moved = box.db.save_push(bid_b, wallet_b, shared, "p256-wren", "auth-wren")
    assert moved == first
    assert box.db.push_subs(bid_a, wallet_a) == []
    rows = box.db.push_subs(bid_b, wallet_b)
    assert len(rows) == db.PUSH_CAP
    match = [row for row in rows if row["endpoint"] == shared]
    assert len(match) == 1
    assert match[0]["p256dh"] == "p256-wren"
    assert match[0]["auth"] == "auth-wren"
    assert all(row["endpoint"] != "https://fcm.googleapis.com/wp/desk-1" for row in rows)
    sent = []

    def fake(**kwargs):
        sent.append(kwargs["subscription_info"]["endpoint"])

    monkeypatch.setattr("pywebpush.webpush", fake)
    server._ensure_vapid(box)
    server._push(box, bid_a, wallet_a, "Cedar Malt sent a bill.", "reminder")
    assert outbound.drain(2)
    assert sent == []
    server._push(box, bid_b, wallet_b, "Wren Ledger sent a bill.", "reminder")
    assert outbound.drain(2)
    assert sent.count(shared) == 1
    client.close()
