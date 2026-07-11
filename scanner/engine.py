"""
scanner/engine.py

The concurrent scan orchestrator. Fetching is I/O-bound (measured
~0.9s/ticker, dominated by network round-trips), so a ThreadPoolExecutor is
the right tool -- not asyncio, which would require rewriting
data/fetch.py's synchronous yfinance calls, something this project's
existing modules are never rewritten.

Two layers of caching keep repeated scans cheap:
  1. A shared market_data.cache.CandleCache (candle-boundary-aware) for
     every ticker's OHLCV history -- a scan re-run within the same candle
     window reuses the prior fetch entirely.
  2. A much longer-lived dashboard.cache.TTLCache for Quote lookups (market
     cap / asset type barely change day to day, unlike price), so tagging
     doesn't triple the network cost of a scan.

Intraday and swing modes both run the exact same analysis pipeline
(analysis.engine.analyze) -- only the interval/period differ (15m vs
daily), which is exactly what the interval-hardcoding fix in
analysis/engine.py made safe to do for the same ticker in one process.
Long-term mode uses scanner/long_term.py's separate thesis path instead.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field

import pandas as pd

from analysis.engine import AnalysisResult, analyze
from config import INTERVAL, PERIOD, SCANNER_CONCURRENCY
from dashboard.cache import TTLCache
from market_data.cache import CandleCache
from market_data.registry import get_provider
from market_data.types import Quote
from regime.classifier import RegimeResult
from scanner.filters import matches
from scanner.long_term import LongTermResult, analyze_long_term
from scanner.scoring import label_for_score, opportunity_score
from scanner.snapshot import get_scan_snapshot
from scanner.tags import derive_tags

SWING_INTERVAL = "1d"
SWING_PERIOD = "1y"

# Shared across the process, same lifetime as market_data.registry's
# provider singleton -- deliberately not per-request, so back-to-back
# scans (or several browser tabs) don't each pay their own fetch cost.
history_cache = CandleCache()
_quote_cache = TTLCache(ttl_seconds=6 * 3600)  # cap/asset-type barely change day to day


def _cached_quote(ticker: str) -> Quote | None:
    try:
        return _quote_cache.get_or_refresh(ticker, lambda: get_provider().get_quote(ticker))
    except Exception:
        # A quote lookup failing must never sink the whole scan result --
        # tags relying on it are simply omitted, honestly, not guessed.
        return None


@dataclass
class ScanResult:
    ticker: str
    mode: str  # "intraday" | "swing" | "long_term"
    error: str | None = None
    score: int = 0
    label: str = "Avoid"
    verdict: str | None = None
    current_price: float | None = None
    entry: float | None = None
    stop: float | None = None
    stop_basis: str | None = None
    targets: list = field(default_factory=list)
    risk_reward: float | None = None
    confidence: int = 0
    holding_time: dict | None = None
    invalidation: str | None = None
    vol_ratio: float | None = None  # raw per-candle volume ratio, for "Most Active" sorting
    relative_volume: float | None = None  # raw session RVOL, for "Highest Relative Volume" sorting
    volume_confirmation: str | None = None
    vwap_status: str | None = None
    trend_status: str | None = None
    momentum_status: str | None = None
    reason_summary: str | None = None
    tags: list = field(default_factory=list)
    long_term: LongTermResult | None = None  # only populated for mode="long_term"


def _last(df: pd.DataFrame | None, col: str) -> float | None:
    if df is None or col not in df.columns:
        return None
    value = df[col].iloc[-1]
    return float(value) if pd.notna(value) else None


def _status_fields(result: AnalysisResult) -> dict:
    df = result.enriched_df
    vol_ratio = _last(df, "vol_ratio")
    vwap = _last(df, "vwap")
    macd_line, signal_line = _last(df, "macd_line"), _last(df, "signal_line")
    price = result.snapshot.current_price if result.snapshot else None

    volume_confirmation = None
    if vol_ratio is not None:
        volume_confirmation = f"{'above' if vol_ratio > 1.0 else 'below'} average ({vol_ratio:.1f}x)"

    vwap_status = None
    if vwap is not None and price is not None:
        vwap_status = f"{'above' if price > vwap else 'below'} VWAP ({vwap:.2f})"

    momentum_status = None
    if macd_line is not None and signal_line is not None:
        momentum_status = "bullish (MACD above signal)" if macd_line > signal_line else "bearish (MACD below signal)"

    return {
        "volume_confirmation": volume_confirmation,
        "vwap_status": vwap_status,
        "momentum_status": momentum_status,
    }


def to_scan_result(result: AnalysisResult, mode: str, quote: Quote | None) -> ScanResult:
    if result.error:
        return ScanResult(ticker=result.ticker, mode=mode, error=result.error)

    conf = result.confluence
    score = opportunity_score(conf)
    stops = result.stops or {}
    status = _status_fields(result)
    reasons = (result.narrative or {}).get("reasons") or []

    return ScanResult(
        ticker=result.ticker,
        mode=mode,
        score=score,
        label=label_for_score(score),
        verdict=conf.verdict,
        current_price=result.snapshot.current_price if result.snapshot else None,
        entry=result.snapshot.current_price if result.snapshot else None,
        stop=stops.get("recommended_price"),
        stop_basis=stops.get("recommended"),
        targets=result.targets,
        risk_reward=result.targets[0]["rr"] if result.targets else None,
        confidence=conf.confidence,
        holding_time=result.holding_time,
        invalidation=result.invalidation_list[0] if result.invalidation_list else None,
        vol_ratio=_last(result.enriched_df, "vol_ratio"),
        relative_volume=(result.facts or {}).get("relative_volume"),
        volume_confirmation=status["volume_confirmation"],
        vwap_status=status["vwap_status"],
        trend_status=result.snapshot.trend if result.snapshot else None,
        momentum_status=status["momentum_status"],
        reason_summary=reasons[0] if reasons else (result.narrative or {}).get("headline"),
        tags=sorted(derive_tags(result, quote)),
    )


def _to_long_term_scan_result(lt: LongTermResult) -> ScanResult:
    if lt.error:
        return ScanResult(ticker=lt.ticker, mode="long_term", error=lt.error)
    # Long-term has no confluence-scored verdict (see long_term.py's
    # docstring) -- its "score" is simply how much thesis evidence versus
    # risk factors it accumulated, reusing the same honest banding as
    # opportunity_score without a BUY/SELL/WAIT/NO_TRADE verdict to key off.
    total = len(lt.thesis_points) + len(lt.risk_factors)
    ratio = len(lt.thesis_points) / total if total else 0.0
    score = int(round(ratio * 100)) if lt.thesis_points else 0
    return ScanResult(
        ticker=lt.ticker,
        mode="long_term",
        score=score,
        label=label_for_score(score),
        current_price=lt.current_price,
        trend_status=lt.trend,
        reason_summary=lt.thesis_points[0] if lt.thesis_points else (lt.risk_factors[0] if lt.risk_factors else None),
        long_term=lt,
    )


def _scan_one(ticker: str, mode: str, settings: dict, regime: RegimeResult | None) -> ScanResult:
    if mode == "long_term":
        return _to_long_term_scan_result(analyze_long_term(ticker, cache=history_cache))

    interval, period = (INTERVAL, PERIOD) if mode == "intraday" else (SWING_INTERVAL, SWING_PERIOD)
    snap = get_scan_snapshot(ticker, interval=interval, period=period, cache=history_cache)
    if snap.error:
        return ScanResult(ticker=ticker, mode=mode, error=snap.error)

    # conn=None is deliberate, not a shortcut: analyze()'s conn parameter is
    # unused in its body today (verified before relying on this). Passing
    # None rather than a real connection means if a future change ever
    # makes analyze() touch the db, this fails loudly with an
    # AttributeError instead of silently writing through the wrong
    # connection -- the scanner must never get anywhere near db writes.
    # `regime` is plain, already-computed data (regime.engine.get_regime()
    # called once by the router, which has a real connection) -- this
    # worker never fetches or caches it itself, keeping the scanner's
    # conn-free guarantee intact.
    result = analyze(None, snap, settings=settings, interval=interval, regime=regime)
    quote = _cached_quote(ticker)
    return to_scan_result(result, mode, quote)


def scan_universe(
    tickers: list[str],
    mode: str,
    settings: dict,
    filters: set[str] | None = None,
    regime: RegimeResult | None = None,
) -> list[ScanResult]:
    """
    Concurrently scans `tickers` in `mode` ("intraday" | "swing" |
    "long_term"), applies `filters` (tag-membership AND, see
    scanner/filters.py), and returns results sorted by score descending --
    strongest setups first. A ticker that errors (bad symbol, fetch
    failure) is excluded from filtered results but never crashes the scan.

    `regime` (optional) is threaded through unchanged to every ticker's
    analyze() call so market_context evidence reflects the SAME market-wide
    read for the whole scan -- computed once by the caller, never refetched
    per ticker here.
    """
    results: list[ScanResult] = []
    with ThreadPoolExecutor(max_workers=SCANNER_CONCURRENCY) as pool:
        futures = {pool.submit(_scan_one, ticker, mode, settings, regime): ticker for ticker in tickers}
        for future in as_completed(futures):
            ticker = futures[future]
            try:
                results.append(future.result())
            except Exception as e:
                results.append(ScanResult(ticker=ticker, mode=mode, error=str(e)))

    if filters:
        results = [r for r in results if not r.error and matches(set(r.tags), filters)]

    results.sort(key=lambda r: r.score, reverse=True)
    return results
