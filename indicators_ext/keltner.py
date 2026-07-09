"""
indicators_ext/keltner.py

Keltner Channels -- an EMA midline with an envelope of +/- a multiple of
ATR. Like Bollinger Bands but volatility is measured by true range instead
of standard deviation, so the channel is steadier. Bollinger bands sitting
fully *inside* the Keltner channel is the classic "squeeze" setup.
"""

import pandas as pd

from config import KELTNER_ATR_MULT, KELTNER_PERIOD
from indicators_ext.atr import atr
from indicators_ext.ema import ema


def keltner(df: pd.DataFrame, period: int = KELTNER_PERIOD, atr_mult: float = KELTNER_ATR_MULT) -> pd.DataFrame:
    """Returns columns: kc_mid, kc_upper, kc_lower."""
    mid = ema(df["Close"], period)
    channel_atr = atr(df, period)

    return pd.DataFrame(
        {
            "kc_mid": mid,
            "kc_upper": mid + atr_mult * channel_atr,
            "kc_lower": mid - atr_mult * channel_atr,
        }
    )
