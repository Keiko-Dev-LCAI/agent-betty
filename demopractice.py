"""Practice answers for a demo. Nothing here opens a wallet or an outside address."""

from __future__ import annotations

PRACTICE = "Practice"
DEMO_NOTE = "This is a demo, sample data only, and no invoice here will be paid."
SAMPLE_CARRIER_OTHER = "The demo checks only the sample carrier."
ADD_REFUSAL = "A demo does not add another agent's address."
RESTORE_REFUSAL = "A demo only restores a backup that a demo company made."
PRACTICE_CARD = "https://practice-agent.example/card.json"
PRACTICE_SKILL = "practice-check"
PRACTICE_NAME = "Practice Agent"
PRACTICE_SKILL_NAME = "Practice check"

_SAMPLE_ICS = "\n".join((
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//Agent Betty//Practice//EN",
    "BEGIN:VEVENT",
    "DTSTART;VALUE=DATE:20261224",
    "SUMMARY:Practice. Sample delivery",
    "END:VEVENT",
    "END:VCALENDAR",
    "",
))


def practice_answer() -> str:
    """The one fixed answer a practice agent gives. It starts with Practice."""
    return f"{PRACTICE}. {DEMO_NOTE}"


def sample_carrier_number() -> str:
    """The sample supplier's carrier number. The digits stay in that one place."""
    from sample_supplier.invoices import SAMPLE_USDOT
    return str(SAMPLE_USDOT)


def carrier_answer(number: str) -> dict:
    """A practice carrier line. Any other number gets the one exact sentence."""
    digits = "".join(ch for ch in str(number or "") if ch.isdigit())
    sample = "".join(ch for ch in sample_carrier_number() if ch.isdigit())
    if digits and digits == sample:
        text = f"{PRACTICE}. Sample carrier. {DEMO_NOTE}"
        return {"display": text, "raw": text, "practice": True}
    return {"display": SAMPLE_CARRIER_OTHER, "raw": SAMPLE_CARRIER_OTHER, "practice": True}


def sample_calendar_events(zone: str = "UTC") -> list:
    """The built-in sample calendar, parsed by the same reader as a real feed."""
    from calendarfetch import feed_events
    return feed_events(_SAMPLE_ICS, zone or "UTC")
