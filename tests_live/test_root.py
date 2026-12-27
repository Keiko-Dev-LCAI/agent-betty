"""Proof on the live demo with the real model.

Skipped unless BETTY_LIVE_URL and a test login are set.
Inputs are new each run. Nothing here is a practice stand-in.
"""

import base64
import hashlib
import json
import os
import re
import secrets
import subprocess
import tempfile
import threading
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
import pytest
from eth_account import Account
from eth_account.messages import encode_defunct

pytestmark = pytest.mark.live

OUT = Path("/tmp/ab-rootfix-live.json")  # noqa: S108  this path is the named scratch file for this check
ZONE = "America/New_York"
TERMS = "2026-12-26-a"
_VOWELS = "aeiou"
_ONSETS = ["br", "cl", "dr", "fl", "gr", "pl", "st", "tr", "n", "m", "l", "r", "s", "v"]


def _word() -> str:
    """A made-up word. It is not a person and not a vendor from the unit tests."""
    parts = []
    for _ in range(2):
        parts.append(secrets.choice(_ONSETS) + secrets.choice(_VOWELS) + secrets.choice(_VOWELS))
    return "".join(parts).capitalize()


def _person() -> str:
    return f"{_word()} {_word()}"


def _money(cents: int) -> str:
    whole, frac = divmod(abs(int(cents)), 100)
    return f"${whole:,}.{frac:02d}"


def _bill(vendor: str, cents: int, today: date) -> str:
    bill_id = "b-" + secrets.token_hex(4)
    invoice = "RF" + secrets.token_hex(3).upper()
    due = (today + timedelta(days=10 + secrets.randbelow(20))).isoformat()
    return bill_id, invoice, f"{bill_id} | {invoice} | {vendor} | due {due} | {_money(cents)} | open"


def _load_key() -> str:
    raw = os.environ.get("BETTY_LIVE_KEY", "").strip()
    if raw:
        return raw if raw.startswith("0x") else "0x" + raw
    path = os.environ.get("BETTY_LIVE_KEY_FILE", "").strip()
    text = Path(path).read_text(encoding="utf-8").strip()
    return text if text.startswith("0x") else "0x" + text


def _wall(row: dict) -> float:
    try:
        start = datetime.strptime(str(row.get("started_at") or ""), "%Y-%m-%dT%H:%M:%SZ")
        end = datetime.strptime(str(row.get("finished_at") or ""), "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return 0
    return max(0, (end - start).total_seconds())


def _pdf(text: str) -> bytes:
    lines = text.splitlines() or [""]
    body = ["BT /F1 11 Tf 72 740 Td 14 TL"]
    for index, line in enumerate(lines):
        safe = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        body.append(f"({safe}) Tj")
        if index != len(lines) - 1:
            body.append("T*")
    body.append("ET")
    stream = "\n".join(body).encode("latin-1", errors="replace")
    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Count 1 /Kids [3 0 R] >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        b"4 0 obj << /Length %d >> stream\n" % len(stream) + stream + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    out = b"%PDF-1.4\n"
    offsets = [0]
    for obj in objects:
        offsets.append(len(out))
        out += obj
    xref = len(out)
    out += f"xref\n0 {len(offsets)}\n".encode()
    out += b"0000000000 65535 f \n"
    for offset in offsets[1:]:
        out += f"{offset:010d} 00000 n \n".encode()
    out += f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    return out


class Live:
    def __init__(self):
        self.url = os.environ["BETTY_LIVE_URL"].rstrip("/")
        self.client = httpx.Client(
            base_url=self.url,
            timeout=httpx.Timeout(180.0, connect=20.0),
            headers={"User-Agent": "curl/8.5.0"},
        )
        self.headers = {}
        self.today = datetime.now(ZoneInfo(ZONE)).date()
        self.notes = []
        self.build = ""

    def close(self):
        self.client.close()
        OUT.write_text(json.dumps({"build": self.build, "today": self.today.isoformat(), "jobs": self.notes}, indent=2), encoding="utf-8")

    def sign_in(self):
        health = self.client.get("/api/health")
        assert health.status_code == 200, health.text
        body = health.json()
        self.build = str(body.get("build") or "")
        expect = os.environ.get("BETTY_EXPECT_BUILD", "").strip()
        if expect:
            assert self.build == expect, body
        assert body.get("mode") == "demo"
        account = Account.from_key(_load_key())
        nonce = self.client.post("/api/auth/nonce", json={"wallet": account.address})
        assert nonce.status_code == 200, nonce.text
        message = nonce.json()["message"]
        signed = Account.sign_message(encode_defunct(text=message), account.key)
        verified = self.client.post("/api/auth/verify", json={
            "wallet": account.address,
            "message": message,
            "signature": signed.signature.hex(),
            "device_id": "live-" + secrets.token_hex(4),
        })
        assert verified.status_code == 200, verified.text
        self.headers = {"Authorization": "Bearer " + verified.json()["token"]}
        agreed = self.client.post("/api/terms", headers=self.headers, json={"version": TERMS, "accepted": [True] * 4})
        assert agreed.status_code == 200, agreed.text

    def health_seconds(self) -> float:
        started = time.perf_counter()
        response = self.client.get("/api/health")
        elapsed = time.perf_counter() - started
        assert response.status_code == 200, response.text
        assert response.json().get("ok") is True
        return elapsed

    def ask(self, question: str, excerpts: str) -> tuple[float, dict]:
        started = time.perf_counter()
        response = self.client.post("/api/ask", headers=self.headers, json={
            "mode": "data",
            "question": question,
            "excerpts": excerpts,
            "tz": ZONE,
            "today": self.today.isoformat(),
        })
        posted = time.perf_counter() - started
        assert response.status_code == 200, response.text
        body = response.json()
        assert body.get("status") == "queued", body
        assert str(body.get("ai_job") or "").startswith("aj-"), body
        return posted, body

    def poll(self, ai_job: str) -> dict:
        deadline = time.time() + 320
        last = {}
        while time.time() < deadline:
            response = self.client.get(f"/api/ai-jobs/{ai_job}", headers=self.headers)
            assert response.status_code == 200, response.text
            last = response.json()
            if last.get("status") in {"done", "failed"}:
                return last
            time.sleep(2)
        raise AssertionError(f"still waiting on {ai_job}: {last}")

    def note(self, kind: str, question: str, row: dict, extra: dict | None = None):
        result = row.get("result") if isinstance(row.get("result"), dict) else {}
        item = {
            "kind": kind,
            "input": question,
            "ai_job": row.get("id"),
            "status": row.get("status"),
            "job_id": result.get("job_id") or row.get("job_id") or "",
            "model": result.get("model") or row.get("model") or "",
            "wall_s": _wall(row),
            "text": result.get("text") or "",
            "draft_event": result.get("draft_event"),
            "bills_used": result.get("bills_used") or [],
            "ok": result.get("ok"),
        }
        if extra:
            item.update(extra)
        self.notes.append(item)
        return item


@pytest.fixture(scope="session")
def live():
    box = Live()
    box.sign_in()
    yield box
    box.close()


def _nth_weekday(today: date, weekday: int, which: int) -> date:
    """which=1 is the coming weekday. which=2 is the one after that."""
    ahead = (weekday - today.weekday()) % 7
    if ahead == 0:
        ahead = 7
    return today + timedelta(days=ahead + 7 * (which - 1))


def _month_end(today: date) -> date:
    if today.month == 12:
        nxt = date(today.year + 1, 1, 1)
    else:
        nxt = date(today.year, today.month + 1, 1)
    return nxt - timedelta(days=1)


def _january_3(today: date) -> date:
    year = today.year + 1 if (today.month, today.day) > (1, 3) else today.year
    return date(year, 1, 3)


def _the_24th(today: date) -> date:
    if today.day <= 24:
        return today.replace(day=24)
    if today.month == 12:
        return date(today.year + 1, 1, 24)
    return date(today.year, today.month + 1, 24)


def test_health_stays_fast_while_three_asks_run(live: Live):
    """Three asks at once. Health stays under a second. The posts return before the model does."""
    print("live: three asks", flush=True)
    questions = [
        f"How many open bills mention {_word()}?",
        f"What is the newest due date for {_word()}?",
        f"Is there an open bill from {_word()} {_word()}?",
    ]
    posted = {}
    errors = []
    lock = threading.Lock()

    def once(question: str):
        try:
            elapsed, body = live.ask(question, "No rows.")
            with lock:
                posted[question] = (elapsed, body["ai_job"])
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=once, args=(question,)) for question in questions]
    for thread in threads:
        thread.start()
    deadline = time.time() + 60
    while any(thread.is_alive() for thread in threads):
        if time.time() > deadline:
            break
        time.sleep(0.05)
    for thread in threads:
        thread.join(timeout=5)
    assert not errors, errors
    assert len(posted) == 3, posted
    samples = []
    seen_running = 0
    rows = {}
    deadline = time.time() + 320
    while time.time() < deadline:
        samples.append(live.health_seconds())
        still = False
        for question, (_elapsed, ai_job) in posted.items():
            response = live.client.get(f"/api/ai-jobs/{ai_job}", headers=live.headers)
            assert response.status_code == 200, response.text
            row = response.json()
            rows[question] = row
            if row.get("status") in {"queued", "running"}:
                still = True
                seen_running += 1
        if not still:
            break
        time.sleep(2)
    else:
        raise AssertionError("asks did not finish")
    assert samples, "no health sample"
    assert all(sample < 1.0 for sample in samples), samples
    assert seen_running >= 1
    slowest = 0
    for question, (elapsed, ai_job) in posted.items():
        assert elapsed < 5, elapsed
        row = rows[question]
        item = live.note("ask-concurrent", question, row, {"post_s": round(elapsed, 3), "health_samples": len(samples), "health_max_s": round(max(samples), 3)})
        assert item["ok"] is True, item
        assert item["job_id"], item
        slowest = max(slowest, item["wall_s"])
    live.notes.append({"kind": "slow-window", "input": "slowest of the three concurrent asks", "wall_s": slowest, "over_100s": slowest > 100})


def test_total_is_shown_and_calendar_phrases_resolve(live: Live):
    """A random two-bill total is shown. Six fresh phrasings get the date, or no card."""
    print("live: total and calendar", flush=True)
    left_vendor, right_vendor = _word() + " Supply", _word() + " Supply"
    left_cents = 1000 + secrets.randbelow(80000)
    right_cents = 1000 + secrets.randbelow(80000)
    _left_id, _left_invoice, left_line = _bill(left_vendor, left_cents, live.today)
    _right_id, _right_invoice, right_line = _bill(right_vendor, right_cents, live.today)
    excerpts = left_line + "\n" + right_line
    expected_sum = _money(left_cents + right_cents)
    who_thu = _person()
    who_weeks = _person()
    goods_jan = _word()
    goods_24 = _word()
    goods_end = _word()
    thursday = _nth_weekday(live.today, 3, 2)
    january = _january_3(live.today)
    two_weeks = live.today + timedelta(days=14)
    the_24 = _the_24th(live.today)
    month_end = _month_end(live.today)
    cases = [
        (
            "total",
            f"What do we get if we add the open amounts for {left_vendor} and {right_vendor} together?",
            excerpts,
            None,
            "",
        ),
        (
            "thursday-after-next",
            f"Book a call with {who_thu} the Thursday after next at 3:30pm",
            "No rows.",
            thursday.isoformat(),
            "15:30",
        ),
        (
            "january-3",
            f"Put the {goods_jan} delivery on the calendar for January 3rd at 9am",
            "No rows.",
            january.isoformat(),
            "09:00",
        ),
        (
            "two-weeks",
            f"Schedule lunch with {who_weeks} in two weeks",
            "No rows.",
            two_weeks.isoformat(),
            "",
        ),
        (
            "the-24th",
            f"Put the {goods_24} check on the calendar for the 24th at 11:00",
            "No rows.",
            the_24.isoformat(),
            "11:00",
        ),
        (
            "month-end",
            f"Put the {goods_end} inspection on the calendar for the end of the month",
            "No rows.",
            month_end.isoformat(),
            "",
        ),
    ]
    failed = []
    for kind, question, data, expect_date, expect_start in cases:
        print("live ask", kind, flush=True)
        _posted, body = live.ask(question, data)
        row = live.poll(body["ai_job"])
        item = live.note(kind, question, row, {"expect_date": expect_date, "expect_sum": expected_sum if kind == "total" else ""})
        problems = []
        if item["ok"] is not True or not item["job_id"]:
            problems.append("missing job")
        if "I couldn't find that" in item["text"]:
            problems.append("hidden")
        card = item["draft_event"]
        if kind == "total":
            plain = item["text"].replace(",", "")
            if card is not None:
                problems.append("card")
            if expected_sum not in item["text"] and f"{(left_cents + right_cents) / 100:.2f}" not in plain:
                problems.append("sum")
        else:
            if not isinstance(card, dict) or card.get("date") != expect_date:
                problems.append("date")
            if expect_start and (not isinstance(card, dict) or card.get("start") != expect_start):
                problems.append("start")
            if not isinstance(card, dict) or not card.get("weekday"):
                problems.append("weekday")
        if problems:
            failed.append({"kind": kind, "problems": problems, "text": item["text"], "card": card, "job_id": item["job_id"]})
    assert not failed, failed


def _strip_stamp(text: str) -> str:
    return re.sub(r"\?v=[A-Za-z0-9._-]+", "", text)


def require_repo_script(name: str, served: str, root: Path) -> None:
    """Refuse a served script whose bytes are not the repo file. Nothing runs it."""
    repo = (root / "static" / "js" / name).read_text(encoding="utf-8")
    served_hash = hashlib.sha256(_strip_stamp(served).encode()).hexdigest()
    repo_hash = hashlib.sha256(_strip_stamp(repo).encode()).hexdigest()
    if served_hash != repo_hash:
        raise RuntimeError(f"refused: {name} does not match the repo")


def test_live_ics_import(live: Live):
    """The script the live site serves converts Z, TZID, and RRULE into local times."""
    print("live: ics", flush=True)
    build = live.build or "0"
    folder = Path(tempfile.mkdtemp(prefix="ab-ics-"))
    root = Path(__file__).resolve().parents[1]
    for name in ("calendar.js", "dates.js", "calendar-math.js", "format.js"):
        response = live.client.get(f"/js/{name}", params={"v": build})
        assert response.status_code == 200, name
        require_repo_script(name, response.text, root)
        text = _strip_stamp(response.text)
        (folder / name).write_text(text, encoding="utf-8")
    title = _word() + " " + _word()
    folded = _word()
    ics = "\r\n".join([
        "BEGIN:VCALENDAR",
        "BEGIN:VEVENT",
        "DTSTART:20261219T190000Z",
        "DTEND:20261219T200000Z",
        f"SUMMARY:{title}",
        "END:VEVENT",
        "BEGIN:VEVENT",
        "DTSTART;TZID=America/Chicago:20261220T090000",
        f"SUMMARY:{folded[:4]}",
        " " + folded[4:],
        "END:VEVENT",
        "BEGIN:VEVENT",
        "DTSTART;TZID=America/New_York:20261221T100000",
        "RRULE:FREQ=WEEKLY;INTERVAL=2;COUNT=3",
        "SUMMARY:Repeat check",
        "END:VEVENT",
        "END:VCALENDAR",
        "",
    ])
    script = folder / "check.mjs"
    script.write_text(
        "import { parseIcs, icsText } from './calendar.js';\n"
        "import { readFileSync } from 'node:fs';\n"
        "const text = readFileSync(process.argv[2], 'utf8');\n"
        "const events = parseIcs(text, 'America/New_York');\n"
        "const written = icsText([{id:'e1', title:'Crate, north; dock', date:'2026-12-31', start:'14:00', end:'15:00'}], 'America/New_York');\n"
        "console.log(JSON.stringify({events, written}));\n",
        encoding="utf-8",
    )
    ics_path = folder / "sample.ics"
    ics_path.write_text(ics, encoding="utf-8")
    ran = subprocess.run(["node", str(script), str(ics_path)], cwd=folder, check=False, capture_output=True, text=True)  # noqa: S603, S607  argument list is written here; the shell is not used; the program name is a fixed tool, not a request value
    assert ran.returncode == 0, ran.stderr
    payload = json.loads(ran.stdout)
    events = payload["events"]
    by_title = {event["title"]: event for event in events}
    zulu = by_title[title]
    assert zulu["date"] == "2026-12-19", zulu
    assert zulu["start"] == "14:00", zulu
    assert zulu["end"] == "15:00", zulu
    chicago = by_title[folded]
    assert chicago["date"] == "2026-12-20", chicago
    assert chicago["start"] == "10:00", chicago
    weekly = by_title["Repeat check"]
    assert weekly["repeat"] == "weekly", weekly
    assert weekly["repeat_interval"] == 2, weekly
    assert weekly["date"] == "2026-12-21", weekly
    assert weekly["start"] == "10:00", weekly
    assert weekly["repeat_until"] == "2027-01-18", weekly
    written = payload["written"]
    assert "DTSTAMP:" in written
    assert "DTSTART;TZID=America/New_York:20261231T140000" in written
    assert "Crate\\, north\\; dock" in written
    live.notes.append({"kind": "ics", "input": "Z + TZID + folded line + RRULE", "events": events, "job_id": "", "from": "live-js"})


def test_a2a_text_and_pdf_are_read(live: Live):
    """A text invoice and a PDF invoice. The job id on the filing is the read."""
    print("live: a2a", flush=True)
    vendor = _word() + " Freight"
    made = live.client.post("/api/agents/partners", headers=live.headers, json={
        "name": vendor + " agent",
        "vendor_id": "v-" + secrets.token_hex(4),
        "vendor_name": vendor,
        "saved_account": "",
        "login_id": "",
    })
    assert made.status_code == 200, made.text
    key = made.json()["key"]
    assert key

    def invoice(amount: str) -> str:
        number = "RF" + secrets.token_hex(3).upper()
        return number, f"INVOICE NO: {number}\nFROM: {vendor}\nHaul {amount}\nTotal {amount}\n"

    def send(text: str, raw: bytes | None, media: str) -> dict:
        parts = []
        if text:
            parts.append({"text": text})
        if raw is not None:
            parts.append({"raw": base64.b64encode(raw).decode(), "mediaType": media, "filename": "invoice.pdf"})
        message = {"messageId": "m-" + secrets.token_hex(4), "role": "ROLE_USER", "parts": parts}
        response = live.client.post(
            "/a2a",
            json={"jsonrpc": "2.0", "id": "1", "method": "SendMessage", "params": {"message": message}},
            headers={"X-Agent-Key": key, "A2A-Version": "1.0"},
        )
        assert response.status_code == 200, response.text[:500]
        return response.json()

    text_number, text_body = invoice(f"{10 + secrets.randbelow(80)}.{secrets.randbelow(100):02d}")
    pdf_number, pdf_body = invoice(f"{10 + secrets.randbelow(80)}.{secrets.randbelow(100):02d}")
    for kind, number, payload in (
        ("a2a-text", text_number, send(text_body, None, "text/plain")),
        ("a2a-pdf", pdf_number, send("", _pdf(pdf_body), "application/pdf")),
    ):
        task = ((payload.get("result") or {}).get("task") or {})
        parts = ((task.get("status") or {}).get("message") or {}).get("parts") or []
        reply = "\n".join(part.get("text") or "" for part in parts)
        inbox = live.client.get("/api/agents/inbox", headers=live.headers)
        assert inbox.status_code == 200, inbox.text
        match = [row for row in inbox.json().get("bills") or [] if row.get("invoice_number") == number]
        assert match, {"reply": reply, "number": number}
        job_id = str(match[0].get("job_id") or "")
        assert job_id, {"reply": reply, "bill": match[0]}
        assert f"Job {job_id}." in reply, reply
        live.notes.append({
            "kind": kind,
            "input": number,
            "job_id": job_id,
            "text": reply,
            "status": match[0].get("status"),
            "flags": match[0].get("flags"),
            "amount_cents": match[0].get("amount_cents"),
        })
