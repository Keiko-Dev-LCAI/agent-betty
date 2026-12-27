"""New inputs on every run for the pure checks. Replay with BETTY_HYPOTHESIS_SEED."""

import atexit
import ipaddress
import json
import os
import secrets
import socket
import subprocess
from datetime import date

import pytest
from hypothesis import given, seed, settings
from hypothesis import strategies as st

from agents_parse import invoice_key, read_invoice_id
from backup import BackupError, build_zip, read_zip
from chainlog import GENESIS, entry_hash, verify_chain
from hosts import https_page, page_host, private_host
from markpaid import format_cents, parse_amount_cents
from outbound import OutboundError, _accept
from pins import pin_is_weak
from tests.bzutil import _library, node

_RAW = os.environ.get("BETTY_HYPOTHESIS_SEED", "").strip()
SEED = int(_RAW) if _RAW else (secrets.randbelow(2**31 - 1) or 1)
CHECKS = settings(max_examples=40, deadline=None, database=None, print_blob=True)
_LETTERS = "ACDEFGHJKLMNPQRSTUVWXYZabcdefghjkmnpqrstuvwxyz23456789"


_TOKEN = "gh" + "p_"
_PAT = "github_" + "pat_"


def _no_token(text: str) -> bool:
    return _TOKEN not in text and _PAT not in text


def _blocked(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    if ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved or ip.is_unspecified:
        return True
    return bool(ip.is_private or not ip.is_global)


class _Bank:
    """One Node process. It calls the page's own bank reader."""

    def __init__(self) -> None:
        folder = _library()
        script = folder / "o1e-bank.mjs"
        script.write_text(
            "import readline from \"node:readline\";\n"
            "import { readBank } from \"./reconcile-match.js\";\n"
            "const lines = readline.createInterface({ input: process.stdin });\n"
            "lines.on(\"line\", (line) => {\n"
            "  let payload;\n"
            "  try { payload = JSON.parse(line); }\n"
            "  catch (err) {\n"
            "    process.stdout.write(JSON.stringify({ threw: \"bad line\" }) + \"\\n\");\n"
            "    return;\n"
            "  }\n"
            "  try {\n"
            "    const got = readBank(String(payload.text ?? \"\"));\n"
            "    process.stdout.write(JSON.stringify({ threw: null, rows: got.rows, error: got.error || \"\" }) + \"\\n\");\n"
            "  } catch (err) {\n"
            "    process.stdout.write(JSON.stringify({ threw: String(err && err.message || err), rows: [], error: \"\" }) + \"\\n\");\n"
            "  }\n"
            "});\n",
            encoding="utf-8",
        )
        self.proc = subprocess.Popen(  # noqa: S603  argument list is written here; the shell is not used
            [node(), str(script)],
            cwd=str(folder),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
        )

    def read(self, text: str) -> dict:
        assert self.proc.stdin is not None and self.proc.stdout is not None
        self.proc.stdin.write(json.dumps({"text": text}) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            err = ""
            if self.proc.stderr is not None:
                err = self.proc.stderr.read()[:200]
            raise AssertionError(err or "the bank reader stopped")
        return json.loads(line)

    def close(self) -> None:
        if self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait(timeout=5)
        for pipe in (self.proc.stdin, self.proc.stdout, self.proc.stderr):
            if pipe is not None and not pipe.closed:
                pipe.close()


_BANK: _Bank | None = None


def _bank() -> _Bank:
    global _BANK
    if _BANK is None:
        _BANK = _Bank()
        atexit.register(_BANK.close)
    return _BANK


def _cell(value: str, delimiter: str) -> str:
    if any(ch in value for ch in (delimiter, '"', "\n", "\r")):
        return '"' + value.replace('"', '""') + '"'
    return value


def _csv(rows: list[list[str]], delimiter: str) -> str:
    return "\n".join(delimiter.join(_cell(cell, delimiter) for cell in row) for row in rows) + "\n"


def _activity(action: str, target: str) -> list[dict]:
    row = {
        "prev_hash": GENESIS,
        "ts": "2026-06-01T12:00:00Z",
        "wallet": "desk",
        "action": action,
        "target": target,
        "details_ct": "",
    }
    row["entry_hash"] = entry_hash(GENESIS, row["ts"], row["wallet"], action, target, "", "")
    return [row]


def test_the_seed_is_printed():
    print(f"HYPOTHESIS_SEED={SEED}")


@CHECKS
@seed(SEED)
@given(st.integers(min_value=-(10**9), max_value=10**9))
def test_formatted_money_reads_back_as_the_same_cents(cents):
    assert parse_amount_cents(format_cents(cents)) == cents


@CHECKS
@seed(SEED)
@given(
    st.integers(min_value=0, max_value=10**7),
    st.integers(min_value=0, max_value=99),
)
def test_three_money_spellings_are_the_same_cents(whole, frac):
    cents = whole * 100 + frac
    plain = f"{whole}.{frac:02d}"
    euro = f"{whole:,}".replace(",", ".") + f",{frac:02d}"
    assert parse_amount_cents(plain) == cents
    assert parse_amount_cents(format_cents(cents)) == cents
    assert parse_amount_cents("USD " + plain) == cents
    assert parse_amount_cents(euro) == cents


@CHECKS
@seed(SEED)
@given(st.text(max_size=48).filter(_no_token))
def test_money_text_never_crashes(text):
    got = parse_amount_cents(text)
    assert got is None or isinstance(got, int)


@CHECKS
@seed(SEED)
@given(
    st.tuples(
        st.sampled_from("23456789"),
        st.text(alphabet=_LETTERS, min_size=1, max_size=9),
    ).map(lambda parts: parts[0] + parts[1]),
    st.sampled_from(["-", "_", "."]),
)
def test_two_invoice_spellings_compare_equal(token, mark):
    other = mark.join(token)
    left = read_invoice_id(f"Invoice {token.lower()}")
    right = read_invoice_id(f"Bill no. {other.upper()}")
    assert left[1] == right[1] == invoice_key(token)
    assert invoice_key(invoice_key(other)) == invoice_key(token)
    assert set(left[1]) <= set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")


@CHECKS
@seed(SEED)
@given(st.text(max_size=80).filter(_no_token))
def test_invoice_text_never_crashes(text):
    display, key = read_invoice_id(text)
    assert isinstance(display, str) and isinstance(key, str)
    assert key == invoice_key(display)


@CHECKS
@seed(SEED)
@given(
    st.dates(min_value=date(2024, 1, 1), max_value=date(2030, 12, 28)),
    st.lists(
        st.text(alphabet=_LETTERS, min_size=1, max_size=8),
        min_size=1,
        max_size=4,
    ),
    st.integers(min_value=-200000, max_value=200000),
    st.sampled_from([",", ";", "\t"]),
    st.booleans(),
)
def test_a_bank_file_round_trips_its_delimiter_and_columns(when, words, cents, delimiter, embed):
    desc = " ".join(words)
    if embed:
        desc = f'{desc}{delimiter}line "two"'
    amount = f"-{abs(cents) // 100}.{abs(cents) % 100:02d}" if cents < 0 else f"{cents // 100}.{cents % 100:02d}"
    text = _csv(
        [["Date", "Description", "Amount"], [when.isoformat(), desc, amount]],
        delimiter,
    )
    got = _bank().read(text)
    assert got["threw"] is None
    assert got["error"] == ""
    assert len(got["rows"]) == 1
    row = got["rows"][0]
    assert row["date"] == when.isoformat()
    assert row["description"] == " ".join(desc.split())
    assert row["amount_cents"] == cents


@CHECKS
@seed(SEED)
@given(st.text(max_size=120).filter(_no_token))
def test_a_bank_file_never_crashes(text):
    got = _bank().read(text)
    assert got["threw"] is None
    assert isinstance(got["rows"], list)
    assert isinstance(got["error"], str)


@CHECKS
@seed(SEED)
@given(st.text(max_size=160).filter(_no_token))
def test_a_page_address_never_keeps_a_private_host(text):
    page = https_page(text)
    assert isinstance(page_host(text), str)
    assert isinstance(private_host(text), bool)
    if page:
        assert private_host(page) is False


@CHECKS
@seed(SEED)
@given(st.ip_addresses())
def test_a_private_address_is_not_accepted(ip):
    host = f"[{ip}]" if isinstance(ip, ipaddress.IPv6Address) else str(ip)
    url = f"https://{host}/feed"

    def resolve(*_args):
        return []

    try:
        got = _accept(url, resolve, False, {})
    except OutboundError:
        assert _blocked(ip)
        return
    assert not _blocked(ip)
    assert private_host(got) is False


@CHECKS
@seed(SEED)
@given(
    st.ip_addresses(),
    st.from_regex(r"[a-z]{4,10}", fullmatch=True),
)
def test_a_name_that_points_at_a_private_address_is_not_accepted(ip, label):
    def resolve(*_args):
        family = socket.AF_INET6 if isinstance(ip, ipaddress.IPv6Address) else socket.AF_INET
        return [(family, socket.SOCK_STREAM, 0, "", (str(ip), 0))]

    try:
        got = _accept(f"https://{label}.example/feed", resolve, False, {})
    except OutboundError:
        assert _blocked(ip)
        return
    assert not _blocked(ip)
    assert private_host(got) is False


@CHECKS
@seed(SEED)
@given(
    st.lists(
        st.fixed_dictionaries({
            "id": st.from_regex(r"[a-z][a-z0-9]{3,11}", fullmatch=True),
            "kind": st.just("note"),
            "ciphertext": st.text(alphabet="abcdef0123456789", max_size=24),
        }),
        max_size=3,
        unique_by=lambda row: row["id"],
    ),
    st.text(alphabet=_LETTERS, min_size=1, max_size=12),
)
def test_a_backup_round_trips(records, action):
    activity = _activity(action, "row")
    raw = build_zip(
        {"records": records, "members": [], "activity": activity, "rules": {}},
        "o1e",
    )
    got = read_zip(raw)
    assert got["records"] == records
    assert got["activity"] == activity
    assert verify_chain(got["activity"]) is True


@CHECKS
@seed(SEED)
@given(st.binary(max_size=1500))
def test_a_backup_that_is_not_ours_does_not_crash(raw):
    blocked = (_TOKEN.encode(), _PAT.encode())
    if blocked[0] in raw or blocked[1] in raw:
        raw = raw.replace(blocked[0], b"xxxx").replace(blocked[1], b"xxxx")
    try:
        got = read_zip(raw)
    except BackupError:
        return
    assert isinstance(got["records"], list)
    assert verify_chain(got["activity"]) is True


@CHECKS
@seed(SEED)
@given(st.sampled_from(["pay_pin", "session", "lightchain_api_key", "browser_token", "seed"]))
def test_a_backup_refuses_a_secret_key(key):
    with pytest.raises(BackupError, match="secret"):
        build_zip(
            {"records": [], "members": [{key: "hidden"}], "activity": [], "rules": {}},
            "o1e",
        )


@CHECKS
@seed(SEED)
@given(st.text(min_size=4, max_size=12, alphabet="0123456789"))
def test_pin_strength_follows_the_rule(pin):
    steps = [int(pin[index + 1]) - int(pin[index]) for index in range(len(pin) - 1)]
    weak = (
        len(set(pin)) == 1
        or (len(pin) == 4 and pin[:2] in {"19", "20"})
        or bool(steps and (all(step == 1 for step in steps) or all(step == -1 for step in steps)))
    )
    assert pin_is_weak(pin) is weak


@CHECKS
@seed(SEED)
@given(st.text(max_size=16).filter(_no_token))
def test_a_pin_outside_the_digit_rule_is_weak(text):
    if text.isdigit() and 4 <= len(text) <= 12:
        return
    assert pin_is_weak(text) is True
