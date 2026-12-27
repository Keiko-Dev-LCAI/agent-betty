"""One list of the bill-term columns the server stores, and the sentence the docs use.

A test compares the list with the live table. The four public docs include the sentence.
"""

from __future__ import annotations

# Keys, the amount, the digest, the vendor id, and the due date.
# The due date is for the duplicate-bill window and the auto-approve reminder.
# Nothing else belongs on bill_terms. A new column fails the docs test.
BILL_TERMS_COLUMNS = (
    "business_id",
    "bill_id",
    "rev",
    "amount_cents",
    "terms_digest",
    "vendor_id",
    "due_date",
)


def render_plaintext() -> str:
    cols = ", ".join(BILL_TERMS_COLUMNS)
    return (
        "Bill terms stored on the server are: "
        + cols
        + ". The due date is kept for the duplicate-bill window and the auto-approve reminder. "
        "The terms digest is an HMAC under a key derived from the business vault key. "
        "It covers the payee, the invoice key, the pay-site host, and an account fingerprint. "
        "The server cannot read those four back. An approval promise stores the amount and that digest. "
        "A pay run holds the payee and the invoice in memory so Betty can type them, and does not write them into a table. "
        "Other plaintext the server keeps: ids, wallet addresses, roles, public keys, wrapped keys, timestamps, "
        "spending limits, PIN hashes, lockout counters, activity action codes and target ids, "
        "vendor pay fingerprints, and invoices another agent sent (invoice number, amount, pay-to, and status)."
    )
