"""An LCAI bill is Paid only when the recorded chain and Lightscan rows agree.

Identifiers come from fake_address / fake_tx. This file does not read a chain.
"""

import socket

import agents_a2a
from agents_a2a import judge_lcai
from eth_utils import to_checksum_address

from tests.fake_chain import fake_address, fake_tx

VALUE = 8_400_000_000_000_000


def _proof(seed: str = "mill"):
    payer = fake_address(seed + "-payer")
    payee = fake_address(seed + "-payee")
    memo = fake_tx(seed + "-memo")
    tx_hash = fake_tx(seed + "-tx")
    tx = {"hash": tx_hash, "from": payer, "to": payee, "value": hex(VALUE), "input": memo}
    receipt = {"status": "0x1", "transactionHash": tx_hash}
    scan = {
        "hash": tx_hash,
        "status": "ok",
        "result": "success",
        "from": payer,
        "to": payee,
        "value": str(VALUE),
        "input": memo,
    }
    return payer, payee, tx, receipt, scan


def _terms(tx, **over):
    terms = {
        "from": tx["from"],
        "to": tx["to"],
        "value_wei": VALUE,
        "data": tx["input"],
    }
    terms.update(over)
    return terms


def test_generated_ids_are_stable_checksums():
    assert fake_address("mill-payer") == to_checksum_address(fake_address("mill-payer"))
    assert fake_address("mill-payer") != fake_address("mill-payee")
    assert len(fake_tx("mill-tx")) == 66
    assert fake_tx("mill-tx") == fake_tx("mill-tx")


def test_a_generated_payment_matches_only_its_own_terms():
    _payer, _payee, tx, receipt, scan = _proof()
    blocked = socket.socket

    class _NoNetwork(blocked):
        def connect(self, *_args, **_kwargs):
            raise AssertionError("network")

        def connect_ex(self, *_args, **_kwargs):
            raise AssertionError("network")

    socket.socket = _NoNetwork
    try:
        assert judge_lcai(tx, receipt, scan, _terms(tx)) == ("paid", "")
        status, reason = judge_lcai(tx, receipt, scan, _terms(tx, to=fake_address("mill-other-payee")))
        assert status == "review"
        assert "address" in reason
        status, reason = judge_lcai(tx, receipt, scan, _terms(tx, value_wei=1))
        assert status == "review"
        assert "amount" in reason
        status, reason = judge_lcai(tx, receipt, scan, _terms(tx, **{"from": fake_address("mill-other-payer")}))
        assert status == "review"
        assert "wallet" in reason
    finally:
        socket.socket = blocked


def test_a_missing_transaction_waits():
    payer, payee, _tx, _receipt, _scan = _proof()
    assert judge_lcai(None, None, None, {"from": payer, "to": payee, "value_wei": VALUE, "data": fake_tx("mill-wait")})[0] == "waiting"


def test_a_lightscan_mismatch_needs_review():
    _payer, _payee, tx, receipt, scan = _proof()
    scan = dict(scan)
    scan["value"] = "1"
    status, reason = judge_lcai(tx, receipt, scan, _terms(tx))
    assert status == "review"
    assert "Lightscan" in reason
    assert agents_a2a.WAITING_CHAIN == "Waiting for the chain"
