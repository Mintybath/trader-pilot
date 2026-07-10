"""
indicators_ext/ema.py

EMA (Exponential Moving Average) -- like the SMA but weighting recent
candles more heavily, so it reacts faster to new prices. The 20/50 pair is
the classic trend gauge: price above a rising EMA20 which is above EMA50 is
textbook short-term bullish alignment; the EMA20 crossing the EMA50 is the
classic trend-change event. EMA200 is the long-term investor's line in the
sand -- price above it is the textbook definition of a long-term uptrend,
used by scanner/long_term.py and scanner/tags.py's "Trend Following" tag.
"""

import pandas as pd

from config import EMA_FAST_PERIOD, EMA_LONG_PERIOD, EMA_SLOW_PERIOD


def ema(close: pd.Series, period: int) -> pd.Series:
    """
    Standard EMA: each value = alpha * price + (1 - alpha) * previous EMA,
    with alpha = 2 / (period + 1) (pandas `span` convention, the same one
    indicators/macd.py already relies on). Warm-up rows (< period prices
    seen) are NaN so a half-formed average is never mistaken for a real one.
    """
    return close.ewm(span=period, adjust=False, min_periods=period).mean()


def ema_fast(close: pd.Series, period: int = EMA_FAST_PERIOD) -> pd.Series:
    return ema(close, period)


def ema_slow(close: pd.Series, period: int = EMA_SLOW_PERIOD) -> pd.Series:
    return ema(close, period)


def ema_long(close: pd.Series, period: int = EMA_LONG_PERIOD) -> pd.Series:
    return ema(close, period)
