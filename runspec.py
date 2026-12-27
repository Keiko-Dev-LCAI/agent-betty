"""One loader for a pay run. Amount, vendor, and due date come from stored rows.

Vault payee, invoice, and pay site are not on the server. PASS2 dropped those
columns, and the server has no vault key, so it cannot rebuild them. A vault
bill keeps those words from the request in memory for the run and does not
write them into a table. Agent bills take the payee and, when one is saved,
the pay site from the partner row.
"""

from __future__ import annotations


class SpecMiss(Exception):
    """The id is not a bill on this business."""

    def __init__(self, message: str = "That bill is not on this business."):
        super().__init__(message)
        self.message = message


def _pay_test(bill_id: str) -> bool:
    text = str(bill_id or "")
    return text == "pay-test" or text.startswith("pay-test-")


def load_run_spec(db, business_id: str, target_id: str, kind: str) -> dict:
    """Stored facts for one bill. An unknown id, or another company's id, raises SpecMiss.

    An empty id, the autopay-check target, and the practice pay-test ids are not bills.
    """
    bill_id = str(target_id or "")
    if not bill_id or bill_id == "autopay-check" or _pay_test(bill_id):
        return {}
    agent = None
    getter = getattr(db, "agent_bill", None)
    if callable(getter):
        agent = getter(business_id, bill_id)
    terms = None
    terms_get = getattr(db, "bill_terms", None)
    if callable(terms_get):
        terms = terms_get(business_id, bill_id)
    record = None
    record_get = getattr(db, "record", None)
    if callable(record_get):
        try:
            record = record_get(business_id, bill_id)
        except Exception:
            record = None
    is_bill = False
    if record is not None:
        try:
            is_bill = str(record["kind"] or "") == "bill"
        except (KeyError, TypeError, IndexError):
            is_bill = False
    if not agent and terms is None and not is_bill:
        raise SpecMiss()
    out = {"bill_id": bill_id, "kind": str(kind or "")}
    if terms is not None:
        out["has_terms"] = True
        out["amount_cents"] = int(terms["amount_cents"])
        out["vendor_id"] = str(terms["vendor_id"] or "")
        out["due_date"] = str(terms["due_date"] or "")
        out["terms_digest"] = str(terms["terms_digest"] or "")
    if agent:
        out["agent"] = True
        out["amount_cents"] = int(agent.get("amount_cents") or 0)
        out["vendor_id"] = str(agent.get("vendor_id") or "")
        out["invoice_number"] = str(agent.get("invoice_number") or "")
    return out


def sign_in_hosts_for(db, business_id: str, vendor_id: str, login_id: str) -> list[str]:
    """Hosts the owner stored for this vendor and this login. A run body cannot add one."""
    listing = getattr(db, "list_signin_hosts", None)
    if not callable(listing):
        return []
    found: list[str] = []
    for kind, subject in (("vendor", str(vendor_id or "")), ("login", str(login_id or ""))):
        if not subject:
            continue
        for host in listing(business_id, kind, subject) or []:
            text = str(host or "")
            if text and text not in found:
                found.append(text)
    return found
