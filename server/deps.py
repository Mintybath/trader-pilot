"""
server/deps.py

Dependency wiring for the FastAPI app: the shared snapshot cache singleton
and the shared Supabase client. Routes never construct their own
dependencies -- they receive them here, the same injectable style the rest
of the codebase uses (connect(), TTLCache(clock=...)).
"""

from collections.abc import Iterator

from supabase import Client

from dashboard.cache import SnapshotCache
from journal.store import connect
from market_data.cache import CandleCache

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


def get_db() -> Iterator[Client]:
    """The shared Supabase client. Unlike the old sqlite3 connection this
    replaced, it's a stateless REST client safely reused across requests --
    no per-request open/close, no ensure_schema() call here (that now runs
    once at server startup, see server/main.py)."""
    yield connect()
