"""
indicators_ext/atr.py

ATR (Average True Range) -- the standard "how much does this thing move per
candle" yardstick, used everywhere volatility matters: ATR-based stops,
Keltner Channels, Supertrend, and expected-holding-time estimates.

True range extends the plain high-low range to account for overnight gaps:
a candle that opens far from yesterday's close has "moved" that far even if
its own high-low range is tiny.
"""

import pandas as pd

from config import ATR_PERIOD


def true_range(df: pd.DataFrame) -> pd.Series:
    """max(high - low, |high - prev close|, |low - prev close|) per candle.
    The first candle has no previous close, so its TR is NaN."""
    prev_close = df["Close"].shift(1)
    ranges = pd.concat(
        [
            df["High"] - df["Low"],
            (df["High"] - prev_close).abs(),
            (df["Low"] - prev_close).abs(),
        ],
        axis=1,
    )
    tr = ranges.max(axis=1)
    tr.iloc[0] = float("nan")
    return tr


def atr(df: pd.DataFrame, period: int = ATR_PERIOD) -> pd.Series:
    """
    Wilder-smoothed average of the true range (alpha = 1/period, the same
    smoothing family indicators/rsi.py uses). Warm-up rows are NaN until
    `period` true ranges have been seen.
    """
    return true_range(df).ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
