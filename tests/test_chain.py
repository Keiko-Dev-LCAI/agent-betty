from chainlog import entry_hash, verify_chain


def _row(prev, **kwargs):
    base = {
        "ts": "2026-12-15T18:00:00Z",
        "wallet": "0xabc",
        "action": "bill_add",
        "target": "bill-1",
        "details_ct": "cipher-a",
    }
    base.update(kwargs)
    digest = entry_hash(prev, base["ts"], base["wallet"], base["action"], base["target"], base["details_ct"])
    base["prev_hash"] = prev
    base["entry_hash"] = digest
    return base


def test_intact_chain_passes():
    first = _row("GENESIS")
    second = _row(first["entry_hash"], action="bill_approve", details_ct="cipher-b", ts="2026-12-15T18:05:00Z")
    assert verify_chain([first, second]) is True


def test_tamper_breaks_chain():
    first = _row("GENESIS")
    second = _row(first["entry_hash"], action="bill_approve", details_ct="cipher-b")
    second["details_ct"] = "tampered"
    assert verify_chain([first, second]) is False


def test_edited_hash_breaks_the_next_link():
    first = _row("GENESIS")
    second = _row(first["entry_hash"])
    first["entry_hash"] = "0" * 64
    assert verify_chain([first, second]) is False
