"""
indicators_ext/mfi.py

MFI (Money Flow Index) -- "volume-weighted RSI" on a 0-100 scale. Each
candle's typical price * volume is classed as positive flow (typical price
rose vs. the previous candle) or negative flow (fell); MFI is the ratio of
positive to total flow over the window. Above ~80 = overbought with real
money behind it, below ~20 = oversold.
"""

import pandas as pd

from config import MFI_PERIOD


def mfi(df: pd.DataFrame, period: int = MFI_PERIOD) -> pd.Series:
    typical = (df["High"] + df["Low"] + df["Close"]) / 3
    raw_flow = typical * df["Volume"]

    direction = typical.diff()
    positive = raw_flow.where(direction > 0, 0.0).rolling(period).sum()
    negative = raw_flow.where(direction < 0, 0.0).rolling(period).sum()

    total = positive + negative
    # All-positive windows (negative flow = 0) are maximally overbought by
    # convention (100), mirroring the RSI = 100 convention in indicators/rsi.py.
    return (100 * positive / total.where(total != 0)).where(direction.notna())
