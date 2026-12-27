"""The suite clock is the one this run set."""

import os
from datetime import datetime, timezone

import pytest


def test_the_suite_clock_matches_the_moved_day():
    raw = os.environ.get("BETTY_TEST_CLOCK", "").strip()
    if not raw:
        pytest.skip("this run starts at the clock pytest saw when it started")
    start = datetime.fromisoformat(raw)
    if start.tzinfo is None:
        start = start.replace(tzinfo=timezone.utc)
    now = datetime.now(timezone.utc)
    assert now.date() == start.astimezone(timezone.utc).date()
