"""
server/deps.py

Dependency wiring for the FastAPI app: the shared snapshot cache singleton
and per-request journal DB connections. Routes never construct their own
dependencies -- they receive them here, the same injectable style the rest
of the codebase uses (connect(db_path=...), TTLCache(clock=...)).
"""

from collections.abc import Iterator

import sqlite3

from dashboard.cache import SnapshotCache, TTLCache
from journal.store import connect
from userdata.store import ensure_schema

# One cache for the whole process -- this is the "don't hammer yfinance"
# layer (see dashboard/cache.py); per-request caches would defeat it.
snapshot_cache = SnapshotCache()

# Non-default-interval candle pulls for the chart's interval switcher --
# same TTL discipline, keyed "ticker:interval".
candle_cache = TTLCache(ttl_seconds=60)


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
