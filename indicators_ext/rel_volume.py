"""
indicators_ext/rel_volume.py

Relative volume (RVOL) -- today's traded volume so far vs. what this stock
*normally* trades by the same point in the session. RVOL 2.0 = twice the
usual participation; RVOL 0.5 = a dead session. This is time-of-day aware,
unlike indicators/volume.py's per-candle vol_ratio (which this complements
rather than replaces): comparing a half-finished session's total against
full-day averages would systematically understate morning activity.
"""

import pandas as pd


def relative_volume(df: pd.DataFrame) -> float | None:
    """
    Latest session's cumulative volume through its Nth candle, divided by
    the average cumulative volume through the first N candles of every
    prior session in `df`. None when there are no prior sessions or no
    usable baseline (e.g. an index with zero traded volume).
    """
    sessions = sorted(df["session_date"].unique())
    if len(sessions) < 2:
        return None

    today = df[df["session_date"] == sessions[-1]]
    candles_elapsed = len(today)
    today_cum = float(today["Volume"].sum())

    prior_cums = [
        float(df[df["session_date"] == s]["Volume"].head(candles_elapsed).sum()) for s in sessions[:-1]
    ]
    baseline = sum(prior_cums) / len(prior_cums)
    if baseline == 0:
        return None

    return today_cum / baseline
