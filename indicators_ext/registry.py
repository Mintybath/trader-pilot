"""
indicators_ext/registry.py

The one place that knows the full extended-indicator lineup.

Two entry points:

  enrich(df)         -> df copy with every extended *column* indicator
                        attached (EMA/ATR/ADX/OBV/bands/channels/cloud/
                        oscillators/supertrend/PSAR/volatility). NaN
                        warm-up rows are kept, NOT dropped -- a 52-period
                        Ichimoku must not erase rows the 14-period RSI
                        already validated. Readers take .iloc[-1] and
                        check pd.notna per value.

  session_facts(df)  -> dict of point-in-time facts that aren't columns:
                        pivot points, gap analysis, relative volume,
                        volume profile.

Adding an indicator = one module + one line here; the analysis engine,
API, and chart-overlay list all pick it up from this file.
"""

import pandas as pd

from indicators_ext.adx import adx
from indicators_ext.bollinger import bollinger
from indicators_ext.donchian import donchian
from indicators_ext.ema import ema_fast, ema_slow
from indicators_ext.gaps import gap_analysis
from indicators_ext.ichimoku import ichimoku
from indicators_ext.keltner import keltner
from indicators_ext.mfi import mfi
from indicators_ext.obv import obv
from indicators_ext.pivots import pivot_points
from indicators_ext.psar import psar
from indicators_ext.rel_volume import relative_volume
from indicators_ext.stoch_rsi import stoch_rsi
from indicators_ext.supertrend import supertrend
from indicators_ext.volatility import atr_pct, returns_volatility
from indicators_ext.atr import atr
from indicators_ext.cci import cci
from indicators_ext.volume_profile import volume_profile

# Single-column indicators: name -> fn(df) -> pd.Series
_SERIES = {
    "ema_fast": lambda df: ema_fast(df["Close"]),
    "ema_slow": lambda df: ema_slow(df["Close"]),
    "atr": atr,
    "obv": lambda df: obv(df["Close"], df["Volume"]),
    "cci": cci,
    "mfi": mfi,
    "returns_vol": lambda df: returns_volatility(df["Close"]),
    "atr_pct": atr_pct,
}

# Multi-column indicators: fn(df) -> pd.DataFrame (column names are the
# module's own, already prefixed: bb_*, kc_*, dc_*, stoch_rsi_*, ...)
_FRAMES = [
    adx,
    lambda df: bollinger(df["Close"]),
    keltner,
    donchian,
    ichimoku,
    lambda df: stoch_rsi(df["Close"]),
    supertrend,
    psar,
]


def enrich(df: pd.DataFrame) -> pd.DataFrame:
    """Attach every extended indicator column to a copy of `df`."""
    out = df.copy()
    for name, fn in _SERIES.items():
        out[name] = fn(df)
    for fn in _FRAMES:
        out = out.join(fn(df))
    return out


def session_facts(df: pd.DataFrame) -> dict:
    """Point-in-time facts for the latest session. Values are None when the
    fact can't be computed honestly (single session, zero volume, ...)."""
    return {
        "pivot_points": pivot_points(df),
        "gap": gap_analysis(df),
        "relative_volume": relative_volume(df),
        "volume_profile": volume_profile(df),
    }
