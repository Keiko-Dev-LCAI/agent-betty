"""The shapes a model reply is allowed to have. Extra fields are refused.

Cited ids have to be in the excerpts that were sent. A calendar "when" has to
be a shape dates._fields already accepts. An impossible calendar day is refused.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator, model_validator

import dates
import typedwhen

_POINT_KEYS = {
    "unit", "count", "weekday", "nth", "day_of_month", "month", "year",
    "edge", "plus_days", "side",
}
_SOURCES = {"calendar", "linked", "bills", "pay"}
_SKILLS = ("send-invoice", "check-paid", "what-owed", "paid-receipt")


def _point_ok(point) -> None:
    if not isinstance(point, dict):
        raise ValueError("when is not a date the engine accepts")
    extra = set(point) - _POINT_KEYS
    if extra:
        raise ValueError("when has a field the date engine does not accept")
    if dates._fields(point) is None:
        raise ValueError("when is not a date the engine accepts")
    year = int(point.get("year") or 0)
    month = int(point.get("month") or 0)
    day = int(point.get("day_of_month") or 0)
    if year and month and day:
        try:
            date(year, month, day)
        except ValueError as exc:
            raise ValueError("when is not a real day") from exc


def when_ok(when) -> None:
    """None, one point, from/to, or period. Nothing else."""
    if when is None:
        return
    if not isinstance(when, dict):
        raise ValueError("when is not a date the engine accepts")
    if typedwhen.is_typed(when):
        typedwhen.typed_ok(when)
        return
    if "from" in when or "to" in when:
        if set(when) - {"from", "to"} or "from" not in when or "to" not in when:
            raise ValueError("when is not a date the engine accepts")
        _point_ok(when.get("from"))
        _point_ok(when.get("to"))
        return
    if "period" in when:
        if set(when) != {"period"}:
            raise ValueError("when is not a date the engine accepts")
        _point_ok(when.get("period"))
        return
    _point_ok(when)


def _known(info: ValidationInfo) -> set[str]:
    context = info.context or {}
    return {str(item) for item in (context.get("known_ids") or ())}


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AskQuery(_Strict):
    measure: str = ""
    detail: str = ""
    group_by: str = "none"
    pick: str = ""
    vendor: str = ""
    category: str = ""
    status: str = ""
    cmp: str = ""
    cents: int | None = None


class AskEvent(_Strict):
    title: str = ""
    start: str = ""
    with_: str = Field(default="", alias="with")

    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class AskHelperDraft(_Strict):
    name: str = ""
    job: str = ""
    skills: list[str] = Field(default_factory=list)


class AskHelperTask(_Strict):
    name: str = ""
    request: str = ""


class AskReply(_Strict):
    answer: str = ""
    query: AskQuery = Field(default_factory=AskQuery)
    kind: Literal["question", "add_event", "period_list", "refuse", "new_helper", "helper_task", "staff_meeting"] = "question"
    helper: AskHelperDraft | None = None
    tasks: list[AskHelperTask] = Field(default_factory=list)
    action: Literal["", "pay", "approve", "send", "delete", "edit"] = ""
    record: str = ""
    when: dict | None = None
    event: AskEvent | None = None
    sources: list[str] | None = None
    bills_used: list[str] = Field(default_factory=list)
    total_cents: int | None = None
    rows_used: list[str] = Field(default_factory=list)
    on_hand: int | None = None
    on_order: int | None = None
    percent: float | int | None = None

    @field_validator("sources")
    @classmethod
    def _sources(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        if any(item not in _SOURCES for item in value):
            raise ValueError("sources has a name that is not allowed")
        return value

    @model_validator(mode="after")
    def _rules(self, info: ValidationInfo) -> "AskReply":
        when_ok(self.when)
        known = _known(info)
        for item in list(self.bills_used) + list(self.rows_used):
            if item not in known:
                raise ValueError("cited id is not in the excerpts")
        return self


_KINDS = (
    "question", "contact", "stock", "add_event", "period_list", "refuse",
    "new_helper", "helper_task", "staff_meeting",
)
_WHAT = {
    "amount", "count", "list", "largest", "smallest", "first_due", "last_due", "yes_no",
}
_WHICH = {
    "open", "overdue", "open_not_overdue", "waiting_approval", "needs_review", "paid", "all",
}
_BILL_KEYS = {
    "what", "which", "of", "vendor", "omit", "category", "invoice",
    "unit", "count", "year", "month", "day",
    "from_day", "after_day", "until_day", "before_day",
}
_PERIOD_FORM_KEYS = {
    "unit", "year", "month", "day", "count",
    "from_day", "after_day", "until_day", "before_day",
    "sources", "when",
}
_SLOT_KEYS = {"year", "month", "day"}
_OF = {"", "bills", "vendors", "categories"}
# An amount line already states the count and, for a short list, each due date.
_AMOUNT_COVERS = {"amount", "count", "first_due", "last_due"}
_PERIOD_UNITS = {"day", "week", "month", "year"}
_QUESTION_KEYS = {
    "answer", "measure", "detail", "group_by", "pick", "vendor", "category",
    "status", "cmp", "cents", "dates", "rank", "when",
}
_SMALL_KEYS = {"measure", "pick", "group_by", "vendor", "status", "dates", "rank", "when"}


def _kept(value, keys: set[str]):
    """One object. Unknown keys are dropped before the strict check."""
    if not isinstance(value, dict):
        return value
    flat = {}
    nested = value.get("query")
    if isinstance(nested, dict):
        flat.update(nested)
    for key, item in value.items():
        if key != "query":
            flat[key] = item
    return {key: flat[key] for key in keys if key in flat}


def _as_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    return str(value or "").strip().casefold() in {"1", "true", "yes"}


def _clean_rank(value) -> str:
    text = str(value or "").strip()
    return text if text in {"", "amount", "due"} else ""


def _whole_number(value, key: str) -> int:
    if value in (None, "", 0, "0", False):
        return 0
    if isinstance(value, bool):
        raise ValueError(f"{key} is not a number")
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{key} is not a number") from exc


def _text_list(value, label: str) -> list[str] | None:
    """None when the value is not a list."""
    if not isinstance(value, list):
        return None
    texts = []
    for item in value:
        if isinstance(item, (list, dict)):
            raise ValueError(label + " must be one value")
        text = " ".join(str(item or "").split())
        if text and text not in texts:
            texts.append(text)
    return texts


def _one_what(value):
    """One measure. Amount already answers a count and a due date sent with it."""
    texts = _text_list(value, "what")
    if texts is None:
        return value
    if len(texts) <= 1:
        return texts[0] if texts else ""
    folded = {text.casefold() for text in texts}
    if "amount" in folded and folded <= _AMOUNT_COVERS:
        return "amount"
    raise ValueError("what must be one value")


def _one_field(value, label: str):
    texts = _text_list(value, label)
    if texts is None:
        return value
    if len(texts) > 1:
        raise ValueError(label + " must be one value")
    return texts[0] if texts else ""


def _copy_name(value: str, allowed, label: str) -> str:
    text = " ".join(str(value or "").split())
    if not text:
        return ""
    if not isinstance(allowed, (list, tuple)) or not allowed:
        return text
    for name in allowed:
        if text.casefold() == " ".join(str(name or "").split()).casefold():
            return " ".join(str(name).split())
    raise ValueError(f"{label} must be copied exactly or left empty")


def _invoice_key(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "", str(value or "")).upper()


def match_invoice(value: str, allowed) -> str:
    """The one catalog invoice this text names. Letters and digits, not a phrase list.

    A number with no digit is not an invoice. More than one match is none.
    """
    text = " ".join(str(value or "").split())
    if not text or not isinstance(allowed, (list, tuple)):
        return ""
    catalog = []
    seen = set()
    for name in allowed:
        shown = " ".join(str(name or "").split())
        key = _invoice_key(shown)
        if not shown or not key or not any(ch.isdigit() for ch in key) or key in seen:
            continue
        seen.add(key)
        catalog.append((shown, key))
    if not catalog:
        return ""
    whole = _invoice_key(text)
    whole_hits = [shown for shown, key in catalog if key == whole]
    if len(whole_hits) == 1:
        return whole_hits[0]
    if len(whole_hits) > 1:
        return ""
    tokens = re.findall(r"[A-Za-z0-9]+", text)
    found = []
    for start in range(len(tokens)):
        piece = ""
        for end in range(start, len(tokens)):
            piece += tokens[end]
            key = piece.upper()
            if not any(ch.isdigit() for ch in key):
                continue
            matches = [shown for shown, cat in catalog if cat == key]
            if len(matches) != 1:
                continue
            if matches[0] not in found:
                found.append(matches[0])
    if len(found) == 1:
        return found[0]
    return ""


def _copy_names(value, allowed, label: str):
    """One exact name, or a list of them. A string stays a string."""
    if isinstance(value, list):
        names = []
        seen = set()
        for item in value:
            if isinstance(item, (dict, list)):
                raise ValueError(f"{label} must be a name")
            copied = _copy_name(item, allowed, label)
            key = copied.casefold()
            if copied and key not in seen:
                seen.add(key)
                names.append(copied)
        return names
    if isinstance(value, dict):
        raise ValueError(f"{label} must be a name")
    return _copy_name(value, allowed, label)


def _take_period(value: dict) -> dict:
    """Unit, year, month, and day. 0 means that part was not said."""
    out = dict(value)
    raw_unit = out.get("unit", 0)
    if raw_unit in (0, "0", "", None, False):
        out["unit"] = 0
    else:
        token = str(raw_unit).strip().lower()
        if token not in _PERIOD_UNITS:
            raise ValueError("unit must be day, week, month, or year, or 0")
        out["unit"] = token
    for key in ("year", "month", "day", "count"):
        out[key] = _whole_number(out.get(key, 0), key)
    if out["count"] not in (-1, 0, 1):
        raise ValueError("count must be -1, 0, or 1")
    year, month, day = out["year"], out["month"], out["day"]
    if month and not 1 <= month <= 12:
        raise ValueError("month is not a month number")
    if day and not 1 <= day <= 31:
        raise ValueError("day is not a day number")
    if year and month and day:
        try:
            date(year, month, day)
        except ValueError as exc:
            raise ValueError("that is not a real day") from exc
    return out


def _take_slot(raw, key: str):
    """One named day, or None when the slot was left empty."""
    if raw in (None, "", 0, "0", False, {}):
        return None
    if not isinstance(raw, dict):
        raise ValueError(key + " is not a day")
    extra = set(raw) - _SLOT_KEYS
    if extra:
        raise ValueError("there is no field for " + ", ".join(sorted(extra)))
    year = _whole_number(raw.get("year", 0), key)
    month = _whole_number(raw.get("month", 0), key)
    day = _whole_number(raw.get("day", 0), key)
    if not year and not month and not day:
        return None
    if not month or not day:
        raise ValueError(key + " needs a month and a day")
    if not 1 <= month <= 12:
        raise ValueError(key + " is not a month number")
    if not 1 <= day <= 31:
        raise ValueError(key + " is not a day number")
    if year:
        try:
            date(year, month, day)
        except ValueError as exc:
            raise ValueError(key + " is not a real day") from exc
    return {"year": year, "month": month, "day": day}


def _take_slots(value: dict) -> dict:
    out = dict(value)
    for key in ("from_day", "after_day", "until_day", "before_day"):
        out[key] = _take_slot(value.get(key), key)
    return out


class AskKind(_Strict):
    """Which kind of reply. Every other field is ignored here."""

    kind: Literal[
        "question", "contact", "stock", "add_event", "period_list", "refuse",
        "new_helper", "helper_task", "staff_meeting",
    ] = "question"

    @model_validator(mode="before")
    @classmethod
    def _only_kind(cls, value):
        if not isinstance(value, dict):
            return value
        kind = value.get("kind", "question")
        return {"kind": kind if kind in _KINDS or kind is None else kind}


class AskQuestion(_Strict):
    """The question form. Each value has one field. Leave answer empty when measure is set."""

    answer: str = ""
    measure: str = ""
    detail: str = ""
    group_by: str = "none"
    pick: str = ""
    vendor: str = ""
    category: str = ""
    status: str = ""
    cmp: str = ""
    cents: int | None = None
    dates: bool = False
    rank: Literal["", "amount", "due"] = ""
    when: dict | None = None

    @model_validator(mode="before")
    @classmethod
    def _fields(cls, value):
        kept = _kept(value, _QUESTION_KEYS)
        if not isinstance(kept, dict):
            return kept
        if "dates" in kept:
            kept["dates"] = _as_bool(kept.get("dates"))
        if "rank" in kept:
            kept["rank"] = _clean_rank(kept.get("rank"))
        return kept

    @model_validator(mode="after")
    def _when(self) -> "AskQuestion":
        when_ok(self.when)
        return self


class AskQuestionSmall(_Strict):
    """The short question form used when the first form cannot be read."""

    measure: str = ""
    pick: str = ""
    group_by: str = "none"
    vendor: str = ""
    status: str = ""
    dates: bool = False
    rank: Literal["", "amount", "due"] = ""
    when: dict | None = None

    @model_validator(mode="before")
    @classmethod
    def _fields(cls, value):
        kept = _kept(value, _SMALL_KEYS)
        if not isinstance(kept, dict):
            return kept
        if "dates" in kept:
            kept["dates"] = _as_bool(kept.get("dates"))
        if "rank" in kept:
            kept["rank"] = _clean_rank(kept.get("rank"))
        return kept

    @model_validator(mode="after")
    def _when(self) -> "AskQuestionSmall":
        when_ok(self.when)
        return self


class AskRefuse(_Strict):
    action: Literal["", "pay", "approve", "send", "delete", "edit"] = ""
    record: str = ""

    @model_validator(mode="before")
    @classmethod
    def _fields(cls, value):
        kept = _kept(value, {"action", "record"})
        if isinstance(kept, dict) and "action" in kept:
            kept["action"] = str(kept.get("action") or "").strip().casefold()
        return kept


class AskBill(_Strict):
    """One bill question. what and which have no default. Extra keys are refused."""

    what: str
    which: str
    of: str = ""
    vendor: str | list[str] = ""
    omit: str | list[str] = ""
    category: str = ""
    invoice: str = ""
    unit: int | str = 0
    count: int = 0
    year: int = 0
    month: int = 0
    day: int = 0
    from_day: dict | None = None
    after_day: dict | None = None
    until_day: dict | None = None
    before_day: dict | None = None

    @model_validator(mode="before")
    @classmethod
    def _shape(cls, value):
        if not isinstance(value, dict):
            raise ValueError("the reply is not an object")
        extra = set(value) - _BILL_KEYS
        if extra:
            raise ValueError("there is no field for " + ", ".join(sorted(extra)))
        value = dict(value)
        if "what" in value:
            value["what"] = _one_what(value.get("what"))
        if "which" in value:
            value["which"] = _one_field(value.get("which"), "which")
        if "of" in value:
            value["of"] = _one_field(value.get("of"), "of")
        if "what" not in value or not str(value.get("what") or "").strip():
            raise ValueError(
                "what is missing. Use amount, count, list, largest, smallest, first_due, last_due, or yes_no"
            )
        if "which" not in value or not str(value.get("which") or "").strip():
            raise ValueError(
                "which is missing. Use open, overdue, open_not_overdue, waiting_approval, needs_review, paid, or all"
            )
        return _take_slots(_take_period(value))

    @model_validator(mode="after")
    def _words(self, info: ValidationInfo) -> "AskBill":
        self.what = str(self.what or "").strip().casefold()
        self.which = str(self.which or "").strip().casefold()
        if self.what not in _WHAT:
            raise ValueError(
                "what must be amount, count, list, largest, smallest, first_due, last_due, or yes_no"
            )
        if self.which not in _WHICH:
            raise ValueError(
                "which must be open, overdue, open_not_overdue, waiting_approval, needs_review, paid, or all"
            )
        self.of = str(self.of or "").strip().casefold()
        if self.of not in _OF:
            raise ValueError("of must be bills, vendors, or categories")
        ctx = info.context or {}
        invoices = ctx.get("invoices")
        moved = []

        def place(value, label):
            try:
                return _copy_names(value, ctx.get("vendors"), label)
            except ValueError:
                if isinstance(value, (list, dict)):
                    raise
                hit = match_invoice(value, invoices)
                if not hit:
                    raise
                moved.append(hit)
                return ""

        self.vendor = place(self.vendor, "vendor")
        self.omit = place(self.omit, "omit")
        self.category = _copy_name(self.category, ctx.get("categories"), "category")
        hit = match_invoice(self.invoice, invoices)
        if hit:
            moved.append(hit)
        picked = []
        for item in moved:
            if item not in picked:
                picked.append(item)
        if len(picked) > 1:
            raise ValueError("invoice must be one bill")
        if picked:
            self.invoice = picked[0]
        else:
            self.invoice = " ".join(str(self.invoice or "").split())
        return self


class AskContact(_Strict):
    """A phone or an email. It is not a money question."""

    vendor: str

    @model_validator(mode="before")
    @classmethod
    def _shape(cls, value):
        if not isinstance(value, dict):
            raise ValueError("the reply is not an object")
        extra = set(value) - {"vendor"}
        if extra:
            raise ValueError("there is no field for " + ", ".join(sorted(extra)))
        if "vendor" not in value:
            raise ValueError("vendor is missing")
        return value

    @model_validator(mode="after")
    def _name(self, info: ValidationInfo) -> "AskContact":
        self.vendor = _copy_name(self.vendor, (info.context or {}).get("vendors"), "vendor")
        if not self.vendor:
            raise ValueError("vendor is missing. Copy one vendor name exactly")
        return self


class AskStock(_Strict):
    """An on-hand count. It is not a money question."""

    item: str

    @model_validator(mode="before")
    @classmethod
    def _shape(cls, value):
        if not isinstance(value, dict):
            raise ValueError("the reply is not an object")
        extra = set(value) - {"item"}
        if extra:
            raise ValueError("there is no field for " + ", ".join(sorted(extra)))
        if "item" not in value:
            raise ValueError("item is missing")
        return value


class AskDraft(_Strict):
    unit: int | str = 0
    year: int = 0
    month: int = 0
    day: int = 0
    count: int = 0
    event: AskEvent | None = None

    @model_validator(mode="before")
    @classmethod
    def _fields(cls, value):
        if not isinstance(value, dict):
            return value
        extra = set(value) - {"unit", "year", "month", "day", "count", "event"}
        if extra:
            raise ValueError("there is no field for " + ", ".join(sorted(extra)))
        return _take_period(value)


class AskPeriod(_Strict):
    """The same day slots as a bill. The old when object still fits."""

    unit: int | str = 0
    year: int = 0
    month: int = 0
    day: int = 0
    count: int = 0
    from_day: dict | None = None
    after_day: dict | None = None
    until_day: dict | None = None
    before_day: dict | None = None
    sources: list[str] | None = None
    when: dict | None = None

    @model_validator(mode="before")
    @classmethod
    def _fields(cls, value):
        if not isinstance(value, dict):
            return value
        extra = set(value) - _PERIOD_FORM_KEYS
        if extra:
            raise ValueError("there is no field for " + ", ".join(sorted(extra)))
        return _take_slots(_take_period(value))

    @field_validator("sources")
    @classmethod
    def _sources(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        if any(item not in _SOURCES for item in value):
            raise ValueError("sources has a name that is not allowed")
        return value

    @model_validator(mode="after")
    def _when(self) -> "AskPeriod":
        when_ok(self.when)
        return self


class AskNewHelper(_Strict):
    helper: AskHelperDraft | None = None

    @model_validator(mode="before")
    @classmethod
    def _fields(cls, value):
        return _kept(value, {"helper"})


class AskHelperWork(_Strict):
    tasks: list[AskHelperTask] = Field(default_factory=list)
    helper: dict | None = None

    @model_validator(mode="before")
    @classmethod
    def _fields(cls, value):
        kept = _kept(value, {"tasks", "helper"})
        if isinstance(kept, dict) and kept.get("helper") is not None and not isinstance(kept.get("helper"), dict):
            kept = dict(kept)
            kept.pop("helper", None)
        return kept


class AskMeeting(_Strict):
    ready: bool = True

    @model_validator(mode="before")
    @classmethod
    def _fields(cls, value):
        if isinstance(value, dict):
            return {}
        return value


class AskProse(_Strict):
    answer: str = ""

    @model_validator(mode="before")
    @classmethod
    def _fields(cls, value):
        return _kept(value, {"answer"})


class InvoiceLine(_Strict):
    description: str = ""
    amount: str = ""


class InvoiceRead(_Strict):
    vendor: str = ""
    invoice_number: str = ""
    date: str = ""
    line_items: list[InvoiceLine] = Field(default_factory=list)
    subtotal: str = ""
    tax: str = ""
    shipping: str = ""
    discount: str = ""
    total: str = ""
    pay_to: str = ""
    account: str = ""
    usdot: str = ""
    skill: Literal["send-invoice", "check-paid", "what-owed", "paid-receipt"] = "send-invoice"


class FormField(_Strict):
    ref: str
    label: str = ""
    value: str = ""
    source: Literal["profile", "vendor", "you"]


class FormNeed(_Strict):
    ref: str = ""
    label: str = ""


class FormPlan(_Strict):
    action: Literal["fill", "stop"]
    fields: list[FormField] = Field(default_factory=list)
    needs: list[FormNeed] = Field(default_factory=list)
    why: str = ""

    @model_validator(mode="after")
    def _allowed(self, info: ValidationInfo) -> "FormPlan":
        context = info.context or {}
        refs = context.get("refs")
        allowed = context.get("allowed")
        if refs is None and allowed is None:
            return self
        known_refs = {str(item) for item in (refs or ())}
        known_values = {str(item) for item in (allowed or ())}
        for row in self.fields:
            if known_refs and row.ref not in known_refs:
                raise ValueError("form field is not on the page")
            if row.value and known_values and row.value not in known_values:
                raise ValueError("form value was not supplied")
        return self


class SecretText(_Strict):
    secret: Literal["username", "password", "code"]


class PageStep(_Strict):
    action: Literal["type", "click", "wait", "ask_user", "done", "fail"]
    ref: str = ""
    text: str | SecretText = ""
    why: str = ""

    @model_validator(mode="after")
    def _on_page(self, info: ValidationInfo) -> "PageStep":
        context = info.context or {}
        if context.get("refs") is None:
            return self
        known = {str(item) for item in (context.get("refs") or ())}
        ref = str(self.ref or "")
        if self.action in {"click", "type"} or ref:
            if ref not in known:
                raise ValueError("that ref is not on the page")
        return self
