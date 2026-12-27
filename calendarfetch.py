"""Download one calendar feed. The address is not stored or logged."""

from __future__ import annotations

import ipaddress
import multiprocessing
import socket
import threading
import time
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from dateutil.rrule import rruleset, rrulestr
from icalendar import Calendar, Event, Timezone, vRecur
from icalendar.error import BrokenCalendarProperty

MAX_BYTES = 5 * 1024 * 1024
TIMEOUT = 20.0
MAX_REDIRECTS = 3
_PUBLIC = "Couldn't read that calendar."
# One file rule is expanded here. Pages read that list and do not expand it again.
# The list is the stretch those pages can show: one year back from today
# (this calendar year, last month, and the week behind today) through the
# window ahead. A saved event keeps its file rule and is filled again for the
# stretch around the day the desk is opened.
_LOOKBACK_DAYS = 366
_WINDOW_DAYS = 366 * 2
_DATE_CAP = _LOOKBACK_DAYS + _WINDOW_DAYS + 1
_REPEAT_NOTE = "This repeat was not taken over."
_READ_SECONDS = 2.0
_READERS = 2
# A file that finds both readers busy waits this long for one to finish.
# It stays under the read limit, so a crowd of long files cannot start one
# after another by waiting out the kill.
_WAIT_SECONDS = 1.25
_TOO_LONG = "That calendar took too long to read."
_BUSY = "Betty is busy. Try again."
_LEAVE = (BrokenCalendarProperty, ValueError, TypeError, OverflowError, AttributeError, KeyError)


class CalendarFetchError(Exception):
    """A refusal the owner can be told. The message never includes the address."""


def fetch_calendar(url: str, *, allow_private: bool = False, transport=None, resolve=None, mode=None) -> str:
    """Return the feed text. https only, with webcal rewritten to https."""
    import outbound

    try:
        response = outbound.send(
            "GET",
            url,
            headers={"Accept": "text/calendar, text/plain", "User-Agent": "AgentBetty"},
            max_bytes=MAX_BYTES,
            deadline=TIMEOUT,
            allow_private=allow_private,
            transport=transport,
            resolve=resolve,
            mode=mode,
        )
    except outbound.OutboundError:
        raise CalendarFetchError(_PUBLIC) from None
    if response.status_code != 200:
        raise CalendarFetchError(_PUBLIC)
    header = response.headers.get("content-type") or ""
    if _media(header) not in {"text/calendar", "text/plain"}:
        raise CalendarFetchError(_PUBLIC)
    return _decode(response.content, header)


def _normalize(url: str) -> str:
    text = str(url or "").strip()
    lower = text.lower()
    if lower.startswith("webcal://"):
        text = "https://" + text[len("webcal://"):]
    elif lower.startswith("webcals://"):
        text = "https://" + text[len("webcals://"):]
    if len(text) > 2000 or any(ord(ch) < 32 for ch in text):
        raise CalendarFetchError(_PUBLIC)
    parsed = urlparse(text)
    if parsed.scheme != "https" or not parsed.hostname:
        raise CalendarFetchError(_PUBLIC)
    if parsed.username or parsed.password:
        raise CalendarFetchError(_PUBLIC)
    host = parsed.hostname.rstrip(".").lower()
    if not host or host == "localhost" or host.endswith(".localhost"):
        raise CalendarFetchError(_PUBLIC)
    try:
        port = parsed.port
    except ValueError:
        raise CalendarFetchError(_PUBLIC) from None
    if port == 0:
        raise CalendarFetchError(_PUBLIC)
    return text


def _check_target(url: str, allow_private: bool, resolve) -> str:
    """Return the one address this name may be connected to."""
    host = urlparse(url).hostname
    if not host:
        raise CalendarFetchError(_PUBLIC)
    host = host.rstrip(".").lower()
    literal = _literal_ip(host)
    if literal is not None:
        if _blocked_ip(literal, allow_private):
            raise CalendarFetchError(_PUBLIC)
        return str(literal)
    if host.endswith(".local") and not allow_private:
        raise CalendarFetchError(_PUBLIC)
    try:
        infos = resolve(host, None, socket.AF_UNSPEC, socket.SOCK_STREAM)
    except socket.gaierror:
        raise CalendarFetchError(_PUBLIC) from None
    if not infos:
        raise CalendarFetchError(_PUBLIC)
    chosen = ""
    for info in infos:
        try:
            addr = ipaddress.ip_address(info[4][0])
        except (IndexError, ValueError):
            raise CalendarFetchError(_PUBLIC) from None
        if _blocked_ip(addr, allow_private):
            raise CalendarFetchError(_PUBLIC)
        if not chosen:
            chosen = str(addr)
    if not chosen:
        raise CalendarFetchError(_PUBLIC)
    return chosen


def _literal_ip(host: str):
    try:
        return ipaddress.ip_address(host)
    except ValueError:
        return None


def _blocked_ip(ip, allow_private: bool) -> bool:
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    if ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved or ip.is_unspecified:
        return True
    if ip.is_private:
        return not allow_private
    return not ip.is_global


def _media(value: str) -> str:
    return value.split(";", 1)[0].strip().lower()


def _decode(raw: bytes, header: str) -> str:
    charset = "utf-8"
    if "charset=" in header.lower():
        charset = header.lower().split("charset=", 1)[1].split(";", 1)[0].strip().strip('"')
    if charset not in {"utf-8", "us-ascii", "iso-8859-1"}:
        charset = "utf-8"
    return raw.decode(charset, errors="replace")


# One desk refreshes a handful of links. A tighter window stops a fetch loop.
FETCH_WINDOW = 900
FETCH_WALLET = 20
FETCH_IP = 20
EVENT_CAP = 400
_NOT_CALENDAR = "That page is not a calendar."
_WINDOWS = {
    "w. europe standard time": "Europe/Berlin",
    "romance standard time": "Europe/Paris",
    "central europe standard time": "Europe/Warsaw",
    "gmt standard time": "Europe/London",
    "eastern standard time": "America/New_York",
    "central standard time": "America/Chicago",
    "mountain standard time": "America/Denver",
    "pacific standard time": "America/Los_Angeles",
    "alaskan standard time": "America/Anchorage",
    "aleutian standard time": "America/Adak",
    "new zealand standard time": "Pacific/Auckland",
    "utc": "UTC",
}


class FeedResult:
    """Events from one file, plus a plain note when something was left out."""

    def __init__(self, events: list[dict], note: str = ""):
        self.events = events
        self.note = note


def feed_events(text: str, zone: str = "UTC", *, today: date | datetime | None = None) -> list[dict]:
    """Events inside one calendar. Anything outside that calendar is dropped."""
    return read_calendar(text, zone, today=today).events


def read_calendar(
    text: str,
    zone: str = "UTC",
    deadline: float | None = None,
    *,
    today: date | datetime | None = None,
) -> FeedResult:
    """Read one file. A deadline is checked between events, not inside one rule."""
    body = _calendar_body(text)
    if body is None:
        raise CalendarFetchError(_NOT_CALENDAR)
    target = _safe_zone(zone)
    try:
        calendar = Calendar.from_ical(body)
        components = list(calendar.walk("VEVENT"))
    except Exception:
        raise CalendarFetchError(_NOT_CALENDAR) from None
    grouped: list[list] = []
    index: dict[str, list] = {}
    skipped = 0
    for comp in components:
        try:
            uid = str(comp.get("uid") or "").strip()
        except _LEAVE:
            skipped += 1
            continue
        if not uid:
            grouped.append([comp])
            continue
        bucket = index.get(uid)
        if bucket is None:
            bucket = []
            index[uid] = bucket
            grouped.append(bucket)
        bucket.append(comp)
    events = []
    timed = False
    for group in grouped:
        if deadline is not None and time.monotonic() >= deadline:
            timed = True
            break
        if len(events) >= EVENT_CAP:
            break
        try:
            built = _build_group(group, target, today)
        except _LEAVE:
            skipped += 1
            continue
        for row in built:
            events.append(row)
            if len(events) >= EVENT_CAP:
                break
    return FeedResult(events, _read_note(skipped, timed))


_reader_lock = threading.Lock()
_reader_room = threading.Condition(_reader_lock)
_readers_busy = 0
_readers_peak = 0


def reader_load() -> tuple[int, int]:
    """How many file reads are running now, and the most at once since startup."""
    with _reader_lock:
        return _readers_busy, _readers_peak


def _take_reader() -> bool:
    """Take one reader place, waiting a short time if both are busy."""
    global _readers_busy, _readers_peak
    deadline = time.monotonic() + _WAIT_SECONDS
    with _reader_room:
        while _readers_busy >= _READERS:
            left = deadline - time.monotonic()
            if left <= 0 or not _reader_room.wait(left):
                if _readers_busy >= _READERS:
                    return False
        _readers_busy += 1
        if _readers_busy > _readers_peak:
            _readers_peak = _readers_busy
        return True


def _free_reader() -> None:
    global _readers_busy
    with _reader_room:
        if _readers_busy:
            _readers_busy -= 1
        _reader_room.notify_all()


def _read_worker(text: str, zone: str, conn) -> None:
    """One file, in its own process, so the parent can stop it."""
    try:
        found = read_calendar(text, zone)
        conn.send(("ok", found.events, found.note))
    except CalendarFetchError as exc:
        conn.send(("err", str(exc)))
    except Exception:
        conn.send(("err", _NOT_CALENDAR))
    finally:
        conn.close()


def _stop_reader(proc) -> None:
    if proc.is_alive():
        proc.terminate()
        proc.join(0.3)
    if proc.is_alive():
        proc.kill()
        proc.join(0.3)


def read_for_request(text: str, zone: str = "UTC") -> FeedResult:
    """Read one file in a separate process. Stop that process when the time is up.

    Only a few of these run at once for the whole app. A file that cannot
    get a place waits a short time, then is told Betty is busy. That file
    was never read. The answer is taken off the pipe before the process is
    ended, because a pipe holds about 64 KB and a bigger answer would leave
    each side waiting for the other.
    """
    if not _take_reader():
        return FeedResult([], _BUSY)
    ctx = multiprocessing.get_context("spawn")
    parent, child = ctx.Pipe(duplex=False)
    proc = ctx.Process(target=_read_worker, args=(text, zone, child), daemon=True)
    msg = None
    failed = False
    try:
        proc.start()
        child.close()
        # Read while the child is still alive. Joining first fills the pipe
        # and the child never finishes sending.
        if not parent.poll(_READ_SECONDS):
            _stop_reader(proc)
            failed = True
        else:
            try:
                msg = parent.recv()
            except (EOFError, OSError):
                _stop_reader(proc)
                failed = True
            else:
                proc.join(0.5)
                if proc.is_alive():
                    _stop_reader(proc)
    except Exception:
        _stop_reader(proc)
        if msg is None:
            failed = True
    finally:
        try:
            child.close()
        except Exception:
            pass
        try:
            parent.close()
        except Exception:
            pass
        _free_reader()
    if failed or not isinstance(msg, tuple) or not msg:
        return FeedResult([], _TOO_LONG)
    if msg[0] == "err":
        raise CalendarFetchError(str(msg[1] or _NOT_CALENDAR))
    events = msg[1] if len(msg) > 1 and isinstance(msg[1], list) else []
    note = msg[2] if len(msg) > 2 and isinstance(msg[2], str) else ""
    return FeedResult(events, note)


def _read_note(skipped: int, timed: bool) -> str:
    parts = []
    if timed:
        parts.append(_TOO_LONG)
    if skipped == 1:
        parts.append("1 event was left out.")
    elif skipped > 1:
        parts.append(f"{skipped} events were left out.")
    return " ".join(parts)


def events_ics(events, zone: str = "UTC") -> str:
    """One calendar file. The shared link's reader accepts this same text."""
    target = _safe_zone(zone if isinstance(zone, str) else "")
    tz_name = getattr(target, "key", None) or "UTC"
    calendar = Calendar()
    calendar.add("prodid", "-//Agent Betty//Calendar//EN")
    calendar.add("version", "2.0")
    calendar.add("calscale", "GREGORIAN")
    first, last = _export_span(events)
    try:
        block = Timezone.from_tzid(tz_name, first_date=first, last_date=last)
    except Exception:
        tz_name = "UTC"
        block = Timezone.from_tzid("UTC", first_date=first, last_date=last)
    if block.get("comment") is not None:
        del block["comment"]
    calendar.add_component(block)
    for event in list(events or [])[:2000]:
        if not isinstance(event, dict):
            continue
        comp = _export_one(event, tz_name)
        if comp is not None:
            calendar.add_component(comp)
    return calendar.to_ical().decode("utf-8")


def _calendar_body(text: str) -> str | None:
    raw = str(text or "")
    upper = raw.upper()
    start = upper.find("BEGIN:VCALENDAR")
    if start < 0:
        return None
    end = upper.find("END:VCALENDAR", start)
    if end < 0:
        return None
    return raw[start:end + len("END:VCALENDAR")]


def _blank_event() -> dict:
    return {
        "title": "",
        "date": "",
        "start": "",
        "end": "",
        "where": "",
        "notes": "",
        "all_day": False,
        "type": "appointment",
        "remind": "1h",
        "repeat": "none",
        "repeat_interval": 1,
        "repeat_byday": [],
        "repeat_until": "",
        "shared": True,
        "exdates": [],
        "end_date": "",
        "zone_note": "",
    }


def _safe_zone(name: str):
    text = str(name or "").strip()
    if text:
        try:
            return ZoneInfo(text)
        except Exception:
            mapped = _WINDOWS.get(text.lower())
            if mapped:
                return ZoneInfo(mapped)
    return ZoneInfo("UTC")


def _named_zone(name: str, target, event: dict):
    text = str(name or "").strip().strip('"')
    if not text:
        return target
    try:
        return ZoneInfo(text)
    except Exception:
        mapped = _WINDOWS.get(text.lower())
        if mapped:
            return ZoneInfo(mapped)
    if text and not event.get("zone_note"):
        event["zone_note"] = f"Dropped time zone {text}"
    return target


def _clip(comp, name: str, limit: int) -> str:
    if comp.get(name) is None:
        return ""
    try:
        raw = comp.decoded(name)
    except Exception:
        raw = comp.get(name)
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8", "replace")
    return str(raw or "").replace("\x00", "")[:limit]


def _in_zone(value, target, note: dict, tzid: str):
    if not isinstance(value, datetime):
        return value
    if value.tzinfo is not None:
        return value
    source = _named_zone(tzid, target, note) if tzid else target
    return value.replace(tzinfo=source)


def _as_local_day(value, target, note: dict, tzid: str) -> str:
    if isinstance(value, datetime):
        local = _in_zone(value, target, note, tzid).astimezone(target)
        return local.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return ""


def _as_local_clock(value, target, note: dict, tzid: str):
    if isinstance(value, datetime):
        local = _in_zone(value, target, note, tzid).astimezone(target)
        return local.date().isoformat(), local.strftime("%H:%M"), False
    if isinstance(value, date):
        return value.isoformat(), "", True
    return "", "", True


def _exdates_of(comp, target, note: dict) -> list[str]:
    raw = comp.get("exdate")
    if raw is None:
        return []
    groups = raw if isinstance(raw, list) else [raw]
    found = []
    for group in groups:
        dts = getattr(group, "dts", None) or [group]
        for item in dts:
            value = getattr(item, "dt", item)
            params = getattr(item, "params", {}) or {}
            tzid = str(params.get("TZID") or "")
            day = _as_local_day(value, target, note, tzid)
            if day and day not in found:
                found.append(day)
    return found


def _rule_map(raw) -> dict:
    data = {}
    for key, value in dict(raw).items():
        data[str(key).upper()] = value if isinstance(value, list) else [value]
    return data


def _wall_start(event: dict) -> datetime:
    year, month, day = (int(part) for part in str(event.get("date") or "").split("-"))
    hour, minute = 0, 0
    clock = str(event.get("start") or "")
    if len(clock) >= 5 and clock[2] == ":":
        hour, minute = int(clock[0:2]), int(clock[3:5])
    return datetime(year, month, day, hour, minute)


def _rrule_lines(raw) -> list[str]:
    items = raw if isinstance(raw, list) else [raw]
    lines = []
    for item in items:
        if item is None:
            continue
        if hasattr(item, "to_ical"):
            text = item.to_ical().decode("utf-8", "replace").strip()
        else:
            text = str(item).strip()
        if text.upper().startswith("RRULE:"):
            text = text.split(":", 1)[1].strip()
        if text and text not in lines:
            lines.append(text[:500])
    return lines


def _rule_dates(
    lines: list[str],
    start: datetime,
    end: datetime,
    low: datetime | None = None,
    cap: int | None = None,
) -> list[str]:
    """Dates from the file rule inside the window. dateutil is the only expander.

    The cap counts dates inside that window, not dates before it.
    """
    limit = _DATE_CAP if cap is None else cap
    if limit < 1 or end < start:
        return []
    lower = start if low is None else low
    if lower > end:
        return []
    if len(lines) == 1:
        parsed = rrulestr(lines[0], dtstart=start)
    else:
        parsed = rruleset()
        for line in lines:
            parsed.rrule(rrulestr(line, dtstart=start))
    found = []
    for item in parsed.between(lower, end, inc=True):
        day = item.date().isoformat()
        if day not in found:
            found.append(day)
        if len(found) >= limit:
            break
    return found


def _drop_guess(event: dict) -> None:
    event["repeat"] = "none"
    event["repeat_interval"] = 1
    event.pop("repeat_byday", None)
    event.pop("repeat_until", None)


def _day_clock(today: date | datetime | None) -> datetime:
    if isinstance(today, datetime):
        return today.replace(tzinfo=None, microsecond=0)
    if isinstance(today, date):
        return datetime(today.year, today.month, today.day)
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def _stretch_bounds(today: datetime) -> tuple[datetime, datetime]:
    day = today.date()
    start = datetime.combine(day - timedelta(days=_LOOKBACK_DAYS), datetime.min.time())
    last = day + timedelta(days=_WINDOW_DAYS)
    return start, datetime(last.year, last.month, last.day, 23, 59, 59)


def _fill_file_dates(event: dict, today: date | datetime | None = None) -> None:
    """The page, reminders, morning, and Ask read repeat_dates. They do not guess.

    Only dates inside the stretch around today are kept. A rule that never
    matches keeps its own first day so the event does not vanish.
    """
    lines = [line for line in str(event.get("rrule") or "").splitlines() if line.strip()]
    if not lines or not event.get("date"):
        return
    try:
        start = _wall_start(event)
    except (TypeError, ValueError):
        _drop_guess(event)
        event["repeat_dates"] = [event["date"]]
        event["repeat_note"] = _REPEAT_NOTE
        return
    span_start, span_end = _stretch_bounds(_day_clock(today))
    end = span_end
    until = str(event.get("repeat_until") or "")
    if len(until) == 10:
        try:
            stop = datetime.fromisoformat(until).replace(hour=23, minute=59, second=59)
        except ValueError:
            stop = None
        if stop is not None and stop < end:
            end = stop
    skip = {str(day) for day in (event.get("exdates") or [])}
    try:
        dates = _rule_dates(lines, start, end, low=span_start) if span_start <= end else []
    except (ValueError, TypeError, OverflowError, AttributeError):
        _drop_guess(event)
        event["repeat_dates"] = [] if event["date"] in skip else [event["date"]]
        event["repeat_note"] = _REPEAT_NOTE
        return
    if dates:
        event["repeat_dates"] = [day for day in dates if day not in skip]
        return
    # No date in the stretch. A rule that already matched before the stretch
    # stays empty. A rule that has not matched by the end of the stretch keeps
    # its own first day.
    try:
        earlier = (
            _rule_dates(lines, start, span_start, cap=1)
            if span_start > start
            else []
        )
    except (ValueError, TypeError, OverflowError, AttributeError):
        earlier = []
    if not earlier and event["date"] not in skip:
        event["repeat_dates"] = [event["date"]]
    else:
        event["repeat_dates"] = []


def refresh_saved(event: dict, today: date | datetime | None = None) -> dict:
    """Fill repeat_dates again from a saved file rule, for the stretch around today."""
    if isinstance(event, dict) and str(event.get("rrule") or "").strip() and event.get("date"):
        _fill_file_dates(event, today)
    return event


def _bounded_count_until(event: dict, lines: list[str], count: int) -> str:
    """The last counted day inside two years. A rule that never matches does not run to year 9999."""
    start = _wall_start(event)
    end = start + timedelta(days=_WINDOW_DAYS)
    dates = _rule_dates(lines, start, end)
    if len(dates) < count:
        return ""
    return dates[count - 1]


def _unread(event: dict) -> None:
    _drop_guess(event)
    if event.get("date"):
        event["repeat_dates"] = [event["date"]]
    event["repeat_note"] = _REPEAT_NOTE


def _apply_rrule(event: dict, comp, target) -> None:
    try:
        raw = comp.get("rrule")
        if raw is None or not event.get("date"):
            return
        lines = _rrule_lines(raw)
        if lines:
            event["rrule"] = "\n".join(lines)
        data = _rule_map(raw[0] if isinstance(raw, list) else raw)
        freq = str((data.get("FREQ") or [""])[0] or "").upper()
        kind = {"DAILY": "daily", "WEEKLY": "weekly", "MONTHLY": "monthly", "YEARLY": "yearly"}.get(freq)
        if kind:
            try:
                interval = int((data.get("INTERVAL") or [1])[0] or 1)
            except (TypeError, ValueError):
                interval = 1
            event["repeat"] = kind
            event["repeat_interval"] = max(1, min(99, interval))
            byday = [str(token).strip().upper() for token in (data.get("BYDAY") or []) if str(token).strip()]
            if byday:
                event["repeat_byday"] = byday
        if data.get("UNTIL"):
            until = _as_local_day(data["UNTIL"][0], target, event, "")
            if until:
                event["repeat_until"] = until
        elif lines and data.get("COUNT"):
            try:
                count = int(data["COUNT"][0])
            except (TypeError, ValueError):
                count = 0
            if count > 0:
                until = _bounded_count_until(event, lines, min(count, 400))
                if until:
                    event["repeat_until"] = until
    except (BrokenCalendarProperty, ValueError, TypeError, OverflowError, AttributeError, KeyError):
        event.pop("rrule", None)
        _unread(event)


def _event_from(comp, target) -> dict | None:
    if comp is None or comp.get("dtstart") is None:
        return None
    event = _blank_event()
    event["title"] = _clip(comp, "summary", 80)
    event["where"] = _clip(comp, "location", 120)
    event["notes"] = _clip(comp, "description", 400)
    start_prop = comp.get("dtstart")
    day, clock, all_day = _as_local_clock(start_prop.dt, target, event, str(start_prop.params.get("TZID") or ""))
    event["date"] = day
    event["all_day"] = all_day
    event["start"] = "" if all_day else clock
    end_prop = comp.get("dtend")
    if end_prop is not None:
        end_day, end_clock, end_all = _as_local_clock(end_prop.dt, target, event, str(end_prop.params.get("TZID") or ""))
        event["end_date"] = end_day
        if end_all:
            event["all_day"] = True
        elif not all_day:
            event["end"] = end_clock
    event["exdates"] = _exdates_of(comp, target, event)
    _apply_rrule(event, comp, target)
    return event


def _cancelled(comp) -> bool:
    return str(comp.get("status") or "").strip().upper() == "CANCELLED"


def _tidy(event: dict) -> dict | None:
    end_date = event.pop("end_date", "")
    if (
        not event.get("rrule")
        and event.get("all_day")
        and end_date
        and event.get("date")
        and end_date > _add_days(event["date"], 1)
    ):
        if event.get("repeat") == "none":
            event["repeat"] = "daily"
        event["repeat_until"] = _add_days(end_date, -1)
    if not event.get("date") or not event.get("title"):
        return None
    if not event.get("zone_note"):
        event.pop("zone_note", None)
    if not event.get("repeat_byday"):
        event.pop("repeat_byday", None)
    if not event.get("repeat_until"):
        event.pop("repeat_until", None)
    if not event.get("exdates"):
        event.pop("exdates", None)
    return event


def _build_group(group, target, today: date | datetime | None = None) -> list[dict]:
    masters = [comp for comp in group if comp.get("recurrence-id") is None]
    overrides = [comp for comp in group if comp.get("recurrence-id") is not None]
    master = masters[0] if masters else None
    if master is not None and _cancelled(master):
        return []
    row = _event_from(master, target) if master is not None else None
    extra = []
    moved = []
    for comp in overrides:
        rid = comp.get("recurrence-id")
        day = ""
        span = ""
        if rid is not None:
            day = _as_local_day(rid.dt, target, row or {}, str(rid.params.get("TZID") or ""))
            span = str(rid.params.get("RANGE") or "").upper()
        if day:
            extra.append(day)
        if row is not None and span == "THISANDFUTURE" and day:
            prev = _add_days(day, -1)
            current = str(row.get("repeat_until") or "")
            if not current or current > prev:
                row["repeat_until"] = prev
        if _cancelled(comp):
            continue
        one = _event_from(comp, target)
        if one:
            moved.append(one)
    out = []
    if row is not None:
        found = list(row.get("exdates") or [])
        for day in extra:
            if day not in found:
                found.append(day)
        row["exdates"] = found
        _fill_file_dates(row, today)
        cleaned = _tidy(row)
        if cleaned:
            out.append(cleaned)
    for one in moved:
        cleaned = _tidy(one)
        if cleaned:
            out.append(cleaned)
    return out


def _add_days(day: str, days: int) -> str:
    year, month, number = (int(part) for part in day.split("-"))
    return (datetime(year, month, number) + timedelta(days=days)).date().isoformat()


def _iso_day(value) -> str:
    text = str(value or "")[:10]
    if len(text) != 10 or text[4] != "-" or text[7] != "-":
        return ""
    try:
        date.fromisoformat(text)
    except ValueError:
        return ""
    return text


def _clock(value) -> str:
    text = str(value or "")
    if len(text) == 5 and text[2] == ":" and text[:2].isdigit() and text[3:].isdigit():
        return text
    return ""


def _uid(event: dict) -> str:
    raw = str(event.get("id") or "event")
    clean = "".join(ch for ch in raw if ch.isalnum() or ch in "-_")[:80]
    return f"{clean or 'event'}@agentbetty"


def _export_span(events):
    days = []
    for event in events or []:
        if not isinstance(event, dict):
            continue
        for key in ("date", "repeat_until"):
            found = _iso_day(event.get(key))
            if found:
                days.append(date.fromisoformat(found))
    if not days:
        today = datetime.now(timezone.utc).date()
        return today, today + timedelta(days=14)
    first = min(days) - timedelta(days=1)
    last = max(days) + timedelta(days=370)
    if last <= first:
        last = first + timedelta(days=14)
    return first, last


def _export_rule(event: dict) -> dict | None:
    kind = {"daily": "DAILY", "weekly": "WEEKLY", "monthly": "MONTHLY", "yearly": "YEARLY"}.get(str(event.get("repeat") or ""))
    if not kind:
        return None
    rule = {"freq": [kind]}
    try:
        interval = int(event.get("repeat_interval") or 1)
    except (TypeError, ValueError):
        interval = 1
    interval = max(1, min(99, interval))
    if interval > 1:
        rule["interval"] = [interval]
    days = []
    for token in event.get("repeat_byday") or []:
        text = str(token or "").strip().upper()
        if text and len(text) <= 6:
            days.append(text)
    if days:
        rule["byday"] = days[:14]
    until = _iso_day(event.get("repeat_until"))
    if until:
        rule["until"] = [date.fromisoformat(until)]
    return rule


def _export_one(event: dict, tz_name: str):
    day = _iso_day(event.get("date"))
    if not day:
        return None
    comp = Event()
    comp.add("uid", _uid(event))
    comp.add("dtstamp", datetime.now(timezone.utc))
    title = str(event.get("title") or "").replace("\x00", "")[:80] or "Appointment"
    comp.add("summary", title)
    zone = ZoneInfo(tz_name)
    clock = _clock(event.get("start"))
    all_day = bool(event.get("all_day")) or not clock
    stamp = date.fromisoformat(day)
    if all_day:
        comp.add("dtstart", stamp)
    else:
        comp.add("dtstart", datetime(stamp.year, stamp.month, stamp.day, int(clock[:2]), int(clock[3:]), tzinfo=zone))
        end_clock = _clock(event.get("end"))
        if end_clock:
            comp.add("dtend", datetime(stamp.year, stamp.month, stamp.day, int(end_clock[:2]), int(end_clock[3:]), tzinfo=zone))
    where = str(event.get("where") or "").replace("\x00", "")[:120]
    notes = str(event.get("notes") or "").replace("\x00", "")[:400]
    if where:
        comp.add("location", where)
    if notes:
        comp.add("description", notes)
    raw_rule = str(event.get("rrule") or "").strip()
    if raw_rule:
        for line in raw_rule.splitlines():
            text = line.strip()
            if text:
                comp.add("rrule", vRecur.from_ical(text))
    else:
        rule = _export_rule(event)
        if rule:
            comp.add("rrule", rule)
    skips = []
    for item in event.get("exdates") or []:
        found = _iso_day(item)
        if found:
            skips.append(date.fromisoformat(found))
    if skips:
        comp.add("exdate", skips)
    return comp
