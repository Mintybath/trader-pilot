"""
indicators_ext/cci.py

CCI (Commodity Channel Index) -- how far the typical price
((high + low + close) / 3) has strayed from its own average, scaled by the
mean absolute deviation. Roughly: above +100 = unusually strong upside
pressure, below -100 = unusually strong downside. The 0.015 constant is
Lambert's original scaling, chosen so ~70-80% of values land in [-100, 100].
"""

import pandas as pd

from config import CCI_PERIOD


def cci(df: pd.DataFrame, period: int = CCI_PERIOD) -> pd.Series:
    typical = (df["High"] + df["Low"] + df["Close"]) / 3
    sma_tp = typical.rolling(period).mean()
    mean_abs_dev = typical.rolling(period).apply(lambda w: (abs(w - w.mean())).mean(), raw=False)

    return (typical - sma_tp) / (0.015 * mean_abs_dev.where(mean_abs_dev != 0))
