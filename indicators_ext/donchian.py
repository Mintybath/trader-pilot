"""
indicators_ext/donchian.py

Donchian Channels -- simply the highest high and lowest low of the last N
candles. The close breaking above the upper channel is the oldest breakout
signal in the book (Turtle traders); the midline is a slow trend reference.
"""

import pandas as pd

from config import DONCHIAN_PERIOD


def donchian(df: pd.DataFrame, period: int = DONCHIAN_PERIOD) -> pd.DataFrame:
    """Returns columns: dc_upper, dc_lower, dc_mid. Each row's channel is
    computed from the N candles *ending at that row*."""
    upper = df["High"].rolling(period).max()
    lower = df["Low"].rolling(period).min()

    return pd.DataFrame({"dc_upper": upper, "dc_lower": lower, "dc_mid": (upper + lower) / 2})
