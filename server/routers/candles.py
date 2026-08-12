"""server/routers/candles.py -- chart data. The default interval rides the
shared SnapshotCache (full indicator overlays, unchanged -- still the
pipeline.py path that also drives signals/journal writes). Other intervals
are display-only OHLCV pulls (no signals, no journal activity) through the
provider-agnostic market_data layer and its candle-boundary-aware cache --
this is dashboard presentation code, not the trading engine, so it's the
one call site that was migrated onto MarketDataProvider.get_history()."""

from supabase import Client

from fastapi import APIRouter, Depends

import config
from journal.store import get_open_trades
from market_data.registry import get_provider
from server.deps import candle_cache, get_db, snapshot_cache
from server.serializers import serialize_candles, serialize_levels
from signals.explain import GlossaryTracker
from userdata.store import valid_ticker

router = APIRouter(prefix="/api/v1/candles", tags=["candles"])

# Interval -> safe period, each within data/fetch.py's documented yfinance
# caps (which fetch_ohlcv re-checks before any network call, still enforced
# since MarketDataProvider.get_history() delegates to it under the hood).
_INTERVAL_PERIODS = {"5m": "30d", "15m": config.PERIOD, "60m": "180d", "1d": "1y"}


def _basic_candles(df, max_rows: int) -> list[dict]:
    rows = []
    for ts, row in df.tail(max_rows).iterrows():
        rows.append(
            {
                "time": int(ts.timestamp()),
                "open": float(row["Open"]),
                "high": float(row["High"]),
                "low": float(row["Low"]),
                "close": float(row["Close"]),
                "volume": int(row["Volume"]),
            }
        )
    return rows


@router.get("/{ticker}")
def candles(
    ticker: str,
    interval: str = config.INTERVAL,
    sessions: int = 1,
    conn: Client = Depends(get_db),
):
    ticker = ticker.upper()
    if not valid_ticker(ticker):
        raise ValueError(f"invalid ticker format: {ticker!r}")
    if interval not in _INTERVAL_PERIODS:
        raise ValueError(f"interval must be one of {sorted(_INTERVAL_PERIODS)}")
    sessions = max(1, min(sessions, 30))

    if interval != config.INTERVAL:
        # Display-only view: raw OHLCV, no signal overlays (signals are
        # only computed on the interval the rule engine actually runs on).
        df = candle_cache.get_or_refresh(
            ticker,
            interval,
            lambda: get_provider().get_history(ticker, interval=interval, period=_INTERVAL_PERIODS[interval]),
        )
        return {
            "ticker": ticker,
            "interval": interval,
            "error": None,
            "candles": _basic_candles(df, max_rows=500),
            "levels": None,
            "open_trade": None,
            "note": f"{interval} view is display-only; analysis runs on {config.INTERVAL} candles.",
        }

    if ticker == config.INDEX_TICKER:
        snap = snapshot_cache.get_index_snapshot(ticker)
    else:
        snap = snapshot_cache.get_ticker_snapshot(conn, ticker, GlossaryTracker())

    if snap.error or snap.df is None:
        return {"ticker": ticker, "interval": interval, "error": snap.error or "no data", "candles": []}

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
        "interval": interval,
        "error": None,
        "candles": serialize_candles(snap.df, sessions),
        "levels": serialize_levels(snap.levels),
        "open_trade": open_trade,
    }
