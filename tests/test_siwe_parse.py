"""The sign-in message matches EIP-4361. An independent parser accepts it and refuses a trailing break."""

import json
import os
import subprocess
import time
from pathlib import Path

from eth_account import Account

import signmsg

ROOT = Path(__file__).resolve().parents[1]
PREFIX = Path("/tmp/ab-siwe")
PARSER = "@spruceid/siwe-parser@3.0.0"
HASHES = "@noble/hashes@1.8.2"
GRAMMAR = "apg-js@4.4.0"
DOMAIN = "desk.northglass.example"
OTHER = "other.holm.example"
BUSINESS = "ab" * 16
MEMBER = "cd" * 16


def _ensure_parser() -> None:
    marker = PREFIX / "node_modules" / "@spruceid" / "siwe-parser" / "package.json"
    if marker.is_file() and json.loads(marker.read_text())["version"] == "3.0.0":
        return
    PREFIX.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["npm", "install", "--prefix", str(PREFIX), "--omit=dev", "--no-audit", "--no-fund", PARSER, HASHES, GRAMMAR],
        check=True,
        capture_output=True,
        text=True,
    )


def _independent(text: str) -> dict:
    _ensure_parser()
    ran = subprocess.run(
        ["node", str(ROOT / "tests" / "siwe-parse-check.mjs")],
        input=text,
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "SIWE_PREFIX": str(PREFIX)},
    )
    assert ran.returncode == 0, ran.stderr
    return json.loads(ran.stdout)


def _login(domain: str) -> str:
    account = Account.create()
    return signmsg.login_message(domain, account.address, signmsg.new_nonce(), time.time())


def test_login_and_both_invites_end_on_the_last_field():
    account = Account.create()
    issued = time.time()
    nonce = signmsg.new_nonce()
    messages = [
        signmsg.login_message(DOMAIN, account.address, nonce, issued),
        signmsg.invite_message(DOMAIN, account.address, "join", BUSINESS, MEMBER, nonce, issued),
        signmsg.invite_message(DOMAIN, account.address, "decline", BUSINESS, MEMBER, nonce, issued),
    ]
    for message in messages:
        assert not message.endswith("\n")
        assert signmsg.parse(message)["domain"] == DOMAIN
        try:
            signmsg.parse(message + "\n")
        except signmsg.SignMsgError as exc:
            assert exc.message == signmsg.SIGN_BAD
        else:
            raise AssertionError("a trailing break was accepted")
        parsed = _independent(message)
        assert parsed["domain"] == DOMAIN
        assert parsed["chainId"] == 9200
        assert _independent(message + "\n") == {"refused": True}


def test_the_parser_returns_the_domain_in_the_message():
    """A wrong domain is not compared with a site here. A wallet window does that."""
    parsed = _independent(_login(OTHER))
    assert parsed["domain"] == OTHER
    assert parsed["domain"] != DOMAIN
