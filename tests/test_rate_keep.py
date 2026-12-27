"""Idle address buckets are forgotten. A spent burst refills at the plan rate."""

import math
import time

import limits

OPEN_READS = 19
OPENS = 6
OPEN_SPAN = 40.0
TABS = ("who:mem-lumen-440:tab-a:read", "who:mem-lumen-440:tab-b:read")
FLOOD_EACH = 10
FLOOD_SECONDS = 120
ADDRESSES = 20_000


def _clock(monkeypatch, start=5_000_000.0):
    state = {"now": start}
    monkeypatch.setattr(limits, "monotonic_now", lambda: state["now"])
    return state


def _moving_window(burst, rate, stamps):
    """The count replaced here: one full burst, then nothing until it ages out."""
    if burst <= 0 or rate <= 0:
        return 0
    window = max(1, math.ceil(burst / rate - 1e-6))
    hits = []
    allowed = 0
    for stamp in stamps:
        hits = [hit for hit in hits if stamp - hit < window]
        if len(hits) < burst:
            hits.append(stamp)
            allowed += 1
    return allowed


def _token_bucket(burst, rate, stamps):
    """The count from before the moving window: the burst, then `rate` each second."""
    if burst <= 0 or rate <= 0:
        return 0
    tokens = float(burst)
    stamp_at = None
    allowed = 0
    for stamp in stamps:
        if stamp_at is not None:
            tokens = min(float(burst), tokens + (stamp - stamp_at) * rate)
        stamp_at = stamp
        if tokens >= 1:
            tokens -= 1
            allowed += 1
    return allowed


def _run(buckets, key, kind, stamps, state):
    allowed = 0
    for stamp in stamps:
        state["now"] = stamp
        if buckets.allow(key, kind):
            allowed += 1
    return allowed


def test_six_opens_in_forty_seconds_are_allowed_and_a_read_flood_is_not(monkeypatch):
    state = _clock(monkeypatch)
    burst, rate = limits.PLAN["read"]
    opens = []
    for index in range(OPENS):
        at = index * (OPEN_SPAN / OPENS)
        opens.extend([at] * OPEN_READS)
    flood = []
    for second in range(FLOOD_SECONDS):
        flood.extend([float(second)] * FLOOD_EACH)
    before_open = _moving_window(burst, rate, opens)
    after_open = _token_bucket(burst, rate, opens)
    before_flood = _moving_window(burst, rate, flood)
    after_flood = _token_bucket(burst, rate, flood)
    assert before_open < len(opens)
    assert after_open == len(opens)
    assert after_flood < len(flood)
    assert before_flood < len(flood)
    buckets = limits.Buckets()
    for key in TABS:
        assert _run(buckets, key, "read", opens, state) == after_open
    state["now"] = 9_000_000.0
    flooded = limits.Buckets()
    assert _run(flooded, "198.51.100.70", "read", flood, state) == after_flood
    assert (before_open, after_open) == (100, OPEN_READS * OPENS)
    # Ten reads a second for two minutes. The old window goes quiet after the
    # burst, so its two-minute total is 300. The bucket keeps serving the plan
    # rate and allows 338. Both are far under the 1,200 that were sent.
    assert (before_flood, after_flood) == (300, 338)
    assert after_flood < len(flood)


def test_every_plan_refills_at_its_rate_instead_of_waiting_out_the_window(monkeypatch):
    state = _clock(monkeypatch, 6_000_000.0)
    buckets = limits.Buckets()
    for kind, (burst, rate) in limits.PLAN.items():
        key = f"plan-{kind}"
        state["now"] = 6_000_000.0
        for _ in range(int(burst)):
            assert buckets.allow(key, kind) is True
        assert buckets.allow(key, kind) is False
        # A fraction of one token. A fixed 0.05s already refills a fast plan.
        step = 0.2 / float(rate)
        state["now"] += step
        assert buckets.allow(key, kind) is False
        state["now"] += max(1.0, math.ceil(1.0 / float(rate))) - step
        gained = 0
        while buckets.allow(key, kind):
            gained += 1
            if gained > int(burst):
                break
        assert gained >= 1
        assert gained <= max(1, math.ceil(float(rate)))


def test_old_address_buckets_are_dropped_and_the_cap_stays_closed(monkeypatch):
    state = _clock(monkeypatch, 7_000_000.0)
    buckets = limits.Buckets()
    allowed = 0
    for index in range(ADDRESSES):
        if buckets.allow(f"ip:198.51.{index // 256}.{index % 256}:read", "read"):
            allowed += 1
    assert allowed == limits.KEY_CAP
    assert buckets.tracked() == limits.KEY_CAP
    assert buckets.allow("ip:203.0.113.70:read", "read") is False
    assert buckets.tracked() == limits.KEY_CAP
    signed = "who:mem-lumen-440:desk-7:read"
    assert buckets.allow(signed, "read") is True
    assert buckets.allow("ip:203.0.113.70:read", "read") is False
    first = "ip:198.51.0.0:read"
    burst = int(limits.PLAN["read"][0])
    for _ in range(burst - 1):
        assert buckets.allow(first, "read") is True
    assert buckets.allow(first, "read") is False
    state["now"] += 86_400
    assert buckets.tracked() == 0
    assert buckets.allow(first, "read") is True


def _fill(buckets, prefix, count, kind):
    allowed = 0
    for index in range(count):
        if buckets.allow(f"{prefix}{index}:read", kind):
            allowed += 1
    return allowed


def test_one_request_stays_fast_as_the_table_grows(monkeypatch):
    _clock(monkeypatch, 8_000_000.0)
    small = limits.Buckets()
    assert _fill(small, "who:mem-hinge:", 100, "read") == 100
    large = limits.Buckets()
    assert _fill(large, "who:mem-sill:", 20_000, "read") == 20_000

    def sample(buckets, key):
        for _ in range(5):
            assert buckets.allow(key, "read")
        started = time.perf_counter()
        for _ in range(40):
            assert buckets.allow(key, "read")
        return time.perf_counter() - started

    small_s = sample(small, "who:mem-hinge:0:read")
    large_s = sample(large, "who:mem-sill:0:read")
    assert large_s < max(4 * small_s, 0.05)


def test_a_full_address_table_still_accepts_sign_in(monkeypatch):
    _clock(monkeypatch, 8_100_000.0)
    buckets = limits.Buckets()
    allowed = 0
    for index in range(limits.KEY_CAP):
        if buckets.allow(f"ip:198.51.{index // 256}.{index % 256}:read", "read"):
            allowed += 1
    assert allowed == limits.KEY_CAP
    assert buckets.allow("ip:203.0.113.71:read", "read") is False
    assert buckets.allow("ip:203.0.113.81:signin", "signin") is True


def test_a_full_signed_in_class_still_admits_one_more(monkeypatch):
    _clock(monkeypatch, 8_200_000.0)
    monkeypatch.setattr(limits, "OPEN_CAP", 4)
    monkeypatch.setattr(limits, "SIGNIN_CAP", 4)
    opened = limits.Buckets()
    for index in range(4):
        assert opened.allow(f"who:mem-rail:{index}:read", "read")
    assert opened.allow("who:mem-rail:next:read", "read") is True
    assert opened.tracked() == 4
    signing = limits.Buckets()
    for index in range(4):
        assert signing.allow(f"ip:198.51.100.{index}:signin", "signin")
    assert signing.allow("ip:198.51.100.9:signin", "signin") is True
    assert signing.tracked() == 4
