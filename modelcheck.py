"""One-job model check and the daily AI budget warning.

The Lightchain key never enters this module. A check badge does not unlock paying.
"""

from __future__ import annotations

DEMO_WARNING = "LCAI spent today is near the demo cap."
SELF_HOST_WARNING = "Your Lightchain key is near its spend cap / prepaid balance is low"
OWNER_WARNING = "LCAI spent today is near the budget you set."

# Under about four cheap jobs. Used only when the API sends a prepaid balance.
LOW_PREPAID_MILLI = 200


def check_status(parsed) -> str:
    """A finished job works only when it returns {\"ok\": true}."""
    if isinstance(parsed, dict) and parsed.get("ok") is True:
        return "works"
    return "failed"


def badge(saved: str) -> str:
    if saved in ("works", "failed"):
        return saved
    return "not checked"


def near_spend(spent_milli: int, cap_milli: int) -> bool:
    """True at 80% of a positive cap, including the exact line."""
    try:
        spent = int(spent_milli or 0)
        cap = int(cap_milli or 0)
    except (TypeError, ValueError):
        return False
    if cap <= 0 or spent < 0:
        return False
    return spent * 100 >= cap * 80


def _api_near(account: dict | None) -> bool:
    account = account or {}
    cap = account.get("cap_milli")
    if cap and near_spend(account.get("spend_milli") or 0, cap):
        return True
    prepaid = account.get("prepaid_milli")
    if prepaid is None:
        return False
    try:
        left = int(prepaid)
    except (TypeError, ValueError):
        return False
    return left < LOW_PREPAID_MILLI


def budget_message(
    mode: str,
    spent_milli: int,
    demo_cap_lcai: int,
    owner_budget_milli: int,
    account: dict | None = None,
) -> str:
    """Demo uses the demo cap. A copy uses API fields, then the Owner budget."""
    if mode == "demo":
        if near_spend(spent_milli, int(demo_cap_lcai or 0) * 1000):
            return DEMO_WARNING
        return ""
    if _api_near(account):
        return SELF_HOST_WARNING
    if near_spend(spent_milli, owner_budget_milli):
        return OWNER_WARNING
    return ""
