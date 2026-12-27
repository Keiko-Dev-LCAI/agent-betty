"""Agent Betty. Uvicorn serves this module. Static files come only from static/."""

from __future__ import annotations

import base64
import contextvars
import hashlib
import logging
import html
import hmac
import json
import os
import re
import secrets
import threading
import time
import asyncio
import anyio
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from eth_account import Account
from eth_account.messages import encode_defunct
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse
from starlette.background import BackgroundTask
from starlette.responses import Response

from agents_parse import invoice_key
from samebill import same_saved_bills

import ai_jobs
import anchor
import signmsg
import succession
import handover
import backup
import paperstore
import hurrystore
import browser_status
import contacts
import forms
import payrun
import rolegate
import permits
import helpers
import sitecheck
import sitedraft
import wordpress
import socialdraft
import helperdraft
import meeting
import ask as askbetty
import readtask
import checkedchat
import office as officemap
import askdraft
import automodel
import calendarfetch
import calendarmath
import clock
import typedwhen
import scheduler
import selfcheck
import calsync
import remindplan
import reqmodels
import runspec
import messages as inbox
import policytext
import setupstate
from autoapprove import READY_TEXT, expired, fingerprint, ready_epoch
from dates import CAP_ZONE, cap_day, clean_today
from autopay import AUTOPAY_TEXT
from hosts import clean_sign_in_host, credential_host, https_page, page_host
from briefing import BODY as BRIEFING_BODY
from reportsched import REPORT_TEXT, due_stamp
from briefing import briefing_plan, safe_video_url, summary_messages
from browser_client import BrowserClient, BrowserError
from extension_hub import Hub
from budget import utc_day
import quota
from modelcheck import badge, budget_message, check_status
from db import DB, BlobCap, RevConflict, WrapInvalid, WrapMismatch, now_iso, same_rev
from keepawake import IDLE_CHOICES, any_awake, choice, clamp_choice, parse_keep, validate_keep
from lightchain import LightchainError, first_json
import gateway
import limits
from pins import pin_is_weak
from practice_ai import PracticeAI
from guards import STOP
from reconcile import ReconcileBlocked, guarded_sample_csv
from sample_biller.site import open_page_rows, reset_bills

BUILD = "20261225-13"
EXTENSION_ID = "knodnclcbadllehkfeiflhlhgjopmjki"
CHROME_PREVIEW = True
def session_end(now: float, signed_at: float, stay: bool, session_hours: int, stay_hours: int, stay_cap_days: int) -> int:
    """Box off ends a fixed time after the wallet signature.

    Box on ends a fixed time after the last correct login PIN, and never
    later than the cap after that same wallet signature.
    """
    signed = int(signed_at or now)
    if not stay:
        return signed + max(1, int(session_hours)) * 3600
    pin_end = int(now) + max(1, int(stay_hours)) * 3600
    cap = signed + max(1, int(stay_cap_days)) * 86400
    return min(pin_end, cap)
_KIND_NAMES = {
    "bill": "bill",
    "vendor": "vendor",
    "contact": "contact",
    "policy": "policy",
    "event": "event",
    "profile": "profile",
    "login": "login",
    "note": "note",
    "receipt": "receipt",
    "file": "file",
    "form": "form",
    "site": "website",
    "alert": "alert",
    "history": "history",
    "report": "report",
    "calendar_link": "calendar link",
    "po_draft": "purchase order",
    "helper": "helper",
    "connection": "connection",
    "helper_job": "job",
    "meeting": "meeting",
    "office": "office file",
    "customize": "settings",
    "reconcile": "reconciliation",
    "message": "message",
}


def _stale(kind, writer="") -> str:
    name = _KIND_NAMES.get(str(kind or ""), "record")
    who = str(writer or "").strip()
    saved = f" {who} saved it." if who else ""
    return f"Someone else changed this {name}.{saved} Here's the latest version."


def _row_writer(row) -> str:
    if row is None:
        return ""
    try:
        keys = row.keys()
    except Exception:
        return ""
    if "writer" not in keys:
        return ""
    return str(row["writer"] or "")
TERMS_VERSION = "2026-12-26-a"


def _request_seed_day(body: dict) -> str:
    """The day the sample company was made. A check's today is a different day."""
    if not isinstance(body, dict):
        return ""
    day = str(body.get("seed_day") or "").strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
        return ""
    try:
        date.fromisoformat(day)
    except ValueError:
        return ""
    return day


BASE = Path(__file__).resolve().parent
STATIC = BASE / "static"
KINDS = {"profile", "vendor", "bill", "login", "file", "receipt", "history", "alert", "customize", "note", "form", "report", "contact", "site", "policy", "reconcile", "event", "calendar_link", "office", "po_draft", "helper", "connection", "helper_job", "meeting"}
_EXTENSION_CAP = 3
CLIENT_ACTIONS = {
    "vault_add", "vault_edit", "vault_delete", "vault_reveal", "reconcile_save",
    "vendor_create", "vendor_change",
    "bill_needs_review",
    "alert_dismiss", "alert_snooze", "alert_checked", "export", "print",
    "office_write", "office_undo",
}
PROFILE_FIELDS = {
    "name", "legal_name", "dba", "address1", "address2", "city", "region",
    "postal", "country", "phone", "email", "website", "tax_id", "logo",
    "fiscal_month", "timezone", "currency",
}
FILE_KINDS = {"file", "receipt"}
MENU_KEYS = ("sheet", "history", "logins", "log", "alerts", "briefing", "team", "reports")
CUSTOM_SECTIONS = ("categories", "fields", "template")
MAX_CIPHER_FILE = 3_000_000
FILE_CIPHER_MAX = 12_000_000
WALLET_RE = re.compile(r"^0x[a-fA-F0-9]{40}$")
PIN_RE = re.compile(r"^\d{4,12}$")

DEFAULT_RULES = {
    "due_soon": {"on": True, "threshold": 3},
    "overdue": {"on": True, "threshold": 0},
    "duplicate": {"on": True, "threshold": 7},
    "amount_off": {"on": True, "threshold": 50},
    "new_vendor": {"on": True, "threshold": 0},
    "vendor_changed": {"on": True, "threshold": 0},
    "over_limit": {"on": True, "threshold": 0},
    "needs_review": {"on": True, "threshold": 0},
    "pin_fail": {"on": True, "threshold": 3},
    "new_device": {"on": True, "threshold": 0},
    "team_change": {"on": True, "threshold": 0},
    "autopay_missing": {"on": True, "threshold": 3},
    "paid_unconfirmed": {"on": True, "threshold": 0},
}

# Actions that confirm a bill was paid. The desk reads this list from /api/config.
PAID_LOG_ACTIONS = ("bill_mark_hand", "bill_paid", "bill_stamp")

# Pages the desk already has. Add-on cards use the id. A card is built only when this list says so.
_BUILT_FEATURES = (
    {"id": "alerts", "href": "#/alerts", "name": "Alerts", "rules": ("duplicate", "amount_off")},
    {"id": "companies", "href": "#/companies", "name": "Companies", "rules": ()},
    {"id": "helper-post", "href": "#/helpers", "name": "Helpers", "rules": ()},
)


def built_features() -> list:
    """Features whose rules are on. The add-on page and the desk read this one list."""
    rows = []
    for item in _BUILT_FEATURES:
        if any(not DEFAULT_RULES.get(rule, {}).get("on") for rule in item["rules"]):
            continue
        rows.append({"id": item["id"], "href": item["href"], "name": item["name"]})
    return rows

SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self'; "
        "img-src 'self' data: blob:; connect-src 'self' https://rpc.mainnet.lightchain.ai; frame-ancestors 'none'; "
        "base-uri 'self'; form-action 'self'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "X-Frame-Options": "DENY",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}

HASHER = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=1, hash_len=32, salt_len=16)
_PIN_SCOPE = contextvars.ContextVar("pin_scope", default=None)
_PIN_GATE = threading.Condition()
_PIN_WORK = threading.BoundedSemaphore(2)


class SignInAgain(Exception):
    pass


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name, "")
    try:
        return int(raw) if raw != "" else default
    except ValueError:
        return default


def _models_from_env() -> dict:
    """Every job starts on Auto. A saved owner pick replaces that one job."""
    return {"pay": "auto", "read": "auto", "review": "auto", "chat": "auto"}


def _pay_tested() -> list[str]:
    raw = os.environ.get("PAY_TESTED_MODELS") or ""
    if raw.strip():
        return [part.strip() for part in raw.split(",") if part.strip()]
    return list(automodel.PAY_TESTED)


def _auto_fee(live_fees: dict | None = None) -> str:
    """The first model's price: the live list when it has one, else the table."""
    order = automodel.model_order()
    if not order:
        return ""
    from lightchain import LightchainError, price_milli
    try:
        milli = price_milli(order[0], live_fees)
    except LightchainError:
        return ""
    text = f"{milli / 1000:.3f}".rstrip("0").rstrip(".")
    return text


_FILE_LOCK = threading.Lock()


def _create_file(path: Path, payload: bytes) -> bool:
    """Write a new secret once. A temp file is opened with O_EXCL, then linked onto the real name.

    False means the real name was already there, so the caller keeps that copy.
    """
    tmp = path.with_name("." + path.name + "." + secrets.token_hex(6) + ".tmp")
    fd = os.open(str(tmp), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        os.write(fd, payload)
        os.fsync(fd)
    finally:
        os.close(fd)
    os.chmod(tmp, 0o600)
    try:
        os.link(tmp, path)
    except FileExistsError:
        os.unlink(tmp)
        return False
    os.unlink(tmp)
    os.chmod(path, 0o600)
    return True


def _read_private(path: Path) -> str:
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return path.read_text(encoding="utf-8").strip()


def _session_secret(data_dir: Path) -> str:
    env = os.environ.get("SESSION_SECRET", "").strip()
    if env:
        return env
    path = data_dir / "session.secret"
    with _FILE_LOCK:
        if path.exists():
            return _read_private(path)
        secret = secrets.token_hex(32)
        _create_file(path, secret.encode("utf-8"))
        return _read_private(path)


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _b64url_decode(text: str) -> bytes:
    pad = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + pad)


class Box:
    def __init__(self):
        os.umask(0o077)
        self.data_dir = Path(os.environ.get("DATA_DIR") or (BASE / "data"))
        self.data_dir.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(self.data_dir, 0o700)
        except OSError:
            pass
        self.db = DB(self.data_dir / "agentbetty.db")
        self.hub = Hub()
        self.secret = _session_secret(self.data_dir)
        self.mode = os.environ.get("BETTY_MODE") or "self-hosted"
        if self.mode not in ("self-hosted", "demo"):
            self.mode = "self-hosted"
        self.session_hours = _env_int("SESSION_HOURS", 12)
        self.stay_hours = max(1, _env_int("STAY_HOURS", 36))
        self.stay_cap_days = max(1, _env_int("STAY_CAP_DAYS", 7))
        self.idle_minutes = _env_int("IDLE_LOCK_MINUTES", 5)
        self.limit_cents = _env_int("DEFAULT_SPENDING_LIMIT_USD", 100) * 100
        self.blob_cap = _env_int("BLOB_CAP_BYTES", 64 * 1024 * 1024)
        self.demo_job_cap = _env_int("DEMO_DAILY_JOB_CAP", 60)
        self.demo_runs_cap = _env_int("DEMO_RUNS_PER_WALLET_PER_DAY", 3)
        self.demo_ip_cap = _env_int("DEMO_IP_JOBS_PER_DAY", 8)
        self.demo_reserved = _env_int("DEMO_RESERVED_JOBS", 12)
        raw_owner = (os.environ.get("OWNER_WALLET") or "").strip()
        self.owner_wallet = raw_owner.lower() if WALLET_RE.fullmatch(raw_owner) else ""
        self.demo_admins = set()
        for part in (os.environ.get("DEMO_ADMIN_WALLETS") or "").split(","):
            part = part.strip()
            if WALLET_RE.fullmatch(part):
                self.demo_admins.add(part.lower())
        raw_public = (os.environ.get("BETTY_PUBLIC_URL") or "").strip().rstrip("/")
        self.public_url_set = raw_public.startswith("https://") or raw_public.startswith("http://")
        if self.public_url_set:
            self.public_url = raw_public
        elif self.mode == "demo":
            self.public_url = "https://agentbetty.win"
        else:
            self.public_url = ""
        self.request_origin = ""
        self.models = _models_from_env()
        self.pay_tested = _pay_tested()
        self.base_url = os.environ.get("LIGHTCHAIN_BASE_URL") or "https://chat-api.mainnet.lightchain.ai/v1"
        self.model_cache = None
        self.model_cache_at = 0.0
        self.account_cache = {}
        self.vapid_private = None
        self.vapid_public = None
        self.vapid = None
        self.ai_mode = _ai_mode()
        # Practice demo never reads a real key, even when the variable is set.
        if self.mode == "demo" and self.ai_mode == "mock":
            self.api_key = ""
        else:
            self.api_key = os.environ.get("LIGHTCHAIN_API_KEY") or ""
        self.browser_awake = False
        self.browser_seen = ""
        self.browser_url = (os.environ.get("BROWSER_URL") or "").strip()
        self.browser_token = os.environ.get("BROWSER_TOKEN") or ""
        self.browser_timeout = _env_int("BROWSER_RUN_TIMEOUT_SECONDS", 1800)
        raw_sample = _host_only(os.environ.get("SAMPLE_BILLER_HOST") or "")
        self.sample_host = raw_sample if self.mode == "demo" else ""
        origin = (os.environ.get("SAMPLE_BILLER_ORIGIN") or "").strip().rstrip("/")
        if self.mode != "demo":
            self.sample_origin = ""
        elif origin:
            self.sample_origin = origin
        elif self.sample_host:
            self.sample_origin = "https://" + self.sample_host
        else:
            self.sample_origin = ""
        self.sample_reset = os.environ.get("SAMPLE_BILLER_RESET_TOKEN") or ""
        self.closed = os.environ.get("DEMO_CLOSED") == "1"
        self.demo_public = os.environ.get("DEMO_PUBLIC") == "1"
        self.demo_ends = (os.environ.get("DEMO_ENDS_ON") or "").strip()
        self.demo_pay_cap = _env_int("DEMO_PAY_RUNS_PER_WALLET_PER_DAY", 3)
        self.demo_form_cap = _env_int("DEMO_FORM_FILLS_PER_WALLET_PER_DAY", 3)
        self.demo_summary_cap = _env_int("DEMO_SUMMARIES_PER_WALLET_PER_DAY", 2)
        self.demo_ask_cap = _env_int("DEMO_ASK_PER_WALLET_PER_DAY", 10)
        self.demo_lcai_cap = _env_int("DEMO_DAILY_LCAI_CAP", 8)
        self.tester_job_cap = _env_int("TESTER_DAILY_JOB_CAP", 200)
        self.tester_lcai_cap = _env_int("TESTER_DAILY_LCAI_CAP", 20)
        testers = []
        for part in (os.environ.get("BETTY_TESTER_WALLETS") or "").split(","):
            part = part.strip()
            if WALLET_RE.fullmatch(part):
                testers.append(part.lower())
        self.db.seed_testers(testers)
        self.max_runs = 1 if self.mode == "demo" else 2
        self.browser_cap = _env_int("DEMO_MAX_BROWSERS", 3) if self.mode == "demo" else 0
        self.confirm_wait = _env_int("CONFIRM_WAIT_SECONDS", 300)
        self.video_url = safe_video_url(os.environ.get("BETTY_VIDEO_URL") or "")
        self.db.sweep_demo(7)
        self.db.fail_open_runs()
        self.db.release_open_ai_jobs()


def create_app() -> FastAPI:
    import xpost
    xpost.hide_connect_code()
    box = Box()
    box.limits = limits.Buckets()
    box.pin_limit = limits.Buckets()
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.router.route_class = reqmodels.CheckedRoute
    app.state.box = box

    def _seal(response, path=""):
        for key, value in SECURITY_HEADERS.items():
            response.headers[key] = value
        if str(path).lstrip("/") in PAPER_WORKERS:
            response.headers["Content-Security-Policy"] = PAPER_WORKER_CSP
        if str(path).startswith("/api"):
            response.headers["Cache-Control"] = "no-store"
        media = str(response.headers.get("content-type") or "")
        if box.mode != "demo" and media.startswith("text/html"):
            response.headers["X-Robots-Tag"] = "noindex"
        return response

    @app.exception_handler(Exception)
    async def _failed(request: Request, _exc):
        logging.getLogger("server").exception("request failed")
        headers = dict(SECURITY_HEADERS)
        if request.url.path.startswith("/api"):
            headers["Cache-Control"] = "no-store"
        return JSONResponse(
            {"detail": "Betty's server had a problem."},
            status_code=500,
            headers=headers,
        )

    @app.exception_handler(SignInAgain)
    async def _signin(_request, _exc):
        return JSONResponse({"detail": "Sign in again"}, status_code=401, headers=SECURITY_HEADERS)

    @app.exception_handler(RequestValidationError)
    async def _bad_request(_request, exc):
        return JSONResponse(
            reqmodels.invalid_body(reqmodels.field_name(exc)),
            status_code=422,
            headers=SECURITY_HEADERS,
        )

    @app.exception_handler(quota.WriteBudget)
    async def _write_budget(_request, exc):
        return JSONResponse({"detail": exc.message}, status_code=429, headers=SECURITY_HEADERS)

    @app.exception_handler(reqmodels.BadField)
    async def _bad_field(_request, exc):
        return JSONResponse(
            reqmodels.invalid_body(exc.field),
            status_code=422,
            headers=SECURITY_HEADERS,
        )

    @app.middleware("http")
    async def guard(request: Request, call_next):
        _PIN_SCOPE.set(request.scope)
        if not box.public_url_set and box.mode != "demo":
            origin = str(request.base_url).rstrip("/")
            if origin:
                box.request_origin = origin
        path = request.url.path
        if _forbidden(path):
            return JSONResponse({"detail": "Not found"}, status_code=404, headers=dict(SECURITY_HEADERS))
        host = _host_only(_request_host(request))
        on_sample = bool(box.sample_host) and host == box.sample_host
        if on_sample and _app_door(path):
            return JSONResponse({"detail": "Not found"}, status_code=404, headers=dict(SECURITY_HEADERS))
        if box.closed:
            if path == "/api/health":
                response = await call_next(request)
            elif path.startswith("/api"):
                return JSONResponse(
                    {"detail": "The Agent Betty demo has ended."},
                    status_code=410,
                    headers=dict(SECURITY_HEADERS),
                )
            elif _sample_path(path) and not on_sample:
                return JSONResponse({"detail": "Not found"}, status_code=404, headers=dict(SECURITY_HEADERS))
            else:
                return _seal(_closed_page(), path)
        elif on_sample:
            response = await _forward_sample(request)
        elif _sample_path(path):
            return JSONResponse({"detail": "Not found"}, status_code=404, headers=dict(SECURITY_HEADERS))
        else:
            response = await call_next(request)
        return _seal(response, path)

    def _session_member(request: Request, onboard: bool) -> dict:
        header = request.headers.get("authorization", "")
        if not header.lower().startswith("bearer "):
            raise SignInAgain()
        token = header.split(" ", 1)[1].strip()
        payload = _read_token(box.secret, token)
        row = box.db.session_by_hash(hashlib.sha256(token.encode()).hexdigest())
        session_ok = bool(
            row
            and row["expires_at"] >= time.time()
            and row["wallet"] == payload["wallet"]
            and row["business_id"] == payload["business"]
        )
        if not session_ok:
            if _removed_only(box, payload["business"], payload["wallet"]):
                raise HTTPException(403, "removed")
            raise SignInAgain()
        try:
            member_id = _member_id(box, row["business_id"], row["wallet"])
        except SignInAgain:
            if _removed_only(box, row["business_id"], row["wallet"]):
                raise HTTPException(403, "removed")
            raise
        member = box.db.member_by_id(member_id)
        if not member or member["status"] == "declined":
            raise SignInAgain()
        if member["status"] == "removed":
            raise HTTPException(403, "removed")
        if member["status"] == "waiting" or not _desk_open(member):
            if not onboard:
                raise HTTPException(403, "Not allowed")
        elif member["status"] != "active":
            raise SignInAgain()
        box.db.touch(row["business_id"])
        out = dict(member)
        out["session_id"] = row["id"]
        out["preview_role"] = row["preview_role"] or ""
        out["preview_member"] = row["preview_member"] if "preview_member" in row.keys() else ""
        out["token_wallet"] = row["wallet"]
        out["session_exp"] = row["expires_at"]
        out["stay"] = bool(row["stay"])
        return out

    def current(request: Request) -> dict:
        return _session_member(request, False)

    def current_onboarding(request: Request) -> dict:
        return _session_member(request, True)

    def require_owner(member: dict):
        if _role(box, member) != "owner":
            raise HTTPException(403, "Owner only")

    def require_terms(member: dict):
        if member.get("terms_version") != TERMS_VERSION:
            raise HTTPException(403, "Agree to the notice first.")

    @app.get("/api/health")
    async def health():
        def snapshot():
            return {
                "ok": True,
                "build": BUILD,
                "mode": box.mode,
                "service": "agentbetty",
                "browser": _browser_field(box),
                "sample_settings": _sample_settings_line(box),
                "leader": scheduler.leader_public(box.db.path),
                "worker": scheduler.worker_public(box.db.path),
                "self_check": selfcheck.last_public(box.db.path),
            }

        import cpuwork
        return await cpuwork.call_async(snapshot)

    @app.get("/api/templates")
    def list_templates():
        folder = STATIC / "templates"
        found = []
        if folder.is_dir():
            for path in folder.glob("*.json"):
                if re.fullmatch(r"[a-z0-9_-]{1,40}", path.stem):
                    found.append(path.stem)
        preferred = ["retail", "contractor", "office", "basic"]
        ordered = [name for name in preferred if name in found]
        ordered.extend(name for name in sorted(found) if name not in ordered)
        return {"templates": ordered}

    @app.get("/api/config")
    def config():
        return {
            "build": BUILD,
            "mode": box.mode,
            "terms_version": TERMS_VERSION,
            "idle_minutes": box.idle_minutes,
            "session_hours": box.session_hours,
            "stay_hours": box.stay_hours,
            "stay_cap_days": box.stay_cap_days,
            "demo_daily_job_cap": _cap_value(box, "public_job_cap"),
            "demo_runs_per_wallet_per_day": box.demo_runs_cap,
            "demo_pay_runs_per_wallet_per_day": box.demo_pay_cap,
            "demo_lcai_cap": _cap_value(box, "public_lcai_cap"),
            "owner_required": box.mode != "demo" and not box.owner_wallet,
            "default_rules": DEFAULT_RULES,
            "features": built_features(),
            "helper_skills": helpers.menu(),
            "helper_templates": helpers.templates(),
            "paid_log_actions": list(PAID_LOG_ACTIONS),
            "pay_tested": box.pay_tested,
            "models": box.models,
            "auto_model": (automodel.model_order()[:1] or [""])[0],
            "excerpt_chars": askbetty.excerpt_chars(),
            "auto_fee": _auto_fee(gateway.fresh_live_fees(box)),
            "spending_limit_cents": box.limit_cents,
            "ai": box.ai_mode,
            "ai_mode": box.ai_mode,
            "video_url": box.video_url,
            "sample_biller_url": box.sample_origin or (("https://" + box.sample_host) if box.sample_host else ""),
            "sample_open": open_page_rows() if box.mode == "demo" else [],
            "sample_supplier_url": (os.environ.get("SUPPLIER_PUBLIC_URL") or "").strip(),
            "demo_ends_on": box.demo_ends,
            "pay_ready": bool(box.browser_url and payrun.browser_token_ok(box.browser_token)),
            "extension_id": EXTENSION_ID,
            "chrome_preview": CHROME_PREVIEW,
            "has_lightchain_key": bool(box.api_key),
            "sign_host": box.db.get_setting("sign_host") or "",
            "sign_host_pending": box.db.get_setting("sign_host_pending") or "",
        }

    def _assemble_desk(request: Request, since: str | None):
        member = current(request)
        payload = {
            "records": list_records(request, query=reqmodels.RecordListQuery(since=since)),
            "team": team(request),
            "activity": activity(request),
            "security": sec_alerts(request),
            "anchors": list_anchors(request),
            "autoapprove": list_autoapprove(request),
            "schedules": list_report_schedules(request),
            "invites": my_invites(request),
            "messages": _message_payload(member, "", 200),
            "browser": browser_status(request),
            "budget": ai_budget(request),
            "runs": list_runs(request),
            "login_policies": login_policies(request),
        }
        try:
            payload["demo_caps"] = demo_caps(request)
        except HTTPException as exc:
            if exc.status_code not in {403, 404}:
                raise
            payload["demo_caps"] = None
        from agents_a2a import desk_agents
        payload["agents"] = desk_agents(box, member, _role(box, member) == "owner")
        return payload

    @app.get("/api/desk")
    def desk_snapshot(request: Request):
        current(request)
        require_terms(current(request))
        return _assemble_desk(request, None)

    @app.get("/api/desk/changes")
    def desk_changes(request: Request, query: Annotated[reqmodels.SinceQuery, Query()]):
        current(request)
        require_terms(current(request))
        since = query.since
        if since is not None:
            since = str(since).strip()
            if since and not re.fullmatch(r"[0-9T:Z.+-]{10,40}", since):
                raise HTTPException(400, "since is not a timestamp.")
        return _assemble_desk(request, since or None)

    @app.post("/api/reconcile/sample")
    def reconcile_sample(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        try:
            csv_text = guarded_sample_csv()
        except ReconcileBlocked:
            raise HTTPException(403, STOP)
        return {"csv": csv_text}

    def _sign_owner(wallet: str) -> bool:
        wallet = str(wallet or "").lower()
        if not wallet:
            return False
        if any(str(row["role"] or "") == "owner" for row in box.db.accepted_members(wallet)):
            return True
        return bool(box.owner_wallet) and wallet == box.owner_wallet and box.db.business_count() == 0

    def _sign_allowed(request: Request, wallet: str):
        saved = box.db.get_setting("sign_host") or ""
        pending = box.db.get_setting("sign_host_pending") or ""
        opened = limits.opened_host(request.scope)
        allowed = signmsg.allowed_hosts(
            box.mode, box.public_url, saved, pending, _sign_owner(wallet), opened,
        )
        refused = signmsg.host_refused(saved, box.public_url, box.mode)
        return allowed, refused, limits.opened_scheme(request.scope)

    def _remember_sign_host(domain: str, role: str) -> None:
        if box.mode == "demo" or role != "owner":
            return
        domain = signmsg.normalize_domain(domain)
        if not signmsg.keepable(domain):
            return
        pending = signmsg.normalize_domain(box.db.get_setting("sign_host_pending") or "")
        saved = signmsg.normalize_domain(box.db.get_setting("sign_host") or "")
        if pending and domain == pending:
            box.db.set_setting("sign_host", domain)
            box.db.set_setting("sign_host_pending", "")
            return
        if not saved:
            box.db.set_setting("sign_host", domain)

    @app.post("/api/auth/nonce")
    def nonce(request: Request):
        body = _json_sync(request)
        wallet = _wallet(body.get("wallet"))
        hosts, refused, scheme = _sign_allowed(request, wallet)
        try:
            domain = signmsg.request_domain(limits.opened_host(request.scope), hosts, refused)
        except signmsg.SignMsgError as exc:
            raise HTTPException(400, exc.message) from None
        issued = time.time()
        nonce_value = signmsg.new_nonce()
        message = signmsg.login_message(domain, wallet, nonce_value, issued, box.public_url, scheme)
        box.db.save_nonce(nonce_value, wallet, message, int(issued) + signmsg.TTL)
        return {"nonce": nonce_value, "message": message}

    def _finish_sign_in(body: dict, wallet: str, member: dict, created: bool) -> dict:
        fields = {"last_signin": now_iso()}
        if member["pay_hard_lock"]:
            fields["pin_reset_ok"] = 1
        box.db.update_member(member["id"], **fields)
        box.db.touch_next_checkin(wallet)
        member = box.db.member_by_id(member["id"])
        _note_owner_here(box, member)
        stay = body.get("stay") is True
        signed_at = time.time()
        exp = session_end(signed_at, signed_at, stay, box.session_hours, box.stay_hours, box.stay_cap_days)
        token, exp = _make_token_until(box.secret, wallet, member["business_id"], exp)
        device_id = str(body.get("device_id") or "").strip()[:80] or uuid.uuid4().hex
        box.db.create_session(
            hashlib.sha256(token.encode()).hexdigest(),
            wallet, member["business_id"], exp, device_id, 1 if stay else 0, signed_at,
        )
        is_new_device = box.db.device_seen(device_id, member["id"])
        box.db.append_activity(member["business_id"], wallet, "sign_in", member["id"], "", "")
        biz = box.db.business(member["business_id"])
        setup = setupstate.public(biz["setup_json"] or "", member["role"])
        if is_new_device and not created:
            box.db.append_activity(member["business_id"], wallet, "device_new", device_id, "", "")
            _security(box, member, "info", "new_device", "New device sign-in.")
            _push(box, member["business_id"], wallet, "Agent Betty: new device sign-in.", "security")
        elif created:
            box.db.append_activity(member["business_id"], wallet, "device_new", device_id, "", "")
        return {
            "token": token,
            "wallet": wallet,
            "business_id": member["business_id"],
            "role": member["role"],
            "status": member["status"],
            "device_id": device_id,
            "created_business": created,
            "setup_needed": setup["needed"],
            "setup": setup,
            "terms_ok": member["terms_version"] == TERMS_VERSION,
            "pin_set": bool(member["pay_pin_hash"]),
            "has_pubkey": bool(member["public_key"]),
            "has_bdk": bool(member["wrapped_bdk"]),
            "hard_lock": bool(member["pay_hard_lock"]),
            "expires_at": exp,
            "stay": stay,
        }

    def _company_label(business_id: str) -> str:
        biz = box.db.business(business_id)
        if not biz:
            return ""
        try:
            return str(biz["display_name"] or "").strip()
        except (KeyError, IndexError):
            return ""

    def _invite_public(row) -> dict:
        return {
            "business_id": row["business_id"],
            "member_id": row["id"],
            "role": row["role"],
            "name": _company_label(row["business_id"]),
            "invited_by": row["added_by"] or "",
        }

    def _company_public(row) -> dict:
        return {
            "business_id": row["business_id"],
            "role": row["role"],
            "name": _company_label(row["business_id"]),
        }

    def _person_line(box, row, host: str) -> dict:
        status = str(row["status"] or "")
        key = str(row["public_key"] or "").strip()
        return {
            "id": row["id"],
            "business_id": row["business_id"],
            "name": _company_label(row["business_id"]),
            "place": int(row["place"] or 0),
            "status": status,
            "words": succession.plain_status(status),
            "label": str(row["label"] or ""),
            "has_key": bool(key),
            "salt": str(row["vault_salt"] or "") if status == "asked" and not key else "",
            "domain": host,
            "banner": _clock_banner(box, row["business_id"]),
            **_line_offer(box, row),
        }

    def _act_offers(wallet: str, invites) -> dict:
        offers = []
        for row in invites:
            nonce_value = secrets.token_urlsafe(18)
            stamp = int(time.time())
            message = f"AgentBetty|act|{wallet}|{row['business_id']}|{row['id']}|{stamp}|{nonce_value}"
            box.db.save_nonce(nonce_value, wallet, message, time.time() + 600)
            offer = _invite_public(row)
            offer["act"] = nonce_value
            offers.append(offer)
        return {"invites": offers, "companies": []}

    def _finish_act(body: dict, wallet: str, act: str):
        verb = str(body.get("verb") or "")
        if verb not in {"join", "decline"}:
            raise HTTPException(400, "That invite reply is not valid.")
        saved = box.db.take_nonce(act, wallet)
        if not saved:
            raise HTTPException(400, "That invite reply was already used.")
        parts = str(saved["message"] or "").split("|")
        if (
            len(parts) != 7
            or parts[0] != "AgentBetty"
            or parts[1] != "act"
            or parts[2].lower() != wallet
            or parts[6] != act
        ):
            raise HTTPException(400, "That invite reply is not valid.")
        business_id = parts[3].strip()
        member_id = parts[4].strip()
        if not re.fullmatch(r"[a-f0-9]{32}", business_id) or not re.fullmatch(r"[a-f0-9]{32}", member_id):
            raise HTTPException(400, "That invite reply is not valid.")
        try:
            stamped = int(parts[5])
        except ValueError:
            raise HTTPException(400, "That invite reply is not valid.")
        if stamped > int(time.time()):
            raise HTTPException(400, "That invite reply is not valid.")
        if str(body.get("member_id") or "") != member_id:
            raise HTTPException(400, "That invite reply is not valid.")
        row = box.db.waiting_invite(wallet, business_id)
        if not row or row["id"] != member_id:
            raise HTTPException(404, "That invite is not open.")
        if verb == "decline":
            box.db.update_member(row["id"], status="declined")
            box.db.append_activity(business_id, wallet, "member_decline", row["id"], "", "")
            return {"ok": True, "declined": True}
        box.db.update_member(row["id"], status="active")
        box.db.append_activity(business_id, wallet, "member_accept", row["id"], "", "")
        member = box.db.member_by_id(row["id"])
        return _finish_sign_in(body, wallet, member, False)

    @app.post("/api/auth/verify")
    def verify(request: Request):
        body = _json_sync(request)
        wallet = _wallet(body.get("wallet"))
        pick = str(body.get("pick") or "").strip()
        act = str(body.get("act") or "").strip()
        if pick:
            saved = box.db.take_nonce(pick, wallet)
            if not saved or saved["message"] != f"AgentBetty|pick|{wallet}|{pick}":
                raise HTTPException(400, "That company choice was already used.")
            picked_id = str(body.get("business_id") or "").strip()
            accepted = box.db.accepted_members(wallet)
            member = next((row for row in accepted if row["business_id"] == picked_id), None)
            if member is None:
                raise HTTPException(403, "That company is not one you have accepted.")
            return _finish_sign_in(body, wallet, member, False)
        if act:
            return _finish_act(body, wallet, act)
        message = str(body.get("message") or "")
        signature = str(body.get("signature") or "")
        hosts, refused, scheme = _sign_allowed(request, wallet)
        try:
            fields = signmsg.read_message(
                message, wallet, "login", time.time(), hosts, box.public_url, scheme, refused,
            )
        except signmsg.SignMsgError as exc:
            raise HTTPException(400, exc.message) from None
        row = box.db.take_nonce(fields["nonce"], wallet)
        if not row or row["message"] != message:
            raise HTTPException(400, "That sign-in was already used.")
        try:
            recovered = Account.recover_message(encode_defunct(text=message), signature=signature)
        except Exception:
            raise HTTPException(400, "The wallet signature did not check out.")
        if recovered.lower() != wallet:
            raise HTTPException(400, "The wallet signature did not check out.")
        box.db.reset_device_login(wallet)
        accepted = box.db.accepted_members(wallet)
        picked = str(body.get("business_id") or "").strip()
        member = None
        created = False
        if picked:
            member = next((row for row in accepted if row["business_id"] == picked), None)
            if member is None:
                raise HTTPException(403, "That company is not one you have accepted.")
        elif len(accepted) > 1:
            pick_value = secrets.token_urlsafe(18)
            box.db.save_nonce(pick_value, wallet, f"AgentBetty|pick|{wallet}|{pick_value}", time.time() + 600)
            return {
                "choose": True,
                "pick": pick_value,
                "companies": [_company_public(row) for row in accepted],
            }
        elif len(accepted) == 1:
            member = accepted[0]
        else:
            invites = box.db.waiting_for_wallet(wallet)
            if invites:
                return _act_offers(wallet, invites)
            lines = box.db.next_for_wallet(wallet)
            if lines:
                box.db.touch_next_checkin(wallet)
                return {
                    "next_line": True,
                    "lines": [_person_line(box, row, _request_host(request)) for row in lines],
                }
            if body.get("open_company") is not True:
                removed_rows = box.db.removed_members(wallet)
                if removed_rows:
                    companies = []
                    for seat in removed_rows:
                        label = _company_label(seat["business_id"]).strip() or "that company"
                        companies.append({"business_id": seat["business_id"], "name": label})
                    return {
                        "removed": True,
                        "message": "You were removed from " + companies[0]["name"] + ".",
                        "companies": companies,
                    }
            if box.mode == "demo":
                if box.api_key and not box.demo_public:
                    allowed = bool(
                        (box.owner_wallet and wallet == box.owner_wallet)
                        or wallet in box.demo_admins
                        or box.db.is_tester(wallet)
                    )
                else:
                    allowed = True
            elif box.db.business_count() == 0:
                if not box.owner_wallet:
                    raise HTTPException(403, "Set OWNER_WALLET in your .env first")
                allowed = wallet == box.owner_wallet
            else:
                allowed = False
            if not allowed:
                if box.mode == "demo" and box.api_key and not box.demo_public:
                    raise HTTPException(403, "This copy does not open a new company for that wallet.")
                raise HTTPException(403, "This wallet is not on the team.")
            bid = box.db.create_business(
                box.mode, box.limit_cents, json.dumps(DEFAULT_RULES),
                {"pay": "auto", "read": "auto", "review": "auto", "chat": "auto"},
            )
            box.db.add_member(bid, wallet, "owner", "active", wallet)
            member = box.db.member_by_wallet(wallet)
            created = True
        if member is None:
            raise HTTPException(403, "This wallet is not on the team.")
        _remember_sign_host(fields["domain"], str(member["role"] or ""))
        return _finish_sign_in(body, wallet, member, created)

    @app.post("/api/auth/logout")
    def logout(request: Request):
        member = current_onboarding(request)
        box.db.delete_session(member["session_id"])
        return {"ok": True}

    @app.get("/api/me")
    def me(request: Request):
        member = _ensure_vault(box, current_onboarding(request), request)
        biz = box.db.business(member["business_id"])
        return _public_member(box, member, biz)

    @app.post("/api/terms")
    def agree(request: Request):
        member = current_onboarding(request)
        body = _json_sync(request)
        if body.get("version") != TERMS_VERSION:
            raise HTTPException(400, "This notice changed. Read it again.")
        accepted = body.get("accepted")
        import demopolicy
        need = 4 if demopolicy.is_demo(box.mode) else 9
        if accepted != [True] * need:
            raise HTTPException(400, "Tick every box to continue.")
        box.db.update_member(member["id"], terms_version=TERMS_VERSION, terms_agreed_at=now_iso())
        box.db.append_activity(member["business_id"], member["wallet"], "terms_agree", TERMS_VERSION, "", "")
        return {"ok": True, "terms_version": TERMS_VERSION}

    @app.post("/api/setup")
    def setup_flags(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        biz = box.db.business(member["business_id"])
        raw_step = body.get("step")
        try:
            step = int(raw_step) if raw_step not in (None, "") else None
        except (TypeError, ValueError):
            raise HTTPException(400, "Unknown setup step.")
        try:
            flags, log_action, target = setupstate.apply(biz["setup_json"], body.get("action"), step)
        except ValueError:
            raise HTTPException(400, "Unknown setup action.")
        box.db.update_business(member["business_id"], setup_json=setupstate.dumps(flags))
        if log_action:
            box.db.append_activity(member["business_id"], member["wallet"], log_action, target, "", "")
        shown = setupstate.public(flags, "owner")
        if log_action and shown["needed"]:
            prior = box.db.messages(member["business_id"])
            if not any(row["event_type"] == "setup" and not int(row["deleted"] or 0) for row in prior):
                _betty_event(box, member["business_id"], "setup", "", "")
        return {"ok": True, "setup": shown}

    @app.post("/api/settings/sign-host")
    def save_sign_host(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        if box.mode == "demo":
            raise HTTPException(400, "The demo address stays agentbetty.win.")
        body = _json_sync(request)
        try:
            domain = signmsg.address_to_save(str(body.get("address") or ""))
        except signmsg.SignMsgError as exc:
            raise HTTPException(400, exc.message) from None
        saved = signmsg.normalize_domain(box.db.get_setting("sign_host") or "")
        if domain == saved:
            raise HTTPException(400, "That is already the sign-in address.")
        box.db.set_setting("sign_host_pending", domain)
        box.db.append_activity(member["business_id"], member["wallet"], "sign_host", "pending", "", "")
        if saved:
            detail = f"Open this copy at {domain} and sign in once. Until then, sign-in stays at {saved}."
        else:
            detail = f"Open this copy at {domain} and sign in once. That saves it."
        return {"sign_host": saved, "sign_host_pending": domain, "detail": detail}

    @app.post("/api/pin")
    def set_pin(request: Request):
        member = current_onboarding(request)
        require_terms(member)
        body = _json_sync(request)
        pin = str(body.get("pin") or "")
        if not PIN_RE.fullmatch(pin):
            raise HTTPException(400, "Use a payment PIN of 4 to 12 digits.")
        if pin_is_weak(pin):
            raise HTTPException(400, "That PIN is too easy to guess.")
        if member["pay_pin_hash"] and not member["pay_hard_lock"]:
            _check_pin(box, member, body.get("current_pin"))
        if member["pay_hard_lock"] and not member["pin_reset_ok"]:
            raise HTTPException(403, "Sign in with your wallet again, then set a new payment PIN.")
        box.db.update_member(
            member["id"],
            pay_pin_hash=HASHER.hash(pin),
            pay_fails=0,
            pay_locked_until=None,
            pay_hard_lock=0,
            pin_reset_ok=0,
        )
        return {"ok": True}

    @app.post("/api/pin/check")
    def check_pin(request: Request):
        member = current_onboarding(request)
        require_terms(member)
        body = _json_sync(request)
        _check_pin(box, member, body.get("pin"))
        return {"ok": True}

    @app.post("/api/keys")
    def save_keys(request: Request):
        member = current_onboarding(request)
        require_terms(member)
        body = _json_sync(request)
        member = _ensure_vault(box, member, request)
        public_key = str(body.get("public_key") or "")
        wrapped_private = str(body.get("wrapped_private") or "")
        if len(public_key) < 40 or len(public_key) > 4000:
            raise HTTPException(400, "Public key is missing.")
        if len(wrapped_private) < 20 or len(wrapped_private) > 20000:
            raise HTTPException(400, "Wrapped private key is missing.")
        fields = {"public_key": public_key, "wrapped_private": wrapped_private, "vault_scheme": "v2"}
        if "wrapped_odk" in body and str(body.get("wrapped_odk") or ""):
            if _role(box, member) != "owner":
                raise HTTPException(403, "Owner only")
            wrapped_odk = str(body.get("wrapped_odk") or "")
            if len(wrapped_odk) < 20 or len(wrapped_odk) > 20000:
                raise HTTPException(400, "Wrapped owner key is missing.")
            fields["wrapped_odk"] = wrapped_odk
            fields["odk_sealer"] = public_key
        company = str(body.get("wrapped_bdk") or "")
        if company:
            if len(company) < 20 or len(company) > 20000:
                raise HTTPException(400, "Wrapped company key is missing.")
            fields["wrapped_bdk"] = company
            fields["bdk_sealer"] = public_key
        box.db.update_member(member["id"], **fields)
        return {"ok": True, "status": member["status"]}

    @app.post("/api/devices/pin")
    def device_pin(request: Request):
        member = current_onboarding(request)
        if member["status"] != "active":
            raise HTTPException(403, "Not allowed")
        body = _json_sync(request)
        device_id = str(body.get("device_id") or "").strip()[:80]
        if not device_id:
            raise HTTPException(400, "Missing device.")
        if box.db.other_holds_device(device_id, member["wallet"]):
            raise HTTPException(403, "Not allowed")
        box.db.set_device_pin(device_id, member["id"], bool(body.get("has_pin")))
        return {"ok": True, "devices": box.db.device_pin_count(member["id"])}

    @app.get("/api/devices/pin")
    def device_pin_status(request: Request, query: Annotated[reqmodels.DevicePinQuery, Query()]):
        """Whether this member saved a login PIN on this device. Nothing else."""
        member = current_onboarding(request)
        if member["status"] != "active":
            raise HTTPException(403, "Not allowed")
        device_id = str(query.device_id or "").strip()
        if not device_id:
            return {"has_pin": False}
        if not re.fullmatch(r"[A-Za-z0-9._:-]{1,80}", device_id):
            raise HTTPException(400, "Missing device.")
        return {"has_pin": box.db.member_has_device_pin(device_id, member["id"])}

    @app.post("/api/devices/remove")
    def device_remove(request: Request):
        """Drop this person's device record. The five-try lock on any other device stays."""
        member = current_onboarding(request)
        if member["status"] != "active":
            raise HTTPException(403, "Not allowed")
        body = _json_sync(request)
        device_id = str(body.get("device_id") or "").strip()
        if not device_id:
            return {"ok": True}
        if not re.fullmatch(r"[A-Za-z0-9._:-]{1,80}", device_id):
            raise HTTPException(400, "Missing device.")
        box.db.drop_device(device_id, member["wallet"], member["id"])
        return {"ok": True}

    @app.post("/api/devices/secret")
    def device_secret(request: Request):
        """Give out the per-device secret only while this device is under five misses.

        A blank call is not an attempt. Five wrong proofs lock the secret until
        the next wallet sign-in. The secret is not written to the activity log.
        An accepted member can enroll this browser before the company key is shared.
        A device another wallet already holds stays closed.
        """
        member = current_onboarding(request)
        if member["status"] != "active":
            raise HTTPException(403, "Not allowed")
        body = _json_sync(request)
        device_id = str(body.get("device_id") or "").strip()
        if not re.fullmatch(r"[A-Za-z0-9._:-]{1,80}", device_id):
            raise HTTPException(400, "Missing device.")
        proof = str(body.get("proof") or "")
        verifier = str(body.get("verifier") or "")
        if len(proof) > 128 or len(verifier) > 128:
            raise HTTPException(400, "Enter your login PIN.")
        try:
            secret = box.db.open_device_login(
                device_id,
                member["wallet"],
                proof=proof,
                verifier=verifier,
                reset=body.get("reset") is True,
                gate=box.limits,
            )
        except ValueError as exc:
            reason = str(exc)
            if reason == "locked":
                raise HTTPException(403, "Five wrong login PINs. Sign with your wallet again.")
            if reason == "sign-in":
                raise HTTPException(403, "Sign in with your wallet again.")
            if reason == "wrong":
                raise HTTPException(403, "That login PIN didn't match.")
            if reason == "rate":
                wait = box.limits.retry_after("device:" + member["wallet"].lower(), "device")
                raise HTTPException(429, limits.wait_message(wait), headers={"Retry-After": str(wait)})
            if reason.startswith("cap\n"):
                older = ", ".join(line for line in reason.split("\n")[1:] if line)
                raise HTTPException(
                    403,
                    "This wallet already has its devices. Remove an older one first: " + older,
                )
            if reason == "missing":
                raise HTTPException(400, "Set a login PIN on this device.")
            if reason == "other":
                raise HTTPException(403, "Not allowed")
            raise HTTPException(400, "Enter your login PIN.")
        renewed = {}
        if proof and body.get("reset") is not True:
            renewed = _renew_stay(box, member)
            _note_owner_here(box, member)
        return {"secret": secret, **renewed}

    @app.get("/api/records")
    def list_records(request: Request, query: Annotated[reqmodels.RecordListQuery, Query()]):
        member = current(request)
        require_terms(member)
        kind = query.kind
        since = query.since
        after = query.after_seq
        rec_id = str(query.id or "").strip()
        if kind and kind not in KINDS:
            raise HTTPException(400, "Unknown record type.")
        if since is not None:
            since = str(since).strip()
            if since and not re.fullmatch(r"[0-9T:Z.+-]{10,40}", since):
                raise HTTPException(400, "since is not a timestamp.")
        if rec_id:
            rec_id = limits.require_id(rec_id)
        role = _role(box, member)
        page_after = str(query.after or "").strip()
        page_limit = query.limit
        paid_map = box.db.payments_public(member["business_id"])
        w9_ids = paperstore.w9_vendor_ids(box.db, member["business_id"])
        drafts = box.db.draft_map(member["business_id"])

        def _with_paid(row):
            item = _record_out(row)
            if row["kind"] == "bill":
                paid = paid_map.get(row["id"])
                if paid:
                    item["paid"] = paid
                info = drafts.get(row["id"])
                if info:
                    item["draft"] = True
                    item["added_by"] = info["added_by"]
                    item["file_name"] = info["file_name"]
            if row["kind"] == "vendor" and row["id"] in w9_ids:
                item["w9_on_file"] = True
            return item

        def _keep(row) -> bool:
            audience = _row_audience(row)
            if _listed(box, member, row["kind"], audience):
                return True
            info = drafts.get(row["id"]) if row["kind"] == "bill" else None
            if not info:
                return False
            person = _switch_on(box, member)
            if person is None or not permits.may(person, "drafts"):
                return False
            return str(info["added_by"] or "").lower() == str(member.get("wallet") or "").lower()

        if (page_limit is not None or page_after) and after is None and not rec_id:
            page, cursor = box.db.records_page(member["business_id"], page_after, page_limit or 200, kind)
            rows = [row for row in page if _keep(row)]
            return {
                "records": [_with_paid(row) for row in rows],
                "seq": box.db.record_seq(member["business_id"]),
                "next": cursor,
            }
        rows = []
        for row in box.db.records(member["business_id"], kind, since or None, after, rec_id or None):
            if _keep(row):
                rows.append(row)

        payload = {
            "records": [_with_paid(row) for row in rows],
            "seq": box.db.record_seq(member["business_id"]),
        }
        if after is not None:
            tombstones = [
                {
                    "id": item["id"],
                    "kind": item["kind"],
                    "seq": int(item["seq"]),
                    "deleted_at": item["deleted_at"],
                }
                for item in box.db.tombstones(member["business_id"], after)
            ]
            person = _switch_on(box, member)
            if person is not None:
                tombstones = [
                    item for item in tombstones
                    if permits.see_kind(person, item["kind"], "")
                ]
            payload["tombstones"] = tombstones
        if role == "owner" and after is None and not rec_id:
            payload["archive"] = [_record_out(row) for row in box.db.archived_records(member["business_id"])]
        return payload

    @app.post("/api/records")
    def create_record(request: Request):
        member = current(request)
        require_terms(member)
        body = _json_sync(request)
        kind = body.get("kind")
        if kind not in KINDS:
            raise HTTPException(400, "Unknown record type.")
        _can_write(box, member, kind, creating=True)
        audience = _audience_for(_role(box, member), kind, body, "")
        if kind != "profile" and not member["pay_pin_hash"]:
            raise HTTPException(400, "Set a payment PIN first.")
        if kind == "login" or helpers.holds_secret(kind):
            if box.mode == "demo":
                message = "Demo mode can't save real logins." if kind == "login" else helpers.DEMO_CONNECTION
                raise HTTPException(403, message)
            _check_pin(box, member, body.get("payment_pin"))
        if kind == "vendor":
            _refuse_bad_pay_site(body)
            if box.mode == "demo":
                _demo_vendor_site(box, body)
        if kind == "customize":
            _check_pin(box, member, body.get("payment_pin"))
            _section_names(body)
        if kind in {"contact", "site"}:
            _refuse_contact_plaintext(body)
        supplied = body.get("id")
        rec_id = uuid.uuid4().hex if supplied in (None, "") else limits.require_id(supplied)
        if box.db.record(member["business_id"], rec_id):
            raise HTTPException(409, "That record already exists.")
        separate_from = _require_separate(box, member, rec_id, body) if kind == "bill" else ""
        fields = _profile_field_names(body) if kind == "profile" else None
        hold_iv, hold_ct = _login_hold(body, kind)
        iv, ciphertext = _cipher_fields(body, kind)
        _enforce_size(box, member["business_id"], kind, ciphertext + (hold_ct or ""), 0)
        decision = _vendor_pay_decision(box, member, rec_id, body, True) if kind == "vendor" else None
        activity_tip = _activity_tip(box, member["business_id"])
        writer = member["wallet"].lower() if kind == "event" else ""
        if kind == "helper":
            try:
                writer = helpers.check_helper(box.db, member["business_id"], rec_id, body, True)
            except helpers.SkillRefused as exc:
                raise HTTPException(400, exc.message) from None
        _old_len, _new_len, rev, updated = box.db.put_record(
            member["business_id"], rec_id, kind, iv, ciphertext, writer=writer, audience=audience,
            secret_iv=hold_iv, secret_ciphertext=hold_ct,
        )
        if decision:
            _apply_vendor_pay(box, member, rec_id, decision)
        drafting = _bill_is_draft(box, member, kind, body, None, True)
        if kind == "bill" and not drafting:
            if separate_from:
                box.db.append_activity(
                    member["business_id"], member["wallet"], "bill_separate", rec_id, "", separate_from,
                )
            _save_bill_terms(box, member["business_id"], rec_id, rev, body)
            _open_structural_alerts(box, member, rec_id)
        if drafting:
            box.db.mark_draft(
                member["business_id"], rec_id, member["wallet"], str(body.get("file_name") or ""),
            )
        _finish_record(box, member, kind, rec_id, body, fields, created=True)
        return {
            "id": rec_id,
            "rev": rev,
            "updated_at": updated,
            "activity": _activity_since(box, member["business_id"], activity_tip),
        }

    @app.put("/api/records/{rec_id}")
    def update_record(request: Request, rec_id: str):
        member = current(request)
        require_terms(member)
        rec_id = limits.require_id(rec_id)
        existing = box.db.record(member["business_id"], rec_id)
        if not existing:
            raise HTTPException(404, "Record not found.")
        body = _json_sync(request)
        kind = existing["kind"]
        _can_write(box, member, kind, creating=False, existing=existing)
        audience = _audience_for(_role(box, member), kind, body, _row_audience(existing))
        if kind == "login" or helpers.holds_secret(kind):
            if box.mode == "demo":
                message = "Demo mode can't save real logins." if kind == "login" else helpers.DEMO_CONNECTION
                raise HTTPException(403, message)
            _check_pin(box, member, body.get("payment_pin"))
        if kind == "vendor":
            _refuse_bad_pay_site(body)
            if box.mode == "demo":
                _demo_vendor_site(box, body)
        if kind == "customize":
            _check_pin(box, member, body.get("payment_pin"))
            _section_names(body)
        if kind in {"contact", "site"}:
            _refuse_contact_plaintext(body)
        separate_from = _require_separate(box, member, rec_id, body) if kind == "bill" else ""
        fields = _profile_field_names(body) if kind == "profile" else None
        hold_iv, hold_ct = _login_hold(body, kind)
        iv, ciphertext = _cipher_fields(body, kind)
        _enforce_size(box, member["business_id"], kind, ciphertext + (hold_ct or ""), 0)
        decision = _vendor_pay_decision(box, member, rec_id, body, False) if kind == "vendor" else None
        activity_tip = _activity_tip(box, member["business_id"])
        rename = None
        if kind == "helper":
            try:
                rename = helpers.check_helper(box.db, member["business_id"], rec_id, body, False)
            except helpers.SkillRefused as exc:
                raise HTTPException(400, exc.message) from None
        try:
            _old_len, _new_len, rev, updated = box.db.put_record(
                member["business_id"], rec_id, kind, iv, ciphertext, _base_rev(body), audience=audience,
                secret_iv=hold_iv, secret_ciphertext=hold_ct, rename=rename,
            )
        except RevConflict:
            who = "" if kind == "helper" else _row_writer(existing)
            raise HTTPException(409, _stale(kind, who))
        if decision:
            _apply_vendor_pay(box, member, rec_id, decision)
        held = box.db.draft_row(member["business_id"], rec_id) if kind == "bill" else None
        drafting = _bill_is_draft(box, member, kind, body, held, False)
        if kind == "bill" and not drafting:
            if separate_from:
                box.db.append_activity(
                    member["business_id"], member["wallet"], "bill_separate", rec_id, "", separate_from,
                )
            _save_bill_terms(box, member["business_id"], rec_id, rev, body)
            _open_structural_alerts(box, member, rec_id)
        if drafting:
            kept_name = str(body.get("file_name") or "")
            if not kept_name and held is not None:
                kept_name = held["file_name"] or ""
            box.db.mark_draft(member["business_id"], rec_id, held["added_by"] if held is not None else member["wallet"], kept_name)
        _finish_record(box, member, kind, rec_id, body, fields)
        return {
            "ok": True,
            "rev": rev,
            "updated_at": updated,
            "activity": _activity_since(box, member["business_id"], activity_tip),
        }

    @app.delete("/api/records/{rec_id}")
    def delete_record(request: Request, rec_id: str):
        member = current(request)
        require_terms(member)
        rec_id = limits.require_id(rec_id)
        existing = box.db.record(member["business_id"], rec_id)
        if not existing:
            raise HTTPException(404, "Record not found.")
        if existing["kind"] == "event":
            if rolegate.owner_kept("event", _row_audience(existing)) and _role(box, member) != "owner":
                raise HTTPException(403, "Owner only")
            _can_write(box, member, "event", creating=False, existing=existing)
        else:
            require_owner(member)
        if existing["kind"] == "login" or helpers.holds_secret(existing["kind"]):
            if box.mode == "demo":
                message = "Demo mode can't save real logins." if existing["kind"] == "login" else helpers.DEMO_CONNECTION
                raise HTTPException(403, message)
            body = _json_optional_sync(request)
            _check_pin(box, member, body.get("payment_pin"))
        elif existing["kind"] not in {"file", "contact", "site", "policy", "event", "calendar_link", "helper", "helper_job", "meeting"}:
            raise HTTPException(403, "That record stays in the log.")
        box.db.delete_record(member["business_id"], rec_id)
        return {"ok": True}

    @app.post("/api/records/{rec_id}/restore")
    def restore_record(request: Request, rec_id: str):
        member = current(request)
        require_terms(member)
        require_owner(member)
        rec_id = limits.require_id(rec_id)
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        existing = box.db.record(member["business_id"], rec_id)
        if not existing:
            raise HTTPException(404, "Record not found.")
        try:
            rev = int(body.get("snapshot"))
        except (TypeError, ValueError):
            raise HTTPException(400, "That revision is not valid.")
        wanted = _base_rev(body)
        if rev == int(existing["rev"]):
            try:
                same_rev(existing, wanted)
            except RevConflict:
                raise HTTPException(409, _stale(existing["kind"], _row_writer(existing)))
            return {"ok": True, "rev": int(existing["rev"]), "updated_at": existing["updated_at"]}
        archived = box.db.record_rev(member["business_id"], rec_id, rev)
        if not archived:
            raise HTTPException(404, "That revision is not saved.")
        hold_iv = archived["secret_iv"] if "secret_iv" in archived.keys() else ""
        hold_ct = archived["secret_ciphertext"] if "secret_ciphertext" in archived.keys() else ""
        _enforce_size(box, member["business_id"], existing["kind"], archived["ciphertext"] + (hold_ct or ""), 0)
        try:
            _old_len, _new_len, new_rev, updated = box.db.put_record(
                member["business_id"], rec_id, archived["kind"], archived["iv"], archived["ciphertext"],
                wanted, audience=_row_audience(archived),
                secret_iv=hold_iv, secret_ciphertext=hold_ct,
            )
        except RevConflict:
            raise HTTPException(409, _stale(existing["kind"], _row_writer(existing)))
        return {"ok": True, "rev": new_rev, "updated_at": updated}

    def _message_payload(member, after: str = "", limit: int | None = None):
        if limit is None and not after:
            rows = []
            for row in box.db.messages(member["business_id"]):
                if not _message_visible(box, member, row):
                    continue
                rows.append(_message_out(row))
            return {"messages": rows, "muted": _mute_of(member)}
        try:
            size = int(limit) if limit is not None else 200
        except (TypeError, ValueError):
            size = 200
        page, cursor = box.db.messages_page(member["business_id"], after, size)
        rows = []
        for row in page:
            if not _message_visible(box, member, row):
                continue
            rows.append(_message_out(row))
        return {"messages": rows, "muted": _mute_of(member), "next": cursor}

    @app.get("/api/messages")
    def list_messages(request: Request):
        member = current(request)
        require_terms(member)
        after = str(request.query_params.get("after") or "")
        raw_limit = request.query_params.get("limit")
        if raw_limit is None and not after:
            return _message_payload(member)
        try:
            limit = int(raw_limit) if raw_limit is not None else 200
        except (TypeError, ValueError):
            limit = 200
        return _message_payload(member, after, limit)

    @app.post("/api/messages")
    def post_message(request: Request):
        member = current(request)
        require_terms(member)
        body = _json_sync(request)
        if set(body) - inbox.POST_FIELDS:
            raise HTTPException(400, "Send ciphertext only.")
        channel = str(body.get("channel") or "")
        if channel not in {"team", "direct"}:
            raise HTTPException(400, "Unknown conversation.")
        iv, ciphertext = _message_cipher(body.get("iv"), body.get("ciphertext"), True)
        recipient = ""
        copy_iv, copy_cipher = "", ""
        if channel == "direct":
            recipient = str(body.get("recipient_id") or "")
            person = box.db.member_by_id(recipient)
            if not person or person["business_id"] != member["business_id"] or person["status"] == "removed":
                raise HTTPException(400, "That teammate is not on this company.")
            if person["id"] == member["id"]:
                raise HTTPException(400, "Pick a teammate.")
            copy_iv, copy_cipher = _message_cipher(body.get("copy_iv"), body.get("copy_cipher"), True)
        elif body.get("recipient_id") or body.get("copy_iv") or body.get("copy_cipher"):
            raise HTTPException(400, "A team post has no recipient.")
        try:
            saved = box.db.add_message(
                member["business_id"], channel, member["id"], recipient,
                iv, ciphertext, copy_iv, copy_cipher, "", "", "",
                day=quota.pay_day(), member_key=member["id"],
                message_cap=quota.MESSAGES_PER_MEMBER, blob_cap=box.blob_cap,
            )
        except quota.WriteBudget as exc:
            raise HTTPException(429, exc.message) from None
        except BlobCap:
            raise HTTPException(413, "This business is over its saved-file cap.") from None
        box.db.append_activity(member["business_id"], member["wallet"], "message_post", channel, "", "")
        _push_message_notice(box, member["business_id"], member["id"], recipient)
        return {"id": saved["id"], "rev": saved["rev"], "created_at": saved["created_at"]}

    @app.put("/api/messages/{mid}")
    def edit_message(request: Request, mid: str):
        member = current(request)
        require_terms(member)
        row = box.db.message(member["business_id"], mid)
        if not row:
            raise HTTPException(404, "Message not found.")
        if row["channel"] == "betty" or row["sender_id"] != member["id"] or int(row["deleted"] or 0):
            raise HTTPException(403, "You can edit your own message.")
        body = _json_sync(request)
        if set(body) - inbox.POST_FIELDS - {"base_rev"}:
            raise HTTPException(400, "Send ciphertext only.")
        iv, ciphertext = _message_cipher(body.get("iv"), body.get("ciphertext"), True)
        copy_iv, copy_cipher = "", ""
        if row["channel"] == "direct":
            copy_iv, copy_cipher = _message_cipher(body.get("copy_iv"), body.get("copy_cipher"), True)
        try:
            saved = box.db.edit_message(
                member["business_id"], mid, iv, ciphertext, copy_iv, copy_cipher, _base_rev(body),
                box.blob_cap,
            )
        except RevConflict:
            raise HTTPException(409, _stale("message"))
        except BlobCap:
            raise HTTPException(413, "This business is over its saved-file cap.") from None
        if not saved:
            raise HTTPException(409, _stale("message"))
        box.db.append_activity(member["business_id"], member["wallet"], "message_edit", row["channel"], "", "")
        return {"ok": True, "rev": saved["rev"], "edited_at": saved["edited_at"]}

    @app.delete("/api/messages/{mid}")
    def remove_message(request: Request, mid: str):
        member = current(request)
        require_terms(member)
        row = box.db.message(member["business_id"], mid)
        if not row or int(row["deleted"] or 0):
            raise HTTPException(404, "Message not found.")
        if row["channel"] == "betty":
            raise HTTPException(403, "Betty updates stay in the log.")
        owner = _role(box, member) == "owner"
        mine = row["sender_id"] == member["id"]
        if row["channel"] == "team" and not (owner or mine):
            raise HTTPException(403, "Owner only")
        if row["channel"] == "direct" and not mine:
            raise HTTPException(403, "You can delete your own message.")
        box.db.delete_message(member["business_id"], mid)
        box.db.append_activity(member["business_id"], member["wallet"], "message_delete", row["channel"], "", "")
        return {"ok": True}

    @app.post("/api/settings/notifications")
    def save_notifications(request: Request):
        member = current(request)
        require_terms(member)
        body = _json_sync(request)
        muted = inbox.mute_list(body.get("muted"))
        box.db.update_member(member["id"], notify_mute=",".join(muted))
        box.db.append_activity(member["business_id"], member["wallet"], "message_mute", ",".join(muted), "", "")
        return {"ok": True, "muted": muted}

    @app.post("/api/bills/{rec_id}/act")
    def bill_act(request: Request, rec_id: str):
        member = current(request)
        require_terms(member)
        rec_id = limits.require_id(rec_id)
        existing = box.db.record(member["business_id"], rec_id)
        if existing and existing["kind"] == "po_draft":
            raise HTTPException(400, DRAFT_PAY_TEXT)
        if not existing or existing["kind"] != "bill":
            agent = box.db.agent_bill(member["business_id"], rec_id) if not existing else None
            if agent:
                body = _json_sync(request)
                saved = _approve_agent_bill(box, member, agent, body)
                _betty_event(box, member["business_id"], "approved", rec_id, "")
                return saved
            raise HTTPException(404, "Bill not found.")
        _refuse_draft(box, member["business_id"], rec_id)
        body = _json_sync(request)
        action = body.get("action")
        if action not in {"request", "approve", "mark_hand", "paid_stamp", "needs_review"}:
            raise HTTPException(400, "Unknown bill action.")
        role = _bill_actor_role(box, member, action)
        already_paid = box.db.paid_run_for_bill(member["business_id"], rec_id)
        pin_ok = False
        if action in {"approve", "mark_hand"}:
            fresh = box.db.member_by_id(member["id"])
            if not fresh["pay_pin_hash"] or str(body.get("payment_pin") or "").strip():
                _check_pin(box, member, body.get("payment_pin"))
                pin_ok = True
        approved_rev = 0
        rev = int(existing["rev"])
        if action == "approve":
            stored_terms = box.db.bill_terms(member["business_id"], rec_id)
            if stored_terms:
                try:
                    approved_rev = int(stored_terms["rev"])
                except (TypeError, ValueError):
                    approved_rev = 0
        _bill_gate(
            action, role=role, pin_ok=pin_ok, rev=rev,
            approved_rev=approved_rev, already_paid=already_paid,
        )
        _vault_payer(box, member)
        if action == "mark_hand":
            require_owner(member)
        promise = ""
        if action == "approve":
            stored_row = box.db.bill_terms(member["business_id"], rec_id)
            if not stored_row or int(stored_row["rev"]) != int(existing["rev"]):
                raise HTTPException(400, "This is not what was approved.")
            try:
                expected_terms = payrun.seal_terms(
                    int(stored_row["amount_cents"]),
                    stored_row["terms_digest"],
                )
            except (TypeError, ValueError, KeyError):
                raise HTTPException(400, "This is not what was approved.")
            typed_digest = body.get("terms_digest")
            nested = body.get("terms")
            if not typed_digest and isinstance(nested, dict):
                typed_digest = nested.get("terms_digest")
            try:
                typed = payrun.seal_terms(body.get("amount_cents"), typed_digest)
            except ValueError:
                raise HTTPException(400, "This is not what was approved.")
            if payrun.promise_text(typed) != payrun.promise_text(expected_terms):
                raise HTTPException(400, "This is not what was approved.")
            _guard_approver_limit(box, member, int(expected_terms["amount_cents"]))
            promise = payrun.promise_text(expected_terms)
            stored = payrun.current_promise(box.db, member["business_id"], rec_id)
            if stored is None or (stored and stored != promise):
                raise HTTPException(400, "This is not what was approved.")
            # An approval records who agreed. It does not replace the saved terms.
            try:
                kept = box.db.note_at_rev(
                    member["business_id"], rec_id, _base_rev(body), member["wallet"],
                    "bill_approve", rec_id,
                    body.get("details_iv") or "", body.get("details_ct") or "", promise,
                )
            except RevConflict:
                raise HTTPException(409, _stale("bill", _row_writer(existing)))
            _betty_event(box, member["business_id"], "approved", rec_id, "")
            return {"ok": True, "rev": kept, "updated_at": existing["updated_at"]}
        if action == "request":
            # The request is an activity note. It does not replace the bill.
            details_iv = str(body.get("details_iv") or "")
            details_ct = str(body.get("details_ct") or "")
            if len(details_iv) > limits.TEXT_CAP or len(details_ct) > limits.TEXT_CAP:
                raise HTTPException(400, "That text is too long.")
            try:
                kept = box.db.note_at_rev(
                    member["business_id"], rec_id, _base_rev(body), member["wallet"],
                    "bill_request", rec_id, details_iv, details_ct, "",
                )
            except RevConflict:
                raise HTTPException(409, _stale("bill", _row_writer(existing)))
            return {"ok": True, "rev": kept, "updated_at": existing["updated_at"]}
        if action == "paid_stamp" and not box.db.paid_run_for_bill(member["business_id"], rec_id):
            raise HTTPException(409, "That bill is not paid yet.")
        iv, ciphertext = _cipher_fields(body)
        _enforce_size(box, member["business_id"], "bill", ciphertext, 0)
        try:
            _old_len, _new_len, rev, updated = box.db.put_record(
                member["business_id"], rec_id, "bill", iv, ciphertext, _base_rev(body),
            )
        except RevConflict:
            raise HTTPException(409, _stale("bill", _row_writer(existing)))
        _carry_bill_terms(box, member["business_id"], rec_id, rev)
        names = {
            "request": "bill_request",
            "approve": "bill_approve",
            "mark_hand": "bill_mark_hand",
            "paid_stamp": "bill_stamp",
            "needs_review": "bill_needs_review",
        }
        approved_rev = str(rev) if action == "approve" else ""
        if action in {"mark_hand", "paid_stamp"}:
            box.db.note_paid(
                member["business_id"], member["wallet"], rec_id, names[action],
                body.get("details_iv") or "", body.get("details_ct") or "", approved_rev, promise,
            )
        else:
            box.db.append_activity(
                member["business_id"], member["wallet"], names[action], rec_id,
                body.get("details_iv") or "", body.get("details_ct") or "", approved_rev, promise,
            )
        if action == "approve":
            _betty_event(box, member["business_id"], "approved", rec_id, "")
        return {"ok": True, "rev": rev, "updated_at": updated}

    @app.post("/api/rekey")
    def rekey(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        records = _rekey_records(body.get("records"))
        messages = _rekey_messages(body.get("messages"))
        activity_rows = _rekey_activity(body.get("activity"))
        total = sum(len(item["ciphertext"]) + len(item.get("secret_ciphertext") or "") for item in records)
        if total > box.blob_cap:
            raise HTTPException(413, "This business is over its saved-file cap.")
        remove_id = body.get("remove_member_id")
        demote_id = str(body.get("demote_member_id") or "")
        wraps = body.get("wraps") or []
        if remove_id and demote_id:
            raise HTTPException(400, "Remove one person at a time.")
        if remove_id:
            target = box.db.member_by_id(str(remove_id))
            if not target or target["business_id"] != member["business_id"]:
                raise HTTPException(404, "Member not found.")
            if target["id"] == member["id"] and box.db.owner_count(member["business_id"]) < 2:
                raise HTTPException(400, "The only Owner can't be removed.")
            if _earlier_owner(box, member["business_id"], target):
                _refuse_hold(box, member)
        if demote_id:
            target = box.db.member_by_id(demote_id)
            if not target or target["business_id"] != member["business_id"] or target["status"] == "removed":
                raise HTTPException(404, "Member not found.")
            if str(target["role"] or "") != "owner":
                raise HTTPException(400, "That person is not an Owner.")
            if box.db.owner_count(member["business_id"]) < 2:
                raise HTTPException(400, "The only Owner can't be demoted.")
            if _earlier_owner(box, member["business_id"], target):
                _refuse_hold(box, member)
        try:
            wrapped = box.db.rekey_business(
                member["business_id"], records, messages, activity_rows,
                lambda row: _message_visible(box, member, row),
                wraps=wraps,
                remove_id=str(remove_id or ""),
                actor_wallet=str(member["wallet"] or ""),
                demote_id=demote_id,
                next_wraps=body.get("next_wraps") or [],
                paper_wraps=body.get("paper_wraps") or None,
                drawer_wraps=body.get("drawer_wraps") or None,
            )
        except handover.HandoverError as exc:
            raise HTTPException(exc.status, exc.message) from None
        except paperstore.PaperError as exc:
            raise HTTPException(exc.status, exc.message) from None
        except RevConflict:
            raise HTTPException(409, "Record set changed. Reload and try the remove again.")
        except WrapMismatch:
            raise HTTPException(409, "Record set changed. Reload and try the remove again.")
        except WrapInvalid:
            raise HTTPException(400, "That key wrap is not valid.")
        _clear_rekey_due(box, member["business_id"], str(remove_id or ""))
        if remove_id:
            _security(box, member, "info", "team_change", "Team change: a member was removed.")
            _push(box, member["business_id"], member["wallet"], "Agent Betty: a team change was saved.", "security")
        return {"ok": True, "wrapped": wrapped}

    @app.post("/api/members/invite")
    def invite(request: Request):
        member = current(request)
        require_terms(member)
        acting = _role(box, member)
        actor = _viewed(box, member)
        if str(member.get("preview_role") or "") and not str(member.get("preview_member") or ""):
            actor = dict(actor)
            actor["role"] = acting
            actor["switch_mode"] = 0
            actor["switches"] = {}
        hr = acting != "owner" and permits.may(actor, "hr")
        if acting == "owner":
            _vault_payer(box, member)
        elif not permits.may(actor, "hr"):
            raise HTTPException(403, "Not allowed")
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        wallet = _wallet(body.get("wallet"))
        role = body.get("role") or "approver"
        if role not in {"owner", "approver"}:
            raise HTTPException(400, "Role must be Owner or Approver.")
        if hr and role == "owner":
            raise HTTPException(403, "Not allowed")
        if role == "owner":
            _refuse_hold(box, member)
        if wallet == member["wallet"]:
            raise HTTPException(400, "That wallet is already on the team.")
        existing = box.db.open_member(wallet, member["business_id"])
        if existing:
            raise HTTPException(409, "That wallet is already on the team.")
        mid = box.db.add_member(member["business_id"], wallet, role, "waiting", member["wallet"])
        if hr or body.get("fresh") is True:
            box.db.update_member(mid, switch_mode=1)
        box.db.append_activity(member["business_id"], member["wallet"], "member_invite", mid, "", "")
        _security(box, member, "info", "team_change", "Team change: a member was invited.")
        _push(box, member["business_id"], member["wallet"], "Agent Betty: a team change was saved.", "security")
        return {"id": mid, "business_id": member["business_id"]}

    def _invite_reply(request: Request, body: dict, verb: str):
        wallet = _wallet(body.get("wallet"))
        message = str(body.get("message") or "")
        signature = str(body.get("signature") or "")
        hosts, refused, scheme = _sign_allowed(request, wallet)
        try:
            _fields, business_id, member_id = signmsg.invite_ids(
                message, wallet, verb, time.time(), hosts, box.public_url, scheme, refused,
            )
        except signmsg.SignMsgError as exc:
            raise HTTPException(400, exc.message) from None
        saved = box.db.take_nonce(_fields["nonce"], wallet)
        if not saved or saved["message"] != message:
            raise HTTPException(400, "That invite reply was already used.")
        try:
            recovered = Account.recover_message(encode_defunct(text=message), signature=signature)
        except Exception:
            raise HTTPException(400, "The wallet signature did not check out.")
        if recovered.lower() != wallet:
            raise HTTPException(400, "The wallet signature did not check out.")
        return wallet, business_id, member_id

    @app.post("/api/members/invites/nonce")
    def invite_nonce(request: Request):
        body = _json_sync(request)
        wallet = _wallet(body.get("wallet"))
        verb = str(body.get("verb") or "")
        if verb not in {"join", "decline"}:
            raise HTTPException(400, "That invite reply is not valid.")
        business_id = str(body.get("business_id") or "").strip()
        if not re.fullmatch(r"[a-f0-9]{32}", business_id):
            raise HTTPException(400, "That invite reply is not valid.")
        row = box.db.waiting_invite(wallet, business_id)
        if not row:
            raise HTTPException(404, "That invite is not open.")
        hosts, refused, scheme = _sign_allowed(request, wallet)
        try:
            domain = signmsg.request_domain(limits.opened_host(request.scope), hosts, refused)
        except signmsg.SignMsgError as exc:
            raise HTTPException(400, exc.message) from None
        issued = time.time()
        nonce_value = signmsg.new_nonce()
        message = signmsg.invite_message(
            domain, wallet, verb, business_id, row["id"], nonce_value, issued, box.public_url, scheme,
        )
        box.db.save_nonce(nonce_value, wallet, message, int(issued) + signmsg.TTL)
        return {"nonce": nonce_value, "message": message}

    @app.get("/api/members/invites")
    def my_invites(request: Request):
        member = current_onboarding(request)
        rows = box.db.waiting_for_wallet(member["wallet"])
        return {
            "invites": [
                _invite_public(row)
                for row in rows
                if row["business_id"] != member["business_id"]
            ],
            "lines": [
                _person_line(box, row, _request_host(request))
                for row in box.db.next_for_wallet(member["wallet"])
                if row["business_id"] != member["business_id"]
            ],
        }

    @app.post("/api/members/invites/accept")
    def accept_invite(request: Request):
        body = _json_sync(request)
        wallet, business_id, member_id = _invite_reply(request, body, "join")
        row = box.db.waiting_invite(wallet, business_id)
        if not row or row["id"] != member_id:
            raise HTTPException(404, "That invite is not open.")
        box.db.update_member(row["id"], status="active")
        box.db.append_activity(business_id, wallet, "member_accept", row["id"], "", "")
        return {"ok": True, "business_id": business_id, "role": row["role"]}

    @app.post("/api/members/invites/decline")
    def decline_invite(request: Request):
        body = _json_sync(request)
        wallet, business_id, member_id = _invite_reply(request, body, "decline")
        row = box.db.waiting_invite(wallet, business_id)
        if not row or row["id"] != member_id:
            raise HTTPException(404, "That invite is not open.")
        box.db.update_member(row["id"], status="declined")
        box.db.append_activity(business_id, wallet, "member_decline", row["id"], "", "")
        return {"ok": True}

    @app.post("/api/members/{member_id}/role")
    def set_role(request: Request, member_id: str):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        target = _team_target(box, member, member_id)
        role = body.get("role")
        if role not in {"owner", "approver"}:
            raise HTTPException(400, "Role must be Owner or Approver.")
        if target["id"] == member["id"] and role != "owner" and box.db.owner_count(member["business_id"]) < 2:
            raise HTTPException(400, "The only Owner can't be demoted.")
        if role != "owner" and str(target["role"] or "") == "owner":
            if _earlier_owner(box, member["business_id"], target):
                _refuse_hold(box, member)
            raise HTTPException(400, "An Owner who steps down needs a new owner key.")
        if role == "owner" and str(target["role"] or "") != "owner":
            _refuse_hold(box, member)
        fields = {"role": role}
        if role != "owner":
            fields["wrapped_odk"] = ""
        box.db.update_member(target["id"], **fields)
        box.db.delete_sessions_for_wallet(member["business_id"], target["wallet"])
        box.db.append_activity(member["business_id"], member["wallet"], "member_role", target["id"], "", "")
        _security(box, member, "info", "team_change", "Team change: a role was changed.")
        return {"ok": True}

    @app.post("/api/members/{member_id}/signout")
    def signout_member(request: Request, member_id: str):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        target = _team_target(box, member, member_id)
        count = box.db.delete_sessions_for_wallet(member["business_id"], target["wallet"])
        box.db.append_activity(member["business_id"], member["wallet"], "member_signout", target["id"], "", "")
        return {"ok": True, "sessions": count}

    @app.post("/api/members/{member_id}/switches")
    def save_member_switches(request: Request, member_id: str):
        member = current(request)
        require_terms(member)
        actor = _person_view(box, member)
        if str(member.get("role") or "") != "owner" and not permits.may(actor, "hr"):
            raise HTTPException(403, "Not allowed")
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        target_row = _team_target(box, member, member_id)
        target = _person_view(box, target_row)
        biz = box.db.business(member["business_id"])
        company_limit = int(biz["approver_limit_cents"]) if biz else -1
        if "limit_cents" in body:
            raw_limit = body.get("limit_cents")
            person_limit = "" if raw_limit is None else raw_limit
        else:
            person_limit = target.get("pay_limit")
        hr_list = body.get("hr_may") if "hr_may" in body and str(actor.get("role") or "") == "owner" else None
        requested = body.get("switches") if isinstance(body.get("switches"), dict) else {}
        try:
            states = permits.prepare(
                actor, target, requested,
                company_limit=company_limit,
                person_limit=person_limit,
                starting=str(body.get("starting") or ""),
                hr_items=actor.get("hr_may") or [],
            )
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None
        before = {
            "states": dict(target.get("switches") or {}),
            "limit": target.get("pay_limit"),
            "hr_may": list(target.get("hr_may") or []),
            "switch_mode": int(target.get("switch_mode") or 0),
        }
        box.db.add_switch_undo(member["business_id"], target_row["id"], member["id"], before)
        if "limit_cents" not in body:
            stored_limit = target.get("pay_limit")
        elif body.get("limit_cents") is None:
            stored_limit = None
        else:
            stored_limit = int(body.get("limit_cents"))
        old_hr = int((target.get("switches") or {}).get("hr") or 0)
        box.db.save_switches(member["business_id"], target_row["id"], states, stored_limit, hr_list)
        if old_hr == 1 and int(states.get("hr") or 0) != 1:
            for person in box.db.members(member["business_id"]):
                if str(person["status"] or "") != "waiting":
                    continue
                if str(person["added_by"] or "").lower() != str(target_row["wallet"] or "").lower():
                    continue
                box.db.update_member(person["id"], status="declined")
        _note_switch(box, member, target_row["id"], target_row["wallet"])
        return {"ok": True}

    @app.post("/api/members/{member_id}/switches/yes")
    def yes_switches(request: Request, member_id: str):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        target_row = _team_target(box, member, member_id)
        states = box.db.switch_map(member["business_id"], target_row["id"])
        changed = False
        for key in permits.OWNER_YES:
            if int(states.get(key) or 0) == 2:
                states[key] = 1
                changed = True
        if changed:
            box.db.save_switches(
                member["business_id"], target_row["id"], states,
                box.db.switch_limit(member["business_id"], target_row["id"]), None,
            )
            _note_switch(box, member, target_row["id"], target_row["wallet"])
        return {"ok": True}

    @app.post("/api/members/{member_id}/switches/undo")
    def undo_switches(request: Request, member_id: str):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        target_row = _team_target(box, member, member_id)
        row = box.db.latest_switch_undo(member["business_id"], target_row["id"])
        if not row:
            raise HTTPException(400, "Nothing to undo.")
        try:
            before = json.loads(row["before_json"] or "{}")
        except json.JSONDecodeError:
            before = {}
        if not isinstance(before, dict):
            before = {}
        if int(before.get("switch_mode") or 0) == 0:
            box.db.clear_switches(member["business_id"], target_row["id"])
        else:
            states = before.get("states") if isinstance(before.get("states"), dict) else {}
            box.db.save_switches(
                member["business_id"], target_row["id"], states,
                before.get("limit"), list(before.get("hr_may") or []),
            )
        box.db.mark_switch_undone(member["business_id"], row["id"])
        _note_switch(box, member, target_row["id"], target_row["wallet"])
        return {"ok": True}

    @app.post("/api/members/see")
    def see_as(request: Request):
        member = current(request)
        require_terms(member)
        if str(member.get("role") or "") != "owner":
            raise HTTPException(403, "Owner only")
        body = _json_sync(request)
        target_id = str(body.get("member_id") or "").strip()
        if target_id:
            target = box.db.member_by_id(target_id)
            if not target or target["business_id"] != member["business_id"] or target["status"] == "removed":
                raise HTTPException(404, "Member not found.")
        box.db.set_seen_as(member["session_id"], target_id)
        return {"ok": True, "member_id": target_id}

    @app.post("/api/members/{member_id}/lockout")
    def lockout_member(request: Request, member_id: str):
        member = current(request)
        require_terms(member)
        actor = _person_view(box, member)
        if str(member.get("role") or "") == "owner" or not permits.may(actor, "hr"):
            raise HTTPException(403, "Not allowed")
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        target_row = _team_target(box, member, member_id)
        target = _person_view(box, target_row)
        if target_row["id"] == member["id"]:
            raise HTTPException(400, "You can't change your own switches.")
        if str(target.get("role") or "") == "owner" or _person_is_hr(target):
            raise HTTPException(403, "You can't change that person.")
        box.db.update_member(target_row["id"], status="removed", removed_at=now_iso())
        box.db.delete_sessions_for_wallet(member["business_id"], target_row["wallet"])
        _remember_rekey_due(box, member["business_id"], target_row["id"])
        box.db.append_activity(member["business_id"], member["wallet"], "lockout", target_row["id"], "", "")
        _security(box, member, "info", "team_change", "A person was removed. The new company key is made when an Owner signs in.")
        return {"ok": True}

    @app.post("/api/bills/{rec_id}/confirm")
    def confirm_draft(request: Request, rec_id: str):
        member = current(request)
        require_terms(member)
        require_owner(member)
        rec_id = limits.require_id(rec_id)
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        existing = box.db.record(member["business_id"], rec_id)
        if not existing or existing["kind"] != "bill":
            raise HTTPException(404, "Bill not found.")
        if not box.db.draft_row(member["business_id"], rec_id):
            raise HTTPException(400, "That bill is not a draft.")
        try:
            cents = int(body.get("amount_cents"))
        except (TypeError, ValueError):
            cents = 0
        due = str(body.get("due_date") or "").strip()
        if cents <= 0 or not str(body.get("vendor_id") or "").strip() or not str(body.get("invoice_number") or "").strip() or not due:
            raise HTTPException(400, "Fill in every field.")
        rev = int(existing["rev"])
        _save_bill_terms(box, member["business_id"], rec_id, rev, body)
        _open_structural_alerts(box, member, rec_id)
        box.db.clear_draft(member["business_id"], rec_id)
        box.db.append_activity(member["business_id"], member["wallet"], "bill_edit", rec_id, "", "")
        return {"ok": True, "rev": rev}

    @app.post("/api/bills/{rec_id}/throw")
    def throw_draft(request: Request, rec_id: str):
        member = current(request)
        require_terms(member)
        rec_id = limits.require_id(rec_id)
        existing = box.db.record(member["business_id"], rec_id)
        if not existing or existing["kind"] != "bill":
            raise HTTPException(404, "Bill not found.")
        held = box.db.draft_row(member["business_id"], rec_id)
        if not held:
            raise HTTPException(400, "That bill is not a draft.")
        owner = str(member.get("role") or "") == "owner"
        adder = str(held["added_by"] or "").lower() == str(member.get("wallet") or "").lower()
        if not owner and not adder:
            raise HTTPException(403, "Not allowed")
        box.db.delete_record(member["business_id"], rec_id)
        box.db.clear_draft(member["business_id"], rec_id)
        return {"ok": True}

    @app.post("/api/bills/seen")
    def claim_bill_seen(request: Request):
        member = current(request)
        require_terms(member)
        body = _json_sync(request)
        person = _switch_on(box, member)
        owner = str(member.get("role") or "") == "owner"
        if person is None and not owner:
            raise HTTPException(403, "Not allowed")
        if person is not None and not permits.may(person, "drafts"):
            raise HTTPException(403, "Not allowed")
        sha = str(body.get("sha256") or "").strip().lower()
        if not re.fullmatch(r"[0-9a-f]{64}", sha):
            raise HTTPException(400, "That file is not valid.")
        bill_id = limits.require_id(body.get("bill_id"))
        wallet = str(member.get("wallet") or "").lower()
        business_id = member["business_id"]
        if body.get("release") is True:
            box.db.release_seen(business_id, sha, bill_id, wallet, owner)
            return {"taken": box.db.seen_held(business_id, sha)}
        fresh = box.db.claim_seen(business_id, sha, bill_id, wallet)
        return {"taken": not fresh}

    @app.post("/api/members/wrap")
    def wrap_keys(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        shared = 0
        for wrap in body.get("wraps") or []:
            target = box.db.member_by_id(str(wrap.get("member_id") or ""))
            if not target or target["business_id"] != member["business_id"] or target["status"] == "removed":
                continue
            fields = {}
            sealer = str(member.get("public_key") or "") or str(wrap.get("bdk_sealer") or "")
            if sealer and (len(sealer) < 40 or len(sealer) > 4000):
                sealer = ""
            blob = str(wrap.get("wrapped_bdk") or "")
            if len(blob) >= 16:
                fields["wrapped_bdk"] = blob
                fields["status"] = "waiting" if target["status"] == "waiting" else "active"
                if sealer:
                    fields["bdk_sealer"] = sealer
            odk = str(wrap.get("wrapped_odk") or "")
            if len(odk) >= 16 and target["role"] == "owner":
                fields["wrapped_odk"] = odk
                odk_sealer = str(wrap.get("odk_sealer") or "") or sealer
                if odk_sealer and 40 <= len(odk_sealer) <= 4000:
                    fields["odk_sealer"] = odk_sealer
            if not fields:
                continue
            box.db.update_member(target["id"], **fields)
            if "wrapped_bdk" in fields:
                shared += 1
                box.db.append_activity(member["business_id"], member["wallet"], "member_share", target["id"], "", "")
        if shared:
            _security(box, member, "info", "team_change", "Access shared.")
        return {"ok": True, "shared": shared}

    @app.get("/api/team")
    def team(request: Request):
        member = current(request)
        require_terms(member)
        people = []
        for person in box.db.members(member["business_id"]):
            people.append({
                "id": person["id"],
                "wallet": person["wallet"],
                "role": person["role"],
                "status": _status_label(person),
                "added_by": person["added_by"],
                "added_at": person["added_at"],
                "last_signin": person["last_signin"],
                "devices": box.db.device_pin_count(person["id"]),
                "has_pubkey": bool(person["public_key"]),
                "has_bdk": bool(person["wrapped_bdk"]),
                "has_odk": person["role"] == "owner" and bool(person["wrapped_odk"]),
                "public_key": person["public_key"] or "",
                "bdk_sealer": person["bdk_sealer"] if "bdk_sealer" in person.keys() else "",
                "odk_sealer": person["odk_sealer"] if "odk_sealer" in person.keys() and person["role"] == "owner" else "",
                **_team_switch_fields(box, member, person),
            })
        biz = box.db.business(member["business_id"])
        due = ""
        if str(member.get("role") or "") == "owner" and biz is not None and "rekey_due" in biz.keys():
            due = str(biz["rekey_due"] or "")
        return {"members": people, "rekey_due": due}

    def _line_note(business_id: str, wallet: str, action: str, target: str) -> None:
        if action == "next_add":
            box.db.append_activity(business_id, wallet, "next_add", target, "", "")
        elif action == "next_remove":
            box.db.append_activity(business_id, wallet, "next_remove", target, "", "")
        elif action == "next_order":
            box.db.append_activity(business_id, wallet, "next_order", target, "", "")
        elif action == "next_accept":
            box.db.append_activity(business_id, wallet, "next_accept", target, "", "")
        elif action == "next_decline":
            box.db.append_activity(business_id, wallet, "next_decline", target, "", "")
        elif action == "next_down":
            box.db.append_activity(business_id, wallet, "next_down", target, "", "")
        elif action == "next_finish":
            box.db.append_activity(business_id, wallet, "next_finish", target, "", "")
        box.db.add_security_alert(business_id, "info", "next_line", "Who takes over changed.", wallet)
        for person in box.db.members(business_id):
            if str(person["status"] or "") != "active":
                continue
            _push(box, business_id, person["wallet"], "Who takes over changed.", "security")

    def _owner_next(member) -> dict:
        business_id = member["business_id"]
        notices = succession.tell(
            box.db, time.time(),
            lambda row, message: box.db.add_security_alert(
                row["business_id"], "warning", "next_line", message, "",
            ),
        )
        pushed = {
            str(row["wallet"] or "").lower()
            for row in box.db.push_subs(business_id)
        }
        people = []
        quiet = []
        for row in box.db.next_people(business_id):
            if str(row["status"] or "") not in succession.ACTIVE:
                continue
            on = str(row["wallet"] or "").lower() in pushed
            people.append({
                "id": row["id"],
                "wallet": row["wallet"],
                "label": str(row["label"] or ""),
                "place": int(row["place"] or 0),
                "status": str(row["status"] or ""),
                "words": succession.plain_status(row["status"]),
                "public_key": str(row["public_key"] or ""),
                "push_on": on,
                "counts": succession.counts_for_pay(row["status"]),
            })
            if not on:
                quiet.append(str(row["label"] or "Someone"))
        owners_off = 0
        for person in box.db.members(business_id):
            if str(person["role"] or "") != "owner" or str(person["status"] or "") != "active":
                continue
            if str(person["wallet"] or "").lower() not in pushed:
                owners_off += 1
        if owners_off:
            word = "owner" if owners_off == 1 else "owners"
            quiet.append(f"{owners_off} {word} with notifications off")
        return {
            "check_days": succession.CHECK_DAYS,
            "quiet_days": succession.QUIET_DAYS,
            "warn_days": succession.WARN_DAYS,
            "people": people,
            "quiet": quiet,
            "notices": notices,
        }

    @app.get("/api/next")
    def next_list(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        return _owner_next(member)

    @app.post("/api/next")
    def next_add(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        _refuse_hold(box, member)
        wallet = _wallet(body.get("wallet"))
        if wallet.lower() == str(member["wallet"] or "").lower():
            raise HTTPException(400, "Pick someone else.")
        try:
            row_id = box.db.add_next(member["business_id"], wallet, str(body.get("label") or ""))
        except succession.LineError as exc:
            raise HTTPException(exc.status, exc.message) from None
        _line_note(member["business_id"], member["wallet"], "next_add", row_id)
        return {"ok": True, "id": row_id}

    @app.post("/api/next/order")
    def next_order(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        _refuse_hold(box, member)
        ids = body.get("ids") or []
        if not isinstance(ids, list) or any(not isinstance(item, str) or len(item) > 80 for item in ids):
            raise HTTPException(400, "The line changed. Reload and try again.")
        try:
            box.db.order_next(member["business_id"], ids)
        except succession.LineError as exc:
            raise HTTPException(exc.status, exc.message) from None
        _line_note(member["business_id"], member["wallet"], "next_order", "")
        return {"ok": True}

    @app.post("/api/next/copies")
    def next_copies(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        _refuse_hold(box, member)
        copies = body.get("copies") or []
        if not isinstance(copies, list):
            raise HTTPException(400, "That key wrap is not valid.")
        try:
            box.db.store_next_copies(member["business_id"], copies)
        except succession.LineError as exc:
            raise HTTPException(exc.status, exc.message) from None
        _line_note(member["business_id"], member["wallet"], "next_finish", "")
        return {"ok": True}

    @app.post("/api/next/take")
    def next_take(request: Request):
        body = _json_sync(request)
        if body.get("allowed") is not True:
            raise HTTPException(400, "Tick the box that says you are allowed to act for this company.")
        pin = str(body.get("payment_pin") or "")
        if not PIN_RE.fullmatch(pin):
            raise HTTPException(400, "Use a payment PIN of 4 to 12 digits.")
        if pin_is_weak(pin):
            raise HTTPException(400, "That PIN is too easy to guess.")
        wallet, business_id, row_id = _next_reply(request, body, "next-take")
        try:
            box.db.take_over(
                business_id, row_id, wallet, HASHER.hash(pin), time.time(),
            )
        except succession.LineError as exc:
            raise HTTPException(exc.status, exc.message) from None
        person = box.db.next_by_id(row_id)
        label = str(person["label"] or "") if person else ""
        message = succession.took_line(label)
        box.db.add_security_alert(business_id, "warning", "clock_take", message, wallet)
        for member in box.db.members(business_id):
            if str(member["status"] or "") != "active":
                continue
            if str(member["wallet"] or "").lower() == wallet:
                continue
            _push(box, business_id, member["wallet"], message, "security")
        return {"ok": True}

    @app.post("/api/next/{next_id}/remove")
    def next_remove(request: Request, next_id: str):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        _refuse_hold(box, member)
        try:
            box.db.remove_next(member["business_id"], next_id)
        except succession.LineError as exc:
            raise HTTPException(exc.status, exc.message) from None
        _line_note(member["business_id"], member["wallet"], "next_remove", next_id)
        return {"ok": True}

    @app.post("/api/next/pretend")
    def next_pretend(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        if box.mode != "demo":
            raise HTTPException(403, "That is only on the demo.")
        _json_sync(request)
        business_id = member["business_id"]
        names = _clock_names(box, business_id)
        nxt = box.db.pretend_clock(business_id, time.time(), bool(names))
        if "warn" in (nxt.get("events") or []):
            box.db.append_activity(business_id, member["wallet"], "clock_warn", "", "", "")
        if "open" in (nxt.get("events") or []):
            box.db.append_activity(business_id, member["wallet"], "clock_open", "", "", "")
        return {"ok": True, "phase": nxt["phase"]}

    def _handover_state(member: dict) -> dict:
        business_id = member["business_id"]
        row = box.db.handover_row(business_id)
        items = handover.outside_items(box.db.login_hosts(business_id), box.db.helper_rows(business_id))
        opened = row is not None
        done = bool(row and int(row["done"] or 0))
        ticks = handover.split_ticks(row["ticks"] if row else "")
        buyer_id = str(row["buyer_id"] or "") if row else ""
        seller_id = str(row["seller_id"] or "") if row else ""
        buyer = box.db.member_by_id(buyer_id) if buyer_id else None
        buyer_active = bool(
            buyer
            and buyer["business_id"] == business_id
            and str(buyer["status"] or "") == "active"
            and str(buyer["role"] or "") == "owner"
        )
        step = handover.place(
            opened, buyer_active, ticks, [item["id"] for item in items],
            bool(row and int(row["proved"] or 0)), done,
        )
        lines = [handover.DONE_BACKUPS, handover.DONE_PASSWORDS, handover.ASK_NEXT] if step == "done" else []
        return {
            "step": step,
            "items": items,
            "ticks": ticks,
            "seller_id": seller_id,
            "buyer_id": buyer_id,
            "lines": lines,
        }

    def _handover_buyer(member: dict):
        row = box.db.handover_row(member["business_id"])
        if row is None or int(row["done"] or 0):
            raise HTTPException(404, "There is no handover open.")
        if str(member["wallet"] or "").lower() != str(row["buyer_wallet"] or "").lower():
            raise HTTPException(403, "The new owner does this.")
        buyer = box.db.member_by_id(str(row["buyer_id"] or ""))
        if (
            not buyer
            or str(buyer["status"] or "") != "active"
            or str(buyer["role"] or "") != "owner"
        ):
            raise HTTPException(403, "The new owner has not joined yet.")
        return row, buyer

    @app.get("/api/handover")
    def handover_get(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        return _handover_state(member)

    @app.post("/api/handover")
    def handover_start(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        _refuse_hold(box, member)
        wallet = _wallet(body.get("wallet"))
        if wallet == str(member["wallet"] or "").lower():
            raise HTTPException(400, "Pick someone else.")
        business_id = member["business_id"]
        existing = box.db.handover_row(business_id)
        if existing and not int(existing["done"] or 0):
            if str(existing["buyer_wallet"] or "").lower() != wallet:
                raise HTTPException(409, "A handover is already open.")
            return _handover_state(member)
        found = box.db.open_member(wallet, business_id)
        if found:
            if str(found["role"] or "") != "owner":
                raise HTTPException(409, "That wallet is already on the team.")
            buyer_id = found["id"]
        else:
            buyer_id = box.db.add_member(business_id, wallet, "owner", "waiting", member["wallet"])
        box.db.save_handover(business_id, member["id"], str(member["wallet"] or "").lower(), wallet, buyer_id)
        box.db.append_activity(business_id, member["wallet"], "handover_start", buyer_id, "", "")
        return _handover_state(member)

    @app.post("/api/handover/tick")
    def handover_tick(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        _handover_buyer(member)
        item = str(body.get("item") or "").strip()
        items = handover.outside_items(box.db.login_hosts(member["business_id"]), box.db.helper_rows(member["business_id"]))
        if item not in {row["id"] for row in items}:
            raise HTTPException(400, "That item is not on this list.")
        box.db.handover_tick(member["business_id"], item)
        box.db.append_activity(member["business_id"], member["wallet"], "handover_tick", item, "", "")
        return _handover_state(member)

    @app.post("/api/handover/proof")
    def handover_proof(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        row, buyer = _handover_buyer(member)
        state = _handover_state(member)
        if state["step"] not in {"proof", "finish"}:
            raise HTTPException(403, handover.NOT_READY)
        seller = box.db.member_by_id(str(row["seller_id"] or ""))
        record_id = str(body.get("record_id") or "")
        login_id = str(body.get("login_id") or "")
        note_id = str(body.get("note_id") or "")
        if len({record_id, login_id, note_id}) != 3:
            raise HTTPException(400, "Open a record, a saved login, and an owner-only note.")
        found = {}
        for rec_id in (record_id, login_id, note_id):
            saved = box.db._one(
                "SELECT id, kind, audience FROM records WHERE business_id=? AND id=?",
                (member["business_id"], rec_id),
            )
            if saved is None:
                raise HTTPException(404, "That record is not on this business.")
            found[rec_id] = saved
        sentence = handover.proof_sentence(
            found[record_id]["kind"], found[login_id]["kind"], found[note_id]["kind"],
            found[note_id]["audience"], str(body.get("sealer") or ""),
            str(buyer["public_key"] or ""), str(seller["public_key"] or "") if seller else "",
        )
        if sentence:
            raise HTTPException(403, sentence)
        box.db.handover_prove(member["business_id"])
        box.db.append_activity(member["business_id"], member["wallet"], "handover_proof", record_id, "", "")
        return _handover_state(member)

    def _next_reply(request: Request, body: dict, purpose: str):
        wallet = _wallet(body.get("wallet"))
        message = str(body.get("message") or "")
        signature = str(body.get("signature") or "")
        hosts, refused, scheme = _sign_allowed(request, wallet)
        try:
            fields, business_id, row_id = signmsg.next_ids(
                message, wallet, purpose, time.time(), hosts, box.public_url, scheme, refused,
            )
        except signmsg.SignMsgError as exc:
            raise HTTPException(400, exc.message) from None
        saved = box.db.take_nonce(fields["nonce"], wallet)
        if not saved or saved["message"] != message:
            raise HTTPException(400, "That reply was already used.")
        try:
            recovered = Account.recover_message(encode_defunct(text=message), signature=signature)
        except Exception:
            raise HTTPException(400, "The wallet signature did not check out.")
        if recovered.lower() != wallet:
            raise HTTPException(400, "The wallet signature did not check out.")
        return wallet, business_id, row_id

    @app.post("/api/next/nonce")
    def next_nonce(request: Request):
        body = _json_sync(request)
        wallet = _wallet(body.get("wallet"))
        purpose = str(body.get("purpose") or "")
        if purpose not in signmsg._NEXT:
            raise HTTPException(400, "That reply is not valid.")
        business_id = str(body.get("business_id") or "").strip()
        row_id = str(body.get("next_id") or "").strip()
        if purpose == "next-see":
            if not box.db.next_for_wallet(wallet):
                raise HTTPException(404, "You are not next in line.")
            business_id = ""
            row_id = ""
        else:
            row = box.db.next_by_id(row_id)
            if not row or row["business_id"] != business_id or str(row["wallet"] or "").lower() != wallet.lower():
                raise HTTPException(404, "You are not next in line.")
            open_status = set(succession.ACTIVE)
            if purpose == "next-take":
                open_status.add("stepped_in")
            if str(row["status"] or "") not in open_status:
                raise HTTPException(404, "You are not next in line.")
        hosts, refused, scheme = _sign_allowed(request, wallet)
        try:
            domain = signmsg.request_domain(limits.opened_host(request.scope), hosts, refused)
        except signmsg.SignMsgError as exc:
            raise HTTPException(400, exc.message) from None
        issued = time.time()
        nonce_value = signmsg.new_nonce()
        message = signmsg.next_message(
            domain, wallet, purpose, nonce_value, issued, box.public_url, scheme, business_id, row_id,
        )
        box.db.save_nonce(nonce_value, wallet, message, int(issued) + signmsg.TTL)
        return {"nonce": nonce_value, "message": message}

    @app.post("/api/next/see")
    def next_see(request: Request):
        body = _json_sync(request)
        wallet, _business_id, _row_id = _next_reply(request, body, "next-see")
        lines = box.db.next_for_wallet(wallet)
        if not lines:
            raise HTTPException(404, "You are not next in line.")
        box.db.touch_next_checkin(wallet)
        return {"lines": [_person_line(box, row, _request_host(request)) for row in lines]}

    @app.post("/api/next/answer")
    def next_answer(request: Request):
        body = _json_sync(request)
        try:
            peeked = signmsg.parse(str(body.get("message") or ""))
        except signmsg.SignMsgError:
            raise HTTPException(400, "That reply is not valid.") from None
        purpose = {
            signmsg.NEXT_ACCEPT: "next-accept",
            signmsg.NEXT_DECLINE: "next-decline",
            signmsg.NEXT_DOWN: "next-down",
        }.get(peeked["statement"], "")
        if not purpose:
            raise HTTPException(400, "That choice is not open.")
        wallet, business_id, row_id = _next_reply(request, body, purpose)
        choice = {"next-accept": "accept", "next-decline": "decline", "next-down": "stepdown"}[purpose]
        public_key = str(body.get("public_key") or "")
        wrapped_private = str(body.get("wrapped_private") or "")
        if choice == "accept":
            seat = next(
                (person for person in box.db.accepted_members(wallet) if person["business_id"] == business_id),
                None,
            )
            if seat and str(seat["public_key"] or "").strip():
                public_key = str(seat["public_key"])
                wrapped_private = ""
        try:
            box.db.answer_next(row_id, wallet, choice, public_key, wrapped_private, _request_host(request))
        except succession.LineError as exc:
            raise HTTPException(exc.status, exc.message) from None
        action = {"accept": "next_accept", "decline": "next_decline", "stepdown": "next_down"}[choice]
        _line_note(business_id, wallet, action, row_id)
        return {"ok": True}

    @app.get("/api/activity")
    def activity(request: Request):
        member = current(request)
        require_terms(member)
        after = str(request.query_params.get("after") or "")
        raw_limit = request.query_params.get("limit")
        imported = [dict(row) for row in box.db.imported_activity(member["business_id"])]
        if raw_limit is None and not after:
            rows = _money_rows(box, member, _visible_drawers(box, member, [dict(row) for row in box.db.activity(member["business_id"])]))
            brought = _money_rows(box, member, _visible_drawers(box, member, imported))
            return {"entries": rows, "imported": brought, "ok": True}
        try:
            limit = int(raw_limit) if raw_limit is not None else 200
        except (TypeError, ValueError):
            limit = 200
        page, cursor = box.db.activity_page(member["business_id"], after, limit)
        return {
            "entries": _money_rows(box, member, _visible_drawers(box, member, [dict(row) for row in page])),
            "imported": _money_rows(box, member, _visible_drawers(box, member, imported)),
            "ok": True,
            "next": cursor,
        }

    @app.post("/api/activity")
    def add_activity(request: Request):
        member = current(request)
        require_terms(member)
        body = _json_sync(request)
        if str(body.get("action") or "") in {"bill_add", "bill_edit"}:
            raise HTTPException(400, "Unknown activity.")
        _client_activity(box, member, {"activity": body})
        return {"ok": True}

    @app.get("/api/alerts/security")
    def sec_alerts(request: Request):
        member = current(request)
        require_terms(member)
        after = str(request.query_params.get("after") or "")
        raw_limit = request.query_params.get("limit")
        if raw_limit is None and not after:
            return {"alerts": _alert_rows(box, member, [dict(row) for row in box.db.security_alerts(member["business_id"])])}
        try:
            limit = int(raw_limit) if raw_limit is not None else 200
        except (TypeError, ValueError):
            limit = 200
        page, cursor = box.db.security_alerts_page(member["business_id"], after, limit)
        return {"alerts": _alert_rows(box, member, [dict(row) for row in page]), "next": cursor}

    @app.post("/api/alerts/security/{alert_id}")
    def sec_alert_act(request: Request, alert_id: str):
        member = current(request)
        require_terms(member)
        body = _json_sync(request)
        action = body.get("action")
        if action not in {"dismiss", "snooze", "checked"}:
            raise HTTPException(400, "Unknown alert action.")
        row = box.db.security_alert(member["business_id"], alert_id)
        if not row:
            raise HTTPException(404, "Alert not found.")
        if row["severity"] == "critical" and action == "dismiss":
            raise HTTPException(403, "Check this alert instead.")
        # A pay block is checked or snoozed by the owner, with the payment PIN. Dismiss does not clear it.
        if (row["severity"] == "critical" or str(row["rule"] or "") in _PAY_ALERT_RULES) and action in {"checked", "snooze"}:
            if member["role"] != "owner":
                raise HTTPException(403, "Owner only")
            _check_pin(box, member, body.get("payment_pin"))
        fields = {"status": "dismissed" if action == "dismiss" else "snoozed" if action == "snooze" else "checked"}
        if action == "snooze":
            days = 7 if str(body.get("for")) == "week" else 1
            today = clock.today_in_zone(CAP_ZONE)
            fields["snooze_until"] = clock.add_days(today, days).isoformat()
        box.db.update_security_alert(member["business_id"], alert_id, **fields)
        if action == "checked":
            _promote_vendor_pay(box, member, row)
        names = {"dismiss": "alert_dismiss", "snooze": "alert_snooze", "checked": "alert_checked"}
        box.db.append_activity(member["business_id"], member["wallet"], names[action], alert_id, "", "")
        return {"ok": True}

    @app.post("/api/alerts/bill/{alert_id}")
    def bill_alert_check(request: Request, alert_id: str):
        member = current(request)
        require_terms(member)
        if member["role"] != "owner":
            raise HTTPException(403, "Owner only")
        body = _json_sync(request)
        if body.get("action") != "checked":
            raise HTTPException(400, "Unknown alert action.")
        token = _alert_token(alert_id)
        if not token:
            raise HTTPException(400, "That alert is not valid.")
        _check_pin(box, member, body.get("payment_pin"))
        box.db.append_activity(member["business_id"], member["wallet"], "alert_checked", token, "", "")
        return {"ok": True}

    @app.post("/api/settings/limit")
    def set_limit(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        cents = limits.require_whole(body.get("cents"), 0, 100_000_000_00, "Enter a spending limit in dollars and cents.")
        biz = box.db.business(member["business_id"])
        if succession.rose(int(biz["spending_limit_cents"]), int(cents)):
            _refuse_hold(box, member)
        box.db.update_business(member["business_id"], spending_limit_cents=cents)
        box.db.append_activity(member["business_id"], member["wallet"], "limit_change", str(cents), "", "")
        return {"ok": True, "cents": cents}

    @app.post("/api/settings/anchor")
    def set_anchor(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        on = 1 if body.get("on") else 0
        box.db.update_business(
            member["business_id"],
            anchor_on=on,
            anchor_wallet=member["wallet"].lower() if on else "",
        )
        box.db.append_activity(member["business_id"], member["wallet"], "anchor_change", "on" if on else "off", "", "")
        return {"ok": True, "on": bool(on), "anchor_wallet": member["wallet"].lower() if on else ""}

    @app.post("/api/settings/customize")
    def set_customize(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        approver = _optional_cents(body.get("approver_limit_cents"))
        two = _optional_cents(body.get("two_approval_cents"))
        menu = _menu_public(body.get("menu"))
        biz = box.db.business(member["business_id"])
        if succession.rose(int(biz["approver_limit_cents"]), approver) or succession.rose(int(biz["two_approval_cents"]), two):
            _refuse_hold(box, member)
        box.db.update_business(
            member["business_id"],
            approver_limit_cents=approver,
            two_approval_cents=two,
            menu_json=json.dumps(menu),
        )
        box.db.append_activity(
            member["business_id"], member["wallet"], "customize_change",
            "approver_limit,two_approval,menu", "", "",
        )
        return {
            "ok": True,
            "approver_limit_cents": approver,
            "two_approval_cents": two,
            "menu": menu,
        }

    @app.post("/api/settings/briefing")
    def set_briefing(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        on, hhmm, days, tz_name, summary = _briefing_fields(body)
        box.db.update_business(
            member["business_id"],
            briefing_on=on,
            briefing_time=hhmm,
            briefing_days=days,
            briefing_tz=tz_name,
            briefing_summary=summary,
        )
        box.db.append_activity(
            member["business_id"], member["wallet"], "briefing_settings_change",
            "briefing_on,briefing_time,briefing_days,briefing_tz,briefing_summary", "", "",
        )
        return {
            "ok": True,
            "briefing_on": bool(on),
            "briefing_time": hhmm,
            "briefing_days": days,
            "briefing_tz": tz_name,
            "briefing_summary": bool(summary),
        }

    @app.post("/api/settings/briefing-mute")
    def mute_briefing(request: Request):
        member = current(request)
        require_terms(member)
        body = _json_sync(request)
        mute = 1 if body.get("mute") else 0
        box.db.update_member(member["id"], briefing_mute=mute)
        return {"ok": True, "mute": bool(mute)}

    @app.post("/api/settings/report-take")
    def set_report_take(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        take = 1 if body.get("take") else 0
        box.db.update_business(member["business_id"], report_take=take)
        box.db.append_activity(
            member["business_id"], member["wallet"], "report_settings_change", "report_take", "", "",
        )
        return {"ok": True, "report_take": bool(take)}

    @app.post("/api/settings/report-roles")
    def set_report_roles(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        roles = ["owner"]
        incoming = body.get("roles")
        if isinstance(incoming, list) and "approver" in incoming:
            roles.append("approver")
        biz = box.db.business(member["business_id"])
        _store_rules_extra(box, biz, report_roles=roles)
        return {"ok": True, "report_roles": roles}

    @app.post("/api/reports/saved")
    def report_saved(request: Request):
        member = current(request)
        require_terms(member)
        _require_report_role(box, member)
        body = _json_sync(request)
        report_id = _report_id(body.get("id"))
        box.db.append_activity(member["business_id"], member["wallet"], "report_saved", report_id, "", "")
        return {"ok": True, "id": report_id}

    @app.post("/api/reports/schedule")
    def set_report_schedule(request: Request):
        member = current(request)
        require_terms(member)
        _require_report_role(box, member)
        body = _json_sync(request)
        report_id = _report_id(body.get("id"))
        kind, hhmm, weekday, month_day, tz_name = _schedule_fields(body)
        existing = box.db.report_schedule(member["business_id"], report_id)
        if kind == "off":
            if existing and _role(box, member) != "owner" and existing["wallet"] != member["wallet"].lower():
                raise HTTPException(403, "Not allowed")
            if existing:
                box.db.clear_report_schedule(member["business_id"], report_id)
                box.db.append_activity(
                    member["business_id"], member["wallet"], "report_unscheduled", report_id, "", "",
                )
            return {"ok": True, "id": report_id, "kind": "off"}
        if existing and existing["wallet"] != member["wallet"].lower():
            raise HTTPException(403, "Not allowed")
        box.db.save_report_schedule(
            member["business_id"], report_id, member["wallet"], kind, hhmm, weekday, month_day, tz_name,
        )
        box.db.append_activity(member["business_id"], member["wallet"], "report_scheduled", report_id, "", "")
        return {"ok": True, "id": report_id, "kind": kind}

    @app.get("/api/reports/schedules")
    def list_report_schedules(request: Request):
        member = current(request)
        require_terms(member)
        wallet = member["wallet"].lower()
        owner = _role(box, member) == "owner"
        rows = []
        for row in box.db.report_schedules(member["business_id"]):
            if not owner and row["wallet"] != wallet:
                continue
            rows.append({
                "id": row["id"],
                "wallet": row["wallet"],
                "kind": row["kind"],
                "hhmm": row["hhmm"],
                "weekday": int(row["weekday"]),
                "month_day": int(row["month_day"]),
                "tz": row["tz"],
            })
        return {"schedules": rows}

    @app.post("/api/reports/take")
    def report_take(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        biz = box.db.business(member["business_id"])
        if not biz or not biz["report_take"]:
            return {"ok": True, "text": "", "called": False}
        body = _json_sync(request)
        messages = _report_messages(body)
        if not (box.ai_mode == "mock" or _explicit_mock()) and not box.api_key:
            return {"ok": True, "text": "Practice mode: add your Lightchain key to use real AI", "called": False}
        hold = None
        if box.mode == "demo" and not (box.ai_mode == "mock" or _explicit_mock()):
            reason, hold = _take_quota(box, member["wallet"], request, "summary")
            if reason:
                detail = quota.cap_detail("summary", reason)
                return {"ok": False, "text": detail["message"], "called": False, "cap": detail["cap"]}
        business_id = member["business_id"]
        wallet = member["wallet"]
        practice = box.ai_mode == "mock" or _explicit_mock()
        models = None if practice else _biz_models(box, business_id)

        def work():
            client = PracticeAI() if practice else _client(box, models, wallet, business_id)
            result = checkedchat.complete(client, "review", messages, max_tokens=180)
            text = str(result.get("content") or "")
            model = "practice" if practice else str(result.get("model") or "")
            auto = False if practice else bool(result.get("auto"))
            return {
                "ok": True,
                "text": text,
                "model": model,
                "auto": auto,
                "model_label": automodel.label(model, auto) if model and not practice else "",
                "called": True,
                "job_id": str(result.get("job_id") or ""),
                "job_ids": ai_jobs.job_ids_from(result),
                "cost_milli": int(result.get("cost_milli") or 0),
            }

        return {"ai_job": ai_jobs.start(box.db, business_id, "review", work, quota=hold, member=member["id"], note=body.get("note") if isinstance(body, dict) else None), "status": "queued"}

    @app.post("/api/ask")
    def ask_betty(request: Request):
        member = current(request)
        require_terms(member)
        body = _json_sync(request)
        mode = str(body.get("mode") or "")
        if mode not in askbetty.MODES:
            raise HTTPException(400, "Unknown ask mode.")
        question = str(body.get("question") or "")
        excerpts = str(body.get("excerpts") or "")
        ledger = str(body.get("ledger") or "")
        try:
            bill_count = int(body.get("bill_count") or 0)
        except (TypeError, ValueError):
            bill_count = -1
        if (
            len(question) > askbetty.QUESTION_MAX
            or len(excerpts) > askbetty.EXCERPT_MAX
            or len(ledger) > askbetty.LEDGER_MAX
            or bill_count < 0
            or bill_count > 20000
        ):
            raise HTTPException(400, "That question is too long.")
        if not question.strip():
            raise HTTPException(400, "Ask a question.")
        if body.get("period_too_big"):
            return {
                "ok": True,
                "text": askbetty.PERIOD_TOO_BIG,
                "mode": mode,
                "called": False,
                "job_id": "",
                "practice": False,
            }
        hold = None
        if box.mode == "demo":
            reason, hold = _take_quota(box, member["wallet"], request, "ask")
            if reason:
                raise HTTPException(429, quota.cap_detail("ask", reason))
        business_id = member["business_id"]
        wallet = member["wallet"]
        tz = askdraft.clean_tz(str(body.get("tz") or ""))
        today = askdraft.clean_today(body.get("today"), tz=tz)
        practice = box.ai_mode == "mock" or _explicit_mock() or not box.api_key
        models = None if practice else _biz_models(box, business_id)

        def work():
            if practice:
                text = askbetty.practice_answer(mode, excerpts)
                box.db.append_activity(business_id, wallet, "ask_betty", mode, "", "")
                return {
                    "ok": True,
                    "text": text,
                    "mode": mode,
                    "job_id": "",
                    "practice": True,
                    "model": "",
                    "auto": False,
                    "draft_event": None,
                    "bills_used": [],
                    "query": askbetty.clean_query({}),
                }
            saved_helpers = helpers.saved_from_rows(box.db.records(business_id, "helper"))
            known_ids = {row["id"] for row in askbetty.bill_rows(ledger or excerpts)}
            known_ids.update(askbetty.office_rows(ledger or excerpts))
            vendors, categories, invoices = askbetty.name_lists(ledger or excerpts)
            client = _client(box, models, wallet, business_id)

            def complete_one(messages, response_model, retry_model=None):
                return checkedchat.complete(
                    client,
                    "chat",
                    messages,
                    max_tokens=500,
                    require_json=False,
                    response_model=response_model,
                    context={
                        "known_ids": known_ids,
                        "vendors": vendors,
                        "categories": categories,
                        "invoices": invoices,
                    },
                    retry_model=retry_model,
                )

            try:
                result = askbetty.run_ask(
                    complete_one, question, excerpts, today, tz, saved_helpers, ledger, bill_count,
                )
            except LightchainError as exc:
                code = askbetty.fail_code(exc)
                logging.getLogger("server").warning("ask failed %s", code or "other")
                box.db.append_activity(business_id, wallet, "ask_betty", mode, "", "", (exc.job_id or "")[:80])
                failed = {
                    "ok": False,
                    "text": askbetty.fail_text(code),
                    "mode": mode,
                    "job_id": exc.job_id or "",
                    "job_ids": list(getattr(exc, "job_ids", None) or []),
                    "practice": False,
                    "model": str(getattr(exc, "model", "") or ""),
                    "auto": False,
                    "draft_event": None,
                    "bills_used": [],
                    "cost_milli": int(exc.cost_milli or 0),
                    "delivered": False,
                    "retry": True,
                    "query": askbetty.clean_query({}),
                }
                if code:
                    failed["fail"] = code
                return failed
            parsed = result.get("parsed") if isinstance(result.get("parsed"), dict) else None
            unparsed = not result.get("validated") or parsed is None
            if unparsed:
                logging.getLogger("server").warning("ask failed %s", "answer not readable")
                text, card, used = askbetty.fail_text("answer not readable"), None, []
            else:
                if isinstance(parsed, dict):
                    askbetty.keep_named_year(parsed, question, today, tz)
                text, card, used = askbetty.checked(
                    parsed, excerpts, today=today, tz=tz, ledger=ledger, bill_count=bill_count,
                    saved=saved_helpers,
                )
                left = int(result.get("left_out") or 0)
                if left > 0 and text and text not in {askbetty.MISS, askbetty.PARTIAL, askbetty.UNREAD}:
                    text = f"{text} Left out {left} lines."
            period = askbetty.period_payload(parsed, today, tz)
            delivered = text not in {askbetty.MISS, askbetty.UNREAD} and not unparsed
            job_id = str(result.get("job_id") or "")
            model = str(result.get("model") or "")
            auto = bool(result.get("auto"))
            box.db.append_activity(business_id, wallet, "ask_betty", mode, "", "", job_id[:80])
            packed = {
                "ok": True,
                "text": text,
                "mode": mode,
                "job_id": job_id,
                "job_ids": ai_jobs.job_ids_from(result),
                "practice": False,
                "model": model,
                "auto": auto,
                "model_label": automodel.label(model, auto),
                "draft_event": None if isinstance(card, dict) and card.get("kind") in {"new_helper", "helper_task", "staff_meeting"} else card,
                "helper_card": card if isinstance(card, dict) and card.get("kind") in {"new_helper", "helper_task", "staff_meeting"} else None,
                "period": period,
                "bills_used": used,
                "cost_milli": int(result.get("cost_milli") or 0),
                "delivered": delivered,
                "retry": unparsed or text == askbetty.UNREAD,
                "query": askbetty.clean_query(parsed if isinstance(parsed, dict) else {}),
            }
            if unparsed or text == askbetty.UNREAD:
                packed["fail"] = "answer not readable"
            return ai_jobs.fit_result(packed)

        return {"ai_job": ai_jobs.start(box.db, business_id, "ask", work, quota=hold, member=member["id"], note=body.get("note") if isinstance(body, dict) else None), "status": "queued"}

    @app.post("/api/read")
    def read_paper(request: Request):
        """Read a bill or suggest a bank match. The instruction and the answer form stay here."""
        member = current(request)
        require_terms(member)
        person = _switch_on(box, member)
        owner = str(member.get("role") or "") == "owner"
        if person is None and not owner:
            raise HTTPException(403, "Not allowed")
        if person is not None and not permits.may(person, "drafts"):
            raise HTTPException(403, "Not allowed")
        body = _json_sync(request)
        task = str(body.get("task") or "")
        data = str(body.get("data") or "").strip()
        if task not in {"bill", "bank"}:
            raise HTTPException(400, "That reading is not a task.")
        if not data:
            raise HTTPException(400, "There is nothing to read.")
        if len(data) > readtask.DATA_MAX:
            raise HTTPException(400, "That paper is too long.")
        room = _budget_view(box, member, write_alert=False)
        if room.get("message"):
            raise HTTPException(429, {"message": room["message"]})
        hold = None
        if box.mode == "demo":
            reason, hold = _take_quota(box, member["wallet"], request, "ask")
            if reason:
                raise HTTPException(429, quota.cap_detail("ask", reason))
        business_id = member["business_id"]
        wallet = member["wallet"]
        practice = box.ai_mode == "mock" or _explicit_mock() or not box.api_key
        models = None if practice else _biz_models(box, business_id)

        def work():
            def unread(result=None):
                job_id = str((result or {}).get("job_id") or "")
                box.db.append_activity(business_id, wallet, "read_paper", task, "", "", job_id[:80])
                missed = {
                    "ok": False,
                    "task": task,
                    "text": readtask.UNREAD,
                    "practice": False,
                    "called": True,
                    "job_id": job_id,
                    "model": str((result or {}).get("model") or ""),
                    "cost_milli": int((result or {}).get("cost_milli") or 0),
                    "fail": "answer not readable",
                }
                if result:
                    missed["job_ids"] = ai_jobs.job_ids_from(result)
                return missed

            if practice:
                fields = readtask.empty(task)
                box.db.append_activity(business_id, wallet, "read_paper", task, "", "")
                packed = {
                    "ok": True,
                    "task": task,
                    "text": readtask.shown(task, fields),
                    "practice": True,
                    "called": False,
                    "job_id": "",
                    "model": "",
                }
                packed.update(fields)
                return packed
            client = _client(box, models, wallet, business_id)
            try:
                result = checkedchat.complete(
                    client,
                    "read",
                    readtask.messages(task, data),
                    max_tokens=700,
                    require_json=True,
                    response_model=readtask.model_for(task),
                )
            except LightchainError:
                logging.getLogger("server").warning("read failed")
                return unread()
            parsed = result.get("parsed") if result.get("validated") and isinstance(result.get("parsed"), dict) else None
            if parsed is None:
                logging.getLogger("server").warning("read failed")
                return unread(result)
            try:
                fields = readtask.model_for(task).model_validate(parsed).model_dump()
            except (TypeError, ValueError):
                logging.getLogger("server").warning("read failed")
                return unread(result)
            job_id = str(result.get("job_id") or "")
            box.db.append_activity(business_id, wallet, "read_paper", task, "", "", job_id[:80])
            packed = {
                "ok": True,
                "task": task,
                "text": readtask.shown(task, fields),
                "practice": False,
                "called": True,
                "job_id": job_id,
                "job_ids": ai_jobs.job_ids_from(result),
                "model": str(result.get("model") or ""),
                "cost_milli": int(result.get("cost_milli") or 0),
            }
            packed.update(fields)
            return ai_jobs.fit_result(packed)

        return {"ai_job": ai_jobs.start(box.db, business_id, "read", work, quota=hold, member=member["id"], note=body.get("note") if isinstance(body, dict) else None), "status": "queued"}

    @app.post("/api/office/map")
    def office_map(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        file_name = " ".join(str(body.get("file") or "").split())[:120]
        sheet_name = " ".join(str(body.get("sheet") or "").split())[:120]
        grid = body.get("grid")
        if not isinstance(grid, list) or not grid or len(grid) > 40:
            raise HTTPException(400, "Send the first rows of one sheet.")
        sample = []
        for row in grid:
            if not isinstance(row, list) or len(row) > 40:
                raise HTTPException(400, "Send the first rows of one sheet.")
            sample.append([str(cell if cell is not None else "")[:200] for cell in row])
        hold = None
        if box.mode == "demo":
            reason, hold = _take_quota(box, member["wallet"], request, "office")
            if reason:
                raise HTTPException(429, quota.cap_detail("office", reason))
        business_id = member["business_id"]
        wallet = member["wallet"]
        practice = box.ai_mode == "mock" or _explicit_mock() or not box.api_key
        models = None if practice else _biz_models(box, business_id)
        masked = officemap.mask_grid(sample)

        def work():
            if practice:
                mapping = officemap.practice_mapping(masked)
                return {"ok": True, "mapping": mapping, "job_id": "", "practice": True, "model": "", "sure": mapping["sure"]}
            try:
                result = checkedchat.complete(
                    _client(box, models, wallet, business_id),
                    "read",
                    officemap.messages(file_name, sheet_name, masked),
                    max_tokens=900,
                    require_json=False,
                )
            except LightchainError as exc:
                return {
                    "ok": False,
                    "text": exc.message,
                    "job_id": exc.job_id or "",
                    "practice": False,
                    "cost_milli": int(exc.cost_milli or 0),
                }
            content = str(result.get("content") or "")
            parsed = result.get("parsed") if isinstance(result.get("parsed"), dict) else None
            if parsed is None:
                try:
                    parsed = first_json(content)
                except LightchainError:
                    parsed = {}
            try:
                mapping = officemap.check_mapping(parsed, masked)
            except officemap.LayoutError:
                return {
                    "ok": False,
                    "text": "That sheet layout is not valid.",
                    "job_id": str(result.get("job_id") or ""),
                    "job_ids": ai_jobs.job_ids_from(result),
                    "practice": False,
                    "cost_milli": int(result.get("cost_milli") or 0),
                }
            return {
                "ok": True,
                "mapping": mapping,
                "job_id": str(result.get("job_id") or ""),
                "job_ids": ai_jobs.job_ids_from(result),
                "practice": False,
                "model": str(result.get("model") or ""),
                "auto": bool(result.get("auto")),
                "model_label": automodel.label(str(result.get("model") or ""), bool(result.get("auto"))),
                "sure": mapping["sure"],
                "cost_milli": int(result.get("cost_milli") or 0),
            }

        return {"ai_job": ai_jobs.start(box.db, business_id, "office_map", work, quota=hold, member=member["id"], note=body.get("note") if isinstance(body, dict) else None), "status": "queued"}

    @app.get("/api/ai-jobs/open")
    def ai_jobs_open(request: Request):
        member = current(request)
        require_terms(member)
        return {"jobs": box.db.list_open_ai_jobs(member["business_id"], member["id"])}

    @app.get("/api/ai-jobs/{job_id}")
    def ai_job_status(job_id: str, request: Request):
        member = current(request)
        require_terms(member)
        if not re.fullmatch(r"aj-[a-f0-9]{16}", job_id):
            raise HTTPException(404, "That AI job is not on this business.")
        row = box.db.get_ai_job(member["business_id"], job_id, member_id=member["id"])
        if not row:
            raise HTTPException(404, "That AI job is not on this business.")
        return ai_jobs.public_row(row)

    @app.post("/api/ai-jobs/{job_id}/saved")
    def ai_job_saved(job_id: str, request: Request):
        """The page has put the result on the record. Clear it so a later open does not write it again."""
        member = current(request)
        require_terms(member)
        if not re.fullmatch(r"aj-[a-f0-9]{16}", job_id):
            raise HTTPException(404, "That AI job is not on this business.")
        if not box.db.save_ai_job(member["business_id"], job_id, member["id"]):
            raise HTTPException(404, "That AI job is not on this business.")
        return {"ok": True}

    @app.post("/api/briefing/summary")
    def briefing_summary(request: Request):
        member = current(request)
        require_terms(member)
        biz = box.db.business(member["business_id"])
        if not biz or not biz["briefing_summary"]:
            return {"ok": True, "text": "", "called": False}
        body = _json_sync(request)
        messages = summary_messages(body.get("items"))
        if not (box.ai_mode == "mock" or _explicit_mock()) and not box.api_key:
            return {"ok": True, "text": "Practice mode: add your Lightchain key to use real AI", "called": False}
        hold = None
        if box.mode == "demo" and not (box.ai_mode == "mock" or _explicit_mock()):
            reason, hold = _take_quota(box, member["wallet"], request, "summary")
            if reason:
                detail = quota.cap_detail("summary", reason)
                return {"ok": False, "text": detail["message"], "called": False, "cap": detail["cap"]}
        business_id = member["business_id"]
        wallet = member["wallet"]
        practice = box.ai_mode == "mock" or _explicit_mock()
        models = None if practice else _biz_models(box, business_id)

        def work():
            client = PracticeAI() if practice else _client(box, models, wallet, business_id)
            result = checkedchat.complete(client, "briefing" if practice else "chat", messages, max_tokens=120)
            text = str(result.get("content") or "")
            model = "practice" if practice else str(result.get("model") or "")
            auto = False if practice else bool(result.get("auto"))
            return {
                "ok": True,
                "text": text,
                "model": model,
                "auto": auto,
                "model_label": automodel.label(model, auto) if model and not practice else "",
                "called": True,
                "job_id": str(result.get("job_id") or ""),
                "job_ids": ai_jobs.job_ids_from(result),
                "cost_milli": int(result.get("cost_milli") or 0),
            }

        return {"ai_job": ai_jobs.start(box.db, business_id, "briefing", work, quota=hold, member=member["id"], note=body.get("note") if isinstance(body, dict) else None), "status": "queued"}

    @app.get("/api/anchors")
    def list_anchors(request: Request):
        member = current(request)
        require_terms(member)
        rows = []
        for row in box.db.anchors(member["business_id"]):
            rows.append({
                "bill_id": row["bill_id"],
                "tx_hash": row["tx_hash"],
                "created_at": row["created_at"],
                "checked": bool(row["checked"]),
            })
        practice = []
        for row in box.db.practice_stamps(member["business_id"]):
            practice.append({
                "bill_id": row["bill_id"],
                "fingerprint": row["fingerprint"],
                "created_at": row["created_at"],
            })
        return {"anchors": rows, "practice_stamps": practice}

    def _save_practice_stamp(member, body, bill_id):
        import demopolicy
        if not demopolicy.is_demo(box.mode):
            raise HTTPException(400, "This copy writes the receipt stamp with the wallet.")
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", bill_id):
            raise HTTPException(400, "That bill is not valid.")
        proof = str(body.get("anchor_proof") or "").strip()
        if proof:
            if not anchor.peek_proof(proof, member["business_id"], bill_id, member.get("wallet") or ""):
                raise HTTPException(403, "That receipt proof expired. Enter the payment PIN.")
        else:
            _check_pin(box, member, body.get("payment_pin"))
        if _role(box, member) != "owner" and not box.db.paid_by(member["business_id"], bill_id, member["wallet"]):
            raise HTTPException(403, "Only the owner or the person who paid this bill can save its anchor.")
        for row in box.db.anchors(member["business_id"]):
            if str(row["bill_id"]) == bill_id and str(row["tx_hash"] or ""):
                raise HTTPException(400, "That receipt already has a stamp.")
        paid = box.db.paid_receipt(member["business_id"], bill_id)
        if not paid:
            agent_row = box.db.agent_bill(member["business_id"], bill_id)
            record = box.db.record(member["business_id"], bill_id)
            if agent_row or (record and str(record["kind"]) == "bill"):
                raise HTTPException(400, "That bill is not paid.")
            raise HTTPException(400, "That bill is not on this business.")
        if not box.db.active_wallet(member["business_id"], paid["wallet"]):
            raise HTTPException(400, "That anchor did not come from your wallet.")
        try:
            fields, salt = anchor.open_seal(paid["seal"], bill_id)
            server_hash = anchor.receipt_for_bill(fields, salt, bill_id).hex()
        except anchor.AnchorMismatch as exc:
            raise HTTPException(400, str(exc)) from exc
        if not re.fullmatch(r"[a-f0-9]{64}", server_hash):
            raise HTTPException(400, "That receipt has no stamp.")
        client_hash = str(body.get("receipt_hash") or "").strip().lower()
        if client_hash.startswith("0x"):
            client_hash = client_hash[2:]
        if client_hash and client_hash != server_hash:
            raise HTTPException(400, "That anchor is for a different receipt.")
        agent = box.db.agent_bill(member["business_id"], bill_id)
        if agent:
            stored = str(agent.get("receipt_hash") or "").strip().lower()
            if stored.startswith("0x"):
                stored = stored[2:]
            if stored and stored != server_hash:
                raise HTTPException(400, "That anchor is for a different receipt.")
        try:
            saved = box.db.add_practice_stamp(member["business_id"], bill_id, server_hash)
        except ValueError as exc:
            if str(exc) == "different":
                raise HTTPException(400, "That anchor is for a different receipt.") from exc
            raise HTTPException(400, "That receipt has no stamp.") from exc
        if proof:
            anchor.consume_proof(proof)
        return {
            "ok": True,
            "bill_id": saved["bill_id"],
            "practice_stamp": saved["fingerprint"],
            "created_at": saved["created_at"],
            "checked": True,
        }

    @app.post("/api/anchors")
    def add_anchor(request: Request):
        member = current(request)
        require_terms(member)
        import demopolicy
        body = _json_sync(request)
        bill_id = str(body.get("bill_id") or "")
        tx_hash = str(body.get("tx_hash") or "").strip().lower()
        if body.get("practice") is True and not tx_hash:
            return _save_practice_stamp(member, body, bill_id)
        try:
            demopolicy.require_real_money(box.mode)
        except demopolicy.PolicyError as exc:
            raise HTTPException(400, str(exc)) from exc
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", bill_id):
            raise HTTPException(400, "That bill is not valid.")
        if not re.fullmatch(r"0x[a-f0-9]{64}", tx_hash):
            raise HTTPException(400, "That transaction hash is not valid.")
        proof = str(body.get("anchor_proof") or "").strip()
        if proof:
            if not anchor.peek_proof(proof, member["business_id"], bill_id, member.get("wallet") or ""):
                raise HTTPException(403, "That receipt proof expired. Enter the payment PIN.")
        else:
            _check_pin(box, member, body.get("payment_pin"))
        if _role(box, member) != "owner" and not box.db.paid_by(member["business_id"], bill_id, member["wallet"]):
            raise HTTPException(403, "Only the owner or the person who paid this bill can save its anchor.")
        tx, chain_receipt, scan = agents_a2a.load_lcai_proof(tx_hash)
        paid = box.db.paid_receipt(member["business_id"], bill_id)
        if not paid:
            agent_row = box.db.agent_bill(member["business_id"], bill_id)
            record = box.db.record(member["business_id"], bill_id)
            if agent_row or (record and str(record["kind"]) == "bill"):
                raise HTTPException(400, "That bill is not paid.")
            raise HTTPException(400, "That bill is not on this business.")
        if not box.db.active_wallet(member["business_id"], paid["wallet"]):
            raise HTTPException(400, "That anchor did not come from your wallet.")
        try:
            fields, salt = anchor.open_seal(paid["seal"], bill_id)
            server_hash = anchor.receipt_for_bill(fields, salt, bill_id).hex()
        except anchor.AnchorMismatch as exc:
            raise HTTPException(400, str(exc)) from exc
        agent = box.db.agent_bill(member["business_id"], bill_id)
        if agent:
            stored = str(agent.get("receipt_hash") or "").strip().lower()
            if stored.startswith("0x"):
                stored = stored[2:]
            if stored and stored != server_hash:
                raise HTTPException(400, "That anchor is for a different receipt.")
        try:
            anchor.judge_anchor(tx, chain_receipt, scan, tx_hash, server_hash, paid["wallet"])
        except anchor.AnchorMismatch as exc:
            raise HTTPException(400, str(exc)) from exc
        saved = box.db.add_anchor(member["business_id"], bill_id, tx_hash, checked=1)
        try:
            agents_a2a.on_anchor(box.db, member["business_id"], bill_id, saved["tx_hash"], server_hash)
        except Exception:
            logging.getLogger("server").exception("anchor notice failed")
        if proof:
            anchor.consume_proof(proof)
        return {
            "ok": True,
            "bill_id": saved["bill_id"],
            "tx_hash": saved["tx_hash"],
            "created_at": saved["created_at"],
            "checked": True,
        }

    @app.post("/api/settings/rules")
    def set_rules(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        rules = body.get("rules") or {}
        if not isinstance(rules, dict):
            raise HTTPException(400, "Send JSON.")
        clean = json.loads(json.dumps(DEFAULT_RULES))
        for key, default in DEFAULT_RULES.items():
            incoming = rules.get(key) or {}
            if not isinstance(incoming, dict):
                raise HTTPException(400, "Send JSON.")
            clean[key]["on"] = bool(incoming.get("on", default["on"]))
            if "threshold" in incoming:
                clean[key]["threshold"] = limits.require_whole(
                    incoming.get("threshold"), 0, 10_000, "Enter a whole number.",
                )
            else:
                clean[key]["threshold"] = default["threshold"]
        biz = box.db.business(member["business_id"])
        try:
            old = json.loads(biz["rules_json"])
        except Exception:
            old = {}
        needs_pin = False
        for key, default in DEFAULT_RULES.items():
            prev = old.get(key) or default
            prev_on = bool(prev.get("on", default["on"]))
            prev_threshold = limits.stored_whole(
                prev.get("threshold", default["threshold"]), default["threshold"], 0, 10_000,
            )
            if prev_on and not clean[key]["on"]:
                needs_pin = True
            if prev_threshold != clean[key]["threshold"]:
                needs_pin = True
        try:
            prev_idle = int(old.get("idle_minutes", box.idle_minutes))
        except (TypeError, ValueError):
            prev_idle = box.idle_minutes
        if "idle_minutes" in body:
            idle = choice(body.get("idle_minutes"), 0)
            if idle not in IDLE_CHOICES:
                raise HTTPException(400, "Pick a lock time from the list.")
        else:
            idle = choice(prev_idle, 5)
        if idle != choice(prev_idle, 5):
            needs_pin = True
        stored = dict(clean)
        stored["idle_minutes"] = idle
        for key, value in old.items():
            if key in DEFAULT_RULES or key == "idle_minutes":
                continue
            stored[key] = value
        details_iv = str(body.get("details_iv") or "")
        details_ct = str(body.get("details_ct") or "")
        if needs_pin:
            _check_pin(box, member, body.get("payment_pin"))
            if len(details_iv) < 8 or len(details_ct) < 8:
                raise HTTPException(400, "Encrypted details are required for this change.")
        box.db.update_business(member["business_id"], rules_json=json.dumps(stored))
        if needs_pin:
            box.db.append_activity(member["business_id"], member["wallet"], "rules_change", "", details_iv, details_ct)
        return {"ok": True, "rules": clean, "idle_minutes": idle}

    @app.post("/api/when/read")
    def when_read(request: Request):
        """Show a typed reminder or appointment. This route does not save or pay."""
        member = current(request)
        require_terms(member)
        body = _json_sync(request)
        phrase = body.get("phrase")
        if not isinstance(phrase, str) or not phrase.strip():
            raise HTTPException(400, "Type a date.")
        raw_zone = body.get("zone") if isinstance(body.get("zone"), str) else ""
        if raw_zone.strip():
            try:
                zone_name = clock.require_zone(raw_zone.strip())
            except ValueError:
                raise HTTPException(400, "That time zone is not valid.") from None
        else:
            biz = box.db.business(member["business_id"])
            zone_name = clock.clean_tz(str(biz["briefing_tz"] or "") if biz else "")
        today = clock.today_in_zone(zone_name)
        readings = typedwhen.resolve_phrase(phrase.strip(), today, zone_name)
        return {"readings": readings[:2], "zone": zone_name}

    @app.post("/api/calendar/fetch")
    def calendar_fetch(request: Request):
        member = current(request)
        require_terms(member)
        body = _json_sync(request)
        raw = body.get("url")
        if not isinstance(raw, str) or not raw.strip():
            raise HTTPException(400, "Paste a calendar link.")
        zone = body.get("zone") if isinstance(body.get("zone"), str) else ""
        import demopolicy
        if demopolicy.is_demo(box.mode):
            from demopractice import sample_calendar_events
            try:
                events = sample_calendar_events(zone)
            except calendarfetch.CalendarFetchError as exc:
                raise HTTPException(400, str(exc)) from None
            title = ""
            if events and isinstance(events[0], dict):
                title = str(events[0].get("title") or "")
            box.db.append_activity(member["business_id"], member["wallet"], "calendar_fetch", title[:500], "", "")
            return {"events": events, "practice": True}
        labeled = [("wallet", "fetch:" + member["wallet"].lower(), "fetch")]
        caller = _caller_ip(request)
        if caller:
            labeled.append(("ip", "fetch-net:" + caller, "fetch"))
        label, wait = box.limits.take_labeled(labeled)
        if label == "ip":
            raise HTTPException(
                429,
                "Calendar fetches from this network are used up for now.",
                headers={"Retry-After": str(wait)},
            )
        if label:
            raise HTTPException(
                429,
                "Calendar fetches for this sign-in are used up for now.",
                headers={"Retry-After": str(wait)},
            )
        allow_private = box.mode != "demo" and os.environ.get("CALENDAR_ALLOW_PRIVATE") == "1"
        try:
            text = calendarfetch.fetch_calendar(raw, allow_private=allow_private, mode=box.mode)
            found = calendarfetch.read_for_request(text, zone)
        except calendarfetch.CalendarFetchError as exc:
            raise HTTPException(400, str(exc)) from None
        return {"events": found.events, "note": found.note}

    @app.post("/api/calendar/read")
    def calendar_read(request: Request):
        """Read one calendar file with the same reader as a shared link."""
        member = current(request)
        require_terms(member)
        body = _json_sync(request)
        text = body.get("text")
        if not isinstance(text, str) or not text.strip():
            raise HTTPException(400, "That file is not a calendar.")
        zone = body.get("zone") if isinstance(body.get("zone"), str) else ""
        try:
            found = calendarfetch.read_for_request(text, zone)
        except calendarfetch.CalendarFetchError:
            raise HTTPException(400, "That file is not a calendar.") from None
        return {"events": found.events, "note": found.note}

    @app.post("/api/calendar/ics")
    def calendar_ics(request: Request):
        """Write one calendar file with the same library the reader uses."""
        member = current(request)
        require_terms(member)
        body = _json_sync(request)
        rows = body.get("events")
        if not isinstance(rows, list):
            raise HTTPException(400, "That file is not a calendar.")
        zone = body.get("zone") if isinstance(body.get("zone"), str) else ""
        safe = [row for row in rows if isinstance(row, dict)][:2000]
        return {"ics": calendarfetch.events_ics(safe, zone)}

    def _sync_ready(member: dict, provider: str) -> tuple[dict, list, str]:
        if provider not in calsync.PROVIDERS:
            raise HTTPException(400, "That calendar is not available.")
        biz = box.db.business(member["business_id"])
        raw = _rules_raw(biz)
        refusal = calsync.enable_refusal(provider)
        if refusal or raw.get(f"sync_{provider}") is not True:
            if refusal and raw.get(f"sync_{provider}") is True:
                raw[f"sync_{provider}"] = False
                box.db.update_business(member["business_id"], rules_json=json.dumps(raw))
            raise HTTPException(400, refusal or calsync.OFF)
        token = calsync.open_token_row(box.db.path, box.secret, member["business_id"], provider)
        if not token:
            raise HTTPException(400, calsync.CONNECT)
        picked = calsync.clean_ids(raw.get(f"picked_{provider}"))
        return raw, picked, token

    @app.post("/api/settings/calendar")
    def set_calendar(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        biz = box.db.business(member["business_id"])
        raw = _rules_raw(biz)
        raw["pay_lead_days"] = calendarmath.clamp_lead(body.get("pay_lead_days", raw.get("pay_lead_days", 3)))
        for key, field in (
            ("remind_payby", "payby"),
            ("remind_due", "due"),
            ("remind_overdue", "overdue"),
            ("remind_event", "event"),
        ):
            if field in body:
                raw[key] = body.get(field) is True
            elif key not in raw:
                raw[key] = True
        for provider in calsync.PROVIDERS:
            if provider in body:
                if body.get(provider) is True:
                    refusal = calsync.enable_refusal(provider)
                    if refusal:
                        raise HTTPException(400, refusal)
                raw[f"sync_{provider}"] = body.get(provider) is True
            picked_key = f"picked_{provider}"
            if picked_key in body:
                raw[picked_key] = calsync.clean_ids(body.get(picked_key))
        revoke = str(body.get("revoke") or "")
        if revoke:
            if revoke not in calsync.PROVIDERS:
                raise HTTPException(400, "That calendar is not available.")
            calsync.revoke_token(box.db.path, member["business_id"], revoke)
            raw[f"sync_{revoke}"] = False
            box.db.append_activity(member["business_id"], member["wallet"], "calendar_revoke", revoke, "", "")
        box.db.update_business(member["business_id"], rules_json=json.dumps(raw))
        return {
            "ok": True,
            "pay_lead_days": raw["pay_lead_days"],
            "reminders": _reminder_flags(raw),
            "sync": calsync.public_state(raw, box.db.path, member["business_id"]),
        }

    @app.post("/api/calendar/sync/connect")
    def calendar_sync_connect(request: Request):
        """Store a token from a code. The live exchange stays off until the keys exist."""
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        provider = str(body.get("provider") or "")
        if provider not in calsync.PROVIDERS:
            raise HTTPException(400, "That calendar is not available.")
        refusal = calsync.enable_refusal(provider)
        if refusal:
            raise HTTPException(400, refusal)
        biz = box.db.business(member["business_id"])
        raw = _rules_raw(biz)
        if raw.get(f"sync_{provider}") is not True:
            raise HTTPException(400, calsync.OFF)
        code = str(body.get("code") or "").strip()
        if not code:
            raise HTTPException(400, calsync.OFF)
        try:
            token = calsync.exchange(provider, code)
        except calsync.SyncOff:
            raise HTTPException(400, calsync.OFF) from None
        if not calsync.token_ok(token):
            raise HTTPException(400, calsync.OFF)
        calsync.save_token(box.db.path, box.secret, member["business_id"], provider, token)
        box.db.append_activity(member["business_id"], member["wallet"], "calendar_connect", provider, "", "")
        return {"ok": True, "connected": True}

    @app.post("/api/calendar/sync/list")
    def calendar_sync_list(request: Request):
        """Calendar names the person can pick. Event text is not returned."""
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        provider = str(body.get("provider") or "")
        _raw, picked, token = _sync_ready(member, provider)
        try:
            reply = calsync.pull_remote(provider, token, picked)
        except calsync.SyncOff:
            raise HTTPException(400, calsync.OFF) from None
        return {"calendars": calsync.calendar_choices(reply if isinstance(reply, dict) else {})}

    @app.post("/api/calendar/sync")
    def calendar_sync(request: Request):
        """Merge picked calendars. Only Betty's events and marked events are written back."""
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        provider = str(body.get("provider") or "")
        _raw, picked, token = _sync_ready(member, provider)
        rows = body.get("events")
        if not isinstance(rows, list):
            rows = []
        try:
            reply = calsync.pull_remote(provider, token, picked)
        except calsync.SyncOff:
            raise HTTPException(400, calsync.OFF) from None
        remote = reply.get("events") if isinstance(reply, dict) else []
        result = calsync.apply(rows, remote if isinstance(remote, list) else [], picked)
        box.db.append_activity(member["business_id"], member["wallet"], "calendar_sync", provider, "", "")
        return {"ok": True, "events": result["events"], "write_back": result["write_back"]}

    @app.post("/api/settings/lock")
    def set_lock(request: Request):
        member = current(request)
        require_terms(member)
        body = _json_sync(request)
        biz = box.db.business(member["business_id"])
        _rules, idle_max, _keep = _desk_prefs(box, biz)
        owner = _role(box, member) == "owner"
        if owner and "idle_max" in body:
            new_max = choice(body.get("idle_max"), 0)
            if new_max not in IDLE_CHOICES:
                raise HTTPException(400, "Pick a lock time from the list.")
            if new_max != idle_max:
                _check_pin(box, member, body.get("payment_pin"))
                _store_rules_extra(box, biz, idle_max=new_max)
                idle_max = new_max
                biz = box.db.business(member["business_id"])
        picked = choice(body.get("idle_minutes"), 0)
        if picked not in IDLE_CHOICES or picked > idle_max:
            raise HTTPException(400, "Pick a lock time up to the business max.")
        box.db.update_member(member["id"], idle_minutes=picked)
        stay = body.get("stay") is True
        row = box.db.session_by_id(member["session_id"])
        exp = int(row["expires_at"]) if row else int(time.time())
        issued = ""
        if row:
            signed = float(row["signed_at"] or 0)
            was = bool(row["stay"])
            if stay != was:
                if stay:
                    exp = session_end(time.time(), signed or time.time(), True, box.session_hours, box.stay_hours, box.stay_cap_days)
                else:
                    ordinary = session_end(signed or time.time(), signed or time.time(), False, box.session_hours, box.stay_hours, box.stay_cap_days)
                    exp = min(int(row["expires_at"]), ordinary)
                token, exp = _make_token_until(box.secret, member["wallet"], member["business_id"], exp)
                box.db.set_session_stay(member["session_id"], stay, exp)
                box.db.replace_session_token(member["session_id"], hashlib.sha256(token.encode()).hexdigest(), exp)
                issued = token
            else:
                if not stay:
                    ordinary = session_end(signed or time.time(), signed or time.time(), False, box.session_hours, box.stay_hours, box.stay_cap_days)
                    exp = min(exp, ordinary)
                else:
                    ceiling = session_end(time.time(), signed or time.time(), True, box.session_hours, box.stay_hours, box.stay_cap_days)
                    exp = min(exp, ceiling)
                box.db.set_session_stay(member["session_id"], stay, exp)
        out = {"ok": True, "idle_minutes": picked, "idle_max": idle_max, "stay": stay, "session_exp": exp}
        if issued:
            out["token"] = issued
        return out

    @app.post("/api/settings/awake")
    def set_awake(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        try:
            keep = validate_keep(body)
        except ValueError as exc:
            raise HTTPException(400, f"Check the {exc} field.")
        if box.mode == "demo" and keep["mode"] == "always" and not _is_operator(box, member):
            raise HTTPException(403, "On the demo, only the operator can keep the browser awake all the time.")
        biz = box.db.business(member["business_id"])
        _store_rules_extra(box, biz, keep_awake=keep)
        tick_browser(box)
        box.db.append_activity(member["business_id"], member["wallet"], "awake_set", keep["mode"], "", "")
        return {"ok": True, "keep_awake": keep, "browser": "awake" if box.browser_awake else "asleep"}

    @app.post("/api/settings/contacts")
    def set_contacts_role(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        biz = box.db.business(member["business_id"])
        raw = _rules_raw(biz)
        raw["approver_contacts"] = body.get("on") is True
        box.db.update_business(member["business_id"], rules_json=json.dumps(raw))
        box.db.append_activity(
            member["business_id"], member["wallet"], "contacts_role",
            "on" if raw["approver_contacts"] else "off", "", "",
        )
        return {"ok": True, "approver_contacts": raw["approver_contacts"]}

    @app.post("/api/contacts/export")
    def export_contacts(request: Request):
        member = current(request)
        require_terms(member)
        _can_write(box, member, "contact", False)
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        box.db.append_activity(member["business_id"], member["wallet"], "contact_export", "", "", "")
        return {"ok": True}

    @app.get("/api/browser")
    def browser_status(request: Request):
        member = current(request)
        require_terms(member)
        return {"status": "awake" if box.browser_awake else "asleep"}

    @app.get("/api/autoapprove")
    def list_autoapprove(request: Request):
        member = current(request)
        require_terms(member)
        return {"rules": [_auto_out(row) for row in box.db.auto_rules(member["business_id"])]}

    @app.post("/api/autoapprove")
    def set_autoapprove(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        vendor_id = str(body.get("vendor_id") or "")
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", vendor_id):
            raise HTTPException(400, "That vendor is not valid.")
        if body.get("on") is False:
            rule = box.db.auto_rule(member["business_id"], vendor_id)
            if rule:
                box.db.set_auto_active(member["business_id"], rule["id"], 0)
                box.db.append_activity(
                    member["business_id"], member["wallet"], "autoapprove_off", vendor_id, "", "", str(rule["max_cents"]),
                )
            return {"ok": True, "on": False}
        max_cents = limits.require_whole(body.get("max_cents"), 1, 100_000_000, "Enter a max amount.")
        lead = limits.require_whole(body.get("lead_days", 1), 0, 5, "Pick 0 to 5 days before the due date.")
        raw_fp = str(body.get("payment_fingerprint") or "").strip().lower()
        if re.fullmatch(r"[0-9a-f]{64}", raw_fp):
            digest = raw_fp
        else:
            digest = fingerprint(body.get("pay_site"), body.get("account_number"), body.get("payee"))
        rule_id = box.db.save_auto_rule(
            member["business_id"], vendor_id, max_cents, lead, digest, member["wallet"],
        )
        box.db.append_activity(
            member["business_id"], member["wallet"], "autoapprove_set", vendor_id, "", "", str(max_cents),
        )
        return {"ok": True, "on": True, "id": rule_id, "max_cents": max_cents, "lead_days": lead}

    @app.post("/api/bills/{rec_id}/auto")
    def apply_autoapprove(request: Request, rec_id: str):
        member = current(request)
        require_terms(member)
        _vault_payer(box, member)
        existing = box.db.record(member["business_id"], rec_id)
        if existing and existing["kind"] == "po_draft":
            raise HTTPException(400, DRAFT_PAY_TEXT)
        if not existing or existing["kind"] != "bill":
            raise HTTPException(404, "Bill not found.")
        _refuse_draft(box, member["business_id"], rec_id)
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        stored_terms = box.db.bill_terms(member["business_id"], rec_id)
        if not stored_terms or int(stored_terms["rev"]) != int(existing["rev"]):
            return {"applied": False, "reason": "terms"}
        _open_structural_alerts(box, member, rec_id)
        vendor_id = _alert_token(stored_terms["vendor_id"])
        if not vendor_id:
            return {"applied": False, "reason": "vendor"}
        rule = box.db.auto_rule(member["business_id"], vendor_id)
        reason = _auto_block(box, member, rule, stored_terms, rec_id)
        if reason:
            return {"applied": False, "reason": reason}
        try:
            sealed = payrun.seal_terms(stored_terms["amount_cents"], stored_terms["terms_digest"])
        except (TypeError, ValueError, KeyError):
            return {"applied": False, "reason": "terms"}
        promise = payrun.promise_text(sealed)
        stored = payrun.current_promise(box.db, member["business_id"], rec_id)
        if stored is None or (stored and stored != promise):
            return {"applied": False, "reason": "terms"}
        rev = int(existing["rev"])
        box.db.append_activity(
            member["business_id"],
            f"Approved by rule {rule['id']}, run by {member['wallet']}",
            "bill_approve", rec_id, "", "", str(rev), promise,
        )
        box.db.mark_auto_applied(rule["id"])
        biz = box.db.business(member["business_id"])
        zone = str(biz["briefing_tz"] or "") if biz else ""
        due = ready_epoch(str(stored_terms["due_date"] or ""), int(rule["lead_days"]), zone)
        if due is not None:
            box.db.set_ready_reminder(member["business_id"], rule["set_by"], rec_id, due)
        return {"applied": True, "rev": rev, "updated_at": existing["updated_at"], "rule_id": rule["id"]}

    def _autopay_spec(member: dict, body: dict, intent: str, ip: str = "") -> dict:
        attached = _attach_login(member, body, body.get("vendor_site") or "")
        business_id = member["business_id"]
        vendor_id = _alert_token(body.get("vendor_id"))
        bills = []
        not_checked = []
        for item in (body.get("bills") or [])[:40]:
            if not isinstance(item, dict):
                continue
            bill_id = str(item.get("id") or "")
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", bill_id):
                continue
            loaded = runspec.load_run_spec(box.db, business_id, bill_id, intent)
            if not (loaded.get("has_terms") or loaded.get("agent")):
                not_checked.append({
                    "id": bill_id,
                    "status": "not checked",
                    "reason": "This bill has no stored amount.",
                    "what_to_do": "Open the bill and save the amount, then check this vendor again.",
                })
                continue
            try:
                cents = int(loaded.get("amount_cents"))
            except (TypeError, ValueError):
                raise HTTPException(400, "This bill has no amount.")
            if cents < 0:
                raise HTTPException(400, "This bill has no amount.")
            raw_max = item.get("max_cents", None)
            bill_cap = -1
            if raw_max is not None and not isinstance(raw_max, bool):
                try:
                    bill_cap = int(raw_max)
                except (TypeError, ValueError):
                    bill_cap = -1
            if bill_cap < 0:
                bill_cap = -1
            bill_vendor = _alert_token(loaded.get("vendor_id")) or vendor_id
            invoice = loaded.get("invoice_number") or item.get("invoice_number") or ""
            bills.append({
                "id": bill_id,
                "invoice_number": str(invoice)[:40],
                "amount_cents": cents,
                "due_date": str(loaded.get("due_date") or "")[:10],
                "payee": " ".join(str(item.get("payee") or "").split())[:120],
                "vendor_id": bill_vendor,
                "amount_off": _amount_is_off(box, business_id, bill_vendor, bill_id, cents),
                "max_cents": bill_cap,
            })
        rule = box.db.auto_rule(business_id, vendor_id) if vendor_id else None
        if rule is not None:
            try:
                cap = int(rule["max_cents"])
            except (TypeError, ValueError, KeyError):
                cap = -1
            for bill in bills:
                bill["max_cents"] = cap
        else:
            try:
                cap = int(body.get("max_cents"))
            except (TypeError, ValueError):
                cap = -1
            if isinstance(body.get("max_cents"), bool):
                cap = -1
        bill_id = vendor_id if intent != "autopay_check" else "autopay-check"
        biz = box.db.business(business_id)
        zone = (str(biz["briefing_tz"] or "") if biz else "") or CAP_ZONE
        today = clock.today_in_zone(zone).isoformat()
        login_id = _login_id(body.get("login_id"))
        return {
            "intent": intent,
            "business_id": business_id,
            "wallet": member["wallet"],
            "role": _role(box, member),
            "mode": box.mode,
            "day": clock.today_in_zone(CAP_ZONE).isoformat(),
            "bill_id": bill_id,
            "vendor_id": vendor_id,
            "vendor_site": str(body.get("vendor_site") or "").strip(),
            "sign_in_hosts": runspec.sign_in_hosts_for(box.db, business_id, vendor_id, login_id),
            "username": attached["username"],
            "password": attached["password"],
            "login_id": attached["login_id"],
            "login_host": attached["login_host"],
            "login_url": _saved_login_url(box, member["business_id"], body),
            **_policy_flags(box, member["business_id"], body.get("vendor_site")),
            "policy_for_host": lambda raw, bid=member["business_id"]: _policy_flags(box, bid, raw),
            **_browser_choice(box, body),
            "bills": bills,
            "not_checked": not_checked,
            "max_cents": cap,
            "today": today,
            "zone": zone,
            "seed_day": _request_seed_day(body),
            "browser_url": box.browser_url,
            "browser_token": box.browser_token,
            "timeout": box.browser_timeout,
            "sample_host": box.sample_host,
            "max_runs": box.max_runs,
            "browser_cap": box.browser_cap,
            "confirm_wait": box.confirm_wait,
            "demo_pay_cap": box.demo_pay_cap,
            "ai_budget": _budget_kind(box, member["wallet"]),
            "tester_job_cap": _cap_value(box, "tester_job_cap"),
            "client_factory": lambda bid=member["business_id"], w=member["wallet"]: _tracked_client(box, bid, w),
            "reserve_pay": lambda w=member["wallet"], caller=ip: gateway.take(box, w, "pay", caller),
        }

    @app.post("/api/autopay/setup")
    def autopay_setup(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        intent = "autopay_off" if body.get("on") is False else "autopay_on"
        if str(body.get("browser_mode") or "") != "chrome":
            _refuse_down_browser(box)
        try:
            spec = _autopay_spec(member, body, intent, _caller_ip(request))
        except runspec.SpecMiss as exc:
            raise HTTPException(404, exc.message) from None
        spec.pop("not_checked", None)
        try:
            return payrun.launch(box.db, spec)
        except payrun.PayError as exc:
            raise HTTPException(exc.status, exc.http_detail()) from None

    @app.post("/api/autopay/check")
    def autopay_check(request: Request):
        member = current(request)
        require_terms(member)
        _require_switch(box, member, "pay")
        _vault_payer(box, member)
        body = _json_sync(request)
        if str(body.get("browser_mode") or "") != "chrome":
            _refuse_down_browser(box)
        try:
            spec = _autopay_spec(member, body, "autopay_check", _caller_ip(request))
        except runspec.SpecMiss as exc:
            raise HTTPException(404, exc.message) from None
        not_checked = list(spec.pop("not_checked", []) or [])
        vendor_id = spec.get("vendor_id") or ""
        if not spec.get("bills") and not_checked:
            return {
                "vendors": [{"vendor_id": vendor_id, "status": "checked"}],
                "not_checked": not_checked,
            }
        if spec.get("browser_mode") != "chrome" and not (
            str(spec.get("username") or "").strip() and str(spec.get("password") or "").strip()
        ):
            skipped = {"vendors": [{"vendor_id": vendor_id, "status": "skipped: no login"}]}
            if not_checked:
                skipped["not_checked"] = not_checked
            return skipped
        try:
            view = payrun.launch(box.db, spec)
        except payrun.PayError as exc:
            raise HTTPException(exc.status, exc.http_detail()) from None
        if isinstance(view, dict):
            view = dict(view)
            view["vendors"] = [{"vendor_id": vendor_id, "status": "queued"}]
            if not_checked:
                view["not_checked"] = not_checked
        return view

    @app.post("/api/autopay/remind")
    def autopay_remind(request: Request):
        member = current(request)
        require_terms(member)
        _require_switch(box, member, "pay")
        body = _json_sync(request)
        saved = 0
        vendor_id = str(body.get("vendor_id") or "")
        if not re.fullmatch(r"[A-Za-z0-9_-]{0,80}", vendor_id):
            raise HTTPException(400, "That vendor is not valid.")
        biz = box.db.business(member["business_id"])
        zone = str(biz["briefing_tz"] or "") if biz else ""
        for due in (body.get("dues") or [])[:30]:
            text = str(due or "")
            try:
                day = date.fromisoformat(text)
            except ValueError:
                raise reqmodels.BadField("dues")
            if day.isoformat() != text:
                raise reqmodels.BadField("dues")
            stamp = ready_epoch(text, 0, zone)
            if stamp is None:
                raise reqmodels.BadField("dues")
            notice = f"{vendor_id}:{str(due)[:10]}" if vendor_id else str(due)[:10]
            box.db.set_notice(member["business_id"], member["wallet"], notice, stamp, "autopay")
            saved += 1
        return {"ok": True, "saved": saved}

    @app.post("/api/settings/models")
    def set_models(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        chosen = {}
        for job in ("pay", "read", "review", "chat"):
            value = str((body.get("models") or {}).get(job) or box.models[job]).strip()
            if not value or len(value) > 80:
                raise HTTPException(400, "Pick a model.")
            if automodel.is_auto(value):
                chosen[job] = "auto"
                continue
            chosen[job] = value
        biz = box.db.business(member["business_id"])
        allowed = set(box.pay_tested) | set(_unlocked_list(biz))
        if chosen["pay"] != "auto" and chosen["pay"] not in allowed:
            raise HTTPException(400, "Not tested for paying yet")
        box.db.update_business(
            member["business_id"],
            model_pay=chosen["pay"], model_read=chosen["read"],
            model_review=chosen["review"], model_chat=chosen["chat"],
        )
        box.db.append_activity(member["business_id"], member["wallet"], "model_change", chosen["pay"], "", "")
        return {"ok": True, "models": chosen}

    @app.post("/api/demo/reset")
    def demo_reset(request: Request):
        member = current(request)
        require_terms(member)
        if box.mode != "demo":
            raise HTTPException(403, "Demo mode only.")
        require_owner(member)
        body = _json_sync(request)
        fresh = box.db.member_by_id(member["id"])
        locked = bool(fresh["pay_hard_lock"]) or (
            fresh["pay_locked_until"] and fresh["pay_locked_until"] > time.time()
        )
        if locked:
            _require_demo_reset_signature(fresh, body)
            box.db.reset_demo_business(member["business_id"], keep_pin_lock=True)
        else:
            _check_pin(box, member, body.get("payment_pin"))
            box.db.reset_demo_business(member["business_id"])
        reset_bills(member["business_id"])
        box.db.append_activity(member["business_id"], member["wallet"], "demo_reset", "", "", "")
        return {"ok": True}

    @app.get("/api/settings/demo-caps")
    def demo_caps(request: Request):
        member = current(request)
        require_terms(member)
        _require_cap_owner(box, member)
        return _demo_caps_view(box, member["wallet"])

    @app.post("/api/settings/demo-caps")
    def set_demo_caps(request: Request):
        member = current(request)
        require_terms(member)
        _require_cap_owner(box, member)
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        changed = _apply_demo_caps(box, member, body)
        return {"ok": True, "changed": changed, **_demo_caps_view(box, member["wallet"])}

    @app.post("/api/demo/preview")
    def preview(request: Request):
        if box.mode != "demo":
            raise HTTPException(404, "Not found")
        member = current(request)
        if member["role"] != "owner":
            raise HTTPException(403, "Owner only")
        body = _json_sync(request)
        role = body.get("role")
        if role == "owner":
            box.db.set_preview(member["session_id"], None)
        elif role == "approver":
            box.db.set_preview(member["session_id"], "approver")
        else:
            raise HTTPException(400, "Pick Owner or Approver.")
        return {"ok": True, "role": role}

    @app.get("/api/admin/usage")
    def admin_usage(request: Request):
        member = current(request)
        require_terms(member)
        if not box.owner_wallet or member["wallet"].lower() != box.owner_wallet:
            raise HTTPException(403, "Owner only")
        milli, jobs = box.db.lcai_snapshot(utc_day())
        tester_milli, tester_jobs = box.db.lcai_snapshot(utc_day(), "tester_lcai")
        return {
            "jobs": jobs + tester_jobs,
            "lcai": round((milli + tester_milli) / 1000, 3),
            "cap": _cap_value(box, "public_lcai_cap"),
        }

    @app.get("/api/lightchain/models")
    def lc_models(request: Request):
        member = current(request)
        require_owner(member)
        checks = _check_badges(box, member["business_id"])
        if _explicit_mock():
            return {"ok": False, "message": "Practice mode: add your Lightchain key to use real AI", "models": [], "defaults": box.models, "pay_tested": box.pay_tested, "checks": checks}
        if not box.api_key:
            return {"ok": False, "message": "Couldn't load the live model list", "models": [], "defaults": box.models, "pay_tested": box.pay_tested, "checks": checks}
        now = time.time()
        if box.model_cache and now - box.model_cache_at < 3600:
            return {"ok": True, "models": box.model_cache, "defaults": box.models, "pay_tested": box.pay_tested, "checks": checks}
        try:
            client = _client(box)
            rows = client.models_list()
        except LightchainError:
            return {"ok": False, "message": "Couldn't load the live model list", "models": [], "defaults": box.models, "pay_tested": box.pay_tested, "checks": checks}
        box.model_cache = rows
        box.model_cache_at = now
        account = getattr(client, "last_account", None)
        if isinstance(account, dict):
            box.account_cache = account
        return {"ok": True, "models": rows, "defaults": box.models, "pay_tested": box.pay_tested, "checks": checks}

    @app.post("/api/lightchain/model-check")
    def model_check(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        if box.mode == "demo" and member["wallet"].lower() != box.owner_wallet:
            raise HTTPException(403, "Only the demo owner can run this check.")
        body = _json_sync(request)
        model = str(body.get("model") or "").strip()
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}", model):
            raise HTTPException(400, "Pick a model.")
        if _explicit_mock():
            return {"ok": False, "message": "Practice mode: add your Lightchain key to use real AI", "status": "not checked"}
        if not box.api_key:
            return {"ok": False, "message": "No Lightchain key set yet. Add LIGHTCHAIN_API_KEY to your .env", "status": "not checked"}
        hold = None
        if box.mode == "demo":
            reason, hold = _take_quota(box, member["wallet"], request, "model")
            if reason:
                raise HTTPException(429, quota.cap_detail("model", reason))
        chosen = {job: model for job in ("pay", "read", "review", "chat")}
        business_id = member["business_id"]
        wallet = member["wallet"]
        # A listed model with no table fee needs the live list before the estimate.
        import lightchain
        warm = box.model_cache and time.time() - float(box.model_cache_at or 0) < 3600
        listed = False
        if warm and isinstance(box.model_cache, list):
            for row in box.model_cache:
                name = row.get("id") if isinstance(row, dict) else row
                if str(name or "") == model:
                    listed = True
                    break
        if model not in lightchain.FEE_MILLI and not listed:
            try:
                rows = _client(box).models_list()
            except lightchain.LightchainError:
                rows = None
            if isinstance(rows, list):
                box.model_cache = rows
                box.model_cache_at = time.time()

        def work():
            try:
                result = checkedchat.complete(_client(box, chosen, wallet, business_id), "chat", [
                    {"role": "user", "content": "Reply with the JSON object {\"ok\":true} and nothing else."},
                ], max_tokens=64, require_json=False)
            except LightchainError as exc:
                return {"ok": False, "message": exc.message, "status": "not checked", "job_id": exc.job_id or "", "cost_milli": int(exc.cost_milli or 0)}
            status = check_status(result.get("parsed"))
            job_id = str(result.get("job_id") or "")[:80]
            _save_check(box, business_id, model, status, job_id)
            box.db.append_activity(business_id, wallet, "model_check", model, "", "")
            return {
                "ok": status == "works",
                "delivered": True,
                "status": status,
                "model": model,
                "job_id": job_id,
                "cost_milli": int(result.get("cost_milli") or 0),
            }

        return {"ai_job": ai_jobs.start(box.db, business_id, "model-check", work, quota=hold, member=member["id"], note=body.get("note") if isinstance(body, dict) else None), "status": "queued"}

    @app.get("/api/ai/budget")
    def ai_budget(request: Request):
        member = current(request)
        require_terms(member)
        return _budget_view(box, member, write_alert=True)

    @app.post("/api/settings/ai-budget")
    def set_ai_budget(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        milli = _lcai_milli(body.get("budget"))
        box.db.update_business(member["business_id"], ai_budget_milli=milli)
        box.db.append_activity(member["business_id"], member["wallet"], "ai_budget", str(milli), "", "")
        return {"ok": True, "budget_lcai": round(milli / 1000, 3)}

    @app.post("/api/lightchain/test")
    def lc_test(request: Request):
        member = current(request)
        require_owner(member)
        if _explicit_mock():
            return {"ok": False, "message": "Practice mode: add your Lightchain key to use real AI"}
        if box.mode == "demo" and member["wallet"] not in box.demo_admins:
            raise HTTPException(403, "Only a listed demo admin can run this test.")
        if not box.api_key:
            return {"ok": False, "message": "No Lightchain key set yet. Add LIGHTCHAIN_API_KEY to your .env"}
        hold = None
        if box.mode == "demo":
            reason, hold = _take_quota(box, member["wallet"], request, "key")
            if reason:
                raise HTTPException(429, quota.cap_detail("key", reason))
        business_id = member["business_id"]
        wallet = member["wallet"]

        def work():
            try:
                result = checkedchat.complete(_client(box, None, wallet, business_id), "chat", [{
                    "role": "user",
                    "content": "Reply with the JSON object {\"ok\":true} and nothing else.",
                }], max_tokens=64, require_json=True)
            except LightchainError as exc:
                return {"ok": False, "message": exc.message, "job_id": exc.job_id or "", "cost_milli": int(exc.cost_milli or 0)}
            return {
                "ok": True,
                "model": result["model"],
                "seconds": result["seconds"],
                "job_id": result["job_id"],
                "cost_milli": int(result.get("cost_milli") or 0),
            }

        sent = _json_optional_sync(request)
        return {"ai_job": ai_jobs.start(box.db, business_id, "key-test", work, quota=hold, member=member["id"], note=sent.get("note") if isinstance(sent, dict) else None), "status": "queued"}

    @app.get("/api/push/public-key")
    def push_public():
        _ensure_vapid(box)
        return {"public_key": box.vapid_public or ""}

    @app.post("/api/push/subscribe")
    def push_sub(request: Request):
        member = current(request)
        require_terms(member)
        body = _json_sync(request)
        endpoint = str(body.get("endpoint") or "")
        keys = body.get("keys") or {}
        if not _push_endpoint(endpoint) or not keys.get("p256dh") or not keys.get("auth"):
            raise HTTPException(400, "That push service is not a browser notification service.")
        box.db.save_push(member["business_id"], member["wallet"], endpoint, keys["p256dh"], keys["auth"])
        return {"ok": True}

    @app.post("/api/reminders")
    def reminders(request: Request):
        member = current(request)
        require_terms(member)
        body = _json_sync(request)
        raw = body.get("items") if isinstance(body.get("items"), list) else (body.get("epochs") or [])
        cleaned = remindplan.clean_items(raw, remindplan.clock())
        box.db.replace_reminders(member["business_id"], member["wallet"], cleaned)
        return {"ok": True, "saved": len(cleaned)}

    def _attach_login(member: dict, body: dict, page: str) -> dict:
        """Copy a typed secret only when the page host is the login's stored host or a pinned host.

        Demo keeps no login row. The sample biller is the stored host for every demo login.
        """
        login = body.get("login") if isinstance(body.get("login"), dict) else {}
        username = str(login.get("username") or "")
        password = str(login.get("password") or "")
        login_id = _login_id(body.get("login_id"))
        pinned = runspec.sign_in_hosts_for(
            box.db, member["business_id"], str(body.get("vendor_id") or ""), login_id,
        )
        if box.mode == "demo":
            stored = box.sample_host or ""
            if not credential_host(page, stored, pinned):
                username = ""
                password = ""
            return {"username": username, "password": password, "login_id": login_id, "login_host": stored}
        stored = ""
        if login_id:
            row = box.db.login_policy(member["business_id"], login_id)
            stored = _site_host(row.get("host")) if row else ""
            if not credential_host(page, stored, pinned):
                username = ""
                password = ""
        return {"username": username, "password": password, "login_id": login_id, "login_host": stored}

    def _form_login(member: dict, body: dict) -> dict:
        login = body.get("login") if isinstance(body.get("login"), dict) else {}
        username = str(login.get("username") or "")
        password = str(login.get("password") or "")
        if box.mode == "demo":
            return {"username": username, "password": password}
        login_id = _login_id(body.get("login_id"))
        if (username or password) and not login_id:
            raise HTTPException(400, "Send the saved login, not a password.")
        if not login_id:
            return {"username": "", "password": ""}
        row = box.db.login_policy(member["business_id"], login_id)
        if not row:
            raise HTTPException(400, "That login is not on this company.")
        pinned = runspec.sign_in_hosts_for(
            box.db, member["business_id"], str(body.get("vendor_id") or ""), login_id,
        )
        if not credential_host(_site_host(body.get("url")), _site_host(row.get("host")), pinned):
            raise HTTPException(403, "That login is for a different site.")
        return {"username": username, "password": password}

    def _run_spec(member: dict, body: dict, ip: str = "") -> dict:
        biz = box.db.business(member["business_id"])
        zone = (str(biz["briefing_tz"] or "") if biz else "") or CAP_ZONE
        business_id = member["business_id"]
        wallet = member["wallet"]
        attached = _attach_login(member, body, body.get("vendor_site") or "")
        bill_id = str(body.get("bill_id") or "")
        _refuse_draft(box, member["business_id"], bill_id)
        _open_structural_alerts(box, member, bill_id)
        try:
            loaded = runspec.load_run_spec(box.db, business_id, bill_id, "pay")
            bill_known = True
        except runspec.SpecMiss:
            loaded = {}
            bill_known = False
        stored = box.db.bill_terms(business_id, bill_id) if bill_id and bill_known else None
        if stored:
            bill_id = str(stored["bill_id"] or bill_id)
        if loaded.get("has_terms") or loaded.get("agent"):
            vendor_id = _alert_token(loaded.get("vendor_id"))
            amount_cents = loaded.get("amount_cents")
        else:
            vendor_id = _alert_token(stored["vendor_id"]) if stored else ""
            amount_cents = body.get("amount_cents")
        digest = str(body.get("terms_digest") or "")
        if not digest:
            digest = str(loaded.get("terms_digest") or "")
        invoice = body.get("invoice_number") or loaded.get("invoice_number") or ""
        confirm_paid = str(body.get("confirm_paid") or "").strip()
        pin_ok = False
        if confirm_paid:
            _check_pin(box, member, body.get("payment_pin"))
            pin_ok = _role(box, member) == "owner"
        spec_role, spec_cap = _pay_spec_role(box, member, biz)
        return {
            "business_id": business_id,
            "wallet": wallet,
            "role": spec_role,
            "mode": box.mode,
            "day": clock.today_in_zone(CAP_ZONE).isoformat(),
            "today": clock.today_in_zone(zone).isoformat(),
            "zone": zone,
            "seed_day": _request_seed_day(body),
            "limit_cents": int(biz["spending_limit_cents"]),
            "approver_limit_cents": spec_cap,
            "two_approval_cents": int(biz["two_approval_cents"]),
            "bill_id": bill_id,
            "invoice_number": invoice,
            "amount_cents": amount_cents,
            "payee": body.get("payee") or "",
            "terms_digest": digest,
            "payment_method": " ".join(str(body.get("payment_method") or "").split())[:120],
            "vendor_site": body.get("vendor_site") or "",
            "sign_in_hosts": runspec.sign_in_hosts_for(
                box.db, business_id, vendor_id, _login_id(body.get("login_id")),
            ),
            "bill_status": body.get("status") or "",
            "vendor_id": vendor_id,
            "bill_known": bill_known,
            "confirm_paid": confirm_paid,
            "pin_ok": pin_ok,
            "site_checks": box.db.site_checks(business_id, vendor_id),
            "critical_open": False,
            "bill_alerts": [],
            "server_alerts": _security_blocks(box, business_id, vendor_id, bill_id),
            "username": attached["username"],
            "password": attached["password"],
            "login_id": attached["login_id"],
            "login_host": attached["login_host"],
            "login_url": _saved_login_url(box, business_id, body),
            **_browser_choice(box, body),
            "contact": contacts.clean_contact(body.get("contact")),
            "policy": policytext.clean_policy(body.get("policy")),
            **_policy_flags(box, business_id, body.get("vendor_site")),
            "policy_for_host": lambda raw, bid=business_id: _policy_flags(box, bid, raw),
            "browser_url": box.browser_url,
            "browser_token": box.browser_token,
            "timeout": box.browser_timeout,
            "sample_host": box.sample_host,
            "sample_origin": box.sample_origin,
            "max_runs": box.max_runs,
            "browser_cap": box.browser_cap,
            "confirm_wait": box.confirm_wait,
            "demo_pay_cap": box.demo_pay_cap,
            "ai_budget": _budget_kind(box, wallet),
            "tester_job_cap": _cap_value(box, "tester_job_cap"),
            "ai_mode": box.ai_mode,
            "client_factory": lambda bid=business_id, w=wallet: _tracked_client(box, bid, w),
            "reserve_pay": lambda w=wallet, caller=ip: gateway.take(box, w, "pay", caller),
            "push": lambda b=business_id, w=wallet: _push(box, b, w, "Enter the code the site just sent", "pay"),
            "on_event": lambda kind, bill, run, b=business_id: _betty_event(box, b, kind, bill, run),
        }

    def _form_spec(member: dict, body: dict) -> dict:
        profile = body.get("profile") if isinstance(body.get("profile"), dict) else {}
        vendor = body.get("vendor") if isinstance(body.get("vendor"), dict) else {}
        last4 = "".join(ch for ch in str(profile.get("tax_last4") or "") if ch.isdigit())[-4:]
        return {
            "business_id": member["business_id"],
            "wallet": member["wallet"],
            "mode": box.mode,
            "url": str(body.get("url") or "").strip(),
            "purpose": str(body.get("purpose") or "")[:200],
            "profile": {
                "name": str(profile.get("name") or "")[:200],
                "address": str(profile.get("address") or "")[:300],
                "phone": str(profile.get("phone") or "")[:40],
                "email": str(profile.get("email") or "")[:200],
                "w9": str(profile.get("w9") or "")[:20],
                "tax_last4": last4,
            },
            "vendor": {
                "name": str(vendor.get("name") or "")[:200],
                "w9": str(vendor.get("w9") or "")[:20],
            },
            "username": "",
            "password": "",
            "browser_url": box.browser_url,
            "browser_token": box.browser_token,
            "sample_host": box.sample_host,
            "client": _tracked_client(box, member["business_id"], member["wallet"]),
        }

    @app.post("/api/forms/start")
    def form_start(request: Request):
        member = current(request)
        require_terms(member)
        if _role(box, member) not in {"owner", "approver"}:
            raise HTTPException(403, "Not allowed")
        body = _json_sync(request)
        spec = _form_spec(member, body)
        spec.update(_form_login(member, body))
        try:
            forms.reject_before_open(spec)
        except forms.FormError as exc:
            raise HTTPException(exc.status, exc.message) from None
        hold = None
        if box.mode == "demo":
            reason, hold = _take_quota(box, member["wallet"], request, "form")
            if reason:
                raise HTTPException(429, quota.cap_detail("form", reason))
        form_job = box.db.create_ai_job(member["business_id"], "form", quota=hold)["id"] if hold else ""

        def _form_done(view, job=form_job):
            if not job:
                return
            kept = str((view or {}).get("status") or "") in {"needs_you", "confirm"}
            box.db.finish_ai_job(
                job,
                "done" if kept else "failed",
                {"ok": kept, "text": str((view or {}).get("message") or "")[:200], "delivered": kept},
                "",
                "",
                0,
                keep_quota=kept,
            )

        spec["on_done"] = _form_done
        spec["on_block"] = lambda exc, who=member: _log_step_blocked(box, who, exc)
        try:
            return forms.start(spec)
        except forms.FormError as exc:
            if form_job:
                box.db.finish_ai_job(form_job, "failed", {"ok": False, "text": exc.message, "delivered": False}, "", "", 0, keep_quota=False)
            _log_step_blocked(box, member, exc)
            raise HTTPException(exc.status, exc.message) from None
        except Exception:
            if form_job:
                box.db.finish_ai_job(form_job, "failed", {"ok": False, "text": "The form fill stopped.", "delivered": False}, "", "", 0, keep_quota=False)
            raise

    @app.get("/api/forms/open")
    def form_open(request: Request):
        member = current(request)
        require_terms(member)
        return forms.open_for(member["business_id"])

    @app.get("/api/forms/{form_id}")
    def form_get(request: Request, form_id: str):
        member = current(request)
        require_terms(member)
        try:
            return forms.fetch(member["business_id"], form_id)
        except forms.FormError as exc:
            raise HTTPException(exc.status, exc.message) from None

    @app.post("/api/forms/{form_id}/answers")
    def form_answers(request: Request, form_id: str):
        member = current(request)
        require_terms(member)
        body = _json_sync(request)
        try:
            return forms.answer(member["business_id"], form_id, body.get("values") or [])
        except forms.FormError as exc:
            _log_step_blocked(box, member, exc)
            raise HTTPException(exc.status, exc.message) from None

    @app.post("/api/forms/{form_id}/submit")
    def form_submit(request: Request, form_id: str):
        member = current(request)
        require_terms(member)
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        def _note(view, who=member):
            if str((view or {}).get("status") or "") != "submitted":
                return
            box.db.append_activity(
                who["business_id"], who["wallet"], "form_submit", str((view or {}).get("host") or ""), "", "",
            )

        try:
            result = forms.submit(member["business_id"], form_id, body.get("fields") or [], on_done=_note)
        except forms.FormError as exc:
            _log_step_blocked(box, member, exc)
            raise HTTPException(exc.status, exc.message) from None
        return result

    @app.post("/api/forms/{form_id}/cancel")
    def form_cancel(request: Request, form_id: str):
        member = current(request)
        require_terms(member)
        try:
            return forms.cancel(member["business_id"], form_id)
        except forms.FormError as exc:
            raise HTTPException(exc.status, exc.message) from None

    @app.get("/api/logins/policy")
    def login_policies(request: Request):
        member = current(request)
        require_terms(member)
        rows = []
        for row in box.db.login_policies(member["business_id"]):
            rows.append({
                "login_id": row["login_id"],
                "host": row["host"],
                "kind": row["kind"],
                "pay_allowed": int(row["pay_allowed"] or 0),
            })
        hosts = []
        for row in box.db.signin_host_rows(member["business_id"]):
            hosts.append({
                "subject_kind": row["subject_kind"],
                "subject_id": row["subject_id"],
                "host": row["host"],
            })
        return {"policies": rows, "sign_in_hosts": hosts}

    @app.post("/api/logins/{login_id}/policy")
    def save_login_policy(request: Request, login_id: str):
        member = current(request)
        require_terms(member)
        require_owner(member)
        login_id = _login_id(login_id)
        if not login_id:
            raise HTTPException(400, "That login is not valid.")
        body = _json_sync(request)
        added = str(body.get("sign_in_host") or "").strip()
        removed = str(body.get("remove_host") or "").strip()
        if added or removed:
            _check_pin(box, member, body.get("payment_pin"))
            vendor_id = _login_id(body.get("vendor_id"))
            subject_kind = "vendor" if vendor_id else "login"
            subject_id = vendor_id or login_id
            if added:
                host = clean_sign_in_host(added)
                if not host:
                    raise HTTPException(400, "Use a https host name, like login.vendor.example.")
                box.db.add_signin_host(member["business_id"], subject_kind, subject_id, host)
            if removed:
                host = clean_sign_in_host(removed)
                if not host:
                    raise HTTPException(400, "Use a https host name, like login.vendor.example.")
                box.db.remove_signin_host(member["business_id"], subject_kind, subject_id, host)
            box.db.append_activity(member["business_id"], member["wallet"], "signin_host", subject_id, "", "")
            return {
                "ok": True,
                "sign_in_hosts": box.db.list_signin_hosts(member["business_id"], subject_kind, subject_id),
            }
        raw_kind = str(body.get("kind") or "")
        kind = raw_kind if raw_kind in {"bank", "vendor"} else ""
        host = _site_host(body.get("host") or body.get("url"))
        page = https_page(body.get("url") or body.get("host"))
        if page and page_host(page) != host.lower():
            page = ""
        existing = box.db.login_policy(member["business_id"], login_id)
        if existing and str(existing["kind"] or "") != kind:
            _check_pin(box, member, body.get("payment_pin"))
        clear_pay = False
        if existing and (str(existing["host"] or "") != host or str(existing["kind"] or "") != kind):
            clear_pay = True
        box.db.save_login_policy(member["business_id"], login_id, host, kind, page, clear_pay=clear_pay)
        if clear_pay:
            box.db.append_activity(member["business_id"], member["wallet"], "login_policy", login_id, "", "")
        return {"ok": True, "kind": kind}

    @app.post("/api/logins/{login_id}/allow-pay")
    def allow_bank_pay(request: Request, login_id: str):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        _refuse_hold(box, member)
        login_id = _login_id(login_id)
        if not login_id or not box.db.login_policy(member["business_id"], login_id):
            raise HTTPException(404, "That login is not on this business.")
        sentence = box.db.succession_pay(member["business_id"], box.mode)
        if sentence:
            raise HTTPException(403, sentence)
        if not box.db.allow_bank_pay(member["business_id"], login_id):
            raise HTTPException(404, "That login is not on this business.")
        box.db.append_activity(member["business_id"], member["wallet"], "bank_pay_on", login_id, "", "")
        return {"ok": True}

    @app.post("/api/logins/{login_id}/show")
    def show_login(request: Request, login_id: str):
        member = current(request)
        require_terms(member)
        _require_switch(box, member, "logins")
        login_id = _login_id(login_id)
        row = box.db.record(member["business_id"], login_id) if login_id else None
        if not row or row["kind"] != "login":
            raise HTTPException(404, "That login is not on this business.")
        if box.db.count_recent(member["business_id"], member["wallet"], "password shown", 15 * 60) >= 8:
            raise HTTPException(429, "Too many password views. Wait and try again.")
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        box.db.append_activity(member["business_id"], member["wallet"], "password shown", login_id, "", "")
        hold = row["secret_ciphertext"] if "secret_ciphertext" in row.keys() else ""
        if hold:
            return {"ok": True, "part": "secret", "iv": row["secret_iv"] or "", "ciphertext": hold}
        return {"ok": True, "part": "record", "iv": row["iv"], "ciphertext": row["ciphertext"]}

    @app.post("/api/connections/{connection_id}/show")
    def show_connection(request: Request, connection_id: str):
        member = current(request)
        require_terms(member)
        require_owner(member)
        if box.mode == "demo":
            raise HTTPException(403, helpers.DEMO_CONNECTION)
        connection_id = _login_id(connection_id)
        row = box.db.record(member["business_id"], connection_id) if connection_id else None
        if not row or row["kind"] != "connection":
            raise HTTPException(404, "That connection is not on this business.")
        if box.db.count_recent(member["business_id"], member["wallet"], "connection shown", 15 * 60) >= 8:
            raise HTTPException(429, "Too many connection views. Wait and try again.")
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        hold = row["secret_ciphertext"] if "secret_ciphertext" in row.keys() else ""
        if not hold:
            raise HTTPException(404, "That connection is not on this business.")
        box.db.append_activity(member["business_id"], member["wallet"], "connection shown", connection_id, "", "")
        return {"ok": True, "part": "secret", "iv": row["secret_iv"] or "", "ciphertext": hold}

    @app.post("/api/helpers/site-check")
    def helper_site_check(request: Request):
        """Read one public site. The link check uses no AI. Page text is not returned."""
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        raw = body.get("url")
        if not isinstance(raw, str) or not raw.strip() or len(raw) > 300:
            raise HTTPException(400, "Type a website address, starting with http:// or https://.")
        if sitecheck.normalize(raw.strip()) is None:
            raise HTTPException(400, "Type a website address, starting with http:// or https://.")
        if box.mode == "demo":
            return _site_public(sitecheck.closed_demo(), "", False, [])
        labeled = [("wallet", "site:" + member["wallet"].lower(), "fetch")]
        caller = _caller_ip(request)
        if caller:
            labeled.append(("ip", "site-net:" + caller, "fetch"))
        label, wait = box.limits.take_labeled(labeled)
        if label == "ip":
            raise HTTPException(
                429,
                "Website checks from this network are used up for now.",
                headers={"Retry-After": str(wait)},
            )
        if label:
            raise HTTPException(
                429,
                "Website checks for this sign-in are used up for now.",
                headers={"Retry-After": str(wait)},
            )
        confirm = body.get("confirm_words") is True
        facts = body.get("facts") if isinstance(body.get("facts"), str) else ""
        profile = body.get("profile") if isinstance(body.get("profile"), str) else ""
        today = body.get("today") if isinstance(body.get("today"), str) else ""
        host = (urlparse(raw).hostname or "")[:80]
        business = member["business_id"]
        wallet = member["wallet"]
        if not confirm:
            result = sitecheck.check_site(raw.strip(), box.mode)
            old_job = sitecheck.remember_priced(business, raw.strip(), result)
            if old_job:
                ai_jobs.request_stop(old_job)
            box.db.append_activity(business, wallet, "helper_check", host, "", "")
            return _site_public(result, "", False, [])
        practice = box.ai_mode == "mock" or _explicit_mock() or not box.api_key
        hold = sitecheck.priced_hold(business, raw.strip())
        box.db.append_activity(business, wallet, "helper_check", host, "", "")
        if not hold:
            return _site_public({}, "The word check was not run.", False, [])
        public = hold["public"]
        if practice or not hold["pages"]:
            return _site_public(public, "The word check was not run.", False, [])
        saved = hold["done"] if isinstance(hold.get("done"), dict) else None
        if saved and saved.get("words_checked"):
            return _site_public(public, saved.get("words") or "", True, saved.get("findings") or [], {
                "pages_done": int(saved.get("pages_done") or 0),
                "pages_total": int(saved.get("pages_total") or 0),
            })
        if hold["job"]:
            row = box.db.get_ai_job(business, hold["job"])
            if row and row["status"] in {"queued", "running"}:
                return _site_public(public, f"Checked 0 of {len(hold['pages'])} pages.", False, [], {
                    "ai_job": hold["job"],
                    "status": row["status"],
                    "pages_done": 0,
                    "pages_total": len(hold["pages"]),
                    "word_job": hold["job"],
                })
            sitecheck.release_word(business, raw.strip())
        elif hold["opening"]:
            return _site_public(public, "The word check is already going.", False, [])
        if not sitecheck.claim_word(business, raw.strip()):
            return _site_public(public, "The word check is already going.", False, [])
        pages = hold["pages"]
        begun = int((saved or {}).get("pages_done") or 0)
        carried = list((saved or {}).get("findings") or [])
        used_before = int((saved or {}).get("pages_used") or 0)
        facts_s = facts[:4000]
        profile_s = profile[:400]
        today_s = today[:40]
        caller_ip = caller or ""
        ready = threading.Event()
        holder: dict = {}

        def work():
            ready.wait(2)
            job = str(holder.get("id") or "")
            if not job:
                return {
                    "ok": True,
                    "words": "The word check was not run.",
                    "words_checked": False,
                    "findings": [],
                    "pages_done": 0,
                    "pages_total": len(pages),
                    "stopped": True,
                }

            def stop() -> bool:
                return ai_jobs.stopped(job)

            def pay() -> str:
                if box.mode != "demo":
                    return ""
                reason, _one = gateway.take(box, wallet, "ask", caller_ip)
                return reason or ""

            def note(done: int, total: int) -> None:
                box.db.note_ai_progress(job, ai_jobs.pack_result({
                    "pages_done": int(done),
                    "pages_total": int(total),
                }))

            report = sitecheck.run_word_check(
                pages, facts_s, profile_s, today_s, _site_words(box, wallet), stop, pay, note,
                start=begun, prior=carried, used_already=used_before,
            )
            sitecheck.save_word(business, raw.strip(), report)
            return report

        try:
            job = ai_jobs.start(
                box.db, business, "site_words", work, deadline_s=2400, member=member["id"],
                note=body.get("note") if isinstance(body, dict) else None,
            )
        except Exception:
            sitecheck.release_word(business, raw.strip())
            raise
        holder["id"] = job
        ready.set()
        sitecheck.bind_word(business, raw.strip(), job)
        return _site_public(public, f"Checked {begun} of {len(pages)} pages.", False, carried, {
            "ai_job": job,
            "status": "queued",
            "pages_done": begun,
            "pages_total": len(pages),
            "word_job": job,
        })

    @app.post("/api/helpers/site-words/stop")
    def helper_site_words_stop(request: Request):
        """Stop a word check before the next page is paid."""
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        job = body.get("job") if isinstance(body.get("job"), str) else ""
        if not re.fullmatch(r"aj-[a-f0-9]{16}", job):
            raise HTTPException(400, "That request was not valid.")
        row = box.db.get_ai_job(member["business_id"], job)
        if not row or row["kind"] != "site_words":
            raise HTTPException(404, "That AI job is not on this business.")
        ai_jobs.request_stop(job)
        return {"ok": True}

    def _edit_view(row: dict) -> dict:
        """Fields the page may show. The page HTML stays on the server."""
        return {
            "ok": bool(row.get("ok")),
            "sentence": str(row.get("sentence") or ""),
            "old_words": str(row.get("old_words") or ""),
            "new_words": str(row.get("new_words") or ""),
            "title": str(row.get("title") or ""),
            "check": str(row.get("check") or ""),
            "note": str(row.get("note") or ""),
            "marks": [str(item)[:200] for item in (row.get("marks") or [])[:20] if str(item)],
            "address": str(row.get("address") or ""),
            "path": str(row.get("path") or ""),
            "mark": str(row.get("mark") or ""),
            "rev": int(row.get("rev") or 0),
            "op": str(row.get("op") or ""),
            "stamp": str(row.get("stamp") or ""),
            "published": bool(row.get("published")),
        }

    def _edit_text(body: dict, key: str) -> str:
        value = body.get(key)
        return value if isinstance(value, str) else ""

    def _edit_rev(body: dict) -> int:
        value = body.get("rev")
        if isinstance(value, bool) or not isinstance(value, int):
            return 0
        return value

    def _marks_match(left: str, right: str) -> bool:
        if len(left) != 64 or len(right) != 64:
            return False
        return hmac.compare_digest(left, right)

    def _edit_note(member: dict, action: str, path: str, promise: str = "") -> None:
        target = sitedraft.page_path(path)
        if not target:
            return
        box.db.append_activity(
            member["business_id"], member["wallet"], action, target, "", "", promise=promise,
        )

    def _post_note(member: dict, action: str, place: str, promise: str = "") -> None:
        if place not in socialdraft.PLACES:
            return
        box.db.append_activity(
            member["business_id"], member["wallet"], action, place, "", "", promise=promise,
        )

    def _queue_draft(request: Request, member: dict, kind: str, payload: dict, note=None) -> dict:
        """One background draft. A demo cap refusal does not start the job."""
        wallet = member["wallet"]
        business = member["business_id"]
        hold = None
        if box.mode == "demo":
            reason, taken = gateway.take(box, wallet, "ask", _caller_ip(request) or "")
            if reason:
                return {
                    "ok": False,
                    "sentence": quota.cap_message("ask", reason),
                    "published": False,
                    "marks": [],
                }
            if isinstance(taken, dict):
                hold = taken

        def work():
            def ask(messages):
                return draft_model(box, wallet, messages)

            if kind == "post":
                result = helperdraft.run(
                    "post",
                    ask,
                    payload.get("request") or "",
                    payload.get("facts") or "",
                    payload.get("name") or "",
                    payload.get("extra") or "",
                    place=payload.get("place") or "",
                )
                target = str(payload.get("place") or "")
                if result.get("ok"):
                    _post_note(member, "helper_draft", target)
                    if target == "x" and box.mode != "demo":
                        import xpost
                        result["price"] = xpost.price_line(str(result.get("text") or ""))
                else:
                    _post_note(member, "helper_refuse", target)
                result["published"] = False
                return result
            live = payload.get("live")
            held = {}
            try:
                if live:
                    pages, held = live()
                else:
                    pages = box.db.practice_pages_full(business) if box.mode == "demo" else []
            except wordpress.Miss as exc:
                return {"ok": False, "sentence": str(exc), "published": False}
            today = str(payload.get("today") or "")[:40]
            if not today:
                today = clock.today_in_zone("UTC").isoformat()
            try:
                result = helperdraft.run(
                    "site",
                    ask,
                    payload.get("change") or "",
                    facts=payload.get("facts") or "",
                    name=payload.get("name") or "",
                    today=today,
                    pages=pages,
                )
            except wordpress.Miss as exc:
                return {"ok": False, "sentence": str(exc), "published": False}
            if live:
                shown = wordpress.written_view(result, held)
                host = str(payload.get("host") or "")
                if shown["ok"]:
                    box.db.append_activity(business, wallet, "helper_draft", host, "", "")
                else:
                    box.db.append_activity(business, wallet, "helper_refuse", host, "", "")
                return shown
            if result.get("ok") and result.get("op") != "post":
                stored = box.db.practice_page(business, str(result.get("path") or ""))
                if stored:
                    result["rev"] = int(stored["rev"])
                    result["stamp"] = str(stored.get("stamp") or "")
            shown = _edit_view(result)
            path = str(shown.get("path") or "")
            if shown.get("ok"):
                _edit_note(member, "helper_draft", path)
            else:
                _edit_note(member, "helper_refuse", path)
            return shown

        draft_path = "/api/helpers/post-draft" if kind == "post" else ("/api/helpers/site-live" if payload.get("live") else "/api/helpers/site-edit")
        job = ai_jobs.start(
            box.db, business, "helper_draft", work, quota=hold, member=str(member.get("id") or ""),
            note=note,
        )
        return {
            "ok": True,
            "ai_job": job,
            "status": "queued",
            "sentence": "Betty is working. This can take about half a minute.",
            "published": False,
        }

    @app.post("/api/helpers/site-edit")
    def helper_site_edit(request: Request):
        """Draft a small change. Only the demo writes it, and only on the practice pages."""
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        action = _edit_text(body, "action")
        if action not in {"list", "draft", "publish", "undo", "refuse", "check", "write"}:
            raise HTTPException(400, "That request was not valid.")
        business = member["business_id"]
        if action == "write":
            change = _edit_text(body, "change").strip()
            if not change:
                return _edit_view({"ok": False, "sentence": helperdraft.NEED_CHANGE})
            pages = box.db.practice_pages_full(business) if box.mode == "demo" else []
            ready = [
                row for row in pages
                if str(row.get("title") or "").strip() and str(row.get("html") or "").strip()
            ]
            if not ready:
                return _edit_view({"ok": False, "sentence": helperdraft.NO_PAGES})
            queued = _queue_draft(request, member, "site", {
                "change": change[:2000],
                "facts": _edit_text(body, "facts")[:4000],
                "name": _edit_text(body, "name")[:120],
                "today": _edit_text(body, "today")[:40],
            }, note=body.get("note") if isinstance(body, dict) else None)
            if queued.get("ai_job"):
                return queued
            return _edit_view(queued)
        if action == "list":
            return {"ok": True, "sentence": sitedraft.READY, "pages": box.db.practice_page_list(business)}
        if action == "check":
            if box.mode != "demo":
                return {
                    "ok": True,
                    "sentence": sitedraft.COPY,
                    "stamp": "",
                    "links": [],
                    "old": "",
                    "pages_read": 0,
                    "published": False,
                }
            report = sitedraft.practice_check(box.db.practice_pages_full(business))
            _edit_note(member, "helper_check", "/practice", str(report.get("stamp") or ""))
            return report
        path = sitedraft.page_path(_edit_text(body, "path"))
        op = _edit_text(body, "op")
        old = _edit_text(body, "old")
        new = _edit_text(body, "new")
        title = _edit_text(body, "title")
        mark = _edit_text(body, "mark")
        rev = _edit_rev(body)
        if action == "refuse":
            _edit_note(member, "helper_refuse", path)
            return _edit_view({"ok": True, "sentence": "Nothing was published.", "path": path})
        if action == "undo":
            if not path or box.mode != "demo":
                return _edit_view({"ok": False, "sentence": "Nothing was published.", "path": path})
            outcome = box.db.undo_practice_page(business, path, rev)
            if outcome != "ok":
                _edit_note(member, "helper_refuse", path)
                return _edit_view({"ok": False, "sentence": sitedraft.UNDO_NO, "path": path})
            _edit_note(member, "helper_undo", path)
            return _edit_view({"ok": True, "sentence": sitedraft.UNDO_OK, "path": path})
        stored = None
        if op == "post":
            prepared = sitedraft.prepare("", "post", "", new, title)
            address = sitedraft.page_path(prepared.get("address") or "")
        else:
            if not path:
                return _edit_view({"ok": False, "sentence": sitedraft.NEED_WORDS})
            stored = box.db.practice_page(business, path)
            if not stored:
                return _edit_view({"ok": False, "sentence": sitedraft.CHANGED, "path": path})
            prepared = sitedraft.prepare(stored["html"], op, old, new, "")
            address = path
        view = _edit_view({
            **prepared,
            "path": address,
            "address": address,
            "title": prepared.get("title") or (stored["title"] if op != "post" and stored else ""),
            "rev": 0 if op == "post" else int(stored["rev"]),
            "op": op,
            "stamp": "" if op == "post" else str((stored or {}).get("stamp") or ""),
        })
        if action == "draft":
            if view["ok"]:
                _edit_note(member, "helper_draft", address)
            return view
        if not view["ok"]:
            return view
        if op == "post" and path and path != address:
            _edit_note(member, "helper_refuse", address)
            return _edit_view({"ok": False, "sentence": sitedraft.DRAFT_CHANGED, "path": address})
        if op != "post" and int(stored["rev"]) != rev:
            _edit_note(member, "helper_refuse", address)
            return _edit_view({"ok": False, "sentence": sitedraft.CHANGED, "path": address, "rev": int(stored["rev"])})
        if not _marks_match(str(prepared.get("mark") or ""), mark):
            _edit_note(member, "helper_refuse", address)
            return _edit_view({"ok": False, "sentence": sitedraft.DRAFT_CHANGED, "path": address})
        if box.mode != "demo":
            return _edit_view({
                "ok": True,
                "sentence": sitedraft.COPY,
                "old_words": prepared.get("old_words") or "",
                "new_words": prepared.get("new_words") or "",
                "title": view["title"],
                "address": address,
                "path": address,
                "published": False,
            })
        page = str(prepared.get("page") or "")
        if op == "post":
            if box.db.practice_page(business, address):
                return _edit_view({"ok": False, "sentence": sitedraft.ALREADY, "path": address})
            written = box.db.insert_practice_page(business, address, view["title"] or address, page)
        else:
            written = box.db.write_practice_page(business, address, page, rev)
        if not written:
            sentence = sitedraft.ALREADY if op == "post" else sitedraft.CHANGED
            _edit_note(member, "helper_refuse", address)
            return _edit_view({"ok": False, "sentence": sentence, "path": address})
        saved = box.db.practice_page(business, address)
        shown = str(prepared.get("new_words") or "")
        if not saved or not sitedraft.published_words(saved["html"], shown):
            box.db.undo_practice_page(business, address, int(written))
            _edit_note(member, "helper_refuse", address)
            return _edit_view({"ok": False, "sentence": sitedraft.NOT_THERE, "path": address, "published": False})
        stamp = str((saved or {}).get("stamp") or "")
        _edit_note(member, "helper_publish", address, stamp)
        return _edit_view({
            "ok": True,
            "sentence": sitedraft.PUBLISHED,
            "old_words": prepared.get("old_words") or "",
            "new_words": shown,
            "title": view["title"],
            "address": address,
            "path": address,
            "rev": int(written),
            "op": op,
            "stamp": stamp,
            "published": True,
        })

    @app.post("/api/helpers/site-live")
    def helper_site_live(request: Request):
        """Publish one reviewed change to WordPress. The password is not logged."""
        import outbound
        member = current(request)
        require_terms(member)
        require_owner(member)
        if box.mode == "demo":
            raise HTTPException(403, helpers.DEMO_CONNECTION)
        body = _json_sync(request)
        labeled = [("wallet", "site:" + member["wallet"].lower(), "fetch")]
        caller = _caller_ip(request)
        if caller:
            labeled.append(("ip", "site-net:" + caller, "fetch"))
        label, wait = box.limits.take_labeled(labeled)
        if label == "ip":
            raise HTTPException(
                429,
                "Website checks from this network are used up for now.",
                headers={"Retry-After": str(wait)},
            )
        if label:
            raise HTTPException(
                429,
                "Website checks for this sign-in are used up for now.",
                headers={"Retry-After": str(wait)},
            )
        if _edit_text(body, "action") == "write":
            change = _edit_text(body, "change").strip()
            if not change:
                return {"ok": False, "sentence": helperdraft.NEED_CHANGE, "published": False}
            site, user, secret = (_edit_text(body, key) for key in ("site", "user", "secret"))
            body["secret"] = ""

            def live():
                return wordpress.draft_pages(
                    site, user, secret, send=outbound.send, allow_private=False, mode=box.mode,
                )

            return _queue_draft(request, member, "site", {
                "change": change[:2000],
                "facts": _edit_text(body, "facts")[:4000],
                "name": _edit_text(body, "name")[:120],
                "today": _edit_text(body, "today")[:40],
                "host": (urlparse(site).hostname or "")[:80],
                "live": live,
            }, note=body.get("note") if isinstance(body, dict) else None)
        try:
            result = wordpress.perform(
                body,
                send=outbound.send,
                mode=box.mode,
                database=box.db,
                business_id=member["business_id"],
                allow_private=False,
            )
        except wordpress.Miss as exc:
            result = {"ok": False, "sentence": str(exc), "published": False}
        if isinstance(body, dict):
            body["secret"] = ""
        host = (urlparse(str(body.get("site") or "")).hostname or "")[:80]
        verb = str(body.get("action") or "")
        if verb == "read":
            box.db.append_activity(member["business_id"], member["wallet"], "helper_read", host, "", "")
        elif verb == "draft" and result.get("ok"):
            box.db.append_activity(member["business_id"], member["wallet"], "helper_draft", host, "", "")
        elif result.get("published"):
            box.db.append_activity(member["business_id"], member["wallet"], "helper_publish", host, "", "")
        elif verb in {"publish", "undo"}:
            box.db.append_activity(member["business_id"], member["wallet"], "helper_refuse", host, "", "")
        return result

    @app.post("/api/helpers/post-live")
    def helper_post_live(request: Request):
        """One X step. The token is not logged. Demo returns before any call."""
        import outbound
        import xpost
        member = current(request)
        require_terms(member)
        require_owner(member)
        if box.mode == "demo":
            raise HTTPException(403, helpers.DEMO_CONNECTION)
        body = _json_sync(request)
        action = body.get("action") if isinstance(body, dict) else ""
        if action in {"connect", "refresh", "publish", "disconnect"}:
            labeled = [("wallet", "site:" + member["wallet"].lower(), "fetch")]
            caller = _caller_ip(request)
            if caller:
                labeled.append(("ip", "site-net:" + caller, "fetch"))
            label, wait = box.limits.take_labeled(labeled)
            if label == "ip":
                raise HTTPException(
                    429,
                    "Outside calls from this network are used up for now.",
                    headers={"Retry-After": str(wait)},
                )
            if label:
                raise HTTPException(
                    429,
                    "Outside calls for this sign-in are used up for now.",
                    headers={"Retry-After": str(wait)},
                )
        try:
            result = xpost.perform(
                body if isinstance(body, dict) else {},
                send=outbound.send,
                mode=box.mode,
                database=box.db,
                business_id=member["business_id"],
            )
        except xpost.Miss as exc:
            result = {"ok": False, "sentence": str(exc), "published": False}
        if action == "publish" and isinstance(body, dict):
            target = xpost.account_target(body)
            if result.get("published"):
                box.db.append_activity(member["business_id"], member["wallet"], "helper_publish", target, "", "")
            else:
                box.db.append_activity(member["business_id"], member["wallet"], "helper_refuse", target, "", "")
        if isinstance(body, dict):
            for key in ("client_secret", "access_token", "refresh_token", "code", "verifier", "picture"):
                body[key] = ""
        return result

    @app.post("/api/helpers/post-draft")
    def helper_post_draft(request: Request):
        """Review one post. The demo can put an X draft on the practice feed once."""
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        action = _edit_text(body, "action")
        if action not in {"draft", "publish", "posted", "refuse", "feed", "write"}:
            raise HTTPException(400, "That request was not valid.")
        place = _edit_text(body, "place")
        if action != "feed" and place not in socialdraft.PLACES:
            raise HTTPException(400, "Pick X, Facebook, or Instagram.")
        business = member["business_id"]
        if action == "feed":
            posts = box.db.practice_post_list(business) if box.mode == "demo" else []
            return {"ok": True, "sentence": socialdraft.READY, "posts": posts}
        text = _edit_text(body, "text")
        if action == "refuse":
            _post_note(member, "helper_refuse", place)
            return {"ok": True, "sentence": socialdraft.REFUSED, "place": place, "published": False}
        if action == "write":
            request_text = _edit_text(body, "request").strip()
            if not request_text:
                return {
                    "ok": False,
                    "sentence": socialdraft.NEED,
                    "place": place,
                    "marks": [],
                    "published": False,
                }
            return _queue_draft(request, member, "post", {
                "request": request_text[:2000],
                "facts": _edit_text(body, "facts")[:4000],
                "name": _edit_text(body, "name")[:120],
                "extra": _edit_text(body, "extra")[:4000],
                "place": place,
            }, note=body.get("note") if isinstance(body, dict) else None)
        if action == "draft":
            if not text.strip():
                return {"ok": False, "sentence": socialdraft.NEED, "place": place, "marks": [], "published": False}
            given = "\n".join(
                _edit_text(body, key) for key in ("request", "facts", "name", "extra")
            )
            marks = socialdraft.unknown(text, given)
            if place == "x":
                import xpost
                if not xpost.fits(text):
                    _post_note(member, "helper_refuse", place)
                    return {
                        "ok": False,
                        "sentence": xpost.LONG,
                        "check": socialdraft.CHECK if marks else "",
                        "place": place,
                        "text": text,
                        "marks": marks,
                        "published": False,
                    }
            _post_note(member, "helper_draft", place)
            priced = ""
            if place == "x" and box.mode != "demo":
                import xpost
                priced = xpost.price_line(text)
            return {
                "ok": True,
                "sentence": socialdraft.READY,
                "check": socialdraft.CHECK if marks else "",
                "place": place,
                "text": text,
                "key": socialdraft.draft_key(place, text),
                "marks": marks,
                "price": priced,
                "published": False,
            }
        key = _edit_text(body, "key")
        expected = socialdraft.draft_key(place, text)
        if len(key) != 64 or not hmac.compare_digest(expected, key):
            _post_note(member, "helper_refuse", place)
            return {"ok": False, "sentence": socialdraft.CHANGED, "place": place, "published": False}
        if action == "publish":
            if place == "x" and text.strip():
                import xpost
                if not xpost.fits(text):
                    _post_note(member, "helper_refuse", place)
                    return {
                        "ok": False,
                        "sentence": xpost.LONG,
                        "place": place,
                        "text": text,
                        "published": False,
                    }
            if not (box.mode == "demo" and place == "x"):
                return {
                    "ok": True,
                    "sentence": socialdraft.COPY,
                    "place": place,
                    "text": text,
                    "published": False,
                }
            return _post_once(member, business, place, text, key, feed=True)
        if place == "x":
            return {"ok": False, "sentence": socialdraft.REFUSED, "place": place, "published": False}
        return _post_once(member, business, place, text, key, feed=False)

    def _post_once(member: dict, business: str, place: str, text: str, key: str, feed: bool) -> dict:
        outcome = box.db.begin_post(business, key, place)
        if outcome != "took":
            _post_note(member, "helper_refuse", place)
            sentence = socialdraft.STARTED if outcome == "unknown" else socialdraft.AGAIN
            return {"ok": False, "sentence": sentence, "place": place, "published": False}
        if feed:
            wrote = box.db.add_practice_post(business, key, place, text)
            saved = box.db.practice_post(business, key)
            if not wrote or not saved or saved.get("body") != text:
                box.db.finish_post(business, key, "refused")
                _post_note(member, "helper_refuse", place)
                return {"ok": False, "sentence": socialdraft.REFUSED, "place": place, "published": False}
            box.db.finish_post(business, key, "sent")
            stamp = str((saved or {}).get("stamp") or "")
            _post_note(member, "helper_draft", place, stamp)
            return {
                "ok": True,
                "sentence": socialdraft.FEED,
                "place": place,
                "text": text,
                "stamp": stamp,
                "published": True,
            }
        box.db.finish_post(business, key, "sent")
        _post_note(member, "helper_said", place)
        return {
            "ok": True,
            "sentence": socialdraft.SAID,
            "place": place,
            "text": text,
            "published": False,
        }

    @app.post("/api/helpers/practice-stock")
    def helper_practice_stock(request: Request):
        """Read this company's sample stock sheet. Nothing is ordered."""
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        if _edit_text(body, "action") != "read":
            raise HTTPException(400, "That request was not valid.")
        if box.mode != "demo":
            return {"ok": False, "sentence": "The practice stock sheet is in the demo.", "stamp": "", "rows": [], "published": False}
        import practicestock

        stored = box.db.ensure_practice_stock(member["business_id"])
        report = practicestock.read(stored)
        box.db.append_activity(
            member["business_id"], member["wallet"], "helper_stock",
            str(report.get("sheet") or "")[:80], "", "", promise=str(report.get("stamp") or ""),
        )
        return report

    @app.post("/api/helpers/meeting")
    def helper_meeting(request: Request):
        """One meeting. Facts are data. A second tap does not start a second meeting."""
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)

        def rows(key):
            value = body.get(key)
            return value if isinstance(value, list) else []

        action = body.get("action") if isinstance(body.get("action"), str) else ""
        business = member["business_id"]
        if action == "save":
            key = body.get("key") if isinstance(body.get("key"), str) else ""
            box.db.finish_meeting(business, key)
            return {"ok": True, "sentence": "Saved.", "key": key}
        people = rows("people")
        records = rows("records")
        since = body.get("since") if isinstance(body.get("since"), str) else ""
        bundle = meeting.collect(people, records, since)
        if not bundle.get("helpers"):
            return {
                "ok": True, "sentence": meeting.ADD_FIRST, "lines": [], "tasks": [],
                "jobs": 0, "plain": True, "published": False,
            }
        use_ai = (
            not _explicit_mock()
            and getattr(box, "ai_mode", "") != "mock"
            and bool(str(getattr(box, "api_key", "") or "").strip())
        )
        if action == "plan":
            return {
                "ok": True,
                "sentence": meeting.plan_sentence(use_ai),
                "jobs": 1 if use_ai else 0,
                "lines": [],
                "tasks": [],
                "plain": not use_ai,
                "published": False,
            }
        if action != "start":
            raise HTTPException(400, "That request was not valid.")
        key = body.get("key") if isinstance(body.get("key"), str) else ""
        status, open_key = box.db.begin_meeting(business, key)
        if status == "bad":
            return {"ok": False, "sentence": meeting.STARTED, "published": False}
        if status in {"open", "same"}:
            return {
                "ok": True, "continue": True, "key": open_key, "sentence": meeting.STARTED,
                "lines": [], "tasks": [], "jobs": 0, "plain": True, "published": False,
            }
        reviewed = meeting.review(bundle, None, rows("held"))
        job_id = ""
        if use_ai:
            reason, _slot = gateway.take(box, member["wallet"], "ask", _caller_ip(request))
            if not reason:
                try:
                    answered = checkedchat.complete(
                        _client(box, None, member["wallet"], business),
                        "ask",
                        meeting.messages(bundle),
                        max_tokens=800,
                        require_json=True,
                    )
                    parsed = answered.get("parsed") if isinstance(answered, dict) else None
                    if not isinstance(parsed, dict):
                        parsed = first_json(str((answered or {}).get("content") or ""))
                    reviewed = meeting.review(bundle, parsed if isinstance(parsed, dict) else None, rows("held"))
                    job_id = str((answered or {}).get("job_id") or "")
                except LightchainError:
                    reviewed = meeting.review(bundle, None, rows("held"))
        reviewed["sentence"] = "This meeting used 1 AI job." if job_id else meeting.PLAIN
        box.db.append_activity(business, member["wallet"], "helper_meet", "meeting", "", "")
        return {
            "ok": True,
            "sentence": reviewed["sentence"],
            "lines": reviewed.get("lines") or [],
            "tasks": reviewed.get("tasks") or [],
            "jobs": 1 if job_id else 0,
            "job_id": job_id,
            "plain": bool(reviewed.get("plain")),
            "key": open_key,
            "continue": False,
            "published": False,
        }

    @app.post("/api/backup")
    def backup_download(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        folder = box.data_dir / "backup-tmp"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{uuid.uuid4().hex}.betty-backup"
        try:
            backup.write_zip(
                _backup_snapshot(box, member["business_id"]), path, BUILD, box.secret,
                company_id=member["business_id"], mode=box.mode,
            )
        except backup.BackupError as exc:
            path.unlink(missing_ok=True)
            raise HTTPException(400, exc.message) from None
        except Exception:
            path.unlink(missing_ok=True)
            raise
        box.db.append_activity(member["business_id"], member["wallet"], "backup_downloaded", "", "", "")
        return FileResponse(
            path,
            media_type="application/zip",
            filename="company.betty-backup",
            headers={"Cache-Control": "no-store"},
            background=BackgroundTask(path.unlink, missing_ok=True),
        )

    @app.post("/api/backup/preview")
    def backup_preview(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        try:
            parsed = backup.read_zip(
                anyio.from_thread.run(request.body), limit=box.blob_cap, secret=box.secret, kinds=KINDS,
                company_id=member["business_id"],
                anchor_heads=box.db.checked_anchor_heads(member["business_id"]),
                stored=box.db.company_stored_bytes(member["business_id"]),
            )
        except backup.BackupError as exc:
            raise HTTPException(400, exc.message) from None
        return {
            "summary": parsed["summary"],
            "counts": (parsed.get("manifest") or {}).get("counts") or {},
            "other_company": bool(parsed.get("other_company")),
        }

    @app.post("/api/backup/restore")
    def backup_restore(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        form = anyio.from_thread.run(request.form)
        _check_pin(box, member, form.get("payment_pin"))
        upload = form.get("file")
        raw = anyio.from_thread.run(upload.read) if upload is not None and hasattr(upload, "read") else b""
        if box.db.company_has_payment(member["business_id"]):
            raise HTTPException(409, "This company already has a payment. Restore only into an empty company.")
        try:
            parsed = backup.read_zip(
                raw, limit=box.blob_cap, secret=box.secret, kinds=KINDS,
                company_id=member["business_id"],
                anchor_heads=box.db.checked_anchor_heads(member["business_id"]),
                stored=box.db.company_stored_bytes(member["business_id"]),
            )
            if parsed.get("other_company") and not str(form.get("payment_pin") or "").strip():
                raise backup.BackupError("Enter your payment PIN.")
            result = box.db.restore_company(
                member["business_id"], member["wallet"], parsed, kinds=KINDS, blob_cap=box.blob_cap,
            )
        except backup.BackupError as exc:
            raise HTTPException(400, exc.message) from None
        except ValueError as exc:
            if str(exc) == "paid":
                raise HTTPException(409, "This company already has a payment. Restore only into an empty company.") from None
            raise HTTPException(400, str(exc)) from None
        holders = []
        for row in parsed.get("members") or []:
            if not isinstance(row, dict):
                continue
            holders.append({
                "wallet": str(row.get("wallet") or ""),
                "public_key": str(row.get("public_key") or ""),
            })
        return {
            "ok": True,
            "summary": parsed["summary"],
            "records": result["records"],
            "activity": result["activity"],
            "key_holders": holders,
        }

    @app.get("/api/runs")
    def list_runs(request: Request):
        member = current(request)
        require_terms(member)
        person = _switch_on(box, member)
        if person is not None and not permits.may(person, "bills") and not permits.may(person, "pay"):
            return {"runs": []}
        rows = []
        for row in box.db.recent_runs(member["business_id"]):
            rows.append({
                "id": row["id"],
                "bill_id": row["bill_id"],
                "status": row["status"],
                "step_count": row["step_count"],
                "submitted": int(row["submitted"] or 0),
                "last_message": row["last_message"] or "",
                "wallet": str(row["wallet"] or ""),
            })
        return {"runs": rows}

    @app.post("/api/runs")
    def start_run(request: Request):
        member = current(request)
        require_terms(member)
        body = _json_sync(request)
        if _po_draft(box, member["business_id"], body.get("bill_id")):
            raise HTTPException(400, DRAFT_PAY_TEXT)
        _refuse_draft(box, member["business_id"], body.get("bill_id"))
        _vault_payer(box, member)
        _stop_if_vendor_pay_moved(box, member, body)
        if str(body.get("browser_mode") or "") != "chrome":
            _refuse_down_browser(box)
        try:
            return payrun.launch(box.db, _run_spec(member, body, _caller_ip(request)))
        except payrun.PayError as exc:
            raise HTTPException(exc.status, exc.http_detail()) from None

    @app.post("/api/runs/check")
    def check_payment(request: Request):
        member = current(request)
        require_terms(member)
        _vault_payer(box, member)
        body = _json_sync(request)
        if _po_draft(box, member["business_id"], body.get("bill_id")):
            raise HTTPException(400, DRAFT_PAY_TEXT)
        _refuse_draft(box, member["business_id"], body.get("bill_id"))
        _check_pin(box, member, body.get("payment_pin"))
        _stop_if_vendor_pay_moved(box, member, body)
        if str(body.get("browser_mode") or "") != "chrome":
            _refuse_down_browser(box)
        spec = _run_spec(member, body, _caller_ip(request))
        spec["intent"] = "check_payment"
        try:
            return payrun.launch(box.db, spec)
        except payrun.PayError as exc:
            raise HTTPException(exc.status, exc.http_detail()) from None

    @app.post("/api/runs/{run_id}/resolve")
    def resolve_hold(request: Request, run_id: str):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        status = str(body.get("status") or "")
        if status not in {"paid_by_hand", "not_paid"}:
            raise HTTPException(400, "Unknown resolution.")
        if not box.db.resolve_run(member["business_id"], run_id, status):
            raise HTTPException(409, "That pay run is not waiting for a review.")
        box.db.append_activity(
            member["business_id"], member["wallet"], "pay_resolved", f"{run_id}:{status}"[:120], "", "",
        )
        return {"ok": True, "status": status}

    @app.get("/api/runs/{run_id}")
    def get_run_row(request: Request, run_id: str):
        member = current(request)
        require_terms(member)
        try:
            return payrun.fetch(box.db, member["business_id"], run_id)
        except payrun.PayError as exc:
            raise HTTPException(exc.status, exc.http_detail()) from None

    @app.post("/api/runs/{run_id}/code")
    def run_code(request: Request, run_id: str):
        member = current(request)
        require_terms(member)
        body = _json_sync(request)
        row = box.db.get_run(member["business_id"], run_id)
        _may_finish_pay(box, member, row)
        try:
            view = payrun.submit_code(box.db, member["business_id"], run_id, str(body.get("code") or ""))
        except payrun.PayError as exc:
            raise HTTPException(exc.status, exc.http_detail()) from None
        box.db.append_activity(member["business_id"], member["wallet"], "pay_code", run_id, "", "")
        return view

    @app.post("/api/runs/{run_id}/confirm")
    def run_confirm(request: Request, run_id: str):
        member = current(request)
        require_terms(member)
        body = _json_sync(request)
        row = box.db.get_run(member["business_id"], run_id)
        if not row:
            raise HTTPException(404, "That pay run is not on this business.")
        _may_finish_pay(box, member, row)
        _check_pin(box, member, body.get("payment_pin"))
        box.db.bump_run(run_id, "pins_checked")
        try:
            view = payrun.submit_confirm(box.db, member["business_id"], run_id)
        except payrun.PayError as exc:
            raise HTTPException(exc.status, exc.http_detail()) from None
        row = box.db.get_run(member["business_id"], run_id) or {}
        view["anchor_proof"] = anchor.mint_proof(
            member["business_id"], str(row.get("bill_id") or ""), member.get("wallet") or "", run_id,
        )
        box.db.append_activity(member["business_id"], member["wallet"], "pay_confirm", run_id, "", "")
        return view

    @app.post("/api/runs/{run_id}/accept-check")
    def run_accept_check(request: Request, run_id: str):
        member = current(request)
        require_terms(member)
        if _role(box, member) != "owner":
            raise HTTPException(403, "Owner only")
        row = box.db.get_run(member["business_id"], run_id)
        if not row:
            raise HTTPException(404, "That pay run is not on this business.")
        if not str(row.get("offer_check") or "").strip():
            raise HTTPException(400, "There is no box to accept.")
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        box.db.bump_run(run_id, "pins_checked")
        stored = box.db.bill_terms(member["business_id"], str(row.get("bill_id") or ""))
        vendor_id = str((stored or {}).get("vendor_id") or "")
        try:
            return payrun.accept_check(box.db, member["business_id"], run_id, vendor_id)
        except payrun.PayError as exc:
            raise HTTPException(exc.status, exc.http_detail()) from None

    @app.post("/api/runs/{run_id}/cancel")
    def run_cancel(request: Request, run_id: str):
        member = current(request)
        require_terms(member)
        row = box.db.get_run(member["business_id"], run_id)
        _may_stop_pay(box, member, row)
        try:
            view = payrun.cancel(box.db, member["business_id"], run_id)
        except payrun.PayError as exc:
            raise HTTPException(exc.status, exc.http_detail()) from None
        box.db.append_activity(member["business_id"], member["wallet"], "pay_cancel", run_id, "", "")
        return view

    def _extension_auth(request: Request) -> dict:
        header = request.headers.get("authorization", "")
        if not header.lower().startswith("bearer "):
            raise HTTPException(401, "This browser was disconnected.")
        token = header.split(" ", 1)[1].strip()
        if not token or len(token) > 200:
            raise HTTPException(401, "This browser was disconnected.")
        row = box.db.extension_by_hash(hashlib.sha256(token.encode()).hexdigest())
        if not row or row["revoked"] or float(row["expires"]) < time.time():
            raise HTTPException(401, "This browser was disconnected.")
        return row

    @app.post("/api/extension/pair")
    def extension_pair(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        _check_pin(box, member, body.get("pin"))
        day_cap = None
        day_start = None
        if box.mode == "demo":
            day_cap = _EXTENSION_CAP
            day_start = _eastern_midnight()
        try:
            device_id, token, expires = box.db.pair_extension(
                member["business_id"], member["wallet"],
                active_cap=_EXTENSION_CAP, day_cap=day_cap, day_start=day_start,
            )
        except ValueError as exc:
            if str(exc) == "day":
                raise HTTPException(429, "This wallet already paired its browsers for today.") from None
            raise HTTPException(409, "Remove a paired browser before adding another.") from None
        return {"device_id": device_id, "token": token, "expires": expires}

    @app.get("/api/extension/browsers")
    def extension_browsers(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        now = time.time()
        rows = []
        for row in box.db.list_extensions(member["business_id"]):
            rows.append({
                "id": row["id"],
                "created": row["created"],
                "expires": row["expires"],
                "seen": row["seen"],
                "online": box.hub.online(row["id"]) and float(row["expires"]) > now,
            })
        return {"browsers": rows}

    @app.post("/api/extension/revoke")
    def extension_revoke(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        _check_pin(box, member, body.get("pin"))
        device_id = str(body.get("device_id") or "")
        if not box.db.revoke_extension(member["business_id"], device_id):
            raise HTTPException(404, "That browser is not connected.")
        return {"ok": True}

    @app.get("/api/extension/next")
    async def extension_next(request: Request):
        def _prep():
            row = _extension_auth(request)
            box.db.touch_extension(row["id"])
            return row

        row = await asyncio.to_thread(_prep)
        command = await box.hub.apoll(row["id"], wait_seconds=22)
        if not command:
            return {"wait": True}
        return {
            "id": command["id"],
            "op": command["op"],
            "payload": command["payload"],
            "run_id": command.get("run_id") or "",
            "expires_at": command.get("expires_at") or 0,
            "ttl_s": command.get("ttl_s") or 0,
        }

    @app.post("/api/extension/reply")
    def extension_reply(request: Request):
        row = _extension_auth(request)
        body = _json_sync(request)
        command_id = str(body.get("id") or "")
        result = {
            "ok": body.get("ok") is not False and not body.get("error"),
            "outline": body.get("outline") if isinstance(body.get("outline"), dict) else None,
            "error": str(body.get("error") or "")[:160],
            "rule": str(body.get("rule") or "")[:40],
            "png": str(body.get("png") or ""),
            "filled": body.get("filled") is True,
        }
        if body.get("ok") is False:
            result["ok"] = False
        if not box.hub.reply(row["id"], command_id, result):
            raise HTTPException(404, "That command is not waiting.")
        return {"ok": True}

    @app.post("/api/extension/stop")
    def extension_stop(request: Request):
        row = _extension_auth(request)
        body = _json_sync(request)
        reason = str(body.get("reason") or "Stopped from Chrome")
        try:
            return payrun.stop_run(box.db, row["business_id"], str(body.get("run_id") or ""), reason)
        except payrun.PayError as exc:
            raise HTTPException(exc.status, exc.http_detail()) from None

    @app.post("/api/runs/{run_id}/stop")
    def run_stop(request: Request, run_id: str):
        member = current(request)
        require_terms(member)
        body = _json_sync(request)
        row = box.db.get_run(member["business_id"], run_id)
        _may_stop_pay(box, member, row)
        reason = str(body.get("reason") or "the screen locked")
        try:
            view = payrun.stop_run(box.db, member["business_id"], run_id, reason)
        except payrun.PayError as exc:
            raise HTTPException(exc.status, exc.http_detail()) from None
        box.db.append_activity(member["business_id"], member["wallet"], "pay_stop", run_id, "", "")
        return view

    @app.post("/api/settings/pay-test")
    def pay_test(request: Request):
        member = current(request)
        require_terms(member)
        require_owner(member)
        body = _json_sync(request)
        _check_pin(box, member, body.get("payment_pin"))
        model = str(body.get("model") or "").strip()[:80]
        spec = _run_spec(member, {}, _caller_ip(request))
        spec["model"] = model
        spec["reserve_pay_test"] = lambda w=member["wallet"], caller=_caller_ip(request): gateway.take_many(
            box, w, "pay_test", quota.PAY_TEST_RUNS, caller,
        )
        if box.ai_mode == "live" and model:
            models = _biz_models(box, member["business_id"])
            models["pay"] = model
            spec["client_factory"] = lambda chosen=models, bid=member["business_id"], w=member["wallet"]: _tracked_client(box, bid, w, chosen)
        try:
            result = payrun.run_pay_test(box.db, spec)
        except payrun.PayError as exc:
            raise HTTPException(exc.status, exc.http_detail()) from None
        if result.get("practice") or result.get("passed") != 3 or box.ai_mode != "live" or not box.api_key or not model:
            return result
        biz = box.db.business(member["business_id"])
        unlocked = _unlocked_list(biz)
        if model not in unlocked:
            unlocked.append(model)
            box.db.update_business(member["business_id"], unlocked_json=json.dumps(unlocked))
            box.db.append_activity(member["business_id"], member["wallet"], "model_unlock", model, "", "")
        result["model"] = model
        return result

    @app.api_route("/", methods=["GET", "HEAD"])
    def index(request: Request):
        return _index_response(box, request)

    @app.get("/LICENSE")
    def license_file():
        return PlainTextResponse((BASE / "LICENSE").read_text(encoding="utf-8"), headers=SECURITY_HEADERS)

    @app.get("/README.md")
    def readme_file(request: Request):
        return _guide_html(box, request)

    @app.get("/SECURITY.md")
    def security_file(request: Request):
        return _security_html(box, request)

    @app.get("/cost")
    def cost_file(request: Request):
        return _cost_html(box, request)

    @app.get("/notice")
    def notice_page(request: Request):
        return _notice_html(box, request)

    @app.get("/wallet")
    def wallet_page(request: Request):
        return _wallet_html(box, request)

    @app.get("/addons")
    def addons_page(request: Request):
        return _addons_html(box, request)

    @app.get("/connect/x")
    def connect_x_page():
        """The OAuth return page. The code stays in the browser, not in this body."""
        page = (STATIC / "connect-x.html").read_text(encoding="utf-8")
        response = HTMLResponse(page, media_type="text/html; charset=utf-8")
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Robots-Tag"] = "noindex"
        return response

    @app.get("/sitemap.xml")
    def sitemap_file():
        if box.mode != "demo":
            raise HTTPException(404, "Not found")
        origin = _share_origin(box, None)
        return Response(_sitemap_xml(origin), media_type="application/xml")

    @app.get("/robots.txt")
    def robots_file():
        return PlainTextResponse(_robots_txt(box))

    import agents_a2a
    import a2a_budget
    agents_a2a.register_rest(app, box, current, require_owner, require_terms, _check_pin, _json)
    agents_a2a.mount_a2a(app, box)
    app.add_middleware(a2a_budget.BodyBudget)
    hurrystore.mount(
        app, box, current, require_terms, require_owner, _json_sync,
        _check_pin, lambda member: _role(box, member) == "owner",
    )
    paperstore.mount(
        app, box, current, require_terms, require_owner, _json_sync,
        _check_pin, lambda member: _refuse_hold(box, member),
        lambda member: _role(box, member) == "owner",
        lambda member, drawer_id, body: _hr_drawer(box, member, drawer_id, body),
        lambda member: _person_is_hr(_viewed(box, member)),
    )

    @app.api_route("/{full_path:path}", methods=["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE"])
    def assets(full_path: str, request: Request):
        if full_path.startswith("api/"):
            raise HTTPException(404, "Not found")
        if request.method not in {"GET", "HEAD"}:
            raise HTTPException(405, "Method not allowed")
        if full_path == "index.html":
            return _index_response(box, request)
        if full_path == "addons.html":
            return _addons_html(box, request)
        return _file(full_path)

    def _apply_role(kind: str, request: Request) -> None:
        if kind == rolegate.PREVIEW:
            if box.mode != "demo":
                return
            member = current(request)
            if member["role"] != "owner":
                raise HTTPException(403, "Owner only")
            return
        if kind == rolegate.ONBOARD:
            current_onboarding(request)
            return
        member = current(request)
        if kind == rolegate.DESK:
            template = rolegate.template_for(app.router.routes, request.method, request.url.path)
            _desk_switch(box, member, request.method, template)
            return
        if kind in {rolegate.OWNER, rolegate.OFFICE}:
            if request.url.path == "/api/members/see" and str(member.get("role") or "") == "owner":
                return
            if request.method == "POST" and request.url.path.startswith("/api/drawers/") and request.url.path.endswith("/access"):
                return
            require_owner(member)
            return
        if kind == rolegate.CONTACT:
            _can_write(box, member, "contact", False)
            return
        if kind == rolegate.REPORT:
            _require_report_role(box, member)
            return
        if kind == rolegate.CAP:
            _require_cap_owner(box, member)
            return
        if kind == rolegate.ADMIN:
            if not box.owner_wallet or member["wallet"].lower() != box.owner_wallet:
                raise HTTPException(403, "Owner only")
            return
        raise HTTPException(403, "Not allowed")

    @app.middleware("http")
    async def role_gate(request: Request, call_next):
        if box.closed:
            return await call_next(request)
        kind = rolegate.kind_for(app.router.routes, request.method, request.url.path)
        if kind is None:
            return JSONResponse({"detail": "Not allowed"}, status_code=403, headers=dict(SECURITY_HEADERS))
        if kind in {rolegate.PUBLIC, rolegate.DEVICE, rolegate.PARTNER}:
            return await call_next(request)
        try:
            await asyncio.to_thread(_apply_role, kind, request)
        except SignInAgain:
            return JSONResponse({"detail": "Sign in again"}, status_code=401, headers=dict(SECURITY_HEADERS))
        except HTTPException as exc:
            detail = exc.detail if isinstance(exc.detail, str) else "Not allowed"
            return JSONResponse({"detail": detail}, status_code=exc.status_code, headers=dict(SECURITY_HEADERS))
        return await call_next(request)

    app.add_middleware(limits.RequestGate, box=box)

    @app.middleware("http")
    async def seal_guard(request: Request, call_next):
        try:
            response = await call_next(request)
        except Exception:
            logging.getLogger("server").exception("request failed")
            response = JSONResponse(
                {"detail": "Betty's server had a problem."},
                status_code=500,
                headers=dict(SECURITY_HEADERS),
            )
        return _seal(response, request.url.path)

    if os.environ.get("AB_NO_THREADS") != "1":
        thread = threading.Thread(target=_worker, args=(box,), name="agentbetty-worker", daemon=True)
        thread.start()
    return app


def _briefing_fields(body: dict):
    on = 1 if body.get("on") else 0
    summary = 1 if body.get("summary") else 0
    days = str(body.get("days") or "weekdays")
    if days not in ("weekdays", "every"):
        raise HTTPException(400, "Pick weekdays or every day.")
    hhmm = str(body.get("time") or "08:00")
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", hhmm):
        raise HTTPException(400, "Use a time like 08:00.")
    tz_name = str(body.get("tz") or "UTC")[:64]
    try:
        clock.zone(tz_name)
    except ValueError:
        raise HTTPException(400, "That time zone is not recognized.")
    return on, hhmm, days, tz_name, summary


def _worker_guard(label, fn):
    try:
        fn()
    except Exception:
        logging.getLogger("server").exception("worker step failed: %s", label)


def _send_briefings(box: Box):
    now = datetime.now(timezone.utc)
    rows = []

    def load():
        nonlocal rows
        rows = list(box.db.businesses())

    _worker_guard("briefing-list", load)
    for biz in rows:
        def one(biz=biz):
            row = dict(biz)
            members = [dict(member) for member in box.db.members(row["id"])]
            subs = [dict(sub) for sub in box.db.push_subs(row["id"])]
            plan = briefing_plan(row, members, subs, now)
            if not plan:
                return
            for wallet in plan["wallets"]:
                _push(box, row["id"], wallet, BRIEFING_BODY, "briefing")
            box.db.update_business(row["id"], briefing_last=plan["date"])

        _worker_guard("briefing", one)


def _send_report_pushes(box: Box):
    now = datetime.now(timezone.utc)
    rows = []

    def load():
        nonlocal rows
        rows = list(box.db.report_schedules_all())

    _worker_guard("report-list", load)
    for row in rows:
        def one(row=row):
            item = dict(row)
            key = due_stamp(
                now, item["tz"], item["kind"], item["hhmm"],
                item["weekday"], item["month_day"], item["last_sent"],
            )
            if not key:
                return
            _push(box, item["business_id"], item["wallet"], REPORT_TEXT, "reminder")
            box.db.mark_report_sent(item["id"], item["business_id"], key)

        _worker_guard("report", one)


def _report_id(value) -> str:
    text = str(value or "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", text):
        raise HTTPException(400, "That report is not valid.")
    return text


def _report_roles(biz) -> list:
    raw = _rules_raw(biz)
    found = raw.get("report_roles")
    if not isinstance(found, list):
        return ["owner"]
    roles = []
    for role in found:
        if role in ("owner", "approver") and role not in roles:
            roles.append(role)
    if "owner" not in roles:
        roles.insert(0, "owner")
    return roles


def _require_report_role(box: Box, member: dict):
    biz = box.db.business(member["business_id"])
    if _role(box, member) not in _report_roles(biz):
        raise HTTPException(403, "Not allowed")
    return biz


def _schedule_fields(body: dict):
    kind = str(body.get("kind") or "off")
    if kind not in ("off", "daily", "weekly", "monthly"):
        raise HTTPException(400, "Pick a schedule.")
    if kind == "off":
        return kind, "00:00", -1, 0, "UTC"
    hhmm = str(body.get("time") or "")
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", hhmm):
        raise HTTPException(400, "Use a time like 08:00.")
    tz_name = str(body.get("tz") or "UTC")[:64]
    try:
        clock.zone(tz_name)
    except ValueError:
        raise HTTPException(400, "That time zone is not recognized.")
    weekday = -1
    month_day = 0
    if kind == "weekly":
        try:
            weekday = int(body.get("weekday"))
        except (TypeError, ValueError):
            weekday = -1
        if isinstance(body.get("weekday"), bool) or weekday < 0 or weekday > 6:
            raise HTTPException(400, "Pick a weekday.")
    if kind == "monthly":
        try:
            month_day = int(body.get("day"))
        except (TypeError, ValueError):
            month_day = 0
        if isinstance(body.get("day"), bool) or month_day < 1 or month_day > 31:
            raise HTTPException(400, "Pick a day of the month.")
    return kind, hhmm, weekday, month_day, tz_name


def _auto_out(row) -> dict:
    return {
        "id": row["id"],
        "vendor_id": row["vendor_id"],
        "max_cents": int(row["max_cents"]),
        "lead_days": int(row["lead_days"]),
        "set_at": row["set_at"],
        "set_by": row["set_by"],
        "active": bool(row["active"]),
        "fingerprint": row["fingerprint"],
    }


def _terms_source(body: dict) -> dict | None:
    raw = body.get("terms")
    if isinstance(raw, dict):
        return raw
    keys = (
        "amount_cents", "terms_digest", "payee", "invoice_number",
        "vendor_site", "vendor_host", "pay_site", "account_number",
    )
    if any(body.get(key) not in (None, "") for key in keys):
        return body
    return None


def _term_pick(source: dict, previous, name: str, *alts: str):
    for key in (name, *alts):
        if key in source and source.get(key) not in (None, ""):
            return source.get(key)
    if previous is not None:
        try:
            current = previous[name]
        except (KeyError, IndexError):
            current = ""
        if current not in (None, ""):
            return current
    return ""


def _carry_bill_terms(box: Box, business_id: str, bill_id: str, rev: int) -> None:
    """A status write keeps the saved terms. It cannot replace them from the request."""
    previous = box.db.bill_terms(business_id, bill_id)
    if not previous:
        return
    box.db.put_bill_terms(business_id, bill_id, rev, {
        "amount_cents": int(previous["amount_cents"]),
        "terms_digest": previous["terms_digest"],
        "vendor_id": previous["vendor_id"],
        "due_date": previous["due_date"],
    })


def _save_bill_terms(box: Box, business_id: str, bill_id: str, rev: int, body: dict) -> None:
    """A bill write stores the pay terms at the new rev. A write with no terms keeps them."""
    source = _terms_source(body)
    if source is None:
        _carry_bill_terms(box, business_id, bill_id, rev)
        return
    previous = box.db.bill_terms(business_id, bill_id)
    digest = str(source.get("terms_digest") or "").strip().lower()
    try:
        sealed = payrun.seal_terms(_term_pick(source, previous, "amount_cents"), digest)
    except ValueError:
        box.db.clear_bill_terms(business_id, bill_id)
        return
    box.db.put_bill_terms(business_id, bill_id, rev, {
        **sealed,
        "vendor_id": str(_term_pick(source, previous, "vendor_id") or "")[:80],
        "due_date": str(_term_pick(source, previous, "due_date") or "")[:10],
    })


def _alert_open(box: Box, business_id: str, vendor_id: str, bill_id: str, rule_name: str) -> bool:
    for row in box.db.security_alerts(business_id):
        if row["status"] == "checked" or str(row["rule"] or "") != rule_name:
            continue
        if _alert_matches(row, vendor_id, bill_id):
            return True
    return False


def _auto_block(box: Box, member: dict, rule, terms, bill_id: str) -> str:
    """Why this bill stays on the normal approval path. Empty means the rule applies."""
    if not rule or not rule["active"]:
        return "inactive"
    if expired(rule["set_at"], datetime.now(timezone.utc).date()):
        return "old"
    try:
        cents = int(terms["amount_cents"])
    except (TypeError, ValueError, KeyError):
        return "amount"
    if cents < 0:
        return "amount"
    if cents > int(rule["max_cents"]):
        return "over"
    vendor_id = str(terms["vendor_id"] or "") if "vendor_id" in terms.keys() else ""
    pay = box.db.vendor_pay(member["business_id"], vendor_id) if vendor_id else None
    approved = str(pay["fingerprint"] or "") if pay else ""
    if not approved or approved != str(rule["fingerprint"] or ""):
        return "changed"
    if _alert_open(box, member["business_id"], vendor_id, bill_id, "duplicate"):
        return "duplicate"
    if _alert_open(box, member["business_id"], vendor_id, bill_id, "amount_off"):
        return "amount_off"
    biz = box.db.business(member["business_id"])
    if cents > int(biz["spending_limit_cents"]):
        return "limit"
    gate = int(biz["two_approval_cents"])
    if gate >= 0 and cents > gate:
        return "second"
    person = _switch_on(box, member)
    if person is not None:
        cap = permits.lowest_cap(biz["approver_limit_cents"], person.get("pay_limit"))
        if cap >= 0 and cents > cap:
            return "approver"
    elif _role(box, member) == "approver":
        cap = int(biz["approver_limit_cents"])
        if cap >= 0 and cents > cap:
            return "approver"
    return ""


def _refuse_bad_pay_site(body: dict) -> None:
    """A pay site that is not a host is refused in every mode. Demo adds its own sample rule."""
    if "pay_site" not in body:
        return
    raw = body.get("pay_site")
    if not isinstance(raw, str):
        raise HTTPException(400, "Say which pay site this vendor uses.")
    text = raw.strip()
    if text and not _site_host(text):
        raise HTTPException(400, "Say which pay site this vendor uses.")


def _demo_vendor_site(box: Box, body: dict) -> None:
    if "pay_site" not in body:
        raise HTTPException(400, "Say which pay site this vendor uses.")
    raw = str(body.get("pay_site") or "").strip()
    host = _site_host(raw)
    if raw and not host:
        raise HTTPException(400, "Say which pay site this vendor uses.")
    if not host or host == "example" or host.endswith(".example"):
        return
    sample = (box.sample_host or "").lower()
    if sample and host == sample:
        return
    raise HTTPException(403, "Demo mode can only save the sample biller as a pay site.")


def tick_browser(box: Box, now=None, probe=None) -> bool:
    moment = now or datetime.now(ZoneInfo("UTC"))
    rows = []
    businesses = []

    def load():
        nonlocal businesses
        businesses = list(box.db.businesses())

    _worker_guard("browser-list", load)
    for biz in businesses:
        def one(biz=biz):
            rows.append(_rules_raw(biz).get("keep_awake"))

        _worker_guard("browser", one)
    if not any_awake(rows, moment):
        box.browser_awake = False
        return False
    if probe is not None:
        probe()
        return True
    _probe_browser(box)
    return True


def _probe_browser(box: Box) -> None:
    if not box.browser_url or not box.browser_token:
        box.browser_awake = False
        return
    try:
        BrowserClient(box.browser_url, box.browser_token).wake(limit=8)
        box.browser_awake = True
        note_browser_use(box, "up")
    except BrowserError:
        box.browser_awake = False
        note_browser_use(box, "asleep")


def _require_rules(biz) -> None:
    raw = biz["rules_json"] if "rules_json" in getattr(biz, "keys", lambda: [])() else ""
    try:
        parsed = json.loads(raw if isinstance(raw, str) else "")
    except Exception:
        raise ValueError("rules")
    if not isinstance(parsed, dict):
        raise ValueError("rules")


def _business_zones(box: Box) -> list[str]:
    found = []
    rows = []

    def load():
        nonlocal rows
        rows = list(box.db.businesses())

    _worker_guard("zones", load)
    for biz in rows:
        name = str(biz["briefing_tz"] or "").strip()
        if not name or name in found:
            continue
        try:
            ZoneInfo(name)
        except Exception:
            continue
        found.append(name)
    return found


def _nightly_clock(box: Box) -> None:
    """Compare the server clock with two public Date headers and catch up once."""
    now = datetime.now(timezone.utc)
    result = selfcheck.judge(now, selfcheck.fetch_dates(box.mode))
    selfcheck.save_result(box.db.path, now.isoformat(timespec="seconds"), result["ok"], result["note"])
    rows = []

    def load():
        nonlocal rows
        rows = list(box.db.businesses())

    _worker_guard("self-check-list", load)
    for biz in rows:
        def one(biz=biz):
            box.db.append_activity(biz["id"], "", "self_check", result["note"], "", "")

        _worker_guard("self-check", one)


def _nightly_zone(box: Box, zone_name: str) -> None:
    """Daylight-saving days for this zone. The line names the count, not the events."""
    today = clock.today_in_zone(zone_name)
    changes = selfcheck.dst_changes(zone_name, today, 14)
    note = f"dst {len(changes)} sync off"
    rows = []

    def load():
        nonlocal rows
        rows = list(box.db.businesses())

    _worker_guard("dst-list", load)
    for biz in rows:
        if str(biz["briefing_tz"] or "").strip() != zone_name:
            continue

        def one(biz=biz):
            box.db.append_activity(biz["id"], "", "self_check", note, "", "")

        _worker_guard("dst", one)


def _worker(box: Box):
    state = {"ticks": 0, "day": ""}

    def tick():
        state["ticks"] += 1
        state["day"] = _worker_once(box, state["ticks"], state["day"])

    def nightly():
        _nightly_clock(box)
        state["ticks"] += 1
        state["day"] = _worker_once(box, state["ticks"], state["day"])

    scheduler.serve(
        box.db.path, tick, nightly, lambda zone: _nightly_zone(box, zone), lambda: _business_zones(box),
    )


def _worker_once(box: Box, ticks: int, last_day: str, now_stamp: float | None = None) -> str:
    stamp = time.time() if now_stamp is None else float(now_stamp)
    _worker_guard("sweep", lambda: box.db.sweep_demo(7))

    def settle():
        from agents_a2a import settle_lcai_intents, settle_lcai_pending
        settle_lcai_intents(box.db)
        settle_lcai_pending(box.db)

    _worker_guard("settle", settle)
    _worker_guard("release", lambda: payrun.release_expired(box.db, box.confirm_wait))
    _worker_guard("forms", forms.sweep)
    _worker_guard("forget", payrun.sweep_forgotten)
    # Reminder tests build a desk with no Chrome hub. A running desk has one.
    hub = getattr(box, "hub", None)
    if hub is not None:
        _worker_guard("chrome-dead", hub.sweep_dead)

    def day_step():
        nonlocal last_day
        if not (box.sample_host and (box.mode == "demo" or box.sample_reset)):
            return
        day = clock.today_in_zone(CAP_ZONE).isoformat()
        # The first tick after a start only remembers the day. A start must not clear a company.
        if not last_day:
            last_day = day
            return
        if day != last_day:
            last_day = day
            reset_bills()

    _worker_guard("day", day_step)
    people = []

    def take_people():
        nonlocal people
        people = list(box.db.open_members())

    _worker_guard("members", take_people)
    for person in people:
        def refresh(person=person):
            opened = person["last_open"] if "last_open" in person.keys() else None
            if remindplan.refresh_due(opened, stamp, box.db.last_refresh_at(person["business_id"], person["wallet"])):
                box.db.add_refresh(person["business_id"], person["wallet"], stamp)

        _worker_guard("refresh", refresh)
    companies = []

    def take_companies():
        nonlocal companies
        companies = list(box.db.businesses())

    _worker_guard("companies", take_companies)
    for biz in companies:
        _worker_guard("rules", lambda biz=biz: _require_rules(biz))
    due = []

    def take_due():
        nonlocal due
        due = list(box.db.due_reminders(stamp))

    _worker_guard("due", take_due)
    for row in due:
        def remind(row=row):
            kind = row["kind"] if "kind" in row.keys() else "bill"
            bill = ""
            due = ""
            claimed = False
            money = kind in {"autopay", "ready"}
            hits = box.db.reminder_delivery(row["id"])[1]
            if hits:
                _finish_reminder(box, row["id"])
                return
            if _push_busy_reminder(row["id"]):
                _defer_reminder(box, row, stamp, False)
                return
            if money:
                bill = str(row["bill_id"] or "") if "bill_id" in row.keys() else ""
                due = bill[-10:] if re.fullmatch(r"\d{4}-\d{2}-\d{2}", bill[-10:]) else ""
                if not scheduler.claim_money(box.db.path, row["business_id"], bill, due, kind, stamp):
                    # A finished fire keeps the claim, so the payment stays once.
                    if box.db.reminder_was_sent(row["business_id"], bill, kind):
                        _finish_reminder(box, row["id"])
                        return
                    scheduler.release_money(box.db.path, row["business_id"], bill, due, kind)
                    if not scheduler.claim_money(box.db.path, row["business_id"], bill, due, kind, stamp):
                        _finish_reminder(box, row["id"])
                        return
                claimed = True
            if kind == "autopay":
                text = AUTOPAY_TEXT
            else:
                text = READY_TEXT if kind == "ready" else remindplan.push_text(kind)
            token = _reminder_var.set(row["id"])
            try:
                try:
                    outcome = _push(box, row["business_id"], row["wallet"], text, "reminder")
                except Exception:
                    if claimed:
                        scheduler.release_money(box.db.path, row["business_id"], bill, due, kind)
                    raise
                if outcome is None or outcome.nothing or outcome.sent >= 1:
                    _finish_reminder(box, row["id"])
                    return
                if outcome.pending:
                    _defer_reminder(box, row, stamp, False)
                    return
                tries_now, _hits_now = box.db.reminder_delivery(row["id"])
                if tries_now >= len(_REMINDER_GAPS):
                    # Stop after the last gap. The claim stays so this due is not paid again.
                    _finish_reminder(box, row["id"])
                    return
                if claimed:
                    scheduler.release_money(box.db.path, row["business_id"], bill, due, kind)
                _defer_reminder(box, row, stamp, True)
            finally:
                _reminder_var.reset(token)

        _worker_guard("reminder", remind)
    _worker_guard("briefings", lambda: _send_briefings(box))
    _worker_guard("reports", lambda: _send_report_pushes(box))
    _worker_guard(
        "next",
        lambda: succession.tell(
            box.db, time.time(),
            lambda row, message: box.db.add_security_alert(
                row["business_id"], "warning", "next_line", message, "",
            ),
        ),
    )
    _worker_guard("clock", lambda: _clock_tick(box, stamp))
    if ticks % 8 == 0:
        _worker_guard("browser", lambda: tick_browser(box))
    scheduler.note_tick(box.db.path, stamp)
    return last_day


def _report_messages(body: dict) -> list[dict]:
    if not isinstance(body, dict):
        body = {}
    totals = body.get("totals") if isinstance(body.get("totals"), dict) else {}

    def cents(value) -> int:
        try:
            number = int(value)
        except (TypeError, ValueError):
            return 0
        if isinstance(value, bool) or number < 0 or number > 10_000_000_000:
            return 0
        return number

    def rows(items, prefix: str) -> list[dict]:
        out = []
        for index, row in enumerate((items or [])[:20]):
            if not isinstance(row, dict):
                continue
            raw = str(row.get("id") or "").strip()
            if not re.fullmatch(rf"{prefix}\d{{1,2}}", raw):
                raw = f"{prefix}{index}"
            out.append({"id": raw, "cents": cents(row.get("cents"))})
        return out

    clean = {
        "totals": {
            "spend_cents": cents(totals.get("spend_cents")),
            "open_cents": cents(totals.get("open_cents")),
        },
        "categories": rows(body.get("categories"), "c"),
        "vendors": rows(body.get("vendors"), "v"),
    }
    return [
        {
            "role": "system",
            "content": (
                "Write a short note from these totals and ids. "
                "Not financial or tax advice. Do not state a prediction as a fact. "
                "Use only the numbers and ids in the user message."
            ),
        },
        {"role": "user", "content": json.dumps(clean)},
    ]


def _refuse_contact_plaintext(body: dict) -> None:
    """Ciphertext is opaque. A plaintext note that names a secret is refused."""
    for key in ("notes", "details", "name", "title", "phone", "email"):
        if contacts.notes_blocked(str(body.get(key) or "")):
            raise HTTPException(400, "Leave SSN, pay, and bank numbers out of contacts.")


def _cap_value(box: Box, key: str) -> int:
    stored = box.db.get_setting(key)
    if stored is not None and stored.isdigit():
        return int(stored)
    defaults = {
        "public_job_cap": box.demo_job_cap,
        "public_ask_cap": box.demo_ask_cap,
        "public_lcai_cap": box.demo_lcai_cap,
        "tester_job_cap": box.tester_job_cap,
        "tester_lcai_cap": box.tester_lcai_cap,
    }
    return int(defaults[key])


def _quota_caps(box: Box) -> dict:
    return gateway.caps(box)


def _budget_kind(box: Box, wallet: str) -> str:
    return gateway.budget_kind(box, wallet)


def _caller_ip(request) -> str:
    if request is None:
        return ""
    return limits.count_key(limits.client_key(request.scope))


def _take_quota(box: Box, wallet: str, request, kind: str) -> tuple[str, dict | None]:
    return gateway.take(box, wallet, kind, _caller_ip(request))


def _site_public(public: dict, words: str, checked: bool, findings, extra: dict | None = None) -> dict:
    """What the page may show. The page text stays on the server."""
    source = public if isinstance(public, dict) else {}
    rows = []
    for row in findings or []:
        if not isinstance(row, dict):
            continue
        rows.append({
            "url": str(row.get("url") or "")[:300],
            "quote": str(row.get("quote") or "")[:400],
            "why": str(row.get("why") or "")[:300],
        })
        if len(rows) >= 40:
            break
    body = {
        "ok": True,
        "pages_read": int(source.get("pages_read") or 0),
        "sentence": str(source.get("sentence") or ""),
        "links": source.get("links") or [],
        "plan": str(source.get("plan") or ""),
        "words": str(words or ""),
        "words_checked": bool(checked),
        "findings": rows,
    }
    count = source.get("word_pages")
    if isinstance(count, int) and not isinstance(count, bool):
        body["word_pages"] = count
    if extra:
        body.update(extra)
    return body


def draft_model(box, wallet: str, messages: list) -> dict:
    """One JSON answer for a helper draft. Tests replace this function."""
    return checkedchat.complete(
        _client(box, None, wallet),
        "read",
        messages,
        max_tokens=700,
        require_json=True,
    )


def _site_words(box: Box, wallet: str):
    """One model call per page. The page text is data. A bad answer is no finding."""

    def ask(text, facts, profile, today):
        try:
            answered = checkedchat.complete(
                _client(box, None, wallet),
                "read",
                sitecheck.word_messages(text, facts, profile, today),
                max_tokens=600,
                require_json=True,
            )
        except LightchainError:
            return []
        parsed = answered.get("parsed")
        if isinstance(parsed, list):
            return parsed
        if isinstance(parsed, dict):
            found = parsed.get("findings")
            return found if isinstance(found, list) else []
        return sitecheck.proposed_from(str(answered.get("content") or ""))

    return ask


def _client(box: Box, models: dict | None = None, wallet: str = "", company: str = ""):
    """Pay steps. The gateway is the only constructor of a Lightchain client."""
    return gateway.open_client(box, models, wallet, company)


def _tracked_client(box: Box, business_id: str, wallet: str, models: dict | None = None):
    chosen = models if models is not None else _biz_models(box, business_id)
    return ai_jobs.Tracked(_client(box, chosen, wallet, business_id), box.db, business_id)


SAMPLE_PATHS = (
    "/sign-in", "/account", "/bills", "/two-factor", "/sign-out", "/reset", "/error",
    "/onboarding", "/onboarding-sensitive", "/offsite", "/bank", "/bank.csv", "/traps",
)


def _explicit_mock() -> bool:
    """Key-test and the model list stay on Lightchain unless practice mode is named."""
    return (os.environ.get("BETTY_AI") or "").strip().lower() == "mock"


def _ai_mode() -> str:
    raw = (os.environ.get("BETTY_AI") or "").strip().lower()
    if raw == "live":
        return "live"
    if raw == "mock":
        return "mock"
    if (os.environ.get("LIGHTCHAIN_API_KEY") or "").strip():
        return "live"
    return "mock"


def _login_id(value) -> str:
    text = str(value or "").strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{1,80}", text):
        return text
    return ""


def _site_host(value) -> str:
    return page_host(value)[:200]


def _sample_browser_host(box: Box, host: str) -> bool:
    """The server browser is for the sample biller and the sample supplier. An empty site on the demo is that sample."""
    sample = (box.sample_host or "").lower()
    supplier = _site_host(os.environ.get("SUPPLIER_PUBLIC_URL") or "").lower()
    names = {name for name in (sample, supplier) if name}
    if not host:
        return box.mode == "demo"
    return host.lower() in names


def _browser_choice(box: Box, body: dict) -> dict:
    mode = str(body.get("browser_mode") or "")
    device = str(body.get("device_id") or "")
    host = _site_host(body.get("vendor_site") or "")
    if mode == "chrome" and re.fullmatch(r"[a-f0-9]{16}", device):
        return {"browser_mode": "chrome", "device_id": device, "extension_hub": box.hub}
    # A named site that is not the sample needs the owner's Chrome. No site yet is not a real vendor.
    if _sample_browser_host(box, host) or box.mode == "demo" or not host:
        return {"browser_mode": "server", "device_id": "", "extension_hub": box.hub}
    raise HTTPException(400, "Add the Betty add-on and pair this computer before paying a real vendor.")


def _saved_login_url(box: Box, business_id: str, body: dict) -> str:
    """The sign-in path saved for this login. The policy key stays the host."""
    login_id = _login_id((body or {}).get("login_id"))
    if not login_id:
        return ""
    row = box.db.login_policy(business_id, login_id)
    if not row:
        return ""
    return str(row.get("login_url") or "")


def _policy_flags(box: Box, business_id: str, raw) -> dict:
    """A saved login stays read-only until the owner marks it payable. Kind is never guessed."""
    host = _site_host(raw).lower()
    if not host:
        return {"login_kind": "vendor", "bank_pay_allowed": False}
    rows = [
        row for row in box.db.login_policies(business_id)
        if str(row["host"] or "").lower() == host
    ]
    if not rows:
        return {"login_kind": "vendor", "bank_pay_allowed": False}
    allowed = all(int(row["pay_allowed"] or 0) == 1 for row in rows)
    kinds = {str(row["kind"] or "") for row in rows}
    if kinds == {"bank"}:
        login_kind = "bank"
    elif kinds == {"vendor"}:
        login_kind = "vendor"
    else:
        login_kind = ""
    return {
        "login_kind": login_kind,
        "bank_pay_allowed": allowed if login_kind == "bank" else False,
        "login_payable": allowed,
    }


def _sample_settings_line(box: Box) -> str:
    if box.mode != "demo" and not box.sample_host:
        return "The sample site is off."
    from sample_biller.site import sample_settings_line
    return sample_settings_line()


def note_browser_use(box: Box, state: str) -> None:
    """Remember a browser result from a real use. Health never calls the browser itself."""
    if state in {"up", "asleep", "down"}:
        box.browser_seen = state


def _browser_field(box: Box) -> str:
    seen = getattr(box, "browser_seen", "")
    if seen in {"up", "asleep", "down"}:
        return seen
    if not (box.browser_url or "").strip() or not str(box.browser_token or "").strip():
        return "down"
    return "asleep"


def _refuse_down_browser(box: Box) -> None:
    if box.browser_url and box.browser_token and _browser_field(box) == "down":
        raise HTTPException(503, "Betty's browser is down. We'll retry; try again in a few minutes.")


def _log_step_blocked(box: Box, member: dict, exc) -> None:
    rule = str(getattr(exc, "rule", "") or "")
    if not rule:
        return
    host = str(getattr(exc, "host", "") or "")[:80]
    box.db.append_activity(
        member["business_id"], member["wallet"], "step_blocked", f"{rule}|{host}"[:120], "", "",
    )


def _backup_snapshot(box: Box, business_id: str) -> dict:
    records = []
    for row in box.db.records(business_id):
        records.append({
            "id": row["id"],
            "kind": row["kind"],
            "iv": row["iv"],
            "ciphertext": row["ciphertext"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "rev": int(row["rev"] or 1),
            "audience": _row_audience(row),
            "secret_iv": row["secret_iv"] if "secret_iv" in row.keys() else "",
            "secret_ciphertext": row["secret_ciphertext"] if "secret_ciphertext" in row.keys() else "",
        })
        if row["kind"] == "helper":
            records[-1]["writer"] = str(row["writer"] or "")
    members = []
    for row in box.db.members(business_id):
        members.append({
            "wallet": row["wallet"],
            "role": row["role"],
            "status": row["status"],
            "public_key": row["public_key"] or "",
            "wrapped_private": row["wrapped_private"] or "",
            "wrapped_bdk": row["wrapped_bdk"] or "",
            "wrapped_odk": row["wrapped_odk"] or "" if row["role"] == "owner" else "",
            "bdk_sealer": row["bdk_sealer"] if "bdk_sealer" in row.keys() else "",
            "odk_sealer": (row["odk_sealer"] if "odk_sealer" in row.keys() else "") if row["role"] == "owner" else "",
            "vault_salt": row["vault_salt"] or "",
            "vault_domain": row["vault_domain"] or "",
            "vault_scheme": row["vault_scheme"] or "",
        })
    def activity_rows():
        for row in box.db.iter_activity(business_id):
            yield {
                "business_id": row["business_id"],
                "ts": row["ts"],
                "wallet": row["wallet"],
                "action": row["action"],
                "target": row["target"] or "",
                "prev_hash": row["prev_hash"],
                "entry_hash": row["entry_hash"],
                "details_iv": row["details_iv"] or "",
                "details_ct": row["details_ct"] or "",
                "rev": row["rev"] or "",
                "promise": row["promise"] if "promise" in row.keys() else "",
            }

    activity = activity_rows()
    biz = box.db.business(business_id)
    rules = {
        "rules_json": biz["rules_json"],
        "auto_rules": [dict(row) for row in box.db.auto_rules(business_id)],
        "schedules": [dict(row) for row in box.db.report_schedules(business_id)],
    }
    papers = paperstore.backup_meta(box.db, business_id)

    def paper_piece(paper_id, part, n):
        return paperstore.piece_bytes(box.db, business_id, paper_id, part, n)

    return {
        "records": records,
        "members": members,
        "activity": activity,
        "rules": rules,
        "papers": papers,
        "paper_piece": paper_piece,
        "drawers": paperstore.backup_drawers(box.db, business_id),
        "hurry": hurrystore.backup_hurry(box.db, business_id),
        "codes": hurrystore.backup_codes(box.db, business_id),
    }


def _eastern_midnight() -> float:
    return clock.local_epoch(clock.today_in_zone(CAP_ZONE), 0, 0, CAP_ZONE)


def _host_only(value: str) -> str:
    raw = (value or "").strip().lower()
    raw = raw.split("/")[0]
    if raw.startswith("["):
        end = raw.find("]")
        return raw[1:end] if end > 1 else ""
    return raw.split(":")[0]


def _request_host(request: Request) -> str:
    return _host_only(request.headers.get("host") or "")


def _app_door(path: str) -> bool:
    """Betty's own routes. The sample-biller host does not serve these."""
    if path == "/api" or path.startswith("/api/"):
        return True
    if path == "/a2a" or path.startswith("/a2a/"):
        return True
    return path == "/.well-known/agent-card.json"


def _sample_path(path: str) -> bool:
    for prefix in SAMPLE_PATHS:
        if path == prefix or path.startswith(prefix + "/"):
            return True
    return False


def _public_repo() -> str:
    raw = (os.environ.get("PUBLIC_REPO_URL") or "").strip()
    if raw.startswith("https://") and not any(ch in raw for ch in " \"'<>"):
        return raw
    return ""


def _closed_page() -> HTMLResponse:
    repo = _public_repo()
    if repo:
        safe = html.escape(repo, quote=True)
        link = (
            f"<p>Run your own copy: <a href=\"{safe}\">{safe}</a></p>"
            "<p>The README in that repo explains how to run a copy.</p>"
        )
    else:
        link = "<p>Run your own copy. The README explains how.</p>"
    html_page = (
        "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
        "<title>Agent Betty demo</title><style>"
        "body{margin:0;min-height:100vh;display:grid;place-items:center;background:#14152c;color:#e9eaff;font-family:Georgia,serif}"
        "main{max-width:36rem;padding:2rem}a{color:#ccceef}</style></head><body><main>"
        "<h1>The Agent Betty demo has ended.</h1>"
        f"{link}"
        "</main></body></html>"
    )
    return HTMLResponse(html_page, status_code=200, media_type="text/html; charset=utf-8")


async def _forward_sample(request: Request):
    from sample_biller.site import app as sample_app

    body = await request.body()
    scope = dict(request.scope)
    scope["app"] = sample_app
    sent = {"status": 500, "headers": [], "body": b""}

    async def receive():
        return {"type": "http.request", "body": body, "more_body": False}

    async def send(message):
        if message["type"] == "http.response.start":
            sent["status"] = message["status"]
            sent["headers"] = list(message.get("headers") or [])
        elif message["type"] == "http.response.body":
            sent["body"] += message.get("body") or b""

    try:
        await sample_app(scope, receive, send)
    except Exception:
        return JSONResponse({"detail": "The sample biller did not answer."}, status_code=502)
    response = Response(content=sent["body"], status_code=int(sent["status"]))
    if "content-type" in response.headers:
        del response.headers["content-type"]
    for key, value in sent["headers"]:
        name = key.decode("latin-1") if isinstance(key, (bytes, bytearray)) else str(key)
        val = value.decode("latin-1") if isinstance(value, (bytes, bytearray)) else str(value)
        if name.lower() in {"content-length", "transfer-encoding"}:
            continue
        response.headers.append(name, val)
    return response


def _unlocked_list(biz) -> list[str]:
    if not biz:
        return []
    try:
        rows = json.loads(biz["unlocked_json"] or "[]")
    except (TypeError, json.JSONDecodeError, KeyError):
        return []
    if not isinstance(rows, list):
        return []
    out = []
    for item in rows:
        text = str(item or "").strip()
        if text and text not in out and len(text) <= 80:
            out.append(text)
    return out


def _merged_pay_tested(box: Box, biz) -> list[str]:
    seen = []
    for item in list(box.pay_tested) + _unlocked_list(biz):
        if item not in seen:
            seen.append(item)
    return seen


def _budget_milli(biz) -> int:
    if not biz or "ai_budget_milli" not in biz.keys():
        return 0
    try:
        return max(0, int(biz["ai_budget_milli"] or 0))
    except (TypeError, ValueError):
        return 0


def _check_map(biz) -> dict:
    raw = "{}"
    if biz is not None and "model_checks_json" in biz.keys():
        raw = biz["model_checks_json"] or "{}"
    try:
        parsed = json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        return {}
    if not isinstance(parsed, dict):
        return {}
    out = {}
    for key, value in parsed.items():
        name = str(key or "").strip()
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}", name):
            continue
        status = str(value.get("status") or "") if isinstance(value, dict) else ""
        job_id = str(value.get("job_id") or "")[:80] if isinstance(value, dict) else ""
        if status not in ("works", "failed"):
            continue
        out[name] = {"status": status, "job_id": job_id}
    return out


def _check_badges(box: Box, business_id: str) -> dict:
    saved = _check_map(box.db.business(business_id))
    return {name: badge(row["status"]) for name, row in saved.items()}


def _save_check(box: Box, business_id: str, model: str, status: str, job_id: str) -> None:
    saved = _check_map(box.db.business(business_id))
    saved[model] = {"status": status, "job_id": (job_id or "")[:80]}
    if len(saved) > 80:
        saved = dict(list(saved.items())[-80:])
    box.db.update_business(business_id, model_checks_json=json.dumps(saved))


def _lcai_milli(value) -> int:
    text = str(value if value is not None else "").strip()
    if not re.fullmatch(r"\d{1,5}(\.\d{1,3})?", text):
        raise HTTPException(400, "Enter the daily AI budget in LCAI.")
    milli = int(round(float(text) * 1000))
    if milli > 10_000_000:
        raise HTTPException(400, "Enter the daily AI budget in LCAI.")
    return milli


def _budget_view(box: Box, member: dict, write_alert: bool) -> dict:
    biz = box.db.business(member["business_id"])
    milli, jobs = box.db.lcai_snapshot(utc_day())
    tester_milli, tester_jobs = box.db.lcai_snapshot(utc_day(), "tester_lcai")
    owner_milli = _budget_milli(biz)
    public_cap = _cap_value(box, "public_lcai_cap")
    message = budget_message(box.mode, milli, public_cap, owner_milli, box.account_cache)
    if write_alert and message:
        _ensure_budget_alert(box, member, message)
    cap = public_cap if box.mode == "demo" else round(owner_milli / 1000, 3)
    return {
        "near": bool(message),
        "message": message,
        "spent_lcai": round((milli + tester_milli) / 1000, 3),
        "jobs": jobs + tester_jobs,
        "cap_lcai": cap,
        "budget_lcai": round(owner_milli / 1000, 3),
    }


def _stamp_cap_day(ts: str) -> str:
    """The cap day of a stored UTC stamp. Spend and this alert share that day."""
    try:
        moment = datetime.fromisoformat(str(ts or "").strip().replace("Z", "+00:00"))
    except ValueError:
        return ""
    return cap_day(moment)


def _ensure_budget_alert(box: Box, member: dict, message: str) -> None:
    today = utc_day()
    for row in box.db.security_alerts(member["business_id"]):
        if row["rule"] == "ai_budget" and _stamp_cap_day(row["ts"]) == today and row["status"] == "open":
            return
    box.db.add_security_alert(member["business_id"], "warning", "ai_budget", message, member["wallet"])


def _biz_models(box: Box, business_id: str) -> dict:
    models = dict(box.models)
    biz = box.db.business(business_id)
    if not biz:
        return models
    for key in ("pay", "read", "review", "chat"):
        models[key] = automodel.resolve_saved(biz[f"model_{key}"])
    return models


_WIDE_RULES = {"pin_fail", "team_change", "log_chain", "log_broken"}
_PAY_ALERT_RULES = {"duplicate", "vendor_changed", "amount_off", "paid_unconfirmed"}
_VENDOR_ALERT_RULES = {"duplicate", "vendor_changed"}
_PAID_LOG = {"bill_mark_hand", "bill_paid", "bill_stamp"}


def _rules_map(biz) -> dict:
    if not biz:
        return {}
    try:
        raw = json.loads(biz["rules_json"] or "{}")
    except (TypeError, ValueError):
        return {}
    return raw if isinstance(raw, dict) else {}


def _rule_on(rules: dict, key: str) -> bool:
    item = rules.get(key)
    if not isinstance(item, dict):
        return True
    return item.get("on") is not False


def _rule_number(rules: dict, key: str, fallback: int) -> int:
    item = rules.get(key)
    if not isinstance(item, dict):
        return fallback
    try:
        return int(item.get("threshold"))
    except (TypeError, ValueError):
        return fallback


def _day_gap(left, right):
    try:
        start = date.fromisoformat(str(left or "")[:10])
        end = date.fromisoformat(str(right or "")[:10])
    except ValueError:
        return None
    return abs((end - start).days)


def _median_cents(values: list[int]) -> int:
    ordered = sorted(int(item) for item in values)
    if not ordered:
        return 0
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) // 2


def _alert_covers(rows, rule: str, bills: list[str]) -> bool:
    """An open, snoozed, or checked row for these bills is enough. Do not stack another."""
    wanted = {item for item in bills if item}
    if not wanted:
        return False
    for row in rows:
        if str(row["rule"] or "") != rule or str(row["status"] or "") == "dismissed":
            continue
        have = {part for part in str(row["bill_ids"] or "").split(",") if part}
        if wanted <= have:
            return True
    return False


def _require_separate(box: Box, member: dict, bill_id: str, body: dict) -> str:
    """Refuse a repeated invoice until the owner confirms it is a separate bill.

    Returns the matched bill id when this save is that confirmation.
    """
    match = _same_invoice(box, member["business_id"], bill_id, body)
    if not match:
        return ""
    if not body.get("separate"):
        paid = {
            str(row["target"] or "")
            for row in box.db.activity(member["business_id"])
            if str(row["action"] or "") in _PAID_LOG and str(row["target"] or "")
        }
        other_id = str(match["bill_id"])
        raise HTTPException(409, {
            "code": "same_invoice",
            "message": "This matches a bill already on file.",
            "match": {
                "id": other_id,
                "amount_cents": int(match["amount_cents"]),
                "due_date": str(match["due_date"] or ""),
                "paid": other_id in paid,
            },
        })
    if member["role"] != "owner":
        raise HTTPException(403, "Owner only")
    _check_pin(box, member, body.get("payment_pin"))
    return str(match["bill_id"])


def _same_invoice(box: Box, business_id: str, bill_id: str, body: dict):
    source = _terms_source(body)
    if source is None:
        return None
    rules = _rules_map(box.db.business(business_id))
    if not _rule_on(rules, "duplicate"):
        return None
    vendor = str(source.get("vendor_id") or "")
    identity = str(source.get("terms_digest") or "").strip().lower()
    if not identity:
        identity = invoice_key(str(source.get("invoice_number") or ""))
    window = _rule_number(rules, "duplicate", 7)
    matches = same_saved_bills(
        list(box.db.bill_terms_all(business_id)),
        vendor=vendor,
        identity=identity,
        due=str(source.get("due_date") or ""),
        skip_id=bill_id,
        window=window,
        identity_of=lambda row: str(_stored_identity(row) or "").strip().lower(),
        vendor_of=lambda row: row["vendor_id"],
        due_of=lambda row: row["due_date"],
        id_of=lambda row: row["bill_id"],
    )
    return matches[0] if matches else None


def _stored_identity(row) -> str:
    """Normalized invoice key, or the stored digest once the invoice text is gone."""
    try:
        names = row.keys()
    except Exception:
        names = ()
    if "terms_digest" in names and str(row["terms_digest"] or ""):
        return str(row["terms_digest"])
    if "invoice_number" in names:
        return invoice_key(str(row["invoice_number"] or ""))
    return ""


def _paid_ids(box: Box, business_id: str) -> set[str]:
    return {
        str(row["target"] or "")
        for row in box.db.activity(business_id)
        if str(row["action"] or "") in _PAID_LOG and str(row["target"] or "")
    }


def _amount_is_off(box: Box, business_id: str, vendor_id: str, bill_id: str, cents) -> bool:
    """The stored amount-off rule. A request flag is not read."""
    vendor = str(vendor_id or "")
    paid = _paid_ids(box, business_id)
    if not vendor or str(bill_id or "") in paid:
        return False
    rules = _rules_map(box.db.business(business_id))
    if not _rule_on(rules, "amount_off"):
        return False
    history = [
        int(row["amount_cents"])
        for row in box.db.bill_terms_all(business_id)
        if str(row["vendor_id"] or "") == vendor and str(row["bill_id"]) in paid and int(row["amount_cents"]) > 0
    ]
    if len(history) < 3:
        return False
    mid = _median_cents(history)
    pct = _rule_number(rules, "amount_off", 50)
    try:
        value = int(cents)
    except (TypeError, ValueError):
        return False
    return bool(mid and abs(value - mid) * 100 > mid * pct)


def _open_structural_alerts(box: Box, member: dict, bill_id: str) -> None:
    """Duplicate and amount-off come from saved terms. A pay body cannot invent them.

    A duplicate is the same vendor and the same invoice identity. The terms key
    is that identity plus the amount, so it is included. A vendor pay-site change
    stays on the payment fingerprint, not a second check here.
    """
    if not bill_id:
        return
    business_id = member["business_id"]
    rules = _rules_map(box.db.business(business_id))
    rows = list(box.db.bill_terms_all(business_id))
    mine = next((row for row in rows if str(row["bill_id"]) == bill_id), None)
    if mine is None:
        return
    activity = list(box.db.activity(business_id))
    confirmed = any(
        str(row["action"] or "") == "bill_separate" and str(row["target"] or "") == bill_id
        for row in activity
    )
    open_rows = list(box.db.security_alerts(business_id))
    vendor = str(mine["vendor_id"] or "")
    identity = _stored_identity(mine)
    if not confirmed and _rule_on(rules, "duplicate") and vendor and identity:
        window = _rule_number(rules, "duplicate", 7)
        matches = same_saved_bills(
            rows, vendor=vendor, identity=identity, due=str(mine["due_date"] or ""),
            skip_id=bill_id, window=window, identity_of=_stored_identity,
            vendor_of=lambda row: row["vendor_id"], due_of=lambda row: row["due_date"],
            id_of=lambda row: row["bill_id"],
        )
        for other in matches:
            pair = sorted([bill_id, str(other["bill_id"])])
            if _alert_covers(open_rows, "duplicate", pair):
                continue
            box.db.add_security_alert(
                business_id, "critical", "duplicate",
                "Same invoice on two bills",
                member["wallet"], vendor, ",".join(pair),
            )
            open_rows = list(box.db.security_alerts(business_id))
    if not _amount_is_off(box, business_id, vendor, bill_id, mine["amount_cents"]):
        return
    if _alert_covers(open_rows, "amount_off", [bill_id]):
        return
    box.db.add_security_alert(
        business_id, "warning", "amount_off",
        "Amount is off",
        member["wallet"], vendor, bill_id,
    )


def _alert_token(value) -> str:
    text = str(value or "")
    if re.fullmatch(r"[A-Za-z0-9_.:-]{1,80}", text):
        return text
    return ""


def _clean_bill_alerts(raw) -> list:
    if not isinstance(raw, list):
        return []
    cleaned = []
    for item in raw[:12]:
        if not isinstance(item, dict):
            continue
        rule = str(item.get("rule") or "")[:40]
        if rule not in {"duplicate", "vendor_changed", "amount_off", "paid_unconfirmed"}:
            continue
        ids = []
        values = item.get("bill_ids") if isinstance(item.get("bill_ids"), list) else []
        for value in values[:20]:
            token = _alert_token(value)
            if token:
                ids.append(token)
        cleaned.append({
            "id": str(item.get("id") or "")[:80],
            "rule": rule,
            "name": " ".join(str(item.get("name") or "").split())[:120],
            "vendor_id": _alert_token(item.get("vendor_id")),
            "bill_ids": ids,
        })
    return cleaned


def _row_scope(row):
    try:
        names = row.keys()
    except Exception:
        names = ()
    scope_vendor = str(row["vendor_id"] or "") if "vendor_id" in names else ""
    raw = str(row["bill_ids"] or "") if "bill_ids" in names else ""
    scope_bills = [part for part in raw.split(",") if part]
    return scope_vendor, scope_bills


def _alert_matches(row, vendor_id: str, bill_id: str) -> bool:
    """Named bills only. A vendor match is for a vendor rule or a critical alert on that vendor."""
    rule = str(row["rule"] or "")
    critical = row["severity"] == "critical"
    scope_vendor, scope_bills = _row_scope(row)
    wide = rule in _WIDE_RULES or (not scope_vendor and not scope_bills)
    named = bool(bill_id) and bill_id in scope_bills
    same_vendor = bool(scope_vendor) and scope_vendor == vendor_id and (
        critical or rule in _VENDOR_ALERT_RULES
    )
    return bool(wide or named or same_vendor)


def _security_blocks(box: Box, business_id: str, vendor_id: str, bill_id: str) -> list:
    hits = []
    for row in box.db.security_alerts(business_id):
        if row["status"] == "checked":
            continue
        rule = str(row["rule"] or "")
        critical = row["severity"] == "critical"
        if not critical and rule not in _PAY_ALERT_RULES:
            continue
        if not _alert_matches(row, vendor_id, bill_id):
            continue
        hits.append({
            "id": row["id"],
            "rule": rule,
            "name": " ".join(str(row["message"] or rule).split())[:120],
        })
    return hits


def _forbidden(path: str) -> bool:
    raw = path.split("?", 1)[0]
    if ".." in raw or "\\" in raw:
        return True
    name = raw.lstrip("/").lower()
    if name.startswith("data/") or name == "data" or "/data/" in f"/{name}":
        return True
    base = Path(name).name
    if base in {"server.py", ".env", "dockerfile", "docker-compose.yml"} or base.startswith(".env"):
        return True
    if base.endswith((".py", ".db", ".sqlite", ".sqlite3", ".pem", ".key")):
        return True
    return False


def _share_title(title: str) -> str:
    if "Agent Betty" in title:
        return title
    return title + " | Agent Betty"


def _home_words(box: Box) -> tuple[str, str]:
    if box.mode == "demo":
        return (
            "Agent Betty: AI Bill-Pay Agent Demo on Lightchain AI",
            "Try Agent Betty, an AI agent for a small business's bills, running on Lightchain AI. "
            "This demo uses sample data and pretend money. No real payment is made.",
        )
    return ("Agent Betty", "Self-hosted business bill-pay agent on Lightchain AIVM")


SITEMAP_PATHS = ("/", "/addons", "/cost", "/wallet", "/README.md", "/SECURITY.md", "/notice")


def _share_origin(box: Box, request: Request | None) -> str:
    """The demo keeps its public site. A self-hosted copy uses its own address."""
    if box.public_url_set or box.mode == "demo":
        return box.public_url
    origin = str(request.base_url).rstrip("/") if request is not None else ""
    if origin:
        box.request_origin = origin
        return origin
    return str(box.request_origin or "")


def _share_response(box: Box, filename: str, url_path: str, request: Request | None = None) -> HTMLResponse:
    html = (STATIC / filename).read_text(encoding="utf-8")
    origin = _share_origin(box, request)
    image = origin + "/og-image.png?v=" + BUILD
    page = origin + url_path
    title, description = _home_words(box)
    canonical = '<link rel="canonical" href="' + page + '">' if origin else ""
    html = (
        html.replace("__BETTY_OG_IMAGE__", image)
        .replace("__BETTY_OG_URL__", page)
        .replace("__BETTY_TITLE__", _esc_html(title))
        .replace("__BETTY_DESCRIPTION__", _esc_html(description))
        .replace("__BETTY_CANONICAL__", canonical)
    )
    response = HTMLResponse(html, media_type="text/html; charset=utf-8")
    response.headers["Cache-Control"] = "no-cache"
    return response


def _index_response(box: Box, request: Request | None = None) -> HTMLResponse:
    return _share_response(box, "index.html", "/", request)


def _esc_html(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _sitemap_xml(origin: str) -> str:
    rows = ["<url><loc>" + _esc_html(origin + path) + "</loc></url>" for path in SITEMAP_PATHS]
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        + "".join(rows)
        + "</urlset>"
    )


def _robots_txt(box: Box) -> str:
    lines = ["User-agent: *", "Allow: /", ""]
    if box.mode == "demo":
        origin = _share_origin(box, None).rstrip("/")
        lines.append("Sitemap: " + origin + "/sitemap.xml")
        lines.append("")
    return "\n".join(lines)


def _heading_id(title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return slug or "section"


def _inline_md(text: str) -> str:
    """Escape, then turn inline code, safe links, and bold into tags. No raw HTML."""
    safe = _esc_html(text)
    safe = re.sub(r"`([^`]+)`", lambda match: "<code>" + match.group(1) + "</code>", safe)

    def link(match):
        label, url = match.group(1), match.group(2)
        if url.startswith(("https://", "http://", "/", "#")) or re.fullmatch(r"[A-Za-z0-9_./-]+", url):
            if url.startswith("//"):
                return match.group(0)
            return '<a href="' + url + '">' + label + "</a>"
        return match.group(0)

    safe = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, safe)
    safe = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", safe)
    return safe


def _public_frame(
    title: str,
    content: str,
    *,
    box: Box,
    request: Request | None = None,
    path: str = "",
    description: str = "",
    body_class: str = "public-page",
    wrap: bool = True,
) -> HTMLResponse:
    """Every public text page: home, a way back, the text, the footer, the viewport."""
    slug = _heading_id(title)
    inner = (
        f'<main class="public-text"><h1 id="{slug}">{_esc_html(title)}</h1>{content}</main>'
        if wrap else content
    )
    share_title = _share_title(title)
    origin = _share_origin(box, request) if path else ""
    page = origin + path if path else ""
    canonical = '<link rel="canonical" href="' + page + '">' if path and origin else ""
    share = ""
    if description and path:
        image = origin + "/og-image.png?v=" + BUILD
        titled = _esc_html(share_title)
        desc = _esc_html(description)
        share = (
            f'<meta name="description" content="{desc}">'
            f'<meta property="og:title" content="{titled}">'
            f'<meta property="og:description" content="{desc}">'
            f'<meta property="og:image" content="{image}">'
            f'<meta property="og:image:width" content="1200">'
            f'<meta property="og:image:height" content="630">'
            f'<meta property="og:url" content="{page}">'
            f'<meta property="og:type" content="website">'
            f'<meta name="twitter:card" content="summary_large_image">'
            f'<meta name="twitter:title" content="{titled}">'
            f'<meta name="twitter:description" content="{desc}">'
            f'<meta name="twitter:image" content="{image}">'
        )
    html = (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{_esc_html(share_title)}</title>"
        f"{canonical}"
        f'<link rel="icon" href="/icons/favicon.png?v={BUILD}" type="image/png">'
        f'<link rel="stylesheet" href="/css/app.css?v={BUILD}">'
        f"{share}</head>"
        f'<body class="{body_class}"{" data-demo=\"1\"" if box.mode == "demo" else ""}>'
        '<header class="public-bar">'
        '<a class="public-home" href="/">Agent Betty</a>'
        '<a class="public-back" href="/">← Back to Agent Betty</a>'
        "</header>"
        f"{inner}"
        '<div id="site-footer"></div>'
        f'<script type="module" src="/js/public-page.js?v={BUILD}"></script>'
        "</body></html>"
    )
    response = HTMLResponse(html, media_type="text/html; charset=utf-8")
    response.headers["Cache-Control"] = "no-cache"
    return response


def _markdown_section(text: str, heading: str) -> str:
    lines = text.splitlines()
    marker = "## " + heading
    start = None
    for index, line in enumerate(lines):
        if line.strip() == marker:
            start = index + 1
            break
    if start is None:
        raise HTTPException(404, "Not found")
    end = len(lines)
    for index in range(start, len(lines)):
        if lines[index].startswith("## "):
            end = index
            break
    return "\n".join(lines[start:end])


def _markdown_body(text: str, *, skip_title: bool = False) -> str:
    lines = text.splitlines()
    if skip_title:
        for index, line in enumerate(lines):
            if not line.strip():
                continue
            if line.startswith("# ") and not line.startswith("## "):
                lines = lines[index + 1:]
            break
    parts: list[str] = []
    in_code = False
    para: list[str] = []
    items: list[str] = []
    ordered = False

    def flush_para() -> None:
        if para:
            parts.append("<p>" + _inline_md(" ".join(para)) + "</p>")
            para.clear()

    def flush_items() -> None:
        nonlocal ordered
        if not items:
            return
        tag = "ol" if ordered else "ul"
        parts.append("<" + tag + ">" + "".join("<li>" + _inline_md(item) + "</li>" for item in items) + "</" + tag + ">")
        items.clear()
        ordered = False

    for line in lines:
        if line.startswith("```"):
            flush_para()
            flush_items()
            if in_code:
                parts.append("</pre>")
                in_code = False
            else:
                parts.append("<pre><code>")
                in_code = True
            continue
        if in_code:
            parts.append(_esc_html(line) + "\n")
            continue
        if line.startswith("### "):
            flush_para()
            flush_items()
            heading = line[4:].strip()
            parts.append(f"<h3 id=\"{_heading_id(heading)}\">{_inline_md(heading)}</h3>")
            continue
        if line.startswith("## "):
            flush_para()
            flush_items()
            heading = line[3:].strip()
            parts.append(f"<h2 id=\"{_heading_id(heading)}\">{_inline_md(heading)}</h2>")
            continue
        if line.startswith("# "):
            flush_para()
            flush_items()
            parts.append("<h1>" + _inline_md(line[2:].strip()) + "</h1>")
            continue
        if line.startswith("- "):
            flush_para()
            if ordered:
                flush_items()
            ordered = False
            items.append(line[2:].strip())
            continue
        numbered = re.match(r"^\d+\. (.+)$", line)
        if numbered:
            flush_para()
            if items and not ordered:
                flush_items()
            ordered = True
            items.append(numbered.group(1).strip())
            continue
        if line.startswith("|"):
            flush_para()
            flush_items()
            parts.append("<p>" + _inline_md(line) + "</p>")
            continue
        if not line.strip():
            flush_para()
            flush_items()
            continue
        flush_items()
        para.append(line.strip())
    flush_para()
    flush_items()
    if in_code:
        parts.append("</code></pre>")
    return "".join(parts)


def _guide_html(box: Box, request: Request | None) -> HTMLResponse:
    text = (BASE / "README.md").read_text(encoding="utf-8")
    return _public_frame(
        "Developer guide",
        _markdown_body(text, skip_title=True),
        box=box,
        request=request,
        path="/README.md",
        description="Developer guide for a copy of Agent Betty you run yourself.",
    )


def _security_html(box: Box, request: Request | None) -> HTMLResponse:
    text = (BASE / "SECURITY.md").read_text(encoding="utf-8")
    return _public_frame(
        "Security",
        _markdown_body(text, skip_title=True),
        box=box,
        request=request,
        path="/SECURITY.md",
        description="What Agent Betty stores, and what stays on your computer.",
    )


def _cost_html(box: Box, request: Request | None) -> HTMLResponse:
    import costfacts

    return _public_frame(
        "What it costs to run",
        costfacts.page_html(),
        box=box,
        request=request,
        path="/cost",
        description="What the demo costs a visitor, and what your own copy costs.",
    )


def _notice_html(box: Box, request: Request | None) -> HTMLResponse:
    name = "notice-demo.html" if box.mode == "demo" else "notice.html"
    content = (STATIC / name).read_text(encoding="utf-8")
    return _public_frame(
        "Terms",
        content,
        box=box,
        request=request,
        path="/notice",
        description="Terms for Agent Betty.",
    )


def _wallet_html(box: Box, request: Request | None) -> HTMLResponse:
    coins = "This demo needs no coins in it." if box.mode == "demo" else "Signing in does not spend coins."
    content = (
        "<p>To sign in you need a wallet. A wallet is a free app or browser add-on that proves it is you, like a key.</p>"
        f"<p>{coins}</p>"
        "<p>MetaMask is one that works with Betty in a computer browser.</p>"
        '<p><a href="https://metamask.com/download" target="_blank" rel="noopener">https://metamask.com/download</a></p>'
        "<p>Use this link. Copies of this page exist that steal wallets.</p>"
        "<p>Never type your recovery phrase into any website. Betty never asks for it.</p>"
        "<p>A recovery phrase is the list of words that can open a wallet. "
        "Anyone who has those words can take what the wallet holds.</p>"
        "<p>Then come back and press Sign in.</p>"
    )
    return _public_frame(
        "How to get a wallet",
        content,
        box=box,
        request=request,
        path="/wallet",
        description="How to get a wallet to sign in to Agent Betty.",
    )


def _addon_groups() -> list[tuple[str, str]]:
    """The one group list lives in addons.js. The page headings are that list."""
    text = (STATIC / "js" / "addons.js").read_text(encoding="utf-8")
    marker = "export const ADDON_GROUPS = "
    start = text.index(marker)
    end = text.index("];", start)
    return re.findall(r'\["([a-z0-9-]+)", "([^"]*)"\]', text[start:end])


def _addon_anchors() -> str:
    tabs = []
    blocks = []
    for group_id, label in _addon_groups():
        safe_id = _esc_html(group_id)
        safe_label = _esc_html(label)
        tabs.append(f'<a class="btn ghost" role="tab" href="#addon-{safe_id}">{safe_label}</a>')
        blocks.append(
            f'<h2 class="addon-span" id="addon-{safe_id}">{safe_label}</h2>'
            f'<div data-addon-group="{safe_id}"></div>'
        )
    nav = '<div class="section-tabs" role="tablist" aria-label="Add-on groups">' + "".join(tabs) + "</div>"
    return nav + "".join(blocks)


def _addons_html(box: Box, request: Request | None) -> HTMLResponse:
    content = (STATIC / "addons.html").read_text(encoding="utf-8")
    content = content.replace("</main>", _addon_anchors() + "</main>", 1)
    return _public_frame(
        "Add-ons you can build",
        content,
        box=box,
        request=request,
        path="/addons",
        description="Add-ons you can build for Agent Betty in your own copy.",
        body_class="public-page public-addons",
        wrap=False,
    )


def _file(name: str) -> FileResponse:
    rel = name.lstrip("/")
    if not rel or rel.endswith("/"):
        raise HTTPException(404, "Not found")
    if rel == "lists/public_suffix_list.dat":
        full = (BASE / "lists" / "public_suffix_list.dat").resolve()
        if full.parent != (BASE / "lists").resolve() or not full.is_file():
            raise HTTPException(404, "Not found")
        response = FileResponse(full, media_type="text/plain; charset=utf-8")
        response.headers["Cache-Control"] = "no-cache"
        return response
    root = STATIC.resolve()
    full = (root / rel).resolve()
    if not full.is_relative_to(root) or not full.is_file() or full.name.startswith("."):
        raise HTTPException(404, "Not found")
    if full.suffix.lower() in {".py", ".db", ".sqlite", ".pem", ".key"}:
        raise HTTPException(404, "Not found")
    media = {
        ".html": "text/html; charset=utf-8",
        ".js": "text/javascript; charset=utf-8",
        ".mjs": "text/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".svg": "image/svg+xml",
        ".png": "image/png",
        ".woff2": "font/woff2",
        ".txt": "text/plain; charset=utf-8",
        ".md": "text/plain; charset=utf-8",
        ".ico": "image/x-icon",
        ".json": "application/manifest+json" if full.name == "manifest.json" else "application/json",
        ".webmanifest": "application/manifest+json",
    }.get(full.suffix.lower(), "application/octet-stream")
    response = FileResponse(full, media_type=media)
    if _no_cache(rel):
        response.headers["Cache-Control"] = "no-cache"
    return response


# These two files run alone, off the page, and unpack scanned pages. Only they may load compiled code.
PAPER_WORKERS = {"vendor/pdfjs/pdf.worker.min.mjs", "vendor/tesseract/worker.min.js"}
PAPER_WORKER_CSP = "default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; connect-src 'self'"


def _no_cache(path: str) -> bool:
    name = path.rsplit("/", 1)[-1].lower()
    suffix = Path(name).suffix.lower()
    return name in {"", "index.html", "sw.js"} or suffix in {".js", ".css", ".json", ".webmanifest"}


def _profile_field_names(body: dict) -> list[str]:
    raw = body.get("fields")
    if not isinstance(raw, list) or not raw:
        raise HTTPException(400, "Name the profile fields.")
    names = []
    for item in raw[:24]:
        name = str(item or "")
        if name not in PROFILE_FIELDS or name in names:
            raise HTTPException(400, "Unknown profile field.")
        names.append(name)
    return names


def _write_profile_change(box: Box, member: dict, names: list[str]) -> None:
    box.db.append_activity(member["business_id"], member["wallet"], "profile_change", ",".join(names), "", "")


def _store_public_name(box: Box, member: dict, body: dict) -> None:
    """The legal name stays encrypted. The desk label is the name alone."""
    if "public_name" not in body:
        return
    text = " ".join(str(body.get("public_name") or "").split())
    text = "".join(ch for ch in text if ch.isprintable())
    if len(text) > 120:
        raise HTTPException(400, "That company name is too long.")
    box.db.update_business(member["business_id"], display_name=text)


def _is_operator(box: Box, member: dict) -> bool:
    return (
        box.mode == "demo"
        and _role(box, member) == "owner"
        and bool(box.owner_wallet)
        and member["wallet"].lower() == box.owner_wallet
    )


def _require_cap_owner(box: Box, member: dict) -> None:
    if box.mode != "demo":
        raise HTTPException(403, "Demo mode only.")
    if _role(box, member) != "owner" or not box.owner_wallet or member["wallet"].lower() != box.owner_wallet:
        raise HTTPException(403, "Owner only")


def _demo_caps_view(box: Box, wallet: str) -> dict:
    day = quota.pay_day()
    public_milli, _public_jobs = box.db.lcai_snapshot(utc_day())
    tester_milli, _tester_jobs = box.db.lcai_snapshot(utc_day(), "tester_lcai")
    return {
        "public_job_cap": _cap_value(box, "public_job_cap"),
        "public_ask_cap": _cap_value(box, "public_ask_cap"),
        "public_lcai_cap": _cap_value(box, "public_lcai_cap"),
        "tester_job_cap": _cap_value(box, "tester_job_cap"),
        "tester_lcai_cap": _cap_value(box, "tester_lcai_cap"),
        "testers": box.db.tester_wallets(),
        "public_jobs_today": box.db.job_total(day),
        "public_asks_today": box.db.ask_total(day, wallet),
        "public_lcai_today": round(public_milli / 1000, 3),
        "tester_jobs_today": box.db.job_total(day, "tester_jobs"),
        "tester_lcai_today": round(tester_milli / 1000, 3),
    }


_CAP_POST = (
    "public_job_cap", "public_ask_cap", "public_lcai_cap",
    "tester_job_cap", "tester_lcai_cap",
)


def _whole_cap(value) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise HTTPException(400, "Enter a whole number.")
    if value < 0 or value > 2**62:
        raise HTTPException(400, "Enter a whole number.")
    return value


def _apply_demo_caps(box: Box, member: dict, body: dict) -> list[str]:
    changed = []
    for key in _CAP_POST:
        if key not in body:
            continue
        value = _whole_cap(body.get(key))
        previous = box.db.get_setting(key)
        if previous is not None and previous.isdigit() and int(previous) == value:
            continue
        if previous is None and value == _cap_value(box, key):
            continue
        box.db.set_setting(key, str(value))
        box.db.append_activity(member["business_id"], member["wallet"], "demo_cap", key, "", "", str(value))
        changed.append(key)
    for field, action in (("add_tester", "add"), ("remove_tester", "remove")):
        raw = str(body.get(field) or "").strip()
        if not raw:
            continue
        wallet = _wallet(raw)
        saved = box.db.add_tester(wallet) if action == "add" else box.db.remove_tester(wallet)
        if saved:
            box.db.append_activity(member["business_id"], member["wallet"], "tester_wallet", action, "", "", wallet)
            changed.append(action)
    return changed


def _wallet(value) -> str:
    raw = str(value or "").strip()
    if not WALLET_RE.fullmatch(raw):
        raise HTTPException(400, "Enter a wallet address.")
    return raw.lower()


async def _json(request: Request) -> dict:
    body = await _json_optional(request)
    if not body and not request.headers.get("content-type"):
        raise HTTPException(400, "Send JSON.")
    return body


async def _json_optional(request: Request) -> dict:
    raw = await request.body()
    if not raw:
        return {}
    try:
        body = limits.loads(raw)
    except ValueError:
        raise HTTPException(400, "Send JSON.")
    if not isinstance(body, dict):
        raise HTTPException(400, "Send JSON.")
    return body


def _json_sync(request: Request) -> dict:
    """Read JSON from a thread-pool route. The body itself is read on the loop."""
    return anyio.from_thread.run(_json, request)


def _json_optional_sync(request: Request) -> dict:
    return anyio.from_thread.run(_json_optional, request)


def reject_model_layout(text: str, grid) -> dict:
    """A model layout that is not a finite whole number on the grid is a 400."""
    try:
        parsed = first_json(text)
    except LightchainError as exc:
        raise HTTPException(400, "That layout is not valid.") from exc
    try:
        return officemap.check_mapping(parsed, grid)
    except officemap.LayoutError as exc:
        raise HTTPException(400, "That layout is not valid.") from exc


def _make_token_until(secret: str, wallet: str, business_id: str, exp: float) -> tuple[str, float]:
    exp = int(exp)
    payload = f"{wallet}|{business_id}|{exp}|{secrets.token_hex(16)}"
    sig = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return _b64url(payload.encode()) + "." + sig, exp


def _make_token(secret: str, wallet: str, business_id: str, hours: int) -> tuple[str, float]:
    return _make_token_until(secret, wallet, business_id, time.time() + hours * 3600)


def _renew_stay(box: Box, member: dict) -> dict:
    """A correct login PIN extends a stay session. Nothing else does."""
    row = box.db.session_by_id(member.get("session_id") or "")
    if not row or not row["stay"]:
        return {}
    now = time.time()
    signed = float(row["signed_at"] or 0)
    current = int(row["expires_at"])
    if signed <= 0:
        exp = min(current, int(now) + box.stay_hours * 3600)
    else:
        exp = session_end(now, signed, True, box.session_hours, box.stay_hours, box.stay_cap_days)
    if exp <= now:
        return {}
    token, token_exp = _make_token_until(box.secret, member["wallet"], member["business_id"], exp)
    box.db.replace_session_token(member["session_id"], hashlib.sha256(token.encode()).hexdigest(), token_exp)
    return {"token": token, "expires_at": token_exp, "stay": True}


def _read_token(secret: str, token: str) -> dict:
    if token.count(".") != 1:
        raise SignInAgain()
    payload_b64, sig = token.split(".", 1)
    try:
        payload = _b64url_decode(payload_b64).decode()
    except Exception:
        raise SignInAgain()
    expect = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expect, sig):
        raise SignInAgain()
    parts = payload.split("|")
    if len(parts) != 4:
        raise SignInAgain()
    try:
        exp = int(parts[2])
    except ValueError:
        raise SignInAgain()
    if exp < time.time():
        raise SignInAgain()
    return {"wallet": parts[0], "business": parts[1], "exp": exp}


def _member_id(box: Box, business_id: str, wallet: str) -> str:
    people = [
        person for person in box.db.members(business_id)
        if person["wallet"] == wallet and person["status"] != "removed"
    ]
    for person in people:
        if person["status"] == "active":
            return person["id"]
    if people:
        return people[0]["id"]
    raise SignInAgain()


def _desk_open(member) -> bool:
    """Books, money, and AI stay closed until this person is active and holds the business key.

    The wallet that opened the company has no shared key yet, so that owner is the exception.
    """
    if member["status"] != "active":
        return False
    if str(member["wrapped_bdk"] or "").strip():
        return True
    if member["role"] != "owner":
        return False
    added = str(member["added_by"] or "").lower()
    return bool(added) and added == str(member["wallet"] or "").lower()


def _row_get(row, name: str, default=None):
    if row is None:
        return default
    if isinstance(row, dict):
        return row.get(name, default)
    try:
        keys = row.keys()
    except AttributeError:
        return default
    if name not in keys:
        return default
    return row[name]


def _person_view(box: Box, row, *, preview: bool = False) -> dict:
    """One person's switches. The role column stays as it was saved."""
    mode = int(_row_get(row, "switch_mode") or 0)
    role = str(_row_get(row, "role") or "")
    business_id = str(_row_get(row, "business_id") or "")
    member_id = str(_row_get(row, "id") or "")
    contacts_on = False
    switches = {}
    pay_limit = None
    hr_may = []
    if mode or role == "approver":
        biz = box.db.business(business_id)
        contacts_on = _rules_raw(biz).get("approver_contacts") is True if biz is not None else False
    if mode:
        switches = box.db.switch_map(business_id, member_id)
        pay_limit = box.db.switch_limit(business_id, member_id)
        hr_may = box.db.hr_items(business_id, member_id)
    return {
        "id": member_id,
        "role": role,
        "wallet": str(_row_get(row, "wallet") or ""),
        "status": str(_row_get(row, "status") or ""),
        "business_id": business_id,
        "switch_mode": mode,
        "contacts": contacts_on,
        "switches": switches,
        "pay_limit": pay_limit,
        "hr_may": hr_may,
        "_preview": preview,
    }


def _viewed(box: Box, member: dict) -> dict:
    """The person this request is acting as. See-as uses the target."""
    cached = member.get("_viewed") if isinstance(member, dict) else None
    if isinstance(cached, dict):
        return cached
    row = member
    preview_id = str(_row_get(member, "preview_member") or "")
    preview = False
    if preview_id and str(_row_get(member, "role") or "") == "owner":
        target = box.db.member_by_id(preview_id)
        same = target and target["business_id"] == member["business_id"] and target["status"] != "removed"
        if same:
            row = target
            preview = True
    person = _person_view(box, row, preview=preview)
    if isinstance(member, dict):
        member["_viewed"] = person
    return person


def _switch_on(box: Box, member: dict):
    """A person on switches who is not an Owner. Legacy and a real Owner stay on the old path."""
    person = _viewed(box, member)
    if not person.get("switch_mode"):
        return None
    if str(person.get("role") or "") == "owner":
        return None
    return person


def _person_is_hr(person: dict) -> bool:
    if str(person.get("role") or "") == "owner":
        return False
    try:
        return int((person.get("switches") or {}).get("hr") or 0) == 1
    except (TypeError, ValueError):
        return False


def _desk_switch(box: Box, member: dict, method: str, template: str) -> None:
    person = _switch_on(box, member)
    if person is None:
        return
    switch = permits.route_of(method, template)
    if switch == "everyone":
        return
    if switch in {"owner", "closed"} or switch not in permits.SWITCHES:
        raise HTTPException(403, "Not allowed")
    if switch == "sheets":
        if not permits.may(person, "sheets"):
            raise HTTPException(403, "Not allowed")
        return
    if not permits.may(person, switch):
        raise HTTPException(403, "Not allowed")


def _listed(box: Box, member: dict, kind: str, audience: str) -> bool:
    person = _switch_on(box, member)
    if person is not None:
        return permits.see_kind(person, kind, audience)
    return rolegate.listed_for(_role(box, member), kind, audience)


def _refuse_draft(box: Box, business_id: str, rec_id) -> None:
    if rec_id and box.db.draft_row(business_id, str(rec_id)):
        raise HTTPException(400, "Confirm this draft first.")


def _bill_is_draft(box: Box, member: dict, kind: str, body: dict, held, creating: bool) -> bool:
    if kind != "bill":
        return False
    if held:
        return True
    person = _switch_on(box, member)
    if creating and person is not None and permits.may(person, "drafts"):
        return True
    return person is None and _role(box, member) == "owner" and body.get("draft") is True


def _bill_actor_role(box: Box, member: dict, action: str) -> str:
    person = _switch_on(box, member)
    if person is None:
        return _role(box, member)
    if action in {"approve", "request", "needs_review"} and permits.may(person, "approve"):
        return "approver"
    if action == "paid_stamp" and (permits.may(person, "pay") or permits.may(person, "approve")):
        return "approver"
    return "reader"


def _require_switch(box: Box, member: dict, switch: str) -> None:
    """Legacy keeps the owner or approver check. A person on switches needs that switch."""
    person = _switch_on(box, member)
    if person is not None:
        if not permits.may(person, switch):
            raise HTTPException(403, "Not allowed")
        return
    if _role(box, member) not in {"owner", "approver"}:
        raise HTTPException(403, "Not allowed")


def _pay_spec_role(box: Box, member: dict, biz) -> tuple[str, int]:
    person = _switch_on(box, member)
    company = int(biz["approver_limit_cents"])
    if person is None:
        return _role(box, member), company
    if permits.may(person, "pay"):
        return "approver", permits.lowest_cap(company, person.get("pay_limit"))
    return "reader", company


def _rekey_list(value) -> list:
    return [item.strip() for item in str(value or "").split(",") if item.strip()]


def _remember_rekey_due(box: Box, business_id: str, member_id: str) -> None:
    """Add one removed person. A second removal must not wipe the first."""
    biz = box.db.business(business_id)
    current = _rekey_list(biz["rekey_due"]) if biz is not None and "rekey_due" in biz.keys() else []
    if member_id and member_id not in current:
        current.append(member_id)
    box.db.update_business(business_id, rekey_due=",".join(current))


def _clear_rekey_due(box: Box, business_id: str, done_id: str) -> None:
    """Drop one finished id. A rekey that is not a removal leaves the list."""
    if not done_id:
        return
    biz = box.db.business(business_id)
    if biz is None or "rekey_due" not in biz.keys():
        return
    left = [item for item in _rekey_list(biz["rekey_due"]) if item != done_id]
    box.db.update_business(business_id, rekey_due=",".join(left))


def _note_switch(box: Box, member: dict, target_id: str, wallet: str) -> None:
    sentence = "What a person can do was changed."
    box.db.append_activity(member["business_id"], member["wallet"], "switch_change", target_id, "", "")
    _security(box, member, "info", "team_change", sentence)
    _push(box, member["business_id"], wallet, sentence, "security")


def _team_switch_fields(box: Box, member: dict, person) -> dict:
    viewer = _viewed(box, member)
    owner_view = str(viewer.get("role") or "") == "owner" and not viewer.get("_preview")
    hr_view = _person_is_hr(viewer)
    is_self = str(person["id"]) == str(viewer.get("id") or "")
    if str(member.get("role") or "") == "owner" and not str(member.get("preview_member") or ""):
        owner_view = True
    if not (owner_view or hr_view or is_self):
        return {}
    mode = int(_row_get(person, "switch_mode") or 0)
    switches = box.db.switch_map(member["business_id"], person["id"]) if mode else {}
    waiting = [key for key, state in switches.items() if int(state) == 2]
    fields = {
        "switch_mode": mode,
        "switches": switches,
        "limit_cents": box.db.switch_limit(member["business_id"], person["id"]) if mode else None,
        "waiting": waiting,
    }
    if owner_view:
        fields["hr_may"] = box.db.hr_items(member["business_id"], person["id"]) if mode else []
    return fields


def _hr_drawer(box: Box, member: dict, drawer_id: str, body: dict) -> bool:
    if str(member.get("role") or "") == "owner":
        return False
    person = _person_view(box, member)
    if not permits.may(person, "hr"):
        return False
    drawer_id = str(drawer_id or "")
    if f"drawer:{drawer_id}" not in set(person.get("hr_may") or []):
        return False
    if drawer_id not in paperstore.open_ids(box.db, member["business_id"], str(member.get("id") or "")):
        return False
    current = box.db.drawer_everyone(member["business_id"], drawer_id)
    if current is None:
        return False
    everyone = (body or {}).get("everyone") is True
    if everyone and not current:
        return False
    if current and not everyone:
        return False
    if not everyone:
        people = (body or {}).get("people") or []
        if not isinstance(people, list):
            return False
        have = set(box.db.drawer_member_ids(member["business_id"], drawer_id))
        if not have <= {str(item or "") for item in people}:
            return False
    return True


def _money_rows(box: Box, member: dict, rows: list) -> list:
    person = _switch_on(box, member)
    if person is None:
        return rows
    bills = permits.may(person, "bills")
    logins = permits.may(person, "logins")
    return [row for row in rows if not permits.money_hidden(str(row.get("action") or ""), bills=bills, logins=logins)]


def _alert_rows(box: Box, member: dict, rows: list) -> list:
    person = _switch_on(box, member)
    if person is None or permits.may(person, "bills"):
        return rows
    hidden = {"duplicate", "amount_off", "new_vendor", "unusual"}
    return [row for row in rows if str(row.get("rule") or "") not in hidden]


def _switch_public(box: Box, member: dict, biz) -> dict:
    viewed = _viewed(box, member)
    mode = int(viewed.get("switch_mode") or 0)
    show_hr = str(viewed.get("role") or "") == "owner" or permits.may(viewed, "hr")
    rekey = ""
    if str(member.get("role") or "") == "owner" and biz is not None and "rekey_due" in biz.keys():
        rekey = str(biz["rekey_due"] or "")
    return {
        "switch_mode": mode,
        "switches": dict(viewed.get("switches") or {}) if mode else {},
        "limit_cents": viewed.get("pay_limit") if mode else None,
        "hr_may": list(viewed.get("hr_may") or []) if show_hr else [],
        "rekey_due": rekey,
        "preview_as": str(member.get("preview_member") or ""),
    }


def _role(box: Box, member: dict) -> str:
    preview_id = str(member.get("preview_member") or "")
    if preview_id and str(member.get("role") or "") == "owner":
        person = _viewed(box, member)
        if person.get("switch_mode") and str(person.get("role") or "") != "owner":
            return "reader"
        return str(person.get("role") or member["role"])
    if box.mode == "demo" and member.get("preview_role") in {"owner", "approver"}:
        return member["preview_role"]
    return member["role"]


def _visible_drawers(box: Box, member: dict, rows: list) -> list:
    """A drawer change is not shown to someone who cannot open that drawer."""
    if _role(box, member) == "owner":
        return rows
    opened = paperstore.open_ids(box.db, member["business_id"], str(member.get("id") or ""))
    kept = []
    for row in rows:
        action = str(row.get("action") or "")
        if action == "code shown":
            continue
        if action == "drawer_access" and str(row.get("target") or "") not in opened:
            continue
        kept.append(row)
    return kept


def _env_cap(name: str, default: int, low: int, high: int) -> int:
    raw = os.environ.get(name)
    if raw is None or str(raw).strip() == "":
        return default
    try:
        value = int(str(raw).strip())
    except ValueError:
        return default
    if value < low or value > high:
        return default
    return value


def _pin_caps() -> tuple[int, int]:
    soft = _env_cap("PAYMENT_PIN_MAX_TRIES", 5, 1, 20)
    hard = _env_cap("PAYMENT_PIN_HARD_LOCK", 10, 2, 50)
    if hard <= soft:
        hard = soft + 1
    return soft, hard


def _raise_if_pin_locked(fresh) -> None:
    if fresh["pay_hard_lock"]:
        raise HTTPException(403, "Payments are locked until you sign in with your wallet and set a new payment PIN.")
    if fresh["pay_locked_until"] and fresh["pay_locked_until"] > time.time():
        raise HTTPException(403, "Payments are locked for 15 minutes.")


def _too_many(buckets, key: str, kind: str) -> None:
    wait = buckets.retry_after(key, kind)
    raise HTTPException(429, limits.wait_message(wait), headers={"Retry-After": str(wait)})


def _pin_rate(box: Box, member) -> None:
    buckets = box.pin_limit
    member_key = "member:" + member["id"]
    if not buckets.allow(member_key, "pin"):
        _too_many(buckets, member_key, "pin")
    scope = _PIN_SCOPE.get()
    if not scope:
        return
    address_key = "ip:" + limits.client_key(scope)
    if not buckets.allow(address_key, "pin"):
        _too_many(buckets, address_key, "pin")


def _pin_cap(fresh, soft: int, hard: int) -> int:
    """Stay at the first lock until that lock has been set and has expired."""
    until = fresh["pay_locked_until"]
    if until and until <= time.time() and int(fresh["pay_fails"]) >= soft:
        return hard
    return soft


def _pin_digest(pin_hash: str, pin_text: str):
    """None when the PIN is wrong. '' when it matches. A new hash when the parameters changed."""
    try:
        HASHER.verify(pin_hash, pin_text)
    except VerificationError:
        return None
    if HASHER.check_needs_rehash(pin_hash):
        return HASHER.hash(pin_text)
    return ""


def _note_owner_here(box: Box, member) -> None:
    """A wallet sign-in, a correct login PIN, or a correct payment PIN. Nothing else."""
    if not succession.owner_here(member):
        return
    if box.db.see_owner(member["business_id"], time.time()):
        box.db.append_activity(member["business_id"], member["wallet"], "clock_cancel", "", "", "")


def _clock_names(box: Box, business_id: str) -> list[str]:
    named = []
    for row in box.db.next_people(business_id):
        if not succession.counts_as_named(row["status"]):
            continue
        named.append((int(row["place"] or 0), str(row["label"] or "").strip() or "Someone"))
    named.sort()
    return [label for _place, label in named]


def _clock_banner(box: Box, business_id: str, now: float | None = None) -> str:
    state = box.db.clock_state(business_id)
    if state.get("taken") and state["phase"] == "open":
        return succession.took_line(_taken_label(box, business_id, state.get("taken_wallet") or ""))
    if state["phase"] not in {"warning", "open"}:
        return ""
    names = _clock_names(box, business_id)
    moment = time.time() if now is None else float(now)
    when = ""
    if state["phase"] == "warning" and names:
        when = succession.open_date(moment, state["run_seconds"])
    return succession.notice_text(names, when)


def _company_name(box: Box, business_id: str) -> str:
    biz = box.db.business(business_id)
    if not biz:
        return ""
    try:
        return str(biz["display_name"] or "").strip()
    except (KeyError, IndexError):
        return ""


def _taken_label(box: Box, business_id: str, wallet: str) -> str:
    wanted = str(wallet or "").lower()
    label = ""
    for row in box.db.next_people(business_id):
        if str(row["wallet"] or "").lower() != wanted:
            continue
        text = str(row["label"] or "").strip()
        if str(row["status"] or "") == "stepped_in":
            return text or "Someone"
        label = text
    return label or "Someone"


def _named_line(box: Box, business_id: str):
    named = [
        row for row in box.db.next_people(business_id)
        if succession.counts_as_named(row["status"])
    ]
    named.sort(key=lambda row: (int(row["place"] or 0), str(row["label"] or ""), str(row["id"] or "")))
    return named


def _line_offer(box: Box, row) -> dict:
    empty = {"can_take": False, "take_on": "", "offer": ""}
    if not row:
        return empty
    business_id = row["business_id"]
    state = box.db.clock_state(business_id)
    named = _named_line(box, business_id)
    index = next((place for place, person in enumerate(named) if person["id"] == row["id"]), None)
    ready = (
        str(row["status"] or "") == "finished"
        and bool(str(row["wrapped_bdk"] or "").strip())
        and bool(str(row["wrapped_odk"] or "").strip())
        and bool(str(row["public_key"] or "").strip())
    )
    open_now = (
        index is not None
        and not state.get("taken")
        and state.get("phase") == "open"
        and succession.slot_open(index, state.get("open_seconds") or 0)
    )
    can_take = open_now and ready
    take_on = ""
    if index is not None and not state.get("taken") and state.get("phase") == "open" and not open_now:
        take_on = succession.slot_date(time.time(), state.get("open_seconds") or 0, index)
    name = _company_name(box, business_id).strip() or "this company"
    return {
        "can_take": can_take,
        "take_on": take_on,
        "offer": succession.take_line(name) if can_take else "",
    }


def _hold_blocks(box: Box, member) -> str:
    state = box.db.clock_state(member["business_id"])
    if not state.get("taken"):
        return ""
    if str(member["wallet"] or "").lower() != str(state.get("taken_wallet") or "").lower():
        return ""
    if not succession.hold_on(state.get("hold_seconds") or 0):
        return ""
    return succession.hold_sentence(time.time(), state.get("hold_seconds") or 0)


def _refuse_hold(box: Box, member) -> None:
    sentence = _hold_blocks(box, member)
    if sentence:
        raise HTTPException(403, sentence)


def _earlier_owner(box: Box, business_id: str, target) -> bool:
    if not target:
        return False
    if str(target["status"] or "") in {"removed", "declined"}:
        return False
    if str(target["role"] or "") != "owner":
        return False
    state = box.db.clock_state(business_id)
    if not state.get("taken"):
        return False
    return str(target["wallet"] or "").lower() != str(state.get("taken_wallet") or "").lower()


def _live_member_id(box: Box, business_id: str, wallet: str) -> str:
    wanted = str(wallet or "").lower()
    found = ""
    for person in box.db.members(business_id):
        if str(person["wallet"] or "").lower() != wanted:
            continue
        if str(person["status"] or "") == "removed":
            continue
        if str(person["status"] or "") == "active":
            return person["id"]
        found = person["id"]
    return found


def _pay_wait(box, business_id: str) -> str:
    import demopolicy
    return succession.pay_notice(demopolicy.money_is_real(box.mode), box.db.next_finished(business_id))


def _takeover_view(box: Box, member) -> dict:
    state = box.db.clock_state(member["business_id"])
    wallet = str(member["wallet"] or "").lower()
    taken = bool(state.get("taken"))
    taken_wallet = str(state.get("taken_wallet") or "").lower()
    is_new = taken and wallet == taken_wallet
    holding = is_new and succession.hold_on(state.get("hold_seconds") or 0)
    active_owner = str(member["status"] or "") == "active" and str(member["role"] or "") == "owner"
    seat = box.db.next_seat(member["business_id"], member["wallet"])
    offer = _line_offer(box, seat)
    return {
        "can_come_back": taken and active_owner and wallet != taken_wallet,
        "come_back_id": _live_member_id(box, member["business_id"], taken_wallet) if taken and active_owner and wallet != taken_wallet else "",
        "hold_on": holding,
        "hold_sentence": succession.hold_sentence(time.time(), state.get("hold_seconds") or 0) if holding else "",
        "show_next_steps": is_new and not succession.hold_on(state.get("hold_seconds") or 0),
        "took_over": _taken_label(box, member["business_id"], taken_wallet) if taken else "",
        "can_take": offer["can_take"],
        "take_on": offer["take_on"],
        "offer": offer["offer"],
    }


def _clock_tick(box: Box, now: float) -> None:
    """One gap of warning time per company. A long outage does not skip the warning."""
    gap = scheduler.INTERVAL
    for biz in box.db.businesses():
        business_id = biz["id"]
        names = _clock_names(box, business_id)
        nxt = box.db.advance_clock(business_id, now, gap, bool(names))
        if "warn" in nxt["events"]:
            box.db.append_activity(business_id, "", "clock_warn", "", "", "")
        if "open" in nxt["events"]:
            box.db.append_activity(business_id, "", "clock_open", "", "", "")
        if not nxt["notices"]:
            continue
        when = ""
        if nxt["phase"] == "warning" and names:
            when = succession.open_date(now, nxt["run_seconds"])
        text = succession.notice_text(names, when)
        box.db.add_security_alert(business_id, "warning", "clock_warn", text, "")
        for person in box.db.members(business_id):
            if str(person["status"] or "") != "active":
                continue
            _push(box, business_id, person["wallet"], text, "security")


def _check_pin(box: Box, member: dict, pin) -> None:
    fresh = box.db.member_by_id(member["id"])
    _raise_if_pin_locked(fresh)
    if not fresh["pay_pin_hash"]:
        raise HTTPException(400, "Set a payment PIN first.")
    pin_text = str(pin or "").strip()
    if not pin_text:
        raise HTTPException(400, "Enter your payment PIN.")
    _pin_rate(box, fresh)
    soft, hard = _pin_caps()
    deadline = time.monotonic() + 120
    while True:
        fresh = box.db.member_by_id(member["id"])
        _raise_if_pin_locked(fresh)
        taken = box.db.reserve_pin_try(fresh["id"], _pin_cap(fresh, soft, hard), time.time())
        if taken is not None:
            break
        if time.monotonic() > deadline:
            raise HTTPException(403, "Payments are locked for 15 minutes.")
        with _PIN_GATE:
            _PIN_GATE.wait(timeout=0.05)
    try:
        with _PIN_WORK:
            import cpuwork
            new_hash = cpuwork.call(_pin_digest, fresh["pay_pin_hash"], pin_text)
            wrong = new_hash is None
            if new_hash == "":
                new_hash = None
        if wrong:
            _note_wrong_pin(box, fresh, taken, soft, hard)
            raise HTTPException(403, "Wrong payment PIN.")
        fields = {"pay_fails": 0, "pay_locked_until": None}
        if new_hash:
            fields["pay_pin_hash"] = new_hash
        box.db.update_member(fresh["id"], **fields)
        _note_owner_here(box, fresh)
    finally:
        with _PIN_GATE:
            _PIN_GATE.notify_all()


def _note_wrong_pin(box: Box, member, fails: int, soft: int, hard: int) -> None:
    company = str(member["business_id"] or "")
    if company:
        buckets = box.pin_limit
        key = "co:" + company
        if not buckets.allow(key, "pin_company"):
            _too_many(buckets, key, "pin_company")
    rules = json.loads(box.db.business(member["business_id"])["rules_json"])
    warn_at = int((rules.get("pin_fail") or {}).get("threshold") or 3)
    if fails >= hard:
        box.db.update_member(member["id"], pay_hard_lock=1)
        box.db.append_activity(member["business_id"], member["wallet"], "pin_lock_hard", str(fails), "", "")
        _security(box, member, "critical", "pin_fail", "Payments are locked until a new wallet sign-in and a new payment PIN.")
        _push(box, member["business_id"], member["wallet"], "Agent Betty: payment PIN locked.", "security")
        _betty_event(box, member["business_id"], "pin_locked", "", "")
        return
    if fails >= soft:
        box.db.update_member(member["id"], pay_locked_until=time.time() + 15 * 60)
        box.db.append_activity(member["business_id"], member["wallet"], "pin_lock_15", str(fails), "", "")
        _security(box, member, "critical", "pin_fail", "Payments are locked for 15 minutes.")
        _push(box, member["business_id"], member["wallet"], "Agent Betty: payments locked for 15 minutes.", "security")
        return
    box.db.append_activity(member["business_id"], member["wallet"], "pin_fail", str(fails), "", "")
    if fails >= warn_at:
        _security(box, member, "warning", "pin_fail", "A payment PIN was entered wrong.")
        _push(box, member["business_id"], member["wallet"], "Agent Betty: a payment PIN failed.", "security")


def _require_demo_reset_signature(member, body: dict) -> None:
    message = str(body.get("message") or "")
    signature = str(body.get("signature") or "")
    parts = message.split("|")
    wallet = str(member["wallet"] or "").lower()
    if len(parts) != 5 or parts[0] != "AgentBetty" or parts[1] != "demo-reset":
        raise HTTPException(403, "Sign with your wallet to reset while the payment PIN is locked.")
    if parts[2].lower() != wallet or parts[3] != member["business_id"]:
        raise HTTPException(403, "Sign with your wallet to reset while the payment PIN is locked.")
    try:
        stamped = int(parts[4])
    except ValueError:
        raise HTTPException(403, "Sign with your wallet to reset while the payment PIN is locked.")
    if abs(time.time() - stamped) > 600:
        raise HTTPException(403, "Sign with your wallet to reset while the payment PIN is locked.")
    try:
        recovered = Account.recover_message(encode_defunct(text=message), signature=signature)
    except Exception:
        raise HTTPException(403, "Sign with your wallet to reset while the payment PIN is locked.")
    if recovered.lower() != wallet:
        raise HTTPException(403, "Sign with your wallet to reset while the payment PIN is locked.")


def _section_names(body: dict) -> list[str]:
    raw = body.get("sections")
    if not isinstance(raw, list) or not raw:
        raise HTTPException(400, "Name the sections you changed.")
    names = []
    for item in raw:
        name = str(item or "")
        if name not in CUSTOM_SECTIONS or name in names:
            raise HTTPException(400, "Unknown customize section.")
        names.append(name)
    return names


_FP = re.compile(r"^[0-9a-f]{64}$")
_VENDOR_CHANGED = "A vendor pay site or account changed. Payment is blocked until an Owner checks this."


def _stop_if_vendor_pay_moved(box: Box, member: dict, body: dict) -> None:
    """The fingerprint is worked out from the vendor's fields at this moment.

    The server cannot read the record. When this fingerprint is not the one
    already kept, the payment stops and an alert opens.
    """
    raw = str(body.get("payment_fingerprint") or "").strip().lower()
    if not _FP.fullmatch(raw):
        return
    vendor_id = _alert_token(body.get("vendor_id"))
    if not vendor_id:
        return
    row = box.db.vendor_pay(member["business_id"], vendor_id)
    approved = str(row["fingerprint"] or "") if row else ""
    if not approved or raw == approved:
        return
    pending = str(row["pending"] or "") if row else ""
    if raw != pending:
        box.db.save_vendor_pay(member["business_id"], vendor_id, approved, raw)
    _open_vendor_alert(box, member, vendor_id)
    raise HTTPException(403, _VENDOR_CHANGED)


def _vendor_pay_decision(box: Box, member: dict, vendor_id: str, body: dict, creating: bool):
    """Compare the payment fingerprint. A missing one is an older client and is left alone."""
    raw = body.get("payment_fingerprint")
    if raw is None or raw == "":
        return None
    digest = str(raw).strip().lower()
    if not _FP.fullmatch(digest):
        raise HTTPException(400, "That payment fingerprint is not valid.")
    row = box.db.vendor_pay(member["business_id"], vendor_id)
    approved = str(row["fingerprint"] or "") if row else ""
    pending = str(row["pending"] or "") if row else ""
    if creating or not approved:
        return ("baseline", digest)
    if digest == approved:
        return ("same", approved, pending)
    if digest == pending:
        return ("pending",)
    _check_pin(box, member, body.get("payment_pin"))
    return ("change", approved, digest)


def _apply_vendor_pay(box: Box, member: dict, vendor_id: str, decision) -> None:
    if not decision:
        return
    kind = decision[0]
    business_id = member["business_id"]
    if kind == "baseline":
        box.db.save_vendor_pay(business_id, vendor_id, decision[1], "")
        return
    if kind == "same":
        approved, pending = decision[1], decision[2]
        if pending and pending != approved:
            box.db.save_vendor_pay(business_id, vendor_id, approved, "")
        return
    if kind != "change":
        return
    approved, digest = decision[1], decision[2]
    box.db.save_vendor_pay(business_id, vendor_id, approved, digest)
    _open_vendor_alert(box, member, vendor_id)


def _open_vendor_alert(box: Box, member: dict, vendor_id: str) -> None:
    for row in box.db.security_alerts(member["business_id"]):
        if row["rule"] == "vendor_changed" and row["status"] == "open" and str(row["vendor_id"] or "") == vendor_id:
            return
    box.db.add_security_alert(
        member["business_id"], "critical", "vendor_changed", _VENDOR_CHANGED, member["wallet"], vendor_id, "",
    )


def _promote_vendor_pay(box: Box, member: dict, row) -> None:
    if str(row["rule"] or "") != "vendor_changed":
        return
    vendor_id = str(row["vendor_id"] or "")
    if not vendor_id:
        return
    pay = box.db.vendor_pay(member["business_id"], vendor_id)
    pending = str(pay["pending"] or "") if pay else ""
    if not pending:
        return
    box.db.save_vendor_pay(member["business_id"], vendor_id, pending, "")


DRAFT_PAY_TEXT = "Enter the real invoice before this can be approved or paid."


def _po_draft(box: Box, business_id: str, rec_id) -> bool:
    text = str(rec_id or "")
    if limits.ID_RE.fullmatch(text) is None:
        return False
    row = box.db.record(business_id, text)
    return bool(row and row["kind"] == "po_draft")


def _activity_tip(box: Box, business_id: str) -> int:
    rows = box.db.activity(business_id)
    if not rows:
        return 0
    return int(rows[-1]["id"])


def _activity_since(box: Box, business_id: str, tip: int) -> list[dict]:
    return [dict(row) for row in box.db.activity(business_id) if int(row["id"]) > tip]


def _finish_record(box: Box, member: dict, kind: str, rec_id: str, body: dict, fields, created: bool = False) -> None:
    if kind == "calendar_link" or kind == "office" or kind == "po_draft" or helpers.quiet_kind(kind):
        return
    if kind == "profile":
        _store_public_name(box, member, body)
        _write_profile_change(box, member, fields)
        return
    if kind == "customize":
        names = _section_names(body)
        box.db.append_activity(
            member["business_id"], member["wallet"], "customize_change", ",".join(names), "", "",
        )
        return
    if kind == "note":
        box.db.append_activity(member["business_id"], member["wallet"], "note_save", rec_id, "", "")
        return
    if kind == "form":
        return
    if kind == "bill":
        # The server names the log row. A client cannot aim bill_add or bill_edit at another bill.
        box.db.append_activity(
            member["business_id"], member["wallet"],
            "bill_add" if created else "bill_edit", rec_id, "", "", "", "",
        )
        return
    _client_activity(box, member, body)


def _optional_cents(value) -> int:
    if value is None or value == "":
        return -1
    return limits.require_whole(value, -1, 10_000_000_000, "Enter a dollar amount, or leave it blank.")


def _menu_public(raw) -> dict:
    if isinstance(raw, str):
        try:
            raw = json.loads(raw or "{}")
        except Exception:
            raw = {}
    if not isinstance(raw, dict):
        raw = {}
    menu = {}
    for key in MENU_KEYS:
        menu[key] = False if raw.get(key) is False else True
    return menu


def _positive_cents(raw) -> int:
    """A bill amount is a whole number of cents above zero. Bools, floats, and strings are refused."""
    if isinstance(raw, bool) or not isinstance(raw, int) or raw < 1:
        raise HTTPException(400, "This bill has no amount.")
    return raw


def _guard_approver_limit(box: Box, member: dict, cents: int) -> None:
    """The cap is compared only after the amount is a positive whole number."""
    person = _switch_on(box, member)
    biz = box.db.business(member["business_id"])
    if person is not None:
        if not permits.may(person, "approve") and not permits.may(person, "pay"):
            return
        cap = permits.lowest_cap(biz["approver_limit_cents"] if biz else None, person.get("pay_limit"))
        if cap >= 0 and cents > cap:
            raise HTTPException(403, "That bill is over your approval limit.")
        return
    if _role(box, member) != "approver":
        return
    try:
        cap = int(biz["approver_limit_cents"])
    except (TypeError, ValueError, KeyError):
        return
    if cap < 0:
        return
    if cents > cap:
        raise HTTPException(403, "That bill is over your approval limit.")


def _holds_vault(member: dict) -> bool:
    """The founding owner is the one seat that can act before a key is wrapped. Everyone else needs the key."""
    if str(member.get("wrapped_bdk") or "").strip():
        return True
    added = str(member.get("added_by") or "").lower()
    wallet = str(member.get("wallet") or "").lower()
    return (
        str(member.get("role") or "") == "owner"
        and str(member.get("status") or "") == "active"
        and bool(added)
        and added == wallet
    )


def _vault_payer(box: Box, member: dict) -> None:
    """An approval, a request, or a pay needs an active member who holds the vault key."""
    person = _switch_on(box, member)
    if person is not None:
        allowed = permits.may(person, "approve") or permits.may(person, "pay") or permits.may(person, "drafts")
        if member.get("status") != "active" or not allowed or not _holds_vault(member):
            raise HTTPException(403, "Not allowed")
        return
    if member.get("status") != "active" or _role(box, member) not in {"owner", "approver"}:
        raise HTTPException(403, "Not allowed")
    if not _holds_vault(member):
        raise HTTPException(403, "Not allowed")


def _started_run(member: dict, row: dict) -> bool:
    return str(member.get("wallet") or "").lower() == str(row.get("wallet") or "").lower()


def _may_finish_pay(box: Box, member: dict, row: dict | None) -> None:
    """Confirm and the site code: the starter, or a member who could start the pay."""
    if not row or _started_run(member, row):
        return
    _vault_payer(box, member)


def _may_stop_pay(box: Box, member: dict, row: dict | None) -> None:
    """Cancel and stop: the starter, or an active owner for someone else's run."""
    if not row or _started_run(member, row):
        return
    if member.get("status") != "active" or _role(box, member) != "owner":
        raise HTTPException(403, "Not allowed")


def _bill_gate(action: str, *, role: str, pin_ok: bool, rev: int, approved_rev: int, already_paid: bool) -> None:
    """The desk-bill label is encrypted. Refuse from the facts the server can check."""
    from machines import MachineRefuse, gate_desk
    try:
        gate_desk(
            action, role=role, pin_ok=pin_ok, rev=rev,
            approved_rev=approved_rev, already_paid=already_paid,
        )
    except MachineRefuse as exc:
        text = exc.message
        if text in {"Not allowed", "Owner only"}:
            raise HTTPException(403, text) from exc
        if text == "That bill is not paid yet.":
            raise HTTPException(409, text) from exc
        raise HTTPException(400, text) from exc


def _approve_agent_bill(box: Box, member: dict, bill: dict, body: dict) -> dict:
    """An agent invoice uses the same approval as a desk bill. Filing it is not approval."""
    if body.get("action") != "approve":
        raise HTTPException(400, "Unknown bill action.")
    status = str(bill.get("status") or "")
    role = _role(box, member)
    if status == "Paid":
        from machines import MachineRefuse, move_bill
        try:
            move_bill(status, "Approved, waiting for Betty", role=role, pin_ok=False, rev=1, approved_rev=1)
        except MachineRefuse as exc:
            raise HTTPException(400, "This bill is already paid.") from exc
    if not int(bill.get("payable") or 0) or status not in {"Waiting approval", "Approved, waiting for Betty"}:
        raise HTTPException(400, "This bill is not approved.")
    _vault_payer(box, member)
    _check_pin(box, member, body.get("payment_pin"))
    stored_cents = int(bill.get("amount_cents") or 0)
    raw_cents = body.get("amount_cents")
    if str(bill.get("kind") or "") == "lcai":
        if isinstance(raw_cents, bool) or not isinstance(raw_cents, int) or raw_cents != stored_cents:
            raise HTTPException(400, "This is not what was approved.")
        cents = stored_cents
    else:
        cents = _positive_cents(raw_cents)
        if cents != stored_cents:
            raise HTTPException(400, "This is not what was approved.")
    invoice = str(body.get("invoice_number") or "").strip()
    if invoice != str(bill.get("invoice_number") or "").strip():
        raise HTTPException(400, "This is not what was approved.")
    if cents > 0:
        _guard_approver_limit(box, member, cents)
    try:
        terms = payrun.seal_terms(cents, body.get("terms_digest"))
    except ValueError:
        raise HTTPException(400, "This is not what was approved.")
    promise = payrun.promise_text(terms)
    stored = payrun.current_promise(box.db, member["business_id"], bill["id"])
    if stored is None or (stored and stored != promise):
        raise HTTPException(400, "This is not what was approved.")
    approved_rev = _base_rev(body)
    if approved_rev != 1:
        raise HTTPException(409, _stale("bill"))
    saved = box.db.set_agent_bill_status(
        member["business_id"], bill["id"], "Approved, waiting for Betty",
        role=role, pin_ok=True, rev=1, approved_rev=approved_rev,
    )
    if saved != "Approved, waiting for Betty":
        raise HTTPException(400, "This bill is not approved.")
    box.db.append_activity(
        member["business_id"], member["wallet"], "bill_approve", bill["id"],
        body.get("details_iv") or "", body.get("details_ct") or "", "1", promise,
    )
    return {"ok": True, "rev": 1, "updated_at": str(bill.get("created_at") or "")}


def _can_write_switch(box: Box, member: dict, person: dict, kind: str, creating: bool, existing=None) -> None:
    role = str(member.get("role") or "")
    if kind == "event":
        if role in {"owner", "approver"}:
            return
        if creating:
            return
        writer = ""
        if existing is not None and "writer" in existing.keys():
            writer = existing["writer"] or ""
        if writer.lower() == str(member.get("wallet") or "").lower():
            return
        raise HTTPException(403, "Not allowed")
    if kind in {"contact", "site"}:
        if permits.may(person, "contacts"):
            return
        raise HTTPException(403, "Owner only")
    if kind == "report":
        if permits.may(person, "reports"):
            return
        raise HTTPException(403, "Not allowed")
    if kind == "office":
        if permits.may_change_sheets(person):
            return
        raise HTTPException(403, "Owner only")
    if kind == "reconcile":
        if permits.may(person, "bank"):
            return
        raise HTTPException(403, "Owner only")
    if kind == "bill" and creating:
        if permits.may(person, "drafts"):
            return
        raise HTTPException(403, "Owner only")
    if kind == "bill" and not creating:
        draft = box.db.draft_row(member["business_id"], existing["id"]) if existing is not None else None
        adder = str(draft["added_by"] or "").lower() == str(member.get("wallet") or "").lower() if draft else False
        if draft and adder and permits.may(person, "drafts"):
            return
        raise HTTPException(403, "Use the approve action.")
    raise HTTPException(403, "Owner only")


def _can_write(box: Box, member: dict, kind: str, creating: bool, existing=None):
    person = _switch_on(box, member)
    if person is not None:
        _can_write_switch(box, member, person, kind, creating, existing)
        return
    role = _role(box, member)
    if kind == "event":
        if role in {"owner", "approver"}:
            return
        if creating:
            return
        writer = ""
        if existing is not None and "writer" in existing.keys():
            writer = existing["writer"] or ""
        if writer.lower() == member["wallet"].lower():
            return
        raise HTTPException(403, "Not allowed")
    if role == "owner":
        return
    if role != "approver":
        raise HTTPException(403, "Not allowed")
    if kind == "report":
        biz = box.db.business(member["business_id"])
        if role not in _report_roles(biz):
            raise HTTPException(403, "Not allowed")
        return
    if kind in {"contact", "site"}:
        biz = box.db.business(member["business_id"])
        if _rules_raw(biz).get("approver_contacts") is True:
            return
        raise HTTPException(403, "Owner only")
    if kind in {"vendor", "login", "profile", "file", "customize", "note", "policy", "reconcile", "calendar_link", "office", "po_draft", "helper", "connection", "helper_job", "meeting"}:
        raise HTTPException(403, "Owner only")
    if kind == "bill" and creating:
        raise HTTPException(403, "Owner only")
    if kind == "bill" and not creating:
        raise HTTPException(403, "Use the approve action.")


def _base_rev(body: dict) -> int:
    """The version the browser was looking at. Not the version this save will store."""
    raw = body.get("base_rev") if isinstance(body, dict) else None
    if isinstance(raw, bool) or not isinstance(raw, int) or raw < 1:
        raise reqmodels.BadField("base_rev")
    return raw


def _rules_raw(biz) -> dict:
    try:
        raw = json.loads(biz["rules_json"])
    except Exception:
        raw = {}
    return raw if isinstance(raw, dict) else {}


def _desk_prefs(box: Box, biz) -> tuple[dict, int, dict]:
    raw = _rules_raw(biz)
    rules, idle = _rules_and_idle(box, biz)
    if "idle_max" in raw:
        idle_max = choice(raw.get("idle_max"), 60)
    else:
        idle_max = 60 if idle <= 60 else idle
    return rules, idle_max, parse_keep(raw.get("keep_awake"))


def _store_rules_extra(box: Box, biz, idle_max=None, keep_awake=None, report_roles=None):
    raw = _rules_raw(biz)
    if idle_max is not None:
        raw["idle_max"] = int(idle_max)
    if keep_awake is not None:
        raw["keep_awake"] = keep_awake
    if report_roles is not None:
        raw["report_roles"] = list(report_roles)
    box.db.update_business(biz["id"], rules_json=json.dumps(raw))


def _rules_and_idle(box: Box, biz) -> tuple[dict, int]:
    raw = _rules_raw(biz)
    idle = choice(raw.get("idle_minutes", box.idle_minutes), 5)
    rules = {}
    for key, default in DEFAULT_RULES.items():
        incoming = raw.get(key) if isinstance(raw.get(key), dict) else default
        threshold = limits.stored_whole(
            incoming.get("threshold", default["threshold"]), default["threshold"], 0, 10_000,
        )
        rules[key] = {"on": bool(incoming.get("on", default["on"])), "threshold": threshold}
    return rules, idle


def _row_audience(row) -> str:
    if row is None or "audience" not in row.keys():
        return ""
    return "owner" if (row["audience"] or "") == "owner" else ""


def _audience_for(role: str, kind: str, body: dict, existing_audience: str) -> str:
    """Owner-kept rows stay owner. A private event is the one the client marks owner."""
    if kind == "note" or helpers.owner_only(kind):
        if role != "owner":
            raise HTTPException(403, "Owner only")
        return "owner"
    if kind != "event":
        return ""
    asked = body.get("audience", "")
    if asked is None:
        asked = ""
    asked = str(asked)
    if asked not in {"", "owner", "team"}:
        raise HTTPException(400, "Unknown record audience.")
    if existing_audience == "owner" and role != "owner":
        raise HTTPException(403, "Owner only")
    if asked == "owner":
        if role != "owner":
            raise HTTPException(403, "Owner only")
        return "owner"
    if asked == "team":
        return ""
    return "owner" if existing_audience == "owner" else ""


def _request_host(request: Request) -> str:
    raw = (request.headers.get("host") or "").strip().lower().rstrip(".")
    if not raw or len(raw) > 253 or re.search(r"[\s/@\\]", raw):
        raise HTTPException(400, "This site has no address.")
    return raw


def _ensure_vault(box: Box, member: dict, request: Request) -> dict:
    """One server-chosen salt and the site host. The client cannot pick either."""
    salt = str(member.get("vault_salt") or "")
    domain = str(member.get("vault_domain") or "")
    if salt and domain:
        return member
    fields = {}
    if not str(member.get("public_key") or ""):
        # Someone who accepted a place in line already has a key here. One person, one key.
        seat = box.db.next_seat(member["business_id"], member["wallet"])
        if seat and seat["public_key"] and seat["wrapped_private"] and seat["vault_domain"]:
            fields = {
                name: seat[name] for name in ("public_key", "wrapped_private", "vault_salt", "vault_domain")
            }
            fields["vault_scheme"] = "v2"
    if not fields:
        fields = {"vault_salt": salt or secrets.token_hex(32), "vault_domain": domain or _request_host(request)}
    box.db.update_member(member["id"], **fields)
    fresh = dict(box.db.member_by_id(member["id"]))
    for key in ("session_id", "preview_role", "preview_member", "token_wallet", "session_exp", "stay"):
        if key in member:
            fresh[key] = member[key]
    return fresh


def _vault_scheme(member: dict) -> str:
    if str(member.get("vault_scheme") or "") == "v2":
        return "v2"
    if str(member.get("wrapped_private") or ""):
        return "v1"
    return "v2"


def _record_out(row) -> dict:
    writer = ""
    if "writer" in row.keys():
        writer = row["writer"] or ""
    iv = row["iv"]
    ciphertext = row["ciphertext"]
    hold = row["secret_ciphertext"] if "secret_ciphertext" in row.keys() else ""
    if row["kind"] == "login" and not hold:
        iv = ""
        ciphertext = ""
    return {
        "id": row["id"],
        "kind": row["kind"],
        "iv": iv,
        "ciphertext": ciphertext,
        "updated_at": row["updated_at"],
        "rev": int(row["rev"]),
        "writer": writer,
        "audience": _row_audience(row),
        "seq": int(row["seq"]) if "seq" in row.keys() and row["seq"] is not None else 0,
    }


def _login_hold(body: dict, kind: str) -> tuple[str | None, str | None]:
    """A login password is a second ciphertext. Other records cannot carry one."""
    present = "secret_iv" in body or "secret_ciphertext" in body
    if kind != "login" and not helpers.holds_secret(kind):
        if present:
            raise HTTPException(400, "Encrypted record is incomplete.")
        return None, None
    if not present:
        return "", ""
    iv = str(body.get("secret_iv") or "")
    ciphertext = str(body.get("secret_ciphertext") or "")
    if iv or ciphertext:
        if len(iv) < 8 or len(iv) > 64 or len(ciphertext) < 8:
            raise HTTPException(400, "Encrypted record is incomplete.")
        if len(ciphertext) > MAX_CIPHER_FILE:
            raise HTTPException(413, f"That record is over {MAX_CIPHER_FILE} characters.")
    return iv, ciphertext


def _reminder_flags(raw: dict) -> dict:
    return {
        "payby": raw.get("remind_payby", True) is not False,
        "due": raw.get("remind_due", True) is not False,
        "overdue": raw.get("remind_overdue", True) is not False,
        "event": raw.get("remind_event", True) is not False,
    }


def _cipher_fields(body: dict, kind: str | None = None) -> tuple[str, str]:
    iv = str(body.get("iv") or "")
    ciphertext = str(body.get("ciphertext") or "")
    if len(iv) < 8 or len(iv) > 64 or len(ciphertext) < 8:
        raise HTTPException(400, "Encrypted record is incomplete.")
    limit = FILE_CIPHER_MAX if kind in FILE_KINDS else MAX_CIPHER_FILE
    if len(ciphertext) > limit:
        if kind in FILE_KINDS:
            raise HTTPException(413, f"That file is over {FILE_CIPHER_MAX} characters.")
        raise HTTPException(413, f"That record is over {MAX_CIPHER_FILE} characters.")
    return iv, ciphertext


def _enforce_size(box: Box, business_id: str, kind: str, ciphertext: str, old_len: int):
    """old_len is bytes this write frees. History keeps the previous body, so an edit passes 0."""
    if kind in FILE_KINDS and len(ciphertext) > FILE_CIPHER_MAX:
        raise HTTPException(413, f"That file is over {FILE_CIPHER_MAX} characters.")
    biz = box.db.business(business_id)
    used = int(biz["blob_bytes"]) - old_len + len(ciphertext)
    if used > box.blob_cap:
        raise HTTPException(413, "This business is over its saved-file cap.")


def _rekey_records(raw) -> list[dict]:
    if raw is None:
        raw = []
    if not isinstance(raw, list):
        raise HTTPException(400, "Encrypted record is incomplete.")
    cleaned = []
    seen = set()
    for item in raw:
        if not isinstance(item, dict):
            raise HTTPException(400, "Encrypted record is incomplete.")
        rec_id = limits.require_id(item.get("id"))
        if rec_id in seen:
            raise HTTPException(400, "Encrypted record is incomplete.")
        seen.add(rec_id)
        iv, ciphertext = _cipher_fields(item)
        hold_iv = ""
        hold_ct = ""
        if "secret_iv" in item or "secret_ciphertext" in item:
            hold_iv = str(item.get("secret_iv") or "")
            hold_ct = str(item.get("secret_ciphertext") or "")
            if hold_iv or hold_ct:
                if len(hold_iv) < 8 or len(hold_iv) > 64 or len(hold_ct) < 8:
                    raise HTTPException(400, "Encrypted record is incomplete.")
                if len(hold_ct) > MAX_CIPHER_FILE:
                    raise HTTPException(413, f"That record is over {MAX_CIPHER_FILE} characters.")
        cleaned.append({
            "id": rec_id,
            "iv": iv,
            "ciphertext": ciphertext,
            "secret_iv": hold_iv,
            "secret_ciphertext": hold_ct,
            "base_rev": int(item.get("base_rev")),
        })
    return cleaned


def _rekey_messages(raw) -> list[dict]:
    if raw is None:
        raw = []
    if not isinstance(raw, list):
        raise HTTPException(400, "That message is not valid.")
    cleaned = []
    seen = set()
    for item in raw:
        if not isinstance(item, dict):
            raise HTTPException(400, "That message is not valid.")
        mid = limits.require_id(item.get("id"))
        if mid in seen:
            raise HTTPException(400, "That message is not valid.")
        seen.add(mid)
        iv, ciphertext = _message_cipher(item.get("iv"), item.get("ciphertext"), False)
        copy_iv, copy_cipher = _message_cipher(item.get("copy_iv"), item.get("copy_cipher"), False)
        cleaned.append({
            "id": mid, "iv": iv, "ciphertext": ciphertext,
            "copy_iv": copy_iv, "copy_cipher": copy_cipher,
            "base_rev": int(item.get("base_rev")),
        })
    return cleaned


def _rekey_activity(raw) -> list[dict]:
    if raw is None:
        raw = []
    if not isinstance(raw, list):
        raise HTTPException(400, "Unknown activity.")
    cleaned = []
    seen = set()
    for item in raw:
        if not isinstance(item, dict):
            raise HTTPException(400, "Unknown activity.")
        try:
            row_id = int(item.get("id"))
        except (TypeError, ValueError):
            raise HTTPException(400, "Unknown activity.")
        if isinstance(item.get("id"), bool) or row_id < 1 or row_id in seen:
            raise HTTPException(400, "Unknown activity.")
        seen.add(row_id)
        details_iv = str(item.get("details_iv") or "")
        details_ct = str(item.get("details_ct") or "")
        if len(details_iv) > limits.TEXT_CAP or len(details_ct) > limits.TEXT_CAP:
            raise HTTPException(400, "That text is too long.")
        cleaned.append({"id": row_id, "details_iv": details_iv, "details_ct": details_ct})
    return cleaned


def _client_activity(box: Box, member: dict, body: dict):
    act = body.get("activity")
    if not act:
        return
    action = str(act.get("action") or "")
    if action not in CLIENT_ACTIONS:
        raise HTTPException(400, "Unknown activity.")
    target = str(act.get("target") or "")
    details_iv = str(act.get("details_iv") or "")
    details_ct = str(act.get("details_ct") or "")
    if len(target) > 80 or len(details_iv) > limits.TEXT_CAP or len(details_ct) > limits.TEXT_CAP:
        raise HTTPException(400, "That text is too long.")
    box.db.append_activity(
        member["business_id"], member["wallet"], action, target, details_iv, details_ct,
    )


def _team_target(box: Box, member: dict, member_id: str):
    target = box.db.member_by_id(member_id)
    if not target or target["business_id"] != member["business_id"] or target["status"] == "removed":
        raise HTTPException(404, "Member not found.")
    return target


def _status_label(person) -> str:
    status = person["status"]
    if status == "removed":
        return "Removed"
    if status == "declined":
        return "Declined"
    if status == "waiting":
        return "Invited, not accepted yet"
    wrapped = str(person["wrapped_bdk"] or "").strip()
    if wrapped:
        return "Active"
    added = str(person["added_by"] or "").lower()
    founder = (
        person["role"] == "owner"
        and status == "active"
        and bool(added)
        and added == str(person["wallet"] or "").lower()
    )
    if founder:
        return "Active"
    if status == "active":
        return "Accepted, needs the key"
    return "Removed"


def _member_idle(member: dict, idle_max: int, fallback: int) -> int:
    raw = None
    if "idle_minutes" in member.keys():
        raw = member["idle_minutes"]
    if raw is None:
        return clamp_choice(fallback, idle_max, 5)
    return clamp_choice(raw, idle_max, fallback)


def _public_member(box: Box, member: dict, biz) -> dict:
    rules, idle_max, keep = _desk_prefs(box, biz)
    seat = box.db.next_seat(member["business_id"], member["wallet"])
    _rules_only, fallback = _rules_and_idle(box, biz)
    idle = _member_idle(member, idle_max, fallback)
    return {
        "wallet": member["wallet"],
        "business_id": member["business_id"],
        "role": member["role"],
        "effective_role": _role(box, member),
        "status": _status_label(member),
        "terms_ok": member["terms_version"] == TERMS_VERSION,
        "terms_version": TERMS_VERSION,
        "pin_set": bool(member["pay_pin_hash"]),
        "pay_fails": member["pay_fails"],
        "pay_hard_lock": bool(member["pay_hard_lock"]),
        "pay_locked_until": member["pay_locked_until"],
        "has_pubkey": bool(member["public_key"]),
        "has_bdk": bool(member["wrapped_bdk"]),
        "has_odk": _role(box, member) == "owner" and bool(member.get("wrapped_odk")),
        "public_key": member["public_key"] or "",
        "wrapped_private": member["wrapped_private"] or "",
        "wrapped_bdk": member["wrapped_bdk"] or "",
        "wrapped_odk": (member.get("wrapped_odk") or "") if _role(box, member) == "owner" else "",
        "bdk_sealer": member["bdk_sealer"] if "bdk_sealer" in member.keys() else "",
        "odk_sealer": (member["odk_sealer"] if "odk_sealer" in member.keys() else "") if _role(box, member) == "owner" else "",
        "vault_salt": member.get("vault_salt") or "",
        "vault_domain": member.get("vault_domain") or "",
        "vault_scheme": _vault_scheme(member),
        "spending_limit_cents": biz["spending_limit_cents"],
        "approver_limit_cents": int(biz["approver_limit_cents"]),
        "two_approval_cents": int(biz["two_approval_cents"]),
        "menu": _menu_public(biz["menu_json"]),
        "anchor_on": bool(biz["anchor_on"]),
        "anchor_wallet": str(biz["anchor_wallet"] or ""),
        "operator": _is_operator(box, member),
        "briefing_on": bool(biz["briefing_on"]),
        "briefing_time": biz["briefing_time"] or "08:00",
        "briefing_days": biz["briefing_days"] or "weekdays",
        "briefing_tz": biz["briefing_tz"] or "UTC",
        "briefing_summary": bool(biz["briefing_summary"]),
        "briefing_mute": bool(member["briefing_mute"]),
        "message_mute": _mute_of(member),
        "report_take": bool(biz["report_take"]),
        "report_roles": _report_roles(biz),
        "approver_contacts": _rules_raw(biz).get("approver_contacts") is True,
        "pay_lead_days": calendarmath.clamp_lead(_rules_raw(biz).get("pay_lead_days", 3)),
        "reminders": _reminder_flags(_rules_raw(biz)),
        "sync": calsync.public_state(_rules_raw(biz), box.db.path, biz["id"]),
        "rules": rules,
        "models": {
            "pay": biz["model_pay"],
            "read": biz["model_read"],
            "review": biz["model_review"],
            "chat": biz["model_chat"],
        },
        "pay_tested": _merged_pay_tested(box, biz),
        "ai_budget_lcai": round(_budget_milli(biz) / 1000, 3),
        "build": BUILD,
        "mode": box.mode,
        "idle_minutes": idle,
        "idle_max": idle_max,
        "keep_awake": keep,
        "browser": "awake" if box.browser_awake else "asleep",
        "member_id": member["id"],
        "session_exp": member.get("session_exp"),
        "stay": bool(member.get("stay")),
        "setup": setupstate.public(biz["setup_json"] if "setup_json" in biz.keys() else "", _role(box, member)),
        "next_place": int(seat["place"]) if seat else 0,
        "next_id": seat["id"] if seat else "",
        "next_words": succession.plain_status(seat["status"]) if seat else "",
        "clock_banner": _clock_banner(box, member["business_id"]),
        **_takeover_view(box, member),
        "pay_wait": _pay_wait(box, member["business_id"]),
        "next_ready": box.db.next_finished(member["business_id"]),
        **_switch_public(box, member, biz),
    }


def _security(box: Box, member, severity: str, rule: str, message: str):
    enabled = True
    try:
        rules = json.loads(box.db.business(member["business_id"])["rules_json"])
        enabled = bool((rules.get(rule) or {}).get("on", True))
    except Exception:
        enabled = True
    if not enabled:
        return
    box.db.add_security_alert(member["business_id"], severity, rule, message, member["wallet"])


def _vapid_object(private: str):
    """A Vapid instance. PEM text is not a form pywebpush can load itself."""
    from py_vapid import Vapid
    text = str(private or "").strip()
    if not text:
        return None
    if "BEGIN" in text:
        vapid = Vapid.from_pem(text.encode())
    else:
        vapid = Vapid.from_string(text)
    # This install's subject is its own https address, which the signer
    # accepts when strict mailto checking is off.
    vapid.conf["no-strict"] = True
    return vapid


def _ensure_vapid(box: Box):
    if box.vapid is not None and box.vapid_public:
        return
    with _FILE_LOCK:
        if box.vapid is not None and box.vapid_public:
            return
        private_env = os.environ.get("VAPID_PRIVATE_KEY") or ""
        public_env = os.environ.get("VAPID_PUBLIC_KEY") or ""
        if private_env and public_env:
            private = private_env.replace("\\n", "\n")
            public = public_env
        else:
            path = box.data_dir / "vapid.json"
            if not path.is_file():
                try:
                    from py_vapid import Vapid
                    vapid = Vapid()
                    vapid.generate_keys()
                    raw_pub = vapid.public_key.public_bytes(
                        __import__("cryptography.hazmat.primitives.serialization", fromlist=["Encoding"]).Encoding.X962,
                        __import__("cryptography.hazmat.primitives.serialization", fromlist=["PublicFormat"]).PublicFormat.UncompressedPoint,
                    )
                    public = base64.urlsafe_b64encode(raw_pub).decode().rstrip("=")
                    pem = vapid.private_pem()
                    private = pem.decode() if isinstance(pem, bytes) else pem
                except Exception as exc:
                    logging.getLogger("server").info("push key was not created: %s", type(exc).__name__)
                    return
                body = json.dumps({"private": private, "public": public}).encode("utf-8")
                _create_file(path, body)
            try:
                os.chmod(path, 0o600)
            except OSError:
                pass
            saved = json.loads(path.read_text(encoding="utf-8"))
            private = saved.get("private") or ""
            public = saved.get("public") or ""
        try:
            vapid = _vapid_object(private)
        except Exception as exc:
            logging.getLogger("server").info("push key was not readable: %s", type(exc).__name__)
            return
        if vapid is None:
            return
        box.vapid = vapid
        box.vapid_private = private
        box.vapid_public = public


def _push_endpoint(url: str) -> bool:
    """Browser push services only. Any other https address is refused."""
    import demopolicy
    return demopolicy.push_service(url)


class _PushReply:
    def __init__(self, response):
        self.status_code = response.status_code
        self.text = response.text
        self.headers = response.headers
        self.reason = getattr(response, "reason_phrase", "")


class _PushHttp:
    """The encrypted push body goes out through the same guarded fetch."""

    def __init__(self, mode=None):
        self.mode = mode

    def post(self, url, data=None, headers=None, timeout=None, **_extra):
        import outbound
        body = data if isinstance(data, bytes) else str(data or "").encode()
        response = outbound.send(
            "POST",
            url,
            headers=dict(headers or {}),
            content=body,
            timeout=float(timeout or outbound.CARD_DEADLINE),
            max_bytes=64 * 1024,
            mode=self.mode,
        )
        return _PushReply(response)


def _deliver_push(box: Box, sub: dict, payload: str, vapid, subject: str) -> bool:
    """True only when the push service accepted this one device."""
    import outbound
    if not _push_endpoint(sub.get("endpoint") or ""):
        box.db.mark_push_result(sub["id"], False)
        return False
    try:
        from pywebpush import webpush
        webpush(
            subscription_info={
                "endpoint": sub["endpoint"],
                "keys": {"p256dh": sub["p256dh"], "auth": sub["auth"]},
            },
            data=payload,
            vapid_private_key=vapid,
            vapid_claims={"sub": subject},
            timeout=outbound.CARD_DEADLINE,
            requests_session=_PushHttp(box.mode),
        )
    except Exception as exc:
        logging.getLogger("server").info("push failed: %s", type(exc).__name__)
        box.db.mark_push_result(sub["id"], False)
        return False
    box.db.mark_push_result(sub["id"], True)
    return True


def _mute_of(member) -> list[str]:
    raw = ""
    if "notify_mute" in member.keys():
        raw = member["notify_mute"] or ""
    return [part for part in str(raw).split(",") if part in inbox.EVENT_TYPES]


def _message_cipher(iv, ciphertext, required: bool) -> tuple[str, str]:
    iv = str(iv or "")
    ciphertext = str(ciphertext or "")
    if not required and not iv and not ciphertext:
        return "", ""
    if len(iv) < 8 or len(iv) > 64 or len(ciphertext) < 8 or len(ciphertext) > 20000:
        raise HTTPException(400, "That message is not valid.")
    return iv, ciphertext


def _message_out(row) -> dict:
    return {
        "id": row["id"],
        "channel": row["channel"],
        "sender_id": row["sender_id"],
        "recipient_id": row["recipient_id"] or "",
        "iv": row["iv"] or "",
        "ciphertext": row["ciphertext"] or "",
        "copy_iv": row["copy_iv"] or "",
        "copy_cipher": row["copy_cipher"] or "",
        "event_type": row["event_type"] or "",
        "event_bill": row["event_bill"] or "",
        "event_run": row["event_run"] or "",
        "created_at": row["created_at"],
        "edited_at": row["edited_at"] or "",
        "deleted": bool(int(row["deleted"] or 0)),
        "rev": int(row["rev"]),
    }


def _message_visible(box: Box, member, row) -> bool:
    channel = row["channel"]
    if channel == "team":
        return True
    if channel == "direct":
        return row["sender_id"] == member["id"] or row["recipient_id"] == member["id"]
    if channel != "betty":
        return False
    person = _switch_on(box, member)
    if person is not None:
        if row["event_bill"] and not permits.may(person, "bills"):
            return False
        return True
    if _role(box, member) == "owner":
        return True
    if _role(box, member) != "approver":
        return False
    return bool(row["event_bill"])


def _betty_event(box: Box, business_id: str, kind: str, bill_id: str, run_id: str):
    try:
        kind, bill_id, run_id = inbox.event_ids({"type": kind, "bill_id": bill_id, "run_id": run_id})
    except ValueError:
        return None
    saved = box.db.add_message(
        business_id, "betty", "betty", "", "", "", "", "", kind, bill_id, run_id,
    )
    box.db.append_activity(business_id, "betty", "message_event", kind, "", "")
    for person in box.db.members(business_id):
        if person["status"] == "removed":
            continue
        if kind in _mute_of(person):
            continue
        if person["role"] != "owner" and not bill_id:
            continue
        _push(box, business_id, person["wallet"], inbox.PUSH_TEXT, "message")
    return saved


def _push_message_notice(box: Box, business_id: str, sender_id: str, recipient_id: str) -> None:
    for person in box.db.members(business_id):
        if person["status"] == "removed" or person["id"] == sender_id:
            continue
        if recipient_id and person["id"] != recipient_id:
            continue
        _push(box, business_id, person["wallet"], inbox.PUSH_TEXT, "message")


def _vapid_subject(box: Box) -> str:
    if box.public_url_set or box.mode == "demo":
        return box.public_url
    return str(box.request_origin or "")


def _removed_only(box: Box, business_id: str, wallet: str) -> bool:
    """True when this wallet's only seat on the company is removed."""
    wanted = str(wallet or "").lower()
    if not wanted:
        return False
    removed = False
    live = False
    for person in box.db.members(business_id):
        if str(person["wallet"] or "").lower() != wanted:
            continue
        status = str(person["status"] or "")
        if status == "removed":
            removed = True
        elif status in {"active", "waiting"}:
            live = True
    return removed and not live


# A reminder waits this long to learn whether a device got it. A slow push
# stays unfinished and is tried on a later tick, not marked done.
_PUSH_WAIT = 2.0
_PUSH_HOLD = 30.0
_REMINDER_GAPS = (120.0, 600.0, 3600.0, 21600.0, 86400.0)
_reminder_var: contextvars.ContextVar[str] = contextvars.ContextVar("betty_reminder", default="")
_push_lock = threading.Lock()
_push_busy: set[tuple[str, str]] = set()
_push_sent: set[tuple[str, str]] = set()


class _PushResult:
    """The real outcome of one reminder. A mocked _push returns None instead."""

    def __init__(self, sent: int, devices: int, pending: int, nothing: bool):
        self.sent = sent
        self.devices = devices
        self.pending = pending
        self.nothing = nothing


def _push_state(reminder_id: str, sub_id: str) -> str:
    with _push_lock:
        key = (reminder_id, sub_id)
        if key in _push_sent:
            return "sent"
        if key in _push_busy:
            return "busy"
        return "open"


def _push_hold(reminder_id: str, sub_id: str) -> None:
    with _push_lock:
        _push_busy.add((reminder_id, sub_id))


def _push_finish(reminder_id: str, sub_id: str, ok: bool) -> None:
    with _push_lock:
        key = (reminder_id, sub_id)
        _push_busy.discard(key)
        if ok:
            _push_sent.add(key)


def _push_busy_reminder(reminder_id: str) -> bool:
    with _push_lock:
        return any(rid == reminder_id for rid, _sub in _push_busy)


def _push_forget(reminder_id: str) -> None:
    with _push_lock:
        for key in [key for key in _push_sent if key[0] == reminder_id]:
            _push_sent.discard(key)


def _finish_reminder(box: Box, reminder_id: str) -> None:
    _push_forget(reminder_id)
    box.db.mark_reminder(reminder_id)


def _defer_reminder(box: Box, row, now: float, count_try: bool) -> None:
    """Move an unsent reminder forward. A counted try uses the next longer gap."""
    tries, _hits = box.db.reminder_delivery(row["id"])
    if count_try:
        gap = _REMINDER_GAPS[min(tries, len(_REMINDER_GAPS) - 1)]
        box.db.defer_reminder(row["id"], now + gap, tries + 1)
        return
    box.db.defer_reminder(row["id"], now + _PUSH_HOLD, tries)


def _push(box: Box, business_id: str, wallet: str, body: str, kind: str):
    import outbound
    reminder_id = _reminder_var.get()
    wanted = str(wallet or "").lower()
    active = any(
        str(person["wallet"] or "").lower() == wanted and str(person["status"] or "") == "active"
        for person in box.db.members(business_id)
    )
    if not active:
        if reminder_id:
            return _PushResult(0, 0, 0, True)
        return None
    subs = list(box.db.push_subs(business_id, wallet))
    if reminder_id and not subs:
        return _PushResult(0, 0, 0, True)
    _ensure_vapid(box)
    subject = _vapid_subject(box)
    if box.vapid is None or not subject:
        if reminder_id:
            return _PushResult(0, len(subs), 0, False)
        return None
    payload = json.dumps({"kind": kind, "body": body})
    if not reminder_id:
        for sub in subs:
            item = {
                "id": sub["id"],
                "endpoint": sub["endpoint"],
                "p256dh": sub["p256dh"],
                "auth": sub["auth"],
            }
            outbound.enqueue(
                "push:" + item["endpoint"],
                lambda item=item, payload=payload, vapid=box.vapid, subject=subject: _deliver_push(
                    box, item, payload, vapid, subject,
                ),
            )
        return None
    _tries, hits = box.db.reminder_delivery(reminder_id)
    sent = 0
    pending = 0
    waiting = []
    for sub in subs:
        item = {
            "id": sub["id"],
            "endpoint": sub["endpoint"],
            "p256dh": sub["p256dh"],
            "auth": sub["auth"],
        }
        sub_id = item["id"]
        known = _push_state(reminder_id, sub_id)
        if sub_id in hits or known == "sent":
            sent += 1
            continue
        if known == "busy":
            pending += 1
            continue
        event = threading.Event()
        state = {"ok": False, "done": False}
        _push_hold(reminder_id, sub_id)

        def run(item=item, event=event, state=state, sub_id=sub_id):
            try:
                ok = bool(_deliver_push(box, item, payload, box.vapid, subject))
                if ok:
                    _push_finish(reminder_id, sub_id, True)
                    box.db.note_reminder_sent(reminder_id, sub_id)
                    state["ok"] = True
            finally:
                if not state["ok"]:
                    _push_finish(reminder_id, sub_id, False)
                state["done"] = True
                event.set()

        accepted = outbound.enqueue("push:" + item["endpoint"], run)
        if not accepted:
            _push_finish(reminder_id, sub_id, False)
            state["done"] = True
            event.set()
        waiting.append((event, state))
    deadline = time.monotonic() + _PUSH_WAIT
    for event, state in waiting:
        left = deadline - time.monotonic()
        if left > 0:
            event.wait(left)
        if not state["done"]:
            pending += 1
        elif state["ok"]:
            sent += 1
    return _PushResult(sent, len(subs), pending, False)


app = create_app()
