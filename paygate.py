"""Final-pay gate. It reads the page model, not one vendor's exact words."""

from __future__ import annotations

import re

from guards import amount_problem, blocked, pay_detail, payment_entry
from hosts import same_site
from markpaid import parse_amount_cents, parse_date

ONCE = "Betty stops once before paying. Check the payee and amount, then Confirm with your payment PIN."
_AFTER = {
    "new_payment_method": "Your turn: review this page. Betty saw a request to add a payment method.",
    "different_account": "Your turn: review this page. Betty saw a different payment account.",
    "upsell": "Your turn: review this page. Betty saw an extra item or an enrollment box.",
}

_GATE = re.compile(
    r"(pay|submit|confirm|authori[sz]e|\bplace\b|complete|finish|process|"
    r"make\s+(?:a\s+)?payment|schedule\s+(?:a\s+)?payment|send\s+payment)",
    re.I,
)
_NOT_FINAL = re.compile(r"^(sign[\s-]?in|log[\s-]?in|sign[\s-]?on|back|cancel)\b", re.I)
_US_MONEY = re.compile(
    r"(?:usd\s*)?\$?\s*(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?(?!\d)(?!\.\d)",
    re.I,
)
_EU_MONEY = re.compile(r"(\d{1,3}(?:\.\d{3})+),(\d{1,2})(?!\d)")
_EU_PLAIN = re.compile(r"(?<![\d.])(\d+),(\d{1,2})(?!\d)")
_ENTITY = re.compile(
    r"\b(incorporated|inc|l l c|llc|corp|corporation|company|co op|coop|co)\b",
    re.I,
)
_CONF = re.compile(
    r"(?:confirmation|reference|transaction|payment|receipt|trace)"
    r"\s*(?:number|#|no\.?|code|id)\s*[#:]?\s*"
    r"([A-Za-z0-9][A-Za-z0-9._-]{3,39})",
    re.I,
)
_AMOUNT_LABEL = re.compile(r"\b(?:amount|paid|payment|total)\b", re.I)
_MONEY_TOKEN = re.compile(
    r"(?:usd\s*)?\$\s*\d{1,3}(?:,\d{3})+\.\d{2}"
    r"|(?:usd\s*)?\$\s*\d+\.\d{2}"
    r"|usd\s*\d{1,3}(?:,\d{3})+\.\d{2}"
    r"|usd\s*\d+\.\d{2}"
    r"|(?:usd\s*)?\$\s*\d{1,3}(?:,\d{3})+"
    r"|(?:usd\s*)?\$\s*\d+"
    r"|\d{1,3}(?:,\d{3})+\.\d{2}"
    r"|\d{1,3}(?:\.\d{3})+,\d{2}"
    r"|\d+\.\d{2}"
    r"|\d+,\d{2}",
    re.I,
)
_DATE = re.compile(
    r"(\d{4}-\d{2}-\d{2}|\d{8}|\d{1,2}/\d{1,2}/\d{2,4}|[A-Za-z]+\s+\d{1,2},?\s+\d{4})",
)


def button_words(button: dict) -> str:
    return " ".join(str((button or {}).get(key) or "") for key in ("text", "aria", "value")).strip()


def is_final_target(button: dict) -> bool:
    words = button_words(button)
    if not words and str((button or {}).get("type") or "").lower() != "submit":
        return False
    if _NOT_FINAL.search(words):
        return False
    if _GATE.search(words):
        return True
    return str((button or {}).get("type") or "").lower() == "submit"


_HOLD = {"outline": None, "index": None, "facts": None, "payee": None}


def find_button(outline: dict, ref: str) -> dict:
    from page_present import present

    outline = present(outline)
    wanted = str(ref or "")
    if not wanted:
        return {}
    index = _HOLD["index"] if _HOLD["outline"] is outline else None
    if index is None:
        index = {}
        for button in (outline or {}).get("buttons") or []:
            if isinstance(button, dict):
                name = str(button.get("ref") or "")
                if name and name not in index:
                    index[name] = button
        _HOLD["outline"] = outline
        _HOLD["index"] = index
        _HOLD["facts"] = None
    return index.get(wanted) or {}


def _money_ok(token: str) -> bool:
    return bool(re.search(r"[$]|usd|,|\.", token or "", re.I))


def _covered(spans: list[tuple[int, int]], start: int, end: int) -> bool:
    return any(start < stop and end > begin for begin, stop in spans)


def _amount_token(raw: str, start: int, end: int) -> str | None:
    """Keep a leading minus or parentheses on the matched number, and drop a fragment."""
    if start > 0 and raw[start - 1] == "(":
        start -= 1
    elif start > 0 and raw[start - 1] in "-+" and (start == 1 or raw[start - 2].isspace() or raw[start - 2] == "("):
        start -= 1
    if end < len(raw) and raw[end] == ")":
        end += 1
    elif end < len(raw) and raw[end] == "-" and (end + 1 == len(raw) or raw[end + 1].isspace()):
        end += 1
    if start > 0 and raw[start - 1] in "0123456789.,":
        return None
    if end < len(raw) and raw[end] in "0123456789.,":
        return None
    return raw[start:end]


def cents_in(text: str) -> list[int]:
    raw = str(text or "")
    if re.fullmatch(r"\s*\d{1,3}(?: \d{3})+(?:,\d{1,2})?\s*", raw):
        cents = parse_amount_cents(raw)
        if cents is not None:
            return [cents]
    found: list[int] = []
    spans: list[tuple[int, int]] = []
    for pattern in (_EU_MONEY, _EU_PLAIN, _US_MONEY):
        for match in pattern.finditer(raw):
            if _covered(spans, *match.span()):
                continue
            token = _amount_token(raw, *match.span())
            if token is None:
                continue
            if pattern is _US_MONEY and not _money_ok(match.group(0)):
                continue
            cents = parse_amount_cents(token)
            if cents is None:
                continue
            spans.append(match.span())
            found.append(cents)
    return found


def page_text(outline: dict, button: dict | None = None) -> str:
    from page_present import present

    outline = present(outline)
    parts = [str((outline or {}).get("title") or "")]
    parts.extend(str(line) for line in (outline or {}).get("text") or [])
    parts.extend(str(cell) for cell in (outline or {}).get("cells") or [])
    for row in (outline or {}).get("headings") or []:
        if isinstance(row, dict):
            parts.append(str(row.get("text") or ""))
    for row in (outline or {}).get("buttons") or []:
        if isinstance(row, dict) and not _is_link(row):
            parts.append(button_words(row))
    if button and not _is_link(button):
        parts.append(button_words(button))
    return "\n".join(parts)


def token_seq(value: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", str(value or "").casefold())


def contains_tokens(haystack: str, needle: str) -> bool:
    """True when needle's whole tokens appear in order, not inside a longer token."""
    wanted = token_seq(needle)
    have = token_seq(haystack)
    if not wanted or len(have) < len(wanted):
        return False
    width = len(wanted)
    return any(have[index:index + width] == wanted for index in range(len(have) - width + 1))


def invoice_allows(invoice: str, blob: str) -> bool:
    """A short invoice number never identifies a button by itself."""
    text = str(invoice or "").strip()
    if len(text) < 4:
        return False
    return contains_tokens(blob, text)


def norm_payee(value: str) -> str:
    text = str(value or "").casefold().replace("&", " and ")
    text = re.sub(r"[^a-z0-9]+", " ", text)
    text = re.sub(r"\bco\s+op\b", " ", text)
    text = _ENTITY.sub(" ", text)
    return " ".join(text.split())


def payee_visible(outline: dict, spec: dict) -> bool:
    wanted = norm_payee(str((spec or {}).get("payee") or ""))
    if not wanted:
        return False
    shown = norm_payee(page_text(outline))
    return contains_tokens(shown, wanted)


def _state_word(raw) -> str:
    if isinstance(raw, bool):
        return "on" if raw else "off"
    if isinstance(raw, str) and raw.strip():
        low = raw.strip().lower()
        if low == "true":
            return "on"
        if low == "false":
            return "off"
    return ""


def control_state(button: dict) -> str:
    """on or off from the control itself. Empty when the control has no state."""
    if not isinstance(button, dict):
        return ""
    for key in ("aria_pressed", "aria-pressed", "aria_checked", "aria-checked"):
        state = _state_word(button.get(key))
        if state:
            return state
    role = str(button.get("role") or "").lower()
    if button.get("selected") is True or (button.get("checked") is True and role in {"switch", "checkbox", "radio"}):
        return "on"
    if button.get("checked") is False and role in {"switch", "checkbox"}:
        return "off"
    return ""


def is_autopay_control(button: dict) -> bool:
    if control_state(button):
        return True
    return str((button or {}).get("role") or "").lower() == "switch"


def autopay_state(outline: dict) -> str:
    found = []
    for button in (outline or {}).get("buttons") or []:
        state = control_state(button)
        if state:
            found.append(state)
    if len(set(found)) == 1:
        return found[0]
    return ""


def _step_button(outline: dict, ref: str) -> dict:
    if ref:
        return find_button(outline, ref)
    for button in (outline or {}).get("buttons") or []:
        if isinstance(button, dict) and is_final_target(button):
            return button
    return {}


def review_problem(outline: dict, spec: dict, ref: str = "") -> str:
    problem = amount_problem(outline, spec, _step_button(outline, ref))
    if problem:
        return problem
    if not payee_visible(outline, spec):
        return "The payee on the review page does not match the bill."
    return ""


_NAV = re.compile(r"^(continue|next)\b", re.I)
DID_NOT_PRESS = "Needs review: Betty did not press pay"
MAYBE_PAID = "Needs review: A payment may have gone through, check the vendor site"
AUTOPAY_MAYBE = "Needs review: The autopay change may have gone through, check the vendor site"
_NOTHING_PAID = "Expired. Nothing was paid."
UNREAD_AMOUNT = "Betty could not read the amount on the page"
CHECK_SITE = "Needs review: Check the vendor site"


UNREACHED = "Betty couldn't reach Lightchain. Nothing was paid."


def job_end(submitted: int, clicking: bool, reached, why: str) -> tuple[str, str]:
    """How a pay or autopay model step ends.

    A press that was sent, or is on its way, stays a hard stop. Nothing pressed,
    and the job never reached the model, leaves the bill payable. A model that
    answered fail still needs a person. The flag is the job's, not its words.
    A form setup already keeps its record when the model cannot be reached.
    """
    if int(submitted or 0) or clicking:
        return "failed", why
    if reached is False:
        return "failed", UNREACHED
    return "needs_review", why


def click_end(
    kind: str, submitted: int = 0, clicking: bool = False, reason: str = "", change: str = "",
) -> tuple[str, str]:
    """How a run ends when a person stops it, it times out, or the process restarts.

    A click that was sent, or is on its way, is never a plain cancel. The words
    name what was clicked. A payment and an autopay change are not the same fact.
    """
    if int(submitted or 0) or clicking:
        if change == "autopay":
            return "interrupted", AUTOPAY_MAYBE
        return "interrupted", MAYBE_PAID
    if kind == "cancel":
        return "cancelled", "Cancelled."
    if kind == "clock":
        return "timed_out", "The pay run timed out."
    if kind in {"expire", "restart", "timeout"}:
        return "expired", _NOTHING_PAID
    clean = " ".join(str(reason or "the screen locked").split())[:80] or "the screen locked"
    return "failed", f"Betty stopped: {clean}. Nothing was paid."


def page_charge(outline: dict, button: dict | None = None) -> dict:
    """The amount and payee this page itself shows. A table cell counts."""
    blob = page_text(outline, button)
    labelled = _best_amount(blob)
    cents = None
    if labelled:
        parsed = parse_amount_cents(labelled.replace("USD", "").replace("usd", ""))
        cents = parsed if parsed is not None else (cents_in(labelled) or [None])[0]
    amounts = []
    for amount in cents_in(blob):
        if amount and amount not in amounts:
            amounts.append(amount)
    if cents is None and len(amounts) == 1:
        cents = amounts[0]
        labelled = labelled or str(cents)
    payee = ""
    wanted = norm_payee(str((outline or {}).get("_payee") or ""))
    return {
        "page_amount_cents": cents,
        "page_amount_text": labelled,
        "page_amounts": amounts,
        "page_payee": payee,
        "blob": blob,
    }


def _page_facts(outline: dict, spec: dict) -> dict:
    """Amounts and the payee, once per outline. Every button on that page reuses them."""
    payee = str((spec or {}).get("payee") or "")
    if _HOLD["outline"] is outline and _HOLD["facts"] is not None and _HOLD["payee"] == payee:
        return _HOLD["facts"]
    found = charge_facts(outline, spec, None)
    _HOLD["outline"] = outline
    _HOLD["facts"] = found
    _HOLD["payee"] = payee
    return found


def charge_facts(outline: dict, spec: dict, button: dict | None = None) -> dict:
    facts = page_charge(outline, button)
    wanted = norm_payee(str((spec or {}).get("payee") or ""))
    shown = ""
    if wanted:
        for line in facts["blob"].splitlines():
            if contains_tokens(norm_payee(line), wanted):
                shown = " ".join(line.split())[:120]
                break
    facts["page_payee"] = shown
    facts.pop("blob", None)
    return facts


def _action_buttons(outline: dict) -> list[dict]:
    found = []
    for row in (outline or {}).get("buttons") or []:
        if not isinstance(row, dict) or not str(row.get("ref") or ""):
            continue
        words = button_words(row)
        if _NOT_FINAL.search(words) or _NAV.search(words):
            continue
        found.append(row)
    return found


def _is_link(button: dict) -> bool:
    """An anchor. A control with no type key is not treated as a link."""
    if not isinstance(button, dict) or "type" not in button:
        return False
    if str(button.get("role") or "").lower() in {"button", "switch"}:
        return False
    return str(button.get("type") or "") == ""


_LOGIN_TOKEN = {"username", "email", "current-password", "one-time-code"}


def _login_tokens(value: str) -> list[str]:
    """Autocomplete tokens after a section or shipping prefix. The token itself is the test."""
    tokens = [part for part in re.split(r"\s+", str(value or "").strip().lower()) if part]
    while tokens and (tokens[0] in {"shipping", "billing"} or tokens[0].startswith("section-")):
        tokens.pop(0)
    return tokens


def _login_or_code_field(field: dict) -> bool:
    """A password box, a username or code token, or an email box on a first page."""
    if not isinstance(field, dict):
        return False
    kind = str(field.get("type") or "").lower()
    if kind in {"password", "email"}:
        return True
    return any(token in _LOGIN_TOKEN for token in _login_tokens(field.get("autocomplete") or ""))


def _pay_words(button: dict) -> bool:
    """True when the control's own words are a pay word and not a non-final word."""
    words = button_words(button)
    if not words or _NOT_FINAL.search(words):
        return False
    return bool(_GATE.search(words))


def is_sign_in_step(outline: dict, button: dict) -> bool:
    """A click that only continues a login. A pay word, a charge, or a new card box is not this."""
    if not isinstance(button, dict) or not button:
        return False
    fields = [row for row in (outline or {}).get("fields") or [] if isinstance(row, dict)]
    if not any(_login_or_code_field(row) for row in fields):
        return False
    if any(payment_entry(row) for row in fields):
        return False
    if page_charge(outline, button).get("page_amount_cents") is not None:
        return False
    if _pay_words(button):
        return False
    return True


def _could_pay(button: dict) -> bool:
    """A submit, an autopay control, or a final pay control. A link or a denied control is not one."""
    if not isinstance(button, dict) or not button or _is_link(button):
        return False
    from guards import _deny, _norm
    if _deny(_norm(button_words(button))):
        return False
    if is_autopay_control(button):
        return True
    if str(button.get("type") or "").lower() == "submit":
        return True
    return is_final_target(button)


def structural_pay(button: dict, outline: dict) -> bool:
    """A control that can submit a form, enroll, or move money. Another pay control makes it ambiguous."""
    if not isinstance(button, dict) or not button or _is_link(button):
        return False
    from guards import _deny, _norm
    if _deny(_norm(button_words(button))):
        return False
    ref = str(button.get("ref") or "")
    for row in (outline or {}).get("buttons") or []:
        if not isinstance(row, dict):
            continue
        other = str(row.get("ref") or "")
        if not other or other == ref or not _could_pay(row):
            continue
        return False
    if _could_pay(button):
        return True
    # A known pay word is not required when this is the only control on a priced page.
    # Log out, Help, and Cancel still do not compete with a known pay control above.
    words = button_words(button)
    if _NOT_FINAL.search(words or ""):
        return False
    if page_charge(outline, button).get("page_amount_cents") is None:
        return False
    for row in (outline or {}).get("buttons") or []:
        if not isinstance(row, dict):
            continue
        other = str(row.get("ref") or "")
        if not other or other == ref or _is_link(row):
            continue
        return False
    return True


def _stop(message: str, rule: str, facts: dict) -> dict:
    return {"kind": "stop", "rule": rule, "message": message, **facts}


def _problem_rule(problem: str) -> str:
    if str(problem or "").startswith("The payee"):
        return "payee"
    return "amount"


def amount_was_read(value) -> bool:
    """Null, an empty string, and a boolean are not an amount. Zero is a real read."""
    if value is None or isinstance(value, bool):
        return False
    if isinstance(value, str) and not str(value).strip():
        return False
    return True


def page_fingerprint(outline: dict) -> dict:
    """URL, title, amounts, and form fields. The same tuple is the same page."""
    facts = page_charge(outline or {}, None)
    fields = []
    for row in (outline or {}).get("fields") or []:
        if not isinstance(row, dict):
            continue
        fields.append("\t".join([
            str(row.get("name") or ""),
            str(row.get("type") or ""),
            str(row.get("label") or ""),
        ]))
    return {
        "pay_url": str((outline or {}).get("url") or ""),
        "pay_title": str((outline or {}).get("title") or ""),
        "pay_amounts": list(facts.get("page_amounts") or []),
        "pay_form": "\n".join(fields),
    }


def same_fingerprint(outline: dict, mark: dict | None) -> bool:
    if not _has_fingerprint(mark or {}):
        return False
    current = page_fingerprint(outline)
    for key in ("pay_url", "pay_title", "pay_form"):
        if key in mark and current[key] != str(mark.get(key) or ""):
            return False
    if "pay_amounts" in mark and list(current["pay_amounts"]) != list(mark.get("pay_amounts") or []):
        return False
    return True


def _has_fingerprint(run: dict) -> bool:
    return any(key in (run or {}) for key in ("pay_url", "pay_title", "pay_amounts", "pay_form"))


def pay_gate(outline: dict, spec: dict, ref: str, run: dict | None = None) -> dict:
    """Every pay or autopay click. Before the one tap a final target confirms or stops."""
    from page_present import present

    outline = present(outline)
    run = run or {}
    submitted = int(run.get("submitted") or 0)
    extra = int(run.get("extra") or 0)
    spec = spec or {}
    button = find_button(outline, ref)
    intent = str(spec.get("intent") or "pay")
    facts = _page_facts(outline, spec)
    if ref and not button:
        return _stop("Needs review: that control is not on the page.", "missing", facts)
    from guards import _deny, _norm
    denied = _deny(_norm(button_words(button))) if button else ""
    if denied:
        stop = _stop("Needs review: Betty stopped before paying.", denied, facts)
        if is_sign_in_step(outline, button):
            stop["signin"] = True
        return stop
    if is_sign_in_step(outline, button):
        return {"kind": "pass", "signin": True}
    if intent in {"check_payment", "autopay_check"}:
        if button and _is_link(button):
            return {"kind": "pass", **facts}
        return _stop("Needs review: this check does not pay.", "check", facts)
    if intent.startswith("autopay") and not structural_pay(button, outline):
        if button and _is_link(button):
            return {"kind": "pass", **facts}
        return _stop("Needs review: Betty stopped before paying.", "autopay", facts)
    if (
        facts.get("page_amount_cents") is not None
        and button
        and not structural_pay(button, outline)
        and not _is_link(button)
    ):
        return _stop("Needs review: Betty could not tell which button pays.", "ambiguous", facts)
    if (
        submitted <= 0
        and button
        and not _is_link(button)
        and not amount_was_read(facts.get("page_amount_cents"))
        and facts.get("page_payee")
    ):
        return _stop(UNREAD_AMOUNT, "unread", facts)
    if not structural_pay(button, outline):
        return {"kind": "pass"}
    if is_autopay_control(button) and intent.startswith("autopay"):
        if submitted <= 0:
            return {"kind": "confirm", "message": ONCE, "control": control_state(button), **facts}
        return {"kind": "pass", "gated": True}
    if submitted <= 0:
        detail = pay_detail(outline, spec, final=True, ref=str(button.get("ref") or ref))
        if detail.get("rule"):
            stop = _stop(
                detail.get("message") or _AFTER.get(detail["rule"], "Needs review: Betty stopped before paying."),
                detail["rule"],
                facts,
            )
            if detail.get("check_key"):
                stop["offer_check"] = detail["check_key"]
            return stop
        problem = review_problem(outline, spec, ref)
        if problem:
            return _stop(problem, _problem_rule(problem), facts)
        if not payee_visible(outline, spec) or not facts.get("page_payee"):
            return _stop("The payee on the review page does not match the bill.", "payee", facts)
        return {
            "kind": "confirm",
            "message": ONCE,
            "bill_amount_cents": int(spec.get("amount_cents") or 0),
            "bill_payee": str(spec.get("payee") or ""),
            **facts,
        }
    host = str((outline or {}).get("host") or "")
    wanted_host = str(spec.get("vendor_host") or "")
    if wanted_host and not same_site(host, wanted_host):
        return _stop("Needs review: the page is not on the vendor site.", "host", facts)
    detail = pay_detail(outline, spec, final=True, ref=str(button.get("ref") or ref))
    if detail.get("rule"):
        stop = _stop(
            detail.get("message") or _AFTER.get(detail["rule"], "Needs review: Betty stopped before paying."),
            detail["rule"],
            facts,
        )
        if detail.get("check_key"):
            stop["offer_check"] = detail["check_key"]
        return stop
    problem = review_problem(outline, spec, ref)
    if problem:
        return _stop(problem, _problem_rule(problem), facts)
    confirmed_ref = str(run.get("confirmed_ref") or "")
    same_control = bool(confirmed_ref) and str(ref or "") == confirmed_ref
    if same_control or same_fingerprint(outline, run) or not _has_fingerprint(run):
        return _stop(CHECK_SITE, "same_page", facts)
    if extra >= 3:
        return _stop("Needs review: this payment has too many pay steps.", "steps", facts)
    return {"kind": "pass", "gated": True}


def click_rule(
    outline: dict, spec: dict, ref: str, confirmed_ref: str = "", submitted: int = 0, extra: int = 0,
    mark: dict | None = None,
) -> str:
    """The one click decision. After Confirm, that element is allowed. Anything else uses the same gate."""
    run = {
        "submitted": int(submitted or 0),
        "extra": int(extra or 0),
        "confirmed_ref": str(confirmed_ref or ""),
    }
    if mark:
        run.update(mark)
    gate = pay_gate(outline, spec, ref, run)
    kind = gate.get("kind")
    if kind == "stop":
        return str(gate.get("rule") or "not_allowed")
    if gate.get("signin"):
        return ""
    if kind == "confirm" and str(ref or "") != str(confirmed_ref or ""):
        return "not_allowed"
    button = find_button(outline, ref)
    if confirmed_ref and str(ref or "") == str(confirmed_ref):
        from guards import _deny, _norm
        return _deny(_norm(button_words(button)))
    if kind == "pass" and _is_link(button):
        return ""
    return blocked(str((spec or {}).get("intent") or "pay"), "click", ref, "", outline, spec)


def sole_confirm_ref(outline: dict, spec: dict, submitted: int = 0) -> str:
    """The only button on this page that would stop for Confirm. Empty when there is not exactly one."""
    found: list[str] = []
    for button in (outline or {}).get("buttons") or []:
        if not isinstance(button, dict):
            continue
        ref = str(button.get("ref") or "")
        if not ref:
            continue
        if pay_gate(outline, spec, ref, {"submitted": submitted}).get("kind") == "confirm":
            found.append(ref)
    if len(found) == 1:
        return found[0]
    return ""


def pay_recovery_ref(kind: str, ref: str, text: str, outline: dict, spec: dict | None = None, submitted: int = 0) -> str:
    """A stray step that is merely not allowed can still stop on the one real pay button.

    Named denies (a transfer, a new card, a statement) are not recovered.
    """
    spec = spec or {}
    intent = str(spec.get("intent") or "pay")
    if intent != "pay" or kind not in {"type", "click"}:
        return ""
    rule = blocked(intent, kind, ref, "" if kind == "type" else (text or ""), outline, spec)
    if rule != "not_allowed":
        return ""
    return sole_confirm_ref(outline, spec, submitted)


def decision(outline: dict, spec: dict, ref: str, submitted: int = 0, extra: int = 0) -> dict:
    """pass clicks. confirm is the one PIN for this run. stop does not click and does not ask again."""
    gate = pay_gate(outline, spec, ref, {"submitted": int(submitted or 0), "extra": int(extra or 0)})
    if gate.get("kind") == "pass" and gate.get("gated"):
        return {"kind": "pass", "gated": True}
    if gate.get("kind") == "pass":
        return {"kind": "pass"}
    if gate.get("kind") == "confirm":
        return {"kind": "confirm", "message": gate.get("message") or ONCE}
    return {"kind": "stop", "message": gate.get("message") or "Needs review: Betty stopped before paying."}


def _amount_score(token: str) -> int:
    score = 0
    if re.search(r"\$|usd", token, re.I):
        score += 4
    if re.search(r"[.,]\d{2}$", token.strip()):
        score += 2
    if "," in token or "." in token:
        score += 1
    return score


def _best_amount(blob: str) -> str:
    """A labeled dollar figure. A date or a bare leftover digit does not count."""
    best = ""
    best_score = -1
    lines = str(blob or "").splitlines()
    for index, line in enumerate(lines):
        if not _AMOUNT_LABEL.search(line):
            continue
        chunks = [line]
        if not _MONEY_TOKEN.search(line) and index + 1 < len(lines):
            nxt = lines[index + 1]
            if not re.fullmatch(r"\s*\d{1,2}/\d{1,2}/\d{2,4}\s*", nxt):
                chunks.append(nxt)
        for chunk in chunks:
            for match in _MONEY_TOKEN.finditer(chunk):
                token = match.group(0).strip()
                if parse_date(token):
                    continue
                score = _amount_score(token)
                if score > best_score:
                    best = token
                    best_score = score
    return best


def read_confirmation(outline: dict) -> dict:
    blob = page_text(outline)
    conf = ""
    for match in _CONF.finditer(blob):
        token = match.group(1).strip(" .")
        if token.casefold() not in {"number", "date", "paid", "total"}:
            conf = token
            break
    date_text = ""
    for match in _DATE.finditer(blob):
        if parse_date(match.group(1)):
            date_text = match.group(1)
            break
    return {
        "conf_number": conf,
        "amount_text": _best_amount(blob),
        "date_text": date_text,
        "page_host": (outline or {}).get("host") or "",
    }


def amount_matches(text: str, cents: int) -> bool:
    parsed = parse_amount_cents(str(text or "").replace("USD", "").replace("usd", ""))
    if parsed is None:
        values = cents_in(text)
        return cents in values
    return parsed == cents
