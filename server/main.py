"""
server/main.py

FastAPI application for TraderPilot AI -- read-mostly, localhost-only.
Every route is a thin JSON adapter over pipeline.py (the exact same
orchestration cli.py uses) and journal/store.py. No signal, indicator, or
journal logic lives here -- routes only fetch, serialize, and serve.

Binds 127.0.0.1 only, never 0.0.0.0 -- "no hosting" applies here just as
much as everywhere else in this project. Run as `python -m server.main`
from the project root (or via uvicorn server.main:app).
"""

from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from supabase import Client

import config
from journal.store import connect, get_all_trades, get_open_trades, get_trade_events
from pipeline import compute_r_multiple
from server.deps import get_db, snapshot_cache
from server.serializers import (
    serialize_candles,
    serialize_index_snapshot,
    serialize_levels,
    serialize_ticker_snapshot,
)
from signals.explain import GlossaryTracker
from userdata.store import ensure_schema

from server import errors
from server.routers import ALL as V1_ROUTERS

FRONTEND_DIST = Path(__file__).parent.parent / "dashboard" / "frontend" / "dist"

app = FastAPI(title="TraderPilot AI", docs_url=None, redoc_url=None, openapi_url=None)
errors.register(app)


@app.on_event("startup")
def _seed_supabase() -> None:
    """One-time seed (Default/Favorites watchlists + config.WATCHLIST) --
    cheap and idempotent, but there's no reason to pay a Supabase round trip
    for it on every request the way the old per-request ensure_schema() did
    against local sqlite."""
    ensure_schema(connect())


@app.middleware("http")
async def security_headers(request: Request, call_next):
    """Local-only app, but belt-and-braces: a restrictive CSP (no remote
    origins at all -- there is nothing remote to load by design), plus the
    standard no-sniff/no-referrer headers."""
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; font-src 'self' data:; "
        "style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


# ---------------------------------------------------------------------------
# Legacy API (parity with the retired Flask dashboard/app.py) -- the paths
# the existing frontend already calls. The richer /api/v1 surface is added
# by server/routers/*.
# ---------------------------------------------------------------------------


@app.get("/api/watchlist")
def api_watchlist():
    return {"index": config.INDEX_TICKER, "tickers": config.WATCHLIST}


@app.get("/api/snapshot/{ticker}")
def api_snapshot(ticker: str, conn: Client = Depends(get_db)):
    if ticker == config.INDEX_TICKER:
        return serialize_index_snapshot(snapshot_cache.get_index_snapshot(ticker))

    # A fresh GlossaryTracker per snapshot computation (not shared across
    # requests): the dashboard shows one ticker's explanation at a time, so
    # every ticker's panel gets full glossary definitions. Cached snapshots
    # still reuse the exact same already-computed text within the TTL.
    snap = snapshot_cache.get_ticker_snapshot(conn, ticker, GlossaryTracker())
    return serialize_ticker_snapshot(snap)


@app.get("/api/candles/{ticker}")
def api_candles(ticker: str, sessions: int = 1, conn: Client = Depends(get_db)):
    if ticker == config.INDEX_TICKER:
        snap = snapshot_cache.get_index_snapshot(ticker)
    else:
        snap = snapshot_cache.get_ticker_snapshot(conn, ticker, GlossaryTracker())

    if snap.error or snap.df is None:
        return {"ticker": ticker, "error": snap.error or "no data", "candles": []}

    open_trade = None
    if ticker != config.INDEX_TICKER:
        open_trades = get_open_trades(conn, ticker=ticker)
        if open_trades:
            latest = open_trades[0]
            open_trade = {
                "entry_price": latest["entry_price"],
                "stop_price": latest["stop_price"],
                "target_price": latest["target_price"],
                "signal_type": latest["signal_type"],
            }

    return {
        "ticker": ticker,
        "error": None,
        "candles": serialize_candles(snap.df, sessions),
        "levels": serialize_levels(snap.levels),
        "open_trade": open_trade,
    }


@app.get("/api/journal/open")
def api_journal_open(conn: Client = Depends(get_db)):
    trades = get_open_trades(conn)
    return [{**t, "events": get_trade_events(conn, t["id"])} for t in trades]


@app.get("/api/journal/history")
def api_journal_history(conn: Client = Depends(get_db)):
    closed = [t for t in get_all_trades(conn) if t["status"] != "OPEN"]
    return [{**t, "r_multiple": compute_r_multiple(t)} for t in closed]


# ---------------------------------------------------------------------------
# /api/v1 -- the TraderPilot AI surface (server/routers/*). Registered
# BEFORE the SPA catch-all below, which would otherwise swallow them.
# ---------------------------------------------------------------------------

for router in V1_ROUTERS:
    app.include_router(router)


# ---------------------------------------------------------------------------
# Built-frontend serving (registered last so /api/* always wins)
# ---------------------------------------------------------------------------


def _frontend_dist() -> Path:
    """Indirection so tests can monkeypatch server.main.FRONTEND_DIST."""
    return FRONTEND_DIST


@app.get("/")
def serve_index():
    index = _frontend_dist() / "index.html"
    if not index.exists():
        return JSONResponse(
            status_code=501,
            content={
                "error": "frontend not built yet -- run `npm run build` in dashboard/frontend, "
                "or use the dashboard-dev launch.json config for hot-reload development."
            },
        )
    return FileResponse(index)


@app.get("/{asset_path:path}")
def serve_static_asset(asset_path: str):
    dist = _frontend_dist().resolve()
    # resolve() + relative_to guard: a traversal like ../../config.py must
    # never escape the dist directory.
    candidate = (dist / asset_path).resolve()
    try:
        candidate.relative_to(dist)
    except ValueError:
        return JSONResponse(status_code=404, content={"error": "not found"})
    if candidate.is_file():
        return FileResponse(candidate)
    # SPA fallback: client-side routes (e.g. /analytics) reload to index.html.
    index = dist / "index.html"
    if index.exists() and "." not in asset_path.rsplit("/", 1)[-1]:
        return FileResponse(index)
    return JSONResponse(status_code=404, content={"error": "not found"})


def main() -> None:
    import uvicorn

    # Host is deliberately hardcoded to loopback -- this app is never meant
    # to be reachable from another machine.
    uvicorn.run(app, host="127.0.0.1", port=config.DASHBOARD_PORT, log_level="info")


if __name__ == "__main__":
    main()
