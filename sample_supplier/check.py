"""Read a Lightchain payment. A receipt message is not proof."""


def _int(value) -> int:
    if isinstance(value, str) and value.startswith("0x"):
        return int(value, 16) if value != "0x" else 0
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def payment_view(tx: dict, receipt: dict, head) -> dict:
    status = str((receipt or {}).get("status") or "")
    block = _int((receipt or {}).get("blockNumber"))
    ok_status = status in {"0x1", "1"}
    conf = 0
    if ok_status and block and _int(head) >= block:
        conf = _int(head) - block + 1
    return {
        "to": str((tx or {}).get("to") or ""),
        "value": _int((tx or {}).get("value")),
        "input": str((tx or {}).get("input") or ""),
        "confirmations": conf,
    }


def chain_says_paid(tx: dict, address: str, value_wei: int, data_hex: str, min_conf: int = 2) -> tuple[bool, str]:
    if int(tx.get("confirmations") or 0) < min_conf:
        return False, "not enough confirmations"
    if str(tx.get("to") or "").lower() != str(address or "").lower():
        return False, "wrong address"
    if int(tx.get("value") or 0) != int(value_wei):
        return False, "wrong amount"
    if str(tx.get("input") or "").lower() != str(data_hex or "").lower():
        return False, "wrong invoice"
    return True, "Paid, checked on chain"
