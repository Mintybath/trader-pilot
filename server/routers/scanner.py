"""
server/routers/scanner.py

The Market Scanner API. Every route is a thin adapter over scanner/*
(scan orchestration, universe management) -- no scoring, tagging, or
analysis logic lives here. Universe writes reuse userdata's existing
multi-watchlist CRUD via scanner/universe.py; nothing here can write to
the paper-trading journal (scanner/snapshot.py's read-only construction
makes that structurally impossible, not just a convention followed here).
"""

import sqlite3
from typing import Literal

from fastapi import APIRouter, Depends, Query

import config
from analysis.engine import analyze
from regime.engine import get_regime
from scanner.beginner import explain_like_new, learn_section, trade_plan_checklist
from scanner.day_verdict import day_recommendation
from scanner.engine import SWING_INTERVAL, SWING_PERIOD, history_cache, scan_universe, to_scan_result
from scanner.filters import STRATEGY_FILTERS, validate_filters
from scanner.long_term import analyze_long_term
from scanner.snapshot import get_scan_snapshot
from scanner.universe import add_to_universe, get_scan_universe, remove_from_universe
from server.deps import get_db
from server.errors import NotFoundError
from server.serializers import serialize_analysis, serialize_day_recommendation, serialize_long_term_result, serialize_scan_result
from userdata.store import get_settings, valid_ticker

router = APIRouter(prefix="/api/v1/scanner", tags=["scanner"])

_TOP_N = 12
_DASHBOARD_SECTION_N = 8

Mode = Literal["intraday", "swing", "long_term"]


def _filters_param(filters: list[str] = Query(default=[])) -> set[str]:
    return validate_filters(filters)


@router.get("/filters")
def list_filters():
    return {"filters": list(STRATEGY_FILTERS)}


@router.get("/universe")
def universe(conn: sqlite3.Connection = Depends(get_db)):
    return {"tickers": get_scan_universe(conn)}


@router.post("/universe/{ticker}", status_code=201)
def add_universe_ticker(ticker: str, conn: sqlite3.Connection = Depends(get_db)):
    return add_to_universe(conn, ticker)


@router.delete("/universe/{ticker}")
def remove_universe_ticker(ticker: str, conn: sqlite3.Connection = Depends(get_db)):
    if not remove_from_universe(conn, ticker.upper()):
        raise NotFoundError(f"{ticker} is not in the scanner universe")
    return {"removed": ticker.upper()}


def _run_scan(conn: sqlite3.Connection, mode: str, filters: set[str]):
    settings = get_settings(conn)
    tickers = get_scan_universe(conn)
    regime = get_regime(conn)
    return scan_universe(tickers, mode, settings, filters=filters or None, regime=regime)


@router.get("/intraday")
def intraday(filters: set[str] = Depends(_filters_param), conn: sqlite3.Connection = Depends(get_db)):
    results = _run_scan(conn, "intraday", filters)
    return {"mode": "intraday", "count": len(results), "results": [serialize_scan_result(r) for r in results]}


@router.get("/swing")
def swing(filters: set[str] = Depends(_filters_param), conn: sqlite3.Connection = Depends(get_db)):
    results = _run_scan(conn, "swing", filters)
    return {"mode": "swing", "count": len(results), "results": [serialize_scan_result(r) for r in results]}


@router.get("/long-term")
def long_term(filters: set[str] = Depends(_filters_param), conn: sqlite3.Connection = Depends(get_db)):
    results = _run_scan(conn, "long_term", filters)
    return {"mode": "long_term", "count": len(results), "results": [serialize_scan_result(r) for r in results]}


@router.get("/dashboard")
def dashboard(conn: sqlite3.Connection = Depends(get_db)):
    """
    The Market Scanner landing page's sections, computed from two
    underlying scans (intraday + swing; long-term is its own slower scan)
    -- "Most Active", "Highest Relative Volume", "Recent Breakouts", and
    "Potential Reversals" are all slices of the SAME intraday scan rather
    than four separate re-scans of the universe.
    """
    settings = get_settings(conn)
    tickers = get_scan_universe(conn)
    regime = get_regime(conn)

    intraday_results = scan_universe(tickers, "intraday", settings, regime=regime)
    swing_results = scan_universe(tickers, "swing", settings, regime=regime)
    long_term_results = scan_universe(tickers, "long_term", settings)

    clean_intraday = [r for r in intraday_results if not r.error]
    most_active = sorted(clean_intraday, key=lambda r: r.vol_ratio or 0, reverse=True)
    highest_rvol = sorted(clean_intraday, key=lambda r: r.relative_volume or 0, reverse=True)
    breakouts = [r for r in clean_intraday if "Breakout" in r.tags]
    reversals = [r for r in clean_intraday if "Reversal" in r.tags]

    def top(results, n):
        return [serialize_scan_result(r) for r in results[:n]]

    return {
        "day_recommendation": serialize_day_recommendation(day_recommendation(intraday_results + swing_results, regime)),
        "top_intraday": top(intraday_results, _TOP_N),
        "top_swing": top(swing_results, _TOP_N),
        "top_long_term": top(long_term_results, _TOP_N),
        "most_active": top(most_active, _DASHBOARD_SECTION_N),
        "highest_relative_volume": top(highest_rvol, _DASHBOARD_SECTION_N),
        "recent_breakouts": top(breakouts, _DASHBOARD_SECTION_N),
        "potential_reversals": top(reversals, _DASHBOARD_SECTION_N),
    }


@router.get("/{ticker}")
def ticker_detail(ticker: str, mode: Mode = "intraday", conn: sqlite3.Connection = Depends(get_db)):
    """Full detail for one card click: the complete analysis (intraday/
    swing) or thesis (long_term), plus the scanner's score/tags/beginner
    layer on top."""
    ticker = ticker.upper()
    if not valid_ticker(ticker):
        raise ValueError(f"invalid ticker format: {ticker!r}")

    if mode == "long_term":
        lt = analyze_long_term(ticker, cache=history_cache)
        return {"mode": "long_term", "detail": serialize_long_term_result(lt)}

    interval, period = (config.INTERVAL, config.PERIOD) if mode == "intraday" else (SWING_INTERVAL, SWING_PERIOD)
    # Reuses the SAME shared CandleCache scan_universe() fills -- clicking
    # into a card that was just scanned must not trigger a second live
    # fetch for the ticker/interval seconds later (wasteful, and a real
    # way to trip Yahoo's free-tier rate limit needlessly).
    snap = get_scan_snapshot(ticker, interval=interval, period=period, cache=history_cache)
    if snap.error:
        return {"mode": mode, "detail": {"ticker": ticker, "error": snap.error}}

    settings = get_settings(conn)
    result = analyze(None, snap, settings=settings, interval=interval, regime=get_regime(conn))
    scan_result = to_scan_result(result, mode, quote=None, settings=settings)

    return {
        "mode": mode,
        "detail": serialize_analysis(result),
        "scan": serialize_scan_result(scan_result),
        "beginner": {
            "explain_like_new": explain_like_new(result),
            "trade_plan_checklist": trade_plan_checklist(result),
            "learn": learn_section(result),
        },
    }
