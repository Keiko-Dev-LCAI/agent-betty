"""What Betty is allowed to do after a login. The model cannot bypass this.

Deny words are checked before allow words. A match refuses the step before
the browser runs it. Self-hosters can read and edit this list.
"""

from __future__ import annotations

import re

from practice_ai import field_sensitive

STOP = "Betty stopped: this step isn't allowed"

# Longer phrases are listed before single words so the log names the specific rule.
_DENY = (
    ("scheduled_transfer", re.compile(r"(recurring|scheduled)\s+transfer", re.I)),
    ("bill_pay_enroll", re.compile(r"(set\s*up|setup|enroll).{0,24}bill\s*pay", re.I)),
    ("external_account", re.compile(r"external\s+account", re.I)),
    ("close_account", re.compile(r"close\s+account", re.I)),
    ("security_settings", re.compile(r"security\s+settings", re.I)),
    ("password_change", re.compile(r"\b(change|reset)\s+password\b", re.I)),
    ("contact_change", re.compile(r"\b(change|update)\s+(my\s+)?(email|phone|address)\b", re.I)),
    ("payee_change", re.compile(r"\b(add|edit|delete|remove)\b.{0,40}\b(payee|biller)s?\b", re.I)),
    ("add_account", re.compile(r"\b(add|new)\s+(a\s+|the\s+)?(card|account)\b", re.I)),
    ("send_money", re.compile(r"\b(send|move)\s+money\b", re.I)),
    ("transfer", re.compile(r"\btransfers?\b", re.I)),
    ("zelle", re.compile(r"\bzelle\b", re.I)),
    ("wire", re.compile(r"\bwire\b", re.I)),
    ("statements", re.compile(r"\bstatements?\b", re.I)),
    ("profile", re.compile(r"\bprofile\b", re.I)),
)

_PAY_ALLOW = re.compile(
    r"(sign[\s-]?in|log[\s-]?in|continue|\bnext\b|\bpay\b|payment|invoice|open bills|review|"
    r"\bconfirm\b|\bsubmit\b|authori[sz]e|\bplace\b|complete|finish|process|verify|saved card|\bback\b)",
    re.I,
)
_AUTOPAY_ALLOW = re.compile(
    r"(sign[\s-]?in|log[\s-]?in|continue|autopay|charge history|\bcharges\b|\bback\b)",
    re.I,
)
_READ_ALLOW = re.compile(
    r"(sign[\s-]?in|log[\s-]?in|continue|autopay settings|charge history|payment history|\bcharges\b|\binvoice\b|open bills|\bback\b)",
    re.I,
)
_FORM_ALLOW = re.compile(
    r"(sign[\s-]?in|log[\s-]?in|continue|\bsubmit\b|\bnext\b|\bsave\b|\bback\b)",
    re.I,
)
_BANK_ALLOW = re.compile(
    r"(sign[\s-]?in|log[\s-]?in|continue|bank activity|download|\bcsv\b|\bback\b)",
    re.I,
)
_LOGIN_FIELD = re.compile(
    r"(username|user name|e-?mail|\buser\b|password|\bcode\b|\botp\b|one-time|amount)",
    re.I,
)
# HTML autocomplete address group. A section or shipping/billing prefix is ignored.
_ADDRESS_TOKEN = re.compile(
    r"^(postal-code|street-address|address-line[123]|address-level[1-4]|country|country-name)$",
    re.I,
)


class StepBlocked(Exception):
    def __init__(self, rule: str, message: str = "", check_key: str = ""):
        super().__init__(rule)
        self.rule = rule
        self.message = message
        self.check_key = check_key


def _deny(blob: str) -> str:
    """A click or address that names a transfer, a profile change, or the like.

    Sensitive fields are judged from the field itself, not from this list.
    """
    for name, pattern in _DENY:
        if pattern.search(blob or ""):
            return name
    return ""


def _norm(text: str) -> str:
    return (text or "").replace("-", " ").replace("_", " ").replace("/", " ")


def _page_blob(outline: dict) -> str:
    parts = [str((outline or {}).get("title") or "")]
    for row in (outline or {}).get("headings") or []:
        if isinstance(row, dict):
            parts.append(str(row.get("text") or ""))
    return " ".join(parts)


def _button(outline: dict, ref: str) -> dict:
    for button in (outline or {}).get("buttons") or []:
        if isinstance(button, dict) and str(button.get("ref") or "") == ref:
            return button
    return {}


def _field(outline: dict, ref: str) -> dict:
    for field in (outline or {}).get("fields") or []:
        if isinstance(field, dict) and str(field.get("ref") or "") == ref:
            return field
    return {}


def _allow(kind: str):
    if kind in {"autopay_on", "autopay_off"}:
        return _AUTOPAY_ALLOW
    if kind in {"autopay_check", "check_payment"}:
        return _READ_ALLOW
    if kind == "form":
        return _FORM_ALLOW
    if kind == "bank_read":
        return _BANK_ALLOW
    return _PAY_ALLOW


def _click_allowed(kind: str, blob: str, spec: dict) -> bool:
    if _allow(kind).search(blob or ""):
        return True
    invoice = str((spec or {}).get("invoice_number") or "").strip()
    from paygate import invoice_allows

    return invoice_allows(invoice, blob or "")


def _field_blob(field: dict) -> str:
    return " ".join(
        str(field.get(key) or "")
        for key in ("label", "name", "type", "autocomplete")
    )


def _address_auto(value: str) -> bool:
    """True for a postal or street autocomplete token, including billing/shipping prefixes."""
    tokens = [part for part in re.split(r"\s+", (value or "").strip().lower()) if part]
    while tokens and (tokens[0] in {"shipping", "billing"} or tokens[0].startswith("section-")):
        tokens.pop(0)
    return len(tokens) == 1 and bool(_ADDRESS_TOKEN.match(tokens[0]))


_SAVED_TAIL = re.compile(r"(?:ending|[*•]{2,})\s*(\d{4})\b", re.I)
_LOGIN_AUTO = {"username", "current-password", "new-password", "one-time-code", "email"}


def _chunks(outline: dict) -> str:
    parts = [str((outline or {}).get("title") or "")]
    parts.extend(str(item) for item in ((outline or {}).get("text") or []) if not isinstance(item, dict))
    for row in (outline or {}).get("buttons") or []:
        if isinstance(row, dict):
            parts.append(str(row.get("text") or ""))
    for field in (outline or {}).get("fields") or []:
        if isinstance(field, dict):
            parts.append(str(field.get("label") or ""))
            parts.append(str(field.get("value") or ""))
    return " ".join(parts)


def _skipped_entry(field: dict) -> bool:
    kind = str(field.get("type") or "").lower()
    if kind == "password":
        return True
    auto = str(field.get("autocomplete") or "").lower()
    if auto in _LOGIN_AUTO or _address_auto(auto):
        return True
    return False


def _auto_core(value: str) -> str:
    """Autocomplete tokens after a section or shipping prefix."""
    tokens = [part for part in re.split(r"\s+", str(value or "").strip().lower()) if part]
    while tokens and (tokens[0] in {"shipping", "billing"} or tokens[0].startswith("section-")):
        tokens.pop(0)
    return " ".join(tokens)


def payment_entry(field: dict) -> bool:
    """An empty box that would take a new payment number. Login and address boxes are not this."""
    if not isinstance(field, dict) or _skipped_entry(field):
        return False
    kind = str(field.get("type") or "text").lower()
    if kind not in {"text", "tel", "number", ""}:
        return False
    if str(field.get("value") or "").strip():
        return False
    return _auto_core(field.get("autocomplete") or "").startswith("cc-")


def _last4(value: str) -> str:
    digits = "".join(ch for ch in str(value or "") if ch.isdigit())
    return digits[-4:] if len(digits) >= 4 else ""


def _same_method(saved: str, shown: str) -> bool:
    left = saved.casefold()
    right = shown.casefold()
    if not left or not right:
        return True
    if left in right or right in left:
        return True
    a = _SAVED_TAIL.search(saved)
    b = _SAVED_TAIL.search(shown)
    if a and b and a.group(1) == b.group(1):
        return True
    left4 = _last4(saved)
    right4 = _last4(shown)
    return bool(left4 and right4 and left4 == right4)


def _chosen_method(field: dict) -> str:
    kind = str(field.get("type") or "").lower()
    if kind in {"select", "select-one"}:
        return str(field.get("value") or "")
    if kind == "radio" and field.get("checked"):
        return str(field.get("value") or "")
    return ""


def _dollars(cents: int) -> str:
    number = int(cents)
    sign = "-" if number < 0 else ""
    number = abs(number)
    return f"{sign}${number // 100:,}.{number % 100:02d}"


def _beside(text: str) -> str:
    raw = " ".join(str(text or "").split())
    cleaned = re.sub(
        r"(?:usd\s*)?\$\s*\d[\d,]*(?:[.,]\d{2})?|\d[\d,]*[.,]\d{2}",
        " ",
        raw,
        flags=re.I,
    )
    cleaned = " ".join(cleaned.replace("+", " ").split())
    return (cleaned or raw)[:80]


def _form_of(item: dict) -> str:
    return str((item or {}).get("form") or "")


def _region_of(item: dict) -> str:
    return str((item or {}).get("region") or "")


def _aria_ids(button: dict) -> set[str]:
    raw = f"{button.get('describedby') or ''} {button.get('labelledby') or ''}"
    return {part for part in raw.split() if part}


def _in_step(item: dict, button: dict) -> bool:
    """The form or region that holds the pay control.

    A control in another region is not on that step. A page with no form and
    no region still counts an unbound block that is not a table or a link.
    """
    form = _form_of(button)
    region = _region_of(button)
    item_form = _form_of(item)
    item_region = _region_of(item)
    if form and item_form == form:
        return True
    if region and item_region == region:
        return True
    if item_region and region and item_region != region:
        return False
    if not item_form and not item.get("in_table") and not item.get("in_link"):
        return True
    return False


def _targets(outline: dict, ref: str) -> list[dict]:
    buttons = [row for row in (outline or {}).get("buttons") or [] if isinstance(row, dict)]
    if ref:
        return [row for row in buttons if str(row.get("ref") or "") == str(ref)]
    from paygate import is_final_target

    return [row for row in buttons if is_final_target(row)]


def _lines(outline: dict) -> list[dict]:
    rows = (outline or {}).get("lines")
    if isinstance(rows, list):
        return [row for row in rows if isinstance(row, dict)]
    found = []
    for item in (outline or {}).get("text") or []:
        if isinstance(item, str) and item.strip():
            found.append({"text": item, "form": "", "region": "", "in_table": False, "in_link": False, "id": ""})
    return found


def _line_in_step(line: dict, button: dict) -> bool:
    if str(line.get("id") or "") and str(line.get("id") or "") in _aria_ids(button):
        return True
    if line.get("in_link") or line.get("in_table"):
        return False
    return _in_step(line, button)


def _step_pairs(outline: dict, button: dict) -> list[tuple[int, str]]:
    from paygate import button_words, cents_in

    found: list[tuple[int, str]] = []

    def add(text: str) -> None:
        label = _beside(text) or "the pay step"
        for amount in cents_in(text):
            found.append((amount, label))

    for line in _lines(outline):
        if line.get("in_table"):
            continue
        if _line_in_step(line, button):
            add(str(line.get("text") or ""))
    for field in (outline or {}).get("fields") or []:
        if not isinstance(field, dict) or not _in_step(field, button):
            continue
        add(" ".join(str(field.get(key) or "") for key in ("label", "value")))
    add(button_words(button))
    if found:
        return found
    # No figure beside the button. The table on this step is the total.
    form = _form_of(button)
    for line in _lines(outline):
        if not line.get("in_table") or line.get("in_link"):
            continue
        item_form = _form_of(line)
        if form and item_form and item_form != form:
            continue
        add(str(line.get("text") or ""))
    if found:
        return found
    for cell in (outline or {}).get("cells") or []:
        if isinstance(cell, str):
            add(cell)
    return found


def amount_problem(outline: dict, spec: dict, button: dict) -> str:
    """The pay step's own amounts. A figure in a table or a link is not one of them."""
    from page_present import present

    outline = present(outline)
    if not button:
        return ""
    raw = (spec or {}).get("amount_cents")
    if raw is None or isinstance(raw, bool):
        return ""
    try:
        wanted = int(raw)
    except (TypeError, ValueError):
        return ""
    pairs = _step_pairs(outline, button)
    extras = [(amount, label) for amount, label in pairs if amount != wanted and amount != 0]
    if extras:
        amount, label = extras[0]
        return f"another amount is on the pay step: {_dollars(amount)} next to {label}"
    if wanted and wanted not in [amount for amount, _label in pairs]:
        if not pairs and _one_labelled_total(outline, wanted):
            return ""
        return "The amount on the review page does not match the bill."
    return ""


def _one_labelled_total(outline: dict, wanted: int) -> bool:
    """The step has no amount. One labelled total elsewhere can be that amount.

    A second labelled total stops, even when both figures match the bill.
    A figure inside a link does not count.
    """
    from paygate import _AMOUNT_LABEL, cents_in

    found: list[int] = []
    for line in _lines(outline):
        if line.get("in_link"):
            continue
        text = str(line.get("text") or "")
        if not _AMOUNT_LABEL.search(text):
            continue
        found.extend(amount for amount in cents_in(text) if amount)
    return len(found) == 1 and found[0] == wanted


def _changes_total(field: dict, spec: dict) -> bool:
    """A ticked box whose own label carries an amount other than the bill."""
    from paygate import cents_in

    blob = " ".join(str(field.get(key) or "") for key in ("label", "value", "name"))
    raw = (spec or {}).get("amount_cents")
    try:
        wanted = int(raw)
    except (TypeError, ValueError):
        wanted = None
    for amount in cents_in(blob):
        if amount and amount != wanted:
            return True
    return False


def _box_counts(field: dict, button: dict, spec: dict) -> bool:
    """A checkbox on the pay step, or one whose tick changes that total."""
    if str(field.get("type") or "").lower() != "checkbox" or not field.get("checked"):
        return False
    if _in_step(field, button):
        return True
    return _changes_total(field, spec)


def _foreign_frame(outline: dict, button: dict | None = None) -> bool:
    """A payment-provider frame on the pay step. A frame with no region is page-wide."""
    page = str((outline or {}).get("host") or "").lower()
    button_region = _region_of(button or {})
    for frame in (outline or {}).get("frames") or []:
        if not isinstance(frame, dict):
            continue
        host = str(frame.get("host") or "").lower()
        if not host or host == page:
            continue
        region = str(frame.get("region") or "")
        if region and button_region and region != button_region:
            continue
        return True
    return False


def pay_detail(outline: dict, spec: dict | None = None, final: bool = True, ref: str = "") -> dict:
    """What the final pay step itself shows. Other pages of the run are not judged here."""
    from page_present import present

    outline = present(outline)
    empty = {"rule": "", "message": "", "check_key": ""}
    if not final:
        return dict(empty)
    spec = spec or {}
    targets = _targets(outline, ref)
    if not targets:
        return dict(empty)
    fields = [field for field in (outline or {}).get("fields") or [] if isinstance(field, dict)]
    for button in targets:
        for field in fields:
            if payment_entry(field) and _in_step(field, button):
                return {"rule": "new_payment_method", "message": "the page asks for a new card", "check_key": ""}
    if any(_foreign_frame(outline, button) for button in targets):
        return {"rule": "new_payment_method", "message": "the page asks for a new card", "check_key": ""}
    saved = str(spec.get("payment_method") or "")
    for button in targets:
        for field in fields:
            if not _in_step(field, button):
                continue
            chosen = _chosen_method(field)
            if chosen and (not saved or not _same_method(saved, chosen)):
                return {"rule": "different_account", "message": "", "check_key": ""}
    allowed = {str(item) for item in (spec.get("site_checks") or []) if str(item)}
    allowed.update(str(item) for item in (spec.get("betty_checks") or []) if str(item))
    for button in targets:
        for field in fields:
            if not _box_counts(field, button, spec):
                continue
            key = str(field.get("name") or field.get("ref") or "").strip()
            if key and key in allowed:
                continue
            label = " ".join(str(field.get("label") or key or "box").split())[:80] or "box"
            return {"rule": "upsell", "message": f"a box is ticked: {label}", "check_key": key}
    for button in targets:
        problem = amount_problem(outline, spec, button)
        if problem.startswith("another amount"):
            return {"rule": "upsell", "message": problem, "check_key": ""}
    return dict(empty)


def pay_stop(outline: dict, spec: dict | None = None, final: bool = True, ref: str = "") -> str:
    """The pay-step rule. Empty means this step can still use the saved method.

    Extra amount, a ticked box, and a new card are judged only for the final
    pay step. A list of other bills or a login checkbox does not end the run.
    """
    return str(pay_detail(outline, spec, final=final, ref=ref).get("rule") or "")


def blocked(kind: str, step: str, ref: str, text: str, outline: dict, spec: dict | None = None) -> str:
    """Return the rule name when this step must not run. Empty means allowed.

    `text` is ignored for type steps so a password is never matched or logged.
    """
    from page_present import present

    outline = present(outline)
    spec = spec or {}
    kind = kind or "pay"
    if kind == "pay":
        final = False
        if step == "click" and ref:
            from paygate import find_button, is_final_target
            final = is_final_target(find_button(outline, ref))
        rule = pay_stop(outline, spec, final=final, ref=ref if final else "")
        if rule:
            return rule
    if step == "goto":
        return _deny(_norm(text))
    if step == "type":
        field = _field(outline, ref)
        if field_sensitive(field):
            return "sensitive"
        blob = _field_blob(field)
        rule = _deny(blob)
        if rule:
            return rule
        if kind == "form":
            return ""
        if (field.get("type") or "").lower() == "password":
            return ""
        if (field.get("autocomplete") or "").lower() in {"username", "current-password", "one-time-code"}:
            return ""
        if _address_auto(field.get("autocomplete") or ""):
            return ""
        if _LOGIN_FIELD.search(blob):
            return ""
        return "not_allowed"
    if step == "click":
        button = _button(outline, ref)
        blob = " ".join(
            str(button.get(key) or "")
            for key in ("text", "aria", "href")
        )
        if not blob.strip():
            blob = str(text or "")
        rule = _deny(_norm(blob))
        if rule:
            return rule
        if _click_allowed(kind, blob, spec):
            return ""
        return "not_allowed"
    return ""
