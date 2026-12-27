"""One strict request model per JSON body and per query. Pydantic is already installed with FastAPI.

A field the server sets itself (rev, writer, promise, paid stamps, alert flags) is not a field here.
Sending it is a 422. base_rev is the version the edit was made from. The server checks it and
does not store it as the new version. The body-size gate in front of the app is unchanged.
"""

from __future__ import annotations

import inspect
import typing
from typing import Annotated, Literal

import readtask

from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, Field, field_validator

Money = Annotated[int, Field(ge=0, le=2**62)]
BaseRev = Annotated[int, Field(ge=1, le=2**62)]
SignedCents = Annotated[int, Field(ge=-1, le=10_000_000_000)]
WholeCap = Annotated[int, Field(ge=0, le=2**62)]
WalletAddress = Annotated[str, Field(pattern=r"^0x[a-fA-F0-9]{40}$", max_length=42)]
Host = Annotated[str, Field(pattern=r"^[A-Za-z0-9.-]{1,253}$", max_length=253)]
InvoiceKey = Annotated[str, Field(pattern=r"^[A-Za-z0-9._-]{0,80}$", max_length=80)]
InvoiceNumber = Annotated[str, Field(max_length=80)]
PinDigits = Annotated[str, Field(pattern=r"^$|^\d{4,12}$", max_length=12)]
IsoDate = Annotated[str, Field(pattern=r"^$|^\d{4}-\d{2}-\d{2}$", max_length=10)]
DueDay = Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2}$", max_length=10)]
Id = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{0,80}$", max_length=80)]
CalendarPick = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._@#-]{0,119}$", max_length=120)]
DeviceToken = Annotated[str, Field(pattern=r"^[A-Za-z0-9._:-]{0,80}$", max_length=80)]

KINDS = (
    "profile", "vendor", "bill", "login", "file", "receipt", "history", "alert",
    "customize", "note", "form", "report", "contact", "site", "policy", "reconcile",
    "event", "calendar_link", "office", "po_draft",
    "helper", "connection", "helper_job", "meeting",
)
RULE_NAMES = (
    "due_soon", "overdue", "duplicate", "amount_off", "new_vendor", "vendor_changed",
    "over_limit", "needs_review", "pin_fail", "new_device", "team_change",
    "autopay_missing", "paid_unconfirmed",
)
MENU_NAMES = ("sheet", "history", "logins", "log", "alerts", "briefing", "team", "reports")
REMIND_KINDS = ("bill", "event", "bill_payby", "bill_due", "bill_overdue", "paper")

_SKIP = {"body", "query", "path", "_checked"}


class APIModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


def field_name(exc) -> str:
    """The first field that failed. Never the submitted value."""
    for err in exc.errors():
        names = [str(part) for part in err.get("loc") or () if part not in _SKIP and not isinstance(part, int)]
        if names:
            return names[-1]
        return "body"
    return "body"


class BadField(Exception):
    """A request field the server will not accept. The page names it from the form."""

    def __init__(self, field: str):
        self.field = str(field or "body")


def invalid_body(name: str) -> dict:
    """The plain 422 sentence, plus the field name as its own value."""
    field = str(name or "body")
    return {"detail": f"That request was not valid: {field}", "field": field}


class SinceQuery(APIModel):
    since: str | None = Field(default=None, max_length=40)


class DevicePinQuery(APIModel):
    device_id: str = Field(default="", max_length=80)


class RecordListQuery(APIModel):
    kind: Literal[KINDS] | None = None
    since: str | None = Field(default=None, max_length=40)
    after_seq: int | None = Field(default=None, ge=0, le=2_000_000_000)
    id: str | None = Field(default=None, max_length=80)
    after: str | None = Field(default=None, max_length=80)
    limit: int | None = Field(default=None, ge=1, le=200)

    @field_validator("after_seq", mode="before")
    @classmethod
    def _whole_seq(cls, value):
        """Query strings arrive as text. Strict mode would refuse the number."""
        if value is None or value == "":
            return None
        if isinstance(value, bool) or isinstance(value, float):
            raise ValueError("after_seq")
        if isinstance(value, int):
            return value
        text = str(value).strip()
        if len(text) > 10 or not text.isdigit():
            raise ValueError("after_seq")
        return int(text)

    @field_validator("limit", mode="before")
    @classmethod
    def _whole_limit(cls, value):
        if value is None or value == "":
            return None
        if isinstance(value, bool) or isinstance(value, float):
            raise ValueError("limit")
        if isinstance(value, int):
            return value
        text = str(value).strip()
        if len(text) > 3 or not text.isdigit():
            raise ValueError("limit")
        return int(text)


class NonceBody(APIModel):
    wallet: WalletAddress | None = None


class VerifyBody(APIModel):
    wallet: WalletAddress | None = None
    pick: str = Field(default="", max_length=80)
    act: str = Field(default="", max_length=40)
    business_id: str = Field(default="", max_length=80)
    message: str = Field(default="", max_length=2000)
    signature: str = Field(default="", max_length=500)
    verb: str = Field(default="", max_length=40)
    member_id: str = Field(default="", max_length=80)
    stay: bool | None = None
    device_id: str = Field(default="", max_length=80)
    open_company: bool = False


class TermsBody(APIModel):
    version: str = Field(default="", max_length=40)
    accepted: list[bool] = Field(default_factory=list, max_length=20)


class SetupBody(APIModel):
    step: int | None = Field(default=None, ge=1, le=5)
    action: str = Field(default="", max_length=40)


class PinBody(APIModel):
    pin: PinDigits = ""
    current_pin: PinDigits = ""


class PinOnly(APIModel):
    payment_pin: PinDigits = ""


class KeysBody(APIModel):
    public_key: str = Field(default="", max_length=20000)
    wrapped_private: str = Field(default="", max_length=20000)
    wrapped_odk: str = Field(default="", max_length=20000)
    wrapped_bdk: str = Field(default="", max_length=20000)


class DevicePinBody(APIModel):
    device_id: DeviceToken = ""
    has_pin: bool | None = None


class DeviceRemoveBody(APIModel):
    device_id: DeviceToken = ""


class DeviceSecretBody(APIModel):
    device_id: DeviceToken = ""
    proof: str = Field(default="", max_length=200)
    verifier: str = Field(default="", max_length=200)
    reset: bool | None = None


class ActivityTip(APIModel):
    action: str = Field(default="", max_length=80)
    target: str = Field(default="", max_length=80)
    details_iv: str = Field(default="", max_length=80)
    details_ct: str = Field(default="", max_length=13_000_000)


class TermsBodyFields(APIModel):
    amount_cents: Money | None = None
    terms_digest: str = Field(default="", max_length=128)
    payee: str = Field(default="", max_length=120)
    invoice_number: InvoiceNumber = ""
    vendor_site: str = Field(default="", max_length=500)
    vendor_host: str = Field(default="", max_length=253)
    pay_site: str = Field(default="", max_length=500)
    account_number: str = Field(default="", max_length=80)
    vendor_id: str = Field(default="", max_length=80)
    due_date: IsoDate = ""


class RecordBody(APIModel):
    kind: Literal[KINDS] | None = None
    id: Id = ""
    payment_pin: PinDigits = ""
    audience: str = Field(default="", max_length=20)
    iv: str = Field(default="", max_length=80)
    ciphertext: str = Field(default="", max_length=13_000_000)
    secret_iv: str = Field(default="", max_length=80)
    secret_ciphertext: str = Field(default="", max_length=13_000_000)
    fields: list[Annotated[str, Field(max_length=40)]] = Field(default_factory=list, max_length=40)
    sections: list[Literal["categories", "fields", "template"]] = Field(default_factory=list, max_length=3)
    pay_site: str = Field(default="", max_length=500)
    payment_fingerprint: str = Field(default="", max_length=128)
    public_name: str = Field(default="", max_length=120)
    activity: ActivityTip | None = None
    terms: TermsBodyFields | None = None
    amount_cents: Money | None = None
    terms_digest: str = Field(default="", max_length=128)
    payee: str = Field(default="", max_length=120)
    invoice_number: InvoiceNumber = ""
    vendor_site: str = Field(default="", max_length=500)
    vendor_host: str = Field(default="", max_length=253)
    account_number: str = Field(default="", max_length=80)
    vendor_id: str = Field(default="", max_length=80)
    due_date: IsoDate = ""
    separate: bool | None = None
    name: str = Field(default="", max_length=200)
    skills: list[Annotated[str, Field(max_length=40)]] = Field(default_factory=list, max_length=8)
    phone: str = Field(default="", max_length=80)
    notes: str = Field(default="", max_length=2000)
    title: str = Field(default="", max_length=200)
    email: str = Field(default="", max_length=200)
    details: str = Field(default="", max_length=2000)
    draft: bool = False
    file_name: str = Field(default="", max_length=120)


class RecordUpdateBody(RecordBody):
    base_rev: BaseRev


class RestoreBody(APIModel):
    payment_pin: PinDigits = ""
    snapshot: int = Field(ge=1, le=2**62)
    base_rev: BaseRev


class MessageBody(APIModel):
    channel: str = Field(default="", max_length=20)
    recipient_id: str = Field(default="", max_length=80)
    iv: str = Field(default="", max_length=80)
    ciphertext: str = Field(default="", max_length=65_536)
    copy_iv: str = Field(default="", max_length=80)
    copy_cipher: str = Field(default="", max_length=65_536)


class MessageEditBody(MessageBody):
    base_rev: BaseRev


class MuteBody(APIModel):
    muted: list[str] = Field(default_factory=list, max_length=20)


class BillActBody(APIModel):
    action: str = Field(default="", max_length=40)
    payment_pin: PinDigits = ""
    iv: str = Field(default="", max_length=80)
    ciphertext: str = Field(default="", max_length=13_000_000)
    terms_digest: str = Field(default="", max_length=128)
    terms: TermsBodyFields | None = None
    amount_cents: Money | None = None
    payee: str = Field(default="", max_length=120)
    invoice_number: InvoiceNumber = ""
    vendor_site: str = Field(default="", max_length=500)
    vendor_host: str = Field(default="", max_length=253)
    pay_site: str = Field(default="", max_length=500)
    account_number: str = Field(default="", max_length=80)
    vendor_id: str = Field(default="", max_length=80)
    due_date: IsoDate = ""
    details_iv: str = Field(default="", max_length=80)
    details_ct: str = Field(default="", max_length=13_000_000)
    base_rev: BaseRev


class RekeyRecord(APIModel):
    id: Id = ""
    iv: str = Field(default="", max_length=80)
    ciphertext: str = Field(default="", max_length=13_000_000)
    secret_iv: str = Field(default="", max_length=80)
    secret_ciphertext: str = Field(default="", max_length=13_000_000)
    base_rev: BaseRev


class RekeyMessage(APIModel):
    id: Id = ""
    iv: str = Field(default="", max_length=80)
    ciphertext: str = Field(default="", max_length=65_536)
    copy_iv: str = Field(default="", max_length=80)
    copy_cipher: str = Field(default="", max_length=65_536)
    base_rev: BaseRev


class RekeyActivity(APIModel):
    id: int = Field(ge=0, le=2**62)
    details_iv: str = Field(default="", max_length=80)
    details_ct: str = Field(default="", max_length=13_000_000)


class WrapItem(APIModel):
    member_id: str = Field(default="", max_length=80)
    wrapped_bdk: str = Field(default="", max_length=20000)
    wrapped_odk: str = Field(default="", max_length=20000)
    bdk_sealer: str = Field(default="", max_length=4000)
    odk_sealer: str = Field(default="", max_length=4000)


class NextWrap(APIModel):
    next_id: str = Field(default="", max_length=80)
    wrapped_bdk: str = Field(default="", max_length=20000)
    wrapped_odk: str = Field(default="", max_length=20000)
    bdk_sealer: str = Field(default="", max_length=4000)
    odk_sealer: str = Field(default="", max_length=4000)


class PaperWrap(APIModel):
    holder: str = Field(default="", max_length=80, pattern=r"^[A-Za-z0-9_-]{0,80}$")
    iv: str = Field(default="", max_length=120)
    wrapped: str = Field(default="", max_length=20000)
    paper_id: str = Field(default="", max_length=80, pattern=r"^$|^[A-Za-z0-9_-]{8,80}$")


class PaperStart(APIModel):
    id: str = Field(min_length=8, max_length=80, pattern=r"^[A-Za-z0-9_-]{8,80}$")
    drawer_id: str = Field(default="", max_length=80, pattern=r"^[A-Za-z0-9_-]{0,80}$")
    size: int = Field(default=0, ge=0, le=25 * 1024 * 1024 + 8)
    kind: str = Field(default="", max_length=12, pattern=r"^[a-z0-9]{0,12}$")
    wraps: list[PaperWrap] = Field(default_factory=list, max_length=40)
    w9: bool = False
    vendor_id: str = Field(default="", max_length=80, pattern=r"^[A-Za-z0-9_-]{0,80}$")
    replaces: str = Field(default="", max_length=80, pattern=r"^$|^[A-Za-z0-9_-]{8,80}$")


class PaperPiece(APIModel):
    iv: str = Field(min_length=8, max_length=120)
    ciphertext: str = Field(min_length=4, max_length=48000)


class PaperText(APIModel):
    iv: str = Field(default="", max_length=120)
    ciphertext: str = Field(default="", max_length=48000)
    beside: bool = False
    pieces: list[PaperPiece] = Field(default_factory=list, max_length=80)


class PaperFinish(APIModel):
    adopt_id: str = Field(default="", max_length=80, pattern=r"^[A-Za-z0-9_-]{0,80}$")
    record_iv: str = Field(default="", max_length=80)
    record_cipher: str = Field(default="", max_length=4000)


class PaperDelete(APIModel):
    payment_pin: PinDigits = ""


class PaperMove(APIModel):
    drawer_id: str = Field(min_length=2, max_length=80, pattern=r"^[A-Za-z0-9_-]{2,80}$")
    wraps: list[PaperWrap] = Field(default_factory=list, max_length=40)


class PaperPutBack(APIModel):
    drawer_id: str = Field(default="", max_length=80, pattern=r"^$|^[A-Za-z0-9_-]{2,80}$")
    wraps: list[PaperWrap] = Field(default_factory=list, max_length=40)


class PaperCurrent(APIModel):
    wraps: list[PaperWrap] = Field(default_factory=list, max_length=40)


class DrawerWrap(APIModel):
    holder: str = Field(default="", max_length=80, pattern=r"^[A-Za-z0-9_-]{0,80}$")
    iv: str = Field(default="", max_length=120)
    wrapped: str = Field(default="", max_length=20000)
    drawer_id: str = Field(default="", max_length=80, pattern=r"^$|^[A-Za-z0-9_-]{2,80}$")


class DrawerSave(APIModel):
    id: str = Field(min_length=2, max_length=80, pattern=r"^[A-Za-z0-9_-]{2,80}$")
    name_iv: str = Field(min_length=8, max_length=120)
    name_ct: str = Field(min_length=4, max_length=8000)
    wraps: list[DrawerWrap] = Field(default_factory=list, max_length=40)


class DrawerName(APIModel):
    name_iv: str = Field(min_length=8, max_length=120)
    name_ct: str = Field(min_length=4, max_length=8000)


class DrawerOrder(APIModel):
    ids: list[str] = Field(min_length=1, max_length=80)


class DrawerAsk(APIModel):
    payment_pin: PinDigits = ""
    on: bool = False


class DrawerAccess(APIModel):
    payment_pin: PinDigits = ""
    mode: str = Field(default="look", pattern=r"^(look|add)$")
    everyone: bool = False
    people: list[str] = Field(default_factory=list, max_length=40)
    wraps: list[DrawerWrap] = Field(default_factory=list, max_length=80)
    paper_wraps: list[PaperWrap] = Field(default_factory=list, max_length=2000)


class HurryWrap(APIModel):
    holder: str = Field(default="", max_length=80, pattern=r"^[A-Za-z0-9_-]{0,80}$")
    iv: str = Field(default="", max_length=120)
    wrapped: str = Field(default="", max_length=20000)


class HurryGroup(APIModel):
    id: str = Field(min_length=2, max_length=80, pattern=r"^[A-Za-z0-9_-]{2,80}$")
    name_iv: str = Field(min_length=8, max_length=120)
    name_ct: str = Field(min_length=4, max_length=8000)


class HurryName(APIModel):
    name_iv: str = Field(min_length=8, max_length=120)
    name_ct: str = Field(min_length=4, max_length=8000)


class HurryOrder(APIModel):
    ids: list[str] = Field(min_length=1, max_length=40)


class HurryCard(APIModel):
    id: str = Field(min_length=8, max_length=80, pattern=r"^[A-Za-z0-9_-]{8,80}$")
    group_id: str = Field(min_length=2, max_length=80, pattern=r"^[A-Za-z0-9_-]{2,80}$")
    target_kind: str = Field(pattern=r"^(contact|vendor|paper)$")
    target_id: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9_-]{1,80}$")
    everyone: bool = False
    people: list[str] = Field(default_factory=list, max_length=40)


class HurryPin(APIModel):
    wraps: list[HurryWrap] = Field(default_factory=list, max_length=40)
    unpin: bool = False


class CodeSave(APIModel):
    id: str = Field(min_length=8, max_length=80, pattern=r"^[A-Za-z0-9_-]{8,80}$")
    group_id: str = Field(min_length=2, max_length=80, pattern=r"^[A-Za-z0-9_-]{2,80}$")
    label_iv: str = Field(min_length=8, max_length=120)
    label_ct: str = Field(min_length=4, max_length=8000)
    phone_iv: str = Field(min_length=8, max_length=120)
    phone_ct: str = Field(min_length=4, max_length=8000)
    lock_iv: str = Field(min_length=8, max_length=120)
    lock_ct: str = Field(min_length=4, max_length=8000)
    everyone: bool = False
    people: list[str] = Field(default_factory=list, max_length=40)
    wraps: list[HurryWrap] = Field(default_factory=list, max_length=40)


class RekeyBody(APIModel):
    payment_pin: PinDigits = ""
    records: list[RekeyRecord] = Field(default_factory=list, max_length=2000)
    messages: list[RekeyMessage] = Field(default_factory=list, max_length=2000)
    activity: list[RekeyActivity] = Field(default_factory=list, max_length=5000)
    remove_member_id: str = Field(default="", max_length=80)
    demote_member_id: str = Field(default="", max_length=80)
    wraps: list[WrapItem | int] = Field(default_factory=list, max_length=50)
    next_wraps: list[NextWrap] = Field(default_factory=list, max_length=3)
    paper_wraps: list[PaperWrap] = Field(default_factory=list, max_length=2000)
    drawer_wraps: list[DrawerWrap] = Field(default_factory=list, max_length=2000)


class NextAddBody(APIModel):
    payment_pin: PinDigits = ""
    wallet: WalletAddress | None = None
    label: str = Field(default="", max_length=40)


class NextOrderBody(APIModel):
    payment_pin: PinDigits = ""
    ids: list[str] = Field(default_factory=list, max_length=3)


class NextCopy(APIModel):
    id: str = Field(default="", max_length=80)
    wrapped_bdk: str = Field(default="", max_length=20000)
    wrapped_odk: str = Field(default="", max_length=20000)
    bdk_sealer: str = Field(default="", max_length=4000)
    odk_sealer: str = Field(default="", max_length=4000)


class NextCopiesBody(APIModel):
    payment_pin: PinDigits = ""
    copies: list[NextCopy] = Field(default_factory=list, max_length=3)


class NextNonceBody(APIModel):
    wallet: WalletAddress | None = None
    purpose: Literal["next-see", "next-accept", "next-decline", "next-down", "next-take"] | None = None
    business_id: str = Field(default="", max_length=80)
    next_id: str = Field(default="", max_length=80)


class NextTakeBody(APIModel):
    wallet: WalletAddress | None = None
    message: str = Field(default="", max_length=4000)
    signature: str = Field(default="", max_length=500)
    allowed: bool = False
    payment_pin: str = Field(default="", max_length=12)


class PretendBody(APIModel):
    pass


class HandoverStartBody(APIModel):
    payment_pin: PinDigits = ""
    wallet: WalletAddress | None = None


class HandoverTickBody(APIModel):
    item: str = Field(default="", max_length=80)


class HandoverProofBody(APIModel):
    record_id: str = Field(default="", max_length=80)
    login_id: str = Field(default="", max_length=80)
    note_id: str = Field(default="", max_length=80)
    sealer: str = Field(default="", max_length=4000)


class NextSignedBody(APIModel):
    wallet: WalletAddress | None = None
    message: str = Field(default="", max_length=4000)
    signature: str = Field(default="", max_length=500)
    public_key: str = Field(default="", max_length=4000)
    wrapped_private: str = Field(default="", max_length=20000)


class InviteBody(APIModel):
    payment_pin: PinDigits = ""
    wallet: WalletAddress | None = None
    role: Literal["owner", "approver"] | None = None
    fresh: bool = False


class InviteNonceBody(APIModel):
    wallet: WalletAddress | None = None
    verb: str = Field(default="", max_length=40)
    business_id: str = Field(default="", max_length=80)


class InviteReplyBody(APIModel):
    wallet: WalletAddress | None = None
    message: str = Field(default="", max_length=2000)
    signature: str = Field(default="", max_length=500)


class RoleBody(APIModel):
    payment_pin: PinDigits = ""
    role: Literal["owner", "approver"] | None = None


class SwitchSaveBody(APIModel):
    payment_pin: PinDigits = ""
    switches: dict[str, int] = Field(default_factory=dict)
    limit_cents: int | None = None
    starting: str = Field(default="", max_length=40)
    hr_may: list[Annotated[str, Field(max_length=40)]] | None = None


class SeeBody(APIModel):
    member_id: str = Field(default="", max_length=80)


class ConfirmBillBody(APIModel):
    payment_pin: PinDigits = ""
    amount_cents: Money | None = None
    terms_digest: str = Field(default="", max_length=128)
    vendor_id: str = Field(default="", max_length=80)
    due_date: IsoDate = ""
    invoice_number: InvoiceNumber = ""
    payee: str = Field(default="", max_length=120)
    vendor_site: str = Field(default="", max_length=500)


class ThrowBody(APIModel):
    payment_pin: PinDigits = ""


class SeenBody(APIModel):
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    bill_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,80}$", max_length=80)
    release: bool = False


class WrapBody(APIModel):
    payment_pin: PinDigits = ""
    wraps: list[WrapItem] = Field(default_factory=list, max_length=50)


class ActivityBody(APIModel):
    action: str = Field(default="", max_length=80)
    target: str = Field(default="", max_length=80)
    details_iv: str = Field(default="", max_length=80)
    details_ct: str = Field(default="", max_length=65_536)


class SecurityAlertBody(APIModel):
    model_config = ConfigDict(extra="forbid", strict=True, populate_by_name=True)
    action: str = Field(default="", max_length=40)
    payment_pin: PinDigits = ""
    for_: str = Field(default="", alias="for", max_length=80)


class BillAlertBody(APIModel):
    action: str = Field(default="", max_length=40)
    payment_pin: PinDigits = ""


class LimitBody(APIModel):
    payment_pin: PinDigits = ""
    cents: Money | None = None


class SignHostBody(APIModel):
    address: str = Field(default="", max_length=253)


class FlagBody(APIModel):
    payment_pin: PinDigits = ""
    on: bool | None = None


class MenuBody(APIModel):
    sheet: bool | None = None
    history: bool | None = None
    logins: bool | None = None
    log: bool | None = None
    alerts: bool | None = None
    briefing: bool | None = None
    team: bool | None = None
    reports: bool | None = None


class CustomizeBody(APIModel):
    payment_pin: PinDigits = ""
    approver_limit_cents: SignedCents | Literal[""] | None = None
    two_approval_cents: SignedCents | Literal[""] | None = None
    menu: MenuBody | None = None


class BriefingBody(APIModel):
    payment_pin: PinDigits = ""
    on: bool | None = None
    summary: bool | None = None
    days: str = Field(default="", max_length=20)
    time: str = Field(default="", max_length=8)
    tz: str = Field(default="", max_length=64)


class MuteFlag(APIModel):
    mute: bool | None = None


class TakeBody(APIModel):
    payment_pin: PinDigits = ""
    take: bool | None = None


class RolesBody(APIModel):
    payment_pin: PinDigits = ""
    roles: list[Literal["owner", "approver"]] = Field(default_factory=list, max_length=4)


class ReportIdBody(APIModel):
    id: Id = ""


class ReportCents(APIModel):
    spend_cents: int | None = Field(default=None, ge=0, le=10_000_000_000)
    open_cents: int | None = Field(default=None, ge=0, le=10_000_000_000)


class ReportRow(APIModel):
    id: str = Field(default="", max_length=40)
    name: str = Field(default="", max_length=120)
    cents: int | None = Field(default=None, ge=0, le=10_000_000_000)


class LockedNote(APIModel):
    iv: str = Field(default="", max_length=64)
    ciphertext: str = Field(default="", max_length=8000)


class SavedJobBody(APIModel):
    pass


class ReportTakeBody(APIModel):
    totals: ReportCents | None = None
    categories: list[ReportRow] = Field(default_factory=list, max_length=40)
    vendors: list[ReportRow] = Field(default_factory=list, max_length=40)
    note: LockedNote | None = None


class ScheduleBody(APIModel):
    id: Id = ""
    kind: Literal["off", "daily", "weekly", "monthly"] | None = None
    time: str = Field(default="", max_length=8)
    tz: str = Field(default="", max_length=64)
    weekday: int | None = Field(default=None, ge=0, le=6)
    day: int | None = Field(default=None, ge=1, le=31)


class AskBody(APIModel):
    mode: Literal["data", "help"] | None = None
    question: str = Field(default="", max_length=500)
    excerpts: str = Field(default="", max_length=12000)
    ledger: str = Field(default="", max_length=1_500_000)
    bill_count: int = Field(default=0, ge=0, le=20000)
    tz: str = Field(default="", max_length=64)
    today: str = Field(default="", max_length=40)
    period_too_big: bool = False
    note: LockedNote | None = None


class ReadBody(APIModel):
    """A reading task. The page sends the task name and the data, never an instruction."""

    task: Literal["bill", "bank"]
    data: str = Field(min_length=1, max_length=readtask.DATA_MAX)
    note: LockedNote | None = None


class OfficeBody(APIModel):
    file: str = Field(default="", max_length=200)
    sheet: str = Field(default="", max_length=80)
    grid: list[Annotated[list[str | int | float | None], Field(max_length=80)]] = Field(default_factory=list, max_length=400)
    note: LockedNote | None = None


class SiteCheckBody(APIModel):
    url: str = Field(min_length=1, max_length=300)
    confirm_words: bool = False
    facts: str = Field(default="", max_length=4000)
    profile: str = Field(default="", max_length=400)
    today: str = Field(default="", max_length=40)
    note: LockedNote | None = None


class SiteWordsStop(APIModel):
    job: str = Field(min_length=19, max_length=19, pattern=r"aj-[a-f0-9]{16}")


class SiteEditBody(APIModel):
    action: Literal["list", "draft", "publish", "undo", "refuse", "check", "write"]
    path: str = Field(default="", max_length=80)
    op: Literal["", "replace", "add_after", "post"] = ""
    old: str = Field(default="", max_length=2000)
    new: str = Field(default="", max_length=2000)
    title: str = Field(default="", max_length=120)
    change: str = Field(default="", max_length=2000)
    facts: str = Field(default="", max_length=4000)
    name: str = Field(default="", max_length=120)
    today: str = Field(default="", max_length=40)
    rev: int = Field(default=0, ge=0, le=1_000_000)
    mark: str = Field(default="", max_length=64)
    note: LockedNote | None = None


class SiteLiveBody(APIModel):
    action: Literal["read", "draft", "publish", "undo", "write"]
    change: str = Field(default="", max_length=2000)
    facts: str = Field(default="", max_length=4000)
    name: str = Field(default="", max_length=120)
    today: str = Field(default="", max_length=40)
    site: str = Field(default="", max_length=300)
    user: str = Field(default="", max_length=60)
    secret: str = Field(default="", max_length=255)
    page_id: int = Field(default=0, ge=0, le=2_000_000_000)
    kind: Literal["page", "post"] = "page"
    op: Literal["", "replace", "add_after", "post"] = ""
    old: str = Field(default="", max_length=2000)
    new: str = Field(default="", max_length=2000)
    title: str = Field(default="", max_length=120)
    also_op: Literal["", "replace", "add_after"] = ""
    also_old: str = Field(default="", max_length=2000)
    also_new: str = Field(default="", max_length=2000)
    mark: str = Field(default="", max_length=64)
    base: str = Field(default="", max_length=64)
    prior: str = Field(default="", max_length=20000)
    note: LockedNote | None = None


class PostLiveBody(APIModel):
    action: Literal["info", "authorize", "connect", "refresh", "publish", "disconnect"]
    client_id: str = Field(default="", max_length=200)
    client_secret: str = Field(default="", max_length=200)
    redirect_uri: str = Field(default="", max_length=300)
    state: str = Field(default="", max_length=128)
    expect: str = Field(default="", max_length=128)
    code: str = Field(default="", max_length=512)
    verifier: str = Field(default="", max_length=128)
    code_challenge: str = Field(default="", max_length=128)
    access_token: str = Field(default="", max_length=2000)
    refresh_token: str = Field(default="", max_length=2000)
    text: str = Field(default="", max_length=2000)
    key: str = Field(default="", max_length=64)
    account: str = Field(default="", max_length=15)
    picture: str = Field(default="", max_length=40000)
    expires_at: int = Field(default=0, ge=0, le=9_000_000_000_000)


class PostDraftBody(APIModel):
    action: Literal["draft", "publish", "posted", "refuse", "feed", "write"]
    place: Literal["", "x", "facebook", "instagram"] = ""
    text: str = Field(default="", max_length=2000)
    request: str = Field(default="", max_length=2000)
    facts: str = Field(default="", max_length=4000)
    name: str = Field(default="", max_length=120)
    extra: str = Field(default="", max_length=4000)
    key: str = Field(default="", max_length=64)
    note: LockedNote | None = None


class PracticeStockBody(APIModel):
    action: Literal["read"]


class MeetingPerson(APIModel):
    id: str = Field(default="", max_length=80)
    name: str = Field(default="", max_length=24)
    skills: list[str] = Field(default_factory=list, max_length=8)
    paused: bool = False
    seat: int = Field(default=0, ge=0, le=5)


class MeetingRecord(APIModel):
    kind: str = Field(default="", max_length=40)
    id: str = Field(default="", max_length=80)
    helper_id: str = Field(default="", max_length=80)
    text: str = Field(default="", max_length=400)
    state: str = Field(default="", max_length=20)
    audience: str = Field(default="", max_length=20)
    at: str = Field(default="", max_length=40)
    request: str = Field(default="", max_length=400)
    fact_ids: list[str] = Field(default_factory=list, max_length=12)


class MeetingBody(APIModel):
    action: Literal["plan", "start", "save"]
    since: str = Field(default="", max_length=40)
    key: str = Field(default="", max_length=64)
    people: list[MeetingPerson] = Field(default_factory=list, max_length=12)
    records: list[MeetingRecord] = Field(default_factory=list, max_length=80)
    held: list[MeetingRecord] = Field(default_factory=list, max_length=40)


class SummaryItem(APIModel):
    vendor: str = Field(default="", max_length=120)
    amount: str = Field(default="", max_length=40)
    due: str = Field(default="", max_length=40)
    title: str = Field(default="", max_length=120)


class SummaryBody(APIModel):
    items: list[SummaryItem] = Field(default_factory=list, max_length=40)
    note: LockedNote | None = None


class AnchorBody(APIModel):
    bill_id: Id = ""
    tx_hash: str = Field(default="", max_length=80)
    practice: bool | None = None
    anchor_proof: str = Field(default="", max_length=200)
    receipt_hash: str = Field(default="", max_length=80)
    payment_pin: PinDigits = ""


class RuleToggle(APIModel):
    on: bool | None = None
    threshold: int | None = Field(default=None, ge=-1_000_000, le=1_000_000)


class RulesMap(APIModel):
    due_soon: RuleToggle | None = None
    overdue: RuleToggle | None = None
    duplicate: RuleToggle | None = None
    amount_off: RuleToggle | None = None
    new_vendor: RuleToggle | None = None
    vendor_changed: RuleToggle | None = None
    over_limit: RuleToggle | None = None
    needs_review: RuleToggle | None = None
    pin_fail: RuleToggle | None = None
    new_device: RuleToggle | None = None
    team_change: RuleToggle | None = None
    autopay_missing: RuleToggle | None = None
    paid_unconfirmed: RuleToggle | None = None


class RulesBody(APIModel):
    rules: RulesMap | None = None
    idle_minutes: int | None = Field(default=None, ge=0, le=10_000)
    details_iv: str = Field(default="", max_length=80)
    details_ct: str = Field(default="", max_length=65_536)
    payment_pin: PinDigits = ""


class CalendarFetchBody(APIModel):
    url: str = Field(default="", max_length=500)
    zone: str = Field(default="", max_length=64)


class CalendarReadBody(APIModel):
    """A calendar file. The shared link uses the same reader."""
    text: str = Field(default="", max_length=5_242_880)
    zone: str = Field(default="", max_length=64)


class CalendarIcsEvent(BaseModel):
    """Fields the file writer reads. Other event fields are ignored."""
    model_config = ConfigDict(extra="ignore", strict=True)
    id: str = Field(default="", max_length=80)
    title: str = Field(default="", max_length=80)
    date: str = Field(default="", max_length=10)
    start: str = Field(default="", max_length=8)
    end: str = Field(default="", max_length=8)
    where: str = Field(default="", max_length=120)
    notes: str = Field(default="", max_length=400)
    all_day: bool = False
    repeat: str = Field(default="", max_length=16)
    repeat_interval: int = Field(default=1, ge=0, le=99)
    repeat_byday: list[str] = Field(default_factory=list, max_length=14)
    repeat_until: str = Field(default="", max_length=16)
    exdates: list[str] = Field(default_factory=list, max_length=40)


class CalendarIcsBody(APIModel):
    events: list[CalendarIcsEvent] = Field(default_factory=list, max_length=2000)
    zone: str = Field(default="", max_length=64)


class WhenReadBody(APIModel):
    """A typed phrase for a reminder or an appointment. Not a pay date."""
    phrase: str = Field(default="", max_length=80)
    zone: str = Field(default="", max_length=64)


class CalendarSettingsBody(APIModel):
    pay_lead_days: int | None = Field(default=None, ge=0, le=30)
    payby: bool | None = None
    due: bool | None = None
    overdue: bool | None = None
    event: bool | None = None
    outlook: bool | None = None
    google: bool | None = None
    picked_outlook: list[CalendarPick] = Field(default_factory=list, max_length=20)
    picked_google: list[CalendarPick] = Field(default_factory=list, max_length=20)
    revoke: str = Field(default="", max_length=16)


class SyncEvent(BaseModel):
    """Fields the sync merge reads. Other event fields are ignored."""
    model_config = ConfigDict(extra="ignore", strict=True)
    id: str = Field(default="", max_length=80)
    remote_id: str = Field(default="", max_length=120)
    calendar_id: str = Field(default="", max_length=120)
    title: str = Field(default="", max_length=80)
    date: str = Field(default="", max_length=10)
    start: str = Field(default="", max_length=8)
    updated: int = Field(default=0, ge=0, le=4_102_444_800)
    made_by: str = Field(default="", max_length=16)
    marked: bool = False
    sync_note: str = Field(default="", max_length=120)


class CalendarSyncBody(APIModel):
    provider: str = Field(default="", max_length=16)
    events: list[SyncEvent] = Field(default_factory=list, max_length=400)


class CalendarConnectBody(APIModel):
    provider: str = Field(default="", max_length=16)
    code: str = Field(default="", max_length=200)


class CalendarListBody(APIModel):
    provider: str = Field(default="", max_length=16)


class LockBody(APIModel):
    idle_max: int | None = Field(default=None, ge=0, le=10_000)
    idle_minutes: int | None = Field(default=None, ge=0, le=10_000)
    stay: bool | None = None
    payment_pin: PinDigits = ""


class AwakeBody(APIModel):
    mode: Literal["off", "hours", "always"] | None = None
    days: list[int] = Field(default_factory=list, max_length=7)
    start: str = Field(default="", max_length=8)
    end: str = Field(default="", max_length=8)
    tz: str = Field(default="", max_length=64)


class OnBody(APIModel):
    on: bool | None = None


class LoginSecret(APIModel):
    username: str = Field(default="", max_length=200)
    password: str = Field(default="", max_length=200)


class ContactBody(APIModel):
    name: str = Field(default="", max_length=200)
    phone: str = Field(default="", max_length=200)
    email: str = Field(default="", max_length=200)
    site: str = Field(default="", max_length=200)
    notes: str = Field(default="", max_length=2000)
    password: str = Field(default="", max_length=200)
    ssn: str = Field(default="", max_length=40)


class AutoItem(APIModel):
    id: Id = ""
    invoice_number: InvoiceNumber = ""
    amount_cents: Money | None = None
    due_date: IsoDate = ""
    payee: str = Field(default="", max_length=120)
    vendor_id: str = Field(default="", max_length=80)
    amount_off: bool | None = None
    max_cents: SignedCents | None = None
    today: IsoDate = ""
    seed_day: IsoDate = ""


class AutoapproveBody(APIModel):
    payment_pin: PinDigits = ""
    vendor_id: str = Field(default="", max_length=80)
    on: bool | None = None
    max_cents: SignedCents | None = None
    lead_days: int | None = Field(default=None, ge=0, le=5)
    payment_fingerprint: str = Field(default="", max_length=128)
    pay_site: str = Field(default="", max_length=500)
    account_number: str = Field(default="", max_length=80)
    payee: str = Field(default="", max_length=120)


class AutopayBody(APIModel):
    payment_pin: PinDigits = ""
    on: bool | None = None
    browser_mode: str = Field(default="", max_length=20)
    vendor_site: str = Field(default="", max_length=500)
    sign_in_hosts: list[Host] = Field(default_factory=list, max_length=8)
    login: LoginSecret | None = None
    login_id: Id = ""
    bills: list[AutoItem] = Field(default_factory=list, max_length=40)
    max_cents: SignedCents | None = None
    today: IsoDate = ""
    seed_day: IsoDate = ""
    vendor_id: str = Field(default="", max_length=80)
    device_id: str = Field(default="", max_length=80)


class RemindVendorBody(APIModel):
    vendor_id: str = Field(default="", max_length=80)
    dues: list[DueDay] = Field(default_factory=list, max_length=40)


class ModelChoice(APIModel):
    pay: str = Field(default="", max_length=80)
    read: str = Field(default="", max_length=80)
    review: str = Field(default="", max_length=80)
    chat: str = Field(default="", max_length=80)


class ModelsBody(APIModel):
    payment_pin: PinDigits = ""
    models: ModelChoice | None = None


class DemoResetBody(APIModel):
    payment_pin: PinDigits = ""
    message: str = Field(default="", max_length=2000)
    signature: str = Field(default="", max_length=500)


class DemoCapsBody(APIModel):
    payment_pin: PinDigits = ""
    public_job_cap: WholeCap | None = None
    public_ask_cap: WholeCap | None = None
    public_lcai_cap: WholeCap | None = None
    tester_job_cap: WholeCap | None = None
    tester_lcai_cap: WholeCap | None = None
    add_tester: WalletAddress | None = None
    remove_tester: WalletAddress | None = None


class PreviewBody(APIModel):
    role: str = Field(default="", max_length=40)


class ModelCheckBody(APIModel):
    model: str = Field(default="", max_length=80)
    note: LockedNote | None = None


class BudgetBody(APIModel):
    payment_pin: PinDigits = ""
    budget: str | None = Field(default=None, max_length=9, pattern=r"^$|^\d{1,5}(\.\d{1,3})?$")


class PushKeys(APIModel):
    p256dh: str = Field(default="", max_length=200)
    auth: str = Field(default="", max_length=80)


class PushBody(APIModel):
    endpoint: str = Field(default="", max_length=500)
    keys: PushKeys | None = None


class ReminderItem(APIModel):
    """Forbidden plaintext keys stay here so the handler can drop that row. extra=ignore would save it."""
    epoch: int | float
    kind: Literal[REMIND_KINDS] = "bill"
    title: str = Field(default="", max_length=200)
    vendor: str = Field(default="", max_length=200)
    vendor_name: str = Field(default="", max_length=200)
    amount: int | float | str | None = None
    amount_cents: int | float | str | None = None
    name: str = Field(default="", max_length=200)
    notes: str = Field(default="", max_length=2000)
    where: str = Field(default="", max_length=200)
    record_id: str = Field(default="", max_length=80)
    id: str = Field(default="", max_length=80)
    invoice: str = Field(default="", max_length=80)
    invoice_number: InvoiceNumber = ""


class RemindersBody(APIModel):
    items: list[ReminderItem | int | float] | None = Field(default=None, max_length=500)
    epochs: list[int | float] | None = Field(default=None, max_length=500)


class FormProfile(APIModel):
    name: str = Field(default="", max_length=200)
    address: str = Field(default="", max_length=300)
    phone: str = Field(default="", max_length=40)
    email: str = Field(default="", max_length=200)
    w9: str = Field(default="", max_length=40)
    tax_last4: str = Field(default="", max_length=4)


class FormVendor(APIModel):
    name: str = Field(default="", max_length=200)
    w9: str = Field(default="", max_length=40)


class FormStartBody(APIModel):
    url: str = Field(default="", max_length=500)
    purpose: str = Field(default="", max_length=200)
    profile: FormProfile | None = None
    vendor: FormVendor | None = None
    login: LoginSecret | None = None
    login_id: Id = ""
    vendor_id: Id = ""
    sign_in_hosts: list[Host] = Field(default_factory=list, max_length=8)


class FormValue(APIModel):
    ref: str = Field(default="", max_length=80)
    value: str = Field(default="", max_length=500)
    label: str = Field(default="", max_length=200)
    source: str = Field(default="", max_length=40)


class FormAnswersBody(APIModel):
    values: list[FormValue] = Field(default_factory=list, max_length=80)


class FormSubmitBody(APIModel):
    payment_pin: PinDigits = ""
    fields: list[FormValue] = Field(default_factory=list, max_length=80)


class LoginPolicyBody(APIModel):
    kind: str = Field(default="", max_length=40)
    host: str = Field(default="", max_length=253)
    url: str = Field(default="", max_length=500)
    payment_pin: PinDigits = ""
    vendor_id: Id = ""
    sign_in_host: str = Field(default="", max_length=253)
    remove_host: str = Field(default="", max_length=253)


class RunBody(APIModel):
    bill_id: Id = ""
    browser_mode: str = Field(default="", max_length=20)
    device_id: str = Field(default="", max_length=80)
    vendor_site: str = Field(default="", max_length=500)
    vendor_id: str = Field(default="", max_length=80)
    payment_fingerprint: str = Field(default="", max_length=128)
    invoice_number: InvoiceNumber = ""
    amount_cents: Money | None = None
    payee: str = Field(default="", max_length=120)
    terms_digest: str = Field(default="", max_length=128)
    payment_method: str = Field(default="", max_length=120)
    status: str = Field(default="", max_length=80)
    confirm_paid: str = Field(default="", max_length=80)
    payment_pin: PinDigits = ""
    today: IsoDate = ""
    seed_day: IsoDate = ""
    sign_in_hosts: list[Host] = Field(default_factory=list, max_length=8)
    login: LoginSecret | None = None
    login_id: Id = ""
    contact: ContactBody | None = None
    policy: str = Field(default="", max_length=1500)


class ResolveBody(APIModel):
    payment_pin: PinDigits = ""
    status: Literal["paid_by_hand", "not_paid"] | None = None


class CodeBody(APIModel):
    code: str = Field(default="", max_length=40)


class ReasonBody(APIModel):
    reason: str = Field(default="", max_length=200)


class StopRunBody(APIModel):
    reason: str = Field(default="", max_length=200)
    run_id: str = Field(default="", max_length=80)


class PairBody(APIModel):
    pin: PinDigits = ""


class RevokeBrowserBody(APIModel):
    pin: PinDigits = ""
    device_id: DeviceToken = ""


class OutlineHeading(APIModel):
    ref: str = Field(default="", max_length=80)
    text: str = Field(default="", max_length=500)


class OutlineField(APIModel):
    ref: str = Field(default="", max_length=80)
    type: str = Field(default="", max_length=40)
    name: str = Field(default="", max_length=80)
    label: str = Field(default="", max_length=200)
    autocomplete: str = Field(default="", max_length=80)
    inputmode: str = Field(default="", max_length=40)
    value: str = Field(default="", max_length=500)
    checked: bool | None = None
    form: str = Field(default="", max_length=80)
    region: str = Field(default="", max_length=80)


class OutlineButton(APIModel):
    ref: str = Field(default="", max_length=80)
    text: str = Field(default="", max_length=200)
    type: str = Field(default="", max_length=40)
    aria: str = Field(default="", max_length=80)
    value: str = Field(default="", max_length=200)
    role: str = Field(default="", max_length=40)
    aria_pressed: str = Field(default="", max_length=20)
    aria_checked: str = Field(default="", max_length=20)
    form: str = Field(default="", max_length=80)
    region: str = Field(default="", max_length=80)
    describedby: str = Field(default="", max_length=80)
    labelledby: str = Field(default="", max_length=80)


class OutlineLine(APIModel):
    text: str = Field(default="", max_length=500)
    form: str = Field(default="", max_length=80)
    region: str = Field(default="", max_length=80)
    in_table: bool | None = None
    in_link: bool | None = None
    id: str = Field(default="", max_length=80)


class OutlineFrame(APIModel):
    src: str = Field(default="", max_length=500)
    host: str = Field(default="", max_length=253)


class OutlineBody(APIModel):
    title: str = Field(default="", max_length=200)
    headings: list[OutlineHeading] = Field(default_factory=list, max_length=40)
    text: list[str] = Field(default_factory=list, max_length=400)
    cells: list[str] = Field(default_factory=list, max_length=400)
    fields: list[OutlineField] = Field(default_factory=list, max_length=80)
    buttons: list[OutlineButton] = Field(default_factory=list, max_length=80)
    lines: list[OutlineLine] = Field(default_factory=list, max_length=400)
    frames: list[OutlineFrame] = Field(default_factory=list, max_length=20)
    error: bool | None = None
    url: str = Field(default="", max_length=500)
    host: str = Field(default="", max_length=253)


class ReplyBody(APIModel):
    id: str = Field(default="", max_length=80)
    ok: bool | None = None
    error: str = Field(default="", max_length=200)
    outline: OutlineBody | None = None
    rule: str = Field(default="", max_length=40)
    png: str = Field(default="", max_length=60000)
    filled: bool | None = None


class PayTestBody(APIModel):
    payment_pin: PinDigits = ""
    model: str = Field(default="", max_length=80)


class PartnerBody(APIModel):
    name: str = Field(default="", max_length=120)
    vendor_id: str = Field(default="", max_length=80)
    vendor_name: str = Field(default="", max_length=120)
    saved_account: str = Field(default="", max_length=80)
    lcai_address: str = Field(default="", max_length=80)
    login_id: Id = ""


class AgentSettingsBody(APIModel):
    truck_check: bool | None = None
    outside_on: bool | None = None
    daily_cap_cents: Money | None = None


class SourceBody(APIModel):
    iv: str = Field(default="", max_length=80)
    ciphertext: str = Field(default="", max_length=4_000_000)


class BillPinBody(APIModel):
    payment_pin: PinDigits = ""
    bill_id: Id = ""


class LcaiRecordBody(APIModel):
    payment_pin: PinDigits = ""
    bill_id: Id = ""
    tx_hash: str = Field(default="", max_length=80)


class CardBody(APIModel):
    card_url: str = Field(default="", max_length=500)


class OutsideBody(APIModel):
    call_cap_cents: Money | None = None
    card_url: str = Field(default="", max_length=500)
    skill_id: str = Field(default="", max_length=80)


class QuoteBody(APIModel):
    payment_pin: PinDigits = ""
    agent_id: str = Field(default="", max_length=80)
    bill_id: Id = ""
    text: str = Field(default="", max_length=4000)


class SettleBody(APIModel):
    payment_pin: PinDigits = ""
    quote_id: str = Field(default="", max_length=80)
    payment: str = Field(default="", max_length=12000)
    network: str = Field(default="", max_length=80)
    asset: str = Field(default="", max_length=80)
    payTo: str = Field(default="", max_length=120)
    amount: str = Field(default="", max_length=40)


def _bind(endpoint, model: type[APIModel], required: bool):
    annotation = model if required else model | None
    default = inspect.Parameter.empty if required else None
    hints = typing.get_type_hints(endpoint, include_extras=True)
    signature = inspect.signature(endpoint)
    params = []
    for name, param in signature.parameters.items():
        params.append(param.replace(annotation=hints.get(name, param.annotation)))
    parameter = inspect.Parameter("_checked", inspect.Parameter.KEYWORD_ONLY, default=default, annotation=annotation)
    updated = signature.replace(parameters=[*params, parameter])

    def wrapped(*args, _checked=None, **kwargs):
        return endpoint(*args, **kwargs)

    wrapped.__signature__ = updated
    wrapped.__wrapped__ = endpoint
    wrapped.__name__ = endpoint.__name__
    wrapped.__qualname__ = getattr(endpoint, "__qualname__", endpoint.__name__)
    wrapped.__annotations__ = {**hints, "_checked": annotation}
    wrapped.__doc__ = endpoint.__doc__
    wrapped.__module__ = endpoint.__module__
    return wrapped


class CheckedRoute(APIRoute):
    """Attach the model as a real parameter so OpenAPI and the walker both see it.

    The handler still reads the original JSON. Defaults in the model are not written back.
    """

    def __init__(self, path: str, endpoint, **kwargs):
        methods = kwargs.get("methods") or set()
        chosen = None
        for method in methods:
            chosen = BODY_MODELS.get((str(method).upper(), path))
            if chosen:
                break
        if chosen:
            endpoint = _bind(endpoint, chosen[0], chosen[1])
        super().__init__(path, endpoint, **kwargs)


def _rows(*pairs: tuple[str, str, type[APIModel]], required: bool = True) -> dict:
    return {(method, path): (model, required) for method, path, model in pairs}


BODY_MODELS: dict[tuple[str, str], tuple[type[APIModel], bool]] = {
    **_rows(
        ("POST", "/api/auth/nonce", NonceBody),
        ("POST", "/api/auth/verify", VerifyBody),
        ("POST", "/api/terms", TermsBody),
        ("POST", "/api/setup", SetupBody),
        ("POST", "/api/pin", PinBody),
        ("POST", "/api/pin/check", PinBody),
        ("POST", "/api/keys", KeysBody),
        ("POST", "/api/devices/pin", DevicePinBody),
        ("POST", "/api/devices/remove", DeviceRemoveBody),
        ("POST", "/api/devices/secret", DeviceSecretBody),
        ("POST", "/api/records", RecordBody),
        ("PUT", "/api/records/{rec_id}", RecordUpdateBody),
        ("POST", "/api/records/{rec_id}/restore", RestoreBody),
        ("POST", "/api/messages", MessageBody),
        ("PUT", "/api/messages/{mid}", MessageEditBody),
        ("POST", "/api/settings/notifications", MuteBody),
        ("POST", "/api/bills/{rec_id}/act", BillActBody),
        ("POST", "/api/rekey", RekeyBody),
        ("POST", "/api/papers", PaperStart),
        ("PUT", "/api/papers/{paper_id}/pieces/{part}/{n}", PaperPiece),
        ("POST", "/api/papers/{paper_id}/finish", PaperFinish),
        ("DELETE", "/api/papers/{paper_id}", PaperDelete),
        ("POST", "/api/papers/{paper_id}/move", PaperMove),
        ("POST", "/api/papers/{paper_id}/putback", PaperPutBack),
        ("POST", "/api/papers/{paper_id}/current", PaperCurrent),
        ("PUT", "/api/papers/{paper_id}/card", PaperPiece),
        ("PUT", "/api/papers/{paper_id}/text", PaperText),
        ("POST", "/api/drawers", DrawerSave),
        ("PUT", "/api/drawers/{drawer_id}", DrawerName),
        ("POST", "/api/drawers/order", DrawerOrder),
        ("POST", "/api/drawers/{drawer_id}/ask", DrawerAsk),
        ("POST", "/api/drawers/{drawer_id}/access", DrawerAccess),
        ("POST", "/api/hurry/groups", HurryGroup),
        ("PUT", "/api/hurry/groups/{group_id}", HurryName),
        ("POST", "/api/hurry/groups/order", HurryOrder),
        ("POST", "/api/hurry/cards", HurryCard),
        ("PUT", "/api/hurry/cards/{card_id}", HurryCard),
        ("POST", "/api/hurry/cards/{card_id}/pin", HurryPin),
        ("POST", "/api/codes", CodeSave),
        ("PUT", "/api/codes/{code_id}", CodeSave),
        ("POST", "/api/codes/{code_id}/show", PinOnly),
        ("POST", "/api/next", NextAddBody),
        ("POST", "/api/next/order", NextOrderBody),
        ("POST", "/api/next/copies", NextCopiesBody),
        ("POST", "/api/next/{next_id}/remove", PinOnly),
        ("POST", "/api/next/nonce", NextNonceBody),
        ("POST", "/api/next/see", NextSignedBody),
        ("POST", "/api/next/answer", NextSignedBody),
        ("POST", "/api/next/take", NextTakeBody),
        ("POST", "/api/next/pretend", PretendBody),
        ("POST", "/api/handover", HandoverStartBody),
        ("POST", "/api/handover/tick", HandoverTickBody),
        ("POST", "/api/handover/proof", HandoverProofBody),
        ("POST", "/api/members/invite", InviteBody),
        ("POST", "/api/members/{member_id}/switches", SwitchSaveBody),
        ("POST", "/api/members/{member_id}/switches/yes", PinOnly),
        ("POST", "/api/members/{member_id}/switches/undo", PinOnly),
        ("POST", "/api/members/see", SeeBody),
        ("POST", "/api/members/{member_id}/lockout", PinOnly),
        ("POST", "/api/bills/{rec_id}/confirm", ConfirmBillBody),
        ("POST", "/api/bills/{rec_id}/throw", ThrowBody),
        ("POST", "/api/bills/seen", SeenBody),
        ("POST", "/api/members/invites/nonce", InviteNonceBody),
        ("POST", "/api/members/invites/accept", InviteReplyBody),
        ("POST", "/api/members/invites/decline", InviteReplyBody),
        ("POST", "/api/members/{member_id}/role", RoleBody),
        ("POST", "/api/members/{member_id}/signout", PinOnly),
        ("POST", "/api/members/wrap", WrapBody),
        ("POST", "/api/activity", ActivityBody),
        ("POST", "/api/alerts/security/{alert_id}", SecurityAlertBody),
        ("POST", "/api/alerts/bill/{alert_id}", BillAlertBody),
        ("POST", "/api/settings/limit", LimitBody),
        ("POST", "/api/settings/sign-host", SignHostBody),
        ("POST", "/api/settings/anchor", FlagBody),
        ("POST", "/api/settings/customize", CustomizeBody),
        ("POST", "/api/settings/briefing", BriefingBody),
        ("POST", "/api/settings/briefing-mute", MuteFlag),
        ("POST", "/api/settings/report-take", TakeBody),
        ("POST", "/api/settings/report-roles", RolesBody),
        ("POST", "/api/reports/saved", ReportIdBody),
        ("POST", "/api/reports/take", ReportTakeBody),
        ("POST", "/api/reports/schedule", ScheduleBody),
        ("POST", "/api/ask", AskBody),
        ("POST", "/api/ai-jobs/{job_id}/saved", SavedJobBody),
        ("POST", "/api/read", ReadBody),
        ("POST", "/api/office/map", OfficeBody),
        ("POST", "/api/helpers/site-check", SiteCheckBody),
        ("POST", "/api/helpers/site-words/stop", SiteWordsStop),
        ("POST", "/api/helpers/site-edit", SiteEditBody),
        ("POST", "/api/helpers/site-live", SiteLiveBody),
        ("POST", "/api/helpers/post-draft", PostDraftBody),
        ("POST", "/api/helpers/post-live", PostLiveBody),
        ("POST", "/api/helpers/practice-stock", PracticeStockBody),
        ("POST", "/api/helpers/meeting", MeetingBody),
        ("POST", "/api/briefing/summary", SummaryBody),
        ("POST", "/api/anchors", AnchorBody),
        ("POST", "/api/settings/rules", RulesBody),
        ("POST", "/api/calendar/fetch", CalendarFetchBody),
        ("POST", "/api/calendar/read", CalendarReadBody),
        ("POST", "/api/calendar/ics", CalendarIcsBody),
        ("POST", "/api/when/read", WhenReadBody),
        ("POST", "/api/settings/calendar", CalendarSettingsBody),
        ("POST", "/api/calendar/sync", CalendarSyncBody),
        ("POST", "/api/calendar/sync/connect", CalendarConnectBody),
        ("POST", "/api/calendar/sync/list", CalendarListBody),
        ("POST", "/api/settings/lock", LockBody),
        ("POST", "/api/settings/awake", AwakeBody),
        ("POST", "/api/settings/contacts", OnBody),
        ("POST", "/api/contacts/export", PinOnly),
        ("POST", "/api/autoapprove", AutoapproveBody),
        ("POST", "/api/bills/{rec_id}/auto", PinOnly),
        ("POST", "/api/autopay/setup", AutopayBody),
        ("POST", "/api/autopay/check", AutopayBody),
        ("POST", "/api/autopay/remind", RemindVendorBody),
        ("POST", "/api/settings/models", ModelsBody),
        ("POST", "/api/demo/reset", DemoResetBody),
        ("POST", "/api/settings/demo-caps", DemoCapsBody),
        ("POST", "/api/demo/preview", PreviewBody),
        ("POST", "/api/lightchain/model-check", ModelCheckBody),
        ("POST", "/api/settings/ai-budget", BudgetBody),
        ("POST", "/api/push/subscribe", PushBody),
        ("POST", "/api/reminders", RemindersBody),
        ("POST", "/api/forms/start", FormStartBody),
        ("POST", "/api/forms/{form_id}/answers", FormAnswersBody),
        ("POST", "/api/forms/{form_id}/submit", FormSubmitBody),
        ("POST", "/api/logins/{login_id}/policy", LoginPolicyBody),
        ("POST", "/api/logins/{login_id}/allow-pay", PinOnly),
        ("POST", "/api/logins/{login_id}/show", PinOnly),
        ("POST", "/api/connections/{connection_id}/show", PinOnly),
        ("POST", "/api/backup", PinOnly),
        ("POST", "/api/runs", RunBody),
        ("POST", "/api/runs/check", RunBody),
        ("POST", "/api/runs/{run_id}/resolve", ResolveBody),
        ("POST", "/api/runs/{run_id}/code", CodeBody),
        ("POST", "/api/runs/{run_id}/confirm", PinOnly),
        ("POST", "/api/runs/{run_id}/accept-check", PinOnly),
        ("POST", "/api/runs/{run_id}/stop", ReasonBody),
        ("POST", "/api/extension/pair", PairBody),
        ("POST", "/api/extension/revoke", RevokeBrowserBody),
        ("POST", "/api/extension/reply", ReplyBody),
        ("POST", "/api/extension/stop", StopRunBody),
        ("POST", "/api/settings/pay-test", PayTestBody),
        ("POST", "/api/agents/partners", PartnerBody),
        ("POST", "/api/agents/settings", AgentSettingsBody),
        ("POST", "/api/agents/bills/{bill_id}/source", SourceBody),
        ("POST", "/api/agents/lcai/prepare", BillPinBody),
        ("POST", "/api/agents/lcai/record", LcaiRecordBody),
        ("POST", "/api/agents/outside/card", CardBody),
        ("POST", "/api/agents/outside", OutsideBody),
        ("POST", "/api/agents/outside/quote", QuoteBody),
        ("POST", "/api/agents/outside/settle", SettleBody),
    ),
    ("DELETE", "/api/records/{rec_id}"): (PinOnly, False),
}


def plain_detail(exc) -> str:
    return invalid_body(field_name(exc))["detail"]
