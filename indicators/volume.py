"""
indicators/volume.py

Volume vs. rolling average -- a raw share-count doesn't mean much on its
own (a stock that always trades 10 million shares a day trading 10 million
in one candle is normal; a stock that usually trades 100,000 doing the same
would be extraordinary). What matters is volume *relative to what's typical
recently*, since a price move backed by unusually high participation is
generally considered more meaningful than the same move on quiet volume.
"""

import pandas as pd

from config import VOLUME_AVG_PERIOD


def volume_ratio(volume: pd.Series, period: int = VOLUME_AVG_PERIOD) -> pd.Series:
    """
    Ratio of each candle's volume to the average volume of the `period`
    candles *before* it (the current candle is deliberately excluded from
    its own baseline -- otherwise a huge volume spike would inflate the very
    average it's being measured against, muting how unusual it looks).

    A ratio of 1.5 means "50% more volume than the recent average"; 0.5
    means "half the recent average".

    Returns a pd.Series aligned to `volume`'s index. The first `period` rows
    are NaN -- there aren't yet `period` prior candles to average.
    """
    prior_average = volume.shift(1).rolling(window=period).mean()
    return volume / prior_average
