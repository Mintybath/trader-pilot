"""
scanner/tags.py

Strategy tags: every one is a boolean derived from a value the analysis
engine already computed (analysis/engine.AnalysisResult) or a Quote's
market cap -- no new indicator math, no invented thresholds beyond the
named, documented cutoffs in config.py. This is what
scanner/filters.py filters against and what each opportunity card displays
as chips.

Momentum / Trend Following overlap deliberately: Trend Following fires
whenever ADX confirms a real trend exists; Momentum is the stricter
subset where the EMA stack also agrees with the trend's direction --
"there is a trend" vs. "there is a trend AND it's clean."
"""

import pandas as pd

from analysis.engine import AnalysisResult
from config import (
    ADX_CHOP_THRESHOLD,
    SCANNER_HIGH_VOLUME_RVOL_MIN,
    SCANNER_LARGE_CAP_MIN_INR,
    SCANNER_LOW_RISK_ATR_PCT_MAX,
    SCANNER_MID_CAP_MIN_INR,
    SCANNER_PULLBACK_EMA_PROXIMITY_PCT,
    VOLUME_SPIKE_MULTIPLIER,
)
from market_data.types import AssetType, Quote
from scanner.universe_seed import MAJOR_ETFS

_ASSET_TYPE_TAGS = {
    AssetType.INDEX: "Index",
    AssetType.CRYPTOCURRENCY: "Crypto",
    AssetType.FUTURE: "Future",
    AssetType.CURRENCY: "Currency",
}
_MAJOR_ETFS_SET = set(MAJOR_ETFS)


def _last(result: AnalysisResult, col: str) -> float | None:
    if result.enriched_df is None or col not in result.enriched_df.columns:
        return None
    value = result.enriched_df[col].iloc[-1]
    return float(value) if pd.notna(value) else None


def derive_tags(result: AnalysisResult, quote: Quote | None = None) -> set[str]:
    tags: set[str] = set()
    if result.error or result.confluence is None:
        return tags

    if result.ticker in _MAJOR_ETFS_SET:
        # Yahoo's fast_info reports most ETFs as quote_type EQUITY (a known
        # quirk -- confirmed live against NIFTYBEES.NS) -- the curated seed
        # list is a more reliable signal for the ETF tag specifically than
        # the live quote_type field is.
        tags.add("ETF")
    elif quote is not None and quote.asset_type in _ASSET_TYPE_TAGS:
        tags.add(_ASSET_TYPE_TAGS[quote.asset_type])

    if quote is not None and quote.market_cap is not None:
        if quote.market_cap >= SCANNER_LARGE_CAP_MIN_INR:
            tags.add("Large Cap")
        elif quote.market_cap >= SCANNER_MID_CAP_MIN_INR:
            tags.add("Mid Cap")
        else:
            tags.add("Small Cap")

    adx = _last(result, "adx")
    vol_ratio = _last(result, "vol_ratio")
    bb_pct_b = _last(result, "bb_pct_b")
    atr_pct = _last(result, "atr_pct")
    ema_fast = _last(result, "ema_fast")
    ema_slow = _last(result, "ema_slow")
    rvol = result.facts.get("relative_volume") if result.facts else None
    current_price = result.snapshot.current_price if result.snapshot else None

    conf = result.confluence
    bull_lean = conf.bull_score >= conf.bear_score
    trending = adx is not None and adx >= ADX_CHOP_THRESHOLD

    if trending:
        tags.add("Trend Following")
        ema_aligned = (
            ema_fast is not None
            and ema_slow is not None
            and ((bull_lean and ema_fast > ema_slow) or (not bull_lean and ema_fast < ema_slow))
        )
        if ema_aligned:
            tags.add("Momentum")
        if current_price is not None and ema_fast is not None and ema_fast != 0:
            proximity_pct = abs(current_price - ema_fast) / ema_fast
            if proximity_pct <= SCANNER_PULLBACK_EMA_PROXIMITY_PCT:
                tags.add("Pullback")

    events = (result.structure or {}).get("events") or []
    if events:
        last_event = events[-1]
        if last_event["event"] == "BOS" and vol_ratio is not None and vol_ratio > VOLUME_SPIKE_MULTIPLIER:
            tags.add("Breakout")
        elif last_event["event"] == "CHOCH":
            # structure_ext/bos_choch.py's own definition of a change of
            # character IS "the first objective hint the trend may be
            # turning" -- reusing that exact vocabulary rather than
            # inventing a separate "reversal" detector.
            tags.add("Reversal")

    if bb_pct_b is not None and (bb_pct_b > 1.0 or bb_pct_b < 0.0):
        tags.add("Mean Reversion")

    if atr_pct is not None and atr_pct <= SCANNER_LOW_RISK_ATR_PCT_MAX:
        tags.add("Low Risk")

    if (rvol is not None and rvol >= SCANNER_HIGH_VOLUME_RVOL_MIN) or (
        vol_ratio is not None and vol_ratio >= SCANNER_HIGH_VOLUME_RVOL_MIN
    ):
        tags.add("High Volume")

    return tags
