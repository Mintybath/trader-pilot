"""
indicators/macd.py

MACD (Moving Average Convergence Divergence) -- tracks whether short-term
momentum is pulling away from or converging back toward longer-term
momentum, by comparing two exponential moving averages (EMAs) of price.

An EMA is a moving average that weights recent prices more heavily than old
ones (unlike a simple moving average, which weights every price in the
window equally) -- so it reacts faster to new price action.

Three outputs:
  - macd_line    = fast EMA - slow EMA. Positive means short-term price
                    momentum is above longer-term momentum (bullish tilt).
  - signal_line   = an EMA of the macd_line itself, used as a smoother
                    trigger line to compare macd_line against.
  - histogram     = macd_line - signal_line. Its sign flips are what most
                    people mean by a "MACD crossover".
"""

import pandas as pd

from config import MACD_FAST, MACD_SLOW, MACD_SIGNAL


def macd(
    close: pd.Series,
    fast: int = MACD_FAST,
    slow: int = MACD_SLOW,
    signal: int = MACD_SIGNAL,
) -> pd.DataFrame:
    """
    Compute MACD line, signal line, and histogram for a series of closing
    prices.

    Uses pandas' `.ewm(span=N, adjust=False)`, which implements the standard
    recursive EMA definition:

        ema[0] = price[0]
        ema[i] = price[i] * k + ema[i-1] * (1 - k),   where k = 2 / (N + 1)

    Returns a DataFrame (same index as `close`) with columns:
        macd_line, signal_line, histogram
    """
    ema_fast = close.ewm(span=fast, adjust=False).mean()
    ema_slow = close.ewm(span=slow, adjust=False).mean()

    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal, adjust=False).mean()
    histogram = macd_line - signal_line

    return pd.DataFrame(
        {
            "macd_line": macd_line,
            "signal_line": signal_line,
            "histogram": histogram,
        }
    )
