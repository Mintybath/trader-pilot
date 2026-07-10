# server/routers/ -- the /api/v1 surface. Every router is a thin adapter:
# parse/validate -> call a service (analysis/, analytics/, risk/, userdata/,
# journal/) -> serialize. Zero business logic lives in these files.

from server.routers import (
    analysis,
    analytics,
    candles,
    journal,
    market,
    meta,
    risk,
    scanner,
    settings,
    symbols,
    watchlist,
)

ALL = [
    meta.router,
    watchlist.router,
    symbols.router,
    market.router,
    analysis.router,
    candles.router,
    journal.router,
    analytics.router,
    risk.router,
    settings.router,
    scanner.router,
]
