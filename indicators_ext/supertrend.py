"""
indicators_ext/supertrend.py

Supertrend -- an ATR-based trailing band that flips sides when price closes
through it. While price stays above the band the indicator paints a support
line below price (uptrend); a close below flips it to a resistance line
above (downtrend). Popular precisely because its output is binary and
unambiguous: you are on one side or the other.
"""

import numpy as np
import pandas as pd

from config import SUPERTREND_MULT, SUPERTREND_PERIOD
from indicators_ext.atr import atr


def supertrend(df: pd.DataFrame, period: int = SUPERTREND_PERIOD, mult: float = SUPERTREND_MULT) -> pd.DataFrame:
    """
    Returns columns: supertrend (the active band price), st_direction
    (+1 uptrend / -1 downtrend, NaN during ATR warm-up).

    Standard recipe: basic bands = hl2 +/- mult * ATR; each band only
    ratchets in the trend's favor (an upper band may fall but never rise
    while in a downtrend, and vice versa); direction flips when the close
    crosses the active band. Iterative by definition -- each candle's band
    depends on the previous candle's -- so this is an explicit loop over
    numpy arrays (a few thousand candles at most; microseconds in practice).
    """
    hl2 = (df["High"] + df["Low"]) / 2
    band_atr = atr(df, period)

    upper_basic = (hl2 + mult * band_atr).to_numpy()
    lower_basic = (hl2 - mult * band_atr).to_numpy()
    close = df["Close"].to_numpy()

    n = len(df)
    upper = np.full(n, np.nan)
    lower = np.full(n, np.nan)
    direction = np.full(n, np.nan)
    line = np.full(n, np.nan)

    started = False
    for i in range(n):
        if np.isnan(upper_basic[i]):
            continue
        if not started:
            upper[i], lower[i], direction[i] = upper_basic[i], lower_basic[i], 1
            line[i] = lower[i]
            started = True
            continue

        # Bands ratchet: only tighten toward price, never loosen -- unless
        # the previous close already broke through the old band.
        upper[i] = upper_basic[i] if upper_basic[i] < upper[i - 1] or close[i - 1] > upper[i - 1] else upper[i - 1]
        lower[i] = lower_basic[i] if lower_basic[i] > lower[i - 1] or close[i - 1] < lower[i - 1] else lower[i - 1]

        if direction[i - 1] == 1:
            direction[i] = -1 if close[i] < lower[i] else 1
        else:
            direction[i] = 1 if close[i] > upper[i] else -1

        line[i] = lower[i] if direction[i] == 1 else upper[i]

    return pd.DataFrame({"supertrend": line, "st_direction": direction}, index=df.index)
