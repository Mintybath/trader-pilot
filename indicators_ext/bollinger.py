"""
indicators_ext/bollinger.py

Bollinger Bands -- an SMA with an envelope of +/- N standard deviations of
price around it. Price hugging the upper band = strong (possibly stretched)
momentum; a "squeeze" (narrow bandwidth) often precedes an expansion move.
%B locates the close inside the envelope: 1.0 = at the upper band, 0 = at
the lower, 0.5 = on the midline.
"""

import pandas as pd

from config import BOLLINGER_PERIOD, BOLLINGER_STD


def bollinger(close: pd.Series, period: int = BOLLINGER_PERIOD, num_std: float = BOLLINGER_STD) -> pd.DataFrame:
    """Returns columns: bb_mid, bb_upper, bb_lower, bb_bandwidth, bb_pct_b.
    Bandwidth is (upper - lower) / mid -- a scale-free squeeze gauge."""
    mid = close.rolling(period).mean()
    std = close.rolling(period).std(ddof=0)

    upper = mid + num_std * std
    lower = mid - num_std * std
    width = upper - lower

    return pd.DataFrame(
        {
            "bb_mid": mid,
            "bb_upper": upper,
            "bb_lower": lower,
            "bb_bandwidth": width / mid,
            "bb_pct_b": (close - lower) / width.where(width != 0),
        }
    )
