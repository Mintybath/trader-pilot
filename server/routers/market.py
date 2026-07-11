"""server/routers/market.py -- the market overview: index backdrop plus a
mini-snapshot per watchlist ticker. Uses the shared SnapshotCache, so this
never multiplies yfinance traffic."""

import sqlite3

from fastapi import APIRouter, Depends

import config
from regime.engine import get_regime
from server.deps import get_db, snapshot_cache
from server.serializers import serialize_index_snapshot, serialize_regime, serialize_rule_result, safe_float
from signals.explain import GlossaryTracker
from userdata.store import get_watchlist

router = APIRouter(prefix="/api/v1/market", tags=["market"])


def _mini(snap) -> dict:
    if snap.error:
        return {"ticker": snap.ticker, "error": snap.error}

    df = snap.df
    latest_session = df["session_date"].iloc[-1]
    today = df[df["session_date"] == latest_session]
    session_open = float(today["Open"].iloc[0])
    price = float(snap.current_price)

    return {
        "ticker": snap.ticker,
        "error": None,
        "price": price,
        "session_change_pct": (price - session_open) / session_open if session_open else None,
        "trend": snap.trend,
        "signal": snap.rule_result.signal,
        "rule_result": serialize_rule_result(snap.rule_result),
        "vol_ratio": safe_float(df["vol_ratio"].iloc[-1]),
        "spark": [float(v) for v in today["Close"].tail(40)],
    }


@router.get("/overview")
def overview(conn: sqlite3.Connection = Depends(get_db)):
    index_snap = snapshot_cache.get_index_snapshot(config.INDEX_TICKER)

    tickers = [w["ticker"] for w in get_watchlist(conn)]
    minis = [_mini(snapshot_cache.get_ticker_snapshot(conn, t, GlossaryTracker())) for t in tickers]

    return {"index": serialize_index_snapshot(index_snap), "tickers": minis}


@router.get("/regime")
def regime(conn: sqlite3.Connection = Depends(get_db)):
    """Today's market-wide regime read (direction/volatility/day-type,
    reasoning, and suggested strategies) -- cached process-wide for
    config.REGIME_RESULT_TTL_SECONDS regardless of request volume."""
    return serialize_regime(get_regime(conn))
