"""
server/deps.py

Dependency wiring for the FastAPI app: the shared snapshot cache singleton
and per-request journal DB connections. Routes never construct their own
dependencies -- they receive them here, the same injectable style the rest
of the codebase uses (connect(db_path=...), TTLCache(clock=...)).
"""

from collections.abc import Iterator

import sqlite3

from dashboard.cache import SnapshotCache
from journal.store import connect
from market_data.cache import CandleCache
from userdata.store import ensure_schema

# One cache for the whole process -- this is the "don't hammer yfinance"
# layer (see dashboard/cache.py); per-request caches would defeat it. This
# one backs the CORE pipeline.py path (fetch -> indicators -> rules ->
# journal) and is untouched by the market-data-provider redesign.
snapshot_cache = SnapshotCache()

# Non-default-interval candle pulls for the chart's interval switcher --
# provider-backed and candle-boundary-aware (market_data/cache.py) rather
# than flat-TTL: a request 2 minutes into an unfinished 15m candle reuses
# the cached frame instead of re-fetching on a timer.
candle_cache = CandleCache()


def get_db() -> Iterator[sqlite3.Connection]:
    """Per-request DB connection (journal schema + userdata tables ensured),
    always closed after the response. Tests override this dependency with
    an in-memory database."""
    conn = connect(check_same_thread=False)
    ensure_schema(conn)
    try:
        yield conn
    finally:
        conn.close()
