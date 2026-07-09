"""
indicators_ext/stoch_rsi.py

Stochastic RSI -- applies the stochastic oscillator formula to RSI itself:
where does the current RSI sit inside its own recent min-max range? More
sensitive than plain RSI, which makes it useful for timing entries inside
an established trend. Built directly on indicators/rsi.py's rsi() -- the
exact Wilder implementation the rule engine already uses, never a second
RSI implementation.
"""

import pandas as pd

from config import STOCH_RSI_PERIOD, STOCH_RSI_SMOOTH_D, STOCH_RSI_SMOOTH_K
from indicators.rsi import rsi


def stoch_rsi(
    close: pd.Series,
    period: int = STOCH_RSI_PERIOD,
    smooth_k: int = STOCH_RSI_SMOOTH_K,
    smooth_d: int = STOCH_RSI_SMOOTH_D,
) -> pd.DataFrame:
    """Returns columns: stoch_rsi_k, stoch_rsi_d (both 0-100).
    K = SMA(smooth_k) of raw stochastic of RSI; D = SMA(smooth_d) of K."""
    rsi_values = rsi(close, period)

    lowest = rsi_values.rolling(period).min()
    highest = rsi_values.rolling(period).max()
    span = (highest - lowest).where(lambda s: s != 0)

    raw = 100 * (rsi_values - lowest) / span
    k = raw.rolling(smooth_k).mean()
    d = k.rolling(smooth_d).mean()

    return pd.DataFrame({"stoch_rsi_k": k, "stoch_rsi_d": d})
