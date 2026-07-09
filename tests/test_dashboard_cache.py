"""
tests/test_dashboard_cache.py

TTLCache's timing logic is tested with an injectable fake clock (a plain
counter, no real sleeps) so the "stale after N seconds" behavior is exact
and instant, not a real-time-dependent test.
"""

from dashboard.cache import TTLCache


class FakeClock:
    """A controllable clock: starts at 0, advances only when told to."""

    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def advance(self, seconds: float):
        self.now += seconds


def _counting_compute(calls: list):
    """Returns a zero-arg callable that appends to `calls` and returns the
    call count -- lets a test assert exactly how many times compute() ran."""

    def compute():
        calls.append(1)
        return len(calls)

    return compute


def test_first_call_always_computes():
    clock = FakeClock()
    cache = TTLCache(ttl_seconds=60, clock=clock)
    calls = []

    result = cache.get_or_refresh("A.NS", _counting_compute(calls))

    assert result == 1
    assert len(calls) == 1


def test_call_within_ttl_reuses_cached_value_without_recomputing():
    clock = FakeClock()
    cache = TTLCache(ttl_seconds=60, clock=clock)
    calls = []
    compute = _counting_compute(calls)

    first = cache.get_or_refresh("A.NS", compute)
    clock.advance(30)  # still within the 60s TTL
    second = cache.get_or_refresh("A.NS", compute)

    assert first == second == 1
    assert len(calls) == 1  # compute() only ran once


def test_call_after_ttl_elapsed_recomputes():
    clock = FakeClock()
    cache = TTLCache(ttl_seconds=60, clock=clock)
    calls = []
    compute = _counting_compute(calls)

    first = cache.get_or_refresh("A.NS", compute)
    clock.advance(61)  # just past the 60s TTL
    second = cache.get_or_refresh("A.NS", compute)

    assert first == 1
    assert second == 2
    assert len(calls) == 2


def test_call_exactly_at_ttl_boundary_recomputes():
    # ttl_seconds=60: an elapsed time of exactly 60 should NOT count as
    # "still fresh" (strict < in the cache, not <=) -- confirms the
    # boundary is inclusive of staleness, not of freshness.
    clock = FakeClock()
    cache = TTLCache(ttl_seconds=60, clock=clock)
    calls = []
    compute = _counting_compute(calls)

    cache.get_or_refresh("A.NS", compute)
    clock.advance(60)
    cache.get_or_refresh("A.NS", compute)

    assert len(calls) == 2


def test_different_keys_are_cached_independently():
    clock = FakeClock()
    cache = TTLCache(ttl_seconds=60, clock=clock)
    calls_a, calls_b = [], []

    result_a = cache.get_or_refresh("A.NS", _counting_compute(calls_a))
    result_b = cache.get_or_refresh("B.NS", _counting_compute(calls_b))
    # re-request A.NS immediately -- must not touch B.NS's counter
    cache.get_or_refresh("A.NS", _counting_compute(calls_a))

    assert result_a == 1
    assert result_b == 1
    assert len(calls_a) == 1
    assert len(calls_b) == 1
