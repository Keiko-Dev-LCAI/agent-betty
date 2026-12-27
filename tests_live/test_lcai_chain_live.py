"""Real LCAI proof. Skipped unless the tx and both addresses are in the environment.

Unset means not run. It is never reported as passed.
BETTY_LCAI_TX, BETTY_LCAI_FROM, BETTY_LCAI_TO.
"""

import os

import pytest

pytestmark = pytest.mark.chain


def test_env_payment_matches_the_chain():
    tx_hash = os.environ.get("BETTY_LCAI_TX", "").strip()
    payer = os.environ.get("BETTY_LCAI_FROM", "").strip()
    payee = os.environ.get("BETTY_LCAI_TO", "").strip()
    if not tx_hash or not payer or not payee:
        pytest.skip("not run")
    import agents_a2a

    tx, receipt, scan = agents_a2a.load_lcai_proof(tx_hash)
    if not isinstance(tx, dict):
        pytest.fail("not run")
    raw_value = tx.get("value")
    value_wei = int(raw_value, 16) if str(raw_value).startswith("0x") else int(raw_value or 0)
    status, _reason = agents_a2a.judge_lcai(tx, receipt, scan, {
        "from": payer,
        "to": payee,
        "value_wei": value_wei,
        "data": tx.get("input") or tx.get("data") or "",
    })
    assert status == "paid"
