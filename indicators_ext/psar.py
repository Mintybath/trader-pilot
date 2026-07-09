"""
indicators_ext/psar.py

Parabolic SAR (Stop And Reverse) -- Wilder's trailing-stop curve: a series
of dots below price in an uptrend (above in a downtrend) that accelerate
toward price as the trend extends, flipping sides the moment price touches
them. Read here as a trailing-stop reference and a trend gauge, never as an
automatic reversal signal.
"""

import numpy as np
import pandas as pd

from config import PSAR_MAX_STEP, PSAR_STEP


def psar(df: pd.DataFrame, step: float = PSAR_STEP, max_step: float = PSAR_MAX_STEP) -> pd.DataFrame:
    """
    Returns columns: psar, psar_direction (+1 dots below price / -1 above).

    Wilder's recipe: SAR moves toward the extreme point (EP -- highest high
    of the current uptrend, or lowest low of the downtrend) by an
    acceleration factor (AF) that starts at `step`, grows by `step` on every
    new EP, and caps at `max_step`. The SAR may never enter the prior two
    candles' range; price touching the SAR flips the trend and resets AF.
    Inherently iterative, so an explicit loop (same rationale as supertrend).
    """
    high = df["High"].to_numpy()
    low = df["Low"].to_numpy()
    n = len(df)

    sar = np.full(n, np.nan)
    direction = np.full(n, np.nan)
    if n < 2:
        return pd.DataFrame({"psar": sar, "psar_direction": direction}, index=df.index)

    uptrend = high[1] >= high[0]  # seed direction from the first move
    ep = high[1] if uptrend else low[1]
    sar[1] = low[0] if uptrend else high[0]
    direction[1] = 1 if uptrend else -1
    af = step

    for i in range(2, n):
        prev_sar = sar[i - 1]
        candidate = prev_sar + af * (ep - prev_sar)

        if uptrend:
            candidate = min(candidate, low[i - 1], low[i - 2])  # never inside recent range
            if low[i] < candidate:  # price hit the dots: reverse
                uptrend, sar[i], ep, af = False, ep, low[i], step
            else:
                sar[i] = candidate
                if high[i] > ep:
                    ep, af = high[i], min(af + step, max_step)
        else:
            candidate = max(candidate, high[i - 1], high[i - 2])
            if high[i] > candidate:
                uptrend, sar[i], ep, af = True, ep, high[i], step
            else:
                sar[i] = candidate
                if low[i] < ep:
                    ep, af = low[i], min(af + step, max_step)

        direction[i] = 1 if uptrend else -1

    return pd.DataFrame({"psar": sar, "psar_direction": direction}, index=df.index)
