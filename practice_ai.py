"""Scripted stand-in for Lightchain.chat. It never calls the network."""

from __future__ import annotations

import json
import re
import time
import unicodedata

from actions import validate_action


SENSITIVE_STOP = "This form asks for sensitive details. Finish it yourself."
FILING_STOP = "Betty does not file taxes, payroll, or sworn government forms."

_DATE_TYPES = frozenset({"date", "datetime", "datetime-local", "month", "week", "time"})
_CHOICE_TYPES = frozenset({"radio", "select", "select-one", "select-multiple"})

_SENSITIVE_RE = re.compile(
    r"(social security|\bssn\b|card[\s_-]*number|credit card|debit card|\bcvv\b|\bcvc\b|"
    r"routing[\s_-]*number|bank[\s_-]*account|\biban\b|tax id|taxpayer|full tax|\bein\b)",
    re.I,
)
_FILING_RE = re.compile(
    r"(tax return|tax filing|form 1040|form 941|payroll filing|payroll tax|"
    r"sworn statement|under penalty of perjury|affidavit)",
    re.I,
)


class PracticeAI:
    """Same chat() shape as Lightchain. The reply is chosen from the page outline."""

    def chat(self, job_type: str, messages: list[dict], max_tokens: int = 256, require_json: bool = True) -> dict:
        started = time.perf_counter()
        if job_type == "briefing":
            text = "Practice summary. No Lightchain job was used."
            return {
                "ok": True,
                "model": "practice",
                "seconds": round(time.perf_counter() - started, 3),
                "job_id": None,
                "parsed": {"text": text},
                "content": text,
                "text": text,
                "job_type": job_type,
            }
        if job_type in {"review", "report"}:
            text = "Practice summary only. Not a business recommendation."
            return {
                "ok": True,
                "model": "practice",
                "seconds": round(time.perf_counter() - started, 3),
                "job_id": None,
                "parsed": {"text": text},
                "content": text,
                "text": text,
                "job_type": job_type,
            }
        raw = ""
        for message in reversed(messages or []):
            if message.get("role") == "user":
                raw = str(message.get("content") or "")
                break
        try:
            payload = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            payload = {}
        if not isinstance(payload, dict):
            payload = {}
        if job_type == "form":
            plan = plan_form(payload.get("outline") or {}, payload)
            return {
                "ok": True,
                "model": "practice",
                "seconds": round(time.perf_counter() - started, 3),
                "job_id": None,
                "parsed": plan,
                "content": plan.get("why") or "",
                "job_type": job_type,
            }
        action = next_action(payload.get("outline") or {}, payload)
        checked, _reason = validate_action(action)
        parsed = checked or {"action": "fail", "ref": "", "text": "", "why": "The page could not be read."}
        return {
            "ok": True,
            "model": "practice",
            "seconds": round(time.perf_counter() - started, 3),
            "job_id": None,
            "parsed": parsed,
            "job_type": job_type,
        }


def plan_form(outline: dict, known: dict) -> dict:
    """Map fields from profile, vendor, or the one-line purpose. Never invent a value."""
    from page_present import present

    outline = present(outline if isinstance(outline, dict) else {})
    known = known if isinstance(known, dict) else {}
    purpose = str(known.get("purpose") or "")
    if _filing_outline(outline):
        return _form_stop(FILING_STOP)
    if _page_sensitive(outline):
        return _form_stop(SENSITIVE_STOP)
    fields = []
    needs = []
    for field in outline.get("fields") or []:
        if not isinstance(field, dict):
            continue
        if (field.get("type") or "") == "password":
            continue
        mapped = _map_field(field, known, purpose)
        if mapped:
            fields.append(mapped)
        else:
            needs.append(need_from(field))
    return {
        "action": "fill",
        "fields": fields,
        "needs": needs,
        "why": "Mapped the fields Betty knows.",
    }


def _form_stop(why: str) -> dict:
    return {"action": "stop", "fields": [], "needs": [], "why": why}


def answer_kind(field: dict) -> str:
    """The kind of one real field. The label is not used."""
    if not isinstance(field, dict):
        return "words"
    kind = str(field.get("type") or "text").strip().lower()
    options = field.get("options")
    if kind == "checkbox":
        return "yes or no"
    if kind in _DATE_TYPES:
        return "a date"
    if kind in _CHOICE_TYPES or (isinstance(options, list) and any(str(item or "").strip() for item in options)):
        return "a choice from its own list"
    return "words"


def answer_choices(field: dict) -> list[str]:
    """Option text already on the field. Empty when the field has no list."""
    if not isinstance(field, dict):
        return []
    raw = field.get("options")
    if not isinstance(raw, list):
        return []
    found = []
    for item in raw:
        if isinstance(item, dict):
            text = str(item.get("label") or item.get("text") or item.get("value") or "")
        else:
            text = str(item or "")
        text = " ".join(text.split())
        if text and text not in found:
            found.append(text[:80])
        if len(found) >= 8:
            break
    return found


def need_from(field: dict) -> dict:
    """One unanswered question, with the kind taken from that field."""
    label = str(field.get("label") or field.get("name") or "Field")
    row = {
        "ref": str(field.get("ref") or ""),
        "label": label,
        "kind": answer_kind(field),
    }
    choices = answer_choices(field)
    if choices and row["kind"] == "a choice from its own list":
        row["choices"] = choices
    return row


def _filing(text: str) -> bool:
    return bool(_FILING_RE.search(str(text or "")))


_SCHEMA_SECRET = {
    "ssn", "taxid", "ein", "iban", "cvv", "cvc", "pan",
    "cardnumber", "bankaccount", "accountnumber", "routingnumber",
}


def _schema_secret(field: dict) -> bool:
    token = re.sub(r"[^a-z0-9]", "", str(field.get("name") or "").lower())
    return token in _SCHEMA_SECRET


_ID_TOKEN = {
    "ssn", "sin", "tin", "ein", "iban", "cvv", "cvc", "pan", "aba", "routing",
}
_SECRET_TOKEN = {"bank", "account", "acct", "card", "debit", "credit"}
_SECRET_PREFIX = ("secur", "social", "taxpayer")
_NUMBER_TOKEN = {"no", "id", "num", "nr", "nro", "code", "number", "numero"}


def _fold(text: str) -> str:
    raw = unicodedata.normalize("NFKD", str(text or ""))
    stripped = "".join(ch for ch in raw if not unicodedata.combining(ch))
    return stripped.lower()


def _word_tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", _fold(text))


def _secret_word(token: str) -> bool:
    if token in _ID_TOKEN or token in _SECRET_TOKEN:
        return True
    return any(token.startswith(prefix) for prefix in _SECRET_PREFIX)


def meaning_sensitive(text: str) -> bool:
    """A field asks for a secret number. Accent folding covers the same words in another language."""
    if _SENSITIVE_RE.search(str(text or "")):
        return True
    tokens = _word_tokens(text)
    if any(token in _ID_TOKEN for token in tokens):
        return True
    return any(_secret_word(token) for token in tokens) and any(token in _NUMBER_TOKEN for token in tokens)


_PUBLIC_AUTO = {"username", "current-password", "new-password", "one-time-code", "email"}
_ADDRESS_CORE = re.compile(
    r"^(postal-code|street-address|address-line[123]|address-level[1-4]|country|country-name)$",
    re.I,
)


def _auto_core(value: str) -> str:
    """Autocomplete tokens after a section or shipping prefix."""
    tokens = [part for part in re.split(r"\s+", str(value or "").strip().lower()) if part]
    while tokens and (tokens[0] in {"shipping", "billing"} or tokens[0].startswith("section-")):
        tokens.pop(0)
    return " ".join(tokens)


def _address_auto(value: str) -> bool:
    core = _auto_core(value)
    return bool(core) and " " not in core and bool(_ADDRESS_CORE.match(core))


def field_sensitive(field: dict | None) -> bool:
    """Structure first. When that is silent, the accessible name is judged, not a word list on the markup."""
    field = field if isinstance(field, dict) else {}
    auto = _auto_core(field.get("autocomplete") or "")
    if auto.startswith("cc-") or _schema_secret(field):
        return True
    kind = str(field.get("type") or "").lower()
    if kind in {"password", "email"}:
        return False
    raw_auto = str(field.get("autocomplete") or "").lower()
    if raw_auto in _PUBLIC_AUTO or _address_auto(raw_auto):
        return False
    label = str(field.get("label") or field.get("aria") or "")
    return meaning_sensitive(label)


def _filing_outline(outline: dict) -> bool:
    for field in outline.get("fields") or []:
        if isinstance(field, dict) and str(field.get("type") or "").lower() == "file":
            return True
    return False


def page_secret(outline: dict) -> bool:
    """A schema secret or a secret-shaped value. A card box is judged at the pay step."""
    from shapes import secret_shape

    for field in (outline or {}).get("fields") or []:
        if not isinstance(field, dict):
            continue
        if _schema_secret(field) or secret_shape(str(field.get("value") or "")):
            return True
    return False


def _page_sensitive(outline: dict) -> bool:
    """The same field rule the type step uses, plus an empty payment box or a secret-shaped value."""
    from guards import payment_entry
    from shapes import secret_shape

    for field in outline.get("fields") or []:
        if not isinstance(field, dict):
            continue
        if field_sensitive(field) or payment_entry(field):
            return True
        if secret_shape(str(field.get("value") or "")):
            return True
    return False


def _map_field(field: dict, known: dict, purpose: str) -> dict | None:
    ref = str(field.get("ref") or "")
    label = str(field.get("label") or field.get("name") or "Field")
    answers = known.get("answers") if isinstance(known.get("answers"), dict) else {}
    typed = str(answers.get(ref) or "").strip()
    if typed:
        return {"ref": ref, "label": label, "value": typed[:500], "source": "you"}
    blob = f"{field.get('label') or ''} {field.get('name') or ''}".lower()
    profile = known.get("profile") if isinstance(known.get("profile"), dict) else {}
    vendor = known.get("vendor") if isinstance(known.get("vendor"), dict) else {}
    if "email" in blob:
        return _from(ref, label, profile.get("email"), "profile")
    if "phone" in blob:
        return _from(ref, label, profile.get("phone"), "profile")
    if "w-9" in blob or "w9" in blob:
        value = profile.get("w9") or vendor.get("w9")
        source = "profile" if profile.get("w9") else "vendor"
        return _from(ref, label, value, source)
    if "address" in blob:
        return _from(ref, label, profile.get("address"), "profile")
    if "company" in blob or "business name" in blob or "legal name" in blob:
        return _from(ref, label, profile.get("name") or profile.get("legal_name"), "profile")
    if "vendor" in blob:
        return _from(ref, label, vendor.get("name"), "vendor")
    if "note" in blob or "comment" in blob:
        return _from(ref, label, purpose, "you")
    return None


def _from(ref: str, label: str, value, source: str) -> dict | None:
    text = str(value or "").strip()
    if not text:
        return None
    return {"ref": ref, "label": label, "value": text[:500], "source": source}


def _login_step(outline: dict) -> dict | None:
    username = _field(outline, lambda field: _is_user(field) and not (field.get("value") or ""))
    if username:
        return {"action": "type", "ref": username["ref"], "text": {"secret": "username"}, "why": "Signing in…"}
    password = _field(outline, lambda field: (field.get("type") or "") == "password" and (field.get("value") or "") == "")
    if password:
        return {"action": "type", "ref": password["ref"], "text": {"secret": "password"}, "why": "Signing in…"}
    sign_in = _login_submit(outline)
    if sign_in:
        return {"action": "click", "ref": sign_in["ref"], "text": "", "why": "Signing in…"}
    return None


def _sensitive(outline: dict) -> bool:
    return _page_sensitive(outline)


def _autopay_next(outline: dict, intent: str, low: str) -> dict:
    """Sign in, then only the autopay control. Never a new card or a Pay button."""
    if _sensitive(outline):
        return _fail(SENSITIVE_STOP)
    fields = outline.get("fields") or []
    if "6-digit" in low or any(
        isinstance(field, dict) and str(field.get("name") or "") == "code" for field in fields
    ):
        return {"action": "ask_user", "ref": "", "text": "", "why": "Enter the code the site just sent"}
    step = _login_step(outline)
    if step:
        return step
    if intent == "autopay_check" and "confirmation number" in low:
        return {"action": "done", "ref": "", "text": "", "why": "Read the charge."}
    if intent == "autopay_check" and "autopay is off" in low:
        return _fail("Autopay is off on this site.")
    if intent == "autopay_on" and "autopay is on" in low:
        return {"action": "done", "ref": "", "text": "", "why": "Autopay is on."}
    if intent == "autopay_off" and "autopay is off" in low:
        return {"action": "done", "ref": "", "text": "", "why": "Autopay is off."}
    if intent == "autopay_on":
        toggle = _button(outline, lambda text: text.lower() == "turn autopay on")
        if toggle:
            return {"action": "click", "ref": toggle["ref"], "text": "", "why": "Ready to turn autopay on"}
    if intent == "autopay_off":
        toggle = _button(outline, lambda text: text.lower() == "turn autopay off")
        if toggle:
            return {"action": "click", "ref": toggle["ref"], "text": "", "why": "Ready to turn autopay off"}
    if intent == "autopay_check":
        history = _button(outline, lambda text: text.lower() in {"charge history", "charges"})
        if history:
            return {"action": "click", "ref": history["ref"], "text": "", "why": "Opening the charge history"}
    link = _button(outline, lambda text: "autopay" in text.lower())
    if link:
        return {"action": "click", "ref": link["ref"], "text": "", "why": "Opening autopay settings"}
    return {"action": "wait", "ref": "", "text": "", "why": "Waiting for the page"}


def _check_next(outline: dict, invoice: str, low: str) -> dict:
    """Sign in, then look for this invoice. Never a pay or confirm button."""
    if _sensitive(outline):
        return _fail(SENSITIVE_STOP)
    fields = outline.get("fields") or []
    if "6-digit" in low or any(
        isinstance(field, dict) and str(field.get("name") or "") == "code" for field in fields
    ):
        return {"action": "ask_user", "ref": "", "text": "", "why": "Enter the code the site just sent"}
    step = _login_step(outline)
    if step:
        return step
    number = str(invoice or "").strip()
    if number and number.lower() in low and "confirmation" in low:
        return {"action": "done", "ref": "", "text": "", "why": "Read the confirmation."}
    history = _button(outline, lambda text: "payment history" in text.lower())
    if history:
        return {"action": "click", "ref": history["ref"], "text": "", "why": "Opening payment history"}
    title = str((outline or {}).get("title") or "").lower()
    headings = " ".join(
        str(row.get("text") or "") for row in (outline.get("headings") or []) if isinstance(row, dict)
    ).lower()
    if "payment history" in title or "payment history" in headings:
        return _fail(f"No payment for invoice {number} was found on the site.")
    return {"action": "wait", "ref": "", "text": "", "why": "Waiting for the page"}


def next_action(outline: dict, goal: dict) -> dict:
    outline = outline or {}
    invoice = str((goal or {}).get("invoice_number") or "")
    blob = _blob(outline)
    low = blob.lower()
    if outline.get("error") or "something went wrong" in low or (outline.get("title") or "").strip().lower() == "error":
        return _fail("The page reported an error.")
    intent = str((goal or {}).get("intent") or "")
    if intent in {"autopay_on", "autopay_off", "autopay_check"}:
        return _autopay_next(outline, intent, low)
    if intent == "check_payment":
        return _check_next(outline, invoice, low)
    if "confirmation number" in low:
        return {"action": "done", "ref": "", "text": "", "why": "Read the confirmation."}
    if "6-digit" in low or _field(outline, lambda field: (field.get("name") or "") == "code"):
        return {"action": "ask_user", "ref": "", "text": "", "why": "Enter the code the site just sent"}
    username = _field(outline, lambda field: _is_user(field) and not (field.get("value") or ""))
    if username:
        return {"action": "type", "ref": username["ref"], "text": {"secret": "username"}, "why": "Signing in…"}
    password = _field(outline, lambda field: (field.get("type") or "") == "password" and (field.get("value") or "") == "")
    if password:
        return {"action": "type", "ref": password["ref"], "text": {"secret": "password"}, "why": "Signing in…"}
    sign_in = _login_submit(outline)
    if sign_in:
        return {"action": "click", "ref": sign_in["ref"], "text": "", "why": "Signing in…"}
    confirm = _button(outline, lambda text: text.lower() == "confirm")
    if confirm and "pay $" in low:
        return {"action": "click", "ref": confirm["ref"], "text": "", "why": "Ready to confirm the payment"}
    pay = _pay_control(outline)
    if pay:
        return {"action": "click", "ref": pay["ref"], "text": "", "why": "Opening the payment"}
    if invoice:
        link = _button(outline, lambda text: invoice in text)
        if link:
            return {"action": "click", "ref": link["ref"], "text": "", "why": f"Found invoice {invoice}"}
    return {"action": "wait", "ref": "", "text": "", "why": "Waiting for the page"}


def _fail(why: str) -> dict:
    return {"action": "fail", "ref": "", "text": "", "why": why}


def _blob(outline: dict) -> str:
    parts = [str(outline.get("title") or "")]
    for row in outline.get("headings") or []:
        parts.append(str(row.get("text") or ""))
    for line in outline.get("text") or []:
        parts.append(str(line))
    for row in outline.get("buttons") or []:
        parts.append(str(row.get("text") or ""))
    return "\n".join(parts)


def _is_user(field: dict) -> bool:
    """A login name box is type=email or an autocomplete/name of username or email."""
    if str(field.get("type") or "").lower() == "password":
        return False
    auto = str(field.get("autocomplete") or "").strip().lower()
    if auto in {"username", "email"} or str(field.get("type") or "").lower() == "email":
        return True
    return str(field.get("name") or "").strip().lower() in {"username", "email"}


def _login_submit(outline: dict) -> dict | None:
    """The form's submit control, once a password box is on the page."""
    fields = outline.get("fields") or []
    if not any(isinstance(field, dict) and str(field.get("type") or "").lower() == "password" for field in fields):
        return None
    submits = [
        button for button in (outline.get("buttons") or [])
        if isinstance(button, dict) and str(button.get("type") or "").lower() == "submit"
    ]
    if submits:
        return submits[0]
    buttons = [button for button in (outline.get("buttons") or []) if isinstance(button, dict)]
    if len(buttons) == 1:
        return buttons[0]
    return None


def _field(outline: dict, test) -> dict | None:
    for field in outline.get("fields") or []:
        if test(field):
            return field
    return None


def _button(outline: dict, test) -> dict | None:
    for button in outline.get("buttons") or []:
        if test(str(button.get("text") or "").strip()):
            return button
    return None


def _pay_control(outline: dict) -> dict | None:
    """The pay control is a button. A link is navigation, even when its words start the same way.

    The page outline marks a link with an empty type. A missing type is still a button for callers
    that only send text.
    """
    for button in outline.get("buttons") or []:
        if not isinstance(button, dict):
            continue
        if str(button.get("kind") or "") == "link":
            continue
        if button.get("type") == "":
            continue
        if str(button.get("text") or "").strip().lower().startswith("pay"):
            return button
    return None
