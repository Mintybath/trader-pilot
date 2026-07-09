"""
structure/levels.py

Support and resistance -- price levels where a stock has previously
reversed direction. The idea: traders who remember a level bouncing before
tend to act around it again, so a level that has "held" once (support) or
"capped" price once (resistance) is more likely to matter again than a
random price.

Built directly from the swing points in structure/swings.py: every
confirmed swing low is a candidate support level, every confirmed swing
high is a candidate resistance level. Only the levels nearest to the
current price are reported, since those are the ones most likely to be
relevant to a trade taken right now (and, later, useful as stop/target
placement in journal/).
"""

import pandas as pd

from config import SWING_LOOKAROUND
from structure.swings import find_swing_highs, find_swing_lows


def nearest_levels(
    df: pd.DataFrame,
    current_price: float,
    lookaround: int = SWING_LOOKAROUND,
    count: int = 2,
) -> dict:
    """
    Find the `count` nearest resistance levels above current_price and the
    `count` nearest support levels below it.

    Parameters
    ----------
    df : pd.DataFrame with High and Low columns.
    current_price : float
        Usually the latest Close.
    count : int
        How many levels to return on each side (default 2, matching the
        "two nearest support/resistance levels" requirement).

    Returns
    -------
    dict with keys:
        "support"    : list of prices below current_price, nearest first
        "resistance" : list of prices above current_price, nearest first
    Either list may have fewer than `count` entries (or be empty) if not
    enough swings have formed on that side yet.
    """
    swing_high_mask = find_swing_highs(df["High"], lookaround)
    swing_low_mask = find_swing_lows(df["Low"], lookaround)

    resistance_candidates = df.loc[swing_high_mask, "High"]
    resistance_candidates = resistance_candidates[resistance_candidates > current_price]
    resistance = sorted(resistance_candidates.unique())[:count]

    support_candidates = df.loc[swing_low_mask, "Low"]
    support_candidates = support_candidates[support_candidates < current_price]
    support = sorted(support_candidates.unique(), reverse=True)[:count]

    return {"support": list(support), "resistance": list(resistance)}
