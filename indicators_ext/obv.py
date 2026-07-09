"""
indicators_ext/obv.py

OBV (On-Balance Volume) -- a running total that adds the candle's volume on
up-closes and subtracts it on down-closes. The absolute number is
meaningless; its *direction* is the point: OBV rising while price is flat
suggests quiet accumulation, OBV falling while price rises is a divergence
warning that the move lacks participation.
"""

import numpy as np
import pandas as pd


def obv(close: pd.Series, volume: pd.Series) -> pd.Series:
    """Cumulative sum of sign(close change) * volume. The first candle has
    no previous close and contributes 0."""
    direction = np.sign(close.diff()).fillna(0.0)
    return (direction * volume).cumsum()
