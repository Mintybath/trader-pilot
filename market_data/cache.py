"""
market_data/cache.py

CandleCache -- a candle-boundary-aware cache for OHLCV history, replacing
flat-TTL polling for provider-backed fetches. Rather than "refresh every N
seconds" (dashboard/cache.TTLCache's approach, still used unchanged for the
core pipeline.py path), this asks "has a new candle actually had time to
close since I last fetched?" and only re-fetches then -- during a 15m
candle, requests 2 minutes apart both reuse the exact same cached frame;
outside market hours, nothing re-fetches at all until the next session.

Honest limitation: yfinance's `.history()` has no incremental/delta
endpoint -- there is no cheaper partial request to make even if we wanted
one. "Avoid downloading data that already exists" is therefore achieved
temporally (don't ask again until a new candle is actually due), not via
partial-range HTTP requests Yahoo's free API doesn't support.
"""

from datetime import datetime

from market_data.session import IST, next_candle_close


class CandleCache:
    """
    get_or_refresh(symbol, interval, compute) returns the cached DataFrame
    for (symbol, interval) if no new candle should exist yet, otherwise
    calls compute(), caches, and returns the fresh result.

    `refresh_buffer_seconds` accounts for provider publish lag -- Yahoo
    doesn't necessarily have a freshly-closed candle available the instant
    it closes, so the cache waits a few extra seconds past the computed
    close time before treating the cache as stale.

    `now_fn` is an injectable wall-clock source (defaults to real IST time)
    so tests can drive candle-boundary crossings deterministically without
    real sleeps -- the same injectable-clock convention
    dashboard/cache.TTLCache already established, adapted here from
    "elapsed seconds" to "past the next expected candle close".
    """

    def __init__(self, refresh_buffer_seconds: float = 10.0, now_fn=None):
        self._buffer = refresh_buffer_seconds
        self._now_fn = now_fn or (lambda: datetime.now(IST))
        self._entries: dict[tuple[str, str], dict] = {}

    def get_or_refresh(self, symbol: str, interval: str, compute):
        key = (symbol, interval)
        entry = self._entries.get(key)

        if entry is not None and not self._is_stale(entry):
            return entry["data"]

        data = compute()
        self._entries[key] = {"data": data, "next_close": next_candle_close(interval, self._now_fn())}
        return data

    def _is_stale(self, entry: dict) -> bool:
        seconds_past_expected_close = (self._now_fn() - entry["next_close"]).total_seconds()
        return seconds_past_expected_close >= self._buffer
