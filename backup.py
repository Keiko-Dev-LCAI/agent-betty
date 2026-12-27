"""Encrypted company backup. The zip holds ciphertext, never PINs or env secrets."""

from __future__ import annotations

import base64
import hashlib
import hmac
import io
import json
import tempfile
import uuid
import zipfile
from datetime import datetime, timezone

import ijson

from chainlog import verify_chain
from limits import ID_RE, MAX_DEPTH, MAX_NODES, RECORD_BODY, depth, loads

PARTS = ("records.json", "members.json", "activity.json", "rules.json")
NEEDED = ("manifest.json",) + PARTS
ARRAY_PARTS = frozenset({"records.json", "members.json", "activity.json"})
FORBIDDEN = ("pay_pin", "session", "lightchain_api_key", "browser_token", "seed")
DEFAULT_CAP = 64 * 1024 * 1024
ZIP_MARGIN = 1024 * 1024
# A real backup of ciphertext barely shrinks. A much steeper expansion is refused
# before the inflater is asked to build it.
MAX_RATIO = 64
RECORD_CAP = MAX_NODES
# One record's JSON. Same ceiling as a record write. Checked on the bytes of
# that record as they arrive, before the record is built.
PER_RECORD = RECORD_BODY
_CHUNK = 64 * 1024


class BackupError(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _dump(value) -> bytes:
    return json.dumps(value, separators=(",", ":"), sort_keys=True).encode("utf-8")


def _backup_key(secret: str) -> bytes:
    """HKDF-SHA256 of the server secret. Salt is the RFC empty salt. Info is only this use."""
    ikm = secret.encode("utf-8")
    salt = b"\x00" * 32
    prk = hmac.new(salt, ikm, hashlib.sha256).digest()
    info = b"backup-chain"
    block = hmac.new(prk, info + b"\x01", hashlib.sha256).digest()
    return block


def _chain_mac(secret: str, head: str, company_id: str) -> str:
    """MAC of backup-v1|business_id|head. The key is not the session secret itself."""
    message = f"backup-v1|{company_id}|{head}".encode("utf-8")
    return hmac.new(_backup_key(secret), message, hashlib.sha256).hexdigest()


def _spool_array(items):
    """Write one JSON array to a temp file and hash it as it arrives. The caller closes the file."""
    handle = tempfile.TemporaryFile()
    hasher = hashlib.sha256()
    count = 0
    head = ""

    def emit(data: bytes) -> None:
        hasher.update(data)
        handle.write(data)

    try:
        emit(b"[")
        first = True
        for item in items or []:
            if not isinstance(item, dict) and callable(getattr(item, "keys", None)):
                item = dict(item)
            if not first:
                emit(b",")
            first = False
            emit(_dump(item))
            count += 1
            if isinstance(item, dict) and "entry_hash" in item:
                head = str(item.get("entry_hash") or "")
        emit(b"]")
        handle.seek(0)
        return handle, hasher.hexdigest(), count, head
    except Exception:
        handle.close()
        raise


def build_zip(snapshot: dict, build: str, secret: str = "", company_id: str = "", mode: str = "") -> bytes:
    blob = io.BytesIO()
    _write_archive(blob, snapshot, build, secret, company_id, mode)
    return blob.getvalue()


def write_zip(snapshot: dict, path, build: str, secret: str = "", company_id: str = "", mode: str = "") -> None:
    """Write the backup to a file, one piece at a time."""
    with open(path, "wb") as handle:
        _write_archive(handle, snapshot, build, secret, company_id, mode)


def _paper_meta(snapshot: dict):
    """Hash paper pieces without keeping them. None when this backup has no paper part."""
    if "papers" not in snapshot:
        return None
    papers = snapshot.get("papers") or []
    getter = snapshot.get("paper_piece")
    digest = hashlib.sha256()
    count = 0
    for paper in papers:
        if not isinstance(paper, dict):
            continue
        for piece in paper.get("pieces") or []:
            if not isinstance(piece, dict) or getter is None:
                continue
            raw = getter(paper.get("id"), piece.get("part"), piece.get("n")) or b""
            if not isinstance(raw, (bytes, bytearray)):
                raw = b""
            digest.update(raw)
            count += 1
    body = {
        "papers": papers,
        "pieces_sha256": digest.hexdigest(),
        "pieces": count,
    }
    if "drawers" in snapshot:
        body["drawers"] = snapshot.get("drawers") or []
    if "hurry" in snapshot:
        body["hurry"] = snapshot.get("hurry") or {"groups": [], "cards": []}
    if "codes" in snapshot:
        body["codes"] = snapshot.get("codes") or []
    return _dump(body)


def _write_archive(blob, snapshot: dict, build: str, secret: str, company_id: str, mode: str) -> None:
    records = snapshot.get("records") or []
    members = snapshot.get("members") or []
    rules = snapshot.get("rules") or {}
    activity_file, activity_sha, activity_count, head = _spool_array(snapshot.get("activity") or [])
    try:
        parts = {
            "records.json": _dump(records),
            "members.json": _dump(members),
            "rules.json": _dump(rules),
        }
        paper_body = _paper_meta(snapshot)
        manifest = {
            "build": build,
            "exported_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "counts": {
                "records": len(records),
                "members": len(members),
                "activity": activity_count,
                "auto_rules": len(rules.get("auto_rules") or []),
                "schedules": len(rules.get("schedules") or []),
            },
            "sha256": {name: _sha(raw) for name, raw in parts.items()},
            "chain_head": head,
        }
        manifest["sha256"]["activity.json"] = activity_sha
        if paper_body is not None:
            manifest["sha256"]["papers.json"] = _sha(paper_body)
            manifest["counts"]["papers"] = len(snapshot.get("papers") or [])
        export_id = uuid.uuid4().hex
        manifest["export_id"] = export_id
        if company_id:
            manifest["business_id"] = company_id
        if mode:
            manifest["mode"] = str(mode)
            if str(mode) == "demo":
                from demopolicy import PRETEND_MONEY
                manifest["notice"] = PRETEND_MONEY
        if secret and company_id:
            manifest["chain_sig"] = _chain_mac(secret, head, company_id)
        found = []
        _secret_keys({"members": members, "rules": rules}, found)
        if found:
            raise BackupError("The backup builder tried to include a secret.")
        with zipfile.ZipFile(blob, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("manifest.json", _dump(manifest))
            archive.writestr("records.json", parts["records.json"])
            archive.writestr("members.json", parts["members.json"])
            with archive.open("activity.json", "w") as dest:
                while True:
                    chunk = activity_file.read(_CHUNK)
                    if not chunk:
                        break
                    dest.write(chunk)
            archive.writestr("rules.json", parts["rules.json"])
            if paper_body is not None:
                archive.writestr("papers.json", paper_body)
                getter = snapshot.get("paper_piece")
                for paper in snapshot.get("papers") or []:
                    if not isinstance(paper, dict) or getter is None:
                        continue
                    for piece in paper.get("pieces") or []:
                        if not isinstance(piece, dict):
                            continue
                        raw = getter(paper.get("id"), piece.get("part"), piece.get("n")) or b""
                        name = _piece_name(paper.get("id"), piece.get("part"), piece.get("n"))
                        archive.writestr(name, raw)
    finally:
        activity_file.close()


def _read_papers(archive: zipfile.ZipFile, hashes: dict, budget: int):
    """Small paper parts come back with the backup. A huge cabinet is restored from the file, not here.

    The second value only contains keys that were in the file. An older backup
    does not clear drawers, cards, or codes that were added later.
    """
    if "papers.json" not in archive.namelist():
        return [], {}
    limit = min(max(0, int(budget)), 8 * 1024 * 1024)
    body = _read_part(archive, "papers.json", limit or 1)
    if hashes.get("papers.json") != _sha(body):
        raise BackupError("That backup's manifest does not match its contents.")
    loaded = _load_json(body)
    if not isinstance(loaded, dict):
        raise BackupError("That backup is not readable.")
    papers = loaded.get("papers") or []
    if not isinstance(papers, list):
        raise BackupError("That backup is not readable.")
    wanted = str(loaded.get("pieces_sha256") or "")
    digest = hashlib.sha256()
    total = 0
    present = set()
    for info in archive.infolist():
        name = info.filename
        if not name.startswith("paper/"):
            continue
        size = int(info.file_size or 0)
        if size < 0 or size > 32 * 1024 or total > (8 * 1024 * 1024) - size:
            raise BackupError("That backup is too large.")
        total += size
        present.add(name)
    for paper in papers:
        if not isinstance(paper, dict):
            raise BackupError("That backup is not readable.")
        for piece in paper.get("pieces") or []:
            if not isinstance(piece, dict):
                raise BackupError("That backup is not readable.")
            name = _piece_name(paper.get("id"), piece.get("part"), piece.get("n"))
            if name not in present:
                raise BackupError("That backup is missing a part.")
            raw = _read_part(archive, name, 32 * 1024)
            digest.update(raw)
            piece["ciphertext"] = base64.b64encode(raw).decode("ascii")
    if wanted and wanted != digest.hexdigest():
        raise BackupError("That backup's manifest does not match its contents.")
    extra = {}
    if "drawers" in loaded:
        drawers = loaded.get("drawers")
        if not isinstance(drawers, list):
            raise BackupError("That backup is not readable.")
        extra["drawers"] = drawers
    if "hurry" in loaded:
        hurry = loaded.get("hurry")
        if not isinstance(hurry, dict):
            raise BackupError("That backup is not readable.")
        extra["hurry"] = hurry
    if "codes" in loaded:
        codes = loaded.get("codes")
        if not isinstance(codes, list):
            raise BackupError("That backup is not readable.")
        extra["codes"] = codes
    return papers, extra


def _piece_name(paper_id, part, n) -> str:
    text = str(paper_id or "")
    kind = str(part or "")
    if ID_RE.fullmatch(text) is None or kind not in {"card", "text", "content", "note"}:
        raise BackupError("That backup is not readable.")
    if isinstance(n, bool) or not isinstance(n, int) or n < 0 or n > 800:
        raise BackupError("That backup is not readable.")
    return f"paper/{text}/{kind}/{n}.bin"


def _secret_keys(value, found: list) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            if any(word in str(key).lower() for word in FORBIDDEN):
                found.append(str(key))
            _secret_keys(item, found)
    elif isinstance(value, list):
        for item in value:
            _secret_keys(item, found)


def _read_part(archive: zipfile.ZipFile, name: str, budget: int) -> bytes:
    """Stop on the declared size, then count bytes. Never read past the budget."""
    info = archive.getinfo(name)
    declared = int(info.file_size or 0)
    packed = int(info.compress_size or 0)
    if declared < 0 or declared > budget or _over_ratio(declared, packed):
        raise BackupError("That backup is too large.")
    limit = declared if declared else budget
    scan = None
    if name in ARRAY_PARTS:
        scan = _ArrayScan(PER_RECORD if name == "records.json" else 0)
    got = bytearray()
    with archive.open(name, "r") as handle:
        while len(got) < limit:
            block = handle.read(min(_CHUNK, limit - len(got)))
            if not block:
                break
            if scan is not None:
                scan.feed(block)
            got.extend(block)
        if handle.read(1):
            raise BackupError("That backup is too large.")
    if len(got) > budget:
        raise BackupError("That backup is too large.")
    return bytes(got)


def _load_json(raw: bytes):
    try:
        return loads(raw)
    except ValueError as exc:
        if str(exc) == "shape":
            raise BackupError("That backup is too large.") from exc
        raise BackupError("That backup is not readable.") from exc


def _log_note(secret: str, manifest: dict, activity: list, anchor_heads, company_id: str = "") -> str:
    head = ""
    if activity and isinstance(activity[-1], dict):
        head = str(activity[-1].get("entry_hash") or "")
    manifest = manifest or {}
    sig = str(manifest.get("chain_sig") or "")
    file_company = str(manifest.get("business_id") or "")
    export_id = str(manifest.get("export_id") or "")
    if secret and file_company and export_id:
        mac = _chain_mac(secret, head, file_company)
        if len(sig) == len(mac) and hmac.compare_digest(mac, sig):
            if company_id and file_company != company_id:
                return "from another company"
            if company_id and file_company == company_id:
                return "log signed by this server"
    if head and anchor_heads and head in set(anchor_heads):
        return "log anchored on Lightchain"
    return "log copied from the file"


def _over_ratio(size: int, packed: int) -> bool:
    """A small part may compress well. A large part may not expand without a bound."""
    return packed > 0 and size > ZIP_MARGIN and size > MAX_RATIO * packed


def _inflate_ceiling(cap: int, stored: int | None) -> int:
    """Uncompressed bytes this company could have written, plus a margin for the JSON text."""
    ceiling = cap + ZIP_MARGIN
    if stored is None:
        return ceiling
    kept = max(0, int(stored))
    margin = ZIP_MARGIN if kept < ZIP_MARGIN else kept
    return min(ceiling, kept + margin)


class _ArrayScan:
    """Count top-level array elements while the bytes arrive. Stop before objects are built."""

    def __init__(self, per_record: int = 0) -> None:
        self.count = 0
        self.depth = 0
        self.in_str = False
        self.escape = False
        self.per_record = per_record
        self.index = 0
        self.record_at: int | None = None

    def feed(self, block: bytes) -> None:
        per = self.per_record
        for byte in block:
            closed = False
            if self.in_str:
                if self.escape:
                    self.escape = False
                elif byte == 0x5C:
                    self.escape = True
                elif byte == 0x22:
                    self.in_str = False
            elif byte > 0x20:
                if byte == 0x22:
                    self.in_str = True
                elif byte == 0x7B or byte == 0x5B:
                    if self.depth == 1 and byte == 0x7B:
                        self.count += 1
                        if self.count > RECORD_CAP:
                            raise BackupError("That backup is too large.")
                        self.record_at = self.index
                    self.depth += 1
                elif byte == 0x7D or byte == 0x5D:
                    if self.depth:
                        self.depth -= 1
                    closed = byte == 0x7D and self.depth == 1
            self.index += 1
            if per and self.record_at is not None and self.index - self.record_at > per:
                raise BackupError("That backup is too large.")
            if closed:
                self.record_at = None


def _bad_float(value) -> bool:
    if isinstance(value, float):
        return value != value or value in (float("inf"), float("-inf"))
    if isinstance(value, dict):
        return any(_bad_float(item) for item in value.values())
    if isinstance(value, list):
        return any(_bad_float(item) for item in value)
    return False


def _load_records(raw: bytes, blob_cap: int) -> list:
    """Read records one at a time. Count and size caps already ran on the bytes."""
    if not raw.lstrip().startswith(b"["):
        raise BackupError("That backup is not readable.")
    rows = []
    total = 0
    try:
        for row in ijson.items(io.BytesIO(raw), "item", use_float=True):
            if not isinstance(row, dict) or depth(row) > MAX_DEPTH or _bad_float(row):
                raise BackupError("That backup is not readable.")
            rows.append(row)
            if len(rows) > RECORD_CAP:
                raise BackupError("That backup is too large.")
            total += len(str(row.get("ciphertext") or "")) + len(str(row.get("secret_ciphertext") or ""))
            if total > blob_cap:
                raise BackupError("That backup is too large.")
    except BackupError:
        raise
    except Exception as exc:
        raise BackupError("That backup is not readable.") from exc
    return rows


def screen_payload(payload: dict, *, kinds, blob_cap: int) -> None:
    """Refuse a backup the app could not have written: bad kind, bad id, or over the blob cap."""
    records = payload.get("records") or []
    if not isinstance(records, list):
        raise BackupError("That backup is not readable.")
    total = 0
    for row in records:
        if not isinstance(row, dict):
            raise BackupError("That backup is not readable.")
        kind = str(row.get("kind") or "")
        if kind not in kinds:
            raise BackupError("That backup has a record type this app does not use.")
        rec_id = str(row.get("id") or "")
        if ID_RE.fullmatch(rec_id) is None:
            raise BackupError("That backup has a record id this app does not use.")
        cipher = str(row.get("ciphertext") or "")
        total += len(cipher) + len(str(row.get("secret_ciphertext") or ""))
        if total > blob_cap:
            raise BackupError("That backup is too large.")
    rules = payload.get("rules") if isinstance(payload.get("rules"), dict) else {}
    for bucket in ("auto_rules", "schedules"):
        for row in rules.get(bucket) or []:
            if not isinstance(row, dict):
                continue
            rec_id = str(row.get("id") or "")
            if rec_id and ID_RE.fullmatch(rec_id) is None:
                raise BackupError("That backup has a record id this app does not use.")


def read_zip(raw: bytes, *, limit: int | None = None, secret: str = "", anchor_heads=None, kinds=None, company_id: str = "", stored: int | None = None) -> dict:
    if not raw or len(raw) > 20 * 1024 * 1024:
        raise BackupError("That backup is empty or too large.")
    cap = DEFAULT_CAP if limit is None else int(limit)
    if cap < 1:
        raise BackupError("That backup is too large.")
    ceiling = _inflate_ceiling(cap, stored)
    try:
        archive = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile as exc:
        raise BackupError("That file is not a Betty backup.") from exc
    names = set(archive.namelist())
    if any(name not in names for name in NEEDED):
        raise BackupError("That backup is missing a part.")
    declared = 0
    for name in NEEDED:
        info = archive.getinfo(name)
        size = int(info.file_size or 0)
        packed = int(info.compress_size or 0)
        if size < 0 or size > ceiling or _over_ratio(size, packed) or declared > ceiling - size:
            raise BackupError("That backup is too large.")
        declared += size
    remaining = ceiling
    bodies = {}
    for name in NEEDED:
        body = _read_part(archive, name, remaining)
        remaining -= len(body)
        bodies[name] = body
    try:
        manifest = _load_json(bodies["manifest.json"])
        if not isinstance(manifest, dict):
            raise BackupError("That backup is not readable.")
        hashes = manifest.get("sha256") or {}
        parts = {name: bodies[name] for name in PARTS}
        for name, body in parts.items():
            if hashes.get(name) != _sha(body):
                raise BackupError("That backup's manifest does not match its contents.")
        activity = _load_json(parts["activity.json"])
        records = _load_records(parts["records.json"], cap)
        members = _load_json(parts["members.json"])
        rules = _load_json(parts["rules.json"])
        if not isinstance(activity, list) or any(not isinstance(row, dict) for row in activity):
            raise BackupError("That backup is not readable.")
        if not verify_chain(activity):
            raise BackupError("That backup's activity log does not check out.")
        if not isinstance(records, list) or not isinstance(members, list) or not isinstance(rules, dict):
            raise BackupError("That backup is not readable.")
        if any(not isinstance(row, dict) for row in records) or any(not isinstance(row, dict) for row in members):
            raise BackupError("That backup is not readable.")
        papers, extra = _read_papers(archive, hashes, remaining)
    except BackupError:
        raise
    except Exception as exc:
        raise BackupError("That backup is not readable.") from exc
    parsed = {
        "manifest": manifest,
        "records": records,
        "members": members,
        "activity": activity,
        "rules": rules,
        "papers": papers,
    }
    for key, value in extra.items():
        parsed[key] = value
    if kinds is not None:
        screen_payload(parsed, kinds=kinds, blob_cap=cap)
    counts = manifest.get("counts") or {}
    note = _log_note(secret, manifest, activity, anchor_heads, company_id)
    parsed["other_company"] = note == "from another company"
    parsed["summary"] = (
        f"{int(counts.get('records') or len(records))} records, {note}, "
        f"from build {manifest.get('build') or '?'} on {str(manifest.get('exported_at') or '')[:10]}"
    )
    return parsed
