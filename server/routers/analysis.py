"""server/routers/analysis.py -- the full AI analysis for one ticker, plus
the audit trail of past verdicts."""

import sqlite3

from fastapi import APIRouter, Depends

import config
from analysis.engine import analyze, audit_payload
from regime.engine import get_regime
from server.deps import get_db, snapshot_cache
from server.errors import NotFoundError
from server.serializers import serialize_analysis
from signals.explain import GlossaryTracker
from userdata.store import get_analysis_history, get_settings, record_analysis, valid_ticker

router = APIRouter(prefix="/api/v1/analysis", tags=["analysis"])


@router.get("/{ticker}")
def full_analysis(ticker: str, conn: sqlite3.Connection = Depends(get_db)):
    ticker = ticker.upper()
    if not valid_ticker(ticker):
        raise ValueError(f"invalid ticker format: {ticker!r}")
    if ticker == config.INDEX_TICKER:
        raise ValueError(
            f"{ticker} is the index -- it has no traded volume, so signal analysis would be dishonest. "
            "It appears as market backdrop on the overview instead."
        )

    snapshot = snapshot_cache.get_ticker_snapshot(conn, ticker, GlossaryTracker())
    result = analyze(conn, snapshot, settings=get_settings(conn), regime=get_regime(conn))

    if result.error is None:
        record_analysis(
            conn,
            ticker,
            result.interval,
            result.candle_ts,
            result.confluence.verdict,
            result.confluence.confidence,
            audit_payload(result),
        )

    return serialize_analysis(result)


@router.get("/{ticker}/history")
def verdict_history(ticker: str, limit: int = 100, conn: sqlite3.Connection = Depends(get_db)):
    ticker = ticker.upper()
    if not valid_ticker(ticker):
        raise ValueError(f"invalid ticker format: {ticker!r}")
    history = get_analysis_history(conn, ticker, limit=min(limit, 500))
    if not history:
        raise NotFoundError(f"no analyses recorded yet for {ticker}")
    return history
