"""Stand-in for the browser vault HMAC. The bytes are a test label, not a vault key."""

from termsdigest import terms_digest

VAULT = b"betty-dd-test-vault-key-32b!!!!!"
_PLAIN = ("payee", "invoice_number", "vendor_site", "vendor_host", "pay_site", "account_number")


def digest(payee, invoice, site, account="") -> str:
    return terms_digest(VAULT, payee, invoice, site, account)


def _fill(source: dict) -> dict:
    if source.get("terms_digest"):
        return dict(source)
    present = any(source.get(key) not in (None, "") for key in _PLAIN)
    if not present:
        return dict(source)
    cleaned = {key: value for key, value in source.items() if key not in _PLAIN}
    cleaned["terms_digest"] = digest(
        source.get("payee") or "",
        source.get("invoice_number") or "",
        source.get("pay_site") or source.get("vendor_site") or source.get("vendor_host") or "",
        source.get("account_number") or "",
    )
    if "amount_cents" in source:
        cleaned["amount_cents"] = source.get("amount_cents")
    return cleaned


def attach(body: dict) -> dict:
    """Send the digest and drop the pay words so the request does not carry them."""
    if not isinstance(body, dict):
        return body
    out = dict(body)
    nested = out.get("terms")
    if isinstance(nested, dict):
        out["terms"] = _fill(nested)
        return out
    return _fill(out)
