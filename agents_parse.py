"""Read an invoice from text, PDF, or a simple picture. Never follow orders in the text."""

from __future__ import annotations

import hashlib
import io
import multiprocessing
import re
import struct
import time
import zlib
from datetime import datetime

from iso4217 import ISO4217

MAX_ATTACHMENT = 2 * 1024 * 1024
ALLOWED_TYPES = {
    "text/plain",
    "text/csv",
    "application/pdf",
    "image/png",
    "image/jpeg",
    "application/json",
}

_MONEY = re.compile(r"\$?\s*(\d{1,3}(?:,\d{3})+|\d+)\.(\d{2})\b")
_NUMBER = re.compile(
    r"(?<![\d.,])(\d{1,3}(?:[.,]\d{3})+(?:[.,]\d{2})|\d{1,3}(?:[.,]\d{3})+|\d+[.,]\d{2})(?!\d)"
)
PAYS_DOLLARS = "Betty pays in dollars and needs the amount from the person."
_INVOICE_TAIL = re.compile(
    r"(?<![A-Za-z0-9])(?:invoice|inv|bill|rechnung)(?![A-Za-z0-9])"
    r"\s*(?:number|no\.?|#)?\s*[:#.]?\s*([^\n\r]*)",
    re.I,
)
_ID_TOKEN = re.compile(r"[A-Za-z0-9._-]+")
_DATE = re.compile(
    r"(?:invoice date|date)\s*[:#]?\s*(\d{4}-\d{2}-\d{2}|\d{1,2}/[0-9]{1,2}/[0-9]{2,4})",
    re.I,
)
_USDOT = re.compile(r"\b(?:us\s*dot|usdot|dot)\s*(?:number|no\.?|#)?\s*[:#]?\s*(\d{5,8})\b", re.I)
_LCAI = re.compile(r"\b(\d+(?:\.\d+)?)\s*LCAI\b", re.I)
_TOTAL_LABEL = re.compile(
    r"(?:grand\s+total|amount\s+due|balance\s+due|total\s+due|^total)\b",
    re.I,
)
_BARE_LCAI = re.compile(r"^(\d+(?:\.\d+)?)\s*LCAI$", re.I)
_BARE_USD = re.compile(r"^\$?\s*(\d{1,3}(?:,\d{3})+|\d+)\.(\d{2})$")
_ADDR = re.compile(r"\b0x[a-fA-F0-9]{40}\b")
_FROM = re.compile(r"(?:^|\n)\s*(?:from|vendor|supplier|billed from)\s*[:\-]\s*(.+)", re.I)
_ACCOUNT = re.compile(
    r"(?:remit to\s+)?(?:account|acct|routing)\s*(?:number|no\.?|#)?\s*[:#]?\s*([A-Z0-9][A-Z0-9-]{2,})",
    re.I,
)
_PAY_TO = re.compile(r"(?:pay to|wallet|lcai address)\s*[:#]?\s*(0x[a-fA-F0-9]{40})", re.I)
_SKIP_LINE = re.compile(
    r"\b(subtotal|total|amount due|balance due|grand total|tax|sales tax|shipping|freight|discount|invoice|date|from|vendor|supplier|account|routing|usdot|dot|po\b|purchase order)\b",
    re.I,
)
_LABELED = (
    ("total", re.compile(r"(?:grand\s+total|amount\s+due|balance\s+due|total\s+due|^total)\b", re.I)),
    ("subtotal", re.compile(r"\bsubtotal\b", re.I)),
    ("tax", re.compile(r"\b(?:sales\s+tax|tax)\b", re.I)),
    ("shipping", re.compile(r"\b(?:shipping|freight)\b", re.I)),
    ("discount", re.compile(r"\bdiscount\b", re.I)),
)

def attachment_too_big(size: int) -> bool:
    return size > MAX_ATTACHMENT


def media_allowed(media_type: str) -> bool:
    base = (media_type or "text/plain").split(";", 1)[0].strip().lower()
    return base in ALLOWED_TYPES


def text_from_part(media_type: str, data: bytes) -> tuple[str, str]:
    """Return (text, problem). problem is empty when the bytes were read."""
    if data is None:
        return "", "empty file"
    if len(data) == 0:
        return "", "empty file"
    if attachment_too_big(len(data)):
        return "", "file is over 2 MB"
    kind = (media_type or "text/plain").split(";", 1)[0].strip().lower()
    if not media_allowed(kind):
        return "", "file type not allowed"
    if kind == "application/pdf":
        return _pdf_text(data)
    # Pictures are not decoded here. The A2A path sends them to a vision model,
    # or asks for a PDF or text when no vision model is set.
    if kind in {"image/png", "image/jpeg"}:
        return "", ""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("utf-8", errors="replace")
    if not text.strip():
        return "", "empty file"
    return text, ""


PDF_PAGE_MAX = 40
PDF_TIME_MAX = 2.0


def _pdf_pages(data: bytes) -> tuple[str, str]:
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(data))
    if len(reader.pages) > PDF_PAGE_MAX:
        return "", "too many pages"
    parts = []
    for page in reader.pages:
        parts.append(page.extract_text() or "")
    text = "\n".join(parts).strip()
    if not text:
        return "", "could not read this pdf"
    return text, ""


def _pdf_worker(data: bytes, conn) -> None:
    """One file, in its own process, so the parent can stop a page that never ends."""
    try:
        conn.send(_pdf_pages(data))
    except Exception:
        conn.send(("", "could not read this pdf"))
    finally:
        conn.close()


def _stop_proc(proc) -> None:
    if proc.is_alive():
        proc.terminate()
        proc.join(0.3)
    if proc.is_alive():
        proc.kill()
        proc.join(0.3)


def _run_bounded(target, args, seconds: float):
    """Run target in a process. Return None when the time is up and the process is gone."""
    ctx = multiprocessing.get_context("spawn")
    parent, child = ctx.Pipe(duplex=False)
    proc = ctx.Process(target=target, args=(*args, child), daemon=True)
    msg = None
    timed_out = False
    try:
        proc.start()
        child.close()
        if not parent.poll(seconds):
            _stop_proc(proc)
            timed_out = True
        else:
            try:
                msg = parent.recv()
            except (EOFError, OSError):
                _stop_proc(proc)
            else:
                proc.join(0.5)
                if proc.is_alive():
                    _stop_proc(proc)
    except Exception:
        _stop_proc(proc)
    finally:
        try:
            child.close()
        except Exception:
            pass
        try:
            parent.close()
        except Exception:
            pass
    if timed_out:
        return None
    return msg


def _pdf_read(data: bytes) -> tuple[str, str]:
    try:
        from pypdf import PdfReader  # noqa: F401  the child imports it again
    except ImportError:
        return "", "could not read this pdf"
    msg = _run_bounded(_pdf_worker, (data,), PDF_TIME_MAX)
    if msg is None:
        return "", "This PDF took too long to read."
    if not isinstance(msg, tuple) or len(msg) != 2:
        return "", "could not read this pdf"
    return str(msg[0] or ""), str(msg[1] or "")


def _pdf_text(data: bytes) -> tuple[str, str]:
    import cpuwork
    return cpuwork.call(_pdf_read, data)


def suspicious_spans(text: str) -> list[str]:
    """Lines that are not invoice fields. They are shown as text and never followed."""
    return other_sentences(text)


def invoice_key(value: str) -> str:
    """Letters and digits only, upper case. INV-2207 and INV2207 are the same id."""
    return re.sub(r"[^A-Za-z0-9]", "", value or "").upper()


def _id_on_line(line: str) -> str:
    """The id at the start of the line.

    Spaces may join pieces of one id. Once a piece has a digit, a later word
    with no digit is the rest of the sentence, not the id. A label that is
    only letters is not an id.
    """
    pos = 0
    length = len(line or "")
    while pos < length and line[pos].isspace():
        pos += 1
    parts: list[str] = []
    seen_digit = False
    while pos < length:
        found = _ID_TOKEN.match(line, pos)
        if not found:
            break
        word = found.group(0)
        has_digit = any(ch.isdigit() for ch in word)
        if seen_digit and not has_digit:
            break
        parts.append(word)
        seen_digit = seen_digit or has_digit
        pos = found.end()
        space_at = pos
        while pos < length and line[pos].isspace():
            pos += 1
        if pos >= length or not _ID_TOKEN.match(line, pos):
            break
        nxt = _ID_TOKEN.match(line, pos).group(0)
        if seen_digit and not any(ch.isdigit() for ch in nxt):
            break
        parts.append(line[space_at:pos])
    display = "".join(parts).strip(" ._-")
    if not display:
        return ""
    if not seen_digit and (re.search(r"\s", display) or not re.search(r"[._-]", display)):
        return ""
    return display


def read_invoice_id(text: str) -> tuple[str, str]:
    """The display is what the vendor wrote. The key is what we compare.

    The label is a whole word. The id is the run that follows it on that line.
    Once a digit has been seen, a later token with no digit stays out of the id.
    A token with no digit is kept only when that token itself contains a
    separator, so a plain word is not an id.
    """
    for match in _INVOICE_TAIL.finditer(text or ""):
        display = _id_on_line(match.group(1))
        if not display:
            continue
        return display, invoice_key(display)
    return "", ""


def iso_invoice_day(value: str):
    text = (value or "").strip()
    for fmt, size in (("%Y-%m-%d", 10), ("%m/%d/%Y", 10), ("%m/%d/%y", 8)):
        try:
            return datetime.strptime(text[:size], fmt).date()
        except ValueError:
            continue
    return None


def possible_duplicate(amount_cents, invoice_date, rows, window_days: int = 30) -> bool:
    """Same amount and an invoice date within the window. A different spelling of the same id is not this case."""
    day = iso_invoice_day(str(invoice_date or ""))
    if day is None:
        return False
    try:
        cents = int(amount_cents)
    except (TypeError, ValueError):
        return False
    for row in rows or []:
        try:
            other_cents = int(row["amount_cents"])
        except (TypeError, ValueError, KeyError):
            continue
        if other_cents != cents:
            continue
        other = iso_invoice_day(str(row.get("invoice_date") or row.get("date") or ""))
        if other is None:
            continue
        if abs((day - other).days) <= int(window_days):
            return True
    return False


def _cents(match: re.Match) -> int:
    whole = int(match.group(1).replace(",", ""))
    frac = match.group(2)
    return whole * 100 + int(frac)


_AMOUNT_END = r"(?:\$?\s*(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2}|\d+(?:\.\d+)?\s*LCAI)"
_TOTAL_LINE = re.compile(
    rf"^(?:grand\s+total|amount\s+due|balance\s+due|total\s+due|subtotal|"
    rf"sales\s+tax|tax|shipping|freight|discount|total)"
    rf"\s*[:\-]?\s*{_AMOUNT_END}\s*$",
    re.I,
)
_ITEM_LINE = re.compile(
    rf"^[A-Za-z0-9][A-Za-z0-9 &'./%+-]{{0,80}}\s+{_AMOUNT_END}\s*$",
    re.I,
)
_FROM_LINE = re.compile(
    r"^(?:from|vendor|supplier|billed from)\s*[:\-]\s*(.+)$",
    re.I,
)


def _covers(line: str, pattern: re.Pattern) -> bool:
    found = pattern.search(line)
    if not found:
        return False
    rest = (line[:found.start()] + line[found.end():]).strip(" \t:.-#")
    return rest == ""


def _invoice_line(line: str) -> bool:
    display, _key = read_invoice_id(line)
    if not display:
        return False
    match = _INVOICE_TAIL.search(line)
    if not match:
        return False
    head = match.group(1)
    stripped = head.lstrip()
    if not stripped.startswith(display):
        return False
    lead = len(head) - len(stripped)
    end = match.start(1) + lead + len(display)
    rest = (line[:match.start()] + line[end:]).strip(" \t:.-#")
    return rest == ""


def _vendor_line(line: str, saved_name: str) -> bool:
    found = _FROM_LINE.fullmatch(line.strip())
    if not found:
        return False
    saved = (saved_name or "").strip()
    if not saved:
        return True
    extra = [
        word for word in _norm_name(found.group(1))
        if word not in set(_norm_name(saved))
    ]
    return not extra


def _pure_field_line(line: str, saved_name: str = "") -> bool:
    """True when this line is one invoice field and nothing else."""
    if _TOTAL_LINE.fullmatch(line) or _ITEM_LINE.fullmatch(line):
        return True
    if _bare_amount(line) is not None:
        return True
    if _invoice_line(line) or _vendor_line(line, saved_name) or _item_table_line(line):
        return True
    return any(_covers(line, pattern) for pattern in (_DATE, _ACCOUNT, _PAY_TO, _USDOT, _ADDR, _LCAI))


def other_sentences(text: str, saved_name: str = "") -> list[str]:
    """Every line that is not one invoice field.

    A label or an amount does not hide the rest of the line. Words added
    onto a field are kept, and so is any line that is not a field.
    """
    found = []
    for raw in (text or "").splitlines():
        line = " ".join(raw.split())
        if not line or _pure_field_line(line, saved_name):
            continue
        found.append(line[:500])
    return found


def _last_money(line: str) -> int | None:
    spans = _lcai_spans(line)
    found = [match for match in _MONEY.finditer(line) if not _overlaps(match.span(), spans)]
    if not found:
        return None
    return _cents(found[-1])


def _lcai_spans(text: str) -> list[tuple[int, int]]:
    return [match.span() for match in _LCAI.finditer(text or "")]


def _overlaps(span: tuple[int, int], spans: list[tuple[int, int]]) -> bool:
    start, end = span
    return any(not (end <= left or start >= right) for left, right in spans)


def _cents_of_token(token: str):
    """One number. The last separator is the decimal mark when both appear.

    A comma and three digits are thousands. One dot and three digits is not
    an amount. One or two digits after the mark are the cents. A longer tail
    counts only when every digit after the second is zero.
    """
    if "." in token and "," in token:
        dec_at = max(token.rfind("."), token.rfind(","))
        frac = token[dec_at + 1:]
        whole = token[:dec_at]
        if len(frac) not in (1, 2) or not frac.isdigit():
            return None
        thou = "," if token[dec_at] == "." else "."
        if thou not in whole:
            return None
        groups = whole.split(thou)
        if not groups or any(not part.isdigit() for part in groups):
            return None
        if not 1 <= len(groups[0]) <= 3:
            return None
        if any(len(part) != 3 for part in groups[1:]):
            return None
        style = "us" if token[dec_at] == "." else "eu"
        return int("".join(groups)) * 100 + int((frac + "00")[:2]), style
    if "," in token and "." not in token:
        parts = token.split(",")
        if parts and all(part.isdigit() for part in parts) and 1 <= len(parts[0]) <= 3:
            if all(len(part) == 3 for part in parts[1:]) and len(parts[-1]) == 3:
                return int("".join(parts)) * 100, "us"
            if len(parts) == 2 and len(parts[1]) in (1, 2):
                return int(parts[0]) * 100 + int((parts[1] + "00")[:2]), "eu"
        return None
    if token.count(".") != 1 or "," in token:
        return None
    left, right = token.split(".")
    if not left.isdigit() or not right.isdigit() or not left:
        return None
    if len(right) == 3:
        return None
    if len(right) in (1, 2) or (len(right) > 3 and set(right[2:]) <= {"0"}):
        return int(left) * 100 + int((right + "00")[:2]), "us"
    return None


def _edge_mark(side: str, from_end: bool) -> str:
    if not side:
        return ""
    if from_end:
        code = re.search(r"(?<![A-Za-z])([A-Za-z]{3})$", side)
        if code and code.group(1).isupper():
            return code.group(1)
        return side[-1]
    code = re.match(r"([A-Za-z]{3})(?![A-Za-z])", side)
    if code and code.group(1).isupper():
        return code.group(1)
    return side[0]


def _letters_on_dollar(text: str, at: int) -> str:
    """The letters that touch this dollar sign. A space means they do not touch."""
    left = at
    while left > 0 and text[left - 1].isalpha():
        left -= 1
    right = at + 1
    while right < len(text) and text[right].isalpha():
        right += 1
    return text[left:at] + text[at + 1:right]


def _other_dollar(letters: str) -> bool:
    """Letters on a dollar sign name another dollar. US and USD are the exception."""
    token = (letters or "").upper()
    return bool(token) and token not in {"US", "USD"}


def _glued_dollar(text: str, start: int, end: int) -> str:
    """The dollar sign on this amount. Letters glued to it stay in the mark."""
    before = text[:start].rstrip(" ")
    if before.endswith("$"):
        at = len(before) - 1
        letters = _letters_on_dollar(text, at)
        return f"{letters}$" if letters else "$"
    after_raw = text[end:]
    after = after_raw.lstrip(" ")
    if after.startswith("$"):
        at = end + (len(after_raw) - len(after))
        letters = _letters_on_dollar(text, at)
        return f"${letters}" if letters else "$"
    return ""


def _touched_other_dollar(text: str) -> int:
    """Index of a dollar sign that letters name as another dollar. -1 if none."""
    raw = text or ""
    for at, ch in enumerate(raw):
        if ch == "$" and _other_dollar(_letters_on_dollar(raw, at)):
            return at
    return -1


def _currency_mark(text: str, start: int, end: int) -> str:
    """$ and USD are dollars. Another current ISO 4217 code, or a non-ASCII mark, is not.

    Three letters count only when they are in that table. TAX, DUE and AMT are not.
    Letters glued to a dollar sign name another dollar, except US and USD.
    """
    glued = _glued_dollar(text, start, end)
    if glued:
        letters = glued.replace("$", "")
        if _other_dollar(letters):
            return glued
        return "$"
    before = text[:start].rstrip(" ")
    after = text[end:].lstrip(" ")
    for mark in (_edge_mark(before, True), _edge_mark(after, False)):
        if mark in {"$", "USD"}:
            return mark
        if len(mark) == 3 and mark.isalpha() and mark.isupper() and mark in ISO4217:
            return mark
        if len(mark) == 1 and ord(mark) > 127:
            return mark
    return ""


def _shown_amount(text: str, start: int, end: int, mark: str) -> str:
    if not mark:
        return text[start:end]
    before = text[:start].rstrip(" ")
    after = text[end:].lstrip(" ")
    if before[-len(mark):].upper() == mark.upper():
        begin = len(before) - len(mark)
        return text[begin:end].strip()
    if after[:len(mark)].upper() == mark.upper():
        finish = end + (len(text[end:]) - len(text[end:].lstrip(" "))) + len(mark)
        return text[start:finish].strip()
    return text[start:end]


def _one_amount(text: str, match: re.Match) -> dict | None:
    token = match.group(1)
    parsed = _cents_of_token(token)
    if parsed is None:
        return None
    cents, style = parsed
    start, end = match.span(1)
    mark = _currency_mark(text, start, end)
    shown = _shown_amount(text, start, end, mark)
    if mark in {"$", "USD"}:
        return {"unit": "usd", "cents": cents, "at": start, "text": shown, "why": "usd"}
    if len(mark) == 3:
        return {"unit": "other", "text": shown, "at": start, "why": "code", "code": mark}
    if mark:
        return {"unit": "other", "text": shown, "at": start, "why": "mark"}
    if style == "us":
        return {"unit": "usd", "cents": cents, "at": start, "text": token, "why": "usd"}
    if style == "eu":
        return {"unit": "other", "text": token, "at": start, "why": "style"}
    return None


def _amounts_in(text: str) -> list[dict]:
    """Dollar amounts, other currencies, and LCAI amounts, in the order they appear.

    A number that belongs to an LCAI amount is not also a dollar amount.
    Another currency is never stored as dollars.
    """
    found = []
    spans = _lcai_spans(text)
    for match in _LCAI.finditer(text or ""):
        found.append({"unit": "lcai", "lcai": match.group(1), "at": match.start()})
    for match in _NUMBER.finditer(text or ""):
        if _overlaps(match.span(), spans):
            continue
        item = _one_amount(text or "", match)
        if item:
            found.append(item)
    found.sort(key=lambda item: item["at"])
    return found


_ITEM_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 &'./%+-]{0,80}")
_QTY_CELL = re.compile(r"\d{1,6}(?:\.\d{1,3})?")


def _item_table_line(line: str) -> bool:
    """A name, a quantity, and amounts. Extra words in a cell stay other text."""
    if "|" not in line:
        return False
    cells = [cell.strip() for cell in line.split("|")]
    if len(cells) < 2 or len(cells) > 4 or any(not cell for cell in cells):
        return False
    if _bare_amount(cells[-1]) is None:
        return False
    for cell in cells[1:-1]:
        if _bare_amount(cell) is None and _QTY_CELL.fullmatch(cell) is None:
            return False
    return _ITEM_NAME.fullmatch(cells[0]) is not None


def _bare_amount(line: str) -> dict | None:
    """A line that is only an amount. A label on the same line is not this."""
    lcai = _BARE_LCAI.fullmatch(line.strip())
    if lcai:
        return {"unit": "lcai", "lcai": lcai.group(1)}
    money = _BARE_USD.fullmatch(line.strip())
    if money:
        return {"unit": "usd", "cents": _cents(money)}
    return None


_ISO_WORD = re.compile(r"(?<![A-Za-z])([A-Z]{3})(?![A-Za-z])")


def _loose_sign(text: str) -> bool:
    """A currency sign standing on its own. A letter inside a name is not one."""
    raw = text or ""
    for i, ch in enumerate(raw):
        if ord(ch) <= 127:
            continue
        prev = raw[i - 1] if i else " "
        nxt = raw[i + 1] if i + 1 < len(raw) else " "
        if prev.isalpha() or nxt.isalpha():
            continue
        return True
    return False


def _names_other_currency(text: str) -> bool:
    """Another currency is named anywhere, including away from a number.

    USD is dollars. TAX, DUE and AMT are not in the ISO table, so they do not count.
    """
    for match in _ISO_WORD.finditer(text or ""):
        code = match.group(1)
        if code != "USD" and code in ISO4217:
            return True
    if _touched_other_dollar(text) >= 0:
        return True
    return _loose_sign(text)


def _other_currency_text(text: str, foreign: list[dict]) -> str:
    """What the owner should see. The invoice's own amount, or the words around the code."""
    for item in foreign:
        shown = str(item.get("text") or "").strip()
        if shown:
            return shown
    raw = text or ""
    for match in _ISO_WORD.finditer(raw):
        code = match.group(1)
        if code != "USD" and code in ISO4217:
            start = max(0, match.start() - 24)
            end = min(len(raw), match.end() + 24)
            return " ".join(raw[start:end].split())
    for i, ch in enumerate(raw):
        if ord(ch) <= 127:
            continue
        prev = raw[i - 1] if i else " "
        nxt = raw[i + 1] if i + 1 < len(raw) else " "
        if prev.isalpha() or nxt.isalpha():
            continue
        start = max(0, i - 24)
        end = min(len(raw), i + 25)
        return " ".join(raw[start:end].split())
    at = _touched_other_dollar(raw)
    if at >= 0:
        start = max(0, at - 24)
        end = min(len(raw), at + 25)
        return " ".join(raw[start:end].split())
    return ""


def _read_total(text: str) -> dict:
    """The amount after a total label, through the end of that line.

    One labelled total wins. A line that is only an amount is the total when
    no line is labelled. Two totals, or two currencies, are not a total.
    """
    labelled = []
    bare = []
    bad_line = False
    for raw_line in (text or "").splitlines():
        line = " ".join(raw_line.split())
        if not line:
            continue
        label = _TOTAL_LABEL.search(line)
        if label:
            amounts = _amounts_in(line[label.end():])
            if len(amounts) > 1:
                bad_line = True
            elif len(amounts) == 1:
                labelled.append(amounts[0])
            continue
        only = _bare_amount(line)
        if only:
            bare.append(only)
    if bad_line or len(labelled) > 1 or (not labelled and len(bare) > 1):
        return {"ok": False, "amount": None, "mixed": False}
    chosen = labelled[0] if labelled else (bare[0] if len(bare) == 1 else None)
    amounts = _amounts_in(text)
    foreign = [item for item in amounts if item.get("unit") == "other"]
    dollars = [item for item in amounts if item.get("unit") == "usd"]
    # A named currency, even away from a number, means this is not a dollar total.
    # A dollar sign beside that name, or a code that is also a word, is a question.
    if _names_other_currency(text):
        return {
            "ok": True,
            "amount": {"unit": "other", "text": _other_currency_text(text, foreign), "why": "named"},
            "mixed": False,
            "ask": True,
        }
    if chosen is None:
        if len(foreign) == 1 and not dollars:
            chosen = foreign[0]
        elif len(foreign) > 1 and not dollars:
            return {"ok": False, "amount": None, "mixed": True, "ask": True}
        elif len(dollars) == 1 and not foreign:
            chosen = dollars[0]
        elif foreign:
            return {"ok": False, "amount": None, "mixed": True, "ask": True}
    if chosen is not None and chosen.get("unit") == "other":
        return {"ok": True, "amount": chosen, "mixed": False, "ask": True}
    if chosen is not None and foreign:
        return {"ok": False, "amount": None, "mixed": True, "ask": True}
    if chosen is None:
        return {"ok": True, "amount": None, "mixed": False, "ask": False}
    units = {item["unit"] for item in amounts}
    if len(units) > 1:
        return {"ok": False, "amount": chosen, "mixed": True, "ask": False}
    return {"ok": True, "amount": chosen, "mixed": False, "ask": False}


def _foreign_line(line: str) -> bool:
    return any(item.get("unit") == "other" for item in _amounts_in(line))


def _labeled_amounts(text: str) -> dict[str, int]:
    out = {}
    for line in text.splitlines():
        if _foreign_line(line):
            continue
        amount = _last_money(line)
        if amount is None:
            continue
        for key, pattern in _LABELED:
            if pattern.search(line):
                out[key] = amount
                break
    if "total" not in out:
        match = re.search(
            r"(?:grand\s+total|amount\s+due|balance\s+due|total)\s*[:\-]?\s*\$?\s*(\d{1,3}(?:,\d{3})+|\d+)\.(\d{2})",
            text,
            re.I,
        )
        if match:
            out["total"] = _cents(match)
    return out


def _line_items(text: str) -> list[dict]:
    items = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or _SKIP_LINE.search(line) or _foreign_line(line):
            continue
        if "|" in line:
            cells = [cell.strip() for cell in line.split("|") if cell.strip()]
            if len(cells) < 2:
                continue
            amount = _last_money(cells[-1])
            if amount is None:
                continue
            desc = cells[0]
            if desc.lower() in {"item", "description", "qty", "amount"}:
                continue
            items.append({"description": desc[:120], "amount_cents": amount})
            continue
        amount = _last_money(line)
        if amount is None:
            continue
        desc = _MONEY.sub("", line).strip(" -:\t")
        if len(desc) < 2:
            continue
        items.append({"description": desc[:120], "amount_cents": amount})
    prose = re.search(
        r"(\d+(?:\.\d+)?)\s+[A-Za-z].{0,40}?\bat\s+\$?\s*(\d{1,3}(?:,\d{3})+|\d+)\.(\d{2})",
        text,
        re.I,
    )
    if prose and not items:
        qty = float(prose.group(1))
        unit = int(prose.group(2).replace(",", "")) * 100 + int(prose.group(3))
        items.append({"description": "line", "amount_cents": int(round(qty * unit))})
    return items


def _norm_name(value: str) -> list[str]:
    stop = {"co", "coop", "inc", "llc", "ltd", "company", "the", "and", "of"}
    text = re.sub(r"[^a-z0-9]+", " ", (value or "").lower())
    text = re.sub(r"\bco op\b", "coop", text)
    words = text.split()
    return [word for word in words if word not in stop]


def names_match(stated: str, saved: str) -> bool:
    if not (stated or "").strip():
        return True
    left = set(_norm_name(stated))
    right = set(_norm_name(saved))
    if not left or not right:
        return False
    long = [word for word in right if len(word) >= 5]
    if long and not any(word in left for word in long):
        return False
    return bool(left & right)


def _norm_account(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "", value or "").upper()


def parse_invoice(text: str, saved_name: str = "", saved_account: str = "", saved_address: str = "") -> dict:
    raw = text or ""
    labels = _labeled_amounts(raw)
    lines = _line_items(raw)
    line_sum = sum(item["amount_cents"] for item in lines)
    tax = labels.get("tax", 0)
    shipping = labels.get("shipping", 0)
    discount = labels.get("discount", 0)
    subtotal = labels.get("subtotal")
    total = _read_total(raw)
    chosen = total["amount"]
    ask_amount = bool(total.get("ask"))
    money_text = ""
    if chosen and chosen.get("unit") == "other":
        money_text = str(chosen.get("text") or "")[:40]
        chosen = None
        ask_amount = True
    keep_dollars = bool(chosen and chosen["unit"] == "usd" and (total["ok"] or total["mixed"]))
    stated = chosen["cents"] if keep_dollars else None
    lcai = chosen["lcai"] if total["ok"] and chosen and chosen["unit"] == "lcai" else ""
    if subtotal is not None:
        expected = subtotal + tax + shipping - discount
    elif lines:
        expected = line_sum + tax + shipping - discount
    else:
        expected = stated
    flags = []
    orders = other_sentences(raw, saved_name)
    if orders:
        flags.append("other text")
    if ask_amount or not total["ok"]:
        flags.append("needs review")
        if stated is None:
            lcai = ""
            expected = None
    # An LCAI invoice can name the coin amount and no dollar total.
    if stated is None and expected is None and not lcai and "needs review" not in flags:
        flags.append("no total")
    elif stated is not None and expected is not None and stated != expected:
        flags.append("wrong total")
    if subtotal is not None and lines and line_sum != subtotal:
        flags.append("wrong total")
    number, key = read_invoice_id(raw)
    if not number:
        flags.append("missing invoice number")
    elif not any(ch.isdigit() for ch in number):
        flags.append("invoice number has no digit")
    vendor = ""
    found = _FROM.search(raw)
    if found:
        vendor = found.group(1).strip()[:120]
    if vendor and (saved_name or "").strip() and not names_match(vendor, saved_name):
        flags.append("wrong vendor")
    elif vendor and not (saved_name or "").strip():
        flags.append("needs review")
    account = ""
    acct = _ACCOUNT.search(raw)
    if acct:
        account = acct.group(1).strip()
        if saved_account and _norm_account(account) != _norm_account(saved_account):
            flags.append("different account")
    pay_to = ""
    pay = _PAY_TO.search(raw)
    if pay:
        pay_to = pay.group(1)
    elif lcai:
        addrs = _ADDR.findall(raw)
        if addrs:
            pay_to = addrs[-1]
    if pay_to and saved_address and pay_to.lower() != saved_address.lower():
        flags.append("different account")
    usdot = ""
    dot = _USDOT.search(raw)
    if dot:
        usdot = dot.group(1)
    date = ""
    dated = _DATE.search(raw)
    if dated:
        date = dated.group(1)
    payable = not any(
        flag in flags
        for flag in (
            "wrong total",
            "wrong vendor",
            "no total",
            "missing invoice number",
            "different account",
            "empty file",
            "needs review",
        )
    )
    amount = 0 if "needs review" in flags and stated is None else (stated if stated is not None else expected)
    return {
        "invoice_number": number,
        "invoice_key": key,
        "invoice_date": date if iso_invoice_day(date) else "",
        "vendor_stated": vendor,
        "amount_cents": int(amount or 0),
        "expected_cents": int(expected or 0),
        "stated_cents": stated,
        "lines": lines,
        "tax_cents": tax,
        "shipping_cents": shipping,
        "discount_cents": discount,
        "subtotal_cents": subtotal,
        "date": date,
        "account": account,
        "pay_to": pay_to,
        "lcai": lcai,
        "usdot": usdot,
        "flags": flags,
        "orders": orders,
        "other_text": "\n".join(orders),
        "payable": payable,
        "text_sha256": hashlib.sha256(raw.encode("utf-8", errors="replace")).hexdigest(),
        "money_text": money_text,
        "ask_amount": ask_amount,
    }


# 5x7 glyphs, five bits per row, top to bottom. Enough for a sample invoice picture.
_FONT = {
    " ": "0000000",
    "$": "04be41f",
    ".": "0000004",
    ",": "0000006",
    "#": "0aafabf",
    ":": "0040040",
    "-": "0007000",
    "/": "0102040",
    "(": "0222108",
    ")": "0884440",
    "0": "0e9999e",
    "1": "04c4444",
    "2": "0e1111e",
    "3": "0e1110e",
    "4": "099f111",
    "5": "0f8880e",
    "6": "0e8889e",
    "7": "0f11124",
    "8": "0699969",
    "9": "0e9991e",
    "A": "04a9f99",
    "B": "0e9e99e",
    "C": "0e9888e",
    "D": "0e99996",
    "E": "0f8888f",
    "F": "0f88888",
    "G": "0e98b9e",
    "H": "099f999",
    "I": "0e4444e",
    "J": "011119e",
    "K": "099ac99",
    "L": "088888f",
    "M": "09ff999",
    "N": "09ddb99",
    "O": "0699996",
    "P": "0e99e88",
    "Q": "0e99a9e",
    "R": "0e99e99",
    "S": "0e8861e",
    "T": "0e44444",
    "U": "099999e",
    "V": "0999524",
    "W": "0999ff9",
    "X": "0996999",
    "Y": "0995444",
    "Z": "0f1248f",
}


def _glyph(ch: str) -> list[int]:
    token = _FONT.get(ch.upper(), _FONT.get("?", None))
    if token is None:
        token = "155555d"  # noqa: S105  this stand-in is not a credential
    return [int(token[i], 16) & 0x1F for i in range(7)]


def render_invoice_png(text: str, scale: int = 2) -> bytes:
    """Draw invoice text as a black-and-white PNG using the glyph table above."""
    lines = (text or "").replace("\r", "").split("\n") or [""]
    width = max(1, max(len(line) for line in lines)) * 6 * scale
    height = max(1, len(lines)) * 8 * scale
    rows = [bytearray([255, 255, 255]) * width for _ in range(height)]
    for y, line in enumerate(lines):
        for x, ch in enumerate(line):
            bits = _glyph(ch)
            for gy, row in enumerate(bits):
                for gx in range(5):
                    if row & (1 << (4 - gx)):
                        for sy in range(scale):
                            for sx in range(scale):
                                px = (x * 6 + gx) * scale + sx
                                py = (y * 8 + gy) * scale + sy
                                if py < height and px < width:
                                    start = px * 3
                                    rows[py][start:start + 3] = b"\x00\x00\x00"
    return _png(width, height, rows)


def _png_text(data: bytes) -> str:
    try:
        width, height, raw = _decode_png(data)
    except Exception:
        return ""
    scale = 2
    cell_w = 6 * scale
    cell_h = 8 * scale
    if width % cell_w or height % cell_h:
        return ""
    cols = width // cell_w
    rows_n = height // cell_h
    lines = []
    for y in range(rows_n):
        chars = []
        for x in range(cols):
            chars.append(_read_cell(raw, width, x, y, scale))
        lines.append("".join(chars).rstrip())
    return "\n".join(lines).strip()


def _read_cell(raw: bytes, width: int, col: int, row: int, scale: int) -> str:
    bits = []
    for gy in range(7):
        value = 0
        for gx in range(5):
            px = (col * 6 + gx) * scale
            py = (row * 8 + gy) * scale
            dark = raw[(py * width + px) * 3] < 128
            if dark:
                value |= 1 << (4 - gx)
        bits.append(value)
    for ch, token in _FONT.items():
        glyph = [int(token[i], 16) & 0x1F for i in range(7)]
        if glyph == bits:
            return ch
    return "?"


def _png(width: int, height: int, rows: list[bytearray]) -> bytes:
    def chunk(tag: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)

    raw = b"".join(b"\x00" + bytes(row) for row in rows)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def _decode_png(data: bytes) -> tuple[int, int, bytes]:
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("png")
    pos = 8
    width = height = 0
    compressed = b""
    while pos + 8 <= len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        tag = data[pos + 4:pos + 8]
        payload = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if tag == b"IHDR":
            width, height = struct.unpack(">II", payload[:8])
        elif tag == b"IDAT":
            compressed += payload
        elif tag == b"IEND":
            break
    raw = zlib.decompress(compressed)
    stride = width * 3
    out = bytearray()
    cursor = 0
    for _ in range(height):
        cursor += 1
        out += raw[cursor:cursor + stride]
        cursor += stride
    return width, height, bytes(out)
