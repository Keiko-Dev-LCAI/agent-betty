"""Pure confirmation check. Build 2 calls this with what Betty read. No model, no I/O."""

from __future__ import annotations

import re
from datetime import date, datetime

from dates import today_in_zone

MONTHS = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}


MAX_WHOLE_DIGITS = 12


def whole_too_long(digits: str) -> bool:
    """More than 12 integer digits is not an amount. The reader skips it."""
    return len(str(digits or "")) > MAX_WHOLE_DIGITS


def format_cents(cents: int) -> str:
    neg = cents < 0
    n = abs(int(cents))
    return f"{'-' if neg else ''}${n // 100:,}.{n % 100:02d}"


def _groups_ok(groups: list[str]) -> bool:
    if not groups or not groups[0].isdigit() or not 1 <= len(groups[0]) <= 3:
        return False
    return all(part.isdigit() and len(part) == 3 for part in groups[1:])


def _join_cents(whole: str, frac: str) -> int | None:
    if not whole.isdigit() or whole_too_long(whole):
        return None
    if frac and not frac.isdigit():
        return None
    return int(whole) * 100 + int((frac + "00")[:2])


def _cent_digits(frac: str) -> str:
    """One or two digits are the cents. A longer tail counts only when it is zeros."""
    if len(frac) in (1, 2):
        return frac
    if len(frac) > 2 and set(frac[2:]) <= {"0"}:
        return frac[:2]
    return ""


def _strict_cents(raw: str) -> int | None:
    """Groups of three. A comma and three digits are thousands. A dot and three digits is not an amount."""
    has_dot = "." in raw
    has_comma = "," in raw
    if has_dot and has_comma:
        dec_at = max(raw.rfind("."), raw.rfind(","))
        frac = _cent_digits(raw[dec_at + 1:])
        whole = raw[:dec_at]
        if not frac:
            return None
        thou = "," if raw[dec_at] == "." else "."
        if thou not in whole or not _groups_ok(whole.split(thou)):
            return None
        return _join_cents("".join(whole.split(thou)), frac)
    if not has_dot and not has_comma:
        return _join_cents(raw, "")
    sep = "." if has_dot else ","
    parts = raw.split(sep)
    last = parts[-1]
    groups = parts[:-1]
    # Thousands first, including 1,000. One dot and three digits is not cents.
    if sep == "," and len(last) == 3 and _groups_ok(parts):
        return _join_cents("".join(parts), "")
    if sep == "." and len(last) == 3 and len(parts) == 2:
        return None
    frac = _cent_digits(last)
    if frac:
        if len(groups) == 1:
            return _join_cents(groups[0], frac)
        if not _groups_ok(groups):
            return None
        return _join_cents("".join(groups), frac)
    if len(parts) > 2 and _groups_ok(parts):
        return _join_cents("".join(parts), "")
    return None


def parse_amount_cents(text) -> int | None:
    if text is None:
        return None
    raw = str(text).strip()
    raw = re.sub(r"(?i)\busd\b", "", raw)
    raw = raw.replace("$", "").replace(" ", "")
    negative = False
    if raw.startswith("(") and raw.endswith(")"):
        negative = True
        raw = raw[1:-1]
    if raw.startswith("-"):
        negative = True
        raw = raw[1:]
    elif raw.startswith("+"):
        raw = raw[1:]
    if not re.fullmatch(r"\d+(?:[.,]\d+)*", raw):
        return None
    cents = _strict_cents(raw)
    if cents is None:
        return None
    return -cents if negative else cents


def parse_date(text, day_first=None) -> str | None:
    if text is None:
        return None
    s = " ".join(str(text).strip().replace(",", " ").split())
    if not s:
        return None
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        return _ymd(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    m = re.fullmatch(r"(\d{8})", s)
    if m:
        raw = m.group(1)
        return _ymd(int(raw[0:4]), int(raw[4:6]), int(raw[6:8]))
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{2}|\d{4})", s)
    if m:
        year = int(m.group(3))
        if year < 100:
            year += 2000
        first = int(m.group(1))
        second = int(m.group(2))
        if first > 12 and second <= 12:
            return _ymd(year, second, first)
        if second > 12 and first <= 12:
            return _ymd(year, first, second)
        if day_first is True:
            return _ymd(year, second, first)
        return _ymd(year, first, second)
    m = re.fullmatch(r"([A-Za-z]+)\s+(\d{1,2})\s+(\d{4})", s)
    if m:
        mon = MONTHS.get(m.group(1).lower())
        if not mon:
            return None
        return _ymd(int(m.group(3)), mon, int(m.group(2)))
    m = re.fullmatch(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})", s)
    if m:
        mon = MONTHS.get(m.group(2).lower())
        if not mon:
            return None
        return _ymd(int(m.group(3)), mon, int(m.group(1)))
    return None


def _ymd(year: int, month: int, day: int) -> str | None:
    if year < 2000 or year > 2100 or month < 1 or month > 12 or day < 1 or day > 31:
        return None
    mdays = [0, 31, 29 if _leap(year) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    if day > mdays[month]:
        return None
    return f"{year:04d}-{month:02d}-{day:02d}"


def _leap(year: int) -> bool:
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def site_host(value: str) -> str:
    if not value:
        return ""
    s = str(value).strip().lower()
    s = re.sub(r"^[a-z][a-z0-9+.-]*://", "", s)
    s = s.split("/")[0].split("?")[0].split("#")[0]
    if "@" in s:
        s = s.split("@", 1)[1]
    s = s.split(":")[0]
    if s.startswith("www."):
        s = s[4:]
    return s.strip(".")


def host_matches(page_host: str, vendor_site: str) -> bool:
    page = site_host(page_host)
    vendor = site_host(vendor_site)
    if not page or not vendor:
        return False
    if page == vendor:
        return True
    # Subdomain only. vendor.com.evil.net must not match vendor.com.
    return page.endswith("." + vendor)


_SHORT_MONTH = (
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
)


def written_day(iso: str) -> str:
    day = date.fromisoformat(str(iso)[:10])
    return f"{_SHORT_MONTH[day.month - 1]} {day.day}, {day.year}"


def scheduled_sentence(iso: str) -> str:
    return f"Scheduled for {written_day(iso)}. Not paid yet."


def _given_day(value) -> date | None:
    text = str(value or "")[:10]
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def business_today(invoice: dict | None, confirmation: dict | None) -> date:
    """The day the business is in. A caller may pass that day, a zone, and a clock."""
    for source in (confirmation or {}, invoice or {}):
        given = _given_day(source.get("today"))
        if given:
            return given
    zone = str((invoice or {}).get("zone") or (confirmation or {}).get("zone") or "")
    now = (invoice or {}).get("now")
    if not isinstance(now, datetime):
        now = (confirmation or {}).get("now")
    if not isinstance(now, datetime):
        now = None
    return today_in_zone(zone or "America/New_York", now)


def mark_paid_check(invoice: dict, confirmation: dict) -> dict:
    """Return {status, reasons, paid_date}.

    status is "Paid" only when every check passes. Anything else, including a
    partial payment, is "Needs review" and gets no stamp.
    """
    invoice = invoice or {}
    confirmation = confirmation or {}
    reasons: list[str] = []

    conf = str(confirmation.get("conf_number") or "").strip()
    if len(conf) < 4:
        reasons.append("No confirmation number was found.")

    invoice_cents = invoice.get("amount_cents")
    try:
        invoice_cents = int(invoice_cents)
    except (TypeError, ValueError):
        invoice_cents = None
    paid_cents = parse_amount_cents(confirmation.get("amount_text"))
    if invoice_cents is None:
        reasons.append("The invoice amount could not be read.")
    elif paid_cents is None:
        reasons.append("The amount on the vendor's page could not be read.")
    elif paid_cents != invoice_cents:
        reasons.append(
            f"Amount on the vendor's page was {format_cents(paid_cents)}, "
            f"invoice says {format_cents(invoice_cents)}."
        )

    vendor_site = invoice.get("vendor_site") or invoice.get("site") or ""
    page_host = confirmation.get("page_host") or ""
    if not site_host(str(vendor_site)):
        reasons.append("The bill has no vendor site to compare.")
    elif not host_matches(str(page_host), str(vendor_site)):
        shown = site_host(str(page_host)) or "(blank)"
        reasons.append(
            f"The confirmation page was on {shown}, not the vendor site {site_host(str(vendor_site))}."
        )

    paid_date = parse_date(confirmation.get("date_text"))
    if not paid_date:
        reasons.append("The payment date could not be read.")

    if confirmation.get("partial") or invoice.get("partial"):
        reasons.append("Partial payment.")

    if not reasons and paid_date:
        ahead = (date.fromisoformat(paid_date) - business_today(invoice, confirmation)).days
        if ahead > 1:
            return {"status": "scheduled", "reasons": [scheduled_sentence(paid_date)], "paid_date": paid_date}

    if reasons:
        return {"status": "Needs review", "reasons": reasons, "paid_date": paid_date}
    return {"status": "Paid", "reasons": [], "paid_date": paid_date}
