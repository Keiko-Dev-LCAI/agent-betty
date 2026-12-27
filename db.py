"""SQLite storage. Bill, vendor, login, receipt and history bodies are ciphertext."""

from __future__ import annotations

import calendar
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import threading
import time
import uuid
from pathlib import Path

from chainlog import GENESIS, entry_hash, entry_hash_v2
from limits import ID_RE, TEXT_CAP, device_room
from machines import MachineRefuse, move_bill, move_run, note_click, paid_mark
from setupstate import done_all, dumps as dumps_setup

PUSH_CAP = 5
PUSH_FAILS = 3
NONCE_CAP = 128
TASK_KEEP = 50
# One list for sweep, reset, and removing a company. The schema test fails
# when a table with business_id is missing from this list.
BUSINESS_TABLES = (
    "activity",
    "agent_bills",
    "agent_partners",
    "agent_settings",
    "agent_tasks",
    "ai_jobs",
    "anchors",
    "archived_records",
    "auto_rules",
    "bill_payments",
    "bill_terms",
    "extension_devices",
    "handover",
    "imported_activity",
    "login_policy",
    "members",
    "messages",
    "next_people",
    "owner_clock",
    "outside_agents",
    "outside_pays",
    "outside_quotes",
    "outside_seed",
    "post_once",
    "meeting_open",
    "practice_pages",
    "practice_posts",
    "practice_stamps",
    "practice_stock",
    "push_subs",
    "record_revs",
    "record_tombstones",
    "records",
    "reminders",
    "report_schedules",
    "runs",
    "security_alerts",
    "sessions",
    "signin_hosts",
    "vendor_pay",
    "vendor_site_checks",
    "write_counts",
    "bill_draft",
    "bill_seen",
    "drawer_people",
    "drawer_wraps",
    "drawers",
    "hr_may",
    "hurry_cards",
    "hurry_code_people",
    "hurry_code_wraps",
    "hurry_codes",
    "hurry_groups",
    "hurry_people",
    "paper_pieces",
    "paper_wraps",
    "papers",
    "person_switch",
    "switch_undo",
)
RESET_KEEP = frozenset({"members", "sessions"})

SCHEMA = """
CREATE TABLE IF NOT EXISTS businesses (
  id TEXT PRIMARY KEY,
  mode TEXT NOT NULL,
  created_at TEXT NOT NULL,
  last_use TEXT NOT NULL,
  spending_limit_cents INTEGER NOT NULL,
  rules_json TEXT NOT NULL,
  model_pay TEXT,
  model_read TEXT,
  model_review TEXT,
  model_chat TEXT,
  blob_bytes INTEGER NOT NULL DEFAULT 0,
  unlocked_json TEXT NOT NULL DEFAULT '[]',
  anchor_on INTEGER NOT NULL DEFAULT 0,
  anchor_wallet TEXT NOT NULL DEFAULT '',
  briefing_on INTEGER NOT NULL DEFAULT 0,
  briefing_time TEXT NOT NULL DEFAULT '08:00',
  briefing_days TEXT NOT NULL DEFAULT 'weekdays',
  briefing_tz TEXT NOT NULL DEFAULT 'UTC',
  briefing_summary INTEGER NOT NULL DEFAULT 0,
  briefing_last TEXT NOT NULL DEFAULT '',
  approver_limit_cents INTEGER NOT NULL DEFAULT -1,
  two_approval_cents INTEGER NOT NULL DEFAULT -1,
  menu_json TEXT NOT NULL DEFAULT '{}',
  report_take INTEGER NOT NULL DEFAULT 0,
  model_checks_json TEXT NOT NULL DEFAULT '{}',
  ai_budget_milli INTEGER NOT NULL DEFAULT 0,
  setup_json TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS members (
  id TEXT PRIMARY KEY,
  business_id TEXT NOT NULL,
  wallet TEXT NOT NULL,
  role TEXT NOT NULL,
  status TEXT NOT NULL,
  public_key TEXT,
  wrapped_private TEXT,
  wrapped_bdk TEXT,
  added_by TEXT,
  added_at TEXT,
  last_signin TEXT,
  pay_pin_hash TEXT,
  pay_fails INTEGER NOT NULL DEFAULT 0,
  pay_locked_until REAL,
  pay_hard_lock INTEGER NOT NULL DEFAULT 0,
  pin_reset_ok INTEGER NOT NULL DEFAULT 0,
  terms_version TEXT,
  terms_agreed_at TEXT,
  removed_at TEXT,
  briefing_mute INTEGER NOT NULL DEFAULT 0,
  notify_mute TEXT NOT NULL DEFAULT '',
  vault_salt TEXT NOT NULL DEFAULT '',
  vault_domain TEXT NOT NULL DEFAULT '',
  vault_scheme TEXT NOT NULL DEFAULT '',
  wrapped_odk TEXT NOT NULL DEFAULT '',
  bdk_sealer TEXT NOT NULL DEFAULT '',
  odk_sealer TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS next_people (
  id TEXT PRIMARY KEY,
  business_id TEXT NOT NULL,
  wallet TEXT NOT NULL,
  label TEXT NOT NULL DEFAULT '',
  place INTEGER NOT NULL,
  status TEXT NOT NULL,
  public_key TEXT NOT NULL DEFAULT '',
  wrapped_private TEXT NOT NULL DEFAULT '',
  wrapped_bdk TEXT NOT NULL DEFAULT '',
  wrapped_odk TEXT NOT NULL DEFAULT '',
  bdk_sealer TEXT NOT NULL DEFAULT '',
  odk_sealer TEXT NOT NULL DEFAULT '',
  vault_salt TEXT NOT NULL DEFAULT '',
  vault_domain TEXT NOT NULL DEFAULT '',
  asked_at TEXT NOT NULL,
  accepted_at TEXT NOT NULL DEFAULT '',
  finished_at TEXT NOT NULL DEFAULT '',
  last_checkin TEXT NOT NULL DEFAULT '',
  checkin_told TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS owner_clock (
  business_id TEXT PRIMARY KEY,
  phase TEXT NOT NULL DEFAULT 'normal',
  seen_at TEXT NOT NULL DEFAULT '',
  last_tick TEXT NOT NULL DEFAULT '',
  run_seconds INTEGER NOT NULL DEFAULT 0,
  open_seconds INTEGER NOT NULL DEFAULT 0,
  hold_seconds INTEGER NOT NULL DEFAULT 0,
  told TEXT NOT NULL DEFAULT '',
  taken INTEGER NOT NULL DEFAULT 0,
  taken_wallet TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS messages (
  business_id TEXT NOT NULL,
  id TEXT NOT NULL,
  channel TEXT NOT NULL,
  sender_id TEXT NOT NULL,
  recipient_id TEXT NOT NULL DEFAULT '',
  iv TEXT NOT NULL DEFAULT '',
  ciphertext TEXT NOT NULL DEFAULT '',
  copy_iv TEXT NOT NULL DEFAULT '',
  copy_cipher TEXT NOT NULL DEFAULT '',
  event_type TEXT NOT NULL DEFAULT '',
  event_bill TEXT NOT NULL DEFAULT '',
  event_run TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  edited_at TEXT NOT NULL DEFAULT '',
  deleted INTEGER NOT NULL DEFAULT 0,
  rev INTEGER NOT NULL DEFAULT 1,
  PRIMARY KEY (business_id, id)
);
CREATE TABLE IF NOT EXISTS nonces (
  nonce TEXT PRIMARY KEY,
  wallet TEXT NOT NULL,
  message TEXT NOT NULL,
  expires_at REAL NOT NULL,
  used INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS sessions (
  id TEXT PRIMARY KEY,
  token_hash TEXT NOT NULL UNIQUE,
  wallet TEXT NOT NULL,
  business_id TEXT NOT NULL,
  expires_at REAL NOT NULL,
  preview_role TEXT,
  device_id TEXT,
  stay INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS devices (
  device_id TEXT NOT NULL,
  member_id TEXT NOT NULL,
  has_pin INTEGER NOT NULL DEFAULT 0,
  first_seen TEXT NOT NULL,
  last_seen TEXT NOT NULL,
  PRIMARY KEY (device_id, member_id)
);
CREATE TABLE IF NOT EXISTS device_login (
  device_id TEXT NOT NULL,
  wallet TEXT NOT NULL,
  secret TEXT NOT NULL,
  verifier TEXT NOT NULL,
  fails INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (device_id, wallet)
);
CREATE TABLE IF NOT EXISTS records (
  business_id TEXT NOT NULL,
  id TEXT NOT NULL,
  kind TEXT NOT NULL,
  iv TEXT NOT NULL,
  ciphertext TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  rev INTEGER NOT NULL DEFAULT 1,
  writer TEXT NOT NULL DEFAULT '',
  audience TEXT NOT NULL DEFAULT '',
  seq INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (business_id, id)
);
CREATE TABLE IF NOT EXISTS record_revs (
  business_id TEXT NOT NULL,
  id TEXT NOT NULL,
  rev INTEGER NOT NULL,
  kind TEXT NOT NULL,
  iv TEXT NOT NULL,
  ciphertext TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  writer TEXT NOT NULL DEFAULT '',
  audience TEXT NOT NULL DEFAULT '',
  PRIMARY KEY (business_id, id, rev)
);
CREATE TABLE IF NOT EXISTS activity (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  business_id TEXT NOT NULL,
  ts TEXT NOT NULL,
  wallet TEXT NOT NULL,
  action TEXT NOT NULL,
  target TEXT NOT NULL DEFAULT '',
  prev_hash TEXT NOT NULL,
  entry_hash TEXT NOT NULL,
  details_iv TEXT NOT NULL DEFAULT '',
  details_ct TEXT NOT NULL DEFAULT '',
  rev TEXT NOT NULL DEFAULT '',
  promise TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS security_alerts (
  id TEXT PRIMARY KEY,
  business_id TEXT NOT NULL,
  ts TEXT NOT NULL,
  severity TEXT NOT NULL,
  rule TEXT NOT NULL,
  message TEXT NOT NULL,
  status TEXT NOT NULL,
  snooze_until TEXT,
  wallet TEXT NOT NULL,
  vendor_id TEXT NOT NULL DEFAULT '',
  bill_ids TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS push_subs (
  id TEXT PRIMARY KEY,
  business_id TEXT NOT NULL,
  wallet TEXT NOT NULL,
  endpoint TEXT NOT NULL,
  p256dh TEXT NOT NULL,
  auth TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reminders (
  id TEXT PRIMARY KEY,
  business_id TEXT NOT NULL,
  wallet TEXT NOT NULL,
  fire_at REAL NOT NULL,
  sent INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS demo_jobs (
  day TEXT NOT NULL,
  wallet TEXT NOT NULL,
  n INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (day, wallet)
);
CREATE TABLE IF NOT EXISTS runs (
  id TEXT PRIMARY KEY,
  business_id TEXT NOT NULL,
  bill_id TEXT NOT NULL,
  wallet TEXT NOT NULL,
  status TEXT NOT NULL,
  step_count INTEGER NOT NULL DEFAULT 0,
  ai_jobs INTEGER NOT NULL DEFAULT 0,
  started_at TEXT NOT NULL,
  ended_at TEXT,
  last_message TEXT NOT NULL DEFAULT '',
  submitted INTEGER NOT NULL DEFAULT 0,
  wait_at TEXT,
  approvals_asked INTEGER NOT NULL DEFAULT 0,
  pins_checked INTEGER NOT NULL DEFAULT 0,
  offer_check TEXT NOT NULL DEFAULT '',
  terms_key TEXT NOT NULL DEFAULT '',
  receipt_seal TEXT NOT NULL DEFAULT '',
  fail_status INTEGER NOT NULL DEFAULT 0,
  fail_model TEXT NOT NULL DEFAULT '',
  fail_job TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS login_policy (
  business_id TEXT NOT NULL,
  login_id TEXT NOT NULL,
  host TEXT NOT NULL DEFAULT '',
  kind TEXT NOT NULL DEFAULT '',
  pay_allowed INTEGER NOT NULL DEFAULT 0,
  login_url TEXT NOT NULL DEFAULT '',
  PRIMARY KEY (business_id, login_id)
);
CREATE TABLE IF NOT EXISTS demo_pay_runs (
  day TEXT NOT NULL,
  wallet TEXT NOT NULL,
  n INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (day, wallet)
);
CREATE TABLE IF NOT EXISTS demo_form_runs (
  day TEXT NOT NULL,
  wallet TEXT NOT NULL,
  n INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (day, wallet)
);
CREATE TABLE IF NOT EXISTS demo_summary_runs (
  day TEXT NOT NULL,
  wallet TEXT NOT NULL,
  n INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (day, wallet)
);
CREATE TABLE IF NOT EXISTS demo_ask_runs (
  day TEXT NOT NULL,
  wallet TEXT NOT NULL,
  n INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (day, wallet)
);
CREATE TABLE IF NOT EXISTS demo_lcai (
  day TEXT PRIMARY KEY,
  milli INTEGER NOT NULL DEFAULT 0,
  jobs INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS anchors (
  id TEXT PRIMARY KEY,
  business_id TEXT NOT NULL,
  bill_id TEXT NOT NULL,
  tx_hash TEXT NOT NULL,
  created_at TEXT NOT NULL,
  checked INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_runs_biz ON runs(business_id, status);
CREATE INDEX IF NOT EXISTS idx_members_wallet ON members(wallet);
CREATE INDEX IF NOT EXISTS idx_records_biz ON records(business_id, kind);
CREATE INDEX IF NOT EXISTS idx_activity_biz ON activity(business_id, id);
CREATE INDEX IF NOT EXISTS idx_activity_target ON activity(business_id, target, action);
CREATE TABLE IF NOT EXISTS write_counts (
  day TEXT NOT NULL,
  business_id TEXT NOT NULL,
  member_key TEXT NOT NULL,
  kind TEXT NOT NULL,
  n INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (day, business_id, member_key, kind)
);
CREATE TABLE IF NOT EXISTS auto_rules (
  id TEXT PRIMARY KEY,
  business_id TEXT NOT NULL,
  vendor_id TEXT NOT NULL,
  max_cents INTEGER NOT NULL,
  lead_days INTEGER NOT NULL DEFAULT 1,
  fingerprint TEXT NOT NULL,
  set_by TEXT NOT NULL,
  set_at TEXT NOT NULL,
  active INTEGER NOT NULL DEFAULT 1,
  applied INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS report_schedules (
  id TEXT NOT NULL,
  business_id TEXT NOT NULL,
  wallet TEXT NOT NULL,
  kind TEXT NOT NULL,
  hhmm TEXT NOT NULL,
  weekday INTEGER NOT NULL DEFAULT -1,
  month_day INTEGER NOT NULL DEFAULT 0,
  tz TEXT NOT NULL,
  last_sent TEXT NOT NULL DEFAULT '',
  PRIMARY KEY (business_id, id)
);
"""


def _same_text(stored: str, proof: str) -> bool:
    left = stored.encode()
    right = proof.encode()
    if not left or len(left) != len(right):
        return False
    return hmac.compare_digest(left, right)


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# A deleted record stays visible to other desks for this long, then the row is dropped.
TOMBSTONE_DAYS = 30


def _plain_name(name: str) -> bool:
    return bool(name) and name[0].isalpha() and name.replace("_", "").isalnum()


def _cell(row, name: str) -> str:
    if row is None or name not in row.keys():
        return ""
    return str(row[name] or "")


def _epoch(stamp: str) -> float | None:
    try:
        return float(calendar.timegm(time.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ")))
    except (TypeError, ValueError):
        return None


class RevConflict(Exception):
    pass


class BlobCap(Exception):
    """Message bytes and record bytes share one saved-file cap."""


class WrapInvalid(Exception):
    """A wrap item is not a key the server can store."""


class WrapMismatch(Exception):
    """The wrap list is not the current set of members who hold a public key."""


def same_rev(row, base_rev) -> None:
    """The saved row is still the version this edit was made from.

    Call this inside the same transaction as the write. A mismatch writes nothing.
    """
    if row is None or isinstance(base_rev, bool):
        raise RevConflict()
    try:
        current = int(row["rev"])
        wanted = int(base_rev)
    except (TypeError, ValueError, KeyError):
        raise RevConflict()
    if wanted < 1 or current != wanted:
        raise RevConflict()


class DB:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.conn.executescript(SCHEMA)
        self._migrate()
        import paperstore
        import hurrystore
        paperstore.ensure(self)
        hurrystore.ensure(self)
        self.conn.commit()
        self._own_files()

    def _own_files(self) -> None:
        """The database that holds bill terms is readable only by this user."""
        for suffix in ("", "-wal", "-shm"):
            extra = Path(f"{self.path}{suffix}")
            if extra.exists():
                try:
                    os.chmod(extra, 0o600)
                except OSError:
                    pass

    def _migrate(self):
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS signin_hosts (
              business_id TEXT NOT NULL,
              subject_kind TEXT NOT NULL,
              subject_id TEXT NOT NULL,
              host TEXT NOT NULL,
              PRIMARY KEY (business_id, subject_kind, subject_id, host)
            )"""
        )
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS vendor_pay (
              business_id TEXT NOT NULL,
              vendor_id TEXT NOT NULL,
              fingerprint TEXT NOT NULL DEFAULT '',
              pending TEXT NOT NULL DEFAULT '',
              PRIMARY KEY (business_id, vendor_id)
            )"""
        )
        anchor_cols = {row[1] for row in self.conn.execute("PRAGMA table_info(anchors)")}
        if "checked" not in anchor_cols:
            self.conn.execute("ALTER TABLE anchors ADD COLUMN checked INTEGER NOT NULL DEFAULT 0")
        record_cols = {row[1] for row in self.conn.execute("PRAGMA table_info(records)")}
        if "rev" not in record_cols:
            self.conn.execute("ALTER TABLE records ADD COLUMN rev INTEGER NOT NULL DEFAULT 1")
        if "writer" not in record_cols:
            self.conn.execute("ALTER TABLE records ADD COLUMN writer TEXT NOT NULL DEFAULT ''")
        if "audience" not in record_cols:
            self.conn.execute("ALTER TABLE records ADD COLUMN audience TEXT NOT NULL DEFAULT ''")
        if "seq" not in record_cols:
            self.conn.execute("ALTER TABLE records ADD COLUMN seq INTEGER NOT NULL DEFAULT 0")
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS record_tombstones (
              business_id TEXT NOT NULL,
              id TEXT NOT NULL,
              kind TEXT NOT NULL,
              seq INTEGER NOT NULL,
              deleted_at TEXT NOT NULL,
              PRIMARY KEY (business_id, seq)
            )"""
        )
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS records_business_seq ON records(business_id, seq)"
        )
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_activity_target ON activity(business_id, target, action)"
        )
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS write_counts (
              day TEXT NOT NULL,
              business_id TEXT NOT NULL,
              member_key TEXT NOT NULL,
              kind TEXT NOT NULL,
              n INTEGER NOT NULL DEFAULT 0,
              PRIMARY KEY (day, business_id, member_key, kind)
            )"""
        )
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS device_login (
              device_id TEXT NOT NULL,
              wallet TEXT NOT NULL,
              secret TEXT NOT NULL,
              verifier TEXT NOT NULL,
              fails INTEGER NOT NULL DEFAULT 0,
              PRIMARY KEY (device_id, wallet)
            )"""
        )
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS archived_records (
              business_id TEXT NOT NULL,
              archive_id TEXT NOT NULL,
              id TEXT NOT NULL,
              rev INTEGER NOT NULL,
              kind TEXT NOT NULL,
              iv TEXT NOT NULL,
              ciphertext TEXT NOT NULL,
              updated_at TEXT NOT NULL,
              writer TEXT NOT NULL DEFAULT '',
              audience TEXT NOT NULL DEFAULT '',
              secret_iv TEXT NOT NULL DEFAULT '',
              secret_ciphertext TEXT NOT NULL DEFAULT '',
              PRIMARY KEY (business_id, archive_id, id, rev)
            )"""
        )
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS imported_activity (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              business_id TEXT NOT NULL,
              ts TEXT NOT NULL,
              wallet TEXT NOT NULL,
              action TEXT NOT NULL,
              target TEXT NOT NULL DEFAULT '',
              prev_hash TEXT NOT NULL,
              entry_hash TEXT NOT NULL,
              details_iv TEXT NOT NULL DEFAULT '',
              details_ct TEXT NOT NULL DEFAULT '',
              rev TEXT NOT NULL DEFAULT '',
              promise TEXT NOT NULL DEFAULT ''
            )"""
        )
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS bill_terms (
              business_id TEXT NOT NULL,
              bill_id TEXT NOT NULL,
              rev INTEGER NOT NULL,
              amount_cents INTEGER NOT NULL,
              terms_digest TEXT NOT NULL DEFAULT '',
              vendor_id TEXT NOT NULL DEFAULT '',
              due_date TEXT NOT NULL DEFAULT '',
              PRIMARY KEY (business_id, bill_id)
            )"""
        )
        self._migrate_bill_terms()
        session_cols = {row[1] for row in self.conn.execute("PRAGMA table_info(sessions)")}
        if "stay" not in session_cols:
            self.conn.execute("ALTER TABLE sessions ADD COLUMN stay INTEGER NOT NULL DEFAULT 0")
        if "signed_at" not in session_cols:
            self.conn.execute("ALTER TABLE sessions ADD COLUMN signed_at REAL NOT NULL DEFAULT 0")
        business_cols = {row[1] for row in self.conn.execute("PRAGMA table_info(businesses)")}
        if "unlocked_json" not in business_cols:
            self.conn.execute("ALTER TABLE businesses ADD COLUMN unlocked_json TEXT NOT NULL DEFAULT '[]'")
        activity_cols = {row[1] for row in self.conn.execute("PRAGMA table_info(activity)")}
        if "rev" not in activity_cols:
            self.conn.execute("ALTER TABLE activity ADD COLUMN rev TEXT NOT NULL DEFAULT ''")
        if "anchor_on" not in business_cols:
            self.conn.execute("ALTER TABLE businesses ADD COLUMN anchor_on INTEGER NOT NULL DEFAULT 0")
        for name, ddl in (
            ("briefing_on", "INTEGER NOT NULL DEFAULT 0"),
            ("briefing_time", "TEXT NOT NULL DEFAULT '08:00'"),
            ("briefing_days", "TEXT NOT NULL DEFAULT 'weekdays'"),
            ("briefing_tz", "TEXT NOT NULL DEFAULT 'UTC'"),
            ("briefing_summary", "INTEGER NOT NULL DEFAULT 0"),
            ("briefing_last", "TEXT NOT NULL DEFAULT ''"),
            ("approver_limit_cents", "INTEGER NOT NULL DEFAULT -1"),
            ("two_approval_cents", "INTEGER NOT NULL DEFAULT -1"),
            ("menu_json", "TEXT NOT NULL DEFAULT '{}'"),
            ("report_take", "INTEGER NOT NULL DEFAULT 0"),
            ("model_checks_json", "TEXT NOT NULL DEFAULT '{}'"),
            ("ai_budget_milli", "INTEGER NOT NULL DEFAULT 0"),
            ("anchor_wallet", "TEXT NOT NULL DEFAULT ''"),
            ("rekey_due", "TEXT NOT NULL DEFAULT ''"),
            ("display_name", "TEXT NOT NULL DEFAULT ''"),
            ("record_seq", "INTEGER NOT NULL DEFAULT 0"),
        ):
            if name not in business_cols:
                self.conn.execute(f"ALTER TABLE businesses ADD COLUMN {name} {ddl}")
        member_cols = {row[1] for row in self.conn.execute("PRAGMA table_info(members)")}
        if "briefing_mute" not in member_cols:
            self.conn.execute("ALTER TABLE members ADD COLUMN briefing_mute INTEGER NOT NULL DEFAULT 0")
        if "notify_mute" not in member_cols:
            self.conn.execute("ALTER TABLE members ADD COLUMN notify_mute TEXT NOT NULL DEFAULT ''")
        if "last_open" not in member_cols:
            self.conn.execute("ALTER TABLE members ADD COLUMN last_open REAL")
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS demo_ask_runs (
              day TEXT NOT NULL,
              wallet TEXT NOT NULL,
              n INTEGER NOT NULL DEFAULT 0,
              PRIMARY KEY (day, wallet)
            )"""
        )
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS messages (
              business_id TEXT NOT NULL,
              id TEXT NOT NULL,
              channel TEXT NOT NULL,
              sender_id TEXT NOT NULL,
              recipient_id TEXT NOT NULL DEFAULT '',
              iv TEXT NOT NULL DEFAULT '',
              ciphertext TEXT NOT NULL DEFAULT '',
              copy_iv TEXT NOT NULL DEFAULT '',
              copy_cipher TEXT NOT NULL DEFAULT '',
              event_type TEXT NOT NULL DEFAULT '',
              event_bill TEXT NOT NULL DEFAULT '',
              event_run TEXT NOT NULL DEFAULT '',
              created_at TEXT NOT NULL,
              edited_at TEXT NOT NULL DEFAULT '',
              deleted INTEGER NOT NULL DEFAULT 0,
              rev INTEGER NOT NULL DEFAULT 1,
              PRIMARY KEY (business_id, id)
            )"""
        )
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS record_revs (
              business_id TEXT NOT NULL,
              id TEXT NOT NULL,
              rev INTEGER NOT NULL,
              kind TEXT NOT NULL,
              iv TEXT NOT NULL,
              ciphertext TEXT NOT NULL,
              updated_at TEXT NOT NULL,
              writer TEXT NOT NULL DEFAULT '',
              audience TEXT NOT NULL DEFAULT '',
              PRIMARY KEY (business_id, id, rev)
            )"""
        )
        if "idle_minutes" not in member_cols:
            self.conn.execute("ALTER TABLE members ADD COLUMN idle_minutes INTEGER")
        for name in ("vault_salt", "vault_domain", "vault_scheme", "wrapped_odk", "bdk_sealer", "odk_sealer"):
            if name not in member_cols:
                self.conn.execute(f"ALTER TABLE members ADD COLUMN {name} TEXT NOT NULL DEFAULT ''")
        if "switch_mode" not in member_cols:
            self.conn.execute("ALTER TABLE members ADD COLUMN switch_mode INTEGER")
        session_cols = {row[1] for row in self.conn.execute("PRAGMA table_info(sessions)")}
        if "preview_member" not in session_cols:
            self.conn.execute("ALTER TABLE sessions ADD COLUMN preview_member TEXT NOT NULL DEFAULT ''")
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS person_switch (
              business_id TEXT NOT NULL,
              member_id TEXT NOT NULL,
              switch TEXT NOT NULL,
              state INTEGER NOT NULL DEFAULT 0,
              limit_cents INTEGER,
              scope TEXT NOT NULL DEFAULT 'company',
              PRIMARY KEY (business_id, member_id, switch, scope)
            )"""
        )
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS hr_may (
              business_id TEXT NOT NULL,
              member_id TEXT NOT NULL,
              item TEXT NOT NULL,
              scope TEXT NOT NULL DEFAULT 'company',
              PRIMARY KEY (business_id, member_id, item, scope)
            )"""
        )
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS switch_undo (
              id TEXT PRIMARY KEY,
              business_id TEXT NOT NULL,
              target_id TEXT NOT NULL,
              actor_id TEXT NOT NULL,
              before_json TEXT NOT NULL,
              created_at TEXT NOT NULL,
              undone INTEGER NOT NULL DEFAULT 0
            )"""
        )
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS bill_draft (
              business_id TEXT NOT NULL,
              id TEXT NOT NULL,
              added_by TEXT NOT NULL DEFAULT '',
              file_name TEXT NOT NULL DEFAULT '',
              created_at TEXT NOT NULL,
              PRIMARY KEY (business_id, id)
            )"""
        )
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS bill_seen (
              business_id TEXT NOT NULL,
              sha256 TEXT NOT NULL,
              bill_id TEXT NOT NULL,
              added_by TEXT NOT NULL DEFAULT '',
              created_at TEXT NOT NULL,
              PRIMARY KEY (business_id, sha256)
            )"""
        )
        alert_cols = {row[1] for row in self.conn.execute("PRAGMA table_info(security_alerts)")}
        if "vendor_id" not in alert_cols:
            self.conn.execute("ALTER TABLE security_alerts ADD COLUMN vendor_id TEXT NOT NULL DEFAULT ''")
        if "bill_ids" not in alert_cols:
            self.conn.execute("ALTER TABLE security_alerts ADD COLUMN bill_ids TEXT NOT NULL DEFAULT ''")
        reminder_cols = {row[1] for row in self.conn.execute("PRAGMA table_info(reminders)")}
        if "kind" not in reminder_cols:
            self.conn.execute("ALTER TABLE reminders ADD COLUMN kind TEXT NOT NULL DEFAULT 'bill'")
        if "bill_id" not in reminder_cols:
            self.conn.execute("ALTER TABLE reminders ADD COLUMN bill_id TEXT NOT NULL DEFAULT ''")
        if "tries" not in reminder_cols:
            self.conn.execute("ALTER TABLE reminders ADD COLUMN tries INTEGER NOT NULL DEFAULT 0")
        if "sent_to" not in reminder_cols:
            self.conn.execute("ALTER TABLE reminders ADD COLUMN sent_to TEXT NOT NULL DEFAULT ''")
        run_cols = {row[1] for row in self.conn.execute("PRAGMA table_info(runs)")}
        if "submitted" not in run_cols:
            self.conn.execute("ALTER TABLE runs ADD COLUMN submitted INTEGER NOT NULL DEFAULT 0")
        if "wait_at" not in run_cols:
            self.conn.execute("ALTER TABLE runs ADD COLUMN wait_at TEXT")
            self.conn.execute(
                "UPDATE runs SET wait_at=started_at WHERE status IN ('needs_you', 'confirm')"
            )
        if "approvals_asked" not in run_cols:
            self.conn.execute("ALTER TABLE runs ADD COLUMN approvals_asked INTEGER NOT NULL DEFAULT 0")
        if "pins_checked" not in run_cols:
            self.conn.execute("ALTER TABLE runs ADD COLUMN pins_checked INTEGER NOT NULL DEFAULT 0")
        if "offer_check" not in run_cols:
            self.conn.execute("ALTER TABLE runs ADD COLUMN offer_check TEXT NOT NULL DEFAULT ''")
        if "terms_key" not in run_cols:
            self.conn.execute("ALTER TABLE runs ADD COLUMN terms_key TEXT NOT NULL DEFAULT ''")
        if "receipt_seal" not in run_cols:
            self.conn.execute("ALTER TABLE runs ADD COLUMN receipt_seal TEXT NOT NULL DEFAULT ''")
        if "fail_status" not in run_cols:
            self.conn.execute("ALTER TABLE runs ADD COLUMN fail_status INTEGER NOT NULL DEFAULT 0")
        if "fail_model" not in run_cols:
            self.conn.execute("ALTER TABLE runs ADD COLUMN fail_model TEXT NOT NULL DEFAULT ''")
        if "fail_job" not in run_cols:
            self.conn.execute("ALTER TABLE runs ADD COLUMN fail_job TEXT NOT NULL DEFAULT ''")
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS bill_payments (
              business_id TEXT NOT NULL,
              bill_id TEXT NOT NULL,
              run_id TEXT NOT NULL DEFAULT '',
              conf_number TEXT NOT NULL DEFAULT '',
              paid_date TEXT NOT NULL DEFAULT '',
              amount_cents INTEGER NOT NULL DEFAULT 0,
              page_host TEXT NOT NULL DEFAULT '',
              vendor_id TEXT NOT NULL DEFAULT '',
              terms_key TEXT NOT NULL DEFAULT '',
              PRIMARY KEY (business_id, bill_id)
            )"""
        )
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS vendor_site_checks (
              business_id TEXT NOT NULL,
              vendor_id TEXT NOT NULL,
              check_key TEXT NOT NULL,
              PRIMARY KEY (business_id, vendor_id, check_key)
            )"""
        )
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS post_once (
              business_id TEXT NOT NULL,
              draft_key TEXT NOT NULL,
              place TEXT NOT NULL,
              state TEXT NOT NULL,
              PRIMARY KEY (business_id, draft_key)
            )"""
        )
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS meeting_open (
              business_id TEXT PRIMARY KEY,
              meeting_key TEXT NOT NULL,
              state TEXT NOT NULL
            )"""
        )
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS practice_posts (
              business_id TEXT NOT NULL,
              post_key TEXT NOT NULL,
              place TEXT NOT NULL,
              body TEXT NOT NULL,
              stamp TEXT NOT NULL DEFAULT 'Practice',
              PRIMARY KEY (business_id, post_key)
            )"""
        )
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS practice_pages (
              business_id TEXT NOT NULL,
              path TEXT NOT NULL,
              title TEXT NOT NULL,
              html TEXT NOT NULL,
              rev INTEGER NOT NULL DEFAULT 1,
              prior_html TEXT NOT NULL DEFAULT '',
              born INTEGER NOT NULL DEFAULT 0,
              stamp TEXT NOT NULL DEFAULT 'Practice',
              PRIMARY KEY (business_id, path)
            )"""
        )
        page_cols = {row[1] for row in self.conn.execute("PRAGMA table_info(practice_pages)")}
        if "stamp" not in page_cols:
            self.conn.execute("ALTER TABLE practice_pages ADD COLUMN stamp TEXT NOT NULL DEFAULT 'Practice'")
        post_cols = {row[1] for row in self.conn.execute("PRAGMA table_info(practice_posts)")}
        if "stamp" not in post_cols:
            self.conn.execute("ALTER TABLE practice_posts ADD COLUMN stamp TEXT NOT NULL DEFAULT 'Practice'")
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS practice_stock (
              business_id TEXT PRIMARY KEY,
              stamp TEXT NOT NULL,
              body TEXT NOT NULL
            )"""
        )
        if "setup_json" not in business_cols:
            self.conn.execute("ALTER TABLE businesses ADD COLUMN setup_json TEXT NOT NULL DEFAULT ''")
            self.conn.execute("UPDATE businesses SET setup_json=?", (dumps_setup(done_all()),))
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS login_policy (
              business_id TEXT NOT NULL,
              login_id TEXT NOT NULL,
              host TEXT NOT NULL DEFAULT '',
              kind TEXT NOT NULL DEFAULT '',
              pay_allowed INTEGER NOT NULL DEFAULT 0,
              login_url TEXT NOT NULL DEFAULT '',
              PRIMARY KEY (business_id, login_id)
            )"""
        )
        policy_cols = {row[1] for row in self.conn.execute("PRAGMA table_info(login_policy)")}
        if "login_url" not in policy_cols:
            self.conn.execute("ALTER TABLE login_policy ADD COLUMN login_url TEXT NOT NULL DEFAULT ''")
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS extension_devices (
              id TEXT PRIMARY KEY,
              business_id TEXT NOT NULL,
              wallet TEXT NOT NULL,
              token_hash TEXT NOT NULL UNIQUE,
              created REAL NOT NULL,
              expires REAL NOT NULL,
              revoked INTEGER NOT NULL DEFAULT 0,
              seen REAL NOT NULL DEFAULT 0
            )"""
        )
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS handover (
              business_id TEXT PRIMARY KEY,
              seller_id TEXT NOT NULL,
              seller_wallet TEXT NOT NULL,
              buyer_wallet TEXT NOT NULL,
              buyer_id TEXT NOT NULL DEFAULT '',
              ticks TEXT NOT NULL DEFAULT '',
              proved INTEGER NOT NULL DEFAULT 0,
              done INTEGER NOT NULL DEFAULT 0,
              updated_at TEXT NOT NULL DEFAULT ''
            )"""
        )
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS agent_partners (
              id TEXT PRIMARY KEY,
              business_id TEXT NOT NULL,
              name TEXT NOT NULL,
              vendor_id TEXT NOT NULL,
              vendor_name TEXT NOT NULL DEFAULT '',
              saved_account TEXT NOT NULL DEFAULT '',
              lcai_address TEXT NOT NULL DEFAULT '',
              login_id TEXT NOT NULL DEFAULT '',
              key_hash TEXT NOT NULL UNIQUE,
              reply_to TEXT NOT NULL DEFAULT '',
              created_at TEXT NOT NULL,
              last_used TEXT NOT NULL DEFAULT '',
              revoked INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS agent_bills (
              id TEXT PRIMARY KEY,
              business_id TEXT NOT NULL,
              partner_id TEXT NOT NULL,
              vendor_id TEXT NOT NULL,
              invoice_number TEXT NOT NULL,
              amount_cents INTEGER NOT NULL,
              kind TEXT NOT NULL DEFAULT 'site',
              status TEXT NOT NULL,
              flags TEXT NOT NULL DEFAULT '',
              job_id TEXT NOT NULL DEFAULT '',
              pay_to TEXT NOT NULL DEFAULT '',
              lcai TEXT NOT NULL DEFAULT '',
              usdot TEXT NOT NULL DEFAULT '',
              outside_answer TEXT NOT NULL DEFAULT '',
              outside_sha TEXT NOT NULL DEFAULT '',
              outside_at TEXT NOT NULL DEFAULT '',
              sanctions_answer TEXT NOT NULL DEFAULT '',
              sanctions_sha TEXT NOT NULL DEFAULT '',
              sanctions_at TEXT NOT NULL DEFAULT '',
              conf_number TEXT NOT NULL DEFAULT '',
              paid_date TEXT NOT NULL DEFAULT '',
              receipt_hash TEXT NOT NULL DEFAULT '',
              anchor_tx TEXT NOT NULL DEFAULT '',
              receipt_sent_at TEXT NOT NULL DEFAULT '',
              tx_hash TEXT NOT NULL DEFAULT '',
              reply_to TEXT NOT NULL DEFAULT '',
              created_at TEXT NOT NULL,
              payable INTEGER NOT NULL DEFAULT 0,
              invoice_date TEXT NOT NULL DEFAULT '',
              other_text TEXT NOT NULL DEFAULT '',
              source_iv TEXT NOT NULL DEFAULT '',
              source_ct TEXT NOT NULL DEFAULT '',
              source_seal TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS agent_tasks (
              id TEXT PRIMARY KEY,
              business_id TEXT NOT NULL,
              partner_id TEXT NOT NULL,
              body TEXT NOT NULL,
              updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS agent_hits (
              key_hash TEXT NOT NULL,
              ts REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS agent_settings (
              business_id TEXT PRIMARY KEY,
              truck_check INTEGER NOT NULL DEFAULT 0,
              sanctions_check INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS usdot_cache (
              usdot TEXT PRIMARY KEY,
              answer TEXT NOT NULL,
              sha TEXT NOT NULL,
              fetched_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS usdot_days (
              day TEXT PRIMARY KEY,
              n INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS partner_reads (
              day TEXT NOT NULL,
              partner_id TEXT NOT NULL,
              n INTEGER NOT NULL DEFAULT 0,
              PRIMARY KEY (day, partner_id)
            );
            """
        )
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS ai_jobs (
              id TEXT PRIMARY KEY,
              business_id TEXT NOT NULL,
              kind TEXT NOT NULL,
              status TEXT NOT NULL,
              result_json TEXT NOT NULL DEFAULT '',
              job_id TEXT NOT NULL DEFAULT '',
              model TEXT NOT NULL DEFAULT '',
              cost_milli INTEGER NOT NULL DEFAULT 0,
              started_at TEXT NOT NULL DEFAULT '',
              finished_at TEXT NOT NULL DEFAULT '',
              created_at TEXT NOT NULL
            )"""
        )
        self._ensure_columns("agent_bills", (
            ("kind", "TEXT NOT NULL DEFAULT 'site'"),
            ("flags", "TEXT NOT NULL DEFAULT ''"),
            ("job_id", "TEXT NOT NULL DEFAULT ''"),
            ("pay_to", "TEXT NOT NULL DEFAULT ''"),
            ("lcai", "TEXT NOT NULL DEFAULT ''"),
            ("usdot", "TEXT NOT NULL DEFAULT ''"),
            ("outside_answer", "TEXT NOT NULL DEFAULT ''"),
            ("outside_sha", "TEXT NOT NULL DEFAULT ''"),
            ("outside_at", "TEXT NOT NULL DEFAULT ''"),
            ("sanctions_answer", "TEXT NOT NULL DEFAULT ''"),
            ("sanctions_sha", "TEXT NOT NULL DEFAULT ''"),
            ("sanctions_at", "TEXT NOT NULL DEFAULT ''"),
            ("conf_number", "TEXT NOT NULL DEFAULT ''"),
            ("paid_date", "TEXT NOT NULL DEFAULT ''"),
            ("receipt_hash", "TEXT NOT NULL DEFAULT ''"),
            ("anchor_tx", "TEXT NOT NULL DEFAULT ''"),
            ("receipt_sent_at", "TEXT NOT NULL DEFAULT ''"),
            ("tx_hash", "TEXT NOT NULL DEFAULT ''"),
            ("reply_to", "TEXT NOT NULL DEFAULT ''"),
            ("payer", "TEXT NOT NULL DEFAULT ''"),
            ("payable", "INTEGER NOT NULL DEFAULT 0"),
            ("intent_payer", "TEXT NOT NULL DEFAULT ''"),
            ("intent_nonce", "TEXT NOT NULL DEFAULT ''"),
            ("intent_value", "TEXT NOT NULL DEFAULT ''"),
            ("intent_block", "INTEGER NOT NULL DEFAULT 0"),
        ))
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS app_settings (
              key TEXT PRIMARY KEY,
              value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS tester_wallets (
              wallet TEXT PRIMARY KEY
            );
            CREATE TABLE IF NOT EXISTS tester_jobs (
              day TEXT NOT NULL,
              wallet TEXT NOT NULL,
              n INTEGER NOT NULL DEFAULT 0,
              PRIMARY KEY (day, wallet)
            );
            CREATE TABLE IF NOT EXISTS tester_lcai (
              day TEXT PRIMARY KEY,
              milli INTEGER NOT NULL DEFAULT 0,
              jobs INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS demo_ip_jobs (
              day TEXT NOT NULL,
              ip TEXT NOT NULL,
              n INTEGER NOT NULL DEFAULT 0,
              PRIMARY KEY (day, ip)
            );
            CREATE TABLE IF NOT EXISTS demo_pay_tests (
              day TEXT NOT NULL,
              wallet TEXT NOT NULL,
              n INTEGER NOT NULL DEFAULT 0,
              PRIMARY KEY (day, wallet)
            );
            CREATE TABLE IF NOT EXISTS calendar_fetches (
              window INTEGER NOT NULL,
              bucket TEXT NOT NULL,
              n INTEGER NOT NULL DEFAULT 0,
              PRIMARY KEY (window, bucket)
            );
            CREATE TABLE IF NOT EXISTS practice_stamps (
              id TEXT PRIMARY KEY,
              business_id TEXT NOT NULL,
              bill_id TEXT NOT NULL,
              fingerprint TEXT NOT NULL,
              created_at TEXT NOT NULL
            );
            """
        )
        self._ensure_columns("ai_jobs", (
            ("quota_wallet", "TEXT NOT NULL DEFAULT ''"),
            ("quota_day", "TEXT NOT NULL DEFAULT ''"),
            ("quota_budget", "TEXT NOT NULL DEFAULT ''"),
            ("quota_kind", "TEXT NOT NULL DEFAULT ''"),
            ("quota_open", "INTEGER NOT NULL DEFAULT 0"),
            ("quota_ip", "TEXT NOT NULL DEFAULT ''"),
            ("member_id", "TEXT NOT NULL DEFAULT ''"),
            ("note_json", "TEXT NOT NULL DEFAULT ''"),
            ("saved_at", "TEXT NOT NULL DEFAULT ''"),
        ))
        self._ensure_columns("activity", (
            ("promise", "TEXT NOT NULL DEFAULT ''"),
        ))
        self._ensure_columns("agent_bills", (
            ("invoice_date", "TEXT NOT NULL DEFAULT ''"),
            ("other_text", "TEXT NOT NULL DEFAULT ''"),
            ("source_iv", "TEXT NOT NULL DEFAULT ''"),
            ("source_ct", "TEXT NOT NULL DEFAULT ''"),
            ("source_seal", "TEXT NOT NULL DEFAULT ''"),
            ("invoice_key", "TEXT NOT NULL DEFAULT ''"),
        ))
        self.conn.execute(
            """CREATE UNIQUE INDEX IF NOT EXISTS agent_bills_invoice
               ON agent_bills(business_id, partner_id, invoice_key)
               WHERE invoice_key != '' AND status != 'refused'"""
        )
        push_cols = {row[1] for row in self.conn.execute("PRAGMA table_info(push_subs)")}
        if "fails" not in push_cols:
            self.conn.execute("ALTER TABLE push_subs ADD COLUMN fails INTEGER NOT NULL DEFAULT 0")
        next_cols = {row["name"] for row in self.conn.execute("PRAGMA table_info(next_people)").fetchall()}
        if next_cols and "vault_domain" not in next_cols:
            self.conn.execute("ALTER TABLE next_people ADD COLUMN vault_domain TEXT NOT NULL DEFAULT ''")
        clock_cols = {row[1] for row in self.conn.execute("PRAGMA table_info(owner_clock)")}
        if clock_cols and "open_seconds" not in clock_cols:
            self.conn.execute("ALTER TABLE owner_clock ADD COLUMN open_seconds INTEGER NOT NULL DEFAULT 0")
        if clock_cols and "hold_seconds" not in clock_cols:
            self.conn.execute("ALTER TABLE owner_clock ADD COLUMN hold_seconds INTEGER NOT NULL DEFAULT 0")
        if clock_cols and "taken_wallet" not in clock_cols:
            self.conn.execute("ALTER TABLE owner_clock ADD COLUMN taken_wallet TEXT NOT NULL DEFAULT ''")
        self._records_per_business()
        self._login_hold_columns()

    def _ensure_columns(self, table: str, columns) -> None:
        # table and columns are a fixed list in this file, never request data.
        if table not in {"agent_bills", "ai_jobs", "activity"}:
            return
        names = {row[1] for row in self.conn.execute(f"PRAGMA table_info({table})")}  # nosec B608
        for name, ddl in columns:
            if name not in names and name.replace("_", "").isalpha():
                self.conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")  # nosec B608

    def _records_per_business(self):
        """Record ids such as profile are reused by every business."""
        names = {item[0] for item in self.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "records_biz" in names:
            row = self._one("SELECT sql FROM sqlite_master WHERE type='table' AND name='records'")
            ddl = " ".join((row["sql"] or "").split()) if row else ""
            fresh = "PRIMARY KEY (business_id, id)" in ddl
            kept = self._one("SELECT COUNT(*) AS n FROM records_biz")["n"]
            current = self._one("SELECT COUNT(*) AS n FROM records")["n"] if "records" in names else 0
            if "records" not in names or (fresh and current == 0 and kept):
                if "records" in names:
                    self.conn.execute("DROP TABLE records")
                self.conn.execute("ALTER TABLE records_biz RENAME TO records")
            else:
                self.conn.execute("DROP TABLE records_biz")
        row = self._one("SELECT sql FROM sqlite_master WHERE type='table' AND name='records'")
        ddl = " ".join((row["sql"] or "").split()) if row else ""
        if "PRIMARY KEY (business_id, id)" in ddl:
            self.conn.execute(
                "CREATE INDEX IF NOT EXISTS records_business_seq ON records(business_id, seq)"
            )
            return
        self.conn.execute("PRAGMA foreign_keys=OFF")
        source_cols = {row[1] for row in self.conn.execute("PRAGMA table_info(records)")}
        self.conn.execute(
            """CREATE TABLE records_biz (
              business_id TEXT NOT NULL,
              id TEXT NOT NULL,
              kind TEXT NOT NULL,
              iv TEXT NOT NULL,
              ciphertext TEXT NOT NULL,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL,
              rev INTEGER NOT NULL DEFAULT 1,
              writer TEXT NOT NULL DEFAULT '',
              audience TEXT NOT NULL DEFAULT '',
              seq INTEGER NOT NULL DEFAULT 0,
              PRIMARY KEY (business_id, id)
            )"""
        )
        writer_sql = "writer" if "writer" in source_cols else "''"
        audience_sql = "audience" if "audience" in source_cols else "''"
        seq_sql = "seq" if "seq" in source_cols else "0"
        copied = (
            "INSERT INTO records_biz(business_id, id, kind, iv, ciphertext, created_at, updated_at, rev, writer, audience, seq) "  # noqa: S608  # writer, audience, and seq are the column or a SQL literal
            f"SELECT business_id, id, kind, iv, ciphertext, created_at, updated_at, rev, {writer_sql}, {audience_sql}, {seq_sql} FROM records"
        )
        self.conn.execute(copied)
        self.conn.execute("DROP TABLE records")
        self.conn.execute("ALTER TABLE records_biz RENAME TO records")
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS records_business_seq ON records(business_id, seq)"
        )
        self.conn.execute("PRAGMA foreign_keys=ON")

    def _login_hold_columns(self) -> None:
        """The password sits beside the login row. The list never selects it for output."""
        with self.lock:
            for table in ("records", "record_revs"):
                names = {row[1] for row in self.conn.execute(f"PRAGMA table_info({table})")}  # nosec B608
                for name in ("secret_iv", "secret_ciphertext"):
                    if name not in names:
                        self.conn.execute(
                            f"ALTER TABLE {table} ADD COLUMN {name} TEXT NOT NULL DEFAULT ''"  # nosec B608
                        )
            self.conn.commit()

    def close(self):
        with self.lock:
            self.conn.close()

    def _one(self, sql, args=()):
        with self.lock:
            cur = self.conn.execute(sql, args)
            return cur.fetchone()

    def _all(self, sql, args=()):
        with self.lock:
            return self.conn.execute(sql, args).fetchall()

    def save_nonce(self, nonce: str, wallet: str, message: str, expires_at: float):
        with self.lock:
            # Trim first. A sweep after the insert can drop the nonce just handed out.
            self._sweep_nonces_locked()
            self.conn.execute(
                "INSERT INTO nonces(nonce, wallet, message, expires_at, used) VALUES(?,?,?,?,0)",
                (nonce, wallet, message, expires_at),
            )
            self.conn.commit()

    def take_nonce(self, nonce: str, wallet: str):
        with self.lock:
            row = self._one("SELECT * FROM nonces WHERE nonce=?", (nonce,))
            if not row or row["used"] or row["wallet"] != wallet:
                return None
            if row["expires_at"] < time.time():
                return None
            self.conn.execute("UPDATE nonces SET used=1 WHERE nonce=?", (nonce,))
            self.conn.commit()
            return row

    def business_count(self) -> int:
        row = self._one("SELECT COUNT(*) AS n FROM businesses")
        return int(row["n"])

    def create_business(self, mode: str, limit_cents: int, rules_json: str, models: dict) -> str:
        bid = uuid.uuid4().hex
        ts = now_iso()
        with self.lock:
            self.conn.execute(
                """INSERT INTO businesses(id, mode, created_at, last_use, spending_limit_cents,
                   rules_json, model_pay, model_read, model_review, model_chat, blob_bytes)
                   VALUES(?,?,?,?,?,?,?,?,?,?,0)""",
                (bid, mode, ts, ts, limit_cents, rules_json,
                 models.get("pay"), models.get("read"), models.get("review"), models.get("chat")),
            )
            self.conn.commit()
        return bid

    def touch(self, business_id: str):
        with self.lock:
            self.conn.execute(
                "UPDATE businesses SET last_use=? WHERE id=?",
                (now_iso(), business_id),
            )
            self.conn.commit()

    def business(self, business_id: str):
        return self._one("SELECT * FROM businesses WHERE id=?", (business_id,))

    def businesses(self):
        return self._all("SELECT * FROM businesses")

    def add_member(self, business_id, wallet, role, status, added_by) -> str:
        mid = uuid.uuid4().hex
        ts = now_iso()
        with self.lock:
            self.conn.execute(
                """INSERT INTO members(id, business_id, wallet, role, status, added_by, added_at, last_signin)
                   VALUES(?,?,?,?,?,?,?,?)""",
                (mid, business_id, wallet, role, status, added_by, ts, ts if status == "active" else None),
            )
            self.conn.commit()
        return mid

    def member_by_wallet(self, wallet: str):
        """The one accepted membership. Empty when there is not exactly one."""
        rows = self.accepted_members(wallet)
        if len(rows) != 1:
            return None
        return rows[0]

    def accepted_members(self, wallet: str):
        return self._all(
            """SELECT * FROM members WHERE wallet=? AND status='active'
               ORDER BY added_at""",
            (wallet,),
        )

    def open_member(self, wallet: str, business_id: str):
        """An invite or an accepted seat in this company. A declined invite is not open."""
        return self._one(
            """SELECT * FROM members WHERE wallet=? AND business_id=? AND status IN ('active', 'waiting')""",
            (wallet, business_id),
        )

    def waiting_invite(self, wallet: str, business_id: str):
        return self._one(
            """SELECT * FROM members WHERE wallet=? AND business_id=? AND status='waiting'""",
            (wallet, business_id),
        )

    def waiting_for_wallet(self, wallet: str):
        return self._all(
            """SELECT * FROM members WHERE wallet=? AND status='waiting' ORDER BY added_at""",
            (wallet,),
        )

    def removed_members(self, wallet: str):
        return self._all(
            """SELECT * FROM members WHERE wallet=? AND status='removed'
               ORDER BY removed_at DESC, added_at DESC""",
            (wallet,),
        )

    def member_by_id(self, member_id: str):
        return self._one("SELECT * FROM members WHERE id=?", (member_id,))

    def members(self, business_id: str):
        return self._all(
            "SELECT * FROM members WHERE business_id=? ORDER BY added_at",
            (business_id,),
        )

    def owner_count(self, business_id: str) -> int:
        row = self._one(
            """SELECT COUNT(*) AS n FROM members
               WHERE business_id=? AND role='owner' AND status!='removed'""",
            (business_id,),
        )
        return int(row["n"])

    _MEMBER_FIELDS = {
        "last_signin", "pin_reset_ok", "terms_version", "terms_agreed_at",
        "pay_pin_hash", "pay_fails", "pay_locked_until", "pay_hard_lock",
        "public_key", "wrapped_private", "wrapped_bdk", "status", "removed_at",
        "role", "briefing_mute", "idle_minutes", "notify_mute",
        "vault_salt", "vault_domain", "vault_scheme", "wrapped_odk",
        "bdk_sealer", "odk_sealer", "switch_mode",
    }

    def update_member(self, member_id: str, **fields):
        cols = self._assignments(fields, self._MEMBER_FIELDS)
        if not cols:
            return
        with self.lock:
            # Column names are the members allowlist. Values are bound.
            self.conn.execute(
                f"UPDATE members SET {cols} WHERE id=?",  # nosec B608  # noqa: S608  # the name is a fixed identifier or an allowlist; values are bound
                (*fields.values(), member_id),
            )
            self.conn.commit()

    def create_session(self, token_hash, wallet, business_id, expires_at, device_id, stay=0, signed_at=None) -> str:
        sid = uuid.uuid4().hex
        signed = float(time.time() if signed_at is None else signed_at)
        with self.lock:
            self.conn.execute(
                """INSERT INTO sessions(id, token_hash, wallet, business_id, expires_at, device_id, stay, signed_at)
                   VALUES(?,?,?,?,?,?,?,?)""",
                (sid, token_hash, wallet, business_id, expires_at, device_id, 1 if stay else 0, signed),
            )
            self.conn.commit()
        return sid

    def session_by_hash(self, token_hash: str):
        return self._one("SELECT * FROM sessions WHERE token_hash=?", (token_hash,))

    def session_by_id(self, session_id: str):
        return self._one("SELECT * FROM sessions WHERE id=?", (session_id,))

    def replace_session_token(self, session_id: str, token_hash: str, expires_at: float):
        with self.lock:
            self.conn.execute(
                "UPDATE sessions SET token_hash=?, expires_at=? WHERE id=?",
                (token_hash, expires_at, session_id),
            )
            self.conn.commit()

    def set_session_stay(self, session_id: str, stay: bool, expires_at: float):
        with self.lock:
            self.conn.execute(
                "UPDATE sessions SET stay=?, expires_at=? WHERE id=?",
                (1 if stay else 0, expires_at, session_id),
            )
            self.conn.commit()

    def delete_session(self, session_id: str):
        with self.lock:
            self.conn.execute("DELETE FROM sessions WHERE id=?", (session_id,))
            self.conn.commit()

    def delete_sessions_for_wallet(self, business_id: str, wallet: str) -> int:
        with self.lock:
            cur = self.conn.execute(
                "DELETE FROM sessions WHERE business_id=? AND wallet=?",
                (business_id, wallet),
            )
            self.conn.commit()
            return cur.rowcount

    def set_preview(self, session_id: str, role: str | None):
        with self.lock:
            self.conn.execute(
                "UPDATE sessions SET preview_role=?, preview_member='' WHERE id=?",
                (role, session_id),
            )
            self.conn.commit()

    def set_seen_as(self, session_id: str, member_id: str):
        with self.lock:
            self.conn.execute(
                "UPDATE sessions SET preview_member=?, preview_role='' WHERE id=?",
                (member_id or "", session_id),
            )
            self.conn.commit()

    def switch_map(self, business_id: str, member_id: str) -> dict:
        rows = self._all(
            """SELECT switch, state FROM person_switch
               WHERE business_id=? AND member_id=? AND scope='company'""",
            (business_id, member_id),
        )
        return {str(row["switch"]): int(row["state"] or 0) for row in rows}

    def switch_limit(self, business_id: str, member_id: str):
        row = self._one(
            """SELECT limit_cents FROM person_switch
               WHERE business_id=? AND member_id=? AND switch='pay' AND scope='company'""",
            (business_id, member_id),
        )
        if not row or row["limit_cents"] is None:
            return None
        return int(row["limit_cents"])

    def hr_items(self, business_id: str, member_id: str) -> list:
        rows = self._all(
            """SELECT item FROM hr_may
               WHERE business_id=? AND member_id=? AND scope='company'
               ORDER BY item""",
            (business_id, member_id),
        )
        return [str(row["item"]) for row in rows]

    def save_switches(self, business_id: str, member_id: str, states: dict, limit_cents, hr_list=None):
        with self.lock:
            self.conn.execute(
                "DELETE FROM person_switch WHERE business_id=? AND member_id=? AND scope='company'",
                (business_id, member_id),
            )
            for key, state in states.items():
                limit = limit_cents if key == "pay" else None
                self.conn.execute(
                    """INSERT INTO person_switch(business_id, member_id, switch, state, limit_cents, scope)
                       VALUES(?,?,?,?,?,?)""",
                    (business_id, member_id, key, int(state), limit, "company"),
                )
            if hr_list is not None:
                self.conn.execute(
                    "DELETE FROM hr_may WHERE business_id=? AND member_id=? AND scope='company'",
                    (business_id, member_id),
                )
                for item in hr_list:
                    self.conn.execute(
                        "INSERT INTO hr_may(business_id, member_id, item, scope) VALUES(?,?,?,?)",
                        (business_id, member_id, item, "company"),
                    )
            self.conn.execute(
                "UPDATE members SET switch_mode=1 WHERE id=? AND business_id=?",
                (member_id, business_id),
            )
            self.conn.commit()

    def clear_switches(self, business_id: str, member_id: str) -> None:
        """Undo of the first save. The person is an Approver again, with no switch rows."""
        with self.lock:
            self.conn.execute(
                "DELETE FROM person_switch WHERE business_id=? AND member_id=? AND scope='company'",
                (business_id, member_id),
            )
            self.conn.execute(
                "DELETE FROM hr_may WHERE business_id=? AND member_id=? AND scope='company'",
                (business_id, member_id),
            )
            self.conn.execute(
                "UPDATE members SET switch_mode=NULL WHERE id=? AND business_id=?",
                (member_id, business_id),
            )
            self.conn.commit()

    def add_switch_undo(self, business_id: str, target_id: str, actor_id: str, before: dict) -> str:
        row_id = uuid.uuid4().hex
        with self.lock:
            self.conn.execute(
                """INSERT INTO switch_undo(id, business_id, target_id, actor_id, before_json, created_at)
                   VALUES(?,?,?,?,?,?)""",
                (row_id, business_id, target_id, actor_id, json.dumps(before), now_iso()),
            )
            self.conn.commit()
        return row_id

    def latest_switch_undo(self, business_id: str, target_id: str):
        return self._one(
            """SELECT * FROM switch_undo
               WHERE business_id=? AND target_id=? AND undone=0
               ORDER BY created_at DESC LIMIT 1""",
            (business_id, target_id),
        )

    def mark_switch_undone(self, business_id: str, row_id: str) -> None:
        with self.lock:
            self.conn.execute(
                "UPDATE switch_undo SET undone=1 WHERE business_id=? AND id=?",
                (business_id, row_id),
            )
            self.conn.commit()

    def mark_draft(self, business_id: str, rec_id: str, added_by: str, file_name: str = "") -> None:
        with self.lock:
            self.conn.execute(
                """INSERT INTO bill_draft(business_id, id, added_by, file_name, created_at)
                   VALUES(?,?,?,?,?)
                   ON CONFLICT(business_id, id) DO UPDATE SET
                     added_by=excluded.added_by,
                     file_name=excluded.file_name""",
                (business_id, rec_id, added_by, (file_name or "")[:120], now_iso()),
            )
            self.conn.commit()

    def draft_row(self, business_id: str, rec_id: str):
        return self._one(
            "SELECT * FROM bill_draft WHERE business_id=? AND id=?",
            (business_id, rec_id),
        )

    def draft_map(self, business_id: str) -> dict:
        rows = self._all(
            "SELECT id, added_by, file_name FROM bill_draft WHERE business_id=?",
            (business_id,),
        )
        return {str(row["id"]): {"added_by": row["added_by"] or "", "file_name": row["file_name"] or ""} for row in rows}

    def clear_draft(self, business_id: str, rec_id: str) -> None:
        with self.lock:
            self.conn.execute(
                "DELETE FROM bill_draft WHERE business_id=? AND id=?",
                (business_id, rec_id),
            )
            self.conn.commit()

    def claim_seen(self, business_id: str, sha: str, bill_id: str, added_by: str) -> bool:
        with self.lock:
            cur = self.conn.execute(
                """INSERT OR IGNORE INTO bill_seen(business_id, sha256, bill_id, added_by, created_at)
                   VALUES(?,?,?,?,?)""",
                (business_id, sha, bill_id, added_by, now_iso()),
            )
            self.conn.commit()
            return cur.rowcount == 1

    def release_seen(self, business_id: str, sha: str, bill_id: str, added_by: str, owner: bool) -> bool:
        with self.lock:
            if owner:
                cur = self.conn.execute(
                    "DELETE FROM bill_seen WHERE business_id=? AND sha256=? AND bill_id=?",
                    (business_id, sha, bill_id),
                )
            else:
                cur = self.conn.execute(
                    """DELETE FROM bill_seen
                       WHERE business_id=? AND sha256=? AND bill_id=? AND added_by=?""",
                    (business_id, sha, bill_id, added_by),
                )
            self.conn.commit()
            return cur.rowcount > 0

    def seen_held(self, business_id: str, sha: str) -> bool:
        row = self._one(
            "SELECT sha256 FROM bill_seen WHERE business_id=? AND sha256=?",
            (business_id, sha),
        )
        return row is not None

    def drawer_member_ids(self, business_id: str, drawer_id: str) -> list:
        rows = self._all(
            "SELECT member_id FROM drawer_people WHERE business_id=? AND drawer_id=?",
            (business_id, drawer_id),
        )
        return [str(row["member_id"]) for row in rows]

    def drawer_everyone(self, business_id: str, drawer_id: str):
        row = self._one(
            "SELECT everyone FROM drawers WHERE business_id=? AND id=?",
            (business_id, drawer_id),
        )
        if not row:
            return None
        return int(row["everyone"] or 0) == 1

    def device_seen(self, device_id: str, member_id: str) -> bool:
        """Return True if this is a new device."""
        row = self._one(
            "SELECT device_id FROM devices WHERE device_id=? AND member_id=?",
            (device_id, member_id),
        )
        ts = now_iso()
        with self.lock:
            if row:
                self.conn.execute(
                    "UPDATE devices SET last_seen=? WHERE device_id=? AND member_id=?",
                    (ts, device_id, member_id),
                )
                self.conn.commit()
                return False
            self.conn.execute(
                """INSERT INTO devices(device_id, member_id, has_pin, first_seen, last_seen)
                   VALUES(?,?,0,?,?)""",
                (device_id, member_id, ts, ts),
            )
            self.conn.commit()
            return True

    def set_device_pin(self, device_id: str, member_id: str, has_pin: bool):
        ts = now_iso()
        with self.lock:
            self.conn.execute(
                """INSERT INTO devices(device_id, member_id, has_pin, first_seen, last_seen)
                   VALUES(?,?,?,?,?)
                   ON CONFLICT(device_id, member_id) DO UPDATE SET has_pin=excluded.has_pin, last_seen=excluded.last_seen""",
                (device_id, member_id, 1 if has_pin else 0, ts, ts),
            )
            self.conn.commit()

    def member_has_device_pin(self, device_id: str, member_id: str) -> bool:
        row = self._one(
            "SELECT has_pin FROM devices WHERE device_id=? AND member_id=?",
            (device_id, member_id),
        )
        return bool(row and int(row["has_pin"]))

    def drop_device(self, device_id: str, wallet: str, member_id: str) -> None:
        """Remove one person's device. Other devices and their PIN locks stay."""
        with self.lock:
            self.conn.execute(
                "DELETE FROM device_login WHERE device_id=? AND wallet=?",
                (device_id, str(wallet or "").lower()),
            )
            self.conn.execute(
                "DELETE FROM devices WHERE device_id=? AND member_id=?",
                (device_id, member_id),
            )
            self.conn.commit()

    def _other_holds_device(self, device_id: str, wallet: str) -> bool:
        row = self.conn.execute(
            "SELECT 1 FROM device_login WHERE device_id=? AND wallet!=? LIMIT 1",
            (device_id, str(wallet or "").lower()),
        ).fetchone()
        return row is not None

    def other_holds_device(self, device_id: str, wallet: str) -> bool:
        with self.lock:
            return self._other_holds_device(device_id, wallet)

    def reset_device_login(self, wallet: str) -> None:
        """A wallet signature clears the login-PIN lock. Nothing else does."""
        with self.lock:
            self.conn.execute(
                "UPDATE device_login SET fails=0 WHERE wallet=?",
                (str(wallet or "").lower(),),
            )
            self.conn.commit()

    def open_device_login(
        self, device_id: str, wallet: str, *, proof: str = "", verifier: str = "", reset: bool = False,
        gate=None,
    ) -> str:
        """Return this device's secret, or raise ValueError.

        locked: five wrong proofs are on record. wrong: this proof missed.
        missing: nothing is enrolled. sign-in: a new secret needs a wallet signature
        because failures have already started. enter: the call was not a PIN attempt.
        cap: this wallet already has its devices. rate: the device write gate is full.
        """
        wallet = str(wallet or "").lower()
        proof = str(proof or "")
        verifier = str(verifier or "")
        with self.lock:
            if self._other_holds_device(device_id, wallet):
                raise ValueError("other")
            row = self.conn.execute(
                "SELECT secret, verifier, fails FROM device_login WHERE device_id=? AND wallet=?",
                (device_id, wallet),
            ).fetchone()
            fails = int(row["fails"]) if row else 0
            if row and fails >= 5:
                raise ValueError("locked")
            if proof:
                if not row:
                    raise ValueError("missing")
                if not _same_text(str(row["verifier"]), proof):
                    fails += 1
                    self.conn.execute(
                        "UPDATE device_login SET fails=? WHERE device_id=? AND wallet=?",
                        (fails, device_id, wallet),
                    )
                    self.conn.commit()
                    raise ValueError("locked" if fails >= 5 else "wrong")
                if verifier:
                    if len(verifier) < 16:
                        raise ValueError("enter")
                    self.conn.execute(
                        "UPDATE device_login SET verifier=?, fails=0 WHERE device_id=? AND wallet=?",
                        (verifier, device_id, wallet),
                    )
                else:
                    self.conn.execute(
                        "UPDATE device_login SET fails=0 WHERE device_id=? AND wallet=?",
                        (device_id, wallet),
                    )
                self.conn.commit()
                return str(row["secret"])
            if len(verifier) < 16:
                raise ValueError("enter")
            if row and fails > 0:
                raise ValueError("sign-in")
            if row and not reset:
                raise ValueError("enter")
            secret = secrets.token_urlsafe(32)
            if row:
                self.conn.execute(
                    "UPDATE device_login SET secret=?, verifier=?, fails=0 WHERE device_id=? AND wallet=?",
                    (secret, verifier, device_id, wallet),
                )
            else:
                held_rows = self.conn.execute(
                    "SELECT device_id FROM device_login WHERE wallet=? ORDER BY rowid",
                    (wallet,),
                ).fetchall()
                if gate is None:
                    decision = "" if device_room(len(held_rows)) else "full"
                else:
                    decision = gate.admit_device_write(wallet, len(held_rows))
                if decision == "full":
                    names = "\n".join(str(item["device_id"]) for item in held_rows)
                    raise ValueError("cap\n" + names)
                if decision == "rate":
                    raise ValueError("rate")
                self.conn.execute(
                    """INSERT INTO device_login(device_id, wallet, secret, verifier, fails)
                       VALUES(?,?,?,?,0)""",
                    (device_id, wallet, secret, verifier),
                )
            self.conn.commit()
            return secret

    def device_pin_count(self, member_id: str) -> int:
        row = self._one(
            "SELECT COUNT(*) AS n FROM devices WHERE member_id=? AND has_pin=1",
            (member_id,),
        )
        return int(row["n"])

    def put_record(self, business_id, rec_id, kind, iv, ciphertext, expected_rev=None, writer="", audience=None, secret_iv=None, secret_ciphertext=None, rename=None):
        """Insert or replace. The previous body stays in record_revs. Returns (old_len, new_len, rev, updated_at)."""
        ts = now_iso()
        if audience is not None:
            audience = "owner" if str(audience) == "owner" else ""
        with self.lock:
            try:
                old = self._one(
                    "SELECT * FROM records WHERE id=? AND business_id=?",
                    (rec_id, business_id),
                )
                if old and expected_rev is not None:
                    same_rev(old, expected_rev)
                if old and secret_iv is None and secret_ciphertext is None:
                    sec_iv = _cell(old, "secret_iv")
                    sec_ct = _cell(old, "secret_ciphertext")
                else:
                    sec_iv = "" if secret_iv is None else str(secret_iv)
                    sec_ct = "" if secret_ciphertext is None else str(secret_ciphertext)
                old_len = (len(old["ciphertext"]) + len(_cell(old, "secret_ciphertext"))) if old else 0
                new_len = len(ciphertext) + len(sec_ct)
                new_rev = int(old["rev"]) + 1 if old else 1
                new_seq = self._take_seq(business_id)
                kept = 0
                if old:
                    self.conn.execute(
                        """INSERT INTO record_revs(
                             business_id, id, rev, kind, iv, ciphertext, updated_at, writer, audience,
                             secret_iv, secret_ciphertext
                           ) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                        (
                            business_id, rec_id, int(old["rev"]), old["kind"], old["iv"], old["ciphertext"],
                            old["updated_at"], str(old["writer"] or ""), str(old["audience"] or ""),
                            _cell(old, "secret_iv"), _cell(old, "secret_ciphertext"),
                        ),
                    )
                    kept = old_len
                    if audience is None:
                        self.conn.execute(
                            """UPDATE records SET kind=?, iv=?, ciphertext=?, updated_at=?, rev=?,
                               secret_iv=?, secret_ciphertext=?, seq=?
                               WHERE id=? AND business_id=?""",
                            (kind, iv, ciphertext, ts, new_rev, sec_iv, sec_ct, new_seq, rec_id, business_id),
                        )
                    else:
                        self.conn.execute(
                            """UPDATE records SET kind=?, iv=?, ciphertext=?, updated_at=?, rev=?, audience=?,
                               secret_iv=?, secret_ciphertext=?, seq=?
                               WHERE id=? AND business_id=?""",
                            (kind, iv, ciphertext, ts, new_rev, audience, sec_iv, sec_ct, new_seq, rec_id, business_id),
                        )
                else:
                    stored = "" if audience is None else audience
                    self.conn.execute(
                        """INSERT INTO records(
                             id, business_id, kind, iv, ciphertext, created_at, updated_at, rev, writer, audience,
                             secret_iv, secret_ciphertext, seq
                           ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (
                            rec_id, business_id, kind, iv, ciphertext, ts, ts, new_rev,
                            str(writer or ""), stored, sec_iv, sec_ct, new_seq,
                        ),
                    )
                if rename is not None:
                    self.conn.execute(
                        "UPDATE records SET writer=? WHERE id=? AND business_id=?",
                        (str(rename), rec_id, business_id),
                    )
                self.conn.execute(
                    "UPDATE businesses SET blob_bytes = blob_bytes + ? WHERE id=?",
                    (new_len - old_len + kept, business_id),
                )
                self.conn.commit()
            except Exception:
                self.conn.rollback()
                raise
        return old_len, new_len, new_rev, ts

    def count_kind(self, business_id: str, kind: str) -> int:
        row = self._one(
            "SELECT COUNT(*) AS n FROM records WHERE business_id=? AND kind=?",
            (business_id, kind),
        )
        return int(row["n"])

    def record(self, business_id: str, rec_id: str):
        return self._one(
            "SELECT * FROM records WHERE business_id=? AND id=?",
            (business_id, rec_id),
        )

    def records(self, business_id: str, kind: str | None = None, since: str | None = None, after_seq: int | None = None, rec_id: str | None = None):
        sql = "SELECT * FROM records WHERE business_id=?"
        args: list = [business_id]
        if kind:
            sql += " AND kind=?"
            args.append(kind)
        if since:
            sql += " AND updated_at>?"
            args.append(since)
        if after_seq is not None:
            sql += " AND seq>?"
            args.append(int(after_seq))
        if rec_id:
            sql += " AND id=?"
            args.append(rec_id)
        sql += " ORDER BY created_at"
        return self._all(sql, tuple(args))

    def records_page(self, business_id: str, after: str = "", limit: int = 200, kind: str | None = None):
        """Newest change first. `after` is the last id already shown. FE2's seq poll stays on records()."""
        size = max(1, min(int(limit or 200), 200))
        kind_sql = ""
        kind_args: tuple = ()
        if kind:
            kind_sql = " AND kind=?"
            kind_args = (kind,)
        if after:
            anchor = self._one(
                "SELECT seq, id FROM records WHERE business_id=? AND id=?",
                (business_id, after),
            )
            if not anchor:
                found = []
            else:
                found = self._all(
                    f"""SELECT * FROM records WHERE business_id=?{kind_sql}
                        AND (seq < ? OR (seq = ? AND id < ?))
                        ORDER BY seq DESC, id DESC LIMIT ?""",
                    (business_id, *kind_args, int(anchor["seq"] or 0), int(anchor["seq"] or 0), anchor["id"], size + 1),
                )
        else:
            found = self._all(
                f"""SELECT * FROM records WHERE business_id=?{kind_sql}
                    ORDER BY seq DESC, id DESC LIMIT ?""",
                (business_id, *kind_args, size + 1),
            )
        more = len(found) > size
        page = found[:size]
        cursor = str(page[-1]["id"]) if more and page else ""
        return page, cursor

    def record_seq(self, business_id: str) -> int:
        row = self._one("SELECT record_seq FROM businesses WHERE id=?", (business_id,))
        if row is None:
            return 0
        return int(row["record_seq"] or 0)

    def _take_seq(self, business_id: str) -> int:
        """Caller holds self.lock. The next change number for this company."""
        row = self.conn.execute(
            "SELECT record_seq FROM businesses WHERE id=?",
            (business_id,),
        ).fetchone()
        current = int(row["record_seq"] or 0) if row is not None else 0
        nxt = current + 1
        self.conn.execute(
            "UPDATE businesses SET record_seq=? WHERE id=?",
            (nxt, business_id),
        )
        return nxt

    def _purge_tombstones_locked(self, business_id: str) -> None:
        cutoff = time.strftime(
            "%Y-%m-%dT%H:%M:%SZ",
            time.gmtime(time.time() - TOMBSTONE_DAYS * 86400),
        )
        self.conn.execute(
            "DELETE FROM record_tombstones WHERE business_id=? AND deleted_at<?",
            (business_id, cutoff),
        )

    def tombstones(self, business_id: str, after_seq: int) -> list:
        with self.lock:
            self._purge_tombstones_locked(business_id)
            self.conn.commit()
            return self._all(
                """SELECT id, kind, seq, deleted_at FROM record_tombstones
                   WHERE business_id=? AND seq>? ORDER BY seq""",
                (business_id, int(after_seq)),
            )

    def delete_record(self, business_id: str, rec_id: str) -> bool:
        row = self.record(business_id, rec_id)
        if not row:
            return False
        with self.lock:
            try:
                hist = self._all(
                    "SELECT ciphertext, secret_ciphertext FROM record_revs WHERE business_id=? AND id=?",
                    (business_id, rec_id),
                )
                extra = sum(len(item["ciphertext"] or "") + len(item["secret_ciphertext"] or "") for item in hist)
                seq = self._take_seq(business_id)
                self._purge_tombstones_locked(business_id)
                self.conn.execute(
                    """INSERT INTO record_tombstones(business_id, id, kind, seq, deleted_at)
                       VALUES(?,?,?,?,?)""",
                    (business_id, rec_id, str(row["kind"] or ""), seq, now_iso()),
                )
                self.conn.execute(
                    "DELETE FROM record_revs WHERE business_id=? AND id=?",
                    (business_id, rec_id),
                )
                self.conn.execute("DELETE FROM records WHERE id=? AND business_id=?", (rec_id, business_id))
                self.conn.execute(
                    "DELETE FROM bill_terms WHERE business_id=? AND bill_id=?",
                    (business_id, rec_id),
                )
                self.conn.execute(
                    "UPDATE businesses SET blob_bytes = MAX(0, blob_bytes - ?) WHERE id=?",
                    (len(row["ciphertext"]) + len(_cell(row, "secret_ciphertext")) + extra, business_id),
                )
                self.conn.commit()
            except Exception:
                self.conn.rollback()
                raise
        return True

    def replace_records(self, business_id: str, rows: list[dict]):
        ts = now_iso()
        total = 0
        with self.lock:
            self.conn.execute("DELETE FROM record_revs WHERE business_id=?", (business_id,))
            self.conn.execute("DELETE FROM records WHERE business_id=?", (business_id,))
            self.conn.execute("DELETE FROM record_tombstones WHERE business_id=?", (business_id,))
            seq = 0
            for row in rows:
                seq += 1
                total += len(row["ciphertext"])
                self.conn.execute(
                    """INSERT INTO records(id, business_id, kind, iv, ciphertext, created_at, updated_at, rev, writer, audience, seq)
                       VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                    (
                        row["id"], business_id, row["kind"], row["iv"], row["ciphertext"], ts, ts,
                        int(row.get("rev") or 1), str(row.get("writer") or ""), str(row.get("audience") or ""),
                        seq,
                    ),
                )
            self.conn.execute(
                "UPDATE businesses SET blob_bytes=?, record_seq=? WHERE id=?",
                (total, seq, business_id),
            )
            self.conn.execute("DELETE FROM bill_terms WHERE business_id=?", (business_id,))
            self.conn.commit()

    def record_rev(self, business_id: str, rec_id: str, rev: int):
        return self._one(
            "SELECT * FROM record_revs WHERE business_id=? AND id=? AND rev=?",
            (business_id, rec_id, int(rev)),
        )

    def _seal_name(self, item: dict, name: str) -> str:
        raw = item.get(name) or ""
        if raw is None:
            raw = ""
        if not isinstance(raw, str) or len(raw) > 4000:
            raise WrapInvalid()
        return raw.strip()

    def _owner_leaving(self, business_id: str, member_id: str) -> bool:
        if not member_id:
            return False
        person = self.member_by_id(str(member_id))
        if not person or person["business_id"] != business_id:
            return False
        if str(person["status"] or "") in {"removed", "declined"}:
            return False
        return str(person["role"] or "") == "owner"

    def _checked_wraps(self, business_id: str, wraps, remove_id: str, demote_id: str = "") -> list:
        """Caller holds self.lock. A bad item or the wrong member set writes nothing."""
        if not isinstance(wraps, list):
            raise WrapInvalid()
        staged = []
        for item in wraps:
            if not isinstance(item, dict):
                raise WrapInvalid()
            mid = item.get("member_id")
            blob = item.get("wrapped_bdk")
            odk = item.get("wrapped_odk", "")
            if not isinstance(mid, str) or not mid.strip():
                raise WrapInvalid()
            if not isinstance(blob, str) or len(blob) < 16 or len(blob) > 20000:
                raise WrapInvalid()
            if odk is None:
                odk = ""
            if not isinstance(odk, str) or (odk != "" and (len(odk) < 16 or len(odk) > 20000)):
                raise WrapInvalid()
            staged.append((mid.strip(), blob, odk, self._seal_name(item, "bdk_sealer"), self._seal_name(item, "odk_sealer")))
        seen = set()
        for mid, _blob, _odk, _bdk_sealer, _odk_sealer in staged:
            if mid in seen:
                raise WrapMismatch()
            seen.add(mid)
        required = set()
        for person in self.members(business_id):
            status = str(person["status"] or "")
            if status in {"removed", "declined"}:
                continue
            if remove_id and str(person["id"]) == str(remove_id):
                continue
            if not str(person["public_key"] or "").strip():
                continue
            required.add(person["id"])
        if seen != required:
            raise WrapMismatch()
        turning = set()
        if self._owner_leaving(business_id, remove_id):
            turning.add(str(remove_id))
        if self._owner_leaving(business_id, demote_id):
            turning.add(str(demote_id))
        if turning:
            by_id = {str(person["id"]): person for person in self.members(business_id)}
            for mid, _blob, odk, _bdk_sealer, _odk_sealer in staged:
                person = by_id.get(mid)
                if person is None or str(person["role"] or "") != "owner":
                    continue
                if mid in turning:
                    continue
                if str(person["status"] or "") in {"removed", "declined"}:
                    continue
                if not str(odk or "").strip():
                    raise WrapMismatch()
        return staged

    def _store_wraps(self, business_id: str, parsed: list) -> int:
        """Caller holds self.lock. Does not commit."""
        people = {person["id"]: person for person in self.members(business_id)}
        applied = 0
        for mid, blob, odk, bdk_sealer, odk_sealer in parsed:
            person = people.get(mid)
            if person is None:
                raise WrapMismatch()
            status = "waiting" if str(person["status"] or "") == "waiting" else "active"
            self.conn.execute(
                "UPDATE members SET wrapped_bdk=?, status=? WHERE id=? AND business_id=?",
                (blob, status, mid, business_id),
            )
            if bdk_sealer:
                self.conn.execute(
                    "UPDATE members SET bdk_sealer=? WHERE id=? AND business_id=?",
                    (bdk_sealer, mid, business_id),
                )
            if odk and str(person["role"] or "") == "owner":
                self.conn.execute(
                    "UPDATE members SET wrapped_odk=? WHERE id=? AND business_id=?",
                    (odk, mid, business_id),
                )
                if odk_sealer:
                    self.conn.execute(
                        "UPDATE members SET odk_sealer=? WHERE id=? AND business_id=?",
                        (odk_sealer, mid, business_id),
                    )
            applied += 1
        return applied

    def _drop_member(self, business_id: str, remove_id: str, actor_wallet: str, ts: str) -> None:
        """Caller holds self.lock. Does not commit. Clears only that person's approvals."""
        target = self.member_by_id(str(remove_id))
        if not target or target["business_id"] != business_id:
            return
        wallet = str(target["wallet"] or "")
        self.conn.execute(
            """UPDATE activity SET promise=''
               WHERE business_id=? AND action='bill_approve' AND lower(wallet)=lower(?)""",
            (business_id, wallet),
        )
        self._relink_activity(business_id)
        self.conn.execute(
            """UPDATE members SET wrapped_bdk=NULL, wrapped_odk='', bdk_sealer='', odk_sealer='',
               status='removed', removed_at=?, role='approver'
               WHERE id=? AND business_id=?""",
            (ts, str(remove_id), business_id),
        )
        for sql in (
            "DELETE FROM sessions WHERE business_id=? AND lower(wallet)=lower(?)",
            "DELETE FROM push_subs WHERE business_id=? AND lower(wallet)=lower(?)",
            "DELETE FROM reminders WHERE business_id=? AND lower(wallet)=lower(?) AND sent=0",
            "DELETE FROM report_schedules WHERE business_id=? AND lower(wallet)=lower(?)",
            "DELETE FROM devices WHERE member_id=?",
            "DELETE FROM device_login WHERE lower(wallet)=lower(?)",
        ):
            if "member_id" in sql:
                self.conn.execute(sql, (str(remove_id),))
            else:
                self.conn.execute(sql, (business_id, wallet) if "business_id" in sql else (wallet,))
        self.conn.execute(
            "UPDATE extension_devices SET revoked=1 WHERE business_id=? AND lower(wallet)=lower(?)",
            (business_id, wallet),
        )
        self.conn.execute(
            "UPDATE auto_rules SET active=0 WHERE business_id=? AND lower(set_by)=lower(?)",
            (business_id, wallet),
        )
        self._insert_activity(business_id, actor_wallet or "", "member_remove", str(remove_id), "", "")

    def _demote_owner(self, business_id: str, demote_id: str, actor_wallet: str) -> None:
        """Caller holds self.lock. Does not commit. The person stays, without the owner key."""
        target = self.member_by_id(str(demote_id))
        if not target or target["business_id"] != business_id or str(target["role"] or "") != "owner":
            return
        wallet = str(target["wallet"] or "")
        self.conn.execute(
            """UPDATE members SET role='approver', wrapped_odk='', odk_sealer=''
               WHERE id=? AND business_id=?""",
            (str(demote_id), business_id),
        )
        self.conn.execute(
            "DELETE FROM sessions WHERE business_id=? AND lower(wallet)=lower(?)",
            (business_id, wallet),
        )
        self._insert_activity(business_id, actor_wallet or "", "member_role", str(demote_id), "", "")

    def next_people(self, business_id: str):
        return self._all(
            "SELECT * FROM next_people WHERE business_id=? ORDER BY place, id",
            (business_id,),
        )

    def next_finished(self, business_id: str) -> bool:
        row = self._one(
            "SELECT id FROM next_people WHERE business_id=? AND status='finished' LIMIT 1",
            (business_id,),
        )
        return row is not None

    def real_paid(self, business_id: str, sample_host: str = "") -> bool:
        """A payment that left this company. A sample host and a hand mark do not count."""
        sample = str(sample_host or "").strip().lower().rstrip(".")
        for row in self._all(
            "SELECT page_host FROM bill_payments WHERE business_id=?",
            (business_id,),
        ):
            host = str(row["page_host"] or "").strip().lower().rstrip(".")
            if host and host != sample:
                return True
        sent = "Sent, waiting for the chain"
        paid = self._one(
            """SELECT id FROM activity
               WHERE business_id=? AND (
                 action='outside_agent_paid'
                 OR (action='lcai_check' AND target=?)
               ) LIMIT 1""",
            (business_id, sent),
        )
        return paid is not None

    def succession_pay(self, business_id: str, mode, sample_host: str = "", sample: bool = False, checking: bool = False) -> str:
        import demopolicy
        import succession
        return succession.pay_block(
            demopolicy.money_is_real(mode),
            self.next_finished(business_id),
            self.real_paid(business_id, sample_host),
            sample,
            checking,
        )

    def next_for_wallet(self, wallet: str):
        return self._all(
            """SELECT * FROM next_people
               WHERE lower(wallet)=lower(?) AND status IN ('asked', 'accepted', 'finished')
               ORDER BY place, id""",
            (wallet,),
        )

    def next_seat(self, business_id: str, wallet: str):
        return self._one(
            """SELECT * FROM next_people
               WHERE business_id=? AND lower(wallet)=lower(?)
                 AND status IN ('asked', 'accepted', 'finished')""",
            (business_id, wallet),
        )

    def next_by_id(self, row_id: str):
        return self._one("SELECT * FROM next_people WHERE id=?", (row_id,))

    def next_quiet_rows(self):
        return self._all(
            "SELECT * FROM next_people WHERE status IN ('accepted', 'finished')",
        )

    def mark_checkin_told(self, row_id: str, stamp: str) -> None:
        with self.lock:
            self.conn.execute(
                "UPDATE next_people SET checkin_told=? WHERE id=?",
                (stamp, row_id),
            )
            self.conn.commit()

    def touch_next_checkin(self, wallet: str) -> None:
        stamp = now_iso()
        with self.lock:
            self.conn.execute(
                """UPDATE next_people SET last_checkin=?, checkin_told=''
                   WHERE lower(wallet)=lower(?) AND status IN ('accepted', 'finished')""",
                (stamp, wallet),
            )
            self.conn.commit()

    def clock_state(self, business_id: str) -> dict:
        from succession import clock_from_row

        return clock_from_row(self._one(
            "SELECT * FROM owner_clock WHERE business_id=?", (business_id,),
        ))

    def _clock_bind(self, business_id: str, state: dict) -> tuple:
        def text(value):
            if value is None or value == "":
                return ""
            return f"{float(value):.3f}"

        told = ",".join(str(int(day)) for day in (state.get("told") or []))
        phase = state.get("phase") or "normal"
        if phase not in {"normal", "warning", "open"}:
            phase = "normal"
        return (
            business_id,
            phase,
            text(state.get("seen_at")),
            text(state.get("last_tick")),
            max(int(state.get("run_seconds") or 0), 0),
            max(int(state.get("open_seconds") or 0), 0),
            max(int(state.get("hold_seconds") or 0), 0),
            told,
            1 if state.get("taken") else 0,
            str(state.get("taken_wallet") or "").lower(),
        )

    def _upsert_clock(self, business_id: str, state: dict) -> None:
        """Caller holds self.lock. Does not commit."""
        self.conn.execute(
            """INSERT INTO owner_clock(
                 business_id, phase, seen_at, last_tick, run_seconds, open_seconds, hold_seconds,
                 told, taken, taken_wallet
               ) VALUES(?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(business_id) DO UPDATE SET
                 phase=excluded.phase, seen_at=excluded.seen_at, last_tick=excluded.last_tick,
                 run_seconds=excluded.run_seconds, open_seconds=excluded.open_seconds,
                 hold_seconds=excluded.hold_seconds, told=excluded.told, taken=excluded.taken,
                 taken_wallet=excluded.taken_wallet""",
            self._clock_bind(business_id, state),
        )

    def write_clock(self, business_id: str, state: dict) -> None:
        with self.lock:
            self._upsert_clock(business_id, state)
            self.conn.commit()

    def advance_clock(self, business_id: str, now: float, gap: float, has_named: bool) -> dict:
        from succession import advance, clock_from_row

        with self.lock:
            row = self.conn.execute(
                "SELECT * FROM owner_clock WHERE business_id=?", (business_id,),
            ).fetchone()
            nxt = advance(clock_from_row(row), now, gap, has_named)
            self._upsert_clock(business_id, nxt)
            self.conn.commit()
            return nxt

    def see_owner(self, business_id: str, now: float) -> bool:
        """Record that an Owner was here. True when that cancelled a warning."""
        from succession import clock_from_row, see

        with self.lock:
            row = self.conn.execute(
                "SELECT * FROM owner_clock WHERE business_id=?", (business_id,),
            ).fetchone()
            nxt, cancelled = see(clock_from_row(row), now)
            self._upsert_clock(business_id, nxt)
            self.conn.commit()
            return cancelled

    def take_over(
        self, business_id: str, row_id: str, wallet: str, pay_hash: str, now: float,
    ) -> str:
        """Hand this person their sealed copies and make them an Owner. One commit, or nothing.

        Their login PIN is set at the sign-in that follows, like on any new device. A PIN set
        here would replace the one this wallet already uses for another company.
        """
        from succession import LineError, clock_from_row, slot_open

        wallet = str(wallet or "").lower()
        with self.lock:
            try:
                row = self.conn.execute(
                    "SELECT * FROM next_people WHERE id=?", (row_id,),
                ).fetchone()
                if not row or row["business_id"] != business_id or str(row["wallet"] or "").lower() != wallet:
                    raise LineError("You are not next in line.", 404)
                clock_row = self.conn.execute(
                    "SELECT * FROM owner_clock WHERE business_id=?", (business_id,),
                ).fetchone()
                state = clock_from_row(clock_row)
                if state["taken"] or state["phase"] != "open":
                    raise LineError("You can't take over yet.", 409)
                if (
                    str(row["status"] or "") != "finished"
                    or not str(row["wrapped_bdk"] or "").strip()
                    or not str(row["wrapped_odk"] or "").strip()
                    or not str(row["public_key"] or "").strip()
                ):
                    raise LineError("Your copy is not ready yet.", 403)
                named = self.conn.execute(
                    """SELECT id FROM next_people
                       WHERE business_id=? AND status IN ('accepted', 'finished')
                       ORDER BY place, label, id""",
                    (business_id,),
                ).fetchall()
                index = next((place for place, person in enumerate(named) if person["id"] == row_id), None)
                if index is None:
                    raise LineError("You are not next in line.", 404)
                if not slot_open(index, state["open_seconds"]):
                    from succession import slot_date
                    raise LineError(f"You can take over on {slot_date(now, state['open_seconds'], index)}.", 403)
                member_id = self._seat_owner(
                    business_id, wallet, row, pay_hash,
                )
                state["taken"] = True
                state["taken_wallet"] = wallet
                state["seen_at"] = float(now)
                state["hold_seconds"] = 0
                state["last_tick"] = float(now)
                state["phase"] = "open"
                self._upsert_clock(business_id, state)
                self.conn.execute(
                    """UPDATE next_people SET status='stepped_in', wrapped_bdk='', wrapped_odk='',
                       bdk_sealer='', odk_sealer=''
                       WHERE id=? AND business_id=?""",
                    (row_id, business_id),
                )
                self._insert_activity(business_id, wallet, "clock_take", row_id, "", "")
                self.conn.commit()
            except Exception:
                self.conn.rollback()
                raise
        return member_id

    def _seat_owner(self, business_id: str, wallet: str, row, pay_hash: str) -> str:
        """Caller holds self.lock. Does not commit. Copies the sealed keys onto one member row.

        The copies open only with the key this person accepted with, so that key goes along,
        with the salt and the site its wallet lock was made from.
        """
        from succession import LineError

        public_key = str(row["public_key"] or "")
        wrapped_private = str(row["wrapped_private"] or "")
        salt = str(row["vault_salt"] or "")
        domain = str(row["vault_domain"] or "")
        bdk = str(row["wrapped_bdk"] or "")
        odk = str(row["wrapped_odk"] or "")
        bdk_sealer = str(row["bdk_sealer"] or "")
        odk_sealer = str(row["odk_sealer"] or "")
        seat = self.conn.execute(
            """SELECT * FROM members WHERE business_id=? AND lower(wallet)=lower(?)
               ORDER BY CASE status WHEN 'active' THEN 0 WHEN 'waiting' THEN 1 ELSE 2 END, added_at DESC
               LIMIT 1""",
            (business_id, wallet),
        ).fetchone()
        stamp = now_iso()
        same_key = (
            seat is not None
            and str(seat["public_key"] or "") == public_key
            and bool(str(seat["wrapped_private"] or ""))
        )
        if not same_key and not (wrapped_private and salt and domain):
            raise LineError("Your copy is not ready yet.", 403)
        if seat is None:
            member_id = uuid.uuid4().hex
            self.conn.execute(
                """INSERT INTO members(
                     id, business_id, wallet, role, status, added_by, added_at, last_signin,
                     public_key, wrapped_private, wrapped_bdk, wrapped_odk, bdk_sealer, odk_sealer,
                     pay_pin_hash, vault_salt, vault_domain, vault_scheme
                   ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'v2')""",
                (
                    member_id, business_id, wallet, "owner", "active", "", stamp, stamp,
                    public_key, wrapped_private, bdk, odk, bdk_sealer, odk_sealer, pay_hash,
                    salt, domain,
                ),
            )
            return member_id
        member_id = seat["id"]
        if not same_key:
            self.conn.execute(
                """UPDATE members SET public_key=?, wrapped_private=?, vault_salt=?, vault_domain=?,
                     vault_scheme='v2' WHERE id=? AND business_id=?""",
                (public_key, wrapped_private, salt, domain, member_id, business_id),
            )
        self.conn.execute(
            """UPDATE members SET role='owner', status='active', removed_at='',
                 wrapped_bdk=?, wrapped_odk=?, bdk_sealer=?, odk_sealer=?,
                 pay_pin_hash=?, pay_fails=0, pay_locked_until=NULL, pay_hard_lock=0, pin_reset_ok=0,
                 last_signin=?
               WHERE id=? AND business_id=?""",
            (
                bdk, odk, bdk_sealer, odk_sealer, pay_hash, stamp, member_id, business_id,
            ),
        )
        return member_id

    def _note_came_back(self, business_id: str, remove_id: str, actor_wallet: str) -> None:
        """Caller holds self.lock. An earlier Owner removed the person who took over."""
        from succession import clock_from_row

        target = self.member_by_id(str(remove_id))
        if not target or target["business_id"] != business_id:
            return
        row = self.conn.execute(
            "SELECT * FROM owner_clock WHERE business_id=?", (business_id,),
        ).fetchone()
        state = clock_from_row(row)
        if not state["taken"]:
            return
        if str(target["wallet"] or "").lower() != str(state["taken_wallet"] or "").lower():
            return
        if str(actor_wallet or "").lower() == str(state["taken_wallet"] or "").lower():
            return
        state["phase"] = "normal"
        state["taken"] = False
        state["taken_wallet"] = ""
        state["run_seconds"] = 0
        state["open_seconds"] = 0
        state["hold_seconds"] = 0
        state["told"] = []
        self._upsert_clock(business_id, state)
        self._insert_activity(business_id, actor_wallet or "", "clock_back", str(remove_id), "", "")

    def _active_next(self, business_id: str):
        return [
            row for row in self.next_people(business_id)
            if str(row["status"] or "") in {"asked", "accepted", "finished"}
        ]

    def add_next(self, business_id: str, wallet: str, label: str):
        from succession import LineError

        name = str(label or "").strip()
        if not name or len(name) > 40 or any(ch in name for ch in "\r\n"):
            raise LineError("Give this person a short name.")
        with self.lock:
            try:
                rows = self._active_next(business_id)
                if len(rows) >= 3:
                    raise LineError("Name up to three people.")
                for row in rows:
                    if str(row["wallet"] or "").lower() == str(wallet or "").lower():
                        raise LineError("That person is already in line.")
                row_id = uuid.uuid4().hex
                place = len(rows) + 1
                salt = secrets.token_hex(32)
                self.conn.execute(
                    """INSERT INTO next_people(
                         id, business_id, wallet, label, place, status, vault_salt, asked_at
                       ) VALUES(?,?,?,?,?,?,?,?)""",
                    (row_id, business_id, wallet, name, place, "asked", salt, now_iso()),
                )
                self.conn.commit()
            except Exception:
                self.conn.rollback()
                raise
        return row_id

    def remove_next(self, business_id: str, row_id: str) -> None:
        from succession import LineError

        with self.lock:
            try:
                row = self.next_by_id(row_id)
                if not row or row["business_id"] != business_id or str(row["status"]) not in {"asked", "accepted", "finished"}:
                    raise LineError("That person is not in line.", 404)
                self.conn.execute(
                    """UPDATE next_people SET status='removed', wrapped_bdk='', wrapped_odk='',
                       bdk_sealer='', odk_sealer='', wrapped_private=''
                       WHERE id=? AND business_id=?""",
                    (row_id, business_id),
                )
                self._renumber_next(business_id)
                self.conn.commit()
            except Exception:
                self.conn.rollback()
                raise

    def order_next(self, business_id: str, ids: list[str]) -> None:
        from succession import LineError

        with self.lock:
            try:
                have = [row["id"] for row in self._active_next(business_id)]
                if len(ids) != len(have) or set(ids) != set(have):
                    raise LineError("The line changed. Reload and try again.", 409)
                for place, nid in enumerate(ids, start=1):
                    self.conn.execute(
                        "UPDATE next_people SET place=? WHERE id=? AND business_id=?",
                        (place, nid, business_id),
                    )
                self.conn.commit()
            except Exception:
                self.conn.rollback()
                raise

    def _renumber_next(self, business_id: str) -> None:
        rows = self._active_next(business_id)
        for place, row in enumerate(rows, start=1):
            self.conn.execute(
                "UPDATE next_people SET place=? WHERE id=? AND business_id=?",
                (place, row["id"], business_id),
            )

    def answer_next(
        self, row_id: str, wallet: str, choice: str, public_key: str = "",
        wrapped_private: str = "", vault_domain: str = "",
    ) -> str:
        from succession import LineError

        with self.lock:
            try:
                row = self.next_by_id(row_id)
                if not row or str(row["wallet"] or "").lower() != str(wallet or "").lower():
                    raise LineError("You are not next in line.", 404)
                status = str(row["status"] or "")
                if choice == "accept":
                    if status != "asked":
                        raise LineError("That choice is not open.")
                    key = str(public_key or "").strip()
                    private = str(wrapped_private or "")
                    if len(key) < 40 or len(key) > 4000:
                        raise LineError("Make a key for this wallet first.")
                    if private and (len(private) < 20 or len(private) > 20000):
                        raise LineError("Make a key for this wallet first.")
                    stamp = now_iso()
                    self.conn.execute(
                        """UPDATE next_people SET status='accepted', public_key=?, wrapped_private=?,
                           vault_domain=?, accepted_at=?, last_checkin=? WHERE id=?""",
                        (key, private, str(vault_domain or "") if private else "", stamp, stamp, row_id),
                    )
                elif choice == "decline":
                    if status != "asked":
                        raise LineError("That choice is not open.")
                    self.conn.execute(
                        "UPDATE next_people SET status='declined' WHERE id=?",
                        (row_id,),
                    )
                elif choice == "stepdown":
                    if status not in {"accepted", "finished"}:
                        raise LineError("That choice is not open.")
                    self.conn.execute(
                        """UPDATE next_people SET status='stepped_down', wrapped_bdk='', wrapped_odk='',
                           bdk_sealer='', odk_sealer='', wrapped_private='' WHERE id=?""",
                        (row_id,),
                    )
                else:
                    raise LineError("That choice is not open.")
                if choice in {"decline", "stepdown"}:
                    self._renumber_next(row["business_id"])
                self.conn.commit()
            except Exception:
                self.conn.rollback()
                raise
        return str(row["business_id"])

    def store_next_copies(self, business_id: str, copies: list[dict]) -> None:
        from succession import LineError

        with self.lock:
            try:
                people = {row["id"]: row for row in self.next_people(business_id)}
                seen = set()
                for item in copies:
                    nid = str(item.get("id") or "")
                    if nid in seen:
                        raise LineError("The line changed. Reload and try again.", 409)
                    seen.add(nid)
                    row = people.get(nid)
                    if row is None or str(row["status"] or "") != "accepted" or not str(row["public_key"] or "").strip():
                        raise LineError("That person is not ready to finish.", 409)
                    blob = str(item.get("wrapped_bdk") or "")
                    odk = str(item.get("wrapped_odk") or "")
                    if len(blob) < 16 or len(blob) > 20000 or len(odk) < 16 or len(odk) > 20000:
                        raise LineError("That key wrap is not valid.")
                stamp = now_iso()
                for item in copies:
                    cur = self.conn.execute(
                        """UPDATE next_people SET wrapped_bdk=?, wrapped_odk=?, bdk_sealer=?, odk_sealer=?,
                           status='finished', finished_at=?
                           WHERE id=? AND business_id=? AND status='accepted'""",
                        (
                            item["wrapped_bdk"], item["wrapped_odk"],
                            str(item.get("bdk_sealer") or "")[:4000],
                            str(item.get("odk_sealer") or "")[:4000],
                            stamp, item["id"], business_id,
                        ),
                    )
                    if cur.rowcount != 1:
                        raise LineError("The line changed. Reload and try again.", 409)
                self.conn.commit()
            except Exception:
                self.conn.rollback()
                raise

    def _checked_next(self, business_id: str, wraps) -> list:
        """Caller holds self.lock. Finished people need a fresh copy or nothing is written."""
        if wraps is None:
            wraps = []
        if not isinstance(wraps, list):
            raise WrapInvalid()
        staged = []
        for item in wraps:
            if not isinstance(item, dict):
                raise WrapInvalid()
            nid = item.get("next_id")
            blob = item.get("wrapped_bdk")
            odk = item.get("wrapped_odk", "")
            if not isinstance(nid, str) or not nid.strip():
                raise WrapInvalid()
            if not isinstance(blob, str) or len(blob) < 16 or len(blob) > 20000:
                raise WrapInvalid()
            if not isinstance(odk, str) or len(odk) < 16 or len(odk) > 20000:
                raise WrapInvalid()
            staged.append((
                nid.strip(), blob, odk,
                self._seal_name(item, "bdk_sealer"), self._seal_name(item, "odk_sealer"),
            ))
        seen = set()
        for nid, _blob, _odk, _bdk_sealer, _odk_sealer in staged:
            if nid in seen:
                raise WrapMismatch()
            seen.add(nid)
        required = {
            row["id"] for row in self.next_people(business_id) if str(row["status"] or "") == "finished"
        }
        if seen != required:
            raise WrapMismatch()
        return staged

    def _store_next(self, business_id: str, parsed: list) -> None:
        """Caller holds self.lock. Does not commit."""
        people = {row["id"]: row for row in self.next_people(business_id)}
        for nid, blob, odk, bdk_sealer, odk_sealer in parsed:
            person = people.get(nid)
            if person is None or str(person["status"] or "") != "finished":
                raise WrapMismatch()
            self.conn.execute(
                """UPDATE next_people SET wrapped_bdk=?, wrapped_odk=?, bdk_sealer=?, odk_sealer=?
                   WHERE id=? AND business_id=?""",
                (blob, odk, bdk_sealer, odk_sealer, nid, business_id),
            )

    def login_hosts(self, business_id: str) -> list:
        return [
            {"login_id": row["login_id"], "host": row["host"]}
            for row in self._all(
                "SELECT login_id, host FROM login_policy WHERE business_id=? ORDER BY host, login_id",
                (business_id,),
            )
        ]

    def helper_rows(self, business_id: str) -> list:
        """Helper and connection ids only. The saved text stays sealed."""
        return [
            {"id": row["id"], "kind": row["kind"]}
            for row in self._all(
                """SELECT id, kind FROM records
                   WHERE business_id=? AND kind IN ('helper', 'connection')
                   ORDER BY kind, id""",
                (business_id,),
            )
        ]

    def pretend_clock(self, business_id: str, now: float, has_named: bool) -> dict:
        from succession import clock_from_row, pretend

        with self.lock:
            row = self.conn.execute(
                "SELECT * FROM owner_clock WHERE business_id=?", (business_id,),
            ).fetchone()
            nxt = pretend(clock_from_row(row), now, has_named)
            self._upsert_clock(business_id, nxt)
            self.conn.commit()
            return nxt

    def handover_row(self, business_id: str):
        return self._one("SELECT * FROM handover WHERE business_id=?", (business_id,))

    def save_handover(self, business_id: str, seller_id: str, seller_wallet: str, buyer_wallet: str, buyer_id: str) -> None:
        with self.lock:
            self.conn.execute(
                """INSERT INTO handover(
                     business_id, seller_id, seller_wallet, buyer_wallet, buyer_id, ticks, proved, done, updated_at
                   ) VALUES(?,?,?,?,?,'',0,0,?)
                   ON CONFLICT(business_id) DO UPDATE SET
                     seller_id=excluded.seller_id, seller_wallet=excluded.seller_wallet,
                     buyer_wallet=excluded.buyer_wallet, buyer_id=excluded.buyer_id,
                     ticks='', proved=0, done=0, updated_at=excluded.updated_at""",
                (business_id, seller_id, seller_wallet, buyer_wallet, buyer_id, now_iso()),
            )
            self.conn.commit()

    def handover_tick(self, business_id: str, item_id: str) -> None:
        with self.lock:
            row = self.conn.execute("SELECT ticks, done FROM handover WHERE business_id=?", (business_id,)).fetchone()
            if row is None or int(row["done"] or 0):
                from handover import HandoverError
                raise HandoverError("There is no handover open.", 404)
            ticks = {part for part in str(row["ticks"] or "").split(",") if part}
            ticks.add(item_id)
            self.conn.execute(
                "UPDATE handover SET ticks=?, updated_at=? WHERE business_id=?",
                (",".join(sorted(ticks)), now_iso(), business_id),
            )
            self.conn.commit()

    def handover_prove(self, business_id: str) -> None:
        with self.lock:
            row = self.conn.execute("SELECT done FROM handover WHERE business_id=?", (business_id,)).fetchone()
            if row is None or int(row["done"] or 0):
                from handover import HandoverError
                raise HandoverError("There is no handover open.", 404)
            self.conn.execute(
                "UPDATE handover SET proved=1, updated_at=? WHERE business_id=?",
                (now_iso(), business_id),
            )
            self.conn.commit()

    def _handover_clear(self, business_id: str, remove_id: str, actor_wallet: str) -> bool:
        """Caller holds self.lock. True when this removal empties who is next."""
        row = self.conn.execute("SELECT * FROM handover WHERE business_id=?", (business_id,)).fetchone()
        if row is None or int(row["done"] or 0):
            return False
        if str(row["seller_id"] or "") != str(remove_id or ""):
            return False
        from handover import HandoverError, NOT_READY
        if not int(row["proved"] or 0):
            raise HandoverError(NOT_READY)
        buyer = self.member_by_id(str(row["buyer_id"] or ""))
        actor = str(actor_wallet or "").lower()
        if (
            not buyer
            or buyer["business_id"] != business_id
            or str(buyer["wallet"] or "").lower() != actor
            or str(buyer["status"] or "") != "active"
            or str(buyer["role"] or "") != "owner"
        ):
            raise HandoverError(NOT_READY)
        return True

    def rekey_business(
        self, business_id: str, records: list[dict], messages: list[dict], activity_rows: list[dict], visible,
        wraps=None, remove_id: str = "", actor_wallet: str = "", demote_id: str = "",
        next_wraps=None, paper_wraps=None, drawer_wraps=None,
    ) -> int:
        """Replace records, visible messages, every activity detail, the key wraps, and a removal.

        An id mismatch raises RevConflict and writes nothing. A bad wrap raises WrapInvalid.
        A wrap set that is not the current key holders raises WrapMismatch. Either way the
        old rows stay. Old record revisions are dropped: they were sealed to the previous key.
        Direct messages this member cannot see stay as stored. Rev, created_at, writer, and
        bill terms stay. The removed person's own approvals are cleared.
        """
        ts = now_iso()
        applied = 0
        with self.lock:
            try:
                clear_next = self._handover_clear(business_id, str(remove_id or ""), str(actor_wallet or ""))
                parsed_wraps = [] if wraps is None else self._checked_wraps(business_id, wraps, remove_id, demote_id)
                current = self._all("SELECT * FROM records WHERE business_id=?", (business_id,))
                known = {row["id"]: row for row in current}
                if len(records) != len(current) or len(known) != len(current):
                    raise RevConflict()
                seen = set()
                cleaned = []
                total = 0
                for item in records:
                    rec_id = item["id"]
                    old = known.get(rec_id)
                    if rec_id in seen or old is None:
                        raise RevConflict()
                    same_rev(old, item.get("base_rev"))
                    seen.add(rec_id)
                    kind = old["kind"]
                    from helpers import owner_only
                    kept = "owner" if kind == "note" or owner_only(kind) or (old["audience"] or "") == "owner" else ""
                    hold_iv = str(item.get("secret_iv") or "")
                    hold_ct = str(item.get("secret_ciphertext") or "")
                    total += len(item["ciphertext"]) + len(hold_ct)
                    cleaned.append({
                        "id": rec_id,
                        "kind": kind,
                        "iv": item["iv"],
                        "ciphertext": item["ciphertext"],
                        "created_at": old["created_at"],
                        "rev": int(old["rev"]),
                        "writer": str(old["writer"] or ""),
                        "audience": kept,
                        "secret_iv": hold_iv,
                        "secret_ciphertext": hold_ct,
                    })
                stored_messages = self._all(
                    "SELECT * FROM messages WHERE business_id=? ORDER BY created_at, id",
                    (business_id,),
                )
                covered = [row for row in stored_messages if visible(row)]
                incoming_messages = {item["id"]: item for item in messages}
                if len(incoming_messages) != len(messages) or len(incoming_messages) != len(covered):
                    raise RevConflict()
                message_updates = []
                for row in covered:
                    item = incoming_messages.get(row["id"])
                    if item is None:
                        raise RevConflict()
                    same_rev(row, item.get("base_rev"))
                    message_updates.append((row, item))
                stored_activity = self._all(
                    "SELECT * FROM activity WHERE business_id=? ORDER BY id",
                    (business_id,),
                )
                incoming_activity = {int(item["id"]): item for item in activity_rows}
                if len(incoming_activity) != len(activity_rows) or len(incoming_activity) != len(stored_activity):
                    raise RevConflict()
                for row in stored_activity:
                    if int(row["id"]) not in incoming_activity:
                        raise RevConflict()
                self.conn.execute("DELETE FROM record_revs WHERE business_id=?", (business_id,))
                self.conn.execute("DELETE FROM records WHERE business_id=?", (business_id,))
                for row in cleaned:
                    seq = self._take_seq(business_id)
                    self.conn.execute(
                        """INSERT INTO records(
                             id, business_id, kind, iv, ciphertext, created_at, updated_at, rev, writer, audience,
                             secret_iv, secret_ciphertext, seq
                           ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (
                            row["id"], business_id, row["kind"], row["iv"], row["ciphertext"],
                            row["created_at"], ts, row["rev"], row["writer"], row["audience"],
                            row.get("secret_iv") or "", row.get("secret_ciphertext") or "", seq,
                        ),
                    )
                for row, item in message_updates:
                    total += len(item.get("ciphertext") or "") + len(item.get("copy_cipher") or "")
                    cur = self.conn.execute(
                        """UPDATE messages SET iv=?, ciphertext=?, copy_iv=?, copy_cipher=?
                           WHERE business_id=? AND id=? AND rev=?""",
                        (
                            item["iv"], item["ciphertext"], item["copy_iv"], item["copy_cipher"],
                            business_id, row["id"], int(row["rev"]),
                        ),
                    )
                    if cur.rowcount != 1:
                        raise RevConflict()
                changed_ids = {row["id"] for row, _item in message_updates}
                for row in stored_messages:
                    if row["id"] in changed_ids or int(row["deleted"] or 0):
                        continue
                    total += len(row["ciphertext"] or "") + len(row["copy_cipher"] or "")
                prev = GENESIS
                for row in stored_activity:
                    item = incoming_activity[int(row["id"])]
                    details_ct = item["details_ct"]
                    digest = entry_hash_v2(
                        business_id, row["ts"], row["wallet"], row["action"], row["target"], prev,
                        str(item["details_iv"] or ""), details_ct, str(row["rev"] or ""),
                        str(row["promise"] or ""),
                    )
                    self.conn.execute(
                        """UPDATE activity SET prev_hash=?, entry_hash=?, details_iv=?, details_ct=?
                           WHERE business_id=? AND id=?""",
                        (prev, digest, item["details_iv"], details_ct, business_id, int(row["id"])),
                    )
                    prev = digest
                self.conn.execute(
                    "UPDATE businesses SET blob_bytes=? WHERE id=?",
                    (total, business_id),
                )
                if wraps is not None:
                    applied = self._store_wraps(business_id, parsed_wraps)
                self._store_next(business_id, self._checked_next(business_id, next_wraps))
                if demote_id:
                    self._demote_owner(business_id, demote_id, actor_wallet)
                if remove_id:
                    self._drop_member(business_id, remove_id, actor_wallet, ts)
                    self._note_came_back(business_id, remove_id, actor_wallet)
                if clear_next:
                    self.conn.execute("DELETE FROM next_people WHERE business_id=?", (business_id,))
                    self.conn.execute(
                        "UPDATE handover SET done=1, updated_at=? WHERE business_id=?",
                        (ts, business_id),
                    )
                    self._insert_activity(business_id, actor_wallet or "", "handover_done", str(remove_id or ""), "", "")
                if paper_wraps:
                    import paperstore
                    paperstore.replace_wraps(self, business_id, paper_wraps)
                if drawer_wraps:
                    import paperstore
                    paperstore.replace_drawer_wraps(self, business_id, drawer_wraps)
                self.conn.commit()
            except Exception:
                self.conn.rollback()
                raise
        return applied

    def bill_terms(self, business_id: str, bill_id: str):
        return self._one(
            "SELECT * FROM bill_terms WHERE business_id=? AND bill_id=?",
            (business_id, bill_id),
        )

    def bill_terms_all(self, business_id: str):
        return self._all(
            "SELECT * FROM bill_terms WHERE business_id=?",
            (business_id,),
        )

    def _migrate_bill_terms(self) -> None:
        """Drop pay words from older rows. The vault key is not on the server, so those rows get no digest.

        An approval whose promise still names a payee or an invoice is cleared. An empty promise does not pay.
        """
        cols = {row[1] for row in self.conn.execute("PRAGMA table_info(bill_terms)")}
        if "payee" not in cols and "invoice_number" not in cols and "account_number" not in cols and "pay_site" not in cols and "vendor_host" not in cols:
            return
        for table in ("activity", "imported_activity"):
            exists = self.conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                (table,),
            ).fetchone()
            if not exists:
                continue
            have = {row[1] for row in self.conn.execute(f"PRAGMA table_info({table})")}
            if "promise" not in have:
                continue
            cleared = (
                f"UPDATE {table} SET promise='' "  # noqa: S608  # table is activity or imported_activity
                "WHERE instr(lower(promise), 'payee') > 0 "
                "OR instr(lower(promise), 'invoice_number') > 0 "
                "OR instr(lower(promise), 'account_number') > 0 "
                "OR instr(lower(promise), 'vendor_host') > 0"
            )
            self.conn.execute(cleared)
        self.conn.execute(
            """CREATE TABLE bill_terms_next (
              business_id TEXT NOT NULL,
              bill_id TEXT NOT NULL,
              rev INTEGER NOT NULL,
              amount_cents INTEGER NOT NULL,
              terms_digest TEXT NOT NULL DEFAULT '',
              vendor_id TEXT NOT NULL DEFAULT '',
              due_date TEXT NOT NULL DEFAULT '',
              PRIMARY KEY (business_id, bill_id)
            )"""
        )
        rev = "rev" if "rev" in cols else "1"
        amount = "amount_cents" if "amount_cents" in cols else "0"
        vendor = "vendor_id" if "vendor_id" in cols else "''"
        due = "due_date" if "due_date" in cols else "''"
        copied_terms = (
            "INSERT INTO bill_terms_next(business_id, bill_id, rev, amount_cents, terms_digest, vendor_id, due_date) "  # noqa: S608  # each name is the column or a SQL literal
            f"SELECT business_id, bill_id, {rev}, {amount}, '', COALESCE({vendor}, ''), COALESCE({due}, '') "
            "FROM bill_terms"
        )
        self.conn.execute(copied_terms)
        self.conn.execute("DROP TABLE bill_terms")
        self.conn.execute("ALTER TABLE bill_terms_next RENAME TO bill_terms")
        self.conn.commit()
        old = self.conn.isolation_level
        self.conn.isolation_level = None
        try:
            self.conn.execute("VACUUM")
        finally:
            self.conn.isolation_level = old

    def put_bill_terms(self, business_id: str, bill_id: str, rev: int, terms: dict) -> None:
        with self.lock:
            self.conn.execute(
                """INSERT INTO bill_terms(
                     business_id, bill_id, rev, amount_cents, terms_digest, vendor_id, due_date
                   ) VALUES(?,?,?,?,?,?,?)
                   ON CONFLICT(business_id, bill_id) DO UPDATE SET
                     rev=excluded.rev,
                     amount_cents=excluded.amount_cents,
                     terms_digest=excluded.terms_digest,
                     vendor_id=excluded.vendor_id,
                     due_date=excluded.due_date""",
                (
                    business_id, bill_id, int(rev), int(terms["amount_cents"]),
                    str(terms.get("terms_digest") or ""),
                    str(terms.get("vendor_id") or ""),
                    str(terms.get("due_date") or ""),
                ),
            )
            self.conn.commit()

    def clear_bill_terms(self, business_id: str, bill_id: str) -> None:
        with self.lock:
            self.conn.execute(
                "DELETE FROM bill_terms WHERE business_id=? AND bill_id=?",
                (business_id, bill_id),
            )
            self.conn.commit()

    def _take_write_locked(self, day: str, business_id: str, member_key: str, kind: str, cap: int) -> bool:
        """Caller holds self.lock. Does not commit. False means today's budget is already full."""
        member_key = str(member_key or "")
        row = self.conn.execute(
            "SELECT n FROM write_counts WHERE day=? AND business_id=? AND member_key=? AND kind=?",
            (day, business_id, member_key, kind),
        ).fetchone()
        used = int(row["n"]) if row else 0
        if used >= int(cap):
            return False
        if row:
            self.conn.execute(
                "UPDATE write_counts SET n = n + 1 WHERE day=? AND business_id=? AND member_key=? AND kind=?",
                (day, business_id, member_key, kind),
            )
        else:
            self.conn.execute(
                "INSERT INTO write_counts(day, business_id, member_key, kind, n) VALUES(?,?,?,?,1)",
                (day, business_id, member_key, kind),
            )
        return True

    def _insert_activity(self, business_id, wallet, action, target, details_iv, details_ct, rev: str = "", promise: str = "") -> None:
        """Caller holds self.lock. Does not commit."""
        import quota as write_quota

        if not self._take_write_locked(
            write_quota.pay_day(), business_id, str(wallet or "").lower(), "activity", write_quota.ACTIVITY_PER_MEMBER,
        ):
            raise write_quota.WriteBudget(write_quota.ACTIVITY_STOP)
        ts = now_iso()
        rev = str(rev or "")
        # New rows are v2. Older rows stay on v1 and still verify.
        promise = str(promise or "")[:500]
        target = str(target or "")[:500]
        details_iv = str(details_iv or "")[:TEXT_CAP]
        details_ct = str(details_ct or "")[:TEXT_CAP]
        last = self._one(
            "SELECT entry_hash FROM activity WHERE business_id=? ORDER BY id DESC LIMIT 1",
            (business_id,),
        )
        prev = last["entry_hash"] if last else GENESIS
        digest = entry_hash_v2(
            business_id, ts, wallet, action, target, prev, details_iv, details_ct, rev, promise,
        )
        self.conn.execute(
            """INSERT INTO activity(business_id, ts, wallet, action, target, prev_hash, entry_hash, details_iv, details_ct, rev, promise)
               VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
            (business_id, ts, wallet.lower(), action, target, prev, digest, details_iv, details_ct, rev, promise),
        )

    def _relink_activity(self, business_id: str) -> None:
        """Caller holds self.lock. A promise clear on a v2 row gets a new hash. A v1 row stays v1."""
        rows = self.conn.execute(
            "SELECT * FROM activity WHERE business_id=? ORDER BY id",
            (business_id,),
        ).fetchall()
        prev = GENESIS
        for row in rows:
            promise = str(row["promise"] or "") if "promise" in row.keys() else ""
            rev = str(row["rev"] or "")
            v2 = entry_hash_v2(
                business_id, row["ts"], row["wallet"], row["action"], row["target"], prev,
                str(row["details_iv"] or ""), str(row["details_ct"] or ""), rev, promise,
            )
            v1 = entry_hash(
                prev, row["ts"], row["wallet"], row["action"], row["target"],
                str(row["details_ct"] or ""), rev,
            )
            stored = row["entry_hash"] or ""
            digest = stored if stored in {v2, v1} else v2
            if (row["prev_hash"] or "") != prev or stored != digest:
                self.conn.execute(
                    "UPDATE activity SET prev_hash=?, entry_hash=? WHERE business_id=? AND id=?",
                    (prev, digest, business_id, int(row["id"])),
                )
            prev = digest

    def _write_paid(self, business_id, wallet, bill_id, action="bill_paid", details_iv="", details_ct="", rev="", promise="") -> None:
        """One paid row. The target is the bill id."""
        act = action if action in {"bill_mark_hand", "bill_paid", "bill_stamp"} else "bill_paid"
        self._insert_activity(
            business_id, wallet, act, str(bill_id or ""), details_iv, details_ct, rev, promise,
        )

    def note_paid(self, business_id, wallet, bill_id, action="bill_paid", details_iv="", details_ct="", rev: str = "", promise: str = "") -> dict:
        """The paid log every path writes. The target is the bill id, never the word Paid."""
        with self.lock:
            try:
                self._write_paid(business_id, wallet, bill_id, action, details_iv, details_ct, rev, promise)
                self.conn.commit()
            except Exception:
                self.conn.rollback()
                raise
            row = self._one("SELECT * FROM activity WHERE business_id=? ORDER BY id DESC LIMIT 1", (business_id,))
        return dict(row)

    def append_activity(self, business_id, wallet, action, target, details_iv, details_ct, rev: str = "", promise: str = "") -> dict:
        with self.lock:
            try:
                self._insert_activity(business_id, wallet, action, target, details_iv, details_ct, rev, promise)
                self.conn.commit()
            except Exception:
                self.conn.rollback()
                raise
            row = self._one("SELECT * FROM activity WHERE business_id=? ORDER BY id DESC LIMIT 1", (business_id,))
        return dict(row)

    def note_at_rev(self, business_id, rec_id, base_rev, wallet, action, target, details_iv, details_ct, promise: str = "") -> int:
        """Write one activity row only while the record is still base_rev. Otherwise write nothing."""
        with self.lock:
            try:
                row = self._one(
                    "SELECT * FROM records WHERE business_id=? AND id=?",
                    (business_id, rec_id),
                )
                same_rev(row, base_rev)
                kept = str(int(row["rev"]))
                self._insert_activity(
                    business_id, wallet, action, target, details_iv, details_ct, kept, promise,
                )
                self.conn.commit()
            except Exception:
                self.conn.rollback()
                raise
        return int(kept)

    def paid_bill_ids(self, business_id: str) -> set[str]:
        rows = self._all(
            "SELECT bill_id FROM bill_payments WHERE business_id=?",
            (business_id,),
        )
        return {str(row["bill_id"]) for row in rows}

    def payment_for_terms(self, business_id: str, terms_key: str):
        key = str(terms_key or "")
        if not key:
            return None
        return self._one(
            """SELECT bill_id, conf_number, run_id FROM bill_payments
               WHERE business_id=? AND terms_key=? ORDER BY rowid LIMIT 1""",
            (business_id, key),
        )

    def payments_public(self, business_id: str) -> dict:
        rows = self._all(
            """SELECT bill_id, conf_number, paid_date, amount_cents, page_host
               FROM bill_payments WHERE business_id=?""",
            (business_id,),
        )
        found = {}
        for row in rows:
            found[str(row["bill_id"])] = {
                "status": "Paid",
                "conf_number": str(row["conf_number"] or ""),
                "paid_date": str(row["paid_date"] or ""),
                "amount_cents": int(row["amount_cents"] or 0),
                "page_host": str(row["page_host"] or ""),
            }
        return found

    def settle_matches(self, business_id, wallet, run_id, matches, tail=None) -> int:
        """Mark each new match paid and write bill_paid, then one optional log row, in one commit.

        A bill that already has a payment is left as it is, so a later check does not add a second bill_paid.
        """
        written = 0
        with self.lock:
            try:
                keys = []
                for match in matches or []:
                    if not isinstance(match, dict):
                        continue
                    bill_id = str(match.get("bill_id") or "")
                    if ID_RE.fullmatch(bill_id) is None:
                        continue
                    have = self.conn.execute(
                        "SELECT bill_id FROM bill_payments WHERE business_id=? AND bill_id=?",
                        (business_id, bill_id),
                    ).fetchone()
                    key = str(match.get("terms_key") or "")
                    if key:
                        keys.append(key)
                    try:
                        paid_mark(already_paid=bool(have))
                    except MachineRefuse:
                        continue
                    try:
                        cents = int(match.get("amount_cents") or 0)
                    except (TypeError, ValueError):
                        cents = 0
                    self.conn.execute(
                        """INSERT INTO bill_payments(
                             business_id, bill_id, run_id, conf_number, paid_date,
                             amount_cents, page_host, vendor_id, terms_key
                           ) VALUES(?,?,?,?,?,?,?,?,?)""",
                        (
                            business_id, bill_id, str(run_id or ""),
                            str(match.get("conf_number") or "")[:80],
                            str(match.get("paid_date") or "")[:20],
                            cents,
                            str(match.get("page_host") or "")[:200],
                            str(match.get("vendor_id") or "")[:80],
                            key,
                        ),
                    )
                    self._write_paid(business_id, wallet, bill_id)
                    written += 1
                if run_id and len(keys) == 1:
                    self.conn.execute(
                        "UPDATE runs SET terms_key=? WHERE id=? AND business_id=?",
                        (keys[0], run_id, business_id),
                    )
                if tail:
                    action, target = tail
                    self._insert_activity(business_id, wallet, str(action or ""), str(target or ""), "", "")
                self.conn.commit()
            except Exception:
                self.conn.rollback()
                raise
        return written

    def activity(self, business_id: str):
        return self._all(
            "SELECT * FROM activity WHERE business_id=? ORDER BY id",
            (business_id,),
        )

    def activity_for(self, business_id: str, target: str, actions):
        """Rows for one bill and a few actions. The full log stays on activity()."""
        names = [str(item) for item in actions if str(item or "")]
        if not names:
            return []
        marks = ",".join("?" * len(names))
        return self._all(
            f"""SELECT * FROM activity
                WHERE business_id=? AND target=? AND action IN ({marks})
                ORDER BY id""",
            (business_id, str(target or ""), *names),
        )

    def iter_activity(self, business_id: str, size: int = 200):
        """One short page at a time, oldest first, so a backup does not hold the lock for the whole log."""
        last = 0
        step = max(1, min(int(size or 200), 200))
        while True:
            rows = self._all(
                "SELECT * FROM activity WHERE business_id=? AND id>? ORDER BY id LIMIT ?",
                (business_id, last, step),
            )
            if not rows:
                return
            for row in rows:
                yield row
            last = int(rows[-1]["id"])
            if len(rows) < step:
                return

    def activity_page(self, business_id: str, after: str = "", limit: int = 200):
        """Newest first. `after` is the last numeric id already shown."""
        size = max(1, min(int(limit or 200), 200))
        if after:
            try:
                marker = int(after)
            except (TypeError, ValueError):
                marker = 0
            found = self._all(
                "SELECT * FROM activity WHERE business_id=? AND id < ? ORDER BY id DESC LIMIT ?",
                (business_id, marker, size + 1),
            )
        else:
            found = self._all(
                "SELECT * FROM activity WHERE business_id=? ORDER BY id DESC LIMIT ?",
                (business_id, size + 1),
            )
        more = len(found) > size
        page = found[:size]
        cursor = str(page[-1]["id"]) if more and page else ""
        return page, cursor

    def imported_activity(self, business_id: str):
        """Rows copied from a backup file. Pay never reads this table."""
        return self._all(
            "SELECT * FROM imported_activity WHERE business_id=? ORDER BY id",
            (business_id,),
        )

    def count_recent(self, business_id: str, wallet: str, action: str, seconds: int) -> int:
        cutoff = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - seconds))
        row = self._one(
            "SELECT COUNT(*) AS n FROM activity WHERE business_id=? AND wallet=? AND action=? AND ts>=?",
            (business_id, wallet.lower(), action, cutoff),
        )
        return int(row["n"])

    def add_anchor(self, business_id: str, bill_id: str, tx_hash: str, checked: int = 0) -> dict:
        ts = now_iso()
        row_id = uuid.uuid4().hex
        flag = 1 if checked else 0
        with self.lock:
            self.conn.execute(
                "INSERT INTO anchors(id, business_id, bill_id, tx_hash, created_at, checked) VALUES(?,?,?,?,?,?)",
                (row_id, business_id, bill_id, tx_hash, ts, flag),
            )
            self.conn.commit()
        return {
            "id": row_id,
            "business_id": business_id,
            "bill_id": bill_id,
            "tx_hash": tx_hash,
            "created_at": ts,
            "checked": flag,
        }

    def add_practice_stamp(self, business_id: str, bill_id: str, fingerprint: str) -> dict:
        stamp = str(fingerprint or "").strip().lower()
        if len(stamp) != 64 or any(ch not in "0123456789abcdef" for ch in stamp):
            raise ValueError("practice stamp")
        with self.lock:
            row = self.conn.execute(
                """SELECT id, business_id, bill_id, fingerprint, created_at
                   FROM practice_stamps WHERE business_id=? AND bill_id=?""",
                (business_id, bill_id),
            ).fetchone()
            if row is not None:
                found = dict(row)
                if str(found["fingerprint"]) != stamp:
                    raise ValueError("different")
                return found
            ts = now_iso()
            row_id = uuid.uuid4().hex
            self.conn.execute(
                """INSERT INTO practice_stamps(id, business_id, bill_id, fingerprint, created_at)
                   VALUES(?,?,?,?,?)""",
                (row_id, business_id, bill_id, stamp, ts),
            )
            self.conn.commit()
        return {
            "id": row_id,
            "business_id": business_id,
            "bill_id": bill_id,
            "fingerprint": stamp,
            "created_at": ts,
        }

    def practice_stamps(self, business_id: str):
        return self._all(
            """SELECT id, business_id, bill_id, fingerprint, created_at
               FROM practice_stamps WHERE business_id=? ORDER BY created_at""",
            (business_id,),
        )

    def anchors(self, business_id: str):
        return self._all(
            "SELECT id, business_id, bill_id, tx_hash, created_at, checked FROM anchors WHERE business_id=? ORDER BY created_at",
            (business_id,),
        )

    def checked_anchor_heads(self, business_id: str) -> set[str]:
        """Entry hashes of activity for bills this company has checked on Lightchain."""
        rows = self._all(
            """SELECT activity.entry_hash AS entry_hash
               FROM anchors
               JOIN activity
                 ON activity.business_id = anchors.business_id
                AND activity.target = anchors.bill_id
               WHERE anchors.business_id=? AND anchors.checked=1""",
            (business_id,),
        )
        return {str(row["entry_hash"]) for row in rows if row["entry_hash"]}

    def add_security_alert(self, business_id, severity, rule, message, wallet, vendor_id: str = "", bill_ids: str = "") -> str:
        aid = uuid.uuid4().hex
        with self.lock:
            self.conn.execute(
                """INSERT INTO security_alerts(id, business_id, ts, severity, rule, message, status, wallet, vendor_id, bill_ids)
                   VALUES(?,?,?,?,?,?, 'open', ?, ?, ?)""",
                (aid, business_id, now_iso(), severity, rule, message, wallet, vendor_id or "", bill_ids or ""),
            )
            self.conn.commit()
        return aid

    def security_alerts(self, business_id: str):
        return self._all(
            "SELECT * FROM security_alerts WHERE business_id=? ORDER BY ts DESC",
            (business_id,),
        )

    def security_alerts_page(self, business_id: str, after: str = "", limit: int = 200):
        """Newest first. `after` is the last id already shown."""
        size = max(1, min(int(limit or 200), 200))
        if after:
            anchor = self._one(
                "SELECT ts, id FROM security_alerts WHERE business_id=? AND id=?",
                (business_id, after),
            )
            if not anchor:
                found = []
            else:
                found = self._all(
                    """SELECT * FROM security_alerts WHERE business_id=?
                       AND (ts < ? OR (ts = ? AND id < ?))
                       ORDER BY ts DESC, id DESC LIMIT ?""",
                    (business_id, anchor["ts"], anchor["ts"], anchor["id"], size + 1),
                )
        else:
            found = self._all(
                """SELECT * FROM security_alerts WHERE business_id=?
                   ORDER BY ts DESC, id DESC LIMIT ?""",
                (business_id, size + 1),
            )
        more = len(found) > size
        page = found[:size]
        cursor = str(page[-1]["id"]) if more and page else ""
        return page, cursor

    def security_alert(self, business_id: str, alert_id: str):
        return self._one(
            "SELECT * FROM security_alerts WHERE business_id=? AND id=?",
            (business_id, alert_id),
        )

    def vendor_pay(self, business_id: str, vendor_id: str):
        row = self._one(
            "SELECT fingerprint, pending FROM vendor_pay WHERE business_id=? AND vendor_id=?",
            (business_id, vendor_id),
        )
        return dict(row) if row else None

    def site_checks(self, business_id: str, vendor_id: str) -> list[str]:
        rows = self._all(
            """SELECT check_key FROM vendor_site_checks
               WHERE business_id=? AND vendor_id=? ORDER BY check_key""",
            (business_id, str(vendor_id or "")),
        )
        return [str(row["check_key"]) for row in rows]

    def ensure_practice_pages(self, business_id: str) -> None:
        import sitedraft

        with self.lock:
            row = self.conn.execute(
                "SELECT COUNT(*) AS n FROM practice_pages WHERE business_id=?",
                (business_id,),
            ).fetchone()
            if int(row["n"] or 0):
                return
            for path, title, page in sitedraft.SEED:
                self.conn.execute(
                    """INSERT INTO practice_pages(business_id, path, title, html, rev, prior_html, born)
                       VALUES(?,?,?,?,1,'',0)""",
                    (business_id, path, title, page),
                )
            self.conn.commit()

    def practice_page_list(self, business_id: str) -> list[dict]:
        self.ensure_practice_pages(business_id)
        rows = self._all(
            """SELECT path, title, rev, stamp FROM practice_pages
               WHERE business_id=? ORDER BY path""",
            (business_id,),
        )
        return [
            {"path": row["path"], "title": row["title"], "rev": int(row["rev"]), "stamp": str(row["stamp"] or "")}
            for row in rows
        ]

    def practice_pages_full(self, business_id: str) -> list[dict]:
        self.ensure_practice_pages(business_id)
        rows = self._all(
            """SELECT path, title, html, stamp FROM practice_pages
               WHERE business_id=? ORDER BY path""",
            (business_id,),
        )
        return [
            {
                "path": row["path"],
                "title": row["title"],
                "html": row["html"],
                "stamp": str(row["stamp"] or ""),
            }
            for row in rows
        ]

    def practice_page(self, business_id: str, path: str):
        self.ensure_practice_pages(business_id)
        row = self._one(
            """SELECT path, title, html, rev, prior_html, born, stamp
               FROM practice_pages WHERE business_id=? AND path=?""",
            (business_id, path),
        )
        return dict(row) if row else None

    def write_practice_page(self, business_id: str, path: str, page: str, expected_rev: int) -> int | None:
        with self.lock:
            row = self.conn.execute(
                "SELECT rev, html FROM practice_pages WHERE business_id=? AND path=?",
                (business_id, path),
            ).fetchone()
            if not row or int(row["rev"]) != int(expected_rev):
                return None
            new_rev = int(row["rev"]) + 1
            cur = self.conn.execute(
                """UPDATE practice_pages SET html=?, rev=?, prior_html=?
                   WHERE business_id=? AND path=? AND rev=?""",
                (page, new_rev, row["html"], business_id, path, int(expected_rev)),
            )
            self.conn.commit()
            if cur.rowcount != 1:
                return None
            return new_rev

    def insert_practice_page(self, business_id: str, path: str, title: str, page: str) -> int | None:
        with self.lock:
            exists = self.conn.execute(
                "SELECT 1 AS n FROM practice_pages WHERE business_id=? AND path=?",
                (business_id, path),
            ).fetchone()
            if exists:
                return None
            self.conn.execute(
                """INSERT INTO practice_pages(business_id, path, title, html, rev, prior_html, born)
                   VALUES(?,?,?,?,1,'',1)""",
                (business_id, path, title, page),
            )
            self.conn.commit()
            return 1

    def undo_practice_page(self, business_id: str, path: str, published_rev: int) -> str:
        with self.lock:
            row = self.conn.execute(
                """SELECT rev, prior_html, born FROM practice_pages
                   WHERE business_id=? AND path=?""",
                (business_id, path),
            ).fetchone()
            if not row or int(row["rev"]) != int(published_rev):
                return "changed"
            prior = str(row["prior_html"] or "")
            if int(row["born"]) == 1 and prior == "" and int(row["rev"]) == 1:
                cur = self.conn.execute(
                    "DELETE FROM practice_pages WHERE business_id=? AND path=? AND rev=?",
                    (business_id, path, int(published_rev)),
                )
                self.conn.commit()
                return "ok" if cur.rowcount == 1 else "changed"
            if not prior:
                return "changed"
            new_rev = int(row["rev"]) + 1
            cur = self.conn.execute(
                """UPDATE practice_pages SET html=?, rev=?, prior_html=''
                   WHERE business_id=? AND path=? AND rev=?""",
                (prior, new_rev, business_id, path, int(published_rev)),
            )
            self.conn.commit()
            return "ok" if cur.rowcount == 1 else "changed"

    def post_state(self, business_id: str, key: str) -> str:
        """The saved state of one draft, or empty when this company has no row."""
        with self.lock:
            row = self.conn.execute(
                "SELECT state FROM post_once WHERE business_id=? AND draft_key=?",
                (business_id, key),
            ).fetchone()
        return str(row["state"]) if row else ""

    def begin_post(self, business_id: str, key: str, place: str) -> str:
        """Take the one row for this draft. A second take never sends again."""
        with self.lock:
            try:
                self.conn.execute(
                    """INSERT INTO post_once(business_id, draft_key, place, state)
                       VALUES(?,?,?,'sending')""",
                    (business_id, key, place),
                )
                self.conn.commit()
                return "took"
            except sqlite3.IntegrityError:
                self.conn.rollback()
            row = self.conn.execute(
                "SELECT state FROM post_once WHERE business_id=? AND draft_key=?",
                (business_id, key),
            ).fetchone()
            state = str(row["state"]) if row else "sent"
            if state == "sending":
                self.conn.execute(
                    """UPDATE post_once SET state='unknown'
                       WHERE business_id=? AND draft_key=? AND state='sending'""",
                    (business_id, key),
                )
                self.conn.commit()
                return "unknown"
            return state

    def finish_post(self, business_id: str, key: str, state: str) -> None:
        if state not in {"sent", "refused", "unknown"}:
            return
        with self.lock:
            self.conn.execute(
                "UPDATE post_once SET state=? WHERE business_id=? AND draft_key=?",
                (state, business_id, key),
            )
            self.conn.commit()

    def add_practice_post(self, business_id: str, key: str, place: str, text: str) -> bool:
        with self.lock:
            try:
                self.conn.execute(
                    """INSERT INTO practice_posts(business_id, post_key, place, body)
                       VALUES(?,?,?,?)""",
                    (business_id, key, place, text),
                )
                self.conn.commit()
                return True
            except sqlite3.IntegrityError:
                self.conn.rollback()
                return False

    def practice_post(self, business_id: str, key: str):
        row = self._one(
            """SELECT post_key, place, body, stamp FROM practice_posts
               WHERE business_id=? AND post_key=?""",
            (business_id, key),
        )
        return dict(row) if row else None

    def practice_post_list(self, business_id: str) -> list[dict]:
        rows = self._all(
            """SELECT place, body, stamp FROM practice_posts
               WHERE business_id=? ORDER BY rowid DESC LIMIT 20""",
            (business_id,),
        )
        return [
            {"place": row["place"], "text": row["body"], "stamp": str(row["stamp"] or "")}
            for row in rows
        ]

    def ensure_practice_stock(self, business_id: str) -> dict:
        import practicestock

        with self.lock:
            row = self.conn.execute(
                "SELECT stamp, body FROM practice_stock WHERE business_id=?",
                (business_id,),
            ).fetchone()
            if not row:
                self.conn.execute(
                    "INSERT INTO practice_stock(business_id, stamp, body) VALUES(?,?,?)",
                    (business_id, practicestock.STAMP, practicestock.BODY),
                )
                self.conn.commit()
                row = self.conn.execute(
                    "SELECT stamp, body FROM practice_stock WHERE business_id=?",
                    (business_id,),
                ).fetchone()
            return {"stamp": str(row["stamp"] or ""), "body": str(row["body"] or "")}

    def begin_meeting(self, business_id: str, key: str) -> tuple[str, str]:
        """One open meeting per company. A second tap returns the meeting already open."""
        token = str(key or "")
        if len(token) != 64:
            return "bad", ""
        with self.lock:
            row = self.conn.execute(
                "SELECT meeting_key, state FROM meeting_open WHERE business_id=?",
                (business_id,),
            ).fetchone()
            if row and str(row["state"]) == "open":
                current = str(row["meeting_key"])
                if current == token:
                    return "same", current
                return "open", current
            self.conn.execute(
                """INSERT INTO meeting_open(business_id, meeting_key, state)
                   VALUES(?,?, 'open')
                   ON CONFLICT(business_id) DO UPDATE SET meeting_key=excluded.meeting_key, state='open'""",
                (business_id, token),
            )
            self.conn.commit()
            return "took", token

    def finish_meeting(self, business_id: str, key: str) -> None:
        with self.lock:
            self.conn.execute(
                """UPDATE meeting_open SET state='saved'
                   WHERE business_id=? AND meeting_key=? AND state='open'""",
                (business_id, key),
            )
            self.conn.commit()

    def add_site_check(self, business_id: str, vendor_id: str, check_key: str) -> None:
        vendor = str(vendor_id or "").strip()[:80]
        key = " ".join(str(check_key or "").split())[:80]
        if not vendor or not key:
            return
        with self.lock:
            self.conn.execute(
                """INSERT INTO vendor_site_checks(business_id, vendor_id, check_key)
                   VALUES(?,?,?)
                   ON CONFLICT(business_id, vendor_id, check_key) DO NOTHING""",
                (business_id, vendor, key),
            )
            self.conn.commit()

    def save_vendor_pay(self, business_id: str, vendor_id: str, fingerprint: str, pending: str) -> None:
        with self.lock:
            self.conn.execute(
                """INSERT INTO vendor_pay(business_id, vendor_id, fingerprint, pending)
                   VALUES(?,?,?,?)
                   ON CONFLICT(business_id, vendor_id) DO UPDATE SET
                     fingerprint=excluded.fingerprint, pending=excluded.pending""",
                (business_id, vendor_id, fingerprint, pending),
            )
            self.conn.commit()

    def reserve_demo_job(self, day: str, wallet: str, daily_cap: int, wallet_cap: int) -> str:
        wallet = wallet.lower()
        with self.lock:
            total = self._one("SELECT COALESCE(SUM(n), 0) AS n FROM demo_jobs WHERE day=?", (day,))
            mine = self._one("SELECT n FROM demo_jobs WHERE day=? AND wallet=?", (day, wallet))
            used_all = int(total["n"]) if total else 0
            used_me = int(mine["n"]) if mine else 0
            if used_all >= daily_cap:
                return "daily"
            if used_me >= wallet_cap:
                return "wallet"
            if mine:
                self.conn.execute("UPDATE demo_jobs SET n = n + 1 WHERE day=? AND wallet=?", (day, wallet))
            else:
                self.conn.execute("INSERT INTO demo_jobs(day, wallet, n) VALUES(?,?,1)", (day, wallet))
            self.conn.commit()
        return ""

    _COUNT_TABLES = {"demo_form_runs", "demo_summary_runs", "demo_ask_runs"}

    def reserve_wallet_count(self, table: str, day: str, wallet: str, cap: int) -> bool:
        if table not in self._COUNT_TABLES:
            raise ValueError("Unknown column")
        wallet = wallet.lower()
        with self.lock:
            # Table name is the count-table allowlist. Values are bound.
            mine = self._one(f"SELECT n FROM {table} WHERE day=? AND wallet=?", (day, wallet))  # nosec B608  # noqa: S608  # the name is a fixed identifier or an allowlist; values are bound
            used = int(mine["n"]) if mine else 0
            if used >= cap:
                return False
            if mine:
                self.conn.execute(
                    f"UPDATE {table} SET n = n + 1 WHERE day=? AND wallet=?",  # nosec B608  # noqa: S608  # the name is a fixed identifier or an allowlist; values are bound
                    (day, wallet),
                )
            else:
                self.conn.execute(
                    f"INSERT INTO {table}(day, wallet, n) VALUES(?,?,1)",  # nosec B608
                    (day, wallet),
                )
            self.conn.commit()
        return True

    _LCAI_TABLES = {"demo_lcai", "tester_lcai"}
    _SETTING_KEYS = {
        "public_job_cap", "public_ask_cap", "public_lcai_cap",
        "tester_job_cap", "tester_lcai_cap", "tester_seeded",
        "sign_host", "sign_host_pending",
    }

    def _lcai_table(self, table: str) -> str:
        if table not in self._LCAI_TABLES:
            raise ValueError("Unknown column")
        return table

    def lcai_snapshot(self, day: str, table: str = "demo_lcai") -> tuple[int, int]:
        table = self._lcai_table(table)
        row = self._one(f"SELECT milli, jobs FROM {table} WHERE day=?", (day,))  # nosec B608  # noqa: S608  # the name is a fixed identifier or an allowlist; values are bound
        if not row:
            return 0, 0
        return int(row["milli"]), int(row["jobs"])

    def reserve_lcai(self, day: str, milli: int, cap_milli: int, table: str = "demo_lcai") -> bool:
        table = self._lcai_table(table)
        milli = int(milli)
        if milli < 0:
            return False
        with self.lock:
            row = self._one(f"SELECT milli, jobs FROM {table} WHERE day=?", (day,))  # nosec B608  # noqa: S608  # the name is a fixed identifier or an allowlist; values are bound
            used = int(row["milli"]) if row else 0
            jobs = int(row["jobs"]) if row else 0
            if used + milli > cap_milli:
                return False
            if row:
                self.conn.execute(
                    f"UPDATE {table} SET milli=?, jobs=? WHERE day=?",  # nosec B608  # noqa: S608  # the name is a fixed identifier or an allowlist; values are bound
                    (used + milli, jobs + 1, day),
                )
            else:
                self.conn.execute(
                    f"INSERT INTO {table}(day, milli, jobs) VALUES(?,?,?)",  # nosec B608
                    (day, milli, 1),
                )
            self.conn.commit()
        return True

    def adjust_lcai(self, day: str, delta_milli: int, table: str = "demo_lcai") -> None:
        table = self._lcai_table(table)
        with self.lock:
            row = self._one(f"SELECT milli FROM {table} WHERE day=?", (day,))  # nosec B608  # noqa: S608  # the name is a fixed identifier or an allowlist; values are bound
            if not row:
                return
            updated = max(0, int(row["milli"]) + int(delta_milli))
            self.conn.execute(f"UPDATE {table} SET milli=? WHERE day=?", (updated, day))  # nosec B608  # noqa: S608  # the name is a fixed identifier or an allowlist; values are bound
            self.conn.commit()

    def add_lcai(self, day: str, milli: int, table: str = "demo_lcai") -> None:
        """Add spent LCAI for today. This does not enforce a cap."""
        table = self._lcai_table(table)
        milli = int(milli)
        if milli <= 0:
            return
        with self.lock:
            row = self._one(f"SELECT milli, jobs FROM {table} WHERE day=?", (day,))  # nosec B608  # noqa: S608  # the name is a fixed identifier or an allowlist; values are bound
            if row:
                self.conn.execute(
                    f"UPDATE {table} SET milli=?, jobs=? WHERE day=?",  # nosec B608  # noqa: S608  # the name is a fixed identifier or an allowlist; values are bound
                    (int(row["milli"]) + milli, int(row["jobs"]) + 1, day),
                )
            else:
                self.conn.execute(
                    f"INSERT INTO {table}(day, milli, jobs) VALUES(?,?,?)",  # nosec B608
                    (day, milli, 1),
                )
            self.conn.commit()

    def release_lcai(self, day: str, milli: int, table: str = "demo_lcai") -> None:
        table = self._lcai_table(table)
        with self.lock:
            row = self._one(f"SELECT milli, jobs FROM {table} WHERE day=?", (day,))  # nosec B608  # noqa: S608  # the name is a fixed identifier or an allowlist; values are bound
            if not row:
                return
            updated = max(0, int(row["milli"]) - int(milli))
            jobs = max(0, int(row["jobs"]) - 1)
            self.conn.execute(
                f"UPDATE {table} SET milli=?, jobs=? WHERE day=?",  # nosec B608  # noqa: S608  # the name is a fixed identifier or an allowlist; values are bound
                (updated, jobs, day),
            )
            self.conn.commit()

    def get_setting(self, key: str):
        if key not in self._SETTING_KEYS:
            raise ValueError("Unknown setting")
        row = self._one("SELECT value FROM app_settings WHERE key=?", (key,))
        if not row:
            return None
        return str(row["value"])

    def set_setting(self, key: str, value: str) -> None:
        if key not in self._SETTING_KEYS:
            raise ValueError("Unknown setting")
        with self.lock:
            self.conn.execute(
                """INSERT INTO app_settings(key, value) VALUES(?, ?)
                   ON CONFLICT(key) DO UPDATE SET value=excluded.value""",
                (key, str(value)),
            )
            self.conn.commit()

    def seed_testers(self, wallets: list[str]) -> None:
        """Copy the env list once. Later removals stay removed."""
        with self.lock:
            row = self._one("SELECT value FROM app_settings WHERE key=?", ("tester_seeded",))
            if row:
                return
            for wallet in wallets:
                self.conn.execute(
                    "INSERT OR IGNORE INTO tester_wallets(wallet) VALUES(?)",
                    (wallet.lower(),),
                )
            self.conn.execute(
                "INSERT INTO app_settings(key, value) VALUES('tester_seeded', '1')",
            )
            self.conn.commit()

    def is_tester(self, wallet: str) -> bool:
        row = self._one("SELECT wallet FROM tester_wallets WHERE wallet=?", (wallet.lower(),))
        return bool(row)

    def tester_wallets(self) -> list[str]:
        return [row["wallet"] for row in self._all("SELECT wallet FROM tester_wallets ORDER BY wallet")]

    def add_tester(self, wallet: str) -> bool:
        wallet = wallet.lower()
        with self.lock:
            cur = self.conn.execute("INSERT OR IGNORE INTO tester_wallets(wallet) VALUES(?)", (wallet,))
            self.conn.commit()
            return cur.rowcount == 1

    def remove_tester(self, wallet: str) -> bool:
        wallet = wallet.lower()
        with self.lock:
            cur = self.conn.execute("DELETE FROM tester_wallets WHERE wallet=?", (wallet,))
            self.conn.commit()
            return cur.rowcount == 1

    def reserve_tester_job(self, day: str, wallet: str, daily_cap: int) -> str:
        wallet = wallet.lower()
        with self.lock:
            total = self._one("SELECT COALESCE(SUM(n), 0) AS n FROM tester_jobs WHERE day=?", (day,))
            used = int(total["n"]) if total else 0
            if used >= int(daily_cap):
                return "daily"
            mine = self._one("SELECT n FROM tester_jobs WHERE day=? AND wallet=?", (day, wallet))
            if mine:
                self.conn.execute("UPDATE tester_jobs SET n = n + 1 WHERE day=? AND wallet=?", (day, wallet))
            else:
                self.conn.execute("INSERT INTO tester_jobs(day, wallet, n) VALUES(?,?,1)", (day, wallet))
            self.conn.commit()
        return ""

    def release_tester_job(self, day: str, wallet: str) -> None:
        wallet = wallet.lower()
        with self.lock:
            self.conn.execute(
                "UPDATE tester_jobs SET n = n - 1 WHERE day=? AND wallet=? AND n > 0",
                (day, wallet),
            )
            self.conn.commit()

    def _count_write(self, table: str, day: str, wallet: str, row) -> None:
        if table not in self._COUNT_TABLES:
            raise ValueError("Unknown column")
        if row:
            self.conn.execute(
                f"UPDATE {table} SET n = n + 1 WHERE day=? AND wallet=?",  # nosec B608  # noqa: S608  # the name is a fixed identifier or an allowlist; values are bound
                (day, wallet),
            )
        else:
            self.conn.execute(
                f"INSERT INTO {table}(day, wallet, n) VALUES(?,?,1)",  # nosec B608
                (day, wallet),
            )

    def _job_write(self, table: str, day: str, wallet: str, row) -> None:
        if table not in {"demo_jobs", "tester_jobs"}:
            raise ValueError("Unknown column")
        if row:
            self.conn.execute(
                f"UPDATE {table} SET n = n + 1 WHERE day=? AND wallet=?",  # nosec B608  # noqa: S608  # the name is a fixed identifier or an allowlist; values are bound
                (day, wallet),
            )
        else:
            self.conn.execute(
                f"INSERT INTO {table}(day, wallet, n) VALUES(?,?,1)",  # nosec B608
                (day, wallet),
            )

    def _job_take(self, day: str, wallet: str, daily_cap: int, wallet_cap: int) -> str:
        total = self._one("SELECT COALESCE(SUM(n), 0) AS n FROM demo_jobs WHERE day=?", (day,))
        mine = self._one("SELECT n FROM demo_jobs WHERE day=? AND wallet=?", (day, wallet))
        if (int(total["n"]) if total else 0) >= daily_cap:
            return "daily"
        if (int(mine["n"]) if mine else 0) >= wallet_cap:
            return "wallet"
        self._job_write("demo_jobs", day, wallet, mine)
        return ""

    def take_calendar_fetch(self, wallet: str, ip: str, wallet_cap: int, ip_cap: int, window_s: int) -> str:
        """Old fixed window. The calendar route counts through limits.Buckets."""
        wallet = (wallet or "").lower()
        window = int(time.time() // int(window_s))
        with self.lock:
            try:
                if self._fetch_slot(window, "w:" + wallet, int(wallet_cap)):
                    self.conn.rollback()
                    return "wallet"
                if ip and self._fetch_slot(window, "i:" + ip, int(ip_cap)):
                    self.conn.rollback()
                    return "ip"
                self.conn.execute("DELETE FROM calendar_fetches WHERE window < ?", (window - 2,))
                self.conn.commit()
                return ""
            except Exception:
                self.conn.rollback()
                raise

    def _fetch_slot(self, window: int, bucket: str, cap: int) -> str:
        row = self._one("SELECT n FROM calendar_fetches WHERE window=? AND bucket=?", (window, bucket))
        used = int(row["n"]) if row else 0
        if used >= int(cap):
            return "full"
        if row:
            self.conn.execute(
                "UPDATE calendar_fetches SET n = n + 1 WHERE window=? AND bucket=?",
                (window, bucket),
            )
        else:
            self.conn.execute(
                "INSERT INTO calendar_fetches(window, bucket, n) VALUES(?,?,1)",
                (window, bucket),
            )
        return ""

    def _ip_take(self, day: str, ip: str, cap: int) -> str:
        """One public job for this network. Empty ip or a cap of zero is not counted."""
        if not ip or int(cap) <= 0:
            return ""
        row = self._one("SELECT n FROM demo_ip_jobs WHERE day=? AND ip=?", (day, ip))
        used = int(row["n"]) if row else 0
        if used >= int(cap):
            return "ip"
        if row:
            self.conn.execute("UPDATE demo_ip_jobs SET n = n + 1 WHERE day=? AND ip=?", (day, ip))
        else:
            self.conn.execute("INSERT INTO demo_ip_jobs(day, ip, n) VALUES(?,?,1)", (day, ip))
        return ""

    def _pay_test_room(self, day: str, wallet: str, cap: int) -> str:
        """The pay-test allowance. It is the same for every wallet, and it does not write yet."""
        mine = self._one("SELECT n FROM demo_pay_tests WHERE day=? AND wallet=?", (day, wallet))
        if (int(mine["n"]) if mine else 0) >= int(cap):
            return "pay_test"
        return ""

    def _pay_test_write(self, day: str, wallet: str) -> None:
        row = self._one("SELECT n FROM demo_pay_tests WHERE day=? AND wallet=?", (day, wallet))
        if row:
            self.conn.execute("UPDATE demo_pay_tests SET n = n + 1 WHERE day=? AND wallet=?", (day, wallet))
        else:
            self.conn.execute("INSERT INTO demo_pay_tests(day, wallet, n) VALUES(?,?,1)", (day, wallet))

    def _reserve_body(self, day: str, wallet: str, kind: str, budget: str, caps: dict, ip: str = "") -> str:
        """One counted use. The caller holds the lock. A refusal is not committed here."""
        if budget == "public":
            ip_reason = self._ip_take(day, ip, int(caps.get("ip_job") or 0))
            if ip_reason:
                return ip_reason
        if budget == "partner" or kind == "read":
            row = self._one(
                "SELECT n FROM partner_reads WHERE day=? AND partner_id=?",
                (day, wallet),
            )
            used = int(row["n"]) if row else 0
            if used >= int(caps["partner_read"]):
                reason = "partner"
            elif row:
                self.conn.execute(
                    "UPDATE partner_reads SET n = n + 1 WHERE day=? AND partner_id=?",
                    (day, wallet),
                )
                reason = ""
            else:
                self.conn.execute(
                    "INSERT INTO partner_reads(day, partner_id, n) VALUES(?,?,1)",
                    (day, wallet),
                )
                reason = ""
        elif budget == "tester":
            if kind == "pay_test":
                reason = self._pay_test_room(day, wallet, int(caps["pay_test"]))
                if not reason:
                    total = self._one("SELECT COALESCE(SUM(n), 0) AS n FROM tester_jobs WHERE day=?", (day,))
                    if (int(total["n"]) if total else 0) >= int(caps["tester_job"]):
                        reason = "daily"
                    else:
                        mine = self._one("SELECT n FROM tester_jobs WHERE day=? AND wallet=?", (day, wallet))
                        self._job_write("tester_jobs", day, wallet, mine)
                        self._pay_test_write(day, wallet)
                        reason = ""
            else:
                total = self._one("SELECT COALESCE(SUM(n), 0) AS n FROM tester_jobs WHERE day=?", (day,))
                if (int(total["n"]) if total else 0) >= int(caps["tester_job"]):
                    reason = "daily"
                else:
                    mine = self._one("SELECT n FROM tester_jobs WHERE day=? AND wallet=?", (day, wallet))
                    self._job_write("tester_jobs", day, wallet, mine)
                    reason = ""
        elif kind == "ask":
            ask_row = self._one("SELECT n FROM demo_ask_runs WHERE day=? AND wallet=?", (day, wallet))
            if (int(ask_row["n"]) if ask_row else 0) >= int(caps["public_ask"]):
                reason = "ask"
            else:
                reason = self._job_take(day, wallet, int(caps["public_job"]), int(caps["public_job"]))
                if not reason:
                    self._count_write("demo_ask_runs", day, wallet, ask_row)
        elif kind == "office":
            reason = self._job_take(day, wallet, int(caps["public_job"]), int(caps["runs"]))
        elif kind == "summary":
            row = self._one("SELECT n FROM demo_summary_runs WHERE day=? AND wallet=?", (day, wallet))
            if (int(row["n"]) if row else 0) >= int(caps["summary"]):
                reason = "summary"
            else:
                reason = self._job_take(day, wallet, int(caps["public_job"]), int(caps["public_job"]))
                if not reason:
                    self._count_write("demo_summary_runs", day, wallet, row)
        elif kind == "form":
            row = self._one("SELECT n FROM demo_form_runs WHERE day=? AND wallet=?", (day, wallet))
            if (int(row["n"]) if row else 0) >= int(caps["form"]):
                reason = "form"
            else:
                reason = self._job_take(day, wallet, int(caps["public_job"]), int(caps["public_job"]))
                if not reason:
                    self._count_write("demo_form_runs", day, wallet, row)
        elif kind == "pay":
            mine = self._one("SELECT n FROM demo_pay_runs WHERE day=? AND wallet=?", (day, wallet))
            if (int(mine["n"]) if mine else 0) >= int(caps["pay"]):
                reason = "wallet"
            else:
                reason = self._job_take(day, wallet, int(caps["public_job"]), int(caps["public_job"]))
                if not reason:
                    self._job_write_pay(day, wallet, mine)
        elif kind == "pay_test":
            reason = self._pay_test_room(day, wallet, int(caps["pay_test"]))
            if not reason:
                reason = self._job_take(day, wallet, int(caps["public_job"]), int(caps["public_job"]))
                if not reason:
                    self._pay_test_write(day, wallet)
        elif kind in ("model", "key"):
            reason = self._job_take(day, wallet, int(caps["public_job"]), int(caps["runs"]))
        else:
            raise ValueError("Unknown budget kind")
        return reason

    def reserve_counted(self, day: str, wallet: str, kind: str, budget: str, caps: dict, ip: str = "") -> str:
        """Take the slots for one AI use in one lock. A refusal writes nothing."""
        return self.reserve_span(day, wallet, kind, budget, caps, ip, 1)

    def reserve_span(self, day: str, wallet: str, kind: str, budget: str, caps: dict, ip: str = "", count: int = 1) -> str:
        """Take this many uses of one kind, or write nothing."""
        wallet = (wallet or "").lower()
        count = int(count)
        if count < 1:
            raise ValueError("count")
        with self.lock:
            try:
                for _ in range(count):
                    reason = self._reserve_body(day, wallet, kind, budget, caps, ip)
                    if reason:
                        self.conn.rollback()
                        return reason
                self.conn.commit()
                return ""
            except Exception:
                self.conn.rollback()
                raise

    def _job_write_pay(self, day: str, wallet: str, row) -> None:
        if row:
            self.conn.execute("UPDATE demo_pay_runs SET n = n + 1 WHERE day=? AND wallet=?", (day, wallet))
        else:
            self.conn.execute("INSERT INTO demo_pay_runs(day, wallet, n) VALUES(?,?,1)", (day, wallet))

    def _release_rows(self, day: str, wallet: str, kind: str, budget: str, ip: str = "") -> None:
        wallet = (wallet or "").lower()
        if not day:
            return
        if budget == "partner" or kind == "read":
            self.conn.execute(
                "UPDATE partner_reads SET n = n - 1 WHERE day=? AND partner_id=? AND n > 0",
                (day, wallet),
            )
            return
        if budget == "tester":
            self.conn.execute(
                "UPDATE tester_jobs SET n = n - 1 WHERE day=? AND wallet=? AND n > 0",
                (day, wallet),
            )
            if kind == "pay_test":
                self.conn.execute(
                    "UPDATE demo_pay_tests SET n = n - 1 WHERE day=? AND wallet=? AND n > 0",
                    (day, wallet),
                )
            return
        if kind == "ask":
            self.conn.execute(
                "UPDATE demo_ask_runs SET n = n - 1 WHERE day=? AND wallet=? AND n > 0",
                (day, wallet),
            )
            self.conn.execute(
                "UPDATE demo_jobs SET n = n - 1 WHERE day=? AND wallet=? AND n > 0",
                (day, wallet),
            )
        elif kind in ("office", "model", "key"):
            self.conn.execute(
                "UPDATE demo_jobs SET n = n - 1 WHERE day=? AND wallet=? AND n > 0",
                (day, wallet),
            )
        elif kind == "summary":
            self.conn.execute(
                "UPDATE demo_summary_runs SET n = n - 1 WHERE day=? AND wallet=? AND n > 0",
                (day, wallet),
            )
            self.conn.execute(
                "UPDATE demo_jobs SET n = n - 1 WHERE day=? AND wallet=? AND n > 0",
                (day, wallet),
            )
        elif kind == "form":
            self.conn.execute(
                "UPDATE demo_form_runs SET n = n - 1 WHERE day=? AND wallet=? AND n > 0",
                (day, wallet),
            )
            self.conn.execute(
                "UPDATE demo_jobs SET n = n - 1 WHERE day=? AND wallet=? AND n > 0",
                (day, wallet),
            )
        elif kind == "pay":
            self.conn.execute(
                "UPDATE demo_pay_runs SET n = n - 1 WHERE day=? AND wallet=? AND n > 0",
                (day, wallet),
            )
            self.conn.execute(
                "UPDATE demo_jobs SET n = n - 1 WHERE day=? AND wallet=? AND n > 0",
                (day, wallet),
            )
        elif kind == "pay_test":
            self.conn.execute(
                "UPDATE demo_pay_tests SET n = n - 1 WHERE day=? AND wallet=? AND n > 0",
                (day, wallet),
            )
            self.conn.execute(
                "UPDATE demo_jobs SET n = n - 1 WHERE day=? AND wallet=? AND n > 0",
                (day, wallet),
            )
        if ip and budget == "public":
            self.conn.execute(
                "UPDATE demo_ip_jobs SET n = n - 1 WHERE day=? AND ip=? AND n > 0",
                (day, ip),
            )

    def release_counted(self, day: str, wallet: str, kind: str, budget: str, ip: str = "") -> None:
        with self.lock:
            self._release_rows(day, wallet, kind, budget, ip)
            self.conn.commit()

    def release_open_ai_jobs(self) -> None:
        """A restart fails every queued or running job. A counted slot is given back. Spent LCAI stays spent."""
        with self.lock:
            rows = self.conn.execute(
                """SELECT id, quota_day, quota_wallet, quota_kind, quota_budget, quota_open, quota_ip
                   FROM ai_jobs WHERE status IN ('queued', 'running')"""
            ).fetchall()
            stamp = now_iso()
            payload = json.dumps({
                "ok": False,
                "text": "Interrupted. Nothing was answered.",
                "delivered": False,
                "interrupted": True,
            })
            for row in rows:
                if int(row["quota_open"] or 0):
                    self._release_rows(
                        row["quota_day"], row["quota_wallet"], row["quota_kind"], row["quota_budget"],
                        str(row["quota_ip"] or ""),
                    )
                self.conn.execute(
                    """UPDATE ai_jobs SET status='failed', quota_open=0, result_json=?, finished_at=?
                       WHERE id=?""",
                    (payload, stamp, row["id"]),
                )
            self.conn.commit()

    def take_usdot_day(self, day: str, cap: int) -> bool:
        """One live carrier lookup for this day. A full day writes nothing."""
        with self.lock:
            row = self._one("SELECT n FROM usdot_days WHERE day=?", (day,))
            used = int(row["n"]) if row else 0
            if used >= int(cap):
                return False
            if row:
                self.conn.execute("UPDATE usdot_days SET n = n + 1 WHERE day=?", (day,))
            else:
                self.conn.execute("INSERT INTO usdot_days(day, n) VALUES(?,1)", (day,))
            self.conn.commit()
            return True

    def job_total(self, day: str, table: str = "demo_jobs") -> int:
        if table not in {"demo_jobs", "tester_jobs"}:
            raise ValueError("Unknown column")
        row = self._one(f"SELECT COALESCE(SUM(n), 0) AS n FROM {table} WHERE day=?", (day,))  # nosec B608  # noqa: S608  # the name is a fixed identifier or an allowlist; values are bound
        return int(row["n"]) if row else 0

    def ask_total(self, day: str, wallet: str) -> int:
        row = self._one("SELECT n FROM demo_ask_runs WHERE day=? AND wallet=?", (day, wallet.lower()))
        return int(row["n"]) if row else 0

    _ALERT_FIELDS = {"status", "snooze_until"}
    _BUSINESS_FIELDS = {
        "spending_limit_cents", "anchor_on", "anchor_wallet", "approver_limit_cents", "two_approval_cents",
        "menu_json", "briefing_on", "briefing_time", "briefing_days", "briefing_tz",
        "briefing_summary", "report_take", "rules_json", "unlocked_json", "briefing_last",
        "model_pay", "model_read", "model_review", "model_chat", "setup_json",
        "model_checks_json", "ai_budget_milli", "display_name", "rekey_due",
    }

    def _assignments(self, fields: dict, allowed: set[str]) -> str:
        unknown = [key for key in fields if key not in allowed]
        if unknown:
            raise ValueError("Unknown column")
        return ", ".join(f"{key}=?" for key in fields)

    def update_security_alert(self, business_id, alert_id, **fields):
        cols = self._assignments(fields, self._ALERT_FIELDS)
        if not cols:
            return
        with self.lock:
            # Column names are the alerts allowlist. Values are bound.
            self.conn.execute(
                f"UPDATE security_alerts SET {cols} WHERE id=? AND business_id=?",  # nosec B608  # noqa: S608  # the name is a fixed identifier or an allowlist; values are bound
                (*fields.values(), alert_id, business_id),
            )
            self.conn.commit()

    def update_business(self, business_id, **fields):
        cols = self._assignments(fields, self._BUSINESS_FIELDS)
        if not cols:
            return
        with self.lock:
            # Column names are the businesses allowlist. Values are bound.
            self.conn.execute(
                f"UPDATE businesses SET {cols} WHERE id=?",  # nosec B608  # noqa: S608  # the name is a fixed identifier or an allowlist; values are bound
                (*fields.values(), business_id),
            )
            self.conn.commit()

    def save_push(self, business_id, wallet, endpoint, p256dh, auth) -> str:
        with self.lock:
            row = self.conn.execute(
                "SELECT id FROM push_subs WHERE endpoint=?", (endpoint,),
            ).fetchone()
            if row:
                sid = row["id"]
                self.conn.execute(
                    """UPDATE push_subs
                       SET business_id=?, wallet=?, p256dh=?, auth=?, fails=0
                       WHERE id=?""",
                    (business_id, wallet, p256dh, auth, sid),
                )
            else:
                sid = uuid.uuid4().hex
                self.conn.execute(
                    """INSERT INTO push_subs(id, business_id, wallet, endpoint, p256dh, auth)
                       VALUES(?,?,?,?,?,?)""",
                    (sid, business_id, wallet, endpoint, p256dh, auth),
                )
            rows = self.conn.execute(
                "SELECT id FROM push_subs WHERE business_id=? AND wallet=? ORDER BY rowid",
                (business_id, wallet),
            ).fetchall()
            extra = len(rows) - PUSH_CAP
            if extra > 0:
                for old in rows:
                    if old["id"] == sid:
                        continue
                    self.conn.execute("DELETE FROM push_subs WHERE id=?", (old["id"],))
                    extra -= 1
                    if extra <= 0:
                        break
            self.conn.commit()
        return sid

    def mark_push_result(self, sub_id: str, ok: bool) -> None:
        with self.lock:
            if ok:
                self.conn.execute("UPDATE push_subs SET fails=0 WHERE id=?", (sub_id,))
            else:
                self.conn.execute(
                    "UPDATE push_subs SET fails=COALESCE(fails, 0) + 1 WHERE id=?",
                    (sub_id,),
                )
                self.conn.execute(
                    "DELETE FROM push_subs WHERE id=? AND fails>=?",
                    (sub_id, PUSH_FAILS),
                )
            self.conn.commit()

    def push_subs(self, business_id: str, wallet: str | None = None):
        if wallet:
            return self._all(
                "SELECT * FROM push_subs WHERE business_id=? AND wallet=?",
                (business_id, wallet),
            )
        return self._all("SELECT * FROM push_subs WHERE business_id=?", (business_id,))

    def replace_reminders(self, business_id, wallet, epochs: list):
        from remindplan import PLAN_KINDS, clean_items, clock

        cleaned = clean_items(list(epochs or []), clock())
        if len(PLAN_KINDS) != 6:
            raise RuntimeError("Reminder plan kinds changed.")
        with self.lock:
            self.conn.execute(
                """DELETE FROM reminders
                   WHERE business_id=? AND wallet=? AND sent=0 AND kind IN (?,?,?,?,?,?)""",
                (business_id, wallet, *PLAN_KINDS),
            )
            for item in cleaned:
                self.conn.execute(
                    """INSERT INTO reminders(id, business_id, wallet, fire_at, sent, kind, bill_id)
                       VALUES(?,?,?,?,0,?,'')""",
                    (uuid.uuid4().hex, business_id, wallet, item["epoch"], item["kind"]),
                )
            self.conn.execute(
                "UPDATE members SET last_open=? WHERE business_id=? AND lower(wallet)=lower(?)",
                (time.time(), business_id, wallet),
            )
            self.conn.commit()

    def open_members(self):
        return self._all(
            "SELECT business_id, wallet, last_open FROM members WHERE status!='removed'",
        )

    def last_refresh_at(self, business_id: str, wallet: str):
        row = self._one(
            """SELECT MAX(fire_at) AS t FROM reminders
               WHERE business_id=? AND lower(wallet)=lower(?) AND kind='refresh'""",
            (business_id, wallet),
        )
        if not row or row["t"] is None:
            return None
        return float(row["t"])

    def add_refresh(self, business_id: str, wallet: str, fire_at: float) -> None:
        with self.lock:
            self.conn.execute(
                """DELETE FROM reminders
                   WHERE business_id=? AND lower(wallet)=lower(?) AND kind='refresh' AND sent=0""",
                (business_id, wallet),
            )
            self.conn.execute(
                """INSERT INTO reminders(id, business_id, wallet, fire_at, sent, kind, bill_id)
                   VALUES(?,?,?,?,0,'refresh','')""",
                (uuid.uuid4().hex, business_id, wallet, float(fire_at)),
            )
            self.conn.commit()

    def due_reminders(self, now: float):
        return self._all(
            "SELECT * FROM reminders WHERE sent=0 AND fire_at<=?",
            (now,),
        )

    def mark_reminder(self, reminder_id: str):
        with self.lock:
            self.conn.execute("UPDATE reminders SET sent=1 WHERE id=?", (reminder_id,))
            self.conn.commit()

    def reminder_delivery(self, reminder_id: str) -> tuple[int, set[str]]:
        """How many tries this reminder has used, and which devices already got it."""
        row = self._one(
            "SELECT tries, sent_to FROM reminders WHERE id=?",
            (reminder_id,),
        )
        if not row:
            return 0, set()
        hits = {part for part in str(row["sent_to"] or "").split(",") if part}
        try:
            tries = int(row["tries"] or 0)
        except (TypeError, ValueError):
            tries = 0
        return tries, hits

    def note_reminder_sent(self, reminder_id: str, sub_id: str) -> None:
        """Remember one device that already received this reminder."""
        sub = str(sub_id or "")[:80]
        if not reminder_id or not sub:
            return
        with self.lock:
            row = self.conn.execute(
                "SELECT sent_to FROM reminders WHERE id=?",
                (reminder_id,),
            ).fetchone()
            if not row:
                return
            hits = [part for part in str(row["sent_to"] or "").split(",") if part]
            if sub not in hits:
                hits.append(sub)
            self.conn.execute(
                "UPDATE reminders SET sent_to=? WHERE id=?",
                (",".join(hits), reminder_id),
            )
            self.conn.commit()

    def defer_reminder(self, reminder_id: str, fire_at: float, tries: int) -> None:
        """Leave the reminder unsent and set its next try."""
        with self.lock:
            self.conn.execute(
                "UPDATE reminders SET fire_at=?, tries=? WHERE id=? AND sent=0",
                (float(fire_at), int(tries), reminder_id),
            )
            self.conn.commit()

    def reminder_was_sent(self, business_id: str, bill_id: str, kind: str) -> bool:
        """True when this bill and kind already finished a reminder."""
        row = self._one(
            """SELECT id FROM reminders
               WHERE business_id=? AND bill_id=? AND kind=? AND sent=1 LIMIT 1""",
            (business_id, str(bill_id or ""), str(kind or "")),
        )
        return row is not None

    def save_auto_rule(self, business_id, vendor_id, max_cents, lead_days, fingerprint, wallet) -> str:
        rule_id = uuid.uuid4().hex
        with self.lock:
            self.conn.execute(
                "UPDATE auto_rules SET active=0 WHERE business_id=? AND vendor_id=? AND active=1",
                (business_id, vendor_id),
            )
            self.conn.execute(
                """INSERT INTO auto_rules(id, business_id, vendor_id, max_cents, lead_days, fingerprint, set_by, set_at, active, applied)
                   VALUES(?,?,?,?,?,?,?,?,1,0)""",
                (rule_id, business_id, vendor_id, int(max_cents), int(lead_days), fingerprint, wallet.lower(), now_iso()),
            )
            self.conn.commit()
        return rule_id

    def auto_rules(self, business_id: str):
        return self._all(
            "SELECT * FROM auto_rules WHERE business_id=? ORDER BY set_at DESC",
            (business_id,),
        )

    def auto_rule(self, business_id: str, vendor_id: str):
        return self._one(
            "SELECT * FROM auto_rules WHERE business_id=? AND vendor_id=? AND active=1 ORDER BY set_at DESC LIMIT 1",
            (business_id, vendor_id),
        )

    def set_auto_active(self, business_id: str, rule_id: str, active: int) -> bool:
        with self.lock:
            cur = self.conn.execute(
                "UPDATE auto_rules SET active=? WHERE business_id=? AND id=?",
                (1 if active else 0, business_id, rule_id),
            )
            self.conn.commit()
        return cur.rowcount > 0

    def mark_auto_applied(self, rule_id: str) -> None:
        with self.lock:
            self.conn.execute("UPDATE auto_rules SET applied = applied + 1 WHERE id=?", (rule_id,))
            self.conn.commit()

    def set_notice(self, business_id: str, wallet: str, notice_id: str, fire_at: float, kind: str) -> None:
        with self.lock:
            self.conn.execute(
                "DELETE FROM reminders WHERE business_id=? AND bill_id=? AND kind=? AND sent=0",
                (business_id, notice_id, kind),
            )
            self.conn.execute(
                """INSERT INTO reminders(id, business_id, wallet, fire_at, sent, kind, bill_id)
                   VALUES(?,?,?,?,0,?,?)""",
                (uuid.uuid4().hex, business_id, wallet.lower(), float(fire_at), kind, notice_id),
            )
            self.conn.commit()

    def set_ready_reminder(self, business_id: str, wallet: str, bill_id: str, fire_at: float) -> None:
        with self.lock:
            self.conn.execute(
                "DELETE FROM reminders WHERE business_id=? AND bill_id=? AND kind='ready' AND sent=0",
                (business_id, bill_id),
            )
            self.conn.execute(
                """INSERT INTO reminders(id, business_id, wallet, fire_at, sent, kind, bill_id)
                   VALUES(?,?,?,?,0,'ready',?)""",
                (uuid.uuid4().hex, business_id, wallet.lower(), float(fire_at), bill_id),
            )
            self.conn.commit()

    _RUN_FIELDS = {
        "status", "step_count", "ai_jobs", "ended_at", "last_message", "submitted",
        "wait_at", "approvals_asked", "pins_checked", "offer_check",
        "fail_status", "fail_model", "fail_job",
    }
    _COUNTERS = {"approvals_asked", "pins_checked"}
    _ACTIVE = ("starting", "running", "needs_you", "confirm", "confirmed", "submitting", "submitted")
    _BROWSER = ("starting", "running")
    # confirmed is still the confirm wait. submitting and submitted are the click, so expiry skips them.
    _WAIT = ("needs_you", "confirm", "confirmed")
    EXPIRED_MESSAGE = "Expired. Nothing was paid."
    REVIEW_MESSAGE = "Needs review: A payment may have gone through, check the vendor site"

    def create_run(
        self, business_id: str, bill_id: str, wallet: str, max_runs: int, global_room: bool, browser_cap: int = 0,
    ) -> str | None:
        """One active run per business. Demo stops when live browsers, not human waits, hit browser_cap."""
        with self.lock:
            # Placeholders only. Statuses are a fixed tuple.
            mine = self._one(
                f"SELECT COUNT(*) AS n FROM runs WHERE business_id=? AND status IN ({','.join('?' * len(self._ACTIVE))})",  # nosec B608  # noqa: S608  # the name is a fixed identifier or an allowlist; values are bound
                (business_id, *self._ACTIVE),
            )
            if int(mine["n"]) >= max_runs:
                return None
            if global_room and int(browser_cap or 0) > 0:
                # A confirm or code wait is not a browser. Placeholders only.
                room = self._one(
                    f"SELECT COUNT(*) AS n FROM runs WHERE status IN ({','.join('?' * len(self._BROWSER))})",  # nosec B608  # noqa: S608  # the name is a fixed identifier or an allowlist; values are bound
                    self._BROWSER,
                )
                if int(room["n"]) >= int(browser_cap):
                    return None
            run_id = uuid.uuid4().hex
            self.conn.execute(
                """INSERT INTO runs(id, business_id, bill_id, wallet, status, step_count, ai_jobs, started_at, last_message)
                   VALUES(?,?,?,?, 'starting', 0, 0, ?, '')""",
                (run_id, business_id, bill_id, wallet.lower(), now_iso()),
            )
            self.conn.commit()
            return run_id

    def claim_run(self, run_id: str, source: str, target: str, **fields) -> bool:
        """Move a run only when it is still in source. A lost race changes nothing."""
        try:
            move_run(str(source or ""), str(target or ""))
        except MachineRefuse:
            return False
        clean = {key: value for key, value in fields.items() if key in self._RUN_FIELDS and key != "status"}
        clean["status"] = str(target)
        if target in self._WAIT and source not in self._WAIT:
            clean.setdefault("wait_at", now_iso())
        cols = ", ".join(f"{key}=?" for key in clean)
        with self.lock:
            # Column names are limited to _RUN_FIELDS. The source status is bound.
            cur = self.conn.execute(
                f"UPDATE runs SET {cols} WHERE id=? AND status=?",  # nosec B608  # noqa: S608
                (*clean.values(), run_id, source),
            )
            self.conn.commit()
            return cur.rowcount == 1

    def update_run(self, run_id: str, **fields):
        clean = {key: value for key, value in fields.items() if key in self._RUN_FIELDS}
        if not clean:
            return
        with self.lock:
            refused = None
            current = self._one("SELECT status FROM runs WHERE id=?", (run_id,))
            current_status = str(current["status"] or "") if current is not None else ""
            if "status" in clean and current is not None:
                try:
                    clean["status"] = move_run(current_status, str(clean["status"]))
                except MachineRefuse as exc:
                    # The click flag is a fact. A refused status must not drop it.
                    refused = exc.message
                    clean.pop("status", None)
            if int(clean.get("submitted") or 0) == 1 and "status" not in clean:
                try:
                    landed = note_click(current_status)
                except MachineRefuse as exc:
                    refused = exc.message
                else:
                    if landed != current_status:
                        clean["status"] = landed
                        clean["last_message"] = self.REVIEW_MESSAGE
                        clean.setdefault("ended_at", now_iso())
                        refused = None
            if clean.get("status") in self._WAIT and "wait_at" not in clean:
                if not current or current["status"] not in self._WAIT:
                    clean["wait_at"] = now_iso()
            if clean:
                cols = ", ".join(f"{key}=?" for key in clean)
                # Column names are limited to _RUN_FIELDS. Values are bound.
                self.conn.execute(
                    f"UPDATE runs SET {cols} WHERE id=?",  # nosec B608  # noqa: S608  # the name is a fixed identifier or an allowlist; values are bound
                    (*clean.values(), run_id),
                )
                self.conn.commit()
            if refused:
                raise ValueError(refused)

    def bump_run(self, run_id: str, field: str) -> None:
        if field not in self._COUNTERS:
            return
        with self.lock:
            # Column name is limited to _COUNTERS.
            self.conn.execute(
                f"UPDATE runs SET {field}={field}+1 WHERE id=?",  # nosec B608  # noqa: S608  # the name is a fixed identifier or an allowlist; values are bound
                (run_id,),
            )
            self.conn.commit()

    def active_runs(self):
        # Placeholders only. Statuses are a fixed tuple.
        listed = (
            "SELECT id, business_id, bill_id, wallet, status, submitted, wait_at, started_at, last_message "  # noqa: S608  # placeholders only; statuses are a fixed tuple
            f"FROM runs WHERE status IN ({','.join('?' * len(self._ACTIVE))}) "
            "ORDER BY started_at"
        )
        return self._all(listed, self._ACTIVE)

    def expire_waiting(self, seconds: int, now: str | None = None) -> list[dict]:
        """End a confirm or code wait older than seconds. A submitted run stays held."""
        return self._end_rows(self._waiting_rows(), seconds, now or now_iso(), force=False)

    def clear_active(self, now: str | None = None) -> list[dict]:
        """End every active run through the expiry messages. For a proof, not the worker."""
        stamp = now or now_iso()
        # Placeholders only. Statuses are a fixed tuple.
        rows = []
        with self.lock:
            listed = (
                "SELECT id, business_id, bill_id, wallet, status, submitted, wait_at "  # noqa: S608  # placeholders only; statuses are a fixed tuple
                f"FROM runs WHERE status IN ({','.join('?' * len(self._ACTIVE))})"
            )
            rows = self.conn.execute(listed, self._ACTIVE).fetchall()
        return self._end_rows(rows, 0, stamp, force=True)

    def _waiting_rows(self):
        with self.lock:
            # Placeholders only. Statuses are a fixed tuple.
            listed = (
                "SELECT id, business_id, bill_id, wallet, status, submitted, wait_at "  # noqa: S608  # placeholders only; statuses are a fixed tuple
                f"FROM runs WHERE status IN ({','.join('?' * len(self._WAIT))})"
            )
            return self.conn.execute(listed, self._WAIT).fetchall()

    def _end_rows(self, rows, seconds: int, stamp: str, force: bool) -> list[dict]:
        end = _epoch(stamp)
        if end is None:
            return []
        cutoff = end - max(0, int(seconds))
        changed = []
        with self.lock:
            for row in rows:
                if not force:
                    started = _epoch(row["wait_at"] or "")
                    if started is None or started > cutoff:
                        continue
                submitted = int(row["submitted"] or 0)
                from paygate import click_end
                status, message = click_end("restart" if force else "expire", submitted, False)
                try:
                    move_run(str(row["status"] or ""), status)
                except MachineRefuse:
                    continue
                placeholders = ",".join("?" * len(self._ACTIVE))
                # Placeholders only. Statuses are a fixed tuple.
                ended = (
                    "UPDATE runs SET status=?, ended_at=?, last_message=? "  # noqa: S608  # placeholders only; statuses are a fixed tuple
                    f"WHERE id=? AND status IN ({placeholders})"
                )
                cur = self.conn.execute(ended, (status, stamp, message, row["id"], *self._ACTIVE))
                if cur.rowcount != 1:
                    continue
                changed.append({
                    "id": row["id"],
                    "business_id": row["business_id"],
                    "bill_id": row["bill_id"],
                    "wallet": row["wallet"],
                    "submitted": submitted,
                    "status": status,
                    "last_message": message,
                })
            if changed:
                self.conn.commit()
        return changed

    def get_run(self, business_id: str, run_id: str):
        row = self._one("SELECT * FROM runs WHERE business_id=? AND id=?", (business_id, run_id))
        return dict(row) if row else None

    def agent_bill(self, business_id: str, bill_id: str):
        row = self._one(
            "SELECT * FROM agent_bills WHERE business_id=? AND id=?",
            (business_id, bill_id),
        )
        return dict(row) if row else None

    def agent_partner(self, business_id: str, partner_id: str):
        row = self._one(
            "SELECT * FROM agent_partners WHERE id=? AND business_id=?",
            (partner_id, business_id),
        )
        return dict(row) if row else None

    def set_agent_bill_status(
        self, business_id: str, bill_id: str, status: str, *,
        role: str, pin_ok: bool, rev: int, approved_rev: int,
    ) -> str:
        """Move an agent bill. The role, the revision, and the PIN check are the caller's."""
        wanted = str(status or "")
        with self.lock:
            row = self.conn.execute(
                "SELECT status, payable FROM agent_bills WHERE business_id=? AND id=?",
                (business_id, bill_id),
            ).fetchone()
            if not row or not int(row["payable"] or 0) or not wanted:
                return ""
            current = str(row["status"] or "")
            if current == wanted:
                return current
            if int(approved_rev) != int(rev) or int(rev) < 1:
                return ""
            try:
                wanted = move_bill(
                    current, wanted,
                    role=str(role or ""),
                    pin_ok=bool(pin_ok),
                    rev=int(rev),
                    approved_rev=int(approved_rev),
                    submitted=False,
                )
            except MachineRefuse:
                return ""
            cur = self.conn.execute(
                """UPDATE agent_bills SET status=?
                   WHERE business_id=? AND id=? AND status=?""",
                (wanted, business_id, bill_id, current),
            )
            if cur.rowcount != 1:
                self.conn.rollback()
                return ""
            self.conn.commit()
            return wanted

    def recent_runs(self, business_id: str, limit: int = 20):
        return self._all(
            """SELECT id, bill_id, status, step_count, submitted, last_message, wallet
               FROM runs WHERE business_id=? ORDER BY started_at DESC LIMIT ?""",
            (business_id, int(limit)),
        )

    def blocking_interrupt(self, business_id: str, bill_id: str):
        row = self._one(
            """SELECT id, last_message FROM runs
               WHERE business_id=? AND bill_id=? AND status='interrupted' AND submitted=1
               ORDER BY started_at DESC LIMIT 1""",
            (business_id, bill_id),
        )
        return dict(row) if row else None

    def resolve_run(self, business_id: str, run_id: str, status: str) -> bool:
        with self.lock:
            cur = self.conn.execute(
                """UPDATE runs SET status=?, ended_at=?
                   WHERE business_id=? AND id=? AND status='interrupted' AND submitted=1""",
                (status, now_iso(), business_id, run_id),
            )
            self.conn.commit()
            return cur.rowcount == 1

    def login_policies(self, business_id: str):
        return self._all(
            "SELECT login_id, host, kind, pay_allowed FROM login_policy WHERE business_id=? ORDER BY login_id",
            (business_id,),
        )

    def login_policy(self, business_id: str, login_id: str):
        row = self._one(
            "SELECT * FROM login_policy WHERE business_id=? AND login_id=?",
            (business_id, login_id),
        )
        return dict(row) if row else None

    def save_login_policy(self, business_id: str, login_id: str, host: str, kind: str, login_url: str = "", clear_pay: bool = False) -> None:
        """A new row cannot pay. A host or kind change clears pay permission in the same statement."""
        if kind == "bank":
            stored = "bank"
        elif kind == "vendor":
            stored = "vendor"
        else:
            stored = ""
        with self.lock:
            self.conn.execute(
                """INSERT INTO login_policy(business_id, login_id, host, kind, pay_allowed, login_url)
                   VALUES(?,?,?,?,0,?)
                   ON CONFLICT(business_id, login_id) DO UPDATE SET
                     host=excluded.host,
                     kind=excluded.kind,
                     login_url=excluded.login_url,
                     pay_allowed=CASE WHEN ? = 1 THEN 0 ELSE login_policy.pay_allowed END""",
                (business_id, login_id, (host or "")[:200], stored, (login_url or "")[:500], 1 if clear_pay else 0),
            )
            self.conn.commit()

    def list_signin_hosts(self, business_id: str, subject_kind: str, subject_id: str) -> list[str]:
        rows = self._all(
            """SELECT host FROM signin_hosts
               WHERE business_id=? AND subject_kind=? AND subject_id=?
               ORDER BY host""",
            (business_id, subject_kind, subject_id),
        )
        return [str(row["host"]) for row in rows]

    def signin_host_rows(self, business_id: str):
        return self._all(
            """SELECT subject_kind, subject_id, host FROM signin_hosts
               WHERE business_id=? ORDER BY subject_kind, subject_id, host""",
            (business_id,),
        )

    def add_signin_host(self, business_id: str, subject_kind: str, subject_id: str, host: str) -> None:
        kind = subject_kind if subject_kind in {"vendor", "login"} else ""
        if not kind or not subject_id or not host:
            return
        with self.lock:
            self.conn.execute(
                """INSERT INTO signin_hosts(business_id, subject_kind, subject_id, host)
                   VALUES(?,?,?,?)
                   ON CONFLICT(business_id, subject_kind, subject_id, host) DO NOTHING""",
                (business_id, kind, str(subject_id)[:80], str(host)[:253]),
            )
            self.conn.commit()

    def remove_signin_host(self, business_id: str, subject_kind: str, subject_id: str, host: str) -> None:
        with self.lock:
            self.conn.execute(
                """DELETE FROM signin_hosts
                   WHERE business_id=? AND subject_kind=? AND subject_id=? AND host=?""",
                (business_id, subject_kind, subject_id, host),
            )
            self.conn.commit()

    def allow_bank_pay(self, business_id: str, login_id: str) -> bool:
        with self.lock:
            cur = self.conn.execute(
                """UPDATE login_policy SET pay_allowed=1
                   WHERE business_id=? AND login_id=?""",
                (business_id, login_id),
            )
            self.conn.commit()
            return cur.rowcount == 1

    def pair_extension(self, business_id: str, wallet: str, *, active_cap: int | None = None, day_cap: int | None = None, day_start: float | None = None):
        """Return the device id, the one-time token, and the expiry. Only the hash is stored."""
        device_id = secrets.token_hex(8)
        token = secrets.token_hex(32)
        now = time.time()
        expires = now + 30 * 86400
        digest = hashlib.sha256(token.encode()).hexdigest()
        wallet = wallet.lower()
        with self.lock:
            if active_cap is not None:
                active = self._one(
                    "SELECT COUNT(*) AS n FROM extension_devices WHERE business_id=? AND revoked=0 AND expires>?",
                    (business_id, now),
                )
                if int(active["n"] if active else 0) >= int(active_cap):
                    raise ValueError("active")
            if day_cap is not None and day_start is not None:
                used = self._one(
                    "SELECT COUNT(*) AS n FROM extension_devices WHERE wallet=? AND created>=?",
                    (wallet, float(day_start)),
                )
                if int(used["n"] if used else 0) >= int(day_cap):
                    raise ValueError("day")
            self.conn.execute(
                """INSERT INTO extension_devices(id, business_id, wallet, token_hash, created, expires, revoked, seen)
                   VALUES(?,?,?,?,?,?,0,0)""",
                (device_id, business_id, wallet, digest, now, expires),
            )
            self.conn.commit()
        return device_id, token, expires

    def extension_by_hash(self, token_hash: str):
        row = self._one("SELECT * FROM extension_devices WHERE token_hash=?", (token_hash,))
        return dict(row) if row else None

    def extension_device(self, device_id: str):
        row = self._one("SELECT * FROM extension_devices WHERE id=?", (device_id,))
        return dict(row) if row else None

    def list_extensions(self, business_id: str):
        return self._all(
            """SELECT id, business_id, wallet, created, expires, revoked, seen
               FROM extension_devices WHERE business_id=? AND revoked=0 ORDER BY created""",
            (business_id,),
        )

    def touch_extension(self, device_id: str) -> None:
        with self.lock:
            self.conn.execute("UPDATE extension_devices SET seen=? WHERE id=? AND revoked=0", (time.time(), device_id))
            self.conn.commit()

    def revoke_extension(self, business_id: str, device_id: str) -> bool:
        with self.lock:
            cur = self.conn.execute(
                "UPDATE extension_devices SET revoked=1 WHERE business_id=? AND id=? AND revoked=0",
                (business_id, device_id),
            )
            self.conn.commit()
            return cur.rowcount == 1

    def company_has_payment(self, business_id: str) -> bool:
        row = self._one(
            "SELECT id FROM activity WHERE business_id=? AND action='bill_paid' LIMIT 1",
            (business_id,),
        )
        return row is not None

    def _text_len(self, sql: str, business_id: str) -> int:
        row = self._one(sql, (business_id,))
        return int(row["n"] if row else 0)

    def company_stored_bytes(self, business_id: str) -> int:
        """Bytes this company has stored that a backup would have to carry."""
        row = self._one(
            "SELECT COALESCE(blob_bytes, 0) AS n, COALESCE(length(rules_json), 0) AS rules FROM businesses WHERE id=?",
            (business_id,),
        )
        if not row:
            return 0
        total = int(row["n"]) + int(row["rules"])
        total += self._text_len(
            """SELECT COALESCE(SUM(
                 length(action) + length(target) + length(wallet) + length(prev_hash) + length(entry_hash)
                 + length(details_iv) + length(details_ct) + length(COALESCE(rev, ''))
                 + length(COALESCE(promise, ''))
               ), 0) AS n FROM activity WHERE business_id=?""",
            business_id,
        )
        total += self._text_len(
            """SELECT COALESCE(SUM(
                 length(COALESCE(public_key, '')) + length(COALESCE(wrapped_private, ''))
                 + length(COALESCE(wrapped_bdk, '')) + length(COALESCE(wrapped_odk, ''))
                 + length(COALESCE(vault_salt, '')) + length(COALESCE(vault_domain, ''))
               ), 0) AS n FROM members WHERE business_id=?""",
            business_id,
        )
        total += self._text_len(
            """SELECT COALESCE(SUM(
                 length(id) + length(vendor_id) + length(fingerprint) + length(set_by) + length(set_at)
               ), 0) AS n FROM auto_rules WHERE business_id=?""",
            business_id,
        )
        total += self._text_len(
            """SELECT COALESCE(SUM(
                 length(id) + length(wallet) + length(kind) + length(hhmm) + length(tz) + length(last_sent)
               ), 0) AS n FROM report_schedules WHERE business_id=?""",
            business_id,
        )
        return total

    def archived_records(self, business_id: str):
        return self._all(
            "SELECT * FROM archived_records WHERE business_id=? ORDER BY archive_id, id, rev",
            (business_id,),
        )

    def _archive_rows(self, business_id: str, archive_id: str) -> None:
        """Keep the live records. Caller holds the lock and an open transaction."""
        for table in ("records", "record_revs"):
            rows = self.conn.execute(
                f"SELECT * FROM {table} WHERE business_id=?",  # nosec B608  # noqa: S608  # the name is a fixed identifier or an allowlist; values are bound
                (business_id,),
            ).fetchall()
            for row in rows:
                self.conn.execute(
                    """INSERT INTO archived_records(
                         business_id, archive_id, id, rev, kind, iv, ciphertext, updated_at,
                         writer, audience, secret_iv, secret_ciphertext
                       ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (
                        business_id, archive_id, row["id"], int(row["rev"] or 1), row["kind"],
                        row["iv"], row["ciphertext"], row["updated_at"],
                        _cell(row, "writer"), _cell(row, "audience"),
                        _cell(row, "secret_iv"), _cell(row, "secret_ciphertext"),
                    ),
                )

    def restore_company(self, business_id: str, wallet: str, payload: dict, *, kinds=None, blob_cap: int = 64 * 1024 * 1024) -> dict:
        """Replace this company's records. The file's log is imported history, not approvals.

        The server copies the encrypted records. It does not read or set a bill label.
        """
        from backup import screen_payload
        manifest = payload.get("manifest") if isinstance(payload.get("manifest"), dict) else {}
        biz = self.business(business_id)
        if biz and str(biz["mode"] or "") == "demo" and str(manifest.get("mode") or "") != "demo":
            from demopractice import RESTORE_REFUSAL
            raise ValueError(RESTORE_REFUSAL)
        if kinds is None:
            from server import KINDS as kinds
        screen_payload(payload, kinds=kinds, blob_cap=blob_cap)
        if self.company_has_payment(business_id):
            raise ValueError("paid")
        records = [row for row in (payload.get("records") or []) if isinstance(row, dict) and row.get("id")]
        activity = [row for row in (payload.get("activity") or []) if isinstance(row, dict)]
        members = [row for row in (payload.get("members") or []) if isinstance(row, dict)]
        rules = payload.get("rules") if isinstance(payload.get("rules"), dict) else {}
        manifest = payload.get("manifest") if isinstance(payload.get("manifest"), dict) else {}
        export_id = str(manifest.get("export_id") or "")
        if ID_RE.fullmatch(export_id) is None:
            export_id = uuid.uuid4().hex
        restored_note = f"restored from backup {export_id}"
        now = now_iso()
        with self.lock:
            if self.company_has_payment(business_id):
                raise ValueError("paid")
            self.conn.execute("BEGIN")
            try:
                self._archive_rows(business_id, export_id)
                self.conn.execute("DELETE FROM record_revs WHERE business_id=?", (business_id,))
                self.conn.execute("DELETE FROM records WHERE business_id=?", (business_id,))
                self.conn.execute("DELETE FROM record_tombstones WHERE business_id=?", (business_id,))
                # The live log stays. The file's rows are imported history, written below.
                self.conn.execute("DELETE FROM imported_activity WHERE business_id=?", (business_id,))
                self.conn.execute("DELETE FROM auto_rules WHERE business_id=?", (business_id,))
                self.conn.execute("DELETE FROM report_schedules WHERE business_id=?", (business_id,))
                total = 0
                id_map = {}
                for row in records:
                    ciphertext = str(row.get("ciphertext") or "")
                    hold_iv = str(row.get("secret_iv") or "")
                    hold_ct = str(row.get("secret_ciphertext") or "")
                    total += len(ciphertext) + len(hold_ct)
                    kind_name = str(row.get("kind") or "")[:40]
                    from helpers import owner_only
                    audience = "owner" if kind_name == "note" or owner_only(kind_name) or str(row.get("audience") or "") == "owner" else ""
                    kept_writer = str(row.get("writer") or "") if kind_name == "helper" else ""
                    old_id = str(row.get("id") or "")
                    new_id = uuid.uuid4().hex
                    id_map[old_id] = new_id
                    seq = self._take_seq(business_id)
                    self.conn.execute(
                        """INSERT INTO records(
                             id, business_id, kind, iv, ciphertext, created_at, updated_at, rev, writer, audience,
                             secret_iv, secret_ciphertext, seq
                           ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (
                            new_id, business_id, kind_name,
                            str(row.get("iv") or ""), ciphertext,
                            str(row.get("created_at") or now), str(row.get("updated_at") or now),
                            int(row.get("rev") or 1), kept_writer, audience, hold_iv, hold_ct, seq,
                        ),
                    )
                for row in activity:
                    target = str(row.get("target") or "")
                    if target in id_map:
                        target = id_map[target]
                    self.conn.execute(
                        """INSERT INTO imported_activity(business_id, ts, wallet, action, target, prev_hash, entry_hash, details_iv, details_ct, rev, promise)
                           VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                        (
                            business_id, str(row.get("ts") or ""), str(row.get("wallet") or "").lower(),
                            str(row.get("action") or ""), target,
                            str(row.get("prev_hash") or ""), str(row.get("entry_hash") or ""),
                            str(row.get("details_iv") or ""), str(row.get("details_ct") or ""),
                            str(row.get("rev") or ""),
                            str(row.get("promise") or "")[:500],
                        ),
                    )
                for rule in rules.get("auto_rules") or []:
                    if not isinstance(rule, dict):
                        continue
                    self.conn.execute(
                        """INSERT INTO auto_rules(id, business_id, vendor_id, max_cents, lead_days, fingerprint, set_by, set_at, active, applied)
                           VALUES(?,?,?,?,?,?,?,?,?,?)""",
                        (
                            uuid.uuid4().hex, business_id,
                            str(rule.get("vendor_id") or "")[:80], int(rule.get("max_cents") or 0),
                            int(rule.get("lead_days") or 0), str(rule.get("fingerprint") or ""),
                            str(rule.get("set_by") or ""), str(rule.get("set_at") or now),
                            0, int(rule.get("applied") or 0),
                        ),
                    )
                for sched in rules.get("schedules") or []:
                    if not isinstance(sched, dict) or not sched.get("id"):
                        continue
                    self.conn.execute(
                        """INSERT INTO report_schedules(id, business_id, wallet, kind, hhmm, weekday, month_day, tz, last_sent)
                           VALUES(?,?,?,?,?,?,?,?,?)""",
                        (
                            uuid.uuid4().hex, business_id, str(sched.get("wallet") or "").lower(),
                            str(sched.get("kind") or ""), str(sched.get("hhmm") or ""),
                            int(sched.get("weekday") if sched.get("weekday") is not None else -1),
                            int(sched.get("month_day") or 0), str(sched.get("tz") or "UTC"),
                            str(sched.get("last_sent") or ""),
                        ),
                    )
                rules_json = rules.get("rules_json")
                if isinstance(rules_json, str):
                    self.conn.execute(
                        "UPDATE businesses SET rules_json=?, blob_bytes=? WHERE id=?",
                        (rules_json, total, business_id),
                    )
                else:
                    self.conn.execute(
                        "UPDATE businesses SET blob_bytes=? WHERE id=?",
                        (total, business_id),
                    )
                self.conn.execute(
                    """UPDATE next_people SET status='accepted', wrapped_bdk='', wrapped_odk='',
                         bdk_sealer='', odk_sealer='', finished_at=''
                       WHERE business_id=? AND status='finished'""",
                    (business_id,),
                )
                for member in members:
                    sets = ["public_key=?", "wrapped_private=?", "wrapped_bdk=?"]
                    values = [
                        str(member.get("public_key") or ""),
                        str(member.get("wrapped_private") or ""),
                        str(member.get("wrapped_bdk") or ""),
                    ]
                    for column in ("vault_salt", "vault_domain", "vault_scheme", "bdk_sealer"):
                        if column in member:
                            sets.append(f"{column}=?")
                            values.append(str(member.get(column) or ""))
                    if "wrapped_odk" in member and str(member.get("role") or "") == "owner":
                        sets.append("wrapped_odk=?")
                        values.append(str(member.get("wrapped_odk") or ""))
                    if "odk_sealer" in member and str(member.get("role") or "") == "owner":
                        sets.append("odk_sealer=?")
                        values.append(str(member.get("odk_sealer") or ""))
                    values.extend([business_id, str(member.get("wallet") or "").lower()])
                    member_sql = (
                        f"UPDATE members SET {', '.join(sets)} "  # noqa: S608  # column names are a fixed list; values are bound
                        "WHERE business_id=? AND wallet=? AND status!='removed'"
                    )
                    self.conn.execute(member_sql, tuple(values))
                last = self.conn.execute(
                    "SELECT entry_hash FROM activity WHERE business_id=? ORDER BY id DESC LIMIT 1",
                    (business_id,),
                ).fetchone()
                prev = last["entry_hash"] if last else GENESIS
                ts = now_iso()
                digest = entry_hash_v2(
                    business_id, ts, wallet, "backup_restored", restored_note, prev, "", "", "", "",
                )
                self.conn.execute(
                    """INSERT INTO activity(business_id, ts, wallet, action, target, prev_hash, entry_hash, details_iv, details_ct, rev)
                       VALUES(?,?,?,?,?,?,?,?,?,?)""",
                    (business_id, ts, wallet.lower(), "backup_restored", restored_note, prev, digest, "", "", ""),
                )
                if "papers" in payload:
                    import paperstore
                    try:
                        paperstore.clear_company(self, business_id)
                        paperstore.restore_inline(self, business_id, payload.get("papers") or [], id_map)
                    except paperstore.PaperError as exc:
                        raise ValueError(exc.message) from None
                if "drawers" in payload:
                    import paperstore
                    try:
                        paperstore.clear_drawers(self, business_id)
                        paperstore.restore_drawers(self, business_id, payload.get("drawers") or [])
                    except paperstore.PaperError as exc:
                        raise ValueError(exc.message) from None
                if "hurry" in payload or "codes" in payload:
                    import hurrystore
                    try:
                        if "hurry" in payload:
                            hurrystore.clear_hurry(self, business_id)
                            hurrystore.restore_hurry(self, business_id, payload.get("hurry") or {})
                        if "codes" in payload:
                            hurrystore.clear_codes(self, business_id)
                            hurrystore.restore_codes(self, business_id, payload.get("codes") or [])
                    except hurrystore.PaperError as exc:
                        raise ValueError(exc.message) from None
                self.conn.commit()
            except Exception:
                self.conn.rollback()
                raise
        return {"records": len(records), "activity": len(activity)}

    def paid_run_for_bill(self, business_id: str, bill_id: str) -> bool:
        bill_id = str(bill_id or "")
        if not bill_id:
            return False
        row = self._one(
            "SELECT id FROM runs WHERE business_id=? AND bill_id=? AND status='paid' LIMIT 1",
            (business_id, bill_id),
        )
        if row:
            return True
        # An autopay check stores the run under one shared id. The paid bill is the activity target.
        marked = self._one(
            "SELECT id FROM activity WHERE business_id=? AND action='bill_paid' AND target=? LIMIT 1",
            (business_id, bill_id),
        )
        if marked:
            return True
        paid = self._one(
            "SELECT bill_id FROM bill_payments WHERE business_id=? AND bill_id=? LIMIT 1",
            (business_id, bill_id),
        )
        return bool(paid)

    def paid_by(self, business_id: str, bill_id: str, wallet: str) -> bool:
        row = self._one(
            "SELECT id FROM runs WHERE business_id=? AND bill_id=? AND status='paid' AND wallet=? LIMIT 1",
            (business_id, bill_id, str(wallet or "").lower()),
        )
        return bool(row)

    def active_wallet(self, business_id: str, wallet: str) -> bool:
        wanted = str(wallet or "").lower()
        if not wanted:
            return False
        for person in self.members(business_id):
            if str(person["wallet"] or "").lower() == wanted and person["status"] == "active":
                return True
        return False

    def note_paid_receipt(self, business_id: str, bill_id: str, wallet: str, run_id: str, inner: dict) -> None:
        """Keep the receipt fields this paid run already had. Keyed by bill."""
        bill_id = str(bill_id or "")
        if not bill_id or not isinstance(inner, dict):
            return
        wallet = str(wallet or "").lower()
        with self.lock:
            current = ""
            if run_id:
                row = self.conn.execute(
                    "SELECT receipt_seal FROM runs WHERE id=? AND business_id=?",
                    (run_id, business_id),
                ).fetchone()
                if not row:
                    return
                current = str(row["receipt_seal"] or "")
            mapping: dict = {}
            if current:
                try:
                    loaded = json.loads(current)
                except json.JSONDecodeError:
                    loaded = None
                if isinstance(loaded, dict) and isinstance(loaded.get("bill_id"), str) is False and "salt" not in loaded:
                    mapping = {key: value for key, value in loaded.items() if isinstance(value, dict)}
                elif isinstance(loaded, dict) and loaded.get("bill_id"):
                    mapping[str(loaded["bill_id"])] = loaded
            mapping[bill_id] = inner
            raw = json.dumps(mapping, sort_keys=True, separators=(",", ":"))
            if run_id:
                self.conn.execute(
                    "UPDATE runs SET receipt_seal=? WHERE id=? AND business_id=?",
                    (raw, run_id, business_id),
                )
            else:
                stamp = now_iso()
                self.conn.execute(
                    """INSERT INTO runs(id, business_id, bill_id, wallet, status, started_at, ended_at, last_message, receipt_seal)
                       VALUES(?,?,?,?, 'paid', ?, ?, '', ?)""",
                    (uuid.uuid4().hex, business_id, bill_id, wallet, stamp, stamp, raw),
                )
            self.conn.commit()

    def paid_receipt(self, business_id: str, bill_id: str) -> dict | None:
        bill_id = str(bill_id or "")
        if not bill_id:
            return None
        rows = self._all(
            """SELECT id, wallet, receipt_seal FROM runs
               WHERE business_id=? AND status='paid' AND receipt_seal!=''
               ORDER BY ended_at DESC""",
            (business_id,),
        )
        for row in rows:
            try:
                loaded = json.loads(row["receipt_seal"] or "")
            except json.JSONDecodeError:
                continue
            inner = None
            if isinstance(loaded, dict) and isinstance(loaded.get(bill_id), dict):
                inner = loaded[bill_id]
            elif isinstance(loaded, dict) and str(loaded.get("bill_id") or "") == bill_id:
                inner = loaded
            if not isinstance(inner, dict):
                continue
            return {
                "run_id": row["id"],
                "wallet": str(row["wallet"] or "").lower(),
                "seal": inner,
            }
        return None

    def fail_open_runs(self) -> None:
        with self.lock:
            # Placeholders only. Statuses are a fixed tuple.
            rows = self.conn.execute(
                f"SELECT id, status, submitted FROM runs WHERE status IN ({','.join('?' * len(self._ACTIVE))})",  # nosec B608  # noqa: S608  # the name is a fixed identifier or an allowlist; values are bound
                self._ACTIVE,
            ).fetchall()
            stamp = now_iso()
            for row in rows:
                try:
                    move_run(str(row["status"] or ""), "interrupted")
                except MachineRefuse:
                    continue
                if int(row["submitted"] or 0):
                    message = self.REVIEW_MESSAGE
                else:
                    message = "Interrupted. Nothing was paid."
                self.conn.execute(
                    "UPDATE runs SET status='interrupted', ended_at=?, last_message=? WHERE id=?",
                    (stamp, message, row["id"]),
                )
            self.conn.commit()

    def reserve_demo_pay(self, day: str, wallet: str, wallet_cap: int) -> str:
        wallet = wallet.lower()
        with self.lock:
            mine = self._one("SELECT n FROM demo_pay_runs WHERE day=? AND wallet=?", (day, wallet))
            used = int(mine["n"]) if mine else 0
            if used >= wallet_cap:
                return "wallet"
            if mine:
                self.conn.execute("UPDATE demo_pay_runs SET n = n + 1 WHERE day=? AND wallet=?", (day, wallet))
            else:
                self.conn.execute("INSERT INTO demo_pay_runs(day, wallet, n) VALUES(?,?,1)", (day, wallet))
            self.conn.commit()
        return ""

    def release_demo_pay(self, day: str, wallet: str) -> None:
        """Give back a slot when the run never started."""
        wallet = wallet.lower()
        with self.lock:
            self.conn.execute(
                "UPDATE demo_pay_runs SET n = n - 1 WHERE day=? AND wallet=? AND n > 0",
                (day, wallet),
            )
            self.conn.commit()

    def save_report_schedule(self, business_id, report_id, wallet, kind, hhmm, weekday, month_day, tz):
        with self.lock:
            self.conn.execute(
                """INSERT INTO report_schedules(id, business_id, wallet, kind, hhmm, weekday, month_day, tz, last_sent)
                   VALUES(?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(business_id, id) DO UPDATE SET
                     wallet=excluded.wallet,
                     kind=excluded.kind,
                     hhmm=excluded.hhmm,
                     weekday=excluded.weekday,
                     month_day=excluded.month_day,
                     tz=excluded.tz""",
                (report_id, business_id, wallet.lower(), kind, hhmm, int(weekday), int(month_day), tz, ""),
            )
            self.conn.commit()

    def clear_report_schedule(self, business_id, report_id):
        with self.lock:
            self.conn.execute(
                "DELETE FROM report_schedules WHERE business_id=? AND id=?",
                (business_id, report_id),
            )
            self.conn.commit()

    def report_schedule(self, business_id, report_id):
        return self._one(
            "SELECT * FROM report_schedules WHERE business_id=? AND id=?",
            (business_id, report_id),
        )

    def report_schedules(self, business_id):
        return self._all(
            "SELECT * FROM report_schedules WHERE business_id=? ORDER BY id",
            (business_id,),
        )

    def report_schedules_all(self):
        return self._all("SELECT * FROM report_schedules")

    def mark_report_sent(self, report_id, business_id, key):
        with self.lock:
            self.conn.execute(
                "UPDATE report_schedules SET last_sent=? WHERE business_id=? AND id=?",
                (key, business_id, report_id),
            )
            self.conn.commit()

    def reserve_pin_try(self, member_id: str, cap: int, now: float):
        """Take one try before the PIN is checked. None means the account is already at the cap."""
        with self.lock:
            row = self.conn.execute(
                """UPDATE members
                   SET pay_fails = pay_fails + 1
                   WHERE id=? AND pay_hard_lock=0
                     AND (pay_locked_until IS NULL OR pay_locked_until <= ?)
                     AND pay_fails < ?
                   RETURNING pay_fails""",
                (member_id, now, int(cap)),
            ).fetchone()
            self.conn.commit()
        if not row:
            return None
        return int(row["pay_fails"])

    def business_id_tables(self) -> set[str]:
        """Tables that actually have a business_id column."""
        with self.lock:
            found = set()
            for row in self.conn.execute("SELECT name FROM sqlite_master WHERE type='table'"):
                name = row[0]
                if not _plain_name(name):
                    continue
                info = self.conn.execute(f'PRAGMA table_info("{name}")')  # nosec B608
                if any(col[1] == "business_id" for col in info):
                    found.add(name)
            return found

    def _drop_company_rows(self, business_id: str, *, keep: frozenset, keep_pin_lock: bool) -> None:
        """Delete one company's rows. Caller holds self.lock. `keep` survives a reset."""
        names = {row[0] for row in self.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "members" not in keep and "devices" in names and "members" in names:
            member_ids = [
                row["id"]
                for row in self.conn.execute("SELECT id FROM members WHERE business_id=?", (business_id,))
            ]
            for member_id in member_ids:
                self.conn.execute("DELETE FROM devices WHERE member_id=?", (member_id,))
        if "agent_partners" not in keep and "partner_reads" in names and "agent_partners" in names:
            self.conn.execute(
                """DELETE FROM partner_reads
                   WHERE partner_id IN (SELECT id FROM agent_partners WHERE business_id=?)""",
                (business_id,),
            )
        if "agent_tasks" not in keep and "agent_tasks" in names:
            if "agent_partners" in names:
                self.conn.execute(
                    """DELETE FROM agent_tasks
                       WHERE business_id=?
                          OR partner_id IN (SELECT id FROM agent_partners WHERE business_id=?)""",
                    (business_id, business_id),
                )
            else:
                self.conn.execute("DELETE FROM agent_tasks WHERE business_id=?", (business_id,))
        for table in BUSINESS_TABLES:
            if table in keep or table not in names or table == "agent_tasks":
                continue
            if table == "security_alerts" and keep_pin_lock:
                self.conn.execute(
                    "DELETE FROM security_alerts WHERE business_id=? AND rule!=?",
                    (business_id, "pin_fail"),
                )
                continue
            self.conn.execute(
                f'DELETE FROM "{table}" WHERE business_id=?',  # nosec B608  # noqa: S608  # the name is a fixed identifier or an allowlist; values are bound
                (business_id,),
            )

    def _sweep_nonces_locked(self) -> None:
        now = time.time()
        self.conn.execute("DELETE FROM nonces WHERE used=1 OR expires_at < ?", (now,))
        self.conn.execute(
            """DELETE FROM nonces WHERE rowid IN (
                 SELECT rowid FROM (
                   SELECT rowid FROM nonces ORDER BY expires_at DESC, rowid DESC LIMIT -1 OFFSET ?
                 )
               )""",
            (NONCE_CAP,),
        )

    def _sweep_tasks_locked(self, cutoff: str) -> None:
        self.conn.execute("DELETE FROM agent_tasks WHERE updated_at < ?", (cutoff,))
        self.conn.execute(
            """DELETE FROM agent_tasks WHERE id IN (
                 SELECT id FROM (
                   SELECT id, ROW_NUMBER() OVER (
                     PARTITION BY partner_id ORDER BY updated_at DESC, id DESC
                   ) AS n FROM agent_tasks
                 ) WHERE n > ?
               )""",
            (TASK_KEEP,),
        )

    def reset_demo_business(self, business_id: str, *, keep_pin_lock: bool = False):
        """Drop this company's rows. Members, their PIN hashes, and the sign-in stay."""
        with self.lock:
            self._drop_company_rows(business_id, keep=RESET_KEEP, keep_pin_lock=keep_pin_lock)
            if not keep_pin_lock:
                self.conn.execute(
                    "UPDATE members SET pay_fails=0, pay_locked_until=NULL, pay_hard_lock=0 WHERE business_id=?",
                    (business_id,),
                )
            self.conn.execute("UPDATE businesses SET blob_bytes=0 WHERE id=?", (business_id,))
            self.conn.execute("DELETE FROM write_counts WHERE business_id=?", (business_id,))
            self.conn.commit()

    def add_message(
        self, business_id, channel, sender_id, recipient_id,
        iv, ciphertext, copy_iv, copy_cipher, event_type, event_bill, event_run,
        *, day: str = "", member_key: str = "", message_cap: int = 0, blob_cap: int | None = None,
    ) -> dict:
        import quota as write_quota

        mid = uuid.uuid4().hex
        stamp = now_iso()
        body = ciphertext or ""
        copy = copy_cipher or ""
        size = len(body) + len(copy)
        with self.lock:
            try:
                if message_cap:
                    if not self._take_write_locked(day, business_id, member_key or sender_id, "message", message_cap):
                        raise write_quota.WriteBudget(write_quota.MESSAGE_STOP)
                if blob_cap is not None and size:
                    row = self.conn.execute(
                        "SELECT blob_bytes FROM businesses WHERE id=?",
                        (business_id,),
                    ).fetchone()
                    used = int(row["blob_bytes"]) if row else 0
                    if used + size > int(blob_cap):
                        raise BlobCap()
                self.conn.execute(
                    """INSERT INTO messages(business_id, id, channel, sender_id, recipient_id,
                       iv, ciphertext, copy_iv, copy_cipher, event_type, event_bill, event_run, created_at)
                       VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (business_id, mid, channel, sender_id, recipient_id or "",
                     iv or "", body, copy_iv or "", copy,
                     event_type or "", event_bill or "", event_run or "", stamp),
                )
                if size:
                    self.conn.execute(
                        "UPDATE businesses SET blob_bytes = blob_bytes + ? WHERE id=?",
                        (size, business_id),
                    )
                self.conn.commit()
            except Exception:
                self.conn.rollback()
                raise
        return self.message(business_id, mid)

    def messages(self, business_id: str):
        return self._all(
            "SELECT * FROM messages WHERE business_id=? ORDER BY created_at, id",
            (business_id,),
        )

    def messages_page(self, business_id: str, after: str = "", limit: int = 200):
        """Newest first. `after` is the last id already shown. One extra row tells us there is another page."""
        size = max(1, min(int(limit or 200), 200))
        if after:
            anchor = self._one(
                "SELECT created_at, id FROM messages WHERE business_id=? AND id=?",
                (business_id, after),
            )
            if not anchor:
                found = []
            else:
                found = self._all(
                    """SELECT * FROM messages WHERE business_id=?
                       AND (created_at < ? OR (created_at = ? AND id < ?))
                       ORDER BY created_at DESC, id DESC LIMIT ?""",
                    (business_id, anchor["created_at"], anchor["created_at"], anchor["id"], size + 1),
                )
        else:
            found = self._all(
                """SELECT * FROM messages WHERE business_id=?
                   ORDER BY created_at DESC, id DESC LIMIT ?""",
                (business_id, size + 1),
            )
        more = len(found) > size
        page = found[:size]
        cursor = str(page[-1]["id"]) if more and page else ""
        return page, cursor

    def message(self, business_id: str, mid: str):
        return self._one(
            "SELECT * FROM messages WHERE business_id=? AND id=?",
            (business_id, mid),
        )

    def edit_message(self, business_id, mid, iv, ciphertext, copy_iv, copy_cipher, expected, blob_cap: int | None = None) -> dict | None:
        stamp = now_iso()
        with self.lock:
            try:
                row = self._one(
                    "SELECT * FROM messages WHERE business_id=? AND id=?",
                    (business_id, mid),
                )
                if not row or int(row["deleted"] or 0):
                    return None
                same_rev(row, expected)
                old_size = len(row["ciphertext"] or "") + len(row["copy_cipher"] or "")
                new_size = len(ciphertext or "") + len(copy_cipher or "")
                if blob_cap is not None:
                    biz = self.conn.execute(
                        "SELECT blob_bytes FROM businesses WHERE id=?",
                        (business_id,),
                    ).fetchone()
                    used = int(biz["blob_bytes"]) if biz else 0
                    if used - old_size + new_size > int(blob_cap):
                        raise BlobCap()
                rev = int(row["rev"]) + 1
                cur = self.conn.execute(
                    """UPDATE messages SET iv=?, ciphertext=?, copy_iv=?, copy_cipher=?, edited_at=?, rev=?
                       WHERE business_id=? AND id=? AND rev=? AND deleted=0""",
                    (iv, ciphertext, copy_iv or "", copy_cipher or "", stamp, rev, business_id, mid, int(expected)),
                )
                if cur.rowcount == 1 and new_size != old_size:
                    self.conn.execute(
                        "UPDATE businesses SET blob_bytes = MAX(0, blob_bytes + ?) WHERE id=?",
                        (new_size - old_size, business_id),
                    )
                if cur.rowcount != 1:
                    self.conn.rollback()
                    return None
                self.conn.commit()
            except RevConflict:
                self.conn.rollback()
                raise
            except Exception:
                self.conn.rollback()
                raise
        return self.message(business_id, mid)

    def delete_message(self, business_id, mid) -> bool:
        with self.lock:
            row = self.conn.execute(
                "SELECT ciphertext, copy_cipher FROM messages WHERE business_id=? AND id=? AND deleted=0",
                (business_id, mid),
            ).fetchone()
            cur = self.conn.execute(
                """UPDATE messages SET deleted=1, iv='', ciphertext='', copy_iv='', copy_cipher='',
                   rev=rev+1 WHERE business_id=? AND id=? AND deleted=0""",
                (business_id, mid),
            )
            if cur.rowcount == 1 and row:
                size = len(row["ciphertext"] or "") + len(row["copy_cipher"] or "")
                if size:
                    self.conn.execute(
                        "UPDATE businesses SET blob_bytes = MAX(0, blob_bytes - ?) WHERE id=?",
                        (size, business_id),
                    )
            self.conn.commit()
            return cur.rowcount == 1

    def create_ai_job(self, business_id: str, kind: str, quota: dict | None = None, member_id: str = "", note_json: str = "") -> dict:
        quota = quota or {}
        budget = str(quota.get("budget") or "")
        if budget not in {"public", "tester", "partner"}:
            budget = ""
        wallet = str(quota.get("wallet") or "").lower()
        day = str(quota.get("day") or "")
        qkind = str(quota.get("kind") or "")[:40]
        open_flag = 1 if budget else 0
        with self.lock:
            job = "aj-" + uuid.uuid4().hex[:16]
            created = now_iso()
            self.conn.execute(
                """INSERT INTO ai_jobs(
                     id, business_id, kind, status, result_json, job_id, model, cost_milli,
                     started_at, finished_at, created_at, quota_wallet, quota_day, quota_budget, quota_kind, quota_open, quota_ip,
                     member_id, note_json)
                   VALUES(?,?,?,'queued','','','',0,'','',?,?,?,?,?,?,?,?,?)""",
                (
                    job, business_id, kind, created, wallet, day, budget, qkind, open_flag,
                    str(quota.get("ip") or ""), str(member_id or "")[:80], str(note_json or ""),
                ),
            )
            self.conn.commit()
            return {"id": job, "status": "queued", "created_at": created}

    def update_ai_job(self, job_id: str, **fields) -> None:
        allowed = {"status", "started_at"}
        clean = {key: value for key, value in fields.items() if key in allowed}
        if not clean:
            return
        with self.lock:
            cols = ", ".join(f"{key}=?" for key in clean)
            self.conn.execute(
                f"UPDATE ai_jobs SET {cols} WHERE id=?",  # nosec B608  # noqa: S608  # the name is a fixed identifier or an allowlist; values are bound
                (*clean.values(), job_id),
            )
            self.conn.commit()

    def note_ai_progress(self, job_id: str, payload: str) -> None:
        """How far a running job got. A finished row keeps the result it already has."""
        if not isinstance(payload, str) or len(payload) > 20000:
            return
        with self.lock:
            self.conn.execute(
                "UPDATE ai_jobs SET result_json=? WHERE id=? AND status IN ('queued', 'running')",
                (payload, job_id),
            )
            self.conn.commit()

    def finish_ai_job(self, job_id: str, status: str, result: dict, lightchain_job: str, model: str, cost_milli: int, keep_quota: bool | None = None) -> None:
        import ai_jobs
        payload = ai_jobs.pack_result(result if isinstance(result, dict) else {})
        with self.lock:
            if keep_quota is False:
                row = self._one(
                    "SELECT quota_day, quota_wallet, quota_kind, quota_budget, quota_open, quota_ip FROM ai_jobs WHERE id=?",
                    (job_id,),
                )
                if row and int(row["quota_open"] or 0):
                    self._release_rows(
                        row["quota_day"], row["quota_wallet"], row["quota_kind"], row["quota_budget"],
                        str(row["quota_ip"] or ""),
                    )
            self.conn.execute(
                """UPDATE ai_jobs SET status=?, result_json=?, job_id=?, model=?, cost_milli=?, finished_at=?, quota_open=0
                   WHERE id=?""",
                (status, payload, lightchain_job or "", model or "", int(cost_milli or 0), now_iso(), job_id),
            )
            self.conn.commit()

    def list_open_ai_jobs(self, business_id: str, member_id: str, limit: int = 40) -> list:
        """Jobs this person started that no page has taken yet."""
        member = str(member_id or "")
        if not member:
            return []
        with self.lock:
            rows = self.conn.execute(
                """SELECT * FROM ai_jobs
                   WHERE business_id=? AND member_id=?
                   ORDER BY created_at DESC LIMIT 80""",
                (business_id, member),
            ).fetchall()
        import ai_jobs
        out = []
        for row in rows:
            kind = str(row["kind"] or "")
            if ai_jobs.skipped_kind(kind):
                continue
            saved_at = str(row["saved_at"] or "") if "saved_at" in row.keys() else ""
            if saved_at.strip():
                continue
            status = str(row["status"] or "")
            raw = row["result_json"] or ""
            note = str(row["note_json"] or "")
            if status in {"queued", "running"}:
                open_row = True
            elif status in {"done", "failed"} and (not ai_jobs.result_taken(raw) or note.strip()):
                open_row = True
            else:
                open_row = False
            if not open_row:
                continue
            started = row["started_at"] or row["created_at"] or ""
            elapsed = 0
            if started and status in {"queued", "running"}:
                try:
                    then = datetime.fromisoformat(str(started).replace("Z", "+00:00"))
                    elapsed = max(0, int((datetime.now(timezone.utc) - then).total_seconds()))
                except ValueError:
                    elapsed = 0
            out.append({
                "id": row["id"],
                "kind": kind,
                "status": status,
                "elapsed_s": elapsed,
                "note": ai_jobs.note_from(row["note_json"] or ""),
            })
            if len(out) >= limit:
                break
        return out

    def get_ai_job(self, business_id: str, job_id: str, consume: bool = False, member_id: str | None = None) -> dict | None:
        """Read one job. A finished result is returned once, then the text is cleared."""
        with self.lock:
            row = self._one(
                "SELECT * FROM ai_jobs WHERE id=? AND business_id=?",
                (job_id, business_id),
            )
            if not row:
                return None
            owner = str(row["member_id"] or "") if "member_id" in row.keys() else ""
            if member_id is not None and owner and owner != str(member_id):
                return None
            result = None
            raw = row["result_json"] or ""
            if raw:
                try:
                    parsed = json.loads(raw)
                except json.JSONDecodeError:
                    parsed = None
                if isinstance(parsed, dict):
                    result = parsed
            if consume and row["status"] in {"done", "failed"} and raw:
                from ai_jobs import fail_leftover
                self.conn.execute(
                    "UPDATE ai_jobs SET result_json=? WHERE id=? AND business_id=?",
                    (fail_leftover(raw), job_id, business_id),
                )
                self.conn.commit()
            return {
                "id": row["id"],
                "business_id": row["business_id"],
                "kind": row["kind"],
                "status": row["status"],
                "result": result,
                "job_id": row["job_id"] or "",
                "model": row["model"] or "",
                "cost_milli": int(row["cost_milli"] or 0),
                "started_at": row["started_at"] or "",
                "finished_at": row["finished_at"] or "",
                "created_at": row["created_at"] or "",
            }

    def save_ai_job(self, business_id: str, job_id: str, member_id: str) -> bool:
        """Remember that a page saved this job. The sweep clears the result later."""
        with self.lock:
            row = self._one(
                "SELECT member_id, saved_at FROM ai_jobs WHERE id=? AND business_id=?",
                (job_id, business_id),
            )
            if not row:
                return False
            owner = str(row["member_id"] or "")
            if owner and owner != str(member_id or ""):
                return False
            if str(row["saved_at"] or "").strip():
                return True
            self.conn.execute(
                "UPDATE ai_jobs SET saved_at=? WHERE id=? AND business_id=?",
                (now_iso(), job_id, business_id),
            )
            self.conn.commit()
            return True

    def _clear_saved_ai_jobs(self, seconds: int = 120) -> int:
        cutoff = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - seconds))
        cur = self.conn.execute(
            """UPDATE ai_jobs SET result_json='', note_json=''
               WHERE IFNULL(saved_at, '') != '' AND saved_at < ?
               AND (IFNULL(result_json, '') != '' OR IFNULL(note_json, '') != '')""",
            (cutoff,),
        )
        return cur.rowcount

    def _clear_untaken_ai_jobs(self, days: int) -> int:
        cutoff = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - days * 86400))
        cur = self.conn.execute(
            """UPDATE ai_jobs SET result_json='', note_json=''
               WHERE status IN ('done', 'failed')
               AND finished_at != '' AND finished_at < ?
               AND (IFNULL(result_json, '') != '' OR IFNULL(note_json, '') != '')""",
            (cutoff,),
        )
        return cur.rowcount

    def sweep_demo(self, days: int = 7) -> int:
        cutoff = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - days * 86400))
        with self.lock:
            self._clear_saved_ai_jobs()
            self._clear_untaken_ai_jobs(days)
            rows = self.conn.execute(
                "SELECT id FROM businesses WHERE mode='demo' AND last_use < ?",
                (cutoff,),
            ).fetchall()
            for row in rows:
                bid = row["id"]
                self._drop_company_rows(bid, keep=frozenset(), keep_pin_lock=False)
                self.conn.execute("DELETE FROM businesses WHERE id=?", (bid,))
                from sample_biller.site import forget_company
                forget_company(bid)
            self._sweep_nonces_locked()
            self._sweep_tasks_locked(cutoff)
            self.conn.execute("DELETE FROM demo_jobs WHERE day < ?", (cutoff[:10],))
            self.conn.execute("DELETE FROM demo_pay_runs WHERE day < ?", (cutoff[:10],))
            self.conn.execute("DELETE FROM demo_pay_tests WHERE day < ?", (cutoff[:10],))
            self.conn.execute("DELETE FROM demo_form_runs WHERE day < ?", (cutoff[:10],))
            self.conn.execute("DELETE FROM demo_summary_runs WHERE day < ?", (cutoff[:10],))
            self.conn.execute("DELETE FROM demo_ask_runs WHERE day < ?", (cutoff[:10],))
            self.conn.execute("DELETE FROM demo_lcai WHERE day < ?", (cutoff[:10],))
            self.conn.execute("DELETE FROM tester_jobs WHERE day < ?", (cutoff[:10],))
            self.conn.execute("DELETE FROM tester_lcai WHERE day < ?", (cutoff[:10],))
            self.conn.commit()
        return len(rows)
