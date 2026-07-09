"""
dashboard/cache.py

A small TTL cache in front of pipeline.py's snapshot functions -- the
"don't hammer yfinance" layer. dashboard/app.py calls into this rather than
calling pipeline.py directly, so several browser requests (or several open
tabs) within DASHBOARD_REFRESH_SECONDS of each other reuse the same
snapshot instead of each triggering its own yfinance pull -- and, since
pipeline.get_ticker_snapshot also writes to the paper trade journal, this
is also what keeps journal writes throttled to roughly once per refresh
window rather than once per page load.
"""

import time

from config import DASHBOARD_REFRESH_SECONDS
from pipeline import get_index_snapshot, get_ticker_snapshot


class TTLCache:
    """
    Generic string-keyed cache: get_or_refresh(key, compute) returns the
    cached value for `key` if it was computed less than `ttl_seconds` ago,
    otherwise calls `compute()`, caches the result, and returns it.

    `clock` is injectable (defaults to time.monotonic) so tests can control
    time deterministically without real sleeps.
    """

    def __init__(self, ttl_seconds: float, clock=time.monotonic):
        self._ttl_seconds = ttl_seconds
        self._clock = clock
        self._entries: dict[str, tuple[object, float]] = {}

    def get_or_refresh(self, key: str, compute):
        cached = self._entries.get(key)
        now = self._clock()

        if cached is not None:
            value, fetched_at = cached
            if now - fetched_at < self._ttl_seconds:
                return value

        value = compute()
        self._entries[key] = (value, now)
        return value


class SnapshotCache:
    """Thin wrapper wiring TTLCache to pipeline.py's two snapshot
    functions, keyed by ticker."""

    def __init__(self, ttl_seconds: float = DASHBOARD_REFRESH_SECONDS, clock=time.monotonic):
        self._cache = TTLCache(ttl_seconds, clock)

    def get_ticker_snapshot(self, conn, ticker: str, glossary):
        return self._cache.get_or_refresh(ticker, lambda: get_ticker_snapshot(conn, ticker, glossary))

    def get_index_snapshot(self, ticker: str):
        return self._cache.get_or_refresh(ticker, lambda: get_index_snapshot(ticker))
