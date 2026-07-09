"""
structure/swings.py

Market structure -- rather than reading a single indicator, this asks the
question a chart-reader would ask by eye: "is price making higher highs and
higher lows (an uptrend), lower highs and lower lows (a downtrend), or
bouncing between the same levels (a range)?"

Swing points are found with the fractal method: a candle is a *swing high*
if its High is the highest of itself and `lookaround` candles on each side;
a *swing low* is the mirror (lowest Low among itself and its neighbors).
This is a standard, easily-eyeballed-on-a-chart definition -- nothing
proprietary, so you can pull up the actual candles and check it by hand.
"""

import pandas as pd

from config import SWING_LOOKAROUND


def find_swing_highs(high: pd.Series, lookaround: int = SWING_LOOKAROUND) -> pd.Series:
    """
    Boolean Series (aligned to `high`'s index): True where that candle's
    High is the maximum among itself and `lookaround` candles on both sides.

    The first and last `lookaround` candles can never be confirmed (there
    aren't enough neighbors yet on one side) and are always False.
    """
    is_swing = pd.Series(False, index=high.index)
    values = high.to_numpy()
    n = len(values)
    for i in range(lookaround, n - lookaround):
        window = values[i - lookaround : i + lookaround + 1]
        if values[i] == window.max():
            is_swing.iloc[i] = True
    return is_swing


def find_swing_lows(low: pd.Series, lookaround: int = SWING_LOOKAROUND) -> pd.Series:
    """Mirror of find_swing_highs: True where a candle's Low is the minimum
    among itself and `lookaround` candles on both sides."""
    is_swing = pd.Series(False, index=low.index)
    values = low.to_numpy()
    n = len(values)
    for i in range(lookaround, n - lookaround):
        window = values[i - lookaround : i + lookaround + 1]
        if values[i] == window.min():
            is_swing.iloc[i] = True
    return is_swing


def classify_trend(df: pd.DataFrame, lookaround: int = SWING_LOOKAROUND) -> str:
    """
    Classify the current trend from the two most recent confirmed swing
    highs and two most recent confirmed swing lows:

        "uptrend"          -- latest swing high > previous swing high AND
                               latest swing low  > previous swing low
        "downtrend"        -- latest swing high < previous swing high AND
                               latest swing low  < previous swing low
        "range"            -- anything else (mixed: e.g. a higher high but
                               a lower low, meaning price is expanding both
                               ways rather than trending)
        "insufficient_data" -- fewer than 2 confirmed swing highs or lows
                               exist yet in the data pulled

    Parameters
    ----------
    df : pd.DataFrame with High and Low columns.
    """
    swing_high_mask = find_swing_highs(df["High"], lookaround)
    swing_low_mask = find_swing_lows(df["Low"], lookaround)

    swing_highs = df.loc[swing_high_mask, "High"]
    swing_lows = df.loc[swing_low_mask, "Low"]

    if len(swing_highs) < 2 or len(swing_lows) < 2:
        return "insufficient_data"

    last_high, prev_high = swing_highs.iloc[-1], swing_highs.iloc[-2]
    last_low, prev_low = swing_lows.iloc[-1], swing_lows.iloc[-2]

    higher_high = last_high > prev_high
    higher_low = last_low > prev_low
    lower_high = last_high < prev_high
    lower_low = last_low < prev_low

    if higher_high and higher_low:
        return "uptrend"
    if lower_high and lower_low:
        return "downtrend"
    return "range"
