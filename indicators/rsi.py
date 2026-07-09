"""
indicators/rsi.py

RSI (Relative Strength Index) -- measures whether a stock has been bought or
sold more aggressively over its recent candles, on a 0-100 scale. Above ~70
is traditionally read as "overbought" (may be due for a pullback), below
~30 as "oversold" (may be due for a bounce). This project uses gentler
thresholds (see config.RSI_BULLISH_CROSS / RSI_BEARISH_CROSS) to catch a
momentum shift earlier, before the move is that stretched.

Implemented with Wilder's original 1978 smoothing method (the same method
most charting platforms use), not a plain exponential moving average --
the two differ slightly in how they're seeded, and Wilder's is the
textbook definition of "RSI".
"""

import numpy as np
import pandas as pd

from config import RSI_PERIOD


def rsi(close: pd.Series, period: int = RSI_PERIOD) -> pd.Series:
    """
    Compute RSI over a series of closing prices.

    Steps (this is the textbook RSI recipe, spelled out so it's easy to
    trace by hand):
      1. Find each candle's price change vs. the previous candle.
      2. Split that into a "gain" series (positive changes, 0 elsewhere) and
         a "loss" series (magnitude of negative changes, 0 elsewhere).
      3. Smooth both series with Wilder's method (see _wilder_smooth) to get
         an "average gain" and "average loss" over the trailing `period`
         candles.
      4. RS ("relative strength") = average gain / average loss.
      5. RSI = 100 - 100 / (1 + RS).

    Returns a pd.Series aligned to `close`'s index. The first `period` rows
    are NaN -- RSI needs `period` price changes (i.e. `period + 1` prices)
    before it has anything to smooth.
    """
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = _wilder_smooth(gain, period)
    avg_loss = _wilder_smooth(loss, period)

    with np.errstate(divide="ignore", invalid="ignore"):
        rs = avg_gain / avg_loss
    rsi_values = 100 - (100 / (1 + rs))

    # When avg_loss is 0 (no down candles at all in the smoothing window),
    # RS is undefined (division by zero) -- by convention this is treated
    # as maximally overbought, i.e. RSI = 100.
    rsi_values = rsi_values.where(avg_loss != 0, 100.0)
    # ...but keep the warm-up region NaN rather than letting the line above
    # turn "not enough data yet" into a false 100.
    rsi_values = rsi_values.where(avg_gain.notna(), np.nan)

    return rsi_values


def _wilder_smooth(series: pd.Series, period: int) -> pd.Series:
    """
    Wilder's smoothing: seed with a plain average of the first `period`
    values, then roll forward giving each new value a weight of 1/period
    against the running average:

        smoothed[i] = (smoothed[i-1] * (period - 1) + series[i]) / period

    `series` here is always a gain or loss series derived from `close.diff()`,
    whose first entry is always NaN (a diff has no "previous row" to compare
    the very first row to) -- so the first `period` *usable* values start at
    index 1, and the seed sits at index `period`.
    """
    values = series.to_numpy(dtype=float)
    n = len(values)
    smoothed = np.full(n, np.nan)

    if n < period + 1:
        return pd.Series(smoothed, index=series.index)

    smoothed[period] = values[1 : period + 1].mean()

    for i in range(period + 1, n):
        smoothed[i] = (smoothed[i - 1] * (period - 1) + values[i]) / period

    return pd.Series(smoothed, index=series.index)
