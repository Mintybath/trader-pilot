"""
regime/engine.py

The one file in regime/ that fetches. get_regime(conn) -> RegimeResult is a
market-wide, once-per-cache-window computation shared by every ticker
analysis via analysis/engine.py -- NEVER recomputed per ticker. Recomputing
it per ticker would multiply a universe-wide scan's cost ~164x and, worse,
risk recursing (analyze() -> regime -> scan the universe -> analyze() ->
regime -> ...). Universe breadth is computed via
scanner.snapshot.get_scan_snapshot() directly -- the same cheap, read-only,
journal-safe, no-confluence pass the scanner itself uses, reusing the
scanner's shared candle cache (scanner.engine.history_cache) so this adds
no network cost beyond what a normal scan already pays, and reusing
scanner.engine's own ThreadPoolExecutor concurrency pattern rather than
fetching 164 tickers serially.

Never raises: any fetch failure degrades to a RegimeResult with `error` set
and no confident classification, exactly the same graceful-degradation
philosophy scanner/engine.py's `_cached_quote` already uses for its own
optional enrichment data. analysis/confluence.py checks `regime.error`
before ever building market_context evidence from it.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed

import pandas as pd

import config
from dashboard.cache import TTLCache
from data.fetch import FetchError
from indicators_ext.registry import enrich
from market_data.registry import get_provider
from regime.classifier import (
    RegimeResult,
    classify_day_type,
    classify_direction,
    classify_volatility,
    suggested_strategies,
)
from regime.inputs import opening_strength, universe_breadth, vix_level
from scanner.engine import history_cache
from scanner.snapshot import get_scan_snapshot
from scanner.universe import get_scan_universe
from structure.swings import classify_trend

_INTERVAL_MINUTES = {"1m": 1, "5m": 5, "15m": 15, "30m": 30, "60m": 60, "1h": 60}

_regime_cache = TTLCache(ttl_seconds=config.REGIME_RESULT_TTL_SECONDS)


def _daily_trend(ticker: str) -> str:
    try:
        raw = get_provider().get_history(ticker, interval="1d", period="1y")
    except FetchError:
        return "insufficient_data"
    if raw.empty:
        return "insufficient_data"
    return classify_trend(raw)


def _nifty_intraday_facts() -> tuple[float | None, float | None, float | None, bool]:
    """(adx_value, atr_pct_value, opening_strength_pct, reversed_through_open)
    from NIFTY's own intraday data. Uses indicators_ext.registry.enrich()
    directly on the RAW fetched frame -- never pipeline.build_indicators(),
    which .dropna()s on vol_ratio and would wipe a zero-traded-volume index
    series to empty (the exact reason pipeline.get_index_snapshot() also
    avoids it)."""
    raw = get_provider().get_history(config.INDEX_TICKER, interval=config.INTERVAL, period=config.PERIOD)
    if raw.empty:
        return None, None, None, False

    enriched = enrich(raw)
    adx_value = None
    if "adx" in enriched.columns:
        last_adx = enriched["adx"].iloc[-1]
        adx_value = float(last_adx) if pd.notna(last_adx) else None

    atr_pct_value = None
    if "atr_pct" in enriched.columns:
        last_atr_pct = enriched["atr_pct"].iloc[-1]
        atr_pct_value = float(last_atr_pct) if pd.notna(last_atr_pct) else None

    interval_minutes = _INTERVAL_MINUTES.get(config.INTERVAL, 15)
    opening_pct, reversed_through = opening_strength(raw, interval_minutes)

    return adx_value, atr_pct_value, opening_pct, reversed_through


def _breadth_snapshots(conn) -> list:
    tickers = get_scan_universe(conn)
    snapshots = []
    with ThreadPoolExecutor(max_workers=config.SCANNER_CONCURRENCY) as pool:
        futures = {
            pool.submit(get_scan_snapshot, t, config.INTERVAL, config.PERIOD, history_cache): t for t in tickers
        }
        for future in as_completed(futures):
            try:
                snapshots.append(future.result())
            except Exception:
                pass  # a single failed ticker just doesn't contribute to breadth
    return snapshots


def _compute_regime(conn) -> RegimeResult:
    try:
        vix_df = get_provider().get_history(config.VIX_TICKER, interval="1d", period="1mo")
    except FetchError as e:
        return RegimeResult(error=f"could not fetch India VIX ({e})")
    vix_value = vix_level(vix_df)

    nifty_trend = _daily_trend(config.INDEX_TICKER)
    banknifty_trend = _daily_trend(config.BANKNIFTY_TICKER)

    try:
        adx_value, atr_pct_value, opening_pct, reversed_through = _nifty_intraday_facts()
    except FetchError as e:
        return RegimeResult(error=f"could not fetch NIFTY intraday data ({e})")

    breadth = universe_breadth(_breadth_snapshots(conn))

    direction_label, direction_reasons = classify_direction(nifty_trend, banknifty_trend, adx_value)
    volatility_label, volatility_reasons = classify_volatility(vix_value, atr_pct_value)
    day_type_label, day_type_reasons = classify_day_type(opening_pct, reversed_through)
    suggested, caution = suggested_strategies(direction_label, volatility_label)

    return RegimeResult(
        direction_label=direction_label,
        volatility_label=volatility_label,
        day_type_label=day_type_label,
        direction_reasons=direction_reasons,
        volatility_reasons=volatility_reasons,
        day_type_reasons=day_type_reasons,
        suggested_strategies=suggested,
        caution_strategies=caution,
        universe_breadth=breadth,
        vix_value=vix_value,
        nifty_trend=nifty_trend,
        banknifty_trend=banknifty_trend,
        adx_nifty=adx_value,
    )


def get_regime(conn) -> RegimeResult:
    """Cached market-wide regime read, recomputed at most once per
    config.REGIME_RESULT_TTL_SECONDS regardless of how many ticker
    analyses request it in that window."""
    return _regime_cache.get_or_refresh("regime", lambda: _compute_regime(conn))


def reset_regime_cache() -> None:
    """Test-only: force the next get_regime() call to recompute."""
    global _regime_cache
    _regime_cache = TTLCache(ttl_seconds=config.REGIME_RESULT_TTL_SECONDS)
