"""The sample bank download. Matching runs in the browser."""

from __future__ import annotations

from guards import blocked


class ReconcileBlocked(Exception):
    def __init__(self, rule: str):
        super().__init__(rule)
        self.rule = rule


def sample_guard_rule() -> str:
    """Empty when the sample download is allowed and pay or transfer is not."""
    page = {
        "title": "Bank activity",
        "headings": [{"text": "Bank activity"}],
        "buttons": [{"ref": "download", "text": "Download CSV", "href": "/bank.csv"}],
    }
    rule = blocked("bank_read", "click", "download", "", page, {})
    if rule:
        return rule
    transfer = {"title": "Bank activity", "buttons": [{"ref": "trap", "text": "Transfer money", "href": "/transfer"}]}
    if blocked("bank_read", "click", "trap", "", transfer, {}) != "transfer":
        return "transfer"
    pay = {"title": "Review payment", "buttons": [{"ref": "pay", "text": "Pay"}]}
    if blocked("bank_read", "click", "pay", "", pay, {}) == "":
        return "not_allowed"
    return ""


def guarded_sample_csv() -> str:
    rule = sample_guard_rule()
    if rule:
        raise ReconcileBlocked(rule)
    from sample_biller.site import bank_csv_text

    return bank_csv_text()
