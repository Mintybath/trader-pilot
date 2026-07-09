"""
indicators_ext/volatility.py

Plain realized-volatility gauges, used for context ("is today's movement
unusual for this stock?") and for the expected-holding-time estimate:

  returns_vol : rolling standard deviation of candle-to-candle % returns
  atr_pct     : ATR as a % of price -- "a typical candle moves this much"
"""

import pandas as pd

from config import VOLATILITY_PERIOD
from indicators_ext.atr import atr


def returns_volatility(close: pd.Series, period: int = VOLATILITY_PERIOD) -> pd.Series:
    return close.pct_change().rolling(period).std(ddof=0)


def atr_pct(df: pd.DataFrame, period: int = VOLATILITY_PERIOD) -> pd.Series:
    return atr(df, period) / df["Close"]
