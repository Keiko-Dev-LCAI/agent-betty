"""One real-life run: 15 jobs, 11 situations, one table.

The walks stay in their own files. This command starts those parts, reads the
cells they report, and prints every cell. A cell with no report is NOT WALKED.
"""

from __future__ import annotations

import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PYTHON = os.environ.get("AB_PYTHON") or "/tmp/ab-venv/bin/python"


def _heavy_lock() -> Path:
    # The lock sits beside a temp directory whose name starts with a dot.
    chosen = os.environ.get("AB_HEAVY_LOCK")
    if chosen:
        return Path(chosen)
    temp = Path(os.environ.get("TMPDIR") or "/tmp")
    parent = temp.parent if temp.name.startswith(".") else temp
    return parent / ".heavy-tests.lock"


LOCK = _heavy_lock()
LOG_DIR = Path(os.environ.get("TMPDIR") or "/tmp") / "ab5" / "reallife-parts"
TABLE_PATH = Path(os.environ.get("TMPDIR") or "/tmp") / "ab5" / "reallife-table.md"
PASS_FILE = ROOT / "real-life.passed"
BROWSER_CAP = 4
PART_LIMIT_S = 40 * 60

JOBS = (
    "first visit and tour",
    "sign in and set up",
    "add a vendor",
    "add a bill by hand",
    "read a bill from a PDF and from a picture",
    "approve",
    "pay",
    "autopay on",
    "ask",
    "fill a form",
    "a helper makes a draft",
    "a paper goes into a drawer",
    "match a bank file",
    "write a message",
    "invite a person",
)

SITUATIONS = (
    (1, "three companies at once"),
    (2, "a slow model"),
    (3, "the model fails once"),
    (4, "the model fails every time"),
    (5, "the server stops and starts"),
    (6, "refresh, close, and a second tab"),
    (7, "the button pressed twice"),
    (8, "390, 1366 and 1920"),
    (9, "the day's limit"),
    (10, "the screen locks, then sign in again"),
    (11, "a week later"),
)

# The tour ends before a company exists, so these two cells do not apply.
DOES_NOT_APPLY = {
    ("first visit and tour", 10): "the tour has no company, so there is no desk to lock",
    ("first visit and tour", 11): "the tour has no company, so there is no week later",
}

READ_JOB = "read a bill from a PDF and from a picture"
MID_JOBS = {READ_JOB, "ask", "match a bank file"}
MID_TEXT = "the server stopped while the model was working"

SITUATION_BY_TEXT = {
    "three companies at once": 1,
    "a slow model": 2,
    "the model fails once": 3,
    "a model that fails once": 3,
    "the model fails every time": 4,
    "a model that always fails": 4,
    "the server stopped and started": 5,
    "the server stops and starts": 5,
    MID_TEXT: 5,
    "the day's limit": 9,
    "the day's limit reached": 9,
    "button pressed twice": 7,
    "the button pressed twice": 7,
}

JOB_ALIASES = {name.casefold(): name for name in JOBS}
JOB_ALIASES["read a bill from a pdf"] = READ_JOB
JOB_ALIASES["read a bill from a picture"] = READ_JOB

PIECE_WORDS = {
    "refresh": "a refresh",
    "close": "closing for a minute",
    "tab": "a second tab",
    "twice": "the button pressed twice",
    "pdf": "the PDF",
    "picture": "the picture",
    "pdf-refresh": "a refresh of the PDF",
    "pdf-close": "closing the PDF for a minute",
    "pdf-tab": "a second tab of the PDF",
    "pdf-twice": "the PDF button pressed twice",
    "picture-refresh": "a refresh of the picture",
    "picture-close": "closing the picture for a minute",
    "picture-tab": "a second tab of the picture",
    "picture-twice": "the picture button pressed twice",
}

# Window 3 reports situation 6 and 7 as separate tests. The names are the
# test suffixes in tests/real_life_w3.py.
W3_FILE = "tests/real_life_w3.py"
W3_CELLS = (
    ("tour_refresh_keeps_the_step", "first visit and tour", 6, "refresh"),
    ("tour_close_and_open_after_a_minute", "first visit and tour", 6, "close"),
    ("tour_second_tab_stays_on_the_first_page", "first visit and tour", 6, "tab"),
    ("tour_start_pressed_twice", "first visit and tour", 7, "twice"),
    ("paper_refresh_asks_then_saves_one", "a paper goes into a drawer", 6, "refresh"),
    ("paper_close_and_open_after_a_minute", "a paper goes into a drawer", 6, "close"),
    ("paper_second_tab_shows_one", "a paper goes into a drawer", 6, "tab"),
    ("paper_save_pressed_twice", "a paper goes into a drawer", 7, "twice"),
    ("bank_refresh_then_one_match", "match a bank file", 6, "refresh"),
    ("bank_close_and_open_after_a_minute", "match a bank file", 6, "close"),
    ("bank_second_tab_shows_one", "match a bank file", 6, "tab"),
    ("bank_save_pressed_twice", "match a bank file", 7, "twice"),
    ("picture_refresh_then_one_bill", READ_JOB, 6, "picture-refresh"),
    ("picture_close_and_open_after_a_minute", READ_JOB, 6, "picture-close"),
    ("picture_second_tab_shows_one", READ_JOB, 6, "picture-tab"),
    ("picture_confirm_pressed_twice", READ_JOB, 7, "picture-twice"),
    ("pdf_refresh_then_one_bill", READ_JOB, 6, "pdf-refresh"),
    ("pdf_close_and_open_after_a_minute", READ_JOB, 6, "pdf-close"),
    ("pdf_second_tab_shows_one", READ_JOB, 6, "pdf-tab"),
    ("pdf_confirm_pressed_twice", READ_JOB, 7, "pdf-twice"),
    ("vendor_refresh_asks_then_saves_one", "add a vendor", 6, "refresh"),
    ("vendor_close_and_open_after_a_minute", "add a vendor", 6, "close"),
    ("vendor_second_tab_shows_one", "add a vendor", 6, "tab"),
    ("bill_refresh_asks_then_saves_one", "add a bill by hand", 6, "refresh"),
    ("bill_close_and_open_after_a_minute", "add a bill by hand", 6, "close"),
    ("bill_second_tab_shows_one", "add a bill by hand", 6, "tab"),
    ("message_refresh_asks_then_sends_one", "write a message", 6, "refresh"),
    ("message_close_and_open_after_a_minute", "write a message", 6, "close"),
    ("message_second_tab_shows_one", "write a message", 6, "tab"),
    ("message_send_pressed_twice", "write a message", 7, "twice"),
    ("invite_refresh_asks_then_adds_one", "invite a person", 6, "refresh"),
    ("invite_close_and_open_after_a_minute", "invite a person", 6, "close"),
    ("invite_second_tab_shows_one", "invite a person", 6, "tab"),
    ("invite_pressed_twice", "invite a person", 7, "twice"),
    ("sign_in_refresh_then_one_desk", "sign in and set up", 6, "refresh"),
    ("sign_in_close_and_open_after_a_minute", "sign in and set up", 6, "close"),
    ("sign_in_second_tab_stays_on_the_first_page", "sign in and set up", 6, "tab"),
    ("sign_in_pressed_twice", "sign in and set up", 7, "twice"),
    ("pay_stays_on_every_page", "pay", 6, "refresh"),
    ("pay_close_and_open_after_a_minute", "pay", 6, "close"),
    ("pay_second_tab_shows_one", "pay", 6, "tab"),
    ("pay_pressed_twice", "pay", 7, "twice"),
    ("approve_refresh_shows_one", "approve", 6, "refresh"),
    ("approve_close_and_open_after_a_minute", "approve", 6, "close"),
    ("approve_second_tab_shows_one", "approve", 6, "tab"),
    ("approve_pressed_twice", "approve", 7, "twice"),
    ("form_refresh_then_one_row", "fill a form", 6, "refresh"),
    ("form_close_and_open_after_a_minute", "fill a form", 6, "close"),
    ("form_second_tab_shows_one", "fill a form", 6, "tab"),
    ("form_submit_pressed_twice", "fill a form", 7, "twice"),
    ("autopay_refresh_while_working", "autopay on", 6, "refresh"),
    ("autopay_close_and_open_after_a_minute", "autopay on", 6, "close"),
    ("autopay_second_tab_shows_one", "autopay on", 6, "tab"),
    ("autopay_pressed_twice", "autopay on", 7, "twice"),
    ("ask_refresh_while_working", "ask", 6, "refresh"),
    ("ask_close_and_open_after_a_minute", "ask", 6, "close"),
    ("ask_second_tab_shows_one", "ask", 6, "tab"),
    ("ask_pressed_twice", "ask", 7, "twice"),
    ("helper_refresh_before_save", "a helper makes a draft", 6, "refresh"),
    ("helper_close_and_open_after_a_minute", "a helper makes a draft", 6, "close"),
    ("helper_second_tab_shows_one", "a helper makes a draft", 6, "tab"),
    ("helper_pressed_twice", "a helper makes a draft", 7, "twice"),
)

W3_BY_NODEID = {
    f"{W3_FILE}::test_{suffix}": (job, situation, piece)
    for suffix, job, situation, piece in W3_CELLS
}

SCREEN_FILE = "tests/test_real_life_screens.py"
SCREEN_TESTS = (
    "test_screen_fill_form",
    "test_screen_tour",
    "test_screen_approve",
    "test_screen_pay",
    "test_screen_autopay",
    "test_screen_ask",
    "test_screen_helper",
    "test_screen_pdf",
    "test_screen_picture",
    "test_screen_paper",
    "test_screen_sign_in",
    "test_screen_invite",
    "test_screen_vendor",
    "test_screen_hand_bill",
    "test_screen_message",
    "test_screen_bank",
)

WALK5 = (
    ("w5-three", 3, "tests/test_real_life_walk5.py::test_three_companies"),
    ("w5b-three", 3, "tests/test_real_life_walk5b.py::test_five_three"),
    ("w5-slow", 1, "tests/test_real_life_walk5.py::test_slow_model"),
    ("w5b-slow", 1, "tests/test_real_life_walk5b.py::test_five_slow"),
    ("w5-once", 1, "tests/test_real_life_walk5.py::test_fails_once"),
    ("w5-always", 1, "tests/test_real_life_walk5.py::test_fails_always"),
    ("w5-limit", 1, "tests/test_real_life_walk5.py::test_days_limit"),
    ("w5-restart", 1, "tests/test_real_life_walk5.py::test_server_restarts"),
    ("w5b-once", 1, "tests/test_real_life_walk5b.py::test_five_once"),
    ("w5b-always", 1, "tests/test_real_life_walk5b.py::test_five_always"),
    ("w5b-limit", 1, "tests/test_real_life_walk5b.py::test_five_limit"),
    ("w5b-restart", 1, "tests/test_real_life_walk5b.py::test_five_restart"),
    ("w5b-mid", 1, "tests/test_real_life_walk5b.py::test_five_mid_model"),
)


def needed_pieces(job: str, situation: int) -> tuple[str, ...]:
    """Pieces that must all be reported before this cell counts as walked."""
    if job == READ_JOB and situation == 6:
        return (
            "pdf-refresh", "pdf-close", "pdf-tab",
            "picture-refresh", "picture-close", "picture-tab",
        )
    if job == READ_JOB and situation == 7:
        return ("pdf-twice", "picture-twice")
    if job == READ_JOB and situation in (8, 10, 11):
        return ("pdf", "picture")
    if situation == 6:
        return ("refresh", "close", "tab")
    if situation == 7:
        return ("twice",)
    return ()


def owner_for(situation: int) -> str:
    if situation in (6, 7):
        return "window 3"
    if situation in (8, 10, 11):
        return "window 2"
    return "window 5"


def classify_job(name: str) -> tuple[str, str]:
    key = " ".join(str(name or "").split()).casefold()
    if key == "read a bill from a pdf":
        return READ_JOB, "pdf"
    if key == "read a bill from a picture":
        return READ_JOB, "picture"
    canonical = JOB_ALIASES.get(key)
    if not canonical:
        return "", ""
    return canonical, ""


def situation_number(text: str) -> int:
    raw = str(text or "").strip()
    if raw.isdigit():
        return int(raw)
    return SITUATION_BY_TEXT.get(raw.casefold(), 0)


def redact(text: str) -> str:
    """Drop wallets, amounts, and paper ids before a reason is shown."""
    cleaned = str(text or "")
    cleaned = re.sub(r"0x[0-9a-fA-F]+", "a wallet", cleaned)
    cleaned = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "an email", cleaned)
    cleaned = re.sub(r"\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}", "a phone", cleaned)
    cleaned = re.sub(r"\$\s?\d[\d,]*\.\d{2}", "an amount", cleaned)
    cleaned = re.sub(r"\b\d+\.\d{2}\b", "an amount", cleaned)
    cleaned = re.sub(r"\b[A-Z]{1,4}-\d{2,6}\b", "a paper", cleaned)
    cleaned = re.sub(r"\b[A-Z]{2,}\d{3,}\b", "a paper", cleaned)
    cleaned = re.sub(r"\b\d{6}\b", "a number", cleaned)
    cleaned = cleaned.replace("|", "/")
    return " ".join(cleaned.split())[:160]


def _apply_429(result: str, reason: str) -> tuple[str, str]:
    """A real 429 answer is a fault of the walk. Digits inside an id are not."""
    if re.search(r"(?<![A-Za-z0-9])429(?![A-Za-z0-9])", f"{result} {reason}"):
        return "FAILED", "the walk was answered 429; ask slower"
    if result not in ("PASSED", "FAILED", "NOT WALKED"):
        return "FAILED", "the walk reported a result that is not one of the three"
    return result, reason


def _split_report(body: str) -> list[str] | None:
    """Split a cell line. A trailing pipe with no reason stays an empty reason."""
    if body.endswith(" |"):
        body += " "
    parts = [part.strip() for part in body.split(" | ", 4)]
    if len(parts) < 3:
        return None
    result = parts[2]
    if result.endswith("|"):
        result = result[:-1].strip()
        if len(parts) == 3:
            parts.append("")
        parts[2] = result
    return parts


def parse_line(line: str, owner: str) -> dict | None:
    """One reported cell, or None when the line is not a cell.

    Pytest prints the test path on the same line as the first report, so the
    report may sit after that path. A report is accepted wherever it sits.
    """
    text = line.strip()
    found_at = None
    kind = ""
    for prefix in ("ROW ", "SCREEN ", "CALM "):
        at = text.find(prefix)
        if at >= 0 and (found_at is None or at < found_at):
            found_at = at
            kind = prefix.strip()
    if kind:
        body = text[found_at + len(kind) + 1:]
        parts = _split_report(body)
        if not parts:
            return None
        if kind == "CALM" and parts[1].casefold() != "button pressed twice":
            return None
        job, piece = classify_job(parts[0])
        number = situation_number(parts[1])
        if not job or not number:
            return None
        if parts[1].strip().casefold() == "button pressed twice" and not piece:
            piece = "twice"
        detail = parts[3] if len(parts) > 3 else ""
        result, reason = _apply_429(parts[2].strip(), detail)
        return {
            "job": job,
            "situation": number,
            "piece": piece,
            "result": result,
            "reason": reason,
            "mid": parts[1].strip() == MID_TEXT and job in MID_JOBS,
            "owner": owner,
        }
    matched = re.search(
        r"(tests/\S+?\.py::test_\S+)\s+(PASSED|FAILED|ERROR|SKIPPED)\b",
        text,
    )
    if not matched:
        matched = re.search(
            r"\b(PASSED|FAILED|ERROR|SKIPPED)\s+(tests/\S+?\.py::test_\S+)",
            text,
        )
        if matched:
            nodeid, outcome = matched.group(2), matched.group(1)
        else:
            return None
    else:
        nodeid, outcome = matched.group(1), matched.group(2)
    nodeid = nodeid.split("[", 1)[0]
    mapped = W3_BY_NODEID.get(nodeid)
    if not mapped:
        return None
    job, number, piece = mapped
    if outcome == "PASSED":
        result, reason = "PASSED", ""
    elif outcome == "SKIPPED":
        result, reason = "NOT WALKED", "the walk skipped this cell"
    else:
        result, reason = "FAILED", "the walk failed"
    if "429" in text:
        result, reason = _apply_429(result, text)
    return {
        "job": job,
        "situation": number,
        "piece": piece,
        "result": result,
        "reason": reason,
        "mid": False,
        "owner": owner or "window 3",
    }


def _summary_counts(text: str) -> dict[str, int]:
    """The last pytest summary line, such as '1 passed' or '1 failed'."""
    counts: dict[str, int] = {}
    for line in str(text or "").splitlines():
        if "====" not in line:
            continue
        found = {
            word: int(num)
            for num, word in re.findall(r"(\d+)\s+(passed|failed|errors?|skipped)\b", line)
        }
        if found:
            counts = found
    return counts


def w3_report(nodeid: str, text: str) -> dict | None:
    """One window-3 cell from that part's own pytest summary.

    Pytest 9 with -s prints 'tests/real_life_w3.py .' and then '1 passed' or
    '1 failed'. It does not print the node id beside PASSED. A log with no
    summary is not a pass.
    """
    mapped = W3_BY_NODEID.get(str(nodeid or "").split("[", 1)[0])
    if not mapped:
        return None
    counts = _summary_counts(text)
    if not counts:
        return None
    job, number, piece = mapped
    failed = counts.get("failed", 0) + counts.get("error", 0) + counts.get("errors", 0)
    if failed:
        reason = "the walk failed"
        for line in str(text or "").splitlines():
            stripped = line.strip()
            if stripped.startswith("E "):
                reason = stripped[2:].strip()
                break
        result, reason = _apply_429("FAILED", reason)
    elif counts.get("skipped"):
        result, reason = "NOT WALKED", "the walk skipped this cell"
    elif counts.get("passed"):
        result, reason = "PASSED", ""
    else:
        return None
    return {
        "job": job,
        "situation": number,
        "piece": piece,
        "result": result,
        "reason": reason,
        "mid": False,
        "owner": "window 3",
    }


def parse_text(text: str, owner: str, nodes: list[str] | None = None) -> list[dict]:
    lines = str(text or "").splitlines()
    found = []
    for index, line in enumerate(lines):
        item = parse_line(line, owner)
        if not item:
            continue
        if item["result"] == "FAILED" and item["reason"] == "the walk failed":
            for later in lines[index + 1:index + 12]:
                stripped = later.strip()
                if stripped.startswith("E "):
                    item["result"], item["reason"] = _apply_429(item["result"], stripped[2:].strip())
                    break
        found.append(item)
    for node in nodes or []:
        extra = w3_report(node, text)
        if extra:
            found.append(extra)
    return found


def _prefer(old: dict, new: dict) -> dict:
    """A mid-model report replaces the after-save report. A failure wins otherwise."""
    if new["mid"] and not old["mid"]:
        return new
    if old["mid"] and not new["mid"]:
        return old
    rank = {"FAILED": 3, "PASSED": 2, "NOT WALKED": 1}
    if rank[new["result"]] > rank[old["result"]]:
        return new
    return old


def shown_reason(result: str, reason: str) -> str:
    if result == "PASSED":
        return "passed"
    if result == "DOES NOT APPLY":
        return reason
    if reason == "the walk was answered 429; ask slower":
        return reason
    cleaned = redact(reason)
    if result == "FAILED":
        return cleaned or "the walk failed"
    return cleaned or "nobody reported this cell"


def _with_owner(result: str, reason: str, owner: str) -> tuple[str, str]:
    if result in ("FAILED", "NOT WALKED") and owner in ("window 2", "window 3"):
        note = f"This belongs to {owner}."
        if note not in reason:
            reason = f"{reason} {note}".strip()
    return result, reason


def fold(reports: list[dict]) -> dict[tuple[str, int], tuple[str, str]]:
    """One result for every cell. Missing reports stay NOT WALKED."""
    bucket: dict[tuple[str, int], dict[str, dict]] = {}
    for report in reports:
        key = (report["job"], report["situation"])
        piece = report["piece"]
        slot = bucket.setdefault(key, {})
        current = slot.get(piece)
        slot[piece] = _prefer(current, report) if current else report
    cells = {}
    for job in JOBS:
        for number, _label in SITUATIONS:
            if (job, number) in DOES_NOT_APPLY:
                cells[(job, number)] = ("DOES NOT APPLY", DOES_NOT_APPLY[(job, number)])
                continue
            slot = bucket.get((job, number), {})
            need = needed_pieces(job, number)
            if need:
                result, reason = _combine(slot, need, owner_for(number))
            elif "" in slot:
                item = slot[""]
                result, reason = _with_owner(
                    item["result"], shown_reason(item["result"], item["reason"]), item["owner"]
                )
            else:
                result, reason = _with_owner(
                    "NOT WALKED", "nobody reported this cell", owner_for(number)
                )
            cells[(job, number)] = (result, reason)
    return cells


def _combine(slot: dict[str, dict], need: tuple[str, ...], owner: str) -> tuple[str, str]:
    failed = []
    missing = []
    saw_owner = owner
    for piece in need:
        item = slot.get(piece)
        if not item or item["result"] == "NOT WALKED":
            missing.append(piece)
            continue
        saw_owner = item["owner"] or saw_owner
        if item["result"] == "FAILED":
            failed.append(item)
    if failed:
        item = failed[0]
        return _with_owner(item["result"], shown_reason(item["result"], item["reason"]), item["owner"])
    if missing:
        if len(missing) == len(need):
            return _with_owner("NOT WALKED", "nobody reported this cell", saw_owner)
        names = ", ".join(PIECE_WORDS.get(piece, piece) for piece in missing)
        return _with_owner("NOT WALKED", f"the walk did not report {names}", saw_owner)
    return "PASSED", "passed"


def decide(cells: dict, head: str, walked: str, clean: bool) -> str:
    """Empty when the pass file may be written. One sentence otherwise."""
    if not clean:
        return "the tree is not clean"
    if not head or walked != head:
        return "the walked commit is not this commit"
    for job in JOBS:
        for number, _label in SITUATIONS:
            if (job, number) in DOES_NOT_APPLY:
                continue
            result = cells.get((job, number))
            if isinstance(result, tuple):
                result = result[0]
            if result == "FAILED":
                return "a cell failed"
            if result != "PASSED":
                return "a cell was not walked"
    return ""


def pass_lines(commit: str, when: str) -> str:
    return f"commit {commit}\ntime {when}\n"


def table_lines(cells: dict) -> list[str]:
    lines = ["| Job | Situation | Result | Reason |", "| --- | --- | --- | --- |"]
    for job in JOBS:
        for number, label in SITUATIONS:
            result, reason = cells[(job, number)]
            lines.append(f"| {job} | {number}. {label} | {result} | {reason} |")
    return lines


def count_cells(cells: dict) -> dict[str, int]:
    counts = {"PASSED": 0, "FAILED": 0, "NOT WALKED": 0, "DOES NOT APPLY": 0}
    for result, _reason in cells.values():
        counts[result] = counts.get(result, 0) + 1
    return counts


def git_text(root: Path, *args: str) -> str:
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


def tree_clean(root: Path) -> bool:
    text = subprocess.check_output(["git", "-C", str(root), "status", "--porcelain"], text=True)
    return text.strip() == ""


def available_mb() -> int:
    try:
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) // 1024
    except (OSError, IndexError, ValueError):
        return 0
    return 0


def parts() -> list[dict]:
    """Every walk part, heaviest first, so the long ones share the browser cap."""
    built = []
    for name, browsers, nodeid in WALK5:
        built.append({"name": name, "browsers": browsers, "nodes": [nodeid], "owner": "window 5"})
    for name in SCREEN_TESTS:
        built.append({
            "name": name.replace("test_", ""),
            "browsers": 1,
            "nodes": [f"{SCREEN_FILE}::{name}"],
            "owner": "window 2",
        })
    for suffix, _job, _situation, _piece in W3_CELLS:
        built.append({
            "name": suffix,
            "browsers": 1,
            "nodes": [f"{W3_FILE}::test_{suffix}"],
            "owner": "window 3",
        })
    built.append({
        "name": "vendor-bill-twice",
        "browsers": 1,
        "nodes": ["tests/test_real_life.py::test_calm_vendor_and_bill"],
        "owner": "window 3",
    })
    return built


def _env() -> dict:
    env = os.environ.copy()
    for name in (
        "DISPLAY",
        "WAYLAND_DISPLAY",
        "XAUTHORITY",
        "DBUS_SESSION_BUS_ADDRESS",
        "XDG_CURRENT_DESKTOP",
        "XDG_SESSION_TYPE",
    ):
        env.pop(name, None)
    env["PYTHONUNBUFFERED"] = "1"
    env["PY_COLORS"] = "0"
    env["NO_COLOR"] = "1"
    return env


def _wait_for_memory() -> bool:
    if available_mb() >= 5000:
        return True
    print(f"available memory is {available_mb()} MB; waiting until 5000", flush=True)
    deadline = time.time() + 15 * 60
    while time.time() < deadline:
        time.sleep(30)
        if available_mb() >= 5000:
            return True
    print(f"available memory stayed at {available_mb()} MB", flush=True)
    return False


def _pick(pending: list[dict], used: int) -> dict | None:
    """Take the earliest part that fits. A smaller later part may fill a leftover slot."""
    if not pending:
        return None
    first = pending[0]
    if used + first["browsers"] <= BROWSER_CAP:
        return pending.pop(0)
    for index, part in enumerate(pending[1:], start=1):
        if part["browsers"] < first["browsers"] and used + part["browsers"] <= BROWSER_CAP:
            return pending.pop(index)
    return None


def _run_parts(planned: list[dict]) -> list[dict]:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    pending = list(planned)
    running = []
    finished = []
    while pending or running:
        used = sum(item["browsers"] for item in running)
        while pending:
            choice = _pick(pending, used)
            if choice is None:
                break
            log_path = LOG_DIR / f"{choice['name']}.log"
            handle = log_path.open("w", encoding="utf-8")
            proc = subprocess.Popen(  # noqa: S603  the interpreter and pytest are fixed
                [PYTHON, "-m", "pytest", "-v", "--tb=line", "-s", "-p", "no:cacheprovider", *choice["nodes"]],
                cwd=str(ROOT),
                env=_env(),
                stdout=handle,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            running.append({**choice, "proc": proc, "log": log_path, "handle": handle, "started": time.time()})
            used += choice["browsers"]
        if not running:
            break
        time.sleep(2)
        still = []
        for item in running:
            code = item["proc"].poll()
            if code is None and time.time() - item["started"] > PART_LIMIT_S:
                try:
                    os.killpg(item["proc"].pid, signal.SIGTERM)
                except OSError:
                    pass
                code = item["proc"].wait(timeout=15)
            if code is None:
                still.append(item)
                continue
            item["handle"].close()
            item["code"] = code
            finished.append(item)
            print(f"PART {item['name']} exit={code}", flush=True)
        running = still
    return finished


def collect(finished: list[dict]) -> list[dict]:
    reports = []
    for item in finished:
        text = item["log"].read_text(encoding="utf-8", errors="replace")
        reports.extend(parse_text(text, item["owner"], item.get("nodes")))
    return reports


def write_pass_file(head: str, when: str) -> None:
    PASS_FILE.write_text(pass_lines(head, when), encoding="utf-8")


def main() -> int:
    if len(JOBS) != 15 or len(SITUATIONS) != 11:
        print("the job or situation list is not 15 by 11", flush=True)
        return 2
    head = git_text(ROOT, "rev-parse", "HEAD")
    clean_at_start = tree_clean(ROOT)
    print(f"walking {head}", flush=True)
    if not _wait_for_memory():
        return 2
    lock_handle = LOCK.open("a", encoding="utf-8")
    import fcntl

    print("waiting for the heavy-test lock", flush=True)
    fcntl.flock(lock_handle, fcntl.LOCK_EX)
    print("heavy-test lock held", flush=True)
    started = time.time()
    try:
        finished = _run_parts(parts())
        reports = collect(finished)
        cells = fold(reports)
        lines = table_lines(cells)
        if len(lines) != 167:
            print(f"the table has {len(lines) - 2} cells", flush=True)
            return 2
        counts = count_cells(cells)
        elapsed = int(time.time() - started)
        when = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        clean = tree_clean(ROOT) and clean_at_start
        now_head = git_text(ROOT, "rev-parse", "HEAD")
        refusal = decide(
            {key: value[0] for key, value in cells.items()},
            now_head,
            head,
            clean,
        )
        header = [
            f"Commit {head}",
            f"Took {elapsed} seconds.",
            (
                f"Passed {counts['PASSED']}, failed {counts['FAILED']}, "
                f"not walked {counts['NOT WALKED']}, does not apply {counts['DOES NOT APPLY']}."
            ),
        ]
        if refusal:
            header.append(f"Pass file not written: {refusal}.")
        else:
            write_pass_file(head, when)
            header.append(f"Wrote real-life.passed at {when}.")
        body = "\n".join(header + [""] + lines) + "\n"
        TABLE_PATH.write_text(body, encoding="utf-8")
        print(body, flush=True)
        print(
            f"DONE passed={counts['PASSED']} failed={counts['FAILED']} "
            f"not_walked={counts['NOT WALKED']} seconds={elapsed} wrote_pass={'no' if refusal else 'yes'}",
            flush=True,
        )
        return 0 if not refusal else 1
    finally:
        fcntl.flock(lock_handle, fcntl.LOCK_UN)
        lock_handle.close()


if __name__ == "__main__":
    raise SystemExit(main())
