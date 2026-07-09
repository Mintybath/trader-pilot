"""
indicators_ext/ichimoku.py

Ichimoku Cloud -- a five-line system built entirely from midpoints of
rolling high/low ranges. In one glance: price above the cloud = bullish
regime, below = bearish, inside = transition. The cloud (senkou A/B span)
is plotted `shift` candles into the future; the chikou (lagging) line is
today's close plotted back in time.

Line recipes (all "midpoint" = (highest high + lowest low) / 2):
  tenkan  : midpoint of the last 9 candles (fast turn line)
  kijun   : midpoint of the last 26 (base line)
  senkou_a: (tenkan + kijun) / 2, shifted forward 26
  senkou_b: midpoint of the last 52, shifted forward 26
  chikou  : close shifted *back* 26
"""

import pandas as pd

from config import ICHIMOKU_KIJUN, ICHIMOKU_SENKOU_B, ICHIMOKU_TENKAN


def _midpoint(df: pd.DataFrame, period: int) -> pd.Series:
    return (df["High"].rolling(period).max() + df["Low"].rolling(period).min()) / 2


def ichimoku(
    df: pd.DataFrame,
    tenkan_period: int = ICHIMOKU_TENKAN,
    kijun_period: int = ICHIMOKU_KIJUN,
    senkou_b_period: int = ICHIMOKU_SENKOU_B,
) -> pd.DataFrame:
    """Returns columns: tenkan, kijun, senkou_a, senkou_b, chikou.
    senkou_a/b are already shifted forward by `kijun_period`, so the value
    at row i is the cloud *currently above/below* candle i."""
    tenkan = _midpoint(df, tenkan_period)
    kijun = _midpoint(df, kijun_period)

    return pd.DataFrame(
        {
            "tenkan": tenkan,
            "kijun": kijun,
            "senkou_a": ((tenkan + kijun) / 2).shift(kijun_period),
            "senkou_b": _midpoint(df, senkou_b_period).shift(kijun_period),
            "chikou": df["Close"].shift(-kijun_period),
        }
    )
