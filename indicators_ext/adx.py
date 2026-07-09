"""
indicators_ext/adx.py

ADX (Average Directional Index) -- measures how *strongly* price is
trending (0-100), regardless of direction. Below ~20 is widely read as "no
real trend / chop"; above ~25 as a tradeable trend. The two directional
lines (+DI / -DI) say which side is winning; ADX says whether anyone is.

Used by the confluence engine to distinguish WAIT ("watching for a
trigger") from NO TRADE ("this market is chop -- conditions can't develop").
"""

import pandas as pd

from config import ADX_PERIOD
from indicators_ext.atr import true_range


def directional_movement(df: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """
    Wilder's +DM/-DM per candle: today's push above yesterday's high
    (+DM) or below yesterday's low (-DM) -- only the larger of the two
    counts on any candle, the smaller is zeroed.
    """
    up_move = df["High"].diff()
    down_move = -df["Low"].diff()

    plus_dm = up_move.where((up_move > down_move) & (up_move > 0), 0.0)
    minus_dm = down_move.where((down_move > up_move) & (down_move > 0), 0.0)
    return plus_dm, minus_dm


def adx(df: pd.DataFrame, period: int = ADX_PERIOD) -> pd.DataFrame:
    """
    Returns a DataFrame with columns: plus_di, minus_di, adx.

    Recipe (Wilder, 1978): smooth +DM, -DM, and TR with alpha = 1/period;
    +DI = 100 * smoothed +DM / smoothed TR (same for -DI); DX = 100 *
    |+DI - -DI| / (+DI + -DI); ADX = Wilder-smoothed DX.
    """
    plus_dm, minus_dm = directional_movement(df)
    tr = true_range(df)

    def _wilder(s: pd.Series) -> pd.Series:
        return s.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()

    smoothed_tr = _wilder(tr)
    plus_di = 100 * _wilder(plus_dm) / smoothed_tr
    minus_di = 100 * _wilder(minus_dm) / smoothed_tr

    di_sum = plus_di + minus_di
    dx = 100 * (plus_di - minus_di).abs() / di_sum.where(di_sum != 0)
    adx_line = dx.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()

    return pd.DataFrame({"plus_di": plus_di, "minus_di": minus_di, "adx": adx_line})
