"""
indicators/moving_average.py

Simple Moving Average (SMA) -- the plain, unweighted average of the last
`period` closing prices. It's the most basic "where's price relative to its
recent average" reference: price above its SMA is a rough read of "trading
above its recent norm", below is "trading below its recent norm". Unlike
an EMA (see indicators/macd.py), every price in the window counts equally,
so an SMA reacts more slowly to new moves -- which is exactly why it's
useful as a steadier baseline to compare faster indicators against.
"""

import pandas as pd

from config import SMA_PERIOD


def sma(close: pd.Series, period: int = SMA_PERIOD) -> pd.Series:
    """
    Compute a simple moving average over `period` candles.

    Returns a pd.Series aligned to `close`'s index. The first `period - 1`
    rows are NaN -- there aren't yet `period` prices to average.
    """
    return close.rolling(window=period).mean()
